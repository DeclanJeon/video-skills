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


# ---------- whisperx-colab (remote-gpu batch alignment) ----------

WHISPERX_COLAB_WORKER_TEMPLATE = '''"""WhisperX Colab T4 GPU batch worker — generated by backends/analysis.py.

Runs ON COLAB only, never on the local laptop.
Reads /content/manifest.json, runs whisperx transcribe + align on each audio file,
writes /content/out/<stem>.words.json and /content/out/_DONE.json.
"""
import json
import subprocess
import sys
from pathlib import Path


def ensure_whisperx():
    try:
        import whisperx  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "whisperx"], check=True)


def main():
    ensure_whisperx()
    import torch
    import whisperx

    manifest = json.loads(Path("/content/manifest.json").read_text(encoding="utf-8"))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    compute_type = manifest.get("compute_type") or ("float16" if device == "cuda" else "int8")
    model_size = manifest.get("model_size", "large-v3")
    language = manifest.get("language")

    model = whisperx.load_model(model_size, device, compute_type=compute_type, language=language)
    out_dir = Path("/content/out")
    out_dir.mkdir(parents=True, exist_ok=True)
    completed = []

    for item in manifest["audio_files"]:
        audio_path = Path("/content") / item["remote_name"]
        audio = whisperx.load_audio(str(audio_path))
        result = model.transcribe(audio, batch_size=16)
        lang = language or result.get("language") or "en"
        align_model, metadata = whisperx.load_align_model(language_code=lang, device=device)
        aligned = whisperx.align(result["segments"], align_model, metadata, audio, device, return_char_alignments=False)
        out_path = out_dir / f"{item['stem']}.words.json"
        out_path.write_text(json.dumps({"language": lang, "segments": aligned.get("segments", []),
                                        "word_segments": aligned.get("word_segments", [])},
                                       ensure_ascii=False, indent=2), encoding="utf-8")
        completed.append({"stem": item["stem"], "out_file": out_path.name, "language": lang})

    (out_dir / "_DONE.json").write_text(json.dumps({"ok": True, "completed": completed}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
'''


