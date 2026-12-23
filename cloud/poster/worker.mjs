// Five Minute AI, the poster (22 Dec 2026, built for the move off GitHub, NOT deployed): a Cloudflare Worker that posts
// the day's Instagram Reels and carousel and the YouTube Short at their slots, so posting goes on with the laptop off.
// The laptop renders and deploys the site, then sends the day's queue here (POST /queue with QUEUE_KEY).
// The same rules as fma/social_queue.py: look for the caption on Instagram before every create and every publish;
// a video not on the site yet waits up to 2 hours without costing a try; an outage waits up to 10 hours without
// costing a try; 5 real failures and it gives up; a YouTube upload whose outcome is unknown is never retried.
// Off unless LIVE=yes: until then it rehearses (everything except media_publish and the YouTube upload).
// The timer is one Durable Object alarm (the account's 5 free cron triggers are all in use), set before any work.
const API = "https://graph.facebook.com/v26.0";
const TOKEN_URL = "https://oauth2.googleapis.com/token";
const YT_INIT = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status";
export const PLATFORMS = ["instagram_reel", "instagram_carousel", "youtube"];
export const MAX_ATTEMPTS = 5;
const MIN = 60e3, HOUR = 60 * MIN;
export const WAIT_FOR_MEDIA = 2 * HOUR, WAIT_FOR_OUTAGE = 10 * HOUR, PREPARE_LIMIT = 10 * MIN;
export const POLL = 30e3, RETRY = 10 * MIN, KEEP_DAYS = 14;
export const CHECK_AT = 4 * 60;                       // 04:00 UTC = 09:30 IST: did today's queue arrive?
const OPEN = ["queued", "preparing", "publishing", "failed"];
const ist = (t) => new Date(t + 5.5 * HOUR).toISOString().slice(0, 10);
export const safe = (s) => String(s ?? "").replace(/https?:\/\/\S+|[\w-]{24,}/g, "...").slice(0, 160);

export class Outage extends Error {}
// Meta's "try again later" codes (1, 2, 4, 17, 341, -1), any 5xx, or no answer at all: not the post's fault
const outageCode = (status, code) => status >= 500 || [1, 2, 4, 17, 341, -1].includes(code);

export async function meta(env, f, method, path, params = {}) {
  const p = new URLSearchParams(params), url = `${API}/${path}`;
  const init = { method, headers: { Authorization: `Bearer ${env.INSTAGRAM_TOKEN}` } };
  if (method === "POST") init.body = p;
  let r, d;
  try { r = await f(method === "POST" ? url : `${url}?${p}`, init); d = await r.json(); }
  catch { throw new Outage(`${path.split("/").pop()}: no answer`); }
  if (!r.ok || d.error) {
    const msg = `${path.split("/").pop()}: HTTP ${r.status} (Meta ${d.error?.code}) ${safe(d.error?.message)}`;
    throw outageCode(r.status, d.error?.code) ? new Outage(msg) : new Error(msg);
  }
  return d;
}

// The recent Instagram post with this caption (first 100 letters, as fma/instagram.find_posted), or null
export async function findPosted(env, f, caption) {
  const want = caption.trim().slice(0, 100);
  const page = (await meta(env, f, "GET", `${env.INSTAGRAM_ID}/media`, { fields: "id,caption,permalink", limit: "15" })).data || [];
  const m = page.find((x) => (x.caption || "").trim().slice(0, 100) === want);
  return m ? { id: m.id, permalink: m.permalink ?? null } : null;
}

async function head(f, url) {
  try { return (await f(url, { method: "HEAD" })).status; } catch { return 0; }
}

// Make the Instagram container. Reels carry the AI label; if Meta refuses the label (not an outage), once without it.
async function container(env, f, it) {
  const ig = env.INSTAGRAM_ID;
  if (it.platform === "instagram_carousel") {
    const kids = [];
    for (const image_url of it.images) kids.push((await meta(env, f, "POST", `${ig}/media`, { image_url, is_carousel_item: "true" })).id);
    return (await meta(env, f, "POST", `${ig}/media`, { media_type: "CAROUSEL", children: kids.join(","), caption: it.caption })).id;
  }
  const look = it.cover && (await head(f, it.cover)) === 200 ? { cover_url: it.cover } : { thumb_offset: "3500" };
  const base = { media_type: "REELS", video_url: it.video, caption: it.caption, share_to_feed: "true", ...look };
  try {
    return (await meta(env, f, "POST", `${ig}/media`, { ...base, ...(it.ai_label === false ? {} : { is_ai_generated: "true" }) })).id;
  } catch (e) {
    if (e instanceof Outage || it.ai_label === false) throw e;
    return (await meta(env, f, "POST", `${ig}/media`, base)).id;
  }
}

