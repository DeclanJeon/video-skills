#!/usr/bin/env python3
"""Deterministic orchestrator stage-bridge dispatcher for video-skills.

Inspects a video project directory read-only, identifies the active pipeline stage
(S0..QAF including P5B_VOICE), emits exact department SKILL.md files and design
contracts to read, verified CLI commands to run, exit gates, and forbidden shortcuts.

Exit codes:
  0  valid bridge manifest emitted
  2  invalid CLI arguments or missing project directory (when --project is required)
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

STAGES = (
    "S0", "P0", "P1", "QA1", "P2", "P3", "P4", "QA2",
    "P5", "QA3", "P5B_VOICE", "P6", "QA4", "GEN", "QA5", "P7", "QAF",
)

DRAMA_KEYWORDS = (
    "drama", "thriller", "romance", "mystery", "horror", "story", "episode",
    "드라마", "로판", "스릴러", "공포", "사연", "단편영화",
)


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _has_files(directory: Path, pattern: str = "*", *, recursive: bool = False) -> bool:
    if not directory.is_dir():
        return False
    it = directory.rglob(pattern) if recursive else directory.glob(pattern)
    return any(p.is_file() for p in it)


def _any_dir_has_files(project: Path, names: tuple[str, ...], pattern: str = "*", *, recursive: bool = False) -> bool:
    return any(_has_files(project / name, pattern, recursive=recursive) for name in names)


def _load_board_rows(board_csv: Path) -> list[dict[str, str]]:
    if not board_csv.is_file():
        return []
    try:
        with board_csv.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    except (OSError, csv.Error):
        return []


def _parse_speaker_tokens(raw: str) -> list[str]:
    if not raw or raw.startswith("none"):
        return []
    return re.findall(r"CHR-[0-9]+|NAR", raw)


def _audit_audio_path(project: Path, header: dict[str, Any] | None, rows: list[dict[str, str]]) -> dict[str, Any]:
    audio_path = (header or {}).get("audio_path")
    model_facts_rel = (header or {}).get("model_facts_ref")
    model_facts = _read_json(project / model_facts_rel) if isinstance(model_facts_rel, str) else None

    custom_audio_clone = None
    if model_facts:
        vr = (model_facts.get("facts") or {}).get("voice_reference")
        if isinstance(vr, dict):
            val = vr.get("value")
            if isinstance(val, dict) and "custom_audio_clone" in val:
                custom_audio_clone = bool(val["custom_audio_clone"])

    speaker_cuts: Counter[str] = Counter()
    for row in rows:
        dialogue = (row.get("dialogue") or "").strip()
        if not dialogue or dialogue.startswith("none"):
            continue
        speakers = set(_parse_speaker_tokens(row.get("speakers_onscreen") or ""))
        speakers.update(_parse_speaker_tokens(row.get("speakers_offscreen") or ""))
        for spk in speakers:
            speaker_cuts[spk] += 1

    recurring_speakers = sorted(spk for spk, count in speaker_cuts.items() if count >= 2)
    warnings: list[str] = []
    if audio_path == "native" and recurring_speakers and custom_audio_clone is False:
        warnings.append(
            "audio_path='native' with recurring speakers "
            f"({', '.join(recurring_speakers)}) while model_facts.voice_reference.custom_audio_clone=false: "
            "2-Tier Voice-Lock recommends hybrid ('Voice-First Hybrid' via P5B_VOICE: separate locked voice "
            "for dialogue + sfx_native for non-dialogue cuts) unless a multi-cut F0 pilot proves <=25Hz drift."
        )
    elif audio_path == "native" and recurring_speakers and custom_audio_clone is None:
        warnings.append(
            "audio_path='native' with recurring speakers and unverified custom_audio_clone in model_facts: "
            "run pilot F0 check (check_voice_consistency.py) before batch generation."
        )

    return {
        "audio_path": audio_path,
        "custom_audio_clone": custom_audio_clone,
        "recurring_speakers": recurring_speakers,
        "warnings": warnings,
    }


def _detect_is_drama(genre_arg: str | None, project: Path | None, header: dict[str, Any] | None, rows: list[dict[str, str]]) -> bool:
    if genre_arg == "drama":
        return True
    if genre_arg == "general":
        return False
    if project is not None:
        brief_idx = _read_json(project / "00_brief/index.json") or {}
        blob = json.dumps(brief_idx, ensure_ascii=False).lower()
        if any(kw in blob for kw in DRAMA_KEYWORDS):
            return True
    if header and header.get("production_tier") in ("studio_full", "hybrid_still_i2v"):
        has_dialogue = any((r.get("dialogue") or "").strip() and not (r.get("dialogue") or "").startswith("none") for r in rows)
        if has_dialogue:
            return True
    return False


POV_MASTERY_KEYWORDS = (
    "o-pov-mastery", "o-anti-ad", "competence_pov", "anti_ad_pov",
    "1인칭 알바", "고인물 시점", "반광고", "반-광고", "pov_mastery",
)


def _detect_is_pov_mastery(genre_arg: str | None, project: Path | None, header: dict[str, Any] | None) -> bool:
    if genre_arg in ("pov_mastery", "competence_pov", "anti_ad"):
        return True
    if project is not None:
        brief_idx = _read_json(project / "00_brief/index.json") or {}
        blob = json.dumps(brief_idx, ensure_ascii=False).lower()
        if any(kw in blob for kw in POV_MASTERY_KEYWORDS):
            return True
    if header:
        hblob = json.dumps(header, ensure_ascii=False).lower()
        if any(kw in hblob for kw in POV_MASTERY_KEYWORDS):
            return True
    return False


HIST_STORYBOOK_KEYWORDS = (
    "o-hist-storybook", "historical_biography", "historical_storybook", "hist_storybook",
    "east_asian_ink_wash", "역사 인물", "역사 그림동화", "수묵담채", "수묵 그림동화",
)


def _detect_is_hist_storybook(genre_arg: str | None, project: Path | None, header: dict[str, Any] | None) -> bool:
    if genre_arg in ("historical_storybook", "hist_storybook"):
        return True
    if project is not None:
        brief_idx = _read_json(project / "00_brief/index.json") or {}
        blob = json.dumps(brief_idx, ensure_ascii=False).lower()
        if any(kw in blob for kw in HIST_STORYBOOK_KEYWORDS):
            return True
    if header:
        hblob = json.dumps(header, ensure_ascii=False).lower()
        if any(kw in hblob for kw in HIST_STORYBOOK_KEYWORDS):
            return True
    return False


def _qar_status(project: Path, header: dict[str, Any] | None, prefix: str) -> str:
    """Return 'pass', 'fail', or 'missing' for QAR-n gate evidence."""
    qa_dir = project / "qa"
    if qa_dir.is_dir():
        files = sorted(qa_dir.glob(f"{prefix}*.md"))
        if files:
            # Inspect the latest matching QAR report
            text = files[-1].read_text(encoding="utf-8", errors="replace")
            head = "\n".join(text.splitlines()[:40])
            if re.search(r"\b(REVISE|RETHINK|FAIL|REJECTED|BLOCKED)\b", head):
                if not re.search(r"(?:verdict|판정|결과)[^\n]*\bPASS\b", head, re.I):
                    return "fail"
            if re.search(r"\bPASS\b", head):
                return "pass"
    for item in (header or {}).get("QAR") or []:
        if isinstance(item, str) and item.startswith(prefix):
            return "pass"
    return "missing"


def inspect_project(project: Path) -> dict[str, Any]:
    header = _read_json(project / "04_board/index-header.json")
    rows = _load_board_rows(project / "04_board/index.csv")
    brief_idx = _read_json(project / "00_brief/index.json")
    ledger = _read_json(project / "ledger.json")
    prod_ledger = _read_json(project / "production-ledger.json")
    delivery_manifest = _read_json(project / "09_delivery/delivery_manifest.json")

    has_brief = _has_files(project / "00_brief")
    brief_ready = bool(brief_idx.get("ready", True)) if brief_idx is not None else has_brief
    has_script = _any_dir_has_files(project, ("01_story", "01_script"))
    has_assets = _any_dir_has_files(project, ("02_bible", "02_assets"))
    has_conti = _has_files(project / "03_conti")
    has_board = bool(rows) and header is not None
    has_sheets = _any_dir_has_files(project, ("05_sheet", "05_panels", "05_sheets"), recursive=True)
    has_prompts = _has_files(project / "06_prompt", "*.md", recursive=True)
    has_pro_input = (project / "production-input-v1.json").is_file()
    has_takes = _has_files(project / "07_takes", "*.mp4", recursive=True)
    has_delivery = delivery_manifest is not None

    qar1 = _qar_status(project, header, "QAR-1")
    qar2 = _qar_status(project, header, "QAR-2")
    qar3 = _qar_status(project, header, "QAR-3")
    qar4 = _qar_status(project, header, "QAR-4")
    qar5 = _qar_status(project, header, "QAR-5")
    qar6 = _qar_status(project, header, "QAR-6")

    if has_delivery and qar6 == "pass":
        detected = "QAF"
    elif has_delivery or _has_files(project / "08_post", recursive=True):
        detected = "P7"
    elif has_takes and qar5 == "pass":
        detected = "P7"
    elif has_takes:
        detected = "QA5"
    elif has_pro_input or prod_ledger is not None:
        detected = "GEN"
    elif has_prompts and qar4 == "pass":
        detected = "GEN"
    elif has_prompts:
        detected = "QA4" if qar3 == "pass" else "P6"
    elif has_sheets and qar3 == "pass":
        detected = "P6"
    elif has_sheets:
        detected = "QA3"
    elif has_board and qar2 == "pass":
        detected = "P5"
    elif has_board:
        detected = "QA2"
    elif has_conti:
        detected = "P4"
    elif has_assets:
        detected = "P3"
    elif has_script:
        detected = "P2" if qar1 == "pass" else "QA1"
    elif has_brief and brief_ready:
        detected = "P1"
    else:
        detected = "P0"

    return {
        "detected_stage": detected,
        "production_tier": (header or {}).get("production_tier") or "unknown",
        "artifacts": {
            "ledger": ledger is not None,
            "production_ledger": prod_ledger is not None,
            "brief": has_brief,
            "brief_ready": brief_ready,
            "script": has_script,
            "assets": has_assets,
            "conti": has_conti,
            "board": has_board,
            "board_cuts": len(rows),
            "sheets": has_sheets,
            "prompts": has_prompts,
            "production_input": has_pro_input,
            "takes": has_takes,
            "delivery_manifest": has_delivery,
        },
        "qar_status": {
            "QAR-1": qar1, "QAR-2": qar2, "QAR-3": qar3,
            "QAR-4": qar4, "QAR-5": qar5, "QAR-6": qar6,
        },
        "header": header,
        "rows": rows,
        "audio_path_audit": _audit_audio_path(project, header, rows),
    }


def _stage_spec(
    stage: str,
    project_str: str,
    is_drama: bool,
    is_pov_mastery: bool = False,
    is_hist_storybook: bool = False,
) -> dict[str, Any]:
    pre = "video-preproduction-skills"
    pro = "video-production-skills"
    post = "video-postproduction-skills"

    drama_skills = [f"{pre}/docs/design/31-narrative-drama-rhythm-contract.md"] if is_drama else []
    pov_skills = [f"{pre}/docs/design/32-ai-pov-mastery-and-anti-ad-contract.md"] if is_pov_mastery else []
    hist_skills = [f"{pre}/docs/design/33-historical-storybook-i2v-contract.md"] if is_hist_storybook else []
    if is_pov_mastery:
        drama_lint_cmd = [f"python3 {pre}/scripts/drama_rhythm_lint.py --board {project_str}/04_board/index.csv --profile pov_mastery --json"]
    elif is_hist_storybook:
        drama_lint_cmd = [f"python3 {pre}/scripts/drama_rhythm_lint.py --board {project_str}/04_board/index.csv --profile historical_storybook --json"]
    elif is_drama:
        drama_lint_cmd = [f"python3 {pre}/scripts/drama_rhythm_lint.py --board {project_str}/04_board/index.csv --json"]
    else:
        drama_lint_cmd = []

    specs: dict[str, dict[str, Any]] = {
        "S0": {
            "phase_owner": "orchestrator",
            "next_stage": "P0",
            "mandatory_read_skills": [
                "SKILL.md",
                "references/phase-contract.md",
                f"{pre}/production-director/SKILL.md",
            ],
            "mandatory_commands": [
                "python3 scripts/preflight.py --mode core --json",
                "python3 video-preproduction-skills/scripts/genre_profile.py \"<REQUEST>\" --json",
            ],
            "exit_gates": [
                "preflight core passes (python3, ffmpeg, ffprobe, Pillow)",
                "S0 route and genre_profile determined",
            ],
            "forbidden_shortcuts": [
                "Skipping genre_profile.py or preflight.py",
                "Treating planning text as production completion",
            ],
        },
        "P0": {
            "phase_owner": "production-director",
            "next_stage": "P1",
            "mandatory_read_skills": [
                f"{pre}/production-director/SKILL.md",
                f"{pre}/concept-benchmark/SKILL.md",
                f"{pre}/docs/design/01-pipeline-and-gates.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/genre_dir.py build --gpr <GPR.json> --out {project_str}/00_brief",
            ],
            "exit_gates": [
                "BRF, BMK (>=3 references or explicit unknown), BOR registered",
                "00_brief/index.json ready=true",
            ],
            "forbidden_shortcuts": ["Proceeding to P1 when genre_dir ready=false"],
        },
        "P1": {
            "phase_owner": "production-director",
            "next_stage": "QA1",
            "mandatory_read_skills": [
                f"{pre}/production-director/SKILL.md",
                f"{pre}/story-writer/SKILL.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [],
            "exit_gates": ["SYN, PLT, SCR draft written with Dnnn dialogue IDs"],
            "forbidden_shortcuts": ["Skipping QA1 audience reaction review"],
        },
        "QA1": {
            "phase_owner": "production-director",
            "next_stage": "P2",
            "mandatory_read_skills": [
                f"{pre}/audience-reaction-qa/SKILL.md",
                f"{pre}/docs/design/01-pipeline-and-gates.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [],
            "exit_gates": ["QAR-1 PASS recorded; SCR locked"],
            "forbidden_shortcuts": ["Using inline self-check as independent QA1"],
        },
        "P2": {
            "phase_owner": "production-director",
            "next_stage": "P3",
            "mandatory_read_skills": [
                f"{pre}/world-designer/SKILL.md",
                f"{pre}/character-designer/SKILL.md",
                f"{pre}/costume-designer/SKILL.md",
                f"{pre}/production-designer/SKILL.md",
                f"{pre}/sound-designer/SKILL.md",
                f"{pre}/docs/design/11-sound-sourcing-integration.md",
                f"{pre}/docs/design/22-voice-music-vfx-design-contract.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage bible",
            ],
            "exit_gates": [
                "CK-B bible index_lint passes",
                "2-Tier Voice-Lock evaluated against model_facts (custom_audio_clone vs Voice-First Hybrid)",
                "MUS cues marked use_stage='post_only'",
            ],
            "forbidden_shortcuts": [
                "Selecting audio_path='native' for recurring multi-cut drama speakers when custom_audio_clone=false without pilot",
                "Scheduling BGM/OST generation inside pre/production",
            ],
        },
        "P3": {
            "phase_owner": "production-director",
            "next_stage": "P4",
            "mandatory_read_skills": [
                f"{pre}/production-director/SKILL.md",
                f"{pre}/assistant-director/SKILL.md",
                f"{pre}/performance-director/SKILL.md",
                f"{pre}/cinematographer/SKILL.md",
                f"{pre}/lighting-director/SKILL.md",
                f"{pre}/sound-designer/SKILL.md",
                f"{pre}/vfx-supervisor/SKILL.md",
                f"{pre}/film-editor/SKILL.md",
                *drama_skills,
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [],
            "exit_gates": [
                "DNT 5-item notes per scene + CNT + CTY written; ready for P4 board indexing",
                "DES-31 1-speaker-per-shot SRS, shot scales, and camera movement planned (if drama)",
            ],
            "forbidden_shortcuts": [
                "Packing 2+ speakers exchanging lines into one >4.0s static two-shot",
                "Leaving 3+ consecutive cuts static without horror stillness justification",
            ],
        },
        "P4": {
            "phase_owner": "production-director",
            "next_stage": "QA2",
            "mandatory_read_skills": [
                f"{pre}/storyboard-artist/SKILL.md",
                f"{pre}/assistant-director/SKILL.md",
                *drama_skills,
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage board",
                f"python3 {pre}/scripts/timeline_check.py --index {project_str}/04_board/index.csv --runtime <RUNTIME_S> --json",
                *drama_lint_cmd,
            ],
            "exit_gates": ["index_lint --stage board passes (IX08-IX14)", "timeline_check passes (0 gaps/overlaps)", "drama_rhythm_lint passes (if drama)"],
            "forbidden_shortcuts": ["Skipping board index_lint or drama_rhythm_lint"],
        },
        "QA2": {
            "phase_owner": "production-director",
            "next_stage": "P5",
            "mandatory_read_skills": [
                f"{pre}/production-qa/SKILL.md",
                f"{pre}/docs/design/01-pipeline-and-gates.md",
                *drama_skills,
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage board",
                f"python3 {pre}/scripts/genre_dir.py lint --index {project_str}/00_brief/index.json --dept <DEPT> --dlv <DLV_YAML>",
                *drama_lint_cmd,
            ],
            "exit_gates": ["QAR-2 PASS recorded"],
            "forbidden_shortcuts": ["Treating QA2 design PASS as audio file sourcing PASS"],
        },
        "P5": {
            "phase_owner": "production-director",
            "next_stage": "QA3",
            "mandatory_read_skills": [
                f"{pre}/image-prompt-engineer/SKILL.md",
                f"{pre}/storyboard-artist/SKILL.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage sheet",
                f"python3 {pre}/scripts/check_sheet_evidence.py --project {project_str} --spec <SPEC_JSON>",
            ],
            "exit_gates": ["All panels + sheets generated, inspected, and indexed"],
            "forbidden_shortcuts": ["Marking prompt-only output as P5 complete"],
        },
        "QA3": {
            "phase_owner": "production-director",
            "next_stage": "P6",
            "mandatory_read_skills": [
                f"{pre}/production-qa/SKILL.md",
                f"{pre}/docs/design/01-pipeline-and-gates.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/check_sheet_evidence.py --project {project_str} --spec <SPEC_JSON>",
            ],
            "exit_gates": ["QAR-3 PASS recorded (identity, props, framing, expression verified)"],
            "forbidden_shortcuts": ["Passing cropped heads or mismatched expressions in panels"],
        },
        "P5B_VOICE": {
            "phase_owner": "orchestrator",
            "next_stage": "P6",
            "mandatory_read_skills": [
                "references/phase-contract.md",
                f"{pre}/sound-designer/SKILL.md",
                f"{pre}/sound-designer/references/voice-design.md",
                f"{pre}/assistant-director/SKILL.md",
                f"{pre}/video-prompt-engineer/SKILL.md",
            ],
            "mandatory_commands": [
                f"python3 {pro}/scripts/check_voice_consistency.py --manifest <VOICE_MANIFEST_JSON> --max-drift-hz 25 --json",
                f"python3 {pre}/scripts/timeline_check.py --index {project_str}/04_board/index.csv --runtime <RUNTIME_S> --json",
            ],
            "exit_gates": [
                "AP-AUD approval + REF-*-rights verified before voice generation",
                "Locked speaker voices pass check_voice_consistency.py (F0 drift <= 25Hz)",
                "AD recalibrated measured speech durations in 04_board/index.csv",
            ],
            "forbidden_shortcuts": [
                "Generating paid TTS/voice clones without AP-AUD",
                "Skipping AD duration recalibration after voice synthesis",
            ],
        },
        "P6": {
            "phase_owner": "production-director",
            "next_stage": "QA4",
            "mandatory_read_skills": [
                f"{pre}/video-prompt-engineer/SKILL.md",
                f"{pre}/docs/design/07-video-prompt-spec.md",
                "references/phase-contract.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage prompt",
                f"python3 {pre}/scripts/prompt_lint.py --kind video --prompt <VPR_MD> --map <SIDECAR_JSON> --project {project_str} --json",
                f"python3 {pre}/scripts/prompt_batch_check.py --project {project_str} --manifest <BATCH_MANIFEST_JSON> --json",
            ],
            "exit_gates": [
                "VPRs + sidecars pass prompt_lint (L1-L24) and prompt_batch_check",
                "emotion_tag + facial_action bound on every dialogue shot",
            ],
            "forbidden_shortcuts": ["Including BGM/OST instructions in VPR B6"],
        },
        "QA4": {
            "phase_owner": "production-director",
            "next_stage": "GEN",
            "mandatory_read_skills": [
                f"{pre}/production-qa/SKILL.md",
                "references/phase-contract.md",
            ],
            "mandatory_commands": [
                f"python3 scripts/project_pre_to_pro.py --project {project_str} --json",
            ],
            "exit_gates": [
                "QAR-4 PASS recorded",
                "project_pre_to_pro.py emits production-input-v1.json + coverage + source_map",
            ],
            "forbidden_shortcuts": ["Manually fabricating production-input-v1.json without project_pre_to_pro.py"],
        },
        "GEN": {
            "phase_owner": "production-supervisor",
            "next_stage": "QA5",
            "mandatory_read_skills": [
                f"{pro}/production-supervisor/SKILL.md",
                f"{pro}/generation-operator/SKILL.md",
                f"{pro}/docs/operations.md",
                f"{pro}/docs/design/02-reference-continuity.md",
            ],
            "mandatory_commands": [
                f"python3 {pro}/scripts/production.py validate {project_str}/production-ledger.json",
                f"python3 {pro}/scripts/production.py ready {project_str}/production-ledger.json",
            ],
            "exit_gates": [
                "Chain cuts use prev_tail/prev_ref after predecessor acceptance",
                "Zero ignored provider voice-binding warnings (e.g. character_voice_set_without_reply)",
                "Zero silent panel drops to REF-LOC on safety-filter fallback",
            ],
            "forbidden_shortcuts": [
                "Ignoring provider voice-binding warnings",
                "Dropping storyboard panel and falling back to REF-LOC on safety-filter error",
            ],
        },
        "QA5": {
            "phase_owner": "production-supervisor",
            "next_stage": "P7",
            "mandatory_read_skills": [
                f"{pro}/take-reviewer/SKILL.md",
                f"{pro}/continuity-reviewer/SKILL.md",
                f"{pro}/docs/design/04-qa-handoff.md",
                f"{pro}/take-reviewer/references/realism-defects.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 {pro}/scripts/check_unwanted_speech.py --take <TAKE_MP4>",
                f"python3 {pro}/scripts/check_voice_consistency.py --board {project_str}/04_board/index.csv --takes-dir {project_str}/07_takes --max-drift-hz 25 --json",
            ],
            "exit_gates": [
                "All cuts accepted; QAR-5 PASS + G5 Handoff created",
                "check_voice_consistency.py passes (no F0 drift > 25Hz)",
                "Zero rlm_expression_mismatch, rlm_headroom_cropped, or prop_invariance defects",
            ],
            "forbidden_shortcuts": [
                "Using Whisper STT alone to pass voice consistency",
                "Marking conditional for voice_drift, rlm_expression_mismatch, or rlm_headroom_cropped",
            ],
        },
        "P7": {
            "phase_owner": "postproduction-supervisor",
            "next_stage": "QAF",
            "mandatory_read_skills": [
                f"{post}/SKILL.md",
                f"{post}/postproduction-supervisor/SKILL.md",
                f"{post}/picture-editor/SKILL.md",
                f"{post}/motion-compositor/SKILL.md",
                f"{post}/color-finisher/SKILL.md",
                f"{post}/sound-editor-mixer/SKILL.md",
                f"{post}/caption-editor/SKILL.md",
                f"{post}/caption-direction/SKILL.md",
                f"{post}/finishing-operator/SKILL.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 {post}/scripts/postproduction.py inspect-env",
                f"python3 {post}/scripts/postproduction.py finish <POST_PROJECT_JSON> <FINISH_SPEC_JSON>",
                f"python3 {pro}/scripts/check_voice_consistency.py --media <MASTER_MP4> --board {project_str}/04_board/index.csv --ost <MUS_STEM_WAV> --json",
                f"python3 {post}/caption-direction/scripts/build_ass.py <CUES_JSON> <OUT_ASS> --strict-orphan",
            ],
            "exit_gates": [
                "color_ops.shot_match + color_ops.color_qa (max Delta E <= 8.0) executed",
                "Continuous scene AMB bed + finish_ops.room_tone_fill + crossfade_join applied (seam dip ratio <= 10%)",
                "no_bare_sine_ost check passes on MUS stem",
                "build_ass.py --strict-orphan passes with 0 orphan-word errors",
            ],
            "forbidden_shortcuts": [
                "Delivering bare procedural sine-wave drone as MUS stem",
                "Skipping shot_match, color_qa, or room_tone_fill",
                "Allowing single orphan-word second lines in drama captions",
            ],
        },
        "QAF": {
            "phase_owner": "postproduction-supervisor",
            "next_stage": "DONE",
            "mandatory_read_skills": [
                f"{post}/postproduction-qa/SKILL.md",
                f"{post}/docs/design/04-gates-and-delivery.md",
            ],
            "mandatory_commands": [
                f"python3 {pro}/scripts/check_voice_consistency.py --media <MASTER_MP4> --board {project_str}/04_board/index.csv --ost <MUS_STEM_WAV> --json",
            ],
            "exit_gates": [
                "PG5/PG6 + full-timeline watch/listen verified; master_delivered confirmed",
            ],
            "forbidden_shortcuts": [
                "Declaring master_delivered from ffprobe/exit-0 alone without watch/listen QA",
            ],
        },
    }
    return specs[stage]


def build_bridge_payload(
    *,
    project: Path | None,
    stage: str,
    goal: str,
    genre: str | None,
) -> dict[str, Any]:
    inspection = inspect_project(project) if project is not None else None
    resolved_stage = inspection["detected_stage"] if (stage == "auto" and inspection) else stage
    if resolved_stage == "auto":
        resolved_stage = "S0"
    header = inspection["header"] if inspection else None
    rows = inspection["rows"] if inspection else []
    is_drama = _detect_is_drama(genre, project, header, rows)
    is_pov_mastery = _detect_is_pov_mastery(genre, project, header)
    is_hist_storybook = _detect_is_hist_storybook(genre, project, header)
    project_str = str(project) if project is not None else "<PROJECT_ROOT>"
    spec = dict(_stage_spec(
        resolved_stage,
        project_str,
        is_drama,
        is_pov_mastery=is_pov_mastery,
        is_hist_storybook=is_hist_storybook,
    ))

    if goal == "pre" and resolved_stage == "QA4":
        spec["next_stage"] = "DONE"

    previs_cuts = [r["cut"] for r in rows if (r.get("render_mode") or "").strip() == "previs_v2v"]
    if resolved_stage == "P6" and previs_cuts and project is not None:
        pre = "video-preproduction-skills"
        spec["mandatory_read_skills"] = [*spec["mandatory_read_skills"], f"{pre}/docs/design/35-previs-v2v-camera-lock-contract.md"]
        spec["mandatory_commands"] = [*spec["mandatory_commands"], *(
            f"python3 {pre}/scripts/previs_v2v/pipeline.py --project {project_str} --cut {cut} --stage all --json"
            for cut in previs_cuts)]
        spec["exit_gates"] = [*spec["exit_gates"],
                              "previs_v2v cuts: manifest validated and camera QA PASS backed by a visual evidence file (DES-35 PV07)"]
        spec["forbidden_shortcuts"] = [*spec["forbidden_shortcuts"],
                                       "Auto-accepting the Flow upload consent dialog or declaring PASS from automatic metrics alone"]

    bridge_warnings: list[str] = []
    stage_gap: list[str] = []
    recommended_bridge_stage: str | None = None
    if inspection:
        bridge_warnings.extend(inspection["audio_path_audit"]["warnings"])
        audit = inspection["audio_path_audit"]
        if (audit.get("audio_path") in ("hybrid", "separate")) or (
            audit.get("audio_path") == "native" and audit.get("recurring_speakers") and audit.get("custom_audio_clone") is False
        ):
            recommended_bridge_stage = "P5B_VOICE"
        detected = inspection["detected_stage"]
        if goal == "pro" and STAGES.index(detected) < STAGES.index("GEN"):
            bridge_warnings.append(f"goal='pro' requested while detected_stage='{detected}' (upstream preproduction incomplete)")
        elif goal == "post" and STAGES.index(detected) < STAGES.index("P7"):
            bridge_warnings.append(f"goal='post' requested while detected_stage='{detected}' (upstream production incomplete)")
        if resolved_stage in STAGES and STAGES.index(resolved_stage) > STAGES.index(detected) and resolved_stage != "S0":
            missing = sorted(k for k, v in inspection["artifacts"].items() if not v)       # False 또는 0(board_cuts=0)
            pending = sorted(k for k, v in inspection["qar_status"].items() if v != "pass")
            gap = f"requested={resolved_stage} detected={detected} missing={missing} qar_not_passed={pending}"
            stage_gap.append(gap)
            bridge_warnings.append(f"stage_gap: {gap}")

    return {
        "stage": resolved_stage,
        "goal": goal,
        "is_drama": is_drama,
        "is_pov_mastery": is_pov_mastery,
        "is_hist_storybook": is_hist_storybook,
        "production_tier": inspection["production_tier"] if inspection else "unknown",
        "recommended_bridge_stage": recommended_bridge_stage,
        "project": str(project) if project is not None else None,
        "inspection": (
            {
                "detected_stage": inspection["detected_stage"],
                "artifacts": inspection["artifacts"],
                "qar_status": inspection["qar_status"],
                "audio_path_audit": inspection["audio_path_audit"],
            }
            if inspection
            else None
        ),
        "bridge_warnings": bridge_warnings,
        "stage_gap": stage_gap,
        **spec,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, help="Project root directory")
    parser.add_argument("--stage", default="auto", choices=("auto",) + STAGES)
    parser.add_argument("--goal", default="final", choices=("final", "pre", "pro", "post"))
    parser.add_argument("--genre", choices=("drama", "general", "pov_mastery", "competence_pov", "anti_ad", "historical_storybook", "hist_storybook"))
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    if args.stage != "S0" and args.project is None:
        print(json.dumps({"error": "--project is required unless --stage S0"}), file=sys.stderr)
        return 2
    if args.project is not None and not args.project.is_dir():
        print(json.dumps({"error": f"project directory not found: {args.project}"}), file=sys.stderr)
        return 2

    payload = build_bridge_payload(
        project=args.project.resolve() if args.project else None,
        stage=args.stage,
        goal=args.goal,
        genre=args.genre,
    )
    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Stage: {payload['stage']} (owner: {payload['phase_owner']}, next: {payload['next_stage']}, drama={payload['is_drama']})")
        for warn in payload["bridge_warnings"]:
            print(f"WARNING: {warn}")
        print("Read skills:")
        for path in payload["mandatory_read_skills"]:
            print(f"  - {path}")
        print("Run commands:")
        for cmd in payload["mandatory_commands"]:
            print(f"  - {cmd}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
