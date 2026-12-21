"""extras.json v2 validation — Python mirror of the plateforge motion whitelist (DES-46 §5, PL02).

The Rust binary is the enforcement of last resort; this module lets the bundle stage (P6, free)
fail early with the same rules, so a bad clip name never reaches render time.
"""
from __future__ import annotations

BIPED_LOCOMOTION = ("idle_breathe", "walk_cycle", "run_cycle", "crouch_walk")
BIPED_ACTIONS = ("jump_arc", "dodge_roll", "swing_attack", "hit_react", "ragdoll_death")
UPPER_LAYER_CLIPS = ("swing_attack", "hit_react")
QUADRUPED_CLIPS = ("quadruped_gait",)
QUADRUPED_GAITS = ("trot", "gallop")
EQUIP_KINDS = ("sword", "greatsword", "axe", "staff", "shield", "rifle")
EQUIP_SOCKETS = ("weapon_R", "off_L")
RIG_KINDS = ("biped", "quadruped")
CLIP_PARAMS = {
    "idle_breathe": {"amp"}, "walk_cycle": {"speed", "stride", "step_height", "bounce"},
    "run_cycle": {"speed", "stride"}, "crouch_walk": {"speed"}, "jump_arc": {"height", "forward"},
    "dodge_roll": {"distance"}, "swing_attack": {"arm", "damage", "radius"}, "hit_react": {"strength"},
    "ragdoll_death": {"duration"}, "quadruped_gait": {"gait", "speed"},
}


def _clip_spec_errors(clip: dict, *, rig: str, where: str) -> list[str]:
    errors = []
    name = clip.get("clip")
    if not isinstance(name, str):
        return [f"{where}: clip name required"]
    if rig == "quadruped":
        if name != "quadruped_gait":
            errors.append(f"{where}: quadruped rigs only allow quadruped_gait, got {name!r}")
        elif clip.get("gait", "trot") not in QUADRUPED_GAITS:
            errors.append(f"{where}: gait must be one of {QUADRUPED_GAITS}")
    elif name not in BIPED_LOCOMOTION + BIPED_ACTIONS:
        errors.append(f"{where}: clip {name!r} not in biped whitelist "
                      f"{BIPED_LOCOMOTION + BIPED_ACTIONS}")
    if clip.get("arm", "right") not in ("right", "left"):
        errors.append(f"{where}: arm must be right|left")
    unknown = set(clip) - CLIP_PARAMS.get(name, set()) - {"clip", "at"}
    if unknown:
        errors.append(f"{where}: unknown params {sorted(unknown)} for {name}")
    if "at" in clip and not isinstance(clip["at"], (int, float)):
        errors.append(f"{where}: at must be seconds (number)")
    return errors


MOCAP_FORMATS = (".bvh", ".glb", ".fbx")
MOCAP_KEYS = frozenset({"path", "format", "up", "scale", "foot_lock", "denoise", "loop_blend", "clip_index", "pin"})
_SAFE_PATH_BAD = ('"', "'", "\n", "\r", ";", "|")


def _validate_mocap(mocap: object, where: str) -> list[str]:
    if not isinstance(mocap, dict):
        return [f"{where}: mocap must be an object"]
    errs: list[str] = []
    unknown = set(mocap) - MOCAP_KEYS
    if unknown:
        errs.append(f"{where}: unknown mocap keys {sorted(unknown)}")
    path = mocap.get("path")
    if not isinstance(path, str) or not path.strip():
        errs.append(f"{where}: mocap.path required")
    else:
        if ".." in path.replace("\\", "/").split("/") or any(ch in path for ch in _SAFE_PATH_BAD):
            errs.append(f"{where}: mocap.path contains unsafe traversal or control characters")
        ext = path.strip().lower().rsplit(".", 1)
        fmt = f".{ext[1]}" if len(ext) == 2 else ""
        if fmt not in MOCAP_FORMATS:
            errs.append(f"{where}: mocap.path extension {fmt!r} must be one of {MOCAP_FORMATS}")
    if "up" in mocap and str(mocap["up"]).lower() not in ("y", "z"):
        errs.append(f"{where}: mocap.up must be 'y' or 'z'")
    if "scale" in mocap and (not isinstance(mocap["scale"], (int, float)) or isinstance(mocap["scale"], bool) or mocap["scale"] <= 0):
        errs.append(f"{where}: mocap.scale must be a positive number")
    if "denoise" in mocap and (not isinstance(mocap["denoise"], int) or isinstance(mocap["denoise"], bool) or not (0 <= mocap["denoise"] <= 12)):
        errs.append(f"{where}: mocap.denoise must be int 0..12")
    if "clip_index" in mocap and (not isinstance(mocap["clip_index"], int) or isinstance(mocap["clip_index"], bool) or mocap["clip_index"] < 0):
        errs.append(f"{where}: mocap.clip_index must be int >= 0")
    for bk in ("foot_lock", "loop_blend"):
        if bk in mocap and not isinstance(mocap[bk], bool):
            errs.append(f"{where}: mocap.{bk} must be boolean")
    return errs


