#!/usr/bin/env python3
"""External 3D & Blender plate bridge for previs_v2v and R-ANIM-3D (DES-27, DES-81).

Capabilities:
- `dreamina-3d`   : prepare a verified `dreamina-canvas node create model3d` dry-run command/envelope.
- `newtake-3d`    : prepare a verified `mcp:newtake/run_3d_previs` envelope (`submitted=False`).
- `blender-plate` : render a deterministic silent H.264 plate MP4 using headless Blender 5.x from
                    a `camera-spatial-1.0` JSON spec (optional `.glb` stand-in imports) + `ffmpeg -an`.
- `import-plate`  : strip audio, copy into `04_board/previs/<cut>/plate_<cut>.mp4`, validate `PLT01`-`PLT04`
                    and `BN11`, and write `plate_meta.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from previs_v2v import bundle as bundle_mod, plate as plate_mod  # noqa: E402
from previs_v2v.motion_transfer import PreparedCall, Runner  # noqa: E402

NEWTAKE_ASPECTS = ("16:9", "9:16", "3:4", "4:3", "1:1", "21:9")
DREAMINA_3D_MODES = ("text_to_3d", "image_to_3d", "add_texture")


def _default_runner(cmd: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout, proc.stderr


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def prepare_dreamina_model3d(
    *,
    mode: str,
    prompt: str,
    model: str = "seed3d-1.0",
    refs: tuple[str, ...] | list[str] = (),
    views: tuple[str, ...] | list[str] = (),
    output_format: str = "glb",
    project_id: str | None = None,
    credit_ceiling: int | None = None,
    dry_run: bool = True,
) -> PreparedCall:
    """Prepare a verified `dreamina-canvas node create model3d` command (`submitted=False`)."""
    if mode not in DREAMINA_3D_MODES:
        raise ValueError(f"unsupported dreamina model3d mode {mode!r}; expected one of {DREAMINA_3D_MODES}")
    if not prompt.strip():
        raise ValueError("prompt must be non-empty")
    cmd: list[str] = [
        "dreamina-canvas", "node", "create", "model3d",
        "--mode", mode,
        "--model", model,
        "--output-format", output_format,
        "--prompt", prompt,
        "--non-interactive",
        "--format", "json",
    ]
    if project_id:
        cmd.extend(["--project-id", project_id])
    for ref in refs:
        cmd.extend(["--ref", str(ref)])
    for view in views:
        if mode != "image_to_3d":
            raise ValueError("--view is only valid with mode='image_to_3d'")
        cmd.extend(["--view", str(view)])
    if credit_ceiling is not None:
        cmd.extend(["--credit-ceiling", str(int(credit_ceiling))])
    if dry_run:
        cmd.append("--dry-run")
    args: dict[str, Any] = {
        "mode": mode,
        "model": model,
        "output_format": output_format,
        "prompt": prompt,
        "refs": [str(r) for r in refs],
        "views": [str(v) for v in views],
        "project_id": project_id,
        "credit_ceiling": credit_ceiling,
        "dry_run": dry_run,
    }
    return PreparedCall(tool="dreamina-canvas node create model3d", command=tuple(cmd), arguments=args)


def prepare_newtake_3d_previs(
    *,
    project_id: str,
    prompt: str,
    agent_mode: str,
    aspect: str = "16:9",
    duration_s: int | str = "auto",
    idempotency_key: str | None = None,
) -> PreparedCall:
    """Prepare a verified `mcp:newtake/run_3d_previs` envelope (`submitted=False`)."""
    if not project_id.strip():
        raise ValueError("project_id must be non-empty")
    if not prompt.strip() or len(prompt) > 32000:
        raise ValueError("prompt length must be 1..32000")
    if not agent_mode.strip() or len(agent_mode) > 100:
        raise ValueError("agent_mode length must be 1..100")
    if aspect not in NEWTAKE_ASPECTS:
        raise ValueError(f"aspect {aspect!r} must be one of {NEWTAKE_ASPECTS}")
    dur_val: int | str
    if isinstance(duration_s, str) and duration_s == "auto":
        dur_val = "auto"
    else:
        di = int(duration_s)
        if not (5 <= di <= 60):
            raise ValueError("duration_s must be 'auto' or integer 5..60")
        dur_val = di
    key = idempotency_key or (
        "previs3d-" + hashlib.sha256(f"{project_id}|{agent_mode}|{prompt}|{aspect}|{dur_val}".encode("utf-8")).hexdigest()[:16]
    )
    args: dict[str, Any] = {
        "projectId": project_id,
        "prompt": prompt,
        "generationSettings": {
            "agentMode": agent_mode,
            "aspectRatio": aspect,
            "durationSeconds": dur_val,
        },
        "idempotencyKey": key,
    }
    return PreparedCall(
        tool="mcp:newtake/run_3d_previs",
        command=("mcp-envelope", "newtake", "run_3d_previs", json.dumps(args, ensure_ascii=False)),
        arguments=args,
    )


def _resolve_ledger_pin(raw: str, base_dir: Path | None) -> str | None:
    import re  # noqa: PLC0415
    if not re.match(r"^(?:MDL|MOC|REF)-[A-Za-z0-9_-]+(?:@v\d+)?$", raw):
        return None
    if base_dir is None:
        return None
    cur = Path(base_dir).resolve()
    ledger_root: Path | None = None
    for _ in range(5):
        if (cur / "ledger.json").is_file():
            ledger_root = cur
            break
        if cur.parent == cur:
            break
        cur = cur.parent
    if ledger_root is None:
        return None
    try:
        from cp2.ledger import Ledger  # noqa: PLC0415
        book = Ledger.load(ledger_root)
        aid = raw.split("@", 1)[0]
        rec = book.resolve(raw) if "@v" in raw else ((book.artifacts.get(aid) or [None])[-1])
        if isinstance(rec, dict) and rec.get("status") == "current" and rec.get("path"):
            p = (ledger_root / rec["path"]).resolve()
            if p.is_file():
                return str(p)
    except Exception:
        return None
    return None


def _resolve_optional_asset(raw: str | None, base_dir: Path | None) -> str | None:
    if not raw or not str(raw).strip():
        return None
    text = str(raw).strip()
    pin_hit = _resolve_ledger_pin(text, base_dir)
    if pin_hit:
        return pin_hit
    p = Path(text)
    if p.is_absolute():
        return str(p) if p.is_file() else None
    if base_dir is not None:
        cand = (base_dir / p).resolve()
        if cand.is_file():
            return str(cand)
    return str(p) if p.is_file() else None


def build_blender_plate_script(
    spec: dict[str, Any],
    shot_id: str,
    frames_dir: Path,
    *,
    glb_assets: dict[str, str] | None = None,
    extras: dict[str, Any] | None = None,
    base_dir: Path | None = None,
    only_frames: list[int] | None = None,
) -> str:
    """Return a self-contained Blender 5.x Python script that renders `shot_id` to PNG frames.

    Supports optional `.glb` stand-in imports (`glb_assets` / `extras.glb_assets`) and skeletal
    `.bvh` / `.fbx` motion capture (`extras.mannequins.<ID>.mocap`) with bone-capsule proxies.
    """
    shot = next((s for s in (spec.get("shots") or []) if s.get("id") == shot_id), None)
    if shot is None:
        raise ValueError(f"shot {shot_id!r} not found in camera spec")
    merged_glb: dict[str, str] = {}
    if isinstance((extras or {}).get("glb_assets"), dict):
        for k, v in extras["glb_assets"].items():
            resolved = _resolve_optional_asset(str(v), base_dir)
            if resolved:
                merged_glb[str(k)] = resolved
    for k, v in (glb_assets or {}).items():
        merged_glb[str(k)] = str(v)
    mocap_map: dict[str, dict[str, Any]] = {}
    mq = (extras or {}).get("mannequins") if isinstance((extras or {}).get("mannequins"), dict) else {}
    for sid, cfg in mq.items():
        if isinstance(cfg, dict) and isinstance(cfg.get("mocap"), dict):
            m = dict(cfg["mocap"])
            resolved = _resolve_optional_asset(m.get("path"), base_dir)
            if resolved:
                m["resolved_path"] = resolved
                mocap_map[str(sid)] = m
    default_res = [1280, 720]
    asp = str(spec.get("aspect") or "").strip()
    if asp == "9:16":
        default_res = [720, 1280]
    elif asp == "1:1":
        default_res = [1080, 1080]
    elif asp == "4:3":
        default_res = [1280, 960]
    elif asp == "3:4":
        default_res = [960, 1280]
    payload = {
        "fps": int(spec.get("fps") or 24),
        "resolution": [int(x) for x in (spec.get("resolution") or default_res)],
        "subjects": spec.get("subjects") or [],
        "obstacles": spec.get("obstacles") or [],
        "shot": shot,
        "frames_dir": str(frames_dir),
        "glb_assets": merged_glb,
        "mocap_map": mocap_map,
        "only_frames": sorted({int(f) for f in only_frames}) if only_frames else None,
    }
    payload_json = json.dumps(payload, ensure_ascii=False)
    return f"""import json, math, os
