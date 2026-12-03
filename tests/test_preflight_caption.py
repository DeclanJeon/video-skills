"""caption 모드 preflight: 자막은 libass가 필요하고 Craft 설치는 필요 없다."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import preflight  # noqa: E402


def fake_ffmpeg(tmp_path, *, libass):
    body = "#!/bin/sh\nfor a in \"$@\"; do\n  case \"$a\" in\n" \
           "    -encoders) echo ' V..... libx264  H.264'; exit 0;;\n" \
           "    -filters) echo ' TSC drawtext  V->V  Draw text'"
    body += "\n               echo ' TSC ass       V->V  Render ASS'" if libass else ""
    body += "; exit 0;;\n  esac\ndone\nexit 1\n"
    path = tmp_path / "ffmpeg"
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)
    return path


def test_caption_mode_requires_libass_but_not_craft():
    required = preflight.MODE_REQUIREMENTS["caption"]
    assert "libass" in required
    assert "post_craft" not in required
    assert set(required) <= set(preflight.MODE_REQUIREMENTS["all"])


def test_missing_libass_fails_the_caption_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEO_SKILLS_FFMPEG", str(fake_ffmpeg(tmp_path, libass=False)))
    result = preflight.check_environment("caption")
    assert result["checks"]["libass"]["status"] == "missing"
    assert result["ok"] is False


def test_present_libass_allows_the_caption_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEO_SKILLS_FFMPEG", str(fake_ffmpeg(tmp_path, libass=True)))
    result = preflight.check_environment("caption")
    assert result["checks"]["libass"]["status"] == "ok"
    assert result["required"] == ["python3", "ffmpeg", "ffprobe", "libass"]


def test_core_mode_expectations_are_unchanged(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEO_SKILLS_FFMPEG", str(fake_ffmpeg(tmp_path, libass=True)))
    core = preflight.check_environment("core")
    assert core["required"] == ["python3", "ffmpeg", "ffprobe", "pillow", "korean_font"]
    assert "libass" in core["checks"]          # 새 검사는 보고만 하고 core 요구는 그대로다
