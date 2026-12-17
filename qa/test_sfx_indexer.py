"""B6: SFX indexer — scan/probe/categorize, three license guards, search filters."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
CLI = [sys.executable, str(ROOT / "scripts/sfx_indexer.py")]

from sfx_indexer import scan  # noqa: E402

import pytest


def cli(*args) -> subprocess.CompletedProcess:
    return subprocess.run([*CLI, *[str(a) for a in args]], capture_output=True, text=True, timeout=300)


@pytest.fixture()
def soundlib(tmp_path: Path) -> Path:
    lib = tmp_path / "Sonniss"
    (lib / "Impacts").mkdir(parents=True)
    (lib / "Whooshes").mkdir(parents=True)
    for name, freq in (("Impacts/GDC_Impact_Hit_01.wav", 180), ("Whooshes/GDC_Whoosh_Fast_02.wav", 880)):
        target = lib / name
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration=1.5",
                        "-ar", "48000", str(target)], capture_output=True, check=True)
    return lib


def test_scan_builds_registry_with_metadata_and_categories(soundlib: Path, tmp_path: Path):
    out = tmp_path / "registry.json"
    done = cli("scan", soundlib, "--out", out, "--license-ref", "REF-SONNISS-001",
               "--license-evidence", "REF-SONNISS-001-terms@v1")
    assert done.returncode == 0, done.stderr
    registry = json.loads(out.read_text())
    assert registry["count"] == 2
    for record in registry["records"]:
        assert record["no_ml_training"] is True, "guard 3: ML training is always forbidden"
        assert record["usage"] == "sync-in-finished-video-only"
        assert record["license"]["status"] == "cleared"
        assert record["measured"]["sample_rate"] == 48000
    by_id = {r["sfx_id"]: r for r in registry["records"]}
    assert any("impact" in r["categories"] for r in by_id.values())
    assert any("whoosh" in r["categories"] for r in by_id.values())


def test_scan_inside_repository_is_refused():
    with pytest.raises(SystemExit, match="never be committed"):
        scan(ROOT / "scripts", Path("/tmp/x.json"), license_ref=None, source="test")


def test_unlicensed_records_without_attestation(soundlib: Path, tmp_path: Path):
    out = tmp_path / "registry.json"
    done = cli("scan", soundlib, "--out", out)
    assert done.returncode == 0
    registry = json.loads(out.read_text())
    assert all(r["license"]["status"] == "unlicensed" for r in registry["records"])


def test_bare_license_ref_is_attested_not_cleared(soundlib: Path, tmp_path: Path):
    # Round 15: "--license-ref trust me" alone must not produce cleared.
    out = tmp_path / "registry.json"
    cli("scan", soundlib, "--out", out, "--license-ref", "trust me")
    registry = json.loads(out.read_text())
    assert all(r["license"]["status"] == "attested" for r in registry["records"])


def test_search_defaults_to_licensed_only(soundlib: Path, tmp_path: Path):
    out = tmp_path / "registry.json"
    cli("scan", soundlib, "--out", out)  # unlicensed
    done = cli("search", out, "--category", "whoosh")
    assert json.loads(done.stdout)["count"] == 0, "unlicensed must not show by default"
    done = cli("search", out, "--category", "whoosh", "--no-licensed-only")
    assert json.loads(done.stdout)["count"] == 1


def test_search_filters(soundlib: Path, tmp_path: Path):
    out = tmp_path / "registry.json"
    cli("scan", soundlib, "--out", out, "--license-ref", "REF-SONNISS-001",
        "--license-evidence", "REF-SONNISS-001-terms@v1")
    done = cli("search", out, "--category", "whoosh", "--licensed-only")
    result = json.loads(done.stdout)
    assert result["count"] == 1
    assert "Whoosh" in result["records"][0]["relative"]
    done = cli("search", out, "--keyword", "impact", "--max-duration", "1.0")
    assert json.loads(done.stdout)["count"] == 0, "1.5s file must not pass a 1.0s max-duration filter"