import bpy
from mathutils import Vector

DATA = json.loads({payload_json!r})
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
w, h = DATA["resolution"]
fps = DATA["fps"]
shot = DATA["shot"]
n_frames = max(1, int(shot.get("duration_frames") or 24))

scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = w
scene.render.resolution_y = h
scene.render.resolution_percentage = 100
scene.render.fps = fps
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = os.path.join(DATA["frames_dir"], "frame_")
scene.frame_start = 0
scene.frame_end = n_frames - 1

try:
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "OBJECT"
    scene.display.shading.show_cavity = True
except Exception:
    pass

# Checker-like ground tiles for optical-flow camera tracking (DES-35 R1-R8)
mat_floor_a = (0.42, 0.44, 0.47, 1.0)
mat_floor_b = (0.28, 0.30, 0.33, 1.0)
for gx in range(-6, 6):
    for gy in range(-6, 6):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(gx + 0.5, gy + 0.5, 0.0))
        tile = bpy.context.active_object
        tile.name = f"Floor_{{gx}}_{{gy}}"
        tile.color = mat_floor_a if (gx + gy) % 2 == 0 else mat_floor_b

# Obstacles
for ob in DATA["obstacles"]:
    sx, sy, sz = ob.get("size_m") or [1.0, 1.0, 1.0]
    px, py, pz = ob.get("position") or [0.0, 0.0, 0.0]
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, pz + sz / 2.0))
    obj = bpy.context.active_object
    obj.name = ob.get("id", "Obstacle")
    obj.scale = (sx, sy, sz)
    obj.color = (0.52, 0.54, 0.58, 1.0)

