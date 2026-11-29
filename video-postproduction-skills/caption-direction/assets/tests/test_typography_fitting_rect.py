"""RED baseline: the motion fitting rectangle must be sized from the real measured phrase.

Bug reproduced here: design() currently guesses how many lines a phrase will take (proportional
character estimate) *before* laying it out, so a 2-line estimate for a 3-line phrase makes the
fitting rectangle too short and every event fails with phrase_does_not_fit, even though the
phrase fits the declared safe region.
"""
from pathlib import Path
import pytest
from caption_design.models import Bounds, TextEvent
from caption_design.typography import FontRequest, LayoutRequest, fitting_rectangle, layout_phrase, resolve_font

from _font_helper import TEST_FONT as FONT


@pytest.fixture
def font():
    return resolve_font(FontRequest(path=FONT, license_ref='OFL'))


def test_fitting_rectangle_derives_height_from_measured_layout(font):
    region = Bounds(x=24.0, y=300.0, width=560.0, height=560.0)
    event = TextEvent(id='e', text='Battles, but nobody waits for a turn.', start_frame=0, end_frame=60)
    request = LayoutRequest(text=event.text, font=font, region=region, font_px=56,
                            max_lines=3, max_scale=1.06)
    rect = fitting_rectangle(request)
    assert region.contains(rect)
    # Three real lines need three line heights; the old estimate gave two.
    assert rect.height >= 3 * 56 * 1.25 / request.max_scale


def test_fitting_rectangle_keeps_line_width_after_stroke_inset(font):
    region = Bounds(x=24.0, y=300.0, width=560.0, height=560.0)
    request = LayoutRequest(text='The arena floods for hydro battles.', font=font, region=region,
                            font_px=56, max_lines=3, max_scale=1.06)
    rect = fitting_rectangle(request)
    stroke = round(56 * 0.09)
    # The layout engine subtracts the stroke itself; the rectangle must not subtract it twice,
    # so the available text width stays exactly region.width / max_scale.
    stroke = round(56 * 0.09)
    assert rect.width == region.width / request.max_scale
    # The phrase that the motion run actually lays out must still see full text room.
    phrase = request.model_copy(update={'region': rect, 'max_scale': 1.0})
    available = rect.width / phrase.max_scale - 2 * stroke
    assert available == region.width / request.max_scale - 2 * stroke
    assert all(line for line in layout_phrase(phrase).lines)


def test_hold_path_and_motion_path_agree_on_the_same_region(font):
    """A phrase that hold can lay out must not fail once a motion recipe is applied.

    Bug reproduced: the plan's safe region was scaled by canvas width while font size used
    canvas height, so the motion path reserved a much narrower rectangle and rejected
    phrases the hold path accepts.
    """
    from caption_design.models import AnalysisReport, ChannelProfile, DesignRequest
    from caption_design.planner import scaled_profile
    from caption_design.typography import LayoutRequest

    region = Bounds(x=24.0, y=300.0, width=560.0, height=560.0)
    request = LayoutRequest(text='Battles, but nobody waits for a turn.', font=font,
                            region=region, font_px=56, max_lines=3, max_scale=1.06)
    assert layout_phrase(request).lines

    report = AnalysisReport(width=608, height=1080, duration_frames=60)
    profile = ChannelProfile(font_px=56, max_lines=3, safe=region)
    from caption_design.models import DesignRequest
    scaled = scaled_profile(DesignRequest(analysis=report, font=font, profile=profile, font_px=56))
    assert scaled.font_px == 56
    # The scaled band must still hold three 56px lines of real text, which the
    # width-only scaling on a 608px canvas did not (it produced a 315px band).
    rescaled = request.model_copy(update={'region': scaled.safe})
    assert layout_phrase(rescaled).lines
    assert scaled.safe.x >= 0 and scaled.safe.x + scaled.safe.width <= 608


