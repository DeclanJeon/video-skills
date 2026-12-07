"""reference_pattern(수상작 레퍼런스) 회귀 테스트."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gdk_query as gq  # noqa: E402
import genre_profile as gp  # noqa: E402

EXPLICIT = "힉스필드 수상작 스타일의 60초 AI 단편 실사 영화"
BASELINE = "60초 시니마틱 AI 단편 실사 영화"
PREFIX = "GDC-reference_pattern.ai_awarded_short_common"


def test_explicit_awarded_reference_sets_axis():
    g = gp.build(EXPLICIT)
    assert g["axes"]["reference_pattern"]["values"] == ["ai_awarded_short_common"]


def test_generic_cinematic_ai_short_does_not_set_reference_axis():
    g = gp.build(BASELINE)
    assert "reference_pattern" not in g["axes"]


def test_reference_card_is_selected_only_for_explicit_reference():
    explicit = gq.query(gp.build(EXPLICIT), "film-editor")
    baseline = gq.query(gp.build(BASELINE), "film-editor")
    assert any(x["id"].startswith(PREFIX) for x in explicit["selected"])
    assert not any(x["id"].startswith(PREFIX) for x in baseline["selected"])
    assert not any(x["id"].startswith(PREFIX) for x in baseline["suppressed"])


def test_reference_asl_does_not_override_length_rule():
    r = gq.query(gp.build(EXPLICIT), "film-editor")
    assert any(x["id"] == "GDC-length_class.micro_ep.D04" for x in r["selected"])
    suppressed = {x["id"]: x["reason"] for x in r["suppressed"]}
    assert f"{PREFIX}.D01" in suppressed and "층 우선순위" in suppressed[f"{PREFIX}.D01"]


def test_reference_seed_metadata_is_exposed_in_build(tmp_path):
    import genre_dir as gd
    idx = gd.build(gp.build(EXPLICIT), tmp_path)
    cine = idx["depts"]["cinematographer"]
    assert cine["seed_card_used"] is True
    assert f"{PREFIX}.D02" in cine["reference_ids"]
    assert f"{PREFIX}.D02" in cine["soft_ids"]
    d = __import__("json").loads((tmp_path / "DIR" / "cinematographer.json").read_text(encoding="utf-8"))
    ref = next(x for x in d["selected"] if x["id"] == f"{PREFIX}.D02")
    assert ref["card_status"] == "seed"
    assert d["seed_card_used"] is True


def test_reference_exact_evidence_ids_are_machine_readable():
    import yaml
    card = yaml.safe_load((ROOT / "genre-cards" / "reference_pattern.ai_awarded_short_common.yaml").read_text(encoding="utf-8"))
    expected = {
        "D01": "REF-HIGGSFIELD-2026-ASL",
        "D02": "REF-HIGGSFIELD-2026-COVERAGE",
        "D03": "REF-HIGGSFIELD-2026-IMAGE-MOTION",
        "D07": "REF-HIGGSFIELD-2026-SILENCE",
        "D08": "REF-HIGGSFIELD-2026-HARD-CUT",
    }
    for d in card["directives"]:
        suffix = d["id"].rsplit(".", 1)[1]
        if suffix in expected:
            assert expected[suffix] in d["evidence"]


def test_reference_soft_conformance_is_optional_but_visible(tmp_path):
    import genre_dir as gd
    idx = gd.build(gp.build(EXPLICIT), tmp_path)
    info = idx["depts"]["cinematographer"]
    dlv = {"genre_pin": info["pin"], "genre_conformance": {"followed": info["hard_ids"], "deviated": []}}
    r = gd.lint(idx, tmp_path, "cinematographer", dlv, [])
    assert any(w["code"] == "reference_soft_untracked" for w in r["warnings"])
    dlv["genre_soft_conformance"] = {"followed": info["reference_ids"], "deviated": []}
    r = gd.lint(idx, tmp_path, "cinematographer", dlv, [])
    assert not any(w["code"] == "reference_soft_untracked" for w in r["warnings"])
