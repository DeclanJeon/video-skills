"""Markdown relative-link checker: reports missing and untracked targets, ignores fences/URLs/anchors."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "qa"))

from check_md_links import find_broken_links  # noqa: E402


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=cwd, check=True, capture_output=True)


def test_reports_missing_and_untracked_and_skips_fences(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    (tmp_path / "a.md").write_text(
        "[ok](b.md) [gone](nope.md) [untracked](u.md) [kr](<한글 파일.md>) [web](https://x.y) [anchor](#a) [m](b.md#sec)\n"
        "```\n[x](zzz.md)\n```\n",
        encoding="utf-8",
    )
    (tmp_path / "b.md").write_text("b\n", encoding="utf-8")
    (tmp_path / "한글 파일.md").write_text("k\n", encoding="utf-8")
    (tmp_path / "u.md").write_text("u\n", encoding="utf-8")
    _git(tmp_path, "add", "a.md", "b.md", "한글 파일.md")
    assert find_broken_links(tmp_path) == [("a.md", "nope.md"), ("a.md", "u.md")]


def test_repo_has_no_broken_links() -> None:
    assert find_broken_links(ROOT) == []
