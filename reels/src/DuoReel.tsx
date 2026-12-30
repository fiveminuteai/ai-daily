// A Five Minute AI duo Reel, drawn by Remotion (6 Nov 2026). Python (fma/duo_reel.py) does everything that matters
// for correctness: the script, its fact-checks, the voices, music and timing; it writes the audio and a timeline,
// and this file only draws the pictures from them. If a render fails, Python draws the Reel itself.
import React, {useEffect, useState} from 'react';
import {AbsoluteFill, Audio, continueRender, delayRender, Img, interpolate, spring, staticFile, useCurrentFrame,
        useVideoConfig, Easing} from 'remotion';
import {Doubt, Rex, Spark, Vis} from './Characters';
import {Thing} from './Things';
import {CommentDrop} from './CommentDrop';
import {IMPACT_S, ImpactFrame} from './ImpactFrame';

// Rhubarb's mouth shapes (fma/lipsync.py) as mouth geometry: how open, how wide, teeth showing, tongue up
const SHAPES: Record<string, Vis> = {
  A: {open: 0.04, wide: 0.9, teeth: 0, tongue: 0}, B: {open: 0.22, wide: 1.0, teeth: 1, tongue: 0},
  C: {open: 0.45, wide: 1.05, teeth: 0.5, tongue: 0}, D: {open: 0.85, wide: 1.15, teeth: 0.3, tongue: 1},
  E: {open: 0.5, wide: 0.72, teeth: 0, tongue: 0}, F: {open: 0.28, wide: 0.48, teeth: 0, tongue: 0},
  G: {open: 0.18, wide: 0.95, teeth: 1, tongue: 0}, H: {open: 0.42, wide: 0.95, teeth: 0.3, tongue: 1},
  X: {open: 0.06, wide: 0.85, teeth: 0, tongue: 0},
};

const shapeAt = (cues: any[] | undefined, t: number): Vis | null => {
  if (!cues || !cues.length) return null;
  let k = -1;
  for (let i = 0; i < cues.length; i++) { if (cues[i][0] <= t) k = i; else break; }
  if (k < 0 || t > cues[k][1] + 0.05) return SHAPES.X;
  const cur = SHAPES[cues[k][2]] ?? SHAPES.X;
  const prev = k > 0 && cues[k - 1][1] >= cues[k][0] - 0.02 ? SHAPES[cues[k - 1][2]] ?? SHAPES.X : SHAPES.X;
  const m = Math.min(1, (t - cues[k][0]) / 0.06);              // ease from the last shape over about two frames
  const mix = (a: number, b: number) => a + (b - a) * m;
  return {open: mix(prev.open, cur.open), wide: mix(prev.wide, cur.wide), teeth: mix(prev.teeth, cur.teeth), tongue: mix(prev.tongue, cur.tongue)};
};

export type Timeline = any;

export const INK = '#F6F2FF', YELLOW = '#FFD65A', MUTED = '#A8A2C8', NIGHT = '#120E2A';
const HI: Record<string, string> = {spark: YELLOW, doubt: '#A0B2FF', rex: '#98D88C'};
const TAG: Record<string, string> = {spark: 'SPARK', doubt: 'DOUBT', rex: 'REX'};
const WASH = ['#FF7860', '#40D6C4', '#946EFF', '#FFB347'];

type Line = any;

export const useFonts = () => {
  const [handle] = useState(() => delayRender('fonts'));
  useEffect(() => {
    const faces = [new FontFace('Bricolage', `url(${staticFile('Bricolage.ttf')})`, {weight: '200 800'}),
                   new FontFace('Inter', `url(${staticFile('Inter.ttf')})`, {weight: '100 900'})];
    Promise.all(faces.map((f) => f.load())).then((fs) => { fs.forEach((f) => (document.fonts as any).add(f)); continueRender(handle); });
  }, [handle]);
};

const rnd = (i: number) => { const x = Math.sin(i * 12.9898) * 43758.5453; return x - Math.floor(x); };

