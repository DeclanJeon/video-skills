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
}
GMF_NAME = "generation-manifest-v1.json"  # keep equal to production.gmf.GMF_NAME (a qa test pins it)
GATES = ("AP-VID", "AP-IMG", "AP-AUD")
DEVIATION_NOTICE_RATIO = 0.25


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


def build_report(project: Path | str, *, gate: str = "AP-VID", model: str | None = None,
                 credits_per_clip: float | None = None, price_source: str | None = None, unit: str | None = None,
                 balance: float | None = None, balance_source: str | None = None, free_path: str | None = None,
                 budget_cap: float | None = None, max_paid_retries_per_cut: int | None = None,
                 resolution: str | None = None) -> dict:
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
        gens = len(list((project / "06_prompt").rglob("VPR*.md"))) if (project / "06_prompt").is_dir() else 0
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
    return report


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


def approve(project: Path | str, statement: str, *, gate: str = "AP-VID", report_name: str | None = None) -> dict:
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
        f"estimate_status: {report['estimate']['status']}\n"
        f"approved_statement: {statement.strip()}\n"
        f"approved_at: {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n"
        f"approved_by: user\n",
        encoding="utf-8",
    )
    book.register(rul_id, rul_path.relative_to(project), 1, [])
    return {"ok": True, "rul": rul_id, "path": rul_path.relative_to(project).as_posix(), "report_sha256": _sha(report_path)}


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
        if re.search(rf"^gate:\s*{re.escape(gate)}\s*$", text, re.M) and re.search(rf"^credit_report_sha256:\s*{digest}\s*$", text, re.M) \
                and re.search(r"^approved_by:\s*\S", text, re.M) and re.search(r"^approved_statement:\s*\S", text, re.M):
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
