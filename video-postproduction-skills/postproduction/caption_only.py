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
# 11회차: 패킹 경계·동기 QA 기본값. 프로필/호출자가 오버라이드할 수 있다.
SILENCE_GAP_S = 0.7
MAX_PAGE_DUR_S = 7.0
COVERAGE_PASS = 0.9
COVERAGE_REVIEW = 0.7
SILENCE_RATIO_PASS = 0.2
SILENCE_RATIO_REVIEW = 0.4
OFFSET_PASS_S = 0.5
OFFSET_REVIEW_S = 1.5
LOW_WORD_PROBABILITY = 0.5
HIGH_NO_SPEECH_PROB = 0.6
LOW_AVG_LOGPROB = -1.0
SENTENCE_END = re.compile(r"[.!?…。]+[\"')\]]*$")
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
    sentence_end: NotRequired[bool]
    probability: NotRequired[float | None]
    avg_logprob: NotRequired[float | None]
    no_speech_prob: NotRequired[float | None]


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
    # 분할·절단 경고와 저신뢰 review 큐. 조용한 소실을 막기 위해 결과에 남긴다.
    warnings: NotRequired[list[str]]
    review: NotRequired[list[dict[str, object]]]
    asr: NotRequired[dict[str, object]]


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
    probability: float | None = None


class _AsrSegment(_JsonModel):
    id: int | str | None = None
    start: float = 0.0
    end: float = 0.0
    text: str = ""
    speaker: str | int | None = None
    words: list[_AsrWord] | None = None
    avg_logprob: float | None = None
    no_speech_prob: float | None = None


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
    # render 전 QA 배선(경고 모드): FAIL이어도 번인은 진행하되 결과를 숨기지 않는다.
    qa_verdict: str = "UNVERIFIED"
    qa_reasons: tuple[str, ...] = ()
    qa_warnings: tuple[str, ...] = ()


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


def render_caption(request: "CaptionOnlyRequest", root: Path, out: Path, *,
                   speech: object = None, intro_s: float = 0.0) -> CaptionOnlyRender:
    """supplied/asr → QA(경고) → cues → ASS → libass 번인. 기존 파일은 덮어쓰지 않는다.

    QA FAIL은 아직 차단이 아니라 경고다(시범 후 차단 승격은 Declan 판단).
    결과의 qa_verdict/qa_reasons/qa_warnings에 그대로 실어 숨기지 않는다.
    """
    kit = select_caption_kit(request.delivery_platform, request.language, request.style_tone,
                             style_profile=request.style_profile, has_speech=request.mode != "silent")
    media = confined_path(root, request.video.path)
    cues = cues_for(request, root, language=request.language, fps=request.fps)
    duration = media_duration(media)
    qa = caption_only_qa(cues, kit.profile, media_duration_s=duration, mode=request.mode,
                         speech=speech, intro_s=intro_s)
    qa_warnings = qa.warnings + tuple(cues.get("warnings", []))
    if qa.verdict != "PASS":
        qa_warnings = (f"caption QA {qa.verdict}: {', '.join(qa.reasons)}",) + qa_warnings
    text, _ = build_ass.build_ass_text(_cue_payload(cues), kit.profile, mode=request.mode)
    ass = Path(out).with_suffix(".ass")
    _ = ass.write_text(text, encoding="utf-8")
    _ = burn_captions(media, ass, Path(out))
    return CaptionOnlyRender(output=str(out), output_sha256=sha256(Path(out).read_bytes()).hexdigest(),
                             profile=kit.profile.name, pages=len(_pages(cues)),
                             media_duration_s=duration, qa_verdict=qa.verdict,
                             qa_reasons=qa.reasons, qa_warnings=qa_warnings)