export const Background: React.FC<{t: number; i: number; since: number}> = ({t, i, since}) => {
  const k = Math.min(1, since / 0.8);
  const a = WASH[(i + 3) % 4], b = WASH[i % 4];
  return (
    <AbsoluteFill style={{background: `linear-gradient(180deg, ${NIGHT} 0%, #1E1438 55%, #2A1240 100%)`}}>
      {[{c: a, o: 1 - k}, {c: b, o: k}].map((w, n) => (
        <AbsoluteFill key={n} style={{opacity: w.o * 0.55,
          background: `radial-gradient(circle at ${50 + 18 * Math.sin(t * 0.25)}% ${42 + 8 * Math.cos(t * 0.2)}%, ${w.c}55 0%, transparent 55%)`}} />
      ))}
      {Array.from({length: 46}, (_, d) => {
        const depth = 0.3 + rnd(d) * 0.7;
        const y = ((rnd(d + 99) * 2000 - t * 18 * depth) % 2000 + 2000) % 2000 - 40;
        const x = rnd(d + 7) * 1080 + Math.sin(t * 0.5 + d) * 12;
        const s = 4 + depth * 16;
        return <div key={d} style={{position: 'absolute', left: x, top: y, width: s, height: s, borderRadius: '50%',
          background: WASH[d % 4], opacity: 0.08 + 0.22 * depth, filter: `blur(${(1 - depth) * 6}px)`}} />;
      })}
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 45%, transparent 55%, rgba(0,0,0,0.45) 100%)'}} />
    </AbsoluteFill>
  );
};

const Caption: React.FC<{line: Line; lt: number; fps: number}> = ({line, lt, fps}) => {
  const groups = line.groups;
  let g = 0;
  groups.forEach((grp, k) => { if (grp[0].t <= lt + 0.05) g = k; });
  const words = groups[g];
  const cur = words.reduce((acc, w, k) => (w.t <= lt ? k : acc), -1);
  return (
    <div style={{display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: '6px 14px', padding: '0 110px 0 90px'}}>
      {words.map((w, k) => {
        const shown = lt >= w.t - 0.06;
        const s = shown ? spring({frame: Math.max(0, (lt - w.t + 0.06) * fps), fps, config: {damping: 11, stiffness: 180}}) : 0;
        const on = k === cur;
        // 15 Nov 2026: a word that carries a number stays lit after it is said (one accent colour, numbers only)
        const lit = !on && w.n && shown;
        return (
          <span key={k} style={{fontFamily: 'Bricolage', fontWeight: 800, fontSize: 92, lineHeight: 1.15, color: on ? NIGHT : lit ? YELLOW : INK,
            padding: '0 14px', borderRadius: 18, background: on ? HI[line.who] : 'transparent',
            transform: `translateY(${(1 - s) * 8}px) scale(${0.92 + 0.08 * s})`, opacity: 0.38 + 0.62 * s,
            textShadow: on ? 'none' : '0 4px 18px rgba(0,0,0,0.45)', display: 'inline-block'}}>{w.w}</span>
        );
      })}
    </div>
  );
};

const Logo: React.FC<{p: number; sweep: number}> = ({p, sweep}) => {
  const r = 120, c = 2 * Math.PI * r;
  const a = (-90 + 60 * sweep) * Math.PI / 180;
  const ex = 150 + 100 * Math.cos(a), ey = 150 + 100 * Math.sin(a);
  return (
    <svg width={300} height={300} viewBox="0 0 300 300" style={{transform: `scale(${0.7 + 0.3 * p}) rotate(${(1 - p) * -40}deg)`, opacity: p}}>
      <circle cx="150" cy="150" r={r} fill="none" stroke="#FF7A3C" strokeWidth="26" strokeLinecap="round"
              strokeDasharray={c} strokeDashoffset={c * (1 - p)} transform="rotate(-90 150 150)" />
      {sweep > 0 && <path d={`M150 150 L150 50 A100 100 0 0 1 ${ex.toFixed(1)} ${ey.toFixed(1)} Z`} fill="#FF7A3C" />}
    </svg>
  );
};

const CONFETTI = ['#FFD65A', '#FF8460', '#40D6C4', '#946EFF', '#FAFAFF'];

