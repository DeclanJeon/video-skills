#!/usr/bin/env python3
"""Shared reader for SYN / PLT / SCR story documents (DES-70).

Registries live in the repo-level ``references/`` directory so every script reads the same vocabulary.
Nothing here judges quality; ``story_lint.py`` and ``directing_compiler.py`` build on these readers.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REFERENCES = Path(__file__).resolve().parents[2] / "references"
BEAT_REGISTRY = REFERENCES / "story-beat-functions.yaml"
STRUCTURE_PROFILES = REFERENCES / "story-structure-profiles.yaml"
CLICHE_GUARD = REFERENCES / "cliche-guard.yaml"


def load_cliche_guard(path: Path | None = None) -> dict[str, Any]:
    target = path or CLICHE_GUARD
    if not target.is_file():
        return {"global_patterns": [], "genre_overrides": {}}
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {"global_patterns": [], "genre_overrides": {}}


def load_beat_registry(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Return ``{function id: entry}`` in file order."""
    data = yaml.safe_load((path or BEAT_REGISTRY).read_text(encoding="utf-8"))
    return {item["id"]: item for item in data["functions"]}


def load_structure_profiles(path: Path | None = None) -> dict[str, Any]:
    return yaml.safe_load((path or STRUCTURE_PROFILES).read_text(encoding="utf-8"))


def length_tier(duration_s: float | None, serial: bool = False) -> str | None:
    """Tier name for a runtime in seconds; ``None`` when the runtime is unknown. A boundary belongs to the shorter tier."""
    if serial:
        return "serial"
    if duration_s is None:
        return None
    tiers = load_structure_profiles()["tiers"]
    for name in ("micro", "short", "mid", "long"):
        if duration_s <= tiers[name]["max_s"]:
            return name
    return "long"


# ---------------------------------------------------------------- story mode (DES-71 §2.7)

NO_STORY_ROUTES = {"R-CAPTION-ONLY", "R-BRANDED-SHORTS-EDIT", "R-LONG-TO-SHORTS", "R-DUB-LOCALIZE", "R-REMIX-SHORTS"}
ARGUMENT_ROUTES = {"R-NARRATION", "R-CODE-MOTION"}
ARGUMENT_FORMATS = {"short_doc", "explainer"}
STORY_MODES = ("drama", "argument", "ad", "mv", "none")


def story_mode_of(route: str | None, overlays: list[str], formats: list[str]) -> tuple[str, str]:
    """``(mode, rule)``: ad > none > mv > argument > drama. The rule names what decided it (``default`` when nothing did)."""
    if "O-AD" in (overlays or []) or "cf" in (formats or []):
        return "ad", "overlay:O-AD" if "O-AD" in (overlays or []) else "format:cf"
    if route in NO_STORY_ROUTES:
        return "none", f"route:{route}"
    if route == "R-MV":
        return "mv", f"route:{route}"
    if route in ARGUMENT_ROUTES:
        return "argument", f"route:{route}"
    hit = sorted(set(formats or []) & ARGUMENT_FORMATS)
    if hit:
        return "argument", f"format:{hit[0]}"
    return "drama", f"route:{route}" if route else "default"


# ---------------------------------------------------------------- document model

STORY_DIRS = ("01_story", "01_script")
_HEADING = re.compile(r"^#{1,6}\s", re.M)
_BEAT_HEAD = re.compile(r"^#{1,6}\s*(B\d{2})\b", re.M)
_SCENE_HEAD = re.compile(r"^#{1,6}\s*(S\d{2})\b", re.M)
_KEY_LINE = re.compile(r"^\s*([a-z_]+)\s*[:：]\s*(.*?)\s*$")
_VALUE = re.compile(r"^\s*(?P<axis>.+?)\s+(?P<a>\+/-|\+-|[+\-±])\s*(?:→|->)\s*(?P<b>\+/-|\+-|[+\-±])\s*$")
_RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*[-–~]\s*(\d+(?:\.\d+)?)")
_SETUP_REF = re.compile(r"\b(plants|pays)\s+(SP-\d+)", re.I)


@dataclass(frozen=True)
class ValueShift:
    axis: str
    start: str
    end: str


@dataclass(frozen=True)
class Beat:
    id: str
    order: int
    fields: dict[str, str]
    value: ValueShift | None
    function: str | None
    window: str | None
    scene: str | None
    t: tuple[float, float] | None
    link: str | None
    setup_refs: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class SceneHead:
    id: str
    goal: str | None
    obstacle: str | None
    turn_beat: str | None


