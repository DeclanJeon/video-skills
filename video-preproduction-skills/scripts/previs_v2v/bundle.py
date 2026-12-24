"""Motion bundle (DES-39): static images say what is seen, the previs video says how it moves,
the prompt binds the two.

Deterministic and offline: classifies a cut's motion from its camera spec, selects the (<= 5)
reference images from the GEN's reference plan, compiles and lints the V2V prompt, and writes
``motion-bundle.json`` / ``v2v_prompt.txt``. Never calls a provider and never writes the ledger
(registration stays with the director, DES-01 single writer).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parents[1])
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from previs_v2v import extras_schema as _xs
from scene_previs_prompt import colour_key_from_spec  # noqa: E402
import math
import re
from pathlib import Path
from typing import Any

SLOT_CAP = 5            # conservative default image-slot cap; the execution host's capability overrides it (DES-60 §6)
IDENTITY_CAP = 3
BUNDLE_NAME = "motion-bundle.json"
INPUT_NAME = "bundle-input.json"
PROMPT_NAME = "v2v_prompt.txt"
RISK_TERMS = ("multi_occlusion", "fast_action", "hand_closeup")
IMAGE_ROLES = {"start_continuity": 1, "identity_ref": 2, "location_ref": 3, "set_ref": 3, "prop_state": 4,
               "costume_ref": 5, "style_ref": 5, "env_ref": 5}
STATIC_GAITS = {None, "", "idle", "none", "stand", "still"}
POS_EPS, ANGLE_EPS_DEG, LENS_EPS = 0.05, 15.0, 0.5

MOVE_WORD = {"static": "stays locked off", "pan": "pans", "tilt": "tilts", "dolly": "dollies", "truck": "trucks sideways",
             "orbit": "orbits around the subject", "crane": "cranes vertically", "track": "tracks with the subject",
             "zoom": "zooms"}
MOVE_CHECK = {"static": "locked off", "pan": "pans", "tilt": "tilts", "dolly": "dollies", "truck": "trucks",
              "orbit": "orbits", "crane": "cranes", "track": "tracks", "zoom": "zooms"}
ROLE_PHRASE = {
    "start_continuity": "the approved storyboard panel of this shot",
    "identity_ref": "the identity reference",
    "location_ref": "the location reference",
    "set_ref": "the set reference",
    "prop_state": "the prop reference",
    "costume_ref": "the costume reference",
    "style_ref": "the style reference",
    "env_ref": "the environment reference",
}
ROLE_USE = {
    "start_continuity": "composition, starting state and overall look",
    "identity_ref": "identity and face",
    "location_ref": "the look of the place",
    "set_ref": "the look of the set",
    "prop_state": "the look of the prop",
    "costume_ref": "the costume",
    "style_ref": "the visual style",
    "env_ref": "time of day and weather",
}
_MATRIX_PATH = Path(_SCRIPTS_DIR).parent / "cinematographer" / "references" / "shot-grammar-matrix.yaml"


SIZE_PHRASES = {
    "ECU": "Extreme close-up (ECU, macro detail filling frame)",
    "CU": "Close-up (CU, face filling frame)",
    "MCU": "Tight medium close-up (MCU, chest up)",
    "MS": "Medium shot (MS, waist up)",
    "MLS": "Medium long shot (MLS, knees up)",
    "MFS": "Medium full shot (MFS, knees up)",
    "FS": "Full shot (FS, head to toe)",
    "WS": "Wide shot (WS, subject small in the full environment)",
    "EWS": "Extreme wide shot (EWS, vast environment dwarfing the subject)",
    "ELS": "Extreme long shot (ELS, vast environment dwarfing the subject)",
    "OTS": "Over-the-shoulder shot (OTS, chest up over the foreground shoulder)",
}
_SIZE_TOKEN = re.compile(r"^[^(]+\((ECU|CU|MCU|MS|MLS|MFS|FS|WS|EWS|ELS|OTS)[^)]*\)\s*,?\s*")


def adapt_lead_size(lead: str, target_size: str | None) -> str:
    """리드 선두의 샷 사이즈 문구를 컷의 target_size로 각색한다 (DES-57 후속 2).

    매트릭스 리드는 규칙의 primary 사이즈로 쓰여 있다. 컷이 허용된 비-primary 사이즈를
    쓰면 문장과 기하가 어긋나므로 선두 문구만 교체한다. 나머지 문체(앵글·무빙·연출 지시)는 유지.
    """
    if not target_size or target_size not in SIZE_PHRASES:
        return lead
    m = _SIZE_TOKEN.match(lead.strip())
    if not m or m.group(1) == target_size:
        return lead
    return SIZE_PHRASES[target_size] + ", " + lead.strip()[m.end():]


def intent_prompt_lead(intent: dict | None) -> str | None:
    """DES-57 A4: shot intent의 sg_rule → 매트릭스 ai_prompt_prefix.

    없는 intent·알 수 없는 규칙·읽기 실패는 None(프롬프트를 바꾸지 않는다).
    target_size가 리드 선언 사이즈와 다르면 선두 문구를 컷의 사이즈로 각색한다.
    """
    if not isinstance(intent, dict):
        return None
    rule_id = intent.get("sg_rule")
    if not isinstance(rule_id, str) or not rule_id:
        return None
    try:
        import yaml  # noqa: PLC0415

        data = yaml.safe_load(Path(_MATRIX_PATH).read_text(encoding="utf-8"))
        rule = next((r for r in (data.get("rules") or []) if r.get("rule_id") == rule_id), None)
        if rule is None:
            return None
        lead = rule.get("ai_prompt_prefix")
        if not (isinstance(lead, str) and lead.strip()):
            return None
        return adapt_lead_size(lead, intent.get("target_size"))
    except Exception:
        return None


INVARIANTS = (
    "Keep the source video's camera motion, framing, subject positions, facing directions and timing exactly. "
    "The source video is a gray proxy: do not reproduce its gray color, checker floor or box shapes; "
    "replace them with the looks of the reference images. "
    "Do not add people or objects. Keep it one continuous shot with no cuts. "
    "No on-screen text or logos, and no audio."
)
AUDIO_WORDS = re.compile(r"\b(bgm|soundtrack|background music|ost|musical score|piano|orchestra)\b", re.I)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def _json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _gait_moves(gait) -> bool:
    """`gait` is a bool in real sidecars (`true` = walking) or a name; idle-like names and false mean no motion."""
    if isinstance(gait, bool):
        return gait
    if isinstance(gait, dict):
        return True  # parameterized gait config implies walking
    return gait not in STATIC_GAITS


def _pose_moves(pose) -> bool:
    """`pose` = {joint: [{"frame","deg"}...]} (DES-35 §9.5): moving when any joint's key angles differ."""
    if not isinstance(pose, dict):
        return False
    for keys in pose.values():
        degs = {k.get("deg") for k in keys or [] if isinstance(k, dict)}
        if len(degs) >= 2:
            return True
    return False


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _norm(v):
    return math.sqrt(sum(x * x for x in v))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


