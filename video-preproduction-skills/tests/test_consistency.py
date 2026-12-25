"""DES-96 consistency loop gate."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import consistency_gate as gate  # noqa: E402
import consistency_sources as sources  # noqa: E402
from consistency_obligations import derive  # noqa: E402

COLUMNS = ["cut", "beats", "dialogue", "dialogue_text", "characters_visible", "wardrobe", "location", "props",
           "performance", "scene_note", "aspect", "panels", "sheet"]


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def board(root: Path, rows: list[dict]) -> None:
    path = root / "04_board/index.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def rows() -> list[dict]:
    base = {"beats": "PLT@v1.B01", "characters_visible": "CHR-01@v1", "wardrobe": "none", "location": "LOC-01@v1",
            "props": "PRP-01@v1", "aspect": "9:16", "sheet": ""}
    return [
        {**base, "cut": "S01-C01", "dialogue": "D001", "dialogue_text": json.dumps({"D001": "못 버틴다니까."}, ensure_ascii=False),
         "performance": "주인이 세탁소 계산대에서 통지서를 구겨 쥔다", "panels": "S01-C01-P1"},
        {**base, "cut": "S01-C02", "dialogue": "none", "dialogue_text": "{}",
         "performance": "주인이 구겨진 통지서를 다시 펴 본다", "panels": "S01-C02-P1"},
    ]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "p"
    write(root / "01_story/SYN.md", "# SYN\n\n## 로그라인\n\n세탁소 주인이 보증금 인상 통지에 맞선다.\n\n## 피치 비교\n\n- B안: 우주선 액션\n")
    write(root / "01_story/PLT.md", "# PLT\n\n## B01\n\nS01 / 주인이 인상 통지를 받고 버티기로 한다.\n")
    write(root / "01_story/SCR.md", "# SCR\n\n## S01 세탁소\n\n목표: 버티기\n\n지문: 주인이 계산대에서 통지서를 구겨 쥔다.\n\n- D001: 못 버틴다니까.\n\n지문: 구겨진 통지서를 다시 편다.\n")
    write(root / "02_bible/CHR-01.md", "# CHR-01 — 주인\n\n## persona\n결정 규칙: 물러서지 않고 서류를 다시 확인한다.\n")
    write(root / "02_bible/LOC-01.md", "# LOC-01 — 세탁소\n\n좁은 동네 세탁소, 계산대 하나.\n")
    write(root / "02_bible/PRP-01.md", "# PRP-01 — 통지서\n\n보증금 인상 통지서 한 장.\n")
    board(root, rows())
    gate.init(root)
    return root


def panels(root: Path, colours=((200, 10, 10), (10, 10, 200)), size=(360, 640)) -> None:
    from PIL import Image

    for name, colour in zip(("S01-C01-P1", "S01-C02-P1"), colours):
        path = root / f"05_sheet/images/{name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", size, colour).save(path)
    ref = root / "05_sheet/REF/REF-CHR-01-canon.png"
    if not ref.is_file():
        ref.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (512, 512), (40, 90, 40)).save(ref)


def sheet(root: Path) -> None:
    from assemble_sheet import assemble

    out = root / "05_sheet/SHT-01.png"
    for stale in (out, out.with_suffix(".cells.json")):
        stale.unlink(missing_ok=True)
    assemble(root / "04_board/index.csv", root / "05_sheet/images", out, 4, 2, "id", "9:16", 320, "", False)


def answer(packet: dict, item: dict, verdict: str = "pass") -> dict:
    out = {"oid": item["oid"], "verdict": verdict, "evidence": [], "note": "불일치" if verdict != "pass" else ""}
    for side in ("claim", "evidence"):
        if item[side]:
            key = item[side][0]
            out["evidence"].append({"fragment_id": key, "quote": packet["fragments"][key]["text"][:30]})
    if item["mode"] == "visual":
        out["observed"] = "이미지에서 인물과 장소와 소품이 서술과 같음을 직접 확인했다"
    return out


def review(root: Path, scope: str, fail: tuple[str, ...] = (), mode: str = "subagent") -> dict:
    packet = gate.make_packet(root, scope, limit=200)
    canaries = gate.canary_ids(root, packet["packet_id"])
    names = gate.item_names(root, packet["packet_id"])
    verdicts = [answer(packet, i, "fail" if i["oid"] in canaries or names.get(i["oid"]) in fail else "pass")
                for i in packet["items"]]
    return gate.record(root, packet["packet_id"], {"reviewer_mode": mode, "reviewer_id": "r1", "verdicts": verdicts})


def loop(root: Path, scope: str) -> dict:
    for _ in range(8):
        state = gate.status(root, scope)
        if not state["open"]:
            return state
        review(root, scope)
    return gate.status(root, scope)


def open_ids(root: Path, scope: str) -> set[str]:
    return {o["oid"] for o in gate.status(root, scope)["open"]}


# ---- parser -------------------------------------------------------------------------------------

def test_parser_reads_claims_atoms_dialogue_and_skips_pitch_and_intent_heads(project):
    model = sources.load(project)
    assert [c.text for c in model.claims] == ["세탁소 주인이 보증금 인상 통지에 맞선다."]
    scene = model.scenes["S01"]
    assert [a.text for a in scene.atoms] == ["주인이 계산대에서 통지서를 구겨 쥔다.", "구겨진 통지서를 다시 편다."]
    assert scene.dialogue == {"D001": "못 버틴다니까."}


def test_story_core_json_values_become_claims(project):
    write(project / "01_story/SYN.md", '# SYN\n\n## story_core\n\n```json\n{"story_contract": 2, "protagonist": {"want": "가게를 지키는 것"}}\n```\n')
    assert [c.text for c in sources.load(project).claims] == ["protagonist.want: 가게를 지키는 것"]


def test_empty_parse_is_a_failure_not_a_pass(project):
    write(project / "01_story/SCR.md", "# SCR\n\n아무 씬 머리글 없음\n")
    assert "story_structure:SCR" in open_ids(project, "story")


def test_downstream_bookkeeping_columns_do_not_invalidate_verdicts(project):
    loop(project, "board")
    changed = rows()
    changed[0]["sheet"] = "SHT-01@v9#cell-01"
    changed[0]["characters_visible"] = "CHR-01@v7"
    board(project, changed)
    assert gate.status(project, "board")["open"] == []


# ---- structural ---------------------------------------------------------------------------------

def test_missing_asset_and_missing_dialogue_are_code_failures(project):
    changed = rows()
    changed[0].update(characters_visible="CHR-99@v1", dialogue="none", dialogue_text="{}")
    board(project, changed)
    opened = open_ids(project, "board")
    assert "refs_resolve:S01-C01" in opened
    assert "board_coverage:D001" in opened


def test_altered_dialogue_text_fails(project):
    changed = rows()
    changed[0]["dialogue_text"] = json.dumps({"D001": "이제 그만둘래."}, ensure_ascii=False)
    board(project, changed)
    assert "board_coverage:D001" in open_ids(project, "board")


# ---- verdict rules ------------------------------------------------------------------------------

def test_loop_reaches_100_and_score_history_grows(project):
    state = loop(project, "board")
    assert state["open"] == [] and state["score"] == 100.0
    history = (project / "consistency/history.jsonl").read_text(encoding="utf-8").splitlines()
    scores = [json.loads(line)["score"] for line in history]
    assert scores == sorted(scores) and scores[-1] == 100.0 and len(scores) >= 2


def test_upstream_layer_is_reviewed_first(project):
    kinds = {i["kind"] for i in gate.make_packet(project, "board", limit=200)["items"]}
    assert kinds <= {"syn_in_plt", "plt_in_scr", "scr_grounded"}


def test_synopsis_that_disagrees_stays_open_until_fixed_then_only_it_is_rereviewed(project):
    loop(project, "board")
    write(project / "01_story/SYN.md", "# SYN\n\n## 로그라인\n\n우주 해적이 화성을 정복한다.\n")
    stale = gate.status(project, "board")
    assert {o["kind"] for o in stale["open"]} <= {"syn_in_plt", "scr_grounded", "entity_facts"}
    assert stale["score"] < 100.0
    review(project, "board", fail=("syn_in_plt:SYN-01",))
    assert "syn_in_plt:SYN-01" in open_ids(project, "board")
    assert gate.status(project, "board")["next"]["action"] == "fix"


def test_fail_is_sticky_for_unchanged_content_unless_human(project):
    review(project, "story", fail=("syn_in_plt:SYN-01",))
    item = next(o for o in derive(sources.load(project), "story") if o.oid == "syn_in_plt:SYN-01")
    gate.append_verdict(project, {"oid": item.oid, "hash": item.hash, "verdict": "pass", "reviewer_mode": "subagent"})
    assert item.oid in open_ids(project, "story")
    gate.append_verdict(project, {"oid": item.oid, "hash": item.hash, "verdict": "pass", "reviewer_mode": "human"})
    assert item.oid not in open_ids(project, "story")


def test_inline_review_is_rejected(project):
    with pytest.raises(gate.Rejected, match="inline"):
        review(project, "story", mode="inline")


def test_fabricated_quote_is_rejected(project):
    packet = gate.make_packet(project, "story", limit=200)
    canaries = gate.canary_ids(project, packet["packet_id"])
    verdicts = [answer(packet, i, "fail" if i["oid"] in canaries else "pass") for i in packet["items"]]
    victim = next(v for v in verdicts if v["oid"] not in canaries)
    victim["evidence"][0]["quote"] = "원문에 존재하지 않는 인용문"
    with pytest.raises(gate.Rejected, match="quote"):
        gate.record(project, packet["packet_id"], {"reviewer_mode": "subagent", "reviewer_id": "r", "verdicts": verdicts})


def test_rubber_stamp_is_caught_by_canary(project):
    packet = gate.make_packet(project, "story", limit=200)
    assert gate.canary_ids(project, packet["packet_id"])
    with pytest.raises(gate.Rejected, match="canary"):
        gate.record(project, packet["packet_id"],
                    {"reviewer_mode": "subagent", "reviewer_id": "r", "verdicts": [answer(packet, i) for i in packet["items"]]})
    assert not (project / "consistency/verdicts.jsonl").exists()


def test_partial_submission_is_rejected(project):
    packet = gate.make_packet(project, "story", limit=200)
    with pytest.raises(gate.Rejected, match="every item"):
        gate.record(project, packet["packet_id"], {"reviewer_mode": "subagent", "reviewer_id": "r", "verdicts": []})


def test_packet_is_void_when_content_changed_after_it_was_made(project):
    packet = gate.make_packet(project, "story", limit=200)
    write(project / "01_story/SYN.md", "# SYN\n\n## 로그라인\n\n전혀 다른 이야기로 바뀌었다.\n")
    canaries = gate.canary_ids(project, packet["packet_id"])
    verdicts = [answer(packet, i, "fail" if i["oid"] in canaries else "pass") for i in packet["items"]]
    with pytest.raises(gate.Rejected, match="changed"):
        gate.record(project, packet["packet_id"], {"reviewer_mode": "subagent", "reviewer_id": "r", "verdicts": verdicts})


def test_third_distinct_failure_escalates(project):
    for text in ("첫 번째 줄거리 문장이다.", "두 번째 줄거리 문장이다.", "세 번째 줄거리 문장이다."):
        write(project / "01_story/SYN.md", f"# SYN\n\n## 로그라인\n\n{text}\n")
        review(project, "story", fail=("syn_in_plt:SYN-01",))
    state = gate.status(project, "story")
    assert state["escalated"] == ["syn_in_plt:SYN-01"]
    assert state["next"]["action"] == "ask_user"


def test_user_accept_passes_the_gate_but_not_the_score_and_expires_on_change(project):
    loop(project, "story")
    write(project / "01_story/SYN.md", "# SYN\n\n## 로그라인\n\n주인이 결국 가게를 접는다.\n")
    review(project, "story", fail=("syn_in_plt:SYN-01",))
    for oid in open_ids(project, "story"):
        gate.accept(project, oid, "이대로 갈게", "story")
    review_left = gate.status(project, "story")
    assert review_left["open"] == [] and review_left["score"] < 100.0 and review_left["user_accepted"]
    write(project / "01_story/SYN.md", "# SYN\n\n## 로그라인\n\n주인이 이사한다.\n")
    assert open_ids(project, "story")


# ---- images and sheets --------------------------------------------------------------------------

def test_fake_png_and_duplicate_panels_fail(project):
    write(project / "05_sheet/images/S01-C01-P1.png", "png")
    assert "panel_file:S01-C01-P1" in open_ids(project, "images")
    panels(project, colours=((1, 2, 3), (1, 2, 3)))
    assert "panel_file:S01-C02-P1" in open_ids(project, "images")


def test_wrong_aspect_fails(project):
    panels(project, size=(640, 360))
    assert "panel_file:S01-C01-P1" in open_ids(project, "images")


def test_sheet_must_cover_current_panel_bytes(project):
    panels(project)
    assert "sheet_coverage:S01-C01-P1" in open_ids(project, "images")
    sheet(project)
    assert "sheet_coverage:S01-C01-P1" not in open_ids(project, "images")
    panels(project, colours=((9, 9, 9), (10, 10, 200)))
    assert "sheet_coverage:S01-C01-P1" in open_ids(project, "images")


def test_images_full_loop_then_replaced_panel_reopens_only_that_panel(project):
    panels(project)
    sheet(project)
    assert loop(project, "images")["score"] == 100.0
    panels(project, colours=((9, 9, 9), (10, 10, 200)))
    sheet(project)
    opened = open_ids(project, "images")
    # the next cut's defect hunt looks back at this panel, so it reopens too
    assert opened and all("S01-C01" in oid or oid == "panel_defects:S01-C02-P1" for oid in opened)


def test_advisory_items_never_block(project):
    panels(project)
    sheet(project)
    loop(project, "images")
    state = gate.status(project, "images")
    assert state["open"] == [] and "advisory_pct" in state


def test_moved_project_still_resolves_sheet_panel_paths(project, tmp_path):
    import shutil

    panels(project, size=(360, 640))
    other = project / "05_sheet/panels_v7"
    shutil.move(str(project / "05_sheet/images"), other)
    from assemble_sheet import assemble

    assemble(project / "04_board/index.csv", other, project / "05_sheet/SHT-01.png", 4, 2, "id", "9:16", 320, "", False)
    moved = tmp_path / "moved"
    shutil.move(str(project), moved)
    opened = open_ids(moved, "images")
    assert not any(o.startswith(("panel_file", "sheet_coverage")) for o in opened)


def test_packet_sends_each_source_text_once_and_does_not_reveal_canaries(project):
    packet = gate.make_packet(project, "story", limit=200)
    texts = [f["text"] for f in packet["fragments"].values()]
    assert len(texts) == len(set(texts))
    used = {k for i in packet["items"] for side in ("claim", "evidence") for k in i[side]}
    assert used == set(packet["fragments"])
    assert "canar" not in json.dumps(packet) and "+" not in "".join(i["oid"] for i in packet["items"])
    assert {len(i["oid"]) for i in packet["items"]} == {10}
    assert all(set(f) == {"file", "text"} for f in packet["fragments"].values())


# ---- stage gate ---------------------------------------------------------------------------------

def test_stage_gate_blocks_qa_despite_residual_pass_and_waiver(project):
    from cp2 import stage_gate

    write(project / "qa/QAR-1.md", "# QAR-1\nverdict: REVISE\nround: 2\nresidual_risk: 남음\n")
    entry = stage_gate.evaluate(project)["stages"]["QA1"]
    assert entry["exit"] is False and any(p.startswith("consistency") for p in entry["problems"])
    loop(project, "story")
    assert stage_gate.evaluate(project)["stages"]["QA1"]["exit"] is True


def test_stage_gate_without_contract_only_warns(project):
    from cp2 import stage_gate

    (project / "consistency/contract.json").unlink()
    write(project / "qa/QAR-1.md", "# QAR-1\nverdict: PASS\n")
    result = stage_gate.evaluate(project)
    assert result["stages"]["QA1"]["exit"] is True
    assert any("consistency" in w for w in result["warnings"])


def test_stage_gate_blocks_when_the_checker_crashes(project):
    from cp2 import stage_gate

    write(project / "consistency/verdicts.jsonl", "{broken\n")
    write(project / "qa/QAR-1.md", "# QAR-1\nverdict: PASS\n")
    assert stage_gate.evaluate(project)["stages"]["QA1"]["exit"] is False


def test_new_projects_are_enforced_and_resume_shows_the_score(project, tmp_path):
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts"))
    import project_home
    import stage_bridge

    made = project_home.create_project("demo-short", text="30초 코미디 단편 드라마 만들어줘", root=tmp_path)
    assert (made / "consistency/contract.json").is_file()
    assert stage_bridge._resume_consistency_line(project).startswith("일관성: ")
    spec = stage_bridge._stage_spec("QA2", str(project), False)
    assert any("consistency.py check" in c and c.endswith("--scope board") for c in spec["mandatory_commands"])


# ---- review findings: no fail-open, no deadlock --------------------------------------------------

def test_accepting_a_code_failure_expires_when_the_content_changes(project):
    changed = rows()
    changed[0]["dialogue_text"] = json.dumps({"D001": "다른 말 하나."}, ensure_ascii=False)
    board(project, changed)
    gate.accept(project, "board_coverage:D001", "괜찮아", "board")
    assert "board_coverage:D001" not in open_ids(project, "board")
    changed[0]["dialogue_text"] = json.dumps({"D001": "또 전혀 다른 말."}, ensure_ascii=False)
    board(project, changed)
    assert "board_coverage:D001" in open_ids(project, "board")


def test_accepting_a_panel_file_failure_does_not_skip_the_visual_review(project):
    panels(project, size=(640, 360))
    gate.accept(project, "panel_file:S01-C01-P1", "가로도 좋아", "images")
    assert "panel_identity:S01-C01-P1" in open_ids(project, "images")


def test_short_actions_and_claims_are_not_dropped(project):
    write(project / "01_story/SYN.md", "# SYN\n\n## 로그라인\n\n딸이 죽다\n")
    write(project / "01_story/SCR.md", "# SCR\n\n## S01 방\n\n도망친다.\n")
    model = sources.load(project)
    assert [c.text for c in model.claims] == ["딸이 죽다"]
    assert [a.text for a in model.scenes["S01"].atoms] == ["도망친다."]


@pytest.mark.parametrize("extra", [
    "\n### S01 메모\n\n덮어쓰는 메모 본문.\n",
    "\n- D001: 같은 번호 다른 대사.\n",
    "\n## 에필로그\n\n주인이 가게에 불을 지른다.\n",
    "\n```\n닫히지 않은 코드 펜스 뒤의 지문.\n",
])
def test_script_content_that_cannot_be_read_is_a_failure(project, extra):
    path = project / "01_story/SCR.md"
    path.write_text(path.read_text(encoding="utf-8") + extra, encoding="utf-8")
    assert "story_structure:SCR" in open_ids(project, "story")


def test_meta_sections_after_the_scenes_are_allowed(project):
    path = project / "01_story/SCR.md"
    path.write_text(path.read_text(encoding="utf-8") + "\n## 추정량\n\n총 6초.\n", encoding="utf-8")
    assert "story_structure:SCR" not in open_ids(project, "story")


def test_unreadable_asset_references_fail_and_annotations_are_fine(project):
    changed = rows()
    changed[0]["characters_visible"] = "CHR-01@v1(손만);none(인물 없음; 소품만)"
    board(project, changed)
    assert "refs_resolve:S01-C01" not in open_ids(project, "board")
    changed[0]["characters_visible"] = "CHR-01@v1, 주인"
    board(project, changed)
    assert "refs_resolve:S01-C01" in open_ids(project, "board")
    changed[0]["characters_visible"] = "CHR-01@v1, CHR-02"
    board(project, changed)
    assert "refs_resolve:S01-C01" in open_ids(project, "board")


def test_set_assets_get_a_location_check(project):
    write(project / "02_bible/SET-01.md", "# SET-01 — 세트\n\n계산대 세트.\n")
    changed = rows()
    changed[0]["location"] = "SET-01@v1"
    board(project, changed)
    panels(project)
    assert "panel_location:S01-C01-P1" in open_ids(project, "images")


def test_conti_lists_and_camera_columns_reach_the_reviewer(project):
    write(project / "03_conti/CNT.md", "# CNT\n\n- S01-C01: 주인이 칼을 든다\n\n| 시간 | 컷 | 내용 |\n|---|---|---|\n| 0-1 | S01-C02 | 불을 끈다 |\n")
    cuts = sources.load(project).cuts
    assert "칼을 든다" in cuts[0].dossier.text and "불을 끈다" in cuts[1].dossier.text
    assert not {"camera", "state_out"} & sources.BOOKKEEPING_COLUMNS


def test_leftover_sheet_panel_and_replaced_sheet_image_fail(project):
    from PIL import Image

    panels(project)
    sheet(project)
    board(project, rows()[:1])
    assert "sheet_coverage:S01-C02-P1" in open_ids(project, "images")
    board(project, rows())
    Image.new("RGB", (640, 640), (0, 0, 0)).save(project / "05_sheet/SHT-01.png")
    assert "sheet_coverage:SHT-01" in open_ids(project, "images")


def test_inserting_a_line_does_not_give_failed_content_a_fresh_start(project):
    review(project, "story")
    review(project, "board")   # asset layer
    review(project, "board", fail=("action_in_board:S01-A02",))
    path = project / "01_story/SCR.md"
    path.write_text(path.read_text(encoding="utf-8").replace("지문: 주인이 계산대", "지문: 문이 열린다.\n\n지문: 주인이 계산대"), encoding="utf-8")
    state = gate.status(project, "board")
    moved = next(o for o in state["open"] if o["oid"] == "action_in_board:S01-A03")
    assert moved["state"] == "fail"


def test_canary_rejection_voids_the_packet(project):
    packet = gate.make_packet(project, "story", limit=200)
    lazy = {"reviewer_mode": "subagent", "reviewer_id": "r", "verdicts": [answer(packet, i) for i in packet["items"]]}
    with pytest.raises(gate.Rejected, match="canary"):
        gate.record(project, packet["packet_id"], lazy)
    canaries = gate.canary_ids(project, packet["packet_id"])
    fixed = {**lazy, "verdicts": [answer(packet, i, "fail" if i["oid"] in canaries else "pass") for i in packet["items"]]}
    with pytest.raises(gate.Rejected, match="void"):
        gate.record(project, packet["packet_id"], fixed)


def test_duplicate_answers_are_rejected(project):
    packet = gate.make_packet(project, "story", limit=200)
    canaries = gate.canary_ids(project, packet["packet_id"])
    verdicts = [answer(packet, i, "fail" if i["oid"] in canaries else "pass") for i in packet["items"]]
    with pytest.raises(gate.Rejected, match="exactly once"):
        gate.record(project, packet["packet_id"], {"reviewer_mode": "subagent", "reviewer_id": "r", "verdicts": verdicts + verdicts[:1]})


def test_fixing_after_three_failures_leaves_escalation_and_allows_review(project):
    for text in ("첫 번째 줄거리 문장이다.", "두 번째 줄거리 문장이다.", "세 번째 줄거리 문장이다.", "네 번째 고친 문장이다."):
        write(project / "01_story/SYN.md", f"# SYN\n\n## 로그라인\n\n{text}\n")
        if not text.startswith("네"):
            review(project, "story", fail=("syn_in_plt:SYN-01",))
    state = gate.status(project, "story")
    assert state["escalated"] == [] and state["next"]["action"] == "review"


def test_a_short_sheet_is_not_rejected_for_its_height(project):
    panels(project)
    out = project / "05_sheet/SHT-01.png"
    from assemble_sheet import assemble

    assemble(project / "04_board/index.csv", project / "05_sheet/images", out, 4, 1, "id", "16:9", 320, "", False)
    assert "sheet_coverage:SHT-01" not in open_ids(project, "images")


# ---- second QA: things that used to pass at 100% --------------------------------------------------

def closed(project):
    panels(project)
    sheet(project)
    assert loop(project, "images")["open"] == []


def test_replaced_or_broken_character_sheet_reopens_the_gate(project):
    from PIL import Image

    closed(project)
    ref = project / "05_sheet/REF/REF-CHR-01-canon.png"
    Image.new("RGB", (512, 512), (0, 255, 0)).save(ref)
    opened = open_ids(project, "images")
    assert "ref_matches:CHR-01/05_sheet/REF/REF-CHR-01-canon.png" in opened
    assert "panel_identity:S01-C01-P1" in opened        # panels are compared against the sheet
    write(ref, "png")
    assert "ref_file:CHR-01/05_sheet/REF/REF-CHR-01-canon.png" in open_ids(project, "images")


def test_a_character_without_a_sheet_fails_and_panel_reviews_get_the_sheet(project):
    panels(project)
    packet_refs = [o for o in derive(sources.load(project), "images") if o.kind == "panel_identity"]
    assert packet_refs[0].refs == ("05_sheet/REF/REF-CHR-01-canon.png",)
    (project / "05_sheet/REF/REF-CHR-01-canon.png").unlink()
    assert "ref_file:CHR-01" in open_ids(project, "images")


@pytest.mark.parametrize("column", ["characters_visible", "location", "props"])
def test_blanking_a_board_column_cannot_remove_checks_silently(project, column):
    closed(project)
    changed = rows()
    for row in changed:
        row[column] = "none"
    board(project, changed)
    assert any(o.startswith("asset_used:") for o in open_ids(project, "board"))


def test_omitting_a_reference_from_one_cut_is_asked_about(project):
    changed = rows()
    changed[1]["characters_visible"] = "none"
    board(project, changed)
    assert "cut_refs_complete:S01-C02" in open_ids(project, "board")


def test_unused_asset_bible_fails(project):
    write(project / "02_bible/CHR-02.md", "# CHR-02 — 건물주\n\n대본에 없는 인물.\n")
    assert "asset_used:CHR-02" in open_ids(project, "board")


@pytest.mark.parametrize("name", ["02_bible/WLD.md", "02_bible/DNT.md", "03_conti/CNT.md", "04_board/STB.md"])
def test_world_direction_and_scene_level_conti_are_checked(project, name):
    loop(project, "board")
    write(project / name, "# 문서\n\n## 씬 공통\n\n주인은 우주선을 조종한다.\n")
    assert f"doc_consistent:{name}" in open_ids(project, "board")


def test_sheet_registration_is_locked_while_the_board_is_inconsistent(project):
    from cp2 import stage_gate

    write(project / "qa/QAR-2.md", "# QAR-2\nverdict: PASS\n")
    entry = stage_gate.evaluate(project)["stages"]["QA2"]
    assert entry["exit"] is False and any(p.startswith("consistency board") for p in entry["problems"])


def test_sheets_in_a_characters_folder_count_and_retired_ones_do_not(project):
    from PIL import Image

    for name in ("characters/CHR-01_sheet.png", "REF/_old_v1/REF-CHR-01-a.png", "refs/superseded/REF-CHR-01-b.png"):
        path = project / "05_sheet" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (512, 512), (1, 1, 1)).save(path)
    found = [p.name for p in sources.load(project).ref_images["CHR-01"]]
    assert found == ["CHR-01_sheet.png"]


def test_generation_prompts_that_contradict_the_board_are_checked(project):
    closed(project)
    write(project / "06_prompt/VPR-01.md", "a dragon flies over a volcano\n")
    write(project / "06_prompt/VPR-01-v2.md", "용이 화산 위를 난다.\n")
    opened = open_ids(project, "images")
    assert opened == {"prompt_matches:06_prompt/VPR-01-v2.md"}     # only the newest revision


# ---- third QA: second independent attack -----------------------------------------------------------

def scr(project, extra):
    path = project / "01_story/SCR.md"
    path.write_text(path.read_text(encoding="utf-8") + extra, encoding="utf-8")


def test_scene_intent_lines_are_part_of_what_gets_compared(project):
    scr(project, "\n전환: 건물주가 가게에 불을 지른다\n")
    assert "불을 지른다" in sources.load(project).scenes["S01"].full.text


@pytest.mark.parametrize("extra", ["\n## 에필로그 — 범인 확인\n\n범인은 건물주다.\n", "\n```\n주인이 가게를 태운다.\n```\n"])
def test_more_silently_dropped_script_content_fails(project, extra):
    scr(project, extra)
    assert "story_structure:SCR" in open_ids(project, "story")


def test_action_before_the_first_scene_fails(project):
    path = project / "01_story/SCR.md"
    path.write_text(path.read_text(encoding="utf-8").replace("# SCR\n", "# SCR\n\n지문: 가게가 불탄다.\n"), encoding="utf-8")
    assert "story_structure:SCR" in open_ids(project, "story")


def test_any_descriptive_board_column_reaches_the_reviewer(project):
    path = project / "04_board/index.csv"
    text = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join([text[0] + ",action,props_state", *(line + ",가게를 태운다,부서짐" for line in text[1:])]) + "\n", encoding="utf-8")
    dossier = sources.load(project).cuts[0].dossier.text
    assert "가게를 태운다" in dossier and "부서짐" in dossier


def test_reordered_or_retimed_board_makes_the_sheet_stale(project):
    closed(project)
    board(project, rows()[::-1])
    assert "sheet_coverage:order" in open_ids(project, "images")
    changed = rows()
    changed[0]["dialogue_text"] = json.dumps({"D001": "바뀐 자막."}, ensure_ascii=False)
    board(project, changed)
    assert "sheet_coverage:S01-C01-P1" in open_ids(project, "images")


def test_assets_outside_the_bible_folder_root_are_still_tracked(project):
    write(project / "02_assets/characters/CHR-02/CHR-02.md", "# CHR-02 — 건물주\n\n건물주.\n")
    assert "asset_used:CHR-02" in open_ids(project, "board")


def test_offscreen_speaker_counts_as_used(project):
    write(project / "02_bible/CHR-02.md", "# CHR-02 — 건물주\n\n목소리만.\n")
    path = project / "04_board/index.csv"
    text = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join([text[0] + ",speakers_offscreen", text[1] + ",CHR-02@v1", text[2] + ",none"]) + "\n", encoding="utf-8")
    opened = open_ids(project, "board")
    assert "asset_used:CHR-02" not in opened and "refs_resolve:S01-C01" not in opened


def test_declared_unused_asset_is_judged_not_waved_through(project):
    write(project / "02_bible/PRP-02.md", "# PRP-02 — 우산\n\nunused(삭제된 장면)\n")
    opened = open_ids(project, "board")
    assert "asset_used:PRP-02" not in opened and "unused_justified:PRP-02" in opened


def test_combined_bible_documents_resolve(project):
    write(project / "02_bible/WRD.md", "# WRD\n\n## WRD-01a\n\n남색 앞치마.\n")
    changed = rows()
    for row in changed:
        row["wardrobe"] = "WRD-01a@v1"
    board(project, changed)
    assert "refs_resolve:S01-C01" not in open_ids(project, "board")
    assert "남색 앞치마" in sources.load(project).assets["WRD-01a"].text


def test_reviews_that_are_malformed_are_rejected_not_crashed(project):
    packet = gate.make_packet(project, "story", limit=200)
    canaries = gate.canary_ids(project, packet["packet_id"])
    def submit(mutate):
        verdicts = [answer(packet, i, "fail" if i["oid"] in canaries else "pass") for i in packet["items"]]
        mutate(verdicts)
        return gate.record(project, packet["packet_id"], {"reviewer_mode": "subagent", "reviewer_id": "r", "verdicts": verdicts})
    def null_note(v):
        next(x for x in v if x["oid"] in canaries)["note"] = None
    def string_evidence(v):
        next(x for x in v if x["oid"] not in canaries)["evidence"] = ["F001"]
    for bad in (null_note, string_evidence):
        with pytest.raises(gate.Rejected):
            submit(bad)


def test_two_reference_images_with_the_same_name_are_both_reviewable(project):
    from PIL import Image

    for folder, colour in (("CHR-01", (1, 1, 1)), ("CHR-01/cursed", (2, 2, 2))):
        path = project / f"05_sheet/REF/{folder}/front.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (512, 512), colour).save(path)
    ids = [o.oid for o in derive(sources.load(project), "images") if o.kind == "ref_matches"]
    assert len(ids) == len(set(ids)) == 2


def test_a_three_letter_action_can_still_pass(project):
    write(project / "01_story/SCR.md", "# SCR\n\n## S01 세탁소\n\n지문: 암전.\n\n- D001: 못 버틴다니까.\n")
    assert loop(project, "board")["open"] == []


def test_canaries_only_where_an_honest_reviewer_must_fail_them():
    assert not {"panel_identity", "doc_consistent"} & set(gate.CANARY_KINDS)


def test_assembled_reference_boards_and_compiled_prompts_are_checked(project):
    from PIL import Image

    closed(project)
    Image.new("RGB", (512, 512), (3, 3, 3)).save(project / "05_sheet/REF/REF-CAST-BOARD-01.png")
    write(project / "06_prompt/VPR-01.compiled.txt", "a dragon over a volcano")
    opened = open_ids(project, "images")
    assert "ref_matches:unassigned/05_sheet/REF/REF-CAST-BOARD-01.png" in opened
    assert "prompt_matches:06_prompt/VPR-01.compiled.txt" in opened


@pytest.mark.parametrize("aspect", ["9:0", "2.39:1", "세로"])
def test_odd_aspect_values_fail_without_crashing(project, aspect):
    changed = rows()
    changed[0]["aspect"] = aspect
    board(project, changed)
    panels(project)
    assert "panel_file:S01-C01-P1" in open_ids(project, "images")


def test_accepting_an_unread_section_expires_when_it_is_rewritten(project):
    scr(project, "\n## 에필로그\n\n첫 번째 결말.\n")
    gate.accept(project, "story_structure:SCR", "그대로", "story")
    assert "story_structure:SCR" not in open_ids(project, "story")
    path = project / "01_story/SCR.md"
    path.write_text(path.read_text(encoding="utf-8").replace("첫 번째 결말.", "범인은 주인이었다."), encoding="utf-8")
    assert "story_structure:SCR" in open_ids(project, "story")


def test_versioned_file_names_resolve_to_the_newest_revision(project):
    import shutil

    (project / "02_bible/CHR-01.md").rename(project / "02_bible/CHR-01-v1.md")
    write(project / "02_bible/CHR-01-v2.md", "# CHR-01 — 주인\n\n두 번째 판.\n")
    write(project / "02_bible/WLD-v1.md", "# WLD\n\n옛 세계.\n")
    write(project / "02_bible/WLD-v2.md", "# WLD\n\n새 세계.\n")
    model = sources.load(project)
    assert "두 번째 판" in model.assets["CHR-01"].text
    assert [d.text.split()[-2] for d in model.documents if d.file.startswith("02_bible/WLD")] == ["새"]
    assert "refs_resolve:S01-C01" not in open_ids(project, "board")


def test_only_the_newest_sheet_revision_counts(project):
    from assemble_sheet import assemble

    panels(project)
    sheet(project)
    assemble(project / "04_board/index.csv", project / "05_sheet/images", project / "05_sheet/SHT-01-v2.png",
             4, 2, "id", "9:16", 320, "", False)
    assert not any(o.startswith("sheet_coverage") for o in open_ids(project, "images"))


def test_synopsis_text_before_any_section_is_reviewed_except_document_metadata(project):
    write(project / "01_story/SYN.md", "# SYN\n\n- 형식: 9:16 쇼츠\n- 입력 핀: BRF@v1\n- 로그라인: 두 소년이 광장에서 맞붙는다.\n")
    assert [c.text for c in sources.load(project).claims] == ["로그라인: 두 소년이 광장에서 맞붙는다."]


# ---- fourth review ---------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["VPR-01a.md", "VPR-01a.seedance.compiled.txt", "VPR-01.kling.compiled.txt"])
def test_prompt_names_the_compilers_really_write_are_checked(project, name):
    closed(project)
    write(project / "06_prompt" / name, "a dragon flies over a volcano")
    assert f"prompt_matches:06_prompt/{name}" in open_ids(project, "images")


def test_underscore_prompt_revision_replaces_the_old_one(project):
    write(project / "06_prompt/VPR-01.md", "old")
    write(project / "06_prompt/VPR-01_v2.md", "new")
    assert [p.text for p in sources.load(project).prompts] == ["new"]


def test_camera_change_makes_the_sheet_stale():
    assert "camera" in sources.SHEET_COLUMNS


def test_subheadings_of_a_rejected_pitch_are_not_claims(project):
    write(project / "01_story/SYN.md", "# SYN\n\n## 피치 비교\n\n### B안\n\n우주 해적이 화성을 정복한다.\n\n## 로그라인\n\n주인이 버틴다.\n")
    assert [c.text for c in sources.load(project).claims] == ["주인이 버틴다."]


def test_only_the_newest_reference_image_revision_counts(project):
    from PIL import Image

    for n in (1, 2):
        path = project / f"05_sheet/REF/REF-CHR-01-canon-v{n}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (512, 512), (n, n, n)).save(path)
    assert [p.name for p in sources.load(project).ref_images["CHR-01"]] == ["REF-CHR-01-canon-v2.png"]


def test_comment_inside_a_fence_does_not_cut_the_scene_or_the_conti_note(project):
    scr(project, "\n```yaml\n# 전달 메모\n```\n\n지문: 주인이 가게에 불을 지른다.\n")
    write(project / "03_conti/CNT.md", "## S01-C01\n\n```yaml\n# Draft handoff\n```\n\n주인이 칼을 든다\n")
    model = sources.load(project)
    assert any("불을 지른다" in a.text for a in model.scenes["S01"].atoms)
    assert "칼을 든다" in model.cuts[0].dossier.text


def test_empty_row_aspect_uses_the_header_delivery_aspect(project):
    write(project / "04_board/index-header.json", json.dumps({"delivery_aspect": "r9_16"}))
    changed = rows()
    for row in changed:
        row["aspect"] = ""
    board(project, changed)
    panels(project, size=(640, 360))
    assert "panel_file:S01-C01-P1" in open_ids(project, "images")


def test_group_heading_in_a_combined_bible_is_not_an_asset(project):
    write(project / "02_bible/WRD.md", "# WRD\n\n## WRD-01 — 주인 의상\n\n### WRD-01a\n\n남색 앞치마.\n")
    assert [r for r in sources.load(project).assets if r.startswith("WRD")] == ["WRD-01a"]


def test_array_verdict_file_is_rejected(project):
    packet = gate.make_packet(project, "story", limit=200)
    with pytest.raises(gate.Rejected):
        gate.record(project, packet["packet_id"], [{"oid": "x"}])


def test_adjacent_panels_are_compared_with_each_other(project):
    panels(project)
    items = {o.oid: o for o in derive(sources.load(project), "images")}
    item = items["panel_continuity:S01-C01-P1>S01-C02-P1"]
    assert item.image == "05_sheet/images/S01-C02-P1.png" and item.refs == ("05_sheet/images/S01-C01-P1.png",)
    before = item.hash
    panels(project, colours=((9, 9, 9), (10, 10, 200)))       # only the earlier panel changed
    after = {o.oid: o.hash for o in derive(sources.load(project), "images")}
    assert after["panel_continuity:S01-C01-P1>S01-C02-P1"] != before


def test_shot_size_written_on_the_board_is_required(project):
    panels(project)
    item = next(o for o in derive(sources.load(project), "images") if o.oid == "panel_framing:S01-C01-P1")
    assert item.required
    review(project, "images")
    assert "panel_framing:S01-C01-P1" in {o.oid for o in derive(sources.load(project), "images") if o.required}


def test_sheet_captions_can_draw_korean():
    from assemble_sheet import caption_font

    font = caption_font()
    assert bytes(font.getmask("가")) != bytes(font.getmask("힣"))     # not the same missing-glyph box


def test_every_panel_gets_an_open_ended_defect_hunt(project):
    panels(project)
    items = {o.oid: o for o in derive(sources.load(project), "images")}
    hunt = items["panel_defects:S01-C02-P1"]
    assert hunt.required and hunt.refs[0] == "05_sheet/images/S01-C01-P1.png"
    assert "05_sheet/REF/REF-CHR-01-canon.png" in hunt.refs


# ---- cli ----------------------------------------------------------------------------------------

def test_cli_exit_codes(project, tmp_path, capsys):
    import consistency

    assert consistency.main(["check", "--project", str(project), "--scope", "story"]) == 1
    assert (project / "consistency/report.md").is_file()
    loop(project, "story")
    assert consistency.main(["check", "--project", str(project), "--scope", "story"]) == 0
    assert consistency.main(["check", "--project", str(tmp_path / "nope")]) == 2
