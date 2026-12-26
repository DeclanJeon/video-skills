#!/usr/bin/env python3
"""Preproduction Step 3: Per-Scene Unified Script Breakdown Sheet (`scene-breakdown/1`).

Consolidates all 10 production breakdown categories per scene from `01_story/SCR*.md`,
`02_bible/*.md`, `02_bible/bible-inventory.json`, `04_board/index.csv`, and
`06_prompt/scene-direction.json`:
  1. Cast (`CHR-*`, speaking vs silent)
  2. Extras & crowd estimates
  3. Locations (`LOC-*`/`SET-*`/`ENV-*`, INT/EXT, time of day)
  4. Wardrobe (`WRD-*` + `CHR` `state_variants`)
  5. Makeup & hair changes
  6. Hero & practical props (`PRP-*` + explicit script mentions)
  7. Vehicles & animals (`VEH-*`/`ANM-*` + script keyword extraction)
  8. Sound / SFX / Ambience / Voice (`SFX-*`/`AMB-*`/`VOC-*`)
  9. VFX & action stunts (`VFX-*` + kinetic/hazard cues)
 10. Camera & production mode summary (cuts, runtime, `flf2v`, `prev_tail`, `previs_v2v`)

Outputs:
  - `02_bible/scene-breakdown-v1.json`
  - `02_bible/BREAKDOWN-SHEET.md`

Usage:
  python3 video-preproduction-skills/scripts/scene_breakdown_sheet.py build --project <ROOT> [--write] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any

_SCENE_HEAD_RE = re.compile(r"^##+\s*(S\d{2,})\b(.*)$", re.M)
_SPEAKER_META_RE = re.compile(r"^\s*meta\s*:\s*([^|\n]+)", re.M)
_ID_RE = re.compile(r"\b((?:CHR|WRD|LOC|SET|ENV|PRP|VEH|ANM|SFX|AMB|VOC|VFX|MUS)-\d{2,}[a-z]?)\b")
_PROP_LINE_RE = re.compile(r"(?:소품|props?)\s*:\s*([^\n]+)", re.I)
_EXTRAS_RE = re.compile(r"(?:군중|엑스트라|행인|궁녀들|병사들|관객|하객|학생들|시민들|crowd|extras|passersby|soldiers|guests|courtiers)", re.I)
_MAKEUP_RE = re.compile(r"(?:주근깨|상처|멍|피눈물|혈흔|분장|화장|땀|눈물|노화|백발|freckles|scar|bruise|blood|makeup|sweat|tears|disguise)", re.I)
_VEHICLE_RE = re.compile(r"(?:자동차|승용차|트럭|버스|택시|오토바이|자전거|마차|가마|배|열차|지하철|헬기|car|truck|bus|taxi|motorcycle|carriage|palanquin|boat|train|subway|vehicle)", re.I)
_ANIMAL_RE = re.compile(r"(?:고양이|강아지|개\b|말\b|까마귀|새\b|늑대|사슴|나비|벌레|cat|dog|horse|crow|bird|wolf|deer|butterfly|animal)", re.I)
_VFX_STUNT_RE = re.compile(r"(?:폭발|화염|불길|연기|안개|번개|마법|낙하|추락|충돌|타격|격투|와이어|explosion|fire|smoke|fog|lightning|magic|fall|impact|fight|stunt|wire)", re.I)
_INT_EXT_RE = re.compile(r"\b(INT/EXT|INT|EXT)\b\.?|실내|실외|야외|내부|외부", re.I)
_TOD_RE = re.compile(r"\b(DAY|NIGHT|DAWN|DUSK|SUNSET|MORNING|AFTERNOON|EVENING)\b|낮|밤|새벽|황혼|석양|오후|저녁|아침", re.I)


def _find_scr(project: Path) -> Path | None:
    for sub in ("01_story", "01_script"):
        d = project / sub
        if d.is_dir():
            cands = sorted(d.glob("SCR*.md"))
            if cands:
                return cands[0]
    return None


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _split_ids(raw: str | None) -> list[str]:
    return [x.split("@", 1)[0].strip() for x in (raw or "").split(";") if x.strip() and x.strip().lower() not in ("none", "n/a", "-")]


def _unique(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for it in items:
        s = it.strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


def _load_inventory_lookup(project: Path) -> tuple[dict[str, str], dict[str, str]]:
    id_to_name: dict[str, str] = {}
    name_to_id: dict[str, str] = {}
    inv = _read_json(project / "02_bible" / "bible-inventory.json")
    for ent in inv.get("entries") or []:
        if not isinstance(ent, dict):
            continue
        cid = str(ent.get("ref") or "").split("@", 1)[0].strip()
        nm = str(ent.get("entity") or "").strip()
        if cid and nm:
            id_to_name[cid] = nm
            name_to_id[nm] = cid
    bible = project / "02_bible"
    if bible.is_dir():
        for md in sorted(bible.glob("*.md")):
            cid = md.stem
            if not re.match(r"^(?:CHR|WRD|LOC|SET|ENV|PRP|VEH|ANM)-\d", cid):
                continue
            first = (md.read_text(encoding="utf-8", errors="ignore").splitlines() or [""])[0].lstrip("# ").strip()
            parts = re.split(r"\s*[—–]\s*|\s+-\s+", first, maxsplit=1)
            nm = parts[-1].strip() if len(parts) > 1 else cid
            id_to_name.setdefault(cid, nm)
            name_to_id.setdefault(nm.split("(")[0].strip(), cid)
    return id_to_name, name_to_id


def build_breakdown(project: Path, *, write: bool = False) -> dict[str, Any]:
    """Build a complete per-scene 10-category Script Breakdown Sheet."""
    root = project.resolve()
    id_to_name, name_to_id = _load_inventory_lookup(root)
    scr_path = _find_scr(root)
    scr_text = scr_path.read_text(encoding="utf-8", errors="ignore") if scr_path else ""

    # Group board rows by scene ID (Snn)
    board_rows_by_scene: dict[str, list[dict[str, Any]]] = {}
    all_rows: list[dict[str, Any]] = []
    board_path = root / "04_board" / "index.csv"
    if board_path.is_file():
        with board_path.open(newline="", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                if not (r.get("cut") or "").strip():
                    continue
                all_rows.append(r)
                m_s = re.search(r"\b(S\d{2,})\b", str(r.get("scene") or r.get("cut") or ""))
                sid = m_s.group(1) if m_s else "S01"
                board_rows_by_scene.setdefault(sid, []).append(r)

    # Parse scenes from SCR.md
    scr_scenes: dict[str, dict[str, str]] = {}
    headings = list(_SCENE_HEAD_RE.finditer(scr_text))
    for i, m in enumerate(headings):
        sid = m.group(1)
        start = m.end()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(scr_text)
        scr_scenes[sid] = {"heading": m.group(2).strip(" —–-:"), "body": scr_text[start:end]}

    scene_ids = list(dict.fromkeys([*scr_scenes.keys(), *board_rows_by_scene.keys()])) or ["S01"]

    # Collect state variants from CHR-*.md
    variant_keywords: dict[str, list[tuple[str, str]]] = {}
    bible_dir = root / "02_bible"
    if bible_dir.is_dir():
        for cf in sorted(bible_dir.glob("CHR-*.md")):
            txt = cf.read_text(encoding="utf-8", errors="ignore")
            m_jf = re.search(r"##[ \t]+persona-architecture.*?\n```(json|yaml|yml)\s*\n(.*?)```", txt, re.S | re.I)
            if not m_jf:
                continue
            fmt, raw_blk = m_jf.group(1).lower(), m_jf.group(2)
            try:
                if fmt == "json":
                    pdoc = json.loads(raw_blk)
                else:
                    import yaml  # noqa: PLC0415

                    pdoc = yaml.safe_load(raw_blk)
            except Exception:
                continue
            if not isinstance(pdoc, dict):
                continue
            for sv in pdoc.get("state_variants") or []:
                if isinstance(sv, dict) and (sv.get("variant_id") or sv.get("name")):
                    vid = str(sv.get("variant_id") or sv.get("name"))
                    variant_keywords.setdefault(cf.stem, []).append((vid, str(sv.get("trigger") or sv.get("visual_delta") or "")))

    scenes_out: list[dict[str, Any]] = []
    totals: dict[str, set[str]] = {
        "cast": set(), "locations": set(), "wardrobe": set(), "props": set(),
        "vehicles_animals": set(), "sfx_audio": set(), "vfx_stunts": set(),
    }

    for sid in scene_ids:
        s_meta = scr_scenes.get(sid) or {"heading": "", "body": ""}
        heading = s_meta["heading"]
        body = s_meta["body"]
        rows = board_rows_by_scene.get(sid) or []
        combined = f"{heading}\n{body}\n" + "\n".join(
            f"{r.get('action', '')} {r.get('note', '')} {r.get('sfx', '')} {r.get('vfx', '')} {r.get('props', '')}"
            for r in rows
        )

        # 1. Cast (speaking + visible)
        speaking: list[str] = []
        for sm in _SPEAKER_META_RE.finditer(body):
            sp = sm.group(1).strip()
            cid = name_to_id.get(sp, sp)
            speaking.append(f"{cid} ({id_to_name.get(cid, sp)})" if cid.startswith("CHR-") else sp)
        cast_ids: list[str] = []
        for id_hit in _ID_RE.findall(combined):
            if id_hit.startswith("CHR-"):
                cast_ids.append(id_hit)
        for r in rows:
            for c in _split_ids(r.get("characters_visible")):
                if c.startswith("CHR-"):
                    cast_ids.append(c)
        cast_list = _unique([*(f"{c} ({id_to_name.get(c, c)})" for c in cast_ids), *speaking])

        # 2. Extras
        extras = _unique(_EXTRAS_RE.findall(combined))

        # 3. Locations + INT/EXT + TOD
        loc_ids = _unique([
            *(x for x in _ID_RE.findall(combined) if x.startswith(("LOC-", "SET-", "ENV-"))),
            *(c for r in rows for c in _split_ids(r.get("location")) if c.startswith(("LOC-", "SET-", "ENV-"))),
        ])
        loc_list = _unique([*(f"{l} ({id_to_name.get(l, l)})" for l in loc_ids), *([heading] if (heading and not loc_ids) else [])])
        int_ext_m = _INT_EXT_RE.search(f"{heading} {body[:200]}")
        tod_m = _TOD_RE.search(f"{heading} {body[:200]}")

        # 4. Wardrobe + state variants
        wrd_ids = _unique([
            *(x for x in _ID_RE.findall(combined) if x.startswith("WRD-")),
            *(c for r in rows for c in _split_ids(r.get("wardrobe")) if c.startswith("WRD-")),
        ])
        wrd_list = [f"{w} ({id_to_name.get(w, w)})" for w in wrd_ids]
        for cid in _unique(cast_ids):
            for vid, desc in variant_keywords.get(cid, []):
                wrd_list.append(f"{cid}:{vid}" + (f" ({desc[:40]})" if desc else ""))
        wrd_list = _unique(wrd_list)

        # 5. Makeup & hair
        makeup_list = _unique(_MAKEUP_RE.findall(combined))

        # 6. Props
        prp_ids = _unique([
            *(x for x in _ID_RE.findall(combined) if x.startswith("PRP-")),
            *(c for r in rows for c in _split_ids(r.get("props")) if c.startswith("PRP-")),
        ])
        explicit_props = [p.strip() for pm in _PROP_LINE_RE.finditer(body) for p in re.split(r"[,/·;]", pm.group(1)) if p.strip()]
        prop_list = _unique([*(f"{p} ({id_to_name.get(p, p)})" for p in prp_ids), *explicit_props])

        # 7. Vehicles & Animals
        veh_anm = _unique([
            *(x for x in _ID_RE.findall(combined) if x.startswith(("VEH-", "ANM-"))),
            *_VEHICLE_RE.findall(combined),
            *_ANIMAL_RE.findall(combined),
        ])

        # 8. Sound / SFX / Ambience
        sfx_list = _unique([
            *(x for x in _ID_RE.findall(combined) if x.startswith(("SFX-", "AMB-", "VOC-"))),
            *(s.strip() for r in rows for s in _split_ids(r.get("sfx")) if not s.startswith("SFX-")),
            *(s.strip() for r in rows for s in _split_ids(r.get("ambience")) if not s.startswith("AMB-")),
        ])

        # 9. VFX & Stunts
        vfx_list = _unique([
            *(x for x in _ID_RE.findall(combined) if x.startswith("VFX-")),
            *(v.strip() for r in rows for v in _split_ids(r.get("vfx")) if not v.startswith("VFX-")),
            *_VFX_STUNT_RE.findall(combined),
        ])

        # 10. Camera & production workflow summary
        flf_cnt = sum(1 for r in rows if str(r.get("start_source") or "").strip().lower() == "flf2v")
        chain_cnt = sum(1 for r in rows if str(r.get("start_source") or "").strip().lower() == "prev_tail")
        previs_cnt = sum(1 for r in rows if str(r.get("render_mode") or "").strip().lower() == "previs_v2v")
        dur_s = 0.0
        for r in rows:
            try:
                if r.get("t_start") not in (None, "") and r.get("t_end") not in (None, ""):
                    dur_s += max(0.0, float(r["t_end"]) - float(r["t_start"]))
            except ValueError:
                pass

        for k, vals in (
            ("cast", cast_list), ("locations", loc_list), ("wardrobe", wrd_list), ("props", prop_list),
            ("vehicles_animals", veh_anm), ("sfx_audio", sfx_list), ("vfx_stunts", vfx_list),
        ):
            totals[k].update(vals)

        scenes_out.append({
            "scene_id": sid,
            "heading": heading or sid,
            "int_ext": int_ext_m.group(0).rstrip(".").upper() if int_ext_m else "unspecified",
            "time_of_day": tod_m.group(0).upper() if tod_m else "unspecified",
            "cast": cast_list,
            "speaking_cast": _unique(speaking),
            "extras": extras,
            "locations": loc_list,
            "wardrobe": wrd_list,
            "makeup_hair": makeup_list,
            "props": prop_list,
            "vehicles_animals": veh_anm,
            "sfx_audio": sfx_list,
            "vfx_stunts": vfx_list,
            "camera_production": {
                "cut_count": len(rows),
                "estimated_duration_s": round(dur_s, 2),
                "flf2v_cuts": flf_cnt,
                "prev_tail_chained_cuts": chain_cnt,
                "previs_v2v_cuts": previs_cnt,
            },
        })

    doc: dict[str, Any] = {
        "format": "scene-breakdown/1",
        "project": root.name,
        "scene_count": len(scenes_out),
        "total_cuts": len(all_rows),
        "summary_counts": {k: len(v) for k, v in totals.items()},
        "scenes": scenes_out,
    }
    if write:
        json_path = root / "02_bible" / "scene-breakdown-v1.json"
        md_path = root / "02_bible" / "BREAKDOWN-SHEET.md"
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        md_path.write_text(render_markdown(doc), encoding="utf-8")
        doc["written_json"] = str(json_path)
        doc["written_md"] = str(md_path)
    return doc


def render_markdown(doc: dict[str, Any]) -> str:
    sc = doc["summary_counts"]
    lines = [
        f"# Script Breakdown Sheet — {doc['project']}",
        "",
        f"- **Scenes:** {doc['scene_count']} · **Total Cuts:** {doc['total_cuts']}",
        f"- **Totals:** Cast {sc['cast']} · Locations {sc['locations']} · Wardrobe {sc['wardrobe']} · "
        f"Props {sc['props']} · Vehicles/Animals {sc['vehicles_animals']} · SFX/Audio {sc['sfx_audio']} · VFX/Stunts {sc['vfx_stunts']}",
        "",
    ]
    for s in doc["scenes"]:
        cp = s["camera_production"]
        lines.extend([
            f"## {s['scene_id']} — {s['heading']} (`{s['int_ext']}` / `{s['time_of_day']}`)",
            "",
            "| Category | Items |",
            "|---|---|",
            f"| **Cast** | {', '.join(s['cast']) or 'None'} |",
            f"| **Extras** | {', '.join(s['extras']) or 'None'} |",
            f"| **Locations** | {', '.join(s['locations']) or 'None'} |",
            f"| **Wardrobe / Variants** | {', '.join(s['wardrobe']) or 'None'} |",
            f"| **Makeup & Hair** | {', '.join(s['makeup_hair']) or 'None'} |",
            f"| **Props** | {', '.join(s['props']) or 'None'} |",
            f"| **Vehicles & Animals** | {', '.join(s['vehicles_animals']) or 'None'} |",
            f"| **SFX / Audio** | {', '.join(s['sfx_audio']) or 'None'} |",
            f"| **VFX / Stunts** | {', '.join(s['vfx_stunts']) or 'None'} |",
            f"| **Camera & Workflow** | {cp['cut_count']} cut(s), {cp['estimated_duration_s']}s (FLF2V: {cp['flf2v_cuts']}, prev_tail: {cp['prev_tail_chained_cuts']}, previs: {cp['previs_v2v_cuts']}) |",
            "",
        ])
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pb = sub.add_parser("build", help="Generate per-scene unified breakdown JSON and Markdown")
    pb.add_argument("--project", type=Path, required=True)
    pb.add_argument("--write", action="store_true")
    pb.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    res = build_breakdown(args.project, write=args.write)
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"scene-breakdown: scenes={res['scene_count']} cuts={res['total_cuts']} counts={res['summary_counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
