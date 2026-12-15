"""DES-62 E5-6 / E12-13: utterance timing from word-level timestamps."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "corpus"))
import word_alignment as wa  # noqa: E402

W = [["a", 0.5, 0.9], ["b", 1.0, 1.4], ["c", 3.0, 3.4], ["d", 3.5, 4.2], ["e", 6.0, 6.5]]


def test_words_merge_into_utterances_at_the_gap_threshold():
    assert wa.utterances(W) == [(0.5, 1.4), (3.0, 4.2), (6.0, 6.5)]
    assert wa.utterances([["x", 0, 1], ["y", 1.5, 2]]) == [(0, 1), (1.5, 2)]            # a gap of exactly 0.5 is not below the threshold: a new utterance
    assert wa.utterances([["x", 0, 1], ["y", 1.4, 2]]) == [(0, 2)]
    assert wa.utterances([["bad", 2, 1]]) == []


def test_pre_speech_gaps_start_from_zero():
    assert wa.pre_speech_gaps([(0.5, 1.4), (3.0, 4.2), (6.0, 6.5)]) == [0.5, 1.6, 1.8]


def test_lead_sign_follows_the_cut_timing_convention():
    u = [(0.5, 1.4), (3.0, 4.2)]
    leads = wa.cut_leads(u, [1.2, 4.0, 9.0])
    assert [(x["cut"], x["lead"]) for x in leads] == [(1.2, 0.2), (4.0, 0.2)]           # the cut comes before the line ends: positive
    assert wa.cut_leads([(0.0, 1.0)], [2.5])[0]["lead"] == -1.5                          # dead air before the cut: negative
    assert wa.cut_leads([(0.0, 1.0)], [20.0]) == [] and wa.cut_leads([(0.0, 1.0)], []) == []


def test_summary_counts_and_shares_and_handles_no_speech():
    per = {"v1": {"utterances": [(0.5, 1.4), (3.0, 4.2)], "pre_gaps": [0.5, 1.6], "leads": [{"lead": 0.2}, {"lead": -0.8}], "asl": 2.0},
           "v2": {"utterances": [], "pre_gaps": [], "leads": [], "asl": 3.0}}
    s = wa.summarize(per)
    assert s["videos"] == 2 and s["videos_with_speech"] == 1 and s["utterances"] == 2
    assert s["pre_speech_gap_s"]["n"] == 1 and s["share_cut_before_line_end"] == 0.5 and s["share_dead_air_over_0_5s"] == 0.5
    assert wa.summarize({})["lead_s"] is None
