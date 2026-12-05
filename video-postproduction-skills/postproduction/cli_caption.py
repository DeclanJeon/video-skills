"""`caption` 자막 단독 명령: plan은 파일을 안 쓰고, render는 덮어쓰지 않고, check는 경계를 잡는다."""
from pathlib import Path
from typing import Annotated

import typer
from pydantic import BaseModel

from postproduction.caption_only import (
    CatalogReport, catalog_reachability, check_caption, plan_caption, render_caption, HERE,
)
from postproduction.caption_only_models import CaptionOnlyRequest
from postproduction.cli_support import emit, input_model
from postproduction.errors import ContractError


def caption_plan(spec: Path, json_out: Annotated[bool, typer.Option("--json")] = False) -> None:
    root = spec.absolute().parent
    request = input_model(spec, root, CaptionOnlyRequest)
    plan = plan_caption(request, root)
    if json_out:
        emit(plan)
    else:
        typer.echo(f"{plan.profile} / {plan.motion} / {plan.template}")
        typer.echo(f"{plan.pages}p {plan.first_start_s:.2f}s-{plan.last_end_s:.2f}s ({plan.style_source})")


def caption_render(spec: Path, out: Annotated[Path, typer.Option("--out")]) -> None:
    root = spec.absolute().parent
    request = input_model(spec, root, CaptionOnlyRequest)
    emit(render_caption(request, root, out))


def caption_check(spec: Path, json_out: Annotated[bool, typer.Option("--json")] = False) -> None:
    root = spec.absolute().parent
    request = input_model(spec, root, CaptionOnlyRequest)
    qa = check_caption(request, root)
    if json_out:
        emit(qa)
    else:
        typer.echo(f"{qa.verdict}: {', '.join(qa.reasons) or 'no issues'}")
        typer.echo(f"미측정: {', '.join(qa.unverified)}")
    if qa.verdict != "PASS":
        raise ContractError("caption_only", f"caption QA failed: {', '.join(qa.reasons)}")


def caption_styles(json_out: Annotated[bool, typer.Option("--json")] = False) -> None:
    report = catalog_reachability(profiles=HERE / "caption-direction/profiles",
                                  motions=HERE / "caption-direction/motions",
                                  templates=HERE / "caption-direction/templates")
    if json_out:
        emit(_Catalog(report))
        return
    totals = report["totals"]
    typer.echo(f"{totals['all']}종 (프로필 {totals['profiles']} · 모션 {totals['motions']} · 템플릿 {totals['templates']})")
    typer.echo(f"자동 선택 도달 {report['auto_counts']['all']}종 — 나머지는 --style/--motion/--template 명시 지정 필요")


class _Catalog(BaseModel):
    """catalog_reachability 결과를 emit 규약(모델 JSON)에 맞춰 감싼다."""

    profiles: list[str]
    motions: list[str]
    templates: list[str]
    auto_counts: dict[str, int]
    totals: dict[str, int]
    unreachable_auto: dict[str, list[str]]

    def __init__(self, report: CatalogReport) -> None:
        super().__init__(
            profiles=list(report["profiles"]),
            motions=list(report["motions"]),
            templates=list(report["templates"]),
            auto_counts=dict(report["auto_counts"]),
            totals=dict(report["totals"]),
            unreachable_auto={name: list(items) for name, items in report["unreachable_auto"].items()},
        )


def register(app: typer.Typer) -> None:
    _ = app.command("caption-plan")(caption_plan)
    _ = app.command("caption-render")(caption_render)
    _ = app.command("caption-check")(caption_check)
    _ = app.command("caption-styles")(caption_styles)
