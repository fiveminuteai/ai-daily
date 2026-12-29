"""The music under the voices (10 Dec 2026, Pavan: "bgm is dominating character voices").

The music is ducked here, in numpy, from the voice track itself, instead of by ffmpeg's compressor, so the two stems
that go into the mix can be measured before the Reel is made:

- bed: the whole music track at 0.032 RMS;
- under speech: 0.15 of the bed, from 0.15 s before each line to 0.2 s after, with 20 ms ramps outside that.

The measure matches the faceless-page engine (youtube-stories/engine/bgm.py): in 50 ms windows where someone talks,
the voice must be at least 26 dB above the music (median), and against the talking level (the loudest voice within
0.2 s, so a dip between syllables is not counted as the music winning) the worst tenth of windows at least 20 dB.
A mix that fails is redone quieter; `ok` says whether the last try passed, and the health check fails a Reel that
did not. The mix after this (amix, then loudnorm) moves every stem by the same gain, so the ratios hold."""
from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np

SR = 48000
BED, DUCK = 0.032, 0.15
PRE, POST, RAMP = 0.15, 0.20, 0.02
WIN, TALK, NEAR = 0.05, 0.02, 0.2
GAP, WORST = 26.0, 20.0
TRIES = (0.15, 0.10, 0.07, 0.05, 0.035)


def read(path: Path, mono: bool = True) -> np.ndarray:
    """A wav file as float at SR: mono, or (samples, channels)."""
    with wave.open(str(path), "rb") as w:
        ch, rate, n = w.getnchannels(), w.getframerate(), w.getnframes()
        x = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768
    x = x.reshape(-1, ch)
    x = x.mean(1) if mono else x
    if rate != SR:
        from scipy.signal import resample_poly
        g = np.gcd(rate, SR)
        x = resample_poly(x, SR // g, rate // g, axis=0).astype(np.float32)
    return x


def _rms(x: np.ndarray, n: int) -> np.ndarray:
    k = len(x) // n * n
    return np.sqrt(np.mean(x[:k].reshape(-1, n) ** 2, 1)) + 1e-9


def gain(voice: np.ndarray, duck: float = DUCK) -> np.ndarray:
    """Per sample: 1 in the gaps, `duck` from PRE before speech to POST after, with short ramps outside that."""
    n = int(WIN * SR)
    talk = _rms(voice, n) > TALK
    m = np.zeros(len(voice), np.float32)
    for i in np.flatnonzero(talk):
        a = max(0, int((i * WIN - PRE - RAMP) * SR))
        m[a:int(((i + 1) * WIN + POST + RAMP) * SR)] = 1
    r = int(2 * RAMP * SR)
    m = np.convolve(m, np.ones(r, np.float32) / r, "same")
    return 1 - (1 - duck) * np.clip(m, 0, 1)


def measure(voice: np.ndarray, music: np.ndarray) -> dict:
    """voice and music as they go into the mix, same rate and length."""
    k = min(len(voice), len(music))
    n = int(WIN * SR)
    ev, em = _rms(voice[:k], n), _rms(music[:k], n)
    sp = ev > TALK
    if not sp.any():
        return {"median": None, "worst10": None, "ok": False}
    w = int(round(NEAR / WIN))
    lv = np.array([ev[max(0, i - w):i + w + 1].max() for i in range(len(ev))])
    d = 20 * np.log10(ev[sp] / em[sp])
    dl = 20 * np.log10(lv[sp] / em[sp])
    q = {"median": round(float(np.median(d)), 1), "worst10": round(float(np.percentile(dl, 10)), 1),
         "voice_db": round(float(20 * np.log10(np.median(ev[sp]))), 1)}
    q["ok"] = q["median"] >= GAP and q["worst10"] >= WORST
    return q


def music_gap(music: np.ndarray, quiet: float = 30.0, step: float = 0.25, ends: float = 3.0) -> float:
    """The longest stretch, in seconds, where the music itself stops (before ducking): its deep bass more than `quiet`
    dB below its own median. On the finished file (fma/sound.py) a deep duck under a long line could look like a stop."""
    from scipy.signal import butter, sosfilt
    x = music[int(ends * SR):len(music) - int(ends * SR)]
    if len(x) < SR:
        return 0.0
    bass = sosfilt(butter(4, [35, 75], "band", fs=SR, output="sos"), x)
    db = 20 * np.log10(_rms(bass, int(step * SR)))
    low = db < np.median(db) - quiet
    longest = run = 0
    for b in low:
        run = run + 1 if b else 0
        longest = max(longest, run)
    return longest * step


def write(path: Path, x: np.ndarray) -> Path:
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


def duck(music: Path, voice: Path, voice_weight: float, record: Path | None = None) -> dict:
    """Rewrite `music` in place as the ducked bed (its own channels, SR) for a mix with no compressor, where the voice goes in at
    `voice_weight` and the music at 1. Returns the numbers, also written to `record` for the media manifest."""
    st, v = read(music, mono=False), read(voice) * voice_weight
    gap = music_gap(st.mean(1))
    v = np.pad(v, (0, max(0, len(st) - len(v))))[:len(st)]
    st = st * (BED / (np.sqrt(np.mean(st.mean(1) ** 2)) + 1e-9))
    for d in TRIES:
        g = gain(v, d)
        out = st * g[:, None]
        q = measure(v, out.mean(1))
        if q["ok"] or q["median"] is None:
            break
    q.update({"duck": d, "bed": BED, "music_gap": gap})
    write(music, out)
    if record:
        record.write_text(json.dumps(q), encoding="utf-8")
    return q


def mix_filter(fx: bool = True, voice_weight: float = 1.6) -> str:
    """The ffmpeg mix for an already ducked music bed: [1] music, [2] voice, [3] effects."""
    if fx:
        return ("[1:a]aresample=48000[m];[2:a]aresample=48000[v];[3:a]aresample=48000[fx];"
                f"[m][v][fx]amix=inputs=3:weights=1 {voice_weight} 0.9:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[a]")
    return ("[1:a]aresample=48000[m];[2:a]aresample=48000[v];"
            f"[m][v]amix=inputs=2:weights=1 {voice_weight}:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[a]")


# ---- every line heard (29 Dec 2026, Pavan: "voices volume for few characters for few scenes are low and the bgm
# dominates voices"; channel-lead/CHANNEL-MANDATE.md "Voices, objects and new characters" rule 1). The windows above
# can pass while one quiet line drowns, so each spoken line is also measured on its own, by the WORST line:
# voice at least 18 dB over the music and 8 dB over the effects inside the line, and the characters' typical lines
# within 2 dB of each other. The lead's starting numbers; Pavan's ear decides.
LINE_MUSIC, LINE_FX, CAST_SPREAD = 18.0, 8.0, 2.0


def _db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9))


