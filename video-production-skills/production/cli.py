"""Local operator CLI. There is intentionally no upload/generate/execute command."""
from dataclasses import asdict
import json
from pathlib import Path
from collections.abc import Callable
from typing import TypeVar, cast

from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError
import typer

from production.adapters import export_coverage
from production.bindings import prepare_request
from production.contracts import ready_clips
from production.credit import require_credit_approval
from production.draft_ladder import enforce_draft_ladder
from production.execution import reserve
from production.executor import prepare_host_call
from production.handoff import build_handoff, check_join, progress, selection_hash
from production.models import (
    AttemptId, AudioPath, Authority, Binding, Capability, ClipId, ContractError, FlowReview,
    JoinReview, Prepared, Receipt, Review, State, Take,
)
from production.quality import accept_take, accept_supplied, revalidate_take
from production.scope import ScopeGrant, revise_scope
from production.revisions import invalidate_selection, transition_audio_path
from production.store import ProjectStore

app = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False, help=__doc__)
T = TypeVar("T", bound=BaseModel)


def load(path: Path, model: type[T]) -> T:
    return model.model_validate_json(path.read_bytes())


def output(model: BaseModel) -> None:
    typer.echo(model.model_dump_json(indent=2))


@app.command("init")
def initialize(ledger: Path, input_file: Path) -> None:
    """Initialize only the production namespace, preserving existing ledger fields."""
    state = load(input_file, State)
    ProjectStore(ledger).initialize(state)
    typer.echo(json.dumps({"initialized": True, "revision": state.revision}))


@app.command()
def validate(ledger: Path) -> None:
    state = ProjectStore(ledger).read()
    typer.echo(json.dumps({"valid": True, "revision": state.revision}))


@app.command()
def ready(ledger: Path) -> None:
    state = ProjectStore(ledger).read()
    typer.echo(json.dumps({"ready": ready_clips(state), "revision": state.revision}))


@app.command("status")
def recorded_status(ledger: Path) -> None:
    """Read durable job identities and scope diagnostics, even if preparation inputs are broken."""
    typer.echo(json.dumps(asdict(ProjectStore(ledger).status())))


@app.command("progress")
def show_progress(ledger: Path) -> None:
    typer.echo(json.dumps(asdict(progress(ProjectStore(ledger).read()))))


@app.command("coverage")
def coverage_source(project: Path) -> None:
    """Derive required shot/panel/beat/speech source coverage, without drafting a batch."""
    output(export_coverage(project))


@app.command()
def prepare(ledger: Path, clip: str, capability: Path, authority: Path, bindings: Path) -> None:
    state = ProjectStore(ledger).read()
    refs = TypeAdapter(tuple[Binding, ...]).validate_json(bindings.read_bytes())
    output(prepare_request(state, clip, load(capability, Capability), load(authority, Authority), refs, ledger.parent))


