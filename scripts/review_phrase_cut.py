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
Optional: "shots_map": {"SRC-01": [[in, out], ...]} keeps every cut inside its source shot;
"crop": 0.88 zooms into the active (letterboxed) picture, removing burned-in subtitles (RFU10 allows <=20%);
a beat {"timeline": [["2008", "추격자"], ...], "vo": "...", "shots": null} draws a year-timeline card;
"rights": {...rfu fields...} and "intake": path feed the RFU gate. A BLOCK finding deletes master.mp4 and exits 1.
"review_only": true renders a private look-and-feel cut with long original-audio scenes. The RFU gate still runs
and its BLOCK findings are reported; the file is written as REVIEW_ONLY_NOT_FOR_UPLOAD.mp4 with a burned-in notice.
"style": "scene_led" applies review_scene_led.prepare (phrase merge, picture de-duplication) before rendering;
beats.json keeps the authored beats, beats.resolved.json records the shots actually used.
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
FONT = "/usr/share/fonts/truetype/nanum/NanumSquareB.ttf"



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


def timeline_card(items, out: Path):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    y = 500
    d.rectangle((0, y - 4, W, y + 4), fill=(120, 120, 120))
    for i, (year, label) in enumerate(items):
        x = int(W * (i + 0.5) / len(items))
        gold = i == len(items) - 1
        d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=(231, 76, 60) if gold else (196, 152, 70))
        d.text((x, y + 80), year, font=ImageFont.truetype(FONT, 72), fill=(255, 255, 255), anchor="mm")
        d.text((x, y - 90), label, font=ImageFont.truetype(FONT, 54),
               fill=(255, 90, 80) if gold else (210, 210, 210), anchor="mm")
    im.save(out)


def level(path: Path, target_db=-16.0):
    """Gain the wav so its loud parts (75th percentile of 100ms RMS) sit at target_db."""
    import numpy as np
    from scipy.io import wavfile
    rate, x = wavfile.read(path)
    x = x.astype(float) / 32768
    n = rate // 10
    db = [20 * np.log10(np.sqrt((x[i:i + n] ** 2).mean()) + 1e-9) for i in range(0, len(x) - n, n)]
    y = x * 10 ** (min(24.0, target_db - float(np.percentile(db, 85 if target_db > -20 else 75))) / 20)
    y = np.tanh(y / 0.9) * 0.9  # soft limit peaks
    wavfile.write(path, rate, (y * 32767).astype(np.int16))


