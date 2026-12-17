"""DES-68 sonic_dramaturgy: SD01-SD15 detection, compile contract, draft non-consumability, report coverage."""
from __future__ import annotations

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sonic_dramaturgy as sd  # noqa: E402

# ---------------------------------------------------------------- fixtures

CANONICAL_TABLE = """| cue_id·cue_ref | use_stage | required·근거 | 컷·대사 | 작품 사용 구간(초) | source in/out·실측/추정 길이(초) | 기능·감정·질감 | 루프·끝맺음 | 전경/배경·거리 | 대사 회피·덕킹/J/L 의도 | 금지·무음 사유 |
|---|---|---|---|---|---|---|---|---|---|---|
| AMB-02 | post_only | 필수 · 홀 | S01-C01-C30 | 0.0-90.0 | - | crowded gala murmur | - | 배경 | - | - |
| SFX-04 | post_only | 필수 · 지팡이 | S01-C26 | 68.0-69.5 | - | ebony cane striking polished marble | - | 전경 | - | - |
"""

LEGACY_TABLE = """| 큐ID | 종류 | 구간·컷 | 용도·연출 | 경로/상태 |
|---|---|---|---|---|
| AMB-02 | AMB | S01 전체 | 볼룸 웅성임 | 미확보 |
| SFX-04 | SFX | S01-C26 | 지팡이 타격 | 미확보 |
"""


def sonic_block(cuts_cards: list | None = None, scene_arcs: list | None = None, status: str = "confirmed",
                motifs: list | None = None, voice: list | None = None) -> str:
    data = {
        "schema": "sonic-dramaturgy-v1",
        "status": status,
        "scene_arcs": scene_arcs if scene_arcs is not None else [{
            "scene": "S01", "span_s": [0.0, 90.0],
            "sonic_thesis": "웅성임이 빠지고 물리적 권위만 남는다",
            "dynamics_curve": [{"t": 0.0, "level": 0.5}, {"t": 68.0, "level": 0.85}],
            "silence_plan": [{"range_s": [61.6, 63.4], "function": "pressure_reveal", "must_preserve": True}],
            "music_intent": {"msc_ref": "MSC-01", "role": "pressure_then_absent", "dropout_ranges_s": [[61.6, 69.2]]},
        }],
        "sonic_motifs": motifs if motifs is not None else [],
        "cut_sound_cards": cuts_cards if cuts_cards is not None else [],
        "voice_moments": voice if voice is not None else [],
    }
    return "## sonic-dramaturgy\n\n```json\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n```\n"


def cane_card(**overrides) -> dict:
    card = {
        "cut": "S01-C26",
        "priority_reasons": ["reveal", "silence", "acoustic_event", "rhythmic_anchor"],
        "dramatic_function": "authority_return",
        "auditory_pov": {"mode": "character", "subject": "CHR-01"},
        "sonic_focus": "SFX-04",
        "layers": {"foreground": [{"cue": "SFX-04", "function": "impact_authority"}]},
        "must_hear": [
            {"event": "cane_tap_1", "approx_t_s": 68.2, "quality": "crisp dry attack"},
            {"event": "cane_tap_2", "approx_t_s": 68.9, "quality": "slightly firmer"},
        ],
        "must_remove": [{"layer": "music", "range_s": [61.6, 69.2], "reason": "지팡이가 지배해야 한다"}],
        "silence": {"type": "pressure", "target_s": [1.2, 2.0], "before_event": "cane_tap_1"},
        "rhythm": {"relation_to_cut": "sound_leads_image", "lead_ms": [150, 300]},
        "take_acceptance": ["if native cane impacts are present, two distinct impacts are audible"],
        "post_acceptance": ["two distinct cane impacts are audible in the final mix"],
    }
    card.update(overrides)
    return card


