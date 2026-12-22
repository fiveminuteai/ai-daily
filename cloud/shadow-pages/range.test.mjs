import test from "node:test";
import assert from "node:assert/strict";
import { parseRange, slice, answer } from "./lib/range.mjs";
import { onRequest } from "./functions/share/[[path]].js";

const SIZE = 1000;
const FILE = new Uint8Array(SIZE).map((_, i) => i % 251);
// the asset as Pages serves it: the whole file, in uneven chunks
function asset(bytes = FILE, chunk = 97) {
  const body = new ReadableStream({ start(c) { for (let i = 0; i < bytes.length; i += chunk) c.enqueue(bytes.slice(i, i + chunk)); c.close(); } });
  return new Response(body, { headers: { "Content-Type": "video/mp4", "Content-Length": String(bytes.length), "X-Robots-Tag": "noindex, nofollow" } });
}
const req = (range, method = "GET") => new Request("https://x/share/2026-12-22/reels/01.mp4", { method, headers: range ? { Range: range } : {} });
const bytes = async (r) => new Uint8Array(await r.arrayBuffer());

test("parse: first, middle, last, open-ended, past the end, bad", () => {
  assert.deepEqual(parseRange("bytes=0-99", SIZE), { start: 0, end: 99 });
  assert.deepEqual(parseRange("bytes=500-599", SIZE), { start: 500, end: 599 });
  assert.deepEqual(parseRange("bytes=-100", SIZE), { start: 900, end: 999 });
  assert.deepEqual(parseRange("bytes=900-", SIZE), { start: 900, end: 999 });
  assert.deepEqual(parseRange("bytes=990-5000", SIZE), { start: 990, end: 999 });    // clipped to the file
  assert.deepEqual(parseRange("bytes=-5000", SIZE), { start: 0, end: 999 });
  assert.equal(parseRange("bytes=1000-", SIZE), "unsatisfiable");
  assert.equal(parseRange("bytes=-0", SIZE), "unsatisfiable");
  for (const h of ["bytes=5-1", "bytes=-", "items=0-1", "bytes=0-1,5-9", "", "bytes=a-b"]) assert.equal(parseRange(h, SIZE), null, h);
});

for (const [name, range, start, end] of [["first", "bytes=0-99", 0, 99], ["middle", "bytes=500-599", 500, 599],
  ["last", "bytes=-100", 900, 999], ["open-ended", "bytes=900-", 900, 999], ["one byte", "bytes=0-0", 0, 0], ["all", "bytes=0-", 0, 999]]) {
  test(`206 ${name}: right bytes, Content-Range and Content-Length`, async () => {
    const r = answer(req(range), asset());
    assert.equal(r.status, 206);
    assert.equal(r.headers.get("Content-Range"), `bytes ${start}-${end}/${SIZE}`);
    assert.equal(r.headers.get("Content-Length"), String(end - start + 1));
    assert.equal(r.headers.get("Accept-Ranges"), "bytes");
    assert.equal(r.headers.get("Content-Type"), "video/mp4");
    assert.equal(r.headers.get("X-Robots-Tag"), "noindex, nofollow");
    assert.deepEqual(await bytes(r), FILE.slice(start, end + 1));
  });
}

test("416 past the end, with the size", async () => {
  const r = answer(req("bytes=5000-"), asset());
  assert.equal(r.status, 416); assert.equal(r.headers.get("Content-Range"), `bytes */${SIZE}`);
});

test("no Range, or an unusable one: the whole file, 200, saying ranges are accepted", async () => {
  for (const h of [undefined, "bytes=0-1,5-9"]) {
    const r = answer(req(h), asset());
    assert.equal(r.status, 200); assert.equal(r.headers.get("Accept-Ranges"), "bytes");
    assert.equal(r.headers.get("Content-Length"), String(SIZE)); assert.deepEqual(await bytes(r), FILE);
  }
});

test("HEAD: headers only", async () => {
  const r = answer(req("bytes=0-9", "HEAD"), asset());
  assert.equal(r.status, 206); assert.equal(r.headers.get("Content-Length"), "10"); assert.equal((await bytes(r)).length, 0);
});

test("a chunk boundary inside the range, any chunk size", async () => {
  for (const chunk of [1, 7, 100, 999, 1000, 4096]) {
    const r = answer(req("bytes=123-876"), asset(FILE, chunk));
    assert.deepEqual(await bytes(r), FILE.slice(123, 877), `chunk ${chunk}`);
  }
});

test("slice stops reading once past the end", async () => {
  let pulled = 0;
  const body = new ReadableStream({ pull(c) { pulled++; c.enqueue(new Uint8Array(10)); if (pulled > 1000) c.close(); } });
  await new Response(slice(body, 0, 25)).arrayBuffer();
  assert.ok(pulled <= 5, `read ${pulled} chunks`);
});

test("a missing video stays a 404; a page passes straight through", async () => {
  const env = { ASSETS: { fetch: async (r) => (new URL(r.url).pathname.endsWith(".mp4") ? new Response("no", { status: 404 }) : new Response("page")) } };
  assert.equal((await onRequest({ request: req("bytes=0-9"), env })).status, 404);
  const p = await onRequest({ request: new Request("https://x/share/2026-12-22/"), env });
  assert.equal(await p.text(), "page");
  assert.equal((await onRequest({ request: new Request("https://x/share/a.mp4", { method: "POST" }), env })).status, 405);
});

test("the asset is always fetched whole (no Range passed on), so Content-Range is right", async () => {
  let seen;
  const env = { ASSETS: { fetch: async (r) => { seen = r.headers.get("Range"); return asset(); } } };
  const r = await onRequest({ request: req("bytes=10-19"), env });
  assert.equal(seen, null); assert.equal(r.status, 206); assert.deepEqual(await bytes(r), FILE.slice(10, 20));
});

test("Pages sends no Content-Length: the size comes from sizes.json", async () => {
  const bare = () => { const r = asset(); const h = new Headers(r.headers); h.delete("Content-Length"); return new Response(r.body, { headers: h }); };
  const env = { ASSETS: { fetch: async (r) => (new URL(r.url).pathname === "/share/sizes.json"
    ? new Response(JSON.stringify({ "/share/2026-12-22/reels/01.mp4": SIZE })) : bare()) } };
  const r = await onRequest({ request: req("bytes=-100"), env });
  assert.equal(r.status, 206); assert.equal(r.headers.get("Content-Range"), `bytes 900-999/${SIZE}`);
  assert.deepEqual(await bytes(r), FILE.slice(900));
  const none = { ASSETS: { fetch: async (r) => (new URL(r.url).pathname === "/share/sizes.json" ? new Response("no", { status: 404 }) : bare()) } };
  const w = await onRequest({ request: req("bytes=0-9"), env: none });
  assert.equal(w.status, 200, "no size known: the whole file, never a wrong Content-Range");
});
