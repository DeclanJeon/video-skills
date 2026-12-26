"""Tests for DES-100: opt-in preprod_mode='frame_driven' rough preprod -> frame-driven production."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
ROOT_SCRIPTS = REPO_ROOT / "scripts"
for p in (str(PRE_SCRIPTS), str(ROOT_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from cp2 import prompt_compile, stage_gate  # noqa: E402
from cp2.ledger import Ledger  # noqa: E402
import consistency_gate  # noqa: E402
import consistency_obligations as obs  # noqa: E402
import consistency_sources as csrc  # noqa: E402
import direction_brief  # noqa: E402
import index_lint  # noqa: E402
import project_pre_to_pro  # noqa: E402
import scene_production_emit  # noqa: E402
import stage_bridge  # noqa: E402


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _write_png(path: Path, size: tuple[int, int] = (320, 320), color: tuple[int, int, int] = (40, 80, 120)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")
    return path


def _build_frame_driven_project(tmp_path: Path, *, mode: str | None = "frame_driven", with_ref_png: bool = True) -> Path:
    root = tmp_path / "proj_fd"
    root.mkdir(parents=True, exist_ok=True)

    # 00_brief
    idx_data: dict = {"route": "R-LIVE", "ready": True}
    if mode is not None:
        idx_data["preprod_mode"] = mode
    _write(root / "00_brief/index.json", json.dumps(idx_data, indent=2))
    _write(root / "00_brief/GPR.json", json.dumps({"route": "R-LIVE", "axes": {}}, indent=2))
    brf = _write(root / "00_brief/BRF.md", "# BRF\nBrief text.\n")
    bor = _write(root / "00_brief/BOR.md", "# BOR\nBorrow ledger.\n")
    bmk1 = _write(root / "00_brief/BMK-01.md", "# BMK-01\nRef 1.\n")
    bmk2 = _write(root / "00_brief/BMK-02.md", "# BMK-02\nRef 2.\n")
    bmk3 = _write(root / "00_brief/BMK-03.md", "# BMK-03\nRef 3.\n")

    # 01_story
    syn = _write(
        root / "01_story/SYN.md",
        "# SYN\n\n## Logline\n지하철에서 잃어버린 편지를 찾는 민수의 이야기.\n",
    )
    plt = _write(
        root / "01_story/PLT.md",
        "# PLT\n\n## B01\n- scenes: S01\n민수가 지하철 플랫폼에서 편지를 발견한다.\n",
    )
    scr = _write(
        root / "01_story/SCR.md",
        "# SCR\n\n## S01\n지하철 플랫폼. 민수가 붉은 봉투를 집어 든다.\n\n"
        "- D001: 이게 왜 여기 있지?\n"
        "  meta: 민수 | 보통 | 의문\n\n"
        "```speech-timing\n"
        '[{"ids": ["D001"], "start": 0.5, "end": 2.5, "text": "이게 왜 여기 있지?"}]\n'
        "```\n",
    )

    # QA1
    qar1 = _write(
        root / "01_story/QAR-1.md",
        "# QAR-1\nreviewer_mode: subagent\nVerdict: PASS\n",
    )

    # 02_bible
    wld = _write(root / "02_bible/WLD.md", "# WLD\n현대 서울 지하철 세계관.\n")
    chr1 = _write(
        root / "02_bible/CHR-01.md",
        "# CHR-01 — 민수\n\n## anchor\n20대 후반 한국 남성, 검은 코트, 짧은 흑발.\n",
    )
    loc1 = _write(
        root / "02_bible/LOC-01.md",
        "# LOC-01 — 지하철 플랫폼\n\n## anchor\n형광등 아래 텅 빈 심야 지하철 승강장.\n",
    )
    prp1 = _write(
        root / "02_bible/PRP-01.md",
        "# PRP-01 — 붉은 봉투\n\n## anchor\n손때 묻은 붉은 종이 봉투.\n",
    )
    snd1 = _write(root / "02_bible/SND.md", "# SND\n현장음 중심.\n")
    if with_ref_png:
        _write_png(root / "02_bible/refs/CHR-01.png")
        _write_png(root / "02_bible/refs/LOC-01.png")
        _write_png(root / "02_bible/refs/PRP-01.png")

    _write(
        root / "02_bible/bible-inventory.json",
        json.dumps(
            {
                "screenplay": "SCR@v1",
                "entries": [
                    {"entity": "민수", "kind": "CHR", "ref": "CHR-01@v1"},
                    {"entity": "지하철 플랫폼", "kind": "LOC", "ref": "LOC-01@v1"},
                    {"entity": "붉은 봉투", "kind": "PRP", "ref": "PRP-01@v1"},
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
    )

    # 04_board (10-column rough board, NO STB.md, NO DNT, NO LOOK, NO t_start/t_end)
    hdr = {
        "BRF": "BRF@v1",
        "BOR": "BOR@v1",
        "SYN": "SYN@v1",
        "PLT": "PLT@v1",
        "SCR": "SCR@v1",
        "WLD": "WLD@v1",
        "SND": "SND@v1",
        "BMK": ["BMK-01@v1", "BMK-02@v1", "BMK-03@v1"],
        "QAR": ["QAR-1@v1"],
        "runtime_s": 8,
        "aspect": "16:9",
        "fps": 24,
        "audio_path": "native",
    }
    if mode is not None:
        hdr["preprod_mode"] = mode
    _write(root / "04_board/index-header.json", json.dumps(hdr, ensure_ascii=False, indent=2))

    csv_path = root / "04_board/index.csv"
    fieldnames = [
        "cut",
        "scene",
        "beats",
        "dialogue_text",
        "characters_visible",
        "location",
        "props",
        "panel_scale",
        "start_source",
        "end_state",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow(
            {
                "cut": "S01-C01",
                "scene": "SCR@v1#S01",
                "beats": "PLT@v1#B01",
                "dialogue_text": json.dumps({"D001": "이게 왜 여기 있지?"}, ensure_ascii=False),
                "characters_visible": "CHR-01@v1",
                "location": "LOC-01@v1",
                "props": "PRP-01@v1",
                "panel_scale": "MCU",
                "start_source": "ref_frame",
                "end_state": "민수가 붉은 봉투를 두 손에 쥔 채 시선을 정면으로 돌린 상태",
            }
        )

    # Register all artifacts in ledger.json
    artifacts = {}
    for aid, path in (
        ("BRF", brf),
        ("BOR", bor),
        ("BMK-01", bmk1),
        ("BMK-02", bmk2),
        ("BMK-03", bmk3),
        ("SYN", syn),
        ("PLT", plt),
        ("SCR", scr),
        ("QAR-1", qar1),
        ("WLD", wld),
        ("CHR-01", chr1),
        ("LOC-01", loc1),
        ("PRP-01", prp1),
        ("SND", snd1),
    ):
        artifacts[aid] = [
            {
                "version": 1,
                "status": "current",
                "path": path.relative_to(root).as_posix(),
                "sha256": _sha256(path),
                "consumes": [],
            }
        ]
    _write(root / "ledger.json", json.dumps({"schema_version": 1, "artifacts": artifacts}, ensure_ascii=False, indent=2))
    return root


def test_preprod_mode_defaults_to_standard_and_priority(tmp_path: Path) -> None:
    proj = tmp_path / "p"
    proj.mkdir()
    assert stage_gate.preprod_mode(proj) == "standard"

    _write(proj / "04_board/index-header.json", json.dumps({"preprod_mode": "frame_driven"}))
    assert stage_gate.preprod_mode(proj) == "frame_driven"

    _write(proj / "00_brief/direction-brief.json", json.dumps({"preprod_mode": "standard"}))
    assert stage_gate.preprod_mode(proj) == "standard"

    _write(proj / "00_brief/index.json", json.dumps({"preprod_mode": "frame_driven"}))
    assert stage_gate.preprod_mode(proj) == "frame_driven"

    # Unknown values safely fall back to standard
    _write(proj / "00_brief/index.json", json.dumps({"preprod_mode": "invalid_mode"}))
    _write(proj / "00_brief/direction-brief.json", json.dumps({"preprod_mode": "invalid_mode"}))
    _write(proj / "04_board/index-header.json", json.dumps({"preprod_mode": "invalid_mode"}))
    assert stage_gate.preprod_mode(proj) == "standard"


def test_stage_gate_frame_driven_skips_and_pre_complete(tmp_path: Path) -> None:
    proj = _build_frame_driven_project(tmp_path, mode="frame_driven")
    verdict = stage_gate.evaluate(proj)

    assert verdict["preprod_mode"] == "frame_driven"
    assert verdict["current"] is None
    assert verdict["pre_complete"] is True
    assert verdict["entry_blockers"] == []
    for st in stage_gate.FRAME_DRIVEN_SKIPS:
        assert verdict["stages"][st]["required"] is False
        assert verdict["stages"][st]["skipped"] == "preprod_mode:frame_driven"
    for st in ("P0", "P1", "QA1", "P2", "P4"):
        assert verdict["stages"][st]["required"] is True
        assert verdict["stages"][st]["exit"] is True

    # Standard mode on the same lightweight project must NOT be pre_complete
    std_proj = _build_frame_driven_project(tmp_path / "std", mode=None)
    std_verdict = stage_gate.evaluate(std_proj)
    assert std_verdict["preprod_mode"] == "standard"
    assert std_verdict["pre_complete"] is False
    assert std_verdict["current"] == "DNT"


def test_consistency_frame_driven_scope(tmp_path: Path) -> None:
    proj = _build_frame_driven_project(tmp_path, mode="frame_driven", with_ref_png=True)
    model = csrc.load(proj)

    fd_obs = obs.derive(model, "frame_driven")
    fd_kinds = {o.kind for o in fd_obs}
    assert "story_structure" in fd_kinds
    assert "refs_resolve" in fd_kinds
    assert "board_coverage" in fd_kinds
    assert "ref_file" in fd_kinds
    assert "ref_matches" in fd_kinds
    # Detailed board/panel/sheet/prompt checks are deferred
    for deferred in ("action_in_board", "panel_framing", "panel_action", "sheet_coverage", "prompt_matches"):
        assert deferred not in fd_kinds

    # Enforcing consistency blocks P4 until story/ref_matches are reviewed
    consistency_gate.init(proj)
    verdict = stage_gate.evaluate(proj)
    assert verdict["stages"]["QA1"]["exit"] is False
    assert any("consistency story" in p for p in verdict["stages"]["QA1"]["problems"])
    assert any("consistency frame_driven" in p for p in verdict["stages"]["P4"]["problems"])

    # Missing character ref PNG surfaces as code failure in frame_driven scope
    proj_noref = _build_frame_driven_project(tmp_path / "noref", mode="frame_driven", with_ref_png=False)
    st = consistency_gate.status(proj_noref, "frame_driven")
    assert any(o["oid"] == "ref_file:CHR-01" and o["state"] == "fail" for o in st["open"])


def test_index_lint_rough_10col_board_and_immutable_locks(tmp_path: Path) -> None:
    proj = _build_frame_driven_project(tmp_path, mode="frame_driven")
    findings = index_lint.lint_project(proj, "board")
    assert findings == []

    # Mutating dialogue_text must still trigger IX06
    csv_path = proj / "04_board/index.csv"
    text = csv_path.read_text(encoding="utf-8")
    csv_path.write_text(text.replace("이게 왜 여기 있지?", "변조된 대사"), encoding="utf-8")
    bad_dialogue = index_lint.lint_project(proj, "board")
    assert any(f["code"] == "IX06" for f in bad_dialogue)

    # Restore dialogue, test invalid start_source & unregistered CHR
    csv_path.write_text(
        text.replace("ref_frame", "unknown_src").replace("CHR-01@v1", "CHR-99@v1"),
        encoding="utf-8",
    )
    bad_refs = index_lint.lint_project(proj, "board")
    assert any(f["code"] == "IX02" and "start_source" in f["target"] for f in bad_refs)
    assert any(f["code"] == "IX02" and "characters_visible" in f["target"] for f in bad_refs)


def test_project_pre_to_pro_frame_driven_handoff(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CP2_STAGE_LOCK", "on")
    proj = _build_frame_driven_project(tmp_path, mode="frame_driven")
    rc, res = project_pre_to_pro.project_pre_to_pro(proj)
    assert rc == 0, res
    assert res["ok"] is True
    assert res["preprod_mode"] == "frame_driven"

    smap = json.loads((proj / "production-source-map-v1.json").read_text(encoding="utf-8"))
    assert smap["preprod_mode"] == "frame_driven"
    assert smap["gmf_required"] is False
    assert smap["frame_driven_workflow"]["loop"] == [
        "lock_start_end_frames",
        "refine_and_compile_prompt",
        "generate_and_qa5",
    ]
    assert smap["cuts"][0]["panel_scale"] == "MCU"
    assert smap["cuts"][0]["start_source"] == "ref_frame"
    assert smap["cuts"][0]["dialogue"] == ["D001"]
    assert smap["cuts"][0]["t_start"] == 0.0
    assert smap["cuts"][0]["t_end"] == 8.0


def test_prompt_compile_frame_refinement_note_and_sidecar(tmp_path: Path) -> None:
    vpr = (
        "[B1]\nMedium close-up, 16:9.\n"
        "[B2]\nSuspense beat.\n"
        "[B3]\nMinsu in black coat.\n"
        "[B4]\nEmpty subway platform at night.\n"
        "[B5]\n0.0-4.0s: Minsu picks up the red envelope.\n"
        "[B6]\nSubtle train rumble.\n"
        "[B7]\nno subtitles, no BGM.\n"
        "[B8]\nEnds holding envelope.\n"
    )
    profile = {
        "id": "generic_flf2v",
        "dialect": "generic",
        "models": ["generic-v1"],
        "max_prompt_chars": 2000,
    }
    side_std = {"generation_mode": "flf2v", "duration_s": 4, "prompt_language": "ko", "shots": []}
    res_std = prompt_compile.compile_for_model(vpr, side_std, model_profile=profile)
    assert "frame_refinement_applied" not in res_std["provider_params"]
    assert res_std["provider_params"]["prompt_language"] == "en"
    assert "Frame refinement:" not in res_std["compiled_prompt"]

    side_fd = {
        "preprod_mode": "frame_driven",
        "generation_mode": "flf2v",
        "duration_s": 4,
        "prompt_language": "ko",
        "shots": [],
        "frame_refinement_note": {
            "camera": "slow push-in from the left negative space of the start frame",
            "lighting": "keep flickering fluorescent tube light",
        },
    }
    res_fd = prompt_compile.compile_for_model(vpr, side_fd, model_profile=profile)
    assert res_fd["provider_params"]["preprod_mode"] == "frame_driven"
    assert res_fd["provider_params"]["frame_refinement_applied"] is True
    assert res_fd["provider_params"]["prompt_language"] == "en"
    assert "Frame refinement:" in res_fd["compiled_prompt"]
    assert "slow push-in" in res_fd["compiled_prompt"]

    # Sidecar preservation in scene_production_emit
    proj = _build_frame_driven_project(tmp_path, mode="frame_driven")
    sidecar = scene_production_emit.build_sidecar(
        proj,
        {
            "id": "VPR-01",
            "gen": "GEN-01",
            "target_model": "seedance_2_6",
            "duration_s": 4.0,
            "aspect": "16:9",
            "preprod_mode": "frame_driven",
            "frame_refinement_note": "시작 프레임 시선 방향 유지",
            "shots": [{"a": 0.0, "b": 4.0, "ids": ["S01-C01"], "lines": {}}],
        },
        [],
        ("prompt", {"dialogue": {}}),
        {"gen": "GEN-01", "kind": "normal"},
    )
    assert sidecar["preprod_mode"] == "frame_driven"
    assert sidecar["frame_refinement_note"] == "시작 프레임 시선 방향 유지"


def test_direction_brief_and_stage_bridge_frame_driven(tmp_path: Path) -> None:
    brief = direction_brief.skeleton(
        request="짧은 미스터리 쇼츠",
        route="R-LIVE",
        project_id="proj_fd",
        preprod_mode="frame_driven",
    )
    assert brief["preprod_mode"] == "frame_driven"
    # Legacy brief without preprod_mode remains valid wrt preprod_mode check
    legacy = dict(brief)
    legacy.pop("preprod_mode")
    res_legacy = direction_brief.validate(legacy, [])
    assert not any("preprod_mode" in msg for msg in res_legacy["blocking"])

    bad = dict(brief, preprod_mode="bogus")
    res_bad = direction_brief.validate(bad, [])
    assert any("preprod_mode" in msg for msg in res_bad["blocking"])

    # stage_bridge surfaces preprod_mode and GEN 3-step loop
    proj = _build_frame_driven_project(tmp_path, mode="frame_driven")
    plan = stage_bridge.build_plan(project=proj, goal="final", endpoint="full", genre=None)
    assert plan["preprod_mode"] == "frame_driven"
    assert plan["pre_complete"] is True

    payload_gen = stage_bridge.build_bridge_payload(project=proj, stage="auto", goal="final", genre=None)
    assert payload_gen["preprod_mode"] == "frame_driven"
    assert payload_gen["stage"] == "GEN"
    assert any("100-frame-driven-rough-preprod-mode.md" in s for s in payload_gen["mandatory_read_skills"])
    assert any("frame_refinement_note" in g for g in payload_gen["exit_gates"])


def test_default_preprod_mode_resolution_for_new_projects(tmp_path: Path) -> None:
    import project_home  # noqa: PLC0415

    # Default new AI video request -> standard (precision design + selective Start/End frame lock & prev_tail chaining)
    assert stage_gate.resolve_default_preprod_mode(request="짧은 AI 스릴러 쇼츠 만들어줘") == (
        "standard",
        "default_new_project",
    )
    # Explicit rough / fast opt-in -> frame_driven
    for phrase in (
        "러프로 쇼츠 빠르게 만들어줘",
        "러프 프리 모드로 진행해줘",
        "초고속 테스트 영상 뽑아줘",
        "run with frame_driven mode",
    ):
        mode, reason = stage_gate.resolve_default_preprod_mode(request=phrase)
        assert mode == "frame_driven", phrase
        assert reason == "request_frame_driven", phrase

    # Precision requests -> standard
    for phrase in (
        "정밀하게 프리프로덕션부터 만들어줘",
        "풀 콘티랑 스토리보드 시트까지 뽑아줘",
        "애니매틱까지 검수해서 제작해줘",
        "외주 납품용 광고 제작해줘",
        "run with full preprod",
    ):
        mode, reason = stage_gate.resolve_default_preprod_mode(request=phrase)
        assert mode == "standard", phrase
        assert reason == "request_precision", phrase

    # Preprod-only routes & scope='pre' -> standard (even if rough wording appears)
    for rt in ("R-ANIMATIC", "R-STILLS", "R-WEBTOON-SHORTS"):
        assert stage_gate.resolve_default_preprod_mode(request="러프로 영상 만들어줘", route=rt) == (
            "standard",
            f"route:{rt}",
        )
    assert stage_gate.resolve_default_preprod_mode(request="러프로 쇼츠 기획해줘", scope="pre") == (
        "standard",
        "scope:pre",
    )

    # Explicit override always wins
    assert stage_gate.resolve_default_preprod_mode(request="정밀하게", explicit="frame_driven") == (
        "frame_driven",
        "explicit",
    )
    assert stage_gate.resolve_default_preprod_mode(request="러프로 쇼츠 만들어줘", explicit="standard") == (
        "standard",
        "explicit",
    )

    # direction_brief.skeleton auto-defaults to standard, flips to frame_driven on rough opt-in
    b_default = direction_brief.skeleton(request="숏폼 미스터리 만들어줘", route="R-LIVE", project_id="p1")
    assert b_default["preprod_mode"] == "standard"
    b_rough = direction_brief.skeleton(request="러프로 빠르게 쇼츠 만들어줘", route="R-LIVE", project_id="p2")
    assert b_rough["preprod_mode"] == "frame_driven"

    # project_home.create_project records preprod_mode and stage_gate reads it
    p_std = project_home.create_project("demo-std", text="숏폼 쇼츠 하나 제작해줘", root=tmp_path)
    rec_std = json.loads((p_std / "project_home.json").read_text(encoding="utf-8"))
    assert rec_std["preprod_mode"] == "standard"
    assert stage_gate.preprod_mode(p_std) == "standard"

    p_fd = project_home.create_project("demo-fd", text="러프로 숏폼 쇼츠 하나 제작해줘", root=tmp_path)
    rec_fd = json.loads((p_fd / "project_home.json").read_text(encoding="utf-8"))
    assert rec_fd["preprod_mode"] == "frame_driven"
    assert stage_gate.preprod_mode(p_fd) == "frame_driven"

    p_pre = project_home.create_project("demo-pre", text="러프로 쇼츠 기획만 해줘", scope="pre", root=tmp_path)
    assert stage_gate.preprod_mode(p_pre) == "standard"


def test_auto_derive_start_source_and_end_state_hands_off(tmp_path: Path, monkeypatch) -> None:
    import rough_board_anchors  # noqa: PLC0415

    monkeypatch.setenv("CP2_STAGE_LOCK", "on")
    proj = _build_frame_driven_project(tmp_path, mode="frame_driven")

    # Replace index.csv with 3 rough cuts leaving start_source & end_state BLANK / TBD
    csv_path = proj / "04_board/index.csv"
    fieldnames = [
        "cut", "scene", "beats", "dialogue_text", "characters_visible",
        "location", "props", "panel_scale", "start_source", "end_state",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerow({
            "cut": "S01-C01", "scene": "SCR@v1#S01", "beats": "PLT@v1#B01",
            "dialogue_text": json.dumps({"D001": "이게 왜 여기 있지?"}, ensure_ascii=False),
            "characters_visible": "CHR-01@v1", "location": "LOC-01@v1", "props": "PRP-01@v1",
            "panel_scale": "MS", "start_source": "", "end_state": "",
        })
        w.writerow({
            "cut": "S01-C02", "scene": "SCR@v1#S01", "beats": "PLT@v1#B01",
            "dialogue_text": "{}",
            "characters_visible": "CHR-01@v1", "location": "LOC-01@v1", "props": "PRP-01@v1",
            "panel_scale": "CU", "start_source": "TBD", "end_state": "TBD",
        })
        w.writerow({
            "cut": "S01-C03", "scene": "SCR@v1#S01", "beats": "PLT@v1#B01",
            "dialogue_text": "{}",
            "characters_visible": "CHR-01@v1", "location": "LOC-01@v1", "props": "none",
            "panel_scale": "ECU", "start_source": "flf2v", "end_state": "{}",
        })

    # Optional acting-plan tail should enrich end_state automatically
    _write(
        proj / "06_prompt/acting-plan-v1.json",
        json.dumps({
            "format": "acting-plan/1",
            "scene_id": "S01",
            "clips": [{"shots": [{"acting_sub_beats": [{
                "gaze": "시선이 봉투로 내려갔다 정면을 향함",
                "physical_action": "봉투를 쥔 손가락이 미세하게 조여든다",
                "facs_au": ["AU4", "AU7"],
            }]}]}],
        }, ensure_ascii=False),
    )

    # 1. index_lint must NOT block blank/TBD start_source or end_state in frame_driven mode
    assert index_lint.lint_project(proj, "board") == []

    # 2. project_pre_to_pro auto-derives start_source & structured 5-key end_state without user input
    rc, res = project_pre_to_pro.project_pre_to_pro(proj, force=True)
    assert rc == 0, res
    smap = json.loads((proj / "production-source-map-v1.json").read_text(encoding="utf-8"))
    cuts = {c["cut"]: c for c in smap["cuts"]}
    assert cuts["S01-C01"]["start_source"] == "panel"
    assert cuts["S01-C02"]["start_source"] == "prev_tail"
    assert cuts["S01-C03"]["start_source"] == "flf2v"  # explicit value preserved!

    end1 = json.loads(cuts["S01-C01"]["end_state"])
    assert {"position", "posture", "gaze", "hands", "props"} <= set(end1.keys())
    assert end1["auto_derived"] is True
    assert end1["facs_au"] == "AU4+AU7"
    assert "봉투를 쥔 손가락" in end1["posture"]
    assert smap["frame_driven_workflow"]["auto_derived_anchors"]["start_source_filled"] == 2
    assert smap["frame_driven_workflow"]["auto_derived_anchors"]["end_state_filled"] == 3
    assert "frame_lock.py" in smap["frame_driven_workflow"]["frame_lock_gate"]

    # 3. Direct CLI helper fills 04_board/index.csv in place cleanly
    fill_res = rough_board_anchors.fill_project_board(proj, write=True)
    assert fill_res["written"] is True
    assert fill_res["start_source_filled"] == 2
    assert fill_res["end_state_filled"] == 3
    assert index_lint.lint_project(proj, "board") == []


