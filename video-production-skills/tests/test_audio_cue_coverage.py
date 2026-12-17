"""audio_cue_coverage: every required SND cue must be placed in the final mix (or have a stated reason)."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import audio_cue_coverage as acc  # noqa: E402

SR = 16000
RNG = np.random.default_rng(11)

SND = """# SND

## 큐

| cue_id·cue_ref | use_stage | required·근거 | 컷·대사 | 작품 사용 구간(초) |
|---|---|---|---|---|
| VOC-01 | design_only | 필수 · 기사 D001 | C05 | 9.7–12.0 |
| AMB-01 | design_only | 필수 · 밤 정원 | C01–C07 | 0.0–15.0 |
| SFX-01 | design_only | 필수 · 소리 훅 | C01 | 0.0–3.0 |
| SFX-03 | design_only | 선택 · 긴장 | C02 | 3.0–5.0 |
| MUS-01 | post_only | 필수 · 후반 | 전체 | — |
"""


def _write_wav(path: Path, x: np.ndarray) -> None:
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def _noise(dur: float, amp: float) -> np.ndarray:
    return amp * RNG.standard_normal(int(SR * dur))


def _project(tmp_path: Path, *, put_sfx: bool = True) -> tuple[Path, Path, Path, dict]:
    (tmp_path / "stems").mkdir()
    sfx = _noise(1.2, 0.2)
    voc = np.sin(2 * np.pi * 180 * np.arange(int(SR * 1.5)) / SR) * np.hanning(int(SR * 1.5)) * 0.3
    _write_wav(tmp_path / "stems/sfx01.wav", sfx)
    _write_wav(tmp_path / "stems/voc01.wav", voc)
    mix = _noise(15.0, 0.02)
    if put_sfx:
        mix[int(1.0 * SR):int(1.0 * SR) + len(sfx)] += sfx * 0.6
    mix[int(10.0 * SR):int(10.0 * SR) + len(voc)] += voc
    media = tmp_path / "mix.wav"
    _write_wav(media, mix)
    snd = tmp_path / "SND.md"
    snd.write_text(SND, encoding="utf-8")
    placement = {
        "VOC-01": {"placed_at": [10.0, 11.5], "stems": [{"path": "stems/voc01.wav", "at": 10.0}]},
        "AMB-01": {"placed_at": [0.0, 15.0]},
        "SFX-01": {"placed_at": [1.0, 2.2], "stems": [{"path": "stems/sfx01.wav", "at": 1.0}]},
    }
    return media, snd, tmp_path / "cue-placement.json", placement


def _run(tmp_path: Path, placement: dict, media: Path, snd: Path) -> dict:
    path = tmp_path / "cue-placement.json"
    path.write_text(json.dumps(placement), encoding="utf-8")
    return acc.check(snd, path, media)


def _codes(result: dict) -> set[str]:
    return {f["code"] for f in result["findings"]}


def test_required_cues_are_read_from_snd_and_mus_is_excluded() -> None:
    cues = acc.required_cues(SND)
    assert cues == ["VOC-01", "AMB-01", "SFX-01"]


def test_all_placed_with_stem_evidence_passes_except_stemless_amb(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    result = _run(tmp_path, placement, media, snd)
    assert result["verdict"] in {"PASS", "UNVERIFIED"}
    assert not [f for f in result["findings"] if f["severity"] == "error"]
    assert result["cues"]["SFX-01"]["status"] == "stem_found"
    assert result["cues"]["VOC-01"]["status"] == "stem_found"
    assert result["cues"]["AMB-01"]["status"] == "level_only"  # no stem: bed is present but unproven


def test_missing_placement_entry_is_cc1(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    del placement["SFX-01"]
    result = _run(tmp_path, placement, media, snd)
    assert "CC1" in _codes(result) and result["verdict"] == "FAIL"


def test_absent_without_reason_is_cc2_and_with_reason_is_accepted(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    placement["SFX-01"] = {"absent_reason": ""}
    assert "CC2" in _codes(_run(tmp_path, placement, media, snd))
    placement["SFX-01"] = {"absent_reason": "의도된 무음: 감독 판정 RUL-05"}
    result = _run(tmp_path, placement, media, snd)
    assert "CC2" not in _codes(result) and result["cues"]["SFX-01"]["status"] == "absent_with_reason"


def test_span_outside_mix_is_cc4(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    placement["SFX-01"] = {"placed_at": [14.5, 16.0]}
    assert "CC4" in _codes(_run(tmp_path, placement, media, snd))
    placement["SFX-01"] = {"placed_at": [3.0, 2.0]}
    assert "CC4" in _codes(_run(tmp_path, placement, media, snd))


def test_stem_declared_but_not_in_mix_is_cc6(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path, put_sfx=False)
    result = _run(tmp_path, placement, media, snd)
    assert "CC6" in _codes(result) and result["verdict"] == "FAIL"
    assert result["cues"]["SFX-01"]["status"] == "stem_not_found"


def test_placement_only_without_stems_is_unverified_exit_3(tmp_path: Path) -> None:
    media, snd, path, placement = _project(tmp_path)
    for cue in placement.values():
        cue.pop("stems", None)
    path.write_text(json.dumps(placement), encoding="utf-8")
    assert acc.main(["--snd", str(snd), "--placement", str(path), "--media", str(media)]) == 3


def test_long_bed_stem_is_matched_in_chunks(tmp_path: Path) -> None:
    bed = _noise(15.0, 0.03)
    _write_wav(tmp_path / "bed.wav", bed)
    sfx_free = _noise(15.0, 0.005)
    media = tmp_path / "mix2.wav"
    _write_wav(media, bed + sfx_free)
    snd = tmp_path / "SND.md"
    snd.write_text("| AMB-01 | design_only | 필수 · 밤 | C01 | 0.0–15.0 |\n", encoding="utf-8")
    (tmp_path / "cue-placement.json").write_text(json.dumps({"AMB-01": {"placed_at": [0, 15], "stems": [{"path": "bed.wav", "at": 0.0}]}}), encoding="utf-8")
    assert acc.check(snd, tmp_path / "cue-placement.json", media)["cues"]["AMB-01"]["status"] == "stem_found"
    _write_wav(media, sfx_free)  # bed missing from the mix
    assert acc.check(snd, tmp_path / "cue-placement.json", media)["cues"]["AMB-01"]["status"] == "stem_not_found"


def test_optional_cue_placement_is_not_flagged(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    placement["SFX-03"] = {"placed_at": [3.0, 5.0]}
    assert "CC5" not in _codes(_run(tmp_path, placement, media, snd))


def test_unknown_cue_in_placement_is_cc5_warning(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    placement["SFX-99"] = {"placed_at": [1.0, 2.0]}
    result = _run(tmp_path, placement, media, snd)
    assert any(f["code"] == "CC5" and f["severity"] == "warning" for f in result["findings"])


def test_cli_exit_codes_and_json(tmp_path: Path, capsys) -> None:
    media, snd, path, placement = _project(tmp_path)
    path.write_text(json.dumps(placement), encoding="utf-8")
    code = acc.main(["--snd", str(snd), "--placement", str(path), "--media", str(media), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code in (0, 3) and "cues" in out
    del placement["SFX-01"]
    path.write_text(json.dumps(placement), encoding="utf-8")
    assert acc.main(["--snd", str(snd), "--placement", str(path), "--media", str(media)]) == 1
    assert acc.main(["--snd", str(tmp_path / "none.md"), "--placement", str(path), "--media", str(media)]) == 2


def test_required_column_decides_not_the_whole_row() -> None:
    table = """| cue | stage | required·근거 | 비고 |
