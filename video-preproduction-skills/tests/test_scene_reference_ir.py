"""DES-94 ledger-backed reference IR for scene production emission."""
import json
from hashlib import sha256
from pathlib import Path

import pytest

from scene_reference_ir import build_previs_reference_ir, build_reference_ir


def _sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _version(path: str, digest: str, *, status="current", version=1):
    return {"version": version, "path": path, "sha256": digest, "consumes": [], "status": status}


def _ledger(root: Path, artifacts: dict) -> None:
    (root / "ledger.json").write_text(json.dumps({"schema_version": 1, "artifacts": artifacts}, ensure_ascii=False), encoding="utf-8")


def _project(root: Path) -> Path:
    for d in ("02_bible", "05_sheet/REF", "05_sheet/IMG"):
        (root / d).mkdir(parents=True, exist_ok=True)
    return root


def _clip(path: str, ident: str) -> dict:
    return {"refs": [{"path": path, "id": ident, "role": "image_references"}]}


def test_bare_reference_file_without_ledger_registration_is_an_error(tmp_path):
    root = _project(tmp_path)
    ref = root / "05_sheet/REF/REF-CHR-01-canon.png"
    ref.write_bytes(b"png")

    ir, warnings, errors = build_reference_ir(root, _clip("05_sheet/REF/REF-CHR-01-canon.png", "CHR-01"), [])

    assert ir == []
    assert warnings == []
    assert any("not registered" in e and "REF-CHR-01-canon" in e for e in errors)


def test_current_registration_resolves_exact_asset_bytes_and_character_contract(tmp_path):
    root = _project(tmp_path)
    ref = root / "05_sheet/REF/REF-CHR-01-canon.png"
    ref.write_bytes(b"png")
    bible = root / "02_bible/CHR-01.md"
    bible.write_text("# CHR-01 — 서연 (Seoyeon)\n\n## anchor\n17세 여고생.\n", encoding="utf-8")
    _ledger(root, {
        "REF-CHR-01-canon": [_version("05_sheet/REF/REF-CHR-01-canon.png", _sha(ref))],
        "CHR-01": [_version("02_bible/CHR-01.md", _sha(bible))],
    })

    ir, warnings, errors = build_reference_ir(root, _clip("05_sheet/REF/REF-CHR-01-canon.png", "CHR-01"), [])

    assert errors == []
    assert warnings == []
    assert ir == [{
        "artifact": "REF-CHR-01-canon",
        "asset": "REF-CHR-01-canon@v1",
        "path": "05_sheet/REF/REF-CHR-01-canon.png",
        "sha256": _sha(ref),
        "kind": "image",
        "role": "identity_ref",
        "label": "서연",
        "imports": ["identity", "face", "material"],
        "excludes": ["costume", "pose", "background", "text"],
        "design": "CHR-01@v1#anchor",
        "subject": "CHR-01",
        "slot_index": 1,
    }]


def test_superseded_registration_is_not_accepted_as_current(tmp_path):
    root = _project(tmp_path)
    ref = root / "05_sheet/REF/REF-CHR-01-canon.png"
    ref.write_bytes(b"png")
    _ledger(root, {
        "REF-CHR-01-canon": [_version("05_sheet/REF/REF-CHR-01-canon.png", _sha(ref), status="superseded")],
    })

    ir, warnings, errors = build_reference_ir(root, _clip("05_sheet/REF/REF-CHR-01-canon.png", "CHR-01"), [])

    assert ir == []
    assert any("no current registration" in e for e in errors)


def test_registered_artifact_at_a_different_path_is_a_path_mismatch(tmp_path):
    root = _project(tmp_path)
    ref = root / "05_sheet/REF/REF-CHR-01-canon.png"
    other = root / "05_sheet/REF/other.png"
    ref.write_bytes(b"png")
    other.write_bytes(b"other")
    _ledger(root, {
        "REF-CHR-01-canon": [_version("05_sheet/REF/other.png", _sha(other))],
    })

    ir, warnings, errors = build_reference_ir(root, _clip("05_sheet/REF/REF-CHR-01-canon.png", "CHR-01"), [])

    assert ir == []
    assert any("path mismatch" in e for e in errors)


