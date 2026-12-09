#!/usr/bin/env python3
"""3축 통합 선택·합성 도구 (프레임 템플릿 + 자막 스타일 프로필 + 모션그래픽 프리셋).

사용:
    python3 compose_kit.py --list-all
    python3 compose_kit.py --format shorts --genre tech_review --cues cues.json --out build_dir --title "핵심 요약"
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
for p in (ASSETS, HERE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_ass import build_ass_text  # noqa: E402
from caption_design.motion_presets import list_motion_presets  # noqa: E402
from caption_design.profiles import list_profiles, load_profile, resolve_caption_placement  # noqa: E402
from caption_design.selector import select_kit, source_aspect_for_vertical_mode  # noqa: E402
from caption_design.templates import (  # noqa: E402
    FrameTemplate,
    inspect_external_frame,
    list_templates,
    render_frame_rgba,
    render_safezone_overlay,
)


def _window_fit_filter(width: int, height: int, bg_hex: str, fit: str) -> str:
    w_even = width if width % 2 == 0 else width - 1
    h_even = height if height % 2 == 0 else height - 1
    if fit == "cover":
        return f"scale={w_even}:{h_even}:force_original_aspect_ratio=increase,crop={w_even}:{h_even},setsar=1"
    return (
        f"scale={w_even}:{h_even}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
        f"pad={w_even}:{h_even}:(ow-iw)/2:(oh-ih)/2:color=0x{bg_hex},setsar=1"
    )


def build_compose_script(
    template: FrameTemplate,
    frame_png: Path,
    ass_path: Path,
    *,
    dual_input: bool = False,
    video_fit: str = "contain",
) -> str:
    w, h = template.canvas
    bg_hex = template.bg_color.lstrip("#")
    frame_ref = frame_png.name if frame_png.resolve().parent == ass_path.resolve().parent else str(frame_png.resolve())
    if dual_input and len(template.content_windows) >= 2:
        w0, w1 = template.content_windows[0], template.content_windows[1]
        fc = (
            f"color=c=0x{bg_hex}:s={w}x{h}:r=30[bg];"
            f"[0:v]{_window_fit_filter(w0.width, w0.height, bg_hex, video_fit)}[v0];"
            f"[1:v]{_window_fit_filter(w1.width, w1.height, bg_hex, video_fit)}[v1];"
            f"[bg][v0]overlay={w0.x}:{w0.y}:shortest=1[s1];"
            f"[s1][v1]overlay={w1.x}:{w1.y}:shortest=1[s2];"
            f"[s2][2:v]overlay=0:0[framed];"
            f"[framed]ass={ass_path.name}[outv]"
        )
        return (
            "#!/usr/bin/env bash\nset -euo pipefail\n"
            "# 사용: bash compose.sh top_input.mp4 bottom_input.mp4 output.mp4\n"
            f"cd {shlex.quote(str(ass_path.parent))}\n"
            f"ffmpeg -y -i \"$1\" -i \"$2\" -i {shlex.quote(frame_ref)} "
            f"-filter_complex {shlex.quote(fc)} -map '[outv]' -map '0:a?' "
            "-c:v libx264 -crf 18 -pix_fmt yuv420p -c:a copy \"$3\"\n"
        )

    win = template.content_windows[0]
    if (win.x, win.y, win.width, win.height) == (0, 0, w, h):
        fc = (
            f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1[base];"
            f"[base][1:v]overlay=0:0[framed];"
            f"[framed]ass={ass_path.name}[outv]"
        )
    else:
        fc = (
            f"color=c=0x{bg_hex}:s={w}x{h}:r=30[bg];"
            f"[0:v]{_window_fit_filter(win.width, win.height, bg_hex, video_fit)}[vid];"
            f"[bg][vid]overlay={win.x}:{win.y}:shortest=1[placed];"
            f"[placed][1:v]overlay=0:0[framed];"
            f"[framed]ass={ass_path.name}[outv]"
        )
    return (
        "#!/usr/bin/env bash\nset -euo pipefail\n"
        "# 사용: bash compose.sh input.mp4 output.mp4\n"
        f"cd {shlex.quote(str(ass_path.parent))}\n"
        f"ffmpeg -y -i \"$1\" -i {shlex.quote(frame_ref)} "
        f"-filter_complex {shlex.quote(fc)} -map '[outv]' -map '0:a?' "
        "-c:v libx264 -crf 18 -pix_fmt yuv420p -c:a copy \"$2\"\n"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="3축(템플릿+자막스타일+모션) 자동 선택 및 합성 패키지 생성")
    ap.add_argument("--list-all", action="store_true", help="3축 전체 라이브러리 카탈로그 출력")
    ap.add_argument("--format", dest="format_kind", choices=("shorts", "longform"), default="shorts")
    ap.add_argument("--genre", default="info", choices=("info", "story", "drama", "variety", "food_review", "vlog", "bilingual", "news", "tech_review", "explainer", "compare", "rapid_tip", "cinema", "docu", "tsukkomi", "huazi", "pov_mastery", "anti_ad", "historical_storybook"))
    ap.add_argument("--region", choices=("kr", "us_global", "jp", "cn_tw", "eu_broadcast"), default="kr")
    ap.add_argument("--source-aspect", choices=("9:16", "16:9", "4:5", "dual"), default=None)
    ap.add_argument("--vertical-mode", choices=("native_9x16", "letterbox_16x9", "dual"), default=None,
                    help="전달받은 프리프로덕션 vertical_mode(DES-18 §5.0). --source-aspect와 같은 뜻이며 둘이 충돌하면 오류")
    ap.add_argument("--audio-mode", choices=("vo", "silent"), default="vo")
    ap.add_argument("--has-speech", action="store_true", help="사람이 직접 말하는 발화 영상 여부")
    ap.add_argument("--audience", choices=("kr", "global"), default="kr", help="타깃 시청자 (kr=한+영 2줄, global=영어 단독)")
    ap.add_argument("--pace", choices=("slow", "even", "fast"), default="even")
    ap.add_argument("--renderer", choices=("ass", "effectcraft"), default="ass")
    ap.add_argument("--video-fit", choices=("contain", "cover"), default="contain", help="프레임 창 영상 맞춤 (기본 contain=비크롭)")
    ap.add_argument("--template", default=None, help="내장 템플릿 ID 강제 지정")
    ap.add_argument("--external-frame", default=None, help="사용자 로컬 투명 PNG 프레임 경로")
    ap.add_argument("--profile", default=None, help="자막 프로필 ID 강제 지정")
    ap.add_argument("--motion", default=None, help="모션 프리셋 ID 강제 지정")
    ap.add_argument("--title", default=None, help="템플릿 상단 훅/헤드라인")
    ap.add_argument("--badge", default=None, help="템플릿 뱃지/URL")
    ap.add_argument("--cues", default=None, help="cues.json 입력 (지정 시 ASS+compose.sh 생성)")
    ap.add_argument("--out", default=None, help="출력 디렉터리")
    args = ap.parse_args()
    if args.vertical_mode:
        mapped = source_aspect_for_vertical_mode(args.vertical_mode)
        if args.source_aspect and args.source_aspect != mapped:
            ap.error(f"--vertical-mode {args.vertical_mode} (= source-aspect {mapped}) conflicts with --source-aspect {args.source_aspect}")
        args.source_aspect = mapped

    if args.list_all:
        templates = list_templates()
        profiles = list_profiles()
        motions = list_motion_presets()
        print(f"=== [1] 프레임 템플릿 ({len(templates)}종) ===")
        for t in templates:
            print(f"  {t.id:28s} | {t.canvas[0]}x{t.canvas[1]} | {t.archetype}")
        print(f"\n=== [2] 실측 자막 스타일 프로필 ({len(profiles)}종) ===")
        for p in profiles:
            print(f"  {p.name:28s} | {p.region:12s} | {p.canvas[0]}x{p.canvas[1]} | y={p.band_center_y*100:4.1f}% | {p.archetype}")
        print(f"\n=== [3] 모션그래픽 프리셋 ({len(motions)}종) ===")
        for m in motions:
            print(f"  {m.id:28s} | {m.primary_recipe:17s} | {','.join(m.supported_renderers):15s} | {m.archetype}")
        return

    kit = select_kit(
        format_kind=args.format_kind,
        genre=args.genre,
        region=args.region,
        source_aspect=args.source_aspect,
        audio_mode=args.audio_mode,
        has_speech=args.has_speech,
        audience=args.audience,
        pace=args.pace,
        renderer=args.renderer,
        template_id=args.template,
        profile_id=args.profile,
        motion_id=args.motion,
    )
    active_template = inspect_external_frame(Path(args.external_frame)) if args.external_frame else kit.template
    active_profile = kit.profile
    placement_mode = kit.caption_placement_mode
    reasons = list(kit.reasons)
    warnings_list = list(kit.warnings)
    if args.external_frame:
        placement = resolve_caption_placement(load_profile(kit.profile.name), active_template)
        active_profile = placement.profile
        placement_mode = placement.mode
        if placement.reason:
            reasons.append(placement.reason)
        if placement.warning:
            warnings_list.append(placement.warning)

    summary = {
        "template": active_template.id,
        "profile": active_profile.name,
        "motion": kit.motion.id,
        "primary_recipe": kit.motion.primary_recipe,
        "emphasis_recipe": kit.motion.emphasis_recipe,
        "audio_mode": kit.audio_mode,
        "caption_language_mode": kit.caption_language_mode,
        "caption_placement_mode": placement_mode,
        "renderer": kit.renderer,
        "reasons": reasons,
        "warnings": warnings_list,
    }

    if not args.out:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "kit-selection.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    frame_png = out / "frame.png"
    if args.external_frame:
        frame_png = Path(args.external_frame).resolve()
    else:
        title = args.title.replace("\\n", "\n") if args.title is not None else None
        render_frame_rgba(active_template, frame_png, title=title, badge=args.badge)
    render_safezone_overlay(active_template.canvas, out / "safezone-qa.png")

    if args.cues:
        cues = json.loads(Path(args.cues).read_text(encoding="utf-8"))
        if kit.caption_language_mode == "ko+en":
            if any(len(p.get("lines") or []) < 2 for p in cues.get("pages") or []):
                summary["warnings"].append("한국인 대상 발화 영상은 한국어+영어 2줄 자막(ko+en)을 권장합니다.")
        if "ass" in kit.motion.supported_renderers:
            ass_text, warns = build_ass_text(cues, active_profile, mode=kit.audio_mode, motion=kit.motion)
            ass_path = out / "captions.ass"
            ass_path.write_text(ass_text, encoding="utf-8")
            dual = len(active_template.content_windows) >= 2 and args.source_aspect == "dual"
            compose_sh = out / "compose.sh"
            compose_sh.write_text(
                build_compose_script(active_template, frame_png, ass_path, dual_input=dual, video_fit=args.video_fit),
                encoding="utf-8",
            )
            summary["warnings"].extend(warns)
            summary["outputs"] = {
                "kit": str(out / "kit-selection.json"),
                "frame": str(frame_png),
                "safezone": str(out / "safezone-qa.png"),
                "ass": str(ass_path),
                "compose_sh": str(compose_sh),
            }
        else:
            ec_path = out / "effectcraft-cues.json"
            ec_payload = {
                "renderer": args.renderer,
                "motion": kit.motion.id,
                "profile": active_profile.name,
                "template": active_template.id,
                "cues": cues,
            }
            ec_path.write_text(json.dumps(ec_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            summary["warnings"].append(
                f"모션 '{kit.motion.id}'는 {kit.motion.supported_renderers} 전용이므로 ASS 컴파일을 건너뛰고 effectcraft-cues.json을 생성했습니다."
            )
            summary["outputs"] = {
                "kit": str(out / "kit-selection.json"),
                "frame": str(frame_png),
                "safezone": str(out / "safezone-qa.png"),
                "effectcraft_cues": str(ec_path),
            }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
