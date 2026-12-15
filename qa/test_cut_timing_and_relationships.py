"""DES-62 E12-C/D: cut lead vs dialogue ends, and who-holds-the-upper-hand tracking."""
import csv
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "video-preproduction-skills" / "scripts")]

import cut_timing_check as ct  # noqa: E402
import direction_matrix as dm  # noqa: E402
import relationship_dynamics_check as rd  # noqa: E402

CFG = ct.load_profiles()


def rows(*bounds):
    out, t = [], 0.0
    for i, d in enumerate(bounds, 1):
        out.append({"cut": f"S01-C{i:02d}", "t_start": str(t), "t_end": str(t + d)})
        t += d
    return out


def cue(ids, start, end):
    return {"ids": ids, "start": start, "end": end, "text": "x", "lang": "ko"}


# ---------------------------------------------------------------- cut timing
def test_profile_file_has_only_the_checklist_target_and_nulls_elsewhere():
    p = CFG["profiles"]
    assert p["fast"]["lead_target_s"] == 0.3 and p["fast"]["source"] == "checklist" and p["fast"]["confidence"] == "I"
    assert p["standard"]["lead_target_s"] is None and p["slow"]["lead_target_s"] is None
    assert CFG["bounds"]["lead_max_s"] == 0.8


def test_lead_sign_convention():
    r = rows(3, 3, 3)
    leads = ct.line_leads(r, [cue(["D001"], 1.0, 3.3), cue(["D002"], 3.2, 5.7), cue(["D003"], 6.2, 8.9)])
    assert [x["lead"] for x in leads] == [0.3, -0.3, 0.0] or [x["boundary"] for x in leads] == [3.0, 6.0, 9.0][:len(leads)]
    assert leads[0]["lead"] == pytest.approx(0.3)            # the line ends 0.3 s after the cut: its tail plays over the next shot
    assert leads[1]["lead"] == pytest.approx(-0.3)           # the line ended 0.3 s before the cut: dead air
    assert all(x["boundary"] != 9.0 for x in leads)          # the video end is not a cut


def test_no_profile_declared_means_no_check():
    assert ct.check(rows(3, 3), [cue(["D001"], 0, 1)], {}, CFG) == []


def test_unknown_profile_is_reported():
    assert "unknown cut_timing" in ct.check(rows(3, 3), [], {"cut_timing": "weird"}, CFG)[0]["message"]


def test_fast_profile_ct01_dead_air_and_ct03_band_share():
    r = rows(3, 3, 3)
    good = ct.check(r, [cue(["D001"], 1, 3.3), cue(["D002"], 3.5, 6.3)], {"cut_timing": "fast"}, CFG)
    assert good == []
    dead = ct.check(rows(3, 3, 3, 3), [cue(["D001"], 0.5, 2.0), cue(["D002"], 3.2, 4.5), cue(["D003"], 6.5, 9.3)], {"cut_timing": "fast"}, CFG)
    assert {f["code"] for f in dead} == {"CT01", "CT03"} and any("1s of dead air" in f["message"] for f in dead)


def test_standard_and_slow_are_not_measured_only_shared_bounds_apply():
    r = rows(3, 3)
    assert ct.check(r, [cue(["D001"], 0.5, 1.0)], {"cut_timing": "standard"}, CFG) == []          # 2 s of dead air: nothing claimed
    f = ct.check(r, [cue(["D001"], 2.0, 4.5)], {"cut_timing": "standard"}, CFG)
    assert [x["code"] for x in f] == ["CT02"]                                                     # lead 1.5 s > 0.8


def test_ct04_cut_early_in_a_long_line():
    f = ct.check(rows(3, 3), [cue(["D001"], 2.8, 3.7)], {"cut_timing": "slow"}, CFG)
    assert {x["code"] for x in f} == {"CT04"}                                                    # 0.7 of 1.2 s plays over the next shot


@pytest.mark.parametrize("lead,fps,frames", [(0.3, 24, 7), (0.3, 30, 9), (0.0, 24, 0), (-0.4, 24, 0), (0.8, 24, 19)])
def test_audio_lead_frames(lead, fps, frames):
    assert ct.audio_lead_frames(lead, fps) == frames
    with pytest.raises(ValueError):
        ct.audio_lead_frames(0.3, 0)


# ---------------------------------------------------------------- relationships
EM = dm.load_direction_indexes()["emotion"]
PMAP = rd.load_map()


