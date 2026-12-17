#!/usr/bin/env python3
"""DES-68 sonic dramaturgy: draft / validate / compile / report for the `## sonic-dramaturgy` block in SND.md.

  draft     read board/DPLAN/MSC/LOC acoustic/existing SND cues and write a consumable:false draft for merging.
            The draft is never inserted into SND.md automatically; sound-designer reviews and copies it.
  validate  check schema, references, coverage, contradictions, MSC conflict and board sound notation
            (SD01-SD10, SD13, SD15). Errors exit 2; warnings only exit 0.
  compile   write `sonic-dramaturgy-compile/1` with a short prompt_audio_clause per priority cut and a detailed
            post_brief. consumable is false when the block status is draft or any error finding exists.
            CP2_SONIC_DRAMATURGY=off writes nothing at all (byte-identical legacy behaviour).
  report    check a listening-report-v1 file: media hash freshness (SD14), coverage (SD11), open
            fail/conditional resolutions (SD12). The semantic verdicts themselves are never machine-judged.

Nothing here generates audio, video or music, and nothing writes into SND.md.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys

TOOL_VERSION = "sonic_dramaturgy.py/1"
SCHEMA = "sonic-dramaturgy-v1"
COMPILE_SCHEMA = "sonic-dramaturgy-compile/1"
REPORT_SCHEMA = "listening-report-v1"

DRAMA_ROUTES = ("narrative-drama", "nonverbal-drama")
COVERAGE_ROUTES = ("narrative-drama", "nonverbal-drama", "narration-explain", "unknown", "other")
ROUTES = ("narrative-drama", "nonverbal-drama", "narration-explain", "music-video",
          "motion-graphics", "slideshow", "other", "unknown")

PRIORITY_REASONS = ("hook", "reveal", "turn", "button", "silence", "music_drop", "acoustic_change",
                    "acoustic_event", "emotional_peak", "contact", "subtext_voice", "rhythmic_anchor")
POV_MODES = ("character", "objective", "audience", "object", "offscreen")
RELATIONS = ("sound_leads_image", "image_leads_sound", "synced", "independent", "unknown")
DENSITIES = ("near_empty", "sparse", "medium", "dense")
TRENDS = ("rising", "falling", "stable")
SILENCE_FUNCTIONS = ("pressure_reveal", "breath", "emptiness", "shock_aftermath", "transition", "other")
REMOVE_LAYERS = ("music", "speech", "crowd", "room_tone", "sfx")
VERDICTS = ("pass", "partial", "conditional", "fail", "unverified", "na")

CUT_RE = re.compile(r"^S\d{2}-C\d{2}$")
SCENE_RE = re.compile(r"^S\d{2}$")
CUE_RE = re.compile(r"^(AMB|SFX|VOC|MUS)-\d+[a-z]?$")
MOTIF_RE = re.compile(r"^SOM-\d+$")
DIALOGUE_RE = re.compile(r"^D\d{3}$")
CUE_PIN_RE = re.compile(r"^(?:AMB|SFX|VOC)-\d+[a-z]?(?:@v\d+)?$")
MUS_PIN_RE = re.compile(r"^MUS-\d+[a-z]?(?:@v\d+)?(?:\(post_only\))?$")
NONE_RE = re.compile(r"^none(?:\(([^\n]*)\))?$|^—$", re.I)
PRESENCE_HINT = re.compile(r"native|생성|포함|post_only|음향에|(?:AMB|SFX|MUS|VOC)-\d", re.I)
KNOWN_NONE_REASONS = ("incidental_unspecified", "silent_intent")

SEPARATOR_CELL = re.compile(r"^:?-{2,}:?$")


def mode() -> str:
    m = os.environ.get("CP2_SONIC_DRAMATURGY", "warning").strip().lower()
    return m if m in ("off", "warning", "on") else "warning"


def _finding(code: str, severity: str, target: str, message: str) -> dict:
    return {"code": code, "severity": severity, "target": target, "message": message}


def _sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(path: Path) -> str:
    return _sha_bytes(Path(path).read_bytes())


def canonical_hash(obj: object) -> str:
    return _sha_bytes(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


# ---------------------------------------------------------------- cue table normalizer (shared contract with audio_cue_coverage)

def _table_rows(text: str) -> tuple[list[list[str]], list[list[str]]]:
    """All markdown table rows of the document as (header_rows, data_rows) preserving order of appearance.

    Each entry carries the raw cell list; the header row is the row right above a `|---|` separator."""
    lines = text.splitlines()
    headers: list[list[str]] = []
    data: list[list[str]] = []
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and all(SEPARATOR_CELL.match(c.replace(" ", "")) for c in cells if c) and any(cells):
            continue
        nxt = next((l for l in lines[i + 1:] if l.strip()), "")
        if nxt.lstrip().startswith("|"):
            nxt_cells = [c.strip() for c in nxt.strip().strip("|").split("|")]
            if nxt_cells and any(nxt_cells) and all(SEPARATOR_CELL.match(c.replace(" ", "")) for c in nxt_cells if c):
                headers.append(cells)
                continue
        data.append(cells)
    return headers, data


def cue_table_format(snd_text: str) -> str:
    """`canonical` when a cue table header carries `use_stage`, `legacy` for the EP09-style 5-column table
    (`큐ID | 종류 | 구간·컷 | 용도·연출 | 경로/상태`), `none` when no cue table is present at all."""
    headers, _ = _table_rows(snd_text)
    for header in headers:
        joined = " ".join(header)
        if "use_stage" in joined:
            return "canonical"
        if "종류" in joined and any(CUE_RE.match(_cue_id(c)) is not None or c in ("큐ID", "cue_id") for c in header[:1]):
            return "legacy"
        if "종류" in joined and ("용도" in joined or "경로" in joined):
            return "legacy"
    return "none"


def _cue_id(cell: str) -> str:
    return re.sub(r"@v\d+.*$", "", cell.strip().strip("*`").strip())


def _table_scan(text: str) -> list[tuple[list[str] | None, list[str]]]:
    """Every markdown table row in order of appearance as (active_header, cells).

    `active_header` is the header row of the table the row belongs to (None when unknown); data rows
    carry the header of their own table so column semantics survive width differences between tables."""
    lines = text.splitlines()
    scan: list[tuple[list[str] | None, list[str]]] = []
    active: list[str] | None = None
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            active = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and all(SEPARATOR_CELL.match(c.replace(" ", "")) for c in cells if c) and any(cells):
            continue
        nxt = next((l for l in lines[i + 1:] if l.strip()), "")
        if nxt.lstrip().startswith("|"):
            nxt_cells = [c.strip() for c in nxt.strip().strip("|").split("|")]
            if nxt_cells and any(nxt_cells) and all(SEPARATOR_CELL.match(c.replace(" ", "")) for c in nxt_cells if c):
                active = cells
                continue
        scan.append((active, cells))
    return scan


def _legacy_column_map(header: list[str] | None) -> dict[str, int]:
    """Column indices for a legacy cue table from its header labels. Positional fallback matches the
    EP09 5-column shape; EP11-style tables insert `required·근거` before `구간·컷` and shift everything."""
    mapping = {"kind": 1, "cut_or_range": 2, "description": 3, "path_status": 4}
    if not header:
        return mapping
    for index, cell in enumerate(header):
        if "종류" in cell:
            mapping["kind"] = index
        elif "구간" in cell:
            mapping["cut_or_range"] = index
        elif "용도" in cell:
            mapping["description"] = index
        elif "경로" in cell:
            mapping["path_status"] = index
    return mapping


def parse_cues(snd_text: str) -> dict[str, dict]:
    """Cue inventory from the SND cue table.

    canonical rows recover the description column (기능·감정·질감, index 6 when present) and use_stage;
    legacy rows recover only cue_id/kind/cut_or_range/description/path_status and are never promoted to
    full canonical facts (no required/rights/ducking information exists in them). Legacy column positions
    are resolved from the table's own header so both the 5-column (EP09) and 6-column (EP11) variants read."""
    fmt = cue_table_format(snd_text)
    cues: dict[str, dict] = {}
    for header, cells in _table_scan(snd_text):
        if not cells:
            continue
        cue = _cue_id(cells[0])
        if not CUE_RE.match(cue):
            continue
        entry: dict = {"cue_id": cue, "format": fmt}
        if fmt == "legacy":
            col = _legacy_column_map(header)
            entry["kind"] = cells[col["kind"]] if len(cells) > col["kind"] else ""
            entry["cut_or_range"] = cells[col["cut_or_range"]] if len(cells) > col["cut_or_range"] else ""
            entry["description"] = cells[col["description"]] if len(cells) > col["description"] else ""
            entry["path_status"] = cells[col["path_status"]] if len(cells) > col["path_status"] else ""
        else:
            entry["use_stage"] = cells[1] if len(cells) > 1 else ""
            entry["description"] = cells[6] if len(cells) > 6 else (cells[3] if len(cells) > 3 else "")
        if cue not in cues:
            cues[cue] = entry
    return cues


