"""Print safe, self-contained HTML as searchable A4 PDF using installed Chrome."""
# Provenance: contents-production-skills@fcb657e video-production-assets/scripts/storyboard_document.py (blob b2f7e56212932ec0efe95ad6f15fbc35a3880c3a)
# Embedded CSS provenance: contents-production-skills@fcb657e video-production-assets/assets/storyboard-document.css (blob 25b5a73335a614c467a03bba506fecd7ee58b508)
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from html import escape
from pathlib import Path

from storyboard_pdf import PDFExportError

_DEFAULT_CSS = """@page {
  size: A4 portrait;
  margin: 17mm 16mm 19mm;
  @top-left { content: "STORYBOARD / 검토본"; font-size: 8pt; color: #526475; }
  @bottom-left { content: "STORYBOARD · 검토용 / 승인 상태는 원본 참조"; font-size: 8pt; color: #526475; }
  @bottom-right { content: counter(page) " / " counter(pages); font-size: 9pt; color: #263a4b; }
}
* { box-sizing: border-box; }
body { margin: 0; color: #203344; font-family: "Noto Sans CJK KR", "Noto Sans KR", sans-serif; font-size: 10pt; line-height: 1.65; overflow-wrap: anywhere; }
h1, h2, h3, h4 { color: #142b3d; line-height: 1.4; break-after: avoid; }
h1 { font-size: 23pt; }
h2 { font-size: 16pt; margin: 8mm 0 4mm; }
h3 { font-size: 12pt; margin: 6mm 0 2mm; }
p { margin: 2.5mm 0; orphans: 3; widows: 3; }
.cover { break-after: page; padding-top: 24mm; }
.cover .eyebrow { letter-spacing: .16em; font-size: 9pt; color: #526475; }
.cover h1 { border-top: 2mm solid #1c6472; padding-top: 8mm; margin-top: 8mm; }
.cover .meta { margin-top: 12mm; border-top: .3mm solid #ccd6de; padding-top: 5mm; }
.cover .notice { margin-top: 10mm; font-size: 10pt; color: #526475; }
.panel { break-before: page; }
.panel h2 { margin-top: 0; }
.panel .identity { font-size: 9pt; color: #526475; border-bottom: .3mm solid #ccd6de; padding-bottom: 3mm; }
.panel img { display: block; width: 100%; height: 83mm; object-fit: contain; margin: 4mm 0; background: #f2f5f7; }
.caption { white-space: pre-wrap; font-size: 9.5pt; line-height: 1.6; padding-left: 3mm; border-left: .5mm solid #ccd6de; }
.record { border-top: .4mm solid #93a8b9; margin: 5mm 0; padding-top: 1mm; break-inside: avoid; }
.record h3 { margin-top: 2mm; }
.field-label { font-weight: 700; color: #285c68; break-after: avoid; margin-bottom: 0; font-size: 9pt; }
.field-value { margin-top: 1mm; white-space: normal; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 3mm; border: .3mm solid #ccd6de; font-size: 9pt; }
code { font-family: "Noto Sans Mono CJK KR", monospace; }
blockquote { margin: 3mm 0; padding-left: 4mm; border-left: .5mm solid #ccd6de; }
ul, ol { padding-left: 6mm; }
a { color: inherit; text-decoration: none; }
.source { font-size: 8pt; color: #526475; }
.placeholder { font-size: 9pt; color: #526475; }
@page compact { size: A4 landscape; margin: 12mm 12mm 14mm; }
body.compact { page: compact; }
.compact .cover { padding-top: 8mm; }
.spread { break-before: page; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 7mm; align-items: start; }
.compact .panel { break-before: auto; break-inside: avoid; min-width: 0; }
.compact .panel h2 { font-size: 12pt; margin-bottom: 1mm; }
.compact .panel .identity { font-size: 8pt; padding-bottom: 1mm; margin: 1mm 0; }
.compact .panel img { height: 46mm; margin: 2mm 0; }
.compact .caption { font-size: 9pt; line-height: 1.4; padding-left: 2mm; }
.density-4 { grid-template-rows: auto auto; gap: 4mm 7mm; }
.density-4 .panel img { height: 34mm; }
.density-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 5mm; }
.density-3 .panel img, .density-3 .panel-stage { height: 42mm; }
.density-6 { grid-template-columns: repeat(3, minmax(0, 1fr)); grid-template-rows: auto auto; gap: 3.5mm 5mm; }
.density-6 .panel img, .density-6 .panel-stage { height: 28mm; }
.panel-stage { position: relative; width: 100%; height: 46mm; margin: 2mm 0; background: #f2f5f7; }
.panel-stage img { width: 100%; height: 100% !important; margin: 0 !important; object-fit: contain; }
.panel-overlay-svg { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
.floorplan-svg { display: block; width: 100%; max-height: 55mm; margin: 2mm 0; }
.meta-strip { display: flex; flex-wrap: wrap; gap: 1.5mm 3mm; font-size: 7.5pt; color: #334155; background: #f1f5f9; padding: 1.2mm 2mm; border-radius: 1mm; margin: 1.2mm 0; }
.meta-strip b { color: #0f172a; }
.rev-badge { display: inline-block; padding: .5mm 2mm; border: .3mm solid #1c6472; color: #1c6472; font-size: 8.5pt; font-weight: 700; margin-left: 2mm; }"""