def build_whisperx_colab_job(
    out_dir: Path,
    audio_inputs: list[Path],
    *,
    language: str | None = None,
    model_size: str = "large-v3",
    session_name: str | None = None,
) -> Record:
    """Build a single-session batch WhisperX Colab T4 job plan.

    Follows the 2026-12-07 pilot pattern: 1 T4 session for source + ref audios,
    async exec via Popen + poll /content/out/_DONE.json, then `colab stop`.
    """
    if not audio_inputs:
        raise ValueError("audio_inputs must be non-empty")
    job_dir = out_dir / "whisperx_colab"
    job_dir.mkdir(parents=True, exist_ok=True)

    worker = job_dir / "colab_worker.py"
    worker.write_text(WHISPERX_COLAB_WORKER_TEMPLATE, encoding="utf-8")

    launch = job_dir / "launch.py"
    launch.write_text(
        'import subprocess\n'
        'log = open("/content/worker.log", "w")\n'
        'p = subprocess.Popen(["python3", "/content/colab_worker.py"], stdout=log, stderr=subprocess.STDOUT)\n'
        'print("LAUNCHED PID:", p.pid)\n',
        encoding="utf-8",
    )

    files_meta: list[Record] = []
    for idx, src in enumerate(audio_inputs):
        p = Path(src)
        files_meta.append({
            "index": idx,
            "local_path": str(p),
            "stem": p.stem,
            "remote_name": f"audio_{idx:02d}_{p.name}",
            "expected_output": f"{p.stem}.words.json",
        })

    manifest = {
        "version": 1,
        "model_size": model_size,
        "language": language,
        "compute_type": "float16",
        "audio_files": files_meta,
    }
    manifest_path = job_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    sess = session_name or f"whisperx-{job_dir.parent.name.lower()[:16]}"
    steps: list[Record] = [
        {"cmd": f"colab new -s {sess} --gpu T4", "note": "1 T4 session handles source + refs in one batch"},
        {"cmd": f"colab upload {worker} /content/colab_worker.py -s {sess}"},
        {"cmd": f"colab upload {manifest_path} /content/manifest.json -s {sess}"},
    ]
    for meta in files_meta:
        steps.append({"cmd": f"colab upload {meta['local_path']} /content/{meta['remote_name']} -s {sess}"})
    steps.extend([
        {"cmd": f"colab exec -s {sess} --timeout 60 --file {launch}",
         "note": "ASYNC Popen launcher only — colab exec runs Python and times out after 30s of silence"},
        {"cmd": f"timeout 15 colab ls /content/out -s {sess}",
         "note": "poll via HTTP colab ls every 20-30s until _DONE.json appears (NEVER poll with colab exec WebSocket)"},
        {"cmd": f"colab download /content/out/<stem>.words.json {job_dir}/out/ -s {sess}",
         "note": "download aligned words JSONs and /content/worker.log"},
        {"cmd": f"colab stop -s {sess}", "note": "always release GPU VM immediately after batch"},
    ])

    plan: Record = {
        "format": "colab-job/1",
        "backend": "whisperx-colab",
        "tier": "remote-gpu",
        "session_name": sess,
        "batch_size": len(files_meta),
        "created_at": _now(),
        "worker_script": str(worker),
        "launch_script": str(launch),
        "manifest": str(manifest_path),
        "output_dir": str(job_dir / "out"),
        "steps": steps,
        "polling": {"done_marker": "/content/out/_DONE.json", "method": "http_colab_ls", "interval_s": 25, "timeout_minutes": 20},
        "never": [
            "run whisperx locally on laptop",
            "run synchronous colab exec",
            "poll using colab exec WebSocket (use HTTP colab ls instead)",
            "leave T4 session running after download",
        ],
    }
    (job_dir / "colab-job.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return plan


def load_whisperx_words(raw_path: Path) -> Record:
    """Normalize WhisperX JSON output (`word_segments` or `segments[].words`) into DES-42 transcript.words schema."""
    data = json.loads(Path(raw_path).read_text(encoding="utf-8"))
    raw_items: list[dict] = []
    if isinstance(data.get("word_segments"), list) and data["word_segments"]:
        raw_items = [w for w in data["word_segments"] if isinstance(w, dict)]
    elif isinstance(data.get("segments"), list):
        for seg in data["segments"]:
            if isinstance(seg, dict):
                for w in seg.get("words") or []:
                    if isinstance(w, dict):
                        raw_items.append(w)
    elif isinstance(data.get("words"), list):
        raw_items = [w for w in data["words"] if isinstance(w, dict)]

    words: list[Record] = []
    for item in raw_items:
        text = str(item.get("word") or item.get("text") or "").strip()
        if not text:
            continue
        if "start" not in item or "end" not in item:
            continue
        rec: Record = {
            "start": round(float(item["start"]), 3),
            "end": round(float(item["end"]), 3),
            "word": text,
        }
        if "score" in item and item["score"] is not None:
            rec["score"] = round(float(item["score"]), 4)
        words.append(rec)

    if not words and not any(k in data for k in ("word_segments", "segments", "words")):
        raise ValueError(f"no aligned words schema found in {raw_path}")
    words.sort(key=lambda w: float(w["start"]))
    return {
        "version": 1,
        "backend": "whisperx-colab",
        "available": True,
        "timing_granularity": "word",
        "language": data.get("language"),
        "created_at": _now(),
        "words": words,
    }


def transcribe_words_auto(
    audio: Path,
    *,
    whisperx_words_path: Path | None = None,
    existing_ass: Path | None = None,
    local_model: str = "small",
    language: str | None = None,
) -> Record:
    """4-tier fallback: whisperx-colab output -> existing ASS -> local light whisper -> explicit unavailable."""
    if whisperx_words_path is not None and Path(whisperx_words_path).is_file():
        return load_whisperx_words(Path(whisperx_words_path))
    if existing_ass is not None and Path(existing_ass).is_file():
        return transcript_from_ass(Path(existing_ass))
    doc = transcribe_words(audio, model_size=local_model, language=language)
    if doc.get("available"):
        return doc
    return {
        "version": 1,
        "backend": "none",
        "available": False,
        "reason": f"{doc.get('reason', 'local transcript unavailable')}; generate batch job via build_whisperx_colab_job() for remote-gpu alignment",
        "created_at": _now(),
        "words": [],
    }
