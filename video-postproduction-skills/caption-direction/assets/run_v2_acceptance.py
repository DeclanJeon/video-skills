"""Reproducible local fixtures and read-only optional Pokémon regression.

Generated family names are test scenarios, not scene/face/product detection.
"""
from __future__ import annotations
import argparse
from pathlib import Path
from typing import ClassVar,Literal
from typing_extensions import Self
from PIL import Image,ImageDraw
from pydantic import ConfigDict,Field,RootModel,model_validator
from caption_design.models import (AnalysisRequest,AnalysisReport,ArrowData,AvoidRegion,
    Bounds,ComparisonData,CounterData,DesignRequest,Evidence,FPS,InputError,Model,
    PreviewRequest,PreviewResult,ProgressData,ProtectedSpan,RecipeId,Renderer,Reveal,SourceRef,StepsData,TextEvent,file_hash)
from caption_design.events import Graphics
from caption_design.values import EventId,SourceId
from caption_design.typography import FontRequest,resolve_font
from caption_design.analysis import analyze
from caption_design.planner import design
from caption_design.cli import preview_approved
from caption_design.adapters.ass import run_render

class Word(Model):
    text: str=Field(min_length=1)
    start: float=Field(ge=0)
    end: float=Field(gt=0)
    @model_validator(mode='after')
    def ordered(self) -> Self:
        if self.end<=self.start:
            raise InputError('invalid_alignment_word')
        return self

class Words(RootModel[tuple[Word,...]]):
    model_config: ClassVar[ConfigDict]=ConfigDict(frozen=True)

class Arguments(argparse.Namespace):
    out: Path = Path(".")
    pokemon_video: Path | None = None
    pokemon_words: Path | None = None

class Case(Model):
    name: str
    kind: Literal['synthetic','real_regression']
    result: PreviewResult

FONT=Path(__file__).parent/'fonts'/'WantedSans-Black.ttf'

def pokemon_events(words: tuple[Word,...]) -> tuple[TextEvent,...]:
    """Candidate grouping only; explicit negation stays an indivisible reveal."""
    units: list[Word]=[]
    i=0
    while i<len(words):
        a=words[i]
        if a.text=='안' and i+1<len(words) and words[i+1].text.startswith('돼요'):
            b=words[i+1]
            units.append(Word(text=a.text+' '+b.text,start=a.start,end=b.end));i+=2
        else:
            units.append(a);i+=1
    events: list[TextEvent]=[]
    fps=FPS()
    for index in range(0,len(units),3):
        group=units[index:index+3]
        text=' '.join(w.text for w in group)
        reveals: list[Reveal]=[]
        offset=0
        for word in group:
            reveals.append(Reveal(start=offset,end=offset+len(word.text),frame=fps.frame(word.start)))
            offset+=len(word.text)+1
        protected=()
        if '안 돼요' in text:
            left=text.index('안 돼요');protected=(ProtectedSpan(start=left,end=left+len('안 돼요')),)
        events.append(TextEvent(id=EventId(f'pokemon-{index}'),text=text,start_frame=fps.frame(group[0].start),end_frame=fps.frame(group[-1].end),recipe='word_reveal',reveals=tuple(reveals),protected=protected))
    return tuple(events)