const Confetti: React.FC<{since: number; flop: number | null}> = ({since, flop}) => (
  <AbsoluteFill>
    {Array.from({length: 110}, (_, k) => {
      const ang = -Math.PI * (0.08 + 0.84 * rnd(k + 3));
      const sp = 900 + 1200 * rnd(k + 11);
      const e = (1 - Math.exp(-3.2 * since)) / 3.2;
      let x = 540 + Math.cos(ang) * sp * e + 40 * Math.sin(since * 3 + k);
      let y = 900 + Math.sin(ang) * sp * e + (110 + 100 * rnd(k)) * since;
      let o = Math.min(1, since / 0.08);
      if (flop !== null) { y += 900 * flop * flop; o *= Math.max(0, 1 - flop / 0.9); }
      const w = 8 + 18 * Math.abs(Math.sin(since * 5 + k));
      return o > 0 && y < 1920 ? <div key={k} style={{position: 'absolute', left: x - w / 2, top: y - 9, width: w, height: 18,
        background: CONFETTI[k % 5], opacity: o, transform: `rotate(${since * 200 + k * 37}deg)`}} /> : null;
    })}
  </AbsoluteFill>
);

const Panel: React.FC<{text: string; p: number; fade: number; t: number}> = ({text, p, fade, t}) => {
  const s = Math.min(1, p);
  const flick = p < 0.35 ? (Math.sin(t * 90) > 0 ? 1 : 0.35) : 1;     // switches on with a flicker
  return (
    <div style={{position: 'absolute', top: 470, width: '100%', display: 'flex', justifyContent: 'center', opacity: fade * flick}}>
      <div style={{padding: '18px 56px', borderRadius: 26, border: '4px solid #40D6C4', background: 'rgba(20,28,60,0.72)',
        boxShadow: '0 0 40px rgba(64,214,196,0.45), inset 0 0 30px rgba(64,214,196,0.18)',
        transform: `scaleY(${0.2 + 0.8 * s}) translateY(${(1 - s) * 40}px)`}}>
        <span style={{fontFamily: 'Bricolage', fontWeight: 800, fontSize: text.length > 8 ? 120 : 190, color: '#FFD65A',
          textShadow: '0 0 24px rgba(255,214,90,0.55)'}}>{text}</span>
      </div>
    </div>
  );
};

// YouTube's own cut (7 Dec 2026): the channel's name there differs from Instagram's
const HANDLE = {instagram: 'fiveminute_ai', youtube: 'five_minute_ai'};

