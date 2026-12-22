// Byte ranges for the Reels (22 Dec 2026): Cloudflare Pages answers a Range request with the whole file (200), and
// iPhone Safari won't play a video unless the server answers 206 with the part asked for. GitHub Pages does this.

// "bytes=a-b" | "bytes=a-" | "bytes=-n" against a file of `size` bytes:
//   {start, end} to send, "unsatisfiable" (416), or null (no usable single range: send the whole file, RFC 9110)
export function parseRange(header, size) {
  const m = /^bytes=(\d*)-(\d*)$/.exec(String(header || "").trim());
  if (!m || (m[1] === "" && m[2] === "")) return null;              // also multi-range "a-b,c-d": whole file
  if (m[1] === "") {                                                // the last n bytes
    const n = Number(m[2]);
    if (n === 0) return "unsatisfiable";
    return { start: Math.max(0, size - n), end: size - 1 };
  }
  const start = Number(m[1]), end = m[2] === "" ? size - 1 : Number(m[2]);
  if (start >= size) return "unsatisfiable";                        // before the order check: "bytes=size-" too
  if (end < start) return null;
  return { start, end: Math.min(end, size - 1) };
}

// Pass only bytes start..end of a stream through, without holding the file in memory.
export function slice(body, start, end) {
  let at = 0;
  const reader = body.getReader();
  return new ReadableStream({
    async pull(ctl) {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) { ctl.close(); return; }
        const from = at, to = at + value.byteLength;                // this chunk covers [from, to)
        at = to;
        if (to <= start) continue;
        const a = Math.max(start, from) - from, b = Math.min(end + 1, to) - from;
        if (b > a) ctl.enqueue(value.subarray(a, b));
        if (to > end) { ctl.close(); reader.cancel().catch(() => {}); }
        return;
      }
    },
    cancel(r) { return reader.cancel(r); },
  });
}

const KEEP = ["Content-Type", "Cache-Control", "ETag", "Last-Modified", "X-Robots-Tag", "X-Content-Type-Options"];

// The answer for one video request, given the asset as Pages serves it (full file). Pages' asset server sends no
// Content-Length to a Function (seen 22 Dec 2026), so the size comes from /share/sizes.json, written at build.
export function answer(req, asset, known) {
  const size = Number(asset.headers.get("Content-Length") || known);
  const h = new Headers();
  for (const k of KEEP) if (asset.headers.get(k)) h.set(k, asset.headers.get(k));
  h.set("Accept-Ranges", "bytes");
  h.set("X-Range-Fn", "1");
  if (!asset.ok || !Number.isFinite(size) || size <= 0) return asset;
  const r = req.headers.get("Range") ? parseRange(req.headers.get("Range"), size) : null;
  if (r === "unsatisfiable") {
    h.set("Content-Range", `bytes */${size}`);
    asset.body?.cancel();
    return new Response(null, { status: 416, headers: h });
  }
  if (!r) {
    h.set("Content-Length", String(size));
    return new Response(req.method === "HEAD" ? null : asset.body, { status: 200, headers: h });
  }
  h.set("Content-Range", `bytes ${r.start}-${r.end}/${size}`);
  h.set("Content-Length", String(r.end - r.start + 1));
  if (req.method === "HEAD") { asset.body?.cancel(); return new Response(null, { status: 206, headers: h }); }
  let part = slice(asset.body, r.start, r.end);
  if (typeof FixedLengthStream === "function") {      // Workers: keeps Content-Length on a streamed body (Safari)
    const fixed = new FixedLengthStream(r.end - r.start + 1);
    part.pipeTo(fixed.writable).catch(() => {});
    part = fixed.readable;
  }
  return new Response(part, { status: 206, headers: h });
}
