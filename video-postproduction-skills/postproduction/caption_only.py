"""자막 단독 경로(C4): 완성 영상 + 4개 입력만으로 자막을 번인한다.

`PostIntake`(7필수)를 만들지 않는다. 없는 프로덕션 문맥을 요구하면 창작을 유도하기 때문이다.
ASR 단어 타임스탬프가 없고 한 페이지에 담기지 않는 구간은 **비례 배분하지 않고 실패**한다 —
자막과 음성이 어긋나는 조용한 결함이 그렇게 생긴다.
"""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys
from typing import Literal

HERE = Path(__file__).resolve().parents[1]
CAPTION_ASSETS = HERE / "caption-direction/assets"
if str(CAPTION_ASSETS) not in sys.path:
    sys.path.insert(0, str(CAPTION_ASSETS))

from caption_design.profiles import CaptionStyleProfile, load_profile  # noqa: E402
from caption_design.selector import select_kit  # noqa: E402
from postproduction.errors import ContractError  # noqa: E402
from postproduction.subtitles import korean_width  # noqa: E402

DEFAULT_MIN_DUR_S = 0.8
PLATFORMS = {
    "shorts": "shorts", "tiktok": "shorts", "reels": "shorts", "instagram_reels": "shorts",
    "youtube_shorts": "shorts", "longform": "longform", "youtube_longform": "longform",
    "youtube": "longform",
}
REGIONS = {"ko": "kr", "en": "us_global", "ja": "jp", "zh": "cn_tw"}
# (format_kind, region, tone) -> (profile id, genre, pace). 값이 없으면 자유 선택이 아니라 거부한다.
TONES: dict[tuple[str, str, str], tuple[str, str, str]] = {
    ("shorts", "kr", "clean"): ("shorts-ko-clean-bilingual", "vlog", "even"),
    ("shorts", "kr", "impact"): ("shorts-ko-impact-vo", "rapid_tip", "fast"),
    ("shorts", "kr", "variety"): ("shorts-ko-variety-speaker", "variety", "fast"),
    ("shorts", "kr", "insider"): ("shorts-ko-insider-dry", "explainer", "even"),
    ("shorts", "kr", "story"): ("shorts-ko-storybook-singleline", "story", "slow"),
    ("shorts", "kr", "silent"): ("shorts-ko-silent-story", "story", "slow"),
    ("shorts", "kr", "horizon"): ("shorts-ko-horizon-review", "tech_review", "even"),
    ("shorts", "kr", "drama"): ("shorts-ko-drama-split", "drama", "fast"),
    ("shorts", "kr", "pill"): ("shorts-ko-pill-per-line", "vlog", "even"),
    ("shorts", "kr", "dual"): ("shorts-ko-dual-pop", "compare", "even"),
    ("shorts", "kr", "bracket"): ("shorts-ko-bracket-cta", "rapid_tip", "fast"),
    ("shorts", "us_global", "clean"): ("shorts-en-editorial-pill", "vlog", "even"),
    ("shorts", "us_global", "impact"): ("shorts-en-hormozi-pop", "rapid_tip", "fast"),
    ("shorts", "us_global", "story"): ("shorts-en-hormozi-pop", "story", "slow"),
    ("shorts", "jp", "clean"): ("shorts-jp-vertical-telop", "vlog", "even"),
    ("shorts", "jp", "variety"): ("shorts-jp-vertical-telop", "variety", "fast"),
    ("shorts", "jp", "otaku"): ("shorts-jp-otaku-neon", "drama", "fast"),
    ("shorts", "cn_tw", "drama"): ("shorts-cn-microdrama", "drama", "fast"),
    ("longform", "kr", "clean"): ("longform-ko-explainer-bar", "explainer", "even"),
    ("longform", "kr", "insider"): ("longform-ko-insider-dry", "explainer", "even"),
    ("longform", "kr", "news"): ("longform-ko-news-ticker", "news", "fast"),
    ("longform", "kr", "variety"): ("longform-ko-comic-impact", "variety", "fast"),
    ("longform", "kr", "story"): ("longform-ko-storybook-singleline", "story", "slow"),
    ("longform", "kr", "tech"): ("longform-ko-tech-scrim", "tech_review", "even"),
    ("longform", "kr", "vlog"): ("longform-ko-cozy-vlog", "vlog", "even"),
    ("longform", "kr", "essay"): ("longform-ko-handwritten-essay", "docu", "slow"),
    ("longform", "us_global", "clean"): ("longform-en-vox-paper", "explainer", "even"),
    ("longform", "us_global", "impact"): ("longform-en-vox-chalkboard", "explainer", "fast"),
}


