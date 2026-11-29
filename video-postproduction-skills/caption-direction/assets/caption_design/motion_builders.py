"""Finite presets: exact explicit frames, recorded bounded default shortening."""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing_extensions import assert_never
from .values import ChannelProfile, FPS, InputError, RecipeId
from .events import TextEvent, ProtectedSpan
from .motion_options import (MotionOptions, FadeOptions, SlideOptions, WipeOptions, BounceOptions,
    ShakeOptions, KaraokeOptions, UnderlineOptions, BlurOptions, SlideDirection)
from .motion_types import (MotionSchedule, MotionTrack, PhaseWindow, UnitKey, PointKey, ScaleKey,
    BlurKey, RangeKey, OpacityTrack, TranslationTrack, ScaleTrack, ClipTrack, BlurTrack, AccentTrack, UnderlineTrack)
from .motion_sample import readable_windows, sample_motion

@dataclass(frozen=True,slots=True)
class MotionBuildRequest:
    event: TextEvent
    profile: ChannelProfile
    fps: FPS
    busy: bool

@dataclass(frozen=True,slots=True)
class PhaseAsk:
    default: int
    explicit: int | None
    minimum: int


def default_options(recipe: RecipeId) -> MotionOptions:
    match recipe:
        case 'fade': return FadeOptions()
        case 'slide': return SlideOptions()
        case 'wipe_reveal': return WipeOptions()
        case 'bounce': return BounceOptions()
        case 'shake': return ShakeOptions()
        case 'karaoke_highlight': return KaraokeOptions()
        case 'underline_sweep': return UnderlineOptions()
        case 'blur_focus': return BlurOptions()
        case 'auto'|'hold'|'phrase_pop'|'word_reveal'|'color_emphasis'|'marker'|'comparison_panel'|'connector_arrow'|'step_card'|'count_up'|'progress_bar':
            raise InputError('not_new_motion',recipe)
        case _: assert_never(recipe)


def budget(available: int,asks: tuple[PhaseAsk,...]) -> tuple[tuple[int,...],tuple[str,...]]:
    counts=[ask.default if ask.explicit is None else ask.explicit for ask in asks]
    floors=[(ask.minimum if count else 0) if ask.explicit is None else count for ask,count in zip(asks,counts)]
    if available<sum(floors) or any(0<count<ask.minimum for ask,count in zip(asks,counts)):
        raise InputError('insufficient_readable_duration')
    original=sum(counts)
    while sum(counts)>available:
        candidates=[i for i,(count,floor) in enumerate(zip(counts,floors)) if count>floor]
        if not candidates:
            raise InputError('insufficient_readable_duration')
        index=max(candidates,key=lambda i:counts[i]-floors[i])
        counts[index]-=1
    return tuple(counts),('default phases shortened to reserve readable hold',) if sum(counts)<original else ()


def phases(total: int,entrance: int=0,emphasis: int=0,exit_frames: int=0) -> tuple[PhaseWindow,...]:
    counts=(entrance,emphasis,total-entrance-emphasis-exit_frames,exit_frames)
    windows: list[PhaseWindow]=[]
    offset=0
    for phase,count in zip(('entrance','emphasis','hold','exit'),counts):
        if count:
            windows.append(PhaseWindow(phase=phase,start_frame=offset,end_frame=offset+count))
            offset+=count
    return tuple(windows)


def direction_vector(direction: SlideDirection,distance: float) -> tuple[float,float]:
    match direction:
        case 'up': return 0,distance
        case 'down': return 0,-distance
        case 'left': return distance,0
        case 'right': return -distance,0
        case _: assert_never(direction)


def opacity_keys(total: int,enter: int,exit_frames: int) -> tuple[UnitKey,...]:
    values: list[UnitKey]=[]
    for frame in range(total):
        value=min(1.,frame/enter) if enter else 1.
        if exit_frames and frame>=total-exit_frames:
            value=1-(frame-(total-exit_frames))/(exit_frames-1)
        values.append(UnitKey(frame=frame,value=value))
    return tuple(values)


