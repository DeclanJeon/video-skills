"""DES-61 D3: direction compiler, sidecar attachment, prompt injection, packet freeze check and the direction gate."""
import csv
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts"), str(_ROOT / "video-production-skills"), str(_ROOT / "qa")]

import direction_compile as dc  # noqa: E402
import direction_gate as dg  # noqa: E402
from cp2.ledger import Ledger  # noqa: E402

PROFILE = {"regulation_style": "suppress", "tells": [{"channel": "jaw", "trigger": "any", "amplitude": 0.3}], "forbidden_expressions": ["broad smile"]}
NIGHT = {"date": "2026-10-03", "local_time": "23:00", "utc_offset_h": 9, "latitude": 37.5, "longitude": 127.0,
         "weather": {"state": "clear"}, "wetness": {"surface": "dry"}, "practicals": [{"id": "desk_lamp", "on": True}]}


def doc(heading, block):
    return f"# T\n\n## anchor\nx\n\n## {heading}\n\n```json\n{json.dumps(block)}\n```\n"


FIELDS = ["cut", "t_start", "t_end", "dialogue", "emotion_id", "emotion_tag", "sg_rule", "speakers_onscreen", "characters_visible", "location", "scene"]


@pytest.fixture
def proj(tmp_path, monkeypatch):
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    monkeypatch.delenv("CP2_DIRECTION", raising=False)
    book = Ledger.load(tmp_path)
    for name, text in (("CHR-01", doc("expression-profile", PROFILE)), ("ENV-01", doc("state", NIGHT)), ("LOC-01", doc("acoustic", {"rt60_class": "room", "interior": True}))):
        p = tmp_path / f"{name}.md"
        p.write_text(text, encoding="utf-8")
        book.register(name, p, 1, [])
    (tmp_path / "04_board").mkdir()
    return tmp_path


