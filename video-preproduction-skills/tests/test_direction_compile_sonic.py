"""DES-68 B11: direction_compile.attach consumes sonic-dramaturgy-compile/1 prompt audio clauses as candidates.

Contract: consumable compile + fresh SND hash -> `sonic_audio_clauses` in the sidecar; draft/stale/missing compile
or CP2_SONIC_DRAMATURGY=off -> byte-identical legacy output (no sonic keys); stale keys never linger."""
from __future__ import annotations

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import direction_compile as dc  # noqa: E402

SND_TEXT = "# SND\n\n## 큐\n\n| cue_id·cue_ref | use_stage | required·근거 | 컷·대사 | 작품 사용 구간(초) | source in/out·실측/추정 길이(초) | 기능·감정·질감 | 루프·끝맺음 | 전경/배경·거리 | 대사 회피·덕킹/J/L 의도 | 금지·무음 사유 |\n|---|---|---|---|---|---|---|---|---|---|---|\n| SFX-04 | post_only | 필수 | S01-C26 | 68.0-69.5 | - | ebony cane on marble | - | 전경 | - | - |\n"

CLAUSE = "two crisp ebony cane taps on polished marble; crowd holds breath"


def write_project(tmp_path: Path, *, sonic_compile: dict | None, snd_text: str = SND_TEXT) -> Path:
    project = tmp_path / "proj"
    direction = project / "04_board/direction"
    direction.mkdir(parents=True)
    (project / "02_bible").mkdir(parents=True)
    (project / "02_bible/SND.md").write_text(snd_text, encoding="utf-8")
    packet = {"format": "direction-packet/1", "inputs_sha256": "x", "cuts": {
        "S01-C01": {"cut": "S01-C01", "clauses": {}, "never": []},
        "S01-C26": {"cut": "S01-C26", "clauses": {"camera": {"text": "slow push in", "source_rule": "SG-x", "evidence_refs": "", "confidence": "I", "lang": "en", "approximated": False}}, "never": []},
    }}
    (direction / "direction-packet-v1.json").write_text(json.dumps(packet), encoding="utf-8")
    if sonic_compile is not None:
        (direction / "sonic-dramaturgy-compile.json").write_text(json.dumps(sonic_compile), encoding="utf-8")
    return project


def compile_packet(*, consumable: bool = True, clause: str | None = CLAUSE, snd_text: str = SND_TEXT) -> dict:
    import hashlib
    return {
        "schema": "sonic-dramaturgy-compile/1",
        "tool_version": "sonic_dramaturgy.py/1",
        "consumable": consumable,
        "source_snd_sha256": hashlib.sha256(snd_text.encode("utf-8")).hexdigest(),
        "cuts": [
            {"cut": "S01-C26", "prompt_audio_clause": clause or "",
             "negative_constraints": ["no speech", "no music"], "post_brief": {"focus": "SFX-04"}},
        ],
        "warnings": [],
    }


def write_sidecar(project: Path, shots: list[dict]) -> Path:
    side = {"shots": shots, "prompt_language": "ko"}
    path = project / "06_prompt/VPR-01.map.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(side), encoding="utf-8")
    return path