def check_caption(request: "CaptionOnlyRequest", root: Path, *,
                  speech: object = None, intro_s: float = 0.0) -> CaptionOnlyQa:
    kit = select_caption_kit(request.delivery_platform, request.language, request.style_tone,
                             style_profile=request.style_profile, has_speech=request.mode != "silent")
    media = confined_path(root, request.video.path)
    cues = cues_for(request, root, language=request.language, fps=request.fps)
    return caption_only_qa(cues, kit.profile, media_duration_s=media_duration(media), mode=request.mode,
                           speech=speech, intro_s=intro_s)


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
    return asr_to_cues(data, fps=fps, profile=kit.profile, mode=request.mode,
                       asr_model="small", vad_used=False)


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
                max_cps: float | None = None,
                silence_gap_s: float = SILENCE_GAP_S,
                asr_model: str | None = None, vad_used: bool | None = None) -> CueDocument:
    """Whisper JSON → build_ass가 먹는 pages. 단어 타임스탬프를 우선하고, 없으면 쪼개지 않는다.

    패킹은 화자 변경·침묵(silence_gap_s 이상)·문장 종결에서 강제 분리하고,
    7초 캡은 단어 경계 분할로 처리한다. 단일 단어가 7초를 넘는 경우만 절단하며
    그 사실과 분할 사실을 warnings에 기록한다(조용한 소실 금지).
    페이지 경계는 fps 프레임 격자로 양자화한다. 저신뢰 ASR 구간은 삭제하지 않고
    review 큐에 표시한다.
    """
    if fps <= 0:
        raise ContractError("caption_only", "fps must be a positive integer")
    words = _words(transcript, profile)
    if not words:
        raise ContractError("caption_only", "transcript has no words")
    effective_mode = profile.default_mode if mode == "auto" else mode
    cps_hi = max_cps if max_cps is not None else (
        profile.cps_vo[1] if effective_mode == "vo" else profile.cps_silent[1]
    )
    warnings: list[str] = []
    packed = _pack(words, profile, cps_hi, silence_gap_s=silence_gap_s, warnings=warnings)
    _quantize_pages(packed, fps)
    _extend_short_pages(packed, min_dur_s)
    pages: list[CaptionPage] = []
    for source in packed:
        start = round(float(source["_start"]), 3)
        raw_end = float(source["_end"])
        end = round(min(raw_end, start + MAX_PAGE_DUR_S), 3)
        if raw_end > start + MAX_PAGE_DUR_S + 1e-9:
            warnings.append(
                f"truncated:max_duration:{start:.3f}-{raw_end:.3f}s exceeds "
                + f"{MAX_PAGE_DUR_S:.1f}s cap; end cut to {end:.3f}s")
        page: CaptionPage = {"lines": list(source["lines"]), "start": start, "end": end}
        if source["speaker"] is not None:
            page["speaker"] = source["speaker"]
        pages.append(page)
    document: CueDocument = {"pages": pages, "warnings": warnings,
                             "review": _review_queue(words)}
    if asr_model is not None or vad_used is not None:
        document["asr"] = {"model": asr_model, "vad_used": vad_used}
    return document


def _quantize_pages(pages: list[PackingPage], fps: int) -> None:
    """페이지 경계를 프레임 격자로 반올림한다. 겹침이 생기면 앞 페이지 끝을 당긴다."""
    for page in pages:
        page["_start"] = round(round(page["_start"] * fps) / fps, 3)
        page["_end"] = round(max(page["_start"] + 1.0 / fps,
                                 round(page["_end"] * fps) / fps), 3)
    for prev, nxt in zip(pages, pages[1:]):
        if prev["_end"] > nxt["_start"] and nxt["_start"] > prev["_start"]:
            prev["_end"] = nxt["_start"]


def _review_queue(words: list[CaptionWord]) -> list[dict[str, object]]:
    """저신뢰 ASR 단어/구간을 자동 삭제 없이 청취 확인 큐로 표시한다."""
    queue: list[dict[str, object]] = []
    for word in words:
        reasons: list[str] = []
        prob = word.get("probability")
        if prob is not None and prob < LOW_WORD_PROBABILITY:
            reasons.append(f"low_word_probability:{prob:.3f}")
        no_speech = word.get("no_speech_prob")
        if no_speech is not None and no_speech > HIGH_NO_SPEECH_PROB:
            reasons.append(f"high_no_speech_prob:{no_speech:.3f}")
        logprob = word.get("avg_logprob")
        if logprob is not None and logprob < LOW_AVG_LOGPROB:
            reasons.append(f"low_avg_logprob:{logprob:.3f}")
        if reasons:
            queue.append({"start": word["start"], "end": word["end"],
                          "text": word["text"], "reasons": reasons,
                          "probability": prob, "avg_logprob": logprob,
                          "no_speech_prob": no_speech})
    return queue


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
                words.append({"text": text, "start": token.start, "end": token.end,
                              "speaker": seg.speaker,
                              "sentence_end": bool(SENTENCE_END.search(token.word.strip())),
                              "probability": token.probability,
                              "avg_logprob": seg.avg_logprob,
                              "no_speech_prob": seg.no_speech_prob})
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
        words.append({"text": text, "start": seg.start, "end": seg.end, "speaker": seg.speaker,
                      "sentence_end": bool(SENTENCE_END.search(seg.text.strip())),
                      "probability": None, "avg_logprob": seg.avg_logprob,
                      "no_speech_prob": seg.no_speech_prob})
    return words


