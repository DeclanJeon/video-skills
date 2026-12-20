#!/usr/bin/env python3
"""Genre-aware procedural 48kHz stereo SFX synthesizer driven by motion_sfx_grammar.yaml (DES-30)."""

from __future__ import annotations

import argparse
import json
import math
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np
import yaml

SR = 48000
GRAMMAR_PATH = Path(__file__).resolve().parent / "motion_sfx_grammar.yaml"


def load_sfx_grammar(path: Path = GRAMMAR_PATH) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _fade_edges(sig: np.ndarray, fade_ms: float = 5.0) -> np.ndarray:
    n_fade = min(len(sig) // 2, max(1, int(SR * fade_ms / 1000.0)))
    env = np.ones_like(sig, dtype=np.float32)
    ramp = np.linspace(0.0, 1.0, n_fade, dtype=np.float32)
    env[:n_fade] *= ramp
    env[-n_fade:] *= ramp[::-1]
    return sig * env


def _soft_whoosh(dur: float = 0.28, amp: float = 0.14) -> np.ndarray:
    n = int(SR * dur)
    rng = np.random.default_rng(42)
    noise = rng.standard_normal(n).astype(np.float32)
    kernel = np.ones(28, dtype=np.float32) / 28.0
    smooth = np.convolve(noise, kernel, mode="same")
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    # NaN-click guard: clamp sin(pi * t) >= 0 before fractional power
    env = np.maximum(0.0, np.sin(np.pi * t)) ** 1.8
    freq = 160.0 + 340.0 * t
    tone = np.sin(2.0 * np.pi * np.cumsum(freq) / SR) * 0.18
    return _fade_edges((smooth * 0.85 + tone) * env * amp)


def _pop(freq: float = 520.0, dur: float = 0.11, amp: float = 0.16) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0.0, dur, n, dtype=np.float32)
    f = freq * (1.0 + 0.45 * np.exp(-38.0 * t))
    env = np.minimum(1.0, t / 0.005) * np.exp(-26.0 * t)
    return _fade_edges(np.sin(2.0 * np.pi * np.cumsum(f) / SR) * env * amp)


def _chime(dur: float = 0.28, amp: float = 0.13) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0.0, dur, n, dtype=np.float32)
    env = np.minimum(1.0, t / 0.006) * np.exp(-11.0 * t)
    sig = 0.65 * np.sin(2 * np.pi * 880.0 * t) + 0.35 * np.sin(2 * np.pi * 1318.5 * t)
    return _fade_edges(sig * env * amp)


def _thud(dur: float = 0.22, amp: float = 0.20) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0.0, dur, n, dtype=np.float32)
    f = 115.0 * np.exp(-7.0 * t) + 48.0
    env = np.minimum(1.0, t / 0.006) * np.exp(-13.0 * t)
    return _fade_edges(np.sin(2.0 * np.pi * np.cumsum(f) / SR) * env * amp)


def _tick(dur: float = 0.045, amp: float = 0.09) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0.0, dur, n, dtype=np.float32)
    env = np.minimum(1.0, t / 0.002) * np.exp(-75.0 * t)
    return _fade_edges(np.sin(2.0 * np.pi * 1450.0 * t) * env * amp, fade_ms=2.0)


def _key_tap(dur: float = 0.055, amp: float = 0.08) -> np.ndarray:
    n = int(SR * dur)
    rng = np.random.default_rng(7)
    noise = np.convolve(rng.standard_normal(n).astype(np.float32), np.ones(16, dtype=np.float32) / 16.0, mode="same")
    t = np.linspace(0.0, dur, n, dtype=np.float32)
    env = np.minimum(1.0, t / 0.002) * np.exp(-55.0 * t)
    return _fade_edges((noise * 0.6 + np.sin(2 * np.pi * 320.0 * t) * 0.4) * env * amp, fade_ms=2.0)


def _swell(dur: float = 0.45, amp: float = 0.12) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    env = np.maximum(0.0, np.sin(np.pi * t)) ** 1.4
    freq = 220.0 + 220.0 * t
    return _fade_edges(np.sin(2.0 * np.pi * np.cumsum(freq) / SR) * env * amp)


