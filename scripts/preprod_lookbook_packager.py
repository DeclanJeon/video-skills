#!/usr/bin/env python3
"""Preproduction Step 1 & Step 5: One-Click Treatment & Moodboard/Lookbook Packager (HTML / PDF / MD).

Compiles all preproduction artifacts (`BRF`, `direction-brief.json`, `SYN`, `PLT`, `SCR`,
`LOOK`, `CHR`/`LOC`/`PRP`, `VOC-*.voice-design.json`, `scene-breakdown-v1.json`,
`production-schedule-v1.json`, `04_board/index.csv`, `prompt-qa-report-v1.json`,
and reference/keyframe images) into:
  1. `01_story/TREATMENT.md`   — standardized 1-page pitch/director treatment
  2. `06_prompt/PREPROD-DECK.html` — self-contained, print-ready visual lookbook & CP-PRE review deck
  3. Optional `06_prompt/PREPROD-DECK.pdf` (when `--pdf` and Chrome/WeasyPrint is available)

Usage:
  python3 scripts/preprod_lookbook_packager.py build --project <ROOT> [--pdf] [--write] [--json]
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import mimetypes
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (REPO_ROOT / "scripts", REPO_ROOT / "video-preproduction-skills" / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore") if path.is_file() else ""


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _extract_section(md: str, heading: str) -> str:
    m = re.search(rf"^##[ \t]+{re.escape(heading)}[ \t]*\r?\n(.*?)(?=^#{{1,2}}[ \t]|\Z)", md, re.M | re.S | re.I)
    return m.group(1).strip() if m else ""


def _data_uri(path: Path) -> str:
    mime, _ = mimetypes.guess_type(path.name)
    mime = mime or "image/png"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _collect_images(root: Path) -> list[dict[str, str]]:
    imgs: list[dict[str, str]] = []
    seen: set[str] = set()
    for rel_dir, group in (
        ("02_bible/refs", "Reference Sheet"),
        ("05_sheet/REF", "Reference Sheet"),
        ("05_sheet/IMG", "Storyboard / Keyframe"),
        ("05_sheet/panels", "Storyboard Panel"),
        ("05_sheet/frames", "Locked Frame"),
    ):
        d = root / rel_dir
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if not p.is_file() or p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
                continue
            rel = p.relative_to(root).as_posix()
            if rel in seen:
                continue
            seen.add(rel)
            imgs.append({"path": rel, "label": p.stem, "group": group, "data_uri": _data_uri(p)})
    return imgs


def _build_treatment_md(root: Path, data: dict[str, Any]) -> str:
    title = data["title"]
    brief = data["brief"]
    axes = brief.get("axes") if isinstance(brief.get("axes"), dict) else {}
    logline = data["logline"] or "(Add ## Logline in 01_story/SYN.md)"
    syn_body = data["synopsis_body"] or "(Add synopsis body in 01_story/SYN.md)"
    plt_body = data["plot_body"] or "(Add beats in 01_story/PLT.md)"
    look_txt = data["look_text"] or "Cinematic live-action photography, coherent lighting and palette."

    lines = [
        f"# Treatment — {title}",
        "",
        "## 1. Logline",
        f"> {logline}",
        "",
        "## 2. Direction Brief Summary",
        f"- **Route / Mode:** `{brief.get('route') or 'R-LIVE'}` · `preprod_mode: {brief.get('preprod_mode') or 'standard'}` · `autonomy_mode: {brief.get('autonomy_mode') or 'checkpoint_3'}`",
        f"- **Format & Aspect:** `{data['header'].get('aspect', '16:9')}` · **Runtime:** `{data['header'].get('runtime_s', '-')}s` · **Audio:** `{data['header'].get('audio_path', 'native')}` (OST/BGM excluded from video gen)",
    ]
    for k, ax in axes.items():
        if isinstance(ax, dict) and ax.get("value"):
            lines.append(f"- **{k}:** {ax['value']} *(source: {ax.get('source', '-')})*")

    lines.extend(["", "## 3. Story Treatment & Arc", syn_body, "", "### Beat Structure", plt_body, "", "## 4. Cast & Voice Casting"])
    if data["characters"]:
        for ch in data["characters"]:
            v_str = f" | Voice: {ch['voice_summary']}" if ch.get("voice_summary") else ""
            lines.append(f"- **{ch['id']} — {ch['name']}:** {ch['anchor']}{v_str}")
    else:
        lines.append("- (No CHR-*.md files found)")

    lines.extend(["", "## 5. Visual Look & Sonic Direction", look_txt, ""])
    if data["snd_text"]:
        lines.append(f"- **Sound Direction:** {data['snd_text']}")
    if data["narrative_arc"].get("present"):
        na = data["narrative_arc"]
        lines.extend([
            "",
            "## 6. Serial Engine & Binge Architecture",
            f"- **Episodes:** {na.get('episode_count')} · **Foreshadows:** {na.get('foreshadow_count')} · **Binge Score:** **{na.get('binge_score')}/100**",
        ])
    return "\n".join(lines).strip() + "\n"


def _render_html(data: dict[str, Any]) -> str:
    esc = html.escape
    cards_chr = []
    for ch in data["characters"]:
        cards_chr.append(
            f"<div class='card'><h3>{esc(ch['id'])} — {esc(ch['name'])}</h3>"
            f"<p>{esc(ch['anchor'])}</p>"
            + (f"<p class='meta'><strong>Voice:</strong> {esc(ch['voice_summary'])}</p>" if ch.get("voice_summary") else "")
            + "</div>"
        )

    img_tiles = []
    for im in data["images"]:
        img_tiles.append(
            f"<figure class='tile'><img src='{im['data_uri']}' alt='{esc(im['label'])}'/>"
            f"<figcaption><span class='badge'>{esc(im['group'])}</span> {esc(im['label'])}</figcaption></figure>"
        )

    bd_rows = []
    for sc in (data["breakdown"].get("scenes") or []):
        cp = sc.get("camera_production") or {}
        bd_rows.append(
            "<tr>"
            f"<td><strong>{esc(sc['scene_id'])}</strong><br/><span class='meta'>{esc(sc.get('heading', ''))}</span></td>"
            f"<td>{esc(', '.join(sc.get('cast') or []) or '-')}</td>"
            f"<td>{esc(', '.join(sc.get('locations') or []) or '-')}</td>"
            f"<td>{esc(', '.join(sc.get('wardrobe') or []) or '-')}</td>"
            f"<td>{esc(', '.join(sc.get('props') or []) or '-')}</td>"
            f"<td>{esc(', '.join((sc.get('vehicles_animals') or []) + (sc.get('vfx_stunts') or [])) or '-')}</td>"
            f"<td>{cp.get('cut_count', 0)} cuts / {cp.get('estimated_duration_s', 0)}s</td>"
            "</tr>"
        )

    sched_rows = []
    for w in (data["schedule"].get("waves") or []):
        detail = ", ".join(w.get("cuts") or []) if w.get("phase") == "video_generation" else "; ".join(w.get("tasks") or [])
        sched_rows.append(
            f"<tr><td><code>{esc(w['wave_id'])}</code></td><td>{esc(w['phase'])}</td>"
            f"<td>{esc(w['execution_mode'])}</td><td>{esc(detail)}</td><td>{w['estimated_minutes']} min</td></tr>"
        )

    shot_rows = []
    for r in data["board_rows"]:
        shot_rows.append(
            f"<tr><td><code>{esc(r.get('cut', ''))}</code></td>"
            f"<td>{esc(r.get('shot_size') or r.get('panel_scale') or '-')}</td>"
            f"<td>{esc(r.get('start_source') or '-')}</td>"
            f"<td>{esc(r.get('action') or r.get('note') or '-')}</td>"
            f"<td>{esc(r.get('end_state') or '-')}</td></tr>"
        )

    pqa = data["prompt_qa"]
    qa_badge = (
        f"<span class='pass'>PASS · Min {pqa.get('min_fidelity_score')}% / Avg {pqa.get('avg_fidelity_score')}%</span>"
        if pqa.get("all_passed") or pqa.get("ok")
        else (f"<span class='warn'>PENDING / {pqa.get('min_fidelity_score', 0)}% (&lt;95%)</span>" if pqa else "<span class='meta'>Not run yet</span>")
    )

    # DES-105 Axis 5: Pixar-style Scene Color Script Bar
    color_blocks: list[str] = []
    for cs in data.get("color_script_strip") or []:
        stacks_lbl = ", ".join(cs.get("recipes") or []) or "Standard"
        color_blocks.append(
            f"<div class='cs-block' style='background:linear-gradient(135deg,{esc(cs['primary_hex'])} 0%,{esc(cs['secondary_hex'])} 70%,{esc(cs['accent_hex'])} 100%)'>"
            f"<div class='cs-id'>{esc(cs['scene_id'])} · {esc(cs['time_of_day'])}</div>"
            f"<div class='cs-meta'>{esc(cs['temp_label'])} · {esc(cs['palette_formula'])}</div>"
            f"<div class='cs-tag'>{esc(stacks_lbl)}</div></div>"
        )
    color_strip_html = (
        f"<div class='cs-strip'>{''.join(color_blocks)}</div>"
        if color_blocks
        else "<p class='meta'>No scenes available for color script bar.</p>"
    )

    dood_rows_html: list[str] = []
    for dm in (data["schedule"].get("dood_matrix") or []):
        seq = " ".join(f"<code>{esc(k)}:{esc(v)}</code>" for k, v in (dm.get("waves") or {}).items() if v != "-")
        dood_rows_html.append(f"<tr><td><code>{esc(dm['asset_id'])}</code></td><td>{dm.get('work_waves', 0)}</td><td>{seq}</td></tr>")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Preproduction Deck — {esc(data['title'])}</title>
<style>
  :root {{ --bg:#0f1115; --card:#171a21; --line:#262b36; --fg:#e8ecf2; --muted:#97a1b3; --accent:#5ec2ff; --ok:#4ade80; --warn:#fbbf24; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:32px; background:var(--bg); color:var(--fg); font:14px/1.6 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; }}
  h1,h2,h3 {{ margin:0 0 10px; line-height:1.25; }}
  h1 {{ font-size:26px; letter-spacing:-0.02em; }}
  h2 {{ font-size:18px; margin-top:28px; padding-bottom:6px; border-bottom:1px solid var(--line); color:var(--accent); }}
  .sub {{ color:var(--muted); margin-bottom:20px; }}
  .logline {{ background:var(--card); border-left:4px solid var(--accent); padding:14px 18px; border-radius:6px; font-size:15px; margin:14px 0; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:14px; margin-top:12px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:8px; padding:14px; }}
  .tile {{ margin:0; background:var(--card); border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
  .tile img {{ width:100%; height:180px; object-fit:cover; display:block; background:#090b0f; }}
  .tile figcaption {{ padding:8px 10px; font-size:12px; color:var(--muted); }}
  .badge {{ display:inline-block; background:#223047; color:var(--accent); padding:2px 6px; border-radius:4px; font-size:11px; margin-right:6px; }}
  .pass {{ color:var(--ok); font-weight:700; }}
  .warn {{ color:var(--warn); font-weight:700; }}
  .meta {{ color:var(--muted); font-size:12px; }}
  table {{ width:100%; border-collapse:collapse; margin-top:10px; background:var(--card); border-radius:8px; overflow:hidden; font-size:13px; }}
  th,td {{ padding:8px 10px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }}
  th {{ background:#1d222c; color:var(--accent); font-weight:600; }}
  code {{ background:#202632; padding:1px 5px; border-radius:4px; font-size:12px; }}
  .cs-strip {{ display:flex; gap:8px; flex-wrap:wrap; margin:12px 0 18px; }}
  .cs-block {{ flex:1 1 160px; min-height:76px; border-radius:8px; padding:10px 12px; border:1px solid rgba(255,255,255,0.16); color:#fff; text-shadow:0 1px 3px rgba(0,0,0,0.75); }}
  .cs-id {{ font-weight:700; font-size:13px; }}
  .cs-meta {{ font-size:11px; opacity:0.9; }}
  .cs-tag {{ display:inline-block; margin-top:4px; font-size:10px; background:rgba(0,0,0,0.45); padding:1px 6px; border-radius:4px; }}
  @media print {{
    body {{ background:#fff; color:#111; padding:12px; }}
    .card,.tile,table,.logline {{ background:#fff; border-color:#ddd; }}
    h2 {{ color:#0a58ca; break-after:avoid; }}
    .tile,.card,tr {{ break-inside:avoid; }}
  }}
</style>
</head>
<body>
  <h1>Preproduction Lookbook &amp; Review Deck — {esc(data['title'])}</h1>
  <div class="sub">
    Mode: <code>{esc(data['preprod_mode'])}</code> ·
    Aspect: <code>{esc(str(data['header'].get('aspect', '16:9')))}</code> ·
    Runtime: <code>{esc(str(data['header'].get('runtime_s', '-')))}s</code> ·
    Prompt Fidelity QA: {qa_badge}
  </div>

  <h2>1. Treatment &amp; Logline</h2>
  <div class="logline">{esc(data['logline'] or 'No logline provided.')}</div>
  <p>{esc(data['synopsis_body'] or '')}</p>

  <h2>2. Visual Lookbook, Color Script &amp; Moodboard</h2>
  <div class="card"><p><strong>Visual Style Lock:</strong> {esc(data['look_text'] or 'Cinematic live-action film look.')}</p></div>
  <h3 style="margin-top:14px;font-size:14px;color:var(--muted);">Scene Color Script Strip (DES-105)</h3>
  {color_strip_html}
  <div class="grid">{''.join(img_tiles) or '<p class="meta">No reference or keyframe images found yet.</p>'}</div>

  <h2>3. Cast &amp; Voice Casting</h2>
  <div class="grid">{''.join(cards_chr) or '<p class="meta">No CHR-*.md definitions found.</p>'}</div>

  <h2>4. Scene Breakdown Sheet</h2>
  <table>
    <thead><tr><th>Scene</th><th>Cast</th><th>Location</th><th>Wardrobe</th><th>Props</th><th>Vehicles/Animals/VFX</th><th>Cuts</th></tr></thead>
    <tbody>{''.join(bd_rows) or '<tr><td colspan="7" class="meta">No scenes parsed.</td></tr>'}</tbody>
  </table>

  <h2>5. Production Schedule ({esc(str(data['schedule'].get('total_estimated_minutes', 0)))} min est.)</h2>
  <table>
    <thead><tr><th>Wave</th><th>Phase</th><th>Mode</th><th>Cuts / Tasks</th><th>Est. Time</th></tr></thead>
    <tbody>{''.join(sched_rows) or '<tr><td colspan="5" class="meta">No schedule waves.</td></tr>'}</tbody>
  </table>
  {f'<h3 style="margin-top:14px;font-size:14px;color:var(--muted);">DOOD — Asset Out of Waves</h3><table><thead><tr><th>Asset</th><th>Work Waves</th><th>Allocation (S/W/H/F)</th></tr></thead><tbody>{"".join(dood_rows_html)}</tbody></table>' if dood_rows_html else ''}

  <h2>6. Shot List &amp; Continuity Anchors</h2>
  <table>
    <thead><tr><th>Cut</th><th>Scale</th><th>Start Source</th><th>Action</th><th>End State</th></tr></thead>
    <tbody>{''.join(shot_rows) or '<tr><td colspan="5" class="meta">No board cuts found.</td></tr>'}</tbody>
  </table>
</body>
</html>
"""