def test_registered_sha_must_match_current_file_bytes(tmp_path):
    root = _project(tmp_path)
    ref = root / "05_sheet/REF/REF-CHR-01-canon.png"
    ref.write_bytes(b"png")
    _ledger(root, {
        "REF-CHR-01-canon": [_version("05_sheet/REF/REF-CHR-01-canon.png", "0" * 64)],
    })

    ir, warnings, errors = build_reference_ir(root, _clip("05_sheet/REF/REF-CHR-01-canon.png", "CHR-01"), [])

    assert ir == []
    assert any("sha256 mismatch" in e for e in errors)


def test_two_current_artifacts_registered_to_one_path_are_ambiguous(tmp_path):
    root = _project(tmp_path)
    ref = root / "05_sheet/REF/REF-CHR-01-canon.png"
    ref.write_bytes(b"png")
    entry = _version("05_sheet/REF/REF-CHR-01-canon.png", _sha(ref))
    _ledger(root, {"REF-CHR-01-canon": [entry], "REF-CHR-01-alt": [dict(entry)]})

    ir, warnings, errors = build_reference_ir(root, _clip("05_sheet/REF/REF-CHR-01-canon.png", "CHR-01"), [])

    assert ir == []
    assert any("ambiguous" in e for e in errors)


def test_reference_roles_and_unique_human_labels_never_use_internal_ids(tmp_path):
    root = _project(tmp_path)
    artifacts = {}
    refs = []
    for artifact, ident, filename in (
        ("REF-CHR-01-canon", "CHR-01", "REF-CHR-01-canon.png"),
        ("REF-CHR-02-canon", "CHR-02", "REF-CHR-02-canon.png"),
        ("REF-WRD-01b-canon", "WRD-01b", "REF-WRD-01b-canon.png"),
        ("REF-LOC-02-alley", "LOC-02", "REF-LOC-02-alley.png"),
        ("REF-PRP-01-prop", "PRP-01", "REF-PRP-01-prop.png"),
    ):
        path = root / "05_sheet/REF" / filename
        path.write_bytes(filename.encode())
        artifacts[artifact] = [_version(f"05_sheet/REF/{filename}", _sha(path))]
        refs.append({"path": f"05_sheet/REF/{filename}", "id": ident, "role": "image_references"})
    panel = root / "05_sheet/IMG/S01-C01-P1.png"
    panel.write_bytes(b"panel")
    artifacts["REF-S01-C01-P1"] = [_version("05_sheet/IMG/S01-C01-P1.png", _sha(panel))]
    refs.append({"path": "05_sheet/IMG/S01-C01-P1.png", "id": "S01-C01-P1", "role": "image_references"})
    for cid in ("CHR-01", "CHR-02"):
        bible = root / f"02_bible/{cid}.md"
        bible.write_text(f"# {cid} — 서연\n\n## anchor\n같은 이름.\n", encoding="utf-8")
    _ledger(root, artifacts)

    ir, warnings, errors = build_reference_ir(root, {"refs": refs}, [])

    assert errors == []
    roles = {r["artifact"]: r["role"] for r in ir}
    assert roles["REF-CHR-01-canon"] == "identity_ref"
    assert roles["REF-WRD-01b-canon"] == "costume_ref"
    assert roles["REF-LOC-02-alley"] == "location_ref"
    assert roles["REF-PRP-01-prop"] == "prop_state"
    assert roles["REF-S01-C01-P1"] == "storyboard_ref"
    labels = [r["label"] for r in ir]
    assert len(labels) == len({x.lower() for x in labels})
    assert all("CHR-" not in x and "S01" not in x for x in labels)
    assert labels[0] != labels[1]
    assert [r["slot_index"] for r in ir] == list(range(1, 7))


