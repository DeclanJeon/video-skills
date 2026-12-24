#!/usr/bin/env python3
"""Phrase-synced review editor: one narration phrase = one cut, dialogue blocks with original audio.

This is the structure measured on G Movie uploads (cold open ~1.9s median shots, every few phrases a
big red-keyword caption that replaces the small one, original dialogue played between narration).

Usage: review_phrase_cut.py PROJECT/06_test/<name>/beats.json
beats.json:
  {"sources": {"SRC-01": path, ...}, "voice_id": "...", "tempo": 1.15, "bgm": path,
   "stamp": "...", "end_card": {"title": "...", "subtitle": "...", "footer": "..."},
   "beats": [
     {"vo": "첫 구절 / *강조* 구절", "shots": ["SRC-03@4.3", "SRC-01@45.9"]},       # one shot per phrase
     {"dx": "SRC-04@40.0-51.0", "subs": [[40.0, 41.0, "범석", "대사"], ...]}
   ]}
A phrase containing *...* is shown as a big caption with the starred part in red.
Needs TYPECAST_API_KEY. Writes master.mp4, captions.ass, timeline.json next to beats.json.
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

W, H, FPS = 1920, 1080, 30


def run(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} failed: {r.stderr[-600:]}")
    return r


def tts(text, voice_id, tempo, out: Path):
    """Typecast with word timestamps; cached by text+voice+tempo."""
    meta = out.with_suffix(".json")
    if meta.exists() and json.loads(meta.read_text()).get("key") == [text, voice_id, tempo]:
        return json.loads(meta.read_text())["words"]
    body = {"voice_id": voice_id, "text": text, "model": "ssfm-v30", "language": "kor",
            "prompt": {"emotion_type": "preset", "emotion_preset": "normal"},
            "output": {"audio_format": "wav", "audio_tempo": tempo, "target_lufs": -16, "remove_silence_ms": 90}}
    req = urllib.request.Request("https://api.typecast.ai/v1/text-to-speech/with-timestamps",
                                 data=json.dumps(body).encode(),
                                 headers={"X-API-KEY": os.environ["TYPECAST_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.load(r)
    out.write_bytes(base64.b64decode(d["audio"]))
    meta.write_text(json.dumps({"key": [text, voice_id, tempo], "words": d["words"]}, ensure_ascii=False))
    return d["words"]


def dur(path):
    return float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path).stdout)


def ts(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def main(spec_path: Path):
    spec = json.loads(spec_path.read_text())
    work = spec_path.parent
    (work / "tmp").mkdir(exist_ok=True)
    src = spec["sources"]
    video_parts, audio_parts, events, timeline = [], [], [], []
    t = 0.0

    def add_video(source, start, length, zoom=False):
        out = work / "tmp" / f"v{len(video_parts):04d}.mp4"
        frames = max(2, round((t + length) * FPS) - round(t * FPS))  # no cumulative rounding drift
        z = "scale=2074:1166,crop=1920:1080," if zoom else ""
        run("ffmpeg", "-y", "-ss", f"{start:.3f}", "-i", src[source], "-an", "-vf",
            f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,{z}fps={FPS},setsar=1,"
            f"tpad=stop_mode=clone:stop_duration=3", "-frames:v", frames, "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "19", "-pix_fmt", "yuv420p", out)
        video_parts.append(out)
        return frames / FPS

    def add_audio(inp, start, length, extra="anull"):
        out = work / "tmp" / f"a{len(audio_parts):04d}.wav"
        run("ffmpeg", "-y", "-ss", f"{start:.3f}", "-i", inp, "-vn", "-af",
            f"{extra},aresample=48000,apad", "-ac", "2", "-t", f"{length:.4f}", "-c:a", "pcm_s16le", out)
        audio_parts.append(out)

    for bi, beat in enumerate(spec["beats"]):
        if "vo" in beat:
            phrases = [p.strip() for p in beat["vo"].split("/")]
            shots = beat["shots"]
            if len(shots) != len(phrases):
                raise SystemExit(f"beat {bi}: {len(phrases)} phrases but {len(shots)} shots")
            plain = [p.replace("*", "") for p in phrases]
            wav = work / "tmp" / f"tts{bi:03d}.wav"
            words = tts(" ".join(plain), spec["voice_id"], spec["tempo"], wav)
            total = dur(wav)
            # phrase boundaries = start time of each phrase's first word
            counts = [len(p.split()) for p in plain]
            if len(words) != sum(counts):
                weights = [len(p) for p in plain]
                cuts = [total * sum(weights[:i]) / sum(weights) for i in range(len(plain))]
            else:
                cuts = [words[sum(counts[:i])]["start"] for i in range(len(plain))]
            cuts[0] = 0.0
            cuts.append(total + beat.get("pause", 0.12))
            for i, phrase in enumerate(phrases):
                length = cuts[i + 1] - cuts[i]
                source, start = shots[i].split("@")
                real = add_video(source, float(start), length, zoom=beat.get("zoom", False))
                add_audio(wav, cuts[i], real)
                events.append((t, t + real, "BIG" if "*" in phrase else "VO", phrase))
                timeline.append({"type": "vo", "start": round(t, 3), "dur": round(real, 3), "shot": shots[i], "text": plain[i]})
                t += real
        else:
            source, rng = beat["dx"].split("@")
            a, b = (float(x) for x in rng.split("-"))
            if b - a > 5.5:
                raise SystemExit(f"beat {bi}: dialogue {b - a:.1f}s exceeds the 5.5s cap (RFU04)")
            if timeline and timeline[-1]["type"] == "dx":
                raise SystemExit(f"beat {bi}: back-to-back dialogue blocks (RFU14)")
            # cut the dialogue block where the camera cuts anyway; the source keeps its own editing
            real = add_video(source, a, b - a)
            add_audio(src[source], a, real, "highpass=f=160,lowpass=f=4200,afftdn=nf=-22,loudnorm=I=-16:TP=-1.5,afade=t=in:d=0.08")
            for s0, s1, who, line in beat.get("subs", []):
                events.append((t + s0 - a, t + min(s1, b) - a, "DX", f"{line}"))
            timeline.append({"type": "dx", "start": round(t, 3), "dur": round(real, 3), "shot": beat["dx"]})
            t += real

    card = spec["end_card"]
    end_len = 4.0
    out = work / "tmp" / f"v{len(video_parts):04d}.mp4"
    run("ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x08090d:s={W}x{H}:r={FPS}", "-t", end_len,
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", out)
    video_parts.append(out)
    silence = work / "tmp" / "tail.wav"
    run("ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", end_len, "-c:a", "pcm_s16le", silence)
    audio_parts.append(silence)
    events.append((t, t + end_len, "TITLE", card["title"]))
    events.append((t, t + end_len, "SUB", card["subtitle"]))
    events.append((t, t + end_len, "FOOT", card["footer"]))
    total = t + end_len

    # ASS. Caption boxes sit over the lower part of the picture, where trailers burn their own subtitles.
    style = lambda n, size, colour, back, border, outline, mv, align=2: (
        f"Style: {n},NanumSquare,{size},{colour},&H000000FF,&H00000000,{back},-1,0,0,0,100,100,0,0,{border},{outline},0,{align},60,60,{mv},1")
    ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           style("VO", 46, "&H00FFFFFF", "&H00000000", 3, 12, 196),
           style("DX", 46, "&H0066E8FF", "&H00000000", 3, 12, 196),
           style("BIG", 92, "&H00FFFFFF", "&H90000000", 1, 6, 180),
           style("STAMP", 34, "&H00FFFFFF", "&H00000000", 1, 2, 34, 7),
           style("TITLE", 130, "&H00FFFFFF", "&H00000000", 1, 0, 0, 5),
           style("SUB", 52, "&H004ED8FF", "&H00000000", 1, 0, 330),
           style("FOOT", 26, "&H00A0A8B4", "&H00000000", 1, 0, 60),
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for s0, s1, kind, text in events:
        if kind == "BIG":
            text = re.sub(r"\*(.+?)\*", lambda m: "{\\c&H3A3AFF&}" + m.group(1) + "{\\c&HFFFFFF&}", text)
        ass.append(f"Dialogue: 1,{ts(s0)},{ts(s1)},{kind},,0,0,0,,{text}")
    if spec.get("stamp"):
        ass.append(f"Dialogue: 2,{ts(0)},{ts(total - end_len)},STAMP,,0,0,0,,{spec['stamp']}")
    (work / "captions.ass").write_text("\n".join(ass) + "\n", encoding="utf-8")

    for name, parts in (("v.txt", video_parts), ("a.txt", audio_parts)):
        (work / "tmp" / name).write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", work / "tmp" / "v.txt", "-c", "copy", work / "tmp" / "video.mp4")
    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", work / "tmp" / "a.txt", "-c", "copy", work / "tmp" / "voice.wav")
    mix = ("[2:a]volume=-20dB,aresample=48000[b];[b][1:a]sidechaincompress=threshold=0.05:ratio=4:release=300[d];"
           "[1:a][d]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.0:LRA=7[a]")
    esc = str(work / "captions.ass").replace(":", "\\:")
    run("ffmpeg", "-y", "-i", work / "tmp" / "video.mp4", "-i", work / "tmp" / "voice.wav", "-stream_loop", "-1", "-i", spec["bgm"],
        "-filter_complex", f"[0:v]ass={esc}[v];{mix}", "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-ar", "48000", "-movflags", "+faststart", work / "master.mp4")
    (work / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1))
    d = sorted(x["dur"] for x in timeline if x["type"] == "vo")
    print(json.dumps({"ok": True, "duration": round(dur(work / "master.mp4"), 2), "vo_cuts": len(d),
                      "vo_median": d[len(d) // 2], "dx_blocks": sum(x["type"] == "dx" for x in timeline)}))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