# Subjects (GLB import if supplied, else pill/box stand-in with front marker)
def _interp_vec(kfs, f, key="position", default=(0.0, 0.0, 0.0)):
    if not kfs:
        return Vector(default)
    kfs = sorted(kfs, key=lambda k: k.get("frame", 0))
    if f <= kfs[0].get("frame", 0):
        return Vector(kfs[0].get(key) or default)
    if f >= kfs[-1].get("frame", 0):
        return Vector(kfs[-1].get(key) or default)
    for a, b in zip(kfs, kfs[1:]):
        fa, fb = a.get("frame", 0), b.get("frame", 0)
        if fa <= f <= fb:
            t = 0.0 if fb == fa else (f - fa) / float(fb - fa)
            va = Vector(a.get(key) or default)
            vb = Vector(b.get(key) or default)
            return va.lerp(vb, t)
    return Vector(kfs[-1].get(key) or default)

def _attach_armature_proxies(arm_obj, rgba, prefix):
    if arm_obj.type != "ARMATURE":
        return
    for bone in arm_obj.data.bones:
        length = max(0.05, float(bone.length))
        rad = max(0.025, min(0.075, length * 0.16))
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=rad, depth=length, location=(0.0, length * 0.5, 0.0))
        prox = bpy.context.active_object
        prox.name = f"{{prefix}}_{{bone.name}}"
        prox.color = rgba
        prox.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
        prox.parent = arm_obj
        prox.parent_type = "BONE"
        prox.parent_bone = bone.name
        prox.matrix_parent_inverse.identity()

