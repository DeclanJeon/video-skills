"""DES-94 ledger-backed reference IR for scene production emission."""
import json
from hashlib import sha256
from pathlib import Path

import pytest

from scene_reference_ir import build_reference_ir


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
