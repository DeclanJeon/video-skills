"""DES-62 E5-6 / E12-13: word onsets from auto-caption VTT, and what they can and cannot say."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "corpus"))
import caption_timing as ct  # noqa: E402

VTT = """WEBVTT
Kind: captions
Language: ko

00:00:00.200 --> 00:00:01.090 align:start position:0%
 
장사가<00:00:00.600><c> 대단해.</c>

00:00:01.090 --> 00:00:01.100 align:start position:0%
장사가 대단해.
 

00:00:03.000 --> 00:00:04.000 align:start position:0%
장사가 대단해.
식당<00:00:03.200><c> 매출이</c><00:00:03.400><c> 얼마</c>
"""


def test_word_onsets_use_cue_start_and_inline_tags_and_skip_untagged_echo():
    assert ct.word_onsets(VTT) == [0.2, 0.6, 3.0, 3.2, 3.4]
    assert ct.word_onsets("WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nno timing tags here\n") == []


def test_pauses_are_onset_gaps_over_the_floor_and_labelled_upper_bounds():
    on = ct.word_onsets(VTT)
    assert ct.pauses(on) == [2.4]                                   # 0.6 -> 3.0
    assert "UPPER bounds" in ct.__doc__ and "cut_lead" in ct.__doc__


def test_cut_position_relative_to_word_starts():
    on = [0.2, 0.6, 3.0, 3.2, 3.4]
    cv = ct.cut_vs_speech(on, [0.7, 1.5, 3.3, 9.0])
    assert cv[0] == {"cut": 0.7, "since_last_onset_s": 0.1, "until_next_onset_s": 2.3}
    assert cv[3]["until_next_onset_s"] is None
    st = ct.video_stats(VTT, [0.7, 1.5, 3.3])
    assert st["cuts_inside_word"] == 2 and st["cuts_in_pause"] == 2 and st["n_cuts"] == 3


def test_aggregate_ignores_videos_without_enough_words():
    per = {"a": ct.video_stats(VTT, [1.5]), "b": ct.video_stats("WEBVTT\n", [1.0])}
    res = ct.aggregate(per)
    assert res["videos_with_captions"] == 1 and res["videos_total"] == 2          # b has no words; a has exactly the 5-word floor
