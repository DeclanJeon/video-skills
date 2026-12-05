"""Fast Workbench plate renderer for V2V (DES-35 R1). Run inside Blender:

  blender -b --factory-startup --python workbench_plate.py -- --spec SPEC.json --shot SH01 --output DIR

Reads a camera-spatial-1.0 spec (same sampling as scripts/spatial_spec.py) and renders
DIR/<shot>/frame_000001.png ... like the technical previs adapter, but with the Workbench engine
(~0.1 s/frame instead of ~12 s/frame on CPU Cycles). Subjects/obstacles are gray box proxies on a
checker floor (tracking cues, R3). Anatomy is never claimed: V2V supplies it.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mannequin_rig  # noqa: E402
from spatial_spec import sample, subject_positions  # noqa: E402

GRAY = (0.75, 0.75, 0.75, 1.0)


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--spec", required=True)
    p.add_argument("--shot", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--extras", help="sidecar JSON: {'mannequins': {subject_id: {facing_deg|'auto', gait, height?}}}")
    p.add_argument("--report", help="write a JSON summary of what was built")
    return p.parse_args(argv)


def _interp(keys, frame):
    """Linear interpolation of [{'frame', 'deg'}] keys, clamped at both ends."""
    keys = sorted(keys, key=lambda k: k["frame"])
    if frame <= keys[0]["frame"]:
        return float(keys[0]["deg"])
    for a, b in zip(keys, keys[1:]):
        if frame <= b["frame"]:
            t = (frame - a["frame"]) / (b["frame"] - a["frame"])
            return float(a["deg"]) + (float(b["deg"]) - float(a["deg"])) * t
    return float(keys[-1]["deg"])


def _box(name, center, size, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.active_object
    o.name, o.scale, o.color = name, size, tuple(color)
    return o


def _orient(cam, target, roll_deg=0.0):
    q = (Vector(target) - cam.location).to_track_quat("-Z", "Y")
    q.rotate(Quaternion(Vector((0, 0, 1)), math.radians(roll_deg)))
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = q


def main():
    a = _args()
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    shot = next(s for s in spec["shots"] if s["id"] == a.shot)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = spec["resolution"]
    sc.render.resolution_percentage = 100
    sc.render.fps, sc.render.fps_base = spec["fps"], 1
    sc.render.image_settings.media_type = "IMAGE"
    sc.render.image_settings.file_format = "PNG"
    sc.frame_start, sc.frame_end = 1, shot["duration_frames"]
    shading = sc.display.shading
    shading.light, shading.color_type = "STUDIO", "OBJECT"
    shading.show_cavity = shading.show_shadows = True
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (0.55, 0.58, 0.62)

    _box("floor", (0, 0, -0.05), (60, 60, 0.1), (0.45, 0.45, 0.45, 1))
    for i in range(-10, 11):  # checker tiles: tracking cues (R3)
        for j in range(-10, 11):
            if (i + j) % 2 == 0:
                _box(f"tile_{i}_{j}", (i * 1.5, j * 1.5, 0.003), (1.5, 1.5, 0.006), (0.62, 0.62, 0.62, 1))
    subjects = {s["id"]: s for s in spec["subjects"]}
    extras = json.loads(Path(a.extras).read_text(encoding="utf-8")) if a.extras else {}
    mannequins = {rid: cfg for rid, cfg in extras.get("mannequins", {}).items() if rid in subjects}
    objects = {rid: _box(rid, (0, 0, 0), row["size_m"], row.get("color_rgba", GRAY))
               for rid, row in subjects.items() if rid not in mannequins}
    rigs = {rid: mannequin_rig.build_mannequin(height=subjects[rid]["size_m"][2], prefix=f"{rid}_")
            for rid in mannequins}
    props = {}
    for rid, cfg in mannequins.items():
        for joint in cfg.get("pose", {}):
            if joint not in mannequin_rig.JOINTS:
                raise ValueError(f"{rid}: unknown joint {joint!r}; expected one of {mannequin_rig.JOINTS}")
        for spec_prop in cfg.get("props", []):
            obj = mannequin_rig.attach_prop(f"{rid}_", spec_prop["hand"], spec_prop["kind"],
                                            tuple(spec_prop.get("color_rgba", (0.9, 0.35, 0.25, 1.0))))
            props[obj.name] = obj
    for ob in spec["obstacles"]:
        _box(ob["id"], (ob["position"][0], ob["position"][1], ob["position"][2] + ob["size_m"][2] / 2),
             ob["size_m"], ob.get("color_rgba", GRAY))

    c = shot["camera"]
    data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    data.sensor_fit, data.sensor_width = "HORIZONTAL", c["sensor_width_mm"]
    data.sensor_height = c["sensor_width_mm"] * spec["resolution"][1] / spec["resolution"][0]
    data.clip_start, data.clip_end = c["clip_start_m"], c["clip_end_m"]
    facing = {rid: 0.0 for rid in rigs}
    for f in range(shot["duration_frames"]):
        k = sample(c["keyframes"], f, c["interpolation"], c["lens_mm"])
        cam.location = k["position"]
        _orient(cam, k["target"], c.get("roll_deg", 0))
        data.lens = k["lens_mm"]
        cam.keyframe_insert("location", frame=f + 1)
        cam.keyframe_insert("rotation_quaternion", frame=f + 1)
        data.keyframe_insert("lens", frame=f + 1)
        pos = subject_positions(spec, shot, f)
        for rid, ob in objects.items():
            ob.location = (pos[rid][0], pos[rid][1], pos[rid][2] + subjects[rid]["size_m"][2] / 2)
            ob.keyframe_insert("location", frame=f + 1)
        for rid, root in rigs.items():
            cfg = mannequins[rid]
            root.location = tuple(pos[rid])
            if cfg.get("facing_deg", 0) == "auto":
                nxt = subject_positions(spec, shot, min(f + 1, shot["duration_frames"] - 1))[rid]
                prv = subject_positions(spec, shot, max(f - 1, 0))[rid]
                dx, dy = nxt[0] - prv[0], nxt[1] - prv[1]
                if dx * dx + dy * dy > 1e-12:
                    facing[rid] = math.degrees(math.atan2(dx, -dy))
            else:
                facing[rid] = float(cfg.get("facing_deg", 0))
            root.rotation_euler = (0, 0, math.radians(facing[rid]))
            root.keyframe_insert("location", frame=f + 1)
            root.keyframe_insert("rotation_euler", frame=f + 1)
            if cfg.get("gait"):
                mannequin_rig.set_gait_pose(f"{rid}_", 2 * math.pi * f / cfg.get("period_frames", 24))
            for joint, keys in cfg.get("pose", {}).items():  # explicit pose keys override gait on that joint
                bpy.data.objects[f"{rid}_{joint}"].rotation_euler = (math.radians(_interp(keys, f)), 0, 0)
            if cfg.get("gait") or cfg.get("pose"):
                for joint in mannequin_rig.JOINTS:
                    bpy.data.objects[f"{rid}_{joint}"].keyframe_insert("rotation_euler", frame=f + 1)

    prop_z = {}
    for name, obj in props.items():
        zs = []
        for fr in (1, shot["duration_frames"]):
            sc.frame_set(fr)
            bpy.context.view_layer.update()
            zs.append(obj.matrix_world.translation.z)
        prop_z[name] = zs
    if a.report:
        Path(a.report).write_text(json.dumps({"prop_z": prop_z, **{
            "objects": sorted(o.name for o in bpy.data.objects if o.type == "MESH" and not o.hide_render),
            "boxes": sorted(objects), "mannequins": sorted(rigs), "facing_deg": facing,
            "gait": {rid: bool(cfg.get("gait")) for rid, cfg in mannequins.items()}}}), encoding="utf-8")
    folder = Path(a.output) / a.shot
    folder.mkdir(parents=True, exist_ok=True)
    for f in range(shot["duration_frames"]):
        sc.frame_set(f + 1)
        sc.render.filepath = str(folder / f"frame_{f + 1:06d}.png")
        bpy.ops.render.render(write_still=True)


main()