|---|---|---|---|
| SFX-01 | design_only | required=true · hook | 필수 무음 아님 |
| SFX-02 | design_only | required=false | 필수 |
| SFX-03 | design_only | 필수 아님 · 장식 | |
| **SFX-04** | design_only | 필수 · 접촉 | |
| `AMB-01@v2` | design_only | required · 밤 | |
| VOC-01 | design_only | 선택 | 필수 |
"""
    assert acc.required_cues(table) == ["SFX-01", "SFX-04", "AMB-01"]


def test_zero_readable_required_cues_is_an_input_error_not_a_pass(tmp_path: Path) -> None:
    media, _, path, placement = _project(tmp_path)
    snd = tmp_path / "SND_unreadable.md"
    snd.write_text("| SFX-01@v1 | design_only | TBD | C01 | 0-3 |\n", encoding="utf-8")
    path.write_text(json.dumps(placement), encoding="utf-8")
    assert acc.main(["--snd", str(snd), "--placement", str(path), "--media", str(media)]) == 2


def test_second_span_without_its_own_stem_stays_unverified(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    placement["SFX-01"] = {"placed_at": [[1.0, 2.2], [12.0, 13.0]], "stems": [{"path": "stems/sfx01.wav", "at": 1.0}]}
    result = _run(tmp_path, placement, media, snd)
    assert result["cues"]["SFX-01"]["status"] == "partly_unverified"
    assert any(f["code"] == "CC3" and "12.0-13.0" in f["message"] for f in result["findings"])
    assert result["verdict"] == "UNVERIFIED"


def test_stem_outside_every_span_is_cc4(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    placement["SFX-01"] = {"placed_at": [1.0, 2.2], "stems": [{"path": "stems/sfx01.wav", "at": 8.0}]}
    assert "CC4" in _codes(_run(tmp_path, placement, media, snd))


def test_detection_waiver_downgrades_cc6_to_unverified_and_is_echoed(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path, put_sfx=False)
    placement["SFX-01"]["detection_waiver"] = "버스 압축으로 상관이 낮음, 2026-12-06 청취 확인"
    result = _run(tmp_path, placement, media, snd)
    assert "CC6" not in _codes(result)
    assert result["cues"]["SFX-01"]["status"] == "stem_not_found_waived"
    assert any("청취 확인" in f["message"] for f in result["findings"] if f["code"] == "CC3")


def test_stem_longer_than_the_rest_of_the_mix_is_compared_on_the_part_that_fits(tmp_path: Path) -> None:
    (tmp_path / "stems").mkdir()
    long_stem = _noise(3.0, 0.2)
    _write_wav(tmp_path / "stems/long.wav", long_stem)
    mix = _noise(15.0, 0.02)
    mix[int(13.5 * SR):] += long_stem[: len(mix) - int(13.5 * SR)] * 0.6
    media = tmp_path / "mix3.wav"
    _write_wav(media, mix)
    snd = tmp_path / "SND.md"
    snd.write_text("| SFX-01 | design_only | 필수 · x | C01 | 13.5–15 |\n", encoding="utf-8")
    placement = {"SFX-01": {"placed_at": [13.5, 15.0], "stems": [{"path": "stems/long.wav", "at": 13.5}]}}
    assert _run(tmp_path, placement, media, snd)["cues"]["SFX-01"]["status"] == "stem_found"


def test_malformed_stems_and_missing_ffmpeg_are_clean_exits(tmp_path: Path, monkeypatch) -> None:
    media, snd, path, placement = _project(tmp_path)
    placement["SFX-01"] = {"placed_at": [1.0, 2.2], "stems": "stems/sfx01.wav"}
    path.write_text(json.dumps(placement), encoding="utf-8")
    assert acc.main(["--snd", str(snd), "--placement", str(path), "--media", str(media)]) == 1   # CC4, not a traceback
    import check_voice_consistency as cvc
    monkeypatch.setattr(cvc.shutil, "which", lambda _name: None)
    clip = tmp_path / "x.mp4"
    clip.write_bytes(b"not a real mp4")
    assert acc.main(["--snd", str(snd), "--placement", str(path), "--media", str(clip)]) == 3


def test_required_row_with_an_unreadable_cue_id_is_an_input_error(tmp_path: Path) -> None:
    """A row the author marked required must not vanish from the required set because its id does not parse:
    that is the same silent coverage loss the gate exists to catch."""
    snd = tmp_path / "SND.md"
    snd.write_text(
        "| cue_id | use_stage | required·근거 |\n|---|---|---|\n"
        "| SFX-01 | design_only | 필수 · hook |\n"
        "| SFX-05 유리 | design_only | 필수 · glass |\n"
        "| MUS-01 | post_only | 필수 · score |\n", encoding="utf-8")
    placement = tmp_path / "p.json"
    placement.write_text("{}", encoding="utf-8")
    media = tmp_path / "m.wav"
    _write_wav(media, np.zeros(SR, dtype=np.float64))
    assert acc.main(["--snd", str(snd), "--placement", str(placement), "--media", str(media)]) == 2
    # MUS is post_only and never in scope: a required MUS row must not trip the check.
    snd.write_text(
        "| cue_id | use_stage | required·근거 |\n|---|---|---|\n"
        "| SFX-01 | design_only | 필수 · hook |\n"
        "| MUS-01 | post_only | 필수 · score |\n", encoding="utf-8")
    assert acc.main(["--snd", str(snd), "--placement", str(placement), "--media", str(media)]) in (0, 1, 3)


LEGACY_SND = """# SND

