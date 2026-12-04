#!/usr/bin/env python3
"""Read-only environment preflight check for video-skills (never installs packages)."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

GPL_CANDIDATES = (
    Path.home() / ".local" / "opt" / "ffmpeg-gpl" / "ffmpeg",
    Path("/usr/bin/ffmpeg"),
)

MODE_REQUIREMENTS = {
    "core": ("python3", "ffmpeg", "ffprobe", "pillow", "korean_font"),
    "caption": ("python3", "ffmpeg", "ffprobe", "libass"),   # 완성 영상 + 자막 단독. Craft 설치 불필요
    "remix": ("python3", "ffmpeg", "ffprobe", "pillow", "korean_font", "flucto"),
    "tts": ("python3", "ffmpeg", "ffprobe", "pillow", "korean_font", "whisper"),
    "post": ("python3", "ffmpeg", "ffprobe", "post_craft"),
    "previs_v2v": ("python3", "ffmpeg", "ffprobe", "blender", "gflow", "opencv"),   # DES-35 컷 단위 3D 프리비즈 → V2V. colab은 선택(보고만)
    "all": ("python3", "ffmpeg", "ffprobe", "libass", "pillow", "korean_font", "flucto", "whisper", "post_craft"),
}


def _probe_ffmpeg(binary: str) -> dict:
    enc_p = subprocess.run([binary, "-hide_banner", "-encoders"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    flt_p = subprocess.run([binary, "-hide_banner", "-filters"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    enc = enc_p.stdout if enc_p.returncode == 0 else ""
    flt = flt_p.stdout if flt_p.returncode == 0 else ""
    return {
        "path": binary,
        "libx264": bool(re.search(r"\blibx264\b", enc)),
        "libopenh264": bool(re.search(r"\blibopenh264\b", enc)),
        "libass": bool(re.search(r"\bass\b", flt)),
        "freetype": bool(re.search(r"\bdrawtext\b", flt)),
    }


def check_environment(mode: str = "core") -> dict:
    checks: dict[str, dict] = {}

    # python3
    ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    checks["python3"] = {"status": "ok" if sys.version_info >= (3, 10) else "fail", "version": ver}

    # ffmpeg
    env_ff = os.environ.get("VIDEO_SKILLS_FFMPEG")
    path_ff = shutil.which("ffmpeg")
    active_ff = env_ff or path_ff
    if not active_ff:
        checks["ffmpeg"] = {"status": "missing"}
    else:
        info = _probe_ffmpeg(active_ff)
        gpl_cand = None
        if not info["libx264"]:
            for cand in GPL_CANDIDATES:
                if cand.is_file() and os.access(cand, os.X_OK):
                    cinfo = _probe_ffmpeg(str(cand))
                    if cinfo["libx264"]:
                        gpl_cand = str(cand)
                        break
        ff_status = "ok" if info["libx264"] else "degraded_encoder"
        entry: dict = {"status": ff_status, **info}
        if gpl_cand:
            entry["gpl_candidate"] = gpl_cand
            entry["recommended_path_fix"] = f'export PATH="{Path(gpl_cand).parent}:$PATH"'
        checks["ffmpeg"] = entry

    # libass (자막 단독 경로의 실제 전제. ffmpeg 항목과 별도로 top-level 에 노출한다)
    checks["libass"] = {"status": "ok" if checks["ffmpeg"].get("libass") else "missing"}

    # ffprobe
    ffp = shutil.which("ffprobe")
    checks["ffprobe"] = {"status": "ok" if ffp else "missing", "path": ffp}

    # pillow
    try:
        import PIL  # type: ignore[import-not-found]
        checks["pillow"] = {"status": "ok", "version": getattr(PIL, "__version__", "unknown")}
    except ImportError:
        checks["pillow"] = {"status": "missing"}

    # korean_font
    fc = shutil.which("fc-list")
    if fc:
        p = subprocess.run([fc, ":lang=ko", "family"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        families = [line.strip() for line in p.stdout.splitlines() if line.strip()]
        checks["korean_font"] = {"status": "ok" if families else "missing", "sample": families[:3]}
    else:
        checks["korean_font"] = {"status": "unknown", "reason": "fc-list not found"}

    # flucto
    fl = shutil.which("flucto")
    if fl:
        vp = subprocess.run([fl, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        checks["flucto"] = {"status": "ok", "path": fl, "version": vp.stdout.strip()}
    else:
        checks["flucto"] = {"status": "missing"}

    # whisper
    w_spec = importlib.util.find_spec("whisper")
    checks["whisper"] = {"status": "ok" if w_spec is not None else "missing"}

    # previs_v2v tools (DES-35): blender/gflow required for the mode, colab optional
    for tool in ("blender", "gflow", "colab"):
        found = shutil.which(tool)
        checks[tool] = {"status": "ok", "path": found} if found else {"status": "missing"}
    checks["opencv"] = {"status": "ok" if importlib.util.find_spec("cv2") is not None else "missing"}

    # post_craft
    crafts = {name: shutil.which(name) for name in ("filmcraft", "soundcraft", "effectcraft")}
    checks["post_craft"] = {
        "status": "ok" if all(crafts.values()) else "partial",
        "binaries": crafts,
    }

    req_keys = MODE_REQUIREMENTS[mode]
    ok = all(checks[k]["status"] == "ok" for k in req_keys)
    return {"ok": ok, "mode": mode, "required": list(req_keys), "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=tuple(MODE_REQUIREMENTS), default="core")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    res = check_environment(args.mode)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else res)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
