// The Reel's cover. 8 Nov 2026 (Pavan: "an attractive thumbnail with a catchy heading pulls more people"); redrawn
// 27 Dec 2026 for the studio thumbnail mandate (channel-lead/CHANNEL-MANDATE.md, "Custom thumbnails on everything"):
// - one clear idea: Spark, big, wide-eyed at the moment BEFORE the answer, looking at one large object the story
//   names (Things.tsx). No speech bubble: the guest's punchline was the ending, given away on the cover.
// - words: none, or the 1 to 3 punch words the Reel desk wrote (cover_hi, fact-checked with the cover line).
// - face and words in the middle band (y 300-1600): Instagram's grid crops 9:16 to 3:4 (y 240-1680).
// - recognisable (Spark, our yellow, our lettering) but never the same twice running: the colour wash, the side
//   Spark stands on and the object change from cover to cover (fma/cover.py picks them).
import React, {useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender} from 'remotion';
import {INK, NIGHT, YELLOW, useFonts} from './DuoReel';
import {Spark} from './Characters';
import {Thing} from './Things';

export type CoverProps = {words: string; thing: string; tint: number; flip: boolean; layout?: number;
  title?: string; hi?: string; bubble?: string | null; guest?: string; label?: string};

// nine washes, so nine covers in a row on the grid never share a colour
export const TINTS: [string, string, string][] = [
  ['#2A1240', '#FF7860', '#FFB347'], ['#0F2A3A', '#40D6C4', '#7FB2FF'], ['#24123F', '#946EFF', '#FF8FB1'],
  ['#2E1A0E', '#FFB347', '#FF7860'], ['#0E2A22', '#5FE0A0', '#40D6C4'], ['#2A0E22', '#FF5FA0', '#946EFF'],
  ['#101A3A', '#5F8BFF', '#40D6C4'], ['#2A2210', '#FFD65A', '#FF9A5F'], ['#1E0E2E', '#C46EFF', '#FF7860']];

const WORDS_W = 940;
const WORDS_H = 380;