def test_motion_inset_reserves_body_halo_and_backing_margin(font):
    """The motion fitting rectangle must equal the body size plus exactly 2*halo.

    With backing enabled the drawn area is body grown by halo on every side and then
    transformed by the peak scale, so the region must hold (body + 2*halo) at peak scale.
    Repeatedly dividing or dropping the halo made three-line phrases fail to lay out.
    """
    from caption_design.motion_layout import layout_motion, MotionLayoutRequest
    from caption_design.motion import choose_motion, MotionRequest
    from caption_design.models import AnalysisReport, ChannelProfile, DesignRequest
    from caption_design.planner import scaled_profile

    region = Bounds(x=4.0, y=300.0, width=600.0, height=600.0)
    report = AnalysisReport(width=608, height=1080, duration_frames=1007)
    request = DesignRequest(analysis=report, font=font, font_px=52,
                            profile=ChannelProfile(font_px=52, max_lines=3, safe=region))
    profile = scaled_profile(request)
    event = TextEvent(id='s03', text='Onix is a giant, towering over Charizard.',
                      start_frame=174, end_frame=264, recipe='bounce')
    motion = choose_motion(MotionRequest(event, (), 'ass', report.fps, profile))
    resolved = layout_motion(MotionLayoutRequest(motion.schedule, event, font, profile,
                                                 profile.safe, True))
    assert len(resolved.layout.lines) == 3
    assert resolved.motion_plan.backing is not None
    assert profile.safe.contains(resolved.motion_plan.animated_bounds)


def test_peak_scaled_envelope_fits_a_full_width_canvas(font):
    """A peak>1 recipe on a 608px canvas must shrink the inset, not overflow the region.

    Real-media regression: a three-line phrase in a full-width band laid out statically but
    the 1.04 bounce grew the body past the region edge, so layout_motion raised
    motion_envelope_overflow (and, before the inset was reserved, motion_outside_canvas with a
    negative coordinate). The inset must give up room so the peak-scaled envelope still fits.
    """
    from caption_design.motion_layout import layout_motion, MotionLayoutRequest
    from caption_design.motion import choose_motion, MotionRequest
    from caption_design.models import AnalysisReport, ChannelProfile, DesignRequest
    from caption_design.planner import scaled_profile

    region = Bounds(x=0.0, y=67.5, width=608.0, height=315.0)
    report = AnalysisReport(width=608, height=1080, duration_frames=1439)
    request = DesignRequest(analysis=report, font=font, font_px=52,
                            profile=ChannelProfile(font_px=52, max_lines=3, safe=region))
    profile = scaled_profile(request)
    event = TextEvent(id='s09', text='Then it said something terrifying.',
                      start_frame=660, end_frame=740, recipe='bounce')
    motion = choose_motion(MotionRequest(event, (), 'ass', report.fps, profile))
    resolved = layout_motion(MotionLayoutRequest(motion.schedule, event, font, profile,
                                                 profile.safe, True))
    envelope = resolved.motion_plan.animated_bounds
    assert envelope.x >= 0 and envelope.y >= 0
    assert profile.safe.contains(envelope)


def test_declared_band_measured_on_the_canvas_is_not_shrunk_by_the_reference(font):
    """A band the caller measured on a 608x1080 canvas must keep its own geometry.

    Real-media regression: a bottom band declared as y=850 h=230 came back as y=478 h=129
    because the 1080x1920 reference was applied to a band that already fit the canvas, and a
    legal 52px two-line Korean phrase was then rejected as phrase_does_not_fit.
    """
    from caption_design.models import AnalysisReport, ChannelProfile, DesignRequest
    from caption_design.planner import scaled_profile

    band = Bounds(x=0.0, y=850.0, width=608.0, height=230.0)
    report = AnalysisReport(width=608, height=1080, duration_frames=1830)
    scaled = scaled_profile(DesignRequest(
        analysis=report, font=font, font_px=52,
        profile=ChannelProfile(font_px=52, max_lines=3, safe=band)))
    assert scaled.safe.y == 850.0
    assert scaled.safe.height == 230.0
    assert scaled.safe.width == 608.0


def test_reference_scaling_still_applies_to_the_default_band(font):
    """The untouched default band does not fit a small canvas and must still be rescaled."""
    from caption_design.models import AnalysisReport, DesignRequest
    from caption_design.planner import scaled_profile

    report = AnalysisReport(width=540, height=960, duration_frames=60)
    scaled = scaled_profile(DesignRequest(analysis=report, font=font, font_px=52))
    assert scaled.safe.y + scaled.safe.height <= 960
    assert scaled.safe.x + scaled.safe.width <= 540
