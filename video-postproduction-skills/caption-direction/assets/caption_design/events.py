"""Logical text and explicit explanatory-graphics payloads."""
from __future__ import annotations
from typing import Annotated, Literal
from typing_extensions import Self
from decimal import Decimal, ROUND_HALF_UP,InvalidOperation
from pydantic import Field, model_validator
from .values import Bounds, EventId, FrameInterval, InputError, Model, RecipeId, NEW_RECIPES
from .motion_options import MotionOptions

class ProtectedSpan(Model):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end <= self.start:
            raise InputError("invalid_span")
        return self

class Reveal(ProtectedSpan):
    frame: int = Field(ge=0)

class DisplayAlias(ProtectedSpan):
    replacement: str = Field(min_length=1)
    reference: str = Field(min_length=1)

class CounterData(Model):
    kind: Literal["counter"] = "counter"
    start: float
    end: float
    unit: str = ""
    decimals: int | None = Field(default=None,ge=0,le=6)

    @property
    def precision(self) -> int:
        return self.decimals if self.decimals is not None else max(len(format(Decimal(str(value)).normalize(),"f").partition(".")[2]) for value in (self.start,self.end))

    def display(self, fraction: float) -> str:
        precision=self.precision
        if precision>6:
            raise InputError("counter_precision_requires_explicit_rounding")
        value=Decimal(str(self.start))+(Decimal(str(self.end))-Decimal(str(self.start)))*Decimal(str(fraction))
        try:
            number=value.quantize(Decimal(1).scaleb(-precision),rounding=ROUND_HALF_UP)
        except InvalidOperation as exc:
            raise InputError("counter_value_unrepresentable") from exc
        return f"{number:.{precision}f}{self.unit}"

class ComparisonData(Model):
    kind: Literal["comparison"] = "comparison"
    left: str = Field(min_length=1)
    right: str = Field(min_length=1)

class ArrowData(Model):
    kind: Literal["arrow"] = "arrow"
    start: tuple[float,float]
    end: tuple[float,float]
    @model_validator(mode="after")
    def distinct(self) -> Self:
        if self.start == self.end or min(*self.start,*self.end) < 0:
            raise InputError("invalid_arrow")
        return self

class StepsData(Model):
    kind: Literal["steps"] = "steps"
    labels: tuple[str,...] = Field(min_length=1,max_length=5)
    @model_validator(mode="after")
    def labeled(self) -> Self:
        if any(not label.strip() for label in self.labels):
            raise InputError("empty_step_label")
        return self

class ProgressData(Model):
    kind: Literal["progress"] = "progress"
    start: float = Field(ge=0,le=1)
    end: float = Field(ge=0,le=1)

Graphics = Annotated[CounterData | ComparisonData | ArrowData | StepsData | ProgressData, Field(discriminator="kind")]

class TextEvent(FrameInterval):
    id: EventId
    text: str = Field(min_length=1)
    transcript_text: str | None = None
    display_aliases: tuple[DisplayAlias,...] = ()
    role: Literal["speech","hook","emphasis","explanation","disclosure"] = "speech"
    recipe: RecipeId = "auto"
    motion_options: MotionOptions | None = None
    protected: tuple[ProtectedSpan,...] = ()
    reveals: tuple[Reveal,...] = ()
    data: Graphics | None = None
    region: Bounds | None = None
    @model_validator(mode="after")
    def linked(self) -> Self:
        if self.motion_options is not None and self.motion_options.recipe!=self.recipe:
            raise InputError('motion_options_mismatch',self.id)
        if self.recipe in NEW_RECIPES:
            if self.data is not None:
                raise InputError('unexpected_graphic_payload',self.id)
            if self.recipe=='karaoke_highlight' and not self.reveals:
                raise InputError('reveal_timing_required',self.id)
            if self.recipe!='karaoke_highlight' and self.reveals:
                raise InputError('unused_reveals',self.id)
        if any(ord(c)<32 or 127<=ord(c)<160 or c in "\u2028\u2029" for c in self.text):
            raise InputError("unsupported_caption_control",self.id)
        if not self.text.strip():
            raise InputError("empty_text")
        for span in (*self.protected,*self.reveals):
            if span.end > len(self.text):
                raise InputError("span_outside_text", self.id)
        if self.display_aliases and self.transcript_text is None:
            raise InputError("alias_transcript_required",self.id)
        if self.transcript_text is not None:
            pieces: list[str]=[]
            offset=0
            for alias in self.display_aliases:
                if alias.start<offset or alias.end>len(self.transcript_text):
                    raise InputError("invalid_display_alias",self.id)
                pieces.extend((self.transcript_text[offset:alias.start],alias.replacement))
                offset=alias.end
            pieces.append(self.transcript_text[offset:])
            if "".join(pieces)!=self.text:
                raise InputError("display_alias_mismatch",self.id)
        previous = self.start_frame
        for reveal in self.reveals:
            if not self.start_frame <= reveal.frame < self.end_frame or reveal.frame < previous:
                raise InputError("invalid_reveal_time", self.id)
            previous = reveal.frame
        ranges = sorted((span.start,span.end) for span in self.reveals)
        if any(a[1]>b[0] for a,b in zip(ranges,ranges[1:])):
            raise InputError("overlapping_reveal_ranges", self.id)
        if self.reveals:
            if list(self.reveals)!=sorted(self.reveals,key=lambda r:r.start):
                raise InputError("backward_reveal_ranges",self.id)
            if any(not char.isspace() and not any(r.start<=index<r.end for r in self.reveals) for index,char in enumerate(self.text)):
                raise InputError("incomplete_reveal_coverage",self.id)
        return self
