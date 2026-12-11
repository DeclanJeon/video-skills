#!/usr/bin/env python3
"""Report broken relative Markdown links in git-tracked files (missing target, or file target not tracked).

Usage: python3 qa/check_md_links.py [ROOT]   (exit 1 if any link is broken)
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

LINK = re.compile(r"\]\((?:<([^>]+)>|((?:[^()\s]|\([^()\s]*\))+))(?:\s+\"[^\"]*\")?\)")
REF_DEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s+.*)?$", re.M)
FENCE = re.compile(r"```.*?```|~~~.*?~~~", re.S)
INLINE_CODE = re.compile(r"`[^`\n]*`")
SKIP = re.compile(r"^(https?:|mailto:|#)")


def _tracked(root: Path) -> set[str]:
    out = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "-z"], cwd=root, check=True, capture_output=True, text=True).stdout
    return {p for p in out.split("\0") if p}


def find_broken_links(root: Path) -> list[tuple[str, str]]:
    tracked = _tracked(root)
    broken: list[tuple[str, str]] = []
    for rel in sorted(p for p in tracked if p.endswith(".md") and "/vendor/" not in f"/{p}"):
        # vendored upstream docs link to files outside the trimmed vendor copy; they are not our documentation
        if not (root / rel).is_file():
            continue
        text = INLINE_CODE.sub("", FENCE.sub("", (root / rel).read_text(encoding="utf-8")))
        urls = [m.group(1) or m.group(2) for m in LINK.finditer(text)] + [m.group(1) for m in REF_DEF.finditer(text)]
        for url in urls:
            if SKIP.match(url):
                continue
            path = url.split("#")[0]
            if not path:
                continue
            target = os.path.normpath(os.path.join(os.path.dirname(rel), unquote(path)))
            full = root / target
            if not full.exists() or (full.is_file() and target not in tracked):
                broken.append((rel, url))
    return broken


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = Path(args[0]).resolve() if args else Path(__file__).resolve().parents[1]
    broken = find_broken_links(root)
    for rel, url in broken:
        print(f"{rel}: {url}")
    print(f"{len(broken)} broken link(s)")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
