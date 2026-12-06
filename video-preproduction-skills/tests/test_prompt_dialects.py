"""Tests for provider dialect slot mapping and refplan slot_index (DES-45)."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(REPO / "video-preproduction-skills/scripts"),
    str(REPO / "scripts"),
]

import refplan_check  # noqa: E402
from cp2.prompt_compile import compile_prompt  # noqa: E402
from cp2.prompt_dialects import render_slot_mappings  # noqa: E402


def _sample_sidecar_and_refplan():
    side = {
        "prompt_profile": "multishot_compact",
        "provider_dialect": "seedance",
        "prompt_language": "en",
        "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
        "references": [
            {"ref": "REF-LOC-01", "label": "mossy forest clearing", "role": "location_ref",
             "imports": ["background", "lighting"], "excludes": ["identity"]},
            {"ref": "REF-CHR-01", "label": "forest archer hero", "role": "identity_ref",
             "imports": ["identity", "face"], "excludes": ["background"]},
        ],
        "shots": [
            {"cut": "S01-C01", "t": [0.0, 3.0], "segments": []},
        ],
    }
    refplan = {
        "gen": "GEN-01",
        "vpr": "VPR-01@v1",
        "model": "seedance-2.5",
        "mode": "r2v",
        "slot_budget": {"images": 4, "videos": 0, "audio": 0},
        "elements": [
            {"element": "forest clearing", "design": "LOC-01@v1#prompt", "delivery": "reference",
             "asset": "REF-LOC-01@v1", "slot_index": 2, "role": "location_ref",
             "imports": ["background", "lighting"], "excludes": ["identity"]},
            {"element": "archer hero", "design": "CHR-01@v1#anchor", "delivery": "reference",
             "asset": "REF-CHR-01@v1", "slot_index": 1, "role": "identity_ref",
             "imports": ["identity", "face"], "excludes": ["background"]},
        ],
    }
    return side, refplan


def test_seedance_dialect_orders_by_slot_index():
    side, refplan = _sample_sidecar_and_refplan()
    lines = render_slot_mappings(side, refplan, dialect="seedance", lang="en")
    assert len(lines) == 2
    assert lines[0].startswith("@image1 (forest archer hero): use only for identity, face; do not copy background.")
    assert lines[1].startswith("@image2 (mossy forest clearing): use only for background, lighting; do not copy identity.")


def test_flow_and_kling_dialects():
    side, refplan = _sample_sidecar_and_refplan()
    flow_lines = render_slot_mappings(side, refplan, dialect="flow_r2v", lang="en")
    kling_lines = render_slot_mappings(side, refplan, dialect="kling", lang="en")
    assert flow_lines[0].startswith("[Image 1] forest archer hero:")
    assert kling_lines[0].startswith("<<<image_1>>> forest archer hero:")


def test_compile_prompt_includes_seedance_slot_mappings():
    side, refplan = _sample_sidecar_and_refplan()
    vpr = (
        "[B1]\n30s photorealistic forest action, 16:9.\n"
        "[B2]\nKeep identity locked.\n"
        "[B3]\nDark green ranger jacket.\n"
        "[B4]\nWoodland clearing.\n"
        "[B5]\nShot 1\nBeat 1\nAction: Hero draws his bow.\n"
        "[B6]\nBowstring snap and forest wind. No background score/BGM.\n"
        "[B7]\nNo captions, no text, no watermark.\n"
        "[B8]\nHeroic intervention.\n"
    )
    compiled = compile_prompt(vpr, side, refplan=refplan)
    assert "@image1 (forest archer hero)" in compiled
    assert "@image2 (mossy forest clearing)" in compiled


def test_refplan_check_rejects_duplicate_or_nonpositive_slot_index():
    side, refplan = _sample_sidecar_and_refplan()
    refplan["elements"][0]["slot_index"] = 1  # duplicate with element 1
    findings = refplan_check.check_refplan(refplan, side, [{"cut": "S01-C01", "characters_visible": "CHR-01@v1", "location": "LOC-01@v1"}])
    assert any(f["code"] == "RP0" and "slot_index" in f["message"] for f in findings)

    refplan["elements"][0]["slot_index"] = 0
    findings2 = refplan_check.check_refplan(refplan, side, [{"cut": "S01-C01", "characters_visible": "CHR-01@v1", "location": "LOC-01@v1"}])
    assert any(f["code"] == "RP0" and "slot_index" in f["message"] for f in findings2)


def test_action_timeline_profile_compiles_sections_and_tempo():
    side, refplan = _sample_sidecar_and_refplan()
    side["prompt_profile"] = "action_timeline"
    side["shots"] = [
        {"cut": "S01-C01", "t": [0.0, 3.0], "beat_title": "AMBUSH", "tempo": "normal", "segments": []},
        {"cut": "S01-C02", "t": [3.0, 6.0], "beat_title": "ARROW SLOW MOTION", "tempo": "slow_motion", "segments": []},
    ]
    vpr = (
        "[B1]\n30s photorealistic Hollywood action sequence, 16:9.\n"
        "[B2]\nHero intervenes to save the traveler.\n"
        "[B3]\nProtagonist in dark green ranger jacket with recurve bow.\n"
        "[B4]\nMossy forest clearing with giant oak tree on screen right.\n"
        "[B5]\nShot 1\nBeat 1\nAction: Bandits surround the traveler.\nProps: Tan leather bag.\n"
        "Shot 2\nBeat 1\nAction: Macro of fingers releasing the bowstring.\nProps: Wooden recurve bow.\n"
        "[B6]\nBowstring snap and forest ambience. No background score/BGM.\n"
        "[B7]\nNo captions, no text, no watermark. Use slow motion selectively.\n"
        "[B8]\nMaintain identity and prop continuity.\n"
    )
    compiled = compile_prompt(vpr, side, refplan=refplan)
    assert "VISUAL REFERENCES" in compiled
    assert "@image1 (forest archer hero)" in compiled
    assert "CAST AND SETTING LOCK" in compiled
    assert "TIMELINE" in compiled
    assert "00:00–00:03 | AMBUSH" in compiled
    assert "00:03–00:06 | ARROW SLOW MOTION [slow_motion]" in compiled
    assert "Props: Wooden recurve bow." in compiled
    assert "AUDIO" in compiled
    assert "CONTINUITY AND NEGATIVE PROMPT" in compiled


def test_prompt_lint_l29_crowding_and_l20_slomo_contradiction(tmp_path):
    import prompt_lint
    from cp2.ledger import Ledger
    (tmp_path / "06_prompt").mkdir(parents=True)
    book = Ledger.load(tmp_path)
    gen1 = tmp_path / "06_prompt/GEN-01.json"
    markers = {f"B{i}": f"[B{i}]" for i in range(1, 9)}
    blocks = {
        "B1": "30s action, 16:9.",
        "B2": "Use the bandit group photo only for identity; do not copy background.",
        "B3": "Four bandits.",
        "B4": "Forest clearing.",
        "B5": "Shot 1\nBeat 1\nAction: Hero leaps in slow motion.\nProps: Wooden bow.",
        "B6": "Footsteps and wind. No background score/BGM.",
        "B7": "No captions, no text, no watermark, no slow motion.",
        "B8": "Action rescue.",
    }
    from cp2.prompt_parse import normalized_hash
    fixed = {k: normalized_hash(blocks[k]) for k in ("B1", "B3", "B4", "B6", "B7")}
    gen1.write_text(json.dumps({"fixed_block_hash": fixed}), encoding="utf-8")
    book.register("GEN-01", gen1, 1, [])
    vpr = "\n".join(f"{markers[k]}\n{blocks[k]}" for k in markers)
    side = {
        "gen": "GEN-01", "duration_s": 3.0, "aspect": "16:9", "audio_path": "native",
        "prompt_profile": "action_timeline", "block_markers": markers, "fixed_block_hash": fixed,
        "fixed_block_baseline": "GEN-01@v1",
        "references": [{"ref": "REF-GRP-01", "label": "the bandit group photo", "role": "identity_ref",
                        "cast_count": 4, "imports": ["identity"], "excludes": ["background"]}],
        "shots": [{"cut": "S01-C01", "t": [0.0, 3.0], "tempo": "slow_motion", "segments": []}],
    }
    findings = prompt_lint.lint("video", vpr, side, tmp_path)
    codes = {(f["code"], f["severity"]) for f in findings}
    assert ("L29", "warning") in codes
    assert ("L20", "error") in codes


def test_prompt_lint_l30_single_hand_prop_duplication_guard(tmp_path):
    import prompt_lint
    from cp2.ledger import Ledger
    from cp2.prompt_parse import normalized_hash
    (tmp_path / "06_prompt").mkdir(parents=True)
    book = Ledger.load(tmp_path)
    markers = {f"B{i}": f"[B{i}]" for i in range(1, 9)}

    ver = 0

    def _run(b5_text: str):
        nonlocal ver
        ver += 1
        blocks = {
            "B1": "8s realistic scene, 16:9.",
            "B2": "Keep hand props strictly consistent.",
            "B3": "Traveler in dark coat.",
            "B4": "Quiet hallway.",
            "B5": b5_text,
            "B6": "Footsteps only. No background score/BGM.",
            "B7": "No captions, no text, no watermark, no duplicated props.",
            "B8": "Single continuous movement.",
        }
        fixed = {k: normalized_hash(blocks[k]) for k in ("B1", "B3", "B4", "B6", "B7")}
        gen1 = tmp_path / "06_prompt/GEN-01.json"
        gen1.write_text(json.dumps({"fixed_block_hash": fixed}), encoding="utf-8")
        book.register("GEN-01", gen1, ver, [])
        vpr = "\n".join(f"{markers[k]}\n{blocks[k]}" for k in markers)
        side = {
            "gen": "GEN-01", "duration_s": 4.0, "aspect": "16:9", "audio_path": "native",
            "prompt_profile": "multishot_compact", "block_markers": markers, "fixed_block_hash": fixed,
            "fixed_block_baseline": f"GEN-01@v{ver}", "references": [],
            "shots": [{"cut": "S01-C01", "t": [0.0, 4.0], "segments": []}],
        }
        return prompt_lint.lint("video", vpr, side, tmp_path)

    # Single hand holding prop without opposite-hand state triggers L30 warning
    f_warn = _run("Shot 1\nBeat 1\nAction: Character walks forward.\nProps: Umbrella held in left hand.")
    assert ("L30", "warning") in {(f["code"], f["severity"]) for f in f_warn}

    # Explicit opposite-hand state clears L30
    f_ok = _run("Shot 1\nBeat 1\nAction: Character walks forward.\nProps: Single umbrella held in left hand; right hand empty.")
    assert not any(f["code"] == "L30" for f in f_ok)


def test_prompt_lint_l10_provider_policy_warnings(tmp_path):
    import prompt_lint
    from cp2.ledger import Ledger
    from cp2.prompt_parse import normalized_hash
    (tmp_path / "06_prompt").mkdir(parents=True)
    book = Ledger.load(tmp_path)
    markers = {f"B{i}": f"[B{i}]" for i in range(1, 9)}
    blocks = {
        "B1": "15s action sequence, 16:9.",
        "B2": "Use the protagonist portrait only for identity; do not copy background.",
        "B3": "Protagonist in jacket.",
        "B4": "Open courtyard.",
        "B5": "Shot 1\nBeat 1\nAction: Protagonist delivers a flying kick toward the challenger.\nProps: Both hands empty.",
        "B6": "Footsteps and wind. No background score/BGM.",
        "B7": "No captions, no text, no watermark.",
        "B8": "Clean martial arts beat.",
    }
    fixed = {k: normalized_hash(blocks[k]) for k in ("B1", "B3", "B4", "B6", "B7")}
    gen1 = tmp_path / "06_prompt/GEN-01.json"
    gen1.write_text(json.dumps({"fixed_block_hash": fixed}), encoding="utf-8")
    book.register("GEN-01", gen1, 1, [])
    vpr = "\n".join(f"{markers[k]}\n{blocks[k]}" for k in markers)
    today = __import__("datetime").date.today().isoformat()
    side = {
        "gen": "GEN-01", "duration_s": 15.0, "aspect": "16:9", "audio_path": "native",
        "prompt_profile": "action_timeline", "block_markers": markers, "fixed_block_hash": fixed,
        "fixed_block_baseline": "GEN-01@v1",
        "model_facts": {
            "max_duration_s": {"value": 15, "status": "verified", "verified_at": today, "source": "test"},
            "aspects": {"value": ["16:9"], "status": "verified", "verified_at": today, "source": "test"},
            "native_audio": {"value": True, "status": "verified", "verified_at": today, "source": "test"},
            "external_face_ref_allowed": {"value": False, "status": "verified", "verified_at": today, "source": "test"},
            "combat_weapon_policy": {"value": "strict", "status": "verified", "verified_at": today, "source": "test"},
        },
        "references": [{"ref": "REF-CHR-01", "label": "the protagonist portrait", "role": "identity_ref",
                        "imports": ["identity"], "excludes": ["background"]}],
        "shots": [{"cut": "S01-C01", "t": [0.0, 15.0], "segments": []}],
    }
    findings = prompt_lint.lint("video", vpr, side, tmp_path)
    l10_warns = [f["message"] for f in findings if f["code"] == "L10" and f["severity"] == "warning"]
    assert any("external_face_ref_allowed=false" in m for m in l10_warns)
    assert any("combat_weapon_policy=strict" in m for m in l10_warns)
