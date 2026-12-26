"""DES-106 Axis G: 4-Tier Multi-Format Delivery Matrix, 5-Stem + M&E + Textless Validator & Compliance Gate (`DV01`-`DV04`).

Enforces PDF pp. 29-30 & 42 studio delivery discipline:
  DV01  error    forbidden `ffmpeg -c copy` stream-copy concat across heterogeneous AI clips
  DV02  error    pipeline order violation: upscale or lipsync executed AFTER color grade / film grain
  DV03  warning  archive or localization delivery missing Textless clean feed, 5 separated stems (DX/AMB/FOLEY/SFX/BGM), or M&E WAV
  DV04  warning  compliance sign-off incomplete (ai_disclosure_checked, commercial_model_plan, audio_clearance, video_broadcast_font_license)
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DELIVERY_TIERS: dict[str, dict[str, Any]] = {
    "archive_master": {
        "aspect_resolution": "16:9 / 4K ProRes 422 HQ (.mov)",
        "captions_graphics": "Textless (Clean Feed)",
        "audio_tracks": "24-bit 48kHz WAV (Full Mix + M&E)",
        "purpose": "Permanent archive and future re-editing master",
    },
    "youtube_longform": {
        "aspect_resolution": "16:9 / 4K or 1080p H.264/H.265 Capped CRF (+faststart, bt709, yuv420p)",
        "captions_graphics": "Soft Subtitles (SRT/VTT sidecar)",
        "audio_tracks": "AAC-LC 48kHz 320kbps (-14 LUFS, -1.0 dBTP)",
        "purpose": "Global multi-language YouTube distribution",
    },
    "shorts_reels": {
        "aspect_resolution": "9:16 / 1080x1920 H.264 (+faststart, bt709, yuv420p)",
        "captions_graphics": "Burn-in captions inside platform safe zone (bottom 25-35%)",
        "audio_tracks": "AAC-LC 48kHz 320kbps (-14 LUFS, optional 0.3s seamless loop)",
        "purpose": "Shorts / Reels / TikTok vertical distribution",
    },
    "localization_pack": {
        "aspect_resolution": "Textless Clean Feed + 24f handle consolidated project",
        "captions_graphics": "Timecoded literal script + SRT/VTT",
        "audio_tracks": "5 separated WAV stems (DX, AMB, FOLEY, SFX, BGM) + M&E WAV",
        "purpose": "10-minute rapid English/Japanese dubbing and regional expansion",
    },
}

REQUIRED_FIVE_STEMS = ("DX", "AMB", "FOLEY", "SFX", "BGM")
COMPLIANCE_KEYS = (
    "ai_disclosure_checked",
    "commercial_model_plan",
    "audio_clearance",
    "video_broadcast_font_license",
)
_STREAM_COPY_CONCAT_RE = re.compile(r"concat.*-c(?::v)?\s+copy|-c(?::v)?\s+copy.*concat", re.I)


def build_delivery_matrix(
    project: Path,
    *,
    tiers: tuple[str, ...] = ("archive_master", "youtube_longform", "shorts_reels", "localization_pack"),
    write: bool = False,
) -> dict[str, Any]:
    """Emit standardized 4-tier delivery specification into 09_delivery/delivery-matrix-v1.json."""
    root = project.resolve()
    selected = {t: DELIVERY_TIERS[t] for t in tiers if t in DELIVERY_TIERS}
    doc: dict[str, Any] = {
        "format": "delivery-matrix/1",
        "doc": "DES-106",
        "project": root.name,
        "tier_count": len(selected),
        "tiers": selected,
        "required_stems": list(REQUIRED_FIVE_STEMS),
        "compliance_required": list(COMPLIANCE_KEYS),
    }
    if write:
        dest = root / "09_delivery" / "delivery-matrix-v1.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        doc["written_path"] = str(dest)
    return doc


def audit_post_pipeline(
    project: Path,
    *,
    operations: list[str] | None = None,
    commands: list[str] | None = None,
    deliverables: dict[str, Any] | None = None,
    compliance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit postproduction operations, commands, deliverables, and compliance against DV01-DV04."""
    findings: list[dict[str, str]] = []

    # DV01: Forbid ffmpeg -c copy concat across heterogeneous AI clips
    for cmd in commands or []:
        if _STREAM_COPY_CONCAT_RE.search(str(cmd)):
            findings.append({
                "code": "DV01",
                "severity": "error",
                "target": "encode",
                "message": "Forbidden `ffmpeg -c copy` concat across heterogeneous AI clips; perform full re-encode with bt709 + yuv420p + +faststart",
            })

    # DV02: Execution order (upscale & lipsync MUST precede color grade / film grain)
    ops_norm = [str(o).strip().lower() for o in (operations or [])]
    grade_idx = next((i for i, o in enumerate(ops_norm) if any(k in o for k in ("grade", "lut", "grain", "atmosphere_and_optics", "color_balance"))), None)
    if grade_idx is not None:
        for must_precede in ("upscale", "lipsync"):
            idx = next((i for i, o in enumerate(ops_norm) if must_precede in o), None)
            if idx is not None and idx > grade_idx:
                findings.append({
                    "code": "DV02",
                    "severity": "error",
                    "target": must_precede,
                    "message": f"Order violation: `{must_precede}` (step {idx}) executed after color grading/grain (step {grade_idx}); must run BEFORE grade & grain",
                })

    # DV03: Textless clean feed, 5 separated stems, and M&E WAV for archive/localization
    deliv = deliverables or {}
    if deliv.get("archive_or_localization_required", False):
        if not deliv.get("textless_master"):
            findings.append({
                "code": "DV03",
                "severity": "warning",
                "target": "textless_master",
                "message": "Archive/localization delivery missing Textless clean-feed master",
            })
        stems = {str(s).upper() for s in (deliv.get("stems") or [])}
        missing_stems = [s for s in REQUIRED_FIVE_STEMS if s not in stems]
        if missing_stems:
            findings.append({
                "code": "DV03",
                "severity": "warning",
                "target": "audio_stems",
                "message": f"Missing separated 5-stem WAV track(s): {', '.join(missing_stems)}",
            })
        if not deliv.get("me_track"):
            findings.append({
                "code": "DV03",
                "severity": "warning",
                "target": "me_track",
                "message": "Missing M&E (Music & Effects) WAV track for rapid multi-language dubbing",
            })

    # DV04: Compliance sign-off checklist
    if compliance is not None:
        missing_comp = [k for k in COMPLIANCE_KEYS if not bool(compliance.get(k))]
        if missing_comp:
            findings.append({
                "code": "DV04",
                "severity": "warning",
                "target": "compliance",
                "message": f"Incomplete delivery compliance sign-off: {', '.join(missing_comp)}",
            })

    return {
        "format": "delivery-audit/1",
        "doc": "DES-106",
        "project": project.resolve().name,
        "ok": not any(f["severity"] == "error" for f in findings),
        "finding_count": len(findings),
        "findings": findings,
    }
