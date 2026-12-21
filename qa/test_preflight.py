import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

from preflight import check_environment  # noqa: E402


def test_preflight_core_structure() -> None:
    res = check_environment("core")
    assert set(res) >= {"ok", "mode", "required", "checks"}
    assert res["mode"] == "core"
    assert res["checks"]["python3"]["status"] == "ok"
    ff = res["checks"]["ffmpeg"]
    assert ff["status"] in {"ok", "degraded_encoder", "missing"}
    if ff["status"] == "degraded_encoder" and "gpl_candidate" in ff:
        assert "PATH=" in ff["recommended_path_fix"]


def _patch_engines(monkeypatch, *, plateforge: bool, threejs: bool):
    import preflight
    sys_path = str(Path(__file__).resolve().parent.parent / "video-preproduction-skills" / "scripts")
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    from previs_v2v import plate as plate_mod

    def find_plateforge(*a, **k):
        if not plateforge:
            raise plate_mod.PlateRenderUnavailable("plateforge binary not found")
        return Path("/bin/plateforge")

    monkeypatch.setattr(plate_mod, "find_plateforge", find_plateforge)
    monkeypatch.setattr(plate_mod, "threejs_status", lambda: {"node": threejs, "deps": threejs, "chrome": threejs})
    return preflight


def test_preflight_previs_v2v_mode_requires_a_plate_engine_gflow_opencv(monkeypatch) -> None:
    import importlib.util

    preflight = _patch_engines(monkeypatch, plateforge=False, threejs=False)
    real_which = preflight.shutil.which
    monkeypatch.setattr(preflight.shutil, "which", lambda n: None if n in ("gflow", "dreamina-canvas", "colab", "blender") else real_which(n))
    real_find = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda n, *a, **k: None if n == "cv2" else real_find(n, *a, **k))
    res = check_environment("previs_v2v")
    assert set(res["required"]) == {"python3", "ffmpeg", "ffprobe", "plate_engine", "previs_host", "opencv"}
    assert "blender" in res["checks"] and "blender" not in res["required"]
    assert all(res["checks"][k]["status"] == "missing" for k in ("plate_engine", "previs_host", "opencv"))
    assert res["checks"]["colab"]["status"] == "missing" and "colab" not in res["required"]
    assert res["ok"] is False


def test_preflight_previs_v2v_ok_with_either_engine(monkeypatch) -> None:
    import importlib.util

    real_find = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda n, *a, **k: object() if n == "cv2" else real_find(n, *a, **k))
    for plateforge, threejs, default in ((True, False, "bonedry"), (False, True, "threejs"), (True, True, "bonedry")):
        preflight = _patch_engines(monkeypatch, plateforge=plateforge, threejs=threejs)
        real_which = preflight.shutil.which
        monkeypatch.setattr(preflight.shutil, "which", lambda n, rw=real_which: "/bin/x" if n == "gflow" else rw(n))
        res = check_environment("previs_v2v")
        assert res["checks"]["plate_engine"]["status"] == "ok" and res["checks"]["plate_engine"]["default"] == default
        assert res["checks"]["plateforge"]["status"] == ("ok" if plateforge else "missing")
        assert res["checks"]["threejs"]["status"] == ("ok" if threejs else "missing")
