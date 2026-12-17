"""Round 18: generation/render time estimation and progress reporting (warning mode).

Time is never an approval-gate input: nothing here blocks submission, and the
credit report carries the estimate outside ``approval_basis`` so a changed
estimate cannot invalidate an approval. Estimates are ranges with a sample
count and a basis label, never point values invented by the host. When there
is no basis the honest answer is "추정 불가" / "남은 시간 미산출".

Elapsed generation time is queue wait + generation + polling delay, measured
from Attempt.reserved_at to the terminal Receipt.observed_at. It is labelled
as such ("큐 대기 포함") and must not be read as pure generation time.
Credit typical multipliers are never applied to time.
"""
from __future__ import annotations

import math
import statistics
from datetime import datetime, timezone

MIN_SAMPLES = 10  # sample guard: below this, history quartiles are not quoted
QUEUE_LABEL = "큐 대기 포함 (예약~완료 관측)"
SUCCESS_PHASES = {"succeeded", "downloaded"}
EXCLUDED_PHASES = {"remote_failed", "failed", "cancelled", "not_received", "timeout", "timed_out"}
# Local render band around the calibrated value: disk contention / throttling
# are absorbed by width, not by a point estimate.
RENDER_BAND = (0.7, 1.5)


def parse_ts(value) -> datetime | None:
    """ISO-8601 timestamp -> aware datetime; None/unparseable -> None (unrecorded)."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def resolution_bucket(width, height) -> str:
    """Coarse pixel-count bucket so near-identical sizes share history."""
    if not (isinstance(width, (int, float)) and isinstance(height, (int, float)) and width > 0 and height > 0):
        return "unknown"
    px = float(width) * float(height)
    for limit, name in ((500_000, "<=480p"), (1_200_000, "<=720p"), (2_500_000, "<=1080p"),
                        (5_000_000, "<=1440p"), (10_000_000, "<=4k")):
        if px <= limit:
            return name
    return ">4k"


def duration_bucket(duration_s) -> str:
    if not (isinstance(duration_s, (int, float)) and duration_s > 0):
        return "unknown"
    for limit, name in ((5, "<=5s"), (10, "<=10s"), (15, "<=15s"), (30, "<=30s"), (60, "<=60s")):
        if duration_s <= limit:
            return name
    return ">60s"


def _record_fields(record: dict) -> dict:
    """Normalize an Attempt dict (production State JSON) or a flat sample dict."""
    prepared = record.get("prepared") if isinstance(record.get("prepared"), dict) else {}
    capability = prepared.get("capability") if isinstance(prepared.get("capability"), dict) else {}
    return {
        "id": record.get("id") or record.get("attempt_id"),
        "phase": str(record.get("phase") or "").lower(),
        "model": record.get("model") or capability.get("model"),
        "width": record.get("width") or capability.get("width"),
        "height": record.get("height") or capability.get("height"),
        "duration_s": record.get("duration_s") or prepared.get("duration_s"),
        "reserved_at": record.get("reserved_at"),
        # terminal observation wins; a later download observation must not
        # stretch the generation elapsed time.
        "observed_at": record.get("terminal_observed_at") or record.get("observed_at"),
    }


def collect_samples(records) -> tuple[list[dict], dict]:
    """Valid elapsed samples + exclusion counts (never silently dropped).

    Excluded: duplicate attempt ids (later copies), missing timestamps
    (null = unrecorded, not zero), clock reversal (observed < reserved),
    and failed/cancelled/timeout attempts (survivor-bias guard: slow cuts
    that die must not vanish from the count, but they are not generation
    times either, so they are counted separately, not averaged in).
    """
    samples: list[dict] = []
    excluded = {"duplicate": 0, "missing_timestamp": 0, "clock_reversal": 0,
                "failed_or_cancelled": 0, "not_terminal": 0}
    seen: set = set()
    for record in records or []:
        if not isinstance(record, dict):
            continue
        f = _record_fields(record)
        if f["id"] is not None:
            if f["id"] in seen:
                excluded["duplicate"] += 1
                continue
            seen.add(f["id"])
        if f["phase"] in EXCLUDED_PHASES:
            excluded["failed_or_cancelled"] += 1
            continue
        if f["phase"] not in SUCCESS_PHASES:
            excluded["not_terminal"] += 1
            continue
        reserved, observed = parse_ts(f["reserved_at"]), parse_ts(f["observed_at"])
        if reserved is None or observed is None:
            excluded["missing_timestamp"] += 1
            continue
        elapsed = (observed - reserved).total_seconds()
        if elapsed < 0:
            excluded["clock_reversal"] += 1
            continue
        samples.append({
            "attempt_id": f["id"], "model": f["model"],
            "resolution_bucket": resolution_bucket(f["width"], f["height"]),
            "duration_bucket": duration_bucket(f["duration_s"]),
            "elapsed_s": round(elapsed, 3),
        })
    return samples, excluded


def _quartiles(values: list[float]) -> tuple[float, float, float]:
    ordered = sorted(values)
    median = statistics.median(ordered)
    if len(ordered) == 1:
        return ordered[0], median, ordered[0]
    q1, _, q3 = statistics.quantiles(ordered, n=4, method="inclusive")
    return q1, median, q3


def estimate_generation(records, *, model=None, width=None, height=None, duration_s=None,
                        fallback: dict | None = None, min_samples: int = MIN_SAMPLES) -> dict:
    """Per-cut generation time range from history, else model-facts fallback.

    ``fallback`` is model_facts.typical_generation() output (or None).
    Below the sample guard the quartiles are not quoted; the fallback is
    labelled confidence=low with its source and verified date.
    """
    samples, excluded = collect_samples(records)
    key = {"model": model, "resolution_bucket": resolution_bucket(width, height),
           "duration_bucket": duration_bucket(duration_s)}
    matched = [s for s in samples
               if (model is None or s["model"] == model)
               and (key["resolution_bucket"] == "unknown" or s["resolution_bucket"] == key["resolution_bucket"])
               and (key["duration_bucket"] == "unknown" or s["duration_bucket"] == key["duration_bucket"])]
    base = {"key": key, "sample_count": len(matched), "excluded": excluded,
            "label": QUEUE_LABEL, "min_samples": min_samples}
    if len(matched) >= min_samples:
        q1, median, q3 = _quartiles([s["elapsed_s"] for s in matched])
        return {**base, "status": "history", "confidence": "medium",
                "low_s": round(q1, 1), "typical_s": round(median, 1), "high_s": round(q3, 1),
                "basis": f"이력 {len(matched)}컷 중앙값·사분위 ({QUEUE_LABEL})"}
    if fallback and isinstance(fallback.get("typical_generation_s"), (int, float)) \
            and fallback["typical_generation_s"] > 0:
        return {**base, "status": "fallback", "confidence": "low",
                "low_s": None, "typical_s": float(fallback["typical_generation_s"]), "high_s": None,
                "source": fallback.get("source"), "verified_at": fallback.get("verified_at"),
                "fact_status": fallback.get("status"),
                "basis": (f"model-facts typical_generation_s 기준값 (표본 {len(matched)}컷 < {min_samples}, "
                          f"출처 {fallback.get('source') or '미기록'}, 확인일 {fallback.get('verified_at') or '미기록'}, "
                          f"신뢰도 low, {QUEUE_LABEL})")}
    return {**base, "status": "unknown", "confidence": "none",
            "low_s": None, "typical_s": None, "high_s": None,
            "basis": f"추정 불가: 이력 표본 {len(matched)}컷 (< {min_samples})이고 model-facts 기준값도 없음"}


def critical_path_band(cuts, *, per_cut_low_s, per_cut_typical_s, per_cut_high_s,
                       max_active=None) -> dict:
    """Upper/lower band only: chained cuts are sequential, independent cuts
    run in ceil(n / max_active) slot waves. No credit multiplier is applied.

    low waves  = max(longest chain, ceil(total / max_active))  (perfect packing)
    high waves = longest chain + ceil(independent / max_active) (no overlap)
    Missing chain targets / cycles / unknown max_active are warnings, and the
    band is labelled as assuming what it assumed.
    """
    warnings: list[str] = []
    cuts = [c for c in (cuts or []) if isinstance(c, dict) and c.get("id")]
    ids = [str(c["id"]) for c in cuts]
    if len(set(ids)) != len(ids):
        warnings.append("duplicate cut ids: chain edges are ambiguous")
    id_set = set(ids)
    parent: dict[str, str] = {}
    for c in cuts:
        src = c.get("chain_from")
        if src:
            if str(src) not in id_set:
                warnings.append(f"chain_from target missing for {c['id']}: {src} (edge ignored, band may understate)")
            else:
                parent[str(c["id"])] = str(src)
    if cuts and not parent:
        warnings.append("no chain_from edges recorded: band assumes all cuts are independent "
                        "(chained cuts would make the real time longer)")

    def chain_len(node: str, trail: frozenset) -> int:
        if node in trail:
            warnings.append(f"chain cycle at {node}: edge ignored")
            return 0
        prev = parent.get(node)
        return 1 + chain_len(prev, trail | {node}) if prev else 1

    longest = max((chain_len(i, frozenset()) for i in ids), default=0)
    chained = set(parent) | set(parent.values())
    independent = len([i for i in ids if i not in chained])
    if not (isinstance(max_active, int) and max_active >= 1):
        warnings.append("max_active unknown: band assumes 1 (fully sequential independent cuts)")
        max_active = 1
    total = len(ids)
    low_waves = max(longest, math.ceil(total / max_active)) if total else 0
    high_waves = longest + math.ceil(independent / max_active) if total else 0
    band = {"cut_count": total, "longest_chain": longest, "independent_cuts": independent,
            "max_active": max_active, "low_waves": low_waves, "high_waves": high_waves,
            "warnings": sorted(set(warnings))}
    if per_cut_typical_s is None or not total:
        return {**band, "status": "unknown", "low_s": None, "typical_s": None, "high_s": None}
    low_per = per_cut_low_s if isinstance(per_cut_low_s, (int, float)) else per_cut_typical_s
    high_per = per_cut_high_s if isinstance(per_cut_high_s, (int, float)) else per_cut_typical_s
    return {**band, "status": "band",
            "low_s": round(low_waves * low_per, 1),
            "typical_s": round(low_waves * per_cut_typical_s, 1),
            "high_s": round(high_waves * high_per, 1)}


def estimate_render(*, width, height, duration_s, codec_factor=1.0, previous: dict | None = None) -> dict:
    """Local render range calibrated by the previous measured run.

    previous = {width, height, duration_s, codec_factor?, elapsed_s} from the
    last finish/render evidence. Without a measured previous run there is no
    estimate (never a made-up constant). Returns a band, not a point.
    """
    def work(w, h, d, f):
        if all(isinstance(v, (int, float)) and v > 0 for v in (w, h, d, f)):
            return float(w) * float(h) * float(d) * float(f)
        return None

    target = work(width, height, duration_s, codec_factor)
    if target is None:
        return {"status": "unknown", "low_s": None, "high_s": None,
                "basis": "추정 불가: 해상도·길이·코덱 계수가 필요함"}
    if not isinstance(previous, dict) or not isinstance(previous.get("elapsed_s"), (int, float)) \
            or previous["elapsed_s"] <= 0:
        return {"status": "unknown", "low_s": None, "high_s": None,
                "basis": "추정 불가: 직전 실측 elapsed 기록이 없음 (finish/render 실행 시 기록됨)"}
    prev_work = work(previous.get("width"), previous.get("height"),
                     previous.get("duration_s"), previous.get("codec_factor", 1.0))
    if prev_work is None:
        return {"status": "unknown", "low_s": None, "high_s": None,
                "basis": "추정 불가: 직전 실측의 해상도·길이가 기록되지 않음"}
    calibration = float(previous["elapsed_s"]) / prev_work
    calibrated = target * calibration
    return {"status": "calibrated", "confidence": "low",
            "low_s": round(calibrated * RENDER_BAND[0], 1),
            "high_s": round(calibrated * RENDER_BAND[1], 1),
            "calibration_s_per_pixel_second": calibration,
            "basis": (f"직전 실측 {previous['elapsed_s']}s 보정 계수 기준 범위 "
                      f"(x{RENDER_BAND[0]}–x{RENDER_BAND[1]}, 디스크 경합·스로틀링 흡수, 점추정 아님)")}


def _minutes(seconds) -> str:
    if not isinstance(seconds, (int, float)):
        return "?"
    return f"{seconds / 60:.0f}분" if seconds >= 90 else f"{seconds:.0f}초"


def summary_line(block: dict) -> str:
    """One fixed-template line for the credit report summary."""
    per_cut = block.get("per_cut") or {}
    band = block.get("total_band") or {}
    if per_cut.get("status") == "unknown" or band.get("status") == "unknown":
        return "시간: 추정 불가 (이력 표본 부족·기준값 없음; 승인 판단과 무관)"
    typical, high = band.get("typical_s"), band.get("high_s")
    sample = per_cut.get("sample_count", 0)
    if per_cut.get("status") == "fallback":
        return (f"시간: 보통 약 {_minutes(typical)} (model-facts 기준값, 신뢰도 low, "
                f"표본 {sample}컷, {QUEUE_LABEL}; 승인 판단과 무관)")
    return (f"시간: 보통 약 {_minutes(typical)}, 많으면 {_minutes(high)} "
            f"(표본 {sample}컷, {QUEUE_LABEL}; 승인 판단과 무관)")


def build_time_estimate(records=None, *, model=None, width=None, height=None, duration_s=None,
                        fallback: dict | None = None, cuts=None, max_active=None) -> dict:
    """time_estimate block for the credit report (outside approval_basis)."""
    per_cut = estimate_generation(records, model=model, width=width, height=height,
                                  duration_s=duration_s, fallback=fallback)
    band = critical_path_band(cuts or [], per_cut_low_s=per_cut["low_s"],
                              per_cut_typical_s=per_cut["typical_s"],
                              per_cut_high_s=per_cut["high_s"], max_active=max_active)
    block = {"per_cut": per_cut, "total_band": band,
             "note": "reference only; never an approval-gate condition, credit multipliers not applied to time"}
    block["summary_line"] = summary_line(block)
    return block


def format_progress(*, completed_cuts, total_cuts, started_at=None, now=None, eta_s=None) -> str:
    """Fixed progress template: only state-derived numbers, no invented ETA."""
    started, current = parse_ts(started_at), parse_ts(now) if isinstance(now, str) else now
    if started is not None and isinstance(current, datetime):
        elapsed = max(0.0, (current - started).total_seconds())
        elapsed_part = f"{_minutes(elapsed)} 경과"
    else:
        elapsed_part = "경과 시간 미기록"
    eta_part = f"남은 시간 약 {_minutes(eta_s)}" if isinstance(eta_s, (int, float)) and eta_s >= 0 \
        else "남은 시간 미산출"
    return f"{total_cuts}컷 중 {completed_cuts}컷 완료, {elapsed_part}, {eta_part}"


def should_report(*, completed_cuts, last_reported_completed=None) -> bool:
    """Report trigger is the cut-completion event only (no ratio/time dual
    condition). last_reported_at/completed dedupes repeat reports."""
    if last_reported_completed is None:
        return completed_cuts > 0
    return completed_cuts > last_reported_completed
