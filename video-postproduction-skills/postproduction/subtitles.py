"""Subtitle rules and frame-exact sidecars (ko/en/ja).

Korean defaults (verified 2026-12-01 against Netflix partner docs):
- Korean Timed Text Style Guide: 16 characters per line, Latin characters/spaces/punctuation count 0.5,
  max 2 lines, adult reading speed up to 12 characters/second (children 9).
- Timed Text General Requirements: event duration 5/6 s minimum, 7 s maximum.
English/Japanese defaults below are project defaults in the same shape (en: 42 chars/line,
20 cps; ja: 13 full-width chars/line, 12 cps) so non-Korean tracks are not measured with
Korean width rules. Projects may override every limit; these are the documented defaults.
"""
from fractions import Fraction
import html
import re
import unicodedata
from typing import Literal

from pydantic import Field

from postproduction.common import Frozen, Nonempty
from postproduction.errors import ContractError

MAX_WIDTH = 16.0
MAX_LINES = 2
ADULT_CPS = 12.0
MIN_SECONDS = Fraction(5, 6)
MAX_SECONDS = Fraction(7)

Language = Literal["ko", "en", "ja"]
# language -> (max width per line, adult cps)
LANGUAGE_RULES: dict[str, tuple[float, float]] = {
    "ko": (16.0, 12.0),
    "en": (42.0, 20.0),
    "ja": (13.0, 12.0),
}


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


def text_width(text: str, language: str = "ko") -> float:
    """언어별 폭: ko는 라틴/공백/구두점 0.5, en은 전 문자 1, ja는 전각 1·반각 0.5."""
    if language == "ko":
        return korean_width(text)
    if language == "en":
        return float(len(text))
    if language == "ja":
        return sum(1.0 if unicodedata.east_asian_width(ch) in {"W", "F"} else 0.5
                   for ch in text)
    raise ContractError("subtitle", f"unknown language {language!r}; one of {sorted(LANGUAGE_RULES)}")


def _rules(language: str) -> tuple[float, float]:
    try:
        return LANGUAGE_RULES[language]
    except KeyError:
        raise ContractError(
            "subtitle", f"unknown language {language!r}; one of {sorted(LANGUAGE_RULES)}") from None


def wrap_text(text: str, *, language: str = "ko", max_width: float | None = None,
              max_lines: int = MAX_LINES) -> tuple[str, ...]:
    """Keep one line when it fits; otherwise split on a space into the most balanced two lines."""
    width_limit = _rules(language)[0] if max_width is None else max_width
    flat = " ".join(text.split())
    if text_width(flat, language) <= width_limit:
        return (flat,)
    words = flat.split(" ")
    best: tuple[str, str] | None = None
    for i in range(1, len(words)):
        top, bottom = " ".join(words[:i]), " ".join(words[i:])
        if text_width(top, language) <= width_limit and text_width(bottom, language) <= width_limit:
            cand = (top, bottom)
            if best is None or abs(text_width(top, language) - text_width(bottom, language)) < abs(
                    text_width(best[0], language) - text_width(best[1], language)):
                best = cand
    if best is None or max_lines < 2:
        raise ContractError("subtitle", f"text does not fit {max_lines} lines of {width_limit}: {flat!r}")
    return best


def wrap_korean(text: str, *, max_width: float = MAX_WIDTH, max_lines: int = MAX_LINES) -> tuple[str, ...]:
    return wrap_text(text, language="ko", max_width=max_width, max_lines=max_lines)


def lint_subtitles(cues: tuple[SubCue, ...], *, fps: int, max_cps: float | None = None,
                   language: str = "ko") -> tuple[SubIssue, ...]:
    cps_limit = _rules(language)[1] if max_cps is None else max_cps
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
        if chars / float(seconds) > cps_limit:
            issues.append(SubIssue(index=i, kind="reading_speed", detail=f"{chars / float(seconds):.1f} cps"))
        try:
            _ = wrap_text(c.text, language=language)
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


def _body(c: SubCue, language: str = "ko") -> str:
    return "\n".join(wrap_text(c.text, language=language))


def render_srt(cues: tuple[SubCue, ...], *, fps: int, language: str = "ko",
               include_speaker: bool = True) -> str:
    """speaker는 `[화자] 본문`으로 보존한다(parse_sidecar가 되읽는다)."""
    blocks: list[str] = []
    for i, c in enumerate(cues, 1):
        body = _body(c, language)
        if include_speaker and c.speaker:
            body = f"[{c.speaker}] {body}"
        blocks.append(f"{i}\n{_stamp(c.start_frame, fps, ',')} --> {_stamp(c.end_frame, fps, ',')}\n{body}\n\n")
    return "".join(blocks)