@dataclass
class StoryDocs:
    syn_path: Path | None = None
    plt_path: Path | None = None
    scr_path: Path | None = None
    story_core: dict | None = None
    story_core_error: str | None = None
    voice_profiles: dict[str, dict[str, Any]] = field(default_factory=dict)
    voice_profiles_error: str | None = None
    beats: list[Beat] = field(default_factory=list)
    duplicate_beats: list[str] = field(default_factory=list)
    setups: list[dict] = field(default_factory=list)
    subplot_weave: list[dict[str, str]] = field(default_factory=list)
    ensemble_threads: list[dict[str, str]] = field(default_factory=list)
    scenes: dict[str, SceneHead] = field(default_factory=dict)
    scene_texts: dict[str, str] = field(default_factory=dict)
    dialogue_intents: dict[str, str] = field(default_factory=dict)
    dialogue_entries: list[dict[str, Any]] = field(default_factory=list)
    scr_cuts: list[dict[str, Any]] = field(default_factory=list)
    speech_timing: list[dict[str, Any]] = field(default_factory=list)


def _charge(raw: str) -> str:
    return "±" if raw in ("+-", "+/-", "±") else raw


def parse_value(raw: str) -> ValueShift | None:
    """``<axis> <charge> → <charge>`` with charge in ``+``, ``-``, ``±`` (``+-`` is read as ``±``)."""
    m = _VALUE.match(raw or "")
    if not m:
        return None
    return ValueShift(m.group("axis").strip(), _charge(m.group("a")), _charge(m.group("b")))


def parse_story_core(text: str) -> tuple[dict | None, str | None]:
    """First fenced JSON block after the ``story_core`` heading. ``(None, None)`` means the block is absent."""
    head = re.search(r"^#{1,6}\s*story_core\b", text or "", re.M)
    if not head:
        return None, None
    nxt = _HEADING.search(text, head.end())
    body = text[head.end(): nxt.start() if nxt else len(text)]
    fence = re.search(r"```json\s*\n(.*?)\n```", body, re.S)
    if not fence:
        return None, "story_core JSON: no ```json block under the story_core heading"
    try:
        data = json.loads(fence.group(1))
    except json.JSONDecodeError as exc:
        return None, f"story_core JSON: {exc.msg} (line {exc.lineno})"
    if not isinstance(data, dict):
        return None, "story_core JSON: top level must be an object"
    return data, None


def _section_bodies(text: str, head: re.Pattern[str]) -> list[tuple[str, str]]:
    """``(id, body)`` pairs in document order; a body ends at the next heading of any level."""
    out = []
    for m in head.finditer(text):
        nxt = _HEADING.search(text, m.end())
        out.append((m.group(1), text[m.end(): nxt.start() if nxt else len(text)]))
    return out


def parse_plt(text: str) -> tuple[list[Beat], list[str]]:
    beats: list[Beat] = []
    seen: set[str] = set()
    dups: list[str] = []
    for bid, body in _section_bodies(text or "", _BEAT_HEAD):
        if bid in seen:
            dups.append(bid)
            continue
        seen.add(bid)
        fields: dict[str, str] = {}
        for line in body.splitlines():
            m = _KEY_LINE.match(line)
            if m and m.group(1) not in fields:
                fields[m.group(1)] = m.group(2)
        rng = _RANGE.search(fields.get("t", ""))
        beats.append(Beat(
            id=bid, order=len(beats), fields=fields,
            value=parse_value(fields.get("value", "")),
            function=fields.get("function") or None,
            window=fields.get("window") or None,
            scene=fields.get("scene") or None,
            t=(float(rng.group(1)), float(rng.group(2))) if rng else None,
            link=fields.get("link") or None,
            setup_refs=tuple((k.lower(), v) for k, v in _SETUP_REF.findall(fields.get("setup_payoff", ""))),
        ))
    return beats, dups


def parse_setups(text: str) -> list[dict]:
    head = re.search(r"^#{1,6}\s*setups\b", text or "", re.M)
    if not head:
        return []
    nxt = _HEADING.search(text, head.end())
    body = text[head.end(): nxt.start() if nxt else len(text)]
    rows = []
    for line in body.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5 or not re.fullmatch(r"SP-\d+", cells[0]):
            continue
        cells += [""] * (6 - len(cells))
        rows.append({"id": cells[0], "kind": cells[1], "plant": cells[2], "payoff": cells[3], "method": cells[4], "thr": cells[5]})
    return rows