// One step for one Instagram item. Returns the item's new state (never throws for the post's own faults).
export async function stepInstagram(env, f, it, now) {
  const live = env.LIVE === "yes";
  if (it.status === "queued" || it.status === "failed") {
    const found = await findPosted(env, f, it.caption);
    if (found) return { ...it, status: "posted", media_id: found.id, posted_url: found.permalink, note: "already on Instagram" };
    if (it.platform === "instagram_reel") {
      const s = await head(f, it.video);
      if (s !== 200) {
        if (now < Date.parse(it.slot) + WAIT_FOR_MEDIA) return { ...it, error: `video not on the site yet (HTTP ${s})` };
        throw new Error(`video not on the site (HTTP ${s})`);
      }
    }
    return { ...it, status: "preparing", container: await container(env, f, it), prepared_at: now, error: null };
  }
  if (it.status === "preparing") {
    const s = (await meta(env, f, "GET", it.container, { fields: "status_code" })).status_code;
    if (s === "ERROR" || s === "EXPIRED") throw new Error(`Instagram could not prepare the media (${s})`);
    if (s !== "FINISHED") {
      if (now - it.prepared_at > PREPARE_LIMIT) throw new Error("Instagram was still preparing after 10 minutes");
      return it;
    }
    if (!live) return { ...it, status: "rehearsed", note: "ready; not published (LIVE is not yes)" };
    return { ...it, status: "publishing" };          // saved before the publish call: see the "publishing" branch
  }
  if (it.status === "publishing") {
    // Reached only with the state saved, so a crash between here and the record is caught by the caption check.
    const found = await findPosted(env, f, it.caption);
    if (found) return { ...it, status: "posted", media_id: found.id, posted_url: found.permalink };
    if (!live) return { ...it, status: "rehearsed" };
    // Always the same container: Meta publishes a container once, so a retry can't make a second post.
    const { id } = await meta(env, f, "POST", `${env.INSTAGRAM_ID}/media_publish`, { creation_id: it.container });
    let link = null;
    try { link = (await meta(env, f, "GET", id, { fields: "permalink" })).permalink ?? null; } catch { /* live anyway */ }
    return { ...it, status: "posted", media_id: id, posted_url: link, error: null };
  }
  return it;
}

