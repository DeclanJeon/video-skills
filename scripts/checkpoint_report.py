#!/usr/bin/env python3
"""DES-103: 3-Checkpoint single review card (`CP-PRE` / `CP-PRO` / `CP-POST`) + Surgical Rollback Impact Map.

Consolidates all measured gate evidence into one human-readable Markdown + JSON card at the
end of each major phase (preproduction, production, postproduction) so the user only reviews
at 3 clean checkpoints while `video-skills` runs autonomously inside each phase.

Also writes `<ROOT>/checkpoint-state.json` atomically for crash/timeout resume (`--resume`)
and provides `impact` to compute surgical rollback scopes without re-running unrelated cuts.

Usage:
  python3 scripts/checkpoint_report.py report --project <ROOT> --phase pre|pro|post [--write] [--json]
  python3 scripts/checkpoint_report.py impact --project <ROOT> --phase pre|pro|post --target <ID> [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
ROOT_SCRIPTS = REPO_ROOT / "scripts"
for _p in (str(PRE_SCRIPTS), str(ROOT_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

CHECKPOINT_STATE_FILE = "checkpoint-state.json"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
            if isinstance(obj, dict):
                rows.append(obj)
        except json.JSONDecodeError:
            continue
    return rows


def _read_board_rows(root: Path) -> list[dict[str, str]]:
    p = root / "04_board" / "index.csv"
    if not p.is_file():
        return []
    with p.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def _resolve_autonomy_mode(root: Path) -> str:
    for rel in ("00_brief/index.json", "00_brief/direction-brief.json", "project_home.json"):
        doc = _read_json(root / rel)
        if isinstance(doc, dict):
            val = str(doc.get("autonomy_mode") or "").strip().lower()
            if val in ("checkpoint_3", "legacy_stepwise"):
                return val
    return "legacy_stepwise"


def build_pre_report(root: Path) -> dict[str, Any]:
    from cp2 import credit_gate, stage_gate  # noqa: PLC0415

    verdict = stage_gate.evaluate(root)
    preprod_mode = verdict.get("preprod_mode") or stage_gate.preprod_mode(root)
    autonomy_mode = _resolve_autonomy_mode(root)

    # Story 3-line summary
    syn_lines: list[str] = []
    for cand in (root / "01_story/SYN.md", root / "01_script/SYN.md"):
        if cand.is_file():
            for ln in cand.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = ln.strip()
                if s and not s.startswith("#"):
                    syn_lines.append(s)
                if len(syn_lines) >= 3:
                    break
            break

    # P2 reference sheets
    ref_images: list[str] = []
    refs_dir = root / "02_bible" / "refs"
    if refs_dir.is_dir():
        ref_images = sorted(
            p.relative_to(root).as_posix()
            for p in refs_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
        )

    # Board & acting plan summary
    rows = _read_board_rows(root)
    header = _read_json(root / "04_board/index-header.json") or {}
    acting_plan = _read_json(root / "06_prompt/acting-plan-v1.json")
    smap = _read_json(root / "production-source-map-v1.json") or {}

    # Consistency summary (if initialized)
    consistency_info: dict[str, Any] = {"initialized": False}
    if (root / "consistency/contract.json").is_file():
        try:
            import consistency_gate  # noqa: PLC0415

            scope = "frame_driven" if preprod_mode == "frame_driven" else "images"
            st = consistency_gate.status(root, scope)
            consistency_info = {
                "initialized": True,
                "scope": scope,
                "open_count": len(st.get("open") or []),
                "escalated": list(st.get("escalated") or []),
            }
        except Exception as exc:
            consistency_info = {"initialized": True, "error": str(exc)}

    # Provider selection & bundled credit gates
    provider_sel = _read_json(root / "video-provider.json") or _read_json(root / "00_brief/video-provider.json")
    credit_badges = credit_gate.gate_badges(root)
    bundle_report = _read_json(root / "credit-estimate-bundle-v1.json")

    # DES-104 craft audit: persona depth (CP), portable voice design (VD), episode assets (EA), serial narrative (NA)
    des104_audit: dict[str, Any] = {}
    try:
        import character_persona_lint as cpl  # noqa: PLC0415
        import episode_asset_audit as eaa  # noqa: PLC0415
        import narrative_arc_engine as nae  # noqa: PLC0415
        import voice_design_compiler as vdc  # noqa: PLC0415

        des104_audit = {
            "persona": cpl.lint_project(root),
            "voice_design": vdc.lint_project(root),
            "episode_assets": eaa.reconcile_and_audit(root),
            "narrative_arc": nae.check_project(root),
        }
    except Exception as exc:
        des104_audit = {"error": str(exc)}

    pqa_gate: dict[str, Any] = {"ok": True, "required": False, "packet_count": 0, "blockers": []}
    try:
        import prompt_fidelity_qa as _pqa_cp  # noqa: PLC0415

        pqa_gate = _pqa_cp.verify_gate(root, min_score=95.0)
    except Exception as exc:
        pqa_gate = {"ok": False, "required": True, "blockers": [{"code": "PQA01", "message": str(exc)}]}

    # Preproduction 99% studio artifacts: Breakdown Sheet, Schedule, Treatment/Lookbook Deck, Table Read WAV, Pilot Lock
    pilot_gate: dict[str, Any] = {"ok": True, "required": False, "pilot_cut_count": 0, "findings": []}
    try:
        import table_read_preview as _trp_cp  # noqa: PLC0415

        pilot_gate = _trp_cp.verify_pilot(root)
    except Exception as exc:
        pilot_gate = {"ok": False, "required": True, "findings": [{"code": "PT01", "message": str(exc)}]}

    sb_doc = _read_json(root / "02_bible/scene-breakdown-v1.json")
    sched_doc = _read_json(root / "04_board/production-schedule-v1.json")
    tr_doc = _read_json(root / "06_prompt/table-read-plan-v1.json")

    # DES-105 audit: directing stack/counterpoint (DK), cinematography grammar & offscreen (CG/OS), script color revisions (RV)
    des105_audit: dict[str, Any] = {}
    try:
        import cinematography_grammar_lint as _cgl_cp  # noqa: PLC0415
        import directing_stack_engine as _dse_cp  # noqa: PLC0415
        import script_revision_lock as _srl_cp  # noqa: PLC0415
        import action_choreography as _ac_cp  # noqa: PLC0415
        import prompt_preflight_linter as _pfl_cp  # noqa: PLC0415

        des105_audit = {
            "directing_stack": _dse_cp.lint_project(root),
            "cinematography_grammar": _cgl_cp.check_project(root),
            "script_revisions": _srl_cp.check_revisions(root),
            "prompt_preflight": _pfl_cp.check_project(root),
            "action_choreography": _ac_cp.lint_project(root),
        }
    except Exception as exc:
        des105_audit = {"error": str(exc)}

    preprod_studio_pack: dict[str, Any] = {
        "scene_breakdown": {
            "present": isinstance(sb_doc, dict),
            "scene_count": (sb_doc or {}).get("scene_count", 0) if isinstance(sb_doc, dict) else 0,
            "markdown_present": (root / "02_bible/BREAKDOWN-SHEET.md").is_file(),
        },
        "production_schedule": {
            "present": isinstance(sched_doc, dict),
            "wave_count": (sched_doc or {}).get("wave_count", 0) if isinstance(sched_doc, dict) else 0,
            "est_total_minutes": (sched_doc or {}).get("total_estimated_minutes") if isinstance(sched_doc, dict) else None,
        },
        "treatment_and_lookbook": {
            "treatment_present": (root / "01_story/TREATMENT.md").is_file(),
            "deck_html_present": (root / "06_prompt/PREPROD-DECK.html").is_file(),
            "deck_pdf_present": (root / "06_prompt/PREPROD-DECK.pdf").is_file(),
        },
        "table_read": {
            "plan_present": isinstance(tr_doc, dict),
            "wav_present": (root / "06_prompt/table-read-preview.wav").is_file(),
            "cue_count": (tr_doc or {}).get("cue_count", 0) if isinstance(tr_doc, dict) else 0,
            "total_duration_s": (tr_doc or {}).get("total_duration_s") if isinstance(tr_doc, dict) else None,
        },
        "pilot_test": pilot_gate,
    }

    blockers: list[str] = []
    if not verdict.get("pre_complete"):
        cur = verdict.get("current")
        blockers.append(f"preproduction incomplete (current stage: {cur})")
    if consistency_info.get("initialized") and consistency_info.get("open_count", 0) > 0:
        blockers.append(f"consistency open items: {consistency_info['open_count']}")
    if (root / "02_bible" / "voices").is_dir() and not (des104_audit.get("voice_design") or {}).get("ok", True):
        blockers.append("voice_design errors (VD01/VD04) in 02_bible/voices/")
    if (des104_audit.get("narrative_arc") or {}).get("present") and not (des104_audit.get("narrative_arc") or {}).get("ok", True):
        blockers.append("series-narrative-graph.json schema errors (NA01)")
    if pqa_gate.get("required") and not pqa_gate.get("ok"):
        for blk in pqa_gate.get("blockers") or []:
            blockers.append(f"{blk.get('code', 'PQA')}: {blk.get('message')}")
    if pilot_gate.get("required") and not pilot_gate.get("ok"):
        for fnd in pilot_gate.get("findings") or []:
            blockers.append(f"{fnd.get('code', 'PT')}: {fnd.get('message')}")

    return {
        "format": "checkpoint-report/1",
        "doc": "DES-103",
        "phase": "pre",
        "checkpoint_id": "CP-PRE",
        "generated_at": _now_iso(),
        "project": str(root),
        "preprod_mode": preprod_mode,
        "autonomy_mode": autonomy_mode,
        "ready_for_user_review": not blockers,
        "blockers": blockers,
        "prompt_fidelity_qa": pqa_gate,
        "preprod_studio_pack": preprod_studio_pack,
        "stage_gate": {
            "pre_complete": bool(verdict.get("pre_complete")),
            "current": verdict.get("current"),
            "entry_blockers": verdict.get("entry_blockers") or [],
        },
        "story_summary": syn_lines,
        "p2_reference_sheets": ref_images,
        "board_summary": {
            "cut_count": len(rows),
            "runtime_s": header.get("runtime_s"),
            "aspect": header.get("aspect"),
            "audio_path": header.get("audio_path"),
            "auto_derived_anchors": (smap.get("frame_driven_workflow") or {}).get("auto_derived_anchors"),
            "chaining_edges": (smap.get("frame_driven_workflow") or {}).get("chaining_edges") or [],
        },
        "acting_plan": {
            "present": isinstance(acting_plan, dict),
            "format": (acting_plan or {}).get("format"),
            "scene_count": (acting_plan or {}).get("scene_count", 1 if acting_plan else 0),
            "clip_count": (acting_plan or {}).get("total_clip_count") or (acting_plan or {}).get("clip_count", 0),
            "target_model": (acting_plan or {}).get("target_model"),
        },
        "consistency": consistency_info,
        "des104_craft_audit": des104_audit,
        "des105_cinematic_audit": des105_audit,
        "provider_selection": provider_sel,
        "credit_gates": credit_badges,
        "credit_bundle": bundle_report,
        "user_choices": ["승인(프로덕션 진행)", "특정 항목 수정(국소 롤백)"],
    }


def build_pro_report(root: Path) -> dict[str, Any]:
    smap = _read_json(root / "production-source-map-v1.json") or {}
    state = _read_json(root / "production-state-v1.json") or {}
    frame_locks = _read_json(root / "frame-qa-locks.json") or {}
    spend_rows = _read_jsonl(root / "credit-spend.jsonl")
    audio_stems = _read_json(root / "07_takes/audio_stems/generated-audio-stems-v1.json")

    batch_clips = ((state.get("batch") or {}).get("clips") or []) if isinstance(state, dict) else []
    selections = (state.get("selections") or []) if isinstance(state, dict) else []
    accepted_ids = [
        s["take"]["clip_id"]
        for s in selections
        if isinstance(s, dict) and s.get("valid", True) and isinstance(s.get("take"), dict)
    ]
    total_clips = len(batch_clips) or len(smap.get("cuts") or [])
    accepted_count = len(set(accepted_ids))

    # Attempts per clip & total spend
    attempts_by_clip: dict[str, int] = {}
    total_spent = 0.0
    for row in spend_rows:
        gid = str(row.get("gen") or row.get("clip_id") or "")
        if gid:
            attempts_by_clip[gid] = attempts_by_clip.get(gid, 0) + 1
        try:
            total_spent += float(row.get("credits") or 0.0)
        except (TypeError, ValueError):
            pass

    # Rough assembly preview detection
    preview_candidates = [
        root / "07_takes/review/rough-assembly.mp4",
        root / "07_takes/rough-assembly.mp4",
        root / "rough-assembly.mp4",
    ]
    rough_assembly = next(
        (p.relative_to(root).as_posix() for p in preview_candidates if p.is_file()),
        None,
    )

    locked_clips = sorted((frame_locks.get("clips") or {}).keys()) if isinstance(frame_locks, dict) else []
    voice_report = _read_json(root / "07_takes/voice-consistency-report.json")
    nsv_report = _read_json(root / "07_takes/non-silent-video-report.json")
    seed_pins = _read_json(root / "07_takes/production-seed-pins-v1.json") or {}

    blockers: list[str] = []
    if total_clips > 0 and accepted_count < total_clips:
        blockers.append(f"unaccepted clips remain ({accepted_count}/{total_clips} accepted)")
    if smap.get("preprod_mode") == "frame_driven" and total_clips > 0 and not locked_clips:
        blockers.append("frame_driven mode active but frame-qa-locks.json has 0 locked clips")

    return {
        "format": "checkpoint-report/1",
        "doc": "DES-103",
        "phase": "pro",
        "checkpoint_id": "CP-PRO",
        "generated_at": _now_iso(),
        "project": str(root),
        "preprod_mode": smap.get("preprod_mode") or "standard",
        "autonomy_mode": _resolve_autonomy_mode(root),
        "ready_for_user_review": not blockers,
        "blockers": blockers,
        "rough_assembly_preview": rough_assembly,
        "clips": {
            "total": total_clips,
            "accepted": accepted_count,
            "accepted_ids": sorted(set(accepted_ids)),
            "attempts_by_clip": attempts_by_clip,
        },
        "frame_locks": {
            "lock_file_present": (root / "frame-qa-locks.json").is_file(),
            "locked_clip_count": len(locked_clips),
            "locked_clips": locked_clips,
        },
        "audio_and_qa": {
            "wave2_stems_present": isinstance(audio_stems, dict),
            "voice_consistency": voice_report,
            "non_silent_gate": nsv_report,
            "seed_pins_count": len((seed_pins.get("pins") or {}) if isinstance(seed_pins, dict) else {}),
        },
        "credits": {
            "total_spent": round(total_spent, 4),
            "spend_records": len(spend_rows),
        },
        "user_choices": ["승인(포스트프로덕션 진행)", "특정 컷만 재작업(국소 롤백)"],
    }


def build_post_report(root: Path) -> dict[str, Any]:
    post_state = _read_json(root / "08_post/post-state.json") or _read_json(root / "post-state.json") or {}
    masters = sorted(
        p.relative_to(root).as_posix()
        for sub in ("09_delivery", "08_post", "delivery")
        if (root / sub).is_dir()
        for p in (root / sub).rglob("*.mp4")
        if p.is_file()
    )
    contact_sheets = sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*contact*sheet*.png")
        if p.is_file()
    )
    audio_seam = _read_json(root / "08_post/audio-seam-report.json")
    audio_cue = _read_json(root / "08_post/audio-cue-coverage-report.json")
    nsv_post = _read_json(root / "08_post/non-silent-video-report.json")
    attribution = _read_json(root / "09_delivery/attribution.json") or _read_json(root / "08_post/attribution.json")
    sensory_qc = _read_json(root / "08_post/sensory-split-qc-v1.json")
    delivery_mat = _read_json(root / "09_delivery/delivery-matrix-v1.json")
    postmortem_info: dict[str, Any] = {}
    try:
        import postmortem_feedback as _pmf_cp  # noqa: PLC0415

        postmortem_info = _pmf_cp.check_postmortem(root)
    except Exception:
        postmortem_info = {}

    blockers: list[str] = []
    if not masters:
        blockers.append("no master .mp4 found under 09_delivery/ or 08_post/")

    return {
        "format": "checkpoint-report/1",
        "doc": "DES-103",
        "phase": "post",
        "checkpoint_id": "CP-POST",
        "generated_at": _now_iso(),
        "project": str(root),
        "autonomy_mode": _resolve_autonomy_mode(root),
        "ready_for_user_review": not blockers,
        "blockers": blockers,
        "deliverables": {
            "master_videos": masters,
            "contact_sheets": contact_sheets,
        },
        "qa_evidence": {
            "post_state_present": bool(post_state),
            "audio_seam_check": audio_seam,
            "audio_cue_coverage": audio_cue,
            "non_silent_video_gate": nsv_post,
            "attribution_present": isinstance(attribution, dict),
            "sensory_split_qc": sensory_qc,
            "delivery_matrix_present": isinstance(delivery_mat, dict),
            "postmortem_feedback": postmortem_info,
        },
        "user_choices": ["최종 납품 확정", "후반 항목 수정(프로덕션 재실행 없음)"],
    }


def compute_impact_map(root: Path, phase: str, target: str) -> dict[str, Any]:
    """DES-103 §3.3: Compute minimal surgical rollback scope when user requests a targeted revision at a checkpoint."""
    t = target.strip()
    rows = _read_board_rows(root)
    smap = _read_json(root / "production-source-map-v1.json") or {}
    edges = (smap.get("frame_driven_workflow") or {}).get("chaining_edges") or []

    if phase == "pre":
        targets = [t]
        if t.lower() == "script_revision":
            try:
                import script_revision_lock as _srl_imp  # noqa: PLC0415

                rv = _srl_imp.check_revisions(root)
                changed = rv.get("unrecorded_changed_scenes") or rv.get("latest_changed_scenes") or []
                if changed:
                    targets = list(changed)
            except Exception:
                pass
        affected_cuts = [
            r["cut"].strip()
            for r in rows
            if any(
                tok in str(r.get("characters_visible") or "")
                or tok in str(r.get("location") or "")
                or tok in str(r.get("props") or "")
                or r.get("cut", "").strip() == tok
                or tok in str(r.get("scene") or "")
                for tok in targets
            )
        ]
        return {
            "phase": "pre",
            "target": t,
            "resolved_targets": targets,
            "invalidate_frame_locks": affected_cuts,
            "preserve": ["01_story/SCR.md", "unaffected 02_bible/* assets", "unaffected 04_board cuts"],
            "rerun_scope": "targeted_preprod_asset_and_locks",
        }

    if phase == "pro":
        # Walk prev_tail chaining edges forward from target cut/GEN so only dependent downstream clips invalidate
        adj: dict[str, list[str]] = {}
        for e in edges:
            if isinstance(e, dict) and e.get("before") and e.get("after"):
                adj.setdefault(str(e["before"]), []).append(str(e["after"]))
        # Also read production-state-v1.json clip references/joins if present
        pstate = _read_json(root / "production-state-v1.json") or {}
        for jp in (pstate.get("batch") or {}).get("joins") or []:
            if isinstance(jp, dict) and jp.get("start_source") == "prev_tail":
                adj.setdefault(str(jp["before"]), []).append(str(jp["after"]))
        for cl in (pstate.get("batch") or {}).get("clips") or []:
            if isinstance(cl, dict):
                for ref in cl.get("references") or []:
                    if isinstance(ref, dict) and ref.get("source_clip"):
                        adj.setdefault(str(ref["source_clip"]), []).append(str(cl["id"]))

        impacted: list[str] = []
        queue = [t]
        while queue:
            cur = queue.pop(0)
            if cur in impacted:
                continue
            impacted.append(cur)
            for nxt in adj.get(cur) or []:
                if nxt not in impacted:
                    queue.append(nxt)
        return {
            "phase": "pro",
            "target": t,
            "invalidate_and_rerun_clips": impacted,
            "preserve": ["independent scenes", "preceding accepted clips", "unrelated Wave 2 audio stems"],
            "rerun_scope": "targeted_clip_and_prev_tail_chain",
        }

    return {
        "phase": "post",
        "target": t,
        "invalidate_and_rerun_ops": [t],
        "production_rerun_forbidden": True,
        "preserve": ["all accepted production takes (07_takes/)", "Wave 2 audio stems"],
        "rerun_scope": "postproduction_only",
    }


def render_markdown(report: dict[str, Any]) -> str:
    cid = report["checkpoint_id"]
    ready = "PASS (검수 준비 완료)" if report["ready_for_user_review"] else "BLOCKED (보완 필요)"
    lines = [
        f"# {cid} 체크포인트 검수 카드",
        f"- 상태: **{ready}** · 생성: `{report['generated_at']}`",
        f"- 모드: `preprod_mode={report.get('preprod_mode', '-')}` / `autonomy_mode={report.get('autonomy_mode', '-')}`",
    ]
    if report["blockers"]:
        lines.append("\n## 차단 항목")
        lines.extend(f"- {b}" for b in report["blockers"])
    if report["phase"] == "pre":
        lines.append("\n## 프리프로덕션 요약")
        if report["story_summary"]:
            lines.extend(f"> {s}" for s in report["story_summary"])
        bs = report["board_summary"]
        lines.append(f"- 보드: {bs['cut_count']}컷 · 길이 {bs.get('runtime_s')}s · 화면비 `{bs.get('aspect')}` · 오디오 `{bs.get('audio_path')}`")
        lines.append(f"- P2 기준 시트 ({len(report['p2_reference_sheets'])}장): " + (", ".join(report["p2_reference_sheets"]) or "없음"))
        lines.append(f"- 연기 자동 설계: present={report['acting_plan']['present']} (clips={report['acting_plan']['clip_count']})")
        d104 = report.get("des104_craft_audit") or {}
        if isinstance(d104, dict) and "persona" in d104:
            ea = d104.get("episode_assets") or {}
            vd = d104.get("voice_design") or {}
            na = d104.get("narrative_arc") or {}
            lines.append(
                f"- DES-104 품질 감사: 캐릭터({len((d104.get('persona') or {}).get('structured_characters') or [])}명 구조화) · "
                f"보이스({vd.get('voice_count', 0)}종) · 에셋 누락({len(ea.get('missing_to_create') or [])}건) · "
                f"연재 binge_score({na.get('binge_score') if na.get('present') else '단편'})"
            )
        pqa = report.get("prompt_fidelity_qa") or {}
        if pqa.get("required"):
            pqa_st = "PASS (>=95%)" if pqa.get("ok") else f"BLOCKED ({len(pqa.get('blockers') or [])}건)"
            lines.append(
                f"- 프롬프트 씬 재현율 QA: 최저 {pqa.get('min_fidelity_score')}% / 평균 {pqa.get('avg_fidelity_score')}% "
                f"({pqa.get('packet_count', 0)}패킷 · Round {pqa.get('qa_round')}) — {pqa_st}"
            )
        pack = report.get("preprod_studio_pack") or {}
        if isinstance(pack, dict) and pack:
            sb = pack.get("scene_breakdown") or {}
            sc = pack.get("production_schedule") or {}
            tl = pack.get("treatment_and_lookbook") or {}
            tr = pack.get("table_read") or {}
            pt = pack.get("pilot_test") or {}
            pt_lbl = (
                f"PASS ({pt.get('passed_count', 0)}/{pt.get('pilot_cut_count', 0)})"
                if pt.get("required") and pt.get("ok")
                else (f"BLOCKED ({len(pt.get('findings') or [])}건)" if pt.get("required") else "선택(미선언)")
            )
            lines.append(
                f"- 스튜디오 프리 패키지: 브레이크다운({sb.get('scene_count', 0)}씬) · "
                f"일정표({sc.get('wave_count', 0)}웨이브/{sc.get('est_total_minutes') or '-'}분) · "
                f"룩북덱({'HTML' if tl.get('deck_html_present') else '미생성'}) · "
                f"리딩오디오({'WAV' if tr.get('wav_present') else '미생성'}) · "
                f"파일럿 락({pt_lbl})"
            )
        d105 = report.get("des105_cinematic_audit") or {}
        if isinstance(d105, dict) and "directing_stack" in d105:
            ds = d105.get("directing_stack") or {}
            cg = d105.get("cinematography_grammar") or {}
            rv = d105.get("script_revisions") or {}
            rv_lbl = f"{rv.get('current_color')} (Rev {rv.get('current_rev')})" if rv.get("locked") else "미잠금"
            lines.append(
                f"- DES-105 시네마틱 문법: 스태킹({ds.get('stacked_cuts', 0)}컷)/충돌({ds.get('counterpoint_cuts', 0)}컷) · "
                f"광학/시선/오프스크린 경고({cg.get('finding_count', 0)}건) · 대본 리비전({rv_lbl})"
            )
        lines.append(f"- 프로바이더 선택: {report['provider_selection'] or '미선택'}")
    elif report["phase"] == "pro":
        lines.append("\n## 프로덕션 요약")
        lines.append(f"- 러프 연결본: `{report['rough_assembly_preview'] or '미생성'}`")
        lines.append(f"- 클립 채택: {report['clips']['accepted']}/{report['clips']['total']} · 프레임 잠금: {report['frame_locks']['locked_clip_count']}건")
        lines.append(f"- 실사용 크레딧: {report['credits']['total_spent']} ({report['credits']['spend_records']}건 기록)")
    else:
        lines.append("\n## 포스트프로덕션 요약")
        lines.append(f"- 최종 마스터: {', '.join(report['deliverables']['master_videos']) or '없음'}")
        lines.append(f"- 콘택트 시트: {', '.join(report['deliverables']['contact_sheets']) or '없음'}")
    lines.append("\n## 다음 선택")
    lines.extend(f"- {c}" for c in report["user_choices"])
    return "\n".join(lines) + "\n"


def _persist_checkpoint_state(root: Path, report: dict[str, Any]) -> Path:
    path = root / CHECKPOINT_STATE_FILE
    state = _read_json(path)
    if not isinstance(state, dict):
        state = {"format": "checkpoint-state/1", "checkpoints": {}}
    state.setdefault("checkpoints", {})[report["checkpoint_id"]] = {
        "phase": report["phase"],
        "ready": report["ready_for_user_review"],
        "blockers": report["blockers"],
        "updated_at": report["generated_at"],
    }
    state["last_checkpoint"] = report["checkpoint_id"]
    state["updated_at"] = report["generated_at"]
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def generate_report(root: Path, phase: str, *, write: bool = False) -> dict[str, Any]:
    builders = {"pre": build_pre_report, "pro": build_pro_report, "post": build_post_report}
    if phase not in builders:
        raise ValueError(f"Unsupported phase: {phase!r}")
    rep = builders[phase](root)
    if write:
        _persist_checkpoint_state(root, rep)
        md_path = root / f"checkpoint-{phase}.md"
        md_path.write_text(render_markdown(rep), encoding="utf-8")
        rep["markdown_path"] = str(md_path)
    return rep


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("report", help="Generate single phase-end checkpoint review card")
    pr.add_argument("--project", type=Path, required=True)
    pr.add_argument("--phase", choices=("pre", "pro", "post"), required=True)
    pr.add_argument("--write", action="store_true")
    pr.add_argument("--json", action="store_true", dest="as_json")

    pi = sub.add_parser("impact", help="Compute surgical rollback scope for a checkpoint revision request")
    pi.add_argument("--project", type=Path, required=True)
    pi.add_argument("--phase", choices=("pre", "pro", "post"), required=True)
    pi.add_argument("--target", required=True)
    pi.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)

    root = args.project.resolve()
    if args.cmd == "impact":
        res = compute_impact_map(root, args.phase, args.target)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    rep = generate_report(root, args.phase, write=args.write)
    if args.as_json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(rep))
    return 0 if rep["ready_for_user_review"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
