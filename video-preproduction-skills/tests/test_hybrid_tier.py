import csv
import hashlib
import json
import subprocess

import pytest

from build_hybrid_clips import build_hybrid_clips
from cp2.ledger import Ledger
from cp2.prompt_batch import check_batch
from index_lint import lint_project


def _make_base_project(tmp_path):
    root = tmp_path / "04_board"
    root.mkdir()
    book = Ledger.load(tmp_path)
    header = dict(
        BMK=[],
        bmk_unknown_reason="fixture",
        runtime_s=6,
        aspect="16:9",
        fps=24,
        audio_path="separate",
    )
    for key in ("BRF", "BOR", "SYN", "PLT", "SCR", "DNT", "WLD", "SND", "LOOK-01", "CAM-01", "VOC-01"):
        p = tmp_path / f"{key}.md"
        p.write_text({"SCR": "## S01\n- D001: 시작하자.\n", "PLT": "## B01\n", "DNT": "## S01\n"}.get(key, "# Fix\n"))
        book.register(key, p, 1, [])
        if key not in ("CAM-01", "VOC-01"):
            header["LOOK" if key == "LOOK-01" else key] = [f"{key}@v1"] if key == "LOOK-01" else f"{key}@v1"

    sht = tmp_path / "SHT-01.md"
    sht.write_text("# SHT-01\n## cell-01\n## cell-02\n", encoding="utf-8")
    book.register("SHT-01", sht, 1, [])
    gen = tmp_path / "GEN-01.md"
    gen.write_text("# GEN-01\n", encoding="utf-8")
    book.register("GEN-01", gen, 1, [])
    apr = tmp_path / "APR-01.md"
    apr.write_text("# APR-01\n## voice-D001\n", encoding="utf-8")
    book.register("APR-01", apr, 1, [])

    base_row = dict.fromkeys(
        "speakers_onscreen speakers_offscreen characters_visible wardrobe location props lighting performance ambience sfx music vfx continuity".split(),
        "none(테스트)",
    )
    r1 = dict(
        base_row,
        cut="S01-C01",
        t_start="0",
        t_end="3",
        beats="PLT@v1.B01",
        scene="SCR@v1.S01",
        dialogue="D001",
        dialogue_text='{"D001":"시작하자."}',
        voice="VOC-01@v1",
        camera="CAM-01@v1",
        look="LOOK-01@v1",
        transition_in="hardcut",
        transition_out="hardcut",
        panels="S01-C01-P1",
        scene_note="DNT@v1#S01",
        sheet="SHT-01@v1#cell-01",
        gen="GEN-01@v1",
        audio_prompt="APR-01@v1#voice-D001",
        render_mode="i2v",
    )
    r2 = dict(
        base_row,
        cut="S01-C02",
        t_start="3",
        t_end="6",
        beats="PLT@v1.B01",
        scene="SCR@v1.S01",
        dialogue="none(무대사)",
        dialogue_text="{}",
        voice="none(무대사)",
        camera="CAM-01@v1",
        look="LOOK-01@v1",
        transition_in="hardcut",
        transition_out="hardcut",
        panels="S01-C02-P1",
        scene_note="DNT@v1#S01",
        sheet="SHT-01@v1#cell-02",
        gen="",
        audio_prompt="APR-01@v1",
        render_mode="still_motion",
    )
    return tmp_path, root, book, header, [r1, r2]


