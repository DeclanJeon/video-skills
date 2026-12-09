"""Local code metric for W16 pipeline integrity & W19 genre propagation cases."""
from __future__ import annotations

import json
from typing import Any


def _extract_payload(instance: dict[str, Any]) -> dict[str, Any]:
    text = ""
    resp = instance.get("response")
    if isinstance(resp, str):
        text = resp
    elif isinstance(resp, dict):
        parts = resp.get("parts") or ((resp.get("response") or {}).get("parts") if isinstance(resp.get("response"), dict) else None) or []
        if parts:
            text = parts[0].get("text") or ""
    if not text:
        responses = instance.get("responses") or []
        if responses:
            parts = ((responses[0].get("response") or {}).get("parts") or [])
            if parts:
                text = parts[0].get("text") or ""
    if not text:
        return {}
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def evaluate(instance: dict[str, Any]) -> dict[str, Any]:
    case_id = str(instance.get("eval_case_id") or "")
    if not (case_id.startswith("pipeline_") or case_id.startswith("genre_")):
        return {"score": 1.0, "explanation": "non-pipeline/genre case: N/A"}

    data = _extract_payload(instance)
    checks: list[tuple[str, bool]] = []
    for key, val in data.items():
        if key.startswith("check_"):
            checks.append((key, bool(val)))

    if not checks:
        return {"score": 0.0, "explanation": f"no pipeline/genre check flags in payload: {data}"}

    passed = sum(1 for _, ok in checks if ok)
    failed = [name for name, ok in checks if not ok]
    return {
        "score": round(passed / len(checks), 4),
        "explanation": "all checks passed" if not failed else f"failed checks: {', '.join(failed)}",
    }
