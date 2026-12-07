"""Analysis adapters: ffmpeg silence (canonical), scenes/transcript (optional, degraded fallbacks).

Every output is a proposal document: `adopted` is always false at creation and nothing
here ever mutates media. Schemas match the DES-42 required artifacts:
`analysis/silence_proposals.json`, `analysis/scenes.json`, `analysis/transcript.words.json`.
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from backends import by_name, probe_all  # noqa: F401  (re-exported for CLI use)

Record = dict[str, object]


def _run(cmd: list[str]) -> str:
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    return (done.stdout or "") + (done.stderr or "")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------- ffmpeg silence detection (canonical) ----------

def detect_silences(media: Path, *, noise_db: float = -35.0, min_silence_s: float = 0.5) -> list[Record]:
    """Parse ffmpeg silencedetect into proposal spans. Never adopted by default."""
    if not Path(media).is_file():
        raise FileNotFoundError(f"media not found: {media}")
    out = _run(["ffmpeg", "-nostats", "-i", str(media),
                "-af", f"silencedetect=n={noise_db}dB:d={min_silence_s}", "-f", "null", "-"])
    starts = [float(m) for m in re.findall(r"silence_start:\s*(-?[0-9.]+)", out)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*([0-9.]+)", out)]
    duration = probe_duration(media)
    proposals: list[Record] = []
    for index, start in enumerate(starts):
        end = ends[index] if index < len(ends) else duration
        if end is None or end - start < min_silence_s:
            continue
        proposals.append({"start": round(max(start, 0.0), 3), "end": round(end, 3),
                          "kind": "ffmpeg_silencedetect", "reason": "measured_silence",
                          "score": 1.0, "adopted": False,
                          "params": {"noise_db": noise_db, "min_silence_s": min_silence_s}})
    return proposals


def probe_duration(media: Path) -> float | None:
    out = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(media)])
    try:
        return float(json.loads(out)["format"]["duration"])
    except (ValueError, KeyError, json.JSONDecodeError):
        return None


def extract_audio(media: Path, out_wav: Path, *, sample_rate: int = 16000) -> Path:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(["ffmpeg", "-y", "-i", str(media), "-vn", "-ac", "1", "-ar", str(sample_rate),
                           str(out_wav)], capture_output=True, text=True, timeout=600)
    if done.returncode != 0 or not out_wav.is_file():
        raise RuntimeError(f"audio extraction failed: {done.stderr[-300:]}")
    return out_wav


# ---------- scenes (optional: pyscenedetect; degraded fallback otherwise) ----------

def detect_scenes_ffmpeg(media: Path, *, threshold: float = 0.3) -> list[Record]:
    """Canonical scene detection with ffmpeg alone: select gt(scene,threshold) keyframes
    from showinfo output. Costs one decode pass; no optional dependency needed."""
    out = _run(["ffmpeg", "-nostats", "-i", str(media),
                "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    cuts = sorted({float(m) for m in re.findall(r"showinfo.*pts_time:([0-9.]+)", out)})
    duration = probe_duration(media) or 0.0
    boundaries = [0.0] + cuts + [duration]
    scenes: list[Record] = []
    for start, end in zip(boundaries, boundaries[1:]):
        if end - start >= 0.3:
            scenes.append({"start": round(start, 3), "end": round(end, 3)})
    return scenes


def detect_scenes(media: Path, *, threshold: float = 27.0) -> Record:
    """Return a scenes document. Canonical path is ffmpeg scene detection; pyscenedetect
    is an optional enhancement. Single-scene fallback only if ffmpeg itself fails."""
    duration = probe_duration(media) or 0.0
    try:
        scenes = detect_scenes_ffmpeg(media)
        if scenes:
            return {"version": 1, "backend": "ffmpeg-scene-select", "degraded": False,
                    "created_at": _now(), "scenes": scenes}
    except Exception as error:
        pass
    backend = by_name("pyscenedetect")
    available = backend.probe()["available"]
    if available:
        try:
            from scenedetect import detect, ContentDetector  # type: ignore
            scene_list = detect(str(media), ContentDetector(threshold=threshold))
            scenes = [{"start": round(s.get_seconds(), 3), "end": round(e.get_seconds(), 3)}
                      for s, e in scene_list]
            if scenes:
                return {"version": 1, "backend": "pyscenedetect", "degraded": False,
                        "created_at": _now(), "scenes": scenes}
        except Exception as error:  # adapter failure must not kill the canonical chain
            return {"version": 1, "backend": "pyscenedetect", "degraded": True,
                    "degraded_reason": f"adapter failed: {error!r}"[:200], "created_at": _now(),
                    "scenes": [{"start": 0.0, "end": round(duration, 3)}]}
    return {"version": 1, "backend": "none", "degraded": True,
            "degraded_reason": "pyscenedetect not installed; single-scene fallback (install is optional)",
            "created_at": _now(), "scenes": [{"start": 0.0, "end": round(duration, 3)}]}


# ---------- transcript (optional: faster-whisper local-light / whisperx remote) ----------

def transcribe_words(audio: Path, *, model_size: str = "small", language: str | None = None) -> Record:
    """Return a transcript.words document, or an explicit unavailable document.

    Heavy whisper variants must not run locally: faster-whisper small-or-smaller is the
    only local-cpu attempt; anything larger belongs on the remote-gpu tier.
    """
    if model_size not in ("tiny", "base", "small"):
        return {"version": 1, "backend": "none", "available": False,
                "reason": f"model `{model_size}` is too heavy for local-cpu (locked decision); use the remote-gpu tier",
                "created_at": _now(), "words": []}
    backend = by_name("faster-whisper")
    if not backend.probe()["available"]:
        return {"version": 1, "backend": "none", "available": False,
                "reason": "faster-whisper not installed (optional); chain continues without word timings",
                "created_at": _now(), "words": []}
    try:
        from faster_whisper import WhisperModel  # type: ignore
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, _info = model.transcribe(str(audio), language=language, word_timestamps=True)
        words: list[Record] = []
        for segment in segments:
            for word in segment.words or []:
                words.append({"start": round(word.start, 3), "end": round(word.end, 3),
                              "word": word.word.strip()})
        return {"version": 1, "backend": f"faster-whisper:{model_size}", "available": True,
                "created_at": _now(), "words": words}
    except Exception as error:
        return {"version": 1, "backend": "faster-whisper", "available": False,
                "reason": f"adapter failed: {error!r}"[:200], "created_at": _now(), "words": []}


# ---------- transcript override: reuse existing captions (no whisper needed) ----------

ASS_TIME = re.compile(r"(\d+):(\d\d):(\d\d)\.(\d\d)")


def _ass_seconds(value: str) -> float:
    match = ASS_TIME.fullmatch(value.strip())
    if not match:
        raise ValueError(f"bad ASS timestamp: {value}")
    hours, minutes, seconds, centis = (int(g) for g in match.groups())
    return hours * 3600 + minutes * 60 + seconds + centis / 100.0


def transcript_from_ass(ass_path: Path) -> Record:
    """Convert existing ASS captions into the transcript.words schema (line-level timing).

    Real productions often already have timed captions — reusing them beats a whisper
    install: the timing is the production's own, and it is honest line-level timing,
    not fake word-level precision."""
    events: list[Record] = []
    in_events = False
    for line in ass_path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("[events]"):
            in_events = True
            continue
        if stripped.startswith("[") and in_events:
            break
        if not in_events or not stripped.lower().startswith("dialogue:"):
            continue
        parts = stripped.split(",", 9)
        if len(parts) < 10:
            continue
        text = re.sub(r"\{[^}]*\}", "", parts[9]).replace("\\N", " ").strip()
        if not text:
            continue
        events.append({"start": round(_ass_seconds(parts[1]), 3), "end": round(_ass_seconds(parts[2]), 3),
                       "word": text, "line_level": True})
    if not events:
        raise ValueError(f"no dialogue events found in {ass_path}")
    events.sort(key=lambda e: float(e["start"]))
    return {"version": 1, "backend": f"ass-captions:{ass_path.name}", "available": True,
            "timing_granularity": "line", "created_at": _now(), "words": events}


# ---------- document IO ----------

def write_json(path: Path, data: Record) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def silence_document(media: Path, proposals: list[Record], *, noise_db: float, min_silence_s: float) -> Record:
    return {"version": 1, "backend": "ffmpeg-silence", "source": str(media),
            "params": {"noise_db": noise_db, "min_silence_s": min_silence_s},
            "created_at": _now(), "adopted": False,
            "note": "proposals only — nothing is cut until a human approves",
            "proposals": proposals}
