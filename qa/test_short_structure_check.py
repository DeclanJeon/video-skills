"""DES-62 E4: second-level structure checks (profiles by length, beat windows, first-cut/sound guards, loop)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "video-preproduction-skills" / "scripts"), str(_ROOT / "scripts" / "corpus")]

import short_structure_check as ss  # noqa: E402

CFG = ss.load_profiles()


def row(cut, t0, t1, beats="", dialogue="none", text=None, **kw):
    r = {"cut": cut, "t_start": str(t0), "t_end": str(t1), "beats": beats, "dialogue": dialogue, "ambience": "", "sfx": "", "music": ""}
    if text is not None:
        r["dialogue_text"] = json.dumps({"D001": text}, ensure_ascii=False)
    return {**r, **kw}


def codes(f):
    return [x["code"] for x in f]


@pytest.mark.parametrize("runtime,name", [(14.9, None), (15, "micro_15_25"), (24.9, "micro_15_25"), (25, "std_25_45"), (44.9, "std_25_45"), (45, "long_45_60"), (60, "long_45_60"), (61, None)])
def test_profile_selection_by_runtime(runtime, name):
    assert ss.select_profile(runtime, CFG) == name


def test_window_bounds_are_contiguous_and_the_hook_is_capped_in_seconds():
    b = ss.window_bounds(CFG["profiles"]["std_25_45"], 40)
    assert b["hook"] == (0.0, 3.0)                              # 8% of 40 s = 3.2 s, capped at 3.0
    names = list(b)
    assert all(b[n][1] == b[m][0] for n, m in zip(names, names[1:])) and b["ending"][1] == 40.0
    assert ss.window_bounds(CFG["profiles"]["micro_15_25"], 20)["hook"] == (0.0, 1.6)   # 8% < cap


def test_all_profiles_declare_their_provenance_as_unmeasured_checklist_values():
    for p in CFG["profiles"].values():
        assert p["provenance"] == {"source": "checklist", "n": 0, "confidence": "I"}


def test_parse_plt_and_beat_spans():
    plt = "# PLT\n## B01\n기능\nwindow: hook\n\n## B02\n설명\n"
    assert ss.parse_plt(plt) == {"B01": {"window": "hook"}, "B02": {"window": None}}
    assert ss.beat_spans([row("C1", 0, 2, "PLT@v1.B01"), row("C2", 2, 5, "B01;B02")]) == {"B01": (0.0, 5.0), "B02": (2.0, 5.0)}


def test_st01_and_st02_flag_beats_outside_their_windows():
    rows = [row("S01-C01", 0, 6, "B01", ambience="AMB-01"), row("S01-C02", 6, 40, "B02", ambience="AMB-01")]
    plt = "## B01\nwindow: hook\n## B02\nwindow: ending\n"
    f = ss.check_board(rows, {"runtime_s": 40}, plt)
    assert "ST01" in codes(f) and "ST02" in codes(f)
    ok = ss.check_board([row("S01-C01", 0, 2.5, "B01", ambience="AMB-01"), row("S01-C02", 2.5, 40, "B02", ambience="AMB-01")], {"runtime_s": 40}, "## B01\nwindow: hook\n## B02\nwindow: setup\n")
    assert "ST02" not in codes(ok)


def test_beats_without_a_declared_window_are_not_judged():
    assert ss.check_board([row("S01-C01", 0, 2, "B01", ambience="AMB-01")], {"runtime_s": 40}, "## B01\n") == []


def test_st03_first_cut_guard():
    f = ss.check_board([row("S01-C01", 0, 5, ambience="AMB-01")], {"runtime_s": 40})
    assert codes(f) == ["ST03"] and f[0]["confidence"] == "I" and f[0]["profile"] == "std_25_45"
    assert ss.check_board([row("S01-C01", 0, 3, ambience="AMB-01")], {"runtime_s": 40}) == []


def test_st04_silent_first_cut():
    assert codes(ss.check_board([row("S01-C01", 0, 2)], {"runtime_s": 40})) == ["ST04"]
    assert ss.check_board([row("S01-C01", 0, 2, dialogue="D001")], {"runtime_s": 40}) == []
    assert ss.check_board([row("S01-C01", 0, 2, music="MUS-01@v1")], {"runtime_s": 40}) == []


def test_st05_flags_only_explanatory_openings_without_action():
    suspect = ss.check_board([row("S01-C01", 0, 2, dialogue="D001", text="저는 김서연입니다. 이 회사의 팀장이에요.")], {"runtime_s": 40})
    assert codes(suspect) == ["ST05"] and "suspect only" in suspect[0]["message"]
    action = ss.check_board([row("S01-C01", 0, 2, dialogue="D001", text="문을 열고 들어왔습니다.")], {"runtime_s": 40})
    assert "ST05" not in codes(action)
    event = ss.check_board([row("S01-C01", 0, 2, dialogue="D001", text="그 서류, 당장 내려놔!")], {"runtime_s": 40})
    assert "ST05" not in codes(event)
    late = ss.check_board([row("S01-C01", 0, 2, dialogue="D001", text="좋아요"), row("S01-C02", 10, 12, dialogue="D002", text="저는 김서연입니다.")], {"runtime_s": 40})
    assert "ST05" not in codes(late)                           # the explanation sits outside the hook window


def test_missing_or_out_of_range_runtime_means_no_checks():
    assert ss.check_board([row("S01-C01", 0, 9)], {}) == [] and ss.check_board([row("S01-C01", 0, 9)], {"runtime_s": 120}) == []
    assert ss.check_board([], {"runtime_s": 40}) == []


@pytest.fixture
def clips(tmp_path):
    def make(name, src):
        p = tmp_path / name
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-pix_fmt", "yuv420p", str(p)], check=True, capture_output=True, timeout=60)
        return p
    return make("same.mp4", "color=red:s=96x160:r=24:d=2"), make("diff.mp4", "testsrc2=s=96x160:r=24:d=2")


def test_visual_loop_uses_ssim_and_unmeasured_without_a_video(clips):
    same, diff = clips
    assert ss.loop_findings({"loop_plan": "visual"}, same) == []
    f = ss.loop_findings({"loop_plan": "visual"}, diff)
    assert f == [] or (codes(f) == ["ST06"] and f[0]["severity"] == "warning")       # testsrc2 may or may not loop: only the contract is asserted
    assert ss.loop_findings({"loop_plan": "visual"}, None)[0]["severity"] == "info"


def test_line_and_audio_loops_are_human_check_items_and_none_is_silent():
    for plan in ("line", "audio"):
        f = ss.loop_findings({"loop_plan": plan})
        assert codes(f) == ["ST07"] and f[0]["severity"] == "info"
    assert ss.loop_findings({}) == [] and ss.loop_findings({"loop_plan": "none"}) == []


def test_reference_vs_plan_puts_measured_and_planned_structure_side_by_side():
    measure = {"duration": 22.0, "first_cut_s": 1.9, "cuts_by_window": {"0-3": 1}, "asl_s": 2.4, "audio": {"first_sound_s": 0.0}}
    out = ss.reference_vs_plan(measure, [row("S01-C01", 0, 4)], {"runtime_s": 30})
    assert out["profile"] == "std_25_45" and out["reference"]["first_cut_s"] == 1.9 and out["plan"]["first_cut_s"] == 4.0


def test_window_derived_from_function():
    plt = "## B01\nfunction: climax\n## B02\nfunction: hook\n"
    got = ss.parse_plt(plt)
    assert got["B01"] == {"window": "ending", "window_source": "function"}
    assert got["B02"] == {"window": "hook", "window_source": "function"}
    rows = [row("S01-C01", 0, 2, "B02", ambience="AMB-01"), row("S01-C02", 2, 20, "B01", ambience="AMB-01")]
    assert "ST01" in codes(ss.check_board(rows, {"runtime_s": 40}, plt))   # climax declared via function sits before the ending window


def test_explicit_window_wins_over_function():
    got = ss.parse_plt("## B01\nwindow: setup\nfunction: reveal\n")
    assert got["B01"] == {"window": "setup"}


def test_unknown_function_leaves_window_undeclared():
    assert ss.parse_plt("## B01\nfunction: twist\n") == {"B01": {"window": None}}