def per_line(voice: np.ndarray, music: np.ndarray, fx: np.ndarray | None, spans: list[tuple[str, float, float]]) -> dict:
    """voice, music, fx as they go into the mix (same rate). spans: (who, start s, end s) of each spoken line.
    Voice level is taken over the line's talking windows only, so the gaps between words don't count."""
    n = int(WIN * SR)
    rows = []
    for who, a, b in spans:
        i, j = int(a * SR), min(int(b * SR), len(voice))
        if j - i < n:
            continue
        v = voice[i:j]
        k = (len(v) // n) * n
        ev = _rms(v[:k], n)
        talk = ev > TALK
        if not talk.any():
            continue
        vdb = float(20 * np.log10(np.sqrt(np.mean(ev[talk] ** 2)) + 1e-9))
        row = {"who": who, "voice_db": round(vdb, 1), "over_music": round(vdb - _db(music[i:j]), 1)}
        if fx is not None and len(fx) > i:     # an effect is short: its loudest 50 ms against the line's voice
            f = np.pad(fx[i:j], (0, max(0, k - len(fx[i:j]))))[:k]
            ef = _rms(f, n) if k else np.zeros(1)
            row["over_fx"] = round(vdb - float(20 * np.log10(ef.max())), 1) if ef.max() > 1e-3 else None
        rows.append(row)
    if not rows:
        return {"lines": 0, "ok": True}
    cast = {}
    for r in rows:
        cast.setdefault(r["who"], []).append(r["voice_db"])
    typical = {w: float(np.median(v)) for w, v in cast.items()}
    fxs = [r["over_fx"] for r in rows if r.get("over_fx") is not None]
    q = {"lines": len(rows), "worst_music": min(r["over_music"] for r in rows),
         "worst_fx": min(fxs) if fxs else None,
         "cast_spread": round(max(typical.values()) - min(typical.values()), 1),
         "cast_db": {w: round(v, 1) for w, v in typical.items()}}
    q["quiet_lines"] = [i for i, r in enumerate(rows) if r["over_music"] < LINE_MUSIC
                        or (r.get("over_fx") is not None and r["over_fx"] < LINE_FX)]
    q["ok"] = (q["worst_music"] >= LINE_MUSIC and (q["worst_fx"] is None or q["worst_fx"] >= LINE_FX)
               and q["cast_spread"] <= CAST_SPREAD)
    return q


def fit_fx(fx: np.ndarray, voice: np.ndarray, spans: list[tuple[str, float, float]], margin: float = 1.0) -> np.ndarray:
    """An effect inside a spoken line is turned down until the line's voice is LINE_FX (+ margin) dB over its loudest
    50 ms (29 Dec 2026: a gag sound sat 1.8 dB under a line). The voice is never changed; effects between lines stay."""
    out, n, ramp = fx.copy(), int(WIN * SR), int(RAMP * SR)
    for _, a, b in spans:
        i, j = int(a * SR), min(int(b * SR), len(voice), len(out))
        k = ((j - i) // n) * n
        if k < n:
            continue
        ev, ef = _rms(voice[i:i + k], n), _rms(out[i:i + k], n)
        talk = ev > TALK
        if not talk.any() or ef.max() <= 1e-3:
            continue
        vdb = float(20 * np.log10(np.sqrt(np.mean(ev[talk] ** 2)) + 1e-9))
        over = vdb - float(20 * np.log10(ef.max()))
        if over < LINE_FX + margin:
            g = 10 ** ((over - LINE_FX - margin) / 20)
            env = np.ones(len(out)); env[i:j] = g
            r = min(ramp, i, len(out) - j)
            if r:
                env[i - r:i] = np.linspace(1, g, r); env[j:j + r] = np.linspace(g, 1, r)
            out = out * env
    return out


def record_for(video: Path) -> Path:
    return video.with_suffix(".bgm.json")
