#!/usr/bin/env python3
"""previs_v2v cut pipeline PV0-PV5 (DES-35 §5). Stages resume from files in 04_board/previs/<cut>/."""
from __future__ import annotations

import argparse
import contextlib
import csv
import fcntl
import hashlib
import importlib.util
import json
import re
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

if __package__ in (None, ""):  # direct `python3 scripts/previs_v2v/pipeline.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from previs_v2v import bundle as bundle_mod, hosts, manifest as mf, plate as plate_mod  # noqa: E402
from previs_v2v.motion_transfer import MotionTransferRequest, NoModelError, UnsupportedHost  # noqa: E402

_SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")  # ids become file names: no separators, no leading dash
_PREVIS_REF = re.compile(r"CAM-[0-9]{2}@v[1-9][0-9]*")

EXIT_CODES = {"ok": 0, "FAIL": 1, "REVIEW": 2, "BLOCKED": 3}
STAGES = ("plate", "bundle", "v2v", "qa", "fix", "handoff")
FALLBACK_STAGES = ("i2v", "measure_fix")   # explicit opt-in stages only: never part of --stage all
AUTO = "auto"          # no explicit cap: none after a user-approved credit estimate, else the legacy 100
Runner = Callable[[list], tuple]


@dataclass
class Runners:
    run: Runner


def preflight(*, which=shutil.which, find_spec=importlib.util.find_spec, plateforge=None, threejs=None, host=None) -> list[dict]:
    """A plate renderer is required, not a specific one: BoneDry (default) or the Three.js fallback."""
    items = []
    for tool in ("ffmpeg", "ffprobe"):
        items.append({"item": tool, "status": "ok" if which(tool) else "missing", "detail": ""})
    items.extend(hosts.get_adapter(host).preflight_items(which))
    if plateforge is None:
        try:
            plateforge = bool(plate_mod.find_plateforge())
        except plate_mod.PlateRenderUnavailable:
            plateforge = False
    if threejs is None:
        threejs = plate_mod.threejs_status()
    three_ok = all(threejs.values())
    items.append({"item": "plateforge", "status": "ok" if plateforge else ("optional" if three_ok else "missing"),
                  "detail": "BoneDry plate engine (default)" if plateforge else "not built: scripts/previs_v2v/build_plateforge.sh"})
    items.append({"item": "threejs", "status": "ok" if three_ok else ("optional" if plateforge else "missing"),
                  "detail": "plate fallback + web viewer" if three_ok else
                  "missing " + ", ".join(k for k, ok in threejs.items() if not ok) + " (node, `npm ci` in scripts/previs_v2v/threejs, Chrome)"})
    items.append({"item": "opencv", "status": "ok" if find_spec("cv2") else "missing", "detail": "cv2 (camera match)"})
    items.append({"item": "blender", "status": "ok" if which("blender") else "optional", "detail": "Blender 5.x headless plate + FBX/BVH/GLB (optional)"})
    items.append({"item": "colab", "status": "ok" if which("colab") else "optional", "detail": "remote render (optional)"})
    return items


def strip_audio(src: Path, dst: Path, *, runner: Runner) -> Path:
    rc, _, err = runner(["ffmpeg", "-y", "-i", str(src), "-an", "-c:v", "copy", str(dst)])
    if rc != 0:
        raise RuntimeError(f"ffmpeg strip failed: {err.strip()[-200:]}")
    return Path(dst)


@contextlib.contextmanager
def cut_lock(cd: Path):
    """Exclusive non-blocking lock per cut directory: two runs on one cut would race on the same files."""
    cd = Path(cd)
    cd.mkdir(parents=True, exist_ok=True)
    handle = (cd / ".lock").open("w")
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise CutBusy(str(cd)) from None
        yield
    finally:
        handle.close()


class CutBusy(RuntimeError):
    pass


def _result(stage, status, message="", **extra):
    return {"stage": stage, "status": status, "blocked": extra.pop("blocked", None), "message": message,
            "manifest": extra.pop("manifest", None), "findings": extra.pop("findings", []), **extra}


def _json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _target(header: dict) -> plate_mod.PlateSpec:
    aw, ah = (int(x) for x in str(header.get("aspect", "16:9")).split(":"))
    w, h = (1280, round(1280 * ah / aw)) if aw >= ah else (round(1280 * aw / ah), 1280)
    return plate_mod.PlateSpec(fps=int(header.get("fps", 24)), frames=0, width=w, height=h)


