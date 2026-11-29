"""Phrase-preserving libass adapter and checked local previews."""
from __future__ import annotations
import shutil
import subprocess
from pathlib import Path
from ..models import (CompileRequest, CompileResult, PlannedEvent, PreviewRequest,
    PreviewResult, RenderFailure, UnsupportedCapability)
from ..motion import ASS_RECIPES
from ..planner import validate_execution
from ..qa import check
from ..artifacts import inventory
from .ass_fonts import resolve_face,verify_selected_font
from ..output import reserve_output,preview_frames

from .ass_syntax import grid_time,stamp,bgr
from .ass_motion import AssMotionRequest,compile_motion_ass

def body(item: PlannedEvent, request: CompileRequest) -> str:
    event=item.event
    if any(c in event.text for c in "{}\\"):
        raise UnsupportedCapability("literal_ass_syntax_use_effectcraft",event.id)
    # Map inserted hard line breaks to the logical text offsets; natural spaces remain native.
    visible: list[str]=[]
    offset=0
    for index,line in enumerate(item.layout.lines):
        start=event.text.index(line,offset)
        if index:
            visible.append("\\N")
        edges=sorted({start,start+len(line),*(x for r in event.reveals for x in (r.start,r.end) if start<x<start+len(line))})
        for left,right in zip(edges,edges[1:]):
            delay=0
            if item.recipe=="word_reveal":
                covering=[r for r in event.reveals if r.start<=left<r.end]
                if covering:
                    fps=request.plan.analysis.fps
                    delay=grid_time(covering[0].frame,fps,1000)-grid_time(event.start_frame,fps)*10
            tags="\\alpha&H00&" if not delay else f"\\alpha&HFF&\\t({max(0,delay-1)},{delay},\\alpha&H00&)"
            visible.append("{"+tags+"}"+event.text[left:right])
        offset=start+len(line)
    return "".join(visible)

def compile_plan(request: CompileRequest) -> CompileResult:
    validate_execution(request)
    plan=request.plan
    if plan.renderer!="ass":
        raise UnsupportedCapability("renderer_mismatch")
    new_events={item.event.id:compile_motion_ass(AssMotionRequest(item,request)) for item in plan.events if item.motion_plan is not None}
    for item in plan.events:
        if item.recipe not in ASS_RECIPES and item.motion_plan is None:
            raise UnsupportedCapability("unsupported_recipe",item.recipe)
        _=body(item,request)
        _=stamp(item.event.start_frame,request),stamp(item.event.end_frame,request)
    face=resolve_face(plan.font)
    out=reserve_output(request.output_dir,plan.plan_hash)
    project=out/"captions.ass"
    if project.exists():
        raise RenderFailure("output_exists",str(project))
    fonts=out/"fonts"
    fonts.mkdir(exist_ok=True)
    _=shutil.copyfile(plan.font.path,fonts/(plan.font.sha256+plan.font.path.suffix))
    a=plan.analysis
    header=f"[Script Info]\nScriptType: v4.00+\nPlayResX: {a.width}\nPlayResY: {a.height}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
    header+="Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
    header+=f"Style: Caption,{face.fullname},{plan.profile.font_px},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n\n[Events]\n"
    header+="Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    lines=[header]
    for item in plan.events:
        if item.event.id in new_events:
            lines.extend(new_events[item.event.id].lines)
            continue
        e=item.event
        lo=item.layout
        x=lo.bounds.x+lo.bounds.width/2
        y=lo.bounds.y+lo.bounds.height/2
        start,end=stamp(e.start_frame,request),stamp(e.end_frame,request)
        if item.backing or item.recipe=="marker":
            box=lo.animated_bounds
            color=item.palette.accent if item.recipe=="marker" else item.palette.backing
            drawing=f"{{\\an7\\pos({box.x:.2f},{box.y:.2f})\\bord0\\shad0\\1c{bgr(color)}\\p1}}m 0 0 l {box.width:.2f} 0 l {box.width:.2f} {box.height:.2f} l 0 {box.height:.2f}{{\\p0}}"
            lines.append(f"Dialogue: 0,{start},{end},Caption,,0,0,0,,{drawing}\n")
        fill=item.palette.accent if item.recipe=="color_emphasis" else item.palette.base
        if item.recipe=="marker":
            fill=item.palette.outline
        tags=f"\\an5\\pos({x:.2f},{y:.2f})\\fs{lo.font_px}\\1c{bgr(fill)}\\3c{bgr(item.palette.outline)}\\bord{round(lo.font_px*.09)}"
        if item.recipe=="marker":
            tags+="\\bord0"
        if item.recipe=="phrase_pop":
            origin=grid_time(e.start_frame,a.fps)*10
            peak=grid_time(e.start_frame+item.phases.entrance_frames,a.fps,1000)-origin
            settled=grid_time(e.start_frame+item.phases.entrance_frames+item.phases.emphasis_frames,a.fps,1000)-origin
            if item.phases.entrance_frames:
                tags+=f"\\fscx96\\fscy96\\t(0,{peak},\\fscx{item.scale*100:.2f}\\fscy{item.scale*100:.2f})"
            else:
                tags+=f"\\fscx{item.scale*100:.2f}\\fscy{item.scale*100:.2f}"
            tags+=f"\\t({peak},{settled},\\fscx100\\fscy100)"
        lines.append(f"Dialogue: 1,{start},{end},Caption,,0,0,0,,{{{tags}}}{body(item,request)}\n")
    with project.open("x",encoding="utf-8") as stream:
        _=stream.write("".join(lines))
    result=CompileResult(renderer="ass",project=project,manifest=out/"manifest.json",plan_hash=plan.plan_hash,execution=plan.execution,
        approximations=("ASS subframe control times are quantized; accepted event/reveal frame boundaries are checked for representability",
            *(("new motion uses explicit source-frame states; no animated clip assumption or independent word layout",) if new_events else ())))
    _=result.manifest.write_text(result.model_dump_json(indent=2),encoding="utf-8")
    _=(out/"direction.json").write_text(plan.model_dump_json(indent=2),encoding="utf-8")
    return result