def _try_export_pdf(html_path: Path, pdf_path: Path) -> tuple[bool, str]:
    weasy = shutil.which("weasyprint")
    if weasy:
        proc = subprocess.run([weasy, str(html_path), str(pdf_path)], capture_output=True, text=True, timeout=60, check=False)
        if proc.returncode == 0 and pdf_path.is_file():
            return True, "weasyprint"
    for chrome in ("google-chrome", "chromium", "chromium-browser"):
        exe = shutil.which(chrome)
        if exe:
            proc = subprocess.run(
                [exe, "--headless", "--disable-gpu", f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()],
                capture_output=True, text=True, timeout=60, check=False,
            )
            if proc.returncode == 0 and pdf_path.is_file():
                return True, chrome
    return False, "no_pdf_renderer_installed"


def build_lookbook_package(project: Path, *, write: bool = False, export_pdf: bool = False) -> dict[str, Any]:
    """Generate 01_story/TREATMENT.md, 06_prompt/PREPROD-DECK.html, and optional PDF."""
    root = project.resolve()
    brief = _read_json(root / "00_brief" / "direction-brief.json")
    header = _read_json(root / "04_board" / "index-header.json")
    syn = _read_text(root / "01_story" / "SYN.md")
    plt = _read_text(root / "01_story" / "PLT.md")
    look_md = _read_text(root / "02_bible" / "LOOK.md")
    snd_md = _read_text(root / "02_bible" / "SND.md")

    logline = _extract_section(syn, "Logline") or _extract_section(syn, "로그라인")
    if not logline and syn:
        non_h = [ln.strip() for ln in syn.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        logline = non_h[0] if non_h else ""

    # Auto-build breakdown & schedule in memory if not already written
    breakdown = _read_json(root / "02_bible" / "scene-breakdown-v1.json")
    if not breakdown:
        import scene_breakdown_sheet as sbs  # noqa: PLC0415

        breakdown = sbs.build_breakdown(root, write=False)
    schedule = _read_json(root / "04_board" / "production-schedule-v1.json")
    if not schedule:
        import production_schedule as ps  # noqa: PLC0415

        schedule = ps.build_schedule(root, write=False)

    import voice_design_compiler as vdc  # noqa: PLC0415
    import narrative_arc_engine as nae  # noqa: PLC0415

    voc_by_chr = vdc.load_voice_design_by_chr(root)
    characters: list[dict[str, str]] = []
    bible = root / "02_bible"
    if bible.is_dir():
        for cf in sorted(bible.glob("CHR-*.md")):
            raw = _read_text(cf)
            first = (raw.splitlines() or [cf.stem])[0].lstrip("# ").strip()
            parts = re.split(r"\s*[—–]\s*|\s+-\s+", first, maxsplit=1)
            nm = parts[-1].strip() if len(parts) > 1 else cf.stem
            anc = _extract_section(raw, "anchor_en") or _extract_section(raw, "anchor")
            v_sum = ""
            if cf.stem in voc_by_chr:
                nv = vdc.compile_for_native_video(voc_by_chr[cf.stem])
                v_sum = nv.get("anchor_en") or ""
            characters.append({"id": cf.stem, "name": nm, "anchor": anc, "voice_summary": v_sum})

    board_rows: list[dict[str, Any]] = []
    bp = root / "04_board" / "index.csv"
    if bp.is_file():
        with bp.open(newline="", encoding="utf-8-sig") as fh:
            board_rows = [r for r in csv.DictReader(fh) if (r.get("cut") or "").strip()]

    # Build Pixar-style Scene Color Script Strip from breakdown TOD + board directing_stack/counterpoint
    _tod_palette = {
        "NIGHT": ("#10192b", "#243b55", "#e09f3e", "5800K Cool Night + Amber Practical", "Complementary"),
        "DAWN": ("#2c2e4a", "#6d597a", "#f4a261", "4200K Cool Dawn -> Warm Horizon", "Analogous"),
        "DUSK": ("#2b1e34", "#9e2a2b", "#f6bd60", "3200K Golden Dusk -> Deep Violet", "Complementary"),
        "SUNSET": ("#3a1f2d", "#c8553d", "#ffd166", "2800K Warm Sunset", "Analogous"),
        "DAY": ("#4a6fa5", "#a9bcd0", "#d95d39", "5400K Daylight Neutral", "Discordant Accent"),
    }
    recipes_by_scene: dict[str, list[str]] = {}
    for r in board_rows:
        sc_id = (r.get("scene") or r["cut"].split("-")[0]).strip()
        for col in ("directing_stack", "counterpoint"):
            val = str(r.get(col) or "").strip().upper()
            if val and val not in recipes_by_scene.setdefault(sc_id, []):
                recipes_by_scene[sc_id].append(val)
    color_script_strip: list[dict[str, Any]] = []
    for sc in breakdown.get("scenes") or []:
        sid = str(sc.get("scene_id") or "")
        tod = str(sc.get("time_of_day") or "DAY").upper()
        p_hex, s_hex, a_hex, t_lbl, formula = _tod_palette.get(tod, _tod_palette["DAY"])
        color_script_strip.append({
            "scene_id": sid,
            "time_of_day": tod,
            "primary_hex": p_hex,
            "secondary_hex": s_hex,
            "accent_hex": a_hex,
            "temp_label": t_lbl,
            "palette_formula": formula,
            "recipes": recipes_by_scene.get(sid) or [],
        })

    data: dict[str, Any] = {
        "title": str(brief.get("project_id") or root.name),
        "preprod_mode": str(brief.get("preprod_mode") or header.get("preprod_mode") or "standard"),
        "brief": brief,
        "header": header,
        "logline": logline,
        "synopsis_body": syn.strip()[:1200],
        "plot_body": plt.strip()[:1500],
        "look_text": _extract_section(look_md, "anchor_en") or _extract_section(look_md, "anchor") or look_md.strip()[:400],
        "snd_text": _extract_section(snd_md, "ambience") or snd_md.strip()[:240],
        "characters": characters,
        "images": _collect_images(root),
        "breakdown": breakdown,
        "schedule": schedule,
        "board_rows": board_rows,
        "color_script_strip": color_script_strip,
        "prompt_qa": _read_json(root / "06_prompt" / "prompt-qa-report-v1.json"),
        "narrative_arc": nae.check_project(root),
    }

    treatment_md = _build_treatment_md(root, data)
    deck_html = _render_html(data)

    out: dict[str, Any] = {
        "format": "preprod-lookbook-package/1",
        "project": root.name,
        "image_count": len(data["images"]),
        "character_count": len(characters),
        "scene_count": int(breakdown.get("scene_count") or 0),
        "cut_count": len(board_rows),
        "pdf_exported": False,
    }
    if write:
        t_path = root / "01_story" / "TREATMENT.md"
        h_path = root / "06_prompt" / "PREPROD-DECK.html"
        t_path.parent.mkdir(parents=True, exist_ok=True)
        h_path.parent.mkdir(parents=True, exist_ok=True)
        t_path.write_text(treatment_md, encoding="utf-8")
        h_path.write_text(deck_html, encoding="utf-8")
        out["treatment_md"] = str(t_path)
        out["deck_html"] = str(h_path)
        if export_pdf:
            pdf_path = root / "06_prompt" / "PREPROD-DECK.pdf"
            ok_pdf, engine = _try_export_pdf(h_path, pdf_path)
            out["pdf_exported"] = ok_pdf
            out["pdf_engine"] = engine
            if ok_pdf:
                out["deck_pdf"] = str(pdf_path)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pb = sub.add_parser("build", help="Generate TREATMENT.md and PREPROD-DECK.html (+ optional PDF)")
    pb.add_argument("--project", type=Path, required=True)
    pb.add_argument("--write", action="store_true")
    pb.add_argument("--pdf", action="store_true")
    pb.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    res = build_lookbook_package(args.project, write=args.write, export_pdf=args.pdf)
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"preprod-lookbook: images={res['image_count']} scenes={res['scene_count']} cuts={res['cut_count']} pdf={res['pdf_exported']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
