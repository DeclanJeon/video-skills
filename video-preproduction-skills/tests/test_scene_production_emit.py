"""DES-94 production sidecar emission from scene compiler IR."""
import csv
import json
from datetime import date
from hashlib import sha256
from pathlib import Path

import pytest

import scene_prompt_compile as spc
from prompt_lint import covers
from refplan_check import check_refplan
from scene_production_emit import build_refplan, build_sidecar, write_fixed_baseline
from scene_qa_vpr import render_qa_vpr
from scene_reference_ir import build_reference_ir

FIELDS = ["cut", "t_start", "t_end", "scene", "gen", "location", "characters_visible", "wardrobe", "props",
          "ambience", "panels", "dialogue", "dialogue_text", "speakers_onscreen", "speakers_offscreen"]


def _sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _version(path: str, digest: str, *, status="current", version=1):
    return {"version": version, "path": path, "sha256": digest, "consumes": [], "status": status}


def _write_ledger(root: Path, artifacts: dict) -> None:
    (root / "ledger.json").write_text(json.dumps({"schema_version": 1, "artifacts": artifacts}, ensure_ascii=False), encoding="utf-8")


def _register_file(artifacts: dict, root: Path, artifact: str, rel: str) -> None:
    path = root / rel
    artifacts[artifact] = [_version(rel, _sha(path))]


def _reference_ir() -> list[dict]:
    return [{
        "artifact": "REF-CHR-01-canon", "asset": "REF-CHR-01-canon@v1", "path": "05_sheet/REF/REF-CHR-01-canon.png",
        "sha256": "0" * 64, "kind": "image", "role": "identity_ref", "label": "서연",
        "imports": ["identity", "face", "material"], "excludes": ["costume", "pose", "background", "text"],
        "design": "CHR-01@v1#anchor", "subject": "CHR-01", "slot_index": 1,
    }]


def _clip() -> dict:
    return {
        "id": "VPR-01", "gen": "GEN-01", "model": "seedance_2_6_flash", "target_model": "seedance_2_6_flash",
        "prompt_card": "seedance_2_6_flash", "host": "newtake", "duration_s": 3.0, "t0": 0.0,
        "aspect": "16:9", "look": "실사 영화 톤", "space": "네온 골목", "end": "벽 앞 정지", "ban": "미소",
        "cast": [("CHR-01", "서연", "17세 여고생.")], "locks": [],
        "cuts": ["S01-C01", "S01-C02"],
        "shots": [],
    }


def _unit() -> dict:
    rows = [
        {"cut": "S01-C01", "t_start": 0.0, "t_end": 1.5, "characters_visible": "CHR-01@v1",
         "dialogue_text": json.dumps({"D001": "가자."}, ensure_ascii=False)},
        {"cut": "S01-C02", "t_start": 1.5, "t_end": 3.0, "characters_visible": "CHR-01@v1", "dialogue_text": ""},
    ]
    return {"unit_id": "GEN-01", "kind": "normal", "gen": "GEN-01", "cuts": rows, "previs_usage": None}


def _screenplay_project(root: Path) -> dict:
    (root / "01_story").mkdir(parents=True, exist_ok=True)
    scr = root / "01_story/SCR.md"
    scr.write_text("- D001: 가자.\n", encoding="utf-8")
    artifacts: dict = {}
    _register_file(artifacts, root, "SCR", "01_story/SCR.md")
    _write_ledger(root, artifacts)
    return artifacts


def _qa_vpr(clip: dict, reference_ir: list[dict], dialogue: dict) -> tuple[str, dict]:
    prompt, meta = render_qa_vpr(clip, reference_ir, [], dialogue)
    meta = {**meta, "dialogue": dialogue}
    return prompt, meta


