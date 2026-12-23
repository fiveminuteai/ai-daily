import test from "node:test";
import assert from "node:assert/strict";
import worker, { Clock, nextAlarm, checkItem, merge, failed, Outage, MAX_ATTEMPTS, POLL, RETRY } from "./worker.mjs";

const SLOT = "2026-12-23T04:30:00Z";                         // 10:00 IST
const T = Date.parse(SLOT);
const REEL = { id: "2026-12-23-reel-1", platform: "instagram_reel", slot: SLOT, caption: "Reel one caption",
               video: "https://fiveminuteai.net/share/2026-12-23/reels/01.mp4", cover: "https://fiveminuteai.net/share/2026-12-23/reels/01.jpg" };
const SHORT = { id: "2026-12-23-youtube", platform: "youtube", slot: SLOT, caption: "Short caption", title: "A title", description: "d",
                video: "https://fiveminuteai.net/share/2026-12-23/reels/01.mp4", bytes: 10 };

function storage() {
  const m = new Map(); let alarm = null;
  return { m, get alarm() { return alarm; },
    get: async (k) => structuredClone(m.get(k)), put: async (k, v) => { m.set(k, structuredClone(v)); },
    delete: async (k) => m.delete(k), list: async ({ prefix }) => new Map([...m].filter(([k]) => k.startsWith(prefix))),
    getAlarm: async () => alarm, setAlarm: async (t) => { alarm = t; } };
}

// A fake Instagram + YouTube + site. `posted` is what is on the Instagram account.
function world({ live = "yes", status = ["FINISHED"], video = 200, posted = [], metaFail = null, upload = 201, uploadThrows = false, init = 200 } = {}) {
  const calls = [], st = storage();
  let polls = 0;
  const js = (d, s = 200, h = {}) => new Response(JSON.stringify(d), { status: s, headers: h });
  const f = async (url, o = {}) => {
    url = String(url); const method = o.method || "GET"; calls.push([method, url, o.body instanceof URLSearchParams ? String(o.body) : ""]);
    if (method === "HEAD") return new Response(null, { status: video });
    if (url.includes("graph.facebook.com")) {
      if (metaFail) { const r = metaFail(url, method); if (r) return r; }
      if (url.includes("/media?")) return js({ data: posted });
      if (url.endsWith("/media_publish")) { const id = `M${calls.length}`; posted.unshift({ id, caption: world.caption(calls), permalink: `https://instagram.com/p/${id}` }); return js({ id }); }
      if (url.endsWith("/media")) return js({ id: `C${calls.length}` });
      if (url.includes("fields=status_code")) return js({ status_code: status[Math.min(polls++, status.length - 1)] });
      if (url.includes("fields=permalink")) return js({ permalink: "https://instagram.com/p/x" });
    }
    if (url.includes("oauth2.googleapis.com")) return js({ access_token: "ACCESS" });
    if (url.includes("uploadType=resumable")) return init === 200 ? js({}, 200, { Location: "https://upload.example/session1" }) : js({}, init);
    if (url.startsWith("https://upload.example")) { if (uploadThrows) throw new Error("connection reset"); return js({ id: "YT1" }, upload); }
    if (method === "GET" && url.endsWith(".mp4")) return new Response("0123456789", { status: 200 });
    throw new Error("unexpected " + url);
  };
  const env = { LIVE: live, INSTAGRAM_ID: "1", INSTAGRAM_TOKEN: "IGSECRET", YOUTUBE_CLIENT_ID: "a", YOUTUBE_CLIENT_SECRET: "YTSECRET",
                YOUTUBE_REFRESH_TOKEN: "REFRESH", QUEUE_KEY: "k".repeat(40) };
  const clock = new Clock({ storage: st }, env, f);
  const pubs = () => calls.filter((c) => c[1].endsWith("/media_publish")).length;
  const creates = () => calls.filter((c) => c[0] === "POST" && c[1].endsWith("/1/media")).length;
  const uploads = () => calls.filter((c) => c[1].startsWith("https://upload.example")).length;
  const queue = async (...items) => { for (const x of items) await st.put(`item:${x.id}`, merge(undefined, x)); };
  const item = async (id) => st.get(`item:${id}`);
  return { calls, st, env, clock, pubs, creates, uploads, queue, item, posted };
}
world.caption = (calls) => { const c = calls.findLast((c) => c[0] === "POST" && c[1].endsWith("/1/media")); return new URLSearchParams(c?.[2] || "").get("caption"); };