# ------------------------------------------------------------------ motion classification (§4)
def _pct(ratio: float) -> str:
    grow = (ratio - 1.0) * 100.0
    return f"about {abs(grow):.0f}% {'larger' if grow >= 0 else 'smaller'}"


def _magnitude(move: str, first: dict, last: dict, camera: dict) -> dict | None:
    """How big the move is, from the spec (a real run showed 'dollies' alone gave 3-9% growth instead of 30%)."""
    if move == "static":
        return None
    p0, p1 = first.get("position", [0, 0, 0]), last.get("position", [0, 0, 0])
    t0 = first.get("target", [0, 0, 0])
    t1 = last.get("target", t0)
    dp = _norm(_sub(p1, p0))
    if move == "dolly":
        d0, d1 = _norm(_sub(t0, p0)), _norm(_sub(t1, p1))
        ratio = d0 / d1 if d1 else 1.0
        return {"kind": move, "from_m": d0, "to_m": d1, "scale_pct": (ratio - 1.0) * 100.0,
                "text": f"from {d0:.1f} m to {d1:.1f} m from the aim point, so things at the aim point look {_pct(ratio)} by the end"}
    if move in ("pan", "tilt"):
        v0, v1 = _sub(t0, p0), _sub(t1, p1)
        if move == "pan":
            deg = math.degrees(math.atan2(v1[1], v1[0]) - math.atan2(v0[1], v0[0]))
        else:
            deg = math.degrees(math.atan2(v1[2], math.hypot(v1[0], v1[1])) - math.atan2(v0[2], math.hypot(v0[0], v0[1])))
        deg = (deg + 180) % 360 - 180
        return {"kind": move, "degrees": abs(deg), "text": f"turning about {abs(deg):.0f} degrees in total"}
    if move == "orbit":
        r0, r1 = _sub(p0, t0), _sub(p1, t0)
        swing = abs(math.degrees(math.atan2(r1[1], r1[0]) - math.atan2(r0[1], r0[0])))
        swing = min(swing, 360 - swing)
        return {"kind": move, "degrees": swing, "text": f"swinging about {swing:.0f} degrees around the aim point"}
    if move == "crane":
        dz = p1[2] - p0[2]
        return {"kind": move, "meters": abs(dz), "text": f"{'up' if dz > 0 else 'down'} by {abs(dz):.1f} m"}
    if move in ("truck", "track"):
        return {"kind": move, "meters": dp, "text": f"moving about {dp:.1f} m sideways" if move == "truck" else f"moving about {dp:.1f} m along with the subject"}
    if move == "zoom":
        l0, l1 = first.get("lens_mm", camera.get("lens_mm", 35)), last.get("lens_mm", camera.get("lens_mm", 35))
        ratio = l1 / l0 if l0 else 1.0
        return {"kind": move, "lens_from": l0, "lens_to": l1, "scale_pct": (ratio - 1.0) * 100.0,
                "text": f"from {l0:g} mm to {l1:g} mm, so things look {_pct(ratio)} by the end"}
    return None