def write_project(tmp_path: Path, *, sonic: str | None = None, table: str = CANONICAL_TABLE,
                  board_rows: list[dict] | None = None, loc_acoustic: bool = True) -> Path:
    project = tmp_path / "proj"
    (project / "02_bible").mkdir(parents=True)
    (project / "04_board").mkdir(parents=True)
    snd = "# SND\n\n## 큐\n\n" + table + "\n"
    if sonic:
        snd += "\n" + sonic
    (project / "02_bible/SND.md").write_text(snd, encoding="utf-8")
    rows = board_rows if board_rows is not None else default_rows()
    header = "cut,t_start,t_end,dialogue,dialogue_text,location,ambience,sfx,music,transition_in,transition_out"
    lines = [header]
    for r in rows:
        lines.append(",".join(str(r.get(k, "")) for k in header.split(",")))
    (project / "04_board/index.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    loc_text = "# LOC-16\n\n## visual\n\nhall\n"
    if loc_acoustic:
        loc_text += '\n## acoustic\n\n```json\n{"rt60_class": "hall"}\n```\n'
    (project / "02_bible/LOC-16.md").write_text(loc_text, encoding="utf-8")
    return project


def default_rows() -> list[dict]:
    rows = []
    for i in range(1, 31):
        cut = f"S01-C{i:02d}"
        rows.append({
            "cut": cut, "t_start": round((i - 1) * 3.0, 1), "t_end": round(i * 3.0, 1),
            "dialogue": "none(무대사)", "dialogue_text": "", "location": "LOC-16@v1",
            "ambience": "AMB-02", "sfx": "none(incidental_unspecified)", "music": "none(no BGM — 설계 없음)",
            "transition_in": "cut" if i > 1 else "start", "transition_out": "cut",
        })
    return rows


def codes(result: dict) -> set[str]:
    return {f["code"] for f in result["findings"]}


def validate(project: Path, **kw) -> dict:
    return sd.validate(project, project / "02_bible/SND.md", project / "04_board/index.csv",
                       kw.get("msc"), kw.get("route", "narrative-drama"), kw.get("strict", False))


# ---------------------------------------------------------------- table normalizer

def test_legacy_table_is_detected_and_partially_recovered() -> None:
    text = "## 큐\n\n" + LEGACY_TABLE
    assert sd.cue_table_format(text) == "legacy"
    cues = sd.parse_cues(text)
    assert cues["SFX-04"]["description"] == "지팡이 타격"
    assert cues["AMB-02"]["kind"] == "AMB"
    assert "use_stage" not in cues["SFX-04"]


def test_canonical_table_is_detected() -> None:
    text = "## 큐\n\n" + CANONICAL_TABLE
    assert sd.cue_table_format(text) == "canonical"
    assert sd.parse_cues(text)["SFX-04"]["description"] == "ebony cane striking polished marble"


# ---------------------------------------------------------------- SD01/SD15

def test_missing_block_is_sd01_warning_on_drama_route(tmp_path) -> None:
    project = write_project(tmp_path, sonic=None)
    result = validate(project)
    assert "SD01" in codes(result)
    assert all(f["severity"] != "error" or f["code"] not in ("SD01",) for f in result["findings"])
    assert result["errors"] == 0


def test_missing_block_is_info_on_music_video_route(tmp_path) -> None:
    project = write_project(tmp_path, sonic=None)
    result = validate(project, route="music-video")
    sd01 = [f for f in result["findings"] if f["code"] == "SD01"]
    assert sd01 and sd01[0]["severity"] == "info"


def test_strict_promotes_sd01_to_error(tmp_path) -> None:
    project = write_project(tmp_path, sonic=None)
    result = validate(project, strict=True)
    assert any(f["code"] == "SD01" and f["severity"] == "error" for f in result["findings"])


def test_broken_json_is_sd01(tmp_path) -> None:
    project = write_project(tmp_path, sonic="## sonic-dramaturgy\n\n```json\n{broken\n```\n")
    assert "SD01" in codes(validate(project))


def test_legacy_table_emits_sd15(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block(), table=LEGACY_TABLE)
    result = validate(project)
    assert "SD15" in codes(result)
    strict = validate(project, strict=True)
    assert any(f["code"] == "SD15" and f["severity"] == "error" for f in strict["findings"])


# ---------------------------------------------------------------- SD02 references

def test_unknown_cut_cue_motif_references_are_sd02(tmp_path) -> None:
    card = cane_card(cut="S01-C99", sonic_focus="SFX-99", motif_refs=["SOM-09"])
    project = write_project(tmp_path, sonic=sonic_block([card]))
    result = validate(project)
    assert "SD02" in codes(result)
    targets = " ".join(f["message"] for f in result["findings"] if f["code"] == "SD02")
    assert "S01-C99" in targets and "SFX-99" in targets and "SOM-09" in targets


def test_pause_after_anchor_mismatch_is_sd02(tmp_path) -> None:
    rows = default_rows()
    rows[2]["dialogue"] = "D001"
    rows[2]["dialogue_text"] = json.dumps({"D001": "Kneel. Clean it. Slowly."}, ensure_ascii=False)
    vm = [{"dialogue": "D001", "cuts": ["S01-C03"], "surface": "calm", "pause_after": "not in the line"}]
    project = write_project(tmp_path, sonic=sonic_block(voice=vm), board_rows=rows)
    assert "SD02" in codes(validate(project))


def test_pause_after_anchor_match_passes(tmp_path) -> None:
    rows = default_rows()
    rows[2]["dialogue"] = "D001"
    rows[2]["dialogue_text"] = json.dumps({"D001": "Kneel. Clean it. Slowly."}, ensure_ascii=False)
    vm = [{"dialogue": "D001", "cuts": ["S01-C03"], "surface": "calm", "pause_after": "Clean it"}]
    project = write_project(tmp_path, sonic=sonic_block(voice=vm), board_rows=rows)
    result = validate(project)
    assert not [f for f in result["findings"] if f["code"] == "SD02" and "pause" in f["message"]]


# ---------------------------------------------------------------- SD03 coverage

def test_hook_cut_without_card_is_sd03(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    result = validate(project)
    sd03 = [f for f in result["findings"] if f["code"] == "SD03"]
    assert any(f["target"] == "S01-C01" for f in sd03)  # t_start 0.0 is the hook
    assert not any(f["target"] == "S01-C26" for f in sd03)


def test_sd03_skipped_on_music_video_route(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([]))
    result = validate(project, route="music-video")
    assert "SD03" not in codes(result)


def test_location_change_infers_priority(tmp_path) -> None:
    rows = default_rows()
    rows[10]["location"] = "LOC-17@v1"
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]), board_rows=rows)
    inferred = sd.infer_priority(
        sd.load_board(project / "04_board/index.csv"), None)
    assert "S01-C11" in inferred and "acoustic_change" in inferred["S01-C11"]["reasons"]


# ---------------------------------------------------------------- SD04/SD05

def test_foreground_and_must_remove_same_cue_is_sd04(tmp_path) -> None:
    card = cane_card(must_remove=[{"layer": "SFX-04", "range_s": [61.6, 69.2]}])
    project = write_project(tmp_path, sonic=sonic_block([card]))
    assert "SD04" in codes(validate(project))


def test_mus_focus_with_music_removal_is_sd04(tmp_path) -> None:
    card = cane_card(sonic_focus="MUS-01")
    card["must_remove"] = [{"layer": "music", "range_s": [61.6, 69.2]}]
    table = CANONICAL_TABLE + "| MUS-01 | post_only | 필수 | 전체 | 0-90 | - | score | - | - | - | - |\n"
    project = write_project(tmp_path, sonic=sonic_block([card]), table=table)
    assert "SD04" in codes(validate(project))


