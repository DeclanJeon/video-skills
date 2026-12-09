"""Actual canonical native prepare/reserve/run/observe commands; historical succeeded is not final adoption."""
from pathlib import Path
from typing import Literal

from pydantic import RootModel, TypeAdapter, ValidationError
import typer

from postproduction.backend_registry import for_job, for_order
from postproduction.backends.base import JobObservation
from postproduction.cli_support import emit, input_model, store_for
from postproduction.common import Frozen
from postproduction.environment.models import Tool
from postproduction.errors import ContractError
from postproduction.job_models import ArtifactRef
from postproduction.job_session import validate_job_session
from postproduction.repair import RepairWindow, plan_repair, qa_repair, splice_audio, splice_media
from postproduction.work_models import RequestPacket, WorkOrder


class SourceIds(Frozen):
    source_ids: tuple[int, ...]


class Observed(Frozen):
    status: Literal["materialized"] = "materialized"
    backend: Tool
    artifact: ArtifactRef
    native_readback: SourceIds


class Prepared(RootModel[RequestPacket]):
    pass


def ready(project: Path, order: Path) -> None:
    store = store_for(project)
    value = input_model(order,store.path.parent,WorkOrder)
    workspace = store.path.parent/".post-native"/value.backend.value
    workspace.mkdir(parents=True,exist_ok=True)
    backend = for_order(store,value,workspace)
    packet = backend.prepare(value,backend.inspect(),store.read_recorded().intake.authority)
    emit(Prepared(packet))


def prepare(project: Path, order: Path) -> None:
    store = store_for(project)
    value = input_model(order,store.path.parent,WorkOrder)
    workspace = store.path.parent/".post-native"/value.backend.value
    workspace.mkdir(parents=True,exist_ok=True)
    backend = for_order(store,value,workspace)
    packet = backend.prepare(value,backend.inspect(),store.read_recorded().intake.authority)
    emit(store.record_reservation(packet,store.read_recorded().revision))


def run(project: Path, job_id: str) -> None:
    store = store_for(project)
    job = next((j for j in store.read_recorded().jobs if j.id==job_id),None)
    if job is None:
        raise ContractError("job", "canonical reserved job missing")
    emit(for_job(store,job).execute(job.packet))


def observe(project: Path, job_id: str, facts_only: bool = False) -> None:
    store = store_for(project)
    job = next((j for j in store.read_recorded().jobs if j.id==job_id),None)
    if job is None:
        raise ContractError("job", "canonical reserved job missing")
    if facts_only:
        emit(job)
        return
    value: JobObservation = for_job(store,job).observe(job)
    artifact = store.record_materialization(job.id,store.read_recorded().revision)
    ids = tuple(sorted({*(m.native_item for m in value.mapping),*(m.native_source for m in value.audio_mapping),
                        *(m.native_item for m in value.artifact_mapping)}))
    emit(Observed(backend=job.packet.order.backend,artifact=artifact,native_readback=SourceIds(source_ids=ids)))


class JobSessionCheck(Frozen):
    ok: bool
    errors: tuple[str, ...]


class RepairSpliceResult(Frozen):
    status: Literal["spliced"] = "spliced"
    mode: Literal["audio", "media"]
    out: str


def validate_job_session_cmd(session_file: Path) -> None:
    try:
        data = TypeAdapter(dict[str, object]).validate_json(session_file.read_bytes())
    except (OSError, ValidationError) as exc:
        raise ContractError("job_session", f"invalid job session JSON: {exc}") from exc
    errors = validate_job_session(data)
    emit(JobSessionCheck(ok=not errors, errors=tuple(errors)))
    if errors:
        raise ContractError("job_session", "; ".join(errors))


def repair_plan_cmd(alignment_file: Path, defect_word: str, pad_s: float = 0.08) -> None:
    try:
        alignment = TypeAdapter(list[dict[str, object]]).validate_json(alignment_file.read_bytes())
    except (OSError, ValidationError) as exc:
        raise ContractError("repair", f"invalid alignment JSON: {exc}") from exc
    emit(plan_repair(alignment, defect_word, pad_s=pad_s))


def repair_splice_cmd(
    main: Path,
    patch: Path,
    start_s: float,
    end_s: float,
    out: Path,
    media: bool = False,
) -> None:
    window = RepairWindow(start_s=start_s, end_s=end_s)
    use_media = media or main.suffix.lower() in {".mp4", ".mov", ".mkv"}
    result = splice_media(main, patch, window, out) if use_media else splice_audio(main, patch, window, out)
    emit(RepairSpliceResult(mode="media" if use_media else "audio", out=str(result)))


def repair_qa_cmd(before: Path, after: Path, start_s: float, end_s: float, crossfade_ms: int = 20) -> None:
    emit(qa_repair(before, after, RepairWindow(start_s=start_s, end_s=end_s), crossfade_ms=crossfade_ms))


def register(app: typer.Typer) -> None:
    _ = app.command("ready")(ready)
    _ = app.command("prepare")(prepare)
    _ = app.command("run")(run)
    _ = app.command("render")(run)
    _ = app.command("observe")(observe)
    _ = app.command("validate-job-session")(validate_job_session_cmd)
    _ = app.command("repair-plan")(repair_plan_cmd)
    _ = app.command("repair-splice")(repair_splice_cmd)
    _ = app.command("repair-qa")(repair_qa_cmd)