def classify_motion(shot: dict, extras: dict | None, *, fps: float, risk: list[str] | tuple[str, ...] = (),
                    accepted_risk: str | None = None) -> dict:
    camera = shot.get("camera") or {}
    kfs = sorted(camera.get("keyframes") or [], key=lambda k: k.get("frame", 0))
    duration_s = round(float(shot.get("duration_frames", 0)) / float(fps), 4) if fps else 0.0
    move = "static"
    first = last = None
    if len(kfs) >= 2:
        first, last = kfs[0], kfs[-1]
        p0, p1 = first.get("position", [0, 0, 0]), last.get("position", [0, 0, 0])
        t0 = first.get("target", [0, 0, 0])
        t1 = last.get("target", t0)
        l0 = first.get("lens_mm", camera.get("lens_mm", 35))
        l1 = last.get("lens_mm", camera.get("lens_mm", 35))
        dpos, dtar = _norm(_sub(p1, p0)), _norm(_sub(t1, t0))
        if dpos <= POS_EPS and dtar <= POS_EPS:
            move = "zoom" if abs(l1 - l0) > LENS_EPS else "static"
        elif dpos <= POS_EPS:
            dt = _sub(t1, t0)
            move = "tilt" if abs(dt[2]) > math.hypot(dt[0], dt[1]) else "pan"
        elif dtar <= POS_EPS:
            d = _sub(p1, p0)
            r0, r1 = _sub(p0, t0), _sub(p1, t0)
            h0, h1 = math.hypot(r0[0], r0[1]), math.hypot(r1[0], r1[1])
            swing = abs(math.degrees(math.atan2(r1[1], r1[0]) - math.atan2(r0[1], r0[0])))
            swing = min(swing, 360 - swing)
            if abs(d[2]) > math.hypot(d[0], d[1]):
                move = "crane"
            elif h0 > 0 and abs(h1 - h0) < 0.15 * max(h0, h1, 1e-9) and swing > ANGLE_EPS_DEG:
                move = "orbit"
            else:
                view = _sub(t0, p0)
                n = _norm(view) or 1.0
                forward = _dot(d, [x / n for x in view])
                lateral = math.sqrt(max(_norm(d) ** 2 - forward ** 2, 0.0))
                move = "dolly" if abs(forward) >= lateral else "truck"
        else:
            dp, dt = _sub(p1, p0), _sub(t1, t0)
            parallel = _norm(_sub(dp, dt)) <= 0.25 * max(_norm(dp), 1e-9)       # camera and aim shift together
            view = _sub(t0, p0)
            n = _norm(view) or 1.0
            forward = _dot(dp, [x / n for x in view])
            lateral = math.sqrt(max(_norm(dp) ** 2 - forward ** 2, 0.0))
            move = "truck" if parallel and lateral > abs(forward) else "track"
    walkers = [k for k, v in ((extras or {}).get("mannequins") or {}).items()
               if isinstance(v, dict) and (_gait_moves(v.get("gait")) or _pose_moves(v.get("pose"))
                                           or isinstance(v.get("motion_clip"), dict))]  # v2 clips always move (PL04: even idle sways)
    for track in shot.get("subject_tracks") or []:                       # the spec's own subject paths count too
        pts = sorted(track.get("keyframes") or [], key=lambda k: k.get("frame", 0))
        if len(pts) >= 2 and _norm(_sub(pts[-1].get("position", [0, 0, 0]), pts[0].get("position", [0, 0, 0]))) > POS_EPS:
            if track.get("subject_id") not in walkers:
                walkers.append(track.get("subject_id"))
    complex_subjects = [k for k, v in ((extras or {}).get("mannequins") or {}).items() if _xs.is_complex_motion(v)]
    risks = [r for r in risk if r in RISK_TERMS]
    reasons: list[str] = []
    if complex_subjects:
        cls = "M4"
        reasons.append(f"complex motion clips on {', '.join(complex_subjects)} (DES-46; visual QA only)")
    elif risks or len(walkers) >= 3:
        cls = "M3"
        if risks:
            reasons.append(f"risk: {', '.join(risks)} (DES-35 §9 unverified area)")
        if len(walkers) >= 3:
            reasons.append(f"{len(walkers)} moving subjects (>= 3)")
    elif walkers:
        cls = "M2"
    elif move != "static":
        cls = "M1"
    else:
        cls = "M0"
    if cls in ("M1", "M2", "M4"):
        mode = "previs_v2v"
    elif cls == "M3":
        mode = "previs_v2v" if accepted_risk else "i2v"
    else:
        mode = "i2v"
    magnitude = _magnitude(move, first, last, camera) if first is not None else None
    return {"class": cls, "camera_move": move, "magnitude": magnitude, "parallax": move in ("orbit", "crane", "track"),
            "subject_motion": bool(walkers), "moving_subjects": walkers, "duration_s": duration_s,
            "complex_subjects": complex_subjects, "plate_engine_required": "bonedry" if complex_subjects else None,
            "recommended_mode": mode, "reasons": reasons}


def apply_gain(magnitude: dict | None, gain: float) -> dict | None:
    """Experiment knob (DES-39 9.3): state a larger push-in/zoom than the spec's. Only dolly and zoom, where the claim
    is a single growth percentage; the real distances/lenses are dropped from the text because they would contradict it."""
    if isinstance(gain, bool) or not isinstance(gain, (int, float)) or gain <= 0:
        raise ValueError("magnitude_gain must be a positive number")
    if magnitude is None or gain == 1:
        return magnitude
    if magnitude["kind"] not in ("dolly", "zoom"):
        raise ValueError(f"magnitude_gain is only supported for dolly and zoom, not {magnitude['kind']}")
    pct = magnitude["scale_pct"] * gain
    return {"kind": magnitude["kind"], "scale_pct": pct, "gain": gain,
            "text": f"so things at the aim point look about {abs(pct):.0f}% {'larger' if pct >= 0 else 'smaller'} by the end"}


