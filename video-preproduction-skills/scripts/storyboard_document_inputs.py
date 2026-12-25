"""Safe document bodies from canonical SHT-nn PNG metadata or image-free STB Markdown."""
# Provenance: contents-production-skills@fcb657e video-production-assets/scripts/storyboard_document_inputs.py (blob 95563dc3a0e4b910d84794a3af30b12ed38f8536)
from __future__ import annotations

import base64
import csv
import io
import json
from html import escape
from pathlib import Path
from typing import Any

from markdown_it import MarkdownIt
from markdown_it.token import Token
from PIL import Image
from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError, model_validator

from storyboard_pdf import PDFExportError


class Caption(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)
    panel_id: str
    scene_id: str
    cut_id: str | None = None
    shot_id: str | None = None
    caption: list[str]

    @model_validator(mode="after")
    def _require_cut_or_shot(self) -> Caption:
        if not (self.cut_id or self.shot_id):
            raise ValueError("cut_id or shot_id is required")
        return self


class Bounds(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)
    panel_id: str
    bounds: list[int]


def _load_board_meta(board_index_path: Path | None) -> dict[str, dict[str, str]]:
    if not board_index_path or not board_index_path.is_file():
        return {}
    out: dict[str, dict[str, str]] = {}
    with board_index_path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            cid = (row.get("cut") or "").strip()
            if cid:
                out[cid] = row
    return out


def _meta_strip_html(row: dict[str, str] | None) -> str:
    if not row:
        return ""
    try:
        t0, t1 = float(row.get("t_start") or 0), float(row.get("t_end") or 0)
        dur = f"{t1 - t0:.1f}s" if t1 > t0 else "-"
    except ValueError:
        dur = "-"
    shot_cam = " / ".join(x for x in (row.get("panel_scale") or "", row.get("camera") or "") if x.strip()) or "-"
    dx = (row.get("dialogue_text") or row.get("dialogue") or "-").strip() or "-"
    audio = " · ".join(
        f"{lbl}:{val.strip()}"
        for lbl, val in (("SFX", row.get("sfx") or ""), ("AMB", row.get("ambience") or ""), ("BGM", row.get("music") or ""))
        if val.strip() and val.strip().lower() != "none"
    ) or "-"
    vfx = (row.get("vfx") or "-").strip() or "-"
    return (
        '<div class="meta-strip">'
        f'<span><b>길이</b> {escape(dur)}</span>'
        f'<span><b>샷/무빙</b> {escape(shot_cam)}</span>'
        f'<span><b>대사(DX)</b> {escape(dx)}</span>'
        f'<span><b>음향</b> {escape(audio)}</span>'
        f'<span><b>VFX</b> {escape(vfx)}</span>'
        '</div>'
    )