def has_skeletal_3d(extras: dict | None) -> bool:
    """True if extras references skeletal mocap (.bvh/.fbx/.glb) or external GLB assets."""
    if not isinstance(extras, dict):
        return False
    if isinstance(extras.get("glb_assets"), dict) and bool(extras["glb_assets"]):
        return True
    mq = extras.get("mannequins") or {}
    return isinstance(mq, dict) and any(isinstance(c, dict) and "mocap" in c for c in mq.values())


def has_fbx_mocap(extras: dict | None) -> bool:
    if not isinstance(extras, dict):
        return False
    mq = extras.get("mannequins") or {}
    if not isinstance(mq, dict):
        return False
    for c in mq.values():
        if isinstance(c, dict) and isinstance(c.get("mocap"), dict):
            p = str(c["mocap"].get("path") or "").lower()
            if p.endswith(".fbx"):
                return True
    return False


def validate_extras(extras: dict) -> list[str]:
    """Validate the mannequin sidecar (v1 keys pass through untouched). Returns error strings."""
    errors: list[str] = []
    if isinstance((extras or {}).get("glb_assets"), dict):
        for sid, val in extras["glb_assets"].items():
            if not isinstance(val, str) or not val.strip() or ".." in val.replace("\\", "/").split("/"):
                errors.append(f"glb_assets.{sid}: invalid asset path or MDL pin {val!r}")
    elif "glb_assets" in (extras or {}) and extras["glb_assets"] is not None:
        errors.append("glb_assets must be an object")
    mannequins = (extras or {}).get("mannequins") or {}
    if not isinstance(mannequins, dict):
        return ["mannequins must be an object"]
    for sid, cfg in mannequins.items():
        if not isinstance(cfg, dict):
            errors.append(f"{sid}: config must be an object")
            continue
        rig = cfg.get("rig", "biped")
        if rig not in RIG_KINDS:
            errors.append(f"{sid}: rig must be one of {RIG_KINDS}")
            continue
        if "mocap" in cfg:
            errors.extend(_validate_mocap(cfg["mocap"], f"{sid}.mocap"))
        if "motion_clip" in cfg:
            if not isinstance(cfg["motion_clip"], dict):
                errors.append(f"{sid}: motion_clip must be an object")
            elif "sequence" in cfg["motion_clip"]:
                seq = cfg["motion_clip"]["sequence"]
                if rig != "biped":
                    errors.append(f"{sid}.motion_clip: sequence is biped-only")
                elif not isinstance(seq, list) or not seq:
                    errors.append(f"{sid}.motion_clip.sequence: must be a non-empty array of steps")
                else:
                    for i, st in enumerate(seq):
                        if not isinstance(st, dict):
                            errors.append(f"{sid}.motion_clip.sequence[{i}]: step must be an object")
                            continue
                        errs = _clip_spec_errors(st, rig=rig, where=f"{sid}.motion_clip.sequence[{i}]")
                        clipname = st.get("clip", "")
                        extra = set(st) - CLIP_PARAMS.get(clipname, set()) - {"clip", "at", "duration"}
                        errs = [e for e in errs if "unknown params" not in e]
                        if extra:
                            errs.append(f"{sid}.motion_clip.sequence[{i}]: unknown params {sorted(extra)} for {clipname}")
                        if clipname and clipname not in BIPED_LOCOMOTION + BIPED_ACTIONS:
                            errs.append(f"{sid}.motion_clip.sequence[{i}]: clip {clipname!r} not in biped whitelist")
                        if clipname in BIPED_LOCOMOTION and "duration" not in st:
                            errs.append(f"{sid}.motion_clip.sequence[{i}]: locomotion clip {clipname} needs explicit duration")
                        errors.extend(errs)
            else:
                errors.extend(_clip_spec_errors(cfg["motion_clip"], rig=rig, where=f"{sid}.motion_clip"))
        if "upper_layer" in cfg:
            up = cfg["upper_layer"]
            if rig != "biped":
                errors.append(f"{sid}: upper_layer is biped-only")
            elif not isinstance(up, dict) or up.get("clip") not in UPPER_LAYER_CLIPS:
                errors.append(f"{sid}.upper_layer: clip must be one of {UPPER_LAYER_CLIPS}")
        for eq in cfg.get("equip") or []:
            if eq.get("kind") not in EQUIP_KINDS:
                errors.append(f"{sid}.equip: kind must be one of {EQUIP_KINDS}")
            if eq.get("socket", "weapon_R") not in EQUIP_SOCKETS:
                errors.append(f"{sid}.equip: socket must be one of {EQUIP_SOCKETS}")
    return errors


def is_complex_motion(cfg: dict) -> bool:
    """DES-46 §6 / DES-82 M4 markers: anything the Three.js stick mannequin cannot express."""
    if not isinstance(cfg, dict):
        return False
    if "mocap" in cfg:
        return True
    if cfg.get("rig") == "quadruped":
        return True
    if cfg.get("upper_layer") or cfg.get("equip"):
        return True
    mc = cfg.get("motion_clip") or {}
    if mc.get("sequence"):
        return True
    clip = mc.get("clip")
    return bool(clip and clip not in ("idle_breathe", "walk_cycle"))
