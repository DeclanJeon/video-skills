"""Automatic previs planner (DES-60 §5): decide, from structured direction data only, which cuts need previs.

Deterministic and free: reads the board, CAM specs/extras and `previs-intent/1` files, writes
`04_board/previs/previs-plan-v1.json`. It proposes board patches; the director applies them
(`scripts/apply_previs_plan.py`). It never spends credits, uploads, accepts risk or edits the board itself.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import yaml  # noqa: E402

from previs_v2v import bundle as bundle_mod, hosts, plate as plate_mod  # noqa: E402
from previs_v2v.motion_transfer import MotionTransferRequest, UnsupportedHost  # noqa: E402

PLAN_NAME = "previs-plan-v1.json"
INTENT_DIR = "intent"
WEIGHTS = Path(__file__).resolve().parents[2] / "cinematographer" / "references" / "previs-planner-weights.yaml"
PREVIS_TIERS = ("studio_full", "hybrid_still_i2v")
VERDICTS = ("required", "recommended", "risk_review", "not_needed", "unsupported")
MOVES = ("static", "pan", "tilt", "zoom", "truck", "dolly", "track", "crane", "orbit")
MAX_CLIP_S = 15.0


def load_weights(path: Path = WEIGHTS) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ signals
def intent_path(project: Path, cut: str) -> Path:
    return Path(project) / "04_board" / "previs" / INTENT_DIR / f"{cut}.json"


def read_intent(project: Path, cut: str) -> dict | None:
    path = intent_path(project, cut)
    if not path.is_file():
        return None
    try:
        data = _json(path)
    except ValueError:
        return None
    return data if isinstance(data, dict) and data.get("format") == "previs-intent/1" else None


def classify_intent(intent: dict) -> dict:
    """Mirror of bundle.classify_motion for a cut that has no CAM spec yet (same M0-M4 meaning)."""
    camera = intent.get("camera") or {}
    move = camera.get("move") if camera.get("move") in MOVES else "static"
    subjects = [s for s in (intent.get("subjects") or []) if isinstance(s, dict) and (s.get("motion") or "none") not in ("", "none", "idle", "stand", "still")]
    complex_clips = [c for c in (intent.get("complex_motion_clips") or []) if c]
    risks = [r for r in (intent.get("risk") or []) if r in bundle_mod.RISK_TERMS]
    reasons: list[str] = []
    if complex_clips or intent.get("mocap"):
        cls = "M4"
        if complex_clips:
            reasons.append(f"complex motion clips: {', '.join(map(str, complex_clips))}")
        if intent.get("mocap"):
            reasons.append("mocap skeletal clip")
    elif risks or len(subjects) >= 3:
        cls = "M3"
        if risks:
            reasons.append(f"risk: {', '.join(risks)}")
        if len(subjects) >= 3:
            reasons.append(f"{len(subjects)} moving subjects (>= 3)")
    elif subjects:
        cls = "M2"
    elif move != "static":
        cls = "M1"
    else:
        cls = "M0"
    return {"class": cls, "camera_move": move, "subject_motion": bool(subjects), "moving_subjects": len(subjects),
            "reasons": reasons, "complex_subjects": complex_clips}


_ORDER = {"M0": 0, "M1": 1, "M2": 2, "M3": 3, "M4": 4}      # same precedence classify_motion applies (M4 > M3 > M2 > M1)


def _escalate(spec: dict, intent: dict) -> dict:
    if _ORDER[intent["class"]] <= _ORDER[spec["class"]]:
        return spec
    return {**spec, "class": intent["class"], "subject_motion": spec["subject_motion"] or intent["subject_motion"],
            "moving_subjects": max(spec["moving_subjects"], intent["moving_subjects"]),
            "reasons": [*spec["reasons"], *intent["reasons"]], "complex_subjects": spec["complex_subjects"] or intent["complex_subjects"]}


def _spec_signal(project: Path, row: dict, header: dict, extra_risk: list | tuple = ()) -> dict | None:
    ref = (row.get("previs_ref") or "").strip()
    spec_path = Path(project) / "04_board" / "previs" / "specs" / f"{ref}.json"
    if not ref or not spec_path.is_file():
        return None
    try:
        spec = _json(spec_path)
        shot = next((s for s in spec.get("shots", []) if s.get("id") == row["cut"]), (spec.get("shots") or [{}])[0])
        extras_path = spec_path.with_name(f"{ref}.extras.json")
        risks = list(dict.fromkeys([*extra_risk, *(_bundle_input(project, row["cut"]).get("risk") or [])]))
        extras_doc = _json(extras_path) if extras_path.is_file() else {}
        board_mocap = (row.get("mocap") or "").strip()
        if board_mocap and not any(isinstance(c, dict) and c.get("mocap") for c in (extras_doc.get("mannequins") or {}).values()):
            from previs_v2v import external_3d  # noqa: PLC0415
            resolved_mc = external_3d._resolve_optional_asset(board_mocap.split(";", 1)[0].strip(), Path(project))
            if resolved_mc and resolved_mc.lower().endswith((".bvh", ".fbx", ".glb")):
                mq = dict(extras_doc.get("mannequins") or {})
                s_id = ((spec.get("subjects") or [{}])[0].get("id")) or "S1"
                mq.setdefault(s_id, {})["mocap"] = {"path": resolved_mc, "retarget": "auto"}
                extras_doc = {**extras_doc, "mannequins": mq}
        info = bundle_mod.classify_motion(shot, extras_doc or None,
                                          fps=spec.get("fps") or header.get("fps") or 24, risk=risks)
    except (ValueError, KeyError, TypeError):
        return None
    return {"class": info["class"], "camera_move": info["camera_move"], "subject_motion": info["subject_motion"],
            "moving_subjects": len(info["moving_subjects"]), "reasons": info["reasons"],
            "complex_subjects": info["complex_subjects"], "magnitude": info["magnitude"]}


# ------------------------------------------------------------------ capability
def _facts_video_edit(project: Path, header: dict) -> dict | None:
    """Verified `mode_reference_caps.video_edit` from the project's model-facts file, else None (unverified)."""
    from cp2 import model_facts as mf_mod  # noqa: PLC0415

    ref = header.get("model_facts_ref")
    path = Path(project) / ref if isinstance(ref, str) else None
    if path is None or not path.is_file():
        model = header.get("target_model") or header.get("model")
        path = Path(project) / "model-facts" / f"{model}.json" if model else None
    if path is None or not path.is_file():
        return None
    try:
        fact = mf_mod.load(path).get("facts", mf_mod.load(path)).get("mode_reference_caps") or {}
        if mf_mod.effective_status(fact, 30) != "verified":
            return None
        return (fact.get("value") or {}).get("video_edit")
    except (ValueError, AttributeError, TypeError):
        return None


