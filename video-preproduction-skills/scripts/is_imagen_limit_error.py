#!/usr/bin/env python3
"""Decide whether a codex-imagen failure is a confirmed usage-limit exhaustion.

Usage: codex-imagen ... 2>err.txt; echo $? ; python3 is_imagen_limit_error.py <exit_code> err.txt
Exit 0 = confirmed limit (fallback allowed), 1 = not confirmed (do NOT fall back).

codex-imagen has no dedicated limit exit code: every HTTP/backend failure is exit 1
with the server message on stderr. So only exit 1 + an explicit limit marker counts.
Timeouts (124), stream errors, usage errors (2), 5xx and plain rate limits are never
treated as a limit, to avoid duplicate paid generations.
"""
from __future__ import annotations

import re
import sys

LIMIT = re.compile(
    r"usage[_ ]limit|usage_limit_reached|insufficient_quota|exceeded your (current )?quota"
    r"|quota (exceeded|exhausted)|limit (has been )?reached|hit your .*limit", re.I)
NOT_LIMIT = re.compile(r"stream error|timed out|server_error|overloaded|unavailable|HTTP 5\d\d", re.I)


def is_limit(exit_code: int, stderr: str) -> bool:
    if exit_code != 1 or NOT_LIMIT.search(stderr):
        return False
    return bool(LIMIT.search(stderr))


if __name__ == "__main__":
    code = int(sys.argv[1])
    text = open(sys.argv[2], encoding="utf-8", errors="replace").read() if len(sys.argv) > 2 else sys.stdin.read()
    raise SystemExit(0 if is_limit(code, text) else 1)