# ------------------------------------------------------------------ reference selection (§5.1)
def select_refs(candidates: list[dict], cap: int = SLOT_CAP) -> tuple[list[dict], list[dict]]:
    """Return (slotted refs, dropped). Order: panel > identities (<=3, one per subject) > location/set > prop > rest."""
    pool = [dict(c, _i=i) for i, c in enumerate(candidates) if c.get("role") in IMAGE_ROLES]
    pool.sort(key=lambda c: (IMAGE_ROLES[c["role"]], c["_i"]))
    kept: list[dict] = []
    dropped: list[dict] = []
    seen_sha: set[str] = set()
    subjects: set[str] = set()
    panel_taken = False

    def drop(c: dict, reason: str) -> None:
        dropped.append({"asset": c["asset"], "role": c["role"], "reason": reason, "delivered_as": "text_anchor",
                        **({"text": c["text"]} if c.get("text") else {})})

    for c in pool:
        if c["sha256"] in seen_sha:
            drop(c, "duplicate_bytes")
            continue
        if c["role"] == "start_continuity":
            if panel_taken:
                drop(c, "duplicate_role")
                continue
            panel_taken = True
        elif c["role"] == "identity_ref":
            subject = c.get("subject") or c["asset"]
            if subject in subjects:
                drop(c, "subject_duplicate")
                continue
            if len(subjects) >= IDENTITY_CAP:
                drop(c, "identity_cap")
                continue
            subjects.add(subject)
        if len(kept) >= cap:
            drop(c, "slot_cap")
            continue
        seen_sha.add(c["sha256"])
        kept.append(c)
    refs = []
    for slot, c in enumerate(kept, 1):
        item = {k: v for k, v in c.items() if k != "_i" and v is not None}
        item["slot"] = slot
        refs.append(item)
    return refs, dropped


def gather_candidates(project: Path, refplan_path: Path, book) -> tuple[list[dict], list[dict]]:
    """Image candidates from the GEN's reference plan (DES-37): only `delivery: reference` elements."""
    plan = _json(refplan_path)
    out: list[dict] = []
    problems: list[dict] = []
    for el in plan.get("elements", []):
        if el.get("delivery") != "reference" or el.get("role") not in IMAGE_ROLES:
            continue
        asset = el.get("asset", "")
        rec = book.resolve(asset)
        if not rec or rec.get("status") != "current":
            problems.append({"code": "BN03", "message": f"{asset} is not a current registered asset"})
            continue
        file = Path(project) / rec["path"]
        if not file.is_file() or sha256_file(file) != rec["sha256"]:
            problems.append({"code": "BN03", "message": f"{asset} bytes differ from the ledger"})
            continue
        design = str(el.get("design", ""))
        subject = design.split("@", 1)[0] if re.match(r"^(CHR|WRD|LOC|SET|PRP)-", design) else None
        out.append({"role": el["role"], "asset": asset, "path": rec["path"], "sha256": rec["sha256"], "subject": subject,
                    "imports": el.get("imports", []), "excludes": el.get("excludes", [])})
    return out, problems


# ------------------------------------------------------------------ prompt compile and lint (§6)
def _seconds(value: float) -> str:
    return f"{value:g}"


def compile_prompt(*, motion: dict, subjects: list[dict], refs: list[dict], dropped: list[dict], appearance: str,
                   intent_lead: str | None = None, standin_mode: str | None = None,
                   medium_family: str | None = None, style_lock: str | None = None) -> str:
    move = motion["camera_move"]
    size = f", {motion['magnitude_text']}" if motion.get("magnitude_text") else ""
    lines = []
    if intent_lead:
        lines.append(intent_lead.strip().rstrip(".") + ".")
    lines.append(f"Follow the source video exactly: the camera {MOVE_WORD[move]} over {_seconds(motion['duration_s'])} seconds{size}.")
    for s in subjects:
        name = s["name"][:1].upper() + s["name"][1:]
        lines.append(f"{name} {s['action']}, facing {s['facing']}.")
    block_m = " ".join(lines)
    block_r = []
    for ref in refs:
        phrase = ROLE_PHRASE[ref["role"]]
        who = f" of {ref['subject']}" if ref.get("subject") else ""
        use = ", ".join(ref.get("imports") or []) or ROLE_USE[ref["role"]]
        sentence = f"Image {ref['slot']} is {phrase}{who}: use it for {use} only"
        if ref.get("excludes"):
            sentence += f"; do not take {', '.join(ref['excludes'])}"
        block_r.append(sentence + ".")
    anchors = [d["text"] for d in dropped if d.get("text")]
    appearance_text = " ".join(x for x in [appearance.strip().rstrip(".")] + [a.strip().rstrip(".") for a in anchors] if x)
    block_a = f"Appearance and light: {appearance_text}." if appearance_text else ""
    guard = build_realism_guard_block(standin_mode or "", medium_family=medium_family, style_lock=style_lock)
    # one line: the host-neutral safe form (some hosts' prompt boxes drop line breaks and refuse to submit when the box differs)
    return " ".join(b for b in [block_m, *block_r, block_a, guard, INVARIANTS] if b)


def lint_prompt(prompt: str, *, motion: dict, subjects: list[dict], refs: list[dict],
                prompt_chars_max: int | None = None) -> list[dict]:
    found: list[dict] = []

    def add(code: str, message: str) -> None:
        found.append({"code": code, "message": message})

    for ref in refs:
        if f"Image {ref['slot']}" not in prompt:
            add("BN-P01", f"slot {ref['slot']} ({ref['role']}) is not bound in the prompt")
    for s in subjects:
        if s["name"].lower() not in prompt.lower() or f"facing {s['facing']}" not in prompt:
            add("BN-P02", f"subject {s['id']} needs a stated facing direction (PV05)")
    if MOVE_CHECK[motion["camera_move"]] not in prompt:
        add("BN-P03", f"prompt does not state the spec's camera move ({motion['camera_move']})")
    if motion.get("magnitude_text") and motion["magnitude_text"] not in prompt:
        add("BN-P08", "the size of the camera move (from the spec) is not stated in the prompt")
    if "gray proxy" not in prompt:
        add("BN-P04", "the gray-proxy invariant is missing (the plate's look must not be reproduced)")
    leaks = [r["path"] for r in refs if r["path"] in prompt or Path(r["path"]).name in prompt]
    if leaks or re.search(r"[0-9a-f]{12,}", prompt):
        add("BN-P05", "image paths or hashes must not appear in the prompt")
    if AUDIO_WORDS.search(prompt):
        add("BN-P06", "music/BGM instructions are forbidden in generation prompts (DES-07)")
    if prompt_chars_max is not None and len(prompt) > prompt_chars_max:
        add("BN-P07", f"prompt is {len(prompt)} chars, over the verified limit {prompt_chars_max}")
    return found


