#!/usr/bin/env python3
"""Canonical root bridge into `video-postproduction-skills` engines (DES-85).

Eliminates duplicated FFmpeg post-processing logic across direct-edit routes
(`R-DUB-LOCALIZE`, `R-LONG-TO-SHORTS`, `R-BRANDED-SHORTS-EDIT`) by exposing
the canonical postproduction operations and the DES-76 non-silent video gate.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POST_ROOT = ROOT / "video-postproduction-skills"
if str(POST_ROOT) not in sys.path:
    sys.path.insert(0, str(POST_ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from non_silent_video_gate import check_video_file as check_non_silent  # noqa: E402
from postproduction.color_ops import color_qa, shot_match  # noqa: E402
from postproduction.edit_ops import (  # noqa: E402
    apply_approved_trims,
    camera_zoom_fix,
    color_balance_grade,
    detect_silences,
    duck_music,
    overlay_pip,
    render_contact_sheet,
    smart_reframe_vertical,
    speed_ramp,
    tonemap_hdr_to_sdr,
)
from postproduction.finish_ops import (  # noqa: E402
    PROFILES,
    assemble_sequence,
    dialogue_chain,
    encode_delivery,
    normalize_loudness,
    upscale_video,
)

__all__ = [
    "PROFILES",
    "apply_approved_trims",
    "assemble_sequence",
    "camera_zoom_fix",
    "check_non_silent",
    "color_balance_grade",
    "color_qa",
    "detect_silences",
    "dialogue_chain",
    "duck_music",
    "encode_delivery",
    "normalize_loudness",
    "overlay_pip",
    "render_contact_sheet",
    "shot_match",
    "smart_reframe_vertical",
    "speed_ramp",
    "tonemap_hdr_to_sdr",
    "upscale_video",
]