def parse_scr(text: str) -> tuple[dict[str, SceneHead], dict[str, str]]:
    scenes: dict[str, SceneHead] = {}
    for sid, body in _section_bodies(text or "", _SCENE_HEAD):
        got: dict[str, str] = {}
        for line in body.splitlines():
            m = re.match(r"^\s*(목표|장애|전환)\s*[:：]\s*(.*?)\s*$", line)
            if m and m.group(1) not in got:
                got[m.group(1)] = m.group(2)
        beat = re.search(r"B\d{2}", got.get("전환", ""))
        scenes[sid] = SceneHead(sid, got.get("목표") or None, got.get("장애") or None, beat.group(0) if beat else None)
    intents: dict[str, str] = {}
    last: str | None = None
    for line in (text or "").splitlines():
        d = re.match(r"^\s*-\s*(D\d{3})\s*:", line)
        if d:
            last = d.group(1)
            continue
        m = re.match(r"^\s*의도\s*[:：]\s*(.*?)\s*$", line)
        if m and last and last not in intents:
            intents[last] = m.group(1)
    return scenes, intents


def scene_dialogue(text: str) -> dict[str, list[tuple[str, str]]]:
    """``{scene id: [(Dnnn, original line text)]}`` in document order."""
    out: dict[str, list[tuple[str, str]]] = {}
    for sid, body in _section_bodies(text or "", _SCENE_HEAD):
        out[sid] = [(m.group(1), m.group(2).strip()) for m in re.finditer(r"^\s*-\s*(D\d{3})\s*:\s*(\S.*)$", body, re.M)]
    return out


def find_story_file(project: Path, pattern: str) -> Path | None:
    for d in STORY_DIRS:
        base = project / d
        if base.is_dir():
            hits = sorted(p for p in base.glob(pattern) if p.is_file())
            if hits:
                return hits[0]
    return None


def _read(path: Path | None) -> str:
    if path is None:
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def parse_voice_profiles(text: str) -> tuple[dict[str, dict[str, Any]], str | None]:
    """First fenced JSON block under ``## voice_profiles``. Missing block returns ``({}, None)``."""
    head = re.search(r"^#{1,6}\s*voice_profiles\b", text or "", re.M)
    if not head:
        return {}, None
    nxt = _HEADING.search(text, head.end())
    body = text[head.end(): nxt.start() if nxt else len(text)]
    fence = re.search(r"```json\s*\n(.*?)\n```", body, re.S)
    if not fence:
        return {}, "voice_profiles JSON: no ```json block under the voice_profiles heading"
    try:
        data = json.loads(fence.group(1))
    except json.JSONDecodeError as exc:
        return {}, f"voice_profiles JSON: {exc.msg} (line {exc.lineno})"
    if not isinstance(data, dict):
        return {}, "voice_profiles JSON: top level must be an object"
    return {str(k): v for k, v in data.items() if isinstance(v, dict)}, None


def parse_subplot_weave(text: str) -> list[dict[str, str]]:
    """Markdown table rows under ``## subplot_weave`` as ``[{header: value}]``."""
    head = re.search(r"^#{1,6}\s*subplot_weave\b", text or "", re.M)
    if not head:
        return []
    nxt = _HEADING.search(text, head.end())
    body = text[head.end(): nxt.start() if nxt else len(text)]
    headers: list[str] | None = None
    rows: list[dict[str, str]] = []
    for line in body.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r"[\s:\-]*", c) for c in cells):
            continue
        if headers is None:
            headers = cells
            continue
        if len(cells) < len(headers):
            cells += [""] * (len(headers) - len(cells))
        rows.append({headers[i]: cells[i] for i in range(len(headers))})
    return rows


_ACTION_CUT = re.compile(r"^\s*\[행동\s*(\d+(?:\.\d+)?)\s*s\]\s*(.*)$")
_TIMED_CUT = re.compile(r"^\s*\[컷\s*([^|\]]+)\|\s*(\d+(?:\.\d+)?)\s*[-–~]\s*(\d+(?:\.\d+)?)\s*s\s*(?:\|[^\]]*)?\]\s*(.*)$")
_TIME_SPAN = re.compile(r"\((\d+(?:\.\d+)?)\s*[-–~]\s*(\d+(?:\.\d+)?)\s*s\)")
_VO_MARKER = re.compile(r"(?:\bOFF\b|\bVO\b|오프|독백|내레이션|나레이션)", re.I)


