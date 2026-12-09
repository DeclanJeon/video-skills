"""Regression tests for W14 deep E2E connectivity, handoff, routing & caption repairs."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_w14_01_visual_aesthetic_implies_and_route_precedence():
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    import genre_profile as gp

    g = gp.build("지브리풍 2D 애니 만들어줘")
    assert g["axes"].get("visual_aesthetic", {}).get("values") == ["ghibli_pastoral_2d"]
    assert "R-HYBRID" in gp.ROUTE_CONTRACT

    cat = json.loads((ROOT / "references/genre-catalog.json").read_text(encoding="utf-8"))
    by_id = {it["id"]: it for it in cat["items"]}
    assert gp.build(by_id["C06-09"]["sub"] + " " + by_id["C06-09"]["keywords"])["route"] == "R-CODE-MOTION"
    assert gp.build(by_id["C11-06"]["sub"] + " " + by_id["C11-06"]["keywords"])["route"] == "R-DUB-LOCALIZE"
    assert gp.build(by_id["C11-02"]["sub"] + " " + by_id["C11-02"]["keywords"])["route"] == "R-LONG-TO-SHORTS"


def test_w14_02_rhythm_profile_map_ids_exist_in_taxonomy_v2():
    import yaml

    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    import taxonomy_v2

    tax, _ = taxonomy_v2.load()
    axis_ids = {
        ax["id"]: {it["id"] for grp in ax["groups"] for it in grp["items"]}
        for ax in tax["axes"]
    }
    rmap = yaml.safe_load((ROOT / "references/rhythm-profile-map.yaml").read_text(encoding="utf-8"))
    field_to_axis = {
        "subgenres": "subgenre",
        "formats": "format",
        "visual_aesthetics": "visual_aesthetic",
        "content_kinds": "content_kind",
        "devices": "device",
    }
    for prof, spec in (rmap.get("profiles") or {}).items():
        for field, axis in field_to_axis.items():
            for val in spec.get(field) or []:
                assert val in axis_ids[axis], f"{prof}.{field} has invalid {axis} id: {val!r}"


def test_w14_03_all_139_catalog_items_never_blocked_by_new_bucket(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_home

    cat = json.loads((ROOT / "references/genre-catalog.json").read_text(encoding="utf-8"))
    assert len(cat["items"]) == 139
    for it in cat["items"]:
        out = project_home.classify(text=it["sub"] + " " + it["keywords"], root=tmp_path)
        assert out["action"] != "new_bucket", f"{it['id']} blocked: {out}"


def test_w14_04_skill_md_catalog_count_and_mg37():
    assert "139소분류" in (ROOT / "SKILL.md").read_text(encoding="utf-8")
    tax_csv = (ROOT / "references/motion-infographic-taxonomy.csv").read_text(encoding="utf-8")
    mg37 = [ln for ln in tax_csv.splitlines() if ln.startswith("MG-37,")][0]
    assert "science_why_mystery" not in mg37 and "counterfactual_life_sim" not in mg37


def test_w14_05_stage_bridge_direct_advance_and_hybrid_stills(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stage_bridge

    proj = tmp_path / "proj"
    (proj / "00_brief").mkdir(parents=True)
    (proj / "00_brief/index.json").write_text(json.dumps({"route": "R-BRANDED-SHORTS-EDIT"}), encoding="utf-8")
    adv = stage_bridge.advance(project=proj, goal="final", endpoint="full", genre=None)
    assert adv["action"] == "direct_route" and adv["all_passed"] is True

    (proj / "07_takes/hybrid_stills").mkdir(parents=True)
    (proj / "07_takes/hybrid_stills/STILL-S01-C01.mp4").write_bytes(b"mp4")
    insp = stage_bridge.inspect_project(proj)
    assert insp["artifacts"]["takes"] is False


def test_w14_06_cp2_ledger_preserves_foreign_postproduction(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    from cp2.ledger import Ledger

    (tmp_path / "ledger.json").write_text(
        json.dumps({"schema_version": 1, "artifacts": {}, "postproduction": {"job": 1}}),
        encoding="utf-8",
    )
    led = Ledger.load(tmp_path)
    led._save({})
    saved = json.loads((tmp_path / "ledger.json").read_text(encoding="utf-8"))
    assert saved.get("postproduction") == {"job": 1}


def test_w14_07_voice_consistency_reads_canonical_state_and_audio_history_retry(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "video-production-skills/scripts"))
    sys.path.insert(0, str(ROOT / "video-production-skills"))
    import check_voice_consistency as cvc

    ledger_p = tmp_path / "production-ledger.json"
    ledger_p.write_text(json.dumps({
        "production": {
            "batch": {"clips": [{"id": "GEN-01", "shots": ["S01-C01"]}]},
            "selections": [{
                "valid": True,
                "review": {"verdict": "accepted"},
                "take": {"id": "TK-1", "clip_id": "GEN-01", "asset": {"path": "07_takes/gen01.mp4"}},
            }],
        }
    }), encoding="utf-8")
    tmap = cvc._ledger_take_map(ledger_p)
    assert tmap["GEN-01"] == "07_takes/gen01.mp4"
    assert tmap["S01-C01"] == "07_takes/gen01.mp4"


def test_w14_08_project_pro_to_post_validates_against_intake_request(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "scripts"))
    sys.path.insert(0, str(ROOT / "video-postproduction-skills"))
    import project_pro_to_post
    from postproduction.intake_models import IntakeRequest

    (tmp_path / "09_delivery").mkdir()
    (tmp_path / "production-ledger.json").write_text(
        json.dumps({"production": {"batch": {"id": "B1", "revision": 2, "clips": [{"id": "C1", "audio_path": "native", "has_speech": True}]}}}),
        encoding="utf-8",
    )
    (tmp_path / "handoff.json").write_text(
        json.dumps({"batch_id": "B1", "audio_path": "native", "delivery_aspect": ["r16_9", "r9_16"], "vertical_mode": "dual"}),
        encoding="utf-8",
    )
    (tmp_path / "09_delivery/edit-brief.json").write_text("{}", encoding="utf-8")
    (tmp_path / "09_delivery/edit-authority.json").write_text("{}", encoding="utf-8")
    (tmp_path / "09_delivery/delivery-profile.json").write_text("{}", encoding="utf-8")
    code, res = project_pro_to_post.project_pro_to_post(tmp_path)
    assert code == 0, res
    req = IntakeRequest.model_validate_json((tmp_path / "post-intake-request-v1.json").read_text(encoding="utf-8"))
    assert req.schema_pin.version == "1"
    assert req.schema_pin.path == ".post-intake/production-models.py"
    assert req.delivery_aspect == ("r16_9", "r9_16")


def test_w14_10_selector_190_combos_and_karaoke_multiline():
    sys.path.insert(0, str(ROOT / "video-postproduction-skills/caption-direction/assets"))
    sys.path.insert(0, str(ROOT / "video-postproduction-skills/caption-direction/scripts"))
    from caption_design.selector import SHORTS_ROUTING, LONGFORM_ROUTING, select_kit
    from caption_design.profiles import load_profile
    from caption_design.motion_presets import load_motion_preset
    from build_ass import build_ass_text
    import render_caption_pngs  # noqa: F401

    for region in ("kr", "us_global", "jp", "cn_tw", "eu_broadcast"):
        for fmt, table in (("shorts", SHORTS_ROUTING), ("longform", LONGFORM_ROUTING)):
            for genre in table:
                select_kit(format_kind=fmt, genre=genre, region=region)

    ass_k, _ = build_ass_text(
        {"pages": [{"start": 0.0, "end": 1.6, "lines": ["첫째 줄", "둘째 줄"], "words": [
            {"text": "첫째", "start": 0.0, "end": 0.4}, {"text": "줄", "start": 0.4, "end": 0.8},
            {"text": "둘째", "start": 0.8, "end": 1.2}, {"text": "줄", "start": 1.2, "end": 1.6},
        ]}]},
        load_profile("shorts-ko-impact-vo"),
        mode="vo",
        motion=load_motion_preset("motion-karaoke-flow"),
    )
    assert "\\N" in ass_k and "\\kf" in ass_k


def test_w14_11_repair_cli_commands_exposed():
    for cmd in ("repair-plan", "repair-splice", "repair-qa"):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "video-postproduction-skills/scripts/postproduction.py"), cmd, "--help"],
            cwd=str(ROOT / "video-postproduction-skills"),
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"{cmd} failed: {proc.stderr}"
