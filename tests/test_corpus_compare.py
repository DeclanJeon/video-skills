"""Tests for scripts/corpus_compare.py (DES-65 corpus profile + gap report)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "corpus_compare.py"


def _make_analysis(
    ident: str,
    label: str,
    *,
    shot_count=10,
    ecu=4,
    mcu=2,
    ws=3,
    noface=1,
    asl=3.0,
    median_shot=2.0,
    mean_luma=100.0,
    onset=10.0,
    wpm=None,
    speech_coverage=None,
    include_mcu_key=True,
):
    size_mix = {"ECU/CU": ecu, "WS/EIS": ws, "NOFACE/insert": noface}
    if include_mcu_key:
        size_mix["MCU"] = mcu
    row = {
        "schema": "reverse-analysis-v1",
        "id": ident,
        "label": label,
        "source": f"/tmp/{ident}.mp4",
        "meta": {"duration_s": 120.0},
        "audio": {
            "measured": True,
            "silence_ratio": 0.05,
            "voiced_ratio": 0.5,
            "mean_db": -25.0,
            "max_db": -5.0,
            "dynamic_range_db": 29.0,
            "onset_rate_per_min": onset,
            "tempo_bpm_estimate": 180.0,
            "voice_band_ratio": 0.5,
            "spectral_centroid_hz": 1200.0,
            "speech_modulation_index": 0.44,
        },
        "asr": {"model": None, "segments": None},
        "shots": [],
        "rhythm": {
            "shot_count": shot_count,
            "asl_s": asl,
            "median_s": median_shot,
            "p10_s": 1.0,
            "p90_s": 5.0,
            "max_s": 8.0,
            "frac_lt_1s": 0.2,
            "frac_lt_2_5s": 0.6,
            "frac_gt_8s": 0.05,
            "cuts_per_min": 20.0,
            "hook_first_15s_shots": 6,
            "hook_first_15s_asl": 2.5,
        },
        "size_mix": size_mix,
        "color": {
            "mean_luma": mean_luma,
            "mean_sat": 100.0,
            "mean_warmth": 0.05,
            "mean_contrast": 45.0,
            "mean_colorfulness": 28.0,
        },
        "motion": {
            "mean_diff": 4.5,
            "p50_diff": 3.0,
            "p90_diff": 10.0,
            "static_ratio": 0.33,
            "high_motion_ratio": 0.07,
        },
    }
    if wpm is not None:
        row["asr"]["wpm_over_video"] = wpm
    if speech_coverage is not None:
        row["asr"]["speech_coverage"] = speech_coverage
    return row


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _run(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_compare_two_corpus_one_own_median_quartile_verdict(tmp_path: Path):
    corpus_dir = tmp_path / "analysis" / "corpus"
    own_dir = tmp_path / "analysis" / "own"
    _write(
        corpus_dir / "c1.json",
        _make_analysis(
            "c1", "corpus", shot_count=10, ecu=4, mcu=2, ws=3, noface=1,
            asl=2.0, mean_luma=100.0, onset=10.0,
        ),
    )
    _write(
        corpus_dir / "c2.json",
        _make_analysis(
            "c2", "corpus", shot_count=20, ecu=8, mcu=0, ws=8, noface=0,
            asl=4.0, mean_luma=200.0, onset=20.0, include_mcu_key=False,
        ),
    )
    _write(
        own_dir / "o1.json",
        _make_analysis(
            "o1", "own", shot_count=4, ecu=0, mcu=3, ws=0, noface=1,
            asl=1.0, mean_luma=150.0, onset=30.0, wpm=81.25, speech_coverage=0.64,
        ),
    )

    out_profile = tmp_path / "out" / "corpus-profile.json"
    out_gap = tmp_path / "out" / "gap-report.json"
    out_md = tmp_path / "out" / "GAP-REPORT.md"
    res = _run(
        "--corpus-dir", str(corpus_dir),
        "--own-dir", str(own_dir),
        "--out-profile", str(out_profile),
        "--out-gap-json", str(out_gap),
        "--out-md", str(out_md),
    )
    assert res.returncode == 0, res.stderr

    prof = json.loads(out_profile.read_text(encoding="utf-8"))
    assert prof["schema"] == "corpus-profile-v1"
    assert prof["film_count"] == 2
    assert [f["id"] for f in prof["films"]] == ["c1", "c2"]
    assert set(prof["films"][0]) == {
        "id", "duration_s", "rhythm", "size_mix", "color", "motion",
        "audio", "wpm_over_video",
    }
    asl = prof["metrics"]["asl_s"]
    assert asl == {
        "family": "rhythm", "n": 2, "median": 3.0, "p25": 2.5, "p75": 3.5,
        "min": 2.0, "max": 4.0,
    }
    cu = prof["metrics"]["cu_share"]
    assert cu["n"] == 2
    assert cu["median"] == 0.5
    assert cu["p25"] == 0.45
    assert cu["p75"] == 0.55
    assert cu["min"] == 0.4
    assert cu["max"] == 0.6
    assert prof["metrics"]["cu_only_share"]["median"] == 0.4
    # 0-valued omitted key must not raise KeyError; corpus asr wpm unmeasured.
    assert prof["metrics"]["wpm_over_video"]["n"] == 0

    gap = json.loads(out_gap.read_text(encoding="utf-8"))
    assert gap["schema"] == "gap-report-v1"
    assert gap["corpus_films"] == 2
    assert gap["own_episodes"] == 1
    assert set(gap["gaps"]) and "wpm_over_video" not in gap["gaps"]
    assert gap["gaps"]["asl_s"]["verdict"] == "below_band"
    assert gap["gaps"]["asl_s"]["own_median"] == 1.0
    assert gap["gaps"]["asl_s"]["corpus_n"] == 2
    assert gap["gaps"]["asl_s"]["own_n"] == 1
    assert gap["gaps"]["mean_luma"]["verdict"] == "within_band"
    assert gap["gaps"]["onset_rate_per_min"]["verdict"] == "above_band"
    assert gap["gaps"]["cu_share"] == {
        "family": "scale",
        "corpus_median": 0.5,
        "corpus_p25": 0.45,
        "corpus_p75": 0.55,
        "own_median": 0.75,
        "delta": 0.25,
        "relative_delta": 0.5,
        "verdict": "above_band",
        "own_n": 1,
        "corpus_n": 2,
    }
    assert gap["gaps"]["cu_only_share"]["verdict"] == "below_band"

    md = out_md.read_text(encoding="utf-8")
    assert "asl_s" in md and "below_band" in md
    assert "cu_share" in md and "cu_only_share" in md
    assert "unmeasured" in md and "wpm_over_video" in md
    assert "0 films/0 episodes" not in md
    assert "성공 원인" not in md
    assert "수상 보장" not in md


def test_empty_valid_zero_outputs_and_warning(tmp_path: Path):
    corpus_dir = tmp_path / "empty_corpus"
    own_dir = tmp_path / "empty_own"
    corpus_dir.mkdir()
    own_dir.mkdir()
    # Non-schema JSON must be ignored rather than counted as a film.
    _write(corpus_dir / "noise.json", {"schema": "other", "label": "corpus"})

    out_profile = tmp_path / "p.json"
    out_gap = tmp_path / "g.json"
    out_md = tmp_path / "GAP.md"
    res = _run(
        "--corpus-dir", str(corpus_dir),
        "--own-dir", str(own_dir),
        "--out-profile", str(out_profile),
        "--out-gap-json", str(out_gap),
        "--out-md", str(out_md),
    )
    assert res.returncode == 0, res.stderr
    assert res.stderr.strip(), "empty valid input must warn on stderr"
    prof = json.loads(out_profile.read_text(encoding="utf-8"))
    assert prof["schema"] == "corpus-profile-v1"
    assert prof["film_count"] == 0
    assert prof["films"] == []
    assert all(m["n"] == 0 and m["median"] is None for m in prof["metrics"].values())
    gap = json.loads(out_gap.read_text(encoding="utf-8"))
    assert gap == {
        "schema": "gap-report-v1",
        "corpus_films": 0,
        "own_episodes": 0,
        "gaps": {},
    }
    md = out_md.read_text(encoding="utf-8")
    assert "0 films/0 episodes — unmeasured" in md
    assert "성공 원인" not in md
    assert "수상 보장" not in md


def test_missing_directory_exits_2(tmp_path: Path):
    own_dir = tmp_path / "own"
    own_dir.mkdir()
    res = _run(
        "--corpus-dir", str(tmp_path / "missing"),
        "--own-dir", str(own_dir),
        "--out-profile", str(tmp_path / "p.json"),
        "--out-md", str(tmp_path / "GAP.md"),
    )
    assert res.returncode == 2
    assert not (tmp_path / "p.json").exists()
    assert not (tmp_path / "GAP.md").exists()


def test_flat_dir_label_filter_warning_and_symlink_dedupe(tmp_path: Path):
    flat = tmp_path / "analysis"
    _write(flat / "c1.json", _make_analysis("c1", "corpus"))
    _write(flat / "o1.json", _make_analysis("o1", "own"))
    _write(flat / "wrong.json", _make_analysis("x1", "unknown"))
    # Symlink to c1 must not be double-counted by resolved-path dedupe.
    (flat / "c1_link.json").symlink_to(flat / "c1.json")

    out_profile = tmp_path / "p.json"
    out_gap = tmp_path / "g.json"
    out_md = tmp_path / "GAP.md"
    res = _run(
        "--corpus-dir", str(flat),
        "--own-dir", str(flat),
        "--out-profile", str(out_profile),
        "--out-gap-json", str(out_gap),
        "--out-md", str(out_md),
    )
    assert res.returncode == 0, res.stderr
    assert "WARNING" in res.stderr and "wrong.json" in res.stderr
    prof = json.loads(out_profile.read_text(encoding="utf-8"))
    assert prof["film_count"] == 1
    assert [f["id"] for f in prof["films"]] == ["c1"]
    gap = json.loads(out_gap.read_text(encoding="utf-8"))
    assert gap["corpus_films"] == 1
    assert gap["own_episodes"] == 1


def test_shot_count_zero_and_missing_size_keys_unmeasured(tmp_path: Path):
    corpus_dir = tmp_path / "corpus"
    own_dir = tmp_path / "own"
    row = _make_analysis("c0", "corpus", shot_count=0, ecu=5, mcu=1)
    row["size_mix"] = {"ECU/CU": 5}  # MCU/WS keys omitted entirely
    _write(corpus_dir / "c0.json", row)
    _write(own_dir / "o1.json", _make_analysis("o1", "own"))

    out_profile = tmp_path / "p.json"
    out_gap = tmp_path / "g.json"
    out_md = tmp_path / "GAP.md"
    res = _run(
        "--corpus-dir", str(corpus_dir),
        "--own-dir", str(own_dir),
        "--out-profile", str(out_profile),
        "--out-gap-json", str(out_gap),
        "--out-md", str(out_md),
    )
    assert res.returncode == 0, res.stderr
    prof = json.loads(out_profile.read_text(encoding="utf-8"))
    assert prof["metrics"]["cu_share"]["n"] == 0
    assert prof["metrics"]["cu_only_share"]["n"] == 0
    assert prof["metrics"]["mcu_share"]["n"] == 0
    gap = json.loads(out_gap.read_text(encoding="utf-8"))
    assert "cu_share" not in gap["gaps"]
    assert "cu_only_share" not in gap["gaps"]
    md = out_md.read_text(encoding="utf-8")
    assert "| cu_share | scale | unmeasured (n=0)" in md
    assert "| cu_only_share | scale | unmeasured (n=0)" in md


def test_dqp_marker_block_preserved_and_malformed_exits_2(tmp_path: Path):
    corpus_dir = tmp_path / "corpus"
    own_dir = tmp_path / "own"
    _write(corpus_dir / "c1.json", _make_analysis("c1", "corpus"))
    _write(own_dir / "o1.json", _make_analysis("o1", "own"))

    out_md = tmp_path / "GAP-REPORT.md"
    block = (
        "<!-- DES-67:DQP:BEGIN -->\n"
        "## DQP\nkept bytes\n"
        "<!-- DES-67:DQP:END -->"
    )
    out_md.write_text("# old DES-65 body\n\n" + block + "\n", encoding="utf-8")

    res = _run(
        "--corpus-dir", str(corpus_dir),
        "--own-dir", str(own_dir),
        "--out-profile", str(tmp_path / "p.json"),
        "--out-md", str(out_md),
    )
    assert res.returncode == 0, res.stderr
    text = out_md.read_text(encoding="utf-8")
    assert text.count("<!-- DES-67:DQP:BEGIN -->") == 1
    assert text.count("<!-- DES-67:DQP:END -->") == 1
    assert block in text
    assert text.startswith("# Gap report — own series vs awarded corpus")

    malformed = tmp_path / "MALFORMED.md"
    bad = block + "\n" + block + "\n"
    malformed.write_text(bad, encoding="utf-8")
    res2 = _run(
        "--corpus-dir", str(corpus_dir),
        "--own-dir", str(own_dir),
        "--out-profile", str(tmp_path / "p2.json"),
        "--out-md", str(malformed),
    )
    assert res2.returncode == 2
    assert malformed.read_text(encoding="utf-8") == bad
    assert not (tmp_path / "p2.json").exists()


def test_help_exits_zero():
    res = _run("--help")
    assert res.returncode == 0
    for flag in ("--corpus-dir", "--own-dir", "--out-profile", "--out-gap-json", "--out-md"):
        assert flag in res.stdout
