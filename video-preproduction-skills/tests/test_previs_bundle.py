"""DES-39: motion classification, reference selection, prompt compile/lint, bundle checks."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from cp2.ledger import Ledger
from previs_v2v import bundle

CUT = "S01-C03"


def spec_shot(kfs, lens=35, frames=120):
    return {"id": CUT, "duration_frames": frames, "camera": {"keyframes": kfs, "interpolation": "linear", "lens_mm": lens}}


def kf(frame, pos, tgt=(0, 0, 1)):
    return {"frame": frame, "position": list(pos), "target": list(tgt)}


# ---- motion classification (DES-39 §4)
@pytest.mark.parametrize("kfs,move,parallax", [
    ([kf(0, (0, -5, 1.6)), kf(119, (0, -5, 1.6))], "static", False),
    ([kf(0, (0, -5, 1.6)), kf(119, (0, -2, 1.6))], "dolly", False),
    ([kf(0, (-2, -5, 1.6), (-2, 0, 1)), kf(119, (2, -5, 1.6), (2, 0, 1))], "truck", False),
    ([kf(0, (0, -5, 1.6), (-1, 0, 1)), kf(119, (0, -5, 1.6), (1, 0, 1))], "pan", False),
    ([kf(0, (0, -5, 1.6), (0, 0, 0)), kf(119, (0, -5, 1.6), (0, 0, 2))], "tilt", False),
    ([kf(0, (5, 0, 1.6)), kf(119, (0, 5, 1.6))], "orbit", True),
    ([kf(0, (0, -5, 1.0)), kf(119, (0, -5, 4.0))], "crane", True),
    ([kf(0, (0, -5, 1.6), (0, 0, 1)), kf(119, (3, -5, 1.6), (1, 0, 1))], "track", True),
    ([kf(0, (-2, -5, 1.6)), kf(119, (2, -5, 1.6))], "orbit", True),         # aim locked on one point: an arc
])
def test_camera_move_types(kfs, move, parallax):
    info = bundle.classify_motion(spec_shot(kfs), None, fps=24)
    assert info["camera_move"] == move and info["parallax"] is parallax


def test_zoom_only_and_duration():
    shot = spec_shot([{"frame": 0, "position": [0, -5, 1], "target": [0, 0, 1], "lens_mm": 24},
                      {"frame": 119, "position": [0, -5, 1], "target": [0, 0, 1], "lens_mm": 70}])
    info = bundle.classify_motion(shot, None, fps=24)
    assert info["camera_move"] == "zoom" and info["duration_s"] == 5.0


def test_classes_and_recommended_mode():
    still = spec_shot([kf(0, (0, -5, 1.6)), kf(119, (0, -5, 1.6))])
    moving = spec_shot([kf(0, (0, -5, 1.6)), kf(119, (0, -2, 1.6))])
    walk = {"mannequins": {"CHR-01": {"facing_deg": 90, "gait": "walk"}}}
    assert bundle.classify_motion(still, None, fps=24)["class"] == "M0"
    assert bundle.classify_motion(still, None, fps=24)["recommended_mode"] == "i2v"
    assert bundle.classify_motion(moving, None, fps=24)["class"] == "M1"
    assert bundle.classify_motion(moving, None, fps=24)["recommended_mode"] == "previs_v2v"
    m2 = bundle.classify_motion(still, walk, fps=24)
    assert m2["class"] == "M2" and m2["recommended_mode"] == "previs_v2v"
    idle = {"mannequins": {"CHR-01": {"facing_deg": 90, "gait": "idle"}}}
    assert bundle.classify_motion(still, idle, fps=24)["class"] == "M0"


def test_risk_makes_m3_and_recommends_i2v_unless_accepted():
    moving = spec_shot([kf(0, (0, -5, 1.6)), kf(119, (0, -2, 1.6))])
    info = bundle.classify_motion(moving, None, fps=24, risk=["fast_action"])
    assert info["class"] == "M3" and info["recommended_mode"] == "i2v" and info["reasons"]
    kept = bundle.classify_motion(moving, None, fps=24, risk=["fast_action"], accepted_risk="사용자: 위험 알고 유지")
    assert kept["class"] == "M3" and kept["recommended_mode"] == "previs_v2v"
    crowd = {"mannequins": {f"CHR-0{i}": {"gait": "walk"} for i in (1, 2, 3)}}
    assert bundle.classify_motion(moving, crowd, fps=24)["class"] == "M3"


# ---- reference selection (DES-39 §5.1)
def cand(role, asset, sha, subject=None):
    return {"role": role, "asset": asset, "path": f"{asset}.png", "sha256": sha, "subject": subject}


def test_panel_first_then_identities_location_prop_style_in_priority_order():
    refs, dropped = bundle.select_refs([
        cand("style_ref", "REF-STY-01", "e"), cand("prop_state", "REF-PRP-01", "d"),
        cand("location_ref", "REF-LOC-01", "c"), cand("identity_ref", "REF-CHR-01", "b", "CHR-01"),
        cand("start_continuity", "REF-PANEL", "a")])
    assert [r["asset"] for r in refs] == ["REF-PANEL", "REF-CHR-01", "REF-LOC-01", "REF-PRP-01", "REF-STY-01"]
    assert [r["slot"] for r in refs] == [1, 2, 3, 4, 5] and dropped == []


def test_over_cap_drops_lowest_priority_and_records_text_anchor_delivery():
    items = [cand("start_continuity", "REF-PANEL", "a")] + [cand("identity_ref", f"REF-CHR-0{i}", f"i{i}", f"CHR-0{i}") for i in (1, 2, 3)] \
        + [cand("location_ref", "REF-LOC-01", "l"), cand("prop_state", "REF-PRP-01", "p")]
    refs, dropped = bundle.select_refs(items)
    assert len(refs) == 5 and refs[0]["role"] == "start_continuity"
    assert [d["asset"] for d in dropped] == ["REF-PRP-01"] and dropped[0]["reason"] == "slot_cap"
    assert dropped[0]["delivered_as"] == "text_anchor"


def test_panel_is_never_dropped_and_extra_identities_are_demoted():
    items = [cand("identity_ref", f"REF-CHR-0{i}", f"i{i}", f"CHR-0{i}") for i in (1, 2, 3, 4)] + [cand("start_continuity", "REF-PANEL", "a")]
    refs, dropped = bundle.select_refs(items)
    assert refs[0]["asset"] == "REF-PANEL"
    assert [d["asset"] for d in dropped] == ["REF-CHR-04"] and dropped[0]["reason"] == "identity_cap"


def test_one_identity_per_subject_and_duplicate_bytes_are_dropped():
    items = [cand("start_continuity", "REF-PANEL", "a"), cand("identity_ref", "REF-CHR-01-front", "b", "CHR-01"),
             cand("identity_ref", "REF-CHR-01-side", "c", "CHR-01"), cand("location_ref", "REF-LOC-01", "b")]
    refs, dropped = bundle.select_refs(items)
    assert [r["asset"] for r in refs] == ["REF-PANEL", "REF-CHR-01-front"]
    assert {d["asset"]: d["reason"] for d in dropped} == {"REF-CHR-01-side": "subject_duplicate", "REF-LOC-01": "duplicate_bytes"}


def test_video_and_audio_roles_are_not_image_candidates():
    refs, _ = bundle.select_refs([cand("camera_motion", "REF-PLATE", "x"), cand("audio_ambience_ref", "REF-AMB", "y"),
                                  cand("start_continuity", "REF-PANEL", "a")])
    assert [r["asset"] for r in refs] == ["REF-PANEL"]


# ---- prompt compile and lint (DES-39 §6)
def ctx(**over):
    base = dict(
        motion={"camera_move": "dolly", "duration_s": 5.0, "parallax": False},
        subjects=[{"id": "CHR-01", "name": "the shopkeeper", "facing": "toward the camera", "action": "walks from left to right"}],
        refs=[{"slot": 1, "role": "start_continuity", "asset": "REF-PANEL", "path": "05_sheet/p.png", "sha256": "a" * 64},
              {"slot": 2, "role": "identity_ref", "asset": "REF-CHR-01-front", "path": "05_sheet/c.png", "sha256": "b" * 64, "subject": "CHR-01",
               "imports": ["identity", "face"], "excludes": ["costume", "background"]}],
        dropped=[], appearance="worn cotton apron under fluorescent light")
    base.update(over)
    return base


def test_compiled_prompt_has_four_blocks_in_order_and_binds_every_slot():
    text = bundle.compile_prompt(**ctx())
    order = [text.index(k) for k in ("Follow the source video exactly", "Image 1", "Image 2", "Appearance and light", "The source video is a gray proxy")]
    assert order == sorted(order)
    assert "dollies" in text and "5 seconds" in text
    assert "The shopkeeper walks from left to right, facing toward the camera" in text
    assert "use it for identity, face only" in text and "do not take costume, background" in text
    assert bundle.lint_prompt(text, **{k: v for k, v in ctx().items() if k in ("motion", "subjects", "refs")}) == []


def test_dropped_refs_are_delivered_as_text_in_the_appearance_block():
    c = ctx(dropped=[{"asset": "REF-PRP-02", "role": "prop_state", "reason": "slot_cap", "delivered_as": "text_anchor", "text": "a red enamel cup"}])
    assert "a red enamel cup" in bundle.compile_prompt(**c)


def test_compile_is_deterministic():
    assert bundle.compile_prompt(**ctx()) == bundle.compile_prompt(**ctx())


def lint(text, **over):
    c = ctx(**over)
    return {f["code"] for f in bundle.lint_prompt(text, motion=c["motion"], subjects=c["subjects"], refs=c["refs"])}


def test_lint_flags_each_defect():
    good = bundle.compile_prompt(**ctx())
    assert lint(good) == set()
    assert "BN-P01" in lint(good.replace("Image 2", "Picture 2"))
    assert "BN-P02" in lint(good.replace("facing toward the camera", "standing"))
    assert "BN-P03" in lint(good.replace("dollies", "moves"))
    assert "BN-P04" in lint(good.replace("gray proxy", "reference"))
    assert "BN-P05" in lint(good + " see 05_sheet/p.png")
    assert "BN-P05" in lint(good + " " + "a" * 12)
    assert "BN-P06" in lint(good + " with a sad piano soundtrack")
    assert "BN-P07" in {f["code"] for f in bundle.lint_prompt(good, motion=ctx()["motion"], subjects=ctx()["subjects"], refs=ctx()["refs"], prompt_chars_max=50)}


# ---- project fixture for bundle build/check
def png(name: str) -> bytes:
    return b"\x89PNG" + name.encode()


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    root = tmp_path
    board = root / "04_board"
    cd = board / "previs" / CUT
    (board / "previs" / "specs").mkdir(parents=True)
    cd.mkdir(parents=True)
    (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}), encoding="utf-8")
    (board / "index.csv").write_text(f"cut,render_mode,previs_ref\n{CUT},previs_v2v,CAM-03@v2\n", encoding="utf-8")
    spec = {"fps": 24, "resolution": [1280, 720], "shots": [spec_shot([kf(0, (0, -5, 1.6)), kf(119, (0, -2, 1.6))])]}
    (board / "previs" / "specs" / "CAM-03@v2.json").write_text(json.dumps(spec), encoding="utf-8")
    (board / "previs" / "specs" / "CAM-03@v2.extras.json").write_text(
        json.dumps({"mannequins": {"CHR-01": {"facing_deg": 90, "gait": "walk"}}}), encoding="utf-8")
    plate = cd / f"plate_{CUT}.mp4"
    plate.write_bytes(b"plate")
    (cd / "plate_meta.json").write_text(json.dumps({"plate_sha256": hashlib.sha256(b"plate").hexdigest(), "engine": "BONEDRY",
                                                    "spec": "04_board/previs/specs/CAM-03@v2.json", "frames": 120, "fps": 24}), encoding="utf-8")
    book = Ledger.load(root)
    elements = []
    for ident, role, subj in (("REF-S01-C03-panel", "start_continuity", None), ("REF-CHR-01-front", "identity_ref", "CHR-01"),
                              ("REF-LOC-01-view-front", "location_ref", None)):
        f = root / "05_sheet" / f"{ident}.png"
        f.parent.mkdir(exist_ok=True)
        f.write_bytes(png(ident))
        book.register(ident, f.relative_to(root), 1, [])
        elements.append({"element": ident, "design": f"{subj or 'LOC-01'}@v1", "delivery": "reference", "asset": f"{ident}@v1", "role": role,
                         "imports": ["identity"], "excludes": ["background"]})
    (root / "06_prompt").mkdir()
    (root / "06_prompt" / "VPR-01.refplan.json").write_text(json.dumps({"gen": "GEN-01", "vpr": "VPR-01@v1", "elements": elements}), encoding="utf-8")
    (cd / "bundle-input.json").write_text(json.dumps({
        "cut": CUT, "gen": "GEN-01", "refplan": "06_prompt/VPR-01.refplan.json",
        "subjects": [{"id": "CHR-01", "name": "the shopkeeper", "facing": "to the right of the frame", "action": "walks from left to right"}],
        "appearance": "worn apron, fluorescent light", "risk": [], "accepted_risk": None}), encoding="utf-8")
    return root


def test_build_bundle_writes_files_and_selects_refs_from_the_refplan(project):
    result = bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    assert result["findings"] == [], result
    cd = project / "04_board/previs" / CUT
    data = json.loads((cd / "motion-bundle.json").read_text(encoding="utf-8"))
    assert data["format"] == "motion-bundle/1" and data["mode"] == "previs_v2v"
    assert [r["role"] for r in data["refs"]] == ["start_continuity", "identity_ref", "location_ref"]
    assert data["motion"]["class"] == "M2" and data["motion"]["camera_move"] == "dolly"
    assert data["motion"]["plate"]["sha256"] == hashlib.sha256(b"plate").hexdigest()
    prompt = (cd / "v2v_prompt.txt").read_text(encoding="utf-8")
    assert hashlib.sha256(prompt.encode("utf-8")).hexdigest() == data["prompt"]["sha256"]
    assert "Image 3" in prompt
    assert {"artifact": f"REF-{CUT}-plate", "path": f"04_board/previs/{CUT}/plate_{CUT}.mp4"} in result["register_candidates"]
    assert bundle.check_bundle(project, CUT) == []


def test_build_bundle_blocks_on_changed_reference_bytes(project):
    (project / "05_sheet/REF-CHR-01-front.png").write_bytes(b"tampered")
    result = bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    assert any(f["code"] == "BN03" for f in result["findings"])
    assert not (project / "04_board/previs" / CUT / "motion-bundle.json").exists()


def test_build_bundle_needs_the_plate_and_the_input(project):
    cd = project / "04_board/previs" / CUT
    (cd / "bundle-input.json").unlink()
    assert any(f["code"] == "BN01" for f in bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")["findings"])


def test_check_bundle_detects_changes_after_the_build(project):
    bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    cd = project / "04_board/previs" / CUT
    (cd / f"plate_{CUT}.mp4").write_bytes(b"other")
    assert "BN02" in {f["code"] for f in bundle.check_bundle(project, CUT)}
    (cd / f"plate_{CUT}.mp4").write_bytes(b"plate")
    (cd / "v2v_prompt.txt").write_text("edited", encoding="utf-8")
    assert "BN07" in {f["code"] for f in bundle.check_bundle(project, CUT)}


def test_check_bundle_requires_the_panel_in_slot_one_and_a_reason_for_zero_refs(project):
    bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    cd = project / "04_board/previs" / CUT
    path = cd / "motion-bundle.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["refs"] = data["refs"][1:]
    path.write_text(json.dumps(data), encoding="utf-8")
    codes = {f["code"] for f in bundle.check_bundle(project, CUT)}
    assert "BN05" in codes
    data["refs"] = []
    path.write_text(json.dumps(data), encoding="utf-8")
    assert "BN04" in {f["code"] for f in bundle.check_bundle(project, CUT)}


def test_silently_dropped_ref_is_a_finding(project):
    bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    path = project / "04_board/previs" / CUT / "motion-bundle.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["dropped"] = [{"asset": "REF-X", "role": "prop_state", "reason": "slot_cap"}]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert "BN06" in {f["code"] for f in bundle.check_bundle(project, CUT)}


def test_m3_needs_an_accepted_risk(project):
    cd = project / "04_board/previs" / CUT
    inp = json.loads((cd / "bundle-input.json").read_text(encoding="utf-8"))
    inp["risk"] = ["hand_closeup"]
    (cd / "bundle-input.json").write_text(json.dumps(inp), encoding="utf-8")
    result = bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    assert any(f["code"] == "BN08" for f in result["findings"])
    inp["accepted_risk"] = "사용자: 클로즈업 위험 알고 진행"
    (cd / "bundle-input.json").write_text(json.dumps(inp), encoding="utf-8")
    assert bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")["findings"] == []


# ---- QA regressions found while preparing the real run (spec subject_tracks and boolean gait)
def test_boolean_gait_false_is_not_motion_and_true_is():
    still = spec_shot([kf(0, (0, -5, 1.6)), kf(119, (0, -5, 1.6))])
    assert bundle.classify_motion(still, {"mannequins": {"CH01": {"gait": False}}}, fps=24)["class"] == "M0"
    assert bundle.classify_motion(still, {"mannequins": {"CH01": {"gait": True}}}, fps=24)["class"] == "M2"


def test_spec_subject_track_counts_as_a_moving_subject_even_without_gait():
    shot = spec_shot([kf(0, (0, -5, 1.6)), kf(119, (0, -5, 1.6))])
    shot["subject_tracks"] = [{"subject_id": "CH01", "interpolation": "linear",
                               "keyframes": [{"frame": 0, "position": [-2, 0, 0]}, {"frame": 119, "position": [2, 0, 0]}]}]
    info = bundle.classify_motion(shot, None, fps=24)
    assert info["class"] == "M2" and info["moving_subjects"] == ["CH01"]
    shot["subject_tracks"][0]["keyframes"][1]["position"] = [-2, 0, 0]          # a track that does not go anywhere
    assert bundle.classify_motion(shot, None, fps=24)["class"] == "M0"


def test_prompt_is_a_single_line_with_capitalised_sentences_and_lint_still_matches():
    # real run 2026-12-05: Flow's one-line prompt box does not keep newlines and gflow refused the submit
    # ("Flow UI selector drift: the prompt box holds ... not the edit prompt"), so the prompt has no line breaks
    text = bundle.compile_prompt(**ctx())
    assert "\n" not in text and "\r" not in text and "  " not in text
    for sentence in text.split(". "):
        assert sentence[0].isupper(), sentence
    assert "The shopkeeper walks from left to right, facing toward the camera." in text
    c = ctx()
    assert bundle.lint_prompt(text, motion=c["motion"], subjects=c["subjects"], refs=c["refs"]) == []


# ---- camera move magnitude (real run 2026-12-05: "dollies" alone produced only 3-9% growth where the spec says 30%)
def test_dolly_magnitude_is_computed_from_the_spec_and_stated_in_the_prompt():
    info = bundle.classify_motion(spec_shot([kf(0, (0, -6, 1.5), (0, 0, 1.0)), kf(119, (0, -4.6, 1.5), (0, 0, 1.0))]), None, fps=24)
    mag = info["magnitude"]
    assert mag["kind"] == "dolly" and round(mag["from_m"], 1) == 6.0 and round(mag["to_m"], 1) == 4.6
    assert 28 <= mag["scale_pct"] <= 31
    assert "about" in mag["text"] and "% larger" in mag["text"] and "6.0 m" in mag["text"]


@pytest.mark.parametrize("kfs,kind,word", [
    ([kf(0, (0, -5, 1.6), (-1, 0, 1)), kf(119, (0, -5, 1.6), (1, 0, 1))], "pan", "degrees"),
    ([kf(0, (5, 0, 1.6)), kf(119, (0, 5, 1.6))], "orbit", "degrees"),
    ([kf(0, (0, -5, 1.0)), kf(119, (0, -5, 4.0))], "crane", "3.0 m"),
    ([kf(0, (-2, -5, 1.6), (-2, 0, 1)), kf(119, (2, -5, 1.6), (2, 0, 1))], "truck", "4.0 m"),
])
def test_other_moves_state_their_size(kfs, kind, word):
    mag = bundle.classify_motion(spec_shot(kfs), None, fps=24)["magnitude"]
    assert mag["kind"] == kind and word in mag["text"]


def test_static_has_no_magnitude_and_zoom_states_the_lens_ratio():
    assert bundle.classify_motion(spec_shot([kf(0, (0, -5, 1.6)), kf(119, (0, -5, 1.6))]), None, fps=24)["magnitude"] is None
    zoom = bundle.classify_motion(spec_shot([{"frame": 0, "position": [0, -5, 1], "target": [0, 0, 1], "lens_mm": 24},
                                             {"frame": 119, "position": [0, -5, 1], "target": [0, 0, 1], "lens_mm": 48}]), None, fps=24)
    assert "100% larger" in zoom["magnitude"]["text"]


def test_prompt_carries_the_magnitude_and_lint_requires_it():
    c = ctx()
    c["motion"] = {**c["motion"], "magnitude_text": "from 6.2 m to 4.8 m from the aim point, so things at the aim point look about 30% larger by the end"}
    text = bundle.compile_prompt(**c)
    assert "from 6.2 m to 4.8 m" in text and text.index("from 6.2 m") < text.index("Image 1")
    assert bundle.lint_prompt(text, motion=c["motion"], subjects=c["subjects"], refs=c["refs"]) == []
    stripped = text.replace(c["motion"]["magnitude_text"], "")
    assert "BN-P08" in {f["code"] for f in bundle.lint_prompt(stripped, motion=c["motion"], subjects=c["subjects"], refs=c["refs"])}


def test_built_bundle_records_the_magnitude(project):
    result = bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    assert result["findings"] == [], result
    data = json.loads((project / "04_board/previs" / CUT / "motion-bundle.json").read_text(encoding="utf-8"))
    assert data["motion"]["magnitude_text"] and data["motion"]["magnitude_text"] in (project / "04_board/previs" / CUT / "v2v_prompt.txt").read_text(encoding="utf-8")
    assert bundle.check_bundle(project, CUT) == []


def test_joint_pose_keys_count_as_subject_motion_for_gesture_cuts():
    # extras format added by DES-35 §9.5: "pose": {joint: [{"frame","deg"}...]}
    still = spec_shot([kf(0, (0, -5, 1.6)), kf(119, (0, -5, 1.6))])
    raise_arm = {"mannequins": {"CH01": {"facing_deg": 0, "pose": {"shoulder_R": [{"frame": 0, "deg": 0}, {"frame": 60, "deg": 90}]}}}}
    info = bundle.classify_motion(still, raise_arm, fps=24)
    assert info["class"] == "M2" and info["moving_subjects"] == ["CH01"]
    held = {"mannequins": {"CH01": {"facing_deg": 0, "pose": {"shoulder_R": [{"frame": 0, "deg": 40}, {"frame": 60, "deg": 40}]}}}}
    assert bundle.classify_motion(still, held, fps=24)["class"] == "M0"      # a held pose does not move
    assert bundle.classify_motion(still, {"mannequins": {"CH01": {"pose": {}}}}, fps=24)["class"] == "M0"


# ---- magnitude_gain: experiment knob to state a larger move than the spec's (DES-39 §9.3 (3))
def test_magnitude_gain_scales_the_stated_growth_for_dolly_and_zoom():
    base = bundle.classify_motion(spec_shot([kf(0, (0, -6, 1.5), (0, 0, 1.0)), kf(119, (0, -4.6, 1.5), (0, 0, 1.0))]), None, fps=24)["magnitude"]
    gained = bundle.apply_gain(base, 1.5)
    assert 44 <= gained["scale_pct"] <= 46 and "about 45% larger" in gained["text"]
    assert "6.0 m" not in gained["text"]              # the real distances no longer match the claim, so they are left out
    assert gained["gain"] == 1.5 and base.get("gain") is None
    zoom = bundle.classify_motion(spec_shot([{"frame": 0, "position": [0, -5, 1], "target": [0, 0, 1], "lens_mm": 24},
                                             {"frame": 119, "position": [0, -5, 1], "target": [0, 0, 1], "lens_mm": 36}]), None, fps=24)["magnitude"]
    assert "about 75% larger" in bundle.apply_gain(zoom, 1.5)["text"]


def test_gain_one_is_identity_and_other_moves_reject_a_gain():
    pan = bundle.classify_motion(spec_shot([kf(0, (0, -5, 1.6), (-1, 0, 1)), kf(119, (0, -5, 1.6), (1, 0, 1))]), None, fps=24)["magnitude"]
    assert bundle.apply_gain(pan, 1.0) == pan
    with pytest.raises(ValueError):
        bundle.apply_gain(pan, 1.5)
    with pytest.raises(ValueError):
        bundle.apply_gain(pan, 0)


def test_build_bundle_applies_a_gain_from_the_input_and_records_it(project):
    cd = project / "04_board/previs" / CUT
    inp = json.loads((cd / "bundle-input.json").read_text(encoding="utf-8"))
    inp["magnitude_gain"] = 1.5
    (cd / "bundle-input.json").write_text(json.dumps(inp), encoding="utf-8")
    result = bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    assert result["findings"] == [], result
    data = json.loads((cd / "motion-bundle.json").read_text(encoding="utf-8"))
    assert data["motion"]["magnitude_gain"] == 1.5 and "larger" in data["motion"]["magnitude_text"]
    assert bundle.check_bundle(project, CUT) == []
    inp["magnitude_gain"] = "big"
    (cd / "bundle-input.json").write_text(json.dumps(inp), encoding="utf-8")
    assert any(f["code"] == "BN01" for f in bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")["findings"])


def test_compile_prompt_with_intent_lead_front_loads_grammar():
    c = ctx(intent_lead="Medium close-up (MCU), framed tightly from chest up, clear facial expression and eyeline")
    text = bundle.compile_prompt(**c)
    assert text.startswith("Medium close-up (MCU)"), text[:80]
    # lead precedes the motion block
    assert text.index("Medium close-up") < text.index("Follow the source video exactly")
    assert bundle.lint_prompt(text, **{k: v for k, v in c.items() if k in ("motion", "subjects", "refs")}) == []


def test_intent_lead_lookup_from_matrix():
    lead = bundle.intent_prompt_lead({"emotion_tag": "공포", "sg_rule": "SG-12"})
    assert lead and isinstance(lead, str)
    # 매트릭스 SG-12의 ai_prompt_prefix와 같아야 한다
    import yaml
    mat = yaml.safe_load(open(bundle._MATRIX_PATH, encoding="utf-8"))
    rule = next(r for r in mat["rules"] if r["rule_id"] == "SG-12")
    assert lead == rule["ai_prompt_prefix"]
    # intent가 없거나 규칙이 없으면 None
    assert bundle.intent_prompt_lead(None) is None
    assert bundle.intent_prompt_lead({"sg_rule": "SG-99"}) is None


def test_intent_lead_adapts_to_target_size(monkeypatch):
    """DES-57 후속: target_size가 규칙 primary와 다르면 리드의 사이즈 문구를 컷의 사이즈로 각색한다."""
    lead = bundle.intent_prompt_lead({"sg_rule": "SG-14", "target_size": "WS"})
    assert lead is not None
    assert lead.startswith("Wide shot (WS, subject small in the full environment), eye-level depth-layered")
    assert "waist up" not in lead  # 잘린 잔여 문구가 남으면 안 된다
    assert "Medium shot (MS" not in lead


def test_intent_lead_primary_size_unchanged():
    """target_size가 primary와 같으면 원문을 유지한다."""
    lead = bundle.intent_prompt_lead({"sg_rule": "SG-14", "target_size": "MS"})
    assert lead is not None and "Medium shot (MS" in lead


def test_intent_lead_without_target_size_unchanged():
    lead = bundle.intent_prompt_lead({"sg_rule": "SG-14"})
    assert lead is not None and "Medium shot (MS" in lead


# ---- DES-94 W09 colour key persistence
def _write_spec_colours(project, subjects, obstacles=None):
    path = project / "04_board/previs/specs/CAM-03@v2.json"
    spec = json.loads(path.read_text(encoding="utf-8"))
    spec["subjects"] = subjects
    spec["obstacles"] = obstacles or []
    path.write_text(json.dumps(spec), encoding="utf-8")


def colour_subject(ident, rgba, pos=(0, 0, 0)):
    return {"id": ident, "position": list(pos), "size_m": [0.5, 0.35, 1.7], "color_rgba": rgba}


def test_build_bundle_persists_spec_subject_colours_as_a_named_colour_key(project):
    red = [0.85, 0.22, 0.22, 1]
    blue = [0.18, 0.42, 0.85, 1]
    _write_spec_colours(project, [colour_subject("CHR-01", red), colour_subject("PRP-01", blue, (1, 0, 0))])

    result = bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")

    assert result["findings"] == []
    data = json.loads((project / "04_board/previs" / CUT / "motion-bundle.json").read_text(encoding="utf-8"))
    assert data["colour_key"] == [
        {"subject": "CHR-01", "colour": "red", "shape": "capsule", "rgba": red},
        {"subject": "PRP-01", "colour": "blue", "shape": "block", "rgba": blue},
    ]


def test_build_bundle_rejects_duplicate_and_unmapped_spec_colours(project):
    _write_spec_colours(project, [
        colour_subject("CHR-01", [0.85, 0.22, 0.22, 1]),
        colour_subject("CHR-02", [1, 0, 0, 1], (1, 0, 0)),
    ])
    result = bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    assert any(f["code"] == "BN12" and "duplicate" in f["message"] for f in result["findings"])
    assert not (project / "04_board/previs" / CUT / "motion-bundle.json").exists()

    _write_spec_colours(project, [colour_subject("CHR-01", [0.5, 0.2, 0.7, 1])])
    result = bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")
    assert any(f["code"] == "BN12" and "unknown" in f["message"] for f in result["findings"])


def test_neutral_grey_spec_subjects_are_not_invented_as_a_colour_key(project):
    _write_spec_colours(project, [colour_subject("CHR-01", [0.75, 0.75, 0.75, 1])])

    result = bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")

    assert result["findings"] == []
    data = json.loads((project / "04_board/previs" / CUT / "motion-bundle.json").read_text(encoding="utf-8"))
    assert "colour_key" not in data


def test_check_bundle_rejects_a_persisted_colour_key_that_no_longer_matches_the_spec(project):
    red = [0.85, 0.22, 0.22, 1]
    _write_spec_colours(project, [colour_subject("CHR-01", red)])
    assert bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")["findings"] == []

    _write_spec_colours(project, [colour_subject("CHR-01", [0.18, 0.42, 0.85, 1])])

    assert any(f["code"] == "BN12" for f in bundle.check_bundle(project, CUT))


def test_legacy_bundle_without_colour_key_remains_valid_even_when_spec_is_coloured(project):
    _write_spec_colours(project, [colour_subject("CHR-01", [0.85, 0.22, 0.22, 1])])
    assert bundle.build_bundle(project, CUT, previs_ref="CAM-03@v2")["findings"] == []
    path = project / "04_board/previs" / CUT / "motion-bundle.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("colour_key")
    path.write_text(json.dumps(data), encoding="utf-8")

    assert not any(f["code"] == "BN12" for f in bundle.check_bundle(project, CUT))
