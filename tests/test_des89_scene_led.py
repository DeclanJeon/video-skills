"""R-REVIEW scene-led structure: phrase merge, picture de-duplication, end-to-end phrase render (real ffmpeg)."""
from __future__ import annotations

import json
import random
import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import review_phrase_cut as cut  # noqa: E402
import review_scene_led as led  # noqa: E402


def make_video(path: Path, seeds: list[int]) -> str:
    """One 4s shot per seed; equal seeds give identical pictures."""
    parts = []
    for i, seed in enumerate(seeds):
        rnd = random.Random(seed)
        im = Image.new("L", (16, 12))
        im.putdata([rnd.randrange(30, 230) for _ in range(16 * 12)])
        png = path.with_name(f"{path.stem}{i}.png")
        im.resize((320, 240), Image.NEAREST).convert("RGB").save(png)
        parts += ["-loop", "1", "-t", "4", "-framerate", "24", "-i", str(png)]
    chain = "".join(f"[{i}:v]" for i in range(len(seeds))) + f"concat=n={len(seeds)}:v=1:a=0[v]"
    n = len(seeds)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *parts, "-f", "lavfi", "-i", f"sine=f=300:d={4 * n}",
                    "-filter_complex", chain, "-map", "[v]", "-map", f"{n}:a", "-pix_fmt", "yuv420p", str(path)],
                   check=True)
    return str(path)


@pytest.fixture()
def spec(tmp_path: Path) -> dict:
    a = make_video(tmp_path / "a.mp4", [1, 2, 3, 4])
    b = make_video(tmp_path / "b.mp4", [2, 5])  # first shot repeats A's second shot
    shots = {"A": [[0, 4], [4, 8], [8, 12], [12, 16]], "B": [[0, 4], [4, 8]]}
    return {"style": "scene_led", "sources": {"A": a, "B": b}, "shots_map": shots, "beats": []}


def test_short_phrases_merge_and_forced_picture_wins(spec) -> None:
    spec["beats"] = [{"vo": "짧은 말 / 또 짧은 말", "shots": ["A@0.1", "!A@8.1"]}]
    led.prepare(spec)
    assert spec["beats"][0] == {"vo": "짧은 말 또 짧은 말", "shots": ["A@8.1"]}


LONG = "열일곱 글자를 넘기는 충분히 긴 내레이션 구절"


def test_picture_already_played_in_a_scene_block_is_replaced(spec) -> None:
    spec["beats"] = [{"vo": LONG, "shots": ["A@1.0"]}, {"dx": "A@0.0-7.0", "subs": []}]
    report = led.prepare(spec)
    source, at = spec["beats"][0]["shots"][0].split("@")
    assert report["substituted"] == 1 and report["missing"] == 0
    assert not (source == "A" and float(at) < 8.0)  # the block covers shots 1 and 2 of A
    assert not (source == "B" and float(at) < 4.0)  # same picture as A's shot 2


def test_same_picture_from_another_source_is_replaced_unless_forced(spec) -> None:
    spec["beats"] = [{"vo": LONG, "shots": ["A@4.1"]}, {"vo": LONG, "shots": ["B@0.1"]},
                     {"vo": LONG, "shots": ["!B@0.1"]}]
    led.prepare(spec)
    assert spec["beats"][1]["shots"] != ["B@0.1"]
    assert spec["beats"][2]["shots"] == ["B@0.1"]


def test_excluded_ranges_are_never_substituted_in(spec) -> None:
    spec["exclude"] = {"A": [[-1, 99]]}
    spec["beats"] = [{"vo": LONG, "shots": ["A@0.1"]}, {"vo": LONG, "shots": ["A@0.1"]}]
    led.prepare(spec)
    assert spec["beats"][1]["shots"][0].startswith("B@")


def test_scene_led_render_keeps_long_blocks_as_review_only_and_reports_ratio(spec, tmp_path, monkeypatch, capsys) -> None:
    def fake_tts(text, voice_id, tempo, out: Path):
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"\x10\x00" * 32000)
        return [{"start": 2.0 * i / len(text.split())} for i in range(len(text.split()))]

    monkeypatch.setattr(cut, "tts", fake_tts)
    spec |= {"review_only": True, "voice_id": "x", "tempo": 1.0, "bgm": spec["sources"]["A"],
             "end_card": {"title": "t", "subtitle": "s", "footer": "f"},
             "beats": [{"vo": LONG, "shots": ["A@12.1"]}, {"dx": "A@0.0-7.0", "subs": [[0.5, 2.0, "", "대사"]]}]}
    path = tmp_path / "beats.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    cut.main(path)
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert (tmp_path / "REVIEW_ONLY_NOT_FOR_UPLOAD.mp4").exists() and not (tmp_path / "master.mp4").exists()
    assert out["original_ratio"] == pytest.approx(7.0 / out["duration"], abs=0.02)
    assert out["narration_ratio"] == pytest.approx(2.12 / out["duration"], abs=0.02)
    assert out["substituted"] == 0