def sheets_body(
    paths: list[Path],
    *,
    panels_per_page: int = 2,
    floorplans_dir: Path | None = None,
    annotations_path: Path | None = None,
    board_index_path: Path | None = None,
) -> str:
    """Decode clean panel crops from SHT-nn PNGs, keeping metadata captions as real text.

    DES-99: supports panels_per_page in (1, 2, 3, 4, 6), optional per-scene 2D floorplan SVG,
    non-destructive panel SVG annotations, and 5-field commercial production meta strip.
    """
    if panels_per_page not in (1, 2, 3, 4, 6):
        raise PDFExportError("panels_per_page must be 1, 2, 3, 4 or 6")
    if not paths:
        raise PDFExportError("Document PDF requires at least one sheet")

    annotations_map: dict[str, Any] = {}
    if annotations_path and annotations_path.is_file():
        raw_ann = json.loads(annotations_path.read_text(encoding="utf-8"))
        if isinstance(raw_ann, dict) and isinstance(raw_ann.get("panels"), dict):
            annotations_map = raw_ann["panels"]
    board_meta = _load_board_meta(board_index_path)

    render_fp = None
    if floorplans_dir and floorplans_dir.is_dir():
        from floorplan_svg import render_floorplan_svg as render_fp
    render_ov = None
    if annotations_map:
        from panel_annotations import render_overlay_svg as render_ov

    sections: list[str] = []
    seen: set[str] = set()
    seen_scenes: set[str] = set()
    for index, path in enumerate(paths, 1):
        with Image.open(path) as source:
            if source.info.get("storyboard_sheet.sheet_index") != str(index) or \
                    source.info.get("storyboard_sheet.sheet_count") != str(len(paths)):
                raise PDFExportError(f"incomplete or out-of-order storyboard sheets: {path}")
            try:
                captions = TypeAdapter(list[Caption]).validate_json(source.info.get("storyboard_sheet.panel_traceability", "null"))
                bounds = TypeAdapter(list[Bounds]).validate_json(source.info.get("storyboard_sheet.panel_bounds", "null"))
                ids = source.info.get("storyboard_sheet.panel_ids", "").split(",")
            except (ValidationError, TypeError) as exc:
                raise PDFExportError(f"missing or invalid panel metadata: {path}") from exc
            if not captions or ids != [c.panel_id for c in captions] or ids != [b.panel_id for b in bounds]:
                raise PDFExportError(f"panel order/bounds mismatch: {path}")
            for caption, box in zip(captions, bounds, strict=True):
                if caption.panel_id.casefold() in seen:
                    raise PDFExportError(f"duplicate panel ID: {caption.panel_id}")
                seen.add(caption.panel_id.casefold())
                if len(box.bounds) != 4:
                    raise PDFExportError(f"invalid crop: {caption.panel_id}")
                left, top, right, bottom = box.bounds
                if not (0 <= left < right <= source.width and 0 <= top < bottom <= source.height):
                    raise PDFExportError(f"crop outside sheet: {caption.panel_id}")
                if render_fp and caption.scene_id not in seen_scenes:
                    seen_scenes.add(caption.scene_id)
                    fp_file = floorplans_dir / f"{caption.scene_id}.json"
                    if fp_file.is_file():
                        fp_data = json.loads(fp_file.read_text(encoding="utf-8"))
                        sections.append(
                            f'<article class="panel floorplan-card"><h2>{escape(caption.scene_id)} · 2D 탑뷰 동선도</h2>'
                            f'{render_fp(fp_data)}</article>'
                        )
                with source.crop((left, top, right, bottom)) as crop, io.BytesIO() as buffer:
                    crop.save(buffer, format="PNG")
                    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
                    frame_aspect = (crop.width / crop.height) if crop.height else (16.0 / 9.0)
                cut_ref = caption.cut_id or caption.shot_id or ""
                img_html = f'<img alt="{escape(caption.panel_id)}" src="data:image/png;base64,{encoded}">'
                ann_spec = annotations_map.get(caption.panel_id)
                if render_ov and isinstance(ann_spec, dict):
                    ov_svg = render_ov(ann_spec, panel_id=caption.panel_id, frame_aspect=frame_aspect)
                    media_html = f'<div class="panel-stage">{img_html}{ov_svg}</div>'
                else:
                    media_html = img_html
                meta_html = _meta_strip_html(board_meta.get(cut_ref))
                lines = '<div class="caption">' + escape('\n'.join(caption.caption)) + '</div>'
                sections.append(f'<article class="panel"><h2>{escape(caption.panel_id)}</h2>'
                                f'<p class="identity">{escape(caption.scene_id)} / {escape(cut_ref)} · 원본 시트 {index}</p>'
                                f'{media_html}{meta_html}'
                                f'{lines}</article>')
    if panels_per_page == 1:
        return "".join(sections)
    return ''.join(f'<section class="spread density-{panels_per_page}">' +
                   ''.join(sections[i:i + panels_per_page]) + '</section>'
                   for i in range(0, len(sections), panels_per_page))


def _table_cards(tokens: list[Token], md: MarkdownIt) -> str:
    """Reflow wide Markdown table rows into readable label/value records."""
    headers: list[str] = []
    rows: list[list[str]] = []
    current: list[str] = []
    in_header = False
    for token in tokens:
        if token.type == "thead_open":
            in_header = True
        if token.type == "thead_close":
            in_header = False
        if token.type == "tr_open":
            current = []
        if token.type == "inline":
            current.append(token.content)
        if token.type == "tr_close":
            if in_header:
                headers = current
            else:
                rows.append(current)
    cards: list[str] = []
    for row in rows:
        fields = "".join(f'<p class="field-label">{escape(label)}</p>'
                         f'<div class="field-value">{md.renderInline(value)}</div>'
                         for label, value in zip(headers, row, strict=True))
        cards.append(f'<section class="record">{fields}</section>')
    return "".join(cards)


def markdown_body(source: str) -> str:
    """Keep all text, disable raw HTML/images and reflow supported pipe tables.

    Markdown image references remain text/links; no remote or local image is
    fetched. This route is explicitly a plan document, not an image board.
    """
    if not source.strip():
        raise PDFExportError("Markdown storyboard is empty")
    md = MarkdownIt("commonmark", {"html": False, "breaks": True}).enable("table").disable("image")
    tokens = md.parse(source)
    output: list[str] = []
    cursor = 0
    while cursor < len(tokens):
        if tokens[cursor].type == "table_open":
            end = next(i for i in range(cursor + 1, len(tokens)) if tokens[i].type == "table_close")
            output.append(_table_cards(tokens[cursor:end + 1], md))
            cursor = end + 1
        else:
            end = cursor + 1
            while end < len(tokens) and tokens[end].type != "table_open":
                end += 1
            output.append(md.renderer.render(tokens[cursor:end], md.options, {}))
            cursor = end
    return '<p class="placeholder">텍스트 계획본 · 이미지 생성/검수 없음</p>' + "".join(output)