# ---- DES-94 W08/W10 previs plate + bundle reference IR
def _previs_spec_shot(cut):
    return {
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
    }


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _previs_project(root: Path, cut="S01-C03") -> Path:
    from cp2.ledger import Ledger
    from previs_v2v import bundle

    board = root / "04_board"
    cd = board / "previs" / cut
    (board / "previs/specs").mkdir(parents=True, exist_ok=True)
    cd.mkdir(parents=True, exist_ok=True)
    (root / "05_sheet").mkdir(parents=True, exist_ok=True)
    (root / "06_prompt").mkdir(parents=True, exist_ok=True)
    (root / "02_bible").mkdir(parents=True, exist_ok=True)
    _write_json(board / "index-header.json", {"fps": 24, "aspect": "16:9"})
    (board / "index.csv").write_text(f"cut,render_mode,previs_ref\n{cut},previs_v2v,CAM-03@v2\n", encoding="utf-8")
    red = [0.85, 0.22, 0.22, 1]
    spec = {
        "fps": 24,
        "resolution": [1280, 720],
        "subjects": [{"id": "CHR-01", "position": [0, 0, 0], "size_m": [0.5, 0.35, 1.7], "color_rgba": red}],
        "obstacles": [],
        "shots": [_previs_spec_shot(cut)],
    }
    _write_json(board / "previs/specs/CAM-03@v2.json", spec)
    _write_json(board / "previs/specs/CAM-03@v2.extras.json", {"mannequins": {"CHR-01": {"facing_deg": 90, "gait": "walk"}}})
    plate = cd / f"plate_{cut}.mp4"
    plate.write_bytes(b"plate")
    _write_json(cd / "plate_meta.json", {
        "plate_sha256": sha256(plate.read_bytes()).hexdigest(),
        "engine": "BONEDRY",
        "spec": "04_board/previs/specs/CAM-03@v2.json",
        "frames": 120,
        "fps": 24,
    })

    book = Ledger.load(root)
    elements = []
    for ident, role, subj, imports, excludes in (
        ("REF-S01-C03-panel", "start_continuity", None, ["composition", "lighting"], ["identity", "costume", "text"]),
        ("REF-CHR-01-front", "identity_ref", "CHR-01", ["identity", "face"], ["costume", "pose", "background"]),
        ("REF-LOC-01-view-front", "location_ref", None, ["background", "lighting", "color"], ["identity", "face", "text"]),
    ):
        f = root / "05_sheet" / f"{ident}.png"
        f.write_bytes(ident.encode())
        book.register(ident, f.relative_to(root), 1, [])
        elements.append({
            "element": ident,
            "design": f"{subj or 'LOC-01'}@v1",
            "delivery": "reference",
            "asset": f"{ident}@v1",
            "role": role,
            "imports": imports,
            "excludes": excludes,
        })
    bible = root / "02_bible/CHR-01.md"
    bible.write_text("# CHR-01 — 서연\n\n## anchor\n17세 여고생.\n", encoding="utf-8")
    book.register("CHR-01", bible.relative_to(root), 1, [])
    location = root / "02_bible/LOC-01.md"
    location.write_text("# LOC-01 — 가게\n\n## anchor\n좁은 가게.\n", encoding="utf-8")
    book.register("LOC-01", location.relative_to(root), 1, [])
    _write_json(root / "06_prompt/VPR-01.refplan.json", {"gen": "GEN-01", "vpr": "VPR-01@v1", "elements": elements})
    _write_json(cd / "bundle-input.json", {
        "cut": cut,
        "gen": "GEN-01",
        "refplan": "06_prompt/VPR-01.refplan.json",
        "subjects": [{"id": "CHR-01", "name": "the shopkeeper", "facing": "to the right of the frame", "action": "walks from left to right"}],
        "appearance": "worn apron, fluorescent light",
        "risk": [],
        "accepted_risk": None,
    })
    result = bundle.build_bundle(root, cut, previs_ref="CAM-03@v2")
    assert result["findings"] == [], result
    book.register(f"REF-{cut}-plate", plate.relative_to(root), 1, [])
    return root


