"""Korean subtitle rules and frame-exact sidecars.

Rules (verified 2026-12-01 against Netflix partner docs):
- Korean Timed Text Style Guide: 16 characters per line, Latin characters/spaces/punctuation count 0.5,
  max 2 lines, adult reading speed up to 12 characters/second (children 9).
- Timed Text General Requirements: event duration 5/6 s minimum, 7 s maximum.
Projects may override every limit; these are the documented defaults.
"""
from fractions import Fraction
import re
import unicodedata

from pydantic import Field

from postproduction.common import Frozen, Nonempty
from postproduction.errors import ContractError

MAX_WIDTH = 16.0
MAX_LINES = 2
ADULT_CPS = 12.0
MIN_SECONDS = Fraction(5, 6)
MAX_SECONDS = Fraction(7)


class SubCue(Frozen):
    start_frame: int = Field(ge=0)
    end_frame: int = Field(gt=0)
    text: Nonempty
    speaker: str | None = None


class SubIssue(Frozen):
    index: int
    kind: Nonempty
    detail: Nonempty


def _half(ch: str) -> bool:
    return ch.isascii() or unicodedata.category(ch)[0] in {"P", "Z", "S"}


def korean_width(text: str) -> float:
    return sum(0.5 if _half(ch) else 1.0 for ch in text)


def wrap_korean(text: str, *, max_width: float = MAX_WIDTH, max_lines: int = MAX_LINES) -> tuple[str, ...]:
    """Keep one line when it fits; otherwise split on a space into the most balanced two lines."""
    flat = " ".join(text.split())
    if korean_width(flat) <= max_width:
        return (flat,)
    words = flat.split(" ")
    best: tuple[str, str] | None = None
    for i in range(1, len(words)):
        top, bottom = " ".join(words[:i]), " ".join(words[i:])
        if korean_width(top) <= max_width and korean_width(bottom) <= max_width:
            cand = (top, bottom)
            if best is None or abs(korean_width(top) - korean_width(bottom)) < abs(
                    korean_width(best[0]) - korean_width(best[1])):
                best = cand
    if best is None or max_lines < 2:
        raise ContractError("subtitle", f"text does not fit {max_lines} lines of {max_width}: {flat!r}")
    return best


def lint_subtitles(cues: tuple[SubCue, ...], *, fps: int, max_cps: float = ADULT_CPS) -> tuple[SubIssue, ...]:
    issues: list[SubIssue] = []
    for i, c in enumerate(cues):
        seconds = Fraction(c.end_frame - c.start_frame, fps)
        if c.end_frame <= c.start_frame:
            issues.append(SubIssue(index=i, kind="order", detail="end must be after start"))
            continue
        if seconds < MIN_SECONDS:
            issues.append(SubIssue(index=i, kind="min_duration", detail=f"{float(seconds):.3f}s < 5/6s"))
        if seconds > MAX_SECONDS:
            issues.append(SubIssue(index=i, kind="max_duration", detail=f"{float(seconds):.3f}s > 7s"))
        chars = len(re.sub(r"\s", "", c.text))
        if chars / float(seconds) > max_cps:
            issues.append(SubIssue(index=i, kind="reading_speed", detail=f"{chars / float(seconds):.1f} cps"))
        try:
            _ = wrap_korean(c.text)
        except ContractError as exc:
            issues.append(SubIssue(index=i, kind="line_width", detail=exc.detail))
        if i and c.start_frame < cues[i - 1].end_frame:
            issues.append(SubIssue(index=i, kind="overlap", detail="starts before previous cue ends"))
    return tuple(issues)


def _stamp(frame: int, fps: int, sep: str) -> str:
    ms = round(Fraction(frame * 1000, fps))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


def _body(c: SubCue) -> str:
    return "\n".join(wrap_korean(c.text))


def render_srt(cues: tuple[SubCue, ...], *, fps: int) -> str:
    return "".join(f"{i}\n{_stamp(c.start_frame, fps, ',')} --> {_stamp(c.end_frame, fps, ',')}\n{_body(c)}\n\n"
                   for i, c in enumerate(cues, 1))


def render_vtt(cues: tuple[SubCue, ...], *, fps: int) -> str:
    return "WEBVTT\n\n" + "".join(
        f"{_stamp(c.start_frame, fps, '.')} --> {_stamp(c.end_frame, fps, '.')}\n{_body(c)}\n\n" for c in cues)


def _frame(stamp: str, fps: int) -> int:
    h, m, rest = stamp.replace(".", ",").split(":")
    s, ms = rest.split(",")
    total_ms = ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)
    return round(Fraction(total_ms * fps, 1000))


def parse_sidecar(text: str, *, fps: int) -> tuple[SubCue, ...]:
    """Parse SRT or WebVTT back to frame-exact cues (cue lines joined by a space)."""
    cues: list[SubCue] = []
    body = text.replace("\r\n", "\n").strip()
    if body.startswith("WEBVTT"):
        body = body.split("\n", 1)[1] if "\n" in body else ""
    for block in re.split(r"\n\s*\n", body.strip()):
        lines = block.split("\n")
        at = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if at is None or at + 1 >= len(lines):
            raise ContractError("subtitle", f"malformed sidecar block: {block[:40]!r}")
        start, end = (p.strip().split(" ")[0] for p in lines[at].split("-->"))
        cues.append(SubCue(start_frame=_frame(start, fps), end_frame=_frame(end, fps), text=" ".join(lines[at + 1:])))
    return tuple(cues)


def parse_srt(text: str, *, fps: int) -> tuple[SubCue, ...]:
    return parse_sidecar(text, fps=fps)