def test_sidecar_has_production_keys_and_exact_zero_to_duration_coverage(tmp_path):
    artifacts = _screenplay_project(tmp_path)
    clip = _clip()
    dialogue = {"D001": {"speaker": "서연", "speaker_id": "CHR-01", "onscreen": True}}
    qa_vpr = _qa_vpr(clip, _reference_ir(), dialogue)

    side = build_sidecar(tmp_path, clip, _reference_ir(), qa_vpr, _unit())

    required = {
        "block_markers", "shots", "references", "voice_references", "audio_path", "generation_mode",
        "target_model", "target_host", "prompt_card", "duration_s", "global_offset_s", "fixed_block_hash",
    }
    assert required <= set(side)
    assert side["id"] == "VPR-01" and side["gen"] == "GEN-01"
    assert side["target_model"] == "seedance_2_6_flash"
    assert side["target_host"] == "newtake"
    assert side["prompt_card"] == "seedance_2_6_flash"
    assert side["generation_mode"] == "r2v"
    assert side["audio_path"] == "native"
    assert side["voice_references"] == {}
    assert side["screenplay"] == "SCR@v1"
    assert side["fixed_block_hash"] == qa_vpr[1]["fixed_block_hash"]
    assert covers(side["shots"], 0, side["duration_s"])
    assert [s["t"] for s in side["shots"]] == [[0.0, 1.5], [1.5, 3.0]]
    first = side["shots"][0]
    assert first["segments"][0]["dialogue"] == ["D001"]
    assert first["segments"][0]["speaker"] == "CHR-01"
    assert first["segments"][0]["speakers"] == ["CHR-01"]
    assert first["segments"][0]["onscreen"] is True
    assert side["labels"]["CHR-01"] == "서연"
    ref = side["references"][0]
    assert ref["ref"] == "REF-CHR-01-canon@v1"
    assert ref["asset"] == "REF-CHR-01-canon@v1"
    assert ref["role"] == "identity_ref"
    assert ref["imports"] == ["identity", "face", "material"]
    assert ref["excludes"] == ["costume", "pose", "background", "text"]
    assert ref["slot_index"] == 1


def test_every_dialogue_speaker_in_a_multi_line_cut_is_labelled(tmp_path):
    _screenplay_project(tmp_path)
    unit = _unit()
    unit["cuts"][0]["dialogue_text"] = json.dumps({"D001": "가자.", "D002": "알겠어."}, ensure_ascii=False)
    dialogue = {
        "D001": {"speaker": "서연", "speaker_id": "CHR-01", "onscreen": True},
        "D002": {"speaker": "만복", "speaker_id": "CHR-02", "onscreen": False},
    }
    qa_vpr = _qa_vpr(_clip(), _reference_ir(), dialogue)

    side = build_sidecar(tmp_path, _clip(), _reference_ir(), qa_vpr, unit)

    segment = side["shots"][0]["segments"][0]
    assert segment["dialogue"] == ["D001", "D002"]
    assert segment["speakers"] == ["CHR-01", "CHR-02"]
    assert side["labels"]["CHR-01"] == "서연"
    assert side["labels"]["CHR-02"] == "만복"


def test_sidecar_extends_final_board_cut_to_cover_requested_model_duration(tmp_path):
    _screenplay_project(tmp_path)
    clip = {**_clip(), "duration_s": 4.0}
    unit = _unit()
    unit["cuts"][1]["t_end"] = 3.5
    qa_vpr = _qa_vpr(clip, _reference_ir(), {})

    side = build_sidecar(tmp_path, clip, _reference_ir(), qa_vpr, unit)

    assert [s["t"] for s in side["shots"]] == [[0.0, 1.5], [1.5, 4.0]]
    assert covers(side["shots"], 0, 4.0)
    assert all(covers(s["segments"], *s["t"]) for s in side["shots"])


