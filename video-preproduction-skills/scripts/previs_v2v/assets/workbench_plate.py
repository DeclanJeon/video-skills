"""Fast Workbench plate renderer for V2V (DES-35 R1). Run inside Blender:

  blender -b --factory-startup --python workbench_plate.py -- --spec SPEC.json --shot SH01 --output DIR

Reads a camera-spatial-1.0 spec (same sampling as scripts/spatial_spec.py) and renders
DIR/<shot>/frame_000001.png ... like the technical previs adapter, but with the Workbench engine
(~0.1 s/frame instead of ~12 s/frame on CPU Cycles). Subjects/obstacles are gray box proxies on a
checker floor (tracking cues, R3). Anatomy is never claimed: V2V supplies it.
"""
import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from spatial_spec import sample, subject_positions  # noqa: E402

GRAY = (0.75, 0.75, 0.75, 1.0)


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--spec", required=True)
    p.add_argument("--shot", required=True)
    p.add_argument("--output", required=True)
    return p.parse_args(argv)


def _box(name, center, size, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.active_object
    o.name, o.scale, o.color = name, size, tuple(color)
    return o


def _orient(cam, target, roll_deg=0.0):
    import math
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
    objects = {rid: _box(rid, (0, 0, 0), row["size_m"], row.get("color_rgba", GRAY)) for rid, row in subjects.items()}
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

    folder = Path(a.output) / a.shot
    folder.mkdir(parents=True, exist_ok=True)
    for f in range(shot["duration_frames"]):
        sc.frame_set(f + 1)
        sc.render.filepath = str(folder / f"frame_{f + 1:06d}.png")
        bpy.ops.render.render(write_still=True)


main()