def _sub_riser(dur: float = 0.65, amp: float = 0.16) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    env = (t ** 1.6) * np.maximum(0.0, np.sin(np.pi * t)) ** 0.7
    freq = 55.0 + 95.0 * (t ** 1.5)
    return _fade_edges(np.sin(2.0 * np.pi * np.cumsum(freq) / SR) * env * amp)


def _wood_tap(dur: float = 0.09, amp: float = 0.13) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0.0, dur, n, dtype=np.float32)
    env = np.minimum(1.0, t / 0.003) * np.exp(-32.0 * t)
    sig = 0.7 * np.sin(2 * np.pi * 410.0 * t) + 0.3 * np.sin(2 * np.pi * 820.0 * t)
    return _fade_edges(sig * env * amp, fade_ms=3.0)


def _paper_sweep(dur: float = 0.19, amp: float = 0.10) -> np.ndarray:
    n = int(SR * dur)
    rng = np.random.default_rng(19)
    noise = rng.standard_normal(n).astype(np.float32)
    smooth = np.convolve(noise, np.ones(12, dtype=np.float32) / 12.0, mode="same")
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    env = np.maximum(0.0, np.sin(np.pi * t)) ** 1.5
    return _fade_edges(smooth * env * amp)


def build_sfx_track(
    total_dur: float,
    events: list[tuple[float, str]],
    out_wav: str | Path,
    *,
    pack: str = "tech_editorial",
    enforce_budget: bool = True,
    grammar: dict[str, Any] | None = None,
) -> Path:
    grammar = grammar or load_sfx_grammar()
    tech_map = grammar.get("techniques") or {}
    gain_scale = float((grammar.get("packs") or {}).get(pack, {}).get("gain_scale", 1.0))
    max_per_5s = int((grammar.get("budget") or {}).get("max_accents_per_5s", 2))

    primitives = {
        "whoosh": _soft_whoosh(),
        "pop": _pop(540.0),
        "pop_hi": _pop(720.0),
        "chime": _chime(),
        "thud": _thud(),
        "tick": _tick(),
        "key_tap": _key_tap(),
        "swell": _swell(),
        "sub_riser": _sub_riser(),
        "wood_tap": _wood_tap(),
        "paper_sweep": _paper_sweep(),
    }

    n_total = int(math.ceil(total_dur * SR)) + SR
    buf = np.zeros(n_total, dtype=np.float32)
    accepted_ts: list[float] = []

    for ts, raw_kind in sorted(events, key=lambda x: x[0]):
        if ts < 0 or ts >= total_dur:
            continue
        kind = tech_map.get(raw_kind, {}).get(pack, raw_kind)
        if kind == "silence_duck":
            continue
        clip = primitives.get(kind)
        if clip is None:
            continue
        if enforce_budget and sum(1 for x in accepted_ts if ts - x <= 5.0) >= max_per_5s:
            continue
        accepted_ts.append(ts)
        idx = int(ts * SR)
        end = min(n_total, idx + len(clip))
        buf[idx:end] += clip[: end - idx] * gain_scale

    buf = np.nan_to_num(buf, nan=0.0, posinf=0.0, neginf=0.0)
    buf = np.clip(buf, -0.95, 0.95)
    pcm = (buf * 32767.0).astype(np.int16)
    stereo = np.stack([pcm, pcm], axis=-1).reshape(-1)
    out = Path(out_wav)
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as wf:
        wf.setparams((2, 2, SR, len(pcm), "NONE", "not compressed"))
        wf.writeframes(stereo.tobytes())
    return out


def extract_silence_windows(sheet: dict[str, Any]) -> list[tuple[float, float]]:
    """Extract (start, end) seconds for intentional micro-silence / quiet breath windows."""
    windows: list[tuple[float, float]] = []
    for b in sheet.get("beats") or []:
        start = float(b.get("start", 0.0))
        end = float(b.get("end", 0.0))
        if end <= start:
            continue
        sil_ms = float(b.get("silence_ms", 0.0))
        if sil_ms >= 250.0:
            windows.append((round(max(start, end - sil_ms / 1000.0), 3), round(end, 3)))
        elif b.get("beat_type") == "breath" and b.get("is_silence", False):
            windows.append((round(start, 3), round(end, 3)))
    return windows


