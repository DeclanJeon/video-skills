"""Estimated-credit notice and user approval before paid generation (DES-36 §8.3).

No caps, no expiry, no retry limits: the user is told the estimate (or that it is unknown and why)
and approves once. The approval is a ledger RUL record bound to the sha256 of the report file.
Nothing here spends credits or calls a provider.
"""
from __future__ import annotations

from datetime import datetime, timezone
import csv
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any, NotRequired, TypedDict

REPORT_NAME = "credit-estimate-v1.json"
GATE_REPORT_NAMES = {
    "AP-VID": REPORT_NAME,
    "AP-IMG": "credit-estimate-ap-img-v1.json",
    "AP-AUD": "credit-estimate-ap-aud-v1.json",
    "AP-MUS": "credit-estimate-ap-mus-v1.json",
}
GMF_NAME = "generation-manifest-v1.json"  # keep equal to production.gmf.GMF_NAME (a qa test pins it)
GATES = ("AP-VID", "AP-IMG", "AP-AUD", "AP-MUS")
DEVIATION_NOTICE_RATIO = 0.25
PRICE_CACHE_NAME = "credit-price-cache.json"
UNKNOWN_CHOICES = ("trial_first", "full_proceed")
BALANCE_STATES = ("sufficient", "tight", "exceeds", "balance_unknown")
# 3-point reference range (P4): not a limit, never blocks (user decision DES-36 §8.3)
RANGE_FACTORS = {"low": 1.0, "typical": 1.5, "high": 2.75}


def _canonical_sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def basis_sha256(report: dict) -> str | None:
    basis = report.get("approval_basis")
    return _canonical_sha(basis) if isinstance(basis, dict) else None


def balance_status(balance: float | None, estimate_value: float | None) -> str:
    """4-state balance check (P1). Unknown balance/estimate is never silently 'sufficient'."""
    if balance is None or estimate_value is None:
        return "balance_unknown"
    if balance >= estimate_value * RANGE_FACTORS["typical"]:
        return "sufficient"
    if balance >= estimate_value:
        return "tight"
    return "exceeds"


def estimate_range(value: float | None) -> dict | None:
    if value is None:
        return None
    return {k: round(value * f, 4) for k, f in RANGE_FACTORS.items()} | {"note": "reference range only, not a limit"}


