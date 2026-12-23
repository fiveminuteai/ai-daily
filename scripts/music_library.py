"""Make and screen the Reel music library (24 Dec 2026; fma/music_library.py uses it). Laptop only, never in CI.

    D:/ace-step/.venv/Scripts/python.exe scripts/music_library.py make  [--out D:/studio-music] [--only MOOD]
    python scripts/music_library.py check [--out D:/studio-music]

make: ACE-Step 1.5 turbo (MIT code and weights; the model card allows commercial use) writes one-minute instrumentals
to OUT/raw, two takes per mood, skipping takes already made. It needs D:/ace-step and runs in that venv.
check: each raw take becomes OUT/<name>.wav (16-bit 48 kHz stereo, -16 LUFS, peaks under -1.5 dB), is measured with
the health check's own music-gap rule and listened to by Whisper for words, and manifest.json is rewritten. Takes
that fail stay listed with the reason, and fma/music_library.py never uses them."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACE = Path("D:/ace-step")
MODEL = "ACE-Step 1.5 turbo (MIT)"
SECONDS = 60
STEADY = "steady continuous bassline and beat from start to end, no breakdown, no silence, instrumental, no vocals"
MOODS = {                       # 24 Dec 2026: comedy, folk, devotional and suspense first (asked for by the faceless pages)
    "comedy": (120, "playful quirky cartoon comedy music, pizzicato strings, bassoon, woodblock, bouncy bass"),
    "folk": (104, "lively Indian folk groove, dholak, bansuri flute, acoustic strings, steady bass"),
    "devotional": (80, "calm Indian devotional instrumental, bansuri flute, soft tabla, warm tanpura drone, low drone bass"),
    "suspense": (90, "dark suspense underscore, ticking pulse, low strings, soft taiko, deep sustained bass"),
    "lofi": (88, "warm lo-fi hip hop, soft electric piano, dusty drums, mellow bass"),
    "pop": (112, "bright upbeat modern pop, plucky synths, clean claps, warm bass"),
    "house": (118, "chill deep house, airy pads, smooth four-on-the-floor kick, rolling bass"),
    "cinema": (96, "light cinematic tech underscore, pulsing strings, soft percussion, low synth bass"),
    "funk": (104, "playful funk, slap bass, wah guitar, tight drums"),
    "synthwave": (100, "retro synthwave, arpeggiated synths, gated drums, driving bass"),
    "acoustic": (98, "feel-good acoustic pop, strummed guitar, hand claps, upright bass"),
    "afro": (106, "light afrobeat groove, marimba, shakers, warm bass guitar"),
    "jazzhop": (90, "jazzy hip hop, muted trumpet, rhodes, boom bap drums, double bass"),
    "electro": (110, "minimal electronic pulse, glassy plucks, crisp hats, sub bass"),
    "fusion": (100, "modern Indian fusion, tabla and electronic beat, sitar-like plucks, deep bass"),
    "corporate": (108, "optimistic tech explainer music, marimba, light piano, soft kick, round bass"),
}
TAKES = (1, 2)


def name(mood: str, take: int) -> str:
    return f"{mood}-{take}"


def make(out: Path, only: str | None, limit: int | None = None) -> None:
    made = 0
    sys.path.insert(0, str(ACE))
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    h = AceStepHandler()
    msg, ok = h.initialize_service(project_root=str(ACE), config_path="acestep-v15-turbo", device="cuda",
                                   offload_to_cpu=True, offload_dit_to_cpu=True, quantization=None)
    print("init", ok, msg[:120], flush=True)
    if not ok:
        raise SystemExit(1)
    for mood, (bpm, style) in MOODS.items():
        if only and mood not in only.split(","):
            continue
        for take in TAKES:
            dst = raw / f"{name(mood, take)}.wav"
            if dst.exists() or (limit is not None and made >= limit):
                continue
            made += 1
            t0, seed = time.time(), 5000 + take * 100 + list(MOODS).index(mood)
            p = GenerationParams(caption=f"{style}, {STEADY}", lyrics="[Instrumental]", instrumental=True, bpm=bpm,
                                 duration=SECONDS, timesignature="4", seed=seed)
            c = GenerationConfig(batch_size=1, audio_format="wav", use_random_seed=False, seeds=[seed])
            r = generate_music(h, None, p, c, save_dir=str(raw / "tmp"))
            got = [Path(a["path"]) for a in (r.audios or []) if a.get("path")]
            if r.success and got:
                got[0].replace(dst)
                (raw / f"{name(mood, take)}.json").write_text(json.dumps(
                    {"prompt": p.caption, "bpm": bpm, "seed": seed, "model": MODEL,
                     "made": dt.datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
            print(name(mood, take), "ok" if r.success else f"failed: {r.error}", round(time.time() - t0), "s",
                  flush=True)


def lufs(path: Path) -> float | None:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    lines = [ln for ln in r.stderr.splitlines() if ln.strip().startswith("I:")]
    return float(lines[-1].split()[1]) if lines else None


def check(out: Path) -> None:
    sys.path.insert(0, str(ROOT))
    from faster_whisper import WhisperModel

    from fma.bgm import music_gap, read
    from fma.music_library import sha256
    whisper = WhisperModel("small", device="cpu", compute_type="int8", download_root="D:/caches/whisper")
    tracks = []
    for src in sorted((out / "raw").glob("*.wav")):
        dst = out / src.name
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dst)], check=True)
        x = read(dst, mono=True)
        segs, _ = whisper.transcribe(str(dst), vad_filter=True)
        words = " ".join(s.text.strip() for s in segs if s.no_speech_prob < 0.5).strip()
        meta = json.loads(src.with_suffix(".json").read_text(encoding="utf-8")) if src.with_suffix(".json").exists() \
            else {}
        t = {"file": dst.name, "sha256": sha256(dst), "seconds": round(len(x) / 48000, 2),
             "music_gap": music_gap(x), "speech": words, "lufs": lufs(dst), **meta}
        tracks.append(t)
        print(t["file"], "gap", t["music_gap"], "lufs", t["lufs"], "words", repr(words[:40]), flush=True)
    (out / "manifest.json").write_text(json.dumps({"made": dt.date.today().isoformat(), "tracks": tracks}, indent=1),
                                       encoding="utf-8")
    from fma.music_library import usable
    print(f"{sum(usable(t) for t in tracks)} of {len(tracks)} tracks usable")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["make", "check"])
    ap.add_argument("--out", default="D:/studio-music")
    ap.add_argument("--only", help="moods, comma separated")
    ap.add_argument("--limit", type=int, help="make at most this many takes")
    a = ap.parse_args()
    make(Path(a.out), a.only, a.limit) if a.step == "make" else check(Path(a.out))
