#!/usr/bin/env python3
"""Build deterministic EvaluationDataset JSON probing current video-skills behavior."""
from __future__ import annotations

import argparse
import csv
import inspect
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
PROD_ROOT = ROOT / "video-production-skills"
POST_ROOT = ROOT / "video-postproduction-skills"
ROOT_SCRIPTS = ROOT / "scripts"

for p in (PRE_SCRIPTS, PROD_ROOT, POST_ROOT, ROOT_SCRIPTS):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)


def _make_case(case_id: str, prompt_text: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "eval_case_id": case_id,
        "prompt": {"role": "user", "parts": [{"text": prompt_text}]},
        "responses": [
            {
                "response": {
                    "role": "model",
                    "parts": [{"text": json.dumps(payload, ensure_ascii=False)}],
                }
            }
        ],
    }


def _sample_prompt_inputs(model: str) -> tuple[str, dict[str, Any], dict[str, Any]]:
    vpr = (
        "[B1]\nMedium close-up, slow pan left across the workshop.\n\n"
        "[B2]\nWarm nostalgic editorial intent.\n\n"
        "[B3]\nA watchmaker in a leather apron.\n\n"
        "[B4]\nRainy 1980s clockmaker studio, 16:9, 10s.\n\n"
        "[B5]\nShot 1 (0-5s): Action: The watchmaker inspects a brass gear.\n"
        "Shot 2 (5-10s): Action: He sets the gear down cleanly.\n\n"
        "[B6]\nTicking clockwork, soft rain outside. Watchmaker says: \"Time waits for no one.\"\n\n"
        "[B7]\nno slow motion, no flicker, no duplicated props, no background score\n\n"
        "[B8]\nMaintain brass watchmaker loupe continuity.\n"
    )
    mode = "r2v"
    if model == "runway":
        mode = "i2v"
    elif model in ("kling", "luma"):
        mode = "flf2v"
    elif model in ("openai_sora", "minimax_hailuo", "alibaba_wan"):
        mode = "t2v"

    side: dict[str, Any] = {
        "gen": "GEN-01",
        "duration_s": 5.0 if model == "runway" else 10.0,
        "aspect": "16:9",
        "audio_path": "native" if model == "google_veo" else "separate",
        "generation_mode": mode,
        "start_frame": "CHR-01@v1#start" if mode in ("i2v", "flf2v") else None,
        "end_frame": "CHR-01@v1#end" if mode == "flf2v" else None,
        "shots": [
            {"cut": "S01-C01", "t": [0.0, 5.0]},
            {"cut": "S01-C02", "t": [5.0, 10.0]} if model != "runway" else {"cut": "S01-C01", "t": [0.0, 5.0]},
        ],
        "references": [
            {"ref": "CHR-01", "role": "identity_ref", "imports": ["identity", "face"], "excludes": ["background"]},
        ],
    }
    if model == "runway":
        side["shots"] = [{"cut": "S01-C01", "t": [0.0, 5.0]}]
        vpr_runway = vpr.replace("Shot 2 (5-10s): Action: He sets the gear down cleanly.\n\n", "\n")
        vpr = vpr_runway

    refplan = {
        "gen": "GEN-01",
        "vpr": "VPR-01@v1",
        "model": model,
        "mode": mode,
        "slot_budget": {"images": 1, "videos": 0, "audio": 0},
        "elements": [
            {
                "element": "watchmaker",
                "design": "CHR-01@v1#anchor",
                "asset": "CHR-01@v1",
                "role": "identity_ref",
                "delivery": "reference",
                "slot_index": 1,
                "imports": ["identity", "face"],
                "excludes": ["background"],
            },
        ],
    }
    return vpr, side, refplan


def _probe_prompt_cases() -> list[dict[str, Any]]:
    from cp2.prompt_compile import compile_for_model

    cases: list[dict[str, Any]] = []
    models = [
        "google_veo",
        "bytedance_seedance",
        "runway",
        "openai_sora",
        "minimax_hailuo",
        "kling",
        "luma",
        "alibaba_wan",
    ]
    for model in models:
        prof_path = ROOT / "references" / "prompt-profiles" / f"{model}.yaml"
        profile = yaml.safe_load(prof_path.read_text(encoding="utf-8"))
        vpr, side, refplan = _sample_prompt_inputs(model)
        try:
            res = compile_for_model(vpr, side, model_profile=profile, refplan=refplan)
            payload = {
                "model": model,
                "mode": side["generation_mode"],
                "compiled_prompt": res.get("compiled_prompt", ""),
                "provider_params": res.get("provider_params", {}),
                "compatibility": res.get("compatibility", {}),
            }
        except Exception as exc:  # noqa: BLE001
            payload = {"model": model, "error": f"{type(exc).__name__}: {exc}"}
        cases.append(_make_case(f"prompt_{model}", f"Compile VPR for {model} ({side['generation_mode']})", payload))
    return cases


