"""Tests for prompt_compile.py and multishot_compact profile (DES-43-MULTISHOT)."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(REPO / "video-preproduction-skills/scripts"),
    str(REPO / "scripts"),
    str(REPO / "video-production-skills"),
]

import generation_manifest as gm  # noqa: E402
import prompt_lint  # noqa: E402
from cp2.prompt_compile import compile_prompt  # noqa: E402
from cp2.prompt_parse import normalized_hash  # noqa: E402
from cp2.references import render_reference_statements  # noqa: E402


def _compact_sidecar_and_prompt(tmp_path: Path):
    facts = {
        "max_duration_s": {"value": 15, "status": "verified", "verified_at": "2026-12-06", "source": "test"},
        "aspects": {"value": ["9:16"], "status": "verified", "verified_at": "2026-12-06", "source": "test"},
        "native_audio": {"value": True, "status": "verified", "verified_at": "2026-12-06", "source": "test"},
        "dialogue_languages": {"value": ["ko"], "status": "verified", "verified_at": "2026-12-06", "source": "test"},
        "mode_reference_caps": {"value": {"r2v": {"images": 7, "videos": 0, "audio": 0, "entities": False}}, "status": "verified", "verified_at": "2026-12-06", "source": "test"},
    }
    refs = [
        {"ref": "REF-CHR-01", "label": "the tired gray-hoodie man", "role": "identity_ref", "imports": ["identity", "face"], "excludes": ["background"]},
    ]
    stmt = "\n".join(render_reference_statements(refs, "en"))
    b1 = "Korean webtoon-style 3D cartoon animation, vertical 9:16, cozy home office at night."
    b2 = f"Keep characters consistent.\n{stmt}"
    b3 = "A tired Korean man in a gray hoodie. Also a cute round orange robot."
    b4 = "180-degree desk axis."
    b5 = (
        "Shot 1\n"
        "Axis: man on left, robot on right.\n"
        "Light: soft pastel lamp.\n"
        "Beat 1\n"
        'Action: The man hands paper to the orange robot and says: "설문 초안 좀 만들어줘."\n'
        "Props: Holding a white paper form in both hands.\n"
        "Shot 2\n"
        "Beat 1\n"
        'Action: The orange robot slides the paper away, whispering: "이거 좀 해줘.."'
    )
    b6 = "Native Korean dialogue and light comedic sound effects. No background score/BGM."
    b7 = "No captions, no readable text, no watermark, no speech bubbles."
    b8 = "Fast 2-shot comedic escalation."
    markers = {f"B{i}": f"[B{i}]" for i in range(1, 9)}
    blocks = {"B1": b1, "B2": b2, "B3": b3, "B4": b4, "B5": b5, "B6": b6, "B7": b7, "B8": b8}
    prompt_text = "\n".join(f"{markers[k]}\n{blocks[k]}" for k in markers)
    fixed = {k: normalized_hash(blocks[k]) for k in ("B1", "B3", "B4", "B6", "B7")}

    side = {
        "id": "VPR-01", "version": 1, "gen": "GEN-01",
        "prompt_profile": "multishot_compact",
        "global_offset_s": 0.0, "duration_s": 8.0, "aspect": "9:16",
        "audio_path": "native", "hybrid_strategy": None,
        "prompt_language": "en", "dialogue_language": "ko",
        "screenplay": "SCR@v1", "labels": {"CHR-01": "the man", "CHR-02": "the orange robot"},
        "block_markers": markers, "fixed_block_hash": fixed,
        "model": "omni-1.2-flash", "model_facts": facts,
        "references": refs, "voice_references": {},
        "shots": [
            {"cut": "S01-C01", "t": [0.0, 4.0], "cut_audio_path": "native", "has_speech": True,
             "segments": [{"seg": "S01-C01.b1", "t": [0.0, 4.0], "dialogue": ["D001"], "speaker": "CHR-01", "onscreen": True, "intensity": 3}]},
            {"cut": "S02-C01", "t": [4.0, 8.0], "cut_audio_path": "native", "has_speech": True,
             "segments": [{"seg": "S02-C01.b1", "t": [4.0, 8.0], "dialogue": ["D002"], "speaker": "CHR-02", "onscreen": True, "intensity": 4}]},
        ],
    }
    return prompt_text, side


def test_compile_full_8block_is_verbatim(tmp_path):
    prompt_text, side = _compact_sidecar_and_prompt(tmp_path)
    side["prompt_profile"] = "full_8block"
    assert compile_prompt(prompt_text, side) == prompt_text


def test_compile_multishot_compact_strips_markers_and_meta(tmp_path):
    prompt_text, side = _compact_sidecar_and_prompt(tmp_path)
    compiled = compile_prompt(prompt_text, side)
    assert "[B1]" not in compiled
    assert "[B5]" not in compiled
    assert "only for" not in compiled
    assert "Axis:" not in compiled
    assert "Light:" not in compiled
    assert "Beat 1" not in compiled
    assert "Shot 1 (0-4s):" in compiled
    assert "Shot 2 (4-8s):" in compiled
    assert '"설문 초안 좀 만들어줘."' in compiled
    assert '"이거 좀 해줘.."' in compiled
    # DES-45 P0-2: B2 intent, B4 spatial axis, and Props/Hands are preserved; B7 negative sits at the end.
    assert "Keep characters consistent." in compiled
    assert "180-degree desk axis." in compiled
    assert "Props: Holding a white paper form in both hands." in compiled
    assert compiled.index("Shot 2 (4-8s):") < compiled.index("No captions, no readable text")


def test_prompt_lint_accepts_multishot_compact_without_axis_light(tmp_path):
    from cp2.ledger import Ledger
    (tmp_path / "01_story").mkdir(parents=True)
    scr = tmp_path / "01_story/SCR.md"
    scr.write_text("# SCR\n## S01\n- D001: 설문 초안 좀 만들어줘.\n## S02\n- D002: 이거 좀 해줘..\n", encoding="utf-8")
    book = Ledger.load(tmp_path)
    book.register("SCR", scr, 1, [])
    (tmp_path / "06_prompt").mkdir(parents=True)
    prompt_text, side = _compact_sidecar_and_prompt(tmp_path)
    gen1 = tmp_path / "06_prompt/GEN-01.json"
    gen1.write_text(json.dumps({"fixed_block_hash": side["fixed_block_hash"]}), encoding="utf-8")
    book.register("GEN-01", gen1, 1, [])
    side["fixed_block_baseline"] = "GEN-01@v1"

    findings = prompt_lint.lint("video", prompt_text, side, tmp_path)
    errors = [f for f in findings if f["severity"] == "error"]
    assert errors == [], f"unexpected errors: {errors}"


def test_freeze_gmf_writes_compiled_prompt_for_multishot_compact(tmp_path):
    from cp2.ledger import Ledger
    (tmp_path / "01_story").mkdir(parents=True)
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "05_refs").mkdir(parents=True)
    (tmp_path / "06_prompt").mkdir(parents=True)
    (tmp_path / "02_bible").mkdir(parents=True)
    chr1 = tmp_path / "02_bible/CHR-01.md"
    chr1.write_text("# CHR-01\n\n## anchor\nA tired Korean man in a gray hoodie.\n", encoding="utf-8")
    scr = tmp_path / "01_story/SCR.md"
    scr.write_text("# SCR\n## S01\n- D001: 설문 초안 좀 만들어줘.\n## S02\n- D002: 이거 좀 해줘..\n", encoding="utf-8")
    ref_img = tmp_path / "05_refs/REF-CHR-01.png"
    ref_img.write_bytes(b"PNG-CHR-01")
    book = Ledger.load(tmp_path)
    book.register("SCR", scr, 1, [])
    book.register("CHR-01", chr1, 1, [])
    book.register("REF-CHR-01", ref_img, 1, [])

    prompt_text, side = _compact_sidecar_and_prompt(tmp_path)
    gen1 = tmp_path / "06_prompt/GEN-01.json"
    gen1.write_text(json.dumps({"fixed_block_hash": side["fixed_block_hash"]}), encoding="utf-8")
    book.register("GEN-01", gen1, 1, [])
    side["fixed_block_baseline"] = "GEN-01@v1"

    vpr_path = tmp_path / "06_prompt/VPR-01.md"
    vpr_path.write_text(prompt_text, encoding="utf-8")
    map_path = tmp_path / "06_prompt/VPR-01.map.json"
    map_path.write_text(json.dumps(side), encoding="utf-8")
    refplan = {
        "gen": "GEN-01", "vpr": "VPR-01", "model": "omni-1.2-flash", "mode": "r2v",
        "slot_budget": {"images": 7, "videos": 0, "audio": 0},
        "elements": [
            {"element": "the tired gray-hoodie man", "design": "CHR-01@v1#anchor", "delivery": "reference",
             "asset": "REF-CHR-01@v1", "role": "identity_ref", "imports": ["identity", "face"], "excludes": ["background"]},
        ],
    }
    (tmp_path / "06_prompt/VPR-01.refplan.json").write_text(json.dumps(refplan), encoding="utf-8")
    (tmp_path / "04_board/index.csv").write_text("cut,characters_visible\nS01-C01,CHR-01@v1\nS02-C01,CHR-01@v1\n", encoding="utf-8")
    manifest = tmp_path / "batch.json"
    manifest.write_text(json.dumps({"index": "04_board/index.csv", "packets": [{"prompt": "06_prompt/VPR-01.md", "map": "06_prompt/VPR-01.map.json"}]}), encoding="utf-8")

    res = gm.freeze_gmf(tmp_path, manifest, batch_check=lambda r, m: {"batch": [], "packets": {"GEN-01": []}})
    assert res["ok"] is True
    gmf_data = json.loads((tmp_path / "generation-manifest-v1.json").read_text())
    gen_entry = gmf_data["gens"][0]
    assert gen_entry["compiled_path"] == "06_prompt/VPR-01.compiled.txt"
    compiled_file = tmp_path / "06_prompt/VPR-01.compiled.txt"
    assert compiled_file.is_file()
    assert gen_entry["compiled_sha256"] == hashlib.sha256(compiled_file.read_bytes()).hexdigest()
    assert gm.verify_gmf(tmp_path) == []

    # Editing compiled.txt after freeze is detected by verify_gmf.
    compiled_file.write_text("tampered", encoding="utf-8")
    assert any("compiled" in p for p in gm.verify_gmf(tmp_path))
