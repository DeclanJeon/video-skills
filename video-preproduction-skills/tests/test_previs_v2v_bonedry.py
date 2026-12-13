"""DES-46: extras v2 whitelist, M4 classification, bonedry plate engine branching."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from previs_v2v import extras_schema as xs
from previs_v2v.bundle import classify_motion
from previs_v2v.plate import PlateRenderUnavailable, find_plateforge, render_plate

ROOT = Path(__file__).resolve().parents[1]
PLATEFORGE = ROOT / "vendor" / "bonedry" / "target" / "release" / "plateforge"

SHOT = {"camera": {"keyframes": [{"frame": 0, "position": [0, -5, 1.6], "target": [0, 0, 0.9]}]},
        "duration_frames": 24}
SPEC = {"fps": 24, "resolution": [1280, 720], "shots": [{"id": "SH01", "duration_frames": 24}]}


# ---------- extras v2 schema ----------

def test_valid_v2_extras_pass():
    extras = {"mannequins": {"CH01": {"rig": "biped", "height": 1.75, "facing_deg": "auto",
                                      "motion_clip": {"clip": "walk_cycle", "speed": 1.4},
                                      "upper_layer": {"clip": "swing_attack", "arm": "right"},
                                      "equip": [{"kind": "sword", "socket": "weapon_R"}]}}}
    assert xs.validate_extras(extras) == []


def test_v1_keys_pass_untouched():
    extras = {"mannequins": {"CH01": {"gait": {"speed": 1.2}, "pose": {"frame": 0}, "facing_deg": 90}}}
    assert xs.validate_extras(extras) == []


def test_unknown_clip_rejected():
    extras = {"mannequins": {"CH01": {"motion_clip": {"clip": "backflip_spin_kick"}}}}
    errs = xs.validate_extras(extras)
    assert errs and "not in biped whitelist" in errs[0]


def test_quadruped_constraints():
    bad = {"mannequins": {"W": {"rig": "quadruped", "motion_clip": {"clip": "walk_cycle"}}}}
    assert xs.validate_extras(bad)
    ok = {"mannequins": {"W": {"rig": "quadruped", "motion_clip": {"clip": "quadruped_gait", "gait": "gallop"}}}}
    assert xs.validate_extras(ok) == []
    badgait = {"mannequins": {"W": {"rig": "quadruped", "motion_clip": {"clip": "quadruped_gait", "gait": "fly"}}}}
    assert xs.validate_extras(badgait)


def test_upper_layer_and_equip_validation():
    bad = {"mannequins": {"C": {"upper_layer": {"clip": "walk_cycle"}}}}
    assert xs.validate_extras(bad)
    badq = {"mannequins": {"W": {"rig": "quadruped", "upper_layer": {"clip": "swing_attack"}}}}
    assert xs.validate_extras(badq)
    badeq = {"mannequins": {"C": {"equip": [{"kind": "laser_cannon"}]}}}
    assert xs.validate_extras(badeq)
    badsock = {"mannequins": {"C": {"equip": [{"kind": "sword", "socket": "head"}]}}}
    assert xs.validate_extras(badsock)


def test_unknown_params_rejected():
    extras = {"mannequins": {"C": {"motion_clip": {"clip": "walk_cycle", "evil_hook": "rm -rf"}}}}
    errs = xs.validate_extras(extras)
    assert errs and "unknown params" in errs[0]


def test_sequence_validation():
    ok = {"mannequins": {"C": {"motion_clip": {"sequence": [
        {"clip": "idle_breathe", "duration": 1.0}, {"clip": "dodge_roll"}, {"clip": "run_cycle", "duration": 1.9}]}}}}
    assert xs.validate_extras(ok) == []
    nodur = {"mannequins": {"C": {"motion_clip": {"sequence": [{"clip": "run_cycle"}]}}}}
    errs = xs.validate_extras(nodur)
    assert errs and "duration" in errs[0]
    badclip = {"mannequins": {"C": {"motion_clip": {"sequence": [{"clip": "fly_kick"}]}}}}
    assert xs.validate_extras(badclip)
    quad = {"mannequins": {"W": {"rig": "quadruped", "motion_clip": {"sequence": [{"clip": "quadruped_gait"}]}}}}
    assert xs.validate_extras(quad)


def test_sequence_is_complex_motion():
    assert xs.is_complex_motion({"motion_clip": {"sequence": [{"clip": "walk_cycle", "duration": 2.0}]}})


# ---------- M4 classification ----------

def test_complex_motion_markers():
    assert xs.is_complex_motion({"rig": "quadruped"})
    assert xs.is_complex_motion({"motion_clip": {"clip": "swing_attack"}})
    assert xs.is_complex_motion({"upper_layer": {"clip": "swing_attack"}})
    assert xs.is_complex_motion({"equip": [{"kind": "sword"}]})
    assert not xs.is_complex_motion({"motion_clip": {"clip": "walk_cycle"}})
    assert not xs.is_complex_motion({"gait": {"speed": 1.2}})
    assert not xs.is_complex_motion({})


def test_m4_classification():
    extras = {"mannequins": {"CH01": {"motion_clip": {"clip": "jump_arc"}}}}
    m = classify_motion(SHOT, extras, fps=24)
    assert m["class"] == "M4"
    assert m["plate_engine_required"] == "bonedry"
    assert m["recommended_mode"] == "previs_v2v"
    assert m["subject_motion"] is True
    assert "CH01" in m["complex_subjects"]


def test_v1_gait_still_m2_not_m4():
    extras = {"mannequins": {"CH01": {"gait": {"speed": 1.2}}}}
    m = classify_motion(SHOT, extras, fps=24)
    assert m["class"] == "M2"
    assert m["plate_engine_required"] is None


def test_walk_cycle_clip_alone_is_not_m4():
    extras = {"mannequins": {"CH01": {"motion_clip": {"clip": "walk_cycle"}}}}
    m = classify_motion(SHOT, extras, fps=24)
    assert m["class"] != "M4"
    assert m["subject_motion"] is True  # v2 clips always move


# ---------- plate engine branching ----------

def _recording_runner(calls, rc=0):
    def run(cmd):
        calls.append(list(cmd))
        return (rc, "", "" if rc == 0 else "boom")
    return run


def test_bonedry_engine_invokes_plateforge_binary(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    extras = tmp_path / "extras.json"
    extras.write_text("{}", encoding="utf-8")
    fake = tmp_path / "fake-plateforge"
    fake.write_text("#!/bin/sh\n", encoding="utf-8")
    calls = []
    render_plate(spec, tmp_path / "out", shot_id="SH01", runner=_recording_runner(calls),
                 engine="bonedry", extras=extras, plateforge_bin=fake)
    assert calls[0][0].endswith("fake-plateforge")
    assert "--spec" in calls[0] and "--extras" in calls[0]
    assert calls[1][0] == "ffmpeg"


def test_bonedry_missing_binary_raises(tmp_path, monkeypatch):
    from previs_v2v import plate as plate_mod
    monkeypatch.setattr(plate_mod, "_PLATEFORGE", tmp_path / "no-vendored-build")
    monkeypatch.delenv("PLATEFORGE_BIN", raising=False)
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    with pytest.raises(PlateRenderUnavailable):
        render_plate(spec, tmp_path / "out", shot_id="SH01", runner=_recording_runner([]),
                     engine="bonedry", plateforge_bin=tmp_path / "nonexistent")


def test_unknown_engine_rejected(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    with pytest.raises(ValueError):
        render_plate(spec, tmp_path / "out", shot_id="SH01", runner=_recording_runner([]), engine="unreal")


# ---------- real plateforge integration smoke ----------

@pytest.mark.skipif(not PLATEFORGE.is_file() or not shutil.which("ffmpeg"),
                    reason="vendored plateforge not built")
def test_plateforge_renders_real_frames(tmp_path):
    spec = tmp_path / "spec.json"
    full = dict(SPEC)
    full["shots"] = [dict(SPEC["shots"][0], camera=SHOT["camera"],
                          subject_tracks=[{"subject_id": "CH01", "keyframes": [
                              {"frame": 0, "position": [-1, 0, 0]}, {"frame": 23, "position": [1, 0, 0]}]}])]
    full["subjects"] = [{"id": "CH01", "size_m": [0.5, 0.35, 1.75], "position": [-1, 0, 0]}]
    spec.write_text(json.dumps(full), encoding="utf-8")
    extras = tmp_path / "extras.json"
    extras.write_text(json.dumps({"mannequins": {"CH01": {"motion_clip": {"clip": "jump_arc"}}}}), encoding="utf-8")
    plate = render_plate(spec, tmp_path / "out", shot_id="SH01",
                         runner=lambda cmd: (lambda p: (p.returncode, p.stdout, p.stderr))(
                             subprocess.run(cmd, capture_output=True, text=True)),
                         engine="bonedry", extras=extras)
    assert plate.is_file() and plate.stat().st_size > 1000
    frames = sorted((tmp_path / "out" / "previs" / "SH01").glob("frame_*.png"))
    assert len(frames) == 24


def test_plateforge_rejects_unknown_clip(tmp_path):
    if not PLATEFORGE.is_file():
        pytest.skip("vendored plateforge not built")
    spec = tmp_path / "spec.json"
    full = dict(SPEC)
    full["shots"] = [dict(SPEC["shots"][0], camera=SHOT["camera"])]
    full["subjects"] = [{"id": "CH01", "size_m": [0.5, 0.35, 1.75], "position": [0, 0, 0]}]
    spec.write_text(json.dumps(full), encoding="utf-8")
    extras = tmp_path / "extras.json"
    extras.write_text(json.dumps({"mannequins": {"CH01": {"motion_clip": {"clip": "backflip"}}}}), encoding="utf-8")
    proc = subprocess.run([str(PLATEFORGE), "--spec", str(spec), "--shot", "SH01",
                           "--output", str(tmp_path / "out"), "--extras", str(extras)],
                          capture_output=True, text=True)
    assert proc.returncode != 0, "whitelist violation must fail at render time too (PL02)"


# ---------- build script linker fallback ----------

def test_build_script_uses_direct_ld_when_no_c_driver(tmp_path):
    """Without cc/zig, the builder should still use the host glibc linker when its CRT files exist."""
    script = ROOT / "scripts" / "previs_v2v" / "build_plateforge.sh"
    required = [Path("/usr/bin/ld"), Path("/usr/lib/x86_64-linux-gnu/Scrt1.o"),
                Path("/usr/lib/x86_64-linux-gnu/crti.o"), Path("/usr/lib/x86_64-linux-gnu/crtn.o"),
                Path("/lib64/ld-linux-x86-64.so.2"), Path("/usr/lib/x86_64-linux-gnu/libgcc_s.so.1")]
    if not all(p.exists() for p in required):
        pytest.skip("host glibc direct-ld fallback prerequisites are absent")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for tool in ("dirname", "chmod", "mkdir", "ln", "uname", "cat"):
        src = shutil.which(tool)
        if src is None:
            pytest.skip(f"required core tool missing: {tool}")
        (bin_dir / tool).symlink_to(src)
    cargo = bin_dir / "cargo"
    cargo.write_text("#!/bin/sh\nprintf '%s\\n' \"$RUSTFLAGS\" > \"$FAKE_CARGO_OUT/rflags\"\n"
                     "printf '%s\\n' \"$*\" > \"$FAKE_CARGO_OUT/args\"\nexit 0\n", encoding="utf-8")
    cargo.chmod(0o755)
    env = {"PATH": str(bin_dir), "FAKE_CARGO_OUT": str(tmp_path), "TMPDIR": str(tmp_path)}
    proc = subprocess.run(["/bin/sh", str(script)], env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    rflags = (tmp_path / "rflags").read_text(encoding="utf-8")
    assert "linker-flavor=ld" in rflags and "linker=" in rflags
    assert "build --release -p plateforge" in (tmp_path / "args").read_text(encoding="utf-8")
