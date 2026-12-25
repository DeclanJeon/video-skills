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
# header lines that describe the file itself
SYN_HEADER = re.compile(r"^(?:형식|입력|핀|버전|상태|문서|작성|참고|레퍼런스|플랫폼|길이|분량)[^:：]{0,12}[:：]|^[A-Z]{3}(?:-\d+)?@v")
SCENE_HEADS = re.compile(r"^(?:[-*]\s*)?(?:목표|장애|전환|meta|goal|obstacle|turn)\s*[:：]", re.I)
ASSET = re.compile(r"^((?:CHR|WRD|LOC|ENV|PRP|SET)-[0-9A-Za-z_]+)(?:@v\d+)?(?:#[\w.\-]+)?$")
NO_ASSET = re.compile(r"^(?:none\b.*|n/a|[—\-]|NAR\b.*)?$", re.I)
# Sections after the scenes that describe the document rather than the screen. Matched on the whole
# shape of the heading: a meta word somewhere inside ("범인 확인") must not hide a story section.
SCR_META = re.compile(r"^(?:추정|메모|메타|참고|검증|체크|점검|변경|부록|QA|분량|타이밍|승인|플랫폼|제작 ?노트)"
                      r"|(?:가이드|메모|노트|추정량|패키징|확인 항목|비고|요약|고지)\s*(?:\([^()]*\))?\s*$", re.I)
SCR_DATA_FENCES = ("speech-timing", "json", "yaml")
ASSET_COLUMNS = ("characters_visible", "speakers_onscreen", "wardrobe", "location", "props")
# Everything on a board row is compared except bookkeeping that later stages write; an unknown column
# is content until proven otherwise.
BOOKKEEPING_COLUMNS = frozenset((
    "cut", "sheet", "gen", "adopted_take", "panels", "evidence_refs", "previs_ref", "t_start", "t_end", "episode",
    "voice_ref", "score_ref", "render_mode", "cut_audio_path", "has_speech", "bridge_strategy", "start_source",
    "native_music_mode", "post_music_mode", "safe_zone_ok", "flash_plan"))
# what a storyboard sheet prints or depends on: a change here makes the assembled sheet old
SHEET_COLUMNS = ("t_start", "t_end", "dialogue", "dialogue_text", "emotion_tag", "performance", "aspect", "crop",
                 "panel_scale", "camera")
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
    voices: list[str] = field(default_factory=list)      # offscreen speakers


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
    delivery_aspect: str = ""                                     # board header, used when a row has none
    loose_refs: list[Path] = field(default_factory=list)          # reference boards that name no asset
    raw: dict[str, str] = field(default_factory=dict)             # story documents as written
    documents: list[Fragment] = field(default_factory=list)      # world, direction and conti documents
    prompts: list[Fragment] = field(default_factory=list)        # newest revision of each generation prompt


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return ""


def rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


REVISION = re.compile(r"[-_]v(\d+)$")


def newest(paths) -> list[Path]:
    """CHR-01.md, CHR-01-v3.md …: one path per document, the highest revision."""
    found: dict[tuple[Path, str], tuple[int, str, Path]] = {}
    for path in paths:
        stem = path.name.removesuffix(".cells.json") if path.name.endswith(".cells.json") else path.stem
        match = REVISION.search(stem)
        key = (path.parent, REVISION.sub("", stem))
        rank = (int(match.group(1)) if match else 0, path.name, path)
        if key not in found or rank > found[key]:
            found[key] = rank
    return sorted(rank[2] for rank in found.values())


def base_name(path: Path) -> str:
    return REVISION.sub("", path.stem)


def story_doc(root: Path, prefix: str) -> Path | None:
    """Newest revision: SCR.md, SCR-v2.md … (highest number wins)."""
    found: list[tuple[int, str, Path]] = []
    for folder in ("01_story", "story"):
        for path in (root / folder).glob(f"{prefix}*.md"):
            match = re.fullmatch(rf"{prefix}(?:[-_]v?(\d+))?", path.stem)
            if match:
                found.append((int(match.group(1) or 0), path.name, path))
    return max(found)[2] if found else None


def outline(lines):
    """(line, heading match or None): a "#" line inside a code fence is a comment, not a heading."""
    fenced = False
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
        yield line, None if fenced else HEADING.match(line)