def _require_video_provider(project: Path) -> None:
    """The user picks the video provider; a real project (has 00_brief) cannot reserve a submission without it."""
    if not (project / "00_brief").is_dir():
        return
    import sys
    scripts = str(Path(__file__).resolve().parents[2] / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import importlib
    require_selection = cast("Callable[[Path], object]", importlib.import_module("video_providers").require_selection)
    _ = require_selection(project)


@app.command("host-call")
def host_call(packet: Path, host_profile: Path | None = None) -> None:
    """Print the deterministic unsubmitted host envelope for a Prepared packet."""
    prepared = load(packet, Prepared)
    profile: dict[str, JsonValue] | None = None
    if host_profile is not None:
        profile = TypeAdapter(dict[str, JsonValue]).validate_json(host_profile.read_bytes())
    typer.echo(json.dumps(prepare_host_call(prepared, profile), ensure_ascii=False, indent=2))


@app.command("reserve")
def reserve_attempt(ledger: Path, packet: Path, attempt: str, revision: int, external_active: int) -> None:
    """Persist a pre-submission reservation. This command does NOT submit."""
    prepared = load(packet, Prepared)
    _require_video_provider(ledger.parent)
    _ = require_credit_approval(ledger.parent, gen=str(prepared.clip_id))  # DES-36 §8.3: approved estimate first; W1-3 optional caps
    _ = enforce_draft_ladder(ledger.parent, str(prepared.clip_id))         # DES-28 D8 / W3: draft ladder before final spend
    store = ProjectStore(ledger)
    with store.transaction(revision) as tx:
        tx.state = reserve(tx.state, prepared, AttemptId(attempt), external_active, ledger.parent)
    typer.echo(json.dumps({"reserved": attempt, "submitted": False}))


@app.command("observe")
def observe_receipt(ledger: Path, attempt: str, receipt: Path, revision: int) -> None:
    """Import a supplied exact request/job receipt; never re-submit an unknown job."""
    rec = load(receipt,Receipt)
    result = ProjectStore(ledger).record_observation(attempt,rec,revision)
    # P2 producer: observing a receipt auto-records real spend (idempotent by attempt id)
    try:
        import sys as _sys
        _pre = Path(__file__).resolve().parents[2] / "video-preproduction-skills" / "scripts"
        if str(_pre) not in _sys.path:
            _sys.path.insert(0, str(_pre))
        import importlib
        from typing import cast
        _cs = importlib.import_module("cp2.credit_spend")
        record_fn = cast(Callable[..., object], getattr(_cs, "record"))
        _ = record_fn(ledger.parent, gen=attempt, credits=rec.credits,
                      status="succeeded" if rec.credits is not None else "submitted",
                      job_id=rec.job_id, credits_source=rec.credits_source if rec.credits is not None else "unknown",
                      idempotency_key=f"attempt:{attempt}")
    except Exception:
        pass  # spend recording never blocks observation; coverage shows the gap
    typer.echo(json.dumps({"recorded": attempt, **asdict(result)}))


@app.command("review")
def publish_review(ledger: Path, take: Path, review: Path, expected_fingerprint: str, revision: int) -> None:
    store = ProjectStore(ledger)
    take_obj = load(take, Take)
    review_obj = load(review, Review)
    with store.transaction(revision) as tx:
        tx.state = accept_take(tx.state, take_obj, review_obj, expected_fingerprint, ledger.parent)
        final_state = tx.state
    auto_tails: list[dict] = []
    try:
        from production.tail_extract import auto_extract_for_dependents
        auto_tails = auto_extract_for_dependents(final_state, take_obj.clip_id, ledger.parent)
    except ContractError:
        # Synthetic non-media fixture or blurry tail frame: surface cleanly without breaking non-chained review recording
        auto_tails = []
    payload = {"review_recorded": True, **({"auto_extracted_tails": auto_tails} if auto_tails else {})}
    typer.echo(json.dumps(payload))


@app.command("reuse")
def reuse(ledger: Path, take: Path, review: Path, authority: Path, revision: int) -> None:
    """Admit an explicitly approved existing source without inventing a remote attempt."""
    store = ProjectStore(ledger)
    with store.transaction(revision) as tx:
        tx.state = accept_supplied(tx.state, load(take,Take), load(review,Review), load(authority,Authority), ledger.parent)
    typer.echo(json.dumps({"source_reused":True,"remote_submission":False}))


@app.command("revise-scope")
def amend_scope(ledger: Path, batch: Path, grant: Path, revision: int) -> None:
    from production.models import Batch
    store = ProjectStore(ledger)
    with store.transaction(revision) as tx:
        tx.state = revise_scope(tx.state,load(batch,Batch),load(grant,ScopeGrant),ledger.parent)
    typer.echo(json.dumps({"scope_revised":True}))


@app.command("transition-audio")
def transition_audio(ledger: Path, new_path: AudioPath, reason: str, revision: int, clip: str | None = None) -> None:
    store = ProjectStore(ledger)
    with store.transaction(revision) as tx:
        tx.state = transition_audio_path(tx.state, ClipId(clip) if clip is not None else None, new_path, reason)
    typer.echo(json.dumps({"audio_path_updated": new_path, "clip": clip}))


@app.command("invalidate")
def invalidate(ledger: Path, clip: str, evidence: str, revision: int) -> None:
    store = ProjectStore(ledger)
    with store.transaction(revision) as tx:
        tx.state = invalidate_selection(tx.state, clip, evidence)
    typer.echo(json.dumps({"invalidated": clip}))


@app.command("revalidate")
def revalidate(ledger: Path, clip: str, review: Path, expected_fingerprint: str, revision: int, authority: Path | None = None) -> None:
    store = ProjectStore(ledger)
    with store.transaction(revision) as tx:
        tx.state = revalidate_take(tx.state, clip, load(review, Review), expected_fingerprint, ledger.parent, load(authority, Authority) if authority else None)
    typer.echo(json.dumps({"revalidated": clip}))


@app.command("probe")
def probe(ledger: Path, asset: Path) -> None:
    from production.media import probe_media
    from production.models import Pin
    typer.echo(json.dumps(asdict(probe_media(ledger.parent, load(asset, Pin)))))


@app.command("join")
def record_join(ledger: Path, review: Path, revision: int) -> None:
    store = ProjectStore(ledger)
    report = load(review, JoinReview)
    with store.transaction(revision) as tx:
        check_join(tx.state, report)
        tx.state = tx.state.model_copy(update={"join_reviews": (*tuple(j for j in tx.state.join_reviews if j.join_id != report.join_id), report)})
    typer.echo(json.dumps({"join_recorded": report.join_id}))


@app.command("render-review")
def render_montage(ledger: Path, output_path: str) -> None:
    """Render a local review-only montage; never a final master or remote generation."""
    from production.render import render_review
    output(render_review(ProjectStore(ledger).read(), ledger.parent, output_path))


@app.command("flow-hash")
def flow_hash(ledger: Path) -> None:
    typer.echo(json.dumps({"selection_hash": selection_hash(ProjectStore(ledger).read())}))


@app.command("clip-hash")
def clip_hash(ledger: Path, clip_id: str) -> None:
    """Expose canonical clip configuration hash and fingerprint for Authority/Review authoring."""
    from production.approval import clip_configuration_hash
    from production.contracts import clip_for, fingerprint
    state = ProjectStore(ledger).read()
    clip = clip_for(state, clip_id)
    typer.echo(json.dumps({
        "clip_id": clip_id,
        "clip_hash": clip_configuration_hash(clip),
        "fingerprint": fingerprint(state, clip_id),
    }))


@app.command("extract-tail")
def extract_tail(
    ledger: Path,
    clip_id: str,
    out_png: Path,
    tail_window_frames: int = 8,
) -> None:
    """Extract the sharpest clean tail frame from an accepted take for FLF2V/prev_tail chaining."""
    from production.tail_extract import extract_clean_tail_frame
    state = ProjectStore(ledger).read()
    pin, lineage = extract_clean_tail_frame(
        state, clip_id, ledger.parent, out_png, tail_window_frames=tail_window_frames
    )
    typer.echo(json.dumps({
        "pin": pin.model_dump(mode="json"),
        "derived_from": lineage.model_dump(mode="json"),
    }, indent=2))


@app.command("resolution-policy")
def resolution_policy(
    supports_draft: bool = False,
    resolutions: str = "",
    aspect: str = "16:9",
    override_resolution: str | None = None,
    override_reason: str | None = None,
) -> None:
    """Resolve production generation policy (draft first, else 480p; postproduction upscales to 1080p)."""
    from production.resolution_policy import select_production_generation_spec
    res_list = [r.strip() for r in resolutions.split(",") if r.strip()]
    spec = select_production_generation_spec(
        supports_draft=supports_draft,
        supported_resolutions=res_list,
        aspect=aspect,
        override_resolution=override_resolution,
        override_reason=override_reason,
    )
    typer.echo(json.dumps(spec, ensure_ascii=False, indent=2))


@app.command("handoff")
def handoff(
    ledger: Path,
    flow: Path,
    receiver: str,
    rights_evidence: str,
    delivery_aspect: str | None = None,
    vertical_mode: str | None = None,
    out: Path | None = None,
) -> None:
    from production.render import verify_render
    state = ProjectStore(ledger).read()
    report = load(flow, FlowReview)
    verify_render(state, ledger.parent, report.review_render)
    da: str | tuple[str, ...] | None = delivery_aspect
    vm: str | None = vertical_mode
    smap_path = ledger.parent / "production-source-map-v1.json"
    if smap_path.is_file() and (da is None or vm is None):
        try:
            from typing import cast
            from pydantic import TypeAdapter
            smap = TypeAdapter(dict[str, object]).validate_json(smap_path.read_bytes())
            if da is None:
                raw_da = smap.get("delivery_aspect")
                if isinstance(raw_da, list):
                    da = tuple(str(x) for x in cast("list[object]", raw_da))
                elif isinstance(raw_da, str):
                    da = raw_da
            if vm is None:
                raw_vm = smap.get("vertical_mode")
                if isinstance(raw_vm, str):
                    vm = raw_vm
        except (OSError, ValueError):
            pass
    built = build_handoff(state, report, receiver, rights_evidence, ledger.parent, delivery_aspect=da, vertical_mode=vm)
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        _ = out.write_text(built.model_dump_json(indent=2) + "\n", encoding="utf-8")
    output(built)


@app.command("retry-patch")
def retry_patch_cmd(
    clip_id: str,
    defects: str = typer.Option(..., "--defects", help="Comma-separated QA defect codes (e.g. face_drift,hand_deform)"),
    attempt: int = typer.Option(1, "--attempt", help="Current failed attempt count (1-based)"),
    prompt_file: Path = typer.Option(..., "--prompt-file", help="Path to current compiled English video prompt"),
    out: Path | None = typer.Option(None, "--out", help="Optional JSON output path for the retry patch plan"),
) -> None:
    """Compute a deterministic English prompt/parameter retry patch for a failed clip (max_retry=2)."""
    from production.retry_patch import plan_retry_patch
    codes = [c.strip() for c in defects.split(",") if c.strip()]
    plan = plan_retry_patch(
        clip_id,
        codes,
        attempt=attempt,
        current_prompt=prompt_file.read_text(encoding="utf-8"),
    )
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        _ = out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    typer.echo(json.dumps(plan, ensure_ascii=False, indent=2))


def main() -> None:
    try:
        app()
    except (ContractError, ValidationError, OSError, UnicodeError) as exc:
        typer.echo(json.dumps({"status": "blocked", "error": str(exc), "new_submission": False}, ensure_ascii=False))
        raise SystemExit(2) from exc
