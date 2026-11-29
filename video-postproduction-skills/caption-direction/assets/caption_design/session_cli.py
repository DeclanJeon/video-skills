"""Resumable agent-facing commands. Each transition creates a new checkpoint."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Annotated
import typer
from pydantic import ValidationError
from typing_extensions import assert_never
from .models import Bounds, InputError
from .session import CaptionSession
from .session_io import apply_feedback, load_session, prepare_analysis, save_session
from .session_render import render_session
from .session_types import AnalysisPacket, Artifact, DirectionDecision, QualityFeedback, SpecialistResult
from .values import canonical_hash

app=typer.Typer(no_args_is_help=True,pretty_exceptions_enable=False)
OptionPath=Annotated[Path,typer.Option()]


def announce(session: CaptionSession, out: Path | None = None) -> None:
    action=session.next_action()
    payload={'checkpoint':str(out)if out else None,'next_action':action.model_dump(mode='json'),
        'request_hash':canonical_hash(session.working_request)if session.decision else None,
        'required_skills':session.required_skills,'correction_rounds':session.correction_rounds}
    typer.echo(json.dumps(payload,ensure_ascii=False))


@app.command('start')
def start_command(video: OptionPath, out: OptionPath) -> None:
    session=CaptionSession.start(video)
    save_session(out,session)
    announce(session,out)


@app.command('status')
def status_command(session: OptionPath, request_out: Annotated[Path | None,typer.Option()]=None) -> None:
    current=load_session(session)
    if request_out is not None:
        with request_out.open('x',encoding='utf-8')as stream:
            _=stream.write(current.working_request.model_dump_json(indent=2))
    announce(current)


@app.command('refresh-analysis')
def refresh_command(session: OptionPath, out: OptionPath,
                    reason: Annotated[str,typer.Option()]) -> None:
    result=load_session(session).request_analysis_refresh(reason)
    save_session(out,result)
    announce(result,out)


@app.command('prepare')
def prepare_command(session: OptionPath, out: OptionPath,
                    samples: Annotated[int,typer.Option()]=5,
                    roi: Annotated[str,typer.Option()]='') -> None:
    bounds: Bounds | None=None
    if roi:
        try:
            x,y,w,h=(float(v)for v in roi.split(','))
            bounds=Bounds(x=x,y=y,width=w,height=h)
        except ValueError as exc:
            raise InputError('invalid_roi','x,y,width,height')from exc
    result=prepare_analysis(load_session(session),out,samples,bounds)
    typer.echo(result.model_dump_json(indent=2))


@app.command('advance')
def advance_command(session: OptionPath, out: OptionPath,
                    packet: Annotated[Path | None,typer.Option()]=None) -> None:
    current=load_session(session)
    action=current.next_action()
    raw=packet.read_text(encoding='utf-8')if packet else ''
    match action.kind:
        case 'analysis': result=current.submit_analysis(AnalysisPacket.model_validate_json(raw))
        case 'decision': result=current.submit_decision(DirectionDecision.model_validate_json(raw))
        case 'specialist': result=current.submit_skill(SpecialistResult.model_validate_json(raw))
        case 'plan':
            result=current.build_plan()
            if result.plan is None:
                raise InputError('plan_required')
            with out.with_suffix('.direction.json').open('x',encoding='utf-8')as stream:
                _=stream.write(result.plan.model_dump_json(indent=2))
        case 'qa': result=apply_feedback(current,QualityFeedback.model_validate_json(raw))
        case 'approval' | 'render' | 'complete' | 'blocked':
            raise InputError('explicit_action_required',action.kind)
        case _: assert_never(action.kind)
    save_session(out,result)
    announce(result,out)


@app.command('approve')
def approve_command(session: OptionPath, out: OptionPath,
                    accepted_plan_hash: Annotated[str,typer.Option()],
                    approval_reference: OptionPath) -> None:
    result=load_session(session).approve(accepted_plan_hash,Artifact.capture(approval_reference))
    save_session(out,result)
    announce(result,out)


@app.command('render')
def render_command(session: OptionPath, out: OptionPath, checkpoint: OptionPath) -> None:
    result=render_session(load_session(session),out)
    save_session(checkpoint,result)
    announce(result,checkpoint)


def main() -> None:
    try:
        app()
    except (InputError,ValidationError,OSError)as exc:
        typer.echo(json.dumps({'error':type(exc).__name__,'detail':str(exc)},ensure_ascii=False),err=True)
        raise SystemExit(2)from exc


if __name__=='__main__':
    main()
