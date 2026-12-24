"""Video provider detection and the user-selection gate before production."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import video_providers as vp  # noqa: E402


def home_with(tmp_path: Path, servers=()) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    (home / ".claude.json").write_text(json.dumps({"mcpServers": {s: {} for s in servers}}))
    (home / ".codex").mkdir()
    (home / ".codex/config.toml").write_text('[mcp_servers.Ludyte]\nurl="x"\n')
    return home


def test_detects_cli_and_mcp_and_always_offers_other(tmp_path: Path) -> None:
    found = vp.detect(home=home_with(tmp_path, ["newtake"]), which=lambda c: "/bin/x" if c == "gemflow" else None)
    by_id = {p["id"]: p for p in found}
    assert by_id["newtake"]["via"] == ["mcp:newtake (claude)"]
    assert by_id["google-flow"]["via"] == ["cli:gemflow"]
    assert by_id["ludyte"]["via"] == ["mcp:Ludyte (codex)"]
    assert "runway" not in by_id
    assert found[-1]["id"] == "other"


def test_check_fails_until_the_user_selects(tmp_path: Path) -> None:
    with pytest.raises(vp.ProviderNotSelected):
        vp.require_selection(tmp_path)
    vp.select(tmp_path, "newtake", quote="뉴테이크로 해")
    assert vp.require_selection(tmp_path)["provider"] == "newtake"


def test_selection_needs_the_users_words_and_a_named_other(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        vp.select(tmp_path, "newtake", quote=" ")
    with pytest.raises(ValueError):
        vp.select(tmp_path, "other", quote="다른 거")
    with pytest.raises(ValueError):
        vp.select(tmp_path, "nope", quote="해")
    assert vp.select(tmp_path, "other", quote="런웨이 웹", name="runway web")["name"] == "runway web"


def test_production_reserve_gate_blocks_real_projects_without_selection(tmp_path: Path) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "video-production-skills"))
    cli = pytest.importorskip("production.cli")
    cli._require_video_provider(tmp_path)  # no 00_brief: not a project root
    (tmp_path / "00_brief").mkdir()
    with pytest.raises(Exception, match="선택되지 않았습니다"):
        cli._require_video_provider(tmp_path)
    vp.select(tmp_path, "higgsfield", quote="힉스필드")
    cli._require_video_provider(tmp_path)