def _probe_continuity_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    # 9. prev_tail FLF2V binding lineage support
    from production.models import Binding
    has_derived_lineage = "derived_from" in getattr(Binding, "model_fields", {})
    has_tail_extract = (PROD_ROOT / "production" / "tail_extract.py").is_file()
    cases.append(
        _make_case(
            "continuity_prev_tail_flf2v",
            "Verify prev_tail FLF2V derived-frame binding contract & clean tail-frame extractor",
            {
                "check_binding_derived_from_field": has_derived_lineage,
                "check_tail_extract_module_exists": has_tail_extract,
            },
        )
    )

    # 10. handoff handles nonzero when source_range trims take
    from production.models import Take
    has_total_frames = "total_frames" in getattr(Take, "model_fields", {})
    handoff_src = (PROD_ROOT / "production" / "handoff.py").read_text(encoding="utf-8")
    handles_computed = "tuple((s.take.clip_id, 0, 0)" not in handoff_src
    cases.append(
        _make_case(
            "continuity_handoff_handles",
            "Verify Production->Post handoff computes real exterior handles instead of hardcoded (0,0)",
            {
                "check_take_total_frames_field": has_total_frames,
                "check_handoff_not_hardcoded_zero": handles_computed,
            },
        )
    )

    # 11. jcut sync & seam visual/audio QC
    from postproduction import finish_ops
    join_sig = inspect.signature(finish_ops.crossfade_join)
    has_b_handle = "b_handle_in_frames" in join_sig.parameters
    has_assemble_seq = hasattr(finish_ops, "assemble_sequence")
    has_deflicker = hasattr(finish_ops, "deflicker_clip")
    has_visual_seam = (PROD_ROOT / "scripts" / "visual_seam_check.py").is_file()
    audio_seam_src = (PROD_ROOT / "scripts" / "audio_seam_check.py").read_text(encoding="utf-8")
    has_transient_check = "transient" in audio_seam_src.lower() or "click" in audio_seam_src.lower()
    cases.append(
        _make_case(
            "continuity_jcut_and_seam_qc",
            "Verify J-cut handle sync, multi-clip transitions, deflicker, and visual/audio seam QC",
            {
                "check_crossfade_join_b_handle_in": has_b_handle,
                "check_assemble_sequence_exists": has_assemble_seq,
                "check_deflicker_exists": has_deflicker,
                "check_visual_seam_script_exists": has_visual_seam,
                "check_audio_seam_transient_check": has_transient_check,
            },
        )
    )

    # 12. state_lint 'cut' column + wardrobe/position + timeline_check jcut:
    from cp2 import state_lint
    import timeline_check

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        board = tmp / "04_board"
        board.mkdir()
        with (board / "index.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["cut", "scene", "t_start", "t_end"])
            w.writerow(["S01-C10", "S01", "0", "3"])
            w.writerow(["S01-C02", "S01", "3", "6"])
        order = state_lint.cut_order(tmp) if hasattr(state_lint, "cut_order") else []
        reads_cut_col = order == ["S01-C10", "S01-C02"]
    state_lint_src = (PRE_SCRIPTS / "cp2" / "state_lint.py").read_text(encoding="utf-8")
    checks_wardrobe = "rlm_wardrobe_drift" in state_lint_src and "wardrobe" in state_lint_src.split("def _compare")[1]
    has_jcut_regex = hasattr(timeline_check, "JCUT")
    cases.append(
        _make_case(
            "continuity_state_lint_and_jcut",
            "Verify state_lint cut column + wardrobe/position check and timeline_check jcut syntax",
            {
                "check_state_lint_reads_cut_column": reads_cut_col,
                "check_state_lint_implements_wardrobe": checks_wardrobe,
                "check_timeline_check_has_jcut": has_jcut_regex,
            },
        )
    )
    return cases


def _probe_pipeline_and_genre_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    # 13. credit_gate AP-AUD + model_facts t_start/t_end
    from cp2 import credit_gate
    import model_facts as root_model_facts

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        (tmp / "04_board").mkdir()
        (tmp / "04_board" / "index.csv").write_text("cut,t_start,t_end\nS01-C01,0,5\nS01-C02,5,10\n", encoding="utf-8")
        (tmp / "06_prompts").mkdir()
        (tmp / "06_prompts" / "batch.json").write_text(json.dumps({"gens": []}), encoding="utf-8")
        try:
            res = credit_gate.build_report(tmp, gate="AP-AUD")
            ap_aud_ok = isinstance(res, dict) and "targets" in res
        except Exception:  # noqa: BLE001
            ap_aud_ok = False
        durations = root_model_facts._board_durations(tmp) if hasattr(root_model_facts, "_board_durations") else []
        reads_t_start_end = len(durations) == 2 and abs(durations[0] - 5.0) < 1e-6
    cases.append(
        _make_case(
            "pipeline_credit_and_quanta",
            "Verify credit_gate AP-AUD gate and t_start/t_end duration extraction",
            {
                "check_credit_gate_ap_aud_no_crash": ap_aud_ok,
                "check_model_facts_reads_t_start_end": reads_t_start_end,
            },
        )
    )

    # 14. previs_v2v exclusion, StemAsset mapping, FFmpeg backend, stage_bridge advance
    pre_to_pro_src = (ROOT_SCRIPTS / "project_pre_to_pro.py").read_text(encoding="utf-8")
    excludes_previs = "previs_v2v" in pre_to_pro_src
    pro_to_post_src = (ROOT_SCRIPTS / "project_pro_to_post.py").read_text(encoding="utf-8")
    maps_dx_role = '"DX"' in pro_to_post_src or "'DX'" in pro_to_post_src
    has_ffmpeg_backend = (POST_ROOT / "postproduction" / "backends" / "ffmpeg_backend.py").is_file()
    bridge_src = (ROOT_SCRIPTS / "stage_bridge.py").read_text(encoding="utf-8")
    no_phantom_qar5 = "QAR-5" not in bridge_src
    cases.append(
        _make_case(
            "pipeline_bridges_and_ffmpeg_backend",
            "Verify Pre->Pro previs_v2v exclusion, Pro->Post StemAsset DX role, FFmpeg backend, and stage_bridge",
            {
                "check_pre_to_pro_excludes_previs_v2v": excludes_previs,
                "check_pro_to_post_maps_dx_role": maps_dx_role,
                "check_post_ffmpeg_backend_exists": has_ffmpeg_backend,
                "check_stage_bridge_no_phantom_qar5": no_phantom_qar5,
            },
        )
    )

    # 15. Cross-stage genre_context & genre-crosswalk.yaml
    has_crosswalk = (ROOT / "references" / "genre-crosswalk.yaml").is_file()
    from production.gmf import Gmf
    gmf_has_genre = "genre_context" in getattr(Gmf, "model_fields", {})
    post_intake_src = (ROOT_SCRIPTS / "project_pro_to_post.py").read_text(encoding="utf-8")
    pro_to_post_carries_genre = "genre_context" in post_intake_src
    cases.append(
        _make_case(
            "genre_crossstage_propagation",
            "Verify genre-crosswalk.yaml and genre_context propagation across Pre->Pro->Post",
            {
                "check_genre_crosswalk_exists": has_crosswalk,
                "check_gmf_has_genre_context": gmf_has_genre,
                "check_pro_to_post_propagates_genre": pro_to_post_carries_genre,
            },
        )
    )

    # 16. Genre parameter enforcement (color_qa low-key tolerance + caption GPR selector + R-MV contract)
    from postproduction import color_ops
    color_sig = inspect.signature(color_ops.color_qa)
    has_genre_color = "max_clip_pct" in color_sig.parameters and "genre_color_profile" in color_sig.parameters
    selector_src = (POST_ROOT / "caption-direction" / "assets" / "caption_design" / "selector.py").read_text(encoding="utf-8")
    has_select_from_gpr = "select_from_gpr" in selector_src
    genre_profile_src = (PRE_SCRIPTS / "genre_profile.py").read_text(encoding="utf-8")
    has_r_mv = "R-MV" in genre_profile_src and "ROUTE_CONTRACT" in genre_profile_src
    cases.append(
        _make_case(
            "genre_downstream_enforcement",
            "Verify genre-aware color_qa, caption select_from_gpr, and R-MV route contract",
            {
                "check_color_qa_genre_profile": has_genre_color,
                "check_caption_select_from_gpr": has_select_from_gpr,
                "check_genre_profile_has_r_mv": has_r_mv,
            },
        )
    )
    return cases


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(ROOT / "qa" / "evals" / "traces" / "current_traces.json"))
    args = ap.parse_args(argv)

    cases = []
    cases.extend(_probe_prompt_cases())
    cases.extend(_probe_continuity_cases())
    cases.extend(_probe_pipeline_and_genre_cases())

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"eval_cases": cases}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"out": str(out_path), "case_count": len(cases)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
