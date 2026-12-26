#!/usr/bin/env python3
"""Read-only environment preflight and startup onboarding gate for video-skills.

Never installs packages or modifies the host system. Checks required functional
slots (including the ArtCraft 3-app native postproduction suite: FilmCraft,
EffectCraft, SoundCraft), skips redundant tools when a functional equivalent is
already installed, probes hardware specs to choose Blender vs BoneDry+Three.js
for 3D pre-vis, and returns official download URLs + install commands for any
missing required slot.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

GPL_CANDIDATES = (
    Path.home() / ".local" / "opt" / "ffmpeg-gpl" / "ffmpeg",
    Path("/usr/bin/ffmpeg"),
)

ARTCRAFT_URL = "https://getartcraft.com/"

# Canonical official download links & install commands (never auto-executed).
TOOL_CATALOG: dict[str, dict[str, Any]] = {
    "python3": {
        "label": "Python 3.12+ (최소 3.10+)",
        "role": "video-skills 전체 스크립트·CLI 실행 런타임",
        "download_url": "https://www.python.org/downloads/",
        "install_cmd": "https://www.python.org/downloads/ 에서 Python 3.12 이상 설치",
        "equivalents": [],
    },
    "pyyaml": {
        "label": "PyYAML (yaml)",
        "role": "연출 레시피·장르 카드·백엔드 레지스트리·QA 규칙 파싱",
        "download_url": "https://pypi.org/project/PyYAML/",
        "install_cmd": "pip install pyyaml",
        "equivalents": [],
    },
    "pillow": {
        "label": "Pillow (PIL)",
        "role": "콘택트 시트·썸네일·시각 QA 이미지 처리",
        "download_url": "https://python-pillow.org/",
        "install_cmd": "pip install pillow",
        "equivalents": [],
    },
    "pydantic": {
        "label": "Pydantic v2",
        "role": "프로덕션/포스트프로덕션 스키마 계약 검증",
        "download_url": "https://docs.pydantic.dev/",
        "install_cmd": "pip install pydantic",
        "equivalents": [],
    },
    "typer": {
        "label": "Typer",
        "role": "프로덕션/포스트프로덕션 CLI 진입점 실행",
        "download_url": "https://typer.tiangolo.com/",
        "install_cmd": "pip install typer",
        "equivalents": [],
    },
    "numpy": {
        "label": "NumPy",
        "role": "오디오 파형·시각 분석·리듬/모션 수치 계산",
        "download_url": "https://numpy.org/",
        "install_cmd": "pip install numpy",
        "equivalents": [],
    },
    "ffmpeg": {
        "label": "FFmpeg (GPL: libx264, libass, freetype 포함)",
        "role": "자동 컷편집·트랜지션·자막 번인·색보정·-14 LUFS 마스터링",
        "download_url": "https://ffmpeg.org/download.html",
        "install_cmd": "sudo apt install ffmpeg  # 또는 https://ffmpeg.org/download.html",
        "equivalents": [],
    },
    "ffprobe": {
        "label": "FFprobe",
        "role": "영상 해상도·FPS·색공간·오디오 스트림 정밀 프로브",
        "download_url": "https://ffmpeg.org/download.html",
        "install_cmd": "FFmpeg 패키지에 동봉됨 (https://ffmpeg.org/download.html)",
        "equivalents": [],
    },
    "libass": {
        "label": "FFmpeg libass 필터",
        "role": "ASS 정밀 자막 자동 렌더링·번인 (Aegisub 대체)",
        "download_url": "https://ffmpeg.org/download.html",
        "install_cmd": "libass가 포함된 FFmpeg 빌드 설치 (https://ffmpeg.org/download.html)",
        "equivalents": [],
    },
    "korean_font": {
        "label": "한글 폰트 (NanumSquare Neo 또는 Noto Sans CJK KR 중 택 1)",
        "role": "자막·배너 한글 깨짐(□) 방지",
        "download_url": "https://fonts.google.com/noto/specimen/Noto+Sans+KR",
        "install_cmd": "sudo apt install fonts-noto-cjk  # 또는 https://campaign.naver.com/nanumsquare_neo/",
        "equivalents": ["NanumSquare Neo", "Noto Sans CJK KR"],
    },
    "nle_editor": {
        "label": "ArtCraft FilmCraft (공식 권장 NLE 편집기 · filmcraft-cli)",
        "role": "Premiere급 타임라인 편집·스코프·헤드리스 CLI 자동 조립 — 기능 중복 NLE가 이미 있으면 스킵",
        "download_url": ARTCRAFT_URL,
        "install_cmd": f"{ARTCRAFT_URL} (ArtCraft Launcher) 에서 FilmCraft 설치",
        "equivalents": ["filmcraft", "kdenlive", "shotcut", "premiere", "finalcut"],
    },
    "vfx_compositor": {
        "label": "ArtCraft EffectCraft (공식 권장 모션·VFX 합성기 · effectcraft-cli)",
        "role": "After Effects급 네이티브 RGBA 합성·모션/자막 플레이트 자동 렌더 — 기능 중복 툴 기설치 시 스킵",
        "download_url": ARTCRAFT_URL,
        "install_cmd": f"{ARTCRAFT_URL} (ArtCraft Launcher) 에서 EffectCraft 설치",
        "equivalents": ["effectcraft", "aftereffects", "natron"],
    },
    "audio_daw": {
        "label": "ArtCraft SoundCraft (공식 권장 오디오 DAW · soundcraft-cli)",
        "role": "멀티트랙 오디오 세션·큐·페이더·바운스·파형 검증 자동화 — 기능 중복 DAW 기설치 시 스킵",
        "download_url": ARTCRAFT_URL,
        "install_cmd": f"{ARTCRAFT_URL} (ArtCraft Launcher) 에서 SoundCraft 설치",
        "equivalents": ["soundcraft", "reaper", "ardour", "audacity"],
    },
    "speech_align": {
        "label": "음성-자막 단어 정렬기 (faster-whisper 권장, 택 1)",
        "role": "대사/나레이션 단어별 밀리초 타임스탬프 추출 및 자막·립싱크 싱크",
        "download_url": "https://github.com/SYSTRAN/faster-whisper",
        "install_cmd": "pip install faster-whisper  # (또는 whisperx / openai-whisper 중 택 1)",
        "equivalents": ["faster_whisper", "whisperx", "whisper"],
    },
    "whisper": {
        "label": "음성-자막 단어 정렬기 (faster-whisper / whisperx / openai-whisper 택 1)",
        "role": "대사/나레이션 단어별 타임스탬프 추출",
        "download_url": "https://github.com/SYSTRAN/faster-whisper",
        "install_cmd": "pip install faster-whisper",
        "equivalents": ["faster_whisper", "whisperx", "whisper"],
    },
    "flucto": {
        "label": "Flucto CLI (yt-dlp 동봉)",
        "role": "유튜브·SNS 리서치·짜집기 소재 수집 및 자막 추출",
        "download_url": "https://github.com/DeclanJeon/flucto",
        "install_cmd": "https://github.com/DeclanJeon/flucto 설치 가이드 참고",
        "equivalents": [],
    },
    "node": {
        "label": "Node.js 18+",
        "role": "코드 기반 2D 모션그래픽(R-CODE-MOTION) 및 Three.js 프리비즈 실행",
        "download_url": "https://nodejs.org/",
        "install_cmd": "https://nodejs.org/ 에서 LTS 버전 설치",
        "equivalents": [],
    },
    "remotion": {
        "label": "Remotion CLI (npx remotion)",
        "role": "React 코드 기반 모션그래픽·동적 자막·인포그래픽 자동 렌더링",
        "download_url": "https://www.remotion.dev/docs/",
        "install_cmd": "npm install -g @remotion/cli  # 또는 프로젝트 내 npx remotion",
        "equivalents": [],
    },
    "opentimelineio": {
        "label": "OpenTimelineIO (OTIO)",
        "role": "Python 스크립트 → 외부 NLE 손실 없는 .otio/.xml 타임라인 교환",
        "download_url": "https://opentimelineio.readthedocs.io/",
        "install_cmd": "pip install opentimelineio",
        "equivalents": [],
    },
    "pdf_export": {
        "label": "PDF 렌더러 (Chromium/Chrome 또는 WeasyPrint 중 택 1)",
        "role": "트리트먼트·무드보드·콘티 룩북 PDF 일괄 출력",
        "download_url": "https://www.chromium.org/getting-involved/download-chromium/",
        "install_cmd": "pip install weasyprint  # 또는 Chromium/Google Chrome 설치 (택 1)",
        "equivalents": ["chromium", "google-chrome", "weasyprint"],
    },
    "opencv": {
        "label": "OpenCV (opencv-python-headless)",
        "role": "3D 프리비즈 카메라 일치 측정 및 프레임 분석",
        "download_url": "https://pypi.org/project/opencv-python-headless/",
        "install_cmd": "pip install opencv-python-headless",
        "equivalents": [],
    },
    "plate_engine": {
        "label": "3D 프리비즈 엔진 (고사양: Blender / 저사양: BoneDry + Three.js)",
        "role": "3D 블로킹·가상 카메라·Depth/Canny 멀티패스·모캡 플레이트 생성",
        "download_url": "https://www.blender.org/download/",
        "install_cmd": "고사양: https://www.blender.org/download/ | 저사양: bash scripts/previs_v2v/build_plateforge.sh",
        "equivalents": ["blender", "bonedry", "threejs", "unreal", "maya", "houdini", "cinema4d"],
    },
    "previs_3d": {
        "label": "3D 프리비즈 엔진 (사양 기반 자동 선택: Blender vs BoneDry+Three.js)",
        "role": "3D 블로킹·가상 카메라·모캡 플레이트 — 동급 3D 툴이 이미 있으면 자동 스킵",
        "download_url": "https://www.blender.org/download/",
        "install_cmd": "고사양: https://www.blender.org/download/ | 저사양: bash scripts/previs_v2v/build_plateforge.sh",
        "equivalents": ["blender", "unreal", "maya", "houdini", "cinema4d", "bonedry", "threejs"],
    },
    "previs_host": {
        "label": "AI 생성 호스트 (gflow / dreamina-canvas / MCP 중 택 1)",
        "role": "프리비즈 V2V 및 영상/이미지 생성 실행 호스트",
        "download_url": "https://github.com/ffroliva/gflow-cli",
        "install_cmd": "gflow / dreamina-canvas CLI 또는 연결된 MCP(newtake/wavespeed/openart 등) 중 1개 준비",
        "equivalents": ["gflow", "dreamina-canvas", "newtake_mcp"],
    },
    "post_craft": {
        "label": "ArtCraft 3종 CLI (filmcraft-cli, effectcraft-cli, soundcraft-cli)",
        "role": "후반 네이티브 헤드리스 편집·합성·오디오 믹싱 (https://getartcraft.com/)",
        "download_url": ARTCRAFT_URL,
        "install_cmd": f"{ARTCRAFT_URL} 에서 ArtCraft (FilmCraft, EffectCraft, SoundCraft) 설치",
        "equivalents": [],
    },
    "scenedetect": {
        "label": "PySceneDetect (선택)",
        "role": "기존 영상 자동 컷/씬 분할 분석",
        "download_url": "https://www.scenedetect.com/",
        "install_cmd": "pip install 'scenedetect[opencv]'",
        "equivalents": [],
    },
}

MODE_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    # Legacy core/caption/previs_v2v exact tuples preserved for backward compatibility.
    "core": ("python3", "ffmpeg", "ffprobe", "pillow", "korean_font"),
    "caption": ("python3", "ffmpeg", "ffprobe", "libass"),  # 완성 영상 + 자막 단독. Craft 설치 불필요
    "remix": ("python3", "ffmpeg", "ffprobe", "pillow", "korean_font", "flucto"),
    "tts": ("python3", "ffmpeg", "ffprobe", "pillow", "korean_font", "speech_align"),
    "post": ("python3", "ffmpeg", "ffprobe", "post_craft"),
    "previs_v2v": ("python3", "ffmpeg", "ffprobe", "plate_engine", "previs_host", "opencv"),
    "all": ("python3", "ffmpeg", "ffprobe", "libass", "pillow", "korean_font", "flucto", "speech_align", "post_craft"),
    # Canonical startup onboarding gate: requires core Python deps + FFmpeg + font + ArtCraft 3-app suite (or functional equivalents).
    "onboarding": (
        "python3",
        "pyyaml",
        "pillow",
        "pydantic",
        "typer",
        "numpy",
        "ffmpeg",
        "ffprobe",
        "libass",
        "korean_font",
        "nle_editor",
        "vfx_compositor",
        "audio_daw",
    ),
    "code_motion": ("python3", "ffmpeg", "ffprobe", "node", "remotion"),
    "preprod_pdf": ("python3", "pdf_export"),
    "nle_handoff": ("python3", "opentimelineio", "nle_editor"),
    "studio_optional": ("python3", "ffmpeg", "ffprobe", "nle_editor", "vfx_compositor", "audio_daw", "previs_3d"),
}


def _probe_hardware() -> dict[str, Any]:
    """Read-only hardware probe for 3D engine selection (Blender vs BoneDry+Three.js)."""
    ram_total_gb: float | None = None
    ram_available_gb: float | None = None
    try:
        meminfo = Path("/proc/meminfo").read_text(encoding="utf-8")
        for line in meminfo.splitlines():
            if line.startswith("MemTotal:"):
                ram_total_gb = round(int(line.split()[1]) / 1e6, 2)
            elif line.startswith("MemAvailable:"):
                ram_available_gb = round(int(line.split()[1]) / 1e6, 2)
    except OSError:
        if platform.system() == "Darwin":
            try:
                p = subprocess.run(["sysctl", "-n", "hw.memsize"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=2)
                if p.returncode == 0 and p.stdout.strip().isdigit():
                    ram_total_gb = round(int(p.stdout.strip()) / 1e9, 2)
            except (OSError, subprocess.SubprocessError):
                pass

    cpu_cores = os.cpu_count() or 1
    gpu_detected = False
    gpu_name: str | None = None
    vram_gb: float | None = None

    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            p = subprocess.run(
                [nvidia_smi, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=2,
            )
            if p.returncode == 0 and p.stdout.strip():
                first = p.stdout.strip().splitlines()[0]
                parts = [seg.strip() for seg in first.split(",")]
                if parts:
                    gpu_detected = True
                    gpu_name = parts[0]
                    if len(parts) > 1:
                        try:
                            vram_gb = round(float(parts[1]) / 1024.0, 2)
                        except ValueError:
                            vram_gb = None
        except (OSError, subprocess.SubprocessError):
            pass

    if not gpu_detected and shutil.which("rocm-smi"):
        gpu_detected = True
        gpu_name = "AMD ROCm GPU"

    if not gpu_detected and platform.system() == "Darwin" and platform.machine() == "arm64":
        gpu_detected = True
        gpu_name = "Apple Silicon Unified GPU"
        if ram_total_gb is not None:
            vram_gb = round(ram_total_gb * 0.65, 2)

    high_gpu = (ram_total_gb or 0) >= 16.0 and gpu_detected and (vram_gb is None or vram_gb >= 4.0)
    high_cpu = (ram_total_gb or 0) >= 24.0 and cpu_cores >= 8
    spec_tier = "high" if (high_gpu or high_cpu) else "low"
    recommended_3d_engine = "blender" if spec_tier == "high" else "bonedry_threejs"
    reason = (
        f"충분한 사양 감지 (RAM {ram_total_gb}GB, CPU {cpu_cores}코어, GPU {gpu_name or 'CPU-high'}) → Blender 권장"
        if spec_tier == "high"
        else f"경량/저사양 환경 감지 (RAM {ram_total_gb}GB, CPU {cpu_cores}코어, GPU {'있음' if gpu_detected else '없음'}) → BoneDry + Three.js 권장"
    )
    return {
        "ram_total_gb": ram_total_gb,
        "ram_available_gb": ram_available_gb,
        "cpu_cores": cpu_cores,
        "gpu_detected": gpu_detected,
        "gpu_name": gpu_name,
        "vram_gb": vram_gb,
        "spec_tier": spec_tier,
        "recommended_3d_engine": recommended_3d_engine,
        "reason": reason,
    }


def _detect_artcraft_binary(name: str) -> str | None:
    """Detect ArtCraft native CLI or GUI binary (matches postproduction/environment/catalog.py)."""
    cli = f"{name}-cli"
    env_key = f"ARTCRAFT_{name.upper()}_BIN"
    env_bin = os.environ.get(env_key)
    if env_bin and Path(env_bin).exists():
        return env_bin
    for bin_name in (cli, name):
        found = shutil.which(bin_name)
        if found:
            return found
    title = {
        "filmcraft": "FilmCraft",
        "effectcraft": "EffectCraft",
        "soundcraft": "SoundCraft",
    }.get(name, name.title())
    candidates = (
        Path("/usr/bin") / cli,
        Path("/usr/local/bin") / cli,
        Path.home() / ".local/bin" / cli,
        Path("/opt") / name / cli,
        Path("/opt/ArtCraft") / name / cli,
        Path("/Applications") / f"{title}.app",
        Path("C:/Program Files/ArtCraft") / title / f"{cli}.exe",
    )
    for cand in candidates:
        if cand.exists():
            return str(cand)
    return None


def _detect_nle_editor() -> dict[str, Any]:
    """Check canonical NLE (ArtCraft FilmCraft) and functional equivalents (skip duplicates if any installed)."""
    filmcraft = _detect_artcraft_binary("filmcraft")
    equivalents: dict[str, str | None] = {
        "filmcraft": filmcraft,
        "kdenlive": shutil.which("kdenlive"),
        "shotcut": shutil.which("shotcut"),
        "premiere": (
            shutil.which("premiere")
            or (
                next((str(p) for p in Path("/Applications").glob("Adobe Premiere Pro*") if p.exists()), None)
                if Path("/Applications").is_dir()
                else None
            )
        ),
        "finalcut": (
            "/Applications/Final Cut Pro.app"
            if Path("/Applications/Final Cut Pro.app").exists()
            else None
        ),
    }
    installed = {k: v for k, v in equivalents.items() if v}
    all_redundant = ["kdenlive", "shotcut", "premiere", "finalcut", "davinci_resolve", "aegisub"]
    if filmcraft:
        return {
            "status": "ok",
            "satisfied_by": "filmcraft",
            "path": filmcraft,
            "installed": installed,
            "skipped_duplicates": [t for t in all_redundant if t not in installed],
            "note": "ArtCraft FilmCraft 감지됨 — 헤드리스 네이티브 편집 지원 및 중복 NLE 설치 스킵",
        }
    if installed:
        primary = next(iter(installed))
        return {
            "status": "ok",
            "satisfied_by": primary,
            "path": installed[primary],
            "installed": installed,
            "skipped_duplicates": ["filmcraft", *[t for t in all_redundant if t != primary]],
            "optional_upgrade": {
                "name": "ArtCraft FilmCraft",
                "download_url": ARTCRAFT_URL,
                "note": f"기능 중복 편집기({primary})가 이미 설치되어 추가 설치를 스킵했습니다. 단, 완전 헤드리스 CLI 자동 편집을 원하시면 ArtCraft FilmCraft({ARTCRAFT_URL}) 설치를 권장합니다.",
            },
        }
    return {
        "status": "missing",
        "satisfied_by": None,
        "installed": {},
        "recommended_default": "filmcraft",
        "download_url": ARTCRAFT_URL,
        "install_cmd": f"{ARTCRAFT_URL} (ArtCraft Launcher) 에서 FilmCraft 설치",
        "note": "편집기(NLE)가 설치되어 있지 않습니다. 공식 권장 ArtCraft FilmCraft를 설치해야 진행할 수 있습니다.",
    }


def _detect_vfx_compositor() -> dict[str, Any]:
    """Check canonical VFX/motion compositor (ArtCraft EffectCraft) and functional equivalents."""
    effectcraft = _detect_artcraft_binary("effectcraft")
    equivalents: dict[str, str | None] = {
        "effectcraft": effectcraft,
        "natron": shutil.which("Natron") or shutil.which("natron"),
        "aftereffects": (
            shutil.which("aftereffects")
            or (
                next((str(p) for p in Path("/Applications").glob("Adobe After Effects*") if p.exists()), None)
                if Path("/Applications").is_dir()
                else None
            )
        ),
    }
    installed = {k: v for k, v in equivalents.items() if v}
    all_redundant = ["natron", "aftereffects"]
    if effectcraft:
        return {
            "status": "ok",
            "satisfied_by": "effectcraft",
            "path": effectcraft,
            "installed": installed,
            "skipped_duplicates": [t for t in all_redundant if t not in installed],
            "note": "ArtCraft EffectCraft 감지됨 — 네이티브 RGBA 모션/VFX 합성 지원 및 중복 합성 툴 스킵",
        }
    if installed:
        primary = next(iter(installed))
        return {
            "status": "ok",
            "satisfied_by": primary,
            "path": installed[primary],
            "installed": installed,
            "skipped_duplicates": ["effectcraft", *[t for t in all_redundant if t != primary]],
            "optional_upgrade": {
                "name": "ArtCraft EffectCraft",
                "download_url": ARTCRAFT_URL,
                "note": f"기능 중복 합성기({primary})가 이미 설치되어 추가 설치를 스킵했습니다. 헤드리스 CLI 자동 합성을 원하시면 ArtCraft EffectCraft({ARTCRAFT_URL}) 설치를 권장합니다.",
            },
        }
    return {
        "status": "missing",
        "satisfied_by": None,
        "installed": {},
        "recommended_default": "effectcraft",
        "download_url": ARTCRAFT_URL,
        "install_cmd": f"{ARTCRAFT_URL} (ArtCraft Launcher) 에서 EffectCraft 설치",
        "note": "모션·VFX 합성기가 설치되어 있지 않습니다. 공식 권장 ArtCraft EffectCraft를 설치해야 진행할 수 있습니다.",
    }


def _detect_audio_daw() -> dict[str, Any]:
    """Check canonical audio DAW (ArtCraft SoundCraft) and functional equivalents."""
    soundcraft = _detect_artcraft_binary("soundcraft")
    equivalents: dict[str, str | None] = {
        "soundcraft": soundcraft,
        "reaper": shutil.which("reaper"),
        "ardour": shutil.which("ardour") or shutil.which("ardour8") or shutil.which("ardour7"),
        "audacity": shutil.which("audacity"),
    }
    installed = {k: v for k, v in equivalents.items() if v}
    all_redundant = ["reaper", "ardour", "audacity"]
    if soundcraft:
        return {
            "status": "ok",
            "satisfied_by": "soundcraft",
            "path": soundcraft,
            "installed": installed,
            "skipped_duplicates": [t for t in all_redundant if t not in installed],
            "note": "ArtCraft SoundCraft 감지됨 — 네이티브 멀티트랙 DAW 믹싱 지원 및 중복 DAW 스킵",
        }
    if installed:
        primary = next(iter(installed))
        return {
            "status": "ok",
            "satisfied_by": primary,
            "path": installed[primary],
            "installed": installed,
            "skipped_duplicates": ["soundcraft", *[t for t in all_redundant if t != primary]],
            "optional_upgrade": {
                "name": "ArtCraft SoundCraft",
                "download_url": ARTCRAFT_URL,
                "note": f"기능 중복 DAW({primary})가 이미 설치되어 추가 설치를 스킵했습니다. 헤드리스 CLI 자동 믹싱을 원하시면 ArtCraft SoundCraft({ARTCRAFT_URL}) 설치를 권장합니다.",
            },
        }
    return {
        "status": "missing",
        "satisfied_by": None,
        "installed": {},
        "recommended_default": "soundcraft",
        "download_url": ARTCRAFT_URL,
        "install_cmd": f"{ARTCRAFT_URL} (ArtCraft Launcher) 에서 SoundCraft 설치",
        "note": "오디오 DAW가 설치되어 있지 않습니다. 공식 권장 ArtCraft SoundCraft를 설치해야 진행할 수 있습니다.",
    }


def _plate_engine_checks(hw: dict[str, Any]) -> dict[str, Any]:
    """Check 3D pre-vis engines with duplicate-skip and hardware-aware recommendation."""
    pre_scripts = str(Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts")
    if pre_scripts not in sys.path:
        sys.path.insert(0, pre_scripts)
    bonedry: dict[str, Any]
    three: dict[str, Any]
    try:
        from previs_v2v import plate as plate_mod  # noqa: PLC0415

        try:
            bonedry = {"status": "ok", "path": str(plate_mod.find_plateforge())}
        except plate_mod.PlateRenderUnavailable as exc:
            bonedry = {"status": "missing", "reason": str(exc)}
        needs = plate_mod.threejs_status()
        three = (
            {"status": "ok"}
            if all(needs.values())
            else {"status": "missing", "missing": [k for k, ok in needs.items() if not ok]}
        )
    except ImportError as exc:
        bonedry = {"status": "missing", "reason": f"previs_v2v not importable: {exc}"}
        three = {"status": "missing", "reason": f"previs_v2v not importable: {exc}"}

    blender_bin = shutil.which("blender")
    blender = {"status": "ok", "path": blender_bin} if blender_bin else {"status": "missing"}

    other_3d_bins = {
        "unreal": shutil.which("UnrealEditor") or shutil.which("UE4Editor"),
        "maya": shutil.which("maya"),
        "houdini": shutil.which("houdini") or shutil.which("hython"),
        "cinema4d": shutil.which("Cinema 4D") or shutil.which("c4dpy"),
    }
    installed_other_3d = {k: v for k, v in other_3d_bins.items() if v}

    # Preserve exact priority order for plate_engine (`bonedry` -> `threejs` -> `blender`) for legacy tests.
    usable = [
        name
        for name, c in (("bonedry", bonedry), ("threejs", three), ("blender", blender))
        if c["status"] == "ok"
    ]
    plate_engine = {
        "status": "ok" if usable else "missing",
        "usable": usable,
        "default": usable[0] if usable else None,
        "hardware_recommended": hw["recommended_3d_engine"],
    }

    all_3d_duplicates = ["blender", "unreal", "maya", "houdini", "cinema4d", "krita", "storyboarder", "cascadeur"]
    if blender_bin:
        previs_3d: dict[str, Any] = {
            "status": "ok",
            "satisfied_by": "blender",
            "path": blender_bin,
            "hardware_spec_tier": hw["spec_tier"],
            "recommended_engine": hw["recommended_3d_engine"],
            "skipped_duplicates": [t for t in all_3d_duplicates if t != "blender"],
            "note": "Blender 설치됨 — 중복 3D/2D 콘티 툴(UE5, Krita, Storyboarder, Cascadeur) 스킵",
        }
    elif installed_other_3d:
        primary_3d = next(iter(installed_other_3d))
        previs_3d = {
            "status": "ok",
            "satisfied_by": primary_3d,
            "path": installed_other_3d[primary_3d],
            "hardware_spec_tier": hw["spec_tier"],
            "recommended_engine": hw["recommended_3d_engine"],
            "skipped_duplicates": [t for t in all_3d_duplicates if t != primary_3d],
            "optional_upgrade": {
                "name": "Blender",
                "download_url": "https://www.blender.org/download/",
                "note": f"동급 3D 툴({primary_3d})이 이미 설치되어 Blender 설치를 스킵했습니다. 원하시면 Blender를 별도로 설치할 수 있습니다.",
            },
        }
    elif usable:
        primary_light = usable[0]
        previs_3d = {
            "status": "ok",
            "satisfied_by": primary_light,
            "usable": usable,
            "hardware_spec_tier": hw["spec_tier"],
            "recommended_engine": hw["recommended_3d_engine"],
            "skipped_duplicates": [t for t in all_3d_duplicates if t != primary_light],
        }
        if hw["spec_tier"] == "high":
            previs_3d["optional_upgrade"] = {
                "name": "Blender",
                "download_url": "https://www.blender.org/download/",
                "note": "하드웨어 사양이 충분하므로 정밀 3D 멀티패스·카메라 프로젝션을 원하면 Blender로 전환을 권장합니다.",
            }
        else:
            previs_3d["note"] = "저사양 환경 감지 — 경량 엔진(BoneDry + Three.js) 유지를 권장합니다(Blender 불필요)."
    else:
        if hw["spec_tier"] == "high":
            previs_3d = {
                "status": "missing",
                "satisfied_by": None,
                "hardware_spec_tier": "high",
                "recommended_engine": "blender",
                "download_url": "https://www.blender.org/download/",
                "install_cmd": "https://www.blender.org/download/ 에서 Blender 설치 (원하지 않으면 경량 BoneDry+Three.js 사용 가능)",
            }
        else:
            previs_3d = {
                "status": "missing",
                "satisfied_by": None,
                "hardware_spec_tier": "low",
                "recommended_engine": "bonedry_threejs",
                "download_url": "https://nodejs.org/",
                "install_cmd": "저사양 환경: bash scripts/previs_v2v/build_plateforge.sh (BoneDry) 또는 Node.js+Three.js 설정",
            }

    return {
        "plateforge": bonedry,
        "threejs": three,
        "blender": blender,
        "plate_engine": plate_engine,
        "previs_3d": previs_3d,
    }


def _probe_ffmpeg(binary: str) -> dict[str, Any]:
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


def _check_python_pkg(mod_name: str, dist_label: str | None = None) -> dict[str, Any]:
    spec = importlib.util.find_spec(mod_name)
    if spec is None:
        return {"status": "missing"}
    version: str | None = None
    try:
        import importlib.metadata as _meta  # noqa: PLC0415

        version = _meta.version(dist_label or mod_name)
    except Exception:  # noqa: BLE001
        version = None
    out: dict[str, Any] = {"status": "ok"}
    if version:
        out["version"] = version
    return out


def _detect_speech_align() -> dict[str, Any]:
    """Deduplicated speech alignment slot: faster-whisper | whisperx | openai-whisper (any 1 suffices)."""
    candidates = ("faster_whisper", "whisperx", "whisper")
    installed = [name for name in candidates if importlib.util.find_spec(name) is not None]
    if installed:
        primary = installed[0]
        return {
            "status": "ok",
            "satisfied_by": primary,
            "installed": installed,
            "skipped_duplicates": [c for c in candidates if c not in installed],
        }
    return {
        "status": "missing",
        "satisfied_by": None,
        "installed": [],
        "recommended_default": "faster_whisper",
        "download_url": "https://github.com/SYSTRAN/faster-whisper",
        "install_cmd": "pip install faster-whisper",
    }


def _detect_pdf_export() -> dict[str, Any]:
    """Deduplicated PDF export slot: chromium/google-chrome OR weasyprint (any 1 suffices)."""
    chrome = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
    weasy = importlib.util.find_spec("weasyprint") is not None
    installed: list[str] = []
    if chrome:
        installed.append("chromium")
    if weasy:
        installed.append("weasyprint")
    if installed:
        primary = installed[0]
        return {
            "status": "ok",
            "satisfied_by": primary,
            "path": chrome if primary == "chromium" else None,
            "installed": installed,
            "skipped_duplicates": [c for c in ("chromium", "weasyprint") if c not in installed],
        }
    return {
        "status": "missing",
        "satisfied_by": None,
        "installed": [],
        "recommended_default": "weasyprint",
        "download_url": "https://www.chromium.org/getting-involved/download-chromium/",
        "install_cmd": "pip install weasyprint  # 또는 Chromium/Google Chrome 설치 (택 1)",
    }


def _detect_node_and_remotion() -> tuple[dict[str, Any], dict[str, Any]]:
    node_bin = shutil.which("node")
    node_entry: dict[str, Any]
    if not node_bin:
        node_entry = {"status": "missing"}
    else:
        vp = subprocess.run([node_bin, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        ver = vp.stdout.strip()
        major = 0
        m = re.match(r"v?(\d+)", ver)
        if m:
            major = int(m.group(1))
        node_entry = {
            "status": "ok" if major >= 18 else "fail",
            "path": node_bin,
            "version": ver,
        }

    remotion_bin = shutil.which("remotion")
    npx_bin = shutil.which("npx")
    if remotion_bin:
        remotion_entry: dict[str, Any] = {"status": "ok", "path": remotion_bin, "mode": "global"}
    elif npx_bin and node_entry.get("status") == "ok":
        remotion_entry = {"status": "ok", "path": npx_bin, "mode": "npx"}
    else:
        remotion_entry = {"status": "missing"}
    return node_entry, remotion_entry


def _build_onboarding_gate(
    mode: str,
    req_keys: tuple[str, ...],
    checks: dict[str, dict[str, Any]],
    hw: dict[str, Any],
) -> dict[str, Any]:
    missing_required: list[dict[str, Any]] = []
    skipped_duplicates: list[dict[str, Any]] = []

    for key in req_keys:
        entry = checks[key]
        if entry.get("status") != "ok":
            meta = TOOL_CATALOG.get(key, {})
            missing_required.append(
                {
                    "key": key,
                    "label": meta.get("label", key),
                    "role": meta.get("role", ""),
                    "status": entry.get("status", "missing"),
                    "download_url": entry.get("download_url") or meta.get("download_url", ""),
                    "install_cmd": entry.get("install_cmd")
                    or entry.get("recommended_path_fix")
                    or meta.get("install_cmd", ""),
                    "equivalents": meta.get("equivalents", []),
                }
            )
        elif entry.get("skipped_duplicates"):
            skipped_duplicates.append(
                {
                    "slot": key,
                    "satisfied_by": entry.get("satisfied_by"),
                    "skipped": entry["skipped_duplicates"],
                }
            )

    for opt_key in ("nle_editor", "vfx_compositor", "audio_daw", "previs_3d", "speech_align", "pdf_export"):
        if opt_key not in req_keys and checks.get(opt_key, {}).get("skipped_duplicates"):
            skipped_duplicates.append(
                {
                    "slot": opt_key,
                    "satisfied_by": checks[opt_key].get("satisfied_by"),
                    "skipped": checks[opt_key]["skipped_duplicates"],
                }
            )

    ready = len(missing_required) == 0
    lines: list[str] = []
    if ready:
        lines.append(f"[PASS] video-skills 사전 점검 통과 (mode={mode}) — 모든 필수 소프트웨어가 준비되어 작업을 시작할 수 있습니다.")
        if skipped_duplicates:
            lines.append("• 기능 중복 자동 스킵:")
            for item in skipped_duplicates:
                lines.append(
                    f"  - {item['slot']}: `{item['satisfied_by']}` 감지 → 중복 툴({', '.join(item['skipped'][:5])}) 설치 스킵"
                )
        lines.append(f"• 3D 프리비즈 사양 판정: {hw['reason']}")
    else:
        lines.append(
            f"[BLOCKED] video-skills 실행 전 필수 소프트웨어 미설치 항목이 {len(missing_required)}개 있습니다."
        )
        lines.append("아래 소프트웨어가 설치되어 있는지 확인해 주세요. 모두 설치된 뒤 다시 점검해야 video-skills가 작동합니다:")
        for idx, item in enumerate(missing_required, start=1):
            lines.append(f"{idx}. {item['label']} ({item['key']}) — {item['role']}")
            if item["download_url"]:
                lines.append(f"   - 공식 사이트: {item['download_url']}")
            if item["install_cmd"]:
                lines.append(f"   - 설치 방법: {item['install_cmd']}")
        if skipped_duplicates:
            lines.append("• 이미 설치된 기능 중복 툴로 자동 스킵된 슬롯:")
            for item in skipped_duplicates:
                lines.append(f"  - {item['slot']}: `{item['satisfied_by']}` 사용 (중복 설치 불필요)")
        lines.append(f"• 3D 프리비즈 사양 판정: {hw['reason']}")
        lines.append("설치가 완료되면 알려주세요. `python3 scripts/preflight.py --mode onboarding --json` 재확인 후 바로 시작합니다.")

    return {
        "ready_to_run": ready,
        "action": "PROCEED" if ready else "BLOCK_AND_ASK_USER_TO_INSTALL",
        "missing_count": len(missing_required),
        "missing_required": missing_required,
        "skipped_duplicates": skipped_duplicates,
        "hardware_3d_recommendation": {
            "spec_tier": hw["spec_tier"],
            "recommended_engine": hw["recommended_3d_engine"],
            "reason": hw["reason"],
            "optional_blender_url": "https://www.blender.org/download/",
        },
        "user_prompt_ko": "\n".join(lines),
    }


def check_environment(mode: str = "core") -> dict[str, Any]:
    checks: dict[str, dict[str, Any]] = {}
    hw = _probe_hardware()

    # python3
    ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    checks["python3"] = {
        "status": "ok" if sys.version_info >= (3, 10) else "fail",
        "version": ver,
        "recommended_min": "3.12",
    }

    # Core Python libraries actually required by video-skills scripts
    checks["pyyaml"] = _check_python_pkg("yaml", "PyYAML")
    checks["pydantic"] = _check_python_pkg("pydantic", "pydantic")
    checks["typer"] = _check_python_pkg("typer", "typer")
    checks["numpy"] = _check_python_pkg("numpy", "numpy")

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
        entry: dict[str, Any] = {"status": ff_status, **info}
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

    # korean_font (any installed Korean font satisfies the slot; skip other Korean fonts)
    fc = shutil.which("fc-list")
    if fc:
        p = subprocess.run([fc, ":lang=ko", "family"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        families = sorted({line.strip() for line in p.stdout.splitlines() if line.strip()})
        checks["korean_font"] = (
            {
                "status": "ok",
                "satisfied_by": families[0],
                "sample": families[:3],
                "skipped_duplicates": ["NanumSquare Neo / Noto Sans CJK KR 추가 설치 불필요"],
            }
            if families
            else {"status": "missing", "sample": []}
        )
    else:
        checks["korean_font"] = {"status": "unknown", "reason": "fc-list not found"}

    # ArtCraft 3-app postproduction slots (FilmCraft / EffectCraft / SoundCraft; skip if functional equivalent exists)
    checks["nle_editor"] = _detect_nle_editor()
    checks["vfx_compositor"] = _detect_vfx_compositor()
    checks["audio_daw"] = _detect_audio_daw()

    # flucto
    fl = shutil.which("flucto")
    if fl:
        vp = subprocess.run([fl, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        checks["flucto"] = {
            "status": "ok",
            "path": fl,
            "version": vp.stdout.strip(),
            "skipped_duplicates": ["yt-dlp (flucto 동봉)"],
        }
    else:
        checks["flucto"] = {"status": "missing"}

    # Speech alignment (deduplicated: faster_whisper | whisperx | whisper)
    speech_align = _detect_speech_align()
    checks["speech_align"] = speech_align
    checks["whisper"] = {
        "status": speech_align["status"],
        "satisfied_by": speech_align.get("satisfied_by"),
        "installed": speech_align.get("installed", []),
    }

    # Code motion (R-CODE-MOTION): Node.js 18+ & Remotion
    node_entry, remotion_entry = _detect_node_and_remotion()
    checks["node"] = node_entry
    checks["remotion"] = remotion_entry

    # NLE interchange & PDF export & scene detect & optional local AI tools
    checks["opentimelineio"] = _check_python_pkg("opentimelineio", "OpenTimelineIO")
    checks["pdf_export"] = _detect_pdf_export()
    checks["scenedetect"] = _check_python_pkg("scenedetect", "scenedetect")
    checks["deepfilternet"] = {
        "status": "ok" if (shutil.which("deepFilter") or importlib.util.find_spec("df") is not None) else "missing"
    }
    checks["comfyui"] = {
        "status": "ok" if (shutil.which("comfy") or os.environ.get("COMFYUI_URL")) else "missing",
        "note": "선택형 로컬 GPU AI 허브 (클라우드 MCP/API 사용 시 불필요)",
    }

    # previs_v2v tools (DES-35/81/82): any supported host + one plate engine required for the mode, colab optional
    for tool in ("gflow", "dreamina-canvas", "colab"):
        found = shutil.which(tool)
        checks[tool] = {"status": "ok", "path": found} if found else {"status": "missing"}
    checks["newtake_mcp"] = {"status": "manual", "detail": "dispatch prepared MCP envelope via active host"}
    usable_hosts = [h for h in ("gflow", "dreamina-canvas") if checks[h]["status"] == "ok"]
    checks["previs_host"] = {
        "status": "ok" if usable_hosts else "missing",
        "usable": usable_hosts,
        "manual": ["newtake_mcp"],
    }
    checks.update(_plate_engine_checks(hw))
    checks["opencv"] = {"status": "ok" if importlib.util.find_spec("cv2") is not None else "missing"}

    # post_craft: ArtCraft 3-app native CLIs (filmcraft-cli / effectcraft-cli / soundcraft-cli)
    crafts = {name: _detect_artcraft_binary(name) for name in ("filmcraft", "soundcraft", "effectcraft")}
    checks["post_craft"] = {
        "status": "ok" if all(crafts.values()) else "partial",
        "binaries": crafts,
        "download_url": ARTCRAFT_URL,
    }

    req_keys = MODE_REQUIREMENTS[mode]
    # W9: resource guards — advisory (never flips ok), because requirements vary by project size.
    resources: dict[str, Any] = {}
    if hw["ram_available_gb"] is not None:
        avail_gb = hw["ram_available_gb"]
        resources["mem_available_gb"] = avail_gb
        resources["mem_status"] = "ok" if avail_gb >= 4.0 else ("low" if avail_gb >= 2.0 else "critical")
    else:
        resources["mem_status"] = "unknown"
    try:
        usage = shutil.disk_usage(Path.cwd())
        resources["disk_free_gb"] = round(usage.free / 1e9, 2)
        resources["disk_status"] = "ok" if usage.free >= 10e9 else ("low" if usage.free >= 3e9 else "critical")
    except OSError:
        resources["disk_status"] = "unknown"
    if mode in ("post", "all", "core", "onboarding"):
        resources["advisory_note"] = "code-motion renders cache frames in RAM; keep >=4GB free for 1080p sequences"
    checks["resources"] = {"status": resources.get("mem_status", "unknown"), **resources}

    ok = all(checks[k]["status"] == "ok" for k in req_keys)
    onboarding_gate = _build_onboarding_gate(mode, req_keys, checks, hw)
    return {
        "ok": ok,
        "ready_to_run": ok,
        "mode": mode,
        "required": list(req_keys),
        "hardware": hw,
        "onboarding_gate": onboarding_gate,
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=tuple(MODE_REQUIREMENTS), default="core")
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--onboarding",
        action="store_true",
        help="Print human-readable Korean startup onboarding gate checklist with official download links.",
    )
    args = parser.parse_args(argv)
    res = check_environment(args.mode)
    if args.onboarding:
        print(res["onboarding_gate"]["user_prompt_ko"])
    elif args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(res)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