subj_objs = {{}}
tracks = {{t.get("subject_id"): t.get("keyframes") or [] for t in (shot.get("subject_tracks") or [])}}
for idx, sub in enumerate(DATA["subjects"]):
    sid = sub.get("id", f"S{{idx}}")
    sx, sy, sz = sub.get("size_m") or [0.5, 0.35, 1.75]
    px, py, pz = sub.get("position") or [0.0, 0.0, 0.0]
    rgba = tuple(float(c) for c in (sub.get("color_rgba") or [0.75, 0.35, 0.25, 1.0]))
    glb_path = DATA["glb_assets"].get(sid)
    mc_cfg = DATA["mocap_map"].get(sid)
    if mc_cfg and os.path.isfile(mc_cfg.get("resolved_path", "")):
        mc_path = mc_cfg["resolved_path"]
        lower = mc_path.lower()
        before = set(bpy.data.objects)
        if lower.endswith(".bvh"):
            up_axis = "Z" if str(mc_cfg.get("up", "y")).lower() == "z" else "Y"
            fwd_axis = "-Z" if up_axis == "Y" else "-Y"
            g_scale = float(mc_cfg.get("scale") or 0.01)
            bvh_ft = None
            try:
                with open(mc_path, "r", encoding="utf-8", errors="ignore") as _bf:
                    for _ln in _bf:
                        if _ln.strip().lower().startswith("frame time:"):
                            bvh_ft = float(_ln.split(":", 1)[1].strip())
                            break
            except Exception:
                bvh_ft = None
            before_actions = set(bpy.data.actions)
            bpy.ops.import_anim.bvh(filepath=mc_path, global_scale=g_scale, axis_forward=fwd_axis, axis_up=up_axis, update_scene_fps=False, update_scene_duration=False)
            if bvh_ft and bvh_ft > 0:
                t_scale = fps * bvh_ft
                if abs(t_scale - 1.0) > 0.05:
                    for _act in [a for a in bpy.data.actions if a not in before_actions]:
                        for _fc in getattr(_act, "fcurves", []):
                            for _kp in _fc.keyframe_points:
                                _kp.co.x *= t_scale
                                _kp.handle_left.x *= t_scale
                                _kp.handle_right.x *= t_scale
        elif lower.endswith(".fbx"):
            bpy.ops.import_scene.fbx(filepath=mc_path)
        elif lower.endswith(".glb"):
            bpy.ops.wm.gltf_import(filepath=mc_path)
        imported = [o for o in bpy.data.objects if o not in before]
        has_mesh = any(o.type == "MESH" for o in imported)
        for o in imported:
            if o.type == "ARMATURE" and not has_mesh:
                _attach_armature_proxies(o, rgba, sid)
        root = bpy.data.objects.new(sid, None)
        bpy.context.collection.objects.link(root)
        for o in imported:
            if o.parent is None:
                o.parent = root
        root.location = (px, py, pz)
        obj = root
        subj_objs[sid] = (obj, sz, True, (px, py, pz), float(sub.get("facing_deg") or 0.0))
    elif glb_path and os.path.isfile(glb_path):
        before = set(bpy.data.objects)
        bpy.ops.wm.gltf_import(filepath=glb_path)
        imported = [o for o in bpy.data.objects if o not in before]
        root = bpy.data.objects.new(sid, None)
        bpy.context.collection.objects.link(root)
        for o in imported:
            if o.parent is None:
                o.parent = root
        root.location = (px, py, pz)
        obj = root
        subj_objs[sid] = (obj, sz, True, (px, py, pz), float(sub.get("facing_deg") or 0.0))
    else:
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=max(sx, sy) / 2.0, depth=sz, location=(px, py, pz + sz / 2.0))
        obj = bpy.context.active_object
        obj.name = sid
        obj.color = rgba
        bpy.ops.mesh.primitive_uv_sphere_add(radius=max(0.06, min(sx, sy) * 0.2), location=(px, py - max(sx, sy) / 2.0, pz + sz * 0.82))
        dot = bpy.context.active_object
        dot.name = f"{{sid}}_face"
        dot.color = (0.98, 0.98, 0.98, 1.0)
        dot.parent = obj
        dot.location = (0.0, -max(sx, sy) / 2.0, sz * 0.32)
        facing_deg = float(sub.get("facing_deg") or 0.0)
        obj.rotation_euler = (0.0, 0.0, math.radians(facing_deg))
        subj_objs[sid] = (obj, sz, False, (px, py, pz), facing_deg)

