// Home picture: "The Prism". Today's story comes in from the left as one white beam, passes through the
// pipeline (the glass, its 8 steps lit along the base) and splits into one coloured ray per post, each
// flying to the place it is posted. Rays are drawn from real state: solid with light flowing = out,
// dashed = booked, gold = waits for your yes, broken red = did not arrive. Planets grow with real audience.
(function () {
  const TAU = Math.PI * 2;
  const COL = { reel: "#ffb86b", carousel: "#ff8fb1", short: "#b69cff", x: "#5fd8c8", linkedin: "#7fb2ff", site: "#e8ecff" };
  const PCOL = { youtube: "#b69cff", instagram: "#ff8fb1", site: "#9fd3ff", x: "#5fd8c8", linkedin: "#7fb2ff" };
  const ORDER = ["youtube", "instagram", "site", "x", "linkedin"];
  const STEP = { ok: "#bfeaff", running: "#ffb86b", failed: "#ff6b6b", bad: "#ff6b6b", warn: "#ffd36b" };
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  let box = null, cv = null, ctx = null, labels = null, model = null, raf = 0, last = 0, t0 = performance.now();
  let W = 0, H = 0, dpr = 1, vertical = false, tilt = 0, tiltGoal = 0, geo = null;
  const glow = {};
  const stars = Array.from({ length: 90 }, (_, i) => [((i * 7919) % 997) / 997, ((i * 104729) % 991) / 991, 0.4 + ((i * 31) % 10) / 12, i * 1.7]);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // flow coordinates: u runs with the light, v across it; vertical (phone) layouts transpose them
  const P = (u, v) => (vertical ? [v, u] : [u, v]);
  const rot = (p, c, a) => { const s = Math.sin(a), k = Math.cos(a), du = p[0] - c[0], dv = p[1] - c[1]; return [c[0] + du * k - dv * s, c[1] + du * s + dv * k]; };
  const lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  const bez = (a, b, c, d, t) => { const m = 1 - t; return [m * m * m * a[0] + 3 * m * m * t * b[0] + 3 * m * t * t * c[0] + t * t * t * d[0], m * m * m * a[1] + 3 * m * m * t * b[1] + 3 * m * t * t * c[1] + t * t * t * d[1]]; };

  function layout() {
    const r = box.getBoundingClientRect();
    W = Math.max(300, r.width); H = Math.max(300, r.height); dpr = Math.min(2, devicePixelRatio || 1);
    vertical = W < 860;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    geom();
    place();
  }

  function geom() {
    if (!model) return;
    const L = vertical ? H : W, X = vertical ? W : H;
    const planets = ORDER.filter((k) => k === "site" || model.rays.some((r) => r.planet === k));
    let pc, s, pl, start;
    if (vertical) {
      s = Math.min(X * 0.2, 78); pc = [L * 0.27, X / 2 - 20];
      start = [0, X / 2 - 50];
      pl = planets.map((k, i) => [L * 0.83, X * (i + 0.5) / planets.length]);
    } else {
      const top = 70, bot = H - 104, mid = (top + bot) / 2 + 14;
      s = Math.min((bot - top) * 0.2, 128); pc = [L * 0.41, mid];
      start = [0, mid + (bot - top) * 0.16];
      const span = Math.min((bot - top) * 0.78, 150 * planets.length), n = planets.length;
      pl = planets.map((k, i) => [L * 0.7, n === 1 ? mid : mid - span / 2 + span * i / (n - 1)]);
    }
    const a = tilt;
    const A = rot([pc[0], pc[1] - s], pc, a), B = rot([pc[0] - 0.87 * s, pc[1] + 0.5 * s], pc, a), C = rot([pc[0] + 0.87 * s, pc[1] + 0.5 * s], pc, a);
    const E = lerp(A, B, 0.55);
    const rays = [...model.rays].sort((p, q) => planets.indexOf(p.planet) - planets.indexOf(q.planet) || p.h - q.h);
    const out = rays.map((ray, i) => {
      const Xp = lerp(A, C, 0.22 + 0.56 * (i + 0.5) / rays.length);
      const end = pl[planets.indexOf(ray.planet)];
      const d = Math.hypot(end[0] - Xp[0], end[1] - Xp[1]);
      const dir = [(Xp[0] - E[0]), (Xp[1] - E[1])], dl = Math.hypot(dir[0], dir[1]) || 1;
      const c1 = [Xp[0] + dir[0] / dl * d * 0.38, Xp[1] + dir[1] / dl * d * 0.38];
      const c2 = [end[0] - d * 0.34, end[1]];
      const pts = []; for (let k = 0; k <= 28; k++) pts.push(bez(Xp, c1, c2, end, k / 28));
      return { ray, X: Xp, pts };
    });
    const aud = (k) => model.planets[k]?.aud;
    geo = { A, B, C, E, start, s, pc, out,
            planets: planets.map((k, i) => ({ key: k, at: pl[i], r: 9 + 5.5 * Math.log10(1 + (aud(k) || 0)) * (vertical ? 0.75 : 1) })) };
  }

  // ---------- HTML labels: planets with their posts, the pipeline caption ----------
  function place() {
    if (!geo || !labels) return;
    const html = geo.planets.map((p) => {
      const [x, y] = P(p.at[0], p.at[1]);
      const info = model.planets[p.key] || {}, mine = geo.out.filter((o) => o.ray.planet === p.key).map((o) => o.ray);
      const outN = mine.filter((r) => r.status === "posted").length;
      const chips = mine.map((r) => `<li><a class="ray s-${esc(r.status)}" href="${esc(r.href)}"${/^https?:/.test(r.href) ? ' target="_blank" rel="noopener noreferrer"' : ""}><i style="--c:${COL[r.kind]}"></i><b>${esc(r.label)}</b>${r.time ? `<span>${esc(r.time)}</span>` : ""}<em>${esc(r.word)}</em></a></li>`).join("");
      return `<div class="planet" data-side="${vertical ? "c" : "r"}" style="--x:${x}px;--y:${y}px;--r:${p.r}px;--c:${PCOL[p.key]}">
        <a class="pl-name" href="${esc(info.href || "#stats")}"><b>${esc(info.name || p.key)}</b><small>${esc(info.note || "")}</small></a>
        ${vertical ? `<span class="pl-n">${mine.length ? `${outN} of ${mine.length} out` : ""}</span>` : `<ul>${chips}</ul>`}</div>`;
    }).join("");
    const pb = vertical ? P(geo.pc[0], geo.pc[1] + geo.s * 0.5 + 14) : P(geo.pc[0], geo.pc[1] + geo.s * 0.5 + 26);
    const st = model.stages, run = st.find((s) => s.status === "running"), bad = st.find((s) => ["failed", "bad"].includes(s.status));
    const done = st.filter((s) => s.status === "ok").length;
    const cap = run ? `${run.name} is running · step ${st.indexOf(run) + 1} of ${st.length}` : bad ? `Stopped at ${bad.name}` : done === st.length ? `Pipeline: all ${st.length} steps done` : `Pipeline: ${done} of ${st.length} steps done`;
    labels.innerHTML = html + `<a class="prism-cap${vertical ? " cap-side" : ""}${run ? " cap-run" : bad ? " cap-bad" : ""}" href="#today" data-jump="pipeline" style="--x:${pb[0]}px;--y:${pb[1]}px">${esc(cap)}</a>`;
  }

  // ---------- drawing ----------
  function line(pts, w, color, alpha, dash) {
    ctx.save(); ctx.globalAlpha = alpha; ctx.strokeStyle = color; ctx.lineWidth = w; ctx.lineCap = "round"; if (dash) ctx.setLineDash(dash);
    ctx.beginPath(); pts.forEach((p, i) => { const [x, y] = P(p[0], p[1]); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }); ctx.stroke(); ctx.restore();
  }
  function dot(p, r, color, alpha) { const [x, y] = P(p[0], p[1]); ctx.globalAlpha = alpha; ctx.fillStyle = color; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); ctx.globalAlpha = 1; }
  function along(pts, t) { t = Math.min(0.9999, Math.max(0, t)); const f = t * (pts.length - 1), i = Math.min(pts.length - 2, Math.floor(f)); return lerp(pts[i], pts[i + 1], f - i); }

  function draw(now) {
    const T = Math.max(0, (now - t0) / 1000), still = reduce.matches;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    if (!geo) return;
    stars.forEach(([sx, sy, r, ph]) => { ctx.globalAlpha = 0.25 + (still ? 0.2 : 0.2 * Math.sin(T * 0.8 + ph)); ctx.fillStyle = "#dfe6ff"; ctx.fillRect(sx * W, sy * H, r, r); });
    ctx.globalAlpha = 1;
    const { A, B, C, E, start, out } = geo, st = model.stages;
    const running = st.some((s) => s.status === "running"), stopped = st.some((s) => ["failed", "bad"].includes(s.status));
    const story = model.story;

    // incoming white beam, with today's headline riding it
    const inPts = [start, E];
    line(inPts, 10, "#ffffff", story ? 0.05 : 0.02);
    line(inPts, 2, "#ffffff", story ? 0.75 : 0.18);
    if (story && !still) for (let k = 0; k < 7; k++) dot(along(inPts, ((T * 0.18) + k / 7) % 1), 1.8, "#fff", 0.9);
    if (!vertical) {
      const [sx, sy] = P(start[0], start[1]), [ex, ey] = P(E[0], E[1]), ang = Math.atan2(ey - sy, ex - sx);
      const len = Math.hypot(ex - sx, ey - sy) - 40, text = story ? `${story}   ·   ` : "No story yet today   ·   ";
      ctx.save(); ctx.translate(sx, sy); ctx.rotate(ang); ctx.beginPath(); ctx.rect(20, -40, len, 40); ctx.clip();
      ctx.font = "italic 400 16px 'Sitka Text','Sitka',Georgia,serif"; ctx.fillStyle = story ? "rgba(236,240,255,.78)" : "rgba(236,240,255,.3)";
      const tw = ctx.measureText(text).width, off = still ? 0 : (T * 22) % tw;
      for (let x = 20 - off; x < len + 20; x += tw) ctx.fillText(text, x, -10);
      ctx.restore();
    }

    // dispersion inside the glass: white splits into each ray's colour
    out.forEach((o) => line([E, o.X], 1.4, COL[o.ray.kind], stopped ? 0.12 : 0.55));

    // the glass
    const pts = [A, B, C].map((p) => P(p[0], p[1]));
    ctx.save(); ctx.beginPath(); ctx.moveTo(...pts[0]); ctx.lineTo(...pts[1]); ctx.lineTo(...pts[2]); ctx.closePath();
    const g = ctx.createLinearGradient(pts[1][0], pts[1][1], pts[0][0], pts[0][1]);
    const pulse = running && !still ? 0.06 * (1 + Math.sin(T * 3)) : 0;
    g.addColorStop(0, `rgba(160,180,255,${0.07 + pulse})`); g.addColorStop(1, `rgba(255,255,255,${0.16 + pulse})`);
    ctx.fillStyle = g; ctx.fill();
    ctx.strokeStyle = running ? "rgba(255,200,140,.85)" : stopped ? "rgba(255,120,120,.8)" : "rgba(235,240,255,.7)"; ctx.lineWidth = 1.6; ctx.stroke();
    ctx.restore();
    line([lerp(A, B, 0.12), lerp(A, B, 0.88)], 1, "#ffffff", 0.35);

    // the 8 pipeline steps along the base
    st.forEach((s, i) => {
      const a = lerp(B, C, (i + 0.15) / st.length), b = lerp(B, C, (i + 0.85) / st.length);
      const c = STEP[s.status] || "#3a3f70";
      const al = s.status === "running" ? (still ? 1 : 0.55 + 0.45 * Math.sin(T * 5)) : STEP[s.status] ? 0.95 : 0.6;
      line([a, b], 4, c, al);
    });

    // rays out to the planets
    out.forEach((o, i) => {
      const r = o.ray, c = COL[r.kind], p = o.pts;
      if (r.status === "posted") {
        line(p, 7, c, 0.1); line(p, 2, c, 0.92);
        if (!still) for (let k = 0; k < 4; k++) {
          const t = ((T * 0.22) + k / 4 + i * 0.13) % 1;
          dot(along(p, t), 2.2, "#fff", 0.95);
          if (t > 0.97) glow[r.planet] = 1;
        }
      } else if (r.status === "pending") {
        line(p, 1.6, "#ffd36b", still ? 0.9 : 0.65 + 0.3 * Math.sin(T * 2.4), [3, 7]);
      } else if (r.status === "approved" || r.status === "running") {
        line(p, 1.3, c, 0.5, [4, 9]);
      } else if (r.status === "overdue" || r.status === "failed") {
        const cut = p.slice(0, 15);
        line(cut, 2, "#ff6b6b", 0.9);
        const e = cut[cut.length - 1], [x, y] = P(e[0], e[1]);
        ctx.save(); ctx.strokeStyle = "#ff6b6b"; ctx.lineWidth = 2; ctx.beginPath();
        ctx.moveTo(x - 6, y - 6); ctx.lineTo(x + 6, y + 6); ctx.moveTo(x + 6, y - 6); ctx.lineTo(x - 6, y + 6); ctx.stroke(); ctx.restore();
        line(p.slice(15), 1, "#ff6b6b", 0.15, [2, 8]);
      } else {
        line(p, 1, "#9aa0d0", 0.18, [1, 7]);
      }
    });

    // planets
    geo.planets.forEach((pl) => {
      const [x, y] = P(pl.at[0], pl.at[1]), c = PCOL[pl.key], r = pl.r, gl = glow[pl.key] || 0;
      const halo = ctx.createRadialGradient(x, y, r * 0.6, x, y, r * (2.6 + gl * 1.4));
      halo.addColorStop(0, c + "55"); halo.addColorStop(1, c + "00");
      ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(x, y, r * (2.6 + gl * 1.4), 0, TAU); ctx.fill();
      const body = ctx.createRadialGradient(x - r * 0.4, y - r * 0.4, r * 0.1, x, y, r);
      body.addColorStop(0, "#ffffff"); body.addColorStop(0.35, c); body.addColorStop(1, "#1a1c48");
      ctx.fillStyle = body; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
      ctx.strokeStyle = c + "66"; ctx.lineWidth = 1; ctx.beginPath(); ctx.ellipse(x, y, r * 1.7, r * 0.5, -0.35, 0, TAU); ctx.stroke();
      glow[pl.key] = Math.max(0, gl - 0.04);
    });
  }

  function frame(now) {
    raf = 0;
    if (!box || !box.isConnected) return;
    const flowing = model && (model.rays.some((r) => ["posted", "pending"].includes(r.status)) || model.stages.some((s) => s.status === "running"));
    const gap = reduce.matches ? Infinity : flowing ? 1000 / 30 : 500;
    if (Math.abs(tiltGoal - tilt) > 0.0005) { tilt += (tiltGoal - tilt) * 0.08; geom(); }
    if (now - last >= gap || !last) { last = now; draw(now); }
    if (!document.hidden && !reduce.matches) raf = requestAnimationFrame(frame);
  }
  const kick = () => { if (!raf && box) raf = requestAnimationFrame(frame); };

  function onMove(e) {
    if (!box || reduce.matches) return;
    const r = box.getBoundingClientRect(), k = vertical ? (e.clientY - r.top) / r.height : (e.clientX - r.left) / r.width;
    tiltGoal = (Math.max(0, Math.min(1, k)) - 0.5) * 0.12;
    kick();
  }

  let ro = null;
  window.Prism = {
    set(m) { model = m; if (box) { geom(); place(); last = 0; kick(); } },
    mount(el) {
      box = el; cv = el.querySelector("canvas"); ctx = cv.getContext("2d"); labels = el.querySelector(".prism-labels");
      ro?.disconnect(); ro = new ResizeObserver(() => { layout(); last = 0; kick(); }); ro.observe(el);
      el.addEventListener("pointermove", onMove);
      layout(); last = 0; t0 = performance.now(); draw(t0); kick();
    },
    hide() { ro?.disconnect(); ro = null; box = null; if (raf) cancelAnimationFrame(raf); raf = 0; },
  };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { last = 0; kick(); } });
  reduce.addEventListener?.("change", () => { last = 0; if (box) draw(performance.now()); kick(); });
})();
