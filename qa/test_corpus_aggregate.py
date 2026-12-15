"""DES-62 E2-3: corpus aggregation drops non-drama before counting, bins by measured duration and flags thin bins."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "corpus"))
import aggregate_structure as ag  # noqa: E402


def m(vid, dur, cuts0=1, first=1.0, sound=0.1, lufs=-14.0, hues=2):
    return {"file": f"{vid}.mp4", "duration": dur, "asl_s": 3.0, "first_cut_s": first, "cuts_by_window": {"0-3": cuts0, "3-10": 2, "10-20": 2, "20-30": 1, "30-end": 0},
            "loudness_lufs": lufs, "palette": {"hue_bins_over_12pct": hues}, "loop_v2": {"ssim": 0.5}, "audio": {"first_sound_s": sound, "internal_pauses_s": [0.4, 0.6]}}


def test_bins_follow_measured_duration_with_inclusive_upper_edge_only_for_the_last_bin():
    assert [ag.bin_of(x) for x in (14.9, 15, 24.99, 25, 44.99, 45, 60, 60.1, None)] == [None, "15-25", "15-25", "25-45", "25-45", "45-60", "45-60", None, None]


def test_non_drama_and_unlabelled_are_dropped_before_counting():
    measures = [m("a", 20), m("b", 30), m("c", 50), m("d", 20)]
    labels = [{"id": "a", "label": "scripted_drama"}, {"id": "b", "label": "non_drama"}, {"id": "c", "label": "ai_drama"}]
    res = ag.aggregate(measures, labels, [{"id": "a", "tag": "T1"}, {"id": "c", "tag": "T2"}])
    assert res["kept"] == 2 and res["dropped_non_drama_or_unlabelled"] == 2 and res["by_bin"]["25-45"]["n"] == 0 and res["label_counts"] == {"ai_drama": 1, "scripted_drama": 1}
    assert res["route_by_bin_n"] == {"T1|15-25": 1, "T2|45-60": 1}


def test_bins_below_the_floor_are_thin_and_carry_their_n():
    rows = [m(f"v{i}", 20) for i in range(ag.MIN_N)]
    s = ag.summarize(rows)
    assert s["thin"] is False and s["n"] == ag.MIN_N
    assert ag.summarize(rows[:-1])["thin"] is True


def test_quantiles_and_shares():
    rows = [m(f"v{i}", 20 + i % 5, cuts0=0 if i % 2 else 2, sound=0.0 if i < 8 else 0.9, hues=2 if i < 9 else 5) for i in range(10)]
    s = ag.summarize(rows)
    assert s["no_cut_in_0_3s"] == {"n": 10, "share": 0.5} and s["sound_within_0_3s"]["share"] == 0.8 and s["hue_clusters_le_3"]["share"] == 0.9
    assert s["duration_s"]["p50"] == pytest.approx(22.0) and s["internal_pause_s"]["n"] == 20
    assert ag.summarize([])["duration_s"] is None and ag.summarize([])["no_cut_in_0_3s"] is None


def test_a_stalled_download_is_a_failure_not_a_crash(monkeypatch):
    import subprocess
    import collect_youtube_shorts as cy

    def boom(*a, **k):
        raise subprocess.TimeoutExpired(cmd="yt-dlp", timeout=240)
    monkeypatch.setattr(cy.subprocess, "run", boom)
    assert cy.default_runner(["yt-dlp"]) == (124, "", "timed out after 240 s")
