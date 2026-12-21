#!/usr/bin/env python3
"""R-ANIM-3D lookdev presets, bible initializer, and gate checker (DES-27, DES-81).

Commands:
  presets [--json]
  init --project <ROOT> [--anim-style <id>] [--force] [--json]
  check --project <ROOT> [--stage p2|p3|board|p6] [--strict] [--json]

Lint codes (registered in references/lint-code-registry.csv):
  LKD01  missing or invalid 02_bible/LOOKDEV.json schema
  LKD02  brand/studio IP name leaked in lookdev or compiled prompt
  LKD03  missing key/fill/rim three-point lighting rig specification
  LKD04  missing material rules (skin/hair/cloth/environment)
  LKD05  live-action contamination ("live-action", "film grain", "realistic skin") in R-ANIM-3D [B1]
  LKD06  previs_v2v prompt for R-ANIM-3D missing 3D animation stand-in guard (uses photoreal guard)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_ID = "anim3d-lookdev/1"
DEFAULT_STYLE = "stylized_family_3d"

BRAND_LEAK_RE = re.compile(
    r"\b(?:pixar|disney|dreamworks|ghibli|arcane|fortnite|unreal\s+engine\s+5)\b"
    r"|\billumination\s+(?:entertainment|studios?)\b"
    r"|(?<!global\s)(?<!ambient\s)(?<!rim\s)(?<!indirect\s)(?<!backlit\s)(?<!soft\s)(?<!warm\s)(?<!cool\s)(?<!natural\s)(?<!bounce\s)(?<!key\s)(?<!fill\s)\billumination\b(?=\s+(?:style|look|movie|film|animation|cartoon|character))"
    r"|픽사|디즈니|드림웍스|일루미네이션|지브리",
    re.I,
)
LIVE_ACTION_CONTAM_RE = re.compile(
    r"\b(?:live[-\s]?action|fine\s+film\s+grain|realistic\s+skin\s+texture|photorealistic\s+subjects)\b"
    r"|실사\s*질감|가는\s*필름\s*그레인",
    re.I,
)


def _strip_negative_context(txt: str) -> str:
    """Strip [B7] negative-lock block and negated clauses before contamination scans (DES-88)."""
    cleaned = re.sub(r"(?ms)^\s*\[B7\].*?(?=^\s*\[B\d+\]|\Z)", " ", txt)
    cleaned = re.sub(r"(?im)\b(?:no|without|avoid|exclude|excluding|never)\s+[^.;\n]+", " ", cleaned)
    cleaned = re.sub(r"[^\n.;]*(?:금지|제외|배제|없음)", " ", cleaned)
    return cleaned

ANIM3D_PRESETS: dict[str, dict[str, Any]] = {
    "stylized_family_3d": {
        "label": "스타일라이즈 가족 3D CGI",
        "shader_mode": "stylized_pbr",
        "render_style_lock_ko": "부드러운 피하산란(SSS) 피부와 둥근 실루엣, 큰 표정 눈, 따뜻한 키라이트와 차가운 림라이트의 스타일라이즈 3D CGI 애니메이션.",
        "render_style_lock_en": "Stylized 3D CGI animation with rounded silhouettes, expressive large eyes, soft subsurface scattering, stylized PBR shading, warm key light and cool rim separation.",
        "materials": {
            "skin": "soft subsurface scattering matte-satin skin shader with subtle warm blush",
            "hair": "clumped stylized strand cards with soft anisotropic specular highlight",
            "cloth": "tactile woven fabric micro-bump with soft roughness variation",
            "environment": "clean beveled stylized geometry with soft global illumination",
        },
        "three_point_rig": {
            "key": "warm soft key 45deg screen-left, 3:1 contrast",
            "fill": "gentle cool ambient bounce fill preserving shadow readability",
            "rim": "crisp cyan-amber silhouette rim light separating hair and shoulders",
        },
        "palette_rule": "warm skin and key tones against muted cool backgrounds",
        "negative_locks": ["live-action footage", "film grain", "realistic human pores", "flat 2D cel lines"],
    },
    "cel_shaded_3d": {
        "label": "셀룩 툰 셰이딩 3D",
        "shader_mode": "toon_cel",
        "render_style_lock_ko": "2~3단 스텝 음영과 선명한 잉크 윤곽선, 절제된 플랫 색면의 툰 셰이딩 3D 애니메이션.",
        "render_style_lock_en": "Cel-shaded 3D animation with crisp ink outlines, 2-to-3-step quantized shadow bands, and clean flat-to-gradient stylized color masses.",
        "materials": {
            "skin": "stepped toon ramp skin shader with soft blush decal and clean outline",
            "hair": "sharp geometric hair ribbons with stylized stepped highlight band",
            "cloth": "bold color-block toon shading with crisp crease lines",
            "environment": "graphic 3D geometry with painted gradient light maps",
        },
        "three_point_rig": {
            "key": "directional hard-step key light defining clear shadow shape",
            "fill": "tinted ambient fill keeping shadow hues saturated, never muddy grey",
            "rim": "thin razor rim highlight separating silhouette from background",
        },
        "palette_rule": "high-clarity graphic palette with hue-shifted cool shadows",
        "negative_locks": ["photorealistic skin", "noisy micro-bump", "live-action camera grain"],
    },
    "anthropomorphic_3d": {
        "label": "의인화 동물 3D CGI",
        "shader_mode": "stylized_pbr_fur",
        "render_style_lock_ko": "세밀한 털 그루밍과 촉각적 패브릭 질감, 자연스러운 신체 비례의 의인화 3D 캐릭터 애니메이션.",
        "render_style_lock_en": "Anthropomorphic 3D character animation featuring soft groomed fur shaders, tactile miniature tailoring, expressive animal facial rigs, and coherent physical PBR lighting.",
        "materials": {
            "skin": "matte nose leather and soft subsurface ear rims",
            "hair": "layered groomed fur clumps responding naturally to rim light",
            "cloth": "woven natural cotton, denim, and wool tailoring scaled to character",
            "environment": "warm tactile lived-in 3D sets with soft bounce lighting",
        },
        "three_point_rig": {
            "key": "soft broad key light sculpting muzzle and eye catchlights",
            "fill": "warm bounced fill preserving fur shadow texture",
            "rim": "strong backlight grazing fur silhouette and whiskers",
        },
        "palette_rule": "naturalistic fur tones paired with distinct wardrobe color coding",
        "negative_locks": ["live-action animal photography", "plastic bald fur", "film grain"],
    },
    "painterly_3d": {
        "label": "회화적 브러시 3D",
        "shader_mode": "painterly_hybrid",
        "render_style_lock_ko": "손맛이 살아 있는 붓터치 텍스처와 매트 하이라이트, 부드러운 대기 원근감의 회화적 3D 애니메이션.",
        "render_style_lock_en": "Painterly 3D animation combining sculpted 3D forms with visible hand-painted brushstroke textures, soft matte speculars, and atmospheric depth.",
        "materials": {
            "skin": "hand-painted gouache-like skin texture with soft edge blending",
            "hair": "sculpted brush-stroke hair planes without glossy CGI sheen",
            "cloth": "matte canvas-textured fabric with painted fold accents",
            "environment": "layered painterly 3D backdrops with soft atmospheric haze",
        },
        "three_point_rig": {
            "key": "soft theatrical directional key carving bold chiaroscuro planes",
            "fill": "chromatic cool/warm fill echoing painted shadows",
            "rim": "painterly edge highlight along cheekbones and shoulders",
        },
        "palette_rule": "curated pigment harmony with restrained specular highlights",
        "negative_locks": ["glossy plastic CGI", "live-action footage", "photorealistic skin pores"],
    },
    "glossy_cgi_xianxia": {
        "label": "고광택 동양 판타지 3D CGI",
        "shader_mode": "glossy_pbr_vfx",
        "render_style_lock_ko": "매끈한 도자기 피부와 흐르는 비단 의복, 반투명 옥·기운 발광 효과를 갖춘 고광택 동양 판타지 3D CGI 애니메이션.",
        "render_style_lock_en": "High-gloss eastern fantasy 3D CGI animation with porcelain stylized skin, flowing multi-layer silk physics, translucent jade materials, and crisp volumetric energy VFX.",
        "materials": {
            "skin": "smooth porcelain stylized subsurface skin shader with crisp eye gloss",
            "hair": "silky flowing strand simulation with crisp specular ribbon highlights",
            "cloth": "translucent embroidered silk, gauze layers, and brushed metallic trim",
            "environment": "monumental misty 3D architecture with jade and volumetric light shafts",
        },
        "three_point_rig": {
            "key": "sculpted cool-white or golden softbox key accenting facial planes",
            "fill": "low atmospheric mist fill supporting luminous VFX separation",
            "rim": "crisp backlit halo illuminating hair and silk edges",
        },
        "palette_rule": "jade, pearl, obsidian, and selective gold/cyan emissive accents",
        "negative_locks": ["live-action film grain", "low-poly faceted mesh", "flat 2D outlines"],
    },
    "noir_3d": {
        "label": "누아르 로우키 3D",
        "shader_mode": "lowkey_pbr",
        "render_style_lock_ko": "강한 명암 대비와 깊은 차가운 그림자, 젖은 표면 반사와 절제된 포인트 조명의 누아르 3D 애니메이션.",
        "render_style_lock_en": "Noir low-key 3D animation with dramatic hard shadows, wet reflective stylized surfaces, crisp volumetric haze, and restrained amber-cyan practical lighting.",
        "materials": {
            "skin": "sculpted stylized matte-damp skin shader catching razor key highlights",
            "hair": "sharp dark silhouettes defined primarily by rim light",
            "cloth": "heavy wool, leather, and rain-slick trench fabric shaders",
            "environment": "moody angular 3D urban sets with wet asphalt specular reflections",
        },
        "three_point_rig": {
            "key": "hard directional Venetian or street-lamp key, high 6:1 contrast",
            "fill": "deep slate-blue fill keeping silhouette contours barely legible",
            "rim": "cold sodium-or-cyan edge light carving characters out of darkness",
        },
        "palette_rule": "desaturated charcoal and slate blues with isolated warm practical pools",
        "negative_locks": ["bright flat sitcom lighting", "pastel candy colors", "live-action pores"],
    },
    "ps1_lowpoly_3d": {
        "label": "레트로 로우폴리 3D",
        "shader_mode": "retro_lowpoly",
        "render_style_lock_ko": "각진 로우폴리 메시와 픽셀 감성 텍스처, 단순한 버텍스 조명의 레트로 3D 애니메이션.",
        "render_style_lock_en": "Retro low-poly 3D animation with crisp faceted geometry, nearest-neighbor low-resolution painted textures, simple vertex lighting, and subtle atmospheric fog.",
        "materials": {
            "skin": "low-res painted pixelated face texture on angular low-poly head",
            "hair": "chunky faceted hair silhouettes with baked shading",
            "cloth": "flat vertex-colored low-poly garments with sharp seams",
            "environment": "minimalist modular low-poly architecture with distance fog",
        },
        "three_point_rig": {
            "key": "single clear directional sun/lamp vertex key",
            "fill": "uniform low ambient tint matching fog horizon color",
            "rim": "subtle flat backlight separating dark silhouettes from fog",
        },
        "palette_rule": "limited retro color palette with gentle depth fog",
        "negative_locks": ["subsurface scattering", "8K PBR photorealism", "ray-traced pores"],
    },
}

_ALIAS_TO_PRESET = {
    "pixar": "stylized_family_3d",
    "픽사": "stylized_family_3d",
    "disney": "stylized_family_3d",
    "디즈니": "stylized_family_3d",
    "dreamworks": "stylized_family_3d",
    "드림웍스": "stylized_family_3d",
    "illumination": "stylized_family_3d",
    "일루미네이션": "stylized_family_3d",
    "arcane": "painterly_3d",
    "ghibli": "painterly_3d",
    "지브리": "painterly_3d",
    "fortnite": "cel_shaded_3d",
    "unreal engine 5": "glossy_cgi_xianxia",
}


def resolve_preset(anim_style: str | None) -> tuple[str, dict[str, Any]]:
    raw = (anim_style or "").strip().lower()
    if raw in ANIM3D_PRESETS:
        return raw, ANIM3D_PRESETS[raw]
    if raw in _ALIAS_TO_PRESET:
        pid = _ALIAS_TO_PRESET[raw]
        return pid, ANIM3D_PRESETS[pid]
    return DEFAULT_STYLE, ANIM3D_PRESETS[DEFAULT_STYLE]


def resolve_style_lock(anim_style: str | None, *, language: str = "ko") -> str:
    _, preset = resolve_preset(anim_style)
    return preset["render_style_lock_en"] if language.lower().startswith("en") else preset["render_style_lock_ko"]


def sanitize_brand_aliases(text: str) -> str:
    """Replace leaked studio/IP names with brand-free descriptive preset phrasing."""
    def _repl(m: re.Match[str]) -> str:
        tok = re.sub(r"\s+", " ", m.group(0).strip().lower())
        pid = _ALIAS_TO_PRESET.get(tok, DEFAULT_STYLE)
        return ANIM3D_PRESETS[pid]["label"]
    return BRAND_LEAK_RE.sub(_repl, text or "")


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _is_anim3d_project(project: Path) -> tuple[bool, str | None]:
    gpr = _read_json(project / "00_brief" / "GPR.json")
    if gpr:
        route = str(gpr.get("route") or "")
        mf = ((gpr.get("axes") or {}).get("medium_family") or {}).get("values") or []
        styles = ((gpr.get("axes") or {}).get("anim_style") or {}).get("values") or []
        if route == "R-ANIM-3D" or "anim_3d" in mf:
            return True, (str(styles[0]) if styles else None)
        return False, None
    ld = _read_json(project / "02_bible" / "LOOKDEV.json")
    if ld and ld.get("schema") == SCHEMA_ID:
        return True, str(ld.get("anim_style") or "") or None
    return False, None


def init_lookdev(project: Path, *, anim_style: str | None = None, force: bool = False) -> dict[str, Any]:
    project = Path(project)
    _, detected = _is_anim3d_project(project)
    pid, preset = resolve_preset(anim_style or detected)
    bible_dir = project / "02_bible"
    bible_dir.mkdir(parents=True, exist_ok=True)
    lookdev_path = bible_dir / "LOOKDEV.json"
    if lookdev_path.exists() and not force:
        return {"status": "exists", "path": str(lookdev_path), "anim_style": pid}
    doc: dict[str, Any] = {
        "schema": SCHEMA_ID,
        "route": "R-ANIM-3D",
        "anim_style": pid,
        "label": preset["label"],
        "shader_mode": preset["shader_mode"],
        "render_style_lock_ko": preset["render_style_lock_ko"],
        "render_style_lock_en": preset["render_style_lock_en"],
        "materials": dict(preset["materials"]),
        "three_point_rig": dict(preset["three_point_rig"]),
        "palette_rule": preset["palette_rule"],
        "negative_locks": list(preset["negative_locks"]),
    }
    lookdev_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    look_md = bible_dir / "LOOK.md"
    rig_block = (
        "## lookdev_rig\n"
        f"- anim_style: `{pid}` (`{preset['shader_mode']}`)\n"
        f"- key: {preset['three_point_rig']['key']}\n"
        f"- fill: {preset['three_point_rig']['fill']}\n"
        f"- rim: {preset['three_point_rig']['rim']}\n"
        f"- palette_rule: {preset['palette_rule']}\n"
    )
    if not look_md.exists():
        look_md.write_text(
            f"# LOOK — 3D 룩데브 바이블 ({preset['label']})\n\n"
            f"## anchor\n{preset['render_style_lock_ko']}\n\n"
            f"{rig_block}",
            encoding="utf-8",
        )
    else:
        existing = look_md.read_text(encoding="utf-8")
        if "## lookdev_rig" not in existing:
            look_md.write_text(existing.rstrip() + "\n\n" + rig_block, encoding="utf-8")
    return {"status": "created", "path": str(lookdev_path), "look_md": str(look_md), "anim_style": pid}


def check_project(project: Path, *, stage: str = "p2") -> dict[str, Any]:
    project = Path(project)
    is_3d, _ = _is_anim3d_project(project)
    if not is_3d:
        return {"status": "not_applicable", "route": None, "stage": stage, "findings": []}

    findings: list[dict[str, str]] = []

    def add(code: str, severity: str, message: str) -> None:
        findings.append({"code": code, "severity": severity, "message": message})

    ld_path = project / "02_bible" / "LOOKDEV.json"
    ld = _read_json(ld_path)
    if not ld or ld.get("schema") != SCHEMA_ID:
        add("LKD01", "error", "02_bible/LOOKDEV.json missing or invalid schema (run anim3d_lookdev.py init)")
    else:
        # LKD02: Brand/studio IP leak check in lookdev
        ld_text = json.dumps({
            "ko": ld.get("render_style_lock_ko", ""),
            "en": ld.get("render_style_lock_en", ""),
            "palette": ld.get("palette_rule", ""),
            "materials": ld.get("materials", {}),
            "three_point_rig": ld.get("three_point_rig", {}),
        }, ensure_ascii=False)
        m = BRAND_LEAK_RE.search(ld_text)
        if m:
            add("LKD02", "error", f"studio/IP brand name leaked in LOOKDEV.json: {m.group(0)!r}")

        # LKD03: 3-point lighting rig check
        rig = ld.get("three_point_rig") if isinstance(ld.get("three_point_rig"), dict) else {}
        missing_rig = [k for k in ("key", "fill", "rim") if not str(rig.get(k) or "").strip()]
        if missing_rig:
            add("LKD03", "error", f"LOOKDEV.json three_point_rig missing: {', '.join(missing_rig)}")

        # LKD04: Material rules check
        mats = ld.get("materials") if isinstance(ld.get("materials"), dict) else {}
        missing_mats = [k for k in ("skin", "hair", "cloth", "environment") if not str(mats.get(k) or "").strip()]
        if missing_mats:
            add("LKD04", "error", f"LOOKDEV.json materials missing: {', '.join(missing_mats)}")

    # LKD05: Live-action contamination check in assembled VPR & compiled prompts
    prompt_dir = project / "06_prompt"
    if stage in ("board", "p6") and prompt_dir.is_dir():
        for pf in sorted((*prompt_dir.glob("VPR-*.md"), *prompt_dir.glob("*.compiled.txt"))):
            txt = pf.read_text(encoding="utf-8", errors="ignore")
            m_la = LIVE_ACTION_CONTAM_RE.search(_strip_negative_context(txt))
            if m_la:
                add("LKD05", "error", f"{pf.name}: live-action contamination detected ({m_la.group(0)!r})")
            m_br = BRAND_LEAK_RE.search(txt)
            if m_br:
                add("LKD02", "warning", f"{pf.name}: studio/IP brand name detected ({m_br.group(0)!r})")

    # LKD06: previs_v2v bundle prompt must not use photorealistic stand-in guard in R-ANIM-3D
    previs_dir = project / "04_board" / "previs"
    if stage in ("board", "p6") and previs_dir.is_dir():
        for vp in sorted(previs_dir.glob("*/v2v_prompt.txt")):
            txt = vp.read_text(encoding="utf-8", errors="ignore")
            if "photorealistic subjects" in _strip_negative_context(txt).lower():
                add("LKD06", "error", f"{vp.relative_to(project).as_posix()}: photorealistic stand-in guard used in R-ANIM-3D bundle")

    has_error = any(f["severity"] == "error" for f in findings)
    return {
        "status": "fail" if has_error else ("warn" if findings else "pass"),
        "route": "R-ANIM-3D",
        "stage": stage,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_pre = sub.add_parser("presets", help="List the 7 canonical brand-free 3D render style presets")
    p_pre.add_argument("--json", action="store_true")

    p_init = sub.add_parser("init", help="Create 02_bible/LOOKDEV.json and LOOK.md lookdev rig")
    p_init.add_argument("--project", type=Path, required=True)
    p_init.add_argument("--anim-style")
    p_init.add_argument("--force", action="store_true")
    p_init.add_argument("--json", action="store_true")

    p_chk = sub.add_parser("check", help="Run LKD01-LKD06 lookdev checks for R-ANIM-3D")
    p_chk.add_argument("--project", type=Path, required=True)
    p_chk.add_argument("--stage", choices=("p2", "p3", "board", "p6"), default="p2")
    p_chk.add_argument("--strict", action="store_true")
    p_chk.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "presets":
        if args.json:
            print(json.dumps(ANIM3D_PRESETS, ensure_ascii=False, indent=2))
        else:
            for k, v in ANIM3D_PRESETS.items():
                print(f"{k:22s} {v['shader_mode']:18s} {v['label']}")
        return 0
    if args.cmd == "init":
        res = init_lookdev(args.project, anim_style=args.anim_style, force=args.force)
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
