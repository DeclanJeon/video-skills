"""Read a project's artifacts into comparable fragments (DES-96). Read-only, no judgement."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
SCENE_HEAD = re.compile(r"^#{1,6}\s*(S\d+)\b")
BEAT_HEAD = re.compile(r"^#{1,6}\s*(B\d+)\b")
DIALOGUE = re.compile(r"^\s*-\s*(D\d{3,})\s*[:：]\s*(\S.*)$")
# SYN sections that are about the document, not about the story.
SYN_META = re.compile(r"피치|비교|대안|입력|핀|메타|참고|레퍼런스|승인|변경|체크|검증|점검|logline_check", re.I)
# Scene contract heads: intent, not something the screen has to show.
SCENE_HEADS = re.compile(r"^(?:[-*]\s*)?(?:목표|장애|전환|meta|goal|obstacle|turn)\s*[:：]", re.I)
ASSET = re.compile(r"^((?:CHR|WRD|LOC|ENV|PRP|SET)-[0-9A-Za-z_]+)(?:@v\d+)?(?:#[\w.\-]+)?$")
NO_ASSET = re.compile(r"^(?:none\b.*|n/a|[—\-]|NAR\b.*)?$", re.I)
# sections after the scenes that describe the document rather than the screen
SCR_META = re.compile(r"패키징|플랫폼|화면비|가정|확인|제작|가이드|guide|추정|메모|메타|참고|검증|체크|점검|변경|부록|노트|QA|분량|타이밍|주의|승인", re.I)
ASSET_COLUMNS = ("characters_visible", "speakers_onscreen", "wardrobe", "location", "props")
# Columns that describe what is on screen. Bookkeeping columns (sheet, gen, adopted_take …) are
# written by later stages and must not invalidate earlier verdicts.
DOSSIER_COLUMNS = ("beats", "dialogue_text", "characters_visible", "speakers_onscreen", "speakers_offscreen",
                   "wardrobe", "location", "props", "performance", "emotion_tag", "scene_note", "note",
                   "cut_motive", "caption_overlay", "end_state", "crop", "panel_scale", "shot_size",
                   "camera_motion", "vfx", "sfx", "join_relation", "camera", "lighting", "look", "state_in",
                   "state_out", "makeup_rule", "extras_rule")
PANEL_DIRS = ("05_sheet/IMG", "05_sheet/images", "05_sheet/images/panels", "05_sheet/panels", "05_panels")
PIN = re.compile(r"@v\d+")
# where character sheets and asset reference images live
REF_DIRS = ("05_sheet/REF", "05_sheet/refs", "05_sheet/ref", "05_sheet/references",
            "05_sheet/characters", "02_assets", "02_bible")
RETIRED = re.compile(r"^(?:\.history|alt|rejected|superseded|_old.*|_orig)$")
VISUAL_ASSET = re.compile(r"^(?:CHR|WRD|LOC|ENV|PRP|SET)-[0-9A-Za-z_]+$")


@dataclass(frozen=True)
class Fragment:
    id: str
    text: str
    file: str


@dataclass
class Scene:
    id: str
    head: Fragment
    atoms: list[Fragment] = field(default_factory=list)
    dialogue: dict[str, str] = field(default_factory=dict)
    full: Fragment | None = None


@dataclass
class Beat:
    fragment: Fragment
    scenes: list[str]


@dataclass
class Cut:
    id: str
    scene: str
    row: dict
    dossier: Fragment
    assets: list[str]
    beats: list[str]
    panels: list[str]
    bad_refs: list[str] = field(default_factory=list)


@dataclass
class Model:
    root: Path
    claims: list[Fragment] = field(default_factory=list)
    beats: dict[str, Beat] = field(default_factory=dict)
    scenes: dict[str, Scene] = field(default_factory=dict)
    cuts: list[Cut] = field(default_factory=list)
    assets: dict[str, Fragment] = field(default_factory=dict)
    missing_docs: list[str] = field(default_factory=list)
    unread: dict[str, list[str]] = field(default_factory=dict)   # document -> content the parser could not place
    ref_images: dict[str, list[Path]] = field(default_factory=dict)
    documents: list[Fragment] = field(default_factory=list)      # world, direction and conti documents
    prompts: list[Fragment] = field(default_factory=list)        # newest revision of each generation prompt


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return ""


def rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def story_doc(root: Path, prefix: str) -> Path | None:
    """Newest revision: SCR.md, SCR-v2.md … (highest number wins)."""
    found: list[tuple[int, str, Path]] = []
    for folder in ("01_story", "story"):
        for path in (root / folder).glob(f"{prefix}*.md"):
            match = re.fullmatch(rf"{prefix}(?:[-_]v?(\d+))?", path.stem)
            if match:
                found.append((int(match.group(1) or 0), path.name, path))
    return max(found)[2] if found else None


def sections(text: str, head: re.Pattern[str]) -> list[tuple[str, str, list[str]]]:
    """(id, heading line, body lines). A section ends at the next heading of the same or higher level."""
    out: list[tuple[str, str, list[str]]] = []
    current: list | None = None
    level = 0
    for line in text.splitlines():
        heading = HEADING.match(line)
        match = head.match(line)
        if match:
            current = [match.group(1), line, []]
            level = len(heading.group(1)) if heading else 0
            out.append(current)  # type: ignore[arg-type]
        elif heading and current and len(heading.group(1)) <= level:
            current = None
        elif current:
            current[2].append(line)
    return [(a, b, c) for a, b, c in out]


def clean(line: str) -> str:
    return re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", line).strip().strip("*").strip()


def has_text(value: str) -> bool:
    return bool(re.search(r"\w", value))


def unread_content(text: str, prefix: str) -> list[str]:
    """Anything that would silently drop out of review: broken fences, duplicate ids, orphan sections."""
    problems: list[str] = []
    fences = sum(1 for line in text.splitlines() if line.lstrip().startswith("```"))
    if fences % 2:
        problems.append("unclosed code fence")
    head = {"PLT": BEAT_HEAD, "SCR": SCENE_HEAD}.get(prefix)
    if head is None:
        return problems
    ids = [m.group(1) for m in map(head.match, text.splitlines()) if m]
    problems += [f"duplicate heading {i}" for i in dict.fromkeys(ids) if ids.count(i) > 1]
    if prefix != "SCR":
        return problems
    spoken = [m.group(1) for m in map(DIALOGUE.match, text.splitlines()) if m]
    problems += [f"duplicate dialogue id {i}" for i in dict.fromkeys(spoken) if spoken.count(i) > 1]
    level, inside, orphan, seen, fenced = 0, False, None, 0, False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        heading = None if fenced else HEADING.match(line)
        if heading and SCENE_HEAD.match(line):
            level, inside, orphan, seen = len(heading.group(1)), True, None, 1
        elif heading and seen and len(heading.group(1)) <= level:
            inside = False
            orphan = None if SCR_META.search(heading.group(2)) else heading.group(2)
        elif not fenced and not inside and has_text(line):
            if orphan:
                problems.append(f"section outside any scene: {orphan}")
                orphan = None
            elif not seen and DIALOGUE.match(line):
                problems.append("dialogue before the first scene")
    return problems


def content_lines(lines: list[str]) -> list[str]:
    out, fenced = [], False
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        stripped = line.strip()
        if fenced or not stripped or HEADING.match(line) or re.fullmatch(r"[|\-:\s]+", stripped):
            continue
        out.append(stripped)
    return out


def _leaves(value, prefix: str = ""):
    if isinstance(value, dict):
        for key, child in value.items():
            if key not in ("story_contract", "logline_check"):
                yield from _leaves(child, f"{prefix}.{key}" if prefix else str(key))
    elif isinstance(value, list):
        for child in value:
            yield from _leaves(child, prefix)
    elif isinstance(value, str) and value.strip():
        yield f"{prefix}: {value.strip()}"


def parse_claims(text: str, file: str) -> list[Fragment]:
    texts: list[str] = []
    heading, fence = "", None
    for line in text.splitlines():
        if fence is not None:
            if line.lstrip().startswith("```"):
                if fence[0] == "json" and not SYN_META.search(heading):
                    try:
                        data = json.loads("\n".join(fence[1]))
                        texts.extend(_leaves(data))
                    except ValueError:
                        texts.extend(x.strip() for x in fence[1] if has_text(x))
                fence = None
            else:
                fence[1].append(line)
            continue
        if line.lstrip().startswith("```"):
            fence = [line.strip().strip("`").strip(), []]
            continue
        match = HEADING.match(line)
        if match:
            if len(match.group(1)) >= 2:
                heading = match.group(2)
            continue
        value = clean(line)
        # text before the first section is the document header (format, input pins)
        if not heading or SYN_META.search(heading) or not has_text(value) or re.fullmatch(r"[|\-:\s]+", value):
            continue
        texts.append(value)
    return [Fragment(f"SYN-{i:02d}", t, file) for i, t in enumerate(dict.fromkeys(texts), 1)]


def parse_beats(text: str, file: str) -> dict[str, Beat]:
    out: dict[str, Beat] = {}
    for bid, head, lines in sections(text, BEAT_HEAD):
        body = "\n".join(content_lines(lines))
        full = f"{clean(head.lstrip('#'))}\n{body}".strip()
        out[bid] = Beat(Fragment(bid, full, file), list(dict.fromkeys(re.findall(r"\bS\d{2,}\b", full))))
    return out


def parse_scenes(text: str, file: str) -> dict[str, Scene]:
    out: dict[str, Scene] = {}
    for sid, head, lines in sections(text, SCENE_HEAD):
        scene = Scene(sid, Fragment(sid, clean(head.lstrip("#")), file))
        for line in content_lines(lines):
            spoken = DIALOGUE.match(line)
            if spoken:
                scene.dialogue[spoken.group(1)] = spoken.group(2).strip()
                continue
            value = clean(line)
            if SCENE_HEADS.match(value):
                continue
            value = re.sub(r"^(?:지문|action)\s*[:：]\s*", "", value, flags=re.I)
            if has_text(value):
                scene.atoms.append(Fragment(f"{sid}-A{len(scene.atoms) + 1:02d}", value, file))
        parts = [scene.head.text, *(a.text for a in scene.atoms), *(f"{k}: {v}" for k, v in scene.dialogue.items())]
        scene.full = Fragment(sid, "\n".join(parts), file)
        out[sid] = scene
    return out


def asset_refs(row: dict) -> tuple[list[str], list[str]]:
    """(references, tokens that look like neither a reference nor "none")."""
    found: list[str] = []
    bad: list[str] = []
    for column in ASSET_COLUMNS:
        value = re.sub(r"\([^()]*\)?", "", row.get(column) or "")   # annotations: CHR-01@v1(손만)
        for token in re.split(r"[;,]", value):
            token = token.strip()
            match = ASSET.match(token)
            if match:
                found.append(match.group(1))
            elif not NO_ASSET.match(token):
                bad.append(f"{column}={token}")
    return list(dict.fromkeys(found)), bad


def asset_doc(root: Path, ref: str) -> Path | None:
    for folder in ("02_bible", "02_assets", "bible"):
        base = root / folder
        if not base.is_dir():
            continue
        direct = base / f"{ref}.md"
        if direct.is_file():
            return direct
        nested = sorted(p for p in base.rglob(f"{ref}.md") if ".history" not in p.parts)
        if nested:
            return nested[0]
    return None


def cut_notes(root: Path, cut: str) -> list[str]:
    """Sections and table rows of the conti/board documents that describe this cut."""
    token = re.compile(rf"(?<![\w-]){re.escape(cut)}(?!\d|-C)")
    notes: list[str] = []
    for path in [*sorted((root / "03_conti").glob("*.md")), *sorted((root / "04_board").glob("*.md"))]:
        collecting, level = False, 0
        for line in read(path).splitlines():
            heading = HEADING.match(line)
            if heading:
                if token.search(line):
                    collecting, level = True, len(heading.group(1))
                    notes.append(heading.group(2).strip())
                    continue
                if collecting and len(heading.group(1)) <= level:
                    collecting = False
            # sections headed by the cut, plus any list item or table row that names it
            if line.strip() and (collecting or token.search(line)):
                notes.append(line.strip())
    direction = root / "06_prompt/scene-direction.json"
    if direction.is_file():
        try:
            entry = json.loads(read(direction)).get("cuts", {}).get(cut)
        except (ValueError, AttributeError):
            entry = None
        if isinstance(entry, dict):
            notes.extend(f"{k}: {v}" for k, v in entry.items() if v)
    return notes


def parse_cuts(root: Path) -> list[Cut]:
    index = root / "04_board/index.csv"
    if not index.is_file():
        return []
    out: list[Cut] = []
    with index.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        cid = (row.get("cut") or "").strip()
        if not cid:
            continue
        lines = []
        for column in DOSSIER_COLUMNS:
            value = PIN.sub("", (row.get(column) or "").strip())
            if value and value != "{}" and not re.match(r"none\b|n/a$|—$", value, re.I):
                lines.append(f"{column}: {value}")
        lines.extend(PIN.sub("", n) for n in cut_notes(root, cid))
        panels = []
        for token in (row.get("panels") or "").split(";"):
            token = token.strip()
            if token:
                panels.append(f"{cid}-{token}" if re.fullmatch(r"P\d+", token) else token)
        refs, bad = asset_refs(row)
        out.append(Cut(cid, cid.split("-")[0], row, Fragment(cid, f"{cid}\n" + "\n".join(lines), "04_board/index.csv"),
                       refs, list(dict.fromkeys(re.findall(r"\bB\d+\b", row.get("beats") or ""))), panels, bad))
    return out


def sheet_cells(root: Path) -> list[tuple[str, dict]]:
    """(sheet name, cell) for every sidecar in the current sheet folder (not archived alternates)."""
    out: list[tuple[str, dict]] = []
    for sidecar in sorted((root / "05_sheet").glob("*.cells.json")):
        try:
            data = json.loads(read(sidecar))
            out.extend((sidecar.name.removesuffix(".cells.json"), cell) for cell in data["cells"])
        except (ValueError, KeyError, TypeError):
            out.append((sidecar.name.removesuffix(".cells.json"), {}))
    return out


def sheet_hash(root: Path, name: str) -> str:
    try:
        return str(json.loads(read(root / "05_sheet" / f"{name}.cells.json")).get("sheet_sha256") or "")
    except (ValueError, AttributeError):
        return ""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def panel_file(root: Path, panel: str, cells: list[tuple[str, dict]]) -> tuple[Path | None, str | None]:
    """The panel image the project is currently using, or why it cannot be decided."""
    candidates: list[Path] = []
    for _, cell in cells:
        if cell.get("panel") == panel and cell.get("image"):
            path = Path(cell["image"])
            path = path if path.is_absolute() else root / "05_sheet" / path
            if not path.resolve().is_relative_to(root) and "05_sheet" in path.parts:
                # sidecars store absolute paths; a moved project keeps the layout under 05_sheet
                path = root.joinpath(*path.parts[path.parts.index("05_sheet"):])
            if path.is_file() and path.resolve().is_relative_to(root):
                candidates.append(path)
    if not candidates:
        candidates = [p for d in PANEL_DIRS if (p := root / d / f"{panel}.png").is_file()]
    if not candidates:
        return None, "panel image is missing"
    if len({sha256_file(p) for p in candidates}) > 1:
        return None, "several different images claim this panel: " + ", ".join(rel(root, p) for p in candidates)
    return candidates[0], None


def reference_images(root: Path, ref: str) -> list[Path]:
    """Sheet/reference PNGs whose file or folder name carries the asset id."""
    token = re.compile(rf"(?<![0-9A-Za-z]){re.escape(ref)}(?![0-9A-Za-z])")
    found: list[Path] = []
    for folder in REF_DIRS:
        base = root / folder
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.png")):
            parts = path.relative_to(base).parts
            if not any(RETIRED.match(p) for p in parts) and any(token.search(p) for p in parts) and path not in found:
                found.append(path)
    return found


def newest_prompts(root: Path) -> list[Path]:
    """VPR-01.md, VPR-01-v2.md … : only the highest revision of each VPR/GEN is what gets generated."""
    newest: dict[str, tuple[int, Path]] = {}
    for path in sorted((root / "06_prompt").glob("*.md")):
        match = re.fullmatch(r"((?:VPR|GEN)-\d+)(?:-v(\d+))?", path.stem)
        if match and int(match.group(2) or 1) >= newest.get(match.group(1), (0, path))[0]:
            newest[match.group(1)] = (int(match.group(2) or 1), path)
    return [path for _, path in newest.values()]


def load(root: Path | str) -> Model:
    root = Path(root).resolve()
    model = Model(root)
    for prefix in ("SYN", "PLT", "SCR"):
        path = story_doc(root, prefix)
        if path is None:
            model.missing_docs.append(prefix)
            continue
        text, name = read(path), rel(root, path)
        model.unread[prefix] = unread_content(text, prefix)
        if prefix == "SYN":
            model.claims = parse_claims(text, name)
        elif prefix == "PLT":
            model.beats = parse_beats(text, name)
        else:
            model.scenes = parse_scenes(text, name)
    model.cuts = parse_cuts(root)
    # every asset the project defines, not only the ones the board happens to reference
    defined = [p.stem for p in sorted((root / "02_bible").glob("*.md")) if VISUAL_ASSET.match(p.stem)]
    for ref in dict.fromkeys([*(r for cut in model.cuts for r in cut.assets), *defined]):
        path = asset_doc(root, ref)
        if path is not None:
            model.assets[ref] = Fragment(ref, read(path).strip(), rel(root, path))
            model.ref_images[ref] = reference_images(root, ref)
    documents = [p for p in sorted((root / "02_bible").glob("*.md")) if not VISUAL_ASSET.match(p.stem)]
    documents += [*sorted((root / "03_conti").glob("*.md")), *sorted((root / "04_board").glob("*.md"))]
    for path in documents:
        text = read(path).strip()
        if text:
            model.documents.append(Fragment(path.stem, text, rel(root, path)))
    model.prompts = [Fragment(p.stem, read(p).strip(), rel(root, p)) for p in newest_prompts(root) if read(p).strip()]
    return model