# Animate subjects
for sid, (obj, sz, is_glb, base_pos, base_facing) in subj_objs.items():
    kfs = tracks.get(sid)
    if not kfs:
        continue
    for f in range(n_frames):
        pos = _interp_vec(kfs, f, "position", base_pos)
        obj.location = (pos.x, pos.y, pos.z if is_glb else pos.z + sz / 2.0)
        obj.keyframe_insert(data_path="location", frame=f)
        if any("facing_deg" in k for k in kfs):
            _fk = sorted(kfs, key=lambda k: k.get("frame", 0))
            _fd = float(_fk[0].get("facing_deg") or base_facing)
            for _a, _b in zip(_fk, _fk[1:]):
                if _a.get("frame", 0) <= f <= _b.get("frame", 0):
                    _fa, _fb = _a.get("frame", 0), _b.get("frame", 0)
                    _t = 0.0 if _fb == _fa else (f - _fa) / float(_fb - _fa)
                    _fd = float(_a.get("facing_deg") or base_facing) * (1.0 - _t) + float(_b.get("facing_deg") or base_facing) * _t
                    break
            else:
                if f > _fk[-1].get("frame", 0):
                    _fd = float(_fk[-1].get("facing_deg") or base_facing)
            obj.rotation_euler = (0.0, 0.0, math.radians(_fd))
            obj.keyframe_insert(data_path="rotation_euler", frame=f)

# Camera
cam_cfg = shot.get("camera") or {{}}
cam_data = bpy.data.cameras.new("PrevisCam")
cam_data.lens = float(cam_cfg.get("lens_mm") or 35.0)
cam_data.sensor_width = float(cam_cfg.get("sensor_width_mm") or 36.0)
cam_data.clip_start = float(cam_cfg.get("clip_start_m") or 0.1)
cam_data.clip_end = float(cam_cfg.get("clip_end_m") or 100.0)
cam_obj = bpy.data.objects.new("PrevisCam", cam_data)
bpy.context.collection.objects.link(cam_obj)
scene.camera = cam_obj

cam_kfs = cam_cfg.get("keyframes") or []
for f in range(n_frames):
    cpos = _interp_vec(cam_kfs, f, "position", (0.0, -5.0, 1.6))
    ctgt = _interp_vec(cam_kfs, f, "target", (0.0, 0.0, 0.9))
    cam_obj.location = cpos
    direction = ctgt - cpos
    if direction.length > 1e-6:
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam_obj.keyframe_insert(data_path="location", frame=f)
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=f)

