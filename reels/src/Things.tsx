// Things for the cover (27 Dec 2026, studio thumbnail mandate: "one surprising object, large"). Our own flat drawings,
// in the cast's style (soft gradients, rounded, a glow), one per kind of story. fma/cover.py picks one only when the
// story's own words name it, so the picture never shows something the Reel doesn't say. No logos, no copied art.
import React from 'react';

type T = React.FC<{id: string}>;

const Lock: T = ({id}) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#FFE58A" /><stop offset="1" stopColor="#F2A93B" /></linearGradient></defs>
    {/* the shackle sprung open: the lock is broken */}
    <path d="M128 176 V120 a72 72 0 0 1 144 0 V96" transform="rotate(-24 272 176)" stroke="#C9CEE8" strokeWidth="34" fill="none" strokeLinecap="round" />
    <rect x="88" y="176" width="224" height="184" rx="36" fill={`url(#${id})`} />
    <circle cx="200" cy="252" r="26" fill="#5A3A10" />
    <rect x="188" y="262" width="24" height="56" rx="10" fill="#5A3A10" />
    <path d="M250 190 L226 236 L254 254 L232 300" stroke="#5A3A10" strokeWidth="8" fill="none" strokeLinejoin="round" />
  </g>
);

const Coins: T = ({id}) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#FFE07A" /><stop offset="1" stopColor="#E9A23A" /></linearGradient></defs>
    {[0, 1, 2, 3, 4].map((k) => (
      <g key={k} transform={`translate(${k % 2 ? 10 : -6} ${-k * 44})`}>
        <ellipse cx="200" cy="330" rx="130" ry="40" fill="#B9791F" />
        <rect x="70" y="300" width="260" height="30" fill="#D08E28" />
        <ellipse cx="200" cy="300" rx="130" ry="40" fill={`url(#${id})`} />
      </g>
    ))}
    <text x="200" y="138" textAnchor="middle" fontFamily="Bricolage" fontWeight="800" fontSize="62" fill="#8A5A12">$</text>
  </g>
);

const Chip: T = ({id}) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#7DF0D8" /><stop offset="1" stopColor="#2FA89A" /></linearGradient></defs>
    {Array.from({length: 5}, (_, k) => 112 + k * 44).map((p) => (
      <g key={p} stroke="#B8C2E8" strokeWidth="14" strokeLinecap="round">
        <line x1={p} y1="60" x2={p} y2="100" /><line x1={p} y1="300" x2={p} y2="340" />
        <line x1="60" y1={p} x2="100" y2={p} /><line x1="300" y1={p} x2="340" y2={p} />
      </g>
    ))}
    <rect x="90" y="90" width="220" height="220" rx="30" fill={`url(#${id})`} />
    <rect x="140" y="140" width="120" height="120" rx="18" fill="#14504A" />
    <circle cx="200" cy="200" r="22" fill="#7DF0D8" />
  </g>
);

const Gavel: T = ({id}) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#E8A46A" /><stop offset="1" stopColor="#9A5428" /></linearGradient></defs>
    <rect x="70" y="320" width="260" height="44" rx="14" fill="#7A4420" />
    <g transform="rotate(-35 200 200)">
      <rect x="186" y="150" width="28" height="230" rx="12" fill="#B36A34" />
      <rect x="110" y="70" width="180" height="96" rx="26" fill={`url(#${id})`} />
      <rect x="96" y="82" width="24" height="72" rx="10" fill="#7A4420" />
      <rect x="280" y="82" width="24" height="72" rx="10" fill="#7A4420" />
    </g>
  </g>
);

const Briefcase: T = ({id}) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#B08CFF" /><stop offset="1" stopColor="#6A48D8" /></linearGradient></defs>
    <path d="M150 140 V108 a20 20 0 0 1 20 -20 h60 a20 20 0 0 1 20 20 V140" stroke="#D8CCFF" strokeWidth="22" fill="none" />
    <rect x="60" y="136" width="280" height="200" rx="34" fill={`url(#${id})`} />
    <rect x="60" y="208" width="280" height="20" fill="#5236B0" />
    <rect x="178" y="196" width="44" height="44" rx="10" fill="#FFD65A" />
  </g>
);

const Camera: T = ({id}) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#8FB6FF" /><stop offset="1" stopColor="#4A6FD8" /></linearGradient></defs>
    <rect x="50" y="130" width="220" height="160" rx="30" fill={`url(#${id})`} />
    <path d="M270 180 L350 130 V290 L270 240 Z" fill="#3A58B8" />
    <circle cx="110" cy="100" r="40" fill="#C4D6FF" /><circle cx="200" cy="100" r="40" fill="#C4D6FF" />
    <circle cx="90" cy="170" r="14" fill="#FF6A6A" />
  </g>
);

