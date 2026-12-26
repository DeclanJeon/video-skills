"""씬 프롬프트 공식 컴파일러: 컷·대사·참조 싱크."""
import csv
import json
from hashlib import sha256
from pathlib import Path

import pytest

import scene_prompt_compile as spc
from cp2 import prompt_assemble as pa
from test_scene_reference_ir import _previs_project

FIELDS = ["cut", "t_start", "t_end", "scene", "gen", "location", "characters_visible", "wardrobe", "props",
          "ambience", "panels", "dialogue", "dialogue_text", "speakers_onscreen", "speakers_offscreen"]


def _project(tmp_path: Path, *, direction_cuts=("S01-C01", "S01-C02"), line="가자.", model="seedance-2.6-flash") -> Path:
    for d in ("01_story", "02_bible", "04_board", "05_sheet/REF", "05_sheet/IMG", "06_prompt"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    timing = [{"ids": ["D001"], "start": 0.5, "end": 2.5, "text": "가자."}]
    (tmp_path / "01_story/SCR.md").write_text(
        "- D001: 가자.\n  meta: 서연 | 빠름 | 단호 | 0.2s | ON\n\n```speech-timing\n"
        + json.dumps(timing, ensure_ascii=False) + "\n```\n", encoding="utf-8")
    (tmp_path / "02_bible/CHR-01.md").write_text("# CHR-01 — 서연 (Seoyeon)\n\n## anchor\n17세 여고생.\n", encoding="utf-8")
    (tmp_path / "02_bible/CHR-02.md").write_text("# CHR-02 — 만복\n\n## anchor\n72세 노인.\n", encoding="utf-8")
    for name in ("REF-CHR-01-canon", "REF-CHR-02-canon", "REF-LOC-02-alley"):
        (tmp_path / f"05_sheet/REF/{name}.png").write_bytes(b"png")
    for name in ("S01-C01-P1", "S01-C02-P1"):
        (tmp_path / f"05_sheet/IMG/{name}.png").write_bytes(b"png")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        base = {"scene": "S01", "gen": "GEN-01@v1", "location": "LOC-02@v1", "characters_visible": "CHR-01@v1"}
        w.writerow({**base, "cut": "S01-C01", "t_start": 0, "t_end": 3, "panels": "S01-C01-P1", "dialogue": "D001",
                    "dialogue_text": json.dumps({"D001": line}, ensure_ascii=False), "speakers_onscreen": "CHR-01@v1"})
        w.writerow({**base, "cut": "S01-C02", "t_start": 3, "t_end": 3.5, "panels": "S01-C02-P1"})
    cut = {"camera": "MCU 35mm push-in", "action": "서연이 벽을 짚는다", "performance": "이를 악문다", "sfx": "벽 긁힘"}
    (tmp_path / "06_prompt/scene-direction.json").write_text(json.dumps({
        "model": model,
        "cuts": {c: cut for c in direction_cuts},
        "gens": {"GEN-01": {"handoff": "첫 장면", "space": "네온 골목", "end": "벽 앞 정지", "ban": "미소"}},
    }, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def add_valid_previs_bundle(root: Path, cut="S01-C02") -> None:
    """Upgrade a legacy mixed-board fixture with a QA4-clean motion bundle."""
    from cp2.ledger import Ledger
    from previs_v2v import bundle

    board = root / "04_board"
    rows = list(csv.DictReader((board / "index.csv").open(encoding="utf-8")))
    fields = list(rows[0]) + (["render_mode"] if "render_mode" not in rows[0] else [])
    for row in rows:
        if row["cut"] == cut:
            row["render_mode"] = "previs_v2v"
            row["t_end"] = str(float(row["t_start"]) + 5.0)
        else:
            row.setdefault("render_mode", "")
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    if not (board / "index-header.json").is_file():
        (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}), encoding="utf-8")
    (board / "previs/specs").mkdir(parents=True, exist_ok=True)
    cd = board / "previs" / cut
    cd.mkdir(parents=True, exist_ok=True)
    spec = {
        "fps": 24,
        "resolution": [1280, 720],
        "subjects": [{"id": "CHR-01", "position": [0, 0, 0], "size_m": [0.5, 0.35, 1.7], "color_rgba": [0.85, 0.22, 0.22, 1]}],
        "obstacles": [],
        "shots": [{
            "id": cut,
            "duration_frames": 120,
            "camera": {
                "keyframes": [
                    {"frame": 0, "position": [0, -5, 1.6], "target": [0, 0, 1], "lens_mm": 35},
                    {"frame": 119, "position": [0, -2, 1.6], "target": [0, 0, 1], "lens_mm": 35},
                ],
                "interpolation": "linear",
                "lens_mm": 35,
            },
        }],
    }
    (board / "previs/specs/CAM-02@v2.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    (board / "previs/specs/CAM-02@v2.extras.json").write_text(json.dumps({"mannequins": {"CHR-01": {"facing_deg": 90, "gait": "walk"}}}), encoding="utf-8")
    plate = cd / f"plate_{cut}.mp4"
    plate.write_bytes(b"plate")
    (cd / "plate_meta.json").write_text(json.dumps({
        "plate_sha256": sha256(plate.read_bytes()).hexdigest(),
        "engine": "BONEDRY",
        "spec": "04_board/previs/specs/CAM-02@v2.json",
        "frames": 120,
        "fps": 24,
    }), encoding="utf-8")

    (root / "02_bible/LOC-02.md").write_text("# LOC-02 — 네온 골목\n\n## anchor\n젖은 골목.\n", encoding="utf-8")
    # Bundle selection deliberately drops duplicate byte streams. New legacy fixtures get
    # distinct bytes before registration; existing ledger fixtures must keep their pinned bytes.
    if not (root / "ledger.json").is_file():
        for rel in ("05_sheet/REF/REF-CHR-01-canon.png", "05_sheet/REF/REF-LOC-02-alley.png",
                    "05_sheet/IMG/S01-C01-P1.png", "05_sheet/IMG/S01-C02-P1.png"):
            (root / rel).write_bytes(rel.encode())
    book = Ledger.load(root)
    registrations = [
        ("SCR", root / "01_story/SCR.md"),
        ("CHR-01", root / "02_bible/CHR-01.md"),
        ("LOC-02", root / "02_bible/LOC-02.md"),
        ("REF-CHR-01-canon", root / "05_sheet/REF/REF-CHR-01-canon.png"),
        ("REF-LOC-02-alley", root / "05_sheet/REF/REF-LOC-02-alley.png"),
        ("REF-S01-C01-P1", root / "05_sheet/IMG/S01-C01-P1.png"),
        ("REF-S01-C02-P1", root / "05_sheet/IMG/S01-C02-P1.png"),
    ]
    for artifact, path in registrations:
        if artifact not in book.artifacts:
            book.register(artifact, path.relative_to(root), 1, [])

    elements = [
        {"element": "REF-S01-C02-P1", "design": "SHT-01@v1", "delivery": "reference", "asset": "REF-S01-C02-P1@v1",
         "role": "start_continuity", "imports": ["composition", "lighting"], "excludes": ["identity", "costume", "text"]},
        {"element": "REF-CHR-01-canon", "design": "CHR-01@v1", "delivery": "reference", "asset": "REF-CHR-01-canon@v1",
         "role": "identity_ref", "imports": ["identity", "face"], "excludes": ["costume", "pose", "background"]},
        {"element": "REF-LOC-02-alley", "design": "LOC-02@v1", "delivery": "reference", "asset": "REF-LOC-02-alley@v1",
         "role": "location_ref", "imports": ["background", "lighting", "color"], "excludes": ["identity", "face", "text"]},
    ]
    (root / "06_prompt/VPR-01.refplan.json").write_text(json.dumps({"gen": "GEN-01", "vpr": "VPR-01@v1", "elements": elements}, ensure_ascii=False), encoding="utf-8")
    (cd / "bundle-input.json").write_text(json.dumps({
        "cut": cut,
        "gen": "GEN-01",
        "refplan": "06_prompt/VPR-01.refplan.json",
        "subjects": [{"id": "CHR-01", "name": "Seoyeon", "facing": "to the right of the frame", "action": "walks from left to right"}],
        "appearance": "school uniform, neon reflections",
        "risk": [],
        "accepted_risk": None,
    }, ensure_ascii=False), encoding="utf-8")
    result = bundle.build_bundle(root, cut, previs_ref="CAM-02@v2")
    assert result["findings"] == [], result
    book.register(f"REF-{cut}-plate", plate.relative_to(root), 1, [])

    direction_path = root / "06_prompt/scene-direction.json"
    direction = json.loads(direction_path.read_text(encoding="utf-8"))
    direction.setdefault("models", {})[f"PV-{cut}"] = "hf_mult_motion_control"
    direction["host"] = "higgsfield"
    direction_path.write_text(json.dumps(direction, ensure_ascii=False), encoding="utf-8")


def test_prompt_carries_formula_sections_dialogue_and_only_present_cast(tmp_path):
    res = spc.compile_project(_project(tmp_path))
    assert res["errors"] == []
    text = (tmp_path / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").read_text(encoding="utf-8")
    for section in ("[FORMAT]", "[CONTINUITY IN]", "[REFERENCE ROLES]", "[CAST LOCK]", "[SHOTS]", "[END FRAME]",
                    "[AUDIO]", "[DO NOT]"):
        assert section in text
    assert 'Dialogue D001 [0.5–2.5s]' in text and '{가자.}' in text and 'speaks in Korean' in text
    assert "만복" not in text
    assert "MCU 35mm push-in" in text and "이를 악문다" in text and "벽 긁힘" in text


def test_sub_second_cut_is_merged_into_previous_shot(tmp_path):
    spc.compile_project(_project(tmp_path))
    text = (tmp_path / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").read_text(encoding="utf-8")
    assert "SHOT 1 | 0.0–3.5s | S01-C01, S01-C02" in text
    assert "SHOT 2" not in text


def test_missing_direction_and_changed_dialogue_block_writing(tmp_path):
    res = spc.compile_project(_project(tmp_path, direction_cuts=("S01-C01",), line="다른 말."))
    assert any("S01-C02" in e for e in res["errors"])
    assert any("D001" in e for e in res["errors"])
    assert not list((tmp_path / "06_prompt").glob("VPR-*"))


def test_refplan_less_transitional_compile_does_not_sweep_payload(tmp_path):
    root = _project(tmp_path)
    (root / "06_prompt/VPR-01.payload.json").write_text("{}", encoding="utf-8")
    spc.compile_project(root)
    assert (root / "06_prompt/VPR-01.payload.json").exists()
    assert not (root / "06_prompt/_stale/VPR-01.payload.json").exists()


def test_stale_sweep_preserves_production_refplan_and_batch(tmp_path):
    root = _project(tmp_path)
    refplan = root / "06_prompt/VPR-01.refplan.json"
    batch = root / "06_prompt/batch.json"
    refplan.write_text('{"schema":"refplan-v1"}', encoding="utf-8")
    batch.write_text('{"packets":[]}', encoding="utf-8")
    spc.compile_project(root)
    assert refplan.read_text(encoding="utf-8") == '{"schema":"refplan-v1"}'
    assert batch.read_text(encoding="utf-8") == '{"packets":[]}'
    assert not (root / "06_prompt/_stale/VPR-01.refplan.json").exists()


def test_previs_cut_is_excluded_from_normal_scene_prompt(tmp_path):
    root = _project(tmp_path)
    add_valid_previs_bundle(root)

    res = spc.compile_project(root)

    assert res["errors"] == []
    text = (root / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").read_text(encoding="utf-8")
    assert "S01-C01" in text
    assert "S01-C02" not in text
    assert "SHOT 1 | 0.0–3.0s | S01-C01" in text
    assert "PV-S01-C02" in res["previs_units"]
    assert "PV-S01-C02" in res["clips"]


def test_compiler_with_ledger_rejects_unregistered_reference_files(tmp_path):
    root = _project(tmp_path)
    (root / "ledger.json").write_text('{"schema_version":1,"artifacts":{}}', encoding="utf-8")

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("not registered" in e for e in res["errors"])


def test_assembler_warns_when_compression_drops_cut_action(tmp_path):
    for d in ("01_story", "02_bible", "04_board"):
        (tmp_path / d).mkdir()
    (tmp_path / "01_story/SCR.md").write_text("", encoding="utf-8")
    (tmp_path / "04_board/index-header.json").write_text(json.dumps({"target_model": "happywan"}), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "t_start", "t_end", "scene", "shot_size", "camera_motion", "action"])
        w.writeheader()
        for i in range(8):
            w.writerow({"cut": f"S01-C0{i}", "t_start": i, "t_end": i + 1, "scene": "S01", "shot_size": "MS",
                        "camera_motion": "track", "action": f"행동{i} " + "길고 자세한 동작 설명 " * 30})
    res = pa.assemble_project_prompts(tmp_path)
    assert any("scene_prompt_compile" in w for w in res["warnings"])


def test_wardrobe_text_is_locked_and_mouthless_speaker_gets_no_lipsync(tmp_path):
    root = _project(tmp_path)
    (root / "02_bible/WRD-01b.md").write_text("# WRD-01b\n\n## prompt\n연회색 후드집업.\n", encoding="utf-8")
    d = json.loads((root / "06_prompt/scene-direction.json").read_text(encoding="utf-8"))
    d["extra_cast"] = {"S01-C01": ["WRD-01b"]}
    d["no_lipsync"] = ["CHR-01"]
    (root / "06_prompt/scene-direction.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    assert spc.compile_project(root)["errors"] == []
    text = (root / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").read_text(encoding="utf-8")
    assert "연회색 후드집업" in text
    assert "lip-synced" not in text and "mouth stays closed" in text


def test_legacy_markdown_keeps_human_review_wrapper_without_ledger(tmp_path):
    root = _project(tmp_path)
    assert spc.compile_project(root)["errors"] == []
    text = (root / "06_prompt/VPR-01.md").read_text(encoding="utf-8")
    assert text.startswith("# GEN-01 (VPR-01)")
    assert "## 업로드 순서" in text
    assert "## 제출 프롬프트" in text


def _previs_compile_project(tmp_path: Path) -> Path:
    root = _previs_project(tmp_path)
    (root / "01_story").mkdir(parents=True, exist_ok=True)
    (root / "01_story/SCR.md").write_text("", encoding="utf-8")
    fields = FIELDS + ["render_mode", "previs_ref"]
    with (root / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerow({
            "cut": "S01-C03", "t_start": 0, "t_end": 5, "scene": "S01", "gen": "GEN-01@v1",
            "location": "LOC-01@v1", "characters_visible": "CHR-01@v1", "wardrobe": "", "props": "",
            "ambience": "", "panels": "S01-C03-panel", "dialogue": "", "dialogue_text": "",
            "speakers_onscreen": "", "speakers_offscreen": "",
            "render_mode": "previs_v2v", "previs_ref": "CAM-03@v2",
        })
    (root / "06_prompt/scene-direction.json").write_text(json.dumps({
        "model": "hf_mult_motion_control",
        "host": "higgsfield",
        "models": {"PV-S01-C03": "hf_mult_motion_control"},
        "cuts": {"S01-C03": {
            "camera": "A 35mm dolly pushes toward the shopkeeper",
            "action": "Seoyeon walks from left to right",
            "performance": "She keeps her eyes forward",
            "sfx": "soft footsteps",
        }},
        "gens": {"GEN-01": {"handoff": "scene start", "space": "a narrow fluorescent shop", "end": "she stops at frame right", "ban": "smiling"}},
    }, ensure_ascii=False), encoding="utf-8")
    return root


def test_previs_unit_compiles_canonical_pv_artifacts_and_legacy_byte_copies(tmp_path):
    root = _previs_compile_project(tmp_path)

    res = spc.compile_project(root)

    assert res["errors"] == []
    assert "PV-S01-C03" in res["clips"]
    assert not (root / "06_prompt/GEN-01.json").exists()
    assert not any("register 06_prompt/GEN-01.json" in warning for warning in res["warnings"])
    compiled = root / "06_prompt/PV-S01-C03.hf_mult_motion_control.compiled.txt"
    assert compiled.is_file()
    text = compiled.read_text(encoding="utf-8")
    assert "TASK\nEdit <<<video_1>>>" in text
    assert "<<<video_1>>>" in text
    assert "@Image 2" in text
    assert "Colour key: the red capsule is @Image 2 (CHR-01)." in text
    assert "[FORMAT]" not in text
    assert "하드컷" not in text

    side = json.loads((root / "06_prompt/PV-S01-C03.map.json").read_text(encoding="utf-8"))
    assert side["gen"] == "PV-S01-C03"
    assert side["generation_mode"] == "video_edit"
    assert side["audio_path"] == "separate"
    assert side["duration_s"] == 5.0
    assert side["previs_usage"] == "source_edit"
    assert side["target_model"] == "hf_mult_motion_control"
    assert side["prompt_card"] == "hf_mult_motion_control"
    assert side["target_host"] == "higgsfield"
    assert side["previs_bundle"] == "04_board/previs/S01-C03/motion-bundle.json"
    assert side["motion_class"] == "M2"
    assert side["references"][0]["role"] == "camera_motion"
    assert side["references"][0]["slot_index"] == 1
    assert side["references"][0]["imports"] == ["camera_motion", "composition", "pose", "action"]

    plan = json.loads((root / "06_prompt/PV-S01-C03.refplan.json").read_text(encoding="utf-8"))
    assert plan["slot_budget"] == {"images": 3, "videos": 1, "audio": 0}
    plate = next(e for e in plan["elements"] if e.get("role") == "camera_motion")
    assert plate["asset"] == "REF-S01-C03-plate@v1"
    assert plate["slot_index"] == 1

    batch = json.loads((root / "06_prompt/batch.json").read_text(encoding="utf-8"))
    assert "PV-S01-C03" not in [p["gen"] for p in batch["packets"]]

    canonical_map = (root / "06_prompt/PV-S01-C03.map.json").read_bytes()
    legacy_map = (root / "04_board/previs/S01-C03/gen-map.json").read_bytes()
    canonical_refplan = (root / "06_prompt/PV-S01-C03.refplan.json").read_bytes()
    legacy_refplan = (root / "04_board/previs/S01-C03/gen-refplan.json").read_bytes()
    assert legacy_map == canonical_map
    assert legacy_refplan == canonical_refplan


def test_previs_card_without_video_reference_slots_is_unsupported_no_video(tmp_path, monkeypatch):
    root = _previs_compile_project(tmp_path)
    import model_cards as mc
    real_resolve = mc.resolve

    def without_video(model, host=None):
        card = real_resolve(model, host=host)
        if card["id"] == "hf_mult_motion_control":
            card = dict(card)
            card["spec"] = dict(card["spec"])
            card["spec"]["roles"] = dict(card["spec"].get("roles") or {})
            card["spec"]["roles"].pop("video_references", None)
        return card

    monkeypatch.setattr(spc.mc, "resolve", without_video)

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("unsupported_no_video" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))


def test_motion_reference_is_blocked_as_unsupported_unverified_until_host_semantics_are_verified(tmp_path):
    root = _previs_compile_project(tmp_path)
    rows = list(csv.DictReader((root / "04_board/index.csv").open(encoding="utf-8")))
    fields = list(rows[0]) + (["previs_usage"] if "previs_usage" not in rows[0] else [])
    for row in rows:
        row["previs_usage"] = "motion_reference"
    with (root / "04_board/index.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("unsupported_unverified" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))


def test_source_edit_on_a_non_edit_family_is_a_stable_unsupported_error_not_fallback(tmp_path):
    root = _previs_compile_project(tmp_path)
    direction = json.loads((root / "06_prompt/scene-direction.json").read_text(encoding="utf-8"))
    direction["models"]["PV-S01-C03"] = "seedance_2_6_flash"
    (root / "06_prompt/scene-direction.json").write_text(json.dumps(direction, ensure_ascii=False), encoding="utf-8")

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("unsupported_unverified" in error and "source_edit" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))


def test_source_edit_requires_a_verified_image_reference_slot_cap(tmp_path):
    root = _previs_compile_project(tmp_path)
    direction = json.loads((root / "06_prompt/scene-direction.json").read_text(encoding="utf-8"))
    direction["models"]["PV-S01-C03"] = "videoshop_edit"
    (root / "06_prompt/scene-direction.json").write_text(json.dumps(direction, ensure_ascii=False), encoding="utf-8")

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("unsupported_unverified" in error and "image reference" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))


def test_providerless_edit_model_cannot_use_the_global_host_as_an_implicit_binding(tmp_path):
    root = _previs_compile_project(tmp_path)
    direction = json.loads((root / "06_prompt/scene-direction.json").read_text(encoding="utf-8"))
    direction["models"]["PV-S01-C03"] = "kling3_0_motion_control"
    (root / "06_prompt/scene-direction.json").write_text(json.dumps(direction, ensure_ascii=False), encoding="utf-8")

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("unsupported_unverified" in error and "host binding" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))


def test_previs_compile_rejects_a_missing_host_capability_row(tmp_path, monkeypatch):
    root = _previs_compile_project(tmp_path)
    import host_capabilities as hc

    def missing(host, target_model, rows=None):
        raise KeyError(f"no host capability for host={host} target_model={target_model}")

    monkeypatch.setattr(hc, "resolve_capability", missing)

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("unsupported_unverified" in error and "host capability" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))


def test_host_capability_image_cap_overrides_the_model_card_cap(tmp_path, monkeypatch):
    root = _previs_compile_project(tmp_path)
    import host_capabilities as hc
    real_resolve = hc.resolve_capability

    def lower_cap(host, target_model, rows=None):
        row = real_resolve(host, target_model, rows)
        if target_model == "hf_mult_motion_control":
            row["max_image_refs"] = 2
        return row

    monkeypatch.setattr(hc, "resolve_capability", lower_cap)

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("host capability" in error and "cap 2" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))


def test_host_capability_source_duration_cap_is_enforced(tmp_path, monkeypatch):
    root = _previs_compile_project(tmp_path)
    import host_capabilities as hc
    real_resolve = hc.resolve_capability

    def shorter_source(host, target_model, rows=None):
        row = real_resolve(host, target_model, rows)
        if target_model == "hf_mult_motion_control":
            row["duration"] = {**row["duration"], "max_source_s": 4}
        return row

    monkeypatch.setattr(hc, "resolve_capability", shorter_source)

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("host capability" in error and "duration" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))


def test_previs_sidecar_carries_exact_host_capability_evidence(tmp_path):
    root = _previs_compile_project(tmp_path)

    res = spc.compile_project(root)

    assert res["errors"] == []
    side = json.loads((root / "06_prompt/PV-S01-C03.map.json").read_text(encoding="utf-8"))
    capability = side["host_capability"]
    assert capability["host"] == "higgsfield"
    assert capability["target_model"] == "hf_mult_motion_control"
    assert capability["prompt_card"] == "hf_mult_motion_control"
    assert capability["generation_mode"] == "video_edit"
    assert capability["previs_usage"] == "source_edit"
    assert capability["video_reference_semantics"] == "edit_source"
    assert capability["max_video_refs"] == 1
    assert capability["max_image_refs"] == 49
    assert capability["reference_order_semantics"] == "modality_namespaces"
    assert capability["verified"] is False


def _append_previs_bundle_reference(root: Path, ident: str, filename: str, role: str, imports: list[str], excludes: list[str]) -> None:
    from cp2.ledger import Ledger

    path = root / "05_sheet" / filename
    path.write_bytes(ident.encode())
    book = Ledger.load(root)
    book.register(ident, path.relative_to(root), 1, [])
    bundle_path = root / "04_board/previs/S01-C03/motion-bundle.json"
    data = json.loads(bundle_path.read_text(encoding="utf-8"))
    slot = len(data["refs"]) + 1
    data["refs"].append({
        "role": role,
        "asset": f"{ident}@v1",
        "path": path.relative_to(root).as_posix(),
        "sha256": sha256(path.read_bytes()).hexdigest(),
        "subject": None,
        "imports": imports,
        "excludes": excludes,
        "slot": slot,
    })
    prompt_path = root / "04_board/previs/S01-C03" / data["prompt"]["path"]
    prompt = prompt_path.read_text(encoding="utf-8") + f"\nImage {slot} is an auxiliary reference: use it only for its declared role.\n"
    prompt_path.write_text(prompt, encoding="utf-8")
    data["prompt"]["sha256"] = sha256(prompt.encode("utf-8")).hexdigest()
    bundle_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def test_host_capability_video_cap_counts_extra_bundle_video_references(tmp_path):
    root = _previs_compile_project(tmp_path)
    _append_previs_bundle_reference(
        root,
        "REF-S01-C03-extra-motion",
        "REF-S01-C03-extra-motion.mp4",
        "motion_ref",
        ["camera_motion", "action"],
        ["identity"],
    )

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("video references exceed host capability cap 1" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))


def test_host_capability_audio_cap_counts_extra_bundle_audio_references(tmp_path):
    root = _previs_compile_project(tmp_path)
    _append_previs_bundle_reference(
        root,
        "REF-S01-C03-extra-audio",
        "REF-S01-C03-extra-audio.mp3",
        "audio_ref",
        ["audio_voice"],
        ["bgm"],
    )

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("audio references exceed host capability cap 0" in error for error in res["errors"])
    assert not list((root / "06_prompt").glob("PV-*"))
