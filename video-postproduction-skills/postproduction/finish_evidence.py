"""Judge attached finish_evidence by lineage and its own recorded measurements (PG3/PG5 technical support only)."""
from postproduction.finish_ops import OpResult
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
        case "export_otio":
            return QualityVerdict.PASS if m.get("roundtrip_equal") == 1.0 else QualityVerdict.FAIL
        case "measure_quality":
            return QualityVerdict.PASS if m.get("verified") == 1.0 else QualityVerdict.UNVERIFIED
        case "color_qa":
            return QualityVerdict.FAIL if m.get("issue_count", 0.0) > 0.0 else QualityVerdict.PASS
        case "visual_seam_check" | "audio_seam_check":
            return QualityVerdict.FAIL if m.get("failed_seams", 0.0) > 0.0 else QualityVerdict.PASS
        case "deflicker":
            return QualityVerdict.PASS if m.get("flicker_reduced") == 1.0 else QualityVerdict.UNVERIFIED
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


def evidence_status(evidence: tuple[OpResult, ...], known: frozenset[str]) -> QualityVerdict:
    """NOT_APPLICABLE when empty; any FAIL wins; unknown lineage or unverified measurement is UNVERIFIED."""
    if not evidence:
        return QualityVerdict.NOT_APPLICABLE
    reachable = set(known)
    verdicts: list[QualityVerdict] = []
    for item in evidence:
        verdict = _op_verdict(item)
        if item.input_sha256 not in reachable and verdict != QualityVerdict.FAIL:
            verdict = QualityVerdict.UNVERIFIED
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


PG5_OPS = frozenset({"encode_delivery", "measure_quality", "export_otio"})


def for_gate(evidence: tuple[OpResult, ...], gate: str) -> tuple[OpResult, ...]:
    """PG5 owns delivery/quality/interchange ops; PG3 owns field work (color, sound, retime)."""
    return tuple(e for e in evidence if (e.op in PG5_OPS) == (gate == "PG5"))
