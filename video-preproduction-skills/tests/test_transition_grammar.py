"""DES-73 §3.3: transition catalog and transition_grammar_check TR01-TR06 (warning mode)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
sys.path.insert(0, str(PRE / "scripts"))

import transition_grammar_check as tg  # noqa: E402

CATALOG = PRE / "film-editor/references/transition-catalog.yaml"
MAIN16 = ["cut", "cut_on_action", "match_cut_graphic", "match_cut_action", "eye_trace_cut", "smash_cut", "jump_cut", "j_cut", "l_cut",
          "sound_bridge", "whip_pan", "dissolve", "fade_black", "hold_then_cut", "in_camera_seam", "morph"]


def cat() -> dict:
    return yaml.safe_load(CATALOG.read_text(encoding="utf-8"))


def board(tmp: Path, rows: list[dict], columns: list[str] | None = None, story_mode: str | None = "drama") -> Path:
    cols = columns or ["cut", "t_start", "t_end", "beats", "join_relation", "transition_in", "transition_out"]
    (tmp / "04_board").mkdir(parents=True, exist_ok=True)
    lines = [",".join(cols)] + [",".join('"' + str(r.get(c, "")) + '"' for c in cols) for r in rows]
    (tmp / "04_board/index.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if story_mode:
        (tmp / "00_brief").mkdir(exist_ok=True)
        (tmp / "00_brief/index.json").write_text(json.dumps({"story_mode": story_mode}), encoding="utf-8")
    return tmp


def codes(findings: list[dict]) -> list[str]:
    return [f["code"] for f in findings]


def test_catalog_ids_unique_and_aliases_do_not_collide():
    items = cat()["transitions"]
    ids = [t["id"] for t in items]
    assert len(ids) == len(set(ids))
    seen: dict[str, str] = {}
    for t in items:
        for alias in [t["id"], *t["aliases"]["ad"], *t["aliases"]["legacy"]]:
            key = alias.lower()
            assert seen.setdefault(key, t["id"]) == t["id"], f"alias {alias} used by {seen[key]} and {t['id']}"


def test_all_sixteen_ids_and_ad_aliases_present():
    items = {t["id"]: t for t in cat()["transitions"]}
    assert set(MAIN16) <= set(items)
    ad = {a for t in items.values() for a in t["aliases"]["ad"]}
    assert {f"T{n}" for n in range(10, 20)} <= ad
    assert all(items[i]["ad_only"] is False for i in MAIN16) and any(t["ad_only"] for t in items.values())
    for t in items.values():
        assert {"definition", "purpose", "story_hooks", "avoid", "rhythm_effect", "sound_pairing", "generation_note", "confidence", "evidence"} <= set(t)
        assert t["confidence"] == "I" and t["evidence"]


def test_join_warn_covers_the_eight_join_relations():
    assert set(cat()["join_warn"]) == {"continuous_action", "angle_change", "reaction", "spatial_move", "time_elision", "cross_cut", "flashback", "intentional_discontinuity"}


@pytest.mark.parametrize("raw,ids", [
    ("hardcut", ["cut"]), ("Hard Cut", ["cut"]), ("L-cut", ["l_cut"]), ("j cut", ["j_cut"]), ("디졸브", ["dissolve"]), ("fade out", ["fade_black"]),
    ("crossfade(2s)", ["dissolve"]), ("T15", ["whip_pan"]), ("", []), ("cut", ["cut"]),
])
def test_legacy_aliases_are_recognised(raw, ids):
    c = tg.load_catalog()
    assert [tg.resolve(p, c) for p in tg.normalise(raw)] == ids


def test_compound_values_are_checked_per_part(tmp_path):
    ok = board(tmp_path / "a", [{"cut": "S01-C01", "transition_out": "dissolve+j_cut"}, {"cut": "S01-C02", "transition_out": "cut_on_action; l_cut"}])
    assert tg.check_board(ok) == []
    bad = board(tmp_path / "b", [{"cut": "S01-C01", "transition_out": "dissolve+sparkle"}])
    got = tg.check_board(bad)
    assert codes(got) == ["TR01"] and "sparkle" in got[0]["message"]


def test_unknown_value_is_tr01(tmp_path):
    got = tg.check_board(board(tmp_path, [{"cut": "S01-C01", "transition_in": "star wipe"}]))
    assert [(f["code"], f["target"]) for f in got] == [("TR01", "S01-C01")]


def test_join_relation_incompatibility_is_tr02(tmp_path):
    rows = [{"cut": "S01-C02", "join_relation": "continuous_action", "transition_in": "dissolve"},
            {"cut": "S01-C03", "join_relation": "time_elision", "transition_in": "cut_on_action"},
            {"cut": "S01-C04", "join_relation": "continuous_action", "transition_in": "cut"}]
    got = tg.check_board(board(tmp_path, rows))
    assert [(f["code"], f["target"]) for f in got] == [("TR02", "S01-C02"), ("TR02", "S01-C03")]


def test_effect_density_over_guard_is_tr03_only_for_drama(tmp_path):
    rows = [{"cut": f"S01-C0{i}", "transition_out": "dissolve" if i <= 2 else "cut"} for i in range(1, 6)]      # 2/5 = 40% > 30%
    assert "TR03" in codes(tg.check_board(board(tmp_path / "a", rows)))
    assert "TR03" not in codes(tg.check_board(board(tmp_path / "b", rows, story_mode="ad")))
    few = [{"cut": f"S01-C0{i}", "transition_out": "dissolve" if i == 1 else "cut"} for i in range(1, 6)]   # 20%
    assert "TR03" not in codes(tg.check_board(board(tmp_path / "c", few)))


def test_match_cut_needs_match_on_is_tr04(tmp_path):
    cols = ["cut", "transition_out", "match_on"]
    rows = [{"cut": "S01-C01", "transition_out": "match_cut_graphic", "match_on": ""}, {"cut": "S01-C02", "transition_out": "eye_trace_cut", "match_on": "문 손잡이 위치"}]
    got = tg.check_board(board(tmp_path, rows, columns=cols))
    assert [(f["code"], f["target"]) for f in got if f["code"] == "TR04"] == [("TR04", "S01-C01")]
    assert "TR04" in codes(tg.check_board(board(tmp_path / "b", [{"cut": "S01-C01", "transition_out": "match_cut_action"}], columns=["cut", "transition_out"])))


def story(tmp: Path, contract: bool = True) -> None:
    (tmp / "01_story").mkdir(parents=True, exist_ok=True)
    (tmp / "01_story/PLT.md").write_text("## B01\nfunction: hook\n## B02\nfunction: escalation\n## B03\nfunction: turn\n", encoding="utf-8")
    (tmp / "03_conti").mkdir(exist_ok=True)
    body = "# DNT\n" + ("\n## visual_progression\n\n```json\n{\"visual_contract\": 1}\n```\n" if contract else "")
    (tmp / "03_conti/DNT.md").write_text(body, encoding="utf-8")


def test_key_beat_without_cut_motive_is_tr05(tmp_path):
    story(tmp_path)
    rows = [{"cut": "S01-C01", "beats": "PLT@v1.B01", "transition_out": "cut"},
            {"cut": "S01-C02", "beats": "PLT@v1.B02", "transition_out": "dissolve"},
            {"cut": "S01-C03", "beats": "PLT@v1.B03", "transition_out": "cut"}]
    got = tg.check_board(board(tmp_path, rows, columns=["cut", "beats", "transition_out"]))
    assert [(f["code"], f["target"]) for f in got if f["code"] == "TR05"] == [("TR05", "S01-C02"), ("TR05", "S01-C03")]


def test_tr05_is_silent_without_column_or_contract(tmp_path):
    story(tmp_path, contract=False)
    rows = [{"cut": "S01-C03", "beats": "PLT@v1.B03", "transition_out": "dissolve"}]
    assert "TR05" not in codes(tg.check_board(board(tmp_path, rows, columns=["cut", "beats", "transition_out"])))


def test_invalid_cut_motive_is_tr05_and_valid_one_passes(tmp_path):
    story(tmp_path, contract=False)
    cols = ["cut", "beats", "transition_out", "cut_motive"]
    rows = [{"cut": "S01-C03", "beats": "PLT@v1.B03", "transition_out": "cut", "cut_motive": "vibes"},
            {"cut": "S01-C02", "beats": "PLT@v1.B02", "transition_out": "dissolve", "cut_motive": "story"}]
    got = [f for f in tg.check_board(board(tmp_path, rows, columns=cols)) if f["code"] == "TR05"]
    assert [f["target"] for f in got] == ["S01-C03"] and "vibes" in got[0]["message"]


def test_ad_only_outside_ad_is_tr06(tmp_path):
    rows = [{"cut": "S01-C01", "transition_out": "T13"}]
    assert "TR06" in codes(tg.check_board(board(tmp_path / "a", rows)))
    assert "TR06" not in codes(tg.check_board(board(tmp_path / "b", rows, story_mode="ad")))


def test_clean_board_has_no_findings(tmp_path):
    rows = [{"cut": "S01-C01", "transition_in": "hardcut", "transition_out": "cut"}, {"cut": "S01-C02", "transition_in": "cut", "transition_out": "L-cut"}]
    assert tg.check_board(board(tmp_path, rows)) == []


def test_missing_board_is_clean(tmp_path):
    assert tg.check_board(tmp_path) == []


def test_cli_exit_codes(tmp_path):
    root = board(tmp_path, [{"cut": "S01-C01", "transition_out": "sparkle"}])
    proc = subprocess.run([sys.executable, str(PRE / "scripts/transition_grammar_check.py"), "--project", str(root), "--json"], capture_output=True, text=True)
    assert proc.returncode == 0 and json.loads(proc.stdout)["findings"][0]["code"] == "TR01"
    strict = subprocess.run([sys.executable, str(PRE / "scripts/transition_grammar_check.py"), "--project", str(root), "--strict", "--json"], capture_output=True, text=True)
    assert strict.returncode == 1 and json.loads(strict.stdout)["findings"][0]["severity"] == "error"
    bad = subprocess.run([sys.executable, str(PRE / "scripts/transition_grammar_check.py"), "--project", str(tmp_path / "nope")], capture_output=True, text=True)
    assert bad.returncode == 2