# ------------------------------------------------------------------ build / check (§5, §9)
def _plate(cd: Path) -> tuple[Path | None, dict | None]:
    plates = sorted(cd.glob("plate_*.mp4"))
    meta = cd / "plate_meta.json"
    return (plates[0] if plates else None), (_json(meta) if meta.is_file() else None)


def build_bundle(project: Path, cut: str, *, previs_ref: str, shot_id: str | None = None,
                 prompt_chars_max: int | None = None, slot_cap: int | None = None, slot_cap_source: str = "default") -> dict:
    from cp2.ledger import Ledger  # noqa: PLC0415

    project = Path(project)
    board = project / "04_board"
    cd = board / "previs" / cut
    findings: list[dict] = []

    def add(code: str, message: str) -> None:
        findings.append({"code": code, "message": message})

    inp_path = cd / INPUT_NAME
    if not inp_path.is_file():
        add("BN01", f"{INPUT_NAME} is missing (the prompt engineer writes it, DES-39 §5.2)")
        return {"findings": findings, "register_candidates": []}
    inp = _json(inp_path)
    plate, meta = _plate(cd)
    if plate is None or meta is None or meta.get("plate_sha256") != sha256_file(plate):
        add("BN02", "plate is missing or was not rendered by this pipeline (run --stage plate)")
        return {"findings": findings, "register_candidates": []}
    header = _json(board / "index-header.json")
    spec = _json(board / "previs" / "specs" / f"{previs_ref}.json")
    colour_key, colour_errors = colour_key_from_spec(spec)
    for error in colour_errors:
        add("BN12", f"colour key: {error}")
    shot = next((s for s in spec.get("shots", []) if s.get("id") == (shot_id or cut)), (spec.get("shots") or [{}])[0])
    extras_path = board / "previs" / "specs" / f"{previs_ref}.extras.json"
    extras = _json(extras_path) if extras_path.is_file() else None
    fps = spec.get("fps") or header.get("fps") or 24
    motion = classify_motion(shot, extras, fps=fps, risk=inp.get("risk") or [], accepted_risk=inp.get("accepted_risk"))
    try:
        motion["magnitude"] = apply_gain(motion["magnitude"], inp.get("magnitude_gain", 1))
    except ValueError as exc:
        add("BN01", f"bundle-input magnitude_gain: {exc}")
        return {"findings": findings, "register_candidates": []}
    if motion["class"] == "M3" and not inp.get("accepted_risk"):
        add("BN08", "M3 cut (" + "; ".join(motion["reasons"]) + "): record accepted_risk to keep previs_v2v, else use i2v")
    if extras is not None:
        for err in _xs.validate_extras(extras):
            add("BN09", f"extras v2: {err}")
    if motion["class"] == "M4":
        eng_up = str(meta.get("engine") or "").upper()
        blender_ok = eng_up == "BLENDER" and _xs.has_skeletal_3d(extras)
        if eng_up != "BONEDRY" and not blender_ok:
            add("BN10", "M4 complex motion requires plate engine BONEDRY (or BLENDER for skeletal mocap/GLB; the Three.js stick mannequin cannot express these clips)")
    refplan = project / inp["refplan"]
    book = Ledger.load(project)
    candidates, problems = gather_candidates(project, refplan, book)
    findings.extend(problems)
    cap = SLOT_CAP if slot_cap is None else slot_cap
    refs, dropped = select_refs(candidates, cap)
    if not refs and not inp.get("no_refs_reason"):
        add("BN04", "no reference images selected: declare no_refs_reason or add reference elements to the plan")
    plate_rel = plate.relative_to(project).as_posix()
    motion_block = {**{k: motion[k] for k in ("class", "camera_move", "parallax", "duration_s")},
                    "magnitude_text": (motion["magnitude"] or {}).get("text"),
                    "magnitude_gain": (motion["magnitude"] or {}).get("gain"),
                    "plate": {"path": plate.name, "sha256": meta["plate_sha256"], "engine": meta.get("engine"),
                              "spec": previs_ref}}
    intent = shot.get("intent") if isinstance(shot.get("intent"), dict) else None
    intent_lead = intent_prompt_lead(intent)
    standin_mode = (inp.get("standin_mode") or (extras or {}).get("standin_mode") or meta.get("standin_mode") or "").strip() or None
    medium_family = (inp.get("medium_family") or "").strip() or None
    style_lock: str | None = (inp.get("style_lock") or "").strip() or None
    ld_path = project / "02_bible" / "LOOKDEV.json"
    if not medium_family and ld_path.is_file():
        try:
            ld = _json(ld_path)
            if isinstance(ld, dict) and ld.get("schema") == "anim3d-lookdev/1":
                medium_family = "anim_3d"
                style_lock = style_lock or str(ld.get("render_style_lock_en") or "").strip() or None
        except ValueError:
            pass
    a2d_path = project / "02_bible" / "ANIM2D_BIBLE.json"
    if not medium_family and a2d_path.is_file():
        try:
            a2d = _json(a2d_path)
            if isinstance(a2d, dict) and a2d.get("schema") == "anim2d-bible/1":
                medium_family = "anim_2d"
                style_lock = style_lock or str(a2d.get("render_style_lock_en") or "").strip() or None
        except ValueError:
            pass
    gpr_path = project / "00_brief" / "GPR.json"
    if not medium_family and gpr_path.is_file():
        try:
            gpr = _json(gpr_path)
            if isinstance(gpr, dict):
                mf_vals = ((gpr.get("axes") or {}).get("medium_family") or {}).get("values") or []
                if gpr.get("route") == "R-ANIM-3D" or "anim_3d" in mf_vals:
                    medium_family = "anim_3d"
                elif gpr.get("route") == "R-ANIM-2D" or "anim_2d" in mf_vals:
                    medium_family = "anim_2d"
        except ValueError:
            pass
    prompt = compile_prompt(motion=motion_block, subjects=inp.get("subjects") or [], refs=refs, dropped=dropped,
                            appearance=inp.get("appearance", ""), intent_lead=intent_lead, standin_mode=standin_mode,
                            medium_family=medium_family, style_lock=style_lock)
    findings.extend({"code": f["code"], "message": f["message"]} for f in
                    lint_prompt(prompt, motion=motion_block, subjects=inp.get("subjects") or [], refs=refs,
                                prompt_chars_max=prompt_chars_max))
    if findings:
        return {"findings": findings, "register_candidates": [], "motion": motion}
    (cd / PROMPT_NAME).write_text(prompt, encoding="utf-8")
    data = {"format": "motion-bundle/1", "cut": cut, "gen": inp.get("gen"), "mode": "previs_v2v", "motion": motion_block,
            "intent": intent,
            "panel_candidate": any(c["role"] == "start_continuity" for c in candidates),
            "refs": refs, "dropped": dropped,
            "prompt": {"path": PROMPT_NAME, "sha256": sha256_bytes(prompt.encode("utf-8")),
                       "compiled_from": [INPUT_NAME, f"{previs_ref}.json", Path(inp["refplan"]).name]},
            "slot_cap": cap, "slot_cap_source": slot_cap_source,
            "model": None, "no_refs_reason": inp.get("no_refs_reason"), "accepted_risk": inp.get("accepted_risk"),
            "findings": []}
    if colour_key:
        data["colour_key"] = colour_key
    (cd / BUNDLE_NAME).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    register = []
    artifact = f"REF-{cut}-plate"
    if book.status(artifact) == "missing":
        register.append({"artifact": artifact, "path": plate_rel})
    return {"findings": [], "register_candidates": register, "motion": motion, "bundle": f"04_board/previs/{cut}/{BUNDLE_NAME}"}