test("a Reel: create at its slot, check until ready, mark publishing, then publish once", async () => {
  const w = world({ status: ["IN_PROGRESS", "FINISHED"] });
  await w.queue(REEL);
  await w.clock.tick(T);                                   assert.equal((await w.item(REEL.id)).status, "preparing");
  assert.equal(w.st.alarm, T + POLL);
  await w.clock.tick(T + POLL);                            assert.equal((await w.item(REEL.id)).status, "preparing");
  await w.clock.tick(T + 2 * POLL);                        assert.equal((await w.item(REEL.id)).status, "publishing");
  assert.equal(w.pubs(), 0, "nothing is published in the same step that records 'publishing'");
  await w.clock.tick(T + 3 * POLL);                        assert.equal((await w.item(REEL.id)).status, "posted");
  assert.equal(w.pubs(), 1);
  for (let k = 4; k < 30; k++) await w.clock.tick(T + k * POLL);
  assert.equal(w.pubs(), 1, "later alarms never publish again");
  const c = w.calls.find((c) => c[1].endsWith("/1/media"))[2];
  assert.match(c, /is_ai_generated=true/); assert.match(c, /cover_url=/);
  assert.ok(w.calls.every((c) => !(c[1] + c[2]).includes("IGSECRET")), "the token is never in a URL or body");
});

test("not before its slot", async () => {
  const w = world(); await w.queue(REEL);
  await w.clock.tick(T - 60e3); assert.equal(w.calls.length, 0); assert.equal(w.st.alarm, T);
});

test("already on Instagram before we start (a lost record): recorded, never posted again", async () => {
  const w = world({ posted: [{ id: "OLD", caption: REEL.caption, permalink: "https://instagram.com/p/OLD" }] });
  await w.queue(REEL); await w.clock.tick(T);
  const it = await w.item(REEL.id);
  assert.equal(it.status, "posted"); assert.equal(it.media_id, "OLD"); assert.equal(w.creates(), 0); assert.equal(w.pubs(), 0);
});

test("crash after publish, before the record (state left at 'publishing'): the caption check stops a second post", async () => {
  const w = world({ posted: [{ id: "P1", caption: REEL.caption }] });
  await w.st.put(`item:${REEL.id}`, { ...merge(undefined, REEL), status: "publishing", container: "C9" });
  await w.clock.tick(T + 60e3);
  assert.equal((await w.item(REEL.id)).status, "posted"); assert.equal(w.pubs(), 0);
});

test("'publishing' and Instagram doesn't list it yet: publish the SAME container, never a new one", async () => {
  const w = world();
  await w.st.put(`item:${REEL.id}`, { ...merge(undefined, REEL), status: "publishing", container: "C9" });
  await w.clock.tick(T + 60e3);
  assert.equal(w.creates(), 0);
  assert.match(w.calls.find((c) => c[1].endsWith("/media_publish"))[2], /creation_id=C9/);
});

test("a publish that fails stays 'publishing' (no new container), and stops after 5 tries", async () => {
  const w = world({ metaFail: (u) => (u.endsWith("/media_publish") ? new Response(JSON.stringify({ error: { code: 100, message: "bad" } }), { status: 400 }) : null) });
  await w.st.put(`item:${REEL.id}`, { ...merge(undefined, REEL), status: "publishing", container: "C9" });
  for (let k = 0; k < 10; k++) await w.clock.tick(T + k * RETRY);
  const it = await w.item(REEL.id);
  assert.equal(it.status, "gave_up"); assert.equal(it.attempts, MAX_ATTEMPTS); assert.equal(w.creates(), 0);
});

test("someone posts it while Instagram prepares: found before publishing, not posted twice", async () => {
  const w = world({ status: ["IN_PROGRESS", "FINISHED"] });
  await w.queue(REEL);
  await w.clock.tick(T); await w.clock.tick(T + POLL); await w.clock.tick(T + 2 * POLL);   // -> publishing
  w.posted.unshift({ id: "HAND", caption: REEL.caption });                                     // Pavan, by hand
  await w.clock.tick(T + 3 * POLL);
  assert.equal((await w.item(REEL.id)).media_id, "HAND"); assert.equal(w.pubs(), 0);
});

test("rehearsal (LIVE not yes): prepares the Reel, never publishes, never uploads", async () => {
  const w = world({ live: "no" });
  await w.queue(REEL, SHORT);
  for (let k = 0; k < 8; k++) await w.clock.tick(T + k * POLL);
  assert.equal((await w.item(REEL.id)).status, "rehearsed"); assert.equal((await w.item(SHORT.id)).status, "rehearsed");
  assert.equal(w.pubs(), 0); assert.equal(w.uploads(), 0);
  assert.ok(!w.calls.some((c) => c[1].includes("uploadType=resumable")));
});

