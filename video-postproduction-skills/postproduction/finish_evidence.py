"""Judge attached finish_evidence by lineage and its own recorded measurements (PG3/PG5 technical support only)."""
from postproduction.finish_ops import PROFILES, OpResult
from postproduction.quality_models import QualityVerdict

LOUDNESS_TOLERANCE_LU = 1.0
TRUE_PEAK_MARGIN_DB = 0.1


def _op_verdict(item: OpResult) -> QualityVerdict:
    m = item.measurements
    match item.op:
        case "normalize_loudness":
            needed = ("output_i", "output_tp", "target_i", "target_tp")
            if any(k not in m for k in needed):
                return QualityVerdict.UNVERIFIED
            if (abs(m["output_i"] - m["target_i"]) > LOUDNESS_TOLERANCE_LU
                    or m["output_tp"] > m["target_tp"] + TRUE_PEAK_MARGIN_DB):
                return QualityVerdict.FAIL
            return QualityVerdict.PASS
        case "encode_delivery":
            # Profile-contract verdict (round 26). Pre-26 evidence has no
            # profile_id: legacy -> UNVERIFIED, never retroactive FAIL/PASS.
            profile = PROFILES.get(item.details.get("profile_id", ""))
            if profile is None:
                return QualityVerdict.UNVERIFIED
            needed = ("width", "height", "faststart", "video_kbps", "src_width", "src_height",
                      "audio_streams_out", "channels_out", "fps", "upscale_applied")
            if any(k not in m for k in needed) or not item.details.get("video_codec"):
                return QualityVerdict.UNVERIFIED
            if profile.width is not None and (m["width"], m["height"]) != (profile.width, profile.height):
                return QualityVerdict.FAIL
            if profile.faststart and m["faststart"] != 1.0:
                return QualityVerdict.FAIL
            if profile.keyframe_seconds is not None:
                gap = m.get("max_keyframe_interval")
                if gap is None:
                    return QualityVerdict.UNVERIFIED
                if gap > profile.keyframe_seconds + 1 / 24:
                    return QualityVerdict.FAIL
            expected_ext = {"libx264": "mp4", "prores_ks": "mov"}.get(profile.video_codec)
            if expected_ext and item.details.get("container") != expected_ext:
                return QualityVerdict.FAIL
            expected_codec = {"libx264": "h264", "prores_ks": "prores"}.get(profile.video_codec)
            if expected_codec and item.details.get("video_codec") != expected_codec:
                return QualityVerdict.FAIL
            if m["audio_streams_out"] > 1:
                return QualityVerdict.FAIL
            if profile.channels is not None and m["audio_streams_out"] == 1 and m["channels_out"] != profile.channels:
                return QualityVerdict.FAIL
            return QualityVerdict.PASS
        case "dialogue_chain":
            needed = ("output_i", "output_tp", "target_i", "target_tp")
            if any(k not in m for k in needed):
                return QualityVerdict.UNVERIFIED
            if (abs(m["output_i"] - m["target_i"]) > LOUDNESS_TOLERANCE_LU
                    or m["output_tp"] > m["target_tp"] + TRUE_PEAK_MARGIN_DB):
                return QualityVerdict.FAIL
            return QualityVerdict.PASS
        case "crossfade_join":
            if m.get("handle_free_jcut_warning") == 1.0 or m.get("lcut_tail_padded") == 1.0:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS
        case "export_otio":
            return QualityVerdict.PASS if m.get("roundtrip_equal") == 1.0 else QualityVerdict.FAIL
        case "measure_quality":
            return QualityVerdict.PASS if m.get("verified") == 1.0 else QualityVerdict.UNVERIFIED
        case "color_qa":
            return QualityVerdict.FAIL if m.get("issue_count", 0.0) > 0.0 else QualityVerdict.PASS
        case "visual_seam_check":
            if "failed_seams" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.FAIL if m["failed_seams"] > 0.0 else QualityVerdict.PASS
        case "audio_seam_check":
            if "failed_seams" in m:
                return QualityVerdict.FAIL if m["failed_seams"] > 0.0 else QualityVerdict.PASS
            if any(k in m for k in ("jump_count", "out_of_range_s", "drone_suspects")):
                bad = (
                    m.get("jump_count", 0.0) > 0.0
                    or m.get("out_of_range_s", 0.0) > 0.0
                    or m.get("drone_suspects", 0.0) > 0.0
                )
                return QualityVerdict.FAIL if bad else QualityVerdict.PASS
            return QualityVerdict.UNVERIFIED
        case "deflicker":
            return QualityVerdict.PASS if m.get("flicker_reduced") == 1.0 else QualityVerdict.UNVERIFIED
        case "duck_music":
            if "duration_s" not in m or "depth_db" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["duration_s"] > 0.0 and m["depth_db"] > 0.0 else QualityVerdict.FAIL
        case "speed_ramp":
            if "frames" not in m or "source_span_s" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["frames"] > 0.0 and m["source_span_s"] > 0.0 else QualityVerdict.FAIL
        case "overlay_pip":
            if "width" not in m or "height" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["width"] > 0.0 and m["height"] > 0.0 else QualityVerdict.FAIL
        case "color_balance":
            if "clip_low_pct" not in m or "clip_high_pct" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS
        case "tonemap_hdr":
            return QualityVerdict.PASS if m.get("tonemapped") == 1.0 else QualityVerdict.UNVERIFIED
        case "contact_sheet":
            if "tiles" not in m or "sheet_width" not in m or "sheet_height" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["tiles"] >= 1.0 and m["sheet_width"] > 0.0 else QualityVerdict.FAIL
        case "camera_zoom_fix":
            if "scale" not in m or "frames" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["scale"] >= 0.999 and m["frames"] > 0.0 else QualityVerdict.FAIL
        case "apply_trims":
            if "kept_segments" not in m or "frames" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["kept_segments"] >= 1.0 and m["frames"] > 0.0 else QualityVerdict.FAIL
        case "hybrid_still_clip":
            if "frames" not in m or "duration_s" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["frames"] >= 1.0 and m["duration_s"] > 0.0 else QualityVerdict.FAIL
        case "render_insert":
            if "width" not in m or "height" not in m or "frames" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["frames"] >= 1.0 and m["width"] > 0.0 else QualityVerdict.FAIL
        case "composite_insert":
            if "width" not in m or "height" not in m or "duration_s" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["width"] > 0.0 and m["duration_s"] > 0.0 else QualityVerdict.FAIL
        case "export_otio_multitrack" | "export_edl" | "export_fcpxml":
            return QualityVerdict.PASS if m.get("roundtrip_equal") == 1.0 else QualityVerdict.FAIL
        case "smart_reframe":
            if "width" not in m or "height" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["width"] > 0.0 and m["height"] > 0.0 else QualityVerdict.FAIL
        case "color_scopes":
            if "width" not in m or "height" not in m or "luma_mean" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["width"] > 0.0 and m["height"] > 0.0 else QualityVerdict.FAIL
        case "export_active_ass":
            if "cues" not in m or "word_events" not in m:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS if m["cues"] >= 1.0 and m["word_events"] >= m["cues"] else QualityVerdict.FAIL
        case "extract_audio":
            return QualityVerdict.PASS if m.get("extracted") == 1.0 else QualityVerdict.UNVERIFIED
        case "scale_stem":
            return QualityVerdict.PASS if m.get("scaled") == 1.0 else QualityVerdict.UNVERIFIED
        case "caption_sidecar":
            return (
                QualityVerdict.PASS
                if m.get("cues", 0.0) >= 1.0 and m.get("roundtrip_equal") == 1.0
                else QualityVerdict.FAIL
            )
        case "render_stem":
            return (
                QualityVerdict.PASS
                if m.get("events", 0.0) >= 1.0 and m.get("duration_s", 0.0) > 0.0
                else QualityVerdict.UNVERIFIED
            )
        case "sum_stems":
            return QualityVerdict.PASS if m.get("stems", 0.0) >= 1.0 else QualityVerdict.UNVERIFIED
        case "mux_audio":
            return QualityVerdict.PASS if m.get("muxed") == 1.0 else QualityVerdict.UNVERIFIED
        case "build_multitrack_spec":
            return QualityVerdict.PASS if m.get("tracks", 0.0) >= 1.0 else QualityVerdict.UNVERIFIED
        case "upscale":
            # Size PASS and quality review are separate judgements (DES-63 r6):
            # lanczos reaching the target size never proves face/text quality.
            if "size_pass" in m:
                if m.get("size_pass") != 1.0:
                    return QualityVerdict.FAIL
            elif m.get("upscaled_to_1080p") != 1.0:  # legacy evidence
                return QualityVerdict.FAIL
            if m.get("quality_review_required") == 1.0 and m.get("quality_reviewed") != 1.0:
                return QualityVerdict.UNVERIFIED
            return QualityVerdict.PASS
        case _:
            return QualityVerdict.PASS