PIN_PILL_REALISM_GUARDS = (
    "Use the reference plate video strictly for camera path, framing, timing, and subject placement/facing.",
    "Rebuild every striped pin/pill stand-in and grey blockout shape into photorealistic subjects, real wardrobe, and natural physical architecture; never leave stripes, clay blocks, or white facing dots in the output.",
    "Take face identity, wardrobe, lighting, and atmosphere strictly from dedicated reference images and text descriptions.",
)
PIN_PILL_ANIM3D_GUARDS = (
    "Use the reference plate video strictly for camera path, framing, timing, and subject placement/facing.",
    "Rebuild every striped pin/pill stand-in and grey blockout shape into fully shaded 3D animated subjects, stylized 3D wardrobe, and coherent 3D environment geometry matching the lookdev style; never leave stripes, grey clay blocks, or white facing dots in the output.",
    "Take character model sheets, shader materials, three-point lighting rig, and palette strictly from dedicated reference images and lookdev style locks.",
)
PIN_PILL_ANIM2D_GUARDS = (
    "Use the reference plate video strictly for camera path, framing, timing, and subject placement/facing.",
    "Rebuild every striped pin/pill stand-in and grey blockout shape into hand-drawn 2D animated characters, clean ink linework, cel shading, and painted 2D backgrounds matching the 2D animation bible; never leave stripes, grey clay blocks, 3D shading, or white facing dots in the output.",
    "Take character sheets, linework weight, color chart, and palette strictly from dedicated reference images and 2D animation style locks.",
)


