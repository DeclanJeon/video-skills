#!/usr/bin/env python3
"""Build a 1920x1080 24fps silent animatic MP4 from DES-15 index.csv + panel PNGs."""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
from pathlib import Path


def run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr[-1000:]}")


def make_motion_filter(camera: str, transition_out: str, frames: int, ink_contrast: bool, aspect: str = "16:9", fps: float = 24.0) -> str:
    cam = camera.lower()
    fps_txt = f"{float(fps):g}"
    grade = ",eq=contrast=1.20:brightness=-0.02" if ink_contrast else ""
    fade = ""
    if "fade" in transition_out.lower() and frames > int(round(fps)):
        fade_span = int(round(fps))
        fade_start = max(0, frames - fade_span)
        fade = f",fade=t=out:st={fade_start/float(fps):.3f}:d=1.0"

    if aspect == "9:16":
        out_res, w4, h4, w2, h2 = "1080x1920", 2160, 3840, 1296, 2304
        out_w, out_h = 1080, 1920
    else:
        out_res, w4, h4, w2, h2 = "1920x1080", 3840, 2160, 2304, 1296
        out_w, out_h = 1920, 1080

    fit_4k = f"scale={w4}:{h4}:force_original_aspect_ratio=increase:flags=lanczos,crop={w4}:{h4},setsar=1"
    fit_2k = f"scale={w2}:{h2}:force_original_aspect_ratio=increase:flags=lanczos,crop={w2}:{h2},setsar=1"

    if "crash zoom" in cam or "shake" in cam:
        return (
            f"{fit_4k},"
            f"zoompan=z='1.0+0.35*on/{frames}':"
            f"x='iw/2-(iw/zoom/2)+20*sin(on*2.8)*exp(-on/6)':"
            f"y='ih/2-(ih/zoom/2)+16*cos(on*3.4)*exp(-on/6)':"
            f"d={frames}:s={out_res}:fps={fps_txt}{grade}{fade}"
        )
    if "snap" in cam or "blackout" in cam:
        return (
            f"{fit_4k},"
            f"zoompan=z='if(lt(on,4),1.0+0.08*on/4,1.08)':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={out_res}:fps={fps_txt}{grade}{fade}"
        )
    if "tilt-up" in cam or "low angle" in cam:
        return (
            f"{fit_2k},"
            f"zoompan=z='1.16':x='iw/2-(iw/zoom/2)':"
            f"y='(ih-ih/zoom)*(1-on/{frames})':"
            f"d={frames}:s={out_res}:fps={fps_txt}{grade}{fade}"
        )
    if "pan right" in cam:
        return (
            f"{fit_2k},"
            f"zoompan=z='1.15':x='(iw-iw/zoom)*on/{frames}':"
            f"y='ih/2-(ih/zoom/2)':d={frames}:s={out_res}:fps={fps_txt}{grade}{fade}"
        )
    if "pan left" in cam:
        return (
            f"{fit_2k},"
            f"zoompan=z='1.12':x='(iw-iw/zoom)*(1-on/{frames})':"
            f"y='ih/2-(ih/zoom/2)':d={frames}:s={out_res}:fps={fps_txt}{grade}{fade}"
        )
    if "pull-back" in cam or "pull back" in cam:
        return (
            f"{fit_4k},"
            f"zoompan=z='1.12-0.12*on/{frames}':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={out_res}:fps={fps_txt}{grade}{fade}"
        )
    if "zoom" in cam or "push" in cam or "tight close-up" in cam:
        delta = 0.18 if "tight" in cam or "crash" in cam else 0.12
        return (
            f"{fit_4k},"
            f"zoompan=z='1.0+{delta}*on/{frames}':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={out_res}:fps={fps_txt}{grade}{fade}"
        )
    return f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase:flags=lanczos,crop={out_w}:{out_h},setsar=1{grade}{fade}"


def make_audio_filter(sfx: str, ambience: str, dur: float) -> str:
    """무성 애니매틱용 무음 트랙을 생성한다(실제 AMB/SFX 믹싱은 포스트프로덕션 전담)."""
    return f"anullsrc=r=48000:cl=stereo:d={dur}"


def _expand_panels(raw: str, cut_id: str) -> list[str]:
    out: list[str] = []
    for part in (raw or "").split(";"):
        tok = part.strip()
        if not tok:
            continue
        if tok.startswith("P") and tok[1:].isdigit():
            out.append(f"{cut_id}-{tok}")
        else:
            out.append(tok)
    return out


