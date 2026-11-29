"""Read actual native ink metrics and center the unchanged complete phrase."""
from __future__ import annotations
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from pydantic import Field, TypeAdapter
from ..values import Model, UnsupportedCapability, InputError
from .native_commands import NativeCommand,prop
from .native_motion import NativeMotionCommands,mask_commands

class InkRect(Model):
    left: float
    top: float
    width: float=Field(gt=0)
    height: float=Field(gt=0)

class InkMeasurement(Model):
    name: str
    rect: InkRect

@dataclass(frozen=True,slots=True)
class NativeAlignmentResult:
    commands: tuple[NativeCommand,...]
    measurements: tuple[InkMeasurement,...]


def measure_native_alignment(project: Path,specs: tuple[NativeMotionCommands,...],
                             runner: Callable[[list[str]],str]) -> NativeAlignmentResult:
    rows=[{'name':spec.targets[0].name,'time':spec.request.fps.seconds(spec.request.item.event.start_frame+spec.request.item.motion_plan.readable[0].start_frame)}
        for spec in specs if spec.request.item.motion_plan is not None]
    code='var rows='+json.dumps(rows)+'; var result=[]; for(var i=0;i<rows.length;i++){var r=rows[i]; result.push({name:r.name,rect:app.project.activeItem.layer(r.name).sourceRectAtTime(r.time,false)});} writeLn(JSON.stringify(result));'
    output=runner(['--project',str(project),'script','--eval',code])
    measurements=TypeAdapter(tuple[InkMeasurement,...]).validate_json(output)
    if len(measurements)!=len(specs):
        raise InputError('native_alignment_coverage')
    commands: list[NativeCommand]=[]
    for spec,measurement in zip(specs,measurements):
        body=spec.targets[0]
        if body.name!=measurement.name:
            raise InputError('native_alignment_identity')
        rect=measurement.rect
        size=spec.request.item.layout.font_px
        stroke=round(size*.09)
        if rect.width+2*stroke>body.box.width+2 or rect.height+2*stroke>body.box.height+2:
            raise UnsupportedCapability('native_ink_outside_measured_phrase',body.name)
        anchor=(rect.left+rect.width/2,rect.top+rect.height/2)
        commands.append(prop(body.name,'transform/anchor',[anchor[0],anchor[1],0]))
        motion=spec.request.item.motion_plan
        if motion is not None and motion.schedule.recipe=='wipe_reveal':
            commands+=mask_commands(body,motion,spec.request.fps,spec.request.item.event.start_frame,size,anchor)
    return NativeAlignmentResult(commands=tuple(commands),measurements=measurements)
