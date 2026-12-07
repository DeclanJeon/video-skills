#!/usr/bin/env python3
"""Validate 01_story/ad_blueprint.json against DES-40 (ad blueprint contract).

error: AB01 missing required field, AB02 enum/type violation, AB03 undeclared null exposure,
       AB05 generated closing text, AB11 anti-ad with overlay_from_start
warn : AB04 closing length, AB06 mode/time mismatch, AB07 takes shorter than runtime, AB08 A8 beats,
       AB09 closing past runtime, AB10 disclosure missing, AB12 punchline without end_reveal

Exit codes: 0 no errors (--strict: no warnings either), 1 findings, 2 invalid input.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

KB = Path(__file__).resolve().parents[1] / "ad-kb"
SCHEMA = KB / "ad_blueprint.schema.json"
CLOSING_MIN_S, CLOSING_MAX_S = 1.0, 9.5


def _schema() -> dict[str, Any]:
    return json.loads(SCHEMA.read_text(encoding="utf-8"))


def _type_ok(value: Any, expected: Any) -> bool:
    kinds = expected if isinstance(expected, list) else [expected]
    for kind in kinds:
        if kind == "null" and value is None:
            return True
        if kind == "number" and isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
        if kind == "string" and isinstance(value, str):
            return True
        if kind == "boolean" and isinstance(value, bool):
            return True
        if kind == "array" and isinstance(value, list):
            return True
        if kind == "object" and isinstance(value, dict):
            return True
    return False


def _validate(value: Any, schema: dict[str, Any], path: str, out: list[dict[str, str]]) -> None:
    """Minimal JSON-schema subset used by ad_blueprint.schema.json (type/enum/required/properties/items/min/max)."""
    if "enum" in schema and value not in schema["enum"]:
        out.append(dict(code="AB02", target=path, message=f"{value!r} not in {schema['enum']}"))
        return
    if "type" in schema and not _type_ok(value, schema["type"]):
        out.append(dict(code="AB02", target=path, message=f"expected {schema['type']}, got {type(value).__name__}"))
        return
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            out.append(dict(code="AB02", target=path, message=f"{value} < minimum {schema['minimum']}"))
        if "maximum" in schema and value > schema["maximum"]:
            out.append(dict(code="AB02", target=path, message=f"{value} > maximum {schema['maximum']}"))
    if isinstance(value, dict):
        for name in schema.get("required", []):
            if name not in value:
                out.append(dict(code="AB01", target=f"{path}.{name}".lstrip("."), message="required field missing"))
        props = schema.get("properties", {})
        for name, sub in value.items():
            if name in props:
                _validate(sub, props[name], f"{path}.{name}".lstrip("."), out)
            elif schema.get("additionalProperties") is False:
                out.append(dict(code="AB02", target=f"{path}.{name}".lstrip("."), message="unknown field"))
    if isinstance(value, list):
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            out.append(dict(code="AB02", target=path, message=f"more than {schema['maxItems']} items"))
        item = schema.get("items")
        if isinstance(item, dict):
            for i, sub in enumerate(value):
                _validate(sub, item, f"{path}[{i}]", out)


def check(bp: dict[str, Any], *, anti_ad: bool = False) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    _validate(bp, _schema(), "", findings)
    errors = [f for f in findings]
    warnings: list[dict[str, str]] = []
    if errors:
        return _report(errors, warnings)

    def err(code: str, target: str, msg: str) -> None:
        errors.append(dict(code=code, target=target, message=msg))

    def warn(code: str, target: str, msg: str) -> None:
        warnings.append(dict(code=code, target=target, message=msg))

    dur = float(bp["duration_s"])
    code = bp["archetype"]["primary"]
    for field, flag in (("product_first_s", "productless"), ("brand_first_s", "brandless")):
        if bp.get(field) is None and not bp.get(flag):
            err("AB03", field, f"{field} is null but `{flag}: true` is not declared")
    pf, bf = bp.get("product_first_s"), bp.get("brand_first_s")
    pmode, bmode = bp["product_exposure_mode"], bp["brand_exposure_mode"]
    if pf is not None:
        r = pf / dur
        if pmode == "delayed_reveal" and r < 0.40:
            warn("AB06", "product_first_s", f"delayed_reveal but first product at {r*100:.0f}% (<40%)")
        if pmode == "immediate" and r > 0.05:
            warn("AB06", "product_first_s", f"immediate but first product at {r*100:.0f}% (>5%)")
        if pmode == "mid" and not 0.05 <= r <= 0.40:
            warn("AB06", "product_first_s", f"mid but first product at {r*100:.0f}% (outside 5-40%)")
        if pmode == "none":
            warn("AB06", "product_exposure_mode", "mode `none` but product_first_s is set")
    elif pmode != "none" and not bp.get("productless"):
        warn("AB06", "product_exposure_mode", "product_first_s is null but mode is not `none`")
    if bf is not None:
        r = bf / dur
        if bmode == "end_reveal" and r < 0.80:
            warn("AB06", "brand_first_s", f"end_reveal but first brand at {r*100:.0f}% (<80%)")
        if bmode == "overlay_from_start" and bf > 3.0:
            warn("AB06", "brand_first_s", f"overlay_from_start but first brand at {bf:.1f}s (>3s)")
        if bmode == "none":
            warn("AB06", "brand_exposure_mode", "mode `none` but brand_first_s is set")
    elif bmode != "none" and not bp.get("brandless"):
        warn("AB06", "brand_exposure_mode", "brand_first_s is null but mode is not `none`")
    closing = bp["closing"]
    cd = float(closing["duration_s"])
    if cd < CLOSING_MIN_S or cd > CLOSING_MAX_S:
        warn("AB04", "closing.duration_s", f"{cd}s outside {CLOSING_MIN_S}-{CLOSING_MAX_S}s (observed 1.1-9.6s, median 3.5s)")
    if closing["start_s"] + cd > dur + 0.05:
        warn("AB09", "closing", f"closing ends at {closing['start_s'] + cd:.2f}s past runtime {dur}s")
    if closing.get("text_source") == "generated":
        err("AB05", "closing.text_source", "logos/slogans must be composited in post, not generated (DES-28 rlm_text_garbled)")
    if anti_ad and bmode == "overlay_from_start":
        err("AB11", "brand_exposure_mode", "O-ANTI-AD forbids opening logo overlay (DES-32)")
    takes = bp.get("takes")
    if takes:
        total = sum(float(t["length_s"]) for t in takes)
        if total + 0.5 < dur:
            warn("AB07", "takes", f"take lengths sum {total:.1f}s < runtime {dur}s")
    if code == "A8" and len(bp.get("beats", [])) < 3:
        warn("AB08", "beats", "A8 (morph/one-shot) needs >=3 beats since cut detection is meaningless")
    if "disclosure" not in bp:
        warn("AB10", "disclosure", "no disclosure block (AI label / spec-ad label / rights gate)")
    if bp.get("reveal", {}).get("type") == "punchline" and bmode != "end_reveal":
        warn("AB12", "reveal", "punchline reveal normally pairs with brand_exposure_mode=end_reveal")
    return _report(errors, warnings)


def _report(errors: list[dict[str, str]], warnings: list[dict[str, str]]) -> dict[str, Any]:
    return {"verdict": "PASS" if not errors else "FAIL", "errors": errors, "warnings": warnings}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--blueprint", type=Path, required=True)
    ap.add_argument("--anti-ad", action="store_true", help="O-ANTI-AD overlay is active")
    ap.add_argument("--strict", action="store_true", help="warnings also fail")
    ap.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    try:
        bp = json.loads(args.blueprint.read_text(encoding="utf-8"))
        if not isinstance(bp, dict):
            raise ValueError("blueprint must be a JSON object")
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    rep = check(bp, anti_ad=args.anti_ad)
    if args.as_json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"DES-40 ad blueprint: {rep['verdict']}")
        for e in rep["errors"]:
            print(f"  ERROR [{e['code']}] {e['target']}: {e['message']}")
        for w in rep["warnings"]:
            print(f"  WARN  [{w['code']}] {w['target']}: {w['message']}")
    if rep["errors"] or (args.strict and rep["warnings"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