def build_animatic(project_dir: Path, out_name: str, ink_contrast: bool, aspect: str | None = None) -> Path:
    root = project_dir.resolve()
    index_path = root / "04_board" / "index.csv"
    header_path = root / "04_board" / "index-header.json"
    if aspect is None and header_path.exists():
        aspect = json.loads(header_path.read_text(encoding="utf-8")).get("aspect") or "16:9"
    aspect = aspect or "16:9"
    panels_dir = root / "05_panels"
    tmp_dir = root / "06_animatic" / "clips"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = root / "06_animatic" / out_name

    with index_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    clip_paths: list[Path] = []
    for row in rows:
        cut_id = row["cut"].strip()
        panel_ids = _expand_panels(row["panels"], cut_id)
        t_start = float(row["t_start"])
        t_end = float(row["t_end"])
        dur = round(t_end - t_start, 3)
        frames = max(1, int(round(dur * 24)))
        img_paths = [panels_dir / f"{pid}.png" for pid in panel_ids]
        for img_path in img_paths:
            if not img_path.exists():
                raise FileNotFoundError(f"Missing panel image: {img_path}")
        clip_path = tmp_dir / f"{cut_id}.mp4"
        af = make_audio_filter(row.get("sfx", ""), row.get("ambience", ""), dur)
        if len(img_paths) == 1:
            vf = make_motion_filter(row.get("camera", ""), row.get("transition_out", ""), frames, ink_contrast, aspect)
            run([
                "ffmpeg", "-y",
                "-loop", "1", "-t", f"{dur:.3f}", "-i", str(img_paths[0]),
                "-f", "lavfi", "-i", af,
                "-vf", vf,
                "-t", f"{dur:.3f}",
                "-r", "24",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
                "-shortest",
                str(clip_path),
            ])
        else:
            k = len(img_paths)
            base_f, rem = divmod(frames, k)
            sub_frames = [base_f + (1 if i < rem else 0) for i in range(k) if base_f + (1 if i < rem else 0) > 0]
            sub_paths: list[Path] = []
            for idx, (img_path, sf) in enumerate(zip(img_paths[:len(sub_frames)], sub_frames)):
                sub_mp4 = tmp_dir / f"{cut_id}_p{idx:02d}.mp4"
                sub_dur = round(sf / 24.0, 4)
                trans = row.get("transition_out", "") if idx == len(sub_frames) - 1 else "cut"
                vf = make_motion_filter(row.get("camera", ""), trans, sf, ink_contrast, aspect)
                run([
                    "ffmpeg", "-y",
                    "-loop", "1", "-t", f"{sub_dur:.4f}", "-i", str(img_path),
                    "-vf", vf,
                    "-t", f"{sub_dur:.4f}", "-frames:v", str(sf), "-r", "24",
                    "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18",
                    str(sub_mp4),
                ])
                sub_paths.append(sub_mp4)
            sub_txt = tmp_dir / f"{cut_id}_subs.txt"
            sub_txt.write_text("".join(f"file '{p}'\n" for p in sub_paths), encoding="utf-8")
            run([
                "ffmpeg", "-y",
                "-f", "concat", "-safe", "0", "-i", str(sub_txt),
                "-f", "lavfi", "-i", af,
                "-t", f"{dur:.3f}", "-frames:v", str(frames), "-r", "24",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
                "-shortest",
                str(clip_path),
            ])
        clip_paths.append(clip_path)

    concat_txt = tmp_dir / "concat.txt"
    concat_txt.write_text("".join(f"file '{p}'\n" for p in clip_paths), encoding="utf-8")
    run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
        str(out_mp4),
    ])
    return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Build silent animatic MP4 from DES-15 index.csv and panel PNGs.")
    parser.add_argument("project_dir", type=Path, help="Project directory containing 04_board/index.csv and 05_panels/")
    parser.add_argument("--out", default="silent_animatic.mp4", help="Output filename inside 06_animatic/")
    parser.add_argument("--no-ink-contrast", action="store_true", help="Disable B&W ink contrast boost")
    args = parser.parse_args()
    out_mp4 = build_animatic(args.project_dir, args.out, not args.no_ink_contrast)
    print(f"Built animatic: {out_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