test("video not on the site yet: waits 2 hours without costing a try, polled every 10 minutes, not every 30 s", async () => {
  const w = world({ video: 404, status: ["IN_PROGRESS"] });
  await w.queue(REEL, { ...REEL, id: "2026-12-23-reel-2", caption: "two", video: REEL.video.replace("01", "02") });
  await w.st.put("item:2026-12-23-reel-2", { ...(await w.item("2026-12-23-reel-2")), status: "preparing", container: "C1", prepared_at: T });
  for (let k = 0; k < 22; k++) await w.clock.tick(T + k * POLL);                 // 10.5 minutes of 30 s polls
  const heads = w.calls.filter((c) => c[0] === "HEAD" && c[1] === REEL.video).length;
  assert.equal(heads, 2, "checked at the slot and once 10 minutes later");
  assert.equal((await w.item(REEL.id)).attempts, 0);
});

test("after 2 hours a missing video counts, and 5 failures give up", async () => {
  const w = world({ video: 404 }); await w.queue(REEL);
  for (let k = 0; k < 30; k++) await w.clock.tick(T + 2 * 3600e3 + k * RETRY);
  const it = await w.item(REEL.id); assert.equal(it.status, "gave_up"); assert.equal(w.creates(), 0);
});

test("an Instagram outage costs no try for 10 hours (14 Dec 2026), then counts", async () => {
  const down = () => new Response(JSON.stringify({ error: { code: 2, message: "Service temporarily unavailable" } }), { status: 500 });
  const w = world({ metaFail: down }); await w.queue(REEL);
  for (let k = 0; k < 50; k++) await w.clock.tick(T + k * RETRY);               // about 8 hours
  let it = await w.item(REEL.id); assert.equal(it.attempts, 0); assert.ok(it.outages > 10); assert.equal(it.status, "queued");
  assert.equal(failed(it, new Outage("x"), T + 11 * 3600e3).attempts, 1);
});

test("Meta refusing the AI label: made once more without it", async () => {
  const w = world({ metaFail: (u, m) => (m === "POST" && u.endsWith("/1/media") && w.creates() === 1 ? new Response(JSON.stringify({ error: { code: 100 } }), { status: 400 }) : null) });
  await w.queue(REEL); await w.clock.tick(T);
  assert.equal(w.creates(), 2); assert.equal((await w.item(REEL.id)).status, "preparing");
});

test("YouTube Short: one resumable upload, posted", async () => {
  const w = world(); await w.queue(SHORT); await w.clock.tick(T);
  const it = await w.item(SHORT.id);
  assert.equal(it.status, "posted"); assert.equal(it.posted_url, "https://www.youtube.com/shorts/YT1"); assert.equal(w.uploads(), 1);
  await w.clock.tick(T + RETRY); assert.equal(w.uploads(), 1);
});

test("YouTube upload cut off mid-way: 'unknown', never retried by itself", async () => {
  const w = world({ uploadThrows: true }); await w.queue(SHORT);
  for (let k = 0; k < 10; k++) await w.clock.tick(T + k * RETRY);
  const it = await w.item(SHORT.id); assert.equal(it.status, "unknown"); assert.equal(w.uploads(), 1);
});

test("YouTube refusing before any bytes: a normal retry, not unknown", async () => {
  const w = world({ init: 403 }); await w.queue(SHORT); await w.clock.tick(T);
  const it = await w.item(SHORT.id); assert.equal(it.status, "failed"); assert.equal(it.attempts, 1); assert.equal(w.uploads(), 0);
});

test("a new queue from the laptop never resets a posted or held item, but updates a waiting one", () => {
  const posted = { ...merge(undefined, REEL), status: "posted", media_id: "M" };
  assert.deepEqual(merge(posted, { ...REEL, caption: "changed" }), posted);
  assert.equal(merge({ ...posted, status: "held" }, REEL).status, "held");
  assert.equal(merge(merge(undefined, REEL), { ...REEL, caption: "new" }).caption, "new");
});

test("queue checks: bad items are refused", () => {
  assert.ok(checkItem(REEL)); assert.ok(checkItem(SHORT));
  assert.ok(!checkItem({ ...REEL, video: "http://x/a.mp4" }));
  assert.ok(!checkItem({ ...REEL, caption: " " }));
  assert.ok(!checkItem({ ...SHORT, bytes: 0 }));
  assert.ok(!checkItem({ ...REEL, platform: "x" }));
  assert.ok(checkItem({ id: "2026-12-23-instagram", platform: "instagram_carousel", slot: SLOT, caption: "c", images: ["https://a/1.jpg", "https://a/2.jpg"] }));
});

