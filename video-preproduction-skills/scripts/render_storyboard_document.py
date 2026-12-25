#!/usr/bin/env python3
"""Render image-free STB Markdown or ordered SHT-nn PNG sheets as searchable A4 PDF."""
# Provenance: contents-production-skills@fcb657e video-production-assets/scripts/render_storyboard_document.py (blob 120cf3b82a5ae5099be9a64cb2ad39534bf10151)
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Annotated

import typer

from storyboard_document import check_document_output, render_document
from storyboard_document_inputs import markdown_body, sheets_body
from storyboard_pdf import PDFExportError, pdf_output_path


def main(
    base_dir: Annotated[Path, typer.Option(help="Existing project root")],
    output: Annotated[str, typer.Option(help="New project-relative PDF path (e.g. 04_board/STB-review.pdf)")],
    source: Annotated[Path | None, typer.Argument(help="Markdown STB plan; omit when using --sheet")] = None,
    sheet: Annotated[list[Path] | None, typer.Option(help="SHT-nn PNG sheet in canonical order; repeat for every sheet")] = None,
    title: Annotated[str, typer.Option()] = "스토리보드 검토본",
    version: Annotated[str, typer.Option()] = "미지정 (원본 참조)",
    panels_per_page: Annotated[int, typer.Option(help="Image cards per page: 1 (detail), 2 (default), 3 (cinema A4), 4 (brief), 6 (drama A4)")] = 2,
    revision: Annotated[str, typer.Option(help="Optional revision label (e.g. Rev.02, DES-99)")] = "",
    revision_date: Annotated[str, typer.Option(help="Optional revision date (YYYY-MM-DD, DES-99)")] = "",
    floorplans_dir: Annotated[Path | None, typer.Option(help="Optional 03_conti/floorplans directory for 2D SVG blocking maps (DES-99)")] = None,
    annotations: Annotated[Path | None, typer.Option(help="Optional 04_board/annotations.json for non-destructive SVG overlays (DES-99)")] = None,
    board_index: Annotated[Path | None, typer.Option(help="Optional 04_board/index.csv for 5-field commercial meta strip (DES-99)")] = None,
) -> None:
    """Make PDF + editable self-contained HTML without image generation."""
    try:
        if (source is None) == (not sheet):
            raise PDFExportError("Supply either one Markdown source or ordered --sheet inputs, not both")
        destination = pdf_output_path(base_dir, output)
        check_document_output(destination)
        inputs = [source] if source is not None else list(sheet or [])
        # Snapshot source hashes before rendering; detect edits during the run.
        hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs]
        body = (
            markdown_body(source.read_text(encoding="utf-8"))
            if source is not None
            else sheets_body(
                inputs,
                panels_per_page=panels_per_page,
                floorplans_dir=floorplans_dir,
                annotations_path=annotations,
                board_index_path=board_index,
            )
        )
        if hashes != [hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs]:
            raise PDFExportError("Input changed while preparing the document")
        mode = "텍스트 계획본 / 이미지 없음" if source is not None else "이미지 보드 / 패널별 상세"
        result = render_document(
            body,
            destination,
            title=title,
            version=version,
            mode=mode,
            revision=revision,
            revision_date=revision_date,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        typer.echo(json.dumps({"ok": False, "errors": [str(exc)]}, ensure_ascii=False))
        raise typer.Exit(2) from exc
    typer.echo(json.dumps({
        "ok": True, "path": str(result.path), "html_path": str(result.html_path),
        "page_count": result.page_count, "format": "A4 landscape" if source is None and panels_per_page > 1 else "A4 portrait", "style": "document",
        "sha256": hashlib.sha256(result.path.read_bytes()).hexdigest(),
        "html_sha256": hashlib.sha256(result.html_path.read_bytes()).hexdigest(),
        "sources": [{"path": str(path.resolve()), "sha256": digest}
                    for path, digest in zip(inputs, hashes, strict=True)],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    typer.run(main)
