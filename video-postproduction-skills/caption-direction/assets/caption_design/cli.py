"""JSON-first v2 CLI. Planning does not execute a renderer."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Annotated
import typer
from pydantic import ValidationError
from .models import (AnalysisRequest,CompileRequest,CompileResult,DesignRequest,
    DirectionPlan,InputError,Model,PreviewRequest,PreviewResult)
from .analysis import analyze
from .planner import design as design_plan
from .qa import check as check_plan
from .compat import inspect_legacy_plan
from .models import StaleApproval,QAReport
from .adapters import ass,effectcraft

app=typer.Typer(no_args_is_help=True,pretty_exceptions_enable=False)
InputPath=Annotated[Path,typer.Option(exists=True,file_okay=True,dir_okay=False)]
OutputPath=Annotated[Path,typer.Option()]

def save(path: Path, result: Model) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf-8") as stream:
        _=stream.write(result.model_dump_json(indent=2))

def load_plan(path: Path) -> DirectionPlan:
    if inspect_legacy_plan(path) is not None:
        raise StaleApproval('plan_revision_required','regenerate original request and approve2.1')
    return DirectionPlan.model_validate_json(path.read_text(encoding="utf-8"))

def compile_approved(request: CompileRequest) -> CompileResult:
    return (ass if request.plan.renderer=="ass" else effectcraft).compile_plan(request)

def preview_approved(request: PreviewRequest) -> PreviewResult:
    return (ass if request.plan.renderer=="ass" else effectcraft).render_preview(request)

@app.command("analyze")
def analysis_command(request: InputPath, out: OutputPath) -> None:
    result=analyze(AnalysisRequest.model_validate_json(request.read_text(encoding="utf-8")))
    save(out,result)
    typer.echo(result.model_dump_json(indent=2))

@app.command("design")
def design_command(request: InputPath, out: OutputPath) -> None:
    result=design_plan(DesignRequest.model_validate_json(request.read_text(encoding="utf-8")))
    save(out,result)
    typer.echo(json.dumps({"plan":str(out),"plan_hash":result.plan_hash},ensure_ascii=False))

@app.command("check")
def check_command(plan: InputPath) -> None:
    legacy=inspect_legacy_plan(plan)
    result=QAReport(structural='FAIL',findings=(legacy.finding.model_copy(update={'detail':legacy.finding.detail+'; source_sha256='+legacy.source_sha256}),)) if legacy else check_plan(load_plan(plan))
    typer.echo(result.model_dump_json(indent=2))
    if result.structural=="FAIL":
        raise typer.Exit(2)

@app.command("compile")
def compile_command(plan: InputPath, accepted_plan_hash: Annotated[str,typer.Option()],out: OutputPath) -> None:
    result=compile_approved(CompileRequest(plan=load_plan(plan),accepted_plan_hash=accepted_plan_hash,output_dir=out))
    typer.echo(result.model_dump_json(indent=2))

@app.command("preview")
def preview_command(plan: InputPath,accepted_plan_hash: Annotated[str,typer.Option()],out: OutputPath,
                    frames: Annotated[str,typer.Option()]="",scale: Annotated[float,typer.Option()]=.5,
                    video: Annotated[bool,typer.Option()]=False) -> None:
    try:
        selected=tuple(int(part) for part in frames.split(",")) if frames else ()
    except ValueError as exc:
        raise InputError("invalid_frame_list") from exc
    result=preview_approved(PreviewRequest(plan=load_plan(plan),accepted_plan_hash=accepted_plan_hash,
        output_dir=out,frames=selected,scale=scale,video=video))
    typer.echo(result.model_dump_json(indent=2))

def main() -> None:
    try:
        app()
    except (InputError,ValidationError,OSError) as exc:
        typer.echo(json.dumps({"error":type(exc).__name__,"detail":str(exc)},ensure_ascii=False),err=True)
        raise SystemExit(2) from exc

if __name__=="__main__":
    main()