const Glass: T = ({id}) => (
  <g>
    <defs><radialGradient id={id} cx="40%" cy="35%" r="70%"><stop offset="0" stopColor="#E8F4FF" /><stop offset="1" stopColor="#8FC4F0" /></radialGradient></defs>
    <rect x="232" y="244" width="40" height="150" rx="18" transform="rotate(-45 252 319)" fill="#6A4A2A" />
    <circle cx="170" cy="170" r="120" fill="#C9CEE8" />
    <circle cx="170" cy="170" r="94" fill={`url(#${id})`} />
    <ellipse cx="135" cy="130" rx="30" ry="18" fill="rgba(255,255,255,0.7)" transform="rotate(-35 135 130)" />
  </g>
);

const Eye: T = ({id}) => (
  <g>
    <defs><radialGradient id={id} cx="50%" cy="50%" r="50%"><stop offset="0" stopColor="#5FE0C8" /><stop offset="1" stopColor="#1F8A7A" /></radialGradient></defs>
    <path d="M30 200 Q200 40 370 200 Q200 360 30 200 Z" fill="#F6F2FF" />
    <circle cx="200" cy="200" r="86" fill={`url(#${id})`} />
    <circle cx="200" cy="200" r="40" fill="#120E2A" />
    <circle cx="176" cy="176" r="16" fill="#fff" />
  </g>
);

const Book: T = ({id}) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#FF9A7A" /><stop offset="1" stopColor="#E0563C" /></linearGradient></defs>
    <path d="M200 110 Q130 70 50 90 V320 Q130 300 200 340 Z" fill="#FFF6E8" />
    <path d="M200 110 Q270 70 350 90 V320 Q270 300 200 340 Z" fill="#F2E6D2" />
    <path d="M50 320 Q130 300 200 340 Q270 300 350 320 V346 Q270 326 200 366 Q130 326 50 346 Z" fill={`url(#${id})`} />
    {[140, 180, 220].map((y) => <line key={y} x1="80" y1={y} x2="170" y2={y + 10} stroke="#C8B89C" strokeWidth="8" strokeLinecap="round" />)}
    {[140, 180, 220].map((y) => <line key={y} x1="230" y1={y + 10} x2="320" y2={y} stroke="#C8B89C" strokeWidth="8" strokeLinecap="round" />)}
  </g>
);

const Warning: T = ({id}) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#FFE07A" /><stop offset="1" stopColor="#FFB02E" /></linearGradient></defs>
    <path d="M200 50 L360 330 Q368 350 346 350 H54 Q32 350 40 330 Z" fill={`url(#${id})`} stroke="#FFF2C0" strokeWidth="10" strokeLinejoin="round" />
    <rect x="182" y="140" width="36" height="120" rx="16" fill="#3A2408" />
    <circle cx="200" cy="300" r="22" fill="#3A2408" />
  </g>
);

const Robot: T = ({id}) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#D8DCF4" /><stop offset="1" stopColor="#8E94C0" /></linearGradient></defs>
    <line x1="200" y1="90" x2="200" y2="50" stroke="#C9CEE8" strokeWidth="12" /><circle cx="200" cy="44" r="18" fill="#FF7A5C" />
    <rect x="80" y="90" width="240" height="210" rx="50" fill={`url(#${id})`} />
    <rect x="110" y="140" width="180" height="90" rx="40" fill="#1A1638" />
    <circle cx="160" cy="185" r="20" fill="#5FE0C8" /><circle cx="240" cy="185" r="20" fill="#5FE0C8" />
    <rect x="160" y="250" width="80" height="16" rx="8" fill="#5A5E88" />
  </g>
);

export const THINGS: Record<string, T> = {lock: Lock, coins: Coins, chip: Chip, gavel: Gavel, briefcase: Briefcase,
  camera: Camera, glass: Glass, eye: Eye, book: Book, warning: Warning, robot: Robot};

export const Thing: React.FC<{kind: string; size: number}> = ({kind, size}) => {
  const C = THINGS[kind];
  if (!C) return null;
  return (
    <svg viewBox="0 0 400 400" width={size} height={size} style={{overflow: 'visible', filter: 'drop-shadow(0 24px 40px rgba(0,0,0,0.5))'}}>
      <C id={`thing-${kind}`} />
    </svg>
  );
};
