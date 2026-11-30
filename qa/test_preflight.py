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