test("a carousel: children, then the carousel, then publish", async () => {
  const w = world();
  const C = { id: "2026-12-23-instagram", platform: "instagram_carousel", slot: SLOT, caption: "carousel", images: ["https://a/1.jpg", "https://a/2.jpg", "https://a/3.jpg"] };
  await w.queue(C); for (let k = 0; k < 4; k++) await w.clock.tick(T + k * POLL);
  assert.equal(w.creates(), 4); assert.equal(w.pubs(), 1); assert.equal((await w.item(C.id)).status, "posted");
});

test("the alarm is set before any work, so a crash can't stop the clock", async () => {
  const w = world(); await w.queue(REEL);
  w.st.list = async () => { throw new Error("storage down"); };
  await assert.rejects(w.clock.tick(T)); assert.equal(w.st.alarm, T + RETRY);
});

test("09:30 IST: no queue for today raises the alert on /status; a queue clears it", async () => {
  const w = world(); const at = Date.parse("2026-12-24T04:00:00Z");
  await w.clock.tick(at); assert.match(await w.st.get("alert"), /no queue from the laptop/);
  await w.queue({ ...REEL, id: "2026-12-24-reel-1", slot: "2026-12-24T04:30:00Z" });
  await w.clock.tick(at + 60e3); assert.equal(await w.st.get("alert"), null);
});

test("next alarm: polls while preparing, else the next slot, else the daily check", () => {
  const now = T - 600e3;                             // 04:20 UTC, after the daily check
  assert.equal(nextAlarm([{ status: "queued", slot: SLOT }], now), T);
  assert.equal(nextAlarm([{ status: "preparing", slot: SLOT }], now), now + POLL);
  assert.equal(nextAlarm([], Date.parse("2026-12-23T05:00:00Z")), Date.parse("2026-12-24T04:00:00Z"));
});

test("doors: /status open, /queue and /hold need the key, a wrong key is 'not found'", async () => {
  const w = world(); const calls = [];
  const env = { ...w.env, CLOCK: { idFromName: () => "id", get: () => ({ fetch: async (r) => { calls.push(new URL(r.url).pathname); return new Response("ok"); } }) } };
  const R = (p, m = "GET", key) => new Request(`https://w${p}`, { method: m, headers: key ? { Authorization: `Bearer ${key}` } : {} });
  assert.equal((await worker.fetch(R("/status"), env)).status, 200);
  assert.equal((await worker.fetch(R("/queue", "POST"), env)).status, 404);
  assert.equal((await worker.fetch(R("/queue", "POST", "k".repeat(39) + "x"), env)).status, 404);
  assert.equal((await worker.fetch(R("/queue", "POST", "k".repeat(40)), env)).status, 200);
  assert.equal((await worker.fetch(R("/anything"), env)).status, 404);
  assert.deepEqual(calls, ["/status", "/queue"]);
});

test("/queue refuses a bad batch whole; /hold stops a waiting item but not a posted one", async () => {
  const w = world();
  const post = (p, body) => w.clock.fetch(new Request(`https://w${p}`, { method: "POST", body: JSON.stringify(body) }));
  assert.equal((await post("/queue", { items: [REEL, { ...REEL, id: "bad" }] })).status, 400);
  assert.equal(await w.item(REEL.id), undefined);
  assert.equal((await post("/queue", { items: [REEL, SHORT] })).status, 200);
  assert.equal((await post("/hold", { id: REEL.id })).status, 200); assert.equal((await w.item(REEL.id)).status, "held");
  await w.clock.tick(T); assert.equal(w.creates(), 0);
  await w.st.put(`item:${SHORT.id}`, { ...(await w.item(SHORT.id)), status: "posted" });
  assert.equal((await post("/hold", { id: SHORT.id })).status, 409);
});

test("YouTube answering an error after the bytes were sent: 'unknown', never retried by itself", async () => {
  const w = world({ upload: 503 }); await w.queue(SHORT);
  for (let k = 0; k < 5; k++) await w.clock.tick(T + k * RETRY);
  const it = await w.item(SHORT.id); assert.equal(it.status, "unknown"); assert.equal(w.uploads(), 1);
});

test("the timer survives the info object Cloudflare passes to alarm()", async () => {
  // 23 Dec 2026: alarm(now = Date.now()) got { retryCount, isRetry } as `now`, so no item was ever due and the next
  // alarm was set to NaN. The India page missed its post that way.
  const w = world();
  const due = { ...REEL, id: "due-now", slot: new Date(Date.now() - 60e3).toISOString() };
  await w.queue(due);
  await w.clock.alarm({ retryCount: 0, isRetry: false });
  assert.ok(Number.isFinite(w.st.alarm) && w.st.alarm > Date.now(), `next alarm: ${w.st.alarm}`);
  assert.equal((await w.item("due-now")).status, "preparing");
});