export const DuoReel: React.FC<{timeline: Timeline; audio: string}> = ({timeline, audio}) => {
  useFonts();
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const lines = timeline.lines;
  const yt = timeline.platform === 'youtube';
  let i = 0;
  lines.forEach((ln, k) => { if (ln.start <= t) i = k; });
  const line = lines[i];
  const lt = t - line.start;
  const guest = timeline.guest;
  const cardFrom = lines.find((ln) => ln.card)?.start ?? timeline.seconds + 1;
  const onCard = t >= cardFrom;
  const keyThing = (timeline.thing || null) as {kind: string; at: number} | null;
  const cp = onCard ? interpolate(t - cardFrom, [0, 0.7], [0, 1], {extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic)}) : 0;
  const lastStory = Math.max(...lines.map((ln, k) => (ln.card ? -1 : k)));
  const facing = onCard || i >= lastStory;
  const pop = spring({frame: Math.max(0, lt * fps), fps, config: {damping: 9, stiffness: 140}});

  // the camera eases toward whoever is talking, and pushes in slowly
  const solo = guest === 'solo';   // 8 Nov 2026: Spark reports alone
  const focus = facing || solo ? 0 : line.who === 'spark' ? -1 : 1;
  const pan = spring({frame: Math.max(0, lt * fps), fps, config: {damping: 20, stiffness: 60}});
  const camX = -focus * 40 * pan;
  // 15 Nov 2026: a punch-in on every new line (snaps in, eases back) on top of the slow push, so the picture changes
  // every few seconds at uneven intervals instead of drifting. Measured before: one big change about every 5 s.
  // Snap and tail (after motionmaxxing, Apache-2.0): the push is at its full size on the first frame of the line and
  // lands over about half a second, so it reads as a cut, not a drift. The hook's own line gets none: its card slams.
  const punch = onCard || i === 0 ? 0 : 0.05 * Math.exp(-lt / 0.45);
  const zoom = 1.04 + 0.025 * Math.min(1, lt / 3) + punch;
  // The kick: on the hook's first frame and on each punchline's last word the picture shakes for 7 frames, the
  // offset flipping sign every frame and dying away (after mromidev/claude-animated-shorts, MIT).
  let kick = 0;
  for (const at of (timeline.kicks as number[] | undefined) ?? []) {
    const n = frame - Math.round(at * fps);
    if (n >= 0 && n < 7) kick += (n % 2 ? -1 : 1) * Math.pow(1 - n / 7, 1.5);
  }
  const kickX = 14 * kick, kickR = 0.23 * kick;
  // a white flash as the hook line ends, three frames, to mark the turn into the story
  const flashAt = timeline.hookCard ? (timeline.hookUntil ?? 3.2) : -1;
  // one frame up, five down, and never bright: a soft blink of light, not a strobe
  const fl = (t - flashAt) * fps;
  const flash = flashAt > 0 && fl >= 0 && fl < 6 ? 0.32 * (fl < 1 ? 1 : 1 - (fl - 1) / 5) : 0;

  const mouthAt = (who: string) => { const m = (timeline.mouth as any)[who] as number[]; return m[Math.min(m.length - 1, frame)] ?? 0; };
  const sweat = lines.find((ln) => ln.tags.includes('sweat'));
  const sweatT = sweat && t >= sweat.start ? t - sweat.start : 0;

  const char = (who: string) => {
    const talking = who === line.who;
    const isSpark = who === 'spark';
    const base = {x: solo ? 540 : isSpark ? 330 : 790, y: isSpark ? 1110 : 1100, size: solo ? 440 : isSpark ? 400 : 330};
    const y = base.y + 230 * cp, size = base.size * (1 - 0.3 * cp);
    const s = talking ? 1 + 0.07 * pop : 0.95;
    // A "take" on every change of speaker (15 Nov 2026, after huashu-motion's settle, MIT): the one who starts
    // talking squashes and springs back from the feet, volume kept; the one listening recoils a little on each kick.
    // Before this the characters only bobbed and talked.
    const settle = (dt: number, amp: number, freq: number, decay: number) => dt <= 0 ? 0 : amp * Math.sin(2 * Math.PI * freq * dt) / Math.exp(decay * dt);
    const sq = talking && !onCard ? 1 + settle(lt, -0.07, 3.5, 9) : 1;
    const recoil = talking ? 0 : kick;
    const look = facing || solo ? 0 : isSpark ? 1 : -1;
    // two sine waves of unrelated periods, a different phase each: the two never bob in step
    const ph = isSpark ? 0 : 1.7, period = isSpark ? 2.9 : 3.7;
    const bob = 6 * (0.75 * Math.sin(2 * Math.PI * t / period + ph) + 0.25 * Math.sin(2 * Math.PI * t / (period * 0.53) + ph * 1.7));
    const vis = shapeAt((timeline.visemes || {})[who], t);
    const props = {t, mouth: mouthAt(who), talking, look, pop: talking ? 1 - pop : 0, vis};
    return (
      <div key={who} style={{position: 'absolute', left: base.x - size / 2, top: y - size + bob, width: size, height: size * 1.05,
        transform: `translateX(${(isSpark ? -1 : 1) * 10 * recoil}px) rotate(${(isSpark ? -1 : 1) * 2.2 * recoil}deg) scale(${s / sq}, ${s * sq})`,
        transformOrigin: '50% 100%', opacity: talking || onCard ? 1 : 0.92,
        filter: talking || onCard ? 'none' : 'brightness(0.94)'}}>
        {isSpark ? <Spark {...props} sweat={sweatT} /> : guest === 'rex' ? <Rex {...props} /> : <Doubt {...props} />}
      </div>
    );
  };

  const order = solo ? ['spark'] : line.who === 'spark' ? [guest, 'spark'] : ['spark', guest];

  // the number panel: the figure Spark is saying rises in as it is said, and switches off when Spark moves on to a
  // line without one (an old number under a new fact misleads); while the guest reacts it stays up
  // 11 Dec 2026, Pavan: the money number "is not coming at right timing". The hook's number waited for the hook card
  // to clear, so "$1" hit a second or more after it was said. Now it lands on the word, like every other number.
  const at0 = lines[0].fig ? lines[0].start + (lines[0].figAt ?? 0) - 0.25 : 0;
  let panel: {text: string; at: number} | null = lines[0].fig && t >= at0 ? {text: lines[0].fig, at: at0} : null;
  let off: number | null = null;
  for (let k = 0; k <= i; k++) {
    const ln = lines[k];
    if (ln.card) { if (panel && off === null) off = ln.start; continue; }
    if (ln.fig && k > 0) { const at = ln.start + ln.figAt - 0.25; if (t >= at && (!panel || panel.text !== ln.fig)) { panel = {text: ln.fig, at}; off = null; } }
    else if (ln.who === 'spark' && !ln.fig && k > 0 && panel && off === null && t >= ln.start) off = ln.start;
  }
  const fade = off === null ? 1 : Math.max(0, 1 - (t - off) / 0.3);
  // 19 Nov 2026 (brief B): the impact frame and the comment drop, each switched on by the timeline (fx), off before
  const fx = (timeline.fx || {}) as {impact?: boolean; comment?: boolean};
  const ask = fx.comment && timeline.ask ? (timeline.ask as {text: string; at: number}) : null;
  const askOn = !!ask && t >= ask.at && t < cardFrom;
  const hookOff = timeline.hookCard ? (timeline.hookUntil ?? 3.2) + 0.4 : -1;
  const hookOn = t < hookOff;
  const panelFrom = panel ? Math.max(panel.at, hookOff) : 0;     // when the panel really appears
  const impactSince = fx.impact && panel ? t - panel.at : -1;   // the hit lands as the number is said, hook or not
  const impactOn = impactSince >= 0 && impactSince < IMPACT_S && !onCard && !askOn;
  const nI = Math.round(impactSince * fps);            // the impact shakes the picture as the hook's kick does
  const iKick = impactOn && nI < 7 ? (nI % 2 ? -1 : 1) * Math.pow(1 - nI / 7, 1.5) : 0;
  // the hush (7 Dec 2026, fma/hush.py): while the music is out for the key line, everything but the caption dims
  const hush = timeline.hush as [number, number] | undefined;
  const dim = hush ? 0.5 * interpolate(t, [hush[0], hush[0] + 0.25, hush[1], hush[1] + 0.3], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 0;
  const party = lines.find((ln) => ln.tags.includes('confetti'));
  const flopLine = party ? lines.find((ln) => ln.tags.includes('drop') && ln.start > party.start) : undefined;
  const slogan = lines.find((ln) => ln.card && ln.who !== 'spark');
  const sticker = slogan ? lines.find((ln) => ln.card && ln.start > slogan.start) : undefined;
  const sp = slogan && t >= slogan.start ? spring({frame: (t - slogan.start) * fps, fps, config: {damping: 12, stiffness: 160}}) : 0;
  const st = sticker && t >= sticker.start ? spring({frame: (t - sticker.start) * fps, fps, config: {damping: 7, stiffness: 220}}) : 0;

  return (
    <AbsoluteFill style={{backgroundColor: NIGHT}}>
      <Audio src={staticFile(audio)} />
      <AbsoluteFill style={{transform: `translateX(${camX + kickX + 14 * iKick}px) scale(${zoom}) rotate(${kickR + 0.23 * iKick}deg)`}}>
        <Background t={t} i={i} since={lt} />
        {/* header */}
        <div style={{position: 'absolute', left: 130, right: 150, top: 290,
          opacity: (1 - cp) * interpolate(t, [3.0, 3.5], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})
            * (ask ? interpolate(t, [ask.at, ask.at + 0.25], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 1)}}>{/* 130: the punch-in zoom must not carry it past x 80 */}
          {yt && timeline.headline ? <div style={{fontFamily: 'Bricolage', fontWeight: 800, fontSize: timeline.headline.length > 60 ? 38 : 46, lineHeight: 1.12,
            color: YELLOW, position: 'absolute', bottom: 34, left: 0, right: 0}}>{timeline.headline}</div> :
          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
            <span style={{fontFamily: 'Inter', fontWeight: 800, fontSize: 32, letterSpacing: 1, color: YELLOW}}>{timeline.site}</span>
            <span style={{fontFamily: 'Inter', fontWeight: 700, fontSize: 28, color: INK, border: `3px solid ${INK}cc`, borderRadius: 30, padding: '6px 24px'}}>{timeline.label}</span>
          </div>}
          <div style={{marginTop: yt ? 82 : 26, height: 8, borderRadius: 4, background: `${INK}33`}}>
            <div style={{height: 8, borderRadius: 4, background: INK, width: `${100 * Math.min(1, t / cardFrom)}%`}} />
          </div>
        </div>
        {/* 15 Nov 2026: the number panel waits for the hook card to go (they shared the same spot and the panel's edges
            showed round the card on the live Spark-alone Reel); it then rises in as if new */}
        {panel && fade > 0 && !onCard && !hookOn && !askOn && !impactOn &&
          <Panel text={panel.text} p={fx.impact ? 1 : (t - panelFrom) / 0.6} fade={fade} t={t} />}
        {order.map(char)}
        {/* 29 Dec 2026, Pavan: the object the story is built around must be seen (fma/duo_reel.key_object): it comes
            in on the word that names it with a close look, then stays between the two, in front of them, the same drawing as the cover */}
        {keyThing && !onCard && (() => {
          // 30 Dec 2026 (STORY-REEL-STANDARD rule 3): planted from the first frame, then the close look on its word
          const k = 1;
          const close = t < keyThing.at ? 1 : interpolate(t - keyThing.at, [0, 0.25, 1.1, 1.5], [1, 1.5, 1.5, 1], {extrapolateRight: 'clamp'});
          return (
            <div style={{position: 'absolute', left: solo ? 800 : 530, top: 880, width: 160, height: 160,
              transform: `scale(${k * close}) rotate(${(1 - k) * -25 + 6}deg)`, transformOrigin: '50% 50%'}}>
              <Thing kind={keyThing.kind} size={160} />
            </div>);
        })()}
        {party && t >= party.start && <Confetti since={t - party.start} flop={flopLine && t >= flopLine.start ? t - flopLine.start : null} />}
        {dim > 0 && <AbsoluteFill style={{background: NIGHT, opacity: dim, transform: 'scale(1.2)'}} />}
        {/* the logo card */}
        {onCard && (
          <div style={{position: 'absolute', top: 330, left: 0, right: 0, display: 'flex', flexDirection: 'column', alignItems: 'center'}}>
            <Logo p={cp} sweep={interpolate(t - cardFrom, [0.2, 1.0], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic)})} />
            <div style={{fontFamily: 'Bricolage', fontWeight: 800, fontSize: 84, color: INK, marginTop: 24, opacity: cp, transform: `translateY(${(1 - cp) * 30}px)`}}>Five Minute AI</div>
            {/* 14 Nov 2026: the card stays inside Instagram's safe zone (nothing past x 80-1000, or below y 1440): the slogan wraps
                in a bounded box, the sticker sits under it, nothing overlaps the characters */}
            {sp > 0 && <div style={{marginTop: 22, maxWidth: 760, textAlign: 'center', fontFamily: 'Bricolage', fontWeight: 800, fontSize: 52,
              lineHeight: 1.12, color: NIGHT, background: YELLOW, borderRadius: 30, padding: '12px 30px',
              transform: `scale(${0.6 + 0.4 * sp})`, opacity: Math.min(1, sp * 2)}}>{slogan!.text}</div>}
            {st > 0 && <div style={{marginTop: 18, fontFamily: 'Bricolage', fontWeight: 800, fontSize: 56, color: '#fff', whiteSpace: 'nowrap',
              background: '#FF845F', borderRadius: 22, padding: '4px 30px', boxShadow: '0 10px 24px rgba(0,0,0,0.35)',
              transform: `rotate(-4deg) scale(${0.4 + 0.6 * st})`}}>{sticker!.text}</div>}
          </div>
        )}
        {/* name tag and captions */}
        {!onCard && (
          <div style={{position: 'absolute', top: 1140, width: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 22}}>
            <span style={{fontFamily: 'Inter', fontWeight: 800, fontSize: 30, color: NIGHT, background: HI[line.who], borderRadius: 24,
              padding: '6px 22px', transform: `scale(${0.85 + 0.15 * pop})`}}>{TAG[line.who]}</span>
            <Caption line={line} lt={lt} fps={fps} />
          </div>
        )}
        <div style={{position: 'absolute', bottom: 330, width: '100%', textAlign: 'center', fontFamily: 'Inter', fontSize: 32,
          color: MUTED, opacity: onCard ? 0 : 1}}>Source: {timeline.source}</div>
        {onCard && <div style={{position: 'absolute', top: 1340, width: '100%', textAlign: 'center', fontFamily: 'Inter', fontWeight: 800,
          fontSize: 42, color: INK, opacity: cp}}>{yt ? `Subscribe @${HANDLE.youtube}` : `Follow @${HANDLE.instagram}`}</div>}
        {/* 13 Dec 2026, Pavan: the Hundred Roots studio mark in every channel's videos, placement our call. On the closing
            card only: the hook stays first, no time is added (the Reel still loops), no extra sound, inside the safe
            zone (above y 1440). The emblem is the official still, never recoloured or stretched. */}
        {onCard && <div style={{position: 'absolute', top: 1396, width: '100%', display: 'flex', justifyContent: 'center',
          alignItems: 'center', gap: 12, opacity: cp * 0.9}}>
          <span style={{fontFamily: 'Inter', fontWeight: 600, fontSize: 26, color: MUTED}}>from</span>
          <Img src={staticFile('hundred-roots-emblem.png')} style={{width: 40, height: 40}} />
          <span style={{fontFamily: 'Inter', fontWeight: 700, fontSize: 26, color: INK}}>Hundred Roots Studios</span>
        </div>}
      </AbsoluteFill>
      {/* The hook as text from the first frame, for viewers watching muted (pilot 14 Nov, every duo from 15 Nov
          2026): seven words or fewer, inside Instagram's safe zone, gone after the first line. It is fully there
          on frame 0 (no fade-in: the first frame is the cover a scroller judges) and settles with a small
          overshoot; the words the writer marked (hookHi) are lit. It sits OUTSIDE the camera layer: the zoom, pan
          and kick carried it past the safe zone on the first frames (seen in the 15 Nov test render). */}
      {timeline.hookCard && t < (timeline.hookUntil ?? 3.2) + 0.4 && !onCard && (() => {
        const settle = spring({frame: frame + 6, fps, config: {mass: 0.8, damping: 18, stiffness: 160}});
        const text: string = timeline.hookCard, hi: string = timeline.hookHi || '';
        const at = hi ? text.toLowerCase().indexOf(hi.toLowerCase()) : -1;
        return (
          <div style={{position: 'absolute', left: 100, right: 100, top: 420, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 18,
            transform: `scale(${1.12 - 0.12 * settle})`,
            opacity: interpolate(t, [(timeline.hookUntil ?? 3.2), (timeline.hookUntil ?? 3.2) + 0.4], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}}>
            {timeline.badge && <span style={{fontFamily: 'Inter', fontWeight: 800, fontSize: 34, letterSpacing: 2, color: NIGHT, background: '#FF845F',
              borderRadius: 26, padding: '8px 26px'}}>{timeline.badge}</span>}
            <div style={{fontFamily: 'Bricolage', fontWeight: 800, fontSize: text.length > 110 ? 42 : text.length > 70 ? 52 : text.length > 45 ? 60 : text.length > 30 ? 74 : text.length > 22 ? 84 : 92, lineHeight: 1.05, color: NIGHT, background: YELLOW, textAlign: 'center',
              borderRadius: 30, padding: '18px 36px', boxShadow: '0 14px 34px rgba(0,0,0,0.35)'}}>
              {at < 0 ? text : <>{text.slice(0, at)}<span style={{color: '#C2260A'}}>{text.slice(at, at + hi.length)}</span>{text.slice(at + hi.length)}</>}
            </div>
          </div>
        );
      })()}
      {impactOn && <ImpactFrame text={panel!.text} since={impactSince} fps={fps} />}
      {ask && t >= ask.at && !onCard && <CommentDrop handle={yt ? HANDLE.youtube : HANDLE.instagram} pinned={!yt} text={ask.text} since={t - ask.at} fps={fps} until={cardFrom - ask.at - 0.3} />}
      {flash > 0 && <AbsoluteFill style={{background: '#fff', opacity: flash}} />}
    </AbsoluteFill>
  );
};