def select_caption_profile(platform: str, language: str, tone: str, *,
                           source_aspect: Literal["9:16", "16:9", "4:5", "dual"] | None = None,
                           has_speech: bool = True) -> str:
    """플랫폼·언어·톤을 검증된 3축 조합으로 변환하고 프로필 id를 돌려준다."""
    format_kind = PLATFORMS.get(platform)
    if format_kind is None:
        raise ContractError("caption_only", f"unknown platform {platform!r}; one of {sorted(PLATFORMS)}")
    region = REGIONS.get(language)
    if region is None:
        raise ContractError("caption_only", f"unknown language {language!r}; one of {sorted(REGIONS)}")
    chosen = TONES.get((format_kind, region, tone))
    if chosen is None:
        raise ContractError(
            "caption_only",
            f"unknown tone {tone!r} for {format_kind}/{region}; one of "
            f"{sorted(tone for kind, reg, tone in TONES if (kind, reg) == (format_kind, region))}",
        )
    profile_id, genre, pace = chosen
    try:
        kit = select_kit(
            format_kind=format_kind, genre=genre, region=region,
            source_aspect=source_aspect, has_speech=has_speech, audience="kr" if region == "kr" else "global",
            pace=pace, profile_id=profile_id,
        )
    except ValueError as error:
        raise ContractError("caption_only", f"{profile_id}: {error}") from error
    return kit.profile.name


def asr_to_cues(transcript: dict, *, fps: int, profile: CaptionStyleProfile,
                mode: Literal["auto", "silent", "vo"] = "auto",
                min_dur_s: float = DEFAULT_MIN_DUR_S,
                max_cps: float | None = None) -> dict:
    """Whisper JSON → build_ass가 먹는 pages. 단어 타임스탬프를 우선하고, 없으면 쪼개지 않는다."""
    if not isinstance(fps, int) or fps <= 0:
        raise ContractError("caption_only", "fps must be a positive integer")
    words = _words(transcript, profile)
    if not words:
        raise ContractError("caption_only", "transcript has no words")
    effective_mode = profile.default_mode if mode == "auto" else mode
    cps_hi = max_cps if max_cps is not None else (
        profile.cps_vo[1] if effective_mode == "vo" else profile.cps_silent[1]
    )
    pages = _pack(words, profile, cps_hi)
    _extend_short_pages(pages, min_dur_s)
    for page in pages:
        page["start"] = round(page.pop("_start"), 3)
        page["end"] = round(min(page.pop("_end"), page["start"] + 7.0), 3)
    return {"pages": pages}


def _words(transcript: dict, profile: CaptionStyleProfile) -> list[dict]:
    segments = transcript.get("segments") if isinstance(transcript, dict) else None
    if not isinstance(segments, list) or not segments:
        raise ContractError("caption_only", "transcript must have segments")
    words: list[dict] = []
    for seg in segments:
        tokens = seg.get("words")
        if isinstance(tokens, list) and tokens:
            for token in tokens:
                text = _clean(str(token.get("word", "")), profile)
                if not text:
                    continue
                try:
                    start, end = float(token["start"]), float(token["end"])
                except (KeyError, TypeError, ValueError) as error:
                    raise ContractError("caption_only", f"invalid word timing: {error}") from error
                words.append({"text": text, "start": start, "end": end,
                              "speaker": seg.get("speaker") or seg.get("id") is not None and seg.get("speaker")})
            continue
        text = _clean(str(seg.get("text", "")), profile)
        if not text:
            continue
        start, end = float(seg.get("start", 0.0)), float(seg.get("end", 0.0))
        units = _width(text, profile)
        if units > profile.max_chars_per_page:
            raise ContractError(
                "caption_only",
                f"segment {text[:16]!r}… is too long and has no word-level timings; "
                "invented proportional timing is refused",
            )
        words.append({"text": text, "start": start, "end": end, "speaker": seg.get("speaker")})
    return words


def _pack(words: list[dict], profile: CaptionStyleProfile, cps_hi: float) -> list[dict]:
    pages: list[dict] = []
    current: list[dict] = []
    for word in words:
        candidate = current + [word]
        if current and not _fits(candidate, profile, cps_hi):
            pages.append(_page(current, profile))
            current = [word]
        else:
            current = candidate
    if current:
        pages.append(_page(current, profile))
    return pages