def record_observed_price(project: Path | str, *, model: str, unit_price: float, unit: str = "credits",
                          observed_on: str | None = None) -> dict:
    """Local price cache from a user-observed trial (P1 unknown guard)."""
    project = Path(project).resolve(strict=True)
    cache = _json(project / PRICE_CACHE_NAME) or {}
    entry = {"model": model, "unit_price": float(unit_price), "unit": unit,
             "source": "user_observed", "confidence": "user_observed",
             "observed_on": observed_on or datetime.now(timezone.utc).date().isoformat()}
    cache[model] = entry
    (project / PRICE_CACHE_NAME).write_text(json.dumps(cache, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return entry


def read_live_provider_balance(
    provider: str | None,
    state_path: Path | None = None,
) -> tuple[float | None, str | None]:
    """Read live provider credit balance from ~/.config/cpp-dashboard/state.json when available."""
    if not provider:
        return None, None
    path = state_path or (Path.home() / ".config" / "cpp-dashboard" / "state.json")
    data = _json(path)
    if not isinstance(data, dict):
        return None, None
    key = provider.strip().lower()
    pools = data.get("providers") if isinstance(data.get("providers"), dict) else data
    entry = pools.get(key) if isinstance(pools, dict) else None
    if isinstance(entry, dict):
        for field in ("remaining", "credits", "balance"):
            val = entry.get(field)
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                return float(val), "cpp-dashboard:state.json"
    elif isinstance(entry, (int, float)) and not isinstance(entry, bool):
        return float(entry), "cpp-dashboard:state.json"
    return None, None


def _count_video_gens(root: Path) -> int:
    """Count planned video GEN packets including previs_v2v PV-<cut> entries (DES-88)."""
    gmf = _json(root / "generation-manifest-v1.json")
    if isinstance(gmf, dict) and isinstance(gmf.get("gens"), list) and gmf["gens"]:
        return len(gmf["gens"])
    prompt_dir = root / "06_prompt"
    vpr_count = len(list(prompt_dir.rglob("VPR*.md"))) if prompt_dir.is_dir() else 0
    previs_dir = root / "04_board" / "previs"
    pv_count = len(list(previs_dir.glob("*/v2v_prompt.txt"))) if previs_dir.is_dir() else 0
    return vpr_count + pv_count


def build_bundle_summary(project: Path | str) -> dict:
    """Unified multimodal Phase 2 credit summary (video GENs + VO + music MPR + SFX SPR)."""
    root = Path(project).resolve()
    prompt_dir = root / "06_prompt"
    gen_count = _count_video_gens(root)
    nar_doc = _json(prompt_dir / "narration-plan-v1.json") if prompt_dir.is_dir() else None
    vo_segments = len((nar_doc or {}).get("segments") or []) if isinstance(nar_doc, dict) else 0
    mpr_count = len(list(prompt_dir.glob("MPR-*.map.json"))) if prompt_dir.is_dir() else 0
    spr_count = len(list(prompt_dir.glob("SPR-*.map.json"))) if prompt_dir.is_dir() else 0
    return {
        "schema": "credit-bundle-summary/1",
        "project": str(root),
        "targets": {
            "video_gens": gen_count,
            "voice_segments": vo_segments,
            "music_cues": mpr_count,
            "sfx_cues": spr_count,
        },
        "gates": gate_badges(root),
    }


def _cached_price(project: Path, model: str | None) -> tuple[float | None, str | None, str | None]:
    if not model:
        return None, None, None
    entry = (_json(project / PRICE_CACHE_NAME) or {}).get(model)
    if isinstance(entry, dict) and isinstance(entry.get("unit_price"), (int, float)):
        return float(entry["unit_price"]), f"user_observed cache ({entry.get('observed_on')})", entry.get("unit")
    return None, None, None


def delta_notice(old: dict | None, new: dict) -> str | None:
    """P3: scope-change delta vs the previous report, e.g. '+40 (2 more clips)'."""
    if not isinstance(old, dict):
        return None
    old_v = (old.get("estimate") or {}).get("value")
    new_v = (new.get("estimate") or {}).get("value")
    if not (isinstance(old_v, (int, float)) and isinstance(new_v, (int, float))) or old_v == new_v:
        return None
    old_n = (old.get("targets") or {}).get("billed_clip_count")
    new_n = (new.get("targets") or {}).get("billed_clip_count")
    clip_part = ""
    if isinstance(old_n, int) and isinstance(new_n, int) and old_n != new_n:
        clip_part = f" ({new_n - old_n:+d} billed clips)"
    return f"estimate delta {new_v - old_v:+g} {new.get('unit') or 'credits'}{clip_part} vs previous report"


def report_name_for(gate: str) -> str:
    return GATE_REPORT_NAMES.get(gate, REPORT_NAME)


class CreditCheckResult(TypedDict):
    ok: bool
    reason: NotRequired[str]
    rul: NotRequired[str]
    report_sha256: NotRequired[str]
    disabled: NotRequired[bool]


def gate_enabled() -> bool:
    return os.environ.get("CP2_CREDIT_GATE", "on").strip().lower() != "off"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _gmf_sha(project: Path) -> str | None:
    path = project / GMF_NAME
    return _sha(path) if path.is_file() else None


def _facts_price(project: Path, header: dict, *, duration_s: float | None = None,
                 resolution: str | None = None) -> tuple[float | None, str | None, str | None]:
    """Per-clip price from model-facts pricing (W1-4: per-second and resolution multipliers).

    `credits_per_clip` alone stays the whole price (legacy); when the facts also carry
    `per_second` it is added times the clip duration, and `resolution_multiplier` scales the sum.
    """
    ref = header.get("model_facts_ref")
    if not isinstance(ref, str):
        return None, None, None
    facts = _json(project / ref)
    pricing = ((facts or {}).get("facts") or {}).get("pricing") if isinstance(facts, dict) else None
    value = pricing.get("value") if isinstance(pricing, dict) else None
    if not (isinstance(value, dict) and isinstance(value.get("credits_per_clip"), (int, float))):
        return None, None, None
    total = float(value["credits_per_clip"])
    per_second = value.get("per_second")
    if isinstance(per_second, (int, float)) and isinstance(duration_s, (int, float)):
        total += float(per_second) * duration_s
    multipliers = value.get("resolution_multiplier")
    if resolution and isinstance(multipliers, dict) and isinstance(multipliers.get(resolution), (int, float)):
        total *= float(multipliers[resolution])
    return round(total, 4), f"model-facts:{ref}", value.get("unit")



RESOLUTION_EXCEPTIONS = ("face_closeup", "onscreen_text", "hero", "product_detail", "none")


def resolution_comparison(line_items: list[dict]) -> dict | None:
    """Draft/480p saving vs native-resolution alternative, from line_items (DES-63 r6).

    Items may carry ``native_unit_price`` (what native generation would cost)
    alongside ``unit_price`` (the draft/480p price actually planned) and a
    ``resolution_exception`` row. Returns None when no item prices the native
    alternative, so the report never invents a saving.
    """
    planned = native = 0.0
    priced = exception_qty = total_qty = 0
    for it in line_items:
        qty = int(it.get("qty") or 0)
        total_qty += qty
        exc = str(it.get("resolution_exception") or "none").strip().lower()
        if exc in RESOLUTION_EXCEPTIONS and exc != "none":
            exception_qty += qty
        unit, nat = it.get("unit_price"), it.get("native_unit_price")
        if isinstance(unit, (int, float)) and isinstance(nat, (int, float)) and qty:
            planned += float(unit) * qty
            native += float(nat) * qty
            priced += qty
    if not priced:
        return None
    return {
        "planned_draft_total": round(planned, 4),
        "native_alternative_total": round(native, 4),
        "draft_saving": round(native - planned, 4),
        "priced_qty": priced,
        "exception_qty": exception_qty,
        "total_qty": total_qty,
        "note": "draft/480p planned cost vs native-resolution alternative; exception cuts (face_closeup/onscreen_text/hero/product_detail) may justify native",
    }


def build_report(project: Path | str, *, gate: str = "AP-VID", model: str | None = None,
                 credits_per_clip: float | None = None, price_source: str | None = None, unit: str | None = None,
                 balance: float | None = None, balance_source: str | None = None, free_path: str | None = None,
                 budget_cap: float | None = None, max_paid_retries_per_cut: int | None = None,
                 resolution: str | None = None, line_items: list[dict] | None = None,
                 provider: str | None = None, time_history: list[dict] | None = None,
                 max_active: int | None = None) -> dict:
    if gate not in GATES:
        raise ValueError(f"gate must be one of {GATES}")
    if free_path and gate != "AP-IMG":
        raise ValueError("a free path (no approval) is only valid for AP-IMG; AP-VID and AP-AUD always need the notice and approval")
    project = Path(project).resolve(strict=True)
    header = _json(project / "04_board/index-header.json") or {}
    try:
        with (project / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as handle:
            board_rows = list(csv.DictReader(handle))
    except OSError:
        board_rows = []
    cuts = len(board_rows)
    gens = 0
    if gate == "AP-AUD":
        aud_refs = {
            tok.strip()
            for r in board_rows
            for col in ("voice_ref", "sfx", "ambience", "voice")
            for tok in (r.get(col) or "").replace(";", ",").split(",")
            if tok.strip() and tok.strip().lower() not in ("none", "-", "n/a")
        }
        count = len(aud_refs) or cuts
    else:
        gens = _count_video_gens(project)
        count = gens or cuts
    if model is None:
        ref = header.get("model_facts_ref")
        facts_file = (_json(project / ref) if isinstance(ref, str) else None) or {}
        # The facts file names its model; the file's own name ('model-facts') is not a model and must not reach a cost notice.
        model = header.get("model") or (facts_file.get("model") if isinstance(facts_file, dict) else None)
    durations: list[float] = []
    try:
        with (project / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                found_dur = False
                for key in ("duration_s", "dur_s", "seconds"):
                    if row.get(key):
                        try:
                            durations.append(float(row[key]))
                            found_dur = True
                        except (TypeError, ValueError):
                            pass
                        break
                if not found_dur and row.get("t_start") and row.get("t_end"):
                    try:
                        dur = float(row["t_end"]) - float(row["t_start"])
                        if dur > 0:
                            durations.append(dur)
                    except (TypeError, ValueError):
                        pass
    except OSError:
        pass
    mean_duration = round(sum(durations) / len(durations), 3) if durations else None
    price, source, fact_unit = ((credits_per_clip, price_source or "user-supplied", None)
                                if credits_per_clip is not None
                                else _facts_price(project, header, duration_s=mean_duration, resolution=resolution))
    if price is None and line_items is None:
        price, source, fact_unit = _cached_price(project, model)
    if balance is None and provider:
        live_bal, live_src = read_live_provider_balance(provider)
        if live_bal is not None:
            balance, balance_source = live_bal, live_src
    unit_name = unit or fact_unit or "credits"
    report: dict[str, Any] = {
        "schema": "credit-estimate-v1",
        "gate": gate,
        "model": model,
        "unit": unit_name,
        "targets": {"gen_count": gens, "cut_count": cuts, "billed_clip_count": count},
        "per_clip": {"value": price, "source": source},
        "retry": {"extra_per_attempt": price, "attempts_assumed": None,
                  "note": "retries are not assumed; each retry adds one per-clip amount"},
        "balance": {"value": balance, "source": balance_source} if balance is not None else None,
        "free_path": free_path,
    }
    limits: dict[str, Any] = {}
    if budget_cap is not None:
        if budget_cap <= 0:
            raise ValueError("budget_cap must be positive")
        limits["budget_cap"] = float(budget_cap)
    if max_paid_retries_per_cut is not None:
        if max_paid_retries_per_cut < 1:
            raise ValueError("max_paid_retries_per_cut must be >= 1")
        limits["max_paid_retries_per_cut"] = int(max_paid_retries_per_cut)
    if limits:
        report["limits"] = limits
    # Round 15: rights facts ride along with the credit notice (warning only).
    _ref = header.get("model_facts_ref")
    if isinstance(_ref, str):
        _facts = _json(project / _ref)
        if isinstance(_facts, dict):
            try:
                from cp2 import model_facts as _mf
                report["rights_notice"] = _mf.rights_facts(_facts)
            except Exception:  # noqa: BLE001 - notice must not break the estimate
                pass
    if gate == "AP-VID" and (frozen := _gmf_sha(project)):
        report["gmf_sha256"] = frozen  # DES-37: this estimate is for exactly these frozen generation inputs
    if free_path:
        report["estimate"] = {"status": "not_applicable", "value": 0, "reason": f"free path: {free_path}"}
    elif price is None or count == 0:
        report["estimate"] = {
            "status": "unknown", "value": None,
            "reason": "no unit price from model-facts or the user" if price is None else "no clips to bill yet",
            "how_to_check": "query the provider tool for per-model credit cost and balance, or read the provider dashboard, then pass --credits-per-clip/--price-source",
        }
    else:
        report["estimate"] = {"status": "known", "value": round(price * count, 4), "basis": f"{count} clips x {price} {unit_name}"}
    # --- P0: approval_basis (hash-bound) vs snapshot_context (free to change) ---
    items = line_items if line_items is not None else [{
        "stage": "final", "model": model, "unit": unit_name, "unit_price": price,
        "qty": count, "known": price is not None and count > 0,
        "price_source": source,
        "confidence": "known" if price is not None else "unknown",
    }]
    for it in items:
        if it.get("stage") not in ("draft", "final"):
            raise ValueError("line_items stage must be draft or final")
    if line_items is not None:
        known_items = [i for i in items if i.get("known") and isinstance(i.get("unit_price"), (int, float))]
        if known_items and len(known_items) == len(items):
            total = round(sum(float(i["unit_price"]) * int(i.get("qty") or 0) for i in items), 4)
            report["estimate"] = {"status": "known", "value": total, "basis": f"{len(items)} line_items"}
        elif not free_path:
            report["estimate"] = {"status": "unknown", "value": None,
                                  "reason": "some line_items have unknown unit price",
                                  "how_to_check": "trial one clip per unknown SKU, then record_observed_price"}
    est_value = report["estimate"].get("value")
    bstatus = balance_status(balance, est_value if isinstance(est_value, (int, float)) else None)
    basis = {
        "gate": gate, "gmf_sha256": report.get("gmf_sha256"), "line_items": items,
        "retry_unit_price": price, "limits": report.get("limits") or {},
        "free_path": free_path, "estimate_status": report["estimate"]["status"],
    }
    bsha = _canonical_sha(basis)
    rng = estimate_range(est_value if isinstance(est_value, (int, float)) else None)
    approval_id = f"{gate} · {est_value if est_value is not None else 'unknown'}{unit_name} · #{bsha[:4]}"
    if report["estimate"]["status"] == "unknown":
        summary = [f"{approval_id}: unit price unknown — cost cannot be estimated yet.",
                   "Choose: trial_first (make 1 clip per unknown SKU, record the real cost; recommended) "
                   "or full_proceed (proceed with all, acknowledging the unknown)."]
    elif free_path:
        summary = [f"{approval_id}: free path ({free_path}), no credits."]
    else:
        summary = [f"{approval_id}: typically ~{rng['typical']} {unit_name} for {count} billed clips.",
                   f"Reference range {rng['low']}–{rng['high']} {unit_name} (not a limit). "
                   f"Balance: {balance if balance is not None else 'unknown'} ({bstatus})."]
    previous = _json(project / report_name_for(gate))
    report["approval_basis"] = basis
    report["basis_sha256"] = bsha
    report["approval_id"] = approval_id
    report["snapshot_context"] = {
        "balance": {"value": balance, "source": balance_source, "provider": provider, "status": bstatus},
        "estimate_range": rng, "summary_lines": summary,
        "delta_notice": delta_notice(previous if isinstance(previous, dict) else None, report),
        "price_as_of": datetime.now(timezone.utc).date().isoformat(),
    }
    comparison = resolution_comparison(items)
    if comparison is not None:
        report["resolution_comparison"] = comparison
        summary.append(
            f"Resolution: draft/480p planned {comparison['planned_draft_total']} vs native alternative "
            f"{comparison['native_alternative_total']} {unit_name} (saving {comparison['draft_saving']}); "
            f"exception cuts {comparison['exception_qty']}/{comparison['total_qty']}."
        )
        report["snapshot_context"]["summary_lines"] = summary
    # Round 18: time estimate rides along outside approval_basis (hash-bound
    # part above is untouched) and is never an approval condition.
    try:
        from cp2 import time_estimate as _te
        _fallback = None
        if isinstance(_ref, str):
            _facts = _json(project / _ref)
            if isinstance(_facts, dict):
                from cp2 import model_facts as _mf2
                _fallback = _mf2.typical_generation(_facts)
        _w = _h = None
        _m = re.fullmatch(r"(\d+)x(\d+)", str(resolution or header.get("resolution") or ""))
        if _m:
            _w, _h = int(_m.group(1)), int(_m.group(2))
        elif isinstance(header.get("width"), (int, float)) and isinstance(header.get("height"), (int, float)):
            _w, _h = header["width"], header["height"]
        _cuts = [{"id": str(r.get("cut") or r.get("clip_id") or r.get("id") or i),
                  "chain_from": (r.get("chain_from") or "").strip() or None}
                 for i, r in enumerate(board_rows)]
        if not _cuts and count:
            _cuts = [{"id": f"cut-{i}", "chain_from": None} for i in range(count)]
        _history = time_history
        _max_active = max_active
        if _history is None:
            # On-demand aggregation from isolated production-ledger.json (fallback legacy ledger.json).
            _prod_ledger = _json(project / "production-ledger.json") or {}
            _attempts = ((_prod_ledger.get("production") or {}).get("attempts")
                         if isinstance(_prod_ledger, dict) else None)
            if not isinstance(_attempts, list):
                _ledger = _json(project / "ledger.json") or {}
                _attempts = ((_ledger.get("production") or {}).get("attempts")
                             if isinstance(_ledger, dict) else None)
            if isinstance(_attempts, list):
                _history = _attempts
                if _max_active is None and _attempts:
                    _auth = ((_attempts[-1].get("prepared") or {}).get("authority") or {})
                    _cap = ((_attempts[-1].get("prepared") or {}).get("capability") or {})
                    _slots = [v for v in (_auth.get("max_active"), _cap.get("max_active"))
                              if isinstance(v, int) and v >= 1]
                    _max_active = min(_slots) if _slots else None
        report["time_estimate"] = _te.build_time_estimate(
            _history, model=model, width=_w, height=_h, duration_s=mean_duration,
            fallback=_fallback, cuts=_cuts, max_active=_max_active)
        summary.append(report["time_estimate"]["summary_line"])
        report["snapshot_context"]["summary_lines"] = summary
    except Exception:  # noqa: BLE001 - time notice must not break the estimate
        report["time_estimate"] = {"status": "unknown",
                                   "summary_line": "시간: 추정 불가 (계산 실패; 승인 판단과 무관)"}
        summary.append(report["time_estimate"]["summary_line"])
        report["snapshot_context"]["summary_lines"] = summary
    report["balance_check"] = {"status": bstatus, "balance": balance, "estimate": est_value}
    report["estimate_range"] = rng
    report["summary_lines"] = summary
    if report["estimate"]["status"] == "unknown":
        report["unknown_options"] = list(UNKNOWN_CHOICES)
    return report


def gate_badges(project: Path | str) -> dict:
    """P5: AP-IMG/AP-AUD/AP-VID visibility badges for plan output. Ambiguous = needs_check, never free."""
    project = Path(project).resolve()
    out = {}
    for gate in GATES:
        report = _json(project / report_name_for(gate))
        if not isinstance(report, dict) or report.get("gate") != gate:
            out[gate] = {"status": "needs_check", "label_ko": "비용 미확인 (실행 전 확인 대상)"}
        elif report.get("free_path"):
            out[gate] = {"status": "free_path", "label_ko": "무료경로"}
        elif (report.get("estimate") or {}).get("status") == "unknown":
            out[gate] = {"status": "cost_unknown", "label_ko": "비용 미확인 (unknown 고지 필요)",
                         "approval_id": report.get("approval_id")}
        elif check(project, gate=gate)["ok"]:
            out[gate] = {"status": "approved", "label_ko": "승인됨", "approval_id": report.get("approval_id")}
        else:
            out[gate] = {"status": "unapproved", "label_ko": "미승인 (실행 전 확인 대상)",
                         "approval_id": report.get("approval_id")}
    return out


def write_report(project: Path | str, report: dict, out_name: str | None = None) -> Path:
    project = Path(project).resolve(strict=True)
    target_name = out_name or report_name_for(str(report.get("gate") or "AP-VID"))
    out = (project / target_name).resolve()
    if not out.is_relative_to(project):
        raise ValueError("report must stay inside the project")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return out


def _next_rul(artifacts: dict) -> int:
    nums = [int(m.group(1)) for k in artifacts if (m := re.fullmatch(r"RUL-(\d{2})", k))]
    return (max(nums) + 1) if nums else 1


def approve(project: Path | str, statement: str, *, gate: str = "AP-VID", report_name: str | None = None,
            acknowledged_unknown: str | None = None) -> dict:
    """Record the user's approval (verbatim statement) as a ledger RUL bound to the report hash."""
    from cp2.ledger import Ledger  # noqa: PLC0415

    project = Path(project).resolve(strict=True)
    if not statement.strip():
        raise ValueError("the user's approval statement (verbatim) is required")
    rname = report_name or report_name_for(gate)
    report_path = project / rname
    report = _json(report_path)
    if not isinstance(report, dict) or report.get("gate") != gate:
        raise ValueError(f"no {gate} credit report at {rname}; run `report` first")
    if acknowledged_unknown is not None and acknowledged_unknown not in UNKNOWN_CHOICES:
        raise ValueError(f"acknowledged_unknown must be one of {UNKNOWN_CHOICES}")
    if (report.get("estimate") or {}).get("status") == "unknown" and acknowledged_unknown is None:
        acknowledged_unknown = "full_proceed"  # legacy path, now recorded explicitly
    book = Ledger.load(project)
    number = _next_rul(book.artifacts)
    rul_id = f"RUL-{number:02d}"
    rul_path = project / "00_brief" / f"{rul_id}.md"
    rul_path.parent.mkdir(parents=True, exist_ok=True)
    rul_path.write_text(
        f"# {rul_id} — credit approval ({gate})\n\n"
        f"gate: {gate}\n"
        f"credit_report: {rname}\n"
        f"credit_report_sha256: {_sha(report_path)}\n"
        f"credit_basis_sha256: {basis_sha256(report) or ''}\n"
        f"approval_id: {report.get('approval_id') or ''}\n"
        f"balance_status: {(report.get('balance_check') or {}).get('status') or ''}\n"
        f"acknowledged_unknown: {acknowledged_unknown or ''}\n"
        f"estimate_status: {report['estimate']['status']}\n"
        f"approved_statement: {statement.strip()}\n"
        f"approved_at: {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n"
        f"approved_by: user\n",
        encoding="utf-8",
    )
    book.register(rul_id, rul_path.relative_to(project), 1, [])
    return {"ok": True, "rul": rul_id, "path": rul_path.relative_to(project).as_posix(), "report_sha256": _sha(report_path)}


def approve_bundle(
    project: Path | str,
    statement: str,
    *,
    gates: list[str] | tuple[str, ...] | None = None,
    acknowledged_unknown: str | None = None,
) -> dict:
    """DES-103 W3: Approve all present credit gate reports (AP-IMG/VID/AUD/MUS) in one bundled CP-PRE action."""
    project = Path(project).resolve(strict=True)
    if not statement.strip():
        raise ValueError("the user's approval statement (verbatim) is required")
    target_gates = tuple(gates) if gates else GATES
    approved_records: dict[str, dict] = {}
    skipped_free: list[str] = []
    missing_reports: list[str] = []
    total_known_estimate = 0.0

    for g in target_gates:
        rpath = project / report_name_for(g)
        rep = _json(rpath)
        if not isinstance(rep, dict) or rep.get("gate") != g:
            missing_reports.append(g)
            continue
        if rep.get("free_path"):
            skipped_free.append(g)
            continue
        est = rep.get("estimate") or {}
        if isinstance(est.get("value"), (int, float)):
            total_known_estimate += float(est["value"])
        approved_records[g] = approve(
            project,
            statement,
            gate=g,
            acknowledged_unknown=acknowledged_unknown,
        )

    if not approved_records and not skipped_free:
        raise ValueError(f"no credit reports found to bundle-approve under {project}")

    bundle_doc = {
        "format": "credit-estimate-bundle/1",
        "doc": "DES-103",
        "approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "approved_statement": statement.strip(),
        "approved_gates": approved_records,
        "skipped_free_gates": skipped_free,
        "missing_gates": missing_reports,
        "total_known_estimate": round(total_known_estimate, 4),
    }
    bundle_path = project / "credit-estimate-bundle-v1.json"
    bundle_path.write_text(json.dumps(bundle_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "bundle_path": bundle_path.name, **bundle_doc}


def check(project: Path | str, *, gate: str = "AP-VID", report_name: str | None = None,
          gen: str | None = None) -> CreditCheckResult:
    """ok=True only with a report for this gate and a user approval bound to the report's current hash.

    When the approved report carries optional `limits` (DES-28 D5 / enhancement W1-3):
    - `budget_cap`: total recorded spend in credit-spend.jsonl at or above the cap blocks further
      reservations until the user approves a new report with a raised cap.
    - `max_paid_retries_per_cut` (requires `gen`): recorded attempts for that GEN at or above the
      limit block further paid retries. Without limits the approval is unlimited, as before.
    """
    project = Path(project).resolve()
    rname = report_name or report_name_for(gate)
    report_path = project / rname
    report = _json(report_path)
    if (not isinstance(report, dict) or report.get("gate") != gate) and report_name is None and rname != REPORT_NAME:
        # Fallback for legacy single-file reports
        legacy_path = project / REPORT_NAME
        legacy = _json(legacy_path)
        if isinstance(legacy, dict) and legacy.get("gate") == gate:
            report_path, report = legacy_path, legacy
    if not isinstance(report, dict) or report.get("gate") != gate:
        return {"ok": False, "reason": f"no {gate} credit report: run credit_estimate.py report first"}
    if report.get("free_path"):
        return {"ok": True, "reason": f"free path recorded: {report['free_path']}"}
    frozen = _gmf_sha(project) if gate == "AP-VID" else None
    if frozen and report.get("gmf_sha256") != frozen:
        return {"ok": False, "reason": "the credit report was not made for the current generation manifest; "
                                      "run credit_estimate.py report again, show it to the user and ask for approval"}
    ledger = _json(project / "ledger.json") or {}
    digest = _sha(report_path)
    for art, versions in sorted((ledger.get("artifacts") or {}).items(), reverse=True):
        if not art.startswith("RUL-") or not versions or versions[-1].get("status") != "current":
            continue
        text = (project / versions[-1]["path"]).read_text(encoding="utf-8", errors="replace") if (project / versions[-1]["path"]).is_file() else ""
        bsha = basis_sha256(report)
        bound = bool(re.search(rf"^credit_report_sha256:\s*{digest}\s*$", text, re.M)) or \
            bool(bsha and re.search(rf"^credit_basis_sha256:\s*{bsha}\s*$", text, re.M))
        if re.search(rf"^gate:\s*{re.escape(gate)}\s*$", text, re.M) and bound \
                and re.search(r"^approved_by:\s*\S", text, re.M) and re.search(r"^approved_statement:\s*\S", text, re.M):
            # P0/P3 worsening transitions are not inherited: known->unknown or balance sufficient/tight->exceeds
            approved_status = re.search(r"^estimate_status:\s*(\S+)", text, re.M)
            if approved_status and approved_status.group(1) == "known" and (report.get("estimate") or {}).get("status") == "unknown":
                return {"ok": False, "reason": "estimate became unknown after approval; re-notice with the unknown options and ask again"}
            approved_balance = re.search(r"^balance_status:\s*(\S+)", text, re.M)
            if approved_balance and approved_balance.group(1) in ("sufficient", "tight") \
                    and (report.get("balance_check") or {}).get("status") == "exceeds":
                return {"ok": False, "reason": "balance now exceeds-check failed (was sufficient/tight at approval); re-notice and ask again"}
            approved: CreditCheckResult = {"ok": True, "rul": art, "report_sha256": digest}
            return _enforce_limits(project, report, gen, approved)
    return {"ok": False, "reason": f"no user approval bound to the current {gate} report (report hash {digest[:12]}); present the estimate and ask the user"}


def _enforce_limits(project: Path, report: dict, gen: str | None, approved: CreditCheckResult) -> CreditCheckResult:
    limits = report.get("limits") or {}
    if not isinstance(limits, dict) or not limits:
        return approved
    from cp2 import credit_spend  # noqa: PLC0415
    cap = limits.get("budget_cap")
    if isinstance(cap, (int, float)):
        spent = credit_spend.total_spent(project)
        if spent >= cap:
            return {"ok": False, "reason": f"budget_cap_exceeded: recorded spend {spent} >= approved cap {cap}; "
                                           "build a new report with a raised cap and ask the user"}
    retry_cap = limits.get("max_paid_retries_per_cut")
    if gen and isinstance(retry_cap, int):
        attempts = credit_spend.attempts_for(project, gen)
        if attempts >= retry_cap:
            return {"ok": False, "reason": f"paid_retry_cap_exceeded: {gen} already has {attempts} paid attempts "
                                           f"(cap {retry_cap}); escalate to the supervisor instead of retrying"}
    return approved


def actual(project: Path | str, spent: float, *, gate: str = "AP-VID", report_name: str | None = None) -> dict:
    """Report accumulated real spending next to the estimate. Never blocks anything."""
    rname = report_name or report_name_for(gate)
    report = _json(Path(project).resolve() / rname) or {}
    est = (report.get("estimate") or {})
    out: dict[str, Any] = {"ok": True, "spent": spent, "estimate": est.get("value"), "unit": report.get("unit"), "halted": False}
    if isinstance(est.get("value"), (int, float)) and est["value"]:
        ratio = (spent - est["value"]) / est["value"]
        out["deviation_ratio"] = round(ratio, 4)
        if abs(ratio) > DEVIATION_NOTICE_RATIO:
            out["notice"] = f"actual spending differs from the estimate by {ratio:+.0%}; reported only, work continues"
    else:
        out["notice"] = "no numeric estimate was available at approval time; reporting spending only"
    return out
