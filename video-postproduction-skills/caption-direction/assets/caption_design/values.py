"""Immutable JSON values and explicit domain errors."""
from __future__ import annotations
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path
from typing import Annotated, Literal, NewType, ClassVar, Final
from typing_extensions import Self
from pydantic import BaseModel, ConfigDict, Field, model_validator

SourceId = NewType("SourceId", str)
EventId = NewType("EventId", str)
Frame = NewType("Frame", int)
Renderer = Literal["ass", "effectcraft"]
NewRecipeId = Literal["fade","slide","wipe_reveal","bounce","shake","karaoke_highlight","underline_sweep","blur_focus"]
NEW_RECIPES: Final[tuple[NewRecipeId,...]] = ("fade","slide","wipe_reveal","bounce","shake","karaoke_highlight","underline_sweep","blur_focus")
RecipeId = Literal["auto","hold","phrase_pop","word_reveal","color_emphasis","marker","comparison_panel","connector_arrow","step_card","count_up","progress_bar"] | NewRecipeId
HexColor = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]

class InputError(ValueError):
    """Domain failure with a stable machine-readable code."""
    def __init__(self, code: str, detail: str = "") -> None:
        self.code: str = code
        self.detail: str = detail
        super().__init__(f"{code}: {detail}")

class FontResolutionError(InputError):
    """An exact font could not be resolved."""
class LayoutConflict(InputError):
    """Meaning or animated layout cannot fit."""
class UnsupportedCapability(InputError):
    """Renderer cannot execute the selected recipe."""
class StaleApproval(InputError):
    """Approved content no longer matches inputs."""
class RenderFailure(InputError):
    """A local renderer failed."""

class Model(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

class FPS(Model):
    num: int = Field(default=30, gt=0)
    den: int = Field(default=1, gt=0)
    def frame(self, seconds: float) -> int:
        if seconds < 0 or not math.isfinite(seconds):
            raise InputError("invalid_seconds", str(seconds))
        return int(Fraction(str(seconds)) * self.num / self.den + Fraction(1,2))
    def seconds(self, frame: int) -> float:
        return float(Fraction(frame*self.den,self.num))

class FrameInterval(Model):
    start_frame: int = Field(ge=0)
    end_frame: int = Field(gt=0)
    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end_frame <= self.start_frame:
            raise InputError("invalid_interval")
        return self

class Bounds(Model):
    x: float = Field(ge=0)
    y: float = Field(ge=0)
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    def contains(self, other: Bounds) -> bool:
        return (other.x >= self.x and other.y >= self.y
                and other.x+other.width <= self.x+self.width
                and other.y+other.height <= self.y+self.height)
    def intersects(self, other: Bounds) -> bool:
        return (self.x < other.x+other.width and other.x < self.x+self.width
                and self.y < other.y+other.height and other.y < self.y+self.height)

class SourceRef(Model):
    id: SourceId
    path: Path
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    kind: Literal["video","audio","annotation"] = "video"

class Evidence(Model):
    property: str
    value: float | int | str | bool | None = None
    origin: Literal["measured","observed","inferred","proposed"]
    reference: str | None = None
    interval: FrameInterval | None = None
    confidence: float | None = Field(default=None,ge=0,le=1)
    @model_validator(mode="after")
    def traced(self) -> Self:
        if self.value is not None and not self.reference:
            raise InputError("evidence_required", self.property)
        return self

class FontRef(Model):
    path: Path
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    family: str
    style: str
    license_ref: str = Field(min_length=1)
    coverage: str

class Palette(Model):
    base: HexColor = "#FFFFFF"
    accent: HexColor = "#FFD400"
    backing: HexColor = "#080D14"
    outline: HexColor = "#000000"
    contrast_min: float = Field(default=4.5,gt=1,le=21)

class ChannelProfile(Model):
    id: str = "neutral-shortform-v1"
    version: str = "1"
    reference_width: int = Field(default=1080,gt=0)
    reference_height: int = Field(default=1920,gt=0)
    font_px: int = Field(default=90,ge=12,le=400)
    max_lines: int = Field(default=2,ge=1,le=4)
    safe: Bounds = Bounds(x=90,y=1240,width=900,height=280)
    palette: Palette = Palette()
    entrance_ms: int = Field(default=130,ge=0,le=2000)
    max_scale: float = Field(default=1.06,ge=1,le=2)
    # False means the palette is derived from the clip's own measured colour. Set True only when
    # a channel has deliberately fixed its colours; leaving it True by default made every clip
    # receive the same white-on-yellow captions regardless of what the footage looked like.
    locked_palette: bool = False

class Finding(Model):
    code: str
    severity: Literal["error","warning","info"]
    event_id: EventId | None = None
    detail: str = ""
    evidence_ref: str | None = None

def canonical_hash(value: BaseModel) -> str:
    payload = json.dumps(value.model_dump(mode="json"),sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()

def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024*1024),b""):
            digest.update(chunk)
    return digest.hexdigest()