def _measure_emotion_grammar(spec_path: Path, shot_id: str) -> dict | None:
    """DES-57 B1: shot에 intent가 있으면 기하 측정으로 감정 문법을 평가한다. 측정 불가·intent 없음은 None."""
    try:
        from previs_v2v import emotion_check  # noqa: PLC0415

        spec_data = json.loads(Path(spec_path).read_text(encoding="utf-8"))
        shots = spec_data.get("shots") or []
        shot = next((s for s in shots if s.get("id") == shot_id), shots[0] if shots else None)
        if not isinstance(shot, dict):
            return None
        intent = shot.get("intent")
        if not isinstance(intent, dict):
            return None
        if not (shot.get("camera") or {}).get("keyframes") or not spec_data.get("subjects"):
            return None
        return emotion_check.evaluate_spec(spec_data, shot, intent)
    except Exception:
        return None


def _stage_plate(ctx):
    cd, cut, run = ctx["cd"], ctx["cut"], ctx["run"]
    spec = ctx["board"] / "previs" / "specs" / f"{ctx['previs_ref']}.json"
    if not spec.is_file():
        return _result("plate", "FAIL", f"camera spec {ctx['previs_ref']} not found at {spec}")
    plate = cd / f"plate_{ctx['shot_id']}.mp4"
    meta_path = cd / "plate_meta.json"
    if plate.exists():  # resume: only accept a plate this pipeline rendered (PV03 provenance)
        recorded = _json(meta_path).get("plate_sha256") if meta_path.exists() else None
        if recorded != mf.sha256_file(plate):
            return _result("plate", "FAIL", f"{plate.name} was not rendered by this pipeline from a camera spec (PV03); "
                                            "delete it to re-render")
    else:
        try:
            extras = spec.with_name(f"{ctx['previs_ref']}.extras.json")
            extras = extras if extras.is_file() else None
            # DES-83: merge board mocap/model_3d columns into a temp extras file when not already declared
            board_row = next((r for r in (ctx.get("rows") or []) if (r.get("cut") or "").strip() == ctx["cut"]), {})
            b_mocap = (board_row.get("mocap") or "").strip()
            b_model = (board_row.get("model_3d") or "").strip()
            temp_extras: Path | None = None
            if (b_mocap or b_model) and not (extras and extras.is_file()):
                from previs_v2v import external_3d  # noqa: PLC0415
                merged: dict = {}
                spec_doc = _json(spec)
                s_id = ((spec_doc.get("subjects") or [{}])[0].get("id")) or "S1"
                if b_mocap:
                    mc_res = external_3d._resolve_optional_asset(b_mocap.split(";", 1)[0].strip(), ctx["project"])
                    if mc_res and mc_res.lower().endswith((".bvh", ".fbx", ".glb")):
                        merged.setdefault("mannequins", {})[s_id] = {"mocap": {"path": mc_res, "retarget": "auto"}}
                if b_model:
                    mdl_res = external_3d._resolve_optional_asset(b_model.split(";", 1)[0].strip(), ctx["project"])
                    if mdl_res and mdl_res.lower().endswith((".glb", ".gltf")):
                        merged.setdefault("glb_assets", {})[s_id] = mdl_res
                if merged:
                    temp_extras = cd / "_board_extras.json"
                    temp_extras.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    extras = temp_extras
            engine, fallback_reason = plate_mod.resolve_engine(ctx["plate_engine"], extras)
            ctx["plate_engine_used"], ctx["plate_engine_fallback"] = engine, fallback_reason
            try:
                plate_mod.render_plate(spec, cd, shot_id=ctx["shot_id"], runner=run, engine=engine, extras=extras)
            finally:
                if temp_extras and temp_extras.is_file():
                    temp_extras.unlink(missing_ok=True)
        except plate_mod.PlateRenderUnavailable as exc:
            return _result("plate", "BLOCKED", str(exc), blocked="user_action")
        except (plate_mod.PlateRenderError, ValueError) as exc:
            return _result("plate", "FAIL", str(exc))
        meta_path.write_text(json.dumps({"plate_sha256": mf.sha256_file(plate)}), encoding="utf-8")  # provenance
    target = _target(ctx["header"])
    findings = plate_mod.check_plate(plate, target, max_clip_s=ctx["max_clip_s"], runner=run)
    if findings:
        extra = {}
        if any(f["code"] == "PLT02" for f in findings):
            probed = plate_mod.probe_video(plate, runner=run)
            try:
                extra["split_plan"] = plate_mod.plan_segments(probed.frames, probed.fps, max_s=ctx["max_clip_s"])
            except ValueError:
                pass
        return _result("plate", "FAIL", "plate validation failed", findings=findings, **extra)
    probed = plate_mod.probe_video(plate, runner=run)
    prior = _json(meta_path) if meta_path.exists() else {}
    engine = ctx.get("plate_engine_used") or {"BONEDRY": "bonedry", "THREEJS": "threejs", "BLENDER": "blender"}.get(prior.get("engine"), "bonedry")
    engine_name = {"bonedry": "BONEDRY", "threejs": "THREEJS", "blender": "BLENDER"}[engine]
    version_line = "unknown"
    try:
        if engine == "bonedry":
            version_line = "plateforge sha256:" + mf.sha256_file(Path(plate_mod.find_plateforge()))[:16]  # PL01 provenance
        elif engine == "blender":
            rc_b, out_b, _ = run(["blender", "--version"])
            version_line = out_b.strip().splitlines()[0] if rc_b == 0 and out_b.strip() else "blender"
        else:
            version_line = plate_mod.threejs_provenance()
    except Exception:
        pass
    fallback = ctx.get("plate_engine_fallback") or prior.get("engine_fallback_reason")
    emotion_grammar = _measure_emotion_grammar(spec, ctx["shot_id"])
    meta_path.write_text(json.dumps({
        "plate_sha256": mf.sha256_file(plate), "engine": engine_name, "renderer": version_line,
        **({"engine_fallback_from": "BONEDRY", "engine_fallback_reason": fallback} if fallback else {}),
        "w": probed.width, "h": probed.height, "fps": probed.fps, "frames": probed.frames,
        **({"emotion_grammar": emotion_grammar} if emotion_grammar else {}),
        "render_host": "local", "spec": str(spec.relative_to(ctx["project"]))}), encoding="utf-8")
    return _result("plate", "ok")