def test_curve_time_reversal_and_range_violations_are_sd05(tmp_path) -> None:
    arc = {"scene": "S01", "span_s": [0.0, 90.0], "sonic_thesis": "x",
           "dynamics_curve": [{"t": 10.0, "level": 0.5}, {"t": 5.0, "level": 1.4}]}
    project = write_project(tmp_path, sonic=sonic_block(scene_arcs=[arc]))
    assert "SD05" in codes(validate(project))


def test_name_only_card_is_sd05(tmp_path) -> None:
    card = {"cut": "S01-C26", "priority_reasons": ["reveal"], "dramatic_function": "x",
            "auditory_pov": {"mode": "objective", "subject": "LOC-16"}, "sonic_focus": "SFX-04"}
    project = write_project(tmp_path, sonic=sonic_block([card]))
    result = validate(project)
    assert any(f["code"] == "SD05" and "name-only" in f["message"] for f in result["findings"])


def test_duplicate_cards_are_sd05(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card(), cane_card()]))
    assert "SD05" in codes(validate(project))


# ---------------------------------------------------------------- SD06/SD07/SD08/SD09

def test_silence_over_dialogue_without_note_is_sd06(tmp_path) -> None:
    rows = default_rows()
    rows[25]["dialogue"] = "D001"
    rows[25]["dialogue_text"] = json.dumps({"D001": "some line"}, ensure_ascii=False)
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]), board_rows=rows)
    assert "SD06" in codes(validate(project))


def test_silence_over_dialogue_with_ducking_note_passes(tmp_path) -> None:
    rows = default_rows()
    rows[25]["dialogue"] = "D001"
    rows[25]["dialogue_text"] = json.dumps({"D001": "some line"}, ensure_ascii=False)
    card = cane_card(silence={"type": "pressure", "target_s": [1.2, 2.0], "ducking": "대사는 덕킹하지 않고 침묵은 대사 후"})
    project = write_project(tmp_path, sonic=sonic_block([card]), board_rows=rows)
    assert "SD06" not in codes(validate(project))


def test_lead_ms_exceeding_cut_length_is_sd07(tmp_path) -> None:
    card = cane_card(rhythm={"relation_to_cut": "sound_leads_image", "lead_ms": [150, 9000]})
    project = write_project(tmp_path, sonic=sonic_block([card]))
    assert "SD07" in codes(validate(project))


def test_subtext_cut_without_voice_moments_is_sd08(tmp_path) -> None:
    rows = default_rows()
    rows[25]["dialogue"] = "D001"
    rows[25]["dialogue_text"] = json.dumps({"D001": "some line"}, ensure_ascii=False)
    card = cane_card(priority_reasons=["subtext_voice"])
    project = write_project(tmp_path, sonic=sonic_block([card], voice=[]), board_rows=rows)
    assert "SD08" in codes(validate(project))


def test_space_card_without_loc_acoustic_is_sd09(tmp_path) -> None:
    card = cane_card(space={"loc": "LOC-16", "rt60_class": "hall"})
    project = write_project(tmp_path, sonic=sonic_block([card]), loc_acoustic=False)
    assert "SD09" in codes(validate(project))


def test_space_card_with_loc_acoustic_passes(tmp_path) -> None:
    card = cane_card(space={"loc": "LOC-16", "rt60_class": "hall"})
    project = write_project(tmp_path, sonic=sonic_block([card]), loc_acoustic=True)
    assert "SD09" not in codes(validate(project))


# ---------------------------------------------------------------- SD10

def test_native_free_text_is_sd10(tmp_path) -> None:
    rows = default_rows()
    rows[0]["ambience"] = "none(native 생성 음향에 포함)"
    rows[0]["sfx"] = "none(native 생성 음향에 포함)"
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]), board_rows=rows)
    result = validate(project)
    sd10 = [f for f in result["findings"] if f["code"] == "SD10"]
    assert len(sd10) == 2
    assert {f["target"] for f in sd10} == {"S01-C01.ambience", "S01-C01.sfx"}


def test_valid_sound_notations_pass(tmp_path) -> None:
    rows = default_rows()[:3]
    rows[0]["ambience"] = "AMB-02"
    rows[0]["sfx"] = "none(incidental_unspecified)"
    rows[0]["music"] = "none(silent_intent)"
    rows[1]["ambience"] = "none(무대사 배경)"
    rows[1]["music"] = "MUS-01@v1(post_only)"
    rows[2]["music"] = "none(no BGM — 설계 없음)"
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]), board_rows=rows)
    result = validate(project)
    sd10 = [f for f in result["findings"] if f["code"] == "SD10"]
    assert not sd10, sd10


def test_post_only_implying_none_is_sd10(tmp_path) -> None:
    rows = default_rows()
    rows[0]["music"] = "none(post_only — SND MUS-01 설계)"
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]), board_rows=rows)
    result = validate(project)
    assert any(f["code"] == "SD10" and f["target"] == "S01-C01.music" for f in result["findings"])


def test_garbage_token_is_sd10(tmp_path) -> None:
    rows = default_rows()
    rows[0]["sfx"] = "발소리 넣기"
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]), board_rows=rows)
    assert any(f["code"] == "SD10" for f in validate(project)["findings"])


# ---------------------------------------------------------------- SD13 MSC

MSC_WITH_DROPOUT = {
    "format": "pre-music-score-map/1",
    "cues": [{
        "mus_id": "MUS-01@v1",
        "scope": {"scene": "S01", "cuts": ["S01-C26"]},
        "silence_policy": "music drops out before the cane strikes",
        "exit": {"cut": "S01-C26", "event": "cane", "offset_s": -1.0},
    }],
}