@dataclass(frozen=True, slots=True)
class DocumentResult:
    path: Path
    html_path: Path
    page_count: int


def document_tools() -> tuple[str, str]:
    """Preflight installed tools; never download a browser or PDF dependency."""
    chrome = next((found for name in ("google-chrome", "chromium", "chromium-browser")
                   if (found := shutil.which(name))), None)
    pdfinfo = shutil.which("pdfinfo")
    if chrome is None or pdfinfo is None:
        raise PDFExportError("Document PDF requires installed Chrome/Chromium and Poppler pdfinfo; no automatic installation")
    return chrome, pdfinfo


def check_document_output(output: Path) -> Path:
    """Reserve neither file, but reject collisions before rendering any output."""
    html_path = output.parent / '_internal' / output.with_suffix('.html').name
    if html_path.parent.resolve() != output.parent.resolve() / '_internal':
        raise PDFExportError('internal HTML folder must not redirect outside the output folder')
    for path in (output, html_path):
        if os.path.lexists(path):
            raise PDFExportError(f"output already exists; refusing to overwrite: {path}")
    document_tools()
    return html_path


def render_document(body: str, output: Path, *, title: str, version: str,
                    mode: str, revision: str = "", revision_date: str = "") -> DocumentResult:
    """Render generated safe body HTML; atomically publish new PDF and HTML.

    Browser work uses a throwaway profile and local data URLs only. Output
    paths must already be confined by pdf_output_path at the CLI boundary.
    """
    html_path = check_document_output(output)
    chrome, pdfinfo = document_tools()
    css_path = Path(__file__).parent.parent / "assets" / "storyboard-document.css"
    css = css_path.read_text(encoding="utf-8") if css_path.is_file() else _DEFAULT_CSS
    rev_badge = ""
    if revision:
        rev_text = f"{revision} ({revision_date})" if revision_date else revision
        rev_badge = f'<span class="rev-badge">{escape(rev_text)}</span>'
    markup = f'''<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>{escape(title)}</title><style>{css}</style></head><body class="{'compact' if 'class="spread ' in body else 'detail'}">
<section class="cover"><p class="eyebrow">STB / SHT PRODUCTION REVIEW</p>
<h1>{escape(title)}</h1><div class="meta"><p>버전: {escape(version)}{rev_badge}</p>
<p>형식: {escape(mode)} · A4 · 검색/복사 가능한 텍스트</p></div>
<p class="notice">원본의 이야기·대사·패널 순서를 보존한 검토용 문서입니다.<br>
형식 변환은 제작·사실·권리 검증이나 사용자 승인을 의미하지 않습니다.<br>
이미지 없는 계획은 실제 그림을 검수한 보드가 아닙니다.</p></section>
<main>{body}</main></body></html>'''
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".board-document-") as scratch:
        work = Path(scratch)
        source = work / "source.html"
        pdf = work / "document.pdf"
        source.write_text(markup, encoding="utf-8")
        command = [chrome, "--headless", "--disable-gpu", "--disable-background-networking",
                   "--disable-extensions", "--no-first-run", "--no-default-browser-check",
                   f"--user-data-dir={work / 'profile'}", "--no-pdf-header-footer",
                   f"--print-to-pdf={pdf}", source.as_uri()]
        try:
            run = subprocess.run(command, capture_output=True, text=True, timeout=90, check=False)
        except subprocess.TimeoutExpired as exc:
            raise PDFExportError("Chrome PDF rendering timed out after 90 seconds") from exc
        if run.returncode or not pdf.is_file() or not pdf.read_bytes().startswith(b"%PDF-"):
            raise PDFExportError(f"Chrome PDF rendering failed: {run.stderr[-1500:]}")
        try:
            info = subprocess.run([pdfinfo, str(pdf)], capture_output=True, text=True,
                                  timeout=15, check=False)
        except subprocess.TimeoutExpired as exc:
            raise PDFExportError("PDF page verification timed out after 15 seconds") from exc
        match = re.search(r"^Pages:\s+(\d+)", info.stdout, re.MULTILINE)
        if info.returncode or match is None or int(match[1]) < 2:
            raise PDFExportError(f"PDF page verification failed: {info.stderr}")
        html_path.parent.mkdir(parents=True, exist_ok=True)
        published_html = False
        try:
            os.link(source, html_path)
            published_html = True
            os.link(pdf, output)
        except OSError:
            if published_html:
                html_path.unlink(missing_ok=True)
            raise
    return DocumentResult(output, html_path, int(match[1]))