def _stage_bundle(ctx):
    """DES-39: free, local. Select reference images, compile the prompt, write motion-bundle.json."""
    if ctx["legacy_no_refs"]:
        return _result("bundle", "ok", "legacy_no_refs: no bundle built, the plate goes up alone")
    caps = ctx["adapter"].capabilities(ctx["project"])
    res = bundle_mod.build_bundle(ctx["project"], ctx["cut"], previs_ref=ctx["previs_ref"], shot_id=ctx["shot_id"],
                                  slot_cap=caps.max_reference_images, slot_cap_source=f"{caps.host}:{caps.source}")
    if res["findings"]:
        return _result("bundle", "FAIL", "motion bundle has findings", findings=res["findings"])
    return _result("bundle", "ok", register_candidates=res["register_candidates"], motion=res["motion"], bundle=res["bundle"])


def _credit_cap(ctx, gate_on: bool):
    cap = ctx["max_credits"]
    if cap == AUTO:
        return None if gate_on else 100
    return cap


def _stage_v2v(ctx):
    cd, cut, run = ctx["cd"], ctx["cut"], ctx["run"]
    plate, meta_path = cd / f"plate_{ctx['shot_id']}.mp4", cd / "plate_meta.json"
    bundle_path = cd / bundle_mod.BUNDLE_NAME
    legacy = ctx["legacy_no_refs"]
    if not plate.exists() or not meta_path.exists():
        return _result("v2v", "FAIL", "plate stage has not completed")
    refs: list[Path] = []
    recorded_refs: list[dict] = []
    bundle_note = "legacy_no_refs"
    if legacy:
        prompt = ctx["prompt"] or ((cd / "v2v_prompt.txt").read_text(encoding="utf-8") if (cd / "v2v_prompt.txt").exists() else None)
        if not prompt:
            return _result("v2v", "FAIL", "v2v prompt missing (pass prompt or write v2v_prompt.txt)")
    else:
        if not bundle_path.is_file():
            return _result("v2v", "FAIL", "motion bundle missing: run --stage bundle first (DES-39); --legacy-no-refs sends the plate alone")
        if ctx["prompt"]:
            return _result("v2v", "FAIL", "the prompt comes from the motion bundle; remove --prompt or rebuild the bundle")
        findings = bundle_mod.check_bundle(ctx["project"], cut, check_plate_motion=True)
        if findings:
            return _result("v2v", "FAIL", "motion bundle no longer matches its inputs (bundle_changed)", findings=findings)
        data = _json(bundle_path)
        prompt = (cd / data["prompt"]["path"]).read_text(encoding="utf-8")
        refs = [ctx["project"] / r["path"] for r in data["refs"]]
        recorded_refs = [{k: r[k] for k in ("slot", "role", "asset", "sha256") if k in r} for r in data["refs"]]
        bundle_note = str(bundle_path.relative_to(ctx["project"]))
    from cp2 import credit_gate  # noqa: PLC0415  (single credit decision, DES-36 §8.3)
    gate_on = credit_gate.gate_enabled()
    if gate_on:
        approval = credit_gate.check(ctx["project"])
        if not approval["ok"]:
            return _result("v2v", "BLOCKED", approval["reason"], blocked="credit_approval")
    meta = _json(meta_path)
    aspect = str(ctx["header"].get("aspect", "16:9"))
    req = MotionTransferRequest(mode="video_edit", prompt=prompt, duration_s=meta["frames"] / meta["fps"], aspect=aspect,
                                motion_source=plate, reference_images=tuple(refs))
    return _generate(ctx, "v2v", req, gate_on, record={"refs": recorded_refs, "bundle": bundle_note})


