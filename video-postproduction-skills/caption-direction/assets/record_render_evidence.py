#!/usr/bin/env python3
"""Re-record caption motion render evidence (caption_design/render-evidence.json).

The receipt expires whenever any caption_design/*.py changes (renderer_fingerprint). This tool runs the real render matrix and
writes the receipt only if every NEW_RECIPES case passed for a renderer; it never writes partial or unverified evidence.

  python3 record_render_evidence.py            run the matrix, record if all pass
  python3 record_render_evidence.py --check    report expired renderers, write nothing
  python3 record_render_evidence.py --junit X  reuse an existing JUnit file instead of running pytest
"""
from __future__ import annotations
import argparse
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from caption_design import motion_catalog  # noqa: E402
from caption_design.capabilities import runtime_signature  # noqa: E402
from caption_design.implementation import renderer_fingerprint  # noqa: E402
from caption_design.values import NEW_RECIPES, Renderer  # noqa: E402

HERE = Path(__file__).resolve().parent
MATRIX = {"ass": ("test_actual_ass_motion_matrix", "tests/test_motion_ass.py"),
          "effectcraft": ("test_actual_native_motion_matrix", "tests/test_motion_native.py")}
RENDERERS: tuple[Renderer, ...] = ("ass", "effectcraft")


def matrix_results(junit_xml: Path) -> dict[str, dict[str, str]]:
    """{renderer: {recipe: passed|failed|skipped}} parsed from the matrix test ids."""
    out: dict[str, dict[str, str]] = {r: {} for r in RENDERERS}
    for case in ET.fromstring(junit_xml.read_bytes()).iter("testcase"):
        match = re.fullmatch(r"(test_actual_\w+_motion_matrix)\[(\w+)\]", case.get("name", ""))
        if not match:
            continue
        renderer = next((r for r, (fn, _) in MATRIX.items() if fn == match.group(1)), None)
        if renderer is None:
            continue
        failed = case.find("failure") is not None or case.find("error") is not None
        out[renderer][match.group(2)] = "failed" if failed else "skipped" if case.find("skipped") is not None else "passed"
    return out


def verified_renderers(results: dict[str, dict[str, str]]) -> dict[str, tuple[str, ...]]:
    return {r: NEW_RECIPES for r in RENDERERS if all(results.get(r, {}).get(recipe) == "passed" for recipe in NEW_RECIPES)}


def build_receipt(verified: dict[str, tuple[str, ...]]) -> motion_catalog.RenderReceipt:
    return motion_catalog.RenderReceipt(renderers=tuple(
        motion_catalog.RendererReceipt(renderer=r, fingerprint=renderer_fingerprint(r), runtime_signature=runtime_signature(r),
                                       recipes=tuple(verified[r]), evidence_refs=(f"assets/{MATRIX[r][1]}::{MATRIX[r][0]}",))
        for r in RENDERERS if r in verified))


def stale_renderers() -> list[str]:
    path = motion_catalog.receipt_path()
    receipt = motion_catalog.RenderReceipt.model_validate_json(path.read_text(encoding="utf-8")) if path.is_file() else motion_catalog.RenderReceipt(renderers=())
    stale = []
    for renderer in RENDERERS:
        record = next((r for r in receipt.renderers if r.renderer == renderer), None)
        current = (renderer_fingerprint(renderer), runtime_signature(renderer))
        if record is None or set(NEW_RECIPES) - set(record.recipes) or (record.fingerprint, record.runtime_signature) != current:
            stale.append(renderer)
    return stale


def run_matrix(junit_xml: Path) -> None:
    targets = [f"{path}::{fn}" for fn, path in MATRIX.values()]
    subprocess.run([sys.executable, "-m", "pytest", *targets, "-q", "-p", "no:cacheprovider", f"--junitxml={junit_xml}"],
                   cwd=HERE, check=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or " ").splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--junit", type=Path)
    ap.add_argument("--out", type=Path, help="write here instead of caption_design/render-evidence.json")
    args = ap.parse_args(argv)
    if args.check:
        stale = stale_renderers()
        print("expired: " + ", ".join(stale) if stale else "render evidence is current")
        return 1 if stale else 0
    with tempfile.TemporaryDirectory() as tmp:
        junit = args.junit or Path(tmp) / "matrix.xml"
        if args.junit is None:
            run_matrix(junit)
        results = matrix_results(junit) if junit.is_file() else {r: {} for r in RENDERERS}
    verified = verified_renderers(results)
    missing = [r for r in RENDERERS if r not in verified]
    if missing:
        print(f"NOT recorded: render matrix incomplete for {', '.join(missing)}", file=sys.stderr)
        return 1
    out = args.out or motion_catalog.receipt_path()
    out.write_text(build_receipt(verified).model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"recorded {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
