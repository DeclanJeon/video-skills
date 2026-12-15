"""DES-61 D6-5: per emotion-family descriptive summary against the matrix expectations."""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "scripts" / "corpus"), str(Path(__file__).resolve().parents[1] / "scripts"),
                str(Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts")]
import family_observed as fo  # noqa: E402

EXPECT = {"light": {"contrast_ratio": [2.0, 4.0], "temp_K": [4800.0, 6500.0]}, "sound": {"arousal_proxy": [0.25, 0.75]}}


def test_in_band_uses_the_slack_and_none_stays_unknown():
    assert fo.in_band(3.0, 2.0, 4.0) is True and fo.in_band(5.0, 2.0, 4.0) is False and fo.in_band(5.0, 2.0, 4.0, slack=1.5) is True
    assert fo.in_band(None, 1, 2) is None


def test_summary_counts_thinness_and_in_band_shares():
    ids = ["a", "b", "c"]
    measures = {i: {"asl_s": 2.0 + k, "n_shots": 5, "first_cut_s": 1.0, "loudness_lufs": -14.0, "palette": {"hue_bins_over_12pct": 2}} for k, i in enumerate(ids)}
    observed = {"a": {"contrast_ratio_est": 3.0, "temp_K_est": 5000, "arousal_proxy": 0.5}, "b": {"contrast_ratio_est": 40.0, "temp_K_est": 9000, "arousal_proxy": 0.9},
                "c": {"contrast_ratio_est": None, "temp_K_est": 6000, "arousal_proxy": None}}
    s = fo.summarize("awe", ids, measures, observed, EXPECT)
    assert s["n"] == 3 and s["thin"] is True and s["asl_s"]["p50"] == 3.0
    assert s["in_band_share"]["contrast_in_band_slack1.5"] == {"n": 2, "share": 0.5}        # the unmeasured one is not counted
    assert s["in_band_share"]["temp_in_band_pm300K"] == {"n": 3, "share": 0.667} and s["in_band_share"]["arousal_in_band"] == {"n": 2, "share": 0.5}
    assert fo.summarize("awe", [], {}, {}, EXPECT)["asl_s"] is None


def test_a_family_below_the_floor_is_always_thin():
    assert fo.MIN_N == 30 and fo.summarize("x", [f"v{i}" for i in range(29)], {}, {}, {})["thin"] is True
    assert fo.summarize("x", [f"v{i}" for i in range(30)], {}, {}, {})["thin"] is False