def _generate(ctx, stage, req, gate_on, *, record):
    """Host-neutral submit: validate -> model -> spacing -> prepare -> submit -> record. Credit/consent are decided
    before this point (core), the adapter only executes (DES-60 §6.2)."""
    cd, cut, run, adapter = ctx["cd"], ctx["cut"], ctx["run"], ctx["adapter"]
    problems = adapter.validate(req, ctx["project"])
    if problems:
        return _result(stage, "FAIL", "; ".join(problems))
    try:
        model = adapter.resolve_model(run, req)
    except (NoModelError, ValueError) as exc:
        return _result(stage, "FAIL", f"model resolution failed: {exc}")
    cap = _credit_cap(ctx, gate_on)
    before = adapter.credits(run)
    marker = ctx["board"] / "previs" / ".last_submit.json"
    prev = _json(marker)["ts"] if marker.exists() else None
    gap = ctx["gap_s"] if ctx["gap_s"] is not None else adapter.capabilities(ctx["project"]).min_gap_s
    wait = 0.0 if prev is None else max(0.0, prev + gap - ctx["now"]())
    if wait > 0:
        ctx["sleeper"](wait)
    out_file = cd / f"v2v_{cut}.mp4"  # downstream QA/handoff keep one current-clip path; v2v_result records the mode
    call = adapter.prepare(req, model=model, max_credits=cap, out_file=out_file)
    res = adapter.submit(call, runner=run, sleeper=ctx["sleeper"])
    marker.write_text(json.dumps({"ts": ctx["now"]()}), encoding="utf-8")
    version = adapter.version(run)
    (cd / "v2v_result.json").write_text(json.dumps({
        "tool": call.tool, "host": adapter.host, "host_version": version, "host_record": adapter.record_extra(version),
        "model": model, "resolution": req.resolution, "aspect": req.aspect,
        "prompt_sha256": hashlib.sha256(req.prompt.encode("utf-8")).hexdigest(), **record,
        "call_sha256": call.envelope()["call_sha256"],
        "max_credits": cap, "credits_before": before,
        "credits_after": adapter.credits(run) if res.status == "ok" else None, "attempts": res.attempts,
        "status": res.status, "blocked": res.blocked,
        "error": {k: str(v)[:300] for k, v in (res.result.get("error") or {}).items() if k in ("title", "detail", "type")}}),
        encoding="utf-8")
    hint = adapter.recovery_hint(res)
    if res.status == "BLOCKED" and hint:
        return _result(stage, "BLOCKED", hint, blocked=res.blocked)
    if res.status == "BLOCKED":
        return _result(stage, "BLOCKED", f"{adapter.host} blocked: {res.blocked}", blocked=res.blocked)
    if res.status != "ok" or not out_file.exists():
        err = (res.result.get("error") or {})
        return _result(stage, "FAIL", f"{adapter.host} {'submission' if req.mode == 'video_edit' else 'i2v submission'} failed: {err.get('title') or err.get('type') or 'unknown'}")
    return _result(stage, "ok") if req.mode == "video_edit" else _result(stage, "ok", "previs_i2v fallback generated; camera trajectory is not fixed (accepted limitation)")


def _i2v_motion_prompt(v2v_prompt: str) -> str:
    """DES-39 §10: keep the M block (camera + subject motion), drop V2V-only reference/gray-proxy instructions."""
    head = v2v_prompt.split(" Image 1", 1)[0].strip()
    return (head + " Use the initial frame as the exact first frame and preserve its characters, place, composition and style. "
            "One continuous shot, no cuts, no on-screen text or logos, and no audio.").strip()


