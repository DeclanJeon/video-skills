"""Resolve an installed Korean test font without redistributing font binaries in the skill role."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

CANDIDATE_QUERIES = (
    "Wanted Sans:style=Black",
    "Wanted Sans:style=ExtraBold",
    "NanumSquare Neo:style=Bold",
    "Pretendard:style=ExtraBold",
    "NanumGothic:style=Bold",
)


def find_test_font() -> Path:
    env = os.environ.get("CAPTION_TEST_FONT")
    if env and Path(env).is_file():
        return Path(env).resolve()
    for query in CANDIDATE_QUERIES:
        family = query.split(":", 1)[0]
        res = subprocess.run(["fc-match", "-f", "%{file}|%{family}", query], capture_output=True, text=True, check=False)
        file_part, _, matched_family = res.stdout.strip().partition("|")
        path = Path(file_part)
        # fc-match never reports "not found": an absent family falls back approximately to an
        # unrelated installed font (e.g. DejaVu), and the file existing proves nothing. Only a
        # family match is the requested font — the fallback chain otherwise ended in glyph_missing
        # on the CI runner where Wanted Sans/Pretendard are not installed (2026-12-11).
        if path.is_file() and family in matched_family:
            return path.resolve()
    raise FileNotFoundError(
        "No Korean test font installed (set CAPTION_TEST_FONT or install Wanted Sans / NanumSquare Neo / Pretendard / fonts-nanum; TTC collections such as NotoSansCJK are unsupported by the ASS font-binding path)"
    )


TEST_FONT: Path = find_test_font()