def _write_board(root, header, rows):
    (root / "index-header.json").write_text(json.dumps(header), encoding="utf-8")
    with (root / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def test_hybrid_tier_lint_rules(tmp_path):
    proj, root, _, header, rows = _make_base_project(tmp_path)
    # Default studio_full rejects still_motion
    _write_board(root, header, rows)
    assert any(f["code"] == "IX12" for f in lint_project(proj, "board"))

    # Valid hybrid_still_i2v passes board and prompt even without gen on still_motion
    header["production_tier"] = "hybrid_still_i2v"
    _write_board(root, header, rows)
    assert lint_project(proj, "prompt") == []

    # still_motion still requires audio_prompt on separate audio_path
    rows[1]["audio_prompt"] = ""
    _write_board(root, header, rows)
    assert any(f["code"] == "IX01" and "S01-C02.audio_prompt" in f["target"] for f in lint_project(proj, "prompt"))
    rows[1]["audio_prompt"] = "APR-01@v1"

    # hybrid_still_i2v requires at least one still_motion and one i2v cut
    rows[1]["render_mode"] = "i2v"
    rows[1]["gen"] = "GEN-01@v1"
    _write_board(root, header, rows)
    assert any(f["code"] == "IX12" for f in lint_project(proj, "board"))


def test_prompt_batch_hybrid_timeline():
    board = [
        {"cut": "S01-C01", "t_start": "0", "t_end": "3", "dialogue": "D001", "render_mode": "i2v"},
        {"cut": "S01-C02", "t_start": "3", "t_end": "5", "dialogue": "none", "render_mode": "still_motion"},
        {"cut": "S01-C03", "t_start": "5", "t_end": "8", "dialogue": "none", "render_mode": "i2v"},
    ]
    packets = [
        {
            "gen": "GEN-01",
            "global_offset_s": "0",
            "duration_s": "3",
            "screenplay": "SCR@v1",
            "fixed_block_baseline": "GEN-01@v1",
            "shots": [{"cut": "S01-C01", "t": ["0", "3"], "segments": [{"t": ["0", "3"], "dialogue": ["D001"]}]}],
        },
        {
            "gen": "GEN-02",
            "global_offset_s": "5",
            "duration_s": "3",
            "screenplay": "SCR@v1",
            "fixed_block_baseline": "GEN-01@v1",
            "shots": [{"cut": "S01-C03", "t": ["0", "3"], "segments": [{"t": ["0", "3"], "dialogue": []}]}],
        },
    ]
    assert check_batch(board, packets, "8") == []

    # Packet claiming still_motion cut must fail
    bad_packets = [
        packets[0],
        {
            "gen": "GEN-02",
            "global_offset_s": "3",
            "duration_s": "5",
            "screenplay": "SCR@v1",
            "fixed_block_baseline": "GEN-01@v1",
            "shots": [
                {"cut": "S01-C02", "t": ["0", "2"], "segments": [{"t": ["0", "2"], "dialogue": []}]},
                {"cut": "S01-C03", "t": ["2", "5"], "segments": [{"t": ["2", "5"], "dialogue": []}]},
            ],
        },
    ]
    assert any(f["code"] == "PBG02" for f in check_batch(board, bad_packets, "8"))

    # Gap in hybrid timeline fails
    assert any(f["code"] == "PBG01" for f in check_batch(board, packets, "9"))


def test_build_hybrid_clips_renders_only_still_motion(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    proj, root, _, header, rows = _make_base_project(tmp_path)
    header["production_tier"] = "hybrid_still_i2v"
    rows[1]["t_end"] = "4"  # 1s fast render
    _write_board(root, header, rows)
    panels = proj / "05_panels"
    panels.mkdir()
    Image.new("RGB", (320, 180), "navy").save(panels / "S01-C01-P1.png")
    Image.new("RGB", (320, 180), "crimson").save(panels / "S01-C02-P1.png")

    manifest = build_hybrid_clips(proj)
    assert len(manifest["clips"]) == 1
    clip = manifest["clips"][0]
    assert clip["cut"] == "S01-C02"
    out_file = proj / "07_takes" / "hybrid_stills" / "STILL-S01-C02.mp4"
    assert out_file.is_file()
    assert clip["output_sha256"] == hashlib.sha256(out_file.read_bytes()).hexdigest()
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(out_file)],
        capture_output=True,
        text=True,
        check=True,
    )
    dur = float(json.loads(probe.stdout)["format"]["duration"])
    assert 0.8 <= dur <= 1.2