def _stage_i2v(ctx):
    """Execute the documented previs_i2v fallback: panel as initial frame, no --ref images (DES-39 §10)."""
    cd, cut, run = ctx["cd"], ctx["cut"], ctx["run"]
    if not ctx.get("fallback_reason"):
        return _result("i2v", "FAIL", "pass --fallback-reason: PV09 requires the reason for leaving previs_v2v")
    bundle_path = cd / bundle_mod.BUNDLE_NAME
    plate_meta = cd / "plate_meta.json"
    if not bundle_path.is_file() or not plate_meta.is_file():
        return _result("i2v", "FAIL", "bundle and plate stages must complete before the previs_i2v fallback")
    findings = bundle_mod.check_bundle(ctx["project"], cut)
    if findings:
        return _result("i2v", "FAIL", "motion bundle no longer matches its inputs (bundle_changed)", findings=findings)
    data = _json(bundle_path)
    panel = next((r for r in data.get("refs", []) if r.get("role") == "start_continuity"), None)
    if panel is None:
        return _result("i2v", "FAIL", "previs_i2v needs the shot's storyboard panel in the bundle as start_continuity")
    panel_path = ctx["project"] / panel["path"]
    if not panel_path.is_file():
        return _result("i2v", "FAIL", f"panel image missing: {panel['path']}")
    v2v_prompt = (cd / data["prompt"]["path"]).read_text(encoding="utf-8")
    prompt = _i2v_motion_prompt(v2v_prompt)
    (cd / "i2v_prompt.txt").write_text(prompt, encoding="utf-8")
    from cp2 import credit_gate  # noqa: PLC0415
    gate_on = credit_gate.gate_enabled()
    if gate_on:
        approval = credit_gate.check(ctx["project"])
        if not approval["ok"]:
            return _result("i2v", "BLOCKED", approval["reason"], blocked="credit_approval")
    meta = _json(plate_meta)
    aspect = str(ctx["header"].get("aspect", "16:9"))
    req = MotionTransferRequest(mode="i2v", prompt=prompt, duration_s=float(int(round(meta["frames"] / meta["fps"]))),
                                aspect=aspect, first_frame=panel_path)
    return _generate(ctx, "i2v", req, gate_on, record={
        "refs": [], "bundle": str(bundle_path.relative_to(ctx["project"])), "fallback_from": "previs_v2v",
        "fallback_reason": ctx["fallback_reason"], "camera_lock": "not_fixed"})


def _has_moving_subject(ctx) -> bool:
    """True when the cut's spec/extras move a subject (walk, pose keys, subject_tracks): DES-39 §4."""
    try:
        spec = _json(ctx["board"] / "previs" / "specs" / f"{ctx['previs_ref']}.json")
        shot = next((x for x in spec.get("shots", []) if x.get("id") == ctx["shot_id"]), (spec.get("shots") or [{}])[0])
        extras_path = ctx["board"] / "previs" / "specs" / f"{ctx['previs_ref']}.extras.json"
        extras = _json(extras_path) if extras_path.is_file() else None
        return bool(bundle_mod.classify_motion(shot, extras, fps=spec.get("fps") or ctx["header"].get("fps") or 24)["subject_motion"])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _stage_qa(ctx):
    cd, cut = ctx["cd"], ctx["cut"]
    plate, v2v = cd / f"plate_{ctx['shot_id']}.mp4", cd / f"v2v_{cut}.mp4"
    if not plate.exists() or not v2v.exists():
        return _result("qa", "FAIL", "plate or v2v output missing")
    try:
        from previs_v2v import camera_match
    except ImportError as exc:
        return _result("qa", "FAIL", f"opencv unavailable: {exc}")
    metrics = camera_match.compare(plate, v2v)
    moving = _has_moving_subject(ctx)
    na_reason = "parallax_declared" if ctx["parallax"] else ("moving_subject" if moving else None)
    # a moving subject breaks the global-motion metric (real run 2026-12-05: a plate copy passed, the right output did not)
    auto = camera_match.judge(metrics, parallax=bool(na_reason))
    compare_png = camera_match.side_by_side(plate, v2v, cd / "compare.png")
    evidence = ctx["visual_evidence"]
    evidence_ok = mf.evidence_ok(cd, evidence)
    verdict = ctx["visual_verdict"] if ctx["visual_verdict"] in ("PASS", "REVIEW", "FAIL") else "REVIEW"
    if verdict == "PASS" and not evidence_ok:
        verdict = "REVIEW"  # PV07: no PASS without an existing visual evidence file
    emotion = {}
    meta_path = cd / "plate_meta.json"
    if meta_path.exists():
        plate_meta = _json(meta_path)
        if plate_meta.get("emotion_grammar"):
            emotion["emotion_grammar"] = plate_meta["emotion_grammar"]  # DES-57 B2: 시각 QA가 의도를 보며 판정
    (cd / "camera_qa.json").write_text(json.dumps({
        "auto": auto, "auto_na_reason": na_reason, "auto_metrics": metrics, "visual_evidence": evidence if evidence_ok else None,
        "verdict": verdict, "adds_background": ctx["adds_background"], **emotion}), encoding="utf-8")
    if verdict == "PASS":
        return _result("qa", "ok", f"visual evidence: {evidence}")
    if verdict == "FAIL":
        return _result("qa", "FAIL", "visual QA failed; see fallback ladder (DES-35 §6.1)", compare=str(compare_png))
    return _result("qa", "REVIEW", f"open {compare_png}, then rerun with --visual-verdict and --visual-evidence",
                   compare=str(compare_png))