def capability_problems(project: Path, row: dict, header: dict, host: str | None) -> tuple[list[str], list[str]]:
    """-> (problems, alternative hosts). Uses the same adapter `validate` the pipeline uses (DRY)."""
    duration = float(row.get("t_end") or 0) - float(row.get("t_start") or 0)
    aspect = str(header.get("aspect", "16:9"))
    problems: list[str] = []
    try:
        adapter = hosts.get_adapter(host or header.get("previs_host"))
    except UnsupportedHost as exc:
        return [str(exc)], list(hosts.AVAILABLE)
    req = MotionTransferRequest(mode="video_edit", prompt="-", duration_s=duration, aspect=aspect, motion_source=Path("plate.mp4"),
                                reference_images=(Path("ref.png"),))
    problems += adapter.validate(req, project)
    if not (plate_mod.MIN_CLIP_S <= duration <= MAX_CLIP_S):
        problems.append(f"cut duration {duration:g}s is outside the {plate_mod.MIN_CLIP_S:g}-{MAX_CLIP_S:g}s plate range")
    facts = _facts_video_edit(project, header)
    if facts is not None and (facts.get("videos", 0) < 1):
        problems.append("verified model facts: video_edit accepts no motion-source video")
    alternatives = []
    if problems:
        for name in hosts.AVAILABLE:
            if name != adapter.host and not hosts.get_adapter(name).validate(req, project):
                alternatives.append(name)
    return problems, alternatives


# ------------------------------------------------------------------ scoring and verdict
def narrative_weight(signal: dict, intent: dict | None, weights: dict) -> tuple[float, dict]:
    parts: dict[str, float] = {}
    parts["camera_move"] = float(weights["camera_move"].get(signal["camera_move"], 0.0))
    mag = (intent or {}).get("camera", {}).get("magnitude")
    parts["magnitude"] = float(weights["magnitude"].get(mag, 0.0)) if mag else 0.0
    parts["subjects"] = min(float(weights["subject_motion_cap"]), signal["moving_subjects"] * float(weights["subject_motion_per_subject"]))
    parts["narrative_role"] = float(weights["narrative_role"].get((intent or {}).get("narrative_role"), 0.0))
    parts["reused_cam"] = float(weights["reused_cam"]) if (intent or {}).get("reused_cam") else 0.0
    return round(sum(parts.values()), 4), parts


