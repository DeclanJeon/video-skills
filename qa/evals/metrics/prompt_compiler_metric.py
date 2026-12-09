"""Local code metric for DES-47 prompt compiler & model dialect cases."""
from __future__ import annotations

import json
import re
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
        return {"raw_text": text}


def evaluate(instance: dict[str, Any]) -> dict[str, Any]:
    case_id = str(instance.get("eval_case_id") or "")
    if not case_id.startswith("prompt_"):
        return {"score": 1.0, "explanation": "non-prompt case: N/A"}

    data = _extract_payload(instance)
    if data.get("error"):
        return {"score": 0.0, "explanation": f"compile crashed: {data['error']}"}

    compiled = str(data.get("compiled_prompt") or "")
    params = data.get("provider_params") or {}
    checks: list[tuple[str, bool]] = []

    # Universal check: B5 action prose must survive compilation
    checks.append(("b5_action_preserved", "brass gear" in compiled or "watchmaker inspects" in compiled or "inspects" in compiled))

    model = str(data.get("model") or "")
    if model == "google_veo":
        checks.append(("no_without_leak", "without" not in compiled.lower()))
        checks.append(("dialogue_or_sfx_structured", ("says:" in compiled.lower() or "sfx:" in compiled.lower())))
    elif model == "bytedance_seedance":
        checks.append(("inline_ref_bound", "@image1" in compiled.lower() or "@video1" in compiled.lower()))
    elif model == "runway":
        checks.append(("i2v_no_static_subject_redesc", "leather apron" not in compiled.lower()))
        checks.append(("no_multishot_headers", "shot 2" not in compiled.lower()))
    elif model == "openai_sora":
        checks.append(("era_1980s_preserved", "1980s" in compiled))
        checks.append(("timestamp_0_5s_preserved", "(0-5s)" in compiled))
    elif model == "minimax_hailuo":
        checks.append(("directional_tag", "[pan left]" in compiled.lower() or "[push in]" in compiled.lower()))
    elif model == "kling":
        checks.append(("kling_params_present", "cfg_scale" in params or "camera_control" in params or "image_tail" in params))
    elif model == "luma":
        checks.append(("luma_keyframes_present", "keyframes" in params and "frame0" in str(params.get("keyframes"))))
    elif model == "alibaba_wan":
        checks.append(("wan_sampler_params_present", "cfg_scale" in params and "num_inference_steps" in params))

    passed = sum(1 for _, ok in checks if ok)
    total = max(1, len(checks))
    failed = [name for name, ok in checks if not ok]
    return {
        "score": round(passed / total, 4),
        "explanation": "all checks passed" if not failed else f"failed checks: {', '.join(failed)}",
    }