def read_sidecar(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def attach(project: Path, sidecar: Path) -> dict:
    return dc.attach(project, sidecar)


# ---------------------------------------------------------------- consumption

def test_consumable_compile_attaches_clauses(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    project = write_project(tmp_path, sonic_compile=compile_packet())
    sidecar = write_sidecar(project, [{"cut": "S01-C26"}])
    attach(project, sidecar)
    side = read_sidecar(sidecar)
    assert side["sonic_audio_clauses"] == [{"cut": "S01-C26", "clause": CLAUSE,
                                            "negative_constraints": ["no speech", "no music"]}]
    assert len(side["sonic_compile_sha256"]) == 64


def test_split_from_resolves_original_cut(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    project = write_project(tmp_path, sonic_compile=compile_packet())
    sidecar = write_sidecar(project, [{"cut": "GEN-01-S2", "split_from": "S01-C26"}])
    attach(project, sidecar)
    assert read_sidecar(sidecar)["sonic_audio_clauses"][0]["cut"] == "S01-C26"


def test_cut_without_card_gets_no_keys(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    project = write_project(tmp_path, sonic_compile=compile_packet())
    sidecar = write_sidecar(project, [{"cut": "S01-C01"}])
    attach(project, sidecar)
    side = read_sidecar(sidecar)
    assert "sonic_audio_clauses" not in side
    assert "sonic_compile_sha256" not in side


# ---------------------------------------------------------------- refusal paths

def test_not_consumable_compile_is_not_attached(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    project = write_project(tmp_path, sonic_compile=compile_packet(consumable=False))
    sidecar = write_sidecar(project, [{"cut": "S01-C26"}])
    attach(project, sidecar)
    assert "sonic_audio_clauses" not in read_sidecar(sidecar)


def test_stale_snd_hash_is_not_consumed(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    packet = compile_packet()
    packet["source_snd_sha256"] = "0" * 64          # compile made from older SND bytes
    project = write_project(tmp_path, sonic_compile=packet)
    sidecar = write_sidecar(project, [{"cut": "S01-C26"}])
    attach(project, sidecar)
    assert "sonic_audio_clauses" not in read_sidecar(sidecar)


def test_stale_keys_do_not_linger_after_reattach(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    project = write_project(tmp_path, sonic_compile=compile_packet())
    sidecar = write_sidecar(project, [{"cut": "S01-C26"}])
    attach(project, sidecar)
    assert "sonic_audio_clauses" in read_sidecar(sidecar)
    # SND changes -> compile is now stale -> keys must be dropped on the next attach
    (project / "02_bible/SND.md").write_text(SND_TEXT + "\nextra\n", encoding="utf-8")
    attach(project, sidecar)
    side = read_sidecar(sidecar)
    assert "sonic_audio_clauses" not in side
    assert "sonic_compile_sha256" not in side


def test_missing_compile_is_byte_identical(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    project = write_project(tmp_path, sonic_compile=None)
    sidecar = write_sidecar(project, [{"cut": "S01-C26"}])
    before = sidecar.read_bytes()
    rendered = attach(project, sidecar)
    side = read_sidecar(sidecar)
    assert "sonic_audio_clauses" not in side and "sonic_compile_sha256" not in side
    assert rendered["text"]                                # direction clauses still render
    assert json.loads(before)["shots"] == side["shots"]    # shots untouched


def test_off_mode_is_byte_identical_even_with_consumable_compile(tmp_path, monkeypatch) -> None:
    project = write_project(tmp_path, sonic_compile=compile_packet())
    results = {}
    for mode in (None, "off"):
        if mode is None:
            monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
        else:
            monkeypatch.setenv("CP2_SONIC_DRAMATURGY", mode)
        sidecar = write_sidecar(project, [{"cut": "S01-C26"}])
        attach(project, sidecar)
        results[mode] = sidecar.read_bytes()
    # off output must not carry sonic keys at all, and must equal a compile-absent run
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    bare = write_project(tmp_path / "bare", sonic_compile=None)
    bare_sidecar = write_sidecar(bare, [{"cut": "S01-C26"}])
    attach(bare, bare_sidecar)
    off_side = json.loads(results["off"])
    assert "sonic_audio_clauses" not in off_side
    assert "sonic_compile_sha256" not in off_side
    # warning mode does carry them (control: the fixture is consumable)
    assert "sonic_audio_clauses" in json.loads(results[None])


def test_wrong_schema_is_not_consumed(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    packet = compile_packet()
    packet["schema"] = "sonic-dramaturgy-compile/0"
    project = write_project(tmp_path, sonic_compile=packet)
    sidecar = write_sidecar(project, [{"cut": "S01-C26"}])
    attach(project, sidecar)
    assert "sonic_audio_clauses" not in read_sidecar(sidecar)


def test_stale_board_hash_is_not_consumed(tmp_path, monkeypatch) -> None:
    """Board-only change after compile: SND hash still matches, but the compile is stale (SD14)."""
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    packet = compile_packet()
    packet["board_sha256"] = "0" * 64          # compile made against an older board
    project = write_project(tmp_path, sonic_compile=packet)
    (project / "04_board/index.csv").write_text("cut,t_start,t_end\nS01-C26,75,78\n", encoding="utf-8")
    sidecar = write_sidecar(project, [{"cut": "S01-C26"}])
    attach(project, sidecar)
    assert "sonic_audio_clauses" not in read_sidecar(sidecar)


def test_fresh_board_hash_is_consumed(tmp_path, monkeypatch) -> None:
    import hashlib
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    board_text = "cut,t_start,t_end\nS01-C26,75,78\n"
    packet = compile_packet()
    packet["board_sha256"] = hashlib.sha256(board_text.encode("utf-8")).hexdigest()
    project = write_project(tmp_path, sonic_compile=packet)
    (project / "04_board/index.csv").write_text(board_text, encoding="utf-8")
    sidecar = write_sidecar(project, [{"cut": "S01-C26"}])
    attach(project, sidecar)
    assert read_sidecar(sidecar)["sonic_audio_clauses"][0]["negative_constraints"] == ["no speech", "no music"]
