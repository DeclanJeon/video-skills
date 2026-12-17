"""prompt-guides verify: route 필수화·route_any 제한·수치 대조·자연어 골든 셋 (8회차)."""
import importlib.util, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("pg_verify", ROOT / "prompt-guides" / "verify.py")
V = importlib.util.module_from_spec(spec); spec.loader.exec_module(V)


def test_every_catalog_card_has_route_expectation():
    import re
    pat = re.compile(r"<!--\s*verify:\s*(\{.*?\})\s*-->", re.S)
    missing = []
    for f in (ROOT / "prompt-guides" / "cards" / "catalog").rglob("*.md"):
        if f.name == "INDEX.md":
            continue
        s = json.loads(pat.search(f.read_text(encoding="utf-8")).group(1))
        if not (s.get("route") or s.get("route_any") or s.get("route_bucket")):
            missing.append(f.name)
    assert not missing, missing[:5]


def test_route_any_limits():
    r = {"route": "R-LIVE", "overlays": [], "delivery": {}, "axes": {}, "question": None}
    assert V.spec_errors({"route_any": ["R-LIVE", "R-MV", "R-NARRATION"], "route_any_reason": "x"}, r)
    assert V.spec_errors({"route_any": ["R-LIVE", "R-MV"]}, r)  # 사유 없음
    assert not V.spec_errors({"route_any": ["R-LIVE", "R-MV"], "route_any_reason": "둘 다 타당",
                              "forbidden_routes": ["R-CAPTION-ONLY"]}, r)
    assert V.spec_errors({"route": "R-LIVE", "forbidden_routes": ["R-LIVE"]}, r)
    assert V.spec_errors({}, r)  # 경로 미검증 금지


def test_readme_counts_match_catalog():
    assert V.readme_count_errors() == []


def test_natural_variants_dev_pass():
    fails, _warns = V.variant_errors()
    assert fails == []
    cases = json.loads((ROOT / "prompt-guides" / "natural-variants.json").read_text(encoding="utf-8"))["cases"]
    assert 80 <= len(cases) <= 120
