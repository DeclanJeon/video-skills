"""Current artifact work graph and native finishing projection; a working master is not final reported QA."""
from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from postproduction.backends.base import CapabilitySnapshot
from postproduction.backends.effect_models import PlateManifest
from postproduction.common import Frame, Frozen, Nonempty, Pin, Positive, SourceRange
from postproduction.edit_models import DeliveryProfile
from postproduction.job_models import ArtifactRef

type MixMode = Literal["soundcraft_mix", "native_picture_audio", "silent_master"]


class FinishingRecipe(Frozen):
    format: Literal["post-finishing/1"]
    id: Nonempty
    branch: Nonempty
    picture: Nonempty
    plates: tuple[Nonempty, ...]
    mix: Nonempty | None = None
    mix_mode: MixMode = "soundcraft_mix"

    @model_validator(mode="after")
    def validate_mix_contract(self) -> Self:
        if self.mix_mode == "soundcraft_mix" and self.mix is None:
            raise ValueError("mix artifact id is required when mix_mode is soundcraft_mix")
        if self.mix_mode != "soundcraft_mix" and self.mix is not None:
            raise ValueError("mix artifact id must be None unless mix_mode is soundcraft_mix")
        return self


class PlatePlacement(Frozen):
    artifact: ArtifactRef
    manifest: PlateManifest
    start_frame: Frame


class FinishingInputs(Frozen):
    picture: ArtifactRef
    plates: tuple[PlatePlacement, ...]
    mix: ArtifactRef | None = None
    mix_mode: MixMode = "soundcraft_mix"
    profile: DeliveryProfile
    total_frames: Positive

    @property
    def pins(self) -> tuple[Pin, ...]:
        mix_pins = (self.mix.pin,) if self.mix is not None else ()
        return (self.picture.pin, *(f for p in self.plates for f in p.manifest.frames), *mix_pins)


class NativePlacement(Frozen):
    source: Pin
    track: Nonempty
    start_tick: Frame
    duration_ticks: Positive
    source_range: SourceRange
    source_unit: Literal["frames","samples","still"]


class FinishingPlan(Frozen):
    workspace: Path
    owner: Nonempty
    capability: CapabilitySnapshot
    recipe: FinishingRecipe
    recipe_pin: Pin
    inputs: FinishingInputs