def _bundle_input(project: Path, cut: str) -> dict:
    path = Path(project) / "04_board" / "previs" / cut / bundle_mod.INPUT_NAME
    try:
        data = _json(path) if path.is_file() else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _accepted_risk(project: Path, cut: str) -> str | None:
    return _bundle_input(project, cut).get("accepted_risk")


def _has_limb_or_prop_intent(project: Path, row: dict, intent: dict | None) -> bool:
    """DES-63 §2.2 exception guard: keep mannequin on M2 when explicit hand_prop or joint pose is requested."""
    if isinstance(intent, dict):
        for s in intent.get("subjects") or []:
            if isinstance(s, dict) and (s.get("hand_prop") or s.get("props") or s.get("pose")):
                return True
        if intent.get("hand_prop") or intent.get("pose"):
            return True
    ref = (row.get("previs_ref") or "").strip()
    if ref:
        extras_path = Path(project) / "04_board" / "previs" / "specs" / f"{ref}.extras.json"
        if extras_path.is_file():
            try:
                extras = _json(extras_path)
            except ValueError:
                extras = {}
            for cfg in (extras.get("mannequins") or {}).values():
                if isinstance(cfg, dict) and (cfg.get("props") or cfg.get("pose")):
                    return True
    return False


def recommend_standin_mode(project: Path, row: dict, signal: dict, intent: dict | None) -> tuple[str, str]:
    """DES-63 §3.1: select limbless pin/pill for M1-M2 camera cuts, keeping mannequin for M3-M4 or hand_prop/pose."""
    cls = signal.get("class")
    if cls in ("M3", "M4"):
        return "mannequin", f"{cls} requires articulated mannequin"
    subject_kind = ((intent or {}).get("subject_kind") or "").strip().lower()
    if subject_kind in ("product", "object", "prop"):
        return "pill", f"{cls} product/object cut uses limbless striped pill"
    if subject_kind in ("empty", "environment", "landscape") or (cls == "M1" and int(signal.get("moving_subjects") or 0) == 0 and not (row.get("characters_visible") or "").strip()):
        return "empty_set", f"{cls} subjectless camera cut uses empty_set"
    if _has_limb_or_prop_intent(project, row, intent):
        return "mannequin", f"{cls} cut declares hand_prop/pose: keeping articulated mannequin (DES-63 exception guard)"
    return "pin", f"{cls} camera-led cut uses limbless striped pin to avoid body-motion leakage (DES-63)"