def test_dialogue_requires_a_ledger_current_screenplay_pin(tmp_path):
    (tmp_path / "ledger.json").write_text('{"schema_version":1,"artifacts":{}}', encoding="utf-8")
    qa_vpr = _qa_vpr(_clip(), _reference_ir(), {"D001": {"speaker": "서연", "speaker_id": "CHR-01", "onscreen": True}})

    with pytest.raises(ValueError, match="SCR"):
        build_sidecar(tmp_path, _clip(), _reference_ir(), qa_vpr, _unit())


def test_model_facts_are_loaded_only_from_real_project_file(tmp_path):
    _screenplay_project(tmp_path)
    facts = {
        "max_duration_s": {"value": 30, "status": "verified", "source": "test", "verified_at": "2026-12-24"},
        "aspects": {"value": ["16:9"], "status": "verified", "source": "test", "verified_at": "2026-12-24"},
    }
    (tmp_path / "model-facts").mkdir()
    (tmp_path / "model-facts/seedance_2_6_flash.json").write_text(json.dumps({"model": "seedance_2_6_flash", "facts": facts}), encoding="utf-8")
    qa_vpr = _qa_vpr(_clip(), _reference_ir(), {})

    side = build_sidecar(tmp_path, _clip(), _reference_ir(), qa_vpr, _unit())

    assert side["model_facts"] == facts
    absent = build_sidecar(tmp_path, {**_clip(), "model": "other_model", "target_model": "other_model"}, _reference_ir(), qa_vpr, _unit())
    assert "model_facts" not in absent


def test_fixed_baseline_is_written_but_registration_is_left_to_the_user(tmp_path):
    fixed = {"B1": "0" * 64, "B3": "1" * 64, "B4": "2" * 64, "B6": "3" * 64, "B7": "4" * 64}

    path, action = write_fixed_baseline(tmp_path, fixed)

    assert path == tmp_path / "06_prompt/GEN-01.json"
    written = json.loads(path.read_text(encoding="utf-8"))
    assert written == {"gen": "GEN-01", "fixed_block_hash": fixed}
    assert not json.loads((tmp_path / "ledger.json").read_text(encoding="utf-8"))["artifacts"].get("GEN-01") if (tmp_path / "ledger.json").exists() else True
    assert "register" in action and "GEN-01" in action and "06_prompt/GEN-01.json" in action


