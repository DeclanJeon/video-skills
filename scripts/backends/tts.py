"""TTS backend adapters: prepare/record only — adapters never hold API keys or call providers.

Follows the music_route.py gemflow pattern: the adapter writes a call packet; the actual
provider call is made by the agent/human through the proper tool, and the adapter records
the result. Locked decisions: laptop orchestrates only (no local heavy inference), Fish Audio
is Priority 1 for reference voice cloning (completed in preproduction before QA4), Typecast
is the default cloud-api backend for non-acting narration (executed in postproduction),
VoxCPM2 runs only through the validated Colab GPU path, Mimvox is omitted, and all voice
fallbacks route to the video model's native audio.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

Record = dict[str, object]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# ---------- shared packet validation ----------

def validate_tts_job(job: Record) -> list[str]:
    errors: list[str] = []
    if job.get("format") != "tts-job/1":
        errors.append("job.format must be tts-job/1")
    if job.get("backend") not in ("fish-audio", "typecast", "voxcpm2-colab", "elevenlabs", "newtake", "dreamina"):
        errors.append("job.backend must be fish-audio, typecast, voxcpm2-colab, elevenlabs, newtake, or dreamina (mimvox is omitted)")
    voice = job.get("voice")
    if not isinstance(voice, dict):
        errors.append("job.voice is required")
    else:
        if voice.get("consent") != "explicit":
            errors.append("voice.consent must be explicit — no consent, no synthesis")
        if job.get("backend") in ("fish-audio", "voxcpm2-colab") and not voice.get("reference_sha256"):
            errors.append(f"{job.get('backend')} cloning requires voice.reference_sha256")
    units = job.get("units")
    if not isinstance(units, list) or not units:
        errors.append("job.units must be a non-empty list")
    else:
        for index, unit in enumerate(units):
            if not isinstance(unit, dict) or not unit.get("text"):
                errors.append(f"unit[{index}]: text is required")
    approval = job.get("approval")
    if not isinstance(approval, dict) or not str(approval.get("statement") or "").strip():
        errors.append("job.approval.statement (the user's verbatim yes) is required")
    if job.get("backend") == "voxcpm2-colab":
        weights = str(job.get("weights_sha256") or "")
        if not re.fullmatch(r"[0-9a-f]{64}", weights):
            errors.append("voxcpm2-colab requires weights_sha256 (64 hex chars) — unverified weights are forbidden")
    return errors


# ---------- voice policy router ----------

def resolve_voice_backend(
    role: str = "dialogue",
    *,
    needs_cloning: bool = False,
    has_reference_voice: bool = False,
    has_original_character_voice: bool = False,
    override_backend: str | None = None,
) -> dict[str, object]:
    """Resolve canonical voice/TTS backend and lifecycle stage.

    Policy:
      - Reference voice cloning -> Fish Audio (Priority 1), MUST finish in preproduction
        before QA4 and bind as a video-model voice reference.
      - Non-acting narration (short-form/long-form) -> Typecast by default, or Fish Audio
        when preserving an original character voice; designed in preproduction (intervals,
        voice, source) and executed in postproduction.
      - Dialogue/acting without a provided reference voice resource -> video model native
        sound (`video_model_native`).
      - All voice fallbacks route to `video_model_native`.
    """
    norm_role = (role or "dialogue").strip().lower()
    is_narration = norm_role in ("narration", "nar", "voiceover", "vo")

    if override_backend and override_backend.strip():
        chosen = override_backend.strip()
        return {
            "backend": chosen,
            "stage": "production" if is_narration else "preproduction",
            "bind_to_video_model": not is_narration,
            "fallback": "video_model_native",
            "policy": "explicit_override",
        }

    if is_narration:
        if has_original_character_voice or needs_cloning:
            return {
                "backend": "fish-audio",
                "mode": "voice_clone",
                "design_stage": "preproduction",
                "execution_stage": "production",
                "mix_stage": "postproduction",
                "bind_to_video_model": False,
                "fallback": "video_model_native",
                "tts_fallback": "typecast",
                "policy": "narration_character_voice_clone_fish_audio",
            }
        return {
            "backend": "typecast",
            "mode": "tts",
            "design_stage": "preproduction",
            "execution_stage": "production",
            "mix_stage": "postproduction",
            "bind_to_video_model": False,
            "fallback": "video_model_native",
            "tts_fallback": "fish-audio",
            "policy": "narration_default_typecast",
        }

    if needs_cloning or has_original_character_voice:
        return {
            "backend": "fish-audio",
            "mode": "voice_clone",
            "stage": "preproduction",
            "must_complete_before": "QA4",
            "bind_to_video_model": True,
            "fallback": "video_model_native",
            "policy": "reference_clone_fish_audio_preproduction",
        }

    if has_reference_voice:
        return {
            "backend": "video_model_native",
            "mode": "voice_reference",
            "stage": "preproduction",
            "must_complete_before": "QA4",
            "bind_to_video_model": True,
            "fallback": "video_model_native",
            "policy": "supplied_reference_voice_bound_to_video_model",
        }

    return {
        "backend": "video_model_native",
        "mode": "native_audio",
        "stage": "production",
        "bind_to_video_model": False,
        "fallback": "video_model_native",
        "policy": "no_reference_voice_use_video_model_native",
    }


# ---------- fish-audio (cloud-api, priority-1 voice cloning) ----------

def prepare_fish_audio_call(project: Path, job: Record) -> Record:
    """Write tts/TTS-nn.call.json for Fish Audio cloning. Never calls the provider directly."""
    patched = dict(job)
    patched.setdefault("backend", "fish-audio")
    if patched.get("backend") != "fish-audio":
        raise ValueError("prepare_fish_audio_call requires backend='fish-audio'")
    errors = validate_tts_job(patched)
    if errors:
        raise ValueError("; ".join(errors))
    job_id = str(patched["job_id"])
    packet = dict(patched)
    packet["prepared_at"] = _now()
    packet["packet_sha256"] = _sha_text(json.dumps(patched, ensure_ascii=False, sort_keys=True))
    out = project / "tts" / f"{job_id}.call.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.is_file():
        existing = json.loads(out.read_text(encoding="utf-8"))
        if existing.get("packet_sha256") == packet["packet_sha256"]:
            return existing
    out.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return packet


# ---------- elevenlabs / newtake / reinforcement SFX (Phase 2 Production Wave 2) ----------

def prepare_elevenlabs_call(project: Path, job: Record) -> Record:
    """Write tts/<job_id>.call.json for ElevenLabs speech synthesis."""
    patched = dict(job)
    patched.setdefault("backend", "elevenlabs")
    if patched.get("backend") != "elevenlabs":
        raise ValueError("prepare_elevenlabs_call requires backend='elevenlabs'")
    errors = validate_tts_job(patched)
    if errors:
        raise ValueError("; ".join(errors))
    job_id = str(patched["job_id"])
    packet = dict(patched)
    packet["prepared_at"] = _now()
    packet["packet_sha256"] = _sha_text(json.dumps(patched, ensure_ascii=False, sort_keys=True))
    out = project / "tts" / f"{job_id}.call.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.is_file():
        existing = json.loads(out.read_text(encoding="utf-8"))
        if existing.get("packet_sha256") == packet["packet_sha256"]:
            return existing
    out.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return packet


def prepare_newtake_tts_call(project: Path, job: Record) -> Record:
    """Write tts/<job_id>.call.json for Newtake speech synthesis."""
    patched = dict(job)
    patched.setdefault("backend", "newtake")
    if patched.get("backend") != "newtake":
        raise ValueError("prepare_newtake_tts_call requires backend='newtake'")
    errors = validate_tts_job(patched)
    if errors:
        raise ValueError("; ".join(errors))
    job_id = str(patched["job_id"])
    packet = dict(patched)
    packet["prepared_at"] = _now()
    packet["packet_sha256"] = _sha_text(json.dumps(patched, ensure_ascii=False, sort_keys=True))
    out = project / "tts" / f"{job_id}.call.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.is_file():
        existing = json.loads(out.read_text(encoding="utf-8"))
        if existing.get("packet_sha256") == packet["packet_sha256"]:
            return existing
    out.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return packet


def prepare_sfx_call(project: Path, sfx_job: Record) -> Record:
    """Write sfx/<job_id>.call.json for Phase 2 Production Wave 2 reinforcement AI SFX."""
    errors: list[str] = []
    if sfx_job.get("format") != "sfx-job/1":
        errors.append("sfx_job.format must be sfx-job/1")
    if sfx_job.get("backend") not in ("fish-audio", "elevenlabs"):
        errors.append("sfx_job.backend must be fish-audio or elevenlabs")
    if not str(sfx_job.get("prompt") or "").strip():
        errors.append("sfx_job.prompt must be non-empty")
    dur = sfx_job.get("duration_s")
    if isinstance(dur, bool) or not isinstance(dur, (int, float)) or float(dur) <= 0:
        errors.append("sfx_job.duration_s must be positive")
    if not str(sfx_job.get("job_id") or "").strip():
        errors.append("sfx_job.job_id is required")
    if errors:
        raise ValueError("; ".join(errors))
    job_id = str(sfx_job["job_id"])
    packet = dict(sfx_job)
    packet["prepared_at"] = _now()
    packet["packet_sha256"] = _sha_text(json.dumps(sfx_job, ensure_ascii=False, sort_keys=True))
    out = project / "sfx" / f"{job_id}.call.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.is_file():
        existing = json.loads(out.read_text(encoding="utf-8"))
        if existing.get("packet_sha256") == packet["packet_sha256"]:
            return existing
    out.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return packet


# ---------- typecast (cloud-api, canonical) ----------

def prepare_typecast_call(project: Path, job: Record) -> Record:
    """Write tts/TTS-nn.call.json. Never calls the provider — the actual synthesis is
    performed by the agent/human through the proper tool, then recorded."""
    errors = validate_tts_job(job)
    if errors:
        raise ValueError("; ".join(errors))
    job_id = str(job["job_id"])
    packet = dict(job)
    packet["prepared_at"] = _now()
    packet["packet_sha256"] = _sha_text(json.dumps(job, ensure_ascii=False, sort_keys=True))
    out = project / "tts" / f"{job_id}.call.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.is_file():
        existing = json.loads(out.read_text(encoding="utf-8"))
        if existing.get("packet_sha256") == packet["packet_sha256"]:
            return existing  # same job already prepared: a retry must not create a second job
    out.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return packet


def alignment_from_typecast(timestamps: Record) -> Record:
    """Convert a Typecast /with-timestamps response into the DES-42 transcript.words schema.

    This is what removes the whisper alignment step for dubbing (production lesson 2026-12-06).
    Accepts either a word list or a segment list with per-word timing.
    """
    words: list[Record] = []
    for item in timestamps.get("words") or []:
        words.append({"start": round(float(item["start"]), 3), "end": round(float(item["end"]), 3),
                      "word": str(item.get("word") or item.get("text") or "").strip()})
    for segment in timestamps.get("segments") or []:
        for item in segment.get("words") or []:
            words.append({"start": round(float(item["start"]), 3), "end": round(float(item["end"]), 3),
                          "word": str(item.get("word") or item.get("text") or "").strip()})
    if not words:
        raise ValueError("no word timings found in the typecast response")
    words.sort(key=lambda w: float(w["start"]))
    return {"version": 1, "backend": "typecast", "available": True,
            "created_at": _now(), "words": words}


# ---------- voxcpm2-colab (remote-gpu, optional) ----------

COLAB_WORKER_TEMPLATE = '''"""VoxCPM2 Colab GPU worker — generated by backends/tts.py. Runs ON COLAB, never on the laptop."""
import hashlib, json, sys
from pathlib import Path

EXPECTED_SHA256 = "{weights_sha256}"
WEIGHTS_DIR = Path("/content/pretrained_models/VoxCPM2")

def verify_weights():
    target = WEIGHTS_DIR / "model.safetensors"
    if not target.is_file():
        sys.exit("weights missing — download with huggingface_hub (xet verifies integrity); manual chunk reassembly is forbidden")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        sys.exit(f"weights sha256 mismatch: {{digest}} — refusing to synthesize with unverified weights")

verify_weights()
sys.exit("voxcpm2-colab synthesis worker requires explicit model-inference hook; refusing silent 30m poll timeout")
'''


def build_voxcpm2_colab_job(project: Path, job: Record) -> Record:
    """Write the validated Colab execution plan for a TTS job.

    The pattern is locked from the 2026-12-07 pilot: `colab new -s <name> --gpu T4`,
    upload reference + scripts, run exec ASYNCHRONOUSLY (Popen) and poll for output files —
    colab exec has a 30s no-output timeout and unstable connections, so synchronous calls fail.
    """
    errors = validate_tts_job(job)
    if errors:
        raise ValueError("; ".join(errors))
    job_id = str(job["job_id"])
    out_dir = project / "tts" / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    worker = out_dir / "colab_worker.py"
    worker.write_text(COLAB_WORKER_TEMPLATE.format(weights_sha256=job["weights_sha256"]), encoding="utf-8")
    session_name = f"voxcpm2-{job_id.lower()}"
    plan = {
        "format": "colab-job/1", "job_id": job_id, "backend": "voxcpm2-colab",
        "created_at": _now(), "worker_script": worker.name,
        "steps": [
            {"cmd": f"colab new -s {session_name} --gpu T4", "note": "T4 is the validated tier; L4/A100 only with explicit cost approval"},
            {"cmd": f"colab upload <reference.wav> /content/reference.wav -s {session_name}", "note": "reference voice — consent must already be explicit"},
            {"cmd": f"colab upload {worker.name} /content/colab_worker.py -s {session_name}"},
            {"cmd": "ASYNC exec — never synchronous", "note": "use Popen and poll for /content/out/*.wav files; colab exec times out after 30s of silence and connections drop (2026-12-07 pilot lesson)"},
        ],
        "polling": {"target_glob": "/content/out/*.wav", "interval_s": 20, "timeout_minutes": 30},
        "never": ["resubmit a running job", "run voxcpm2 locally on the laptop", "synthesize with unverified weights"],
        "expected_rtf": 2.74,
        "evidence": "docs/research/2026-12-07-local-tts-korean-voice-lock.md",
    }
    (out_dir / "colab-job.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return plan