def _inputs_reachable(item: OpResult, reachable: set[str]) -> bool:
    if item.input_sha256 not in reachable:
        return False
    extra = item.details.get("extra_input_sha256s", "")
    if extra:
        for h in extra.split(","):
            hs = h.strip()
            if hs and hs not in reachable:
                return False
    return True


def evidence_status(evidence: tuple[OpResult, ...], known: frozenset[str]) -> QualityVerdict:
    """NOT_APPLICABLE when empty; any FAIL wins; unknown lineage or unverified measurement is UNVERIFIED."""
    if not evidence:
        return QualityVerdict.NOT_APPLICABLE
    reachable = set(known)
    verdicts: list[QualityVerdict] = []
    for item in evidence:
        verdict = _op_verdict(item)
        if not _inputs_reachable(item, reachable) and verdict != QualityVerdict.FAIL:
            verdict = QualityVerdict.UNVERIFIED
        if verdict == QualityVerdict.PASS:
            reachable.add(item.output_sha256)
        verdicts.append(verdict)
    if QualityVerdict.FAIL in verdicts:
        return QualityVerdict.FAIL
    if QualityVerdict.UNVERIFIED in verdicts:
        return QualityVerdict.UNVERIFIED
    return QualityVerdict.PASS


def combine(gate: QualityVerdict, evidence: QualityVerdict) -> QualityVerdict:
    """Evidence can only lower a gate, never raise it."""
    if evidence == QualityVerdict.NOT_APPLICABLE or gate == QualityVerdict.FAIL:
        return gate
    if evidence == QualityVerdict.FAIL:
        return QualityVerdict.FAIL
    if evidence == QualityVerdict.UNVERIFIED or gate != QualityVerdict.PASS:
        return QualityVerdict.UNVERIFIED if gate == QualityVerdict.PASS else gate
    return gate


