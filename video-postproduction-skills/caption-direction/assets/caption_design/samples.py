"""One definition of which samples screen a given event.

The planner, the structural QA and the motion layout all need the same answer: a caption's
sampled band is a property of the band, not of one frame. When a clip has more events than
sampled frames, an event can fall entirely between samples; each module used to answer that
case differently, so the planner omitted a backing plate that QA then demanded, or motion was
re-resolved against no samples and reported a mismatch. Deriving it once keeps them agreed.

A single sample inside an event's window is also not enough to clear a whole band: on a clip
that alternates bright and dark scenes, one event caught only the dark frame and was cleared at
7:1 while the rest of its band reached 0.883 mean luminance. Contrast safety has to hold at the
worst place a caption can sit, so the band's brightest sample is unioned in.
"""
from __future__ import annotations

from .models import Sample
from .events import TextEvent


def event_samples(samples: tuple[Sample, ...], event: TextEvent) -> tuple[Sample, ...]:
    """Samples inside the event's window, plus the worst-case band sample for contrast."""
    inside = tuple(s for s in samples if event.start_frame <= s.frame < event.end_frame)
    if not samples:
        return ()
    worst = max(samples, key=lambda s: s.luminance)
    if worst in inside:
        return inside
    return (*inside, worst)
