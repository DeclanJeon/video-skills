from _font_helper import TEST_FONT
"""The caption palette must belong to the footage, not to a constant default.

Three different news shorts previously received identical captions (white base, #FFD400 accent,
#080D14 backing) because ChannelProfile.locked_palette defaulted to True and nothing looked at
the clip's own colour. These tests pin the two halves of the fix: the measurement reads colour
off the samples, and the planner uses it when the palette is not locked.
"""
from pathlib import Path

from caption_design.analysis import AnalysisRequest, analyze
from caption_design.look import ClipLook, palette_for, read_look
from caption_design.models import AnalysisReport, Bounds, ChannelProfile, DesignRequest, Sample, TextEvent
from caption_design.planner import design
from caption_design.typography import FontRequest, resolve_font
from caption_design.values import Palette

SKILL = Path(__file__).resolve().parents[1]
BAND = Bounds(x=0, y=100, width=600, height=400)


def sample(hue: float, saturation: float, *, frame: int = 0, warmth: float = 0.0) -> Sample:
    return Sample(frame=frame, region=BAND, luminance=0.1, edge_density=0.02,
                  frame_difference=0.01, reference=f'f{frame}', hue=hue,
                  saturation=saturation, warmth=warmth)


def test_measured_colour_reaches_the_palette():
    red = read_look((sample(5.0, 0.5), sample(10.0, 0.5, frame=30)))
    blue = read_look((sample(215.0, 0.5), sample(220.0, 0.5, frame=30)))
    assert palette_for(red).accent != palette_for(blue).accent
    assert palette_for(red).accent.startswith('#FF')
    assert palette_for(blue).accent != '#FFD400'


def test_neutral_footage_keeps_a_visible_accent():
    look = read_look((sample(0.0, 0.0), sample(0.0, 0.0, frame=30)))
    assert not look.chromatic
    # Neutral footage has no hue to borrow, so the accent stays the high-visibility amber.
    assert palette_for(look).accent == palette_for(ClipLook(hue=0.0, saturation=0.0, warmth=0.0,
                                                           cut_pace=0.0, hue_spread=0.0,
                                                           brightness_swing=0.0,
                                                           chromatic=False)).accent
    assert palette_for(look).accent.upper().startswith('#FF')


def test_opposite_hues_are_not_averaged_into_a_grey():
    # 350 and 10 degrees are 20 apart, so the mean hue must sit near 0, not near 180.
    look = read_look((sample(350.0, 0.5), sample(10.0, 0.5, frame=30)))
    assert look.hue < 20 or look.hue > 340
    assert look.chromatic


def test_planner_derives_a_different_palette_per_clip():
    font = resolve_font(FontRequest(path=TEST_FONT, license_ref='OFL'))
    event = TextEvent(id='a', text='다른 영상 다른 색', start_frame=0, end_frame=60, recipe='fade')

    def planned(samples: tuple[Sample, ...]) -> Palette:
        report = AnalysisReport(width=608, height=1080, duration_frames=60,
                                events=(event,), samples=samples)
        return design(DesignRequest(analysis=report, font=font, renderer='effectcraft',
                                    profile=ChannelProfile(safe=BAND, font_px=48,
                                                           locked_palette=False))).events[0].palette

    warm = planned((sample(18.0, 0.55), sample(20.0, 0.55, frame=30)))
    cool = planned((sample(212.0, 0.55), sample(214.0, 0.55, frame=30)))
    assert warm.accent != cool.accent


def test_locked_palette_still_wins_over_measured_colour():
    font = resolve_font(FontRequest(path=TEST_FONT, license_ref='OFL'))
    event = TextEvent(id='a', text='잠긴 색', start_frame=0, end_frame=60, recipe='fade')
    report = AnalysisReport(width=608, height=1080, duration_frames=60, events=(event,),
                            samples=(sample(215.0, 0.6),))
    locked = Palette(accent='#123456')
    plan = design(DesignRequest(analysis=report, font=font, renderer='effectcraft',
                                profile=ChannelProfile(safe=BAND, font_px=48,
                                                       palette=locked, locked_palette=True)))
    assert plan.events[0].palette.accent == '#123456'


def test_analysis_measures_colour_from_real_frames(tmp_path):
    import subprocess
    video = tmp_path / 'blue.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    'color=c=blue:s=608x1080:d=1:r=10', '-pix_fmt', 'yuv420p', str(video)],
                   check=True)
    report = analyze(AnalysisRequest(video=video, sample_count=3, roi=BAND))
    look = read_look(report.samples)
    assert look.chromatic
    assert 200.0 <= look.hue <= 250.0, look.as_evidence()


def test_rhythm_differs_by_measured_pace():
    from caption_design.look import entrance_ms_for, motion_rhythm
    fast = ClipLook(hue=10.0, saturation=0.5, warmth=0.1, cut_pace=0.2, hue_spread=140.0,
                    brightness_swing=0.2, chromatic=True)
    slow = ClipLook(hue=10.0, saturation=0.5, warmth=0.1, cut_pace=0.02, hue_spread=5.0,
                    brightness_swing=0.05, chromatic=True)
    assert fast.pace == 'fast' and slow.pace == 'slow'
    fast_rhythm = motion_rhythm(fast, 8)
    slow_rhythm = motion_rhythm(slow, 8)
    assert fast_rhythm != slow_rhythm
    assert entrance_ms_for(fast) < entrance_ms_for(slow)
    # Accent-bearing recipes must appear, or a derived accent never reaches the frame.
    assert 'karaoke_highlight' in fast_rhythm
    assert 'karaoke_highlight' in slow_rhythm


def test_slow_clip_is_mostly_fades():
    from caption_design.look import motion_rhythm
    slow = ClipLook(hue=10.0, saturation=0.5, warmth=0.1, cut_pace=0.01, hue_spread=2.0,
                    brightness_swing=0.02, chromatic=True)
    rhythm = motion_rhythm(slow, 12)
    assert rhythm.count('fade') > len(rhythm) // 2
