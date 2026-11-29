"""Native explanatory shapes, explicit source values and cumulative states."""
from __future__ import annotations
import math
from pydantic import JsonValue
from ..models import (ArrowData,Bounds,ComparisonData,CounterData,DirectionPlan,
    InputError,PlannedEvent,ProgressData,StepsData)
from ..graphics import progress_geometry
from .native_commands import NativeCommand,Label,Rectangle,label,label_text,rectangle,key,prop,timing

def graphic_commands(item: PlannedEvent,plan: DirectionPlan) -> list[NativeCommand]:
    e=item.event
    b=e.region or plan.profile.safe
    fps=plan.analysis.fps
    start,end=fps.seconds(e.start_frame),fps.seconds(e.end_frame)
    name=e.id
    font=plan.font
    size=item.layout.font_px
    palette=item.palette
    commands: list[NativeCommand]=[]
    if item.backing and isinstance(e.data,(CounterData,ArrowData)):
        commands+=rectangle(Rectangle(f"{name}-backing",item.layout.animated_bounds,palette.backing,start,end))
    match e.data:
        case ComparisonData(left=left,right=right):
            width=(b.width-20)/2
            for i,text in enumerate((left,right)):
                box=Bounds(x=b.x+i*(width+20),y=b.y,width=width,height=b.height)
                commands+=rectangle(Rectangle(f"{name}-panel{i}",box,palette.backing,start,end))
                commands+=label(Label(f"{name}-label{i}",text,box,font,size,palette.base if i==0 else palette.accent,start,end,outline=palette.outline,stroke_width=round(size*.09)))
        case ArrowData(start=a,end=z):
            dx,dy=z[0]-a[0],z[1]-a[1]
            length=math.hypot(dx,dy)
            ux,uy=dx/length,dy/length
            h=min(25.,length/3)
            vertices: list[JsonValue]=[list(a),list(z)]
            head: list[JsonValue]=[[z[0]-ux*h-uy*h/2,z[1]-uy*h+ux*h/2],list(z),[z[0]-ux*h+uy*h/2,z[1]-uy*h-ux*h/2]]
            for suffix,points in (("shaft",vertices),("head",head)):
                layer=f"{name}-{suffix}"
                commands += [NativeCommand(command="layer.newShape",params={"name":layer,"kind":"none"}),
                    NativeCommand(command="shape.newPath",params={"layer":layer,"vertices":points,"space":"comp","stroke":palette.accent,"strokeWidth":max(2,plan.analysis.width/135),"fill":False}),timing(layer,start,end)]
        case StepsData(labels=labels):
            height=b.height/len(labels)
            for i,text in enumerate(labels):
                begin=start+(end-start)*i/len(labels)
                box=Bounds(x=b.x,y=b.y+i*height,width=b.width,height=max(1,height-8))
                commands+=rectangle(Rectangle(f"{name}-card{i}",box,palette.backing,begin,end))
                commands+=label(Label(f"{name}-step{i}",text,box,font,size,palette.base,begin,end,outline=palette.outline,stroke_width=round(size*.09)))
        case CounterData(start=first,end=last,unit=unit):
            layer=f"{name}-value"
            counter=CounterData(start=first,end=last,unit=unit,decimals=e.data.decimals)
            commands+=label(Label(layer,counter.display(0),b,font,size,palette.accent,start,end,outline=palette.outline,stroke_width=round(size*.09)))
            total=e.end_frame-e.start_frame
            texts: dict[str,str]={}
            # Native Source Text keys use Hold interpolation; endpoint occurs on last visible frame.
            for i in range(total):
                fraction=i/max(1,total-1)
                value=counter.display(fraction)
                if value not in texts:
                    texts[value]=label_text(Label(layer,value,b,font,size,palette.accent,start,end))
                commands.append(key(layer,"text/sourceText",(fps.seconds(e.start_frame+i),texts[value])))
        case ProgressData(start=first,end=last):
            bar=progress_geometry(b)
            commands+=rectangle(Rectangle(f"{name}-track",bar,palette.backing,start,end))
            commands+=rectangle(Rectangle(f"{name}-fill",bar,palette.accent,start,end))
            layer=f"{name}-fill"
            commands += [prop(layer,"transform/anchor",[-bar.width/2,0,0]),
                prop(layer,"transform/position",[bar.x,bar.y+bar.height/2,0]),
                key(layer,"transform/scale",(start,[first*100,100,100])),
                key(layer,"transform/scale",(fps.seconds(e.end_frame-1),[last*100,100,100]))]
        case None:
            raise InputError("graphic_payload_required",name)
    return commands
