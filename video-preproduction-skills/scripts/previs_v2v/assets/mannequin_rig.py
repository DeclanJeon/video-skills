"""Mannequin rig for previs plates (DES-35 R4). Import from inside Blender (bpy).

Forward is local -Y (the figure faces a camera placed at -Y). `facing_deg` rotates counter-clockwise
about +Z. Joint empties are named for animation: shoulder_L/R, elbow_L/R, hip_L/R, knee_L/R. A nose
marker mesh named FACING_MARKER removes the front/back ambiguity that V2V otherwise resolves randomly.
"""
import math

import bpy

_BODY = (0.75, 0.75, 0.75, 1.0)
_MARKER = (0.95, 0.35, 0.25, 1.0)
_BASE_HEIGHT = 1.9  # unscaled rig height (head top); `height` rescales the root


def _empty(name, location, parent=None):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.location = location
    e.parent = parent
    return e


def _mesh(kind, name, location, parent, scale, color=_BODY, **kw):
    getattr(bpy.ops.mesh, kind)(location=location, **kw)
    o = bpy.context.active_object
    o.name, o.scale, o.color, o.parent = name, scale, color, parent
    return o


def _limb(prefix, kind, side, parent, anchor, upper, lower):
    j1 = _empty(f"{prefix}{kind}_{side}", anchor, parent)
    _mesh("primitive_cylinder_add", f"{prefix}{kind}_{side}_upper", (0, 0, -upper / 2), j1,
          (0.05, 0.05, upper / 2), radius=1, depth=2)
    j2 = _empty(f"{prefix}{'elbow' if kind == 'shoulder' else 'knee'}_{side}", (0, 0, -upper), j1)
    _mesh("primitive_cylinder_add", f"{prefix}{kind}_{side}_lower", (0, 0, -lower / 2), j2,
          (0.04, 0.04, lower / 2), radius=1, depth=2)
    _mesh("primitive_uv_sphere_add", f"{prefix}{kind}_{side}_end", (0, 0, -lower - 0.04), j2,
          (0.045, 0.03, 0.06), radius=1)
    return j1, j2


def build_mannequin(*, facing_deg: float = 0.0, height: float = 1.75, prefix: str = ""):
    """`prefix` keeps object names unique when several mannequins share a scene."""
    root = _empty(f"{prefix}mannequin_root", (0, 0, 0))
    hip = _empty(f"{prefix}hip", (0, 0, 0.95), root)
    _mesh("primitive_cylinder_add", f"{prefix}torso_lower", (0, 0, 0.25), hip, (0.17, 0.11, 0.30), radius=1, depth=2)
    _mesh("primitive_cylinder_add", f"{prefix}chest", (0, 0, 0.55), hip, (0.20, 0.12, 0.25), radius=1, depth=2)
    _mesh("primitive_cylinder_add", f"{prefix}neck", (0, 0, 0.78), hip, (0.045, 0.045, 0.05), radius=1, depth=2)
    _mesh("primitive_uv_sphere_add", f"{prefix}head", (0, 0, 0.95), hip, (0.11, 0.12, 0.14), radius=1)
    _mesh("primitive_cone_add", f"{prefix}FACING_MARKER", (0, -0.15, 0.95), hip, (1, 1, 1), color=_MARKER,
          radius1=0.03, depth=0.07, rotation=(math.radians(90), 0, 0))
    _limb(prefix, "shoulder", "L", hip, (-0.24, 0, 0.68), 0.30, 0.27)
    _limb(prefix, "shoulder", "R", hip, (0.24, 0, 0.68), 0.30, 0.27)
    _limb(prefix, "hip", "L", hip, (-0.09, 0, 0.0), 0.44, 0.44)
    _limb(prefix, "hip", "R", hip, (0.09, 0, 0.0), 0.44, 0.44)
    root.scale = (height / _BASE_HEIGHT,) * 3
    root.rotation_euler = (0, 0, math.radians(facing_deg))
    return root


GAIT_JOINTS = ("hip_L", "hip_R", "shoulder_L", "shoulder_R", "knee_L", "knee_R")


def set_gait_pose(prefix: str, phase_rad: float, amplitude: float = 0.6) -> None:
    """Walk-cycle pose from a phase (0..2*pi). Legs/arms swing in opposition, knees bend on the back swing."""
    a = amplitude * math.sin(phase_rad)
    pose = {"hip_L": a, "hip_R": -a, "shoulder_L": -0.8 * a, "shoulder_R": 0.8 * a,
            "knee_L": max(0.0, -a) * 1.2, "knee_R": max(0.0, a) * 1.2}
    for name, angle in pose.items():
        bpy.data.objects[f"{prefix}{name}"].rotation_euler = (angle, 0, 0)


JOINTS = ("shoulder_L", "shoulder_R", "elbow_L", "elbow_R", "hip_L", "hip_R", "knee_L", "knee_R")
PROP_KINDS = ("cup", "box", "ball", "phone")


def attach_prop(prefix: str, hand: str, kind: str, color=(0.9, 0.35, 0.25, 1.0)):
    """Parent a high-contrast prop to a hand (hand: 'L' or 'R') so it follows the arm. Contrast + size keep it
    from vanishing in V2V (a small same-tone cup was dropped in the gesture spike, DES-35 R5)."""
    if hand not in ("L", "R"):
        raise ValueError(f"hand must be 'L' or 'R', got {hand!r}")
    if kind not in PROP_KINDS:
        raise ValueError(f"unknown prop kind {kind!r}; expected one of {PROP_KINDS}")
    parent = bpy.data.objects[f"{prefix}elbow_{hand}"]
    where = (0, -0.03, -0.33)
    if kind == "cup":
        obj = _mesh("primitive_cylinder_add", f"{prefix}prop_{kind}", where, parent, (0.055, 0.055, 0.07), color,
                    radius=1, depth=2)
    elif kind == "box":
        obj = _mesh("primitive_cube_add", f"{prefix}prop_{kind}", where, parent, (0.07, 0.07, 0.07), color, size=2)
    elif kind == "ball":
        obj = _mesh("primitive_uv_sphere_add", f"{prefix}prop_{kind}", where, parent, (0.07, 0.07, 0.07), color, radius=1)
    else:  # phone
        obj = _mesh("primitive_cube_add", f"{prefix}prop_{kind}", where, parent, (0.035, 0.008, 0.07), color, size=2)
    return obj
