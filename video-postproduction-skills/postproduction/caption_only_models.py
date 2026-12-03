"""완성 영상 + 자막만 받는 최소 수령. 프로덕션 문맥을 요구하지 않고, 없는 문맥은 선언하게 만든다."""
from typing import Literal

from pydantic import model_validator

from postproduction.common import Frozen, Nonempty, Pin, Positive

PLATFORMS = ("shorts", "tiktok", "reels", "instagram_reels", "youtube_shorts",
             "longform", "youtube_longform", "youtube")
LANGUAGES = ("ko", "en", "ja", "zh")
ABSENT_KEYS = ("production_provenance", "cut_numbers", "characters", "director_intent")


class CaptionOnlyRequest(Frozen):
    """`PostIntake`(7필수) 대신 쓰는 4입력 계약. 제작 문맥은 애초에 받지 않는다(`extra=forbid`)."""

    video: Pin
    language: Literal["ko", "en", "ja", "zh"]
    delivery_platform: Literal["shorts", "tiktok", "reels", "instagram_reels", "youtube_shorts",
                               "longform", "youtube_longform", "youtube"]
    style_tone: Nonempty
    style_profile: Nonempty | None = None
    transcript_source: Literal["asr", "supplied"]
    transcript: Pin | None = None
    fps: Positive
    mode: Literal["auto", "vo", "silent"] = "auto"
    absent_context: tuple[Nonempty, ...]
    rights_note: Nonempty | None = None

    @model_validator(mode="after")
    def _boundary(self) -> "CaptionOnlyRequest":
        if not self.absent_context:
            raise ValueError("absent_context: 이 경로에 없는 문맥을 먼저 선언해야 한다(추정 금지의 근거)")
        missing = [key for key in ABSENT_KEYS if key not in self.absent_context]
        if missing:
            raise ValueError(f"absent_context: {missing} 를 빠짐없이 선언해야 한다")
        if self.transcript_source == "supplied" and self.transcript is None:
            raise ValueError("transcript: transcript_source=supplied 이면 원고 Pin 이 필요하다")
        return self
