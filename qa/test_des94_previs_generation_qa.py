"""DES-94 W20: offline builder for hash-bound previs generation QA reports."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]

from production.models import (  # noqa: E402
    Authority,
    Binding,
    Capability,
    ClipId,
    ContractError,
    Pin,
    Prepared,
    PrevisQAReport,
    SourceRange,
    Take,
)

FPS = 24
WIDTH = 1280
HEIGHT = 720


def _pin_file(root: Path, rel: str, data: bytes | str) -> Pin:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_bytes(data)
    return Pin(id=Path(rel).name, version="1", sha256=hashlib.sha256(path.read_bytes()).hexdigest(), path=rel)


def _make_video(root: Path, rel: str, *, source: str, duration: float = 2.0) -> Pin:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source,
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path),
    ], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return Pin(id=Path(rel).name, version="1", sha256=hashlib.sha256(path.read_bytes()).hexdigest(), path=rel)


def _binding(pin: Pin, role: str, modality: str) -> Binding:
    return Binding(
        pin=pin,
        role=role,
        modality=modality,
        imports=("camera_motion",) if role == "camera_motion" else ("identity",) if role == "identity_ref" else (),
        native_asset_id=f"asset-{pin.id}",
        native_reference_id=f"ref-{pin.id}",
        ready=True,
    )


def _fixture(root: Path, *, real_plate: bool = True):
    if real_plate:
        plate = _make_video(root, "previs/plate.mp4", source=f"testsrc2=size={WIDTH}x{HEIGHT}:rate={FPS}:duration=2")
    else:
        plate = _pin_file(root, "previs/plate.mp4", b"not a video")
    output = _make_video(root, "previs/output.mp4", source=f"color=c=green:size={WIDTH}x{HEIGHT}:rate={FPS}:duration=2")
    identity = _pin_file(root, "previs/identity.png", b"identity fixture")
    costume = _pin_file(root, "previs/costume.png", b"costume fixture")
    location = _pin_file(root, "previs/location.png", b"location fixture")
    prompt = _pin_file(root, "previs/prompt.txt", "fixture prompt")
    evidence = _pin_file(root, "previs/capability.txt", "offline capability fixture")
    authority_evidence = _pin_file(root, "previs/authority.txt", "offline authority fixture")
    clip_id = ClipId("PV-S01-C03")
    capability = Capability(
        account="fixture-account",
        model="hf_mult_motion_control",
        transport="higgsfield",
        mode="video_edit",
        observed_mode="video_edit",
        roles=("camera_motion", "identity_ref", "costume_ref", "location_ref"),
        modalities=("video", "image"),
        max_references=4,
        max_active=1,
        durations=(2.0,),
        width=WIDTH,
        height=HEIGHT,
        audio=False,
        evidence=evidence,
    )
    authority = Authority(
        id="AP-PV",
        clips=(clip_id,),
        allowed_hashes=(prompt.sha256, plate.sha256, identity.sha256, costume.sha256, location.sha256),
        configurations=(),
        account="fixture-account",
        model="hf_mult_motion_control",
        transport="higgsfield",
        mode="video_edit",
        upload=True,
        generation=True,
        evidence=authority_evidence,
    )
    prepared = Prepared(
        clip_id=clip_id,
        fingerprint="a" * 64,
        capability=capability,
        authority=authority,
        bindings=(
            _binding(plate, "camera_motion", "video"),
            _binding(identity, "identity_ref", "image"),
            _binding(costume, "costume_ref", "image"),
            _binding(location, "location_ref", "image"),
        ),
        prompt=prompt,
        prompt_text="fixture prompt",
        audio_requested=False,
        duration_s=2.0,
        request_hash="b" * 64,
    )
    take = Take(
        id="TAKE-PV-S01-C03",
        clip_id=clip_id,
        attempt_id="ATT-PV",
        asset=output,
        frame_count=48,
        fps=FPS,
        width=WIDTH,
        height=HEIGHT,
        has_audio=False,
        decode_evidence="fixture full decode",
        source_range=SourceRange(start=0, end=48),
        fingerprint="a" * 64,
    )
    checks = {
        "camera_motion": True,
        "no_blockout_leak": True,
        "identity": True,
        "costume": True,
        "location": True,
    }
    return prepared, take, checks


def test_builder_writes_hash_bound_report_with_camera_metrics_and_visual_evidence(tmp_path):
    from previs_generation_qa import build_previs_qa_report

    prepared, take, checks = _fixture(tmp_path)
    report_pin = build_previs_qa_report(
        tmp_path,
        prepared,
        take,
        out_path=tmp_path / "qa/PV-S01-C03.previs-qa.json",
        comparison_path=tmp_path / "qa/PV-S01-C03.compare.png",
        visual_verdict="PASS",
        visual_checks=checks,
    )
    path = tmp_path / report_pin.path
    assert path.is_file()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == report_pin.sha256
    report = PrevisQAReport.model_validate_json(path.read_bytes())
    assert report.clip_id == prepared.clip_id
    assert report.take_asset_sha256 == take.asset.sha256
    assert report.visual_verdict == "PASS"
    assert report.visual_checks == checks
    assert report.camera["status"] in {"auto_pass", "REVIEW", "auto_na"}
    assert isinstance(report.camera["metrics"], dict) and report.camera["metrics"]
    comparison = tmp_path / report.comparison.path
    assert comparison.is_file()
    assert hashlib.sha256(comparison.read_bytes()).hexdigest() == report.comparison.sha256
    assert report.visual_evidence == report.comparison


def test_builder_rejects_non_video_plate_without_writing_report(tmp_path):
    from previs_generation_qa import build_previs_qa_report

    prepared, take, checks = _fixture(tmp_path, real_plate=False)
    out = tmp_path / "qa/invalid.previs-qa.json"
    comparison = tmp_path / "qa/invalid.compare.png"
    with pytest.raises(ContractError, match="previs_qa"):
        build_previs_qa_report(
            tmp_path, prepared, take,
            out_path=out, comparison_path=comparison,
            visual_verdict="PASS", visual_checks=checks,
        )
    assert not out.exists()
    assert not comparison.exists()


def test_builder_requires_role_specific_visual_checks_before_writing(tmp_path):
    from previs_generation_qa import build_previs_qa_report

    prepared, take, checks = _fixture(tmp_path)
    incomplete = {key: value for key, value in checks.items() if key != "identity"}
    out = tmp_path / "qa/incomplete.previs-qa.json"
    comparison = tmp_path / "qa/incomplete.compare.png"
    with pytest.raises(ContractError, match="identity"):
        build_previs_qa_report(
            tmp_path, prepared, take,
            out_path=out, comparison_path=comparison,
            visual_verdict="PASS", visual_checks=incomplete,
        )
    assert not out.exists()
    assert not comparison.exists()


def test_cli_builds_report_from_prepared_and_take_json(tmp_path):
    prepared, take, checks = _fixture(tmp_path)
    prepared_path = tmp_path / "prepared.json"
    take_path = tmp_path / "take.json"
    prepared_path.write_text(prepared.model_dump_json(), encoding="utf-8")
    take_path.write_text(take.model_dump_json(), encoding="utf-8")
    out = tmp_path / "qa/cli.previs-qa.json"
    comparison = tmp_path / "qa/cli.compare.png"
    args = [
        sys.executable,
        str(ROOT / "scripts" / "previs_generation_qa.py"),
        "--project", str(tmp_path),
        "--prepared", str(prepared_path),
        "--take", str(take_path),
        "--out", str(out),
        "--comparison", str(comparison),
        "--visual-verdict", "PASS",
    ]
    for key, value in checks.items():
        args += ["--visual-check", f"{key}={'true' if value else 'false'}"]
    result = subprocess.run(args, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr + result.stdout
    report = PrevisQAReport.model_validate_json(out.read_bytes())
    assert report.visual_checks == checks


@pytest.mark.parametrize("collision", ("out_is_take", "comparison_is_take", "same_outputs"))
def test_builder_rejects_output_paths_that_would_overwrite_input_media(tmp_path, collision):
    from previs_generation_qa import build_previs_qa_report

    prepared, take, checks = _fixture(tmp_path)
    take_path = tmp_path / take.asset.path
    original_take_bytes = take_path.read_bytes()
    out = tmp_path / "qa/collision.previs-qa.json"
    comparison = tmp_path / "qa/collision.compare.png"
    if collision == "out_is_take":
        out = take_path
    elif collision == "comparison_is_take":
        comparison = take_path
    else:
        comparison = out
    with pytest.raises(ContractError, match="previs_qa"):
        build_previs_qa_report(
            tmp_path, prepared, take,
            out_path=out, comparison_path=comparison,
            visual_verdict="PASS", visual_checks=checks,
        )
    assert take_path.read_bytes() == original_take_bytes
