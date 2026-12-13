"""Keep the public package version synchronized across the three skill packages."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PACKAGES = ("video-preproduction-skills", "video-production-skills", "video-postproduction-skills")


def test_manifest_versions_are_synchronized() -> None:
    versions = {
        package: json.loads((ROOT / package / "manifest.json").read_text(encoding="utf-8"))["version"]
        for package in PACKAGES
    }
    assert len(set(versions.values())) == 1, versions


def test_python_package_versions_match_their_manifests() -> None:
    for package in ("video-production-skills", "video-postproduction-skills"):
        manifest = json.loads((ROOT / package / "manifest.json").read_text(encoding="utf-8"))
        pyproject = tomllib.loads((ROOT / package / "pyproject.toml").read_text(encoding="utf-8"))
        assert pyproject["project"]["version"] == manifest["version"]
