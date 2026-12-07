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

def detect_scenes(media: Path, *, threshold: float = 27.0) -> Record:
    """Return a scenes document. Without pyscenedetect the chain degrades to one
    whole-media scene with `degraded: true` — an explicit limitation, not silence."""
    backend = by_name("pyscenedetect")
    available = backend.probe()["available"]
    duration = probe_duration(media) or 0.0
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
