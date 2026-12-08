"""Quantitative clip forensics: color HEX, dark pixel ratio, face framing, loudness, 4-axis queries."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from backends import analysis  # noqa: E402
from . import refuse  # noqa: E402

YUNET_MODEL = ROOT / "scripts" / "models" / "face_detection_yunet_2023mar.onnx"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _run(cmd: list[str], *, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def probe_video_meta(media: Path) -> dict[str, Any]:
    done = _run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate",
        "-of", "json", str(media),
    ])
    if done.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {media}: {done.stderr[-300:]}")
    info = json.loads(done.stdout)
    streams = info.get("streams") or []
    vstream = next((s for s in streams if s.get("codec_type") == "video"), {})
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fps_raw = str(vstream.get("r_frame_rate") or "30/1")
    num, _, den = fps_raw.partition("/")
    fps_val = round(float(num) / max(1.0, float(den or 1)), 3)
    return {
        "duration_s": round(float((info.get("format") or {}).get("duration") or 0.0), 3),
        "width": int(vstream.get("width") or 0),
        "height": int(vstream.get("height") or 0),
        "fps_rational": fps_raw,
        "fps": fps_val,
        "video_codec": vstream.get("codec_name"),
        "has_audio": astream is not None,
    }


def measure_loudness(media: Path) -> dict[str, Any]:
    done = _run(["ffmpeg", "-nostats", "-i", str(media), "-af", "ebur128=peak=true", "-f", "null", "-"])
    out = done.stdout + done.stderr
    if "Summary:" not in out:
        return {"measured": False, "reason": "no audio stream or ebur128 summary unavailable"}
    summary = out.split("Summary:")[-1]
    m_i = re.search(r"\bI:\s+(-?[0-9.]+|-inf)\s+LUFS", summary)
    m_p = re.search(r"Peak:\s+(-?[0-9.]+|-inf)\s+dBFS", summary)
    lufs = float(m_i.group(1).replace("-inf", "-70")) if m_i else -70.0
    peak = float(m_p.group(1).replace("-inf", "-120")) if m_p else -120.0
    return {"measured": True, "integrated_lufs": lufs, "true_peak_dbfs": peak}


def extract_sample_frames(media: Path, frames_dir: Path, *, num_samples: int = 6) -> list[Path]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    meta = probe_video_meta(media)
    dur = max(0.2, float(meta["duration_s"]))
    step = dur / (num_samples + 1)
    paths: list[Path] = []
    for idx in range(1, num_samples + 1):
        ts = round(step * idx, 3)
        target = frames_dir / f"frame_{idx:02d}.jpg"
        done = _run([
            "ffmpeg", "-y", "-ss", str(ts), "-i", str(media),
            "-frames:v", "1", "-q:v", "3", str(target),
        ])
        if done.returncode == 0 and target.is_file():
            paths.append(target)
    return paths


def measure_frames_color(frame_paths: list[Path]) -> dict[str, Any]:
    if not frame_paths:
        return {
            "dominant_hex": [],
            "dark_pixel_ratio": 0.0,
            "highlight_pixel_ratio": 0.0,
            "mean_luma": 0.0,
            "color_temp": 0.0,
            "saturation_pct": 0.0,
            "top_band_luma": 0.0,
            "center_band_luma": 0.0,
            "bottom_band_luma": 0.0,
        }
    bins: Counter[tuple[int, int, int]] = Counter()
    total_px = 0
    dark_px = 0
    hi_px = 0
    lumas: list[float] = []
    temps: list[float] = []
    sats: list[float] = []
    top_l: list[float] = []
    ctr_l: list[float] = []
    bot_l: list[float] = []

    for fp in frame_paths:
        arr = np.array(Image.open(fp).convert("RGB").resize((160, 90)), dtype=np.float32)
        h = arr.shape[0]
        y = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        total_px += y.size
        dark_px += int((y < 40.0).sum())
        hi_px += int((y > 215.0).sum())
        lumas.append(float(y.mean()))
        temps.append(float(arr[:, :, 0].mean() - arr[:, :, 2].mean()))
        mx = arr.max(axis=2)
        mn = arr.min(axis=2)
        sats.append(float(((mx - mn) / (mx + 1e-6)).mean() * 100.0))

        top_l.append(float(y[: max(1, int(h * 0.15)), :].mean()))
        ctr_l.append(float(y[int(h * 0.35): max(int(h * 0.35) + 1, int(h * 0.65)), :].mean()))
        bot_l.append(float(y[min(h - 1, int(h * 0.85)):, :].mean()))

        q = (arr.reshape(-1, 3) // 16).astype(int) * 16 + 8
        for r, g, b in q.tolist():
            bins[(min(255, r), min(255, g), min(255, b))] += 1

    top5 = [
        {"hex": f"#{r:02X}{g:02X}{b:02X}", "ratio": round(cnt / max(1, total_px), 4)}
        for (r, g, b), cnt in bins.most_common(5)
    ]
    return {
        "dominant_hex": top5,
        "dark_pixel_ratio": round(dark_px / max(1, total_px), 4),
        "highlight_pixel_ratio": round(hi_px / max(1, total_px), 4),
        "mean_luma": round(float(np.mean(lumas)), 2),
        "color_temp": round(float(np.mean(temps)), 2),
        "saturation_pct": round(float(np.mean(sats)), 2),
        "top_band_luma": round(float(np.mean(top_l)), 2),
        "center_band_luma": round(float(np.mean(ctr_l)), 2),
        "bottom_band_luma": round(float(np.mean(bot_l)), 2),
    }


def track_face_framing(frame_paths: list[Path]) -> dict[str, Any]:
    """Detect speaker face center for 9:16 crop reframing using YuNet, degrading cleanly to center."""
    if not frame_paths or not YUNET_MODEL.is_file():
        return {
            "backend": "center_fallback",
            "degraded": True,
            "degraded_reason": "YuNet model or sample frames unavailable",
            "faces_detected_frames": 0,
            "mean_center_x_norm": 0.5,
            "mean_eye_y_norm": 0.38,
            "mean_face_height_ratio": 0.0,
            "crop_x_ratio": 0.5,
        }
    try:
        import cv2
    except ImportError:
        return {
            "backend": "center_fallback",
            "degraded": True,
            "degraded_reason": "opencv-python not installed",
            "faces_detected_frames": 0,
            "mean_center_x_norm": 0.5,
            "mean_eye_y_norm": 0.38,
            "mean_face_height_ratio": 0.0,
            "crop_x_ratio": 0.5,
        }

    cx_list: list[float] = []
    ey_list: list[float] = []
    fh_list: list[float] = []
    for fp in frame_paths:
        img = cv2.imread(str(fp))
        if img is None:
            continue
        h, w = img.shape[:2]
        det = cv2.FaceDetectorYN.create(str(YUNET_MODEL), "", (w, h), score_threshold=0.6)
        _, faces = det.detect(img)
        if faces is None or len(faces) == 0:
            continue
        x, y, bw, bh = faces[0][:4]
        cx_list.append(float((x + bw / 2.0) / max(1, w)))
        ey_list.append(float((y + bh * 0.35) / max(1, h)))
        fh_list.append(float(bh / max(1, h)))

    if not cx_list:
        return {
            "backend": "yunet_no_face_fallback",
            "degraded": True,
            "degraded_reason": "no faces detected in sampled frames; defaulting to horizontal center 0.5",
            "faces_detected_frames": 0,
            "mean_center_x_norm": 0.5,
            "mean_eye_y_norm": 0.38,
            "mean_face_height_ratio": 0.0,
            "crop_x_ratio": 0.5,
        }

    cx = round(float(np.mean(cx_list)), 4)
    return {
        "backend": "yunet",
        "degraded": False,
        "faces_detected_frames": len(cx_list),
        "mean_center_x_norm": cx,
        "mean_eye_y_norm": round(float(np.mean(ey_list)), 4),
        "mean_face_height_ratio": round(float(np.mean(fh_list)), 4),
        "crop_x_ratio": max(0.15, min(0.85, cx)),
    }


def generate_four_axis_queries(
    clip_analysis: dict[str, Any],
    *,
    topic: str = "",
    metaphors: list[str] | None = None,
    target_format: str = "9:16 vertical shorts",
) -> dict[str, Any]:
    """GUIDE §4-2: Do NOT pre-lock a style word like 'cinematic'; derive 4-axis queries from clip forensics."""
    color_info = clip_analysis.get("color") or {}
    top_hex = [item["hex"] for item in (color_info.get("dominant_hex") or [])[:3]]
    dark_ratio = float(color_info.get("dark_pixel_ratio") or 0.0)
    tone_desc = "low-key dark studio" if dark_ratio >= 0.45 else "balanced natural studio"
    topic_term = topic.strip() or "talking head insight"
    metaphor_terms = [m.strip() for m in (metaphors or []) if m.strip()] or ["light vs shadow", "contrast", "focus"]
    return {
        "version": 1,
        "style_prelock_forbidden": True,
        "axes": {
            "topic": [topic_term, f"{topic_term} editorial visual"],
            "metaphor": metaphor_terms,
            "color": [*top_hex, tone_desc],
            "format": [target_format, "kinetic typography vertical video"],
        },
        "scoring_rubric": {
            "max_score": 9,
            "criteria": [
                {"name": "message_fit", "range": [0, 3], "desc": "메시지·은유 일치"},
                {"name": "video_suitability", "range": [0, 3], "desc": "영상 B-roll 적합성"},
                {"name": "vertical_readability", "range": [0, 3], "desc": "9:16 세로 화면 가독성"},
            ],
        },
    }


def analyze_clip(
    media: Path,
    out_dir: Path,
    *,
    rights_confirmed: bool,
    rights_statement: str = "",
    topic: str = "",
    metaphors: list[str] | None = None,
    existing_ass: Path | None = None,
    whisperx_words: Path | None = None,
    noise_db: float = -35.0,
    min_silence_s: float = 0.5,
) -> dict[str, Any]:
    if not rights_confirmed:
        refuse("ingest refused: --rights-confirmed is required for user-owned clips")
    media = Path(media)
    if not media.is_file():
        refuse(f"source video not found: {media}")

    analysis_dir = out_dir / "analysis"
    frames_dir = analysis_dir / "frames"
    analysis_dir.mkdir(parents=True, exist_ok=True)

    meta = probe_video_meta(media)
    loudness = measure_loudness(media) if meta["has_audio"] else {"measured": False, "reason": "no audio stream"}
    silences = analysis.detect_silences(media, noise_db=noise_db, min_silence_s=min_silence_s) if meta["has_audio"] else []
    analysis.write_json(
        analysis_dir / "silence_proposals.json",
        analysis.silence_document(media, silences, noise_db=noise_db, min_silence_s=min_silence_s),
    )

    frame_paths = extract_sample_frames(media, frames_dir, num_samples=6)
    color_metrics = measure_frames_color(frame_paths)
    framing = track_face_framing(frame_paths)

    if meta["has_audio"]:
        wav = analysis.extract_audio(media, analysis_dir / "source.wav")
        transcript_doc = analysis.transcribe_words_auto(
            wav,
            whisperx_words_path=whisperx_words,
            existing_ass=existing_ass,
        )
    else:
        transcript_doc = {"version": 1, "backend": "none", "available": False, "reason": "no audio stream", "words": []}

    t_name = "transcript.words.json" if transcript_doc.get("available") else "transcript.unavailable.json"
    analysis.write_json(analysis_dir / t_name, transcript_doc)

    words = transcript_doc.get("words") or []
    speaking_dur = max(0.5, float(meta["duration_s"]) - sum(float(s["end"]) - float(s["start"]) for s in silences))
    wpm = round((len(words) / speaking_dur) * 60.0, 1) if words else None

    clip_analysis: dict[str, Any] = {
        "version": 1,
        "created_at": _now(),
        "source_video": str(media.resolve()),
        "rights_confirmed": True,
        "rights_statement": rights_statement or "user confirmed ownership/edit rights via CLI",
        "meta": meta,
        "loudness": loudness,
        "silence_count": len(silences),
        "speech_wpm": wpm,
        "color": color_metrics,
        "framing": framing,
        "sample_frames": [str(p.relative_to(out_dir)) for p in frame_paths],
    }
    analysis.write_json(analysis_dir / "clip-analysis.json", clip_analysis)

    queries = generate_four_axis_queries(clip_analysis, topic=topic, metaphors=metaphors)
    analysis.write_json(analysis_dir / "research-queries.json", queries)

    return {
        "ok": True,
        "clip_analysis": str(analysis_dir / "clip-analysis.json"),
        "research_queries": str(analysis_dir / "research-queries.json"),
        "dominant_hex": color_metrics["dominant_hex"],
        "dark_pixel_ratio": color_metrics["dark_pixel_ratio"],
        "crop_x_ratio": framing["crop_x_ratio"],
        "transcript_available": bool(transcript_doc.get("available")),
    }