def render_case(name: str,report: AnalysisReport,renderer: Renderer,out: Path,kind: Literal['synthetic','real_regression']='synthetic',video: bool=True) -> Case:
    font=resolve_font(FontRequest(path=FONT,license_ref='Wanted Sans OFL; license provenance, not full source-rights clearance'))
    p=design(DesignRequest(analysis=report,font=font,renderer=renderer))
    _=(out/f'{name}-request.json').write_text(DesignRequest(analysis=report,font=font,renderer=renderer).model_dump_json(indent=2),encoding='utf-8')
    # Test-harness acceptance of this exact fixture plan; not human production approval.
    frames=tuple(sorted({0,min(5,report.duration_frames-1),report.duration_frames//2,report.duration_frames-1}))
    result=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=out/name,frames=frames,scale=.5 if kind=='real_regression' else 1,video=video))
    return Case(name=name,kind=kind,result=result)

def synthetic_cases(out: Path) -> list[Case]:
    result: list[Case]=[]
    media=out/'media';media.mkdir()
    # Deliberately synthetic geometry. A circle/rectangle is not a detected human.
    image=Image.new('RGB',(540,960),'#D8CBC1');draw=ImageDraw.Draw(image)
    draw.ellipse((180,90,360,270),fill='#927863');draw.rectangle((110,270,430,560),fill='#496683')
    portrait=media/'synthetic-talking-head.png';image.save(portrait)
    cases=(('fast_game',['-f','lavfi','-i','testsrc2=s=540x960:r=30:d=2']),
        ('talking_head',['-loop','1','-i',str(portrait),'-t','2','-r','30']),
        ('product_explanation',['-f','lavfi','-i','color=c=0xDDDADA:s=540x960:r=30:d=2']),
        ('calm_story',['-f','lavfi','-i','color=c=0x14283A:s=540x960:r=30:d=2']))
    for name,inputs in cases:
        source=media/f'{name}.mp4'
        run_render(['ffmpeg','-v','error',*inputs,'-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p',str(source)],out)
        if name=='product_explanation':
            events=(TextEvent(id=EventId('compare'),text='합성 비교 안내',start_frame=0,end_frame=60,recipe='comparison_panel',role='explanation',region=Bounds(x=30,y=220,width=480,height=300),data=ComparisonData(left='기존',right='새 방식')),)
            roi=Bounds(x=30,y=220,width=480,height=300)
        else:
            text='전설이 아니라 Pokémon 2026' if name=='calm_story' else '포켓몬 등에 올라탄다면'
            events=(TextEvent(id=EventId('caption'),text=text,start_frame=0,end_frame=60,recipe='hold' if name=='calm_story' else 'auto',protected=(ProtectedSpan(start=0,end=7),) if name=='calm_story' else ()),)
            roi=Bounds(x=30,y=600,width=480,height=220)
        avoid=(AvoidRegion(start_frame=0,end_frame=60,bounds=Bounds(x=180,y=90,width=180,height=180),reference='synthetic generator: drawn circle; not a detector'),) if name=='talking_head' else ()
        report=analyze(AnalysisRequest(video=source,events=events,roi=roi,sample_count=5,avoid=avoid,annotations=(Evidence(property='fixture_family',value=name,origin='proposed',reference='run_v2_acceptance.py synthetic generator'),)))
        result.append(render_case(name,report,'effectcraft' if name=='product_explanation' else 'ass',out))
    return result

def graphics_gallery(out: Path) -> list[Case]:
    entries: tuple[tuple[RecipeId,Graphics],...]=(('comparison_panel',ComparisonData(left='기존',right='새 방식')),
        ('connector_arrow',ArrowData(start=(70,320),end=(460,560))),
        ('step_card',StepsData(labels=('발견','비교','결정'))),
        ('count_up',CounterData(start=.5,end=2.5,unit='kg')),
        ('progress_bar',ProgressData(start=.15,end=.85)))
    result: list[Case]=[]
    for recipe,data in entries:
        event=TextEvent(id=EventId('a'),text='합성 설명',start_frame=0,end_frame=60,role='explanation',recipe=recipe,data=data,region=Bounds(x=30,y=200,width=480,height=500))
        report=AnalysisReport(width=540,height=960,duration_frames=60,events=(event,))
        result.append(render_case('graphic-'+recipe,report,'effectcraft',out))
    return result

def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    _=parser.add_argument('--out',type=Path,required=True,help='new output directory; existing paths refused')
    _=parser.add_argument('--pokemon-video',type=Path)
    _=parser.add_argument('--pokemon-words',type=Path)
    args=parser.parse_args(namespace=Arguments())
    if bool(args.pokemon_video)!=bool(args.pokemon_words):
        parser.error('both Pokémon inputs are required together')
    out: Path=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    cases=synthetic_cases(out)+graphics_gallery(out)
    if args.pokemon_video is not None:
        if args.pokemon_words is None:
            raise InputError("alignment_file_required")
        words_path=args.pokemon_words
        words=Words.model_validate_json(words_path.read_text(encoding='utf-8')).root
        report=analyze(AnalysisRequest(video=args.pokemon_video,events=pokemon_events(words),roi=Bounds(x=90,y=1200,width=900,height=350),sample_count=9,alignment='candidate'))
        report=AnalysisReport.model_validate({**report.model_dump(),'sources':(*report.sources,SourceRef(id=SourceId('alignment'),kind='annotation',path=words_path.resolve(),sha256=file_hash(words_path)))})
        cases.append(render_case('pokemon-readonly',report,'ass',out,kind='real_regression'))
    class Results(RootModel[tuple[Case,...]]):
        model_config: ClassVar[ConfigDict]=ConfigDict(frozen=True)
    _=(out/'results.json').write_text(Results(tuple(cases)).model_dump_json(indent=2),encoding='utf-8')
    print(out/'results.json')

if __name__=='__main__':
    main()