def check_plate_motion_bn11(plate_path: Path, *, camera_move: str = "dolly", min_mean_diff: float = 1.5, min_max_diff: float = 12.0) -> dict:
    """DES-63 §3.5 BN11: decode 3 frames via ffmpeg+Pillow and verify camera motion (plain-floor pin/pill safe)."""
    if camera_move == "static":
        return {"checked": False, "skipped_reason": "static camera", "max_mean_diff": None, "passed": True}
    if not plate_path.is_file():
        return {"checked": False, "skipped_reason": "plate missing", "max_mean_diff": None, "passed": False}
    import shutil  # noqa: PLC0415
    import subprocess  # noqa: PLC0415
    import tempfile  # noqa: PLC0415
    try:
        from PIL import Image, ImageChops  # noqa: PLC0415
    except ImportError:
        return {"checked": False, "skipped_reason": "Pillow unavailable", "max_mean_diff": None, "passed": True}
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return {"checked": False, "skipped_reason": "ffmpeg/ffprobe unavailable", "max_mean_diff": None, "passed": True}
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(plate_path)],
        capture_output=True, text=True, check=False,
    )
    try:
        dur = float((probe.stdout or "").strip())
    except ValueError:
        return {"checked": False, "skipped_reason": "unreadable duration", "max_mean_diff": None, "passed": True}
    if dur <= 0:
        return {"checked": False, "skipped_reason": "zero duration", "max_mean_diff": None, "passed": False}
    times = [0.3, dur / 2.0, max(0.0, dur - 0.3)] if dur >= 1.0 else [dur * 0.1, dur * 0.5, dur * 0.9]
    imgs = []
    with tempfile.TemporaryDirectory() as td:
        for i, t in enumerate(times):
            out_png = Path(td) / f"f{i}.png"
            r = subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(plate_path), "-frames:v", "1", str(out_png)],
                capture_output=True, text=True, check=False,
            )
            if r.returncode != 0 or not out_png.is_file():
                continue
            imgs.append(Image.open(out_png).convert("L").resize((160, 90)))
    if len(imgs) < 2:
        return {"checked": False, "skipped_reason": "frame decode failed", "max_mean_diff": None, "passed": True}
    mean_diffs = []
    peak_diffs = []
    for a, b in zip(imgs, imgs[1:]):
        diff = ImageChops.difference(a, b)
        px = list(diff.get_flattened_data()) if hasattr(diff, "get_flattened_data") else list(diff.getdata())
        mean_diffs.append(sum(px) / max(1, len(px)))
        peak_diffs.append(max(px) if px else 0)
    max_mean = max(mean_diffs)
    max_peak = max(peak_diffs)
    passed = (max_mean >= min_mean_diff) and (max_peak >= min_max_diff)
    return {
        "checked": True,
        "max_mean_diff": round(max_mean, 3),
        "max_peak_diff": int(max_peak),
        "threshold": min_mean_diff,
        "passed": passed,
    }


def build_realism_guard_block(standin_mode: str, *, medium_family: str | None = None, style_lock: str | None = None) -> str:
    """Return DES-63 §3.3 3-line stand-in guard block (DES-81: 3D-animated variant for anim_3d)."""
    if standin_mode not in ("pin", "pill"):
        return ""
    mf_low = (medium_family or "").strip().lower()
    if mf_low == "anim_3d":
        lines = list(PIN_PILL_ANIM3D_GUARDS)
        if style_lock and style_lock.strip():
            lines.append(f"Render style lock: {style_lock.strip().rstrip('.')}.")
        return "\n".join(lines)
    if mf_low == "anim_2d":
        lines = list(PIN_PILL_ANIM2D_GUARDS)
        if style_lock and style_lock.strip():
            lines.append(f"Render style lock: {style_lock.strip().rstrip('.')}.")
        return "\n".join(lines)
    return "\n".join(PIN_PILL_REALISM_GUARDS)


