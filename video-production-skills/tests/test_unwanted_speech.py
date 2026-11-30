"""unwanted_speech detection: pure comparison logic, no recognizer needed."""
import importlib.util
import json
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("check_unwanted_speech", Path(__file__).resolve().parents[1] / "scripts/check_unwanted_speech.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def test_judge_when_transcript_matches_dialogue_passes():
    r = mod.judge(["The house doesn't like waiting either."], " The house doesn't like waiting either.")
    assert r["verdict"] == "PASS" and r["defects"] == []


def test_judge_when_shot_has_no_dialogue_and_model_mumbles_is_unwanted_speech():
    r = mod.judge([], "Sustypes I've lived on the fainteries that him tranting Nate")
    assert r["verdict"] == "REVIEW" and r["defects"] == ["unwanted_speech"]


def test_judge_when_shot_has_no_dialogue_and_transcript_is_empty_passes():
    assert mod.judge([], "")["verdict"] == "PASS"


def test_judge_when_extra_voices_follow_the_scripted_line_is_unwanted_speech():
    r = mod.judge(["I need some air."], "I need some air. and then she said something about the weather yesterday")
    assert "unwanted_speech" in r["defects"]


def test_judge_when_dialogue_is_mostly_missing_is_flagged():
    r = mod.judge(["Let her in. It's raining."], "uh")
    assert r["verdict"] == "REVIEW"


def test_cli_when_transcript_is_given_it_needs_no_recognizer(tmp_path, capsys):
    take = tmp_path / "t.mp4"
    take.write_bytes(b"x")
    transcript = tmp_path / "t.txt"
    transcript.write_text("Then I'll wait until morning.")
    code = mod.main(["--take", str(take), "--expect", "Then I'll wait until morning.", "--transcript", str(transcript)])
    assert code == 0 and json.loads(capsys.readouterr().out)["verdict"] == "PASS"


def test_cli_when_take_is_missing_is_an_input_error(tmp_path, capsys):
    assert mod.main(["--take", str(tmp_path / "none.mp4")]) == 2
