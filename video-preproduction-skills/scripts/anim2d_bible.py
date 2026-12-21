#!/usr/bin/env python3
"""R-ANIM-2D production bible presets, initializer, and lint gate (DES-26, DES-82).

Commands:
  presets [--json]
  init --project <ROOT> [--anim-style <id>] [--force] [--json]
  check --project <ROOT> [--stage p2|p3|board|p6] [--strict] [--json]

Lint codes (registered in references/lint-code-registry.csv):
  ATD01  missing or invalid 02_bible/ANIM2D_BIBLE.json schema
  ATD02  studio/artist IP brand name leaked in bible or prompt
  ATD03  missing linework_rule or color_chart (skin/hair/outfit/shadow_tint)
  ATD04  missing timing_default or lip_flap_rule
  ATD05  live-action or 3D CGI shader contamination in R-ANIM-2D VPR prompt
  ATD06  stroke-density or mean-saturation drift across 04_board/panels/*.png
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

SCHEMA_ID = "anim2d-bible/1"
DEFAULT_STYLE = "classic_2d_feature"

BRAND_LEAK_RE = re.compile(
    r"\b(?:ghibli|mappa|ufotable|kyoani|kyoto\s+animation|makoto\s+shinkai|shinkai|toei|wit\s+studio|trigger|disney|pixar)\b"
    r"|지브리|유포테이블|쿄애니|신카이|디즈니|픽사",
    re.I,
)
CONTAM_RE = re.compile(
    r"\b(?:live[-\s]?action|fine\s+film\s+grain|realistic\s+skin\s+texture|3d\s+cgi|subsurface\s+scattering)\b"
    r"|실사\s*질감|가는\s*필름\s*그레인|피하산란",
    re.I,
)

ANIM2D_PRESETS: dict[str, dict[str, Any]] = {
    "shonen_action": {
        "label": "소년 액션 2D 셀 애니",
        "coloring_mode": "high_contrast_cel",
        "render_style_lock_ko": "강약 있는 굵은 잉크 선화와 선명한 2단 하드 셀 음영, 역동적인 액션 스피드라인 중심의 2D 액션 애니메이션.",
        "render_style_lock_en": "Dynamic 2D action cel animation with confident variable-weight ink linework, crisp two-tone hard cel shadows, saturated rim highlights, and kinetic impact accents.",
        "linework_rule": "bold variable-weight black ink contours with crisp tapered speed ends",
        "color_chart": {
            "skin": "warm peach base with crisp single-step shadow band",
            "hair": "high-saturation solid base with angular highlight wedges",
            "outfit": "bold contrasting uniform tones with sharp crease shadows",
            "shadow_tint": "cool desaturated indigo-violet shadow shift",
        },
        "timing_default": "on_twos_dynamic",
        "lip_flap_rule": "clean 3-shape mouth flaps (closed, half, open) snapped on twos; no 3D lip morphing",
        "impact_frame_policy": "allow 1-2 frame monochrome silhouette impact flashes on climax hits only",
        "negative_locks": ["live-action footage", "3D CGI shading", "subsurface scattering", "fine film grain"],
    },
    "shojo_romance": {
        "label": "순정 로맨스 2D 셀 애니",
        "coloring_mode": "soft_pastel_cel",
        "render_style_lock_ko": "섬세한 유색 선화와 부드러운 파스텔 그라데이션 셀 채색, 맑은 눈동자 하이라이트의 2D 로맨스 애니메이션.",
        "render_style_lock_en": "Delicate 2D romance cel animation with fine colored ink linework, soft pastel gradient cel shading, expressive sparkling eyes, and luminous airy bokeh highlights.",
        "linework_rule": "delicate thin sepia-tinted linework tapering softly on facial contours",
        "color_chart": {
            "skin": "soft luminous porcelain base with airy blush gradients",
            "hair": "pastel-tinted translucent hair highlights and fine stray strands",
            "outfit": "soft cream, rose, and sky fabrics with gentle fold tints",
            "shadow_tint": "warm lavender-rose shadow shift",
        },
        "timing_default": "on_twos_soft",
        "lip_flap_rule": "soft 3-shape mouth flaps held gently on twos/threes; no 3D lip morphing",
        "impact_frame_policy": "none (use soft bloom or petal drift instead)",
        "negative_locks": ["live-action footage", "heavy black horror ink", "3D CGI shading", "film grain"],
    },
    "iyashikei_soft": {
        "label": "힐링·일상 수채 2D 애니",
        "coloring_mode": "watercolor_cel",
        "render_style_lock_ko": "부드러운 연필풍 선화와 맑은 수채 번짐 배경, 잔잔한 빛의 여백이 있는 힐링 2D 애니메이션.",
        "render_style_lock_en": "Calm slice-of-life 2D animation with soft pencil-like linework, translucent watercolor washes, gentle cel characters, and breathable natural daylight.",
        "linework_rule": "gentle charcoal-brown pencil-textured outlines with low contrast",
        "color_chart": {
            "skin": "natural soft ivory-warm tone with minimal shadow contrast",
            "hair": "muted earthy hair tones with soft sunlit edge rim",
            "outfit": "comfortable matte linen and knitwear palette",
            "shadow_tint": "soft sage-blue transparent wash",
        },
        "timing_default": "on_threes_gentle",
        "lip_flap_rule": "minimal relaxed 3-shape mouth flaps on threes; no 3D lip morphing",
        "impact_frame_policy": "none",
        "negative_locks": ["live-action footage", "harsh neon", "3D CGI shading", "film grain"],
    },
    "hand_painted_pastoral": {
        "label": "손그림 목가적 구아슈 2D 애니",
        "coloring_mode": "gouache_bg_cel",
        "render_style_lock_ko": "따뜻한 수작업 구아슈·수채 배경과 절제된 클래식 2D 셀 캐릭터가 어우러진 손그림 2D 애니메이션.",
        "render_style_lock_en": "Hand-painted pastoral 2D animation pairing lush gouache and watercolor natural backgrounds with clean matte cel characters and soft organic linework.",
        "linework_rule": "fine organic brown-grey dip-pen outlines with slight hand-drawn warmth",
        "color_chart": {
            "skin": "natural warm matte tone with subtle sunlit edge",
            "hair": "soft organic hues without glossy plastic bands",
            "outfit": "earthy heritage tones matching painted foliage",
            "shadow_tint": "cool teal-slate dappled shadow wash",
        },
        "timing_default": "on_twos_organic",
        "lip_flap_rule": "simple expressive 3-shape mouth flaps on twos; no 3D lip morphing",
        "impact_frame_policy": "none",
        "negative_locks": ["live-action footage", "3D CGI plastic sheen", "film grain", "neon bloom"],
    },
    "chibi_sd": {
        "label": "치비·SD 데포르메 2D 애니",
        "coloring_mode": "flat_pop_cel",
        "render_style_lock_ko": "2~3등신 둥근 비율과 굵고 깔끔한 외곽선, 밝은 원색 플랫 채색의 치비/SD 2D 애니메이션.",
        "render_style_lock_en": "Cute super-deformed chibi 2D animation with rounded two-to-three-head proportions, clean bold uniform outlines, bright flat pop colors, and bouncy squash-and-stretch poses.",
        "linework_rule": "clean rounded uniform thick outlines in deep charcoal",
        "color_chart": {
            "skin": "bright clean peach with circular blush dots",
            "hair": "chunky simplified shapes with crisp oval shine",
            "outfit": "simplified high-chroma costume blocks",
            "shadow_tint": "clean minimal pastel shadow tint",
        },
        "timing_default": "on_twos_snappy",
        "lip_flap_rule": "playful simplified 3-shape mouth flaps on twos; no realistic lip-sync",
        "impact_frame_policy": "playful pop bursts and comic sweat-drops on comedic beats",
        "negative_locks": ["live-action footage", "realistic anatomy", "3D CGI shading", "film grain"],
    },
    "noir_graphic": {
        "label": "누아르 그래픽 2D 애니",
        "coloring_mode": "ink_spot_duotone",
        "render_style_lock_ko": "대담한 먹칠 그림자(인크 스팟)와 각진 선화, 절제된 2~3색 제한 팔레트의 누아르 그래픽 2D 애니메이션.",
        "render_style_lock_en": "Stark graphic noir 2D animation with angular heavy ink-spot blacks, sharp hatched shadows, hard geometric silhouettes, and a restrained duotone palette with one accent color.",
        "linework_rule": "angular heavy black brush outlines with dramatic solid-black shadow masses",
        "color_chart": {
            "skin": "stark pale or mid-grey planes carved by hard black shadows",
            "hair": "solid ink silhouette with razor accent highlight",
            "outfit": "crisp monochrome coats with minimal fold hatching",
            "shadow_tint": "solid ink black with cold slate edge",
        },
        "timing_default": "on_twos_stark",
        "lip_flap_rule": "restrained 3-shape mouth flaps held cleanly in silhouette; no 3D lip morphing",
        "impact_frame_policy": "allow high-contrast inverted ink flash on dramatic reveal",
        "negative_locks": ["live-action footage", "pastel gradients", "3D CGI shading", "subsurface scattering"],
    },
    "korean_webtoon_digital": {
        "label": "한국 디지털 웹툰 2D 애니",
        "coloring_mode": "digital_webtoon_cel",
        "render_style_lock_ko": "깔끔한 디지털 펜선과 선명한 그라데이션 셀 채색, 현대적인 표정 연출의 한국 웹툰풍 2D 애니메이션.",
        "render_style_lock_en": "Polished Korean digital webtoon-style 2D animation with crisp clean pen linework, smooth airbrushed cel shading, modern stylized proportions, and sharp rim lighting.",
        "linework_rule": "clean tapered digital ink lines colored slightly darker than fill",
        "color_chart": {
            "skin": "smooth bright skin base with soft airbrushed blush and crisp chin shadow",
            "hair": "layered glossy digital hair ribbon highlights",
            "outfit": "clean contemporary fashion color blocks with crisp fold shading",
            "shadow_tint": "cool plum-blue soft multiply shadow",
        },
        "timing_default": "on_twos_clean",
        "lip_flap_rule": "clean 3-shape webtoon mouth flaps on twos; no 3D lip morphing",
        "impact_frame_policy": "subtle diagonal speed lines on emotional or comedic snaps",
        "negative_locks": ["live-action footage", "3D CGI shading", "fine film grain", "realistic skin pores"],
    },
    "manga_screentone": {
        "label": "흑백 만화 스크린톤 2D 애니",
        "coloring_mode": "monochrome_screentone",
        "render_style_lock_ko": "흑백 G펜 선화와 규칙적인 하프톤 스크린톤, 종이 질감이 살아 있는 만화 2D 애니메이션.",
        "render_style_lock_en": "Monochrome manga-style 2D animation with crisp G-pen black ink lines, authentic halftone screentone shadow patterns, dramatic focus lines, and subtle off-white paper grain.",
        "linework_rule": "sharp high-contrast black G-pen ink with expressive cross-hatching",
        "color_chart": {
            "skin": "clean off-white paper base with light stipple screentone shadow",
            "hair": "solid black beta fills with carved white sheen streaks",
            "outfit": "distinct halftone screentone density bands",
            "shadow_tint": "dense dot screentone or solid black ink",
        },
        "timing_default": "on_threes_panel",
        "lip_flap_rule": "crisp monochrome 3-shape mouth flaps on threes; no 3D lip morphing",
        "impact_frame_policy": "classic radial focus lines and inverted ink flash on punchlines",
        "negative_locks": ["full color photorealism", "live-action footage", "3D CGI shading"],
    },
    "claymation_look": {
        "label": "클레이 스톱모션풍 2D/스톱모션",
        "coloring_mode": "tactile_stopmotion",
        "render_style_lock_ko": "지문 흔적이 은은한 매트 점토 질감과 미니어처 세트 조명, 12fps 스톱모션 호흡의 클레이 애니메이션.",
        "render_style_lock_en": "Tactile handcrafted clay stop-motion animation look with matte polymer clay texture, subtle thumbprint imperfections, cozy miniature set lighting, and deliberate 12fps stepped timing.",
        "linework_rule": "lineless handcrafted sculpted clay silhouettes",
        "color_chart": {
            "skin": "matte warm polymer clay tone with gentle sculpted bounce",
            "hair": "chunky rolled clay strands with soft rounded creases",
            "outfit": "tactile matte felt and sculpted clay trim",
            "shadow_tint": "soft warm miniature studio falloff",
        },
        "timing_default": "stopmotion_12fps",
        "lip_flap_rule": "distinct replacement clay mouth shapes swapped on twos (12fps)",
        "impact_frame_policy": "brief squash-and-stretch hold frames on bounces",
        "negative_locks": ["live-action human skin", "glossy plastic 3D CGI", "smooth 60fps interpolation"],
    },
    "paper_cut_look": {
        "label": "페이퍼 컷아웃 스톱모션풍",
        "coloring_mode": "layered_cutout",
        "render_style_lock_ko": "겹쳐 올린 색지 레이어와 얕은 종이 그림자, 섬유질 질감의 페이퍼 컷아웃 2D 애니메이션.",
        "render_style_lock_en": "Layered paper-cutout 2D animation with textured matte construction paper shapes, crisp cut edges, shallow cast drop shadows between parallax planes, and charming stepped 12fps movement.",
        "linework_rule": "lineless die-cut paper edges with fine fiber rim",
        "color_chart": {
            "skin": "warm matte cardstock tone",
            "hair": "layered overlapping paper shapes with crisp edge shadow",
            "outfit": "patterned kraft and matte origami paper blocks",
            "shadow_tint": "soft multi-plane ambient paper drop shadow",
        },
        "timing_default": "stopmotion_12fps",
        "lip_flap_rule": "simple paper-swap 3-shape mouth flaps on twos (12fps)",
        "impact_frame_policy": "none (use crisp layer pop scale)",
        "negative_locks": ["live-action footage", "3D CGI subsurface scattering", "smooth motion blur"],
    },
    "pixel_art": {
        "label": "레트로 픽셀아트 2D 애니",
        "coloring_mode": "indexed_pixel",
        "render_style_lock_ko": "선명한 최근접 보간 픽셀 그리드와 제한된 인덱스 팔레트, 스텝드 스프라이트 모션의 픽셀아트 2D 애니메이션.",
        "render_style_lock_en": "Crisp retro 2D pixel art animation with nearest-neighbor sharp pixel grid, cohesive limited indexed palette, clean pixel dithering, and snappy stepped 8-to-12fps sprite animation.",
        "linework_rule": "selective dark-tinted 1px pixel outlines (no anti-aliasing)",
        "color_chart": {
            "skin": "2-to-3 indexed warm tones with clean pixel ramp",
            "hair": "chunky pixel clusters with crisp 1px shine",
            "outfit": "bold readable 16-bit indexed sprite colors",
            "shadow_tint": "hue-shifted cool indexed shadow ramp",
        },
        "timing_default": "stepped_8_12fps",
        "lip_flap_rule": "1-to-2px crisp 2-3 state sprite mouth cycle; no smooth interpolation",
        "impact_frame_policy": "1-frame white hit-flash sprite tint on strikes",
        "negative_locks": ["blurry anti-aliasing", "live-action footage", "3D CGI shading", "film grain"],
    },
    "painted_25d": {
        "label": "회화적 2.5D 일러스트 애니",
        "coloring_mode": "painterly_25d",
        "render_style_lock_ko": "유화·과슈 붓결이 살아 있는 일러스트 레이어와 깊은 패럴랙스 공간감을 결합한 2.5D 회화 애니메이션.",
        "render_style_lock_en": "Painterly 2.5D illustrated animation featuring rich expressive brushwork, matte canvas textures, layered multi-plane parallax depth, and theatrical chiaroscuro lighting.",
        "linework_rule": "painterly broken ink strokes blending naturally into color planes",
        "color_chart": {
            "skin": "layered brushed skin tones with warm-cool temperature shifts",
            "hair": "sweeping painterly brush masses with matte highlights",
            "outfit": "rich textured gouache fabric planes",
            "shadow_tint": "deep chromatic umber-teal painted shadows",
        },
        "timing_default": "on_twos_fluid",
        "lip_flap_rule": "subtle painterly 3-shape mouth flaps on twos; no 3D lip morphing",
        "impact_frame_policy": "brief bold brushstroke smear frame on peak swings",
        "negative_locks": ["live-action footage", "glossy 3D plastic CGI", "realistic pores"],
    },
    "classic_2d_feature": {
        "label": "클래식 극장판 2D 셀 애니",
        "coloring_mode": "theatrical_cel",
        "render_style_lock_ko": "정교한 수작업 잉크 윤곽선과 자연스러운 2단 셀 음영, 풍부한 아날로그 배경 아트의 극장판 2D 애니메이션.",
        "render_style_lock_en": "Classic theatrical 2D hand-drawn cel animation with crisp expressive ink outlines, balanced two-tone cel shading, fluid key-pose character acting, and richly painted matte backgrounds.",
        "linework_rule": "clean expressive tapered ink linework consistent across character scale",
        "color_chart": {
            "skin": "natural warm cel base with crisp shadow shape",
            "hair": "clean sweeping hair shapes with restrained highlight arc",
            "outfit": "cohesive theatrical cel palette with clear silhouette contrast",
            "shadow_tint": "cool harmonious shadow tint matched to scene light",
        },
        "timing_default": "on_twos_classic",
        "lip_flap_rule": "clean 3-shape mouth flaps timed to speech accents on twos; no 3D lip morphing",
        "impact_frame_policy": "selective smear or single-frame flash on peak motion only",
        "negative_locks": ["live-action footage", "3D CGI shading", "subsurface scattering", "fine film grain"],
    },
}

_ALIAS_TO_PRESET = {
    "ghibli": "hand_painted_pastoral",
    "지브리": "hand_painted_pastoral",
    "mappa": "shonen_action",
    "ufotable": "shonen_action",
    "유포테이블": "shonen_action",
    "kyoani": "iyashikei_soft",
    "kyoto animation": "iyashikei_soft",
    "쿄애니": "iyashikei_soft",
    "shinkai": "shojo_romance",
    "makoto shinkai": "shojo_romance",
    "신카이": "shojo_romance",
    "toei": "classic_2d_feature",
    "wit studio": "shonen_action",
    "trigger": "shonen_action",
    "disney": "classic_2d_feature",
    "디즈니": "classic_2d_feature",
    "pixar": "classic_2d_feature",
    "픽사": "classic_2d_feature",
}


def resolve_preset(anim_style: str | None) -> tuple[str, dict[str, Any]]:
    raw = (anim_style or "").strip().lower()
    if raw in ANIM2D_PRESETS:
        return raw, ANIM2D_PRESETS[raw]
    if raw in _ALIAS_TO_PRESET:
        pid = _ALIAS_TO_PRESET[raw]
        return pid, ANIM2D_PRESETS[pid]
    return DEFAULT_STYLE, ANIM2D_PRESETS[DEFAULT_STYLE]


def resolve_style_lock(anim_style: str | None, *, language: str = "ko") -> str:
    _, preset = resolve_preset(anim_style)
    return preset["render_style_lock_en"] if language.lower().startswith("en") else preset["render_style_lock_ko"]


def sanitize_brand_aliases(text: str) -> str:
    def _repl(m: re.Match[str]) -> str:
        tok = re.sub(r"\s+", " ", m.group(0).strip().lower())
        pid = _ALIAS_TO_PRESET.get(tok, DEFAULT_STYLE)
        return ANIM2D_PRESETS[pid]["label"]
    return BRAND_LEAK_RE.sub(_repl, text or "")


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _is_anim2d_project(project: Path) -> tuple[bool, str | None]:
    gpr = _read_json(project / "00_brief" / "GPR.json")
    if gpr:
        route = str(gpr.get("route") or "")
        mf = ((gpr.get("axes") or {}).get("medium_family") or {}).get("values") or []
        styles = ((gpr.get("axes") or {}).get("anim_style") or {}).get("values") or []
        if route == "R-ANIM-2D" or "anim_2d" in mf:
            return True, (str(styles[0]) if styles else None)
        return False, None
    bd = _read_json(project / "02_bible" / "ANIM2D_BIBLE.json")
    if bd and bd.get("schema") == SCHEMA_ID:
        return True, str(bd.get("anim_style") or "") or None
    return False, None


def init_bible(project: Path, *, anim_style: str | None = None, force: bool = False) -> dict[str, Any]:
    project = Path(project)
    _, detected = _is_anim2d_project(project)
    pid, preset = resolve_preset(anim_style or detected)
    bible_dir = project / "02_bible"
    bible_dir.mkdir(parents=True, exist_ok=True)
    bible_path = bible_dir / "ANIM2D_BIBLE.json"
    if bible_path.exists() and not force:
        return {"status": "exists", "path": str(bible_path), "anim_style": pid}
    doc: dict[str, Any] = {
        "schema": SCHEMA_ID,
        "route": "R-ANIM-2D",
        "anim_style": pid,
        "label": preset["label"],
        "coloring_mode": preset["coloring_mode"],
        "render_style_lock_ko": preset["render_style_lock_ko"],
        "render_style_lock_en": preset["render_style_lock_en"],
        "linework_rule": preset["linework_rule"],
        "color_chart": dict(preset["color_chart"]),
        "timing_default": preset["timing_default"],
        "lip_flap_rule": preset["lip_flap_rule"],
        "impact_frame_policy": preset["impact_frame_policy"],
        "negative_locks": list(preset["negative_locks"]),
    }
    bible_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    look_md = bible_dir / "LOOK.md"
    spec_block = (
        "## anim2d_bible\n"
        f"- anim_style: `{pid}` (`{preset['coloring_mode']}`)\n"
        f"- linework_rule: {preset['linework_rule']}\n"
        f"- timing_default: `{preset['timing_default']}`\n"
        f"- lip_flap_rule: {preset['lip_flap_rule']}\n"
    )
    if not look_md.exists():
        look_md.write_text(
            f"# LOOK — 2D 애니메이션 스타일 바이블 ({preset['label']})\n\n"
            f"## anchor\n{preset['render_style_lock_ko']}\n\n"
            f"{spec_block}",
            encoding="utf-8",
        )
    else:
        existing = look_md.read_text(encoding="utf-8")
        if "## anim2d_bible" not in existing:
            look_md.write_text(existing.rstrip() + "\n\n" + spec_block, encoding="utf-8")
    return {"status": "created", "path": str(bible_path), "look_md": str(look_md), "anim_style": pid}


def _strip_negative_context(txt: str) -> str:
    """Strip [B7] negative-lock block and negated clauses before contamination scans (DES-88)."""
    cleaned = re.sub(r"(?ms)^\s*\[B7\].*?(?=^\s*\[B\d+\]|\Z)", " ", txt)
    cleaned = re.sub(r"(?im)\b(?:no|without|avoid|exclude|excluding|never)\s+[^.;\n]+", " ", cleaned)
    cleaned = re.sub(r"[^\n.;]*(?:금지|제외|배제|없음)", " ", cleaned)
    return cleaned


def _check_panel_consistency(panels_dir: Path) -> list[dict[str, str]]:
    """ATD06: compare edge density & mean saturation across storyboard panels when Pillow is available."""
    if not panels_dir.is_dir():
        return []
    files = sorted(panels_dir.glob("*.png"))
    if len(files) < 2:
        return []
    try:
        from PIL import Image, ImageFilter, ImageStat  # noqa: PLC0415
    except ImportError:
        return []
    edges: list[float] = []
    sats: list[float] = []
    for f in files:
        try:
            with Image.open(f) as im:
                rgb = im.convert("RGB").resize((256, 256))
                ed = rgb.convert("L").filter(ImageFilter.FIND_EDGES)
                edges.append(float(ImageStat.Stat(ed).mean[0]))
                hsv = rgb.convert("HSV")
                sats.append(float(ImageStat.Stat(hsv).mean[1]))
        except OSError:
            continue
    out: list[dict[str, str]] = []
    lit_edges = [e for e in edges if e > 1.0]
    if len(lit_edges) >= 2:
        ratio = max(lit_edges) / min(lit_edges)
        if ratio > 3.5:
            out.append({
                "code": "ATD06",
                "severity": "warning",
                "message": f"panel stroke-density drift across {len(lit_edges)} lit panels (max/min edge ratio={ratio:.2f} > 3.5)",
            })
    if len(sats) >= 2:
        sat_span = max(sats) - min(sats)
        if sat_span > 95.0:
            out.append({
                "code": "ATD06",
                "severity": "warning",
                "message": f"panel mean-saturation drift across {len(sats)} panels (span={sat_span:.1f} > 95.0)",
            })
    return out


def check_project(project: Path, *, stage: str = "p2") -> dict[str, Any]:
    project = Path(project)
    is_2d, _ = _is_anim2d_project(project)
    if not is_2d:
        return {"status": "not_applicable", "route": None, "stage": stage, "findings": []}

    findings: list[dict[str, str]] = []

    def add(code: str, severity: str, message: str) -> None:
        findings.append({"code": code, "severity": severity, "message": message})

    bd_path = project / "02_bible" / "ANIM2D_BIBLE.json"
    bd = _read_json(bd_path)
    if not bd or bd.get("schema") != SCHEMA_ID:
        add("ATD01", "error", "02_bible/ANIM2D_BIBLE.json missing or invalid schema (run anim2d_bible.py init)")
    else:
        txt = json.dumps({
            "ko": bd.get("render_style_lock_ko", ""),
            "en": bd.get("render_style_lock_en", ""),
            "line": bd.get("linework_rule", ""),
            "color_chart": bd.get("color_chart", {}),
            "lip_flap_rule": bd.get("lip_flap_rule", ""),
            "impact_frame_policy": bd.get("impact_frame_policy", ""),
        }, ensure_ascii=False)
        m = BRAND_LEAK_RE.search(txt)
        if m:
            add("ATD02", "error", f"studio/artist IP brand name leaked in ANIM2D_BIBLE.json: {m.group(0)!r}")

        chart = bd.get("color_chart") if isinstance(bd.get("color_chart"), dict) else {}
        missing_chart = [k for k in ("skin", "hair", "outfit", "shadow_tint") if not str(chart.get(k) or "").strip()]
        if not str(bd.get("linework_rule") or "").strip() or missing_chart:
            add("ATD03", "error", f"ANIM2D_BIBLE.json missing linework_rule or color_chart keys: {missing_chart}")

        if not str(bd.get("timing_default") or "").strip() or not str(bd.get("lip_flap_rule") or "").strip():
            add("ATD04", "error", "ANIM2D_BIBLE.json missing timing_default or lip_flap_rule")

    prompt_dir = project / "06_prompt"
    if stage in ("board", "p6") and prompt_dir.is_dir():
        for pf in sorted((*prompt_dir.glob("VPR-*.md"), *prompt_dir.glob("*.compiled.txt"))):
            txt = pf.read_text(encoding="utf-8", errors="ignore")
            m_c = CONTAM_RE.search(_strip_negative_context(txt))
            if m_c:
                add("ATD05", "error", f"{pf.name}: live-action/3D CGI contamination detected ({m_c.group(0)!r})")
            m_b = BRAND_LEAK_RE.search(txt)
            if m_b:
                add("ATD02", "warning", f"{pf.name}: studio/artist IP name detected ({m_b.group(0)!r})")
    previs_dir = project / "04_board" / "previs"
    if stage in ("board", "p6") and previs_dir.is_dir():
        for vp in sorted(previs_dir.glob("*/v2v_prompt.txt")):
            txt = vp.read_text(encoding="utf-8", errors="ignore")
            pos_txt = _strip_negative_context(txt)
            if "photorealistic subjects" in pos_txt.lower() or CONTAM_RE.search(pos_txt):
                add("ATD05", "error", f"{vp.relative_to(project).as_posix()}: photorealistic/live-action contamination in R-ANIM-2D previs bundle")

    if stage in ("board", "p6"):
        panel_candidates = [
            project / "05_sheet" / "panels",
            project / "05_panels",
            project / "04_board" / "panels",
        ]
        chosen_panels = next(
            (d for d in panel_candidates if d.is_dir() and len(list(d.glob("*.png"))) >= 2),
            project / "05_sheet" / "panels",
        )
        findings.extend(_check_panel_consistency(chosen_panels))

    has_error = any(f["severity"] == "error" for f in findings)
    return {
        "status": "fail" if has_error else ("warn" if findings else "pass"),
        "route": "R-ANIM-2D",
        "stage": stage,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_pre = sub.add_parser("presets", help="List the 13 canonical brand-free 2D animation presets")
    p_pre.add_argument("--json", action="store_true")

    p_init = sub.add_parser("init", help="Create 02_bible/ANIM2D_BIBLE.json and LOOK.md section")
    p_init.add_argument("--project", type=Path, required=True)
    p_init.add_argument("--anim-style")
    p_init.add_argument("--force", action="store_true")
    p_init.add_argument("--json", action="store_true")

    p_chk = sub.add_parser("check", help="Run ATD01-ATD06 checks for R-ANIM-2D")
    p_chk.add_argument("--project", type=Path, required=True)
    p_chk.add_argument("--stage", choices=("p2", "p3", "board", "p6"), default="p2")
    p_chk.add_argument("--strict", action="store_true")
    p_chk.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "presets":
        if args.json:
            print(json.dumps(ANIM2D_PRESETS, ensure_ascii=False, indent=2))
        else:
            for k, v in ANIM2D_PRESETS.items():
                print(f"{k:24s} {v['coloring_mode']:22s} {v['timing_default']:18s} {v['label']}")
        return 0
    if args.cmd == "init":
        res = init_bible(args.project, anim_style=args.anim_style, force=args.force)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "check":
        res = check_project(args.project, stage=args.stage)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            for f in res["findings"]:
                print(f"{f['severity']} {f['code']} {f['message']}")
            if not res["findings"]:
                print(f"OK ({res['status']})")
        if res["status"] == "fail":
            return 1
        if args.strict and res["findings"]:
            return 1
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
