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


def test_onboarding_blocks_when_nle_missing_and_provides_davinci_url(monkeypatch) -> None:
    import preflight

    monkeypatch.setattr(preflight, "_detect_davinci_resolve", lambda: None)
    real_which = preflight.shutil.which
    monkeypatch.setattr(
        preflight.shutil,
        "which",
        lambda n: None if n in ("kdenlive", "shotcut", "premiere") else real_which(n),
    )
    res = check_environment("onboarding")
    assert "nle_editor" in res["required"]
    assert {"pyyaml", "pydantic", "typer", "numpy", "pillow"} <= set(res["required"])
    assert res["checks"]["nle_editor"]["status"] == "missing"
    assert res["ready_to_run"] is False
    assert res["onboarding_gate"]["action"] == "BLOCK_AND_ASK_USER_TO_INSTALL"
    missing_nle = next(m for m in res["onboarding_gate"]["missing_required"] if m["key"] == "nle_editor")
    assert "blackmagicdesign.com/products/davinciresolve" in missing_nle["download_url"]
    assert "blackmagicdesign.com/products/davinciresolve" in res["onboarding_gate"]["user_prompt_ko"]


def test_nle_deduplication_skips_davinci_if_equivalent_installed(monkeypatch) -> None:
    import preflight

    # Case 1: DaVinci Resolve installed -> canonical ok, skips duplicates
    monkeypatch.setattr(preflight, "_detect_davinci_resolve", lambda: "/opt/resolve/bin/resolve")
    nle_davinci = preflight._detect_nle_editor()
    assert nle_davinci["status"] == "ok"
    assert nle_davinci["satisfied_by"] == "davinci_resolve"
    assert "kdenlive" in nle_davinci["skipped_duplicates"]
    assert "aegisub" in nle_davinci["skipped_duplicates"]

    # Case 2: Kdenlive installed (no DaVinci) -> satisfied & skips DaVinci, offers optional upgrade
    monkeypatch.setattr(preflight, "_detect_davinci_resolve", lambda: None)
    real_which = preflight.shutil.which
    monkeypatch.setattr(
        preflight.shutil,
        "which",
        lambda n: "/usr/bin/kdenlive" if n == "kdenlive" else (None if n in ("shotcut", "premiere") else real_which(n)),
    )
    nle_equiv = preflight._detect_nle_editor()
    assert nle_equiv["status"] == "ok"
    assert nle_equiv["satisfied_by"] == "kdenlive"
    assert "davinci_resolve" in nle_equiv["skipped_duplicates"]
    assert "davinciresolve" in nle_equiv["optional_upgrade"]["download_url"]


def test_hardware_aware_3d_selection_and_duplicate_skip(monkeypatch) -> None:
    high_hw = {
        "ram_total_gb": 32.0,
        "ram_available_gb": 20.0,
        "cpu_cores": 12,
        "gpu_detected": True,
        "gpu_name": "RTX 4080",
        "vram_gb": 16.0,
        "spec_tier": "high",
        "recommended_3d_engine": "blender",
        "reason": "high",
    }
    low_hw = {
        "ram_total_gb": 8.0,
        "ram_available_gb": 4.0,
        "cpu_cores": 4,
        "gpu_detected": False,
        "gpu_name": None,
        "vram_gb": None,
        "spec_tier": "low",
        "recommended_3d_engine": "bonedry_threejs",
        "reason": "low",
    }

    # 1) High spec, nothing installed -> recommends Blender
    preflight = _patch_engines(monkeypatch, plateforge=False, threejs=False)
    monkeypatch.setattr(preflight.shutil, "which", lambda n: None)
    res_hi = preflight._plate_engine_checks(high_hw)["previs_3d"]
    assert res_hi["status"] == "missing"
    assert res_hi["recommended_engine"] == "blender"
    assert "blender.org" in res_hi["download_url"]

    # 2) Low spec, nothing installed -> recommends BoneDry + Three.js
    res_lo = preflight._plate_engine_checks(low_hw)["previs_3d"]
    assert res_lo["status"] == "missing"
    assert res_lo["recommended_engine"] == "bonedry_threejs"

    # 3) Low spec with BoneDry installed -> satisfied, stays lightweight without Blender upgrade nag
    _patch_engines(monkeypatch, plateforge=True, threejs=False)
    res_lo_ok = preflight._plate_engine_checks(low_hw)["previs_3d"]
    assert res_lo_ok["status"] == "ok" and res_lo_ok["satisfied_by"] == "bonedry"
    assert "optional_upgrade" not in res_lo_ok

    # 4) High spec with BoneDry installed -> satisfied, suggests optional Blender upgrade
    res_hi_up = preflight._plate_engine_checks(high_hw)["previs_3d"]
    assert res_hi_up["status"] == "ok" and res_hi_up["satisfied_by"] == "bonedry"
    assert res_hi_up["optional_upgrade"]["name"] == "Blender"

    # 5) Functional 3D equivalent (UnrealEditor) already installed -> skips Blender
    _patch_engines(monkeypatch, plateforge=False, threejs=False)
    monkeypatch.setattr(preflight.shutil, "which", lambda n: "/opt/ue5/UnrealEditor" if n == "UnrealEditor" else None)
    res_ue = preflight._plate_engine_checks(high_hw)["previs_3d"]
    assert res_ue["status"] == "ok" and res_ue["satisfied_by"] == "unreal"
    assert "blender" in res_ue["skipped_duplicates"]


def test_speech_align_and_pdf_export_deduplication(monkeypatch) -> None:
    import importlib.util
    import preflight

    real_find = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda n, *a, **k: object() if n == "faster_whisper" else (None if n in ("whisperx", "whisper") else real_find(n, *a, **k)),
    )
    sp = preflight._detect_speech_align()
    assert sp["status"] == "ok" and sp["satisfied_by"] == "faster_whisper"
    assert set(sp["skipped_duplicates"]) == {"whisperx", "whisper"}

    real_which = preflight.shutil.which
    monkeypatch.setattr(
        preflight.shutil,
        "which",
        lambda n: "/usr/bin/chromium" if n == "chromium" else real_which(n),
    )
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda n, *a, **k: None if n == "weasyprint" else real_find(n, *a, **k),
    )
    pdf = preflight._detect_pdf_export()
    assert pdf["status"] == "ok" and pdf["satisfied_by"] == "chromium"
    assert "weasyprint" in pdf["skipped_duplicates"]


def test_onboarding_cli_flag_exit_code_and_output(monkeypatch, capsys) -> None:
    import preflight

    monkeypatch.setattr(preflight, "_detect_davinci_resolve", lambda: None)
    real_which = preflight.shutil.which
    monkeypatch.setattr(
        preflight.shutil,
        "which",
        lambda n: None if n in ("kdenlive", "shotcut", "premiere") else real_which(n),
    )
    rc = preflight.main(["--mode", "onboarding", "--onboarding"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "[BLOCKED]" in out
    assert "blackmagicdesign.com/products/davinciresolve" in out