def test_map_covers_every_matrix_power_relation_without_orphans():
    used = {r["power_relation"] for r in EM.values()}
    assert used == set(PMAP), (used ^ set(PMAP))
    assert {m["interpersonal"] for m in PMAP.values()} <= {"true", "false", "unknown"}
    assert all(PMAP[k]["interpersonal"] == "false" for k in ("environment_high", "world_high", "object_focus", "embodied_expression", "environment_neutral", "physical_conflict"))
    assert all(PMAP[k]["interpersonal"] == "unknown" for k in ("unknown_observer", "question_high"))
    assert all(m["speaker_delta"] == "" for m in PMAP.values() if m["interpersonal"] != "true")


def board(spec, scene="S01"):
    """spec: [(emotion_id, chars, extra)] one cut each, 3 s long."""
    out = []
    for i, (e, chars, extra) in enumerate(spec):
        out.append({"cut": f"{scene}-C{i + 1:02d}", "t_start": str(i * 3), "t_end": str(i * 3 + 3), "emotion_id": e, "characters": chars, **extra})
    return out


def test_score_signs_follow_the_viewpoint_of_the_pair_member():
    assert rd.score("high_over_low", "CHR-01", "CHR-01", PMAP) == 2
    assert rd.score("high_over_low", "CHR-01", "CHR-02", PMAP) == -2
    assert rd.score("equal", "CHR-01", "CHR-01", PMAP) == 0
    assert rd.score("environment_high", "CHR-01", "CHR-01", PMAP) is None and rd.score("question_high", "CHR-01", "CHR-01", PMAP) is None


def test_flip_detection_with_known_count_and_neutral_pass():
    pair = "CHR-01 CHR-02"
    spec = [("EMO-01", pair, {}), ("EMO-07", pair, {"new_info": "x"}), ("EMO-10", pair, {}), ("EMO-01", pair, {"beats": "PLT-3"})]
    res = rd.check_board(board(spec), EM)
    assert res["status_curve"]["S01:CHR-01~CHR-02"] == [2, -2, 0, 2]
    assert res["flips"]["S01"] == 2
    pts = [{"s": s, "cut": f"C{i}", "idx": i} for i, s in enumerate([2, -2, 0, 2])]
    assert [f["neutral_pass"] for f in rd.flips(pts)] == [False, True]


def test_non_interpersonal_and_single_character_cuts_are_skipped():
    spec = [("EMO-12", "CHR-01 CHR-02", {}), ("EMO-01", "CHR-01", {}), ("EMO-14", "CHR-01 CHR-02", {})]    # environment / one character / unknown
    assert rd.check_board(board(spec), EM)["status_curve"] == {}


def test_rd01_flat_conflict_scene():
    pair = "CHR-01 CHR-02"
    flat = [("EMO-01", pair, {}), ("EMO-01", pair, {}), ("EMO-01", pair, {})]
    assert [f["code"] for f in rd.check_board(board(flat), EM)["findings"]] == ["RD01"]


def test_rd02_flip_needs_a_trigger_within_two_cuts():
    pair = "CHR-01 CHR-02"
    bare = [("EMO-01", pair, {}), ("EMO-01", pair, {}), ("EMO-01", pair, {}), ("EMO-07", pair, {})]
    assert "RD02" in [f["code"] for f in rd.check_board(board(bare), EM)["findings"]]
    triggered = [("EMO-01", pair, {}), ("EMO-01", pair, {"stakes_ref": "S1"}), ("EMO-01", pair, {}), ("EMO-07", pair, {})]
    assert "RD02" not in [f["code"] for f in rd.check_board(board(triggered), EM)["findings"]]


def test_rd03_flip_allowance_scales_with_scene_length():
    pair = "CHR-01 CHR-02"
    spec = [(e, pair, {"new_info": "x"}) for e in ["EMO-01", "EMO-07", "EMO-01", "EMO-07", "EMO-01"]]      # 4 flips in 15 s, allowance 1
    assert "RD03" in [f["code"] for f in rd.check_board(board(spec), EM)["findings"]]


def test_rd04_is_info_and_only_with_a_reversal_target():
    pair = "CHR-01 CHR-02"
    flat = [("EMO-01", pair, {}), ("EMO-01", pair, {})]
    assert [f["code"] for f in rd.check_board(board(flat), EM, target_family="joy")["findings"]] == ["RD04"]
    assert rd.check_board(board(flat), EM, target_family="fear")["findings"] == []