# ---------------------------------------------------------------- sonic-dramaturgy block

def extract_block(snd_text: str) -> tuple[dict | None, str | None]:
    """The first JSON fenced block inside the exact `## sonic-dramaturgy` H2 section.

    Returns (data, error); exactly one of them is None. A missing section or missing fence is an error."""
    m = re.search(r"^##[ \t]+sonic-dramaturgy[ \t]*\r?\n(.*?)(?=^##[ \t]|\Z)", snd_text, re.M | re.S)
    if not m:
        return None, "no ## sonic-dramaturgy section"
    section = m.group(1)
    fence = re.search(r"```json\s*\n(.*?)\n```", section, re.S)
    if not fence:
        return None, "no json fenced block inside ## sonic-dramaturgy"
    try:
        data = json.loads(fence.group(1))
    except json.JSONDecodeError as error:
        return None, f"invalid JSON: {error}"
    if not isinstance(data, dict):
        return None, "sonic-dramaturgy block must be a JSON object"
    return data, None


# ---------------------------------------------------------------- board

def load_board(path: Path) -> list[dict]:
    if not Path(path).is_file():
        return []
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        return [r for r in csv.DictReader(handle) if (r.get("cut") or "").strip()]


def cut_times(rows: list[dict]) -> dict[str, tuple[float | None, float | None]]:
    out: dict[str, tuple[float | None, float | None]] = {}
    for row in rows:
        try:
            start = float(row.get("t_start") or "nan")
        except ValueError:
            start = float("nan")
        try:
            end = float(row.get("t_end") or "nan")
        except ValueError:
            end = float("nan")
        out[row["cut"].strip()] = (start if start == start else None, end if end == end else None)
    return out


def board_dialogue_ids(row: dict) -> list[str]:
    value = (row.get("dialogue") or "").strip()
    if not value or NONE_RE.match(value):
        return []
    return [p.strip() for p in value.split(";") if DIALOGUE_RE.match(p.strip())]


def scene_of(cut: str) -> str:
    return cut.split("-")[0] if "-" in cut else cut


# ---------------------------------------------------------------- priority inference

def infer_priority(rows: list[dict], sonic: dict | None) -> dict[str, dict]:
    """Priority cut candidates and their evidence. Inference is advisory: sound-designer confirms by writing
    the card. Evidence strings are recorded into compile output as `priority_evidence`."""
    times = cut_times(rows)
    out: dict[str, dict] = {}

    def add(cut: str, reason: str, evidence: str) -> None:
        entry = out.setdefault(cut, {"reasons": [], "evidence": []})
        if reason not in entry["reasons"]:
            entry["reasons"].append(reason)
        entry["evidence"].append(evidence)

    prev_loc = None
    for row in rows:
        cut = row["cut"].strip()
        start, _end = times.get(cut, (None, None))
        if start is not None and start < 3.0:
            add(cut, "hook", "first 3s of the timeline")
        loc = (row.get("location") or "").strip()
        loc_base = re.sub(r"@v\d+.*$", "", loc)
        if prev_loc is not None and loc_base and loc_base != prev_loc and not NONE_RE.match(loc):
            add(cut, "acoustic_change", f"location changes to {loc_base}")
        if loc_base and not NONE_RE.match(loc):
            prev_loc = loc_base
        for field in ("transition_in", "transition_out", "bridge_strategy"):
            token = (row.get(field) or "").strip().lower()
            if token in ("j_cut", "l_cut"):
                add(cut, "rhythmic_anchor", f"{field}={token}")
    if sonic:
        for arc in sonic.get("scene_arcs") or []:
            if not isinstance(arc, dict):
                continue
            scene = arc.get("scene")
            spans = []
            for item in arc.get("silence_plan") or []:
                if isinstance(item, dict) and isinstance(item.get("range_s"), list):
                    spans.append(("silence", item["range_s"]))
            mi = arc.get("music_intent") or {}
            for rng in mi.get("dropout_ranges_s") or []:
                spans.append(("music_drop", rng))
            for row in rows:
                cut = row["cut"].strip()
                if scene_of(cut) != scene:
                    continue
                start, end = times.get(cut, (None, None))
                if start is None or end is None:
                    continue
                for kind, rng in spans:
                    try:
                        a, b = float(rng[0]), float(rng[1])
                    except (TypeError, ValueError, IndexError):
                        continue
                    if start < b and end > a:
                        add(cut, kind, f"scene arc {kind} range {rng} overlaps the cut")
        for card in sonic.get("cut_sound_cards") or []:
            if isinstance(card, dict) and isinstance(card.get("cut"), str):
                cut = card["cut"]
                for reason in card.get("priority_reasons") or []:
                    add(cut, str(reason), "manual priority_reasons")
    return out