def build_bgm_silence_filter(windows: list[tuple[float, float]], floor_db: float = -36.0) -> str:
    """Build an FFmpeg audio filter string that drops BGM level during intentional silence windows."""
    valid = [(s0, s1) for s0, s1 in windows if s1 > s0]
    if not valid:
        return "anull"
    gain = 10.0 ** (floor_db / 20.0)
    return ",".join(f"volume=enable='between(t,{s0:.3f},{s1:.3f})':volume={gain:.6f}" for s0, s1 in valid)


def build_ambient_bed(
    total_dur: float,
    out_wav: str | Path,
    *,
    silence_windows: list[tuple[float, float]] | None = None,
    gain: float = 0.022,
    base_freq: float = 55.0,
) -> Path:
    """[DRAFT/SCRATCH ONLY] Synthesize a 48kHz stereo procedural drone bed ducked across silence_windows.

    Do NOT ship as a final ambient bed: native-first-sound-recipes.md R6 forbids bare sine-wave drones
    in final deliveries (prefer real room tone or licensed/generated stems).
    """
    n = max(SR, int(math.ceil(total_dur * SR)))
    t = np.linspace(0.0, n / SR, n, dtype=np.float32)
    lfo = 0.65 + 0.35 * np.sin(2.0 * np.pi * 0.07 * t)
    drone = (
        0.55 * np.sin(2.0 * np.pi * base_freq * t)
        + 0.30 * np.sin(2.0 * np.pi * (base_freq * 1.498) * t)
        + 0.15 * np.sin(2.0 * np.pi * (base_freq * 2.0) * t)
    ) * lfo

    env = np.ones(n, dtype=np.float32)
    fade_n = min(n // 4, int(1.5 * SR))
    if fade_n > 0:
        env[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
        env[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)

    for s0, s1 in silence_windows or []:
        if s1 <= s0:
            continue
        i0 = max(0, int((s0 - 0.06) * SR))
        i1 = min(n, int((s1 + 0.06) * SR))
        env[i0:i1] = 0.0

    k_len = max(1, int(0.04 * SR))
    kernel = np.ones(k_len, dtype=np.float32) / k_len
    env = np.convolve(env, kernel, mode="same")

    sig = np.nan_to_num(drone * env * gain, nan=0.0, posinf=0.0, neginf=0.0)
    sig = np.clip(sig, -0.95, 0.95)
    pcm = (sig * 32767.0).astype(np.int16)
    stereo = np.stack([pcm, pcm], axis=-1).reshape(-1)
    out = Path(out_wav)
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as wf:
        wf.setparams((2, 2, SR, len(pcm), "NONE", "not compressed"))
        wf.writeframes(stereo.tobytes())
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    ap.add_argument("--events-json", required=True, help="JSON list of [ts, kind] or {ts, kind}")
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--pack", default="tech_editorial", choices=("tech_editorial", "investigative_docu", "cultural_essay"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--rhythm-sheet", default=None, help="Optional RHYTHM_SHEET.json to emit bgm_silence_filter")
    ap.add_argument("--no-budget", action="store_true")
    args = ap.parse_args(argv)
    raw = json.loads(Path(args.events_json).read_text(encoding="utf-8"))
    events = [(float(e["ts"]), str(e["kind"])) if isinstance(e, dict) else (float(e[0]), str(e[1])) for e in raw]
    out = build_sfx_track(args.duration, events, args.out, pack=args.pack, enforce_budget=not args.no_budget)
    windows: list[tuple[float, float]] = []
    if args.rhythm_sheet:
        sheet = json.loads(Path(args.rhythm_sheet).read_text(encoding="utf-8"))
        windows = extract_silence_windows(sheet)
    print(json.dumps({
        "out": str(out),
        "pack": args.pack,
        "events": len(events),
        "silence_windows": windows,
        "bgm_silence_filter": build_bgm_silence_filter(windows),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