PG5_OPS = frozenset({
    "encode_delivery", "measure_quality", "export_otio", "export_otio_multitrack",
    "export_edl", "export_fcpxml", "build_multitrack_spec",
})


def for_gate(evidence: tuple[OpResult, ...], gate: str) -> tuple[OpResult, ...]:
    """PG5 owns delivery/quality/interchange ops; PG3 owns field work (color, sound, retime)."""
    return tuple(e for e in evidence if (e.op in PG5_OPS) == (gate == "PG5"))


def gate_evidence_status(evidence: tuple[OpResult, ...], gate: str, known: frozenset[str]) -> QualityVerdict:
    """Evaluate one gate's ops using full cross-gate SHA-256 lineage (DES-87).

    Unlike `evidence_status(for_gate(...))`, intermediate outputs produced by verified
    PG3 ops stay reachable for downstream PG5 ops (e.g. `mux_audio` -> `encode_delivery`)
    and vice versa (`encode_delivery` -> `contact_sheet`), while failed or unverified
    upstream ops never launder downstream lineage.
    """
    if not evidence:
        return QualityVerdict.NOT_APPLICABLE
    reachable = set(known)
    gate_verdicts: list[QualityVerdict] = []
    for item in evidence:
        verdict = _op_verdict(item)
        if not _inputs_reachable(item, reachable) and verdict != QualityVerdict.FAIL:
            verdict = QualityVerdict.UNVERIFIED
        if verdict == QualityVerdict.PASS:
            reachable.add(item.output_sha256)
        if (item.op in PG5_OPS) == (gate == "PG5"):
            gate_verdicts.append(verdict)
    if not gate_verdicts:
        return QualityVerdict.NOT_APPLICABLE
    if QualityVerdict.FAIL in gate_verdicts:
        return QualityVerdict.FAIL
    if QualityVerdict.UNVERIFIED in gate_verdicts:
        return QualityVerdict.UNVERIFIED
    return QualityVerdict.PASS
