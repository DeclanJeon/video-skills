#!/usr/bin/env python3
"""Post-production audio mixer for DES-15 silent animatics:
Synthesizes cut-accurate Foley/SFX from index.csv and mixes post BGM with Deadpan Hold silence cuts + loudnorm.
"""
from __future__ import annotations

import argparse
import csv
import math
import random
import struct
import subprocess
import wave
from pathlib import Path

SR = 48000


def run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr[-1000:]}")


def add_sample(buf: list[float], idx: int, val: float) -> None:
    if 0 <= idx < len(buf):
        buf[idx] += val


def synth_footsteps(buf: list[float], start_s: float, dur_s: float, interval_s: float = 0.55) -> None:
    t = 0.08
    rng = random.Random(42)
    while t < dur_s - 0.12:
        s0 = int((start_s + t) * SR)
        n = int(0.14 * SR)
        for i in range(n):
            dt = i / SR
            env = math.exp(-dt * 28.0)
            thud = math.sin(2 * math.pi * (95.0 - 45.0 * dt / 0.14) * dt) * 0.55
            grit = (rng.uniform(-1, 1)) * 0.18 * math.exp(-dt * 45.0)
            add_sample(buf, s0 + i, (thud + grit) * env * 0.7)
        t += interval_s


def synth_electric_arc(buf: list[float], start_s: float, dur_s: float) -> None:
    rng = random.Random(101)
    s0 = int(start_s * SR)
    n = int(dur_s * SR)
    for i in range(n):
        dt = i / SR
        buzz = math.sin(2 * math.pi * 120.0 * dt) * 0.12 + math.sin(2 * math.pi * 240.0 * dt) * 0.08
        crackle = rng.uniform(-0.85, 0.85) if rng.random() < 0.035 else (rng.uniform(-0.2, 0.2) if rng.random() < 0.25 else 0.0)
        env = min(1.0, dt / 0.05) * min(1.0, (dur_s - dt) / 0.1)
        add_sample(buf, s0 + i, (buzz + crackle) * env * 0.65)


def synth_power_down(buf: list[float], start_s: float, dur_s: float) -> None:
    s0 = int(start_s * SR)
    n = int(min(dur_s, 1.1) * SR)
    phase = 0.0
    for i in range(n):
        dt = i / SR
        freq = max(38.0, 420.0 * math.exp(-dt * 2.8))
        phase += 2 * math.pi * freq / SR
        env = math.exp(-dt * 2.2)
        click = 0.6 if i < 200 else 0.0
        add_sample(buf, s0 + i, (math.sin(phase) * 0.45 + click * math.exp(-dt * 80)) * env)


def synth_impact(buf: list[float], start_s: float, dur_s: float) -> None:
    rng = random.Random(7)
    s0 = int(start_s * SR)
    n = int(min(dur_s + 0.4, 1.2) * SR)
    phase = 0.0
    for i in range(n):
        dt = i / SR
        freq = 110.0 * math.exp(-dt * 6.0) + 28.0
        phase += 2 * math.pi * freq / SR
        sub = math.sin(phase) * math.exp(-dt * 4.5) * 0.9
        debris = rng.uniform(-1, 1) * math.exp(-dt * 7.5) * 0.65
        add_sample(buf, s0 + i, max(-0.98, min(0.98, sub + debris)))


def synth_wood_tap(buf: list[float], start_s: float, dur_s: float) -> None:
    s0 = int((start_s + min(0.25, dur_s * 0.35)) * SR)
    n = int(0.12 * SR)
    for i in range(n):
        dt = i / SR
        env = math.exp(-dt * 55.0)
        tone = (
            math.sin(2 * math.pi * 1150.0 * dt) * 0.5
            + math.sin(2 * math.pi * 2380.0 * dt) * 0.3
            + math.sin(2 * math.pi * 420.0 * dt) * 0.25
        )
        add_sample(buf, s0 + i, tone * env * 0.75)


