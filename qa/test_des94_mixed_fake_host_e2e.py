"""DES-94 W19/AT10: mixed normal+previs production flow through a deterministic fake host.

The fake host consumes only unsubmitted executor envelopes. It never calls Newtake,
Higgsfield, or another provider adapter; its output bytes are local ffmpeg fixtures so
production quality admission can probe real media.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
    str(ROOT / "video-postproduction-skills"),
    str(ROOT / "qa"),
]

import scene_prompt_compile as spc  # noqa: E402
from generation_manifest import compile_state, freeze_gmf  # noqa: E402
from production.approval import clip_configuration_hash, requested_audio  # noqa: E402
from production.bindings import prepare_request  # noqa: E402
from production.execution import observe, reserve  # noqa: E402
from production.executor import prepare_host_call  # noqa: E402
from production.gmf import load_gmf  # noqa: E402
from production.handoff import build_handoff, selection_hash  # noqa: E402
from production.media import probe_media  # noqa: E402
from production.models import (  # noqa: E402
    ApprovedConfig,
    Authority,
    Binding,
    Capability,
    ContractError,
    FlowReview,
    JoinReview,
    Phase,
    Pin,
    Playback,
    Receipt,
    Review,
    SourceRange,
    Take,
    Verdict,
)
from production.previs_qa import required_visual_checks  # noqa: E402
from production.quality import accept_take  # noqa: E402
from previs_generation_qa import build_previs_qa_report  # noqa: E402
from production.render import render_review  # noqa: E402
from postproduction.intake import load_intake  # noqa: E402
from test_des94_scene_emitter_freeze import (  # noqa: E402
    make_fixture,
    register_file,
    write_coverage,
    write_ledger,
    write_previs_bundle,
)

WIDTH = 1280
HEIGHT = 720
FPS = 24


def _write_pin(root: Path, rel: str, data: bytes | str) -> Pin:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_bytes(data)
    return Pin(id=Path(rel).name, version="1", sha256=hashlib.sha256(path.read_bytes()).hexdigest(), path=rel)


def _frozen_state(root: Path):
    artifacts = make_fixture(root)
    write_previs_bundle(root, artifacts)
    first = spc.compile_project(root)
    assert first["ok"], first
    register_file(artifacts, root, "GEN-01", "06_prompt/GEN-01.json")
    write_ledger(root, artifacts)
    compiled = spc.compile_project(root)
    assert compiled["ok"], compiled
    write_coverage(root, artifacts)
    result = freeze_gmf(root, root / "06_prompt/batch.json")
    assert result["ok"], result
    return compile_state(root), load_gmf(root)


def _asset_key(ref: str) -> str:
    return str(ref).split("@", 1)[0]


def _bindings_for(clip, refplan: dict) -> tuple[Binding, ...]:
    elements = {_asset_key(item["asset"]): item for item in refplan["elements"] if item["delivery"] == "reference"}
    uploads = {_asset_key(item["asset"]): item for item in refplan["uploads"]}
    bindings = []
    for pin in clip.assets:
        element = elements[pin.id]
        upload = uploads[pin.id]
        bindings.append(Binding(
            pin=pin,
            role=element["role"],
            modality=upload["kind"],
            imports=tuple(element.get("imports") or ()),
            excludes=tuple(element.get("excludes") or ()),
            native_asset_id=f"asset-{pin.sha256[:16]}",
            native_reference_id=f"media-{pin.sha256[:16]}",
            ready=True,
        ))
    return tuple(bindings)


def _capability(root: Path, clip, bindings: tuple[Binding, ...]) -> Capability:
    host = str(clip.provider_params["host"])
    mode = str(clip.provider_params["generation_mode"])
    needs_audio = host == "newtake"
    return Capability(
        account=f"fixture-{host}-account",
        model=str(clip.provider_params["target_model"]),
        transport=host,
        mode=mode,
        observed_mode=mode,
        roles=tuple(dict.fromkeys(binding.role for binding in bindings)),
        modalities=tuple(dict.fromkeys(binding.modality for binding in bindings)),
        max_references=len(bindings),
        max_active=1,
        durations=(clip.duration_s,),
        width=WIDTH,
        height=HEIGHT,
        audio=needs_audio,
        evidence=_write_pin(root, f"production-evidence/{clip.id}-capability.txt", f"offline {host} capability fixture"),
    )


def _authority(root: Path, state, clip, capability: Capability) -> Authority:
    grant = ApprovedConfig(
        clip_id=clip.id,
        scope_revision=state.batch.scope_revision,
        coverage_hash=state.coverage_source.sha256,
        clip_hash=clip_configuration_hash(clip),
        duration_s=clip.duration_s,
        width=capability.width,
        height=capability.height,
        audio_requested=requested_audio(state, clip.id),
        audio_path=clip.audio_path,
    )
    return Authority(
        id=f"AP-{clip.id}",
        clips=(clip.id,),
        allowed_hashes=tuple([clip.prompt.sha256, *(pin.sha256 for pin in clip.assets)]),
        configurations=(grant,),
        account=capability.account,
        model=capability.model,
        transport=capability.transport,
        mode=capability.mode,
        max_attempts=1,
        max_active=1,
        upload=True,
        generation=True,
        evidence=_write_pin(root, f"production-evidence/{clip.id}-authority.txt", "offline approval fixture; not provider consent"),
    )


def _envelope_prompt(envelope: dict) -> str:
    args = envelope["arguments"]
    if "prompt" in args:
        return str(args["prompt"])
    return str(args["params"]["prompt"])


def _envelope_reference_ids(envelope: dict) -> list[str]:
    args = envelope["arguments"]
    if "left" in args:
        return [str(item) for item in args["left"]]
    return [str(item["value"]) for item in args["params"]["medias"]]


class FakeHost:
    """Deterministic local consumer for unsubmitted host envelopes."""

    def __init__(self, root: Path):
        self.root = root
        self.consumed: list[tuple[str, str, str]] = []
        self.outputs: dict[str, Pin] = {}

    def consume(self, packet, envelope: dict) -> tuple[tuple[Receipt, ...], Pin]:
        assert envelope["submitted"] is False
        assert envelope == prepare_host_call(packet)
        job_id = f"fake-job-{packet.clip_id}"
        color = "blue" if packet.clip_id == "GEN-01" else "green"
        duration = f"{packet.duration_s:.6f}"
        rel = f"fake-host-output/{packet.clip_id}.mp4"
        target = self.root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        args = [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", f"color=c={color}:s={packet.capability.width}x{packet.capability.height}:r={FPS}:d={duration}",
        ]
        if packet.audio_requested:
            args += ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={duration}", "-c:a", "aac", "-shortest"]
        args += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(target)]
        result = subprocess.run(args, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
        asset = Pin(id=f"fake-output-{packet.clip_id}", version="1", sha256=hashlib.sha256(target.read_bytes()).hexdigest(), path=rel)
        receipts = (
            Receipt(phase=Phase.SUBMITTED, job_id=job_id, evidence="fake host accepted exact envelope", request_hash=packet.request_hash),
            Receipt(phase=Phase.SUCCEEDED, job_id=job_id, evidence="fake host produced local deterministic bytes", request_hash=packet.request_hash),
        )
        self.consumed.append((packet.clip_id, str(envelope["tool"]), str(envelope["call_sha256"])))
        self.outputs[packet.clip_id] = asset
        return receipts, asset


def _join_reviews(state) -> tuple[JoinReview, ...]:
    selected = {item.take.clip_id: item for item in state.selections}
    return tuple(
        JoinReview(
            join_id=join.id,
            before_take=selected[join.before].take.id,
            after_take=selected[join.after].take.id,
            before_revision=selected[join.before].acceptance_revision,
            after_revision=selected[join.after].acceptance_revision,
            before_range_revision=selected[join.before].take.range_revision,
            after_range_revision=selected[join.after].take.range_revision,
            reveal_order=join.reveal_order,
            passed=True,
            evidence="fake-host E2E reported boundary viewing",
            continuous_playback=True,
        )
        for join in state.batch.joins
    )


def _write_post_intake_request(root: Path, state, handoff) -> Path:
    snapshot = _write_pin(root, "post-intake/snapshot.json", state.model_dump_json())
    handoff_pin = _write_pin(root, "post-intake/handoff.json", handoff.model_dump_json())
    schema_source = ROOT / "video-production-skills" / "production" / "models.py"
    schema = _write_pin(root, "post-intake/upstream-schema.py.txt", schema_source.read_bytes())
    profile = _write_pin(root, "post-intake/profile.json", json.dumps({
        "id": "des94-master-720",
        "width": WIDTH,
        "height": HEIGHT,
        "fps": {"num": FPS, "den": 1},
        "sample_rate": 48000,
        "channels": 2,
        "container": "mp4",
        "video_codec": "h264",
        "audio_codec": "aac",
    }, sort_keys=True))
    brief = _write_pin(root, "post-intake/brief.json", json.dumps({
        "project_id": "des94-mixed-e2e",
        "intent": "Preserve the approved normal plus previs sequence",
        "required_assets": [],
        "required_stems": [],
    }, sort_keys=True))
    post_evidence = _write_pin(root, "post-intake/edit-grant.txt", "offline post edit grant fixture")
    authority = _write_pin(root, "post-intake/edit-authority.json", json.dumps({
        "id": "AP-POST-DES94",
        "project_id": "des94-mixed-e2e",
        "receiver": handoff.receiver,
        "handoff_digest": handoff_pin.sha256,
        "scope_revision": state.batch.scope_revision,
        "brief_digest": brief.sha256,
        "profile_digest": profile.sha256,
        "allowed_changes": [],
        "assets": [],
        "audio_grants": [],
        "evidence": post_evidence.model_dump(),
    }, sort_keys=True))
    request = {
        "project_id": "des94-mixed-e2e",
        "snapshot": snapshot.model_dump(),
        "handoff": handoff_pin.model_dump(),
        "schema": schema.model_dump(),
        "brief": brief.model_dump(),
        "authority": authority.model_dump(),
        "profile": profile.model_dump(),
        "upstream": [],
        "anchors": [],
        "stems": [],
        "audio_path": handoff.audio_path,
        "clip_audio_paths": [entry.model_dump(mode="json") for entry in handoff.clip_audio_paths],
        "post_deferred_cues": [],
        "protected_speech_ranges": [],
    }
    path = root / "post-intake" / "request.json"
    path.write_text(json.dumps(request), encoding="utf-8")
    return path


def test_mixed_normal_and_previs_units_reach_post_intake_through_fake_host(tmp_path, monkeypatch):
    root = tmp_path
    real_run = subprocess.run
    command_log: list[str] = []

    def recording_run(args, *run_args, **run_kwargs):
        command_log.append(str(args[0]))
        return real_run(args, *run_args, **run_kwargs)

    monkeypatch.setattr(subprocess, "run", recording_run)

    state, gmf = _frozen_state(root)
    assert [clip.id for clip in state.batch.clips] == ["GEN-01", "PV-S01-C03"]
    assert state.batch.clips[0].shots == ("S01-C01", "S01-C02")
    assert state.batch.clips[1].shots == ("S01-C03",)
    assert state.batch.clips[0].provider_params["generation_mode"] == "r2v"
    assert state.batch.clips[1].provider_params["generation_mode"] == "video_edit"
    fake = FakeHost(root)
    refplans = {
        gen.gen: json.loads((root / gen.refplan_path).read_text(encoding="utf-8"))
        for gen in gmf.gens
    }
    envelopes = {}
    outputs = {}

    for clip in state.batch.clips:
        bindings = _bindings_for(clip, refplans[clip.id])
        capability = _capability(root, clip, bindings)
        authority = _authority(root, state, clip, capability)
        packet = prepare_request(state, clip.id, capability, authority, bindings, root)
        attempt_id = f"ATT-{clip.id}"
        state = reserve(state, packet, attempt_id, 0, root)
        envelope = prepare_host_call(packet)
        envelopes[clip.id] = envelope
        receipts, asset = fake.consume(packet, envelope)
        for receipt in receipts:
            state = observe(state, attempt_id, receipt)

        probe = probe_media(root, asset)
        frame_count = int(round(clip.duration_s * FPS))
        assert probe.frame_count == frame_count
        take = Take(
            id=f"TAKE-{clip.id}",
            clip_id=clip.id,
            attempt_id=attempt_id,
            asset=asset,
            frame_count=frame_count,
            fps=FPS,
            width=capability.width,
            height=capability.height,
            has_audio=packet.audio_requested,
            decode_evidence="local ffprobe/ffmpeg full decode in production quality admission",
            source_range=SourceRange(start=0, end=frame_count),
            fingerprint=packet.fingerprint,
            audio_path=clip.audio_path,
        )
        previs_qa_pin = None
        if "previs_usage" in clip.provider_params:
            previs_qa_pin = build_previs_qa_report(
                root,
                packet,
                take,
                out_path=root / "qa" / f"{clip.id}.previs-qa.json",
                comparison_path=root / "qa" / f"{clip.id}.compare.png",
                visual_verdict="PASS",
                visual_checks={key: True for key in required_visual_checks(packet.bindings)},
            )
        review = Review(
            verdict=Verdict.ACCEPTED,
            fulfilled=clip.requirements,
            playback=Playback(
                asset_hash=asset.sha256,
                source_range=take.source_range,
                reviewer="fake-host-e2e-reviewer",
                evidence="reported fixture semantic review; technical bytes are locally probed",
                video_watched=True,
                audio_listened=packet.audio_requested,
            ),
            previs_qa=previs_qa_pin,
        )
        if previs_qa_pin is not None:
            with pytest.raises(ContractError, match="previs_qa"):
                accept_take(state, take, review.model_copy(update={"previs_qa": None}), packet.fingerprint, root)
            report_path = root / previs_qa_pin.path
            report_payload = json.loads(report_path.read_text(encoding="utf-8"))

            stale_payload = dict(report_payload)
            stale_payload["prepared_request_hash"] = "0" * 64
            stale_pin = _write_pin(root, f"qa/{clip.id}.previs-qa.stale.json", json.dumps(stale_payload, sort_keys=True))
            with pytest.raises(ContractError, match="prepared"):
                accept_take(state, take, review.model_copy(update={"previs_qa": stale_pin}), packet.fingerprint, root)

            false_checks_payload = json.loads(report_path.read_text(encoding="utf-8"))
            first_check = next(iter(false_checks_payload["visual_checks"]))
            false_checks_payload["visual_checks"][first_check] = False
            false_checks_pin = _write_pin(root, f"qa/{clip.id}.previs-qa.false-check.json", json.dumps(false_checks_payload, sort_keys=True))
            with pytest.raises(ContractError, match="visual"):
                accept_take(state, take, review.model_copy(update={"previs_qa": false_checks_pin}), packet.fingerprint, root)

            comparison_path = root / "qa" / f"{clip.id}.compare.png"
            original_comparison = comparison_path.read_bytes()
            try:
                comparison_path.write_bytes(b"tampered comparison evidence")
                with pytest.raises(ContractError, match="hash"):
                    accept_take(state, take, review, packet.fingerprint, root)
            finally:
                comparison_path.write_bytes(original_comparison)

        state = accept_take(state, take, review, packet.fingerprint, root)
        outputs[clip.id] = asset

    state = state.model_copy(update={"join_reviews": _join_reviews(state)})
    proof = render_review(state, root, "review/mixed-fake-host-rough.mp4")
    flow = FlowReview(
        review_render=proof,
        selection_hash=selection_hash(state),
        clip_order=state.batch.edit_order,
        passed=True,
        evidence="fake-host E2E reported full-sequence playback",
        continuous_playback=True,
        audio_listened=True,
    )
    handoff = build_handoff(state, flow, "des94-post", "fixture rights record", root)
    request_path = _write_post_intake_request(root, state, handoff)
    intake = load_intake(root, request_path)

    assert [selection.take.clip_id for selection in handoff.selections] == ["GEN-01", "PV-S01-C03"]
    assert [source.source.clip_id for source in intake.sources] == ["GEN-01", "PV-S01-C03"]
    assert [attempt.id for attempt in state.attempts] == ["ATT-GEN-01", "ATT-PV-S01-C03"]
    assert [attempt.job_id for attempt in state.attempts] == ["fake-job-GEN-01", "fake-job-PV-S01-C03"]
    assert [selection.take.asset.sha256 for selection in handoff.selections] == [outputs[clip_id].sha256 for clip_id in ("GEN-01", "PV-S01-C03")]
    reviews = {selection.take.clip_id: selection.review for selection in handoff.selections}
    assert reviews["GEN-01"].previs_qa is None
    assert reviews["PV-S01-C03"].previs_qa is not None
    assert fake.consumed == [
        ("GEN-01", "mcp:newtake/create_node", envelopes["GEN-01"]["call_sha256"]),
        ("PV-S01-C03", "mcp:higgsfield/generate_video", envelopes["PV-S01-C03"]["call_sha256"]),
    ]
    assert all(envelope["submitted"] is False for envelope in envelopes.values())
    assert envelopes["GEN-01"]["arguments"]["intent"] == "reference"
    assert envelopes["PV-S01-C03"]["arguments"]["params"]["model"] == "hf_mult_motion_control"
    for clip in state.batch.clips:
        envelope = envelopes[clip.id]
        prompt = _envelope_prompt(envelope)
        assert hashlib.sha256(prompt.encode("utf-8")).hexdigest() == clip.prompt.sha256
        assert _envelope_reference_ids(envelope) == [f"media-{pin.sha256[:16]}" for pin in clip.assets]
    assert set(command_log) <= {"ffmpeg", "ffprobe"}

    previs = next(clip for clip in intake.snapshot.batch.clips if clip.id == "PV-S01-C03")
    assert previs.provider_params["generation_mode"] == "video_edit"
    assert previs.provider_params["previs_usage"] == "source_edit"
    assert previs.provider_params["target_model"] == "hf_mult_motion_control"
    assert previs.provider_params["host"] == "higgsfield"
    assert handoff.clip_audio_paths[0].audio_path == "native"
    assert handoff.clip_audio_paths[1].audio_path == "separate"