def _compiler_project(tmp_path: Path) -> Path:
    for d in ("01_story", "02_bible", "04_board", "05_sheet/REF", "05_sheet/IMG", "06_prompt"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    timing = [{"ids": ["D001"], "start": 0.5, "end": 2.5, "text": "가자."}]
    (tmp_path / "01_story/SCR.md").write_text(
        "- D001: 가자.\n  meta: 서연 | 빠름 | 단호 | 0.2s | ON\n\n```speech-timing\n"
        + json.dumps(timing, ensure_ascii=False) + "\n```\n", encoding="utf-8")
    (tmp_path / "02_bible/CHR-01.md").write_text("# CHR-01 — 서연 (Seoyeon)\n\n## anchor\n17세 여고생.\n", encoding="utf-8")
    (tmp_path / "02_bible/LOC-02.md").write_text("# LOC-02 — 네온 골목\n\n## anchor\n젖은 골목.\n", encoding="utf-8")
    for name in ("REF-CHR-01-canon", "REF-LOC-02-alley"):
        (tmp_path / f"05_sheet/REF/{name}.png").write_bytes(name.encode())
    for name in ("S01-C01-P1", "S01-C02-P1"):
        (tmp_path / f"05_sheet/IMG/{name}.png").write_bytes(name.encode())
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        base = {"scene": "S01", "gen": "GEN-01@v1", "location": "LOC-02@v1", "characters_visible": "CHR-01@v1"}
        w.writerow({**base, "cut": "S01-C01", "t_start": 0, "t_end": 3, "panels": "S01-C01-P1", "dialogue": "D001",
                    "dialogue_text": json.dumps({"D001": "가자."}, ensure_ascii=False), "speakers_onscreen": "CHR-01@v1"})
        w.writerow({**base, "cut": "S01-C02", "t_start": 3, "t_end": 3.5, "panels": "S01-C02-P1"})
    cut = {"camera": "MCU 35mm push-in", "action": "서연이 벽을 짚는다", "performance": "이를 악문다", "sfx": "벽 긁힘"}
    (tmp_path / "06_prompt/scene-direction.json").write_text(json.dumps({
        "model": "seedance-2.6-flash", "host": "newtake",
        "cuts": {c: cut for c in ("S01-C01", "S01-C02")},
        "gens": {"GEN-01": {"handoff": "첫 장면", "space": "네온 골목", "end": "벽 앞 정지", "ban": "미소"}},
    }, ensure_ascii=False), encoding="utf-8")
    artifacts: dict = {}
    for artifact, rel in (
        ("SCR", "01_story/SCR.md"), ("CHR-01", "02_bible/CHR-01.md"), ("LOC-02", "02_bible/LOC-02.md"),
        ("REF-CHR-01-canon", "05_sheet/REF/REF-CHR-01-canon.png"),
        ("REF-LOC-02-alley", "05_sheet/REF/REF-LOC-02-alley.png"),
        ("REF-S01-C01-P1", "05_sheet/IMG/S01-C01-P1.png"),
        ("REF-S01-C02-P1", "05_sheet/IMG/S01-C02-P1.png"),
    ):
        _register_file(artifacts, tmp_path, artifact, rel)
    _write_ledger(tmp_path, artifacts)
    return tmp_path


def test_compiler_writes_production_sidecar_and_reports_baseline_registration(tmp_path):
    root = _compiler_project(tmp_path)

    res = spc.compile_project(root)

    assert res["errors"] == []
    side = json.loads((root / "06_prompt/VPR-01.map.json").read_text(encoding="utf-8"))
    assert {"shots", "references", "voice_references", "audio_path", "generation_mode", "target_model",
            "target_host", "prompt_card", "fixed_block_hash", "screenplay"} <= set(side)
    assert side["target_model"] == "seedance_2_6_flash"
    assert side["target_host"] == "newtake"
    assert side["prompt_card"] == "seedance_2_6_flash"
    assert side["screenplay"] == "SCR@v1"
    assert side["duration_s"] == 4
    assert [s["t"] for s in side["shots"]] == [[0.0, 3.0], [3.0, 4.0]]
    assert covers(side["shots"], 0, side["duration_s"])
    assert side["shots"][0]["segments"][0]["dialogue"] == ["D001"]
    assert side["shots"][0]["segments"][0]["speaker"] == "CHR-01"
    assert side["shots"][0]["segments"][0]["onscreen"] is True
    assert "[B1]" in (root / "06_prompt/VPR-01.md").read_text(encoding="utf-8")
    assert (root / "06_prompt/GEN-01.json").is_file()
    assert any("GEN-01" in w and "register" in w for w in res["warnings"])


def _refplan_project(root: Path) -> None:
    for d in ("01_story", "02_bible", "04_board", "05_sheet/REF", "05_sheet/IMG", "06_prompt", "model-facts"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "01_story/SCR.md").write_text("- D001: 가자.\n", encoding="utf-8")
    (root / "02_bible/CHR-01.md").write_text("# CHR-01 — 서연\n\n## anchor\n17세 여고생.\n", encoding="utf-8")
    (root / "02_bible/WRD-01b.md").write_text("# WRD-01b\n\n## prompt\n연회색 후드집업.\n", encoding="utf-8")
    (root / "02_bible/LOC-02.md").write_text("# LOC-02 — 골목\n\n## anchor\n젖은 골목.\n", encoding="utf-8")
    (root / "05_sheet/SHT-01.md").write_text("# SHT-01\n", encoding="utf-8")
    for artifact in ("REF-CHR-01-rights", "REF-LOC-02-rights", "REF-SHT-01-rights"):
        (root / f"05_sheet/REF/{artifact}.md").write_text("# rights\nproject consent record\n", encoding="utf-8")
    files = {
        "REF-CHR-01-canon": b"character canon",
        "REF-LOC-02-alley": b"location alley",
    }
    for name, data in files.items():
        (root / f"05_sheet/REF/{name}.png").write_bytes(data)
    for name in ("S01-C01-P1", "S01-C02-P1"):
        (root / f"05_sheet/IMG/{name}.png").write_bytes(f"panel {name}".encode())
    artifacts: dict = {}
    for artifact, rel in (
        ("SCR", "01_story/SCR.md"), ("CHR-01", "02_bible/CHR-01.md"), ("WRD-01b", "02_bible/WRD-01b.md"),
        ("LOC-02", "02_bible/LOC-02.md"), ("SHT-01", "05_sheet/SHT-01.md"),
        ("REF-CHR-01-rights", "05_sheet/REF/REF-CHR-01-rights.md"),
        ("REF-LOC-02-rights", "05_sheet/REF/REF-LOC-02-rights.md"),
        ("REF-SHT-01-rights", "05_sheet/REF/REF-SHT-01-rights.md"),
        ("REF-CHR-01-canon", "05_sheet/REF/REF-CHR-01-canon.png"),
        ("REF-LOC-02-alley", "05_sheet/REF/REF-LOC-02-alley.png"),
        ("REF-S01-C01-P1", "05_sheet/IMG/S01-C01-P1.png"),
        ("REF-S01-C02-P1", "05_sheet/IMG/S01-C02-P1.png"),
    ):
        _register_file(artifacts, root, artifact, rel)
    _write_ledger(root, artifacts)
    verified = lambda value: {"value": value, "status": "verified", "source": "fixture", "verified_at": date.today().isoformat()}
    facts = {"mode_reference_caps": verified({"r2v": {"images": 8, "videos": 1, "audio": 1}})}
    (root / "model-facts/seedance_2_6_flash.json").write_text(
        json.dumps({"model": "seedance_2_6_flash", "facts": facts}), encoding="utf-8")


def _refplan_rows() -> list[dict]:
    base = {
        "scene": "S01", "gen": "GEN-01@v1", "sheet": "SHT-01@v1", "location": "LOC-02@v1",
        "characters_visible": "CHR-01@v1", "wardrobe": "WRD-01b@v1",
        "lighting": "LGT-01", "ambience": "AMB-01", "sfx": "SFX-01", "music": "MUS-01",
    }
    return [
        {**base, "cut": "S01-C01", "t_start": 0.0, "t_end": 1.5, "panels": "S01-C01-P1", "props": "PRP-01",
         "dialogue_text": json.dumps({"D001": "가자."}, ensure_ascii=False)},
        {**base, "cut": "S01-C02", "t_start": 1.5, "t_end": 3.0, "panels": "S01-C02-P1", "dialogue_text": ""},
    ]


def _refplan_clip(*, panels=("S01-C01-P1", "S01-C02-P1")) -> dict:
    refs = [
        {"path": "05_sheet/REF/REF-CHR-01-canon.png", "id": "CHR-01"},
        {"path": "05_sheet/REF/REF-LOC-02-alley.png", "id": "LOC-02"},
    ] + [{"path": f"05_sheet/IMG/{panel}.png", "id": panel} for panel in panels]
    return {
        **_clip(), "refs": refs,
        "cast": [("CHR-01", "서연", "17세 여고생.")],
        "locks": ["- 의상: 연회색 후드집업."],
    }


def _refplan_fixture(root: Path, *, panels=("S01-C01-P1", "S01-C02-P1")) -> tuple[dict, list[dict], list[dict], dict, tuple[str, dict], dict]:
    _refplan_project(root)
    rows = _refplan_rows()
    clip = _refplan_clip(panels=panels)
    reference_ir, ir_warnings, ir_errors = build_reference_ir(root, clip, rows)
    assert ir_errors == []
    assert isinstance(ir_warnings, list)
    dialogue = {"D001": {"speaker": "서연", "speaker_id": "CHR-01", "onscreen": True}}
    qa_vpr = _qa_vpr(clip, reference_ir, dialogue)
    unit = {"unit_id": "GEN-01", "kind": "normal", "gen": "GEN-01", "cuts": rows, "previs_usage": None}
    sidecar = build_sidecar(root, clip, reference_ir, qa_vpr, unit)
    return clip, rows, reference_ir, unit, qa_vpr, sidecar


def test_refplan_passes_real_checker_with_exact_sidecar_references(tmp_path):
    _clip_data, rows, reference_ir, _unit_data, qa_vpr, sidecar = _refplan_fixture(tmp_path)

    plan = build_refplan(tmp_path, _clip_data, reference_ir, rows, sidecar)
    findings = check_refplan(plan, sidecar, rows, project=tmp_path, prompt=qa_vpr[0])

    assert findings == []
    assert plan["schema"] == "refplan-v1"
    assert plan["gen"] == "GEN-01"
    assert plan["vpr"] == "VPR-01@v1"
    assert plan["model"] == "seedance_2_6_flash"
    assert plan["mode"] == "r2v"
    assert plan["slot_budget"] == {"images": 4, "videos": 0, "audio": 0}
    reference_elements = [e for e in plan["elements"] if e["delivery"] == "reference"]
    assert [e["slot_index"] for e in reference_elements] == [1, 2, 3, 4]
    assert len(plan["uploads"]) == 4
    assert {(u["kind"], u["slot_index"]) for u in plan["uploads"]} == {("image", n) for n in range(1, 5)}


def test_every_board_material_has_exactly_one_delivery_decision(tmp_path):
    _clip_data, rows, reference_ir, _unit_data, _qa_vpr, sidecar = _refplan_fixture(tmp_path)

    plan = build_refplan(tmp_path, _clip_data, reference_ir, rows, sidecar)

    def decisions(material: str) -> list[dict]:
        return [e for e in plan["elements"] if str(e.get("design", "")).split("@", 1)[0] == material]

    assert len(decisions("CHR-01")) == 1 and decisions("CHR-01")[0]["delivery"] == "reference"
    assert len(decisions("LOC-02")) == 1 and decisions("LOC-02")[0]["delivery"] == "reference"
    assert len(decisions("WRD-01b")) == 1 and decisions("WRD-01b")[0]["delivery"] == "text_anchor"
    assert decisions("WRD-01b")[0]["text_block"] == "B3"
    assert len(decisions("PRP-01")) == 1 and decisions("PRP-01")[0]["delivery"] == "model_native"
    assert len(decisions("LGT-01")) == 1 and decisions("LGT-01")[0]["delivery"] == "model_native"
    assert len(decisions("AMB-01")) == 1 and decisions("AMB-01")[0]["delivery"] == "model_native"
    assert len(decisions("SFX-01")) == 1 and decisions("SFX-01")[0]["delivery"] == "model_native"
    assert len(decisions("MUS-01")) == 1 and decisions("MUS-01")[0]["delivery"] == "not_applicable"
    assert "post_only" in decisions("MUS-01")[0]["reason"]
    for material in ("PRP-01", "LGT-01", "AMB-01", "SFX-01", "MUS-01"):
        assert decisions(material)[0]["reason"].strip()


def test_panel_plan_marks_unselected_panels_as_dropped_with_reason(tmp_path):
    _clip_data, rows, reference_ir, _unit_data, _qa_vpr, sidecar = _refplan_fixture(tmp_path, panels=("S01-C01-P1",))

    plan = build_refplan(tmp_path, _clip_data, reference_ir, rows, sidecar)

    decisions = {p["panel"]: p for p in plan["panel_plan"]}
    assert set(decisions) == {"S01-C01-P1", "S01-C02-P1"}
    assert decisions["S01-C01-P1"]["decision"] == "reference"
    assert decisions["S01-C01-P1"]["asset"] == "REF-S01-C01-P1@v1"
    assert decisions["S01-C02-P1"]["decision"] == "dropped"
    assert decisions["S01-C02-P1"]["reason"].strip()


def test_music_rhythm_reference_is_the_only_music_exception_and_stays_exactly_in_sync(tmp_path):
    _clip_data, rows, reference_ir, _unit_data, _qa_pair, _sidecar = _refplan_fixture(tmp_path)
    music_rel = "05_sheet/REF/REF-MUS-01-rhythm.wav"
    music_design_rel = "02_bible/MUS-01.md"
    (tmp_path / music_rel).write_bytes(b"reference rhythm")
    (tmp_path / music_design_rel).write_text("# MUS-01\n", encoding="utf-8")
    (tmp_path / "05_sheet/REF/REF-MUS-01-rights.md").write_text("# rights\nproject music record\n", encoding="utf-8")
    ledger = json.loads((tmp_path / "ledger.json").read_text(encoding="utf-8"))
    _register_file(ledger["artifacts"], tmp_path, "REF-MUS-01-rhythm", music_rel)
    _register_file(ledger["artifacts"], tmp_path, "MUS-01", music_design_rel)
    _register_file(ledger["artifacts"], tmp_path, "REF-MUS-01-rights", "05_sheet/REF/REF-MUS-01-rights.md")
    _write_ledger(tmp_path, ledger["artifacts"])
    music_ir = {
        "artifact": "REF-MUS-01-rhythm", "asset": "REF-MUS-01-rhythm@v1", "path": music_rel,
        "sha256": _sha(tmp_path / music_rel), "kind": "audio", "role": "music_rhythm_ref", "label": "참조 음악 리듬",
        "imports": ["rhythm", "tempo"], "excludes": ["bgm"], "design": "MUS-01@v1", "subject": "MUS-01", "slot_index": 1,
    }
    reference_ir = [*reference_ir, music_ir]
    dialogue = {"D001": {"speaker": "서연", "speaker_id": "CHR-01", "onscreen": True}}
    qa_vpr = _qa_vpr(_clip_data, reference_ir, dialogue)
    unit = {"unit_id": "GEN-01", "kind": "normal", "gen": "GEN-01", "cuts": rows, "previs_usage": None}
    sidecar = build_sidecar(tmp_path, _clip_data, reference_ir, qa_vpr, unit)

    plan = build_refplan(tmp_path, _clip_data, reference_ir, rows, sidecar)
    findings = check_refplan(plan, sidecar, rows, project=tmp_path, prompt=qa_vpr[0])

    assert findings == []
    music = next(e for e in plan["elements"] if str(e.get("design", "")).startswith("MUS-01@"))
    assert music["delivery"] == "reference"
    assert music["role"] == "music_rhythm_ref"
    assert music["imports"] == ["rhythm", "tempo"]
    assert music["excludes"] == ["bgm"]
    assert plan["slot_budget"]["audio"] == 1
    assert {r["ref"].split("@", 1)[0] for r in sidecar["references"]} == {
        e["asset"].split("@", 1)[0] for e in plan["elements"] if e["delivery"] == "reference" and e["role"] not in ("voice_sample", "speech_video")
    }
    audio_statement = "참조 음악 리듬은 rhythm, tempo에만 쓰고 bgm는 복사하지 않는다."
    assert audio_statement in qa_vpr[0]


def test_missing_rights_pin_is_not_replaced_by_a_synthetic_project_local_value(tmp_path):
    _clip_data, rows, reference_ir, _unit_data, _qa_vpr, sidecar = _refplan_fixture(tmp_path)
    ledger = json.loads((tmp_path / "ledger.json").read_text(encoding="utf-8"))
    del ledger["artifacts"]["REF-SHT-01-rights"]
    _write_ledger(tmp_path, ledger["artifacts"])

    plan = build_refplan(tmp_path, _clip_data, reference_ir, rows, sidecar)

    panel = next(e for e in plan["elements"] if e.get("panel") == "S01-C01-P1")
    assert "rights_ref" not in panel
    assert all(e.get("rights_ref") != "project-local" for e in plan["elements"])


def test_music_reference_without_bgm_exclusion_is_rejected(tmp_path):
    _clip_data, rows, reference_ir, _unit_data, _qa_pair, _sidecar = _refplan_fixture(tmp_path)
    music_rel = "05_sheet/REF/REF-MUS-01-rhythm.wav"
    (tmp_path / music_rel).write_bytes(b"reference rhythm")
    bad_music = {
        "artifact": "REF-MUS-01-rhythm", "asset": "REF-MUS-01-rhythm@v1", "path": music_rel,
        "sha256": _sha(tmp_path / music_rel), "kind": "audio", "role": "music_rhythm_ref", "label": "참조 음악 리듬",
        "imports": ["rhythm", "tempo"], "excludes": ["text"], "design": "MUS-01@v1", "subject": "MUS-01", "slot_index": 1,
    }
    reference_ir = [*reference_ir, bad_music]
    dialogue = {"D001": {"speaker": "서연", "speaker_id": "CHR-01", "onscreen": True}}
    qa_vpr = _qa_vpr(_clip_data, reference_ir, dialogue)
    unit = {"unit_id": "GEN-01", "kind": "normal", "gen": "GEN-01", "cuts": rows, "previs_usage": None}
    sidecar = build_sidecar(tmp_path, _clip_data, reference_ir, qa_vpr, unit)

    with pytest.raises(ValueError, match="bgm"):
        build_refplan(tmp_path, _clip_data, reference_ir, rows, sidecar)


def test_camera_motion_plate_makes_panels_not_applicable_and_uses_independent_video_slot(tmp_path):
    _clip_data, rows, reference_ir, _unit_data, _qa_pair, _sidecar = _refplan_fixture(tmp_path, panels=())
    plate_rel = "05_sheet/REF/REF-S01-C01-plate.mp4"
    (tmp_path / plate_rel).write_bytes(b"plate video")
    plate = {
        "artifact": "REF-S01-C01-plate", "asset": "REF-S01-C01-plate@v1", "path": plate_rel,
        "sha256": _sha(tmp_path / plate_rel), "kind": "video", "role": "camera_motion", "label": "카메라 모션 프리비즈",
        "imports": ["camera_motion", "composition", "pose"], "excludes": ["identity", "face", "costume"],
        "design": "CAM-01@v1", "subject": "CAM-01", "slot_index": 1,
    }
    reference_ir = [plate, *reference_ir]
    dialogue = {"D001": {"speaker": "서연", "speaker_id": "CHR-01", "onscreen": True}}
    qa_vpr = _qa_vpr(_clip_data, reference_ir, dialogue)
    unit = {"unit_id": "PV-S01-C01", "kind": "previs", "gen": "PV-S01-C01", "cuts": rows, "previs_usage": "source_edit"}
    sidecar = build_sidecar(tmp_path, _clip_data, reference_ir, qa_vpr, unit)

    plan = build_refplan(tmp_path, _clip_data, reference_ir, rows, sidecar)

    assert sidecar["generation_mode"] == "video_edit"
    assert plan["slot_budget"] == {"images": 2, "videos": 1, "audio": 0}
    video = next(e for e in plan["elements"] if e["role"] == "camera_motion")
    assert video["slot_index"] == 1
    assert plan["panel_plan"]
    assert all(p["decision"] == "not_applicable" for p in plan["panel_plan"])
    assert all("camera-motion plate" in p["reason"] for p in plan["panel_plan"])
