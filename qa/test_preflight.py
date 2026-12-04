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


def test_preflight_previs_v2v_mode_requires_blender_gflow_opencv(monkeypatch) -> None:
    import importlib.util
    import preflight

    real_which = preflight.shutil.which
    monkeypatch.setattr(preflight.shutil, "which", lambda n: None if n in ("blender", "gflow", "colab") else real_which(n))
    real_find = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda n, *a, **k: None if n == "cv2" else real_find(n, *a, **k))
    res = check_environment("previs_v2v")
    assert set(res["required"]) == {"python3", "ffmpeg", "ffprobe", "blender", "gflow", "opencv"}
    assert all(res["checks"][k]["status"] == "missing" for k in ("blender", "gflow", "opencv"))
    assert res["checks"]["colab"]["status"] == "missing" and "colab" not in res["required"]
    assert res["ok"] is False


def test_preflight_previs_v2v_ok_statuses(monkeypatch) -> None:
    import importlib.util
    import preflight

    real_which = preflight.shutil.which
    monkeypatch.setattr(preflight.shutil, "which", lambda n: "/bin/x" if n in ("blender", "gflow") else real_which(n))
    real_find = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda n, *a, **k: object() if n == "cv2" else real_find(n, *a, **k))
    res = check_environment("previs_v2v")
    assert all(res["checks"][k]["status"] == "ok" for k in ("blender", "gflow", "opencv"))
