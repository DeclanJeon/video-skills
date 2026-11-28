"""PDF page order, safe writes and real renderer CLI integration."""
# Provenance: contents-production-skills@fcb657e video-production-assets/scripts/test_storyboard_pdf.py (blob 9f2067b57dbae5d59768b0fbb81d62d22431571a)
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, PngImagePlugin

from storyboard_document import document_tools
from storyboard_pdf import PDFExportError, export_storyboard_pdf, pdf_output_path

RENDER_DOC_CLI = Path(__file__).resolve().parents[1] / "scripts" / "render_storyboard_document.py"


def sheets(root: Path) -> list[Path]:
    paths: list[Path] = []
    for index, color in enumerate(("red", "blue"), 1):
        path = root / f"SHT-{index:02d}.png"
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("storyboard_sheet.sheet_index", str(index))
        metadata.add_text("storyboard_sheet.sheet_count", "2")
        with Image.new("RGB", (200, 100), color) as page:
            page.save(path, pnginfo=metadata)
        paths.append(path)
    return paths


def rich_sheets(root: Path) -> list[Path]:
    """Create ordered SHT-nn PNGs with canonical panel_traceability and panel_bounds."""
    specs = [
        (1, "red", [
            ("S01-C01-P1", "S01", "S01-C01", ["안녕, 스토리보드 PDF 한글 확인"]),
            ("S01-C01-P2", "S01", "S01-C01", ["두 번째 패널"]),
        ]),
        (2, "blue", [
            ("S02-C01-P1", "S02", "S02-C01", ["세 번째 패널"]),
            ("S02-C02-P1", "S02", "S02-C02", ["네 번째 패널"]),
        ]),
    ]
    paths: list[Path] = []
    for sheet_idx, color, panels in specs:
        path = root / f"SHT-{sheet_idx:02d}.png"
        bounds = []
        traceability = []
        for idx, (pid, sc, cid, cap) in enumerate(panels):
            x0 = 10 + idx * 80
            bounds.append({"panel_id": pid, "bounds": [x0, 10, x0 + 60, 70]})
            traceability.append({
                "panel_id": pid,
                "scene_id": sc,
                "cut_id": cid,
                "caption": cap,
            })
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("storyboard_sheet.sheet_index", str(sheet_idx))
        metadata.add_text("storyboard_sheet.sheet_count", "2")
        metadata.add_text("storyboard_sheet.panel_ids", ",".join(p[0] for p in panels))
        metadata.add_text("storyboard_sheet.panel_bounds", json.dumps(bounds))
        metadata.add_text("storyboard_sheet.panel_traceability", json.dumps(traceability, ensure_ascii=False))
        with Image.new("RGB", (200, 100), color) as page:
            page.save(path, pnginfo=metadata)
        paths.append(path)
    return paths


def test_pdf_pages_and_no_overwrite(tmp_path: Path) -> None:
    output = tmp_path / "board.pdf"
    export_storyboard_pdf(sheets(tmp_path), output)
    original = output.read_bytes()
    assert original.startswith(b"%PDF-")
    assert b"/Count 2" in original
    with pytest.raises(PDFExportError, match="overwrite"):
        export_storyboard_pdf(sheets(tmp_path), output)
    assert output.read_bytes() == original
    assert not list(tmp_path.glob(".board-*"))


def test_order_and_missing_pages_rejected(tmp_path: Path) -> None:
    paths = sheets(tmp_path)
    for invalid in (paths[::-1], paths[:1], []):
        with pytest.raises(PDFExportError):
            export_storyboard_pdf(invalid, tmp_path / "bad.pdf")
        assert not (tmp_path / "bad.pdf").exists()


@pytest.mark.parametrize("relative", ["../escape.pdf", "/tmp/escape.pdf", "board.png", ""])
def test_output_confinement(tmp_path: Path, relative: str) -> None:
    with pytest.raises(PDFExportError):
        pdf_output_path(tmp_path, relative)


def test_symlink_output_escape(tmp_path: Path) -> None:
    (tmp_path / "outside").symlink_to(tmp_path.parent, target_is_directory=True)
    with pytest.raises(PDFExportError):
        pdf_output_path(tmp_path, "outside/escape.pdf")


def test_dangling_pdf_symlink_is_not_followed(tmp_path: Path) -> None:
    destination = tmp_path / "board.pdf"
    destination.symlink_to(tmp_path / "unwritten.pdf")
    with pytest.raises(PDFExportError, match="overwrite"):
        pdf_output_path(tmp_path, "board.pdf")
    assert destination.is_symlink()
    assert not (tmp_path / "unwritten.pdf").exists()


def test_raster_pdf_render_back_and_document_cli(tmp_path: Path) -> None:
    sheet_paths = rich_sheets(tmp_path)
    raster_pdf = pdf_output_path(tmp_path, "04_board/SHT-raster.pdf")
    export_storyboard_pdf(sheet_paths, raster_pdf)
    assert raster_pdf.read_bytes().startswith(b"%PDF-")
    if not shutil.which("pdftoppm"):
        pytest.skip("Poppler pdftoppm not installed; PDF render-back unavailable")
    subprocess.run(
        ["pdftoppm", "-scale-to", "800", "-png", str(raster_pdf), str(tmp_path / "pdf-page")],
        capture_output=True, check=True,
    )
    pages = sorted(tmp_path.glob("pdf-page-*.png"))
    assert len(pages) == 2
    for page_path in pages:
        with Image.open(page_path) as page:
            assert page.width > 0 and page.height > 0

    try:
        document_tools()
    except PDFExportError as exc:
        pytest.skip(str(exc))

    command = [
        sys.executable, str(RENDER_DOC_CLI),
        "--base-dir", str(tmp_path),
        "--output", "04_board/STB-sheets.pdf",
        "--sheet", str(sheet_paths[0]),
        "--sheet", str(sheet_paths[1]),
        "--panels-per-page", "2",
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    data = json.loads(result.stdout)
    assert data["ok"] is True
    assert data["page_count"] == 3  # cover + 2 spreads of 2 panels
    # Existing PDF must be rejected on repeated run without overwrite.
    repeated = subprocess.run(command, capture_output=True, text=True, check=False)
    assert repeated.returncode == 2