def _pack(words: list[CaptionWord], profile: CaptionStyleProfile, cps_hi: float, *,
          silence_gap_s: float = SILENCE_GAP_S,
          warnings: list[str] | None = None) -> list[PackingPage]:
    """화자 변경·침묵·문장 종결 경계에서는 CPS 여유가 있어도 페이지를 강제 분리한다.

    합치면 다음 화자/다음 문장 대사가 일찍 뜨는 스포일러가 되고 화자가 소실되기 때문이다.
    7초 캡 초과도 절단이 아니라 단어 경계 분할로 처리하고 경고를 남긴다.
    """
    pages: list[PackingPage] = []
    current: list[CaptionWord] = []
    for word in words:
        if current:
            prev = current[-1]
            boundary = (
                (prev["speaker"] != word["speaker"]
                 and (prev["speaker"] is not None or word["speaker"] is not None))
                or word["start"] - prev["end"] >= silence_gap_s
                or bool(prev.get("sentence_end"))
            )
            too_long = word["end"] - current[0]["start"] > MAX_PAGE_DUR_S + 1e-9
            if boundary or too_long or not _fits(current + [word], profile, cps_hi):
                if too_long and not boundary and warnings is not None:
                    warnings.append(
                        f"split:max_duration:page at {current[0]['start']:.3f}s split at "
                        + f"word boundary {word['start']:.3f}s to stay within "
                        + f"{MAX_PAGE_DUR_S:.1f}s cap")
                pages.append(_page(current, profile))
                current = [word]
                continue
        current = current + [word]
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
    # 동기·커버리지 3밴드(경고 모드): verdict(PASS/FAIL) 계약은 기존 하드 지표가 정하고,
    # speech 기반 판정은 sync_band/coverage/warnings로 병기한다. speech가 없으면 unverified.
    sync_band: str = "unverified"
    coverage: float | None = None
    warnings: tuple[str, ...] = ()
    review: tuple[dict[str, object], ...] = ()


def _speech_intervals(speech: object) -> list[tuple[float, float]] | None:
    """speech 구간 입력을 (start, end) 목록으로 정규화한다. None이면 미측정."""
    from collections.abc import Iterable
    from typing import cast
    if speech is None:
        return None
    if not isinstance(speech, Iterable) or isinstance(speech, (str, bytes, dict)):
        raise ContractError("caption_only", "speech must be an iterable of (start, end) intervals")
    intervals: list[tuple[float, float]] = []
    items: list[object] = list(speech)
    for item in items:
        if isinstance(item, dict):
            item_d = cast(dict[str, object], item)
            start, end = item_d.get("start"), item_d.get("end")
        elif isinstance(item, (tuple, list)):
            seq = cast(list[object] | tuple[object, ...], item)
            if len(seq) != 2:
                raise ContractError("caption_only", f"invalid speech interval: {item!r}")
            start, end = seq[0], seq[1]
        else:
            raise ContractError("caption_only", f"invalid speech interval: {item!r}")
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)) or end <= start:
            raise ContractError("caption_only", f"invalid speech interval: {item!r}")
        intervals.append((float(start), float(end)))
    return sorted(intervals)