| 큐ID | 종류 | 구간·컷 | 용도·연출 | 경로/상태 |
|---|---|---|---|---|
| AMB-01 | AMB | S01 전체 | 볼룸 웅성임 | 확보 |
| SFX-01 | SFX | S01-C01 | 유리잔 깨짐 | 확보 |
| MUS-01 | MUS | 전체 | 긴장 스코어 | post_only |
"""


def test_legacy_five_column_snd_is_read_with_sd15(tmp_path: Path) -> None:
    """DES-68 B10: the EP09-style legacy table no longer stops the run; every listed AMB/SFX/VOC cue is
    treated as required-by-design (the legacy table has no required column) and SD15 stays as a warning."""
    media, snd, _, placement = _project(tmp_path)
    snd.write_text(LEGACY_SND, encoding="utf-8")
    result = _run(tmp_path, placement, media, snd)
    assert "SD15" in _codes(result)
    assert result["verdict"] != "FAIL" or not [f for f in result["findings"] if f["severity"] == "error" and f["code"] != "SD15"]
    assert set(result["required"]) == {"AMB-01", "SFX-01"}  # MUS is post_only and out of scope even in legacy
    assert result["cues"]["SFX-01"]["status"] == "stem_found"


def test_legacy_missing_placement_is_still_cc1(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    snd.write_text(LEGACY_SND, encoding="utf-8")
    del placement["SFX-01"]
    result = _run(tmp_path, placement, media, snd)
    assert "CC1" in _codes(result) and result["verdict"] == "FAIL"


def test_canonical_tables_do_not_emit_sd15(tmp_path: Path) -> None:
    media, snd, _, placement = _project(tmp_path)
    result = _run(tmp_path, placement, media, snd)
    assert "SD15" not in _codes(result)