def plan_cut(project: Path, row: dict, header: dict, weights: dict, *, host: str | None = None) -> dict:
    cut = row["cut"].strip()
    tier = header.get("production_tier") or "studio_full"
    mode = (row.get("render_mode") or "").strip()
    out = {"cut": cut, "verdict": "not_needed", "motion_class": None, "signal_source": None, "reasons": [], "inputs": {},
           "board_patch": None, "requires": [], "approvals_needed": [], "risk": {"accepted_risk_required": False},
           "fallback": None, "already_applied": mode == "previs_v2v", "alternatives": [],
           "standin_mode": None, "delivery_mode": None, "warnings": []}

    def done(verdict: str, reason: str) -> dict:
        out["verdict"] = verdict
        out["reasons"].append(reason)
        return out

    if tier not in PREVIS_TIERS:
        return done("not_needed", f"production_tier {tier} does not use previs")
    if mode == "still_motion":
        return done("not_needed", "render_mode still_motion")
    intent = read_intent(project, cut)
    signal = _spec_signal(project, row, header, extra_risk=(intent or {}).get("risk") or [])
    source = "camera_spec" if signal else None
    if signal is not None and intent is not None:
        # a spec cannot carry risk tags or unplanned subject motion: the cinematographer's intent may only escalate
        merged = _escalate(signal, classify_intent(intent))
        if merged is not signal:
            signal, source = merged, "camera_spec+previs_intent"
    if signal is None and intent is not None:
        signal, source = classify_intent(intent), "previs_intent"
    out["signal_source"] = source
    if signal is None:
        out["signal_missing"] = True
        return done("not_needed", "no structured motion signal (no CAM spec and no previs-intent): the cinematographer must state the cut's camera/subject motion")
    out["motion_class"] = signal["class"]
    out["inputs"] = {"camera_move": signal["camera_move"], "moving_subjects": signal["moving_subjects"], "reasons": signal["reasons"],
                     "narrative_role": (intent or {}).get("narrative_role")}
    if signal["class"] == "M0":
        return done("not_needed", "M0: static camera and static subjects")
    standin_mode, standin_reason = recommend_standin_mode(project, row, signal, intent)
    out["standin_mode"] = standin_mode
    out["inputs"]["standin_reason"] = standin_reason
    problems, alternatives = capability_problems(project, row, header, host)
    if problems:
        out["alternatives"], out["fallback"] = alternatives, "i2v"
        out["delivery_mode"] = "sketch_sheet"
        out["warnings"].append({
            "code": "PV-SKETCH-DRIFT",
            "message": "video reference unsupported on selected host/model; sketch_sheet fallback carries 0.2-0.8s cut timing drift risk (DES-63 §3.3)",
        })
        out["reasons"].extend(problems)
        out["verdict"] = "unsupported"
        return out
    out["delivery_mode"] = "plate_video"
    ref = (row.get("previs_ref") or "").strip()
    spec_ready = signal is not None and source == "camera_spec"
    patch = {"render_mode": "previs_v2v"}
    if ref and spec_ready:
        patch["previs_ref"] = ref
    out["requires"] = [] if spec_ready else ["camera_spec"]
    out["approvals_needed"] = ["AP-VID"]
    if signal["class"] == "M4":
        out["board_patch"] = patch
        out["requires"] += ["bonedry_plate"]
        return done("required", "M4 complex motion: previs with BoneDry is mandatory (DES-46)")
    if signal["class"] == "M3":
        accepted = _accepted_risk(project, cut)
        if not accepted:
            out["fallback"] = "i2v"
            out["risk"] = {"accepted_risk_required": True, "risks": signal["reasons"]}
            return done("risk_review", "M3: director must record accepted_risk to keep previs, otherwise use i2v; never auto-applied")
        out["board_patch"] = patch
        out["risk"] = {"accepted_risk_required": False, "accepted_risk": accepted}
        return done("recommended", f"M3 with director-accepted risk: {accepted}")
    score, parts = narrative_weight(signal, intent, weights)
    out["inputs"]["narrative_weight"] = {"score": score, "threshold": weights["threshold"], "parts": parts}
    if score >= float(weights["threshold"]):
        out["board_patch"] = patch
        return done("recommended", f"{signal['class']} with narrative weight {score} >= {weights['threshold']}")
    out["fallback"] = "i2v"
    return done("not_needed", f"{signal['class']} but narrative weight {score} < {weights['threshold']}")


def plan_project(project: Path, *, host: str | None = None, weights: dict | None = None) -> dict:
    project = Path(project)
    board = project / "04_board"
    header = _json(board / "index-header.json")
    weights = weights or load_weights()
    with (board / "index.csv").open(newline="", encoding="utf-8-sig") as stream:
        rows = [r for r in csv.DictReader(stream) if (r.get("cut") or "").strip()]
    cuts = [plan_cut(project, r, header, weights, host=host) for r in rows]
    body = {"format": "previs-plan/1", "cuts": cuts, "weights_sha256": hashlib.sha256(json.dumps(weights, sort_keys=True).encode()).hexdigest()}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {**body, "plan_sha256": digest, "summary": {v: sum(1 for c in cuts if c["verdict"] == v) for v in VERDICTS}}


def write_plan(project: Path, plan: dict) -> Path:
    path = Path(project) / "04_board" / "previs" / PLAN_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Plan which cuts need previs (read-only except the plan file).")
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--host")
    ap.add_argument("--write", action="store_true", help=f"write 04_board/previs/{PLAN_NAME}")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    plan = plan_project(a.project, host=a.host)
    if a.write:
        write_plan(a.project, plan)
    print(json.dumps(plan, indent=1, ensure_ascii=False) if a.json else "\n".join(
        f"{c['cut']:12s} {c['verdict']:12s} {c['motion_class'] or '-':3s} {c['reasons'][-1] if c['reasons'] else ''}" for c in plan["cuts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