def build_schedule(request: MotionBuildRequest) -> MotionSchedule:
    event=request.event
    total=event.end_frame-event.start_frame
    if total>9000:
        raise InputError('motion_state_limit')
    minimum=max(1,math.ceil(200*request.fps.num/(1000*request.fps.den)))
    if total<minimum:
        raise InputError('insufficient_readable_duration')
    options=event.motion_options or default_options(event.recipe)
    default_enter=request.fps.frame(request.profile.entrance_ms/1000)
    reasons: tuple[str,...]=('default milliseconds quantized to source frame grid',)
    tracks: tuple[MotionTrack,...]
    windows=phases(total)
    match options:
        case FadeOptions()|SlideOptions():
            (enter,exit_frames),extra=budget(total-minimum,(PhaseAsk(default_enter,options.entrance_frames,1),PhaseAsk(request.fps.frame(.1),options.exit_frames,2)))
            reasons+=extra
            keys=opacity_keys(total,enter,exit_frames)
            tracks=(OpacityTrack(keys=keys),)
            windows=phases(total,enter,exit_frames=exit_frames)
            if isinstance(options,SlideOptions):
                dx,dy=direction_vector(options.direction,options.distance_em)
                points: list[PointKey]=[]
                for frame in range(total):
                    fraction=max(0.,1-frame/enter) if enter else 0.
                    if exit_frames and frame>=total-exit_frames:
                        fraction=-(frame-(total-exit_frames))/(exit_frames-1)
                    points.append(PointKey(frame=frame,dx_em=dx*fraction,dy_em=dy*fraction))
                tracks+= (TranslationTrack(keys=tuple(points)),)
        case WipeOptions()|BlurOptions()|UnderlineOptions():
            decoration=isinstance(options,UnderlineOptions)
            (enter,),extra=budget(total-1 if decoration else total-minimum,(PhaseAsk(default_enter,options.entrance_frames,1),))
            if not enter:
                raise InputError('motion_unrepresentable','entrance must change a sampled state')
            reasons+=extra
            windows=phases(total,enter)
            match options:
                case WipeOptions():
                    tracks=(ClipTrack(direction=options.direction,keys=tuple(UnitKey(frame=f,value=min(1.,f/enter)) for f in range(total))),)
                case BlurOptions():
                    tracks=(BlurTrack(keys=tuple(BlurKey(frame=f,value=options.amount_em*max(0.,1-f/enter)) for f in range(total))),)
                case UnderlineOptions():
                    tracks=(UnderlineTrack(gap_em=options.gap_em,thickness_em=options.thickness_em,
                        keys=tuple(UnitKey(frame=f,value=min(1.,f/enter)) for f in range(total))),)
                case _: assert_never(options)
        case BounceOptions():
            peak=min(1.04,request.profile.max_scale) if options.peak_scale is None else options.peak_scale
            if peak>request.profile.max_scale:
                raise InputError('motion_scale_exceeds_profile')
            (enter,settle),extra=budget(total-minimum,(PhaseAsk(default_enter,options.entrance_frames,1),PhaseAsk(max(1,request.fps.frame(.1)),options.settle_frames,1)))
            if not settle or (not enter and options.initial_scale is not None):
                raise InputError('motion_unrepresentable','bounce requires sampled peak and settle')
            reasons+=extra
            windows=phases(total,enter,settle)
            initial=.96 if options.initial_scale is None else options.initial_scale
            scales: list[ScaleKey]=[]
            for frame in range(total):
                value=1.
                if frame<enter:
                    value=initial+(peak-initial)*frame/enter
                elif frame<enter+settle:
                    t=(frame-enter)*3/settle
                    nodes=(peak,1.,min(1.01,peak),1.)
                    index=min(2,int(t));mix=t-index
                    value=nodes[index]+(nodes[index+1]-nodes[index])*mix
                scales.append(ScaleKey(frame=frame,value=value))
            tracks=(ScaleTrack(keys=tuple(scales)),)
        case ShakeOptions():
            available=total-minimum
            duration=min(request.fps.frame(.3),available) if options.shake_frames is None else options.shake_frames
            cycles=options.cycles or 2
            if options.cycles is None and duration-1<4*cycles:
                cycles=1;reasons+=('default shake reduced to one cycle for source grid/budget',)
            if duration>available or duration-1<4*cycles:
                raise InputError('insufficient_readable_duration','shake needs four intervals per cycle')
            windows=phases(total,emphasis=duration)
            points=[]
            for frame in range(total):
                q=frame/(duration-1)
                value=options.amplitude_em*(1-q)**2*math.sin(2*math.pi*cycles*q) if 0<frame<duration-1 else 0.
                points.append(PointKey(frame=frame,dx_em=value,dy_em=0))
            tracks=(TranslationTrack(keys=tuple(points)),)
        case KaraokeOptions():
            batches: dict[int,list[ProtectedSpan]]={}
            for cue in event.reveals:
                batches.setdefault(cue.frame-event.start_frame,[]).append(ProtectedSpan(start=cue.start,end=cue.end))
            ranges=[RangeKey(frame=frame,ranges=tuple(spans)) for frame,spans in sorted(batches.items())]
            if ranges[0].frame:
                ranges.insert(0,RangeKey(frame=0))
            tracks=(AccentTrack(keys=tuple(ranges)),)
        case _: assert_never(options)
    schedule=MotionSchedule(recipe=options.recipe,duration_frames=total,tracks=tracks,phases=windows,reasons=reasons)
    if not any(window.end_frame-window.start_frame>=minimum for window in readable_windows(schedule)):
        raise InputError('insufficient_readable_duration')
    if options.recipe!='karaoke_highlight' and all(sample_motion(schedule,f)==sample_motion(schedule,0) for f in range(1,total)):
        raise InputError('motion_unrepresentable','requested motion is static')
    return schedule