def render_vtt(cues: tuple[SubCue, ...], *, fps: int, language: str = "ko",
               include_speaker: bool = True) -> str:
    """speaker는 표준 `<v 화자>본문</v>` 음성 태그로 보존한다."""
    blocks: list[str] = []
    for c in cues:
        body = _body(c, language)
        if include_speaker and c.speaker:
            body = f"<v {c.speaker}>{body}</v>"
        blocks.append(f"{_stamp(c.start_frame, fps, '.')} --> {_stamp(c.end_frame, fps, '.')}\n{body}\n\n")
    return "WEBVTT\n\n" + "".join(blocks)


def _frame(stamp: str, fps: int) -> int:
    parts = stamp.replace(".", ",").split(":")
    if len(parts) == 2:  # WebVTT allows MM:SS.mmm
        h, m, rest = "0", parts[0], parts[1]
    elif len(parts) == 3:
        h, m, rest = parts
    else:
        raise ContractError("subtitle", f"malformed timestamp: {stamp!r}")
    s, ms = rest.split(",")
    total_ms = ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)
    return round(Fraction(total_ms * fps, 1000))


_VOICE_TAG = re.compile(r"<v(?:\.[^\s>]*)?\s+([^>]+)>(.*?)</v>", re.S)
_INLINE_TAG = re.compile(r"</?[A-Za-z][^>]*>|<\d{2}:\d{2}:\d{2}[.,]\d{3}>")
_SPEAKER_PREFIX = re.compile(r"^\[([^\]]+)\]\s+(.*)$", re.S)


def _clean_cue_text(raw: str) -> tuple[str, str | None]:
    """인라인 태그(<i>/<b>/<c>/타임스탬프 태그)를 벗기고 화자(<v>/[화자])를 분리한다."""
    speaker: str | None = None
    voice = _VOICE_TAG.search(raw)
    if voice:
        speaker = voice.group(1).strip()
        raw = _VOICE_TAG.sub(lambda m: m.group(2), raw)
    text = html.unescape(_INLINE_TAG.sub("", raw))
    text = " ".join(text.split())
    if speaker is None:
        prefix = _SPEAKER_PREFIX.match(text)
        if prefix:
            speaker, text = prefix.group(1).strip(), prefix.group(2).strip()
    return text, speaker


def parse_sidecar(text: str, *, fps: int) -> tuple[SubCue, ...]:
    """Parse SRT or WebVTT back to frame-exact cues (cue lines joined by a space).

    WebVTT NOTE/STYLE/REGION 블록과 헤더 메타데이터는 건너뛰고, 큐 설정
    (`align:start` 등)·인라인 태그·`<v>` 화자 태그를 표준대로 처리한다.
    """
    cues: list[SubCue] = []
    body = text.replace("\r\n", "\n").strip()
    if body.startswith("WEBVTT"):
        # 헤더 줄 + 메타데이터는 첫 빈 줄까지가 헤더다.
        head, sep, rest = body.partition("\n\n")
        body = rest if sep else (body.split("\n", 1)[1] if "\n" in body else "")
        _ = head
    for block in re.split(r"\n\s*\n", body.strip()):
        if not block.strip():
            continue
        lines = block.split("\n")
        first = lines[0].strip()
        if first == "NOTE" or first.startswith("NOTE ") or first in {"STYLE", "REGION"}:
            continue
        at = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if at is None or at + 1 >= len(lines):
            raise ContractError("subtitle", f"malformed sidecar block: {block[:40]!r}")
        start, end = (p.strip().split(" ")[0] for p in lines[at].split("-->"))
        cue_text, speaker = _clean_cue_text(" ".join(lines[at + 1:]))
        if not cue_text:
            raise ContractError("subtitle", f"empty cue text in sidecar block: {block[:40]!r}")
        cues.append(SubCue(start_frame=_frame(start, fps), end_frame=_frame(end, fps),
                           text=cue_text, speaker=speaker))
    return tuple(cues)


def parse_srt(text: str, *, fps: int) -> tuple[SubCue, ...]:
    return parse_sidecar(text, fps=fps)
