// Only the Reel videos come here (_routes.json includes /share/*.mp4): pages stay plain static files, which are free
// and unlimited, while each Function call counts against the Workers free 100,000 requests a day.
import { answer } from "../../lib/range.mjs";

export async function onRequest({ request, env }) {
  if (!["GET", "HEAD"].includes(request.method)) return new Response("method not allowed", { status: 405 });
  const url = new URL(request.url);
  if (!url.pathname.endsWith(".mp4")) return env.ASSETS.fetch(request);
  const asset = await env.ASSETS.fetch(new Request(url.toString(), { method: "GET" }));   // the whole file, no Range
  let sizes = {};
  try { sizes = await (await env.ASSETS.fetch(new Request(new URL("/share/sizes.json", url).toString()))).json(); } catch { /* none */ }
  return answer(request, asset, sizes[decodeURIComponent(url.pathname)]);
}
