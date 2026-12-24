"""DES-92: action technique cards and prompt composition."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

PRE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PRE / "scripts"))
import action_cards as ac  # noqa: E402

SPEC = {
    "model": "omni-flash",
    "max_clip_s": 10,
    "characters": {"A": "the woman in the ivory jacket", "B": "the woman in the black coat"},
    "state": ["A wears a cropped ivory jacket and green skirt", "wings are dark emerald"],
    "beats": [{"card": "AT-RUSH-THROUGH"}, {"card": "AT-HIT-THEN-WIDE"}, {"card": "AT-KNOCKDOWN-3"}],
}


def test_cards_are_complete_and_trace_to_the_catalog():
    cards = ac.load_cards()
    assert len(cards) == 13
    with (PRE / "cinematographer/references/korean-film-observed-catalog.csv").open(encoding="utf-8") as fh:
        ids = {r["id"] for r in csv.DictReader(fh)}
    for c in cards.values():
        assert c["role"] in ac.ROLES and c["mode"] in {"in_clip", "cut_edit"} and c["verify"]
        assert c["source"] and all(x in ids or x.startswith("external:frameatlas:") for x in c["source"]), c["id"]
        for s in c["shots"]:
            assert len(s["steps"]) >= 2, c["id"]
            assert 0 < s["edit_s"] <= s["gen_s"] <= 4, c["id"]


def test_compile_repeats_state_and_direction_in_every_clip_and_respects_length():
    out = ac.compile_spec(SPEC, results={})
    assert len(out["clips"]) >= 2
    for clip in out["clips"]:
        assert clip["seconds"] <= 10
        assert "wings are dark emerald" in clip["prompt"] and "left" in clip["prompt"] and "right" in clip["prompt"]
        assert "{A}" not in clip["prompt"] and "{B}" not in clip["prompt"]
        assert clip["edit"] and all(e["keep_s"] > 0 for e in clip["edit"])
    cut = [c for c in out["clips"] if "AT-HIT-THEN-WIDE" in c["cards"]]
    assert cut and cut[0]["cards"] == ["AT-HIT-THEN-WIDE"]  # cut_edit cards are generated alone


@pytest.mark.parametrize("patch,code", [
    ({"beats": [{"card": "AT-NOPE"}]}, "AC01"),
    ({"characters": {"A": "x"}}, "AC02"),
    ({"beats": [{"card": "AT-RUSH-THROUGH", "note": "full power punch"}]}, "AC03"),
    ({"beats": [{"card": "AT-RUSH-THROUGH", "note": "전력 타격"}]}, "AC03"),
])
def test_lint_codes(patch, code):
    with pytest.raises(ac.CardError) as err:
        ac.compile_spec({**SPEC, **patch}, results={})
    assert err.value.code == code


def test_failed_cards_are_refused_for_that_model_only(tmp_path):
    path = tmp_path / "results.json"
    ac.record(path, "AT-RUSH-THROUGH", "omni-flash", "fails", "sheet.jpg: walked instead")
    with pytest.raises(ac.CardError) as err:
        ac.compile_spec(SPEC, results=ac.load_results(path))
    assert err.value.code == "AC04"
    assert ac.compile_spec({**SPEC, "model": "other"}, results=ac.load_results(path))["clips"]