def _union(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    merged: list[tuple[float, float]] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _overlap_total(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> float:
    total = 0.0
    for a_start, a_end in a:
        for b_start, b_end in b:
            total += max(0.0, min(a_end, b_end) - max(a_start, b_start))
    return total


def _band(value: float, pass_at: float, review_at: float, *, higher_is_better: bool) -> str:
    if higher_is_better:
        return "pass" if value >= pass_at else "review" if value >= review_at else "fail"
    return "pass" if value <= pass_at else "review" if value <= review_at else "fail"


def caption_only_qa(cues: object, profile: CaptionStyleProfile, *, media_duration_s: float,
                    mode: Literal["auto", "silent", "vo"] = "auto",
                    speech: object = None, intro_s: float = 0.0) -> CaptionOnlyQa:
    """공유 검사기(줄·글자·CPS·겹침·안전영역)를 그대로 쓰고, 미디어 경계와 표기만 더 본다.

    speech 구간이 주어지면 음성 커버리지·자막 내 무음 비율·첫 자막 상대 오프셋을
    3밴드(pass/review/fail)로 재어 coverage와 함께 병기한다(경고 모드: verdict는
    기존 하드 지표가 정한다). speech가 없으면 절대 first_start 기준을 유지하되
    intro_s 선언만큼 허용하고, 동기 판정은 unverified로 남긴다(PASS로 세지 않음).
    """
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
    intervals = _speech_intervals(speech)
    warnings: list[str] = []
    review: list[dict[str, object]] = []
    sync_band = "unverified"
    coverage: float | None = None
    extra_metrics: list[CaptionOnlyMetric] = []
    if intervals:
        caption_union = _union([(float(page["start"]), float(page["end"])) for page in pages])
        speech_union = _union(intervals)
        speech_total = sum(end - start for start, end in speech_union)
        caption_total = sum(end - start for start, end in caption_union)
        covered = _overlap_total(caption_union, speech_union)
        coverage = round(covered / speech_total, 4) if speech_total > 0 else None
        silence_ratio = round(1.0 - covered / caption_total, 4) if caption_total > 0 else 1.0
        offset = round(first_start - speech_union[0][0], 3)
        bands = {
            "speech_coverage": _band(coverage or 0.0, COVERAGE_PASS, COVERAGE_REVIEW,
                                     higher_is_better=True),
            "caption_silence_ratio": _band(silence_ratio, SILENCE_RATIO_PASS,
                                           SILENCE_RATIO_REVIEW, higher_is_better=False),
            "first_start_offset_s": _band(abs(offset), OFFSET_PASS_S, OFFSET_REVIEW_S,
                                          higher_is_better=False),
        }
        sync_band = ("fail" if "fail" in bands.values()
                     else "review" if "review" in bands.values() else "pass")
        extra_metrics = [
            CaptionOnlyMetric(name="speech_coverage", value=coverage or 0.0,
                              limit=COVERAGE_PASS, passed=bands["speech_coverage"] == "pass"),
            CaptionOnlyMetric(name="caption_silence_ratio", value=silence_ratio,
                              limit=SILENCE_RATIO_PASS,
                              passed=bands["caption_silence_ratio"] == "pass"),
            CaptionOnlyMetric(name="first_start_offset_s", value=offset,
                              limit=OFFSET_PASS_S,
                              passed=bands["first_start_offset_s"] == "pass"),
        ]
        for name, band in bands.items():
            if band != "pass":
                warnings.append(f"sync:{name}:{band}")
        # 커버리지 구멍(자막 없는 speech)을 청취 큐로 제시한다. 자동 생성은 하지 않는다.
        for s_start, s_end in speech_union:
            cursor = s_start
            for c_start, c_end in caption_union:
                if c_end <= cursor or c_start >= s_end:
                    continue
                if c_start > cursor:
                    review.append({"start": round(cursor, 3), "end": round(min(c_start, s_end), 3),
                                   "reason": "speech_without_caption"})
                cursor = max(cursor, min(c_end, s_end))
            if cursor < s_end:
                review.append({"start": round(cursor, 3), "end": round(s_end, 3),
                               "reason": "speech_without_caption"})
        first_metric = CaptionOnlyMetric(
            name="first_start_s", value=offset, limit=OFFSET_REVIEW_S,
            passed=abs(offset) <= OFFSET_REVIEW_S)
    else:
        if intervals is not None:
            warnings.append("sync:speech_empty:unverified")
        first_metric = CaptionOnlyMetric(
            name="first_start_s", value=round(first_start, 3),
            limit=round(FIRST_START_MAX_S + max(0.0, intro_s), 3),
            passed=first_start <= FIRST_START_MAX_S + max(0.0, intro_s))
    metrics = (
        CaptionOnlyMetric(name="pages_validate_errors", value=float(len(errors)),
                          limit=0.0, passed=not errors),
        first_metric,
        CaptionOnlyMetric(name="last_end_s", value=round(last_end, 3),
                          limit=round(media_duration_s + END_TOLERANCE_S, 3),
                          passed=last_end <= media_duration_s + END_TOLERANCE_S),
        CaptionOnlyMetric(name="punctuation", value=float(punctuation), limit=0.0,
                          passed=punctuation == 0),
        *extra_metrics,
    )
    # 경고 모드: sync 지표(extra_metrics)는 reasons/verdict에 넣지 않는다.
    reasons = tuple(metric.name for metric in metrics[:4] if not metric.passed)
    return CaptionOnlyQa(verdict="PASS" if not reasons else "FAIL", metrics=metrics, reasons=reasons,
                         unverified=UNVERIFIED_CAPTION, sync_band=sync_band,
                         coverage=coverage, warnings=tuple(warnings),
                         review=tuple(review))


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