def _stage_fix(ctx):
    """DES-39 §9.4: measure the delivered clip's push-in and add the shortfall as a post zoom (free, exact)."""
    from previs_v2v import camera_fix  # noqa: PLC0415

    cd, cut = ctx["cd"], ctx["cut"]
    if not (cd / f"plate_{ctx['shot_id']}.mp4").exists() or not (cd / f"v2v_{cut}.mp4").exists():
        return _result("fix", "FAIL", "plate or v2v output missing")
    spec_path = ctx["board"] / "previs" / "specs" / f"{ctx['previs_ref']}.json"
    try:
        spec = _json(spec_path)
        shot = next((x for x in spec.get("shots", []) if x.get("id") == ctx["shot_id"]), (spec.get("shots") or [{}])[0])
        target = camera_fix.target_growth_from_spec(shot)
    except (OSError, ValueError, KeyError, TypeError):
        target = None
    if target is None:
        return _result("fix", "ok", "this cut's camera move is not a push-in or zoom: nothing to fix", plan=None)
    measured = camera_fix.measure(cd)
    explicit = ctx.get("measured_growth")
    plan = {**measured, **camera_fix.plan_fix(
        target_growth=target,
        measured_growth=explicit if explicit is not None else measured["clip_growth"],
        confidence=measured["confidence"], source="user" if explicit is not None else "auto"),
        "source": f"v2v_{cut}.mp4"}
    if plan["skipped"]:
        return _result("fix", "ok", f"no post fix: {plan['skipped']}", plan=plan)
    fixed = None
    if plan["scale"] > 1.0:
        meta = _json(cd / "plate_meta.json")
        try:
            fixed = camera_fix.apply_fix(cd, plan, run=ctx["run"], frames=int(meta.get("frames") or 0),
                                         width=int(meta.get("w") or 1280), height=int(meta.get("h") or 720),
                                         fps=int(meta.get("fps") or 24))
        except RuntimeError as exc:
            return _result("fix", "FAIL", str(exc), plan=plan)
        plan["fixed"] = fixed.name if fixed else None
    (cd / camera_fix.PlanName).write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    return _result("fix", "ok", f"post scale {plan['scale']}", plan=plan)


def camera_fix_plan_name() -> str:
    from previs_v2v import camera_fix  # noqa: PLC0415

    return camera_fix.PlanName


def _stage_handoff(ctx):
    cd, cut, run = ctx["cd"], ctx["cut"], ctx["run"]
    qa_path = cd / "camera_qa.json"
    if not qa_path.exists() or _json(qa_path).get("verdict") != "PASS":
        return _result("handoff", "FAIL", "camera QA has not passed")
    fixed = cd / f"v2v_{cut}.fixed.mp4"
    v2v, plate = (fixed if fixed.exists() else cd / f"v2v_{cut}.mp4"), cd / f"plate_{ctx['shot_id']}.mp4"
    final = strip_audio(v2v, cd / f"v2v_{cut}.final.mp4", runner=run)
    meta, rec = _json(cd / "plate_meta.json"), _json(cd / "v2v_result.json")
    spec_rel = meta.pop("spec", None) or f"04_board/previs/specs/{ctx['previs_ref']}.json"
    spec = ctx["project"] / spec_rel
    v2v_info = {k: rec[k] for k in ("tool", "model", "resolution", "aspect", "prompt_sha256", "refs",
                                    "max_credits", "credits_before", "credits_after", "attempts") if k in rec}
    for key in ("host", "host_version", "call_sha256"):
        if key in rec:
            v2v_info[key] = rec[key]
    v2v_info.update(rec.get("host_record") or {})
    fix_plan = cd / camera_fix_plan_name()
    for key in ("fallback_reason", "camera_lock"):
        if key in rec:
            v2v_info[key] = rec[key]
    if fix_plan.is_file():
        v2v_info["post_camera_fix"] = {k: _json(fix_plan).get(k) for k in ("scale", "target_growth", "measured_growth", "clamped")}
    v2v_info["output"] = {"path": final}
    limits = [f"scope: {meta['frames'] / meta['fps']:.0f}s single shot"]
    if rec.get("fallback_from") == "previs_v2v":
        limits.append("previs_i2v fallback: the camera trajectory is not fixed; use the clip only after visual QA accepts the drift risk")
    manifest = mf.build_manifest(
        cut=cut, previs_ref=ctx["previs_ref"], spec_path=spec, plate_path=plate, plate_meta=meta, v2v=v2v_info,
        camera_qa=_json(qa_path), audio_stripped=True, base=cd,
        fallback_from=rec.get("fallback_from"), limits=limits)
    findings = mf.validate_manifest(manifest, base=cd)
    if findings:
        return _result("handoff", "FAIL", "manifest validation failed", findings=findings)
    out = cd / "previs-v2v-manifest.json"
    out.write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    return _result("handoff", "ok", manifest=str(out.relative_to(ctx["project"])))