async function googleToken(env, f) {
  const r = await f(TOKEN_URL, { method: "POST", body: new URLSearchParams({
    client_id: env.YOUTUBE_CLIENT_ID, client_secret: env.YOUTUBE_CLIENT_SECRET,
    refresh_token: env.YOUTUBE_REFRESH_TOKEN, grant_type: "refresh_token" }) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || !d.access_token) throw (r.status >= 500 ? new Outage("token: HTTP " + r.status) : new Error(`token: HTTP ${r.status} ${safe(d.error)}`));
  return d.access_token;
}

// YouTube: everything before the bytes go may be retried; once the upload starts, an unclear end is "unknown" and is
// left for a person (the upload-only token can't list videos, so a retry could make a second Short: 9 Nov 2026).
export async function stepYouTube(env, f, it, now) {
  if (!["queued", "failed"].includes(it.status)) return it;
  const s = await head(f, it.video);
  if (s !== 200) {
    if (now < Date.parse(it.slot) + WAIT_FOR_MEDIA) return { ...it, error: `video not on the site yet (HTTP ${s})` };
    throw new Error(`video not on the site (HTTP ${s})`);
  }
  const access = await googleToken(env, f);
  if (env.LIVE !== "yes") return { ...it, status: "rehearsed", note: "video and sign-in fine; not uploaded (LIVE is not yes)" };
  const status = { privacyStatus: "public", selfDeclaredMadeForKids: false, containsSyntheticMedia: true };
  let where;
  for (const st of [status, { ...status, containsSyntheticMedia: undefined }]) {
    const r = await f(YT_INIT, { method: "POST", headers: { Authorization: `Bearer ${access}`, "Content-Type": "application/json; charset=UTF-8",
      "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": String(it.bytes) },
      body: JSON.stringify({ snippet: { title: it.title, description: it.description, tags: it.tags || [], categoryId: "28", defaultLanguage: "en" }, status: st }) });
    if (r.ok && (where = r.headers.get("Location"))) break;
    if (r.status >= 500) throw new Outage(`upload start: HTTP ${r.status}`);
    if (!(r.status === 400 && st === status)) throw new Error(`upload start: HTTP ${r.status}`);
  }
  if (!where) throw new Error("upload start: no address");
  return { ...it, status: "uploading", upload: where };   // saved, then sendYouTube runs
}

export async function sendYouTube(env, f, it) {
  const access = await googleToken(env, f);
  try {
    const v = await f(it.video);
    if (!v.ok || !v.body) return { ...it, status: "failed", error: `video fetch: HTTP ${v.status}` };
    let body = v.body;
    if (typeof FixedLengthStream === "function") { const s = new FixedLengthStream(it.bytes); v.body.pipeTo(s.writable); body = s.readable; }
    const r = await f(it.upload, { method: "PUT", headers: { Authorization: `Bearer ${access}`, "Content-Type": "video/mp4" }, body });
    if (r.status === 200 || r.status === 201) {
      const d = await r.json();
      return { ...it, status: "posted", posted_url: `https://www.youtube.com/shorts/${d.id}`, media_id: d.id, error: null };
    }
    return { ...it, status: "unknown", error: `upload: HTTP ${r.status}: check the channel before retrying` };
  } catch (e) {
    return { ...it, status: "unknown", error: `upload outcome unknown (${safe(e.message)}): check the channel before retrying` };
  }
}

// What a failure does to an item: an outage within 10 hours of the slot costs no try; 5 tries and it gives up.
export function failed(it, e, now) {
  if (e instanceof Outage && now < Date.parse(it.slot) + WAIT_FOR_OUTAGE)
    return { ...it, outages: (it.outages || 0) + 1, error: safe(e.message) };
  const attempts = (it.attempts || 0) + 1;
  const back = it.status === "publishing" ? "publishing" : "failed";      // never a new container after a publish try
  return { ...it, attempts, status: attempts >= MAX_ATTEMPTS ? "gave_up" : back, error: safe(e.message) };
}

// The queue the laptop sends: checked, then merged so nothing already decided (posted, held...) is reset.
export function checkItem(x) {
  const ok = x && typeof x.id === "string" && /^\d{4}-\d{2}-\d{2}-[\w-]+$/.test(x.id) && PLATFORMS.includes(x.platform)
    && !Number.isNaN(Date.parse(x.slot)) && typeof x.caption === "string" && x.caption.trim().length > 0
    && (x.platform === "instagram_carousel" ? Array.isArray(x.images) && x.images.length >= 2 && x.images.length <= 10 && x.images.every((u) => /^https:\/\//.test(u))
                                            : /^https:\/\/\S+\.mp4$/.test(x.video || ""))
    && (x.platform !== "youtube" || (Number.isInteger(x.bytes) && x.bytes > 0 && typeof x.title === "string" && x.title.length > 0));
  return !!ok;
}
const FIELDS = ["id", "platform", "slot", "caption", "video", "cover", "images", "bytes", "title", "description", "tags", "ai_label"];
export function merge(old, x) {
  const fresh = Object.fromEntries(FIELDS.filter((k) => x[k] !== undefined).map((k) => [k, x[k]]));
  if (!old) return { ...fresh, status: "queued", attempts: 0, outages: 0 };
  return old.status === "queued" ? { ...old, ...fresh } : old;            // only a waiting item takes new text
}

// The next alarm: soon while Instagram prepares something, at the next slot, a retry, or the daily queue check
export function nextAlarm(items, now) {
  const t = [];
  const d0 = Math.floor(now / 86400e3) * 86400e3;
  t.push(d0 + CHECK_AT * MIN > now ? d0 + CHECK_AT * MIN : d0 + 86400e3 + CHECK_AT * MIN);
  for (const it of items) {
    if (it.status === "preparing" || it.status === "publishing" || it.status === "uploading") t.push(now + POLL);
    else if (it.status === "queued") t.push(Math.max(Date.parse(it.slot), now + (it.error || it.outages ? RETRY : 0)));
    else if (it.status === "failed") t.push(now + RETRY);
  }
  return Math.max(now + 5e3, Math.min(...t));
}

async function all(st) { return [...(await st.list({ prefix: "item:" })).values()]; }

// Equal-time comparison, so the key can't be guessed a letter at a time
function same(a, b) {
  const x = new TextEncoder().encode(String(a)), y = new TextEncoder().encode(String(b));
  let d = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) d |= (x[i] || 0) ^ (y[i] || 0);
  return d === 0;
}
export const allowed = (req, env) =>
  !!env.QUEUE_KEY && env.QUEUE_KEY.length >= 32 && same(req.headers.get("Authorization") || "", `Bearer ${env.QUEUE_KEY}`);

export class Clock {
  constructor(state, env, f = (...a) => fetch(...a)) { this.state = state; this.env = env; this.f = f; }
  // Cloudflare calls alarm() with an info object ({ retryCount, isRetry }), never a time. Taking it as `now` (with a
  // default that never applied) is what stopped the India page's timer on 23 Dec 2026; tests drive tick(now).
  async alarm() { return this.tick(Date.now()); }
  async tick(now) {
    const st = this.state.storage;
    await st.setAlarm(now + RETRY);                     // first, so a crash below can't stop the clock
    const log = [];
    for (const it of (await all(st)).sort((a, b) => a.slot.localeCompare(b.slot))) {
      if (!OPEN.includes(it.status) && it.status !== "uploading") continue;
      if (Date.parse(it.slot) > now) continue;
      // a failed item, or one waiting on its video or an outage, is tried again only every RETRY, not every 30 s poll
      if ((it.status === "failed" || (it.status === "queued" && (it.error || it.outages))) && it.tried && now - it.tried < RETRY - 1e3) continue;
      let out;
      try {
        if (it.status === "uploading") out = await sendYouTube(this.env, this.f, it);
        else if (it.platform === "youtube") {
          out = await stepYouTube(this.env, this.f, it, now);
          if (out.status === "uploading") { await st.put(`item:${it.id}`, out); out = await sendYouTube(this.env, this.f, out); }
        } else out = await stepInstagram(this.env, this.f, it, now);
      } catch (e) { out = failed(it, e, now); }
      out.updated = new Date(now).toISOString();
      out.tried = now;
      await st.put(`item:${it.id}`, out);
      if (out.status !== it.status || out.error !== it.error) log.push(`${it.id} ${it.status}->${out.status}${out.error ? ` (${out.error})` : ""}`);
    }
    // 09:30 IST: no queue for today means the laptop didn't render: say so on /status
    const m = (now % 86400e3) / MIN;
    if (m >= CHECK_AT && m < CHECK_AT + 60) {
      const today = ist(now), items = await all(st);
      await st.put("alert", items.some((i) => ist(Date.parse(i.slot)) === today) ? null : `${today}: no queue from the laptop by 09:30 IST`);
    }
    for (const it of await all(st))                                       // forget old days
      if (Date.parse(it.slot) < now - KEEP_DAYS * 86400e3) await st.delete(`item:${it.id}`);
    await st.setAlarm(nextAlarm(await all(st), now));
    if (log.length) await st.put("last", `${new Date(now).toISOString()} ${log.join("; ")}`);
    return log;
  }
  async fetch(req) {
    const st = this.state.storage, path = new URL(req.url).pathname;
    if (path === "/queue") {
      let body;
      try { body = await req.json(); } catch { return new Response("not JSON\n", { status: 400 }); }
      const items = Array.isArray(body?.items) ? body.items : [];
      const bad = items.filter((x) => !checkItem(x)).map((x) => x?.id ?? "?");
      if (!items.length || bad.length) return new Response(`refused: ${bad.join(", ") || "no items"}\n`, { status: 400 });
      for (const x of items) await st.put(`item:${x.id}`, merge(await st.get(`item:${x.id}`), x));
      await st.setAlarm(nextAlarm(await all(st), Date.now()));
      return new Response(`queued ${items.length}\n`);
    }
    if (path === "/hold") {                             // a person's stop for one item, before it posts
      const { id } = await req.json().catch(() => ({}));
      const it = id && (await st.get(`item:${id}`));
      if (!it) return new Response("no such item\n", { status: 404 });
      if (!["queued", "failed"].includes(it.status)) return new Response(`too late: ${it.status}\n`, { status: 409 });
      await st.put(`item:${id}`, { ...it, status: "held" });
      return new Response("held\n");
    }
    let at = await st.getAlarm();                       // /status: posts nothing, starts the clock if stopped
    if (!at) await st.setAlarm(at = nextAlarm(await all(st), Date.now()));
    const rows = (await all(st)).sort((a, b) => a.slot.localeCompare(b.slot)).slice(-12)
      .map((i) => `${i.id} ${i.platform} ${i.slot} ${i.status}${i.error ? ` (${i.error})` : ""}`);
    return new Response(`${this.env.LIVE === "yes" ? "LIVE" : "rehearsal (LIVE is not yes)"}
alarm ${new Date(at).toISOString()}
alert ${(await st.get("alert")) || "none"}
last ${(await st.get("last")) || "none yet"}
${rows.join("\n")}
`, { headers: { "Cache-Control": "no-store" } });
  }
}

export default {
  async fetch(req, env) {
    const path = new URL(req.url).pathname;
    const ok = (path === "/status" && req.method === "GET")
      || (["/queue", "/hold"].includes(path) && req.method === "POST" && allowed(req, env));
    if (!ok) return new Response("not found", { status: 404 });          // a wrong key looks like no page at all
    return env.CLOCK.get(env.CLOCK.idFromName("clock")).fetch(req);
  },
};
