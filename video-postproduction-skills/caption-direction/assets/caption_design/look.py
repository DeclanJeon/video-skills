"""Read a clip's look from its measured samples, so the caption style belongs to the footage.

Before this module the palette came from a constant default and every clip was captioned the
same way: a Fox News segment, a 60 Minutes interview and a Fox Business commentary all received
white text on the same yellow accent. Brightness alone cannot tell those apart, because the
things that distinguish them are colour, cutting rhythm and how much the picture moves. Those
are measured here, per clip, and the numbers are what the palette and motion stages consume.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from .models import Sample

# Cutting rhythm. Frames are sampled seconds apart, so frame_difference measures scene change,
# not editing cadence: an interview with a cut every ten seconds scores the same as a montage.
# Editing pace is read from how far the sampled hue wanders, which stays low on one continuous
# setup and jumps when the clip keeps cutting between different looks.
HUE_STABLE: Final = 25.0
HUE_RESTLESS: Final = 90.0
# Chroma above this is a colour-graded look rather than a neutral news wall.
CHROMATIC_SAT: Final = 0.22


@dataclass(frozen=True, slots=True)
class ClipLook:
    """What the footage itself looks like, in numbers a later stage can act on."""

    hue: float
    saturation: float
    warmth: float
    cut_pace: float
    hue_spread: float
    brightness_swing: float
    chromatic: bool

    @property
    def pace(self) -> str:
        """How often the clip changes what it is showing."""
        if self.hue_spread >= HUE_RESTLESS:
            return 'fast'
        return 'slow' if self.hue_spread <= HUE_STABLE else 'even'

    @property
    def tonality(self) -> str:
        """The family the accent should be pulled from, so text reads as part of the frame."""
        if not self.chromatic:
            return 'neutral'
        if self.hue < 20 or self.hue >= 340:
            return 'red'
        if self.hue < 55:
            return 'amber'
        if self.hue < 170:
            return 'green'
        if self.hue < 260:
            return 'blue'
        return 'magenta'

    def as_evidence(self) -> dict[str, object]:
        return {
            'hue': round(self.hue, 1),
            'saturation': round(self.saturation, 3),
            'warmth': round(self.warmth, 3),
            'pace': self.pace,
            'cut_pace': round(self.cut_pace, 4),
            'hue_spread': round(self.hue_spread, 1),
            'brightness_swing': round(self.brightness_swing, 4),
            'tonality': self.tonality,
        }


def read_look(samples: tuple[Sample, ...]) -> ClipLook:
    """Measure the clip's colour and rhythm from the frames the analyser already decoded."""
    if not samples:
        return ClipLook(hue=0.0, saturation=0.0, warmth=0.0, cut_pace=0.0, hue_spread=0.0,
                        brightness_swing=0.0, chromatic=False)
    colourful = tuple(s for s in samples if s.saturation > 0.0)
    if colourful:
        # Weight by saturation: a mostly grey frame with a red graphic should not average the
        # hue toward a meaningless middle.
        total = sum(s.saturation for s in colourful)
        sin_sum = sum(_sin(s.hue) * s.saturation for s in colourful)
        cos_sum = sum(_cos(s.hue) * s.saturation for s in colourful)
        hue = _degrees(sin_sum / total, cos_sum / total)
        saturation = total / len(colourful)
        warmth = sum(s.warmth * s.saturation for s in colourful) / total
    else:
        hue, saturation, warmth = 0.0, 0.0, 0.0
    diffs = [s.frame_difference for s in samples]
    cut_pace = sum(diffs) / len(diffs)
    chromatic_samples = [s for s in samples if s.saturation > 0.0]
    if len(chromatic_samples) > 1:
        # Largest angle between two sampled hues; 350 and 10 degrees are 20 apart, not 340.
        angles = [s.hue for s in chromatic_samples]
        hue_spread = max(abs((a - b + 180.0) % 360.0 - 180.0)
                         for a in angles for b in angles)
    else:
        hue_spread = 0.0
    lums = [s.luminance for s in samples]
    swing = max(lums) - min(lums)
    return ClipLook(hue=hue, saturation=saturation, warmth=warmth, cut_pace=cut_pace,
                    hue_spread=hue_spread, brightness_swing=swing,
                    chromatic=saturation >= CHROMATIC_SAT)


def _sin(degrees: float) -> float:
    import math
    return math.sin(math.radians(degrees))


def _cos(degrees: float) -> float:
    import math
    return math.cos(math.radians(degrees))


def _degrees(sin_value: float, cos_value: float) -> float:
    import math
    return math.degrees(math.atan2(sin_value, cos_value)) % 360.0


def palette_for(look: ClipLook, *, base: str = '#FFFFFF') -> 'Palette':
    """Derive a caption palette from the clip's own colour instead of a fixed default.

    The accent is pulled from the footage: a Fox Business blue segment gets a blue accent, a
    warm amber news wall gets amber. Neutral footage, where no chroma clearly wins, keeps a
    high-visibility accent because inventing a tint there would look unrelated to the frame.
    The backing plate is nearly black with the clip's hue retained, so a plate reads as a
    darkened area of the same scene rather than a foreign black box.
    """
    import colorsys

    from .models import Palette
    if not look.chromatic:
        accent_hue, accent_sat, accent_val = 51.0, 1.0, 1.0
    else:
        accent_hue = look.hue
        # Keep the accent legible on near-black: raise saturation, and lift value for dark hues.
        accent_sat = max(0.62, min(1.0, look.saturation + 0.25))
        accent_val = 1.0 if look.hue < 200 else 0.94
    ar, ag, ab = colorsys.hsv_to_rgb(accent_hue / 360.0, accent_sat, accent_val)
    accent = f'#{int(ar * 255):02X}{int(ag * 255):02X}{int(ab * 255):02X}'
    br, bg, bb = colorsys.hsv_to_rgb((look.hue % 360.0) / 360.0, 0.35 if look.chromatic else 0.0, 0.055)
    backing = f'#{int(br * 255):02X}{int(bg * 255):02X}{int(bb * 255):02X}'
    return Palette(base=base, accent=accent, backing=backing, outline='#000000', contrast_min=4.5)


def motion_rhythm(look: ClipLook, event_count: int) -> tuple[str, ...]:
    """Spread caption treatments according to how the clip actually moves.

    A fast-cutting clip gets more variety and quicker entrances; a static interview keeps mostly
    plain fades because constant motion would fight the calm picture. Accent-bearing recipes
    (karaoke, underline) are included on purpose: without them the derived accent colour never
    reaches the frame, since a plain fade only ever draws the base colour.
    """
    if event_count <= 0:
        return ()
    # karaoke_highlight is the only recipe the schema allows to carry reveals, so it is the one
    # accent-bearing treatment used here; underline_sweep would reject the cues outright.
    if look.pace == 'fast':
        pattern = ('fade', 'slide', 'karaoke_highlight', 'fade', 'bounce',
                   'slide', 'fade', 'karaoke_highlight')
    elif look.pace == 'even':
        pattern = ('fade', 'slide', 'fade', 'karaoke_highlight', 'fade', 'slide')
    else:
        pattern = ('fade', 'fade', 'karaoke_highlight', 'fade', 'fade', 'fade', 'karaoke_highlight')
    return tuple(pattern[i % len(pattern)] for i in range(event_count))


def entrance_ms_for(look: ClipLook) -> int:
    """Faster clips need quicker entrances; a calm setup can afford a slower settle."""
    if look.pace == 'fast':
        return 110
    return 160 if look.pace == 'slow' else 130