if DATA["only_frames"]:
    for fnum in DATA["only_frames"]:
        scene.frame_set(fnum)
        scene.render.filepath = os.path.join(DATA["frames_dir"], f"frame_{{fnum:04d}}.png")
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
"""


def render_blender_plate(
    spec_path: Path,
    shot_id: str,
    out_mp4: Path,
    *,
    glb_assets: dict[str, Path] | None = None,
    extras: dict[str, Any] | None = None,
    base_dir: Path | None = None,
    blender_bin: str | None = None,
    max_clip_s: float = 15.0,
    runner: Runner | None = None,
) -> dict[str, Any]:
    """Render a deterministic silent H.264 plate MP4 using headless Blender 5.x."""
    run = runner or _default_runner
    exe = blender_bin or shutil.which("blender")
    if not exe:
        raise plate_mod.PlateRenderUnavailable("blender binary not found on PATH")
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    shot = next((s for s in (spec.get("shots") or []) if s.get("id") == shot_id), None)
    if shot is None:
        raise ValueError(f"shot {shot_id!r} not found in {spec_path}")
    fps = int(spec.get("fps") or 24)
    default_res = [1280, 720]
    asp = str(spec.get("aspect") or "").strip()
    if asp == "9:16":
        default_res = [720, 1280]
    elif asp == "1:1":
        default_res = [1080, 1080]
    elif asp == "4:3":
        default_res = [1280, 960]
    elif asp == "3:4":
        default_res = [960, 1280]
    res_w, res_h = (int(x) for x in (spec.get("resolution") or default_res))
    frames_n = int(shot.get("duration_frames") or fps)
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="des81_blender_") as td:
        td_path = Path(td)
        frames_dir = td_path / "frames"
        frames_dir.mkdir()
        script_path = td_path / "render_plate.py"
        glb_map = {k: str(Path(v).resolve()) for k, v in (glb_assets or {}).items()}
        script_path.write_text(
            build_blender_plate_script(spec, shot_id, frames_dir, glb_assets=glb_map, extras=extras, base_dir=base_dir or Path(spec_path).parent),
            encoding="utf-8",
        )
        rc, out, err = run([exe, "--background", "--python", str(script_path)])
        if rc != 0:
            raise plate_mod.PlateRenderError(f"blender render failed (exit {rc}): {(err or out)[-400:]}")
        mux_cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-framerate", str(fps),
            "-start_number", "0",
            "-i", str(frames_dir / "frame_%04d.png"),
            "-an",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            str(out_mp4),
        ]
        rc_m, out_m, err_m = run(mux_cmd)
        if rc_m != 0 or not out_mp4.is_file():
            raise plate_mod.PlateRenderError(f"ffmpeg mux failed (exit {rc_m}): {(err_m or out_m)[-400:]}")

    target = plate_mod.PlateSpec(fps=fps, frames=frames_n, width=res_w, height=res_h)
    findings = plate_mod.check_plate(out_mp4, target, max_clip_s=max_clip_s, runner=run)
    actual = plate_mod.probe_video(out_mp4, runner=run)
    cam_move = str((shot.get("camera") or {}).get("move") or "dolly")
    bn11 = bundle_mod.check_plate_motion_bn11(out_mp4, camera_move=cam_move)
    return {
        "engine": "BLENDER",
        "plate": str(out_mp4),
        "plate_sha256": _sha256_file(out_mp4),
        "fps": actual.fps,
        "frames": actual.frames,
        "width": actual.width,
        "height": actual.height,
        "w": actual.width,
        "h": actual.height,
        "has_audio": actual.has_audio,
        "findings": findings,
        "bn11": bn11,
    }


def render_storyboard_stills(
    spec_path: Path,
    shot_id: str,
    out_dir: Path,
    *,
    frames: tuple[str, ...] = ("start", "end"),
    glb_assets: dict[str, Path] | None = None,
    extras: dict[str, Any] | None = None,
    base_dir: Path | None = None,
    blender_bin: str | None = None,
    runner: Runner | None = None,
) -> dict[str, Any]:
    """Render P4 storyboard START/MID/END reference PNGs from 3D camera keyframes + GLB/mocap assets."""
    run = runner or _default_runner
    exe = blender_bin or shutil.which("blender")
    if not exe:
        raise plate_mod.PlateRenderUnavailable("blender binary not found on PATH")
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    shot = next((s for s in (spec.get("shots") or []) if s.get("id") == shot_id), None)
    if shot is None:
        raise ValueError(f"shot {shot_id!r} not found in {spec_path}")
    n_frames = max(1, int(shot.get("duration_frames") or 24))
    label_to_idx = {"start": 0, "mid": n_frames // 2, "end": max(0, n_frames - 1)}
    chosen_idxs = {lbl: label_to_idx[lbl] for lbl in frames if lbl in label_to_idx}
    if not chosen_idxs:
        chosen_idxs = {"start": 0, "end": max(0, n_frames - 1)}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="des82_stills_") as td:
        td_path = Path(td)
        script_path = td_path / "render_stills.py"
        glb_map = {k: str(Path(v).resolve()) for k, v in (glb_assets or {}).items()}
        script_path.write_text(
            build_blender_plate_script(
                spec, shot_id, td_path, glb_assets=glb_map, extras=extras,
                base_dir=base_dir or Path(spec_path).parent, only_frames=list(chosen_idxs.values()),
            ),
            encoding="utf-8",
        )
        rc, out, err = run([exe, "--background", "--python", str(script_path)])
        if rc != 0:
            raise plate_mod.PlateRenderError(f"blender stills failed (exit {rc}): {(err or out)[-400:]}")
        written: dict[str, str] = {}
        canonical: dict[str, str] = {}
        for p_idx, (lbl, fidx) in enumerate(chosen_idxs.items(), 1):
            src_png = td_path / f"frame_{fidx:04d}.png"
            dst_png = out_dir / f"{shot_id}-{lbl.upper()}.png"
            canon_png = out_dir / f"{shot_id}-P{p_idx}.png"
            if not src_png.is_file():
                raise plate_mod.PlateRenderError(f"missing rendered still frame {src_png.name}")
            shutil.copy2(src_png, dst_png)
            shutil.copy2(src_png, canon_png)
            written[lbl] = str(dst_png)
            canonical[f"P{p_idx}"] = str(canon_png)
    return {"shot_id": shot_id, "stills": written, "canonical_panels": canonical, "frames": chosen_idxs}


def import_external_plate(
    project: Path,
    cut: str,
    src_mp4: Path,
    *,
    source_engine: str = "EXTERNAL_3D",
    strip_audio: bool = True,
    max_clip_s: float = 15.0,
    camera_move: str = "dolly",
    target: plate_mod.PlateSpec | None = None,
    runner: Runner | None = None,
) -> dict[str, Any]:
    """Import an external 3D MP4 as a validated silent previs plate + `plate_meta.json`."""
    run = runner or _default_runner
    src_mp4 = Path(src_mp4)
    if not src_mp4.is_file():
        raise FileNotFoundError(f"source plate not found: {src_mp4}")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", cut) or cut in (".", ".."):
        raise ValueError(f"invalid cut id for plate import: {cut!r}")
    proj_root = Path(project).resolve()
    cd = proj_root / "04_board" / "previs" / cut
    if not cd.resolve().is_relative_to(proj_root):
        raise ValueError(f"cut path escapes project root: {cut!r}")
    cd.mkdir(parents=True, exist_ok=True)
    dst = cd / f"plate_{cut}.mp4"
    if strip_audio:
        rc, _, err = run(["ffmpeg", "-y", "-v", "error", "-i", str(src_mp4), "-an", "-c:v", "copy", str(dst)])
        if rc != 0:
            raise plate_mod.PlateRenderError(f"ffmpeg strip failed: {err.strip()[-200:]}")
    else:
        shutil.copy2(src_mp4, dst)

    actual = plate_mod.probe_video(dst, runner=run)
    spec_target = target or plate_mod.PlateSpec(fps=actual.fps, frames=actual.frames, width=actual.width, height=actual.height)
    findings = plate_mod.check_plate(dst, spec_target, max_clip_s=max_clip_s, runner=run)
    bn11 = bundle_mod.check_plate_motion_bn11(dst, camera_move=camera_move)
    if bn11.get("checked") and not bn11.get("passed"):
        findings.append({"code": "BN11", "message": f"plate has near-zero camera motion: {bn11}"})
    sha = _sha256_file(dst)
    meta = {
        "cut": cut,
        "engine": source_engine,
        "plate": dst.name,
        "plate_sha256": sha,
        "source_path": str(src_mp4),
        "fps": actual.fps,
        "frames": actual.frames,
        "width": actual.width,
        "height": actual.height,
        "w": actual.width,
        "h": actual.height,
        "has_audio": actual.has_audio,
        "bn11": bn11,
    }
    (cd / "plate_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"status": "ok" if not findings else "fail", "meta": meta, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_d = sub.add_parser("dreamina-3d", help="Prepare Dreamina model3d command/envelope")
    p_d.add_argument("--mode", choices=DREAMINA_3D_MODES, required=True)
    p_d.add_argument("--prompt", required=True)
    p_d.add_argument("--model", default="seed3d-1.0")
    p_d.add_argument("--ref", action="append", default=[])
    p_d.add_argument("--view", action="append", default=[])
    p_d.add_argument("--output-format", default="glb")
    p_d.add_argument("--project-id")
    p_d.add_argument("--credit-ceiling", type=int)

    p_n = sub.add_parser("newtake-3d", help="Prepare Newtake run_3d_previs MCP envelope")
    p_n.add_argument("--project-id", required=True)
    p_n.add_argument("--prompt", required=True)
    p_n.add_argument("--agent-mode", required=True)
    p_n.add_argument("--aspect", default="16:9", choices=NEWTAKE_ASPECTS)
    p_n.add_argument("--duration", default="auto")
    p_n.add_argument("--idempotency-key")

    p_b = sub.add_parser("blender-plate", help="Render silent plate MP4 with headless Blender")
    p_b.add_argument("--spec", type=Path, required=True)
    p_b.add_argument("--shot", required=True)
    p_b.add_argument("--out", type=Path, required=True)
    p_b.add_argument("--extras", type=Path)
    p_b.add_argument("--max-clip-s", type=float, default=15.0)

    p_s = sub.add_parser("render-stills", help="Render P4 storyboard START/MID/END PNGs via headless Blender")
    p_s.add_argument("--spec", type=Path, required=True)
    p_s.add_argument("--shot", required=True)
    p_s.add_argument("--out-dir", type=Path, required=True)
    p_s.add_argument("--extras", type=Path)
    p_s.add_argument("--frames", default="start,end")

    p_i = sub.add_parser("import-plate", help="Import external 3D MP4 into 04_board/previs/<cut>/plate_<cut>.mp4")
    p_i.add_argument("--project", type=Path, required=True)
    p_i.add_argument("--cut", required=True)
    p_i.add_argument("--src", type=Path, required=True)
    p_i.add_argument("--engine", default="EXTERNAL_3D")
    p_i.add_argument("--camera-move", default="dolly")
    p_i.add_argument("--max-clip-s", type=float, default=15.0)

    args = ap.parse_args(argv)
    if args.cmd == "dreamina-3d":
        call = prepare_dreamina_model3d(
            mode=args.mode, prompt=args.prompt, model=args.model,
            refs=args.ref, views=args.view, output_format=args.output_format,
            project_id=args.project_id, credit_ceiling=args.credit_ceiling,
        )
        print(json.dumps({**call.envelope(), "command": list(call.command)}, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "newtake-3d":
        call = prepare_newtake_3d_previs(
            project_id=args.project_id, prompt=args.prompt, agent_mode=args.agent_mode,
            aspect=args.aspect, duration_s=args.duration, idempotency_key=args.idempotency_key,
        )
        print(json.dumps(call.envelope(), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "blender-plate":
        xdata = json.loads(args.extras.read_text(encoding="utf-8")) if (args.extras and args.extras.is_file()) else None
        res = render_blender_plate(
            args.spec, args.shot, args.out, extras=xdata,
            base_dir=args.extras.parent if args.extras else args.spec.parent,
            max_clip_s=args.max_clip_s,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if not res["findings"] and res["bn11"].get("passed", True) else 1
    if args.cmd == "render-stills":
        xdata = json.loads(args.extras.read_text(encoding="utf-8")) if (args.extras and args.extras.is_file()) else None
        fr_tup = tuple(x.strip().lower() for x in args.frames.split(",") if x.strip())
        res = render_storyboard_stills(
            args.spec, args.shot, args.out_dir, frames=fr_tup, extras=xdata,
            base_dir=args.extras.parent if args.extras else args.spec.parent,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "import-plate":
        res = import_external_plate(
            args.project, args.cut, args.src, source_engine=args.engine,
            camera_move=args.camera_move, max_clip_s=args.max_clip_s,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["status"] == "ok" else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