def run_render(command: list[str], directory: Path) -> None:
    try:
        result=subprocess.run(command,cwd=directory,capture_output=True,check=True,timeout=180)
    except (OSError,subprocess.SubprocessError) as exc:
        raise RenderFailure("ffmpeg_failed",str(exc)) from exc
    with (directory/"render.log").open("ab") as stream:
        _=stream.write(result.stderr)

def render_preview(request: PreviewRequest) -> PreviewResult:
    frames=preview_frames(request)
    result=compile_plan(request)
    p=request.plan
    a=p.analysis
    duration=a.fps.seconds(a.duration_frames)
    video_sources=[s for s in a.sources if s.kind=="video"]
    command=["ffmpeg","-hide_banner","-n"]
    if video_sources:
        command += ["-i",str(video_sources[0].path)]
    else:
        command += ["-f","lavfi","-i",f"color=black:s={a.width}x{a.height}:r={a.fps.num}/{a.fps.den}:d={duration}"]
    rgb="format=rgb24," if any(item.motion_plan is not None for item in p.events) else ""
    filt=f"fps={a.fps.num}/{a.fps.den},{rgb}ass=captions.ass:fontsdir=fonts,scale=trunc(iw*{request.scale}/2)*2:trunc(ih*{request.scale}/2)*2"
    images: list[Path]=[]
    for frame in frames:
        image=result.project.parent/f"frame-{frame:06}.png"
        run_render([*command,"-vf",filt+f",select=eq(n\\,{frame})","-frames:v","1",str(image)],result.project.parent)
        if not image.is_file():
            raise RenderFailure("preview_missing",str(image))
        images.append(image)
    video=None
    if request.video:
        video=result.project.parent/"preview.mp4"
        run_render([*command,"-vf",filt,"-an","-frames:v",str(a.duration_frames),"-c:v","libx264","-preset","fast","-crf","18","-pix_fmt","yuv420p",str(video)],result.project.parent)
    verify_selected_font(result.project.parent,p.font,resolve_face(p.font))
    return PreviewResult(compiled=result,images=tuple(images),video=video,qa=check(p).model_copy(update={"rendered":"PASS"}),artifacts=inventory(tuple(images),frames,video))