def synth_metal_crumple(buf: list[float], start_s: float, dur_s: float) -> None:
    rng = random.Random(33)
    s0 = int((start_s + 0.3) * SR)
    n = int(min(0.9, dur_s - 0.3) * SR)
    for i in range(max(0, n)):
        dt = i / SR
        crunch = (math.sin(2 * math.pi * 680 * dt) * 0.25 + rng.uniform(-0.5, 0.5)) * math.exp(-dt * 5.0)
        add_sample(buf, s0 + i, crunch * 0.55)


def synth_inhale_sting(buf: list[float], start_s: float, dur_s: float) -> None:
    rng = random.Random(99)
    s0 = int(start_s * SR)
    n = int(min(0.45, dur_s) * SR)
    for i in range(n):
        dt = i / SR
        env = math.sin(math.pi * dt / max(0.05, n / SR))
        breath = rng.uniform(-0.22, 0.22) * env
        shimmer = math.sin(2 * math.pi * 880.0 * dt) * 0.08 * env
        add_sample(buf, s0 + i, breath + shimmer)


def write_wav(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        frames = bytearray()
        for s in samples:
            clamped = max(-0.98, min(0.98, s))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))


def mix_episode(project_dir: Path, bgm_path: Path, bgm_start_s: float, video_in: Path, video_out: Path) -> None:
    index_path = project_dir / "04_board" / "index.csv"
    with index_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    total_dur = max(float(r["t_end"]) for r in rows)
    sfx_buf = [0.0] * int(math.ceil(total_dur * SR) + SR)
    hold_windows: list[tuple[float, float]] = []

    for r in rows:
        ts = float(r["t_start"])
        te = float(r["t_end"])
        dur = te - ts
        sfx = (r.get("sfx") or "").upper()
        cam = (r.get("camera") or "").lower()

        if "NONE-HOLD" in sfx or "정지 홀드" in cam or "deadpan" in cam:
            hold_windows.append((ts, te))
        elif "FOOTSTEP" in sfx:
            synth_footsteps(sfx_buf, ts, dur)
        elif "ELECTRIC" in sfx:
            synth_electric_arc(sfx_buf, ts, dur)
        elif "POWER-DOWN" in sfx:
            synth_power_down(sfx_buf, ts, dur)
        elif "BREACH" in sfx or "IMPACT" in sfx:
            synth_impact(sfx_buf, ts, dur)
        elif "WOOD" in sfx:
            synth_wood_tap(sfx_buf, ts, dur)
        elif "METAL" in sfx:
            synth_metal_crumple(sfx_buf, ts, dur)
        elif "INHALE" in sfx:
            synth_inhale_sting(sfx_buf, ts, dur)

    sfx_wav = project_dir / "06_animatic" / "sfx_track.wav"
    write_wav(sfx_wav, sfx_buf)

    hold_cond = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in hold_windows)
    bgm_vol = f"volume='if({hold_cond},0.015,0.24)':eval=frame" if hold_cond else "volume=0.24"

    fade_out_st = max(0.0, total_dur - 1.5)
    filter_complex = (
        f"[1:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo[sfx];"
        f"[2:a]atrim=start={bgm_start_s}:duration={total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"aformat=sample_rates=48000:channel_layouts=stereo,"
        f"afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_st:.3f}:d=1.5,{bgm_vol}[bgm];"
        f"[sfx][bgm]amix=inputs=2:duration=first:normalize=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )

    run([
        "ffmpeg", "-y",
        "-i", str(video_in),
        "-i", str(sfx_wav),
        "-i", str(bgm_path),
        "-filter_complex", filter_complex,
        "-map", "0:v:0",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
        "-shortest",
        str(video_out),
    ])
    print(f"Mixed audio -> {video_out}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Mix Foley SFX + post BGM with Deadpan Hold cuts for DES-15 animatics.")
    parser.add_argument("project_dir", type=Path)
    parser.add_argument("--bgm", type=Path, required=True)
    parser.add_argument("--bgm-start", type=float, default=0.0)
    parser.add_argument("--in-mp4", type=str, required=True)
    parser.add_argument("--out-mp4", type=str, required=True)
    args = parser.parse_args()
    mix_episode(
        args.project_dir,
        args.bgm,
        args.bgm_start,
        args.project_dir / "06_animatic" / args.in_mp4,
        args.project_dir / "06_animatic" / args.out_mp4,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