def sections(text: str, head: re.Pattern[str]) -> list[tuple[str, str, list[str]]]:
    """(id, heading line, body lines). A section ends at the next heading of the same or higher level."""
    out: list[tuple[str, str, list[str]]] = []
    current: list | None = None
    level = 0
    for line, heading in outline(text.splitlines()):
        match = head.match(line) if heading else None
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
    """Anything that would silently drop out of review: broken fence_lines, duplicate ids, orphan sections."""
    problems: list[str] = []
    fence_lines = sum(1 for line in text.splitlines() if line.lstrip().startswith("```"))
    if fence_lines % 2:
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
            if fenced and inside and line.strip().strip("`").strip() not in SCR_DATA_FENCES:
                problems.append("fenced text inside a scene is not reviewed")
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
            elif not seen and (DIALOGUE.match(line) or re.match(r"\s*(?:지문|action)\s*[:：]", line, re.I)):
                problems.append("script content before the first scene")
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
    stack: list[tuple[int, str]] = []        # ancestors, so "### B안" stays under "## 피치 비교"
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
            level = len(match.group(1))
            if level >= 2:
                stack = [(n, t) for n, t in stack if n < level] + [(level, match.group(2))]
                heading = " / ".join(t for _, t in stack)
            continue
        value = clean(line)
        if SYN_META.search(heading) or (not heading and SYN_HEADER.match(value)) or not has_text(value) or re.fullmatch(r"[|\-:\s]+", value):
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
        intent: list[str] = []
        for line in content_lines(lines):
            spoken = DIALOGUE.match(line)
            if spoken:
                scene.dialogue[spoken.group(1)] = spoken.group(2).strip()
                continue
            value = clean(line)
            if SCENE_HEADS.match(value):
                intent.append(value)                 # not a screen action, still part of the script
                continue
            value = re.sub(r"^(?:지문|action)\s*[:：]\s*", "", value, flags=re.I)
            if has_text(value):
                scene.atoms.append(Fragment(f"{sid}-A{len(scene.atoms) + 1:02d}", value, file))
        parts = [scene.head.text, *intent, *(a.text for a in scene.atoms), *(f"{k}: {v}" for k, v in scene.dialogue.items())]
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


