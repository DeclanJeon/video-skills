"""DES-07 §3 rule 7 at P4: dialogue cut lengths must fit a speakable rate, and a missing speech block is not a pass.

Regression for the 2026-12-06 ad trial, where a board with three over-dense lines passed P4 because
stage_gate called timeline_check without the SCR speech-timing block.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

import pre_fixtures as fx  # noqa: F401  (adds cp2 to sys.path)
from cp2 import stage_gate


def p4(tmp_path: Path) -> dict:
    return stage_gate.evaluate(tmp_path)["stages"]["P4"]


def strip_speech(path: Path) -> None:
    text = re.sub(r"```speech-timing.*?```\n?", "", path.read_text(encoding="utf-8"), flags=re.S)
    path.write_text(text, encoding="utf-8")


def test_board_without_speech_block_does_not_pass_p4(tmp_path: Path) -> None:
    fx.build(tmp_path, "P4")
    strip_speech(tmp_path / "01_story/SCR.md")
    e = p4(tmp_path)
    assert e["exit"] is False and any("SP01" in p for p in e["problems"])


def test_over_dense_line_blocks_p4(tmp_path: Path) -> None:
    fx.build(tmp_path, "P4")
    long_line = "이 문장은 한 번에 말하기에는 너무 길어서 대사 밀도가 지나치게 높은 경우를 만든다"
    scr = tmp_path / "01_story/SCR.md"
    text = scr.read_text(encoding="utf-8").replace("- D001: 못 버틴다니까.", f"- D001: {long_line}")
    text = re.sub(r"```speech-timing.*?```", "```speech-timing\n" + json.dumps(
        [{"ids": ["D001"], "start": 0, "end": 3, "text": long_line, "lang": "ko"},
         {"ids": ["D002"], "start": 3, "end": 6, "text": "버틴 건 나야.", "lang": "ko"}], ensure_ascii=False) + "\n```", text, flags=re.S)
    scr.write_text(text, encoding="utf-8")
    e = p4(tmp_path)
    assert e["exit"] is False and any("TL04" in p for p in e["problems"])


def test_speakable_board_passes(tmp_path: Path) -> None:
    fx.build(tmp_path, "P4")
    assert p4(tmp_path)["exit"] is True


def test_silent_board_does_not_require_speech_block(tmp_path: Path) -> None:
    fx.build(tmp_path, "P4", audio_path="native")
    strip_speech(tmp_path / "01_story/SCR.md")
    with (tmp_path / "04_board/index.csv").open(encoding="utf-8") as fh:
        rows = fh.read().replace(",D001,", ",none,").replace(",D002,", ",none,")
    (tmp_path / "04_board/index.csv").write_text(rows, encoding="utf-8")
    e = p4(tmp_path)
    assert not any("SP01" in p for p in e["problems"])
