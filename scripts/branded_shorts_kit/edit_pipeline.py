"""Creator-editing playbook gates for branded shorts (W13).

Adds cheap human-approval artifacts before expensive rendering:
roughcut plan, beat storyboard, sound curation, and hardware report.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import refuse


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _pipeline_dir(project_dir: Path) -> Path:
    return Path(project_dir) / "pipeline"


def _stage_file(project_dir: Path, stage: str) -> Path:
    names = {
        "roughcut": "roughcut-plan.json",
        "storyboard": "storyboard-plan.json",
        "sound": "sound-curation.json",
    }
    if stage not in names:
        refuse(f"approve-pipeline refused: unknown stage '{stage}'")
    return _pipeline_dir(project_dir) / names[stage]


def _duration(project_dir: Path, edit_spec: dict[str, Any]) -> float:
    try:
        meta = _load(Path(project_dir) / "analysis" / "clip-analysis.json").get("meta") or {}
        dur = float(meta.get("duration_s") or 0)
    except Exception:
        dur = 0.0
    return float(edit_spec.get("target_duration_s") or dur or 30.0)


def _storyboard_beats(project_dir: Path, duration: float) -> list[dict[str, Any]]:
    words_path = Path(project_dir) / "analysis" / "transcript.words.json"
    words: list[dict[str, Any]] = []
    if words_path.is_file():
        try:
            words = list((_load(words_path).get("words") or []))
        except Exception:
            words = []
    beats: list[dict[str, Any]] = []
    if words:
        chunk: list[dict[str, Any]] = []
        chunk_start = float(words[0].get("start") or 0.0)
        for word in words:
            if chunk and float(word.get("start") or 0.0) - chunk_start >= 5.0:
                text = " ".join(str(w.get("word", "")).strip() for w in chunk).strip()
                beats.append({
                    "beat_id": f"B{len(beats)+1:02d}",
                    "start": round(chunk_start, 3),
                    "end": round(float(chunk[-1].get("end") or chunk_start + 1), 3),
                    "you_say": text or "(전사 검토 필요)",
                    "on_screen": "(화면 설계 필요)",
                    "working": "(의도/유지 이유 메모)",
                })
                chunk = []
                chunk_start = float(word.get("start") or 0.0)
            chunk.append(word)
        if chunk:
            text = " ".join(str(w.get("word", "")).strip() for w in chunk).strip()
            beats.append({
                "beat_id": f"B{len(beats)+1:02d}",
                "start": round(chunk_start, 3),
                "end": round(float(chunk[-1].get("end") or chunk_start + 1), 3),
                "you_say": text or "(전사 검토 필요)",
                "on_screen": "(화면 설계 필요)",
                "working": "(의도/유지 이유 메모)",
            })
    if not beats:
        step = max(3.0, min(6.0, duration / 6.0))
        t = 0.0
        while t < duration and len(beats) < 12:
            end = min(duration, t + step)
            beats.append({
                "beat_id": f"B{len(beats)+1:02d}",
                "start": round(t, 3),
                "end": round(end, 3),
                "you_say": "(전사/대사 확인 필요)",
                "on_screen": "(화면 설계 필요)",
                "working": "(의도/유지 이유 메모)",
            })
            t = end
    return beats


def _write_waveform_png(project_dir: Path, edit_spec: dict[str, Any], out_png: Path) -> bool:
    """Render a lightweight waveform image for human roughcut review when audio is available."""
    wav = Path(project_dir) / "analysis" / "source.wav"
    source = wav if wav.is_file() else Path(str(edit_spec.get("source_video") or ""))
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not source.is_file():
        return False
    out_png.parent.mkdir(parents=True, exist_ok=True)
    try:
        done = subprocess.run([
            ffmpeg, "-y", "-i", str(source),
            "-filter_complex", "showwavespic=s=1200x240:split_channels=0:colors=#F6C453",
            "-frames:v", "1", str(out_png),
        ], capture_output=True, text=True, timeout=30)
    except Exception:
        return False
    return done.returncode == 0 and out_png.is_file() and out_png.stat().st_size > 0


def init_pipeline(project_dir: Path) -> dict[str, Any]:
    project_dir = Path(project_dir)
    spec_path = project_dir / "edit-spec.json"
    if not spec_path.is_file():
        refuse("init-pipeline refused: edit-spec.json missing — run human curation `lock` first")
    edit_spec = _load(spec_path)
    out = _pipeline_dir(project_dir)
    out.mkdir(parents=True, exist_ok=True)
    duration = _duration(project_dir, edit_spec)

    created: list[str] = []
    roughcut = out / "roughcut-plan.json"
    waveform = out / "roughcut-waveform.png"
    waveform_written = _write_waveform_png(project_dir, edit_spec, waveform)
    if not roughcut.exists():
        _write(roughcut, {
            "version": 1,
            "approval_state": "draft",
            "created_at": _now(),
            "required_cut_method": "word-level transcript + audio waveform together; never cut by transcript alone",
            "waveform_image": "pipeline/roughcut-waveform.png" if waveform_written else None,
            "capture_guidance": {
                "verbal_command_markers": "녹화 중 'command' 같은 마커 발화는 편집 지시 후보로만 사용하고 최종 오디오에서는 제거한다.",
                "sync_check": "맨앞/맨뒤 박수 또는 시각 동기 신호로 오디오-영상 어긋남을 먼저 확인한다.",
            },
            "silence_proposals": "analysis/silence_proposals.json",
            "human_review_required": True,
        })
        created.append(str(roughcut))

    storyboard = out / "storyboard-plan.json"
    if not storyboard.exists():
        _write(storyboard, {
            "version": 1,
            "approval_state": "draft",
            "created_at": _now(),
            "duration_s": duration,
            "required_beat_fields": ["beat_id", "start", "end", "you_say", "on_screen", "working"],
            "beats": _storyboard_beats(project_dir, duration),
            "human_review_required": True,
        })
        created.append(str(storyboard))

    sound = out / "sound-curation.json"
    if not sound.exists():
        _write(sound, {
            "version": 1,
            "approval_state": "draft",
            "created_at": _now(),
            "selection_method": "사람이 실제로 들어본 후 Yes/Maybe/No로 분류한다; 파일명만 보고 승인하지 않는다.",
            "approved_cues": [],
            "reference_budget": {"max_cues_per_30s": 8, "voice_relative_lu": [-26, -18]},
            "note": "예산은 크리에이터 사례 관찰값이며 DES-30의 hard max 2/5s 규칙보다 완화할 수 없다.",
            "human_review_required": True,
        })
        created.append(str(sound))

    return {"ok": True, "pipeline_dir": str(out), "created": created}


def approve_pipeline(project_dir: Path, stage: str, approved_by: str) -> dict[str, Any]:
    if not approved_by.strip():
        refuse("approve-pipeline refused: --approved-by is required")
    path = _stage_file(Path(project_dir), stage)
    if not path.is_file():
        refuse(f"approve-pipeline refused: {path.name} missing — run init-pipeline first")
    data = _load(path)
    data["approval_state"] = "approved"
    data["approved_by"] = approved_by.strip()
    data["approved_at"] = _now()
    _write(path, data)
    return {"ok": True, "stage": stage, "path": str(path), "approved_by": approved_by.strip()}


def hardware_report(project_dir: Path) -> dict[str, Any]:
    project_dir = Path(project_dir)
    ffmpeg = shutil.which("ffmpeg")
    encoders: list[str] = []
    ffmpeg_version = None
    if ffmpeg:
        try:
            version_run = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True, timeout=10)
            ffmpeg_version = (version_run.stdout.splitlines() or [None])[0]
            enc_run = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=15)
            encoders = [line.strip() for line in enc_run.stdout.splitlines() if "nvenc" in line or "vaapi" in line][:20]
        except Exception:
            pass
    nvidia_smi = shutil.which("nvidia-smi")
    gpu = {"nvidia_smi_available": bool(nvidia_smi), "hardware_encoders": encoders}
    report = {
        "version": 1,
        "created_at": _now(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_count_logical": os.cpu_count(),
        "ffmpeg": {"path": ffmpeg, "version": ffmpeg_version},
        "gpu": gpu,
        "render_policy": "GPU를 추정하지 않는다. 실제 probe/encoder 목록을 기록하고, heavy inference는 backend-registry/remote-gpu 규칙을 따른다.",
    }
    path = _pipeline_dir(project_dir) / "hardware-report.json"
    _write(path, report)
    return {"ok": True, "hardware_report": str(path), "nvidia_smi_available": gpu["nvidia_smi_available"], "hardware_encoder_count": len(encoders)}


def _approved(path: Path) -> bool:
    try:
        return _load(path).get("approval_state") == "approved"
    except Exception:
        return False


def _boundary_inside_word(t: float, words: list[dict[str, Any]], eps: float = 0.03) -> str | None:
    for word in words:
        try:
            start = float(word.get("start"))
            end = float(word.get("end"))
        except Exception:
            continue
        if start + eps < t < end - eps:
            return str(word.get("word") or "")
    return None


def validate_pipeline(project_dir: Path, mode: str = "proxy") -> dict[str, Any]:
    project_dir = Path(project_dir)
    errors: list[str] = []
    rough = _stage_file(project_dir, "roughcut")
    story = _stage_file(project_dir, "storyboard")
    sound = _stage_file(project_dir, "sound")
    for path in (rough, story):
        if not path.is_file():
            errors.append(f"{path.name} missing — run init-pipeline")
        elif not _approved(path):
            errors.append(f"{path.name} is not human-approved")

    if story.is_file():
        try:
            beats = list((_load(story).get("beats") or []))
            if not beats:
                errors.append("storyboard-plan.json has no beats")
            for i, beat in enumerate(beats, 1):
                missing = [k for k in ("beat_id", "start", "end", "you_say", "on_screen", "working") if k not in beat]
                if missing:
                    errors.append(f"storyboard beat {i} missing fields: {missing}")
                elif float(beat["end"]) <= float(beat["start"]):
                    errors.append(f"storyboard beat {i} has non-positive duration")
        except Exception as exc:
            errors.append(f"storyboard-plan.json invalid: {exc}")

    spec_path = project_dir / "edit-spec.json"
    words_path = project_dir / "analysis" / "transcript.words.json"
    if spec_path.is_file() and words_path.is_file():
        try:
            spec = _load(spec_path)
            words = list((_load(words_path).get("words") or []))
            for seg in list(spec.get("segments") or []):
                for key in ("start", "end"):
                    hit = _boundary_inside_word(float(seg.get(key) or 0.0), words)
                    if hit:
                        errors.append(f"edit-spec segment {key} cuts inside word '{hit}'")
        except Exception:
            pass

    if mode == "master":
        if not sound.is_file():
            errors.append("sound-curation.json missing — run init-pipeline")
        elif not _approved(sound):
            errors.append("sound-curation.json is not human-approved")
        if not (_pipeline_dir(project_dir) / "hardware-report.json").is_file():
            errors.append("hardware-report.json missing — run hardware-report before master render")

    return {"ok": not errors, "mode": mode, "errors": errors}


def check_pipeline(project_dir: Path, mode: str = "proxy") -> dict[str, Any]:
    result = validate_pipeline(project_dir, mode=mode)
    if not result["ok"]:
        refuse("pipeline gate failed: " + "; ".join(result["errors"]))
    return result
