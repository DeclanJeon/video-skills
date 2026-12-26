"""Tests for DES-103: 3-checkpoint autonomy, rough board builder, auto acting_planner,
sequential prev_tail chaining (review -> tail_extract -> frame_lock), checkpoint reports,
surgical rollback impact map, bundled credit approval, and budget circuit breaker."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
PROD_PKG = REPO_ROOT / "video-production-skills"
ROOT_SCRIPTS = REPO_ROOT / "scripts"
for _p in (str(PRE_SCRIPTS), str(PROD_PKG), str(ROOT_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import checkpoint_report  # noqa: E402
import direction_brief  # noqa: E402
import index_lint  # noqa: E402
import project_pre_to_pro  # noqa: E402
import rough_board_anchors  # noqa: E402
import stage_bridge  # noqa: E402
from cp2 import credit_gate, credit_spend  # noqa: E402
from production.credit import check_budget_circuit_breaker  # noqa: E402
from production.frame_lock import (  # noqa: E402
    FRAME_QA_LOCK_FILE,
    enforce_frame_lock,
    record_derived_tail_lock,
    verify_clip_locks,
)
from production.models import (  # noqa: E402
    Authority,
    Batch,
    Binding,
    Capability,
    Clip,
    ContractError,
    JoinPlan,
    Pin,
    Playback,
    Reference,
    Requirement,
    Review,
    Selection,
    SourceRange,
    State,
    Take,
    Verdict,
)
from production.tail_extract import auto_extract_for_dependents  # noqa: E402


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _write_png(path: Path, size: tuple[int, int] = (512, 288)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", size, (30, 50, 70))
    # Add high-contrast pattern so sharpness_score is clearly > 1.0
    for x in range(0, size[0], 16):
        for y in range(0, size[1], 16):
            if (x // 16 + y // 16) % 2 == 0:
                for dx in range(min(8, size[0] - x)):
                    for dy in range(min(8, size[1] - y)):
                        img.putpixel((x + dx, y + dy), (220, 200, 180))
    img.save(path, format="PNG")
    return path


def _build_minimal_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj_103"
    root.mkdir(parents=True, exist_ok=True)
    _write(root / "00_brief/index.json", json.dumps({"route": "R-LIVE", "ready": True, "preprod_mode": "frame_driven", "autonomy_mode": "checkpoint_3"}, indent=2))
    _write(root / "00_brief/GPR.json", json.dumps({"route": "R-LIVE", "axes": {}}, indent=2))
    brf = _write(root / "00_brief/BRF.md", "# BRF\nBrief.\n")
    bor = _write(root / "00_brief/BOR.md", "# BOR\nBorrow.\n")
    bmk1 = _write(root / "00_brief/BMK-01.md", "# BMK-01\nRef 1.\n")
    bmk2 = _write(root / "00_brief/BMK-02.md", "# BMK-02\nRef 2.\n")
    bmk3 = _write(root / "00_brief/BMK-03.md", "# BMK-03\nRef 3.\n")
    syn = _write(root / "01_story/SYN.md", "# SYN\n\n## Logline\n현관에서 마주 선 부부의 긴장된 대화.\n")
    plt = _write(root / "01_story/PLT.md", "# PLT\n\n## B01\n- scenes: S01\n현관에서 갈등이 폭발한다.\n")
    scr = _write(
        root / "01_story/SCR.md",
        "# SCR\n\n## S01 현관 대치\n현관 앞에서 남자와 여자가 마주 서 있다.\n\n"
        "- D001: 십팔 년을 같은 자리에 서 있었어.\n"
        "  meta: 남자 | 빠름 | 억눌린 분노\n"
        "- D002: 나도 당신 옆에 서 있었어!\n"
        "  meta: 여자 | 빠름 | 반격 분노\n\n"
        "```speech-timing\n"
        '[{"ids": ["D001"], "start": 0.0, "end": 3.5, "text": "십팔 년을 같은 자리에 서 있었어."},'
        '{"ids": ["D002"], "start": 3.5, "end": 7.0, "text": "나도 당신 옆에 서 있었어!"}]\n'
        "```\n",
    )
    qar1 = _write(root / "01_story/QAR-1.md", "# QAR-1\nreviewer_mode: subagent\nVerdict: PASS\n")
    wld = _write(root / "02_bible/WLD.md", "# WLD\n현대 가정.\n")
    chr1 = _write(root / "02_bible/CHR-01.md", "# CHR-01 — 남자\n\n## anchor\n50대 중년 남성.\n")
    chr2 = _write(root / "02_bible/CHR-02.md", "# CHR-02 — 여자\n\n## anchor\n40대 후반 여성.\n")
    loc1 = _write(root / "02_bible/LOC-01.md", "# LOC-01 — 현관\n\n## anchor\n낡은 나무 현관.\n")
    snd1 = _write(root / "02_bible/SND.md", "# SND\n현장음 중심.\n")
    _write_png(root / "02_bible/refs/CHR-01.png")
    _write_png(root / "02_bible/refs/CHR-02.png")
    _write_png(root / "02_bible/refs/LOC-01.png")
    _write(
        root / "02_bible/bible-inventory.json",
        json.dumps(
            {
                "screenplay": "SCR@v1",
                "entries": [
                    {"entity": "남자", "kind": "CHR", "ref": "CHR-01@v1"},
                    {"entity": "여자", "kind": "CHR", "ref": "CHR-02@v1"},
                    {"entity": "현관", "kind": "LOC", "ref": "LOC-01@v1"},
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
    )

    artifacts = {}
    for aid, path in (
        ("BRF", brf), ("BOR", bor), ("BMK-01", bmk1), ("BMK-02", bmk2), ("BMK-03", bmk3),
        ("SYN", syn), ("PLT", plt), ("SCR", scr), ("QAR-1", qar1),
        ("WLD", wld), ("CHR-01", chr1), ("CHR-02", chr2), ("LOC-01", loc1), ("SND", snd1),
    ):
        artifacts[aid] = [{"version": 1, "status": "current", "path": path.relative_to(root).as_posix(), "sha256": _sha(path), "consumes": []}]
    _write(root / "ledger.json", json.dumps({"schema_version": 1, "artifacts": artifacts}, ensure_ascii=False, indent=2))
    return root


def test_w1_rough_board_builder_auto_acting_plan_and_chaining_edges(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CP2_STAGE_LOCK", "on")
    proj = _build_minimal_project(tmp_path)

    # 1. Build 10-col rough board deterministically straight from SCR.md + bible
    built = rough_board_anchors.build_rough_board(proj, write=True)
    assert built["ok"] is True
    assert built["row_count"] == 2
    assert built["header_written"] is True
    assert index_lint.lint_project(proj, "board") == []

    # 2. project_pre_to_pro auto-generates acting-plan-v1.json and records prev_tail chaining edges
    rc, res = project_pre_to_pro.project_pre_to_pro(proj, force=True)
    assert rc == 0, res
    assert (proj / "06_prompt/acting-plan-v1.json").is_file()
    smap = json.loads((proj / "production-source-map-v1.json").read_text(encoding="utf-8"))
    wf = smap["frame_driven_workflow"]
    assert wf["acting_plan_auto_generated"] is True
    assert wf["chaining_edges"] == [
        {"before": "S01-C01", "after": "S01-C02", "start_source": "prev_tail", "relation": "continuous_action"}
    ]


def test_w1_auto_tail_extract_and_frame_lock_cli(tmp_path: Path) -> None:
    # Create a real short textured MP4 via ffmpeg so extract_clean_tail_frame runs end-to-end
    src_img = _write_png(tmp_path / "seed_frame.png", (512, 288))
    vid_rel = "07_takes/C1.mp4"
    vid_path = tmp_path / vid_rel
    vid_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(src_img),
            "-t", "0.5", "-r", "24", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(vid_path),
        ],
        capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0:
        pytest.skip(f"ffmpeg unavailable: {proc.stderr}")

    prompt_p = _write(tmp_path / "p.txt", "prompt")
    ev_p = _write(tmp_path / "ev.txt", "qa pass")
    cov_p = _write(tmp_path / "cov.json", "{}")
    p_pin = Pin(id="P1", version="1", path="p.txt", sha256=_sha(prompt_p))
    ev_pin = Pin(id="EV1", version="1", path="ev.txt", sha256=_sha(ev_p))
    cov_pin = Pin(id="COV", version="1", path="cov.json", sha256=_sha(cov_p))
    v_pin = Pin(id="T1", version="1", path=vid_rel, sha256=_sha(vid_path))

    req1 = Requirement(id="R1", shot="S01-C01", panels=("S01-C01-P1",), modality="video", locator="04_board/index.csv#2")
    req2 = Requirement(id="R2", shot="S01-C02", panels=("S01-C02-P1",), modality="video", locator="04_board/index.csv#3")
    c1 = Clip(id="C1", shots=("S01-C01",), requirements=("R1",), duration_s=4, prompt=p_pin)
    c2 = Clip(
        id="C2", shots=("S01-C02",), requirements=("R2",), duration_s=4, prompt=p_pin,
        references=(Reference(source_clip="C1", role="prev_tail", modality="image", imports=("identity",)),),
        provider_params={"preprod_mode": "frame_driven", "start_source": "prev_tail"},
    )
    batch = Batch(
        id="B1", revision=1, scope_revision="sc-1", coverage=(req1, req2),
        clips=(c1, c2), edit_order=("C1", "C2"),
        joins=(JoinPlan(id="J-1-2", before="C1", after="C2", relation="continuous_action", reveal_order=("R1", "R2"), locator="board#2", start_source="prev_tail"),),
    )
    v_sha = _sha(vid_path)
    take = Take(
        id="TK1", clip_id="C1", attempt_id="ATT1", origin="generated", asset=v_pin,
        frame_count=12, fps=24.0, width=512, height=288, has_audio=False,
        decode_evidence="ffprobe ok", source_range=SourceRange(start=0, end=12),
        fingerprint="f" * 64,
    )
    rev = Review(
        verdict=Verdict.ACCEPTED, fulfilled=("R1",),
        playback=Playback(asset_hash=v_sha, source_range=SourceRange(start=0, end=12), reviewer="qa", evidence="watched", video_watched=True),
    )
    auth = Authority(
        id="AP-1", clips=("C1", "C2"), allowed_hashes=(p_pin.sha256,), configurations=(),
        account="acc", model="m1", transport="t1", mode="i2v", upload=True, evidence=ev_pin,
    )
    sel = Selection(take=take, review=rev, reviewed_fingerprint="f" * 64, approval=auth, acceptance_revision=1)
    state = State(batch=batch, approved_coverage=(req1, req2), coverage_source=cov_pin, selections=(sel,))

    # Auto-extract tail frame for dependent C2 -> writes PNG + SHA-locked QA entry in frame-qa-locks.json!
    extracted = auto_extract_for_dependents(state, "C1", tmp_path)
    assert len(extracted) == 1
    assert extracted[0]["next_clip"] == "C2"
    tail_rel = extracted[0]["pin"]["path"]
    assert (tmp_path / tail_rel).is_file()
    assert (tmp_path / FRAME_QA_LOCK_FILE).is_file()

    # Verify CLI helper and enforce_frame_lock both PASS automatically with derived tail lock!
    ver = verify_clip_locks(tmp_path, "C2", [tail_rel])
    assert ver["ok"] is True

    cap = Capability(
        account="acc", model="m1", transport="t1", mode="i2v", observed_mode="i2v",
        roles=("prev_tail", "first_frame"), modalities=("image",), durations=(4,),
        max_references=4, max_active=1, width=512, height=288, audio=True, evidence=ev_pin,
    )
    b_tail = Binding(
        pin=Pin(**extracted[0]["pin"]), role="prev_tail", modality="image",
        imports=("identity",), native_asset_id="na-t", native_reference_id="nr-t", ready=True,
    )
    lock_ok = enforce_frame_lock(c2, cap, (b_tail,), tmp_path)
    assert lock_ok["enforced"] is True
    assert lock_ok["checked_frames"] == 1
    assert lock_ok["warnings"]  # reminds about missing frame_refinement_note without blocking

    # Blurry tail frame must be rejected by record_derived_tail_lock
    with pytest.raises(ContractError, match="too blurry"):
        record_derived_tail_lock(tmp_path, "C2", tail_rel, {"sharpness_score": 0.1}, min_sharpness=1.0)


def test_w2_checkpoint_reports_and_surgical_rollback_impact(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CP2_STAGE_LOCK", "on")
    proj = _build_minimal_project(tmp_path)
    rough_board_anchors.build_rough_board(proj, write=True)
    rc, _ = project_pre_to_pro.project_pre_to_pro(proj, force=True)
    assert rc == 0

    # CP-PRE report + checkpoint-state.json persistence
    pre_rep = checkpoint_report.generate_report(proj, "pre", write=True)
    assert pre_rep["checkpoint_id"] == "CP-PRE"
    assert pre_rep["ready_for_user_review"] is True
    assert pre_rep["autonomy_mode"] == "checkpoint_3"
    assert len(pre_rep["p2_reference_sheets"]) == 3
    assert (proj / "checkpoint-state.json").is_file()
    assert (proj / "checkpoint-pre.md").is_file()

    # Surgical rollback impact map for PRO follows prev_tail edge S01-C01 -> S01-C02
    imp_pro = checkpoint_report.compute_impact_map(proj, "pro", "S01-C01")
    assert imp_pro["invalidate_and_rerun_clips"] == ["S01-C01", "S01-C02"]
    imp_pro2 = checkpoint_report.compute_impact_map(proj, "pro", "S01-C02")
    assert imp_pro2["invalidate_and_rerun_clips"] == ["S01-C02"]

    # POST rollback strictly forbids production rerun
    imp_post = checkpoint_report.compute_impact_map(proj, "post", "caption_master")
    assert imp_post["production_rerun_forbidden"] is True


def test_w3_bundled_credit_approval_circuit_breaker_and_look_delegation(tmp_path: Path) -> None:
    proj = _build_minimal_project(tmp_path)

    # 1. direction_brief defaults to autonomy_mode='checkpoint_3' and delegates P2 look_frames when format_style confirmed
    brief = direction_brief.skeleton(request="짧은 부부 드라마", route="R-LIVE", project_id="p103")
    assert brief["autonomy_mode"] == "checkpoint_3"
    brief["axes"]["format_style"] = {"value": "실사 영화 35mm", "source": "choice", "confidence": 1.0, "evidence": [], "structured": {}}
    _write(proj / "00_brief/direction-brief.json", json.dumps(brief, ensure_ascii=False, indent=2))
    _write(proj / "02_bible/look/look-frames.json", json.dumps({"options": [{"id": "A"}, {"id": "B"}]}))
    lp = stage_bridge._look_pick(proj, "R-LIVE")
    assert lp is not None and lp["mode"] == "delegated" and lp["stop"] is False

    # stage_bridge exposes autonomy_mode and CP-PRE gate
    rough_board_anchors.build_rough_board(proj, write=True)
    payload = stage_bridge.build_bridge_payload(project=proj, stage="P4", goal="final", genre="drama")
    assert payload["autonomy_mode"] == "checkpoint_3"
    assert any("checkpoint_report.py" in g for g in payload["exit_gates"])

    # 2. Bundled credit approval approves AP-IMG + AP-VID in ONE action
    r_img = credit_gate.build_report(proj, gate="AP-IMG", model="imagen-4", credits_per_clip=5.0, price_source="manual")
    credit_gate.write_report(proj, r_img)
    r_vid = credit_gate.build_report(proj, gate="AP-VID", model="seedance-2.6", credits_per_clip=20.0, price_source="manual")
    credit_gate.write_report(proj, r_vid)
    res_b = credit_gate.approve_bundle(proj, "예산 확인했고 전체 진행 승인합니다")
    assert res_b["ok"] is True
    assert set(res_b["approved_gates"].keys()) == {"AP-IMG", "AP-VID"}
    assert credit_gate.check(proj, gate="AP-IMG")["ok"] is True
    assert credit_gate.check(proj, gate="AP-VID")["ok"] is True

    # 3. Budget circuit breaker: trips when spend > 1.3x approved estimate
    est = res_b["total_known_estimate"]
    credit_spend.record(proj, gen="GEN-01", credits=est * 1.4, status="submitted")
    with pytest.raises(ContractError, match="budget_circuit_breaker"):
        check_budget_circuit_breaker(proj)

    # 4. Consecutive retry circuit breaker: trips when 2 consecutive clips exceed max_retry=2
    proj2 = _build_minimal_project(tmp_path / "retry_trip")
    for gid in ("GEN-01", "GEN-02"):
        for _ in range(3):
            credit_spend.record(proj2, gen=gid, credits=1.0, status="rejected")
    with pytest.raises(ContractError, match="consecutive clips exceeded"):
        check_budget_circuit_breaker(proj2)