# ---------------------------------------------------------------- validation helpers

def _is_num(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _valid_range(rng: object) -> bool:
    return (isinstance(rng, list) and len(rng) == 2 and all(_is_num(x) for x in rng)
            and 0 <= rng[0] < rng[1])


def locate_loc_file(project: Path, loc: str) -> Path | None:
    base = re.sub(r"@v\d+.*$", "", loc.strip())
    if not re.fullmatch(r"LOC-\d+", base):
        return None
    for candidate in (project / "02_bible").glob(f"{base}*.md"):
        return candidate
    for candidate in project.glob(f"{base}*.md"):
        return candidate
    return None


def validate(project: Path, snd_path: Path, board_path: Path | None, msc_path: Path | None,
             route: str, strict: bool) -> dict:
    findings: list[dict] = []

    def add(code: str, severity: str, target: str, message: str) -> None:
        if strict and code in STRICT_ERROR_CODES and severity in ("warning", "info"):
            severity = "error"
        findings.append(_finding(code, severity, target, message))

    snd_text = Path(snd_path).read_text(encoding="utf-8") if Path(snd_path).is_file() else ""
    rows = load_board(board_path) if board_path else []
    times = cut_times(rows)
    timeline_end = max((e for _s, e in times.values() if e is not None), default=None)
    board_cuts = {row["cut"].strip() for row in rows}
    board_by_cut = {row["cut"].strip(): row for row in rows}

    # --- SD15: legacy cue table
    fmt = cue_table_format(snd_text)
    if fmt == "legacy":
        add("SD15", "warning", str(snd_path),
            "SND cue table is the legacy 5-column format; cue fields are recovered only partially. Migrate to the canonical table before strict")
    cues = parse_cues(snd_text)

    # --- SD01: block presence and schema shape
    sonic, error = extract_block(snd_text)
    drama = route in DRAMA_ROUTES or route in ("unknown", "other")
    if error is not None:
        add("SD01", "warning" if drama else "info", str(snd_path), f"sonic-dramaturgy block unreadable: {error}")
        sonic = None
    elif sonic.get("schema") != SCHEMA:
        add("SD01", "warning" if drama else "info", str(snd_path), f"schema must be {SCHEMA}")
    else:
        for key in ("status", "scene_arcs", "cut_sound_cards"):
            if key not in sonic:
                add("SD01", "warning" if drama else "info", str(snd_path), f"missing required key: {key}")

    if sonic is None or sonic.get("schema") != SCHEMA:
        # without a readable block only board notation (SD10) is still checked below
        _check_board_notation(rows, add)
        return _result(findings, sonic=None, msc_status="not_evaluated")

    scene_arcs = sonic.get("scene_arcs") if isinstance(sonic.get("scene_arcs"), list) else []
    cards = sonic.get("cut_sound_cards") if isinstance(sonic.get("cut_sound_cards"), list) else []
    motifs = sonic.get("sonic_motifs") if isinstance(sonic.get("sonic_motifs"), list) else []
    voice_moments = sonic.get("voice_moments") if isinstance(sonic.get("voice_moments"), list) else []
    motif_ids = {m.get("motif_id") for m in motifs if isinstance(m, dict)}

    # --- SD05: arc structure
    seen_scenes: set[str] = set()
    for arc in scene_arcs:
        if not isinstance(arc, dict):
            add("SD05", "error", "scene_arcs", "scene arc must be an object")
            continue
        scene = arc.get("scene")
        target = f"scene_arcs.{scene}"
        if not isinstance(scene, str) or not SCENE_RE.match(scene):
            add("SD05", "error", target, "scene must look like S01")
        elif scene in seen_scenes:
            add("SD05", "error", target, "duplicate scene arc")
        else:
            seen_scenes.add(scene)
            if rows and not any(scene_of(c) == scene for c in board_cuts):
                add("SD02", "error", target, f"scene {scene} has no cuts on the board")
        if not _valid_range(arc.get("span_s")):
            add("SD05", "error", target, "span_s must be [start, end] with 0 <= start < end")
        elif timeline_end is not None and arc["span_s"][1] > timeline_end + 0.5:
            add("SD05", "warning", target, f"span_s end {arc['span_s'][1]}s is beyond the board timeline end {timeline_end}s")
        if not isinstance(arc.get("sonic_thesis"), str) or not str(arc.get("sonic_thesis") or "").strip():
            add("SD05", "error", target, "sonic_thesis is required")
        dyn = arc.get("dynamics_curve") or []
        ts = [p.get("t") for p in dyn if isinstance(p, dict)]
        if any(not _is_num(t) for t in ts) or ts != sorted(ts):
            add("SD05", "error", target, "dynamics_curve t values must be sorted numbers")
        for p in dyn:
            if isinstance(p, dict) and (not _is_num(p.get("level")) or not 0 <= p.get("level", -1) <= 1):
                add("SD05", "error", target, "dynamics_curve level must be within 0-1")
                break
        for p in arc.get("density_curve") or []:
            if not isinstance(p, dict):
                continue
            if p.get("density") not in DENSITIES or (p.get("trend") is not None and p.get("trend") not in TRENDS):
                add("SD05", "error", target, f"density must be one of {list(DENSITIES)}, trend one of {list(TRENDS)}")
                break
        for item in arc.get("silence_plan") or []:
            if not isinstance(item, dict):
                continue
            if not _valid_range(item.get("range_s")):
                add("SD05", "error", target, "silence_plan range_s must be [start, end] with start < end")
            fn = item.get("function")
            if fn not in SILENCE_FUNCTIONS:
                add("SD05", "error", target, f"silence function must be one of {list(SILENCE_FUNCTIONS)}")
            elif fn == "other" and not str(item.get("note") or "").strip():
                add("SD05", "error", target, "silence function 'other' needs an explanatory note")

    # --- cut cards
    seen_cards: set[str] = set()
    for card in cards:
        if not isinstance(card, dict):
            add("SD05", "error", "cut_sound_cards", "cut card must be an object")
            continue
        cut = card.get("cut")
        target = f"cut_sound_cards.{cut}"
        if not isinstance(cut, str) or not CUT_RE.match(cut):
            add("SD05", "error", target, "cut must look like S01-C01")
            continue
        if cut in seen_cards:
            add("SD05", "error", target, "duplicate cut card")
        seen_cards.add(cut)
        if rows and cut not in board_cuts:
            add("SD02", "error", target, f"cut {cut} is not on the board")
        reasons = card.get("priority_reasons")
        if not isinstance(reasons, list) or not reasons or any(r not in PRIORITY_REASONS for r in reasons):
            add("SD05", "error", target, f"priority_reasons must be a non-empty list within {list(PRIORITY_REASONS)}")
        for key in ("dramatic_function", "sonic_focus"):
            if not str(card.get(key) or "").strip():
                add("SD05", "error", target, f"{key} is required")
        pov = card.get("auditory_pov")
        if not isinstance(pov, dict) or pov.get("mode") not in POV_MODES:
            add("SD05", "error", target, f"auditory_pov.mode must be one of {list(POV_MODES)}")
        else:
            subject = str(pov.get("subject") or "").strip()
            if pov.get("mode") == "character" and not re.fullmatch(r"CHR-\d+", subject):
                add("SD02", "error", target, "character auditory pov needs a CHR-nn subject")
            if pov.get("mode") == "objective" and subject.startswith("LOC") and rows:
                if locate_loc_file(project, re.sub(r"@v\d+.*$", "", subject)) is None:
                    add("SD02", "error", target, f"LOC subject {subject} does not resolve in the project")
        focus = str(card.get("sonic_focus") or "").strip()
        if focus and focus != "silence" and focus not in cues:
            add("SD02", "error", target, f"sonic_focus {focus} is not a cue in the SND cue table")
        for ref in card.get("motif_refs") or []:
            if ref not in motif_ids:
                add("SD02", "error", target, f"motif_refs {ref} is not defined in sonic_motifs")
        layers = card.get("layers") or {}
        layer_cues: set[str] = set()
        if isinstance(layers, dict):
            for level in ("foreground", "midground", "background"):
                for item in layers.get(level) or []:
                    if isinstance(item, dict) and isinstance(item.get("cue"), str):
                        layer_cues.add(item["cue"])
                        if item["cue"] not in cues:
                            add("SD02", "error", target, f"layers.{level} cue {item['cue']} is not in the SND cue table")
        removals = card.get("must_remove") or []
        removed: set[str] = set()
        for item in removals:
            if not isinstance(item, dict):
                continue
            layer = str(item.get("layer") or "")
            removed.add(layer)
            if layer not in REMOVE_LAYERS and not CUE_RE.match(layer):
                add("SD05", "error", target, f"must_remove layer must be one of {list(REMOVE_LAYERS)} or a cue id")
            if not _valid_range(item.get("range_s")):
                add("SD05", "error", target, "must_remove range_s must be [start, end] with start < end")
        # SD04 contradictions
        for cue in layer_cues | ({focus} if focus and focus != "silence" else set()):
            if cue in removed:
                add("SD04", "error", target, f"{cue} is both foreground/focus and must_remove")
        if "music" in removed and focus.startswith("MUS"):
            add("SD04", "error", target, "sonic_focus is a MUS cue but music is in must_remove")
        if "speech" in removed and focus.startswith("VOC"):
            add("SD04", "error", target, "sonic_focus is a VOC cue but speech is in must_remove")
        extras = ("must_hear", "must_remove", "silence", "rhythm", "take_acceptance", "post_acceptance", "post_notes")
        if not any(card.get(key) for key in extras):
            add("SD05", "error", target, f"a priority card needs at least one of {extras}; a name-only card is not a design")
        for event in card.get("must_hear") or []:
            if isinstance(event, dict) and not str(event.get("event") or "").strip():
                add("SD05", "error", target, "must_hear entries need an observable event name")
        silence = card.get("silence")
        if isinstance(silence, dict):
            target_s = silence.get("target_s")
            if target_s is not None and not _valid_range(target_s):
                add("SD05", "error", target, "silence.target_s must be [min, max] with min < max")
            # SD06: intentional silence overlapping dialogue without an exception/ducking note
            row = board_by_cut.get(cut)
            if row and board_dialogue_ids(row) and not any(
                    str(silence.get(k) or "").strip() for k in ("note", "exception", "ducking")):
                add("SD06", "warning", target,
                    "intentional silence overlaps a dialogue cut; record the exception or ducking intent")
        elif silence is not None:
            add("SD05", "error", target, "silence must be an object")
        rhythm = card.get("rhythm")
        if isinstance(rhythm, dict):
            if rhythm.get("relation_to_cut") is not None and rhythm.get("relation_to_cut") not in RELATIONS:
                add("SD05", "error", target, f"rhythm.relation_to_cut must be one of {list(RELATIONS)}")
            lead = rhythm.get("lead_ms")
            if lead is not None:
                if not (isinstance(lead, list) and len(lead) == 2 and all(_is_num(x) for x in lead)) or lead[0] > lead[1]:
                    add("SD05", "error", target, "rhythm.lead_ms must be [min, max] with min <= max")
                else:
                    start, end = times.get(cut, (None, None))
                    if start is not None and end is not None and lead[1] > (end - start) * 1000:
                        add("SD07", "warning", target,
                            f"lead_ms {lead[1]} exceeds the cut length {(end - start) * 1000:.0f}ms; audio cannot lead by more than the cut")
            for sync in rhythm.get("sync_events") or []:
                if isinstance(sync, dict) and _is_num(sync.get("tolerance_ms")) and sync["tolerance_ms"] < 20:
                    add("SD07", "warning", target,
                        "sync tolerance under 20ms is frame-precise; most generation models cannot control it, keep it post-only")
        space = card.get("space")
        if isinstance(space, dict) and space.get("loc"):
            loc_file = locate_loc_file(project, str(space["loc"]))
            if loc_file is None:
                if rows:
                    add("SD02", "error", target, f"space.loc {space['loc']} does not resolve in the project")
            elif "## acoustic" not in loc_file.read_text(encoding="utf-8", errors="replace"):
                if any(r in ("acoustic_change", "acoustic_event") for r in (reasons or [])) or space:
                    add("SD09", "warning", target,
                        f"{space['loc']} has no ## acoustic block; space-centred cards need the physical acoustic facts")
        # SD08: subtext/emotional-peak dialogue cuts need voice moments
        if row_has_dialogue(board_by_cut, cut) and any(r in ("subtext_voice", "emotional_peak") for r in (reasons or [])):
            ids = set(board_dialogue_ids(board_by_cut[cut]))
            covered = False
            for vm in voice_moments:
                if not isinstance(vm, dict):
                    continue
                if cut in (vm.get("cuts") or []) or (vm.get("dialogue") in ids if vm.get("dialogue") else False):
                    covered = True
                    break
            if not covered:
                add("SD08", "warning", target,
                    "subtext/emotional-peak dialogue cut has no voice_moments entry (breath, pause, proximity)")

    # --- motifs
    for motif in motifs:
        if not isinstance(motif, dict):
            continue
        mid = motif.get("motif_id")
        if not isinstance(mid, str) or not MOTIF_RE.match(mid):
            add("SD05", "error", "sonic_motifs", "motif_id must look like SOM-01")
        intro = motif.get("introduced_in")
        if isinstance(intro, str) and rows and intro not in board_cuts:
            add("SD02", "error", f"sonic_motifs.{mid}", f"introduced_in cut {intro} is not on the board")

    # --- voice moments
    all_dialogue = {d for row in rows for d in board_dialogue_ids(row)}
    dialogue_texts: dict[str, str] = {}
    for row in rows:
        try:
            snippets = json.loads(row.get("dialogue_text") or "{}")
        except json.JSONDecodeError:
            snippets = {}
        if isinstance(snippets, dict):
            dialogue_texts.update({k: str(v) for k, v in snippets.items()})
    for vm in voice_moments:
        if not isinstance(vm, dict):
            continue
        dlg = vm.get("dialogue")
        target = f"voice_moments.{dlg}"
        if dlg and rows and dlg not in all_dialogue:
            add("SD02", "error", target, f"dialogue {dlg} is not allocated on the board")
        pause = vm.get("pause_after")
        if isinstance(pause, str) and pause.strip() and dlg in dialogue_texts:
            if pause.strip() not in dialogue_texts[dlg]:
                add("SD02", "error", target, f"pause_after anchor is not part of the {dlg} line text")
        for c in vm.get("cuts") or []:
            if rows and c not in board_cuts:
                add("SD02", "error", target, f"voice moment cut {c} is not on the board")

    # --- SD03: priority coverage
    if route in COVERAGE_ROUTES and rows:
        inferred = infer_priority(rows, sonic)
        carded = {c.get("cut") for c in cards if isinstance(c, dict)}
        for cut, info in sorted(inferred.items()):
            if cut not in carded:
                add("SD03", "warning", cut,
                    f"priority cut has no detailed card ({', '.join(info['reasons'])}; evidence: {'; '.join(info['evidence'])})")

    # --- SD10 board notation
    _check_board_notation(rows, add)

    # --- SD13 MSC conflict
    msc_status = "not_evaluated"
    msc_file = Path(msc_path) if msc_path else _find_msc(project, sonic)
    if msc_file and msc_file.is_file():
        msc_status = "evaluated"
        try:
            msc = json.loads(msc_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            msc = None
            add("SD13", "warning", str(msc_file), "MSC file is not readable JSON; dropout comparison not possible")
        if isinstance(msc, dict):
            _check_msc_conflicts(sonic, msc, times, add)
    return _result(findings, sonic=sonic, msc_status=msc_status)


def row_has_dialogue(board_by_cut: dict, cut: str) -> bool:
    row = board_by_cut.get(cut)
    return bool(row and board_dialogue_ids(row))


def _check_board_notation(rows: list[dict], add) -> None:
    """SD10: ambience/sfx/music cells must be cue pins or a machine-readable none(reason).

    `none(native 생성 음향에 포함)` and friends imply that a sound exists without saying which cue it is;
    the machine cannot tell absence from presence, so strict treats them as errors."""
    for row in rows:
        cut = row.get("cut", "").strip()
        for field in ("ambience", "sfx", "music"):
            value = (row.get(field) or "").strip()
            if not value or value == "TBD":
                continue
            for token in [t.strip() for t in value.split(";") if t.strip()]:
                _check_sound_token(cut, field, token, add)


def _check_sound_token(cut: str, field: str, token: str, add) -> None:
    pin = MUS_PIN_RE if field == "music" else CUE_PIN_RE
    base = token.split("(", 1)[0].strip() if "(" in token and not token.lower().startswith("none") else token
    if pin.match(base) or pin.match(token):
        return
    m = NONE_RE.match(token)
    if m:
        reason = (m.group(1) or "").strip()
        if not reason or reason in KNOWN_NONE_REASONS or reason.lower().startswith("no bgm"):
            return
        if PRESENCE_HINT.search(reason):
            add("SD10", "warning", f"{cut}.{field}",
                f"{token!r} implies a sound exists but names no cue; pin the cue (e.g. AMB-01) or use none(incidental_unspecified)/none(silent_intent)")
        return
    add("SD10", "warning", f"{cut}.{field}",
        f"{token!r} is neither a cue pin nor none(reason); the machine cannot read the sound intent")


def _find_msc(project: Path, sonic: dict) -> Path | None:
    refs = []
    for arc in sonic.get("scene_arcs") or []:
        if isinstance(arc, dict):
            ref = ((arc.get("music_intent") or {}).get("msc_ref") or "") if isinstance(arc.get("music_intent"), dict) else ""
            if ref:
                refs.append(re.sub(r"@v\d+.*$", "", ref))
    for ref in refs:
        for pattern in (f"02_bible/{ref}.map.json", f"02_bible/{ref}.json", f"02_bible/{ref}*.map.json"):
            matches = sorted(project.glob(pattern))
            if matches:
                return matches[0]
    return None


def _string_values(obj: object) -> list[str]:
    """String values inside nested dicts/lists - keys excluded, so a field name like `silence_policy`
    never counts as dropout evidence when its value is empty."""
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for value in obj.values():
            out.extend(_string_values(value))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(_string_values(item))
    return out


def _check_msc_conflicts(sonic: dict, msc: dict, times: dict, add) -> None:
    """SD13: machine-readable music dropout/removal intent vs the MSC map.

    Cut-scoped comparison: a card demanding music removal over (most of) a cut conflicts with an MSC cue
    covering that cut that shows no dropout/silence intent anywhere in its own text."""
    dropout_words = re.compile(r"drop\s?out|silence|silent|remove|무음|소거|제거|정적|drops out", re.I)
    msc_cues = msc.get("cues") if isinstance(msc.get("cues"), list) else []
    cover: dict[str, list[dict]] = {}
    for cue in msc_cues:
        if not isinstance(cue, dict):
            continue
        scope = cue.get("scope") or {}
        for cut in scope.get("cuts") or []:
            cover.setdefault(cut, []).append(cue)
    for card in sonic.get("cut_sound_cards") or []:
        if not isinstance(card, dict):
            continue
        cut = card.get("cut")
        removals = [r for r in (card.get("must_remove") or []) if isinstance(r, dict) and r.get("layer") == "music"]
        if not removals or cut not in cover:
            continue
        for cue in cover[cut]:
            blob = " ".join(_string_values({k: cue.get(k) for k in ("silence_policy", "sync_points", "exit", "ending")}))
            if not dropout_words.search(blob):
                add("SD13", "warning", f"cut_sound_cards.{cut}",
                    f"card demands music removal but MSC cue {cue.get('mus_id')} covers the cut with no dropout/silence intent; "
                    "exact music timing belongs to MSC - align the dropout or record the exception")


def _result(findings: list[dict], sonic: dict | None, msc_status: str) -> dict:
    errors = [f for f in findings if f["severity"] == "error"]
    warnings = [f for f in findings if f["severity"] == "warning"]
    return {"findings": findings, "errors": len(errors), "warnings": len(warnings),
            "msc_status": msc_status, "sonic_present": sonic is not None}


STRICT_ERROR_CODES = {"SD01", "SD03", "SD06", "SD09", "SD10", "SD11", "SD13", "SD14", "SD15"}


# ---------------------------------------------------------------- compile

def compile_packet(project: Path, snd_path: Path, board_path: Path | None, msc_path: Path | None,
                   route: str, strict: bool) -> tuple[dict, dict]:
    """Validate first, then compile. Returns (packet, validation)."""
    validation = validate(project, snd_path, board_path, msc_path, route, strict)
    snd_text = Path(snd_path).read_text(encoding="utf-8")
    sonic, _error = extract_block(snd_text)
    cues = parse_cues(snd_text)
    rows = load_board(board_path) if board_path else []
    inferred = infer_priority(rows, sonic) if sonic else {}

    snd_sha = sha_file(snd_path)
    board_sha = sha_file(board_path) if board_path and Path(board_path).is_file() else None
    msc_file = Path(msc_path) if msc_path else (_find_msc(project, sonic) if sonic else None)
    msc_sha = sha_file(msc_file) if msc_file and msc_file.is_file() else None
    inputs = {"snd": snd_sha, "board": board_sha, "msc": msc_sha, "route": route,
              "strict": bool(strict), "tool_version": TOOL_VERSION}
    packet: dict = {"schema": COMPILE_SCHEMA, "tool_version": TOOL_VERSION,
                    "consumable": False, "source_snd_sha256": snd_sha, "board_sha256": board_sha,
                    "inputs_sha256": canonical_hash(inputs), "cuts": [], "warnings": []}

    error_count = validation["errors"]
    status = (sonic or {}).get("status")
    if sonic is None or sonic.get("schema") != SCHEMA:
        packet["warnings"].append("no readable sonic-dramaturgy block; nothing compiled")
        return packet, validation
    packet["consumable"] = bool(status == "confirmed" and error_count == 0)
    if status != "confirmed":
        packet["warnings"].append(f"block status is {status!r}; compile is not consumable until confirmed")
    if error_count:
        packet["warnings"].append(f"{error_count} error finding(s); compile is not consumable")
    packet["warnings"] += [f"{f['code']} {f['target']}: {f['message']}" for f in validation["findings"] if f["severity"] == "warning"]

    arcs_by_scene = {a.get("scene"): a for a in sonic.get("scene_arcs") or [] if isinstance(a, dict)}
    for card in sonic.get("cut_sound_cards") or []:
        if not isinstance(card, dict) or not isinstance(card.get("cut"), str):
            continue
        cut = card["cut"]
        entry: dict = {"cut": cut,
                       "priority_reasons": card.get("priority_reasons") or [],
                       "priority_evidence": (inferred.get(cut) or {}).get("evidence", ["manual"]),
                       "prompt_audio_clause": _prompt_clause(card, cues),
                       "take_expectations": _take_expectations(card),
                       "post_brief": _post_brief(card),
                       "inherited": {}}
        arc = arcs_by_scene.get(scene_of(cut))
        if arc:
            if not card.get("dynamics") and arc.get("dynamics_curve"):
                entry["inherited"]["dynamics"] = "scene_arc"
            if not card.get("silence") and arc.get("silence_plan"):
                entry["inherited"]["silence"] = "scene_arc"
            if not card.get("density") and arc.get("density_curve"):
                entry["inherited"]["density"] = "scene_arc"
        if card.get("matrix_override"):
            entry["matrix_override"] = card["matrix_override"]
        packet["cuts"].append(entry)
    return packet, validation


def _humanize(token: str) -> str:
    return re.sub(r"[_\-]+", " ", str(token)).strip()


def _generation_safe_event(text: str) -> str:
    """must_hear events are written for takes and post; conditional tails like `if native` or `if present`
    are review instructions, not generatable content. Generation prompts must not carry them — a native
    take cannot be conditioned on itself, and the phrase reads as noise to the model."""
    cleaned = _humanize(text)
    cleaned = re.sub(r"[,;\s]+if (native|present)\b[^,;]*", "", cleaned, flags=re.I).strip()
    return cleaned


def _prompt_clause(card: dict, cues: dict[str, dict]) -> str:
    """Short generation-safe positive-first audio clause. Frame-exact lead/tolerance values never go here;
    they stay in the post brief unless model facts prove control (not available to this compiler)."""
    parts: list[str] = []
    focus = str(card.get("sonic_focus") or "")
    if focus and focus != "silence" and focus in cues:
        desc = _humanize((cues[focus].get("description") or "").strip())
        if desc:
            parts.append(desc)
    elif focus == "silence":
        parts.append("near silence, only faint room tone")
    foreground = (card.get("layers") or {}).get("foreground") or []
    for item in foreground[:2]:
        if isinstance(item, dict):
            desc = _humanize((cues.get(item.get("cue"), {}) or {}).get("description") or item.get("function") or "")
            if desc and desc not in parts:
                parts.append(desc)
    events = []
    for event in (card.get("must_hear") or [])[:3]:
        if isinstance(event, dict) and event.get("event"):
            text = _generation_safe_event(event["event"])
            if not text:
                continue
            quality = str(event.get("quality") or "").strip()
            events.append(f"{text} ({quality})" if quality else text)
    if events:
        parts.append("; ".join(events))
    removals = {str(r.get("layer")) for r in (card.get("must_remove") or []) if isinstance(r, dict)}
    negatives = []
    if "speech" in removals:
        negatives.append("no speech")
    if "music" in removals:
        negatives.append("no music")
    if "crowd" in removals:
        negatives.append("no crowd noise")
    if negatives:
        parts.append(", ".join(negatives))
    clause = "; ".join(p for p in parts if p)
    return clause[:400]


def _take_expectations(card: dict) -> dict:
    events = [e.get("event") for e in (card.get("must_hear") or []) if isinstance(e, dict) and e.get("event")]
    perf: dict = {"focus_ref": card.get("sonic_focus")}
    if events:
        perf["must_hear"] = events
    out: dict = {"sound_performance": perf}
    if card.get("take_acceptance"):
        out["sound_performance"]["take_acceptance"] = card["take_acceptance"]
    return out


def _post_brief(card: dict) -> dict:
    brief: dict = {"focus": card.get("sonic_focus")}
    silence = card.get("silence")
    if isinstance(silence, dict):
        if silence.get("target_s"):
            brief["silence_before_s"] = silence["target_s"]
        if silence.get("type"):
            brief["silence_type"] = silence["type"]
    removals = [r.get("layer") for r in (card.get("must_remove") or []) if isinstance(r, dict)]
    if removals:
        brief["must_remove"] = removals
        brief["must_remove_detail"] = card["must_remove"]
    if card.get("post_acceptance"):
        brief["post_acceptance"] = card["post_acceptance"]
    if card.get("post_notes"):
        brief["post_notes"] = card["post_notes"]
    transition = card.get("transition")
    if isinstance(transition, dict):
        brief["transition"] = transition.get("in") or transition.get("out")
        if transition.get("jl_role") and transition["jl_role"] != "none":
            brief["jl_role"] = transition["jl_role"]
    rhythm = card.get("rhythm")
    if isinstance(rhythm, dict):
        if rhythm.get("lead_ms"):
            brief["lead_ms"] = rhythm["lead_ms"]
        if rhythm.get("sync_events"):
            brief["sync_events"] = rhythm["sync_events"]
        if rhythm.get("relation_to_cut"):
            brief["relation_to_cut"] = rhythm["relation_to_cut"]
    if card.get("space"):
        brief["space"] = card["space"]
    if card.get("dynamics"):
        brief["dynamics"] = card["dynamics"]
    return brief


# ---------------------------------------------------------------- draft

def draft(project: Path, snd_path: Path | None, board_path: Path | None, route: str) -> dict:
    rows = load_board(board_path) if board_path else []
    cues: dict[str, dict] = {}
    sonic = None
    if snd_path and Path(snd_path).is_file():
        text = Path(snd_path).read_text(encoding="utf-8")
        cues = parse_cues(text)
        sonic, _err = extract_block(text)
    inferred = infer_priority(rows, sonic)
    times = cut_times(rows)

    scenes: dict[str, list[str]] = {}
    for row in rows:
        scenes.setdefault(scene_of(row["cut"].strip()), []).append(row["cut"].strip())
    arcs = []
    for scene, cuts in sorted(scenes.items()):
        starts = [times[c][0] for c in cuts if times.get(c, (None, None))[0] is not None]
        ends = [times[c][1] for c in cuts if times.get(c, (None, None))[1] is not None]
        arcs.append({"scene": scene,
                     "span_s": [min(starts) if starts else 0.0, max(ends) if ends else 0.0],
                     "sonic_thesis": "",
                     "audience_experience": "",
                     "_draft_note": "fill the thesis: what should the audience hear first, what disappears, how does pressure move"})
    cards = []
    for cut, info in sorted(inferred.items()):
        row = next((r for r in rows if r["cut"].strip() == cut), {})
        loc = re.sub(r"@v\d+.*$", "", (row.get("location") or "").strip())
        card = {"cut": cut,
                "priority_reasons": info["reasons"],
                "dramatic_function": "",
                "auditory_pov": {"mode": "objective", "subject": loc or scene_of(cut), "note": ""},
                "sonic_focus": "",
                "_priority_evidence": info["evidence"],
                "_draft_note": "pick exactly one sonic_focus cue or silence; fill must_hear/must_remove/silence/rhythm as needed"}
        cards.append(card)
    return {"schema": SCHEMA, "status": "draft", "consumable": False,
            "route": route, "scene_arcs": arcs, "sonic_motifs": [], "cut_sound_cards": cards, "voice_moments": [],
            "_cue_inventory": sorted(cues),
            "_note": "merge by hand into SND.md ## sonic-dramaturgy after sound-designer review; this file is never consumable"}


# ---------------------------------------------------------------- report

def check_report(project: Path, snd_path: Path | None, listening_path: Path, media_path: Path | None,
                 strict: bool) -> dict:
    findings: list[dict] = []

    def add(code: str, severity: str, target: str, message: str) -> None:
        if strict and code in STRICT_ERROR_CODES and severity in ("warning", "info"):
            severity = "error"
        findings.append(_finding(code, severity, target, message))

    path = Path(listening_path)
    if not path.is_file():
        add("SD11", "warning", str(listening_path), "listening-report-v1 file is missing")
        return _result(findings, sonic=None, msc_status="not_evaluated")
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        add("SD11", "warning", str(listening_path), f"listening report is not readable JSON: {error}")
        return _result(findings, sonic=None, msc_status="not_evaluated")
    if report.get("schema") != REPORT_SCHEMA:
        add("SD11", "warning", str(listening_path), f"schema must be {REPORT_SCHEMA}")
    for key in ("media", "reviewer", "scene_entries", "entries", "summary", "blocking_failures"):
        if key not in report:
            add("SD11", "warning", str(listening_path), f"missing required key: {key}")

    media = report.get("media") or {}
    duration = media.get("duration_s") if _is_num(media.get("duration_s")) else None
    if media_path and Path(media_path).is_file():
        actual = sha_file(media_path)
        if media.get("sha256") and media["sha256"] != actual:
            add("SD14", "warning", str(listening_path),
                "media sha256 in the report does not match the current media file; the report is stale")
    reviewer = report.get("reviewer") or {}
    ranges = reviewer.get("listened_ranges_s") or []
    if duration is not None and isinstance(ranges, list) and ranges:
        covered = sorted((r for r in ranges if _valid_range(r)), key=lambda r: r[0])
        cursor = 0.0
        for a, b in covered:
            if a > cursor + 0.05:
                break
            cursor = max(cursor, b)
        if cursor < duration - 0.5:
            add("SD11", "warning", str(listening_path),
                f"listened ranges cover {cursor:.1f}s of {duration:.1f}s; the unlistened tail is unverified")
    elif duration is not None:
        add("SD11", "warning", str(listening_path), "no listened_ranges_s recorded")

    # coverage vs SND cards and scene arcs
    sonic = None
    if snd_path and Path(snd_path).is_file():
        sonic, _err = extract_block(Path(snd_path).read_text(encoding="utf-8"))
    if sonic and sonic.get("schema") == SCHEMA:
        entries = {e.get("cut"): e for e in report.get("entries") or [] if isinstance(e, dict)}
        for card in sonic.get("cut_sound_cards") or []:
            if not isinstance(card, dict):
                continue
            cut = card.get("cut")
            if cut not in entries:
                add("SD11", "warning", str(listening_path), f"priority cut {cut} has no listening entry")
            elif card.get("post_acceptance") and not entries[cut].get("post_acceptance_results"):
                add("SD11", "warning", str(listening_path), f"{cut} is missing post_acceptance_results")
        scene_entries = {e.get("scene"): e for e in report.get("scene_entries") or [] if isinstance(e, dict)}
        for arc in sonic.get("scene_arcs") or []:
            if not isinstance(arc, dict):
                continue
            scene = arc.get("scene")
            entry = scene_entries.get(scene)
            if entry is None:
                add("SD11", "warning", str(listening_path), f"scene {scene} has no scene entry")
                continue
            needs_sound_only = bool(arc.get("silence_plan")) or any(
                isinstance(c, dict) and scene_of(str(c.get("cut", ""))) == scene
                and any(r in ("silence", "acoustic_event") for r in (c.get("priority_reasons") or []))
                for c in sonic.get("cut_sound_cards") or [])
            so = entry.get("sound_only") or {}
            if needs_sound_only and not so.get("performed"):
                add("SD11", "warning", str(listening_path),
                    f"scene {scene} has silence/acoustic priority design but sound_only was not performed")

    # SD12: open fail/conditional without fixed/waived resolution
    def scan_verdicts(obj: dict, target: str) -> None:
        for key in ("focus_match", "arc_verdict", "dynamics_verdict"):
            verdict = obj.get(key)
            if verdict in ("fail", "conditional"):
                res = obj.get("resolution") or {}
                if res.get("status") not in ("fixed", "waived"):
                    add("SD12", "error", target, f"{key} is {verdict} without a fixed/waived resolution")
        for key in ("silence", "rhythm", "space", "voice", "dynamics"):
            sub = obj.get(key)
            if isinstance(sub, dict) and sub.get("verdict") in ("fail", "conditional"):
                res = sub.get("resolution") or obj.get("resolution") or {}
                if res.get("status") not in ("fixed", "waived"):
                    add("SD12", "error", target, f"{key} verdict is {sub['verdict']} without a fixed/waived resolution")
        for item in obj.get("post_acceptance_results") or []:
            if isinstance(item, dict) and item.get("verdict") in ("fail", "conditional"):
                res = item.get("resolution") or obj.get("resolution") or {}
                if res.get("status") not in ("fixed", "waived"):
                    add("SD12", "error", target, f"post acceptance {str(item.get('condition'))[:60]!r} is {item['verdict']} and unresolved")

    for entry in report.get("entries") or []:
        if isinstance(entry, dict):
            scan_verdicts(entry, f"entries.{entry.get('cut')}")
    for entry in report.get("scene_entries") or []:
        if isinstance(entry, dict):
            scan_verdicts(entry, f"scene_entries.{entry.get('scene')}")
            so = entry.get("sound_only") or {}
            if isinstance(so, dict) and so.get("verdict") in ("fail", "conditional"):
                res = so.get("resolution") or entry.get("resolution") or {}
                if res.get("status") not in ("fixed", "waived"):
                    add("SD12", "error", f"scene_entries.{entry.get('scene')}", "sound_only verdict is unresolved")
    return _result(findings, sonic=sonic, msc_status="not_evaluated")


# ---------------------------------------------------------------- CLI

def _print(findings: list[dict], as_json: bool, extra: dict | None = None) -> None:
    if as_json:
        print(json.dumps({"findings": findings, **(extra or {})}, ensure_ascii=False, indent=2))
    elif findings:
        for f in findings:
            print(f"{f['severity']} {f['code']} {f['target']}: {f['message']}")
    else:
        print("sonic-dramaturgy OK")


def _default(project: Path, rel: str) -> Path:
    return project / rel


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("draft", "validate", "compile", "report"):
        p = sub.add_parser(name)
        p.add_argument("--project", type=Path, required=True)
        p.add_argument("--snd", type=Path, default=None)
        p.add_argument("--board", type=Path, default=None)
        p.add_argument("--msc", type=Path, default=None)
        p.add_argument("--route", default="unknown", choices=ROUTES)
        p.add_argument("--strict", action="store_true")
        p.add_argument("--json", action="store_true", dest="as_json")
        p.add_argument("--out", type=Path, default=None)
        p.add_argument("--listening", type=Path, default=None)
        p.add_argument("--media", type=Path, default=None)
    args = parser.parse_args(argv)

    project = args.project.resolve()
    snd = args.snd if args.snd and args.snd.is_absolute() else (project / args.snd if args.snd else _default(project, "02_bible/SND.md"))
    board = args.board if args.board and args.board.is_absolute() else (project / args.board if args.board else _default(project, "04_board/index.csv"))
    board = board if board.is_file() else None

    if args.command == "draft":
        result = draft(project, snd if snd.is_file() else None, board, args.route)
        out = args.out or (project / "04_board/direction/sonic-dramaturgy-draft.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"draft written: {out} (consumable:false - merge by hand into SND.md after review)")
        return 0

    if args.command == "validate":
        if not snd.is_file():
            print(f"error: SND not found: {snd}", file=sys.stderr)
            return 2
        result = validate(project, snd, board, args.msc, args.route, args.strict)
        _print(result["findings"], args.as_json, {"errors": result["errors"], "warnings": result["warnings"], "msc_status": result["msc_status"]})
        return 2 if result["errors"] else 0

    if args.command == "compile":
        if mode() == "off":
            print("CP2_SONIC_DRAMATURGY=off: no compile output written")
            return 0
        if not snd.is_file():
            print(f"error: SND not found: {snd}", file=sys.stderr)
            return 2
        packet, validation = compile_packet(project, snd, board, args.msc, args.route, args.strict)
        if args.strict and validation["errors"]:
            print(f"strict errors present; compile not written ({validation['errors']} errors)", file=sys.stderr)
            _print(validation["findings"], args.as_json)
            return 2
        out = args.out or (project / "04_board/direction/sonic-dramaturgy-compile.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"compile written: {out} consumable={packet['consumable']} cuts={len(packet['cuts'])}")
        return 0

    # report
    listening = args.listening or (project / "post/qa/listening-report-v1.json")
    result = check_report(project, snd if snd.is_file() else None, listening, args.media, args.strict)
    _print(result["findings"], args.as_json, {"errors": result["errors"], "warnings": result["warnings"]})
    return 2 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
