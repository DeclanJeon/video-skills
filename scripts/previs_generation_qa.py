#!/usr/bin/env python3
"""Build an offline DES-94 previs generation-QA report from real local media.

This bridge measures prepared/take artifacts and writes immutable evidence. It never submits,
uploads, mutates production state, or claims that automatic metrics are semantic approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from typing import Literal, cast
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]

from previs_v2v import camera_match  # noqa: E402
from production.files import verified_file  # noqa: E402
from production.media import probe_media  # noqa: E402
from production.models import ContractError, Pin, Prepared, PrevisQAReport, Take  # noqa: E402
from production.previs_qa import required_visual_checks  # noqa: E402

_VERDICTS = {"PASS", "REVIEW", "FAIL"}


def _fail(detail: str) -> None:
    raise ContractError("previs_qa", detail)


def _inside(root: Path, path: Path, label: str) -> Path:
    candidate = path if path.is_absolute() else root / path
    try:
        resolved = candidate.resolve()
        _ = resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        raise ContractError("previs_qa", f"{label} must stay inside the project root") from exc
    return resolved


def _pin_existing(root: Path, path: Path, label: str) -> Pin:
    resolved = _inside(root, path, label)
    if not resolved.is_file():
        raise ContractError("previs_qa", f"{label} does not exist: {resolved.relative_to(root).as_posix()}")
    rel = resolved.relative_to(root).as_posix()
    return Pin(id=resolved.name, version="1", sha256=hashlib.sha256(resolved.read_bytes()).hexdigest(), path=rel)


def _write_json_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False)
    try:
        with handle:
            handle.write(text)
        os.replace(handle.name, path)
    except Exception:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise


def _validate_inputs(prepared: Prepared, visual_verdict: str, visual_checks: dict[str, bool]) -> None:
    if visual_verdict not in _VERDICTS:
        _fail("visual verdict must be PASS, REVIEW, or FAIL")
    required = required_visual_checks(prepared.bindings)
    supplied = set(visual_checks)
    missing = sorted(set(required) - supplied)
    unexpected = sorted(supplied - set(required))
    if missing or unexpected:
        parts = []
        if missing:
            parts.append("missing " + ", ".join(missing))
        if unexpected:
            parts.append("unexpected " + ", ".join(unexpected))
        _fail("visual checklist does not match prepared reference roles (" + "; ".join(parts) + ")")
    if not all(isinstance(value, bool) for value in visual_checks.values()):
        _fail("visual checklist values must be booleans")


def _validate_output_paths(root: Path, prepared: Prepared, take: Take, out_path: Path, comparison_path: Path, visual_evidence: Pin | None) -> None:
    outputs = {out_path, comparison_path}
    if len(outputs) != 2:
        _fail("report and comparison output paths must be distinct")
    input_pins = [prepared.prompt, take.asset, *(binding.pin for binding in prepared.bindings)]
    if visual_evidence is not None:
        input_pins.append(visual_evidence)
    input_paths = {_inside(root, Path(pin.path), "prepared input artifact") for pin in input_pins}
    collisions = sorted(path.relative_to(root).as_posix() for path in outputs & input_paths)
    if collisions:
        _fail("QA outputs must not overwrite prepared/take input artifacts: " + ", ".join(collisions))


def build_previs_qa_report(
    root: Path,
    prepared: Prepared,
    take: Take,
    *,
    out_path: Path,
    comparison_path: Path,
    visual_verdict: str,
    visual_checks: dict[str, bool],
    visual_evidence: Pin | None = None,
    parallax: bool = False,
) -> Pin:
    """Measure plate/take media and write a pinned `previs-generation-qa/1` report."""
    root = Path(root).resolve()
    out_path = _inside(root, Path(out_path), "report output")
    comparison_path = _inside(root, Path(comparison_path), "comparison output")
    _validate_inputs(prepared, visual_verdict, visual_checks)
    _validate_output_paths(root, prepared, take, out_path, comparison_path, visual_evidence)

    plate_bindings = [binding for binding in prepared.bindings if binding.role == "camera_motion" and binding.modality == "video"]
    if len(plate_bindings) != 1:
        _fail("prepared request must contain exactly one camera_motion video plate binding")
    plate_pin = plate_bindings[0].pin
    try:
        plate_file = verified_file(root, plate_pin)
        take_file = verified_file(root, take.asset)
        probe = probe_media(root, take.asset)
    except ContractError as exc:
        raise ContractError("previs_qa", f"prepared/take media cannot be verified: {exc}") from exc

    try:
        metrics = camera_match.compare(plate_file, take_file)
        status = camera_match.judge(metrics, parallax=parallax)
        comparison_path.parent.mkdir(parents=True, exist_ok=True)
        camera_match.side_by_side(plate_file, take_file, comparison_path)
    except Exception as exc:
        raise ContractError("previs_qa", f"camera comparison could not decode/measure plate and take: {exc}") from exc

    comparison_pin = _pin_existing(root, comparison_path, "comparison output")
    evidence_pin = visual_evidence or comparison_pin
    try:
        _ = verified_file(root, evidence_pin)
    except ContractError as exc:
        raise ContractError("previs_qa", f"human visual evidence pin cannot be verified: {exc}") from exc

    report = PrevisQAReport(
        format="previs-generation-qa/1",
        clip_id=prepared.clip_id,
        take_id=take.id,
        prepared_request_hash=prepared.request_hash,
        take_asset_sha256=take.asset.sha256,
        plate_asset_sha256=plate_pin.sha256,
        duration_s=prepared.duration_s,
        probe=asdict(probe),
        camera={
            "status": status,
            "auto_na_reason": "parallax_declared" if parallax else None,
            "metrics": metrics,
            "step": 4,
        },
        comparison=comparison_pin,
        visual_verdict=cast(Literal["PASS", "REVIEW", "FAIL"], visual_verdict),
        visual_evidence=evidence_pin,
        visual_checks=dict(visual_checks),
    )
    _write_json_atomic(out_path, report.model_dump_json(indent=2) + "\n")
    return _pin_existing(root, out_path, "report output")


def _parse_check(raw: str) -> tuple[str, bool]:
    name, sep, value = raw.partition("=")
    if not sep or not name or value.lower() not in {"true", "false"}:
        raise argparse.ArgumentTypeError("visual checks use name=true or name=false")
    return name, value.lower() == "true"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--prepared", type=Path, required=True, help="Prepared JSON file")
    parser.add_argument("--take", type=Path, required=True, help="Take JSON file")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--visual-verdict", choices=("PASS", "REVIEW", "FAIL"), required=True)
    parser.add_argument("--visual-check", action="append", type=_parse_check, default=[])
    parser.add_argument("--visual-evidence", type=Path, help="project-local evidence file; default: comparison image")
    parser.add_argument("--parallax", action="store_true")
    args = parser.parse_args(argv)

    root = args.project.resolve()
    prepared = Prepared.model_validate_json(args.prepared.read_bytes())
    take = Take.model_validate_json(args.take.read_bytes())
    evidence = _pin_existing(root, args.visual_evidence, "visual evidence") if args.visual_evidence else None
    pin = build_previs_qa_report(
        root,
        prepared,
        take,
        out_path=args.out,
        comparison_path=args.comparison,
        visual_verdict=args.visual_verdict,
        visual_checks=dict(args.visual_check),
        visual_evidence=evidence,
        parallax=args.parallax,
    )
    print(json.dumps(pin.model_dump(mode="json"), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
