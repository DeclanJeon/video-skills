# /// script
# requires-python = ">=3.10"
# dependencies = ["pydantic>=2", "typer", "Pillow", "numpy", "typing_extensions"]
# ///
# How to run: python3 03_스킬/assets/run_motion_acceptance.py --out NEW_DIR
"""Fresh reproducible outputs from raw requests; production sources remain untouched."""
from __future__ import annotations
import subprocess
from pathlib import Path
from typing import Annotated, Final
import typer
from PIL import Image,ImageDraw
from caption_design.models import (Model, AnalysisRequest, DesignRequest, PreviewRequest, PreviewResult,
    TextEvent, Reveal, ProtectedSpan, Bounds, InputError, FontRef)
from caption_design.motion_options import BounceOptions
from caption_design.values import NEW_RECIPES, Renderer, NewRecipeId, EventId, canonical_hash
from caption_design.analysis import analyze
from caption_design.planner import design
from caption_design.cli import preview_approved
from caption_design.typography import FontRequest,resolve_font
from caption_design.output import reserve_output

class AcceptedCase(Model):
    name: str
    recipe: NewRecipeId
    renderer: Renderer
    background: str
    request: Path
    result: PreviewResult

class AcceptanceRun(Model):
    cases: tuple[AcceptedCase,...]

FRAMES: Final=(0,1,3,4,8,20,29,30,59)


def run(out: Path) -> AcceptanceRun:
    font=resolve_font(FontRequest(path=Path(__file__).parent/'fonts'/'WantedSans-Black.ttf',license_ref='OFL'))
    root=reserve_output(out,canonical_hash(font))
    fixtures=root/'fixtures';fixtures.mkdir()
    sources: dict[str,Path]={}
    filters=('color=c=0x080D14:s=540x960:r=30:d=2','color=c=0xe5e5e5:s=540x960:r=30:d=2','testsrc2=s=540x960:r=30:d=2')
    for background,filt in zip(('dark','light','complex'),filters):
        source=fixtures/f'{background}.mp4'
        _=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-n','-f','lavfi','-i',filt,
            '-c:v','libx264','-pix_fmt','yuv420p',str(source)],check=True,capture_output=True,timeout=60)
        sources[background]=source
    cases: list[AcceptedCase]=[]
    for renderer in ('ass','effectcraft'):
        for index,recipe in enumerate(NEW_RECIPES):
            background=('dark','light','complex')[index%3]
            cues=(Reveal(start=0,end=3,frame=5),Reveal(start=4,end=6,frame=5),Reveal(start=7,end=9,frame=30)) if recipe=='karaoke_highlight' else ()
            event=TextEvent(id=EventId('caption'),text='포켓몬 등에 타자',recipe=recipe,start_frame=0,end_frame=60,reveals=cues)
            case=render_case(root,font,renderer,recipe,background,sources[background],event)
            cases.append(case)
        event=TextEvent(id=EventId('mixed'),text='AI 3.0은 절대 아닙니다',recipe='karaoke_highlight',start_frame=0,end_frame=60,
            region=Bounds(x=100,y=600,width=340,height=180),protected=(ProtectedSpan(start=8,end=15),),reveals=(Reveal(start=0,end=7,frame=0),Reveal(start=8,end=10,frame=10),Reveal(start=11,end=15,frame=30)))
        cases.append(render_case(root,font,renderer,'karaoke_highlight','mixed-multiline',sources['light'],event))
        zero=TextEvent(id=EventId('zero-entry'),text='포켓몬 등에 타자',recipe='bounce',start_frame=0,end_frame=60,
            motion_options=BounceOptions(entrance_frames=0))
        cases.append(render_case(root,font,renderer,'bounce','review-zero-entrance',sources['dark'],zero))
    result=AcceptanceRun(cases=tuple(cases))
    _=(root/'results.json').write_text(result.model_dump_json(indent=2),encoding='utf-8')
    make_sheets(root,result)
    return result


def render_case(root: Path,font: FontRef,renderer: Renderer,recipe: NewRecipeId,background: str,source: Path,event: TextEvent) -> AcceptedCase:
    name=f'{renderer}-{recipe}-{background}'
    folder=root/name;folder.mkdir()
    analysis=analyze(AnalysisRequest(video=source,events=(event,),roi=event.region or Bounds(x=45,y=620,width=450,height=140),sample_count=3))
    request=DesignRequest(analysis=analysis,font=font,renderer=renderer)
    request_path=folder/'request.json';_=request_path.write_text(request.model_dump_json(indent=2),encoding='utf-8')
    plan=design(request)
    if background=='mixed-multiline' and len(plan.events[0].layout.lines)<2:
        raise InputError('acceptance_multiline_not_exercised')
    result=preview_approved(PreviewRequest(plan=plan,accepted_plan_hash=plan.plan_hash,output_dir=folder/'render',frames=FRAMES,scale=1,video=True))
    if result.video is None or result.artifacts[-1].frame_count!=60:
        raise InputError('acceptance_video_extent',name)
    _=subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(result.video),'-f','null','-'],check=True,capture_output=True,timeout=60)
    return AcceptedCase(name=name,recipe=recipe,renderer=renderer,background=background,request=request_path,result=result)


def make_sheets(root: Path,result: AcceptanceRun) -> None:
    for renderer in ('ass','effectcraft'):
        cases=[case for case in result.cases if case.renderer==renderer]
        sheet=Image.new('RGB',(720,340*len(cases)),(30,30,30))
        draw=ImageDraw.Draw(sheet)
        for row,case in enumerate(cases):
            for col,index in enumerate((0,2,5,8)):
                with Image.open(case.result.images[index]) as frame:
                    tile=frame.convert('RGB').resize((180,320))
                sheet.paste(tile,(col*180,row*340+20))
                draw.text((col*180+3,row*340+3),f'{case.recipe} f{FRAMES[index]}',fill='white')
        sheet.save(root/f'{renderer}-phone-sheet.jpg',quality=92)


def main(out: Annotated[Path,typer.Option()]) -> None:
    result=run(out)
    typer.echo(f'{len(result.cases)} actual case videos saved under {out}')

if __name__=='__main__':
    typer.run(main)