const Words: React.FC<{text: string}> = ({text}) => {
  // as big as fits the box; measured once the font is in (a guess alone clipped a headline on 11 Dec)
  const ref = useRef<HTMLDivElement>(null);
  const start = text.length <= 8 ? 230 : text.length <= 14 ? 190 : 160;
  const [size, setSize] = useState(start);
  const [handle] = useState(() => delayRender('fit the cover words'));
  useLayoutEffect(() => {
    let done = false;
    const go = () => {
      const el = ref.current;
      if (!el) { continueRender(handle); return; }
      const ready = Array.from((document as any).fonts as Iterable<FontFace>).some((f) => f.family.replace(/["']/g, '') === 'Bricolage' && f.status === 'loaded');
      if (!ready) { setTimeout(go, 50); return; }
      let s = start;
      el.style.fontSize = `${s}px`;
      while (s > 60 && (el.scrollHeight > WORDS_H || el.scrollWidth > WORDS_W)) { s -= 6; el.style.fontSize = `${s}px`; }
      if (!done) { done = true; setSize(s); continueRender(handle); }
    };
    go();
  }, [text, handle, start]);
  return (
    <div ref={ref} style={{width: WORDS_W, fontFamily: 'Bricolage', fontWeight: 800, fontSize: size, lineHeight: 1.02,
      letterSpacing: -3, color: YELLOW, textAlign: 'center', textTransform: 'uppercase', transform: 'rotate(-3deg)',
      WebkitTextStroke: `10px ${NIGHT}`, paintOrder: 'stroke fill', textShadow: '0 14px 0 rgba(0,0,0,0.35), 0 20px 50px rgba(0,0,0,0.5)'}}>
      {text}
    </div>
  );
};

// Four built-in layouts (29 Dec 2026, channel lead: the studio look-alike check, channel-lead/samecheck.py, found four of
// our Short covers 8-17 apart out of 256 on its grey fingerprint; it warns at 38). Colour alone doesn't move that
// fingerprint, so each layout changes where the light, the words, Spark and the object sit. fma/cover.py picks the
// layout and checks the drawn cover against recent ones before it is kept.
type Place = {wordsTop: number; thing: [number, number, number]; spark: [number, number, number]; bg: string};
const place = (layout: number, flip: boolean, has: boolean, deep: string, a: string, b: string): Place => {
  const m = (x: number, w: number) => (flip ? 1080 - x - w : x);          // mirror a box of width w
  const up = has ? 0 : -90;
  switch (((layout % 4) + 4) % 4) {
    case 1:   // words low, Spark high: light from the top corner, a diagonal split
      return {wordsTop: 1200, thing: [m(600, 430), 330 + (has ? 0 : 200), 430], spark: [m(-40, 860), 250 + (has ? 0 : 200), 860],
        bg: `linear-gradient(${flip ? 225 : 135}deg, ${a}cc 0%, ${deep} 46%, ${NIGHT} 47%, ${NIGHT} 100%)`};
    case 2:   // close-up: Spark huge and cropped at the bottom edge, the object up front; a spotlight ring
      return {wordsTop: 300, thing: [m(600, 440), 640 + up, 440], spark: [m(-260, 1290), 860 + up, 1290],
        bg: `radial-gradient(circle at ${flip ? 70 : 30}% 78%, ${a} 0%, ${deep} 34%, ${NIGHT} 62%)`};
    case 3:   // the object is the hero in the middle, Spark small in a lower corner; a bright band behind it
      return {wordsTop: 300, thing: [270, 700 + up, 560], spark: [m(560, 560), 1060 + up, 560],
        bg: `linear-gradient(180deg, ${NIGHT} 0%, ${NIGHT} 34%, ${b}aa 34%, ${a}88 66%, ${NIGHT} 66%, ${NIGHT} 100%)`};
    default:  // the 27 Dec layout: words top, object beside, Spark below
      return {wordsTop: 300, thing: [flip ? 20 : 570, 650 + up, 470], spark: [flip ? 250 : -30, 800 + up, 860],
        bg: `linear-gradient(180deg, ${NIGHT} 0%, ${deep} 60%, ${NIGHT} 100%)`};
  }
};

export const Cover: React.FC<CoverProps> = ({words, thing, tint, flip, layout = 0}) => {
  useFonts();
  const [deep, a, b] = TINTS[((tint % 9) + 9) % 9];
  const has = Boolean(words && words.trim());
  const P = place(layout, flip, has, deep, a, b);
  const [tx, ty, ts] = P.thing, [sx, sy, sw] = P.spark;
  // the Spark still: eyes wide, mouth a small "oh", a drop of sweat, looking at the thing
  const still = {t: 0.8, talking: true,   // talking lifts the brows: surprise
    pop: 0, mouth: 0.8, look: tx < sx ? -1.6 : 1.6, sweat: 0.8,
    vis: {open: 0.85, wide: 0.7, teeth: 0, tongue: 0}};
  return (
    <AbsoluteFill style={{background: P.bg, overflow: 'hidden'}}>
      <AbsoluteFill style={{background: `radial-gradient(circle at ${flip ? 72 : 28}% 70%, ${b}44 0%, transparent 38%)`}} />
      {/* rays behind the thing: the eye goes to it first */}
      <div style={{position: 'absolute', left: tx + ts / 2 - 560, top: ty + ts / 2 - 560, width: 1120, height: 1120, borderRadius: '50%', opacity: 0.22,
        background: `repeating-conic-gradient(${a} 0deg 8deg, transparent 8deg 22deg)`,
        WebkitMaskImage: 'radial-gradient(circle, #000 20%, transparent 70%)', maskImage: 'radial-gradient(circle, #000 20%, transparent 70%)'}} />
      <div style={{position: 'absolute', left: tx, top: ty, transform: `rotate(${flip ? -9 : 9}deg)`}}>
        <Thing kind={thing} size={ts} />
      </div>
      <div style={{position: 'absolute', left: sx, top: sy, width: sw, height: sw * 903 / 860}}>
        <Spark {...still} />
      </div>
      {has && (
        <div style={{position: 'absolute', left: 70, right: 70, top: P.wordsTop, height: WORDS_H, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
          <Words text={words.trim()} />
        </div>
      )}
    </AbsoluteFill>
  );
};