def ts(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def rfu_gate(spec, work: Path, timeline, total):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import review_fairuse_lint as rfu

    events = []
    for i, x in enumerate(timeline):
        source, rng = x["shot"].split("@")
        a = float(rng.split("-")[0])
        events.append({"event_id": f"EV-{i:03d}", "kind": "dx_quote" if x["type"] == "dx" else
                       ("title_card" if source == "card" else "source_clip"),
                       "tl_start_s": x["start"], "tl_end_s": x["start"] + x["dur"], "source_id": source,
                       "src_in_s": a, "src_out_s": a + x["dur"], "mute_source_audio": x["type"] == "vo",
                       "vocal_band_filter": x["type"] == "dx" and not spec.get("review_only"), "vo_paused": True, "mirror_flip": False,
                       "crop_loss_pct": round(100 * (1 - spec.get("crop", 1.0)), 1), "speed": 1.0})
    intake = json.loads(Path(spec["intake"]).read_text()) if spec.get("intake") else {}
    edl = {"submode": "review_summary", "archetype": "kr_story_walkthrough", "clip_only_story": True,
           "duration_s": total, "events": events, **spec.get("rights", {}),
           "vo_segments": [{"kind": "vo", "start_s": x["start"], "end_s": x["start"] + x["dur"]}
                           for x in timeline if x["type"] == "vo"]}
    edl["ambient_beds"] = [{"source_id": x, "src_in_s": a, "src_out_s": b, "gain_db": -18.0,
                            "dialogue_free": True, "music_free": True} for x, a, b in spec.get("ambient", [])]
    (work / "edl.json").write_text(json.dumps(edl, ensure_ascii=False, indent=1))
    report = rfu.lint_review_edl(edl, intake=intake)
    (work / "fairuse-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    return report


def main(spec_path: Path):
    spec = json.loads(spec_path.read_text())
    work = spec_path.parent
    (work / "tmp").mkdir(exist_ok=True)
    prepared = {}
    if spec.get("style") == "scene_led":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import review_scene_led
        prepared = review_scene_led.prepare(spec)
        (work / "beats.resolved.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    src = spec["sources"]
    review = bool(spec.get("review_only"))
    if review:
        spec["stamp"] = "검토용 · 게시 불가 (공정이용 검사 미통과)"
    video_parts, audio_parts, events, timeline = [], [], [], []
    t = 0.0

    used = []

    def add_video(source, start, length, zoom=False, reuse_ok=False):
        end = None
        # dialogue blocks (reuse_ok) keep the source's own editing: never clamp them to one shot
        for a, b in [] if reuse_ok else spec.get("shots_map", {}).get(source, []):
            if a - 0.05 <= start < b:
                # never run into the next shot: slide the in-point back, freeze the last frame if the shot is too short
                end = b - 0.06
                start = max(a + 0.04, min(start, end - length))
                break
        if not reuse_ok:
            for s2, a2, b2 in used:
                if s2 == source and min(start + length, b2) - max(start, a2) > 0.5:
                    print(f"WARN reused footage {source}@{start:.1f}")
            used.append((source, start, start + length))
        out = work / "tmp" / f"v{len(video_parts):04d}.mp4"
        frames = max(2, round((t + length) * FPS) - round(t * FPS))  # no cumulative rounding drift
        z = "scale=2074:1166,crop=1920:1080," if zoom else ""
        k = spec.get("crop")
        if k:
            z = f"crop=1920:800:0:140,crop=trunc(iw*{k}/2)*2:trunc(ih*{k}/2)*2:(iw-ow)/2:0,scale=1920:800,pad=1920:1080:0:140,"
        limit = ["-t", f"{max(0.1, end - start):.3f}"] if end else []
        run("ffmpeg", "-y", "-ss", f"{start:.3f}", *limit, "-i", src[source], "-an", "-vf",
            f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,{z}fps={FPS},setsar=1,"
            f"tpad=stop_mode=clone:stop_duration=8", "-frames:v", frames, "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "19", "-pix_fmt", "yuv420p", out)
        video_parts.append(out)
        return frames / FPS

    def add_audio(inp, start, length, extra="anull"):
        out = work / "tmp" / f"a{len(audio_parts):04d}.wav"
        run("ffmpeg", "-y", "-ss", f"{start:.3f}", "-i", inp, "-vn", "-af",
            f"{extra},aresample=48000,apad", "-ac", "2", "-t", f"{length:.4f}", "-c:a", "pcm_s16le", out)
        audio_parts.append(out)

    sections = []
    for bi, beat in enumerate(spec["beats"]):
        if beat.get("section"):
            sections.append((t, beat["section"]))
        if "vo" in beat:
            phrases = [p.strip() for p in beat["vo"].split("/")]
            shots = beat["shots"] or ["card@0"] * len(phrases)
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
                if source == "card":
                    png = work / "tmp" / f"card{bi}.png"
                    timeline_card(beat["timeline"], png)
                    frames = max(2, round((t + length) * FPS) - round(t * FPS))
                    out = work / "tmp" / f"v{len(video_parts):04d}.mp4"
                    run("ffmpeg", "-y", "-loop", "1", "-framerate", FPS, "-i", png, "-frames:v", frames,
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", out)
                    video_parts.append(out)
                    real = frames / FPS
                else:
                    real = add_video(source, float(start), length, zoom=beat.get("zoom", False))
                add_audio(wav, cuts[i], real)
                events.append((t, t + real, "BIG" if "*" in phrase else "VO", phrase))
                timeline.append({"type": "vo", "start": round(t, 3), "dur": round(real, 3), "shot": shots[i], "text": plain[i]})
                t += real
        else:
            source, rng = beat["dx"].split("@")
            a, b = (float(x) for x in rng.split("-"))
            if b - a > 5.5 and not review:
                raise SystemExit(f"beat {bi}: dialogue {b - a:.1f}s exceeds the 5.5s cap (RFU04); "
                                 'long scene blocks need "review_only": true')
            if timeline and timeline[-1]["type"] == "dx" and not review:
                raise SystemExit(f"beat {bi}: back-to-back dialogue blocks (RFU14)")
            # cut the dialogue block where the camera cuts anyway; the source keeps its own editing
            real = add_video(source, a, b - a, reuse_ok=True)
            add_audio(src[source], a, real, "highpass=f=50,afade=t=in:d=0.05" if review
                      else "highpass=f=160,lowpass=f=4200,afftdn=nf=-22")
            level(audio_parts[-1])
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
    # ambience bed under narration only: dialogue-free stretches of the film clips, looped, ~-34 dB
    beds = spec.get("ambient", [])
    if beds:
        import numpy as np
        from scipy.io import wavfile
        loops = []
        for j, (source, a, b) in enumerate(beds):
            out = work / "tmp" / f"bed{j}.wav"
            run("ffmpeg", "-y", "-ss", a, "-to", b, "-i", src[source], "-vn", "-ac", "2", "-ar", "48000",
                "-af", "afade=t=in:d=0.4,areverse,afade=t=in:d=0.4,areverse", "-c:a", "pcm_s16le", out)
            level(out, -34.0)
            loops.append(wavfile.read(out)[1])
        loop = np.concatenate(loops)
        pos = 0
        for item, part in zip(timeline, audio_parts):
            if item["type"] != "vo":
                continue
            rate, x = wavfile.read(part)
            bed = np.take(loop, range(pos, pos + len(x)), axis=0, mode="wrap")
            wavfile.write(part, rate, np.clip(x.astype(int) + bed.astype(int), -32768, 32767).astype(np.int16))
            pos += len(x)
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
           style("STAMP", 26, "&H00C8C8C8", "&H00000000", 1, 1, 24, 1),
           style("TAG", 54, "&H00FFFFFF", "&H00000000", 1, 2, 34, 9),
           style("SECTION", 42, "&H0000E0FF", "&H00000000", 1, 3, 82, 7),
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
    if spec.get("title_tag"):
        ass.append(f"Dialogue: 2,{ts(0)},{ts(total - end_len)},TAG,,0,0,0,,{spec['title_tag']}")
    for i, (start, name) in enumerate(sections):
        stop = sections[i + 1][0] if i + 1 < len(sections) else total - end_len
        ass.append(f"Dialogue: 2,{ts(start)},{ts(stop)},SECTION,,0,0,0,,# {name}")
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
    report = rfu_gate(spec, work, timeline, total)
    if review:
        (work / "master.mp4").replace(work / "REVIEW_ONLY_NOT_FOR_UPLOAD.mp4")
    elif not report["ok"]:
        (work / "master.mp4").unlink()
        raise SystemExit("RFU BLOCK: " + "; ".join(f["message"] for f in report["findings"] if f["severity"] == "BLOCK")[:600])
    (work / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1))
    d = sorted(x["dur"] for x in timeline if x["type"] == "vo")
    share = {k: round(sum(x["dur"] for x in timeline if x["type"] == kind) / total, 3)
             for k, kind in (("original_ratio", "dx"), ("narration_ratio", "vo"))}
    print(json.dumps({**share, **prepared, "ok": True, "duration": round(dur(work / ("REVIEW_ONLY_NOT_FOR_UPLOAD.mp4" if review else "master.mp4")), 2), "rfu_ok": report["ok"], "vo_cuts": len(d),
                      "vo_median": d[len(d) // 2], "rfu_warn": report["warn_count"], "dx_blocks": sum(x["type"] == "dx" for x in timeline)}))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
