"""DES-35 R4: mannequin rig exposes a facing marker in front (local -Y)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

blender = shutil.which("blender")
pytestmark = pytest.mark.skipif(blender is None, reason="blender not installed")

ASSETS = Path(__file__).resolve().parents[1] / "scripts" / "previs_v2v" / "assets"
SCRIPT = """
import sys, json, math
sys.path.insert(0, {assets!r})
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
import mannequin_rig
facing = {facing}
root = mannequin_rig.build_mannequin(facing_deg=facing)
bpy.context.view_layer.update()
marker = [o for o in bpy.data.objects if o.name == 'FACING_MARKER']
joints = sorted(o.name for o in bpy.data.objects if o.type == 'EMPTY')
out = dict(n=len(marker), joints=joints)
if marker:
    d = marker[0].matrix_world.translation - root.matrix_world.translation
    out.update(dx=d.x, dy=d.y)
print('JSON:' + json.dumps(out))
"""


def _run(facing):
    code = SCRIPT.format(assets=str(ASSETS), facing=facing)
    proc = subprocess.run([blender, "-b", "--factory-startup", "--python-expr", code],
                          capture_output=True, text=True, timeout=120)
    line = [l for l in proc.stdout.splitlines() if l.startswith("JSON:")]
    assert line, proc.stdout[-500:] + proc.stderr[-500:]
    return json.loads(line[0][5:])


def test_mannequin_has_facing_marker_in_front():
    r = _run(0)
    assert r["n"] == 1 and r["dy"] < -0.05 and abs(r["dx"]) < 0.02


def test_facing_deg_rotates_marker_counter_clockwise():
    r = _run(90)
    assert r["dx"] > 0.05 and abs(r["dy"]) < 0.02


def test_named_joints_exist():
    names = set(_run(0)["joints"])
    assert {"shoulder_L", "shoulder_R", "elbow_L", "elbow_R", "hip_L", "hip_R", "knee_L", "knee_R"} <= names
