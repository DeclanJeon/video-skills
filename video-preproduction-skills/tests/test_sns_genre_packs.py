"""SNS 관측 기반 신규 장르·썸네일 팩: seed 카드와 evidence 연결."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts"))

import gdk_build as gb  # noqa: E402
import genre_dir as gd  # noqa: E402
import genre_profile as gp  # noqa: E402
import taxonomy_v2 as tv  # noqa: E402

VALUES = ["counterfactual_life_sim", "science_why_mystery", "animal_rescue_reunion"]


def test_taxonomy_and_aliases_recognize_new_subgenres():
    tax, _ = tv.load()
    subgenre_axis = next(a for a in tax["axes"] if a["id"] == "subgenre")
    known = {i["id"] for g in subgenre_axis["groups"] for i in g["items"]}
    assert set(VALUES) <= known
    assert gp.build("만약 다른 선택을 했다면 인생 시뮬레이션 롱폼")["axes"]["subgenre"]["values"] == ["counterfactual_life_sim"]
    assert gp.build("왜 바다는 깊을수록 무서운지 과학 미스터리 설명 영상")["axes"]["subgenre"]["values"] == ["science_why_mystery"]
    assert gp.build("유기견 구조와 재회 이야기 쇼츠")["axes"]["subgenre"]["values"] == ["animal_rescue_reunion"]


def test_new_genre_cards_validate_and_cite_sns_evidence():
    cards = {c["card_id"]: c for c in gb.load_cards()}
    assert gb.validate(list(cards.values())) == []
    expected = {
        "GDC-subgenre.counterfactual_life_sim": "REF-SNS-COUNTERFACTUAL-001",
        "GDC-subgenre.science_why_mystery": "REF-SNS-SCIENCE-001",
        "GDC-subgenre.animal_rescue_reunion": "REF-SNS-ANIMAL-001",
    }
    for cid, ref in expected.items():
        assert cid in cards
        assert cards[cid]["status"] == "seed"
        assert any(ref in e for d in cards[cid]["directives"] for e in d["evidence"])
        evidence = json.loads((REPO / "references/evidence-cards" / f"{ref}.json").read_text(encoding="utf-8"))
        assert cid in evidence["used_by_rules"]


def test_new_subgenres_recommend_matching_thumbnail_cards(tmp_path):
    expected = {
        "counterfactual_life_sim": "thumb.counterfactual_life_sim.yaml",
        "science_why_mystery": "thumb.science_why_mystery.yaml",
        "animal_rescue_reunion": "thumb.animal_rescue_reunion.yaml",
    }
    for value, filename in expected.items():
        gpr = {"axes": {"subgenre": {"values": [value]}, "format": {"values": ["explainer"]}}, "route": "R-NARRATION"}
        kits = gd._recommended_kits(gpr)
        assert kits and kits["thumbnail_card"].endswith(filename)
        card = yaml.safe_load((ROOT / "thumbnail-cards" / filename).read_text(encoding="utf-8"))
        assert card["genre_key"] == value
        assert card["status"] == "seed"
        assert card["slots"] and card["qa_checks"]
