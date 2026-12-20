"""Pure, read-only animatic review gate evaluation (DES-64).

Single judgement function shared by ``scripts/animatic_review.py verify`` and
``cp2/stage_gate.py`` (ANIM stage + QA-A cross-check). No writes, no ffmpeg.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

SCHEMA_BUILD = "animatic-build-v1"
SCHEMA_REVIEW = "animatic-review-v1"
SCHEMA_SHEET = "animatic-review-sheet-v1"
AXES = ("story_flow", "rhythm", "emotion_fit", "legibility")
ISSUE_TARGETS = ("STB", "CNT", "index", "panel", "camera", "hold", "timing")
STORY_DOC_KEYS = ("SYN", "PLT", "SCR", "DNT", "CTY", "CNT")
STORY_DIRS = {
    "SYN": ("01_story", "01_script"),
    "PLT": ("01_story", "01_script"),
    "SCR": ("01_story", "01_script"),
    "DNT": ("03_conti", "02_bible", "01_story", "00_brief"),
    "CTY": ("03_conti",),
    "CNT": ("03_conti",),
}
CAM_DIRS = ("03_conti", "04_board")
_VERSION = re.compile(r"^v(\d+)$")
_QAR_HEAD = {
    "verdict": re.compile(r"^\s*(?:[-*>]\s*)*(?:verdict|판정|결과)\s*[:：]\s*(.+?)\s*$", re.I),
    "build_sha256": re.compile(r"^\s*(?:[-*>]\s*)*build_sha256\s*[:：]\s*([0-9a-f]{64})\s*$", re.I),
    "review_sha256": re.compile(r"^\s*(?:[-*>]\s*)*review_sha256\s*[:：]\s*([0-9a-f]{64})\s*$", re.I),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path | str) -> str:
    return sha256_bytes(Path(path).read_bytes())


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def build_sha(build: dict[str, Any]) -> str:
    stripped = {k: v for k, v in build.items() if k not in ("build_sha256", "created_at")}
    return sha256_bytes(canonical(stripped))


def compute_build_key(inputs: dict[str, Any], params: dict[str, Any]) -> str:
    return sha256_bytes(canonical({"inputs": inputs, "params": params}))


def cut_input_sha(input_fields: dict[str, Any]) -> str:
    return sha256_bytes(canonical(input_fields))


def build_id(version: int, build_sha256: str) -> str:
    return f"06_animatic/v{version:02d}/build.json@{build_sha256}"


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _rel(project: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(project.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def latest_build(project: Path) -> tuple[int, Path, dict[str, Any]] | None:
    """Return (version, build_path, build_json) for the highest ``06_animatic/vNN``."""
    base = Path(project) / "06_animatic"
    if not base.is_dir():
        return None
    found: list[tuple[int, Path, dict[str, Any]]] = []
    for child in base.iterdir():
        if not child.is_dir():
            continue
        match = _VERSION.fullmatch(child.name)
        if not match:
            continue
        bpath = child / "build.json"
        data = _read_json(bpath)
        if isinstance(data, dict):
            found.append((int(match.group(1)), bpath, data))
    return max(found, key=lambda item: item[0]) if found else None


def load_ledger(project: Path) -> dict[str, Any]:
    data = _read_json(Path(project) / "ledger.json")
    return data if isinstance(data, dict) and isinstance(data.get("artifacts"), dict) else {}


def resolve_pin(project: Path, ref: str, *, dirs: tuple[str, ...] = ()) -> Path | None:
    """Resolve a ``DOC@vN`` pin via ledger.json first, then a conservative file glob."""
    if not ref or not isinstance(ref, str):
        return None
    bare = ref.split("@", 1)[0].split("#", 1)[0].split(".", 1)[0]
    version = None
    pin = re.search(r"@v(\d+)", ref)
    if pin:
        version = int(pin.group(1))
    artifacts = load_ledger(project).get("artifacts", {})
    history = artifacts.get(bare) if isinstance(artifacts, dict) else None
    if isinstance(history, list) and history:
        chosen = None
        if version is not None:
            chosen = next((h for h in history if isinstance(h, dict) and h.get("version") == version), None)
        else:
            chosen = next((h for h in reversed(history) if isinstance(h, dict)), None)
        if isinstance(chosen, dict) and chosen.get("path"):
            candidate = Path(project) / chosen["path"]
            if candidate.is_file():
                return candidate
    if dirs:
        matches: list[Path] = []
        for name in dirs:
            directory = Path(project) / name
            if directory.is_dir():
                matches += sorted(p for p in directory.glob(f"{bare}*.md") if p.is_file())
        if matches:
            return matches[0]
    return None


def resolve_panel(project: Path, cut: str, panel_id: str, cells: dict[str, str]) -> Path | None:
    for candidate in (
        Path(project) / "05_panels" / f"{panel_id}.png",
        Path(project) / "05_sheet" / "images" / "panels" / f"{panel_id}.png",
        Path(project) / "05_sheets" / f"{panel_id}.png",
    ):
        if candidate.is_file():
            return candidate
    mapped = cells.get(panel_id)
    if mapped:
        candidate = (Path(project) / mapped).resolve()
        if candidate.is_file():
            return candidate
    return None


def load_sheet_cells(project: Path) -> tuple[dict[str, str], list[Path]]:
    """Map panel ID -> sheet-cell image path using ``05_sheet/SHT-*.cells.json``."""
    cells: dict[str, str] = {}
    sidecars: list[Path] = []
    base = Path(project) / "05_sheet"
    if not base.is_dir():
        return cells, sidecars
    for sidecar in sorted(base.glob("SHT-*.cells.json")):
        data = _read_json(sidecar)
        if not isinstance(data, dict):
            continue
        sidecars.append(sidecar)
        for cell in data.get("cells") or []:
            if isinstance(cell, dict) and cell.get("panel") and cell.get("image"):
                cells.setdefault(str(cell["panel"]), str(cell["image"]))
    return cells, sidecars


def resolve_story_docs(project: Path, header: dict[str, Any]) -> tuple[dict[str, str], list[dict[str, Any]]]:
    docs: dict[str, str] = {}
    findings: list[dict[str, Any]] = []
    for key in STORY_DOC_KEYS:
        pin = header.get(key)
        if not isinstance(pin, str) or not pin.strip():
            continue
        path = resolve_pin(project, pin.strip(), dirs=STORY_DIRS.get(key, ()))
        if path is None:
            findings.append({"code": "AM06", "target": key, "severity": "advisory",
                             "message": f"story pin unresolved: {pin}"})
            continue
        docs[key] = sha256_file(path)
    return docs, findings


def resolve_cam_doc(project: Path, ref: str) -> Path | None:
    return resolve_pin(project, ref, dirs=CAM_DIRS)


def _header(project: Path) -> dict[str, Any]:
    data = _read_json(Path(project) / "04_board/index-header.json")
    return data if isinstance(data, dict) else {}


def _current_inputs(project: Path, build: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    """Hash the current on-disk inputs named in ``build.inputs``; return (current, mismatches)."""
    inputs = build.get("inputs") if isinstance(build.get("inputs"), dict) else {}
    mismatches: list[str] = []
    current: dict[str, str] = {}
    for key, rel in (("index_csv_sha256", "04_board/index.csv"), ("index_header_sha256", "04_board/index-header.json")):
        path = project / rel
        value = sha256_file(path) if path.is_file() else ""
        current[key] = value
        if value != inputs.get(key):
            mismatches.append(rel)
    stored_panels = inputs.get("panels") if isinstance(inputs.get("panels"), dict) else {}
    cuts = build.get("cuts") if isinstance(build.get("cuts"), list) else []
    cells, _ = load_sheet_cells(project)
    cur_panels: dict[str, str] = {}
    for cut in cuts:
        for pid in cut.get("panel_ids") or []:
            path = resolve_panel(project, str(cut.get("cut") or ""), str(pid), cells)
            if path is None:
                mismatches.append(f"panel {pid} missing")
                continue
            cur_panels[str(pid)] = sha256_file(path)
    if cur_panels != stored_panels:
        for pid in sorted(set(cur_panels) | set(stored_panels)):
            if cur_panels.get(pid) != stored_panels.get(pid):
                mismatches.append(f"panel {pid}")
    current["panels"] = cur_panels  # type: ignore[assignment]
    stored_cam = inputs.get("cam_artifacts") if isinstance(inputs.get("cam_artifacts"), dict) else {}
    cur_cam: dict[str, str] = {}
    for ref in stored_cam:
        path = resolve_cam_doc(project, str(ref))
        if path is None:
            mismatches.append(f"cam {ref} missing")
            continue
        cur_cam[str(ref)] = sha256_file(path)
    if cur_cam != stored_cam:
        for ref in sorted(set(cur_cam) | set(stored_cam)):
            if cur_cam.get(ref) != stored_cam.get(ref):
                mismatches.append(f"cam {ref}")
    current["cam_artifacts"] = cur_cam  # type: ignore[assignment]
    header = _header(project)
    cur_story, _ = resolve_story_docs(project, header)
    stored_story = inputs.get("story_docs") if isinstance(inputs.get("story_docs"), dict) else {}
    if cur_story != stored_story:
        for key in sorted(set(cur_story) | set(stored_story)):
            if cur_story.get(key) != stored_story.get(key):
                mismatches.append(f"story doc {key}")
    current["story_docs"] = cur_story  # type: ignore[assignment]
    stored_sheets = inputs.get("sheets") if isinstance(inputs.get("sheets"), dict) else {}
    cur_sheets: dict[str, str] = {}
    for rel in stored_sheets:
        path = (project / str(rel)).resolve()
        if path.is_file() and path.is_relative_to(project.resolve()):
            cur_sheets[str(rel)] = sha256_file(path)
        else:
            mismatches.append(f"sheet {rel} missing")
    if cur_sheets != stored_sheets:
        mismatches.append("sheet sidecar")
    current["sheets"] = cur_sheets  # type: ignore[assignment]
    return current, mismatches


def _qar_candidates(project: Path) -> list[Path]:
    candidates: list[Path] = []
    qa_dir = project / "qa"
    if qa_dir.is_dir():
        candidates += [p for p in qa_dir.glob("QAR-A*.md") if re.fullmatch(r"QAR-A(?:[^0-9A-Za-z].*)?", p.stem)]
    rec = load_ledger(project).get("artifacts", {}).get("QAR-A")
    if isinstance(rec, list) and rec and isinstance(rec[-1], dict) and rec[-1].get("path"):
        path = project / rec[-1]["path"]
        if path.is_file():
            candidates.append(path)
    return sorted(set(candidates), key=lambda p: tuple(int(n) for n in re.findall(r"\d+", p.stem)))


def latest_qar(project: Path) -> Path | None:
    found = _qar_candidates(project)
    return found[-1] if found else None


def parse_qar_head(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[:60]
    except OSError:
        return out
    for line in lines:
        for key, pattern in _QAR_HEAD.items():
            match = pattern.match(line)
            if match and key not in out:
                out[key] = match.group(1).strip().strip("*`_")
    return out


def review_pass(review: dict[str, Any] | None) -> bool:
    if not isinstance(review, dict):
        return False
    cuts = review.get("cuts")
    return (review.get("verdict") == "PASS" and isinstance(cuts, list) and bool(cuts)
            and all(isinstance(c, dict) and c.get("verdict") == "pass" for c in cuts))


def qar_matches(project: Path) -> tuple[bool, str]:
    """Cross-check the newest QAR-A head against the current build and review.json (DES-64 §5)."""
    project = Path(project)
    lb = latest_build(project)
    if lb is None:
        return False, "no animatic build"
    _, bpath, build = lb
    review_path = project / "06_animatic" / "review.json"
    review = _read_json(review_path)
    if not isinstance(review, dict):
        return False, "review.json missing"
    qar = latest_qar(project)
    if qar is None:
        return False, "QAR-A report missing"
    head = parse_qar_head(qar)
    if head.get("build_sha256") != build.get("build_sha256"):
        return False, f"build_sha256 mismatch ({_rel(project, qar)})"
    if head.get("review_sha256") != sha256_file(review_path):
        return False, f"review_sha256 mismatch ({_rel(project, qar)})"
    if str(head.get("verdict") or "").strip().upper() != "PASS":
        return False, f"QAR-A verdict is not PASS ({head.get('verdict')!r})"
    if not review_pass(review):
        return False, "review verdict is not PASS"
    return True, ""


def evaluate(project: Path | str, *, route: str | None = None) -> dict[str, Any]:
    """Return the animatic review gate judgement (DES-64).

    status: pass | missing | stale | revise | unverified.  exit_code: 0 pass, 3 unverified, 1 otherwise.
    """
    project = Path(project)
    found: list[str] = []
    missing: list[str] = []
    problems: list[str] = []
    revise_cuts: list[str] = []
    pending_cuts: list[str] = []
    result: dict[str, Any] = {
        "status": "missing", "exit_code": 1, "found": found, "missing": missing, "problems": problems,
        "revise_cuts": revise_cuts, "pending_cuts": pending_cuts,
        "latest_version": None, "build_sha256": None, "review_sha256": None,
        "build_path": None, "review_path": None, "revise_targets": {},
    }
    lb = latest_build(project)
    if lb is None:
        missing.append("06_animatic/v*/build.json")
        missing.append("06_animatic/review.json")
        return result
    version, bpath, build = lb
    bdir = bpath.parent
    build_rel = _rel(project, bpath)
    stored_sha = build.get("build_sha256")
    result.update(latest_version=version, build_sha256=stored_sha, build_path=build_rel)
    found.append(build_rel)
    if stored_sha != build_sha(build):
        problems.append(f"animatic build stale: build_sha256 mismatch ({build_rel})")
    _, mismatches = _current_inputs(project, build)
    if mismatches:
        problems.append(f"animatic build stale: inputs changed ({', '.join(mismatches)})")
    mp4 = bdir / "animatic.mp4"
    if not mp4.is_file():
        missing.append(f"{_rel(project, mp4)}")
    else:
        found.append(_rel(project, mp4))
        if sha256_file(mp4) != build.get("video_sha256"):
            problems.append(f"animatic build stale: animatic.mp4 hash mismatch")
    # pack artifacts
    sheet_json_path = bdir / "review-sheet.json"
    sheet = _read_json(sheet_json_path)
    if not isinstance(sheet, dict) or sheet.get("schema") != SCHEMA_SHEET:
        missing.append(_rel(project, sheet_json_path))
    else:
        found.append(_rel(project, sheet_json_path))
        images = sheet.get("images") if isinstance(sheet.get("images"), dict) else {}
        sheet_img = images.get("sheet") if isinstance(images.get("sheet"), dict) else {}
        spath = project / str(sheet_img.get("path") or "")
        if not sheet_img.get("path") or not spath.is_file() or sha256_file(spath) != sheet_img.get("sha256"):
            missing.append(f"{_rel(project, bdir / 'review-sheet.png')} (hash mismatch or missing)")
        else:
            found.append(_rel(project, spath))
        frames = images.get("frames") if isinstance(images.get("frames"), dict) else {}
        for cut in build.get("cuts") or []:
            cut_id = str(cut.get("cut") or "")
            rec = frames.get(cut_id) if isinstance(frames, dict) else None
            fpath = project / str(rec.get("path") or "") if isinstance(rec, dict) else None
            if fpath is None or not fpath.is_file() or sha256_file(fpath) != rec.get("sha256"):
                missing.append(f"frames/{cut_id}.png (hash mismatch or missing)")
            else:
                found.append(_rel(project, fpath))
    # review
    review_path = project / "06_animatic" / "review.json"
    review = _read_json(review_path)
    if not isinstance(review, dict):
        missing.append("06_animatic/review.json")
        return result
    found.append("06_animatic/review.json")
    review_sha = sha256_file(review_path)
    result["review_sha256"] = review_sha
    expected_id = build_id(version, str(stored_sha))
    unverified: list[str] = []
    if review.get("schema") != SCHEMA_REVIEW:
        problems.append("animatic review stale: schema mismatch")
    if review.get("build_id") != expected_id:
        problems.append("animatic review stale: build_id mismatch")
    review_cuts = {str(c.get("cut")): c for c in review.get("cuts") or [] if isinstance(c, dict)}
    build_cuts = {str(c.get("cut")): c for c in build.get("cuts") or [] if isinstance(c, dict)}
    for cut_id, cut in build_cuts.items():
        entry = review_cuts.get(cut_id)
        if entry is None:
            pending_cuts.append(cut_id)
            continue
        if entry.get("input_sha256") != cut.get("input_sha256"):
            problems.append(f"animatic review stale: {cut_id} input_sha256 mismatch")
            pending_cuts.append(cut_id)
            continue
        checks = entry.get("checks") if isinstance(entry.get("checks"), dict) else {}
        axis_bad = [a for a in AXES if not (isinstance(checks.get(a), dict) and checks[a].get("verdict") in ("pass", "revise"))]
        if axis_bad:
            pending_cuts.append(cut_id)
            continue
        if entry.get("verdict") == "pass" and all(checks[a].get("verdict") == "pass" for a in AXES):
            continue
        revise_cuts.append(cut_id)
        if entry.get("issue_target"):
            result["revise_targets"][cut_id] = entry.get("issue_target")
    for cut_id in review_cuts:
        if cut_id not in build_cuts:
            problems.append(f"animatic review stale: unknown cut {cut_id}")
    if pending_cuts:
        problems.append(f"unreviewed cuts: {', '.join(sorted(pending_cuts))}")
    if revise_cuts:
        problems.append(f"revise cuts: {', '.join(sorted(revise_cuts))}")
    # evidence + silent watch
    ev = review.get("evidence") if isinstance(review.get("evidence"), dict) else {}
    if ev.get("watched_video") is not True:
        unverified.append("watched_video not recorded")
    if ev.get("video_sha256") != build.get("video_sha256") or not mp4.is_file():
        unverified.append("video_sha256 mismatch or animatic.mp4 missing")
    actual_sheet = sha256_file(bdir / "review-sheet.png") if (bdir / "review-sheet.png").is_file() else None
    if ev.get("sheet_sha256") != actual_sheet or actual_sheet is None:
        unverified.append("sheet_sha256 mismatch")
    opened = ev.get("opened_frames")
    if not isinstance(opened, list) or sorted(map(str, opened)) != sorted(build_cuts):
        unverified.append("opened_frames incomplete")
    header = _header(project)
    if route is None:
        for name in ("00_brief/GPR.json", "00_brief/index.json"):
            data = _read_json(project / name)
            if isinstance(data, dict) and isinstance(data.get("route"), str):
                route = data["route"]
                break
    silent_required = route == "R-ANIMATIC" or header.get("production_tier") == "silent_animatic"
    if silent_required and review.get("silent_narrative_watched") is not True:
        unverified.append("silent_narrative_watched not recorded")
    if unverified:
        problems.append(f"unverified: {'; '.join(unverified)}")

    if pending_cuts or revise_cuts:
        result["status"] = "revise" if revise_cuts and not pending_cuts else "stale"
    elif any(p.startswith("animatic") for p in problems):
        result["status"] = "stale"
    elif missing:
        result["status"] = "missing"
        result["exit_code"] = 1
    elif unverified:
        result["status"] = "unverified"
        result["exit_code"] = 3
    elif problems:
        result["status"] = "stale"
    else:
        result["status"] = "pass"
        result["exit_code"] = 0
    return result