MSC_NO_DROPOUT = {
    "format": "pre-music-score-map/1",
    "cues": [{
        "mus_id": "MUS-01@v1",
        "scope": {"scene": "S01", "cuts": ["S01-C26"]},
        "silence_policy": "",
        "exit": {"cut": "S01-C30", "event": "end", "offset_s": 0.0},
    }],
}


def test_msc_covering_cut_without_dropout_intent_is_sd13(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    msc = project / "02_bible/MSC-01.map.json"
    msc.write_text(json.dumps(MSC_NO_DROPOUT), encoding="utf-8")
    assert "SD13" in codes(validate(project, msc=msc))


def test_msc_with_dropout_intent_passes(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    msc = project / "02_bible/MSC-01.map.json"
    msc.write_text(json.dumps(MSC_WITH_DROPOUT), encoding="utf-8")
    assert "SD13" not in codes(validate(project, msc=msc))


def test_missing_msc_is_not_evaluated_not_sd13(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    result = validate(project)
    assert result["msc_status"] == "not_evaluated"
    assert "SD13" not in codes(result)


# ---------------------------------------------------------------- compile

def test_compile_consumable_when_confirmed_and_clean(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    packet, validation = sd.compile_packet(project, project / "02_bible/SND.md",
                                           project / "04_board/index.csv", None, "narrative-drama", False)
    assert validation["errors"] == 0
    assert packet["consumable"] is True
    assert packet["schema"] == "sonic-dramaturgy-compile/1"
    entry = packet["cuts"][0]
    assert entry["cut"] == "S01-C26"
    assert "cane" in entry["prompt_audio_clause"]
    # SFX-04 is post_only in the fixture table: its description stays out of the clause (post_brief
    # keeps it) and the music removal travels as a separate negative constraint, never pre-merged
    assert "ebony cane striking polished marble" not in entry["prompt_audio_clause"]
    assert entry["post_brief"]["focus_description"] == "ebony cane striking polished marble"
    assert entry["post_brief"]["focus_use_stage"] == "post_only"
    assert "no music" not in entry["prompt_audio_clause"]
    assert entry["negative_constraints"] == ["no music"]
    assert any("post_only" in note for note in entry["prompt_clause_notes"])
    assert "lead_ms" not in entry["prompt_audio_clause"]  # frame-exact timing never enters prompts
    assert entry["post_brief"]["lead_ms"] == [150, 300]
    assert entry["post_brief"]["post_acceptance"] == ["two distinct cane impacts are audible in the final mix"]
    assert entry["take_expectations"]["sound_performance"]["must_hear"] == ["cane_tap_1", "cane_tap_2"]
    assert entry["inherited"].get("silence") is None or entry["inherited"]  # card has own silence


def test_compile_not_consumable_when_draft_status(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()], status="draft"))
    packet, _v = sd.compile_packet(project, project / "02_bible/SND.md",
                                   project / "04_board/index.csv", None, "narrative-drama", False)
    assert packet["consumable"] is False


def test_compile_not_consumable_with_errors(tmp_path) -> None:
    card = cane_card(sonic_focus="SFX-99")
    project = write_project(tmp_path, sonic=sonic_block([card]))
    packet, validation = sd.compile_packet(project, project / "02_bible/SND.md",
                                           project / "04_board/index.csv", None, "narrative-drama", False)
    assert validation["errors"] > 0
    assert packet["consumable"] is False


def test_inputs_hash_changes_with_inputs(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    packet1, _ = sd.compile_packet(project, project / "02_bible/SND.md",
                                   project / "04_board/index.csv", None, "narrative-drama", False)
    snd = project / "02_bible/SND.md"
    snd.write_text(snd.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    packet2, _ = sd.compile_packet(project, snd, project / "04_board/index.csv", None, "narrative-drama", False)
    assert packet1["inputs_sha256"] != packet2["inputs_sha256"]


def test_compile_off_mode_writes_nothing(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CP2_SONIC_DRAMATURGY", "off")
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    out = project / "04_board/direction/sonic-dramaturgy-compile.json"
    rc = sd.main(["compile", "--project", str(project)])
    assert rc == 0 and not out.exists()


def test_compile_cli_writes_packet(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    rc = sd.main(["compile", "--project", str(project), "--route", "narrative-drama"])
    out = project / "04_board/direction/sonic-dramaturgy-compile.json"
    assert rc == 0 and out.is_file()
    packet = json.loads(out.read_text(encoding="utf-8"))
    assert packet["consumable"] is True


# ---------------------------------------------------------------- draft

def test_draft_is_not_consumable_and_does_not_touch_snd(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    before = (project / "02_bible/SND.md").read_bytes()
    result = sd.draft(project, project / "02_bible/SND.md", project / "04_board/index.csv", "narrative-drama")
    assert result["consumable"] is False and result["status"] == "draft"
    assert (project / "02_bible/SND.md").read_bytes() == before
    assert result["scene_arcs"] and result["scene_arcs"][0]["scene"] == "S01"
    # hook cut S01-C01 and manual card cut S01-C26 are priority candidates
    drafted = {c["cut"] for c in result["cut_sound_cards"]}
    assert "S01-C01" in drafted and "S01-C26" in drafted


def test_draft_cli(tmp_path) -> None:
    project = write_project(tmp_path, sonic=None)
    rc = sd.main(["draft", "--project", str(project)])
    out = project / "04_board/direction/sonic-dramaturgy-draft.json"
    assert rc == 0 and out.is_file()
    assert json.loads(out.read_text(encoding="utf-8"))["consumable"] is False


# ---------------------------------------------------------------- report SD11/SD12/SD14

def good_report(tmp_path, project) -> dict:
    media = tmp_path / "final.wav"
    media.write_bytes(b"fake-media")
    return {
        "schema": "listening-report-v1",
        "media": {"path": "post/final.wav", "sha256": sd.sha_file(media), "duration_s": 90.0},
        "reviewer": {"type": "self_agent", "independent": False,
                     "listened_ranges_s": [[0.0, 90.0]], "playback_contexts": ["headphones"]},
        "scene_entries": [{
            "scene": "S01", "arc_verdict": "pass", "dynamics_verdict": "pass",
            "sound_only": {"performed": True, "prior_context": True, "verdict": "pass",
                           "understood_events": ["crowd", "cane"], "missed_events": []},
        }],
        "entries": [{
            "cut": "S01-C26", "intended_focus": "SFX-04", "observed_focus": "SFX-04", "focus_match": "pass",
            "post_acceptance_results": [
                {"condition": "two distinct cane impacts are audible in the final mix", "verdict": "pass"}],
        }],
        "summary": {"cut_entries": {"pass": 1}, "scene_entries": {"pass": 1}, "sound_only": {"performed": 1}},
        "blocking_failures": [],
    }, media


def test_good_report_passes(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    listening = tmp_path / "listening.json"
    listening.write_text(json.dumps(report), encoding="utf-8")
    result = sd.check_report(project, project / "02_bible/SND.md", listening, media, False)
    assert result["errors"] == 0
    assert "SD11" not in codes(result) and "SD12" not in codes(result)


def test_missing_report_is_sd11(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    result = sd.check_report(project, project / "02_bible/SND.md", tmp_path / "nope.json", None, False)
    assert "SD11" in codes(result)


def test_missing_priority_cut_entry_is_sd11(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["entries"] = []
    listening = tmp_path / "listening.json"
    listening.write_text(json.dumps(report), encoding="utf-8")
    result = sd.check_report(project, project / "02_bible/SND.md", listening, media, False)
    assert any(f["code"] == "SD11" and "S01-C26" in f["message"] for f in result["findings"])


def test_sound_only_required_but_not_performed_is_sd11(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["scene_entries"][0]["sound_only"] = {"performed": False, "prior_context": True, "verdict": "na"}
    listening = tmp_path / "listening.json"
    listening.write_text(json.dumps(report), encoding="utf-8")
    result = sd.check_report(project, project / "02_bible/SND.md", listening, media, False)
    assert any(f["code"] == "SD11" and "sound_only" in f["message"] for f in result["findings"])


def test_open_fail_is_sd12_and_fixed_is_not(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    entry = report["entries"][0]
    entry["post_acceptance_results"][0]["verdict"] = "fail"
    listening = tmp_path / "listening.json"
    listening.write_text(json.dumps(report), encoding="utf-8")
    result = sd.check_report(project, project / "02_bible/SND.md", listening, media, False)
    assert "SD12" in codes(result) and result["errors"] > 0
    entry["resolution"] = {"status": "fixed", "ref": "RUL-01", "note": "remixed"}
    listening.write_text(json.dumps(report), encoding="utf-8")
    result = sd.check_report(project, project / "02_bible/SND.md", listening, media, False)
    assert "SD12" not in codes(result)


def test_stale_media_hash_is_sd14(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["media"]["sha256"] = "0" * 64
    listening = tmp_path / "listening.json"
    listening.write_text(json.dumps(report), encoding="utf-8")
    result = sd.check_report(project, project / "02_bible/SND.md", listening, media, False)
    assert "SD14" in codes(result)


def test_partial_listening_coverage_is_sd11(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["reviewer"]["listened_ranges_s"] = [[0.0, 40.0]]
    listening = tmp_path / "listening.json"
    listening.write_text(json.dumps(report), encoding="utf-8")
    result = sd.check_report(project, project / "02_bible/SND.md", listening, media, False)
    assert any(f["code"] == "SD11" and "cover" in f["message"] for f in result["findings"])


# ---------------------------------------------------------------- EP09-shaped regression (AC12)

def test_ep09_shaped_legacy_project_flags_sd01_sd10_sd15(tmp_path) -> None:
    """Legacy 5-column SND, no sonic block, native free-text board notation: SD01+SD10+SD15, no crash."""
    rows = default_rows()
    for row in rows:
        row["ambience"] = "none(native 생성 음향에 포함)"
        row["sfx"] = "none(native 생성 음향에 포함)"
        row["music"] = "none(post_only — SND MUS-01 설계)"
    project = write_project(tmp_path, sonic=None, table=LEGACY_TABLE, board_rows=rows)
    result = validate(project)
    assert {"SD01", "SD10", "SD15"} <= codes(result)
    assert result["errors"] == 0  # warning mode does not break existing projects


def test_ep09_shaped_fixed_project_compiles_cane_scene(tmp_path) -> None:
    """Same project plus a confirmed sonic block: focus/silence/motif/conditional take acceptance compile."""
    motif = [{"motif_id": "SOM-01", "name": "ebony_cane_authority", "subject": "CHR-08",
              "sound": "ebony cane striking polished marble", "meaning": "authority returning",
              "introduced_in": "S01-C26", "recurrence_rule": "only when power changes", "avoid": []}]
    card = cane_card(motif_refs=["SOM-01"])
    project = write_project(tmp_path, sonic=sonic_block([card], motifs=motif), table=LEGACY_TABLE)
    packet, validation = sd.compile_packet(project, project / "02_bible/SND.md",
                                           project / "04_board/index.csv", None, "narrative-drama", False)
    # legacy table warns (SD15) but errors must not exist; warnings do not block consumable
    assert validation["errors"] == 0
    assert packet["consumable"] is True
    entry = packet["cuts"][0]
    assert entry["post_brief"]["focus"] == "SFX-04"
    assert entry["post_brief"]["silence_before_s"] == [1.2, 2.0]
    assert "music" in entry["post_brief"]["must_remove"]
    assert entry["take_expectations"]["sound_performance"]["take_acceptance"][0].startswith("if native")

def test_parse_cues_legacy_six_column_variant_uses_header_labels():
    """EP11-style legacy tables insert a `required·근거` column before `구간·컷`; the description must
    still resolve to the `용도·연출` column, not shift one position left."""
    from sonic_dramaturgy import parse_cues
    text = (
        "| 큐ID | 종류 | required·근거 | 구간·컷 | 용도·연출 | 경로/상태 |\n"
        "|---|---|---|---|---|---|\n"
        "| SFX-02 | SFX | 필수(증거 폴더) | `19.4–21.0s` | 가죽 폴더 타격음 | `native` |\n"
    )
    cues = parse_cues(text)
    assert cues["SFX-02"]["description"] == "가죽 폴더 타격음"
    assert cues["SFX-02"]["cut_or_range"] == "`19.4–21.0s`"
    assert cues["SFX-02"]["path_status"] == "`native`"


def test_parse_cues_legacy_five_column_still_positional():
    from sonic_dramaturgy import parse_cues
    text = (
        "| 큐ID | 종류 | 구간·컷 | 용도·연출 | 경로/상태 |\n"
        "|---|---|---|---|---|\n"
        "| AMB-01 | AMB | `0.0–90.0s` | 볼룸 웅성임 | `native` |\n"
    )
    cues = parse_cues(text)
    assert cues["AMB-01"]["description"] == "볼룸 웅성임"



def test_prompt_clause_strips_native_conditionals_from_events():
    """EP11 pilot finding: `if native` conditionals are take-review instructions and must not leak
    into generation prompt clauses."""
    from sonic_dramaturgy import _generation_safe_event
    assert _generation_safe_event("grip creak, if native, barely audible") == "grip creak, barely audible"
    assert _generation_safe_event("resistance scuffle — heels scraping marble, if native") == \
        "resistance scuffle — heels scraping marble"
    assert _generation_safe_event("heel steps even and unhurried") == "heel steps even and unhurried"


# ---------------------------------------------------------------- clause safety (16th review P0-1)

MUS_TABLE = CANONICAL_TABLE + \
    "| MUS-01 | post_only | 필수 | 전체 | 0-90 | - | sweeping orchestral score with strings | - | - | - | - |\n" \
    "| SFX-07 | generation_input | 필수 | S01-C26 | 75-78 | - | heel steps on marble | - | 전경 | - | - |\n"


def compile_entry(tmp_path, card, table=MUS_TABLE, **block_kw):
    project = write_project(tmp_path, sonic=sonic_block([card], **block_kw), table=table)
    packet, validation = sd.compile_packet(project, project / "02_bible/SND.md",
                                           project / "04_board/index.csv", None, "narrative-drama", False)
    return packet["cuts"][0], packet, validation


def test_mus_focus_description_never_enters_clause(tmp_path) -> None:
    card = cane_card(sonic_focus="MUS-01", layers={"foreground": [{"cue": "MUS-01"}]},
                     must_remove=[])
    entry, packet, _v = compile_entry(tmp_path, card)
    assert "orchestral" not in entry["prompt_audio_clause"]
    assert "score" not in entry["prompt_audio_clause"]
    assert "cane tap" in entry["prompt_audio_clause"]  # must_hear design still describes the cut
    assert entry["post_brief"]["focus_description"] == "sweeping orchestral score with strings"
    assert any("MUS-01" in note and "excluded" in note for note in entry["prompt_clause_notes"])
    assert any("MUS-01" in w for w in packet["warnings"])


def test_generation_input_focus_description_enters_clause(tmp_path) -> None:
    card = cane_card(sonic_focus="SFX-07", layers={"foreground": [{"cue": "SFX-07"}]})
    entry, _p, _v = compile_entry(tmp_path, card)
    assert "heel steps on marble" in entry["prompt_audio_clause"]


def test_post_only_foreground_excluded_but_generation_input_kept(tmp_path) -> None:
    card = cane_card(sonic_focus="SFX-07",
                     layers={"foreground": [{"cue": "AMB-02"}, {"cue": "SFX-07"}]})
    entry, _p, _v = compile_entry(tmp_path, card)
    assert "crowded gala murmur" not in entry["prompt_audio_clause"]  # AMB-02 is post_only
    assert "heel steps on marble" in entry["prompt_audio_clause"]
    assert any("AMB-02" in note for note in entry["prompt_clause_notes"])


def test_music_vocabulary_in_must_hear_drops_part_not_card(tmp_path) -> None:
    card = cane_card(must_hear=[
        {"event": "orchestral swell rises", "quality": "lush strings"},
        {"event": "cane tap", "quality": "piano-like attack"},
        {"event": "heel steps", "quality": "steady beat under dialogue"},
    ])
    entry, _p, _v = compile_entry(tmp_path, card)
    clause = entry["prompt_audio_clause"]
    assert "orchestral" not in clause and "piano" not in clause
    assert "cane tap" in clause                      # event survives, only its quality dropped
    assert "heel steps" in clause and "beat" in clause  # borderline vocabulary warns, stays
    notes = " ".join(entry["prompt_clause_notes"])
    assert "dropped" in notes and "borderline" in notes


def test_korean_music_vocabulary_dropped_from_legacy_description(tmp_path) -> None:
    table = ("| 큐ID | 종류 | 구간·컷 | 용도·연출 | 경로/상태 |\n|---|---|---|---|---|\n"
             "| SFX-04 | SFX | S01-C26 | 웅장한 오케스트라 음악 | 미확보 |\n")
    entry, _p, _v = compile_entry(tmp_path, cane_card(), table=table)
    assert "오케스트라" not in entry["prompt_audio_clause"]
    assert any("dropped" in note for note in entry["prompt_clause_notes"])


def test_conditionals_stripped_from_event_and_quality() -> None:
    notes: list[str] = []
    assert sd._generation_safe_event("cane tap (if present)", notes) == "cane tap"
    assert sd._generation_safe_event("cane tap, when native audio exists", notes) == "cane tap"
    assert sd._generation_safe_event("if native impacts are present, two distinct taps", notes) == \
        "two distinct taps"
    assert sd._generation_safe_event("crisp attack (when present)", notes) == "crisp attack"
    assert not notes  # clear conditionals are stripped without a rewrite warning


def test_ambiguous_conditional_warns_and_stays() -> None:
    notes: list[str] = []
    out = sd._generation_safe_event("door slam if the guard reacts", notes, "must_hear event")
    assert out == "door slam if the guard reacts"
    assert notes and "ambiguous conditional" in notes[0]


def test_negative_constraints_separated_from_clause(tmp_path) -> None:
    card = cane_card(must_remove=[{"layer": "speech", "range_s": [0, 3]},
                                  {"layer": "music", "range_s": [0, 3]},
                                  {"layer": "crowd", "range_s": [0, 3]}])
    entry, _p, _v = compile_entry(tmp_path, card)
    assert entry["negative_constraints"] == ["no speech", "no music", "no crowd noise"]
    assert "no speech" not in entry["prompt_audio_clause"]


# ---------------------------------------------------------------- input integrity (P0-3)

def test_confirmed_empty_cards_is_error_draft_is_warning(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([]))
    result = validate(project)
    assert any(f["code"] == "SD05" and f["severity"] == "error" and "empty" in f["message"]
               for f in result["findings"])
    draft_project = write_project(tmp_path / "d", sonic=sonic_block([], status="draft"))
    result = validate(draft_project)
    assert not [f for f in result["findings"] if f["severity"] == "error" and "empty" in f["message"]]


def test_confirmed_without_board_is_error_and_not_evaluated(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    result = sd.validate(project, project / "02_bible/SND.md", None, None, "narrative-drama", False)
    assert result["board_status"] == "not_evaluated"
    assert any(f["severity"] == "error" and "not_evaluated" in f["message"] for f in result["findings"])
    packet, _v = sd.compile_packet(project, project / "02_bible/SND.md", None, None,
                                   "narrative-drama", False)
    assert packet["consumable"] is False


def test_draft_without_board_warns_not_errors(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()], status="draft"))
    result = sd.validate(project, project / "02_bible/SND.md", None, None, "narrative-drama", False)
    assert result["board_status"] == "not_evaluated"
    assert not [f for f in result["findings"] if f["severity"] == "error" and "board" in f["message"]]


def test_status_enum_is_validated(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()], status="approved"))
    result = validate(project)
    assert any(f["code"] == "SD05" and f["severity"] == "error" and "status" in f["message"]
               for f in result["findings"])


# ---------------------------------------------------------------- report integrity SD16 (P0-2)

def run_report(tmp_path, project, report, media=None) -> dict:
    listening = tmp_path / "listening.json"
    listening.write_text(json.dumps(report), encoding="utf-8")
    return sd.check_report(project, project / "02_bible/SND.md", listening, media, False)


def sd16(result: dict) -> list[dict]:
    return [f for f in result["findings"] if f["code"] == "SD16"]


def test_garbage_report_is_sd16_not_pass(tmp_path) -> None:
    """The 16th-review probe: everything unverified/garbage used to exit 0 with zero findings."""
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["media"] = {"path": "post/final.wav", "duration_s": 90.0}      # no sha
    report["reviewer"]["type"] = "whoever"
    report["entries"][0].update({"intended_focus": "SFX-99", "observed_focus": "stuff",
                                 "focus_match": "unverified",
                                 "post_acceptance_results": [{"condition": "unrelated", "verdict": "unverified"}]})
    report["scene_entries"][0].update({"arc_verdict": "unverified", "dynamics_verdict": "unverified",
                                       "sound_only": {"performed": True, "verdict": "unverified"}})
    report["summary"] = {"cut_entries": {"pass": 7}, "scene_entries": {"pass": 3},
                         "sound_only": {"performed": 9}}
    report["blocking_failures"] = [{"target": "entries.S01-C01", "verdict": "fail",
                                    "reason": "stale", "resolution_status": "open"}]
    result = run_report(tmp_path, project, report, media)
    assert result["errors"] > 0 and len(sd16(result)) >= 6
    messages = " ".join(f["message"] for f in sd16(result))
    for needle in ("sha256", "reviewer.type", "intended_focus", "observed_focus",
                   "1:1", "prior_context", "all", "summary", "stale"):
        assert needle in messages, needle


def test_verdict_enums_are_validated(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["entries"][0]["focus_match"] = "conditional"   # focus_match has no conditional
    report["scene_entries"][0]["arc_verdict"] = "great"
    result = run_report(tmp_path, project, report, media)
    messages = " ".join(f["message"] for f in sd16(result))
    assert "focus_match" in messages and "arc_verdict" in messages


def test_pass_contradicting_observation_is_sd16(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["entries"][0]["observed_focus"] = "AMB-02"     # focus_match stays pass
    result = run_report(tmp_path, project, report, media)
    assert any("contradict" in f["message"] for f in sd16(result))


def test_post_acceptance_missing_condition_is_sd16(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["entries"][0]["post_acceptance_results"] = []
    result = run_report(tmp_path, project, report, media)
    assert any("1:1" in f["message"] and "missing" in f["message"] for f in sd16(result))


def test_blocking_failures_both_directions(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["entries"][0]["post_acceptance_results"][0]["verdict"] = "fail"
    # open fail not listed -> SD12 + SD16
    result = run_report(tmp_path, project, report, media)
    assert "SD12" in codes(result)
    assert any("not copied into blocking_failures" in f["message"] for f in sd16(result))
    # listed correctly -> SD12 remains (still open) but no SD16 blocking complaint
    report["blocking_failures"] = [{"target": "entries.S01-C26", "verdict": "fail",
                                    "reason": "one tap only", "resolution_status": "open"}]
    result = run_report(tmp_path, project, report, media)
    assert "SD12" in codes(result)
    assert not [f for f in sd16(result) if "blocking" in f["message"]]
    # resolved but still listed -> stale SD16
    report["entries"][0]["resolution"] = {"status": "fixed", "ref": "RUL-01"}
    result = run_report(tmp_path, project, report, media)
    assert "SD12" not in codes(result)
    assert any("stale" in f["message"] for f in sd16(result))


def test_sound_only_integrity(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["scene_entries"][0]["sound_only"] = {"performed": True}   # no verdict/prior_context
    result = run_report(tmp_path, project, report, media)
    messages = " ".join(f["message"] for f in sd16(result))
    assert "sound_only.verdict" in messages and "prior_context" in messages
    report, media = good_report(tmp_path, project)
    report["scene_entries"][0]["sound_only"] = {"performed": False, "prior_context": False,
                                               "verdict": "pass"}
    report["summary"]["sound_only"] = {"performed": 0, "not_performed": 1, "required_missing": 1}
    result = run_report(tmp_path, project, report, media)
    assert any("not performed" in f["message"] for f in sd16(result))


def test_all_unverified_cannot_claim_completion_but_some_warns(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["entries"][0]["focus_match"] = "unverified"
    report["entries"][0]["post_acceptance_results"][0]["verdict"] = "unverified"
    report["scene_entries"][0].update({"arc_verdict": "unverified", "dynamics_verdict": "unverified"})
    report["scene_entries"][0]["sound_only"]["verdict"] = "unverified"
    report["summary"] = {"cut_entries": {"unverified": 1}, "scene_entries": {"unverified": 1},
                         "sound_only": {"performed": 1}}
    result = run_report(tmp_path, project, report, media)
    assert any("all" in f["message"] and "unverified" in f["message"] for f in sd16(result))
    # one unverified among passes: warning surface only, no SD16
    report, media = good_report(tmp_path, project)
    report["scene_entries"][0]["dynamics_verdict"] = "unverified"
    report["entries"][0]["focus_match"] = "unverified"
    report["summary"]["cut_entries"] = {"unverified": 1}
    result = run_report(tmp_path, project, report, media)
    assert not sd16(result), sd16(result)
    assert any(f["code"] == "SD11" and "unverified" in f["message"] for f in result["findings"])


def test_summary_recomputation_mismatch_is_sd16(tmp_path) -> None:
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]))
    report, media = good_report(tmp_path, project)
    report["summary"]["cut_entries"] = {"pass": 2}
    result = run_report(tmp_path, project, report, media)
    assert any("summary.cut_entries.pass" in f["message"] for f in sd16(result))


# ---------------------------------------------------------------- compile completeness (P1)

def test_compile_carries_motifs_voice_and_inherited_effective(tmp_path) -> None:
    rows = default_rows()
    rows[25]["dialogue"] = "D001"
    rows[25]["dialogue_text"] = json.dumps({"D001": "Kneel. Clean it."}, ensure_ascii=False)
    motif = [{"motif_id": "SOM-01", "name": "ebony_cane_authority", "subject": "CHR-08",
              "sound": "ebony cane striking polished marble", "meaning": "authority returning",
              "introduced_in": "S01-C26", "recurrence_rule": "only when power changes",
              "avoid": ["comic taps"]}]
    voice = [{"dialogue": "D001", "cuts": ["S01-C26"], "surface": "calm", "pause_after": "Clean it"}]
    card = cane_card(motif_refs=["SOM-01"])
    del card["silence"]            # inherit scene silence_plan overlap instead
    project = write_project(tmp_path, sonic=sonic_block([card], motifs=motif, voice=voice),
                            board_rows=rows)
    packet, validation = sd.compile_packet(project, project / "02_bible/SND.md",
                                           project / "04_board/index.csv", None, "narrative-drama", False)
    assert validation["errors"] == 0, validation["findings"]
    entry = packet["cuts"][0]
    assert entry["post_brief"]["motifs"][0]["meaning"] == "authority returning"
    assert entry["post_brief"]["motifs"][0]["avoid"] == ["comic taps"]
    assert entry["post_brief"]["voice_moments"][0]["dialogue"] == "D001"
    # cut S01-C26 spans 75-78s; dynamics curve (0,0.5)->(68,0.85) clamps to 0.85 past the last point
    assert entry["inherited_effective"]["dynamics"]["level"] == 0.85
    # card must_remove.music [61.6,69.2] merges with the scene dropout overlap source
    removal = entry["post_brief"]["effective_music_removal"]
    assert removal and removal[0]["range_s"] == [61.6, 69.2]
    assert "card" in removal[0]["sources"]


def test_draft_suggests_focus_from_board_pin_without_confirming(tmp_path) -> None:
    rows = default_rows()
    rows[25]["sfx"] = "SFX-04"
    project = write_project(tmp_path, sonic=sonic_block([cane_card()]), board_rows=rows)
    result = sd.draft(project, project / "02_bible/SND.md", project / "04_board/index.csv",
                      "narrative-drama")
    card = next(c for c in result["cut_sound_cards"] if c["cut"] == "S01-C26")
    assert card["sonic_focus"] == ""                       # hint never hardens into the design
    assert card["_suggested"]["sonic_focus"] == "SFX-04"
    assert card["_suggested"]["description"] == "ebony cane striking polished marble"