def _stage_measure_fix(ctx):
    """Read-only camera shortfall measurement & plan writer (no FFmpeg zoompan render, DES-87)."""
    from previs_v2v import camera_fix  # noqa: PLC0415

    cd, cut = ctx["cd"], ctx["cut"]
    if not (cd / f"plate_{ctx['shot_id']}.mp4").exists() or not (cd / f"v2v_{cut}.mp4").exists():
        return _result("measure_fix", "FAIL", "plate or v2v output missing")
    spec_path = ctx["board"] / "previs" / "specs" / f"{ctx['previs_ref']}.json"
    try:
        spec = _json(spec_path)
        shot = next((x for x in spec.get("shots", []) if x.get("id") == ctx["shot_id"]), (spec.get("shots") or [{}])[0])
        target = camera_fix.target_growth_from_spec(shot)
    except (OSError, ValueError, KeyError, TypeError):
        target = None
    if target is None:
        return _result("measure_fix", "ok", "this cut's camera move is not a push-in or zoom: nothing to fix", plan=None)
    measured = camera_fix.measure(cd)
    explicit = ctx.get("measured_growth")
    plan = {**measured, **camera_fix.plan_fix(
        target_growth=target,
        measured_growth=explicit if explicit is not None else measured["clip_growth"],
        confidence=measured["confidence"], source="user" if explicit is not None else "auto"),
        "source": f"v2v_{cut}.mp4"}
    (cd / camera_fix.PlanName).write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    return _result("measure_fix", "ok", f"measured post scale {plan['scale']} (read-only)", plan=plan)


_RUNNERS = {"plate": _stage_plate, "bundle": _stage_bundle, "v2v": _stage_v2v, "qa": _stage_qa, "fix": _stage_fix,
            "handoff": _stage_handoff, "i2v": _stage_i2v, "measure_fix": _stage_measure_fix}


def run_cut(project: Path, cut: str, *, stage: str, runners: Runners, now: Callable[[], float] = time.time,
            sleeper: Callable[[float], None] = time.sleep, prompt: str | None = None,
            visual_evidence: str | None = None, visual_verdict: str | None = None, parallax: bool = False,
            adds_background: bool | None = None, max_credits: int | str | None = AUTO, gap_s: int | None = None,
            max_clip_s: float = 15, host: str | None = None, adapter=None, shot_id: str | None = None, legacy_no_refs: bool = False,
            measured_growth: float | None = None, fallback_reason: str | None = None,
            plate_engine: str = "auto") -> dict:
    project = Path(project)
    board = project / "04_board"
    for label, value in (("cut", cut), ("shot_id", shot_id or cut)):
        if not _SAFE_ID.fullmatch(value or ""):
            return _result(stage, "FAIL", f"invalid {label} id {value!r}: use letters, digits, . _ - (no path separators)")
    if stage != "all" and stage not in _RUNNERS:
        return _result(stage, "FAIL", f"unknown stage {stage!r}; expected one of {STAGES + FALLBACK_STAGES + ('all',)}")
    try:
        rows = [r for r in csv.DictReader((board / "index.csv").open(encoding="utf-8")) if r.get("cut") == cut]
        header = _json(board / "index-header.json")
    except (OSError, json.JSONDecodeError) as exc:
        name = getattr(exc, "filename", None)
        return _result(stage, "FAIL", f"cannot read project board ({Path(name).name if name else 'index-header.json'}): {exc}")
    if not rows or (rows[0].get("render_mode") or "").strip() != "previs_v2v":
        return _result(stage, "FAIL", f"{cut} is not a previs_v2v cut in index.csv")
    ref = (rows[0].get("previs_ref") or "").strip()
    if not _PREVIS_REF.fullmatch(ref):
        return _result(stage, "FAIL", f"invalid previs_ref {ref!r} in index.csv (expected CAM-nn@vN)")
    cd = board / "previs" / cut
    cd.mkdir(parents=True, exist_ok=True)
    try:
        adapter = adapter or hosts.get_adapter(host or header.get("previs_host"))
    except UnsupportedHost as exc:
        return _result(stage, "FAIL", str(exc))
    ctx = dict(adapter=adapter, project=project, board=board, cd=cd, cut=cut, shot_id=shot_id or cut, run=runners.run, now=now,
               sleeper=sleeper, prompt=prompt, visual_evidence=visual_evidence, visual_verdict=visual_verdict,
               parallax=parallax, adds_background=adds_background, max_credits=max_credits, gap_s=gap_s,
               max_clip_s=max_clip_s, legacy_no_refs=legacy_no_refs, measured_growth=measured_growth, fallback_reason=fallback_reason, previs_ref=(rows[0].get("previs_ref") or "").strip(),
               plate_engine=plate_engine, header=header, rows=rows)
    try:
        with cut_lock(cd):
            return _run_stages(ctx, stage)
    except CutBusy:
        return _result(stage, "BLOCKED", f"another run is using {cut}; wait for it to finish", blocked="lock")


