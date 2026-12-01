"""`finish` runs one finishing operation inside the project root and prints its OpResult.

It never mutates project state: the printed evidence is pasted into QualitySubmission.finish_evidence
and reaches the ledger only through the normal `review` command.
"""
from pathlib import Path
from typing import Annotated, Literal

import typer

from postproduction.cli_support import emit, input_model
from postproduction.color import probe_color
from postproduction.common import Frozen, Nonempty, Pin
from postproduction.errors import ContractError
from postproduction.files import confined_path
from postproduction.finish_ops import (
    PROFILES, OpResult, apply_lut, clean_dialogue, encode_delivery, export_otio, interpolate_fps, measure_quality,
    normalize_loudness, verify_quality,
)
from postproduction.quality_models import QualitySubmission


class FinishSpec(Frozen):
    op: Literal["apply_lut", "normalize_loudness", "clean_dialogue", "interpolate_fps", "encode_delivery", "measure_quality", "export_otio"]
    source: Nonempty
    output: Nonempty
    lut: Nonempty | None = None
    profile: Nonempty | None = None
    fps: int | None = None
    target_lufs: float = -14.0
    true_peak: float = -1.0
    min_ssim: float | None = None
    min_psnr: float | None = None
    min_vmaf: float | None = None


def _run_op(root: Path, value: FinishSpec) -> OpResult:
    src, dst = confined_path(root, value.source), confined_path(root, value.output)
    if value.op == "measure_quality":
        result = measure_quality(src, dst)  # output names the existing encoded file under test
        verify_quality(result, min_ssim=value.min_ssim, min_psnr=value.min_psnr, min_vmaf=value.min_vmaf)
        floors = {f"min_{k}": v for k, v in (("ssim", value.min_ssim), ("psnr", value.min_psnr),
                                             ("vmaf", value.min_vmaf)) if v is not None}
        if not floors:
            return result
        return result.model_copy(update={"measurements": {**result.measurements, **floors, "verified": 1.0}})
    if dst.exists():
        raise ContractError("output", "refusing to overwrite an existing file; choose a new output path")
    if not dst.parent.is_dir():
        raise ContractError("output", "output directory must already exist inside the project")
    match value.op:
        case "apply_lut":
            if value.lut is None:
                raise ContractError("spec", "apply_lut requires lut")
            return apply_lut(src, confined_path(root, value.lut), dst)
        case "normalize_loudness":
            return normalize_loudness(src, dst, target_lufs=value.target_lufs, true_peak=value.true_peak)
        case "clean_dialogue":
            return clean_dialogue(src, dst)
        case "interpolate_fps":
            if value.fps is None:
                raise ContractError("spec", "interpolate_fps requires fps")
            return interpolate_fps(src, dst, fps=value.fps)
        case "export_otio":
            return export_otio(src, dst)
        case "encode_delivery":
            profile = PROFILES.get(value.profile or "")
            if profile is None:
                raise ContractError("spec", f"unknown profile; choose one of {sorted(PROFILES)}")
            return encode_delivery(src, dst, profile)


def _attach(root: Path, submission: Path, result: OpResult) -> None:
    path = confined_path(root, submission.as_posix())
    current = QualitySubmission.model_validate_json(path.read_bytes())
    updated = current.model_copy(update={"finish_evidence": (*current.finish_evidence, result)})
    temp = path.with_suffix(path.suffix + ".tmp")
    _ = temp.write_text(QualitySubmission.model_validate(updated.model_dump()).model_dump_json(indent=2, by_alias=True))
    _ = temp.replace(path)


def finish(project: Path, spec: Path,
           attach: Annotated[Path | None, typer.Option(help="QualitySubmission JSON (project-relative) to append the evidence to")] = None) -> None:
    root = project.absolute().parent
    result = _run_op(root, input_model(spec, root, FinishSpec))
    if attach is not None:
        _attach(root, attach, result)
    emit(result)


def color_probe(project: Path, pin_file: Path) -> None:
    root = project.absolute().parent
    emit(probe_color(root, input_model(pin_file, root, Pin)))


def register(app: typer.Typer) -> None:
    _ = app.command("finish")(finish)
    _ = app.command("color-probe")(color_probe)
