"""자막 단독 경로(C4): 완성 영상 + 4개 입력만으로 자막을 번인한다.

`PostIntake`(7필수)를 만들지 않는다. 없는 프로덕션 문맥을 요구하면 창작을 유도하기 때문이다.
ASR 단어 타임스탬프가 없고 한 페이지에 담기지 않는 구간은 **비례 배분하지 않고 실패**한다 —
자막과 음성이 어긋나는 조용한 결함이 그렇게 생긴다.
"""
from __future__ import annotations

from pathlib import Path
import json
import re
import shutil
import subprocess
import sys
import tempfile
from hashlib import sha256
from typing import TYPE_CHECKING, Callable, ClassVar, Literal, NotRequired, TypedDict, cast, get_args

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

HERE = Path(__file__).resolve().parents[1]
CAPTION_ASSETS = HERE / "caption-direction/assets"
CAPTION_SCRIPTS = HERE / "caption-direction/scripts"
for _path in (CAPTION_ASSETS, CAPTION_SCRIPTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from caption_design.motion_presets import list_motion_presets, load_motion_preset  # noqa: E402
from caption_design.profiles import CaptionStyleProfile, list_profiles, load_profile, validate_pages  # noqa: E402
from caption_design.selector import Genre, ProductionKit, Region, select_kit  # noqa: E402
from caption_design.templates import list_templates, load_template  # noqa: E402
from postproduction.common import Digest, Frozen  # noqa: E402
from postproduction.errors import ContractError  # noqa: E402
from postproduction.files import confined_path  # noqa: E402
from postproduction.subtitles import korean_width  # noqa: E402

import build_ass  # noqa: E402

if TYPE_CHECKING:
    from postproduction.caption_only_models import CaptionOnlyRequest

DEFAULT_MIN_DUR_S = 0.8
FIRST_START_MAX_S = 0.5
END_TOLERANCE_S = 0.05
UNVERIFIED_CAPTION = ("asr_accuracy", "visual_quality", "safe_area_pixels")
STRIP_TARGET = re.compile(r"[,.!?…。]+$")
PLATFORMS: dict[str, Literal["shorts", "longform"]] = {
    "shorts": "shorts", "tiktok": "shorts", "reels": "shorts", "instagram_reels": "shorts",
    "youtube_shorts": "shorts", "longform": "longform", "youtube_longform": "longform",
    "youtube": "longform",
}
REGIONS: dict[str, Literal["kr", "us_global", "jp", "cn_tw"]] = {"ko": "kr", "en": "us_global", "ja": "jp", "zh": "cn_tw"}
ALL_REGIONS: tuple[Literal["kr", "us_global", "jp", "cn_tw", "eu_broadcast"], ...] = ("kr", "us_global", "jp", "cn_tw", "eu_broadcast")
# (format_kind, region, tone) -> (profile id, genre, pace). 값이 없으면 자유 선택이 아니라 거부한다.
TONES: dict[tuple[str, str, str], tuple[str, Genre, Literal["slow", "even", "fast"]]] = {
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


type RegionCode = Literal["kr", "us_global", "jp", "cn_tw", "eu_broadcast"]
type Pace = Literal["slow", "even", "fast"]


class CaptionWord(TypedDict):
    text: str
    start: float
    end: float
    speaker: str | int | None


class CaptionPage(TypedDict):
    lines: list[str]
    start: float
    end: float
    speaker: NotRequired[str | int | None]


class PackingPage(TypedDict):
    lines: list[str]
    _start: float
    _end: float
    speaker: str | int | None


class CueDocument(TypedDict):
    pages: list[CaptionPage]
    style: NotRequired[dict[str, str]]


class CatalogReport(TypedDict):
    profiles: tuple[str, ...]
    motions: tuple[str, ...]
    templates: tuple[str, ...]
    explicit: dict[str, dict[str, bool]]
    auto_counts: dict[str, int]
    totals: dict[str, int]
    unreachable_auto: dict[str, tuple[str, ...]]


class _JsonModel(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra="ignore")


class _AsrWord(_JsonModel):
    word: str = ""
    start: float
    end: float


class _AsrSegment(_JsonModel):
    id: int | str | None = None
    start: float = 0.0
    end: float = 0.0
    text: str = ""
    speaker: str | int | None = None
    words: list[_AsrWord] | None = None


class _AsrTranscript(_JsonModel):
    segments: list[_AsrSegment]


class _CuePageModel(_JsonModel):
    lines: list[str]
    start: float
    end: float
    speaker: str | int | None = None


_ASR_ADAPTER: TypeAdapter[_AsrTranscript] = TypeAdapter(_AsrTranscript)
_PAGES_ADAPTER: TypeAdapter[list[_CuePageModel]] = TypeAdapter(list[_CuePageModel])
_OBJECT_MAP_ADAPTER: TypeAdapter[dict[str, object]] = TypeAdapter(dict[str, object])


def select_caption_profile(platform: str, language: str, tone: str, *,
                           source_aspect: Literal["9:16", "16:9", "4:5", "dual"] | None = None,
                           has_speech: bool = True, style_profile: str | None = None) -> str:
    """프로필 id만 필요할 때의 얇은 래퍼."""
    return select_caption_kit(platform, language, tone, source_aspect=source_aspect,
                              has_speech=has_speech, style_profile=style_profile).profile.name


def select_caption_kit(platform: str, language: str, tone: str, *,
                       source_aspect: Literal["9:16", "16:9", "4:5", "dual"] | None = None,
                       has_speech: bool = True, style_profile: str | None = None) -> ProductionKit:
    """플랫폼·언어·톤을 3축 조합으로 변환한다. style_profile이 있으면 그쪽이 우선한다."""
    format_kind = PLATFORMS.get(platform)
    if format_kind is None:
        raise ContractError("caption_only", f"unknown platform {platform!r}; one of {sorted(PLATFORMS)}")
    region = REGIONS.get(language)
    if region is None:
        raise ContractError("caption_only", f"unknown language {language!r}; one of {sorted(REGIONS)}")
    if style_profile is not None:
        try:
            _ = load_profile(style_profile, directory=HERE / "caption-direction/profiles")
        except (OSError, ValueError) as error:
            raise ContractError("caption_only", f"unknown style_profile {style_profile!r}: {error}") from error
        try:
            kit = select_kit(
                format_kind=format_kind, genre="explainer", region=cast(Region, region), source_aspect=source_aspect,
                has_speech=has_speech, audience="kr" if region == "kr" else "global", profile_id=style_profile,
            )
        except ValueError as error:
            raise ContractError("caption_only", f"{style_profile}: {error}") from error
        return kit
    chosen = TONES.get((format_kind, region, tone))
    if chosen is None:
        raise ContractError(
            "caption_only",
            f"unknown tone {tone!r} for {format_kind}/{region}; one of " +
            f"{sorted(tone for kind, reg, tone in TONES if (kind, reg) == (format_kind, region))}",
        )
    profile_id, genre, pace = chosen
    try:
        kit = select_kit(
            format_kind=format_kind, genre=genre, region=cast(Region, region),
            source_aspect=source_aspect, has_speech=has_speech, audience="kr" if region == "kr" else "global",
            pace=pace, profile_id=profile_id,
        )
    except ValueError as error:
        raise ContractError("caption_only", f"{profile_id}: {error}") from error
    return kit


class CaptionOnlyPlan(Frozen):
    profile: str
    motion: str
    template: str
    style_source: Literal["explicit", "tone"]
    pages: int
    first_start_s: float
    last_end_s: float
    reasons: tuple[str, ...] = ()


class CaptionOnlyRender(Frozen):
    output: str
    output_sha256: Digest
    profile: str
    pages: int
    media_duration_s: float


def plan_caption(request: "CaptionOnlyRequest", root: Path) -> CaptionOnlyPlan:
    """선택과 cues만 계산한다. 파일을 쓰지 않는다."""
    kit = select_caption_kit(request.delivery_platform, request.language, request.style_tone,
                             style_profile=request.style_profile, has_speech=request.mode != "silent")
    cues = cues_for(request, root, language=request.language, fps=request.fps)
    pages = _pages(cues)
    return CaptionOnlyPlan(profile=kit.profile.name, motion=kit.motion.id, template=kit.template.id,
                           style_source="explicit" if request.style_profile else "tone",
                           pages=len(pages),
                           first_start_s=round(min(float(page["start"]) for page in pages), 3),
                           last_end_s=round(max(float(page["end"]) for page in pages), 3),
                           reasons=tuple(kit.reasons))


def render_caption(request: "CaptionOnlyRequest", root: Path, out: Path) -> CaptionOnlyRender:
    """supplied/asr → cues → ASS → libass 번인. 기존 파일은 덮어쓰지 않는다."""
    kit = select_caption_kit(request.delivery_platform, request.language, request.style_tone,
                             style_profile=request.style_profile, has_speech=request.mode != "silent")
    media = confined_path(root, request.video.path)
    cues = cues_for(request, root, language=request.language, fps=request.fps)
    text, _ = build_ass.build_ass_text(_cue_payload(cues), kit.profile, mode=request.mode)
    ass = Path(out).with_suffix(".ass")
    _ = ass.write_text(text, encoding="utf-8")
    _ = burn_captions(media, ass, Path(out))
    return CaptionOnlyRender(output=str(out), output_sha256=sha256(Path(out).read_bytes()).hexdigest(),
                             profile=kit.profile.name, pages=len(_pages(cues)),
                             media_duration_s=media_duration(media))


def check_caption(request: "CaptionOnlyRequest", root: Path) -> CaptionOnlyQa:
    kit = select_caption_kit(request.delivery_platform, request.language, request.style_tone,
                             style_profile=request.style_profile, has_speech=request.mode != "silent")
    media = confined_path(root, request.video.path)
    cues = cues_for(request, root, language=request.language, fps=request.fps)
    return caption_only_qa(cues, kit.profile, media_duration_s=media_duration(media), mode=request.mode)


def cues_for(request: "CaptionOnlyRequest", root: Path, *, transcriber: str | None = None,
             language: str = "ko", fps: int = 24) -> CueDocument:
    """원고가 있으면 그대로, 없으면 whisper. 인식기가 없으면 추측하지 않고 차단한다."""
    if request.transcript_source == "supplied":
        if request.transcript is None:
            raise ContractError("caption_only", "supplied transcript pin is missing")
        source = confined_path(root, request.transcript.path)
        raw = source.read_bytes()
        if sha256(raw).hexdigest() != request.transcript.sha256:
            raise ContractError("caption_only", "supplied transcript bytes differ from the registered hash")
        data = cast(object, json.loads(raw))
        data_map = _object_map(data)
        if data_map is not None and "pages" in data_map:
            return _cue_document(data_map)
        return asr_to_cues(data, fps=fps, profile=select_caption_kit(
            request.delivery_platform, request.language, request.style_tone,
            style_profile=request.style_profile).profile, mode=request.mode)
    binary = transcriber or shutil.which("whisper")
    if binary is None or (transcriber is not None and shutil.which(transcriber) is None):
        raise ContractError("caption_only", f"whisper is not installed ({binary or 'whisper'}); install it or supply a transcript")
    media = confined_path(root, request.video.path)
    with tempfile.TemporaryDirectory(prefix=".caption-asr-", dir=root) as work:
        argv = [binary, str(media), "--model", "small", "--language", language,
                "--word_timestamps", "True", "--output_format", "json", "--output_dir", work]
        try:
            _ = subprocess.run(argv, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as error:
            stderr = cast(str | None, error.stderr) or ""
            raise ContractError("caption_only", stderr.strip()[:400] or "whisper failed") from error
        produced = sorted(Path(work).glob("*.json"))
        if not produced:
            raise ContractError("caption_only", "whisper produced no json transcript")
        data = cast(object, json.loads(produced[0].read_bytes()))
    kit = select_caption_kit(request.delivery_platform, request.language, request.style_tone,
                             style_profile=request.style_profile)
    return asr_to_cues(data, fps=fps, profile=kit.profile, mode=request.mode)


def media_duration(media: Path) -> float:
    output = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json",
                             str(media)], capture_output=True, text=True)
    if output.returncode != 0:
        raise ContractError("caption_only", output.stderr.strip()[:400] or f"cannot probe {media}")
    parsed = cast(object, json.loads(output.stdout))
    if not isinstance(parsed, dict):
        raise ContractError("caption_only", "ffprobe duration output is not an object")
    parsed_map = cast(dict[str, object], parsed)
    format_info = cast(object, parsed_map.get("format"))
    if not isinstance(format_info, dict):
        raise ContractError("caption_only", "ffprobe format object is missing")
    duration = cast(dict[str, object], format_info).get("duration")
    if not isinstance(duration, (str, int, float)):
        raise ContractError("caption_only", "ffprobe duration is missing")
    return round(float(duration), 4)


def catalog_reachability(*, profiles: Path, motions: Path, templates: Path) -> CatalogReport:
    """62종 자산이 실제로 선택 가능한지 센다. 자동 라우팅 도달과 명시 지정 가능은 다르다."""
    profile_ids = tuple(profile.name for profile in list_profiles(profiles))
    motion_ids = tuple(preset.id for preset in list_motion_presets(motions))
    template_ids = tuple(template.id for template in list_templates(templates))
    auto_profiles, auto_motions, auto_templates = _auto_reach()
    explicit_profiles = {name: _loads(load_profile, name, profiles) for name in profile_ids}
    explicit_motions = {name: _loads(load_motion_preset, name, motions) for name in motion_ids}
    explicit_templates = {name: _loads(load_template, name, templates) for name in template_ids}
    totals = {"profiles": len(profile_ids), "motions": len(motion_ids), "templates": len(template_ids)}
    auto_counts = {"profiles": len(auto_profiles & set(profile_ids)),
                   "motions": len(auto_motions & set(motion_ids)),
                   "templates": len(auto_templates & set(template_ids))}
    totals["all"] = totals["profiles"] + totals["motions"] + totals["templates"]
    auto_counts["all"] = auto_counts["profiles"] + auto_counts["motions"] + auto_counts["templates"]
    return {
        "profiles": profile_ids, "motions": motion_ids, "templates": template_ids,
        "explicit": {"profiles": explicit_profiles, "motions": explicit_motions,
                     "templates": explicit_templates},
        "auto_counts": auto_counts, "totals": totals,
        "unreachable_auto": {
            "profiles": tuple(sorted(set(profile_ids) - auto_profiles)),
            "motions": tuple(sorted(set(motion_ids) - auto_motions)),
            "templates": tuple(sorted(set(template_ids) - auto_templates)),
        },
    }


_auto_cache: tuple[set[str], set[str], set[str]] | None = None


def _auto_reach() -> tuple[set[str], set[str], set[str]]:
    """자동 라우팅(명시 id 없이)이 실제로 고르는 자산 집합. 자산 추가 시 이 수가 바뀐다."""
    global _auto_cache
    if _auto_cache is None:
        found: dict[str, set[str]] = {"profiles": set(), "motions": set(), "templates": set()}
        for format_kind in ("shorts", "longform"):
            for genre in cast(tuple[Genre, ...], get_args(Genre)):
                for region in ALL_REGIONS:
                    for audience in ("kr", "global"):
                        for pace in ("slow", "even", "fast"):
                            try:
                                kit = select_kit(format_kind=format_kind, genre=genre, region=region,
                                                 audience=audience, pace=pace)
                            except (ValueError, KeyError):
                                continue
                            found["profiles"].add(kit.profile.name)
                            found["motions"].add(kit.motion.id)
                            found["templates"].add(kit.template.id)
        _auto_cache = (found["profiles"], found["motions"], found["templates"])
    return _auto_cache


def _loads(loader: Callable[..., object], name: str, directory: Path) -> bool:
    try:
        _ = loader(name, directory=directory)
    except (OSError, ValueError):
        return False
    return True


def asr_to_cues(transcript: object, *, fps: int, profile: CaptionStyleProfile,
                mode: Literal["auto", "silent", "vo"] = "auto",
                min_dur_s: float = DEFAULT_MIN_DUR_S,
                max_cps: float | None = None) -> CueDocument:
    """Whisper JSON → build_ass가 먹는 pages. 단어 타임스탬프를 우선하고, 없으면 쪼개지 않는다."""
    if fps <= 0:
        raise ContractError("caption_only", "fps must be a positive integer")
    words = _words(transcript, profile)
    if not words:
        raise ContractError("caption_only", "transcript has no words")
    effective_mode = profile.default_mode if mode == "auto" else mode
    cps_hi = max_cps if max_cps is not None else (
        profile.cps_vo[1] if effective_mode == "vo" else profile.cps_silent[1]
    )
    packed = _pack(words, profile, cps_hi)
    _extend_short_pages(packed, min_dur_s)
    pages: list[CaptionPage] = []
    for source in packed:
        start = round(float(source["_start"]), 3)
        end = round(min(float(source["_end"]), start + 7.0), 3)
        page: CaptionPage = {"lines": list(source["lines"]), "start": start, "end": end}
        if source["speaker"] is not None:
            page["speaker"] = source["speaker"]
        pages.append(page)
    return {"pages": pages}


def _words(transcript: object, profile: CaptionStyleProfile) -> list[CaptionWord]:
    try:
        parsed = _ASR_ADAPTER.validate_python(transcript)
    except ValidationError as error:
        raise ContractError("caption_only", "transcript must have segments") from error
    if not parsed.segments:
        raise ContractError("caption_only", "transcript must have segments")
    words: list[CaptionWord] = []
    for seg in parsed.segments:
        if seg.words:
            for token in seg.words:
                text = _clean(token.word, profile)
                if not text:
                    continue
                if token.end <= token.start:
                    raise ContractError("caption_only", "invalid word timing: end must be after start")
                words.append({"text": text, "start": token.start, "end": token.end, "speaker": seg.speaker})
            continue
        text = _clean(seg.text, profile)
        if not text:
            continue
        units = _width(text, profile)
        if units > profile.max_chars_per_page:
            raise ContractError(
                "caption_only",
                f"segment {text[:16]!r}… is too long and has no word-level timings; " +
                "invented proportional timing is refused",
            )
        words.append({"text": text, "start": seg.start, "end": seg.end, "speaker": seg.speaker})
    return words


def _pack(words: list[CaptionWord], profile: CaptionStyleProfile, cps_hi: float) -> list[PackingPage]:
    pages: list[PackingPage] = []
    current: list[CaptionWord] = []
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


def _fits(words: list[CaptionWord], profile: CaptionStyleProfile, cps_hi: float) -> bool:
    if len(_lines(" ".join(word["text"] for word in words), profile)) > profile.max_lines:
        return False
    units = sum(_width(word["text"], profile) for word in words)
    if units > profile.max_chars_per_page:
        return False
    duration = words[-1]["end"] - words[0]["start"]
    return duration <= 0 or units / duration <= cps_hi


def _page(words: list[CaptionWord], profile: CaptionStyleProfile) -> PackingPage:
    return {"lines": list(_lines(" ".join(word["text"] for word in words), profile)),
            "_start": round(words[0]["start"], 3), "_end": round(words[-1]["end"], 3),
            "speaker": words[0]["speaker"]}


def _lines(text: str, profile: CaptionStyleProfile) -> list[str]:
    tokens = [token for token in text.split(" ") if token]
    if not tokens:
        return []
    lines: list[str] = []
    current = ""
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
    pieces: list[str] = []
    current = ""
    for char in line:
        if _width(current + char, profile) > profile.max_chars_per_line and current:
            pieces.append(current)
            current = char
        else:
            current += char
    if current:
        pieces.append(current)
    return pieces


def _extend_short_pages(pages: list[PackingPage], min_dur_s: float) -> None:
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


class CaptionOnlyMetric(Frozen):
    name: str
    value: float
    limit: float
    passed: bool


class CaptionOnlyQa(Frozen):
    verdict: str
    metrics: tuple[CaptionOnlyMetric, ...]
    reasons: tuple[str, ...]
    unverified: tuple[str, ...]


def caption_only_qa(cues: object, profile: CaptionStyleProfile, *, media_duration_s: float,
                    mode: Literal["auto", "silent", "vo"] = "auto") -> CaptionOnlyQa:
    """공유 검사기(줄·글자·CPS·겹침·안전영역)를 그대로 쓰고, 미디어 경계와 표기만 더 본다."""
    pages = _pages(cues)
    validation_pages: list[dict[str, object]] = [dict(page) for page in pages]
    errors, _ = validate_pages(validation_pages, profile, mode=mode)
    first_start = min((float(page["start"]) for page in pages), default=0.0)
    last_end = max((float(page["end"]) for page in pages), default=0.0)
    punctuation = 0
    if profile.punctuation_policy == "strip":
        punctuation = sum(
            1 for page in pages
            if any(STRIP_TARGET.search(str(line)) for line in page.get("lines", []))
        )
    metrics = (
        CaptionOnlyMetric(name="pages_validate_errors", value=float(len(errors)),
                          limit=0.0, passed=not errors),
        CaptionOnlyMetric(name="first_start_s", value=round(first_start, 3),
                          limit=FIRST_START_MAX_S, passed=first_start <= FIRST_START_MAX_S),
        CaptionOnlyMetric(name="last_end_s", value=round(last_end, 3),
                          limit=round(media_duration_s + END_TOLERANCE_S, 3),
                          passed=last_end <= media_duration_s + END_TOLERANCE_S),
        CaptionOnlyMetric(name="punctuation", value=float(punctuation), limit=0.0,
                          passed=punctuation == 0),
    )
    reasons = tuple(metric.name for metric in metrics if not metric.passed)
    return CaptionOnlyQa(verdict="PASS" if not reasons else "FAIL", metrics=metrics, reasons=reasons,
                         unverified=UNVERIFIED_CAPTION)


def _validated_page_list(value: object) -> list[CaptionPage]:
    try:
        models = _PAGES_ADAPTER.validate_python(value)
    except ValidationError as error:
        raise ContractError("caption_only", "cues must contain valid page objects") from error
    if not models:
        raise ContractError("caption_only", "cues must contain at least one page")
    pages: list[CaptionPage] = []
    for model in models:
        page: CaptionPage = {"lines": list(model.lines), "start": model.start, "end": model.end}
        if model.speaker is not None:
            page["speaker"] = model.speaker
        pages.append(page)
    return pages


def _object_map(value: object) -> dict[str, object] | None:
    try:
        return _OBJECT_MAP_ADAPTER.validate_python(value)
    except ValidationError:
        return None


def _cue_document(value: object) -> CueDocument:
    value_map = _object_map(value)
    if value_map is None:
        raise ContractError("caption_only", "cues must be an object with pages")
    pages = _validated_page_list(value_map.get("pages"))
    document: CueDocument = {"pages": pages}
    style = value_map.get("style")
    style_map = _object_map(style)
    if style_map is not None:
        document["style"] = {key: str(item) for key, item in style_map.items()}
    return document


def _cue_payload(cues: CueDocument) -> dict[str, object]:
    payload: dict[str, object] = {"pages": [dict(page) for page in cues["pages"]]}
    if "style" in cues:
        payload["style"] = dict(cues["style"])
    return payload


def _pages(cues: object) -> list[CaptionPage]:
    value_map = _object_map(cues)
    value = value_map.get("pages") if value_map is not None else cues
    return _validated_page_list(value)


def caption_burn_capability(binary: str = "ffmpeg") -> dict[str, bool]:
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
        _ = subprocess.run(argv, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as error:
        stderr = cast(str | None, error.stderr) or ""
        raise ContractError("caption_burn", stderr.strip()[:400] or "ffmpeg failed") from error
    if not Path(out).is_file():
        raise ContractError("caption_burn", "ffmpeg reported success but no output was written")
    return Path(out)


def _escape_filter_path(path: Path) -> str:
    text = str(Path(path).resolve())
    for char in ("\\", ":", "'", "[", "]", ",", ";"):
        text = text.replace(char, "\\" + char)
    return text