def asset_files(root: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for folder in ("02_bible", "02_assets", "bible"):
        for path in sorted(newest((root / folder).rglob("*.md")), key=lambda p: (len(p.parts), str(p))):
            if VISUAL_ASSET.match(base_name(path)) and not any(RETIRED.match(x) for x in path.relative_to(root).parts):
                found.setdefault(base_name(path), path)
    return found


def combined_assets(root: Path) -> dict[str, tuple[Path, str]]:
    """Sections of the shared documents (WRD.md, PRP.md …) whose heading names one asset."""
    found: dict[str, tuple[Path, str]] = {}
    head = re.compile(r"^#{1,6}\s*((?:CHR|WRD|LOC|ENV|PRP|SET)-[0-9A-Za-z_]+)")
    for path in newest((root / "02_bible").glob("*.md")):
        if base_name(path) in ("CHR", "WRD", "LOC", "ENV", "PRP", "SET"):
            parts = sections(read(path), head)
            for ref, title, lines in parts:
                grouped = any(other != ref and other.startswith(ref) for other, _, _ in parts)
                own = [x for x in content_lines(lines) if not head.match(x)]
                if grouped and not own:
                    continue                                  # "## WRD-01" above "### WRD-01a"
                found.setdefault(ref, (path, "\n".join([title, *lines]).strip()))
    return found


def cut_notes(root: Path, cut: str) -> list[str]:
    """Sections and table rows of the conti/board documents that describe this cut."""
    token = re.compile(rf"(?<![\w-]){re.escape(cut)}(?!\d|-C)")
    notes: list[str] = []
    for path in [*newest((root / "03_conti").glob("*.md")), *newest((root / "04_board").glob("*.md"))]:
        collecting, level = False, 0
        for line, heading in outline(read(path).splitlines()):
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
        for column in row:
            if not column or column.lstrip("\ufeff") in BOOKKEEPING_COLUMNS:
                continue
            value = PIN.sub("", str(row.get(column) or "").strip())
            if value and value != "{}" and not re.match(r"none\b|n/a$|—$", value, re.I):
                lines.append(f"{column}: {value}")
        lines.extend(PIN.sub("", n) for n in cut_notes(root, cid))
        panels = []
        for token in (row.get("panels") or "").split(";"):
            token = token.strip()
            if token:
                panels.append(f"{cid}-{token}" if re.fullmatch(r"P\d+", token) else token)
        refs, bad = asset_refs(row)
        voices = [m.group(1) for t in re.split(r"[;,]", re.sub(r"\([^()]*\)?", "", row.get("speakers_offscreen") or ""))
                  if (m := ASSET.match(t.strip()))]
        out.append(Cut(cid, cid.split("-")[0], row, Fragment(cid, f"{cid}\n" + "\n".join(lines), "04_board/index.csv"),
                       refs, list(dict.fromkeys(re.findall(r"\bB\d+\b", row.get("beats") or ""))), panels, bad, voices))
    return out


def sheet_cells(root: Path) -> list[tuple[str, dict]]:
    """(sheet name, cell) for every sidecar in the current sheet folder (not archived alternates)."""
    out: list[tuple[str, dict]] = []
    for sidecar in newest((root / "05_sheet").glob("*.cells.json")):
        try:
            data = json.loads(read(sidecar))
            out.extend((sidecar.name.removesuffix(".cells.json"), cell) for cell in data["cells"])
        except (ValueError, KeyError, TypeError):
            out.append((sidecar.name.removesuffix(".cells.json"), {}))
    return out


def sheet_row_hash(row: dict) -> str:
    text = "\x1f".join((row.get(c) or "").strip() for c in SHEET_COLUMNS)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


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
    return newest(found)


def newest_prompts(root: Path) -> list[Path]:
    """VPR-01.md, VPR-01-v2.md … : only the highest revision of each VPR/GEN is what gets generated."""
    latest: dict[tuple[str, str], tuple[int, str, Path]] = {}
    for path in (root / "06_prompt").glob("*"):
        # VPR-01.md, VPR-01a_v2.md, VPR-01.<model>.compiled.txt
        match = re.fullmatch(r"((?:VPR|GEN)-\d+[a-z]?)(?:[-_]v(\d+))?(\.md|(?:\.[\w\-]+)?\.compiled\.txt)", path.name)
        if match:
            key, rank = (match.group(1), match.group(3)), (int(match.group(2) or 1), path.name, path)
            if key not in latest or rank > latest[key]:
                latest[key] = rank
    return sorted(rank[2] for rank in latest.values())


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
        model.raw[prefix] = text
        if prefix == "SYN":
            model.claims = parse_claims(text, name)
        elif prefix == "PLT":
            model.beats = parse_beats(text, name)
        else:
            model.scenes = parse_scenes(text, name)
    model.cuts = parse_cuts(root)
    try:
        header = json.loads(read(root / "04_board/index-header.json") or "{}")
        value = header.get("delivery_aspect") or header.get("aspect") or ""
        # "dual" deliveries list several canvases; a row must then say which one it is
        model.delivery_aspect = value if isinstance(value, str) else ""
    except (ValueError, AttributeError):
        model.delivery_aspect = ""
    # every asset the project defines, not only the ones the board happens to reference
    files, shared = asset_files(root), combined_assets(root)
    wanted = [r for cut in model.cuts for r in (*cut.assets, *cut.voices)]
    for ref in dict.fromkeys([*wanted, *files, *shared]):
        if ref in files:
            model.assets[ref] = Fragment(ref, read(files[ref]).strip(), rel(root, files[ref]))
        elif ref in shared:
            model.assets[ref] = Fragment(ref, shared[ref][1], rel(root, shared[ref][0]))
        else:
            continue
        model.ref_images[ref] = reference_images(root, ref)
    matched = {p for paths in model.ref_images.values() for p in paths}
    for folder in REF_DIRS:
        if folder.startswith("05_sheet/"):
            current = newest(p for p in (root / folder).rglob("*.png")
                             if not any(RETIRED.match(x) for x in p.relative_to(root / folder).parts))
            model.loose_refs += [p for p in current if p not in matched]
    documents = [p for p in newest((root / "02_bible").glob("*.md")) if not VISUAL_ASSET.match(base_name(p))]
    documents += [*newest((root / "03_conti").glob("*.md")), *newest((root / "04_board").glob("*.md"))]
    for path in documents:
        text = read(path).strip()
        if text:
            model.documents.append(Fragment(path.stem, text, rel(root, path)))
    model.prompts = [Fragment(p.stem, read(p).strip(), rel(root, p)) for p in newest_prompts(root) if read(p).strip()]
    return model