def parse_scr_cuts(text: str) -> list[dict[str, Any]]:
    cuts: list[dict[str, Any]] = []
    for sid, body in _section_bodies(text or "", _SCENE_HEAD):
        lines = body.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            m1 = _ACTION_CUT.match(line)
            if m1:
                dur = float(m1.group(1))
                rest = m1.group(2).strip()
                span = _TIME_SPAN.search(rest)
                start, end = (float(span.group(1)), float(span.group(2))) if span else (None, None)
                cuts.append({"scene": sid, "start": start, "end": end, "duration": dur, "text": rest})
                i += 1
                continue
            m2 = _TIMED_CUT.match(line)
            if m2:
                start, end = float(m2.group(2)), float(m2.group(3))
                parts = [m2.group(4).strip()] if m2.group(4).strip() else []
                j = i + 1
                while j < len(lines) and lines[j].strip() and not lines[j].lstrip().startswith(("[", "-", "#")):
                    parts.append(lines[j].strip())
                    j += 1
                cuts.append({"scene": sid, "start": start, "end": end, "duration": end - start, "text": " ".join(parts)})
                i = j
                continue
            i += 1
    return cuts


def parse_dialogue_entries(text: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for sid, body in _section_bodies(text or "", _SCENE_HEAD):
        last: dict[str, Any] | None = None
        for line in body.splitlines():
            d = re.match(r"^\s*-\s*(D\d{3})\s*:\s*(\S.*)$", line)
            if d:
                last = {"scene": sid, "id": d.group(1), "text": d.group(2).strip(), "speaker": None, "meta": "", "is_vo": False}
                entries.append(last)
                continue
            m = re.match(r"^\s*(?:전달\s*메타|meta)\s*[:：]\s*(.*?)\s*$", line, re.I)
            if m and last is not None and not last["meta"]:
                meta = m.group(1)
                last["meta"] = meta
                speaker = re.split(r"[/|]", meta, maxsplit=1)[0].strip()
                last["speaker"] = speaker or None
                last["is_vo"] = bool(_VO_MARKER.search(meta))
    return entries


def parse_speech_timing(text: str) -> list[dict[str, Any]]:
    fence = re.search(r"```speech-timing\s*\n(.*?)\n```", text or "", re.S)
    if not fence:
        return []
    try:
        data = json.loads(fence.group(1))
    except json.JSONDecodeError:
        return []
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


def parse_ensemble_threads(text: str) -> list[dict[str, str]]:
    """Markdown table rows under ``## ensemble_threads`` (DES-99)."""
    head = re.search(r"^#{1,6}\s*ensemble_threads\b", text or "", re.M)
    if not head:
        return []
    nxt = _HEADING.search(text, head.end())
    body = text[head.end(): nxt.start() if nxt else len(text)]
    headers: list[str] | None = None
    rows: list[dict[str, str]] = []
    for line in body.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r"[\s:\-]*", c) for c in cells):
            continue
        if headers is None:
            headers = cells
            continue
        if len(cells) < len(headers):
            cells += [""] * (len(headers) - len(cells))
        rows.append({headers[i]: cells[i] for i in range(len(headers))})
    return rows


def load_story(project: Path) -> StoryDocs:
    docs = StoryDocs(syn_path=find_story_file(project, "SYN*.md"), plt_path=find_story_file(project, "PLT*.md"), scr_path=find_story_file(project, "SCR*.md"))
    syn_text = _read(docs.syn_path)
    docs.story_core, docs.story_core_error = parse_story_core(syn_text)
    docs.voice_profiles, docs.voice_profiles_error = parse_voice_profiles(syn_text)
    plt_text = _read(docs.plt_path)
    docs.beats, docs.duplicate_beats = parse_plt(plt_text)
    docs.setups = parse_setups(plt_text)
    docs.subplot_weave = parse_subplot_weave(plt_text)
    docs.ensemble_threads = parse_ensemble_threads(plt_text)
    scr_text = _read(docs.scr_path)
    docs.scenes, docs.dialogue_intents = parse_scr(scr_text)
    docs.scene_texts = {sid: body for sid, body in _section_bodies(scr_text, _SCENE_HEAD)}
    docs.dialogue_entries = parse_dialogue_entries(scr_text)
    docs.scr_cuts = parse_scr_cuts(scr_text)
    docs.speech_timing = parse_speech_timing(scr_text)
    return docs