def test_project_without_character_columns_is_unchanged():
    plain = [{"cut": "S01-C01", "t_start": "0", "t_end": "3", "emotion_id": "EMO-01"}]
    assert rd.check_board(plain, EM) == {"status_curve": {}, "flips": {}, "findings": []}


# ---------------------------------------------------------------- CHR ## relations + bridge
import bible_blocks  # noqa: E402


def chr_doc(body):
    return f"# CHR\n\n## relations\n\n```json\n{body}\n```\n"


def test_chr_relations_section_validation():
    assert bible_blocks.validate("CHR", "# CHR\n\nno sections") == []
    assert bible_blocks.validate("CHR", chr_doc('{"relations": [{"with": "CHR-02", "initial": "low_under_high", "basis": "대본 1장"}]}')) == []
    bad = bible_blocks.validate("CHR", chr_doc('{"relations": [{"with": "bob", "initial": "nope"}, {"with": "CHR-03", "initial": "environment_high", "basis": "x"}, {"with": "CHR-04", "initial": "equal"}]}'))
    assert any("CHR id" in b for b in bad) and any("not interpersonal" in b for b in bad) and any("basis is required" in b for b in bad)
    assert "non-empty" in bible_blocks.validate("CHR", chr_doc("{}"))[0]
    assert "invalid" in bible_blocks.validate("CHR", chr_doc("{bad"))[0]


def test_stage_bridge_reports_the_curve_only_when_a_pair_is_trackable(tmp_path):
    sys.path.insert(0, str(_ROOT / "scripts"))
    import stage_bridge
    assert stage_bridge._relationship_dynamics(None) is None
    (tmp_path / "04_board").mkdir()
    with (tmp_path / "04_board" / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["cut", "t_start", "t_end", "emotion_id", "characters"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": 0, "t_end": 3, "emotion_id": "EMO-01", "characters": "CHR-01 CHR-02"})
    assert stage_bridge._relationship_dynamics(tmp_path)["status_curve"] == {"S01:CHR-01~CHR-02": [2]}
    (tmp_path / "04_board" / "index.csv").write_text("cut,t_start,t_end\nS01-C01,0,3\n", encoding="utf-8")
    assert stage_bridge._relationship_dynamics(tmp_path) is None


# ---------------------------------------------------------------- E2-4: structure profile provenance rules
def test_structure_profile_provenance_rules():
    import short_structure_check as ssc
    assert ssc.validate_profiles(ssc.load_profiles()) == []
    ok = {"profiles": {"a": {"provenance": {"source": "corpus-2026-12", "n": 40, "confidence": "P"}}, "b": {"provenance": {"source": "checklist", "n": 0, "confidence": "I"}}}}
    assert ssc.validate_profiles(ok) == []
    bad = {"profiles": {"small": {"provenance": {"source": "corpus", "n": 12, "confidence": "P"}}, "list": {"provenance": {"source": "checklist", "n": 80, "confidence": "V"}},
                        "none": {}, "odd": {"provenance": {"source": "x", "n": -1, "confidence": "Z"}}}}
    text = " ".join(ssc.validate_profiles(bad))
    assert "n=12 is below 30" in text and "needs a measured source" in text and "provenance is required" in text and "confidence must be I, P or V" in text and "non-negative integer" in text


def test_observed_block_rules_for_corpus_distributions():
    import short_structure_check as ssc
    cfg = ssc.load_profiles()
    assert ssc.validate_profiles(cfg) == []
    assert all(p["observed"]["n"] >= 30 and p["provenance"]["confidence"] == "I" for p in cfg["profiles"].values())        # corpus n is enough for P, the guards stay hypotheses
    bad = {"profiles": {"a": {"provenance": {"source": "c", "n": 0, "confidence": "I"}, "observed": {"n": 5, "confidence": "P", "scope": "causal"}}}}
    text = " ".join(ssc.validate_profiles(bad))
    assert "observed needs a source" in text and "observed.n=5 is below 30" in text and "scope: descriptive" in text


def test_corpus_observations_are_descriptive_and_never_fill_a_target():
    p = ct.load_profiles()["profiles"]
    assert p["standard"]["lead_target_s"] is None and p["slow"]["lead_target_s"] is None and p["fast"]["lead_target_s"] == 0.3
    for name, prof in p.items():
        ob = prof["observed"]
        assert ob["scope"] == "descriptive" and ob["n_lines"] >= 30 and "proxy" in ob["source"]
    assert ct.check(rows(3, 3), [cue(["D001"], 0.5, 1.0)], {"cut_timing": "standard"}, ct.load_profiles()) == []        # the observation changes no verdict
