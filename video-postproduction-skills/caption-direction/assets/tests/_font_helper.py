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
    "Noto Sans CJK KR:style=Bold",
    "Noto Sans KR:style=Bold",
)


def find_test_font() -> Path:
    env = os.environ.get("CAPTION_TEST_FONT")
    if env and Path(env).is_file():
        return Path(env).resolve()
    for query in CANDIDATE_QUERIES:
        res = subprocess.run(["fc-match", "-f", "%{file}", query], capture_output=True, text=True, check=False)
        path = Path(res.stdout.strip())
        if path.is_file():
            return path.resolve()
    raise FileNotFoundError(
        "No Korean test font installed (set CAPTION_TEST_FONT or install Wanted Sans / NanumSquare Neo / Pretendard / Noto Sans CJK KR)"
    )


TEST_FONT: Path = find_test_font()