def _fits(words: list[dict], profile: CaptionStyleProfile, cps_hi: float) -> bool:
    if len(_lines(" ".join(word["text"] for word in words), profile)) > profile.max_lines:
        return False
    units = sum(_width(word["text"], profile) for word in words)
    if units > profile.max_chars_per_page:
        return False
    duration = words[-1]["end"] - words[0]["start"]
    return duration <= 0 or units / duration <= cps_hi


def _page(words: list[dict], profile: CaptionStyleProfile) -> dict:
    return {"lines": list(_lines(" ".join(word["text"] for word in words), profile)),
            "_start": round(words[0]["start"], 3), "_end": round(words[-1]["end"], 3),
            "speaker": words[0].get("speaker")}


def _lines(text: str, profile: CaptionStyleProfile) -> list[str]:
    tokens = [token for token in text.split(" ") if token]
    if not tokens:
        return []
    lines, current = [], ""
    for token in tokens:
        candidate = f"{current} {token}".strip()
        if current and _width(candidate, profile) > profile.max_chars_per_line:
            lines.append(current)
            current = token
        else:
            current = candidate
    lines.append(current)
    while any(_width(line, profile) > profile.max_chars_per_line for line in lines):
        lines = [piece for line in lines for piece in _hard_split(line, profile)]
    return lines


def _hard_split(line: str, profile: CaptionStyleProfile) -> list[str]:
    pieces, current = [], ""
    for char in line:
        if _width(current + char, profile) > profile.max_chars_per_line and current:
            pieces.append(current)
            current = char
        else:
            current += char
    if current:
        pieces.append(current)
    return pieces


def _extend_short_pages(pages: list[dict], min_dur_s: float) -> None:
    for index, page in enumerate(pages):
        if page["_end"] - page["_start"] >= min_dur_s:
            continue
        limit = pages[index + 1]["_start"] if index + 1 < len(pages) else page["_start"] + min_dur_s
        page["_end"] = round(min(page["_start"] + min_dur_s, limit), 3)


def _clean(text: str, profile: CaptionStyleProfile) -> str:
    flat = " ".join(text.split())
    return re.sub(r"[,.!?…]+$", "", flat).strip() if profile.punctuation_policy == "strip" else flat


def _width(text: str, profile: CaptionStyleProfile) -> float:
    if profile.region in ("us_global", "eu_broadcast"):
        return float(len(text.replace(" ", "")))
    return korean_width(text)


def caption_burn_capability(binary: str = "ffmpeg") -> dict:
    """이 ffmpeg가 ASS 자막을 실제로 그릴 수 있는지 확인한다(추측하지 않는다)."""
    try:
        result = subprocess.run([binary, "-hide_banner", "-filters"], capture_output=True, text=True)
    except FileNotFoundError as error:
        raise ContractError("caption_burn", f"{binary} is not installed") from error
    filters = result.stdout if result.returncode == 0 else ""
    return {"libass": bool(re.search(r"^\s*[TSC.]+\s+ass\s", filters, re.M))}


def burn_captions(media: Path, ass: Path, out: Path, *, binary: str = "ffmpeg", crf: int = 18) -> Path:
    """영상은 다시 인코딩하고 오디오는 그대로 둔 채 자막만 태운다. 덮어쓰지 않는다."""
    for label, path in (("media", media), ("ass", ass)):
        if not Path(path).is_file():
            raise ContractError("caption_burn", f"missing {label}: {path}")
    if Path(out).exists():
        raise ContractError("caption_burn", f"refusing to overwrite an existing file: {out}")
    if not caption_burn_capability(binary)["libass"]:
        raise ContractError("caption_burn", f"{binary} has no libass (ass filter); install a libass build")
    argv = [binary, "-v", "error", "-xerror", "-y", "-i", str(media),
            "-vf", f"ass={_escape_filter_path(ass)}", "-map", "0:v:0", "-map", "0:a?",
            "-c:v", "libx264", "-crf", str(crf), "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)]
    try:
        subprocess.run(argv, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as error:
        raise ContractError("caption_burn", error.stderr.strip()[:400] or "ffmpeg failed") from error
    if not Path(out).is_file():
        raise ContractError("caption_burn", "ffmpeg reported success but no output was written")
    return Path(out)


def _escape_filter_path(path: Path) -> str:
    text = str(Path(path).resolve())
    for char in ("\\", ":", "'", "[", "]", ",", ";"):
        text = text.replace(char, "\\" + char)
    return text