def _run_stages(ctx, stage):
    for name in (STAGES if stage == "all" else (stage,)):
        try:
            result = _RUNNERS[name](ctx)
        except FileNotFoundError as exc:
            tool = getattr(exc, "filename", None) or (exc.args[0] if exc.args and isinstance(exc.args[0], str) else "")
            if tool and "/" not in tool:
                return _result(name, "BLOCKED", f"required tool not found: {tool}", blocked="missing_tool")
            return _result(name, "FAIL", f"{name}: file not found: {exc}")
        except Exception as exc:  # noqa: BLE001 - external tools/files fail in many ways; report, never crash
            return _result(name, "FAIL", f"{name}: {type(exc).__name__}: {exc}")
        if result["status"] != "ok":
            return result
    return result


def _default_run(cmd):
    return hosts.get_adapter(_HOST_ARG[0]).default_runner(cmd)


_HOST_ARG: list = [None]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path)
    ap.add_argument("--cut")
    ap.add_argument("--stage", choices=STAGES + FALLBACK_STAGES + ("all",), default="all")
    ap.add_argument("--prompt")
    ap.add_argument("--shot-id", help="spec shot id when it differs from the cut id")
    ap.add_argument("--visual-verdict", choices=("PASS", "REVIEW", "FAIL"))
    ap.add_argument("--visual-evidence")
    ap.add_argument("--parallax", action="store_true", help="orbit/crane (large parallax) or a camera that tracks a moving subject: the automatic metric is not applicable (auto_na)")
    ap.add_argument("--max-credits", type=int, default=None,
                    help="explicit host credit cap; default: no cap after a user-approved credit estimate (DES-36 8.3), 100 when the gate is off")
    ap.add_argument("--legacy-no-refs", action="store_true", help="send the plate alone without a motion bundle (DES-35 behaviour)")
    ap.add_argument("--measured-growth", type=float, help="your own measurement of the clip's growth for --stage fix (e.g. 0.09)")
    ap.add_argument("--fallback-reason", help="required for --stage i2v: why previs_v2v was abandoned (PV09)")
    ap.add_argument("--plate-engine", choices=("auto", "bonedry", "threejs", "blender"), default="auto",
                    help="plate renderer: auto = BoneDry (DES-46) or Blender when FBX/GLB assets are present (DES-82), "
                         "Three.js (DES-50) only when BoneDry is not installed and the cut has no M4 complex motion; "
                         "the fallback is recorded in plate_meta.json")
    ap.add_argument("--no-credit-cap", action="store_true",
                    help="explicit opt-in when the host cannot quote a price (cap cannot be enforced); recorded as max_credits=null")
    ap.add_argument("--host", help="execution host adapter (default: header previs_host, else the registry default)")
    ap.add_argument("--gap-s", type=int, default=None, help="seconds between paid submissions (default: the host's min gap)")
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    _HOST_ARG[0] = a.host
    if a.preflight:
        items = preflight(host=a.host)
        print(json.dumps(items, ensure_ascii=False, indent=1) if a.json else "\n".join(
            f"{i['item']:22s} {i['status']:9s} {i['detail']}" for i in items))
        return 0 if all(i["status"] != "missing" for i in items) else 1
    if not a.project or not a.cut:
        ap.error("--project and --cut are required")
    result = run_cut(a.project, a.cut, stage=a.stage, runners=Runners(run=_default_run), prompt=a.prompt,
                     visual_verdict=a.visual_verdict, visual_evidence=a.visual_evidence, parallax=a.parallax,
                     max_credits=None if a.no_credit_cap else (AUTO if a.max_credits is None else a.max_credits), gap_s=a.gap_s,
                     shot_id=a.shot_id, legacy_no_refs=a.legacy_no_refs, measured_growth=a.measured_growth, fallback_reason=a.fallback_reason,
                     plate_engine=a.plate_engine, host=a.host)
    print(json.dumps(result, ensure_ascii=False, indent=1) if a.json else f"{result['stage']}: {result['status']} {result['message']}")
    return EXIT_CODES[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
