"""DES-94 W20: previs acceptance requires hash-bound post-generation QA evidence."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import pytest
from pydantic import ValidationError

from conftest import pin, require
from production.media import probe_media
from production.models import (
    Binding,
    ClipId,
    ContractError,
    Pin,
    Playback,
    Prepared,
    Review,
    SourceRange,
    Take,
    Verdict,
)
from test_media import make_video


def _write_json_pin(root: Path, rel: str, payload: dict) -> Pin:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return Pin(id=Path(rel).name, version="1", sha256=hashlib.sha256(path.read_bytes()).hexdigest(), path=rel)


def _binding(asset: Pin, role: str, modality: str = "image") -> Binding:
    return Binding(
        pin=asset,
        role=role,
        modality=modality,
        imports=("identity",) if role == "identity_ref" else ("camera_motion",) if role == "camera_motion" else (),
        native_asset_id=f"asset-{asset.id}",
        native_reference_id=f"ref-{asset.id}",
        ready=True,
    )


def _fixture(seed, capability, authority, tmp_path):
    clip = seed.batch.clips[0]
    asset = make_video(tmp_path, "previs-take.mp4", duration=2, color="green")
    plate = pin(tmp_path, "plate.mp4", "synthetic plate bytes for contract validation")
    take = Take(
        id="TAKE-PV",
        clip_id=clip.id,
        attempt_id="ATT-PV",
        asset=asset,
        frame_count=48,
        fps=24,
        width=1280,
        height=720,
        has_audio=False,
        decode_evidence="fixture full decode",
        source_range=SourceRange(start=0, end=48),
        fingerprint="a" * 64,
    )
    prepared = Prepared(
        clip_id=clip.id,
        fingerprint="a" * 64,
        capability=capability,
        authority=authority,
        bindings=(_binding(plate, "camera_motion", "video"),),
        prompt=clip.prompt,
        prompt_text="fixture prompt",
        audio_requested=False,
        duration_s=2,
        request_hash="b" * 64,
    )
    review = Review(
        verdict=Verdict.ACCEPTED,
        fulfilled=clip.requirements,
        playback=Playback(
            asset_hash=asset.sha256,
            source_range=take.source_range,
            reviewer="fixture-reviewer",
            evidence="fixture semantic review",
            video_watched=True,
        ),
    )
    return clip, prepared, take, review, plate, asset


def _report_payload(root: Path, clip, prepared, take: Take, plate: Pin, *, visual_verdict="PASS", checks=None) -> dict:
    comparison = pin(root, "comparison.png", "synthetic comparison evidence")
    visual = pin(root, "visual-evidence.txt", "human visual inspection fixture")
    return {
        "format": "previs-generation-qa/1",
        "clip_id": str(clip.id),
        "take_id": take.id,
        "prepared_request_hash": prepared.request_hash,
        "take_asset_sha256": take.asset.sha256,
        "plate_asset_sha256": plate.sha256,
        "duration_s": clip.duration_s,
        "probe": asdict(probe_media(root, take.asset)),
        "camera": {"status": "REVIEW", "metrics": {"logscale": {"corr": None}}, "step": 4},
        "comparison": comparison.model_dump(),
        "visual_verdict": visual_verdict,
        "visual_evidence": visual.model_dump(),
        "visual_checks": checks if checks is not None else {"camera_motion": True, "no_blockout_leak": True},
    }


def test_report_schema_requires_exact_format(seed, capability, authority, tmp_path):
    clip, prepared, take, _review, plate, _asset = _fixture(seed, capability, authority, tmp_path)
    payload = _report_payload(tmp_path, clip, prepared, take, plate)
    from production.models import PrevisQAReport

    report = PrevisQAReport.model_validate(payload)
    assert report.format == "previs-generation-qa/1"
    with pytest.raises(ValidationError):
        PrevisQAReport.model_validate({**payload, "format": "previs-generation-qa/0"})


def test_required_visual_checks_follow_actual_reference_roles(tmp_path):
    required_visual_checks = require("previs_qa", "required_visual_checks")
    assets = {name: pin(tmp_path, f"{name}.txt", name) for name in ("plate", "identity", "costume", "location", "prop")}
    bindings = (
        _binding(assets["plate"], "camera_motion", "video"),
        _binding(assets["identity"], "identity_ref"),
        _binding(assets["costume"], "costume_ref"),
        _binding(assets["location"], "location_ref"),
        _binding(assets["prop"], "prop_state"),
    )
    assert required_visual_checks(bindings) == frozenset({
        "camera_motion", "no_blockout_leak", "identity", "costume", "location", "props",
    })


def test_validate_report_binds_exact_clip_take_prepared_and_plate(seed, capability, authority, tmp_path):
    validate = require("previs_qa", "validate_previs_qa_report")
    load = require("previs_qa", "load_previs_qa_report")
    clip, prepared, take, review, plate, _asset = _fixture(seed, capability, authority, tmp_path)
    payload = _report_payload(tmp_path, clip, prepared, take, plate)
    report_pin = _write_json_pin(tmp_path, "qa/previs-qa.json", payload)
    report = load(tmp_path, report_pin)
    review = review.model_copy(update={"previs_qa": report_pin})

    validate(tmp_path, report, clip=clip, take=take, review=review, prepared=prepared)

    mutations = (
        {"clip_id": "OTHER"},
        {"take_id": "TAKE-OTHER"},
        {"prepared_request_hash": "c" * 64},
        {"take_asset_sha256": "d" * 64},
        {"plate_asset_sha256": "e" * 64},
    )
    for change in mutations:
        tampered_payload = {**payload, **change}
        tampered_pin = _write_json_pin(tmp_path, f"qa/tampered-{len(change)}-{change[next(iter(change))]}.json", tampered_payload)
        tampered = load(tmp_path, tampered_pin)
        with pytest.raises(ContractError, match="previs_qa"):
            validate(tmp_path, tampered, clip=clip, take=take, review=review, prepared=prepared)


def test_accepted_review_requires_complete_human_visual_checks(seed, capability, authority, tmp_path):
    validate = require("previs_qa", "validate_previs_qa_report")
    load = require("previs_qa", "load_previs_qa_report")
    clip, prepared, take, review, plate, _asset = _fixture(seed, capability, authority, tmp_path)

    for checks, verdict in (
        ({"camera_motion": True}, "PASS"),
        ({"camera_motion": True, "no_blockout_leak": False}, "PASS"),
        ({"camera_motion": True, "no_blockout_leak": True, "unexpected": True}, "PASS"),
        ({"camera_motion": True, "no_blockout_leak": True}, "REVIEW"),
    ):
        payload = _report_payload(tmp_path, clip, prepared, take, plate, visual_verdict=verdict, checks=checks)
        report_pin = _write_json_pin(tmp_path, f"qa/bad-{len(checks)}-{verdict}.json", payload)
        report = load(tmp_path, report_pin)
        with pytest.raises(ContractError, match="previs_qa"):
            validate(tmp_path, report, clip=clip, take=take, review=review, prepared=prepared)


def test_probe_comparison_and_visual_evidence_are_hash_bound_files(seed, capability, authority, tmp_path):
    validate = require("previs_qa", "validate_previs_qa_report")
    load = require("previs_qa", "load_previs_qa_report")
    clip, prepared, take, review, plate, _asset = _fixture(seed, capability, authority, tmp_path)
    payload = _report_payload(tmp_path, clip, prepared, take, plate)
    report_pin = _write_json_pin(tmp_path, "qa/previs-qa.json", payload)
    review = review.model_copy(update={"previs_qa": report_pin})

    wrong_probe = {**payload, "probe": {**payload["probe"], "frame_count": 47}}
    wrong_pin = _write_json_pin(tmp_path, "qa/wrong-probe.json", wrong_probe)
    with pytest.raises(ContractError, match="previs_qa"):
        validate(tmp_path, load(tmp_path, wrong_pin), clip=clip, take=take, review=review, prepared=prepared)

    missing_camera = {**payload, "camera": {"status": "REVIEW"}}
    missing_camera_pin = _write_json_pin(tmp_path, "qa/missing-camera.json", missing_camera)
    with pytest.raises(ContractError, match="previs_qa"):
        validate(tmp_path, load(tmp_path, missing_camera_pin), clip=clip, take=take, review=review, prepared=prepared)

    broken = json.loads((tmp_path / report_pin.path).read_text(encoding="utf-8"))
    broken["comparison"]["sha256"] = "f" * 64
    broken_pin = _write_json_pin(tmp_path, "qa/broken-comparison.json", broken)
    with pytest.raises(ContractError, match="previs_qa"):
        validate(tmp_path, load(tmp_path, broken_pin), clip=clip, take=take, review=review, prepared=prepared)


def test_rejected_review_may_record_failed_visual_verdict_but_not_review(seed, capability, authority, tmp_path):
    validate = require("previs_qa", "validate_previs_qa_report")
    load = require("previs_qa", "load_previs_qa_report")
    clip, prepared, take, review, plate, _asset = _fixture(seed, capability, authority, tmp_path)
    rejected = review.model_copy(update={"verdict": Verdict.REJECTED, "defects": ("blockout_leak",), "fulfilled": ()})

    failed_payload = _report_payload(
        tmp_path, clip, prepared, take, plate,
        visual_verdict="FAIL",
        checks={"camera_motion": True, "no_blockout_leak": False},
    )
    failed_pin = _write_json_pin(tmp_path, "qa/failed-visual.json", failed_payload)
    rejected = rejected.model_copy(update={"previs_qa": failed_pin})
    validate(tmp_path, load(tmp_path, failed_pin), clip=clip, take=take, review=rejected, prepared=prepared)

    review_payload = _report_payload(tmp_path, clip, prepared, take, plate, visual_verdict="REVIEW")
    review_pin = _write_json_pin(tmp_path, "qa/unfinished-visual.json", review_payload)
    with pytest.raises(ContractError, match="previs_qa"):
        validate(tmp_path, load(tmp_path, review_pin), clip=clip, take=take, review=rejected, prepared=prepared)


def test_accept_take_rejects_previs_clip_without_pinned_qa_report(seed, capability, authority, tmp_path):
    from test_quality import candidate

    clip = seed.batch.clips[0].model_copy(update={"provider_params": {"previs_usage": "source_edit", "generation_mode": "unlimited"}})
    seed = seed.model_copy(update={"batch": seed.batch.model_copy(update={"clips": (clip, *seed.batch.clips[1:])})})
    state, take, review = candidate(seed, capability, authority, tmp_path)
    assert review.previs_qa is None
    with pytest.raises(ContractError, match="previs_qa"):
        require("quality", "accept_take")(state, take, review, take.fingerprint, tmp_path)