def board(proj, *rows):
    with (proj / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for i, r in enumerate(rows, 1):
            w.writerow({"cut": f"S01-C{i:02d}", "t_start": i, "t_end": i + 1, "dialogue": "D001", "scene": "S01", **r})


def packet(proj):
    return dc.compile_project(proj)


def test_exact_emotion_yields_ordered_clauses_and_keeps_sound_out_of_the_prompt(proj):
    board(proj, {"emotion_id": "EMO-09"})
    p = packet(proj)["cuts"]["S01-C01"]
    assert p["emotion"]["id"] == "EMO-09" and p["emotion"]["source"] == "exact" and p["emotion"]["approximated"] is False
    assert p["emotion"]["facs_rule"] == "EMO-09"
    assert {"camera", "expression", "light", "makeup", "extras"} <= set(p["clauses"])
    assert p["clauses"]["makeup"]["lang"] == "en" and "tear" in p["clauses"]["makeup"]["text"]
    assert p["sound"]["inject"] is False and "sound" not in p["clauses"]            # BGM/OST never enters a generation prompt


def test_emotion_tag_only_is_approximated_and_missing_emotion_gives_no_expression(proj):
    board(proj, {"emotion_tag": "억눌린 분노로 주먹을 쥐고 결심한다"}, {})
    c = packet(proj)["cuts"]
    assert c["S01-C01"]["emotion"]["source"] == "tag_suggest" and c["S01-C01"]["emotion"]["approximated"] is True
    assert c["S01-C01"]["clauses"]["expression"]["approximated"] is True
    assert c["S01-C02"]["emotion"]["source"] == "none" and "expression" not in c["S01-C02"]["clauses"]


def test_character_profile_filters_expression_and_adds_never_clauses(proj):
    board(proj, {"emotion_id": "EMO-09", "speakers_onscreen": "CHR-01@v1"})
    p = packet(proj)["cuts"]["S01-C01"]
    assert "턱" in p["clauses"]["expression"]["text"] and "눈가가 젖고" not in p["clauses"]["expression"]["text"]
    assert p["never"][0] == "broad smile 금지" and "no fashion tears" in p["never"]
    assert {"rule": "character_profile", "field": "expression", "style": "suppress"} in p["resolution"]


def test_physical_night_state_overrides_a_natural_light_source(proj):
    board(proj, {"emotion_id": "EMO-09", "location": "LOC-01@v1;ENV-01@v1"})
    p = packet(proj)["cuts"]["S01-C01"]
    assert "창가" not in p["clauses"]["light"]["text"] and "desk_lamp" in p["clauses"]["light"]["text"]
    assert any(r["rule"] == "physical>matrix" for r in p["resolution"])
    assert "night" in p["clauses"]["environment"]["text"] and "deg" not in p["clauses"]["environment"]["text"] and p["acoustic"]["rt60_class"] == "room"


def test_budget_drops_lowest_priority_first_and_language_filter_skips_korean_clauses(proj):
    board(proj, {"emotion_id": "EMO-09"})
    pk = packet(proj)
    full = dc.render_for_cuts(pk, ["S01-C01"], budget_chars=5000)
    tight = dc.render_for_cuts(pk, ["S01-C01"], budget_chars=len(pk["cuts"]["S01-C01"]["clauses"]["camera"]["text"]) + 5)
    assert full["dropped"] == [] and tight["dropped"] and all(not d.endswith(":camera:budget") for d in tight["dropped"])
    assert "Tight close-up" in tight["text"] or "close-up" in tight["text"].lower()
    en = dc.render_for_cuts(pk, ["S01-C01"], budget_chars=5000, language="en")
    assert en["skipped"] and "표정:" not in en["text"] and "tear" in en["text"]


def test_attach_writes_clauses_and_the_packet_hash_into_the_sidecar(proj):
    board(proj, {"emotion_id": "EMO-09"})
    dc.write_packet(proj)
    side = proj / "VPR-01.map.json"
    side.write_text(json.dumps({"gen": "GEN-01", "shots": [{"cut": "S01-C01"}]}), encoding="utf-8")
    out = dc.attach(proj, side)
    data = json.loads(side.read_text(encoding="utf-8"))
    assert data["direction_clauses"] == out["text"] and len(data["direction_packet_sha256"]) == 64


def test_inputs_hash_tracks_every_input(proj):
    board(proj, {"emotion_id": "EMO-09", "speakers_onscreen": "CHR-01@v1"})
    a = packet(proj)["inputs_sha256"]
    assert a == packet(proj)["inputs_sha256"]
    (proj / "CHR-01.md").write_text(doc("expression-profile", {**PROFILE, "regulation_style": "mask"}), encoding="utf-8")
    assert packet(proj)["inputs_sha256"] != a
    board(proj, {"emotion_id": "EMO-05", "speakers_onscreen": "CHR-01@v1"})
    assert packet(proj)["inputs_sha256"] != a


def test_mode_parsing_and_off_switch(monkeypatch, proj):
    monkeypatch.setenv("CP2_DIRECTION", "nonsense")
    assert dc.mode() == "warning"
    monkeypatch.setenv("CP2_DIRECTION", "OFF")
    assert dc.mode() == "off" and dc.main(["compile", "--project", str(proj)]) == 0 and not (proj / dc.PACKET).exists()


# ---------------------------------------------------------------- prompt compile integration
def _compiled(side, monkeypatch=None):
    from cp2.prompt_compile import compile_for_model
    import provider_doc_sync as doc_sync
    _, profile = doc_sync.resolve_provider("generic")
    vpr = "\n".join(f"[B{i}]\n{'Hero' if i == 3 else 'text'}" for i in range(1, 9))
    base = {"gen": "GEN-01", "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)}, "audio_path": "separate", "shots": [{"cut": "S01-C01", "t": [0, 2]}], "duration_s": 2.0}
    return compile_for_model(vpr, {**base, **side}, model_profile=profile, target_model="generic")["compiled_prompt"]


def test_prompt_compile_injects_clauses_only_when_present_and_enabled(monkeypatch):
    monkeypatch.delenv("CP2_DIRECTION", raising=False)
    plain = _compiled({})
    with_clause = _compiled({"direction_clauses": "조명: 창가 자연광, 부드러운 측면."})
    assert "창가 자연광" in with_clause and "창가 자연광" not in plain
    assert _compiled({"direction_clauses": ""}) == plain and _compiled({"direction_clauses": None}) == plain
    monkeypatch.setenv("CP2_DIRECTION", "off")
    assert _compiled({"direction_clauses": "조명: 창가 자연광."}) == plain      # off -> byte-identical to the legacy output


# ---------------------------------------------------------------- GMF freeze check
def test_changed_packet_after_freeze_is_reported_by_verify_gmf(tmp_path, monkeypatch):
    from test_generation_manifest import clean_batch, project as _proj, single_gen  # noqa: F401
    from generation_manifest import freeze_gmf, verify_gmf
    import hashlib
    from test_generation_manifest import _setup_project  # noqa: F401
    pytest.importorskip("generation_manifest")
    root = tmp_path / "p"
    root.mkdir()
    from test_project_pre_to_pro import _setup_project as setup
    from project_pre_to_pro import project_pre_to_pro
    setup(root)
    book = Ledger.load(root)
    front = root / "REF-CHR-01-front.png"
    front.write_bytes(b"PNG-front")
    book.register("REF-CHR-01-front", front, 1, [])
    assert project_pre_to_pro(root)[0] == 0
    manifest = single_gen(root)
    packet_path = root / dc.PACKET
    packet_path.parent.mkdir(parents=True, exist_ok=True)
    packet_path.write_text('{"cuts": {}}', encoding="utf-8")
    side_path = root / "06_prompt/VPR-01.map.json"
    side = json.loads(side_path.read_text(encoding="utf-8"))
    side["direction_packet_sha256"] = hashlib.sha256(packet_path.read_bytes()).hexdigest()
    side_path.write_text(json.dumps(side), encoding="utf-8")
    freeze_gmf(root, manifest, batch_check=clean_batch)
    assert verify_gmf(root) == []
    packet_path.write_text('{"cuts": {"tampered": true}}', encoding="utf-8")
    assert any("direction packet changed after freeze" in p for p in verify_gmf(root))
    packet_path.unlink()
    assert any("packet named by the sidecar is missing" in p for p in verify_gmf(root))


# ---------------------------------------------------------------- gate
def test_dg01_severity_follows_mode_and_route(proj, monkeypatch):
    board(proj, {"emotion_id": ""}, {"emotion_id": "EMO-09"})
    sev = lambda r: [f["severity"] for f in dg.evaluate(proj, route=r)["findings"] if f["code"] == "DG01"]
    assert sev("R-LIVE") == ["warning"]                                      # default mode: warning
    monkeypatch.setenv("CP2_DIRECTION", "on")
    assert sev("R-LIVE") == ["error"] and sev("R-NARRATION") == ["warning"] and sev("R-ANIM-2D") == []
    monkeypatch.setenv("CP2_DIRECTION", "off")
    assert dg.evaluate(proj, route="R-LIVE") == {"mode": "off", "route": "R-LIVE", "findings": [], "waived": None}


def test_emotion_tag_satisfies_dg01_and_cuts_without_dialogue_are_ignored(proj, monkeypatch):
    monkeypatch.setenv("CP2_DIRECTION", "on")
    board(proj, {"emotion_tag": "슬픔"}, {"dialogue": "none"})
    assert dg.evaluate(proj, route="R-LIVE")["findings"] == []


def test_waiver_and_legacy_before_downgrade_findings_to_info(proj, monkeypatch):
    monkeypatch.setenv("CP2_DIRECTION", "on")
    board(proj, {})
    assert dg.evaluate(proj, route="R-LIVE")["findings"][0]["severity"] == "error"
    (proj / "04_board/direction").mkdir()
    (proj / "04_board/direction/waiver.json").write_text(json.dumps({"reason": "legacy episode", "approved_by": "director"}))
    res = dg.evaluate(proj, route="R-LIVE")
    assert res["findings"][0]["severity"] == "info" and res["waived"]["kind"] == "waiver"
    (proj / "04_board/direction/waiver.json").write_text(json.dumps({"reason": "no approver"}))      # incomplete waiver is ignored
    assert dg.evaluate(proj, route="R-LIVE")["findings"][0]["severity"] == "error"
    (proj / "04_board/direction/waiver.json").unlink()
    (proj / "04_board/index-header.json").write_text(json.dumps({"created": "2026-01-01"}))
    assert dg.evaluate(proj, route="R-LIVE", legacy_before="2026-06-01")["findings"][0]["severity"] == "info"
    assert dg.evaluate(proj, route="R-LIVE", legacy_before="2025-06-01")["findings"][0]["severity"] == "error"


def test_dg02_flags_a_packet_older_than_its_inputs(proj, monkeypatch):
    board(proj, {"emotion_id": "EMO-09", "speakers_onscreen": "CHR-01@v1"})
    dc.write_packet(proj)
    assert [f for f in dg.evaluate(proj, route="R-LIVE")["findings"] if f["code"] == "DG02"] == []
    (proj / "CHR-01.md").write_text(doc("expression-profile", {**PROFILE, "regulation_style": "mask"}), encoding="utf-8")
    monkeypatch.setenv("CP2_DIRECTION", "on")
    stale = [f for f in dg.evaluate(proj, route="R-LIVE")["findings"] if f["code"] == "DG02"]
    assert stale and stale[0]["severity"] == "error"


def test_stage_bridge_reports_direction_gate_without_blocking_by_default(proj):
    import stage_bridge
    board(proj, {"emotion_id": ""})
    res = stage_bridge._direction_gate(proj)
    assert res["mode"] == "warning" and res["findings"] == [] or res["findings"][0]["code"] == "DG01"
    assert stage_bridge._direction_gate(None) is None


# ---------------------------------------------------------------- score-map draft (D3-5)
def test_score_draft_groups_cuts_by_sound_rule_and_is_never_a_consumable_map(proj):
    import score_map
    import direction_matrix as dm
    board(proj, {"emotion_id": "EMO-09"}, {"emotion_id": "EMO-09"}, {"emotion_id": "EMO-05"})
    pk = packet(proj)
    draft = score_map.draft_from_direction(pk, dm.load_direction_indexes()["emotion"])
    assert draft["status"] == "draft" and draft["consumable"] is False and draft["format"] == "pre-music-score-draft/1"
    assert [c["scope"]["cuts"] for c in draft["cues"]] == [["S01-C01", "S01-C02"], ["S01-C03"]]
    assert [x["level"] for x in draft["cues"][0]["intensity_curve"]] == [4, 4] and "mus_id" in draft["cues"][0]["needs_from_sound_designer"]
    # the real tools refuse it: it is not a pre-music-score-map/1 document, and it lives outside the folders the audit reads
    assert any(f["severity"] == "error" for f in score_map.validate_score_map(draft))
    out = proj / score_map.DRAFT_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(draft), encoding="utf-8")
    assert out not in score_map.score_map_paths(proj)


def test_score_draft_cli_writes_the_draft_file(proj):
    import score_map
    board(proj, {"emotion_id": "EMO-09"})
    dc.write_packet(proj)
    assert score_map.main(["draft-from-direction", "--project", str(proj)]) == 0
    assert json.loads((proj / score_map.DRAFT_PATH).read_text(encoding="utf-8"))["status"] == "draft"


def test_a_suppress_profile_with_a_tearful_makeup_lock_records_the_conflict_without_editing_the_clauses(proj):
    board(proj, {"emotion_id": "EMO-09", "speakers_onscreen": "CHR-01@v1"})
    p = packet(proj)["cuts"]["S01-C01"]
    assert any(r["rule"] == "profile_vs_makeup" and "suppress" in r["reason"] for r in p["resolution"])
    assert "tear" in p["clauses"]["makeup"]["text"].lower() and "턱" in p["clauses"]["expression"]["text"]        # both kept: the conflict is reported, not silently resolved
    board(proj, {"emotion_id": "EMO-09"})                                                                         # no profile: no conflict entry
    assert not any(r["rule"] == "profile_vs_makeup" for r in packet(proj)["cuts"]["S01-C01"]["resolution"])
