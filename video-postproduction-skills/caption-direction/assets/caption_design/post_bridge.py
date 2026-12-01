"""Bridge approved postproduction CaptionCue records into caption_design without altering text."""
from __future__ import annotations

from typing import Any, Literal

from .events import Reveal, TextEvent
from .models import AnalysisReport, DesignRequest, FPS, FontRef
from .profiles import CaptionStyleProfile
from .values import InputError, RecipeId


def audio_mode_for_speech(has_speech: bool) -> Literal["vo", "silent"]:
    """Map pipeline-agnostic speech presence to caption-direction audio_mode."""
    return "vo" if has_speech else "silent"
def cues_to_events(
    cues: list[dict[str, Any]],
    *,
    recipe: RecipeId = "fade",
) -> tuple[TextEvent, ...]:
    """Convert approved postproduction CaptionCue dicts into caption_design TextEvents.

    Preserves exact approved literal text and master_range frames. Word reveals are emitted
    ONLY when `word_highlight` is True and real `words` timestamps are supplied.
    """
    events: list[TextEvent] = []
    for cue in cues:
        cue_id = str(cue["id"])
        text = str(cue["text"])
        mr = cue["master_range"]
        start_frame = int(mr["start"])
        end_frame = int(mr["end"])
        word_highlight = bool(cue.get("word_highlight", False))
        raw_words = cue.get("words") or []

        if word_highlight and not raw_words:
            raise InputError("word_timestamps_required", cue_id)

        reveals: list[Reveal] = []
        if word_highlight and raw_words:
            cursor = 0
            for word in raw_words:
                wtext = str(word["text"])
                pos = text.find(wtext, cursor)
                if pos < 0:
                    raise InputError("mapped_word_not_in_text", f"{cue_id}:{wtext}")
                wstart = int(word["master_range"]["start"])
                reveals.append(Reveal(start=pos, end=pos + len(wtext), frame=wstart))
                cursor = pos + len(wtext)

        role_map = {
            "dialogue": "speech",
            "translation": "speech",
            "editorial": "callout",
            "title": "title",
        }
        kind = str(cue.get("kind", "dialogue"))
        event_role = role_map.get(kind, "speech")
        chosen_recipe: RecipeId = "karaoke_highlight" if reveals else recipe

        events.append(
            TextEvent(
                id=cue_id,
                text=text,
                start_frame=start_frame,
                end_frame=end_frame,
                role=event_role,
                recipe=chosen_recipe,
                reveals=tuple(reveals),
            )
        )
    return tuple(events)


def cues_to_design_request(
    cues: list[dict[str, Any]],
    *,
    profile: CaptionStyleProfile,
    font: FontRef,
    fps: FPS,
    duration_frames: int,
    width: int | None = None,
    height: int | None = None,
    renderer: str = "ass",
    recipe: RecipeId = "fade",
    has_speech: bool | None = None,
) -> DesignRequest:
    """Create a caption_design DesignRequest from approved postproduction CaptionCues."""
    _ = None if has_speech is None else audio_mode_for_speech(has_speech)
    w, h = width or profile.canvas[0], height or profile.canvas[1]
    events = cues_to_events(cues, recipe=recipe)
    report = AnalysisReport(
        width=w,
        height=h,
        fps=fps,
        duration_frames=duration_frames,
        events=events,
        alignment="reviewed",
    )
    return DesignRequest(
        analysis=report,
        font=font,
        profile=profile.to_channel_profile(),
        renderer=renderer,
    )


def cues_to_quick_pages(
    cues: list[dict[str, Any]],
    *,
    fps: FPS,
    profile: CaptionStyleProfile,
    has_speech: bool | None = None,
) -> dict[str, Any]:
    """Convert approved CaptionCues to quick cues.json format for build_ass / render_caption_pngs."""
    pages = []
    for cue in cues:
        mr = cue["master_range"]
        pages.append({
            "start": round(fps.seconds(int(mr["start"])), 3),
            "end": round(fps.seconds(int(mr["end"])), 3),
            "lines": [str(cue["text"])],
            "emph": None,
            "speaker": cue.get("speaker"),
            "kind": cue.get("kind", "dialogue"),
        })
    out: dict[str, Any] = {
        "profile": profile.name,
        "pages": pages,
        "style": {
            "fill": profile.palette.base,
            "outline": profile.palette.outline,
            "accent": profile.palette.accent,
        },
    }
    if has_speech is not None:
        out["has_speech"] = has_speech
        out["audio_mode"] = audio_mode_for_speech(has_speech)
    return out