def test_previs_ir_places_the_plate_in_video_slot_one_and_bundle_images_in_local_image_slots(tmp_path):
    root = _previs_project(tmp_path)

    ir, warnings, errors, evidence = build_previs_reference_ir(root, "S01-C03", [])

    assert errors == []
    assert [r["role"] for r in ir] == ["camera_motion", "storyboard_ref", "identity_ref", "location_ref"]
    plate = ir[0]
    assert plate["kind"] == "video"
    assert plate["asset"] == "REF-S01-C03-plate@v1"
    assert plate["slot_index"] == 1
    assert plate["imports"] == ["camera_motion", "composition", "pose", "action"]
    assert plate["excludes"] == ["identity", "face", "costume", "color", "lighting", "background", "material", "text"]
    assert [r["kind"] for r in ir[1:]] == ["image", "image", "image"]
    assert [r["slot_index"] for r in ir[1:]] == [1, 2, 3]
    assert evidence["bundle_path"] == "04_board/previs/S01-C03/motion-bundle.json"
    assert evidence["previs_bundle"] == "04_board/previs/S01-C03/motion-bundle.json"
    assert evidence["duration_s"] == 5.0
    assert evidence["motion_class"] == "M2"
    assert evidence["plate_meta"]["frames"] == 120
    assert evidence["colour_key"] == [{"subject": "CHR-01", "colour": "red", "shape": "capsule", "rgba": [0.85, 0.22, 0.22, 1]}]
    identity = next(r for r in ir if r["role"] == "identity_ref")
    assert identity["colour_key_subject"] == "CHR-01"
    location = next(r for r in ir if r["role"] == "location_ref")
    assert location["subject"] == "LOC-01"
    assert location["design"] == "LOC-01@v1"
    assert all("colour_key_subject" not in r for r in ir if r is not identity)
    assert warnings == []


def test_previs_ir_reports_missing_bundle_and_failed_bn_checks(tmp_path):
    ir, _warnings, errors, _evidence = build_previs_reference_ir(tmp_path, "S01-C03", [])
    assert ir == []
    assert any("BN01" in e for e in errors)

    root = _previs_project(tmp_path / "project")
    cd = root / "04_board/previs/S01-C03"
    (cd / "v2v_prompt.txt").write_text("tampered", encoding="utf-8")
    ir, _warnings, errors, _evidence = build_previs_reference_ir(root, "S01-C03", [])
    assert ir == []
    assert any("BN07" in e for e in errors)


def test_previs_ir_rejects_plate_sha_mismatch_and_absent_plate_registration(tmp_path):
    root = _previs_project(tmp_path / "mismatch")
    plate = root / "04_board/previs/S01-C03/plate_S01-C03.mp4"
    plate.write_bytes(b"other")
    ir, _warnings, errors, _evidence = build_previs_reference_ir(root, "S01-C03", [])
    assert ir == []
    assert any("BN02" in e for e in errors)

    root = _previs_project(tmp_path / "unregistered")
    ledger_path = root / "ledger.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    ledger["artifacts"].pop("REF-S01-C03-plate")
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
    ir, _warnings, errors, _evidence = build_previs_reference_ir(root, "S01-C03", [])
    assert ir == []
    assert any("plate" in e and "registered" in e for e in errors)


def test_previs_ir_rejects_non_current_visual_reference(tmp_path):
    root = _previs_project(tmp_path)
    ledger_path = root / "ledger.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    ledger["artifacts"]["REF-CHR-01-front"][0]["status"] = "superseded"
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")

    ir, _warnings, errors, _evidence = build_previs_reference_ir(root, "S01-C03", [])

    assert ir == []
    assert any("BN03" in e or "current" in e for e in errors)