def check_bundle(project: Path, cut: str, *, prompt_chars_max: int | None = None, check_plate_motion: bool = False) -> list[dict]:
    """QA4 mechanical bundle checks BN01-BN12: re-read the files, trust nothing recorded about them."""
    from cp2.ledger import Ledger  # noqa: PLC0415

    project = Path(project)
    cd = project / "04_board" / "previs" / cut
    found: list[dict] = []

    def add(code: str, message: str) -> None:
        found.append({"code": code, "message": message})

    path = cd / BUNDLE_NAME
    if not path.is_file():
        add("BN01", f"{BUNDLE_NAME} is missing")
        return found
    try:
        data = _json(path)
    except ValueError:
        add("BN01", f"{BUNDLE_NAME} is not valid JSON")
        return found
    if data.get("format") != "motion-bundle/1" or not isinstance(data.get("refs"), list) or "motion" not in data:
        add("BN01", f"{BUNDLE_NAME} has an unknown format or missing fields")
        return found
    plate = cd / data["motion"]["plate"]["path"]
    meta = cd / "plate_meta.json"
    recorded = data["motion"]["plate"]["sha256"]
    if not plate.is_file() or sha256_file(plate) != recorded or not meta.is_file() or _json(meta).get("plate_sha256") != recorded:
        add("BN02", "plate bytes differ from the bundle or plate_meta.json (PV03)")
    book = Ledger.load(project)
    for ref in data["refs"]:
        rec = book.resolve(ref["asset"])
        file = project / ref["path"]
        if not rec or rec.get("status") != "current":
            add("BN03", f"{ref['asset']} is not a current registered asset")
        elif not file.is_file() or sha256_file(file) != rec["sha256"] or ref["sha256"] != rec["sha256"]:
            add("BN03", f"{ref['asset']} bytes differ from the ledger or the bundle")
    refs = data["refs"]
    cap = data.get("slot_cap", SLOT_CAP)
    if len(refs) > cap:
        add("BN04", f"{len(refs)} image slots exceed the cap {cap}")
    if not refs and not data.get("no_refs_reason"):
        add("BN04", "no reference images and no no_refs_reason")
    if len({r["sha256"] for r in refs}) != len(refs):
        add("BN04", "the same image bytes occupy two slots")
    plan_panel = bool(data.get("panel_candidate", True))
    roles = [r["role"] for r in refs]
    if refs and "start_continuity" not in roles and plan_panel:
        add("BN05", "the shot's storyboard panel (start_continuity) is not in the bundle")
    elif "start_continuity" in roles and refs[0]["role"] != "start_continuity":
        add("BN05", "the storyboard panel must occupy slot 1")
    for d in data.get("dropped", []):
        if not d.get("delivered_as"):
            add("BN06", f"{d.get('asset')} was dropped without a delivered_as (no silent drops)")
    prompt_path = cd / data["prompt"]["path"]
    if not prompt_path.is_file() or sha256_file(prompt_path) != data["prompt"]["sha256"]:
        add("BN07", "prompt bytes differ from the bundle")
    else:
        found.extend({"code": f["code"], "message": f["message"]} for f in lint_prompt(
            prompt_path.read_text(encoding="utf-8"), motion=data["motion"], subjects=_json(cd / INPUT_NAME).get("subjects", [])
            if (cd / INPUT_NAME).is_file() else [], refs=refs, prompt_chars_max=prompt_chars_max))
    if data["motion"].get("class") == "M3" and not data.get("accepted_risk"):
        add("BN08", "M3 cut without accepted_risk")
    if data["motion"].get("class") == "M4":
        eng_up = str(data["motion"].get("plate", {}).get("engine") or "").upper()
        if eng_up != "BONEDRY":
            extras_ok = False
            spec_ref = data["motion"].get("plate", {}).get("spec")
            if spec_ref:
                xp = project / "04_board" / "previs" / "specs" / f"{spec_ref}.extras.json"
                if xp.is_file():
                    try:
                        extras_ok = _xs.has_skeletal_3d(_json(xp))
                    except ValueError:
                        extras_ok = False
            if not (eng_up == "BLENDER" and extras_ok):
                add("BN10", "M4 bundle references a non-BONEDRY plate")
    if check_plate_motion or data.get("verify_plate_motion"):
        bn11 = check_plate_motion_bn11(plate, camera_move=str(data["motion"].get("camera_move") or "dolly"))
        if bn11.get("checked") and not bn11.get("passed"):
            add("BN11", f"plate has near-zero camera motion (max_mean_diff={bn11['max_mean_diff']} < {bn11['threshold']}): fix plate before paid submission")
    if "colour_key" in data:
        spec_ref = data["motion"].get("plate", {}).get("spec")
        spec_path = project / "04_board" / "previs" / "specs" / f"{spec_ref}.json" if spec_ref else None
        if not spec_path or not spec_path.is_file():
            add("BN12", "colour key spec is missing")
        else:
            try:
                current, colour_errors = colour_key_from_spec(_json(spec_path))
            except ValueError:
                current, colour_errors = [], ["spec is not valid JSON"]
            if colour_errors:
                add("BN12", "colour key: " + "; ".join(colour_errors))
            elif current != data.get("colour_key"):
                add("BN12", "persisted colour_key no longer matches the current spec colours")
    return found


def candidates_for_board(project: Path) -> list[dict]:
    """Read-only recommendation per cut that has a camera spec (shown by stage_bridge; never edits the CSV)."""
    import csv  # noqa: PLC0415

    project = Path(project)
    board = project / "04_board"
    out: list[dict] = []
    try:
        rows = list(csv.DictReader((board / "index.csv").open(encoding="utf-8")))
        header = _json(board / "index-header.json")
    except (OSError, ValueError):
        return out
    for row in rows:
        ref = (row.get("previs_ref") or "").strip()
        spec_path = board / "previs" / "specs" / f"{ref}.json"
        if not ref or not spec_path.is_file():
            continue
        try:
            spec = _json(spec_path)
            shot = next((s for s in spec.get("shots", []) if s.get("id") == row["cut"]), (spec.get("shots") or [{}])[0])
            extras_path = spec_path.with_name(f"{ref}.extras.json")
            info = classify_motion(shot, _json(extras_path) if extras_path.is_file() else None,
                                   fps=spec.get("fps") or header.get("fps") or 24)
        except (ValueError, KeyError, TypeError):
            continue
        out.append({"cut": row["cut"], "render_mode": (row.get("render_mode") or "").strip(), "class": info["class"],
                    "camera_move": info["camera_move"], "recommended_mode": info["recommended_mode"], "reasons": info["reasons"]})
    return out


def main(argv: list[str] | None = None) -> int:
    import argparse  # noqa: PLC0415
    import sys  # noqa: PLC0415

    ap = argparse.ArgumentParser(description="Motion bundle checks and motion-mode suggestions (DES-39). Read-only.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    chk = sub.add_parser("check", help="QA4 bundle checks BN01-BN12 for one cut")
    chk.add_argument("--project", type=Path, required=True)
    chk.add_argument("--cut", required=True)
    chk.add_argument("--check-plate-motion", action="store_true", help="run BN11 3-frame plate motion check")
    chk.add_argument("--json", action="store_true")
    sug = sub.add_parser("suggest", help="recommended render_mode per cut that has a camera spec")
    sug.add_argument("--project", type=Path, required=True)
    sug.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    here = str(Path(__file__).resolve().parents[1])
    if here not in sys.path:
        sys.path.insert(0, here)
    if a.cmd == "check":
        findings = check_bundle(a.project, a.cut, check_plate_motion=a.check_plate_motion)
        print(json.dumps(findings, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{f['code']}: {f['message']}" for f in findings) or "bundle OK")
        return int(bool(findings))
    items = candidates_for_board(a.project)
    print(json.dumps(items, ensure_ascii=False, indent=1) if a.json else "\n".join(
        f"{i['cut']}: {i['class']} {i['camera_move']} -> {i['recommended_mode']} (current: {i['render_mode'] or '-'})" for i in items) or "no cuts with a camera spec")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
