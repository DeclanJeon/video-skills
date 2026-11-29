#!/usr/bin/env python3
"""쇼츠·롱폼 프레임 템플릿 RGBA 렌더러.

사용:
    python3 render_template.py --list
    python3 render_template.py shorts-top-hook-bar out/frame.png --title "이거 하나면 끝\n3초 정리" --badge "핵심팁" --safezone out/safezone.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
if str(ASSETS) not in sys.path:
    sys.path.insert(0, str(ASSETS))

from caption_design.templates import (  # noqa: E402
    inspect_external_frame,
    list_templates,
    load_template,
    render_frame_rgba,
    render_safezone_overlay,
)


def main() -> None:
    ap = argparse.ArgumentParser(description="파라메트릭 쇼츠/롱폼 프레임 템플릿 렌더러")
    ap.add_argument("template", nargs="?", help="템플릿 ID 또는 JSON 경로")
    ap.add_argument("out", nargs="?", help="출력 RGBA PNG 경로")
    ap.add_argument("--title", default=None, help="상단 훅/헤드라인 텍스트 (\\n 줄바꿈 지원)")
    ap.add_argument("--badge", default=None, help="카테고리/뱃지/URL 텍스트")
    ap.add_argument("--labels", default=None, help="분할 창 라벨 (쉼표 구분, 예: BEFORE,AFTER)")
    ap.add_argument("--font", default=None, help="시스템 폰트명 또는 경로")
    ap.add_argument("--safezone", default=None, help="세이프존 QA 가이드 PNG 출력 경로")
    ap.add_argument("--inspect-external", default=None, help="로컬 투명 PNG 프레임의 알파 창 측정")
    ap.add_argument("--list", action="store_true", help="사용 가능한 내장 템플릿 목록 출력")
    args = ap.parse_args()

    if args.list:
        for t in list_templates():
            w, h = t.canvas
            print(f"{t.id:28s} | {w}x{h} | wins={len(t.content_windows)} | {t.best_for_source_aspect:4s} | {t.archetype}")
        return

    if args.inspect_external:
        ext = inspect_external_frame(Path(args.inspect_external))
        print(ext.model_dump_json(indent=2))
        return

    if not args.template or not args.out:
        ap.error("template과 out 경로가 필요합니다 (--list 또는 --inspect-external 제외)")

    tpl = load_template(args.template)
    title = args.title.replace("\\n", "\n") if args.title is not None else None
    labels = tuple(s.strip() for s in args.labels.split(",") if s.strip()) if args.labels else None
    out_path = render_frame_rgba(tpl, Path(args.out), title=title, badge=args.badge, labels=labels, font_spec=args.font)
    print(f"→ {out_path} (template={tpl.id}, canvas={tpl.canvas[0]}x{tpl.canvas[1]}, windows={len(tpl.content_windows)})")

    if args.safezone:
        sz = render_safezone_overlay(tpl.canvas, Path(args.safezone))
        print(f"→ {sz} (safezone QA guide)")


if __name__ == "__main__":
    main()
