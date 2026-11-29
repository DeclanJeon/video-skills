"""Live-schema-backed native EffectCraft compile/reopen/render."""
from __future__ import annotations
import json
import subprocess
from pathlib import Path
from ..models import (CompileRequest,CompileResult,PreviewRequest,PreviewResult,
    RenderFailure,UnsupportedCapability,InputError)
from ..motion import ASS_RECIPES
from ..planner import validate_execution
from ..qa import check
from ..artifacts import inventory
from ..output import reserve_output,preview_frames
from .native_commands import NativeCommand,Label,Rectangle,label,rectangle,key,prop
from .native_graphics import graphic_commands
from .native_fonts import validate_native_font
from ..text_layout import prepare_text
from .native_motion import NativeMotionRequest,NativeMotionCommands,compile_native_motion
from .native_alignment import measure_native_alignment
from .native_io import execute_batches

def run_native(args: list[str]) -> str:
    try:
        result=subprocess.run(["effectcraft-cli",*args],capture_output=True,text=True,check=True,timeout=180)
    except (OSError,subprocess.SubprocessError) as exc:
        raise RenderFailure("effectcraft_failed",str(exc)) from exc
    return result.stdout

def compile_plan(request: CompileRequest) -> CompileResult:
    validate_execution(request)
    p=request.plan
    if p.renderer!="effectcraft":
        raise UnsupportedCapability("renderer_mismatch")
    validate_native_font(p.font)
    a=p.analysis
    fps=a.fps
    commands: list[NativeCommand]=[NativeCommand(command="comp.new",params={"name":"CaptionDirection",
        "width":a.width,"height":a.height,"frameRate":fps.num/fps.den,
        "duration":fps.seconds(a.duration_frames),"background":"#000000"})]
    videos=[s for s in a.sources if s.kind=="video"]
    if videos:
        commands.append(NativeCommand(command="file.import",params={"paths":[str(videos[0].path)],"addToComp":True}))
    motion_specs: list[NativeMotionCommands]=[]
    for item in p.events:
        if item.motion_plan is not None:
            spec=compile_native_motion(NativeMotionRequest(item,p.font,fps))
            commands.extend(spec.commands);motion_specs.append(spec)
            continue
        e=item.event
        if item.recipe not in ASS_RECIPES:
            commands+=graphic_commands(item,p)
            continue
        start,end=fps.seconds(e.start_frame),fps.seconds(e.end_frame)
        box=item.layout.bounds
        if item.backing or item.recipe=="marker":
            commands+=rectangle(Rectangle(e.id+"-backing",item.layout.animated_bounds,
                item.palette.accent if item.recipe=="marker" else item.palette.backing,start,end))
        fill=item.palette.accent if item.recipe=="color_emphasis" else item.palette.base
        if item.recipe=="marker":
            fill=item.palette.outline
        commands+=label(Label(e.id,e.text,box,p.font,item.layout.font_px,fill,start,end,lines=item.layout.lines,outline=None if item.recipe=="marker" else item.palette.outline,stroke_width=0 if item.recipe=="marker" else round(item.layout.font_px*.09)))
        if item.recipe=="phrase_pop":
            initial=96 if item.phases.entrance_frames else item.scale*100
            commands.append(key(e.id,"transform/scale",(start,[initial,initial,100])))
            if item.phases.entrance_frames:
                commands.append(key(e.id,"transform/scale",(fps.seconds(e.start_frame+item.phases.entrance_frames),[item.scale*100,item.scale*100,100])))
            commands.append(key(e.id,"transform/scale",(fps.seconds(e.start_frame+item.phases.entrance_frames+item.phases.emphasis_frames),[100,100,100])))
        if item.recipe=="word_reveal":
            commands += [NativeCommand(command="layer.addTextAnimator",params={"layer":e.id,"properties":["opacity"],"name":"reveal"}),
                prop(e.id,"text/animators/animator/properties/opacity",0),
                prop(e.id,"text/animators/animator/selectors/rangeSelector/advanced/smoothness",0)]
            previous=0.
            prepared=prepare_text(e.text,item.layout.lines)
            for reveal in e.reveals:
                percent=100*prepared.end_offset(reveal.end)/len(prepared.text)
                time=fps.seconds(reveal.frame)
                path="text/animators/animator/selectors/rangeSelector/start"
                if reveal.frame>e.start_frame:
                    commands.append(key(e.id,path,(fps.seconds(reveal.frame-1),previous)))
                commands.append(key(e.id,path,(time,percent)))
                previous=percent
    names: set[str]=set()
    for command in commands:
        if command.command in ('layer.newText','layer.newShape'):
            name=command.params.get('name')
            if isinstance(name,str):
                if name in names:
                    raise InputError('native_layer_name_collision',name)
                names.add(name)
    out=reserve_output(request.output_dir,p.plan_hash)
    project=out/'caption.ecproj'
    if project.exists():
        raise RenderFailure('output_exists',str(project))
    payload=out/'commands.json'
    _=payload.write_text(json.dumps([c.model_dump() for c in commands],ensure_ascii=False,indent=2),encoding="utf-8")
    output=execute_batches(project,tuple(commands),run_native,'commands-part',True) if motion_specs else run_native(['--empty','--save-as',str(project),'run','--commands',str(payload)])
    if motion_specs:
        alignment=measure_native_alignment(project,tuple(motion_specs),run_native)
        output+='\n'+execute_batches(project,alignment.commands,run_native,'alignment-part',False)
        _=(out/'native-motion-alignment.json').write_text(json.dumps([item.model_dump() for item in alignment.measurements],indent=2),encoding='utf-8')
    _=(out/"compile.log").write_text(output,encoding="utf-8")
    # An actual reopened project establishes the native save succeeded.
    info=run_native(["--project",str(project),"exec","comp.info"])
    _=(out/"native-info.json").write_text(info,encoding="utf-8")
    result=CompileResult(renderer="effectcraft",project=project,manifest=out/"manifest.json",plan_hash=p.plan_hash,execution=p.execution,
        approximations=(*(("count_up uses per-frame Hold Source Text keys at supplied/inferred decimal precision",) if any(i.recipe=="count_up" for i in p.events) else ()),
            *(("new motion uses shared sampled frame values and measured whole-phrase ink anchors",) if motion_specs else ())))
    _=result.manifest.write_text(result.model_dump_json(indent=2),encoding="utf-8")
    _=(out/"direction.json").write_text(p.model_dump_json(indent=2),encoding="utf-8")
    return result

def render_preview(request: PreviewRequest) -> PreviewResult:
    p=request.plan
    frames=preview_frames(request)
    result=compile_plan(request)
    images: list[Path]=[]
    for frame in frames:
        image=result.project.parent/f"frame-{frame:06}.png"
        _=run_native(["--project",str(result.project),"render-frame","--comp","CaptionDirection",
            "--frame",str(frame),"--scale",str(request.scale),"--out",str(image)])
        if not image.is_file():
            raise RenderFailure("preview_missing",str(image))
        images.append(image)
    video=None
    if request.video:
        video=result.project.parent/"preview.mp4"
        _=run_native(["--project",str(result.project),"render","--comp","CaptionDirection","--out",str(video),
            "--format","h264","--end",str(p.analysis.fps.seconds(p.analysis.duration_frames)),
            "--resolution",str(request.scale),"--audio","off"])
    return PreviewResult(compiled=result,images=tuple(images),video=video,qa=check(p).model_copy(update={"rendered":"PASS"}),artifacts=inventory(tuple(images),frames,video))
