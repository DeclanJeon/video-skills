"""Preproduction stage gate: the single source of truth for DES-36.

Pure, read-only, deterministic. Used by stage_bridge.py (report/plan), ledger.py
(registration lock, B5) and project_pre_to_pro.py (entry lock, B4). No other module
may redefine the stage table, the QAR verdict parser or the waiver rules.

Judgement is "lowest unsatisfied gate": the current stage is the first required
stage whose exit predicate is false; later artifacts are reported as ``orphaned``.
"""
from __future__ import annotations

from dataclasses import dataclass
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Callable

from cp2 import animatic_gate

# Stage order (S0 is folded into the P0 exit: GPR.json / index.json must exist).
PRE_STAGES = ("P0", "P1", "QA1", "P2", "DNT", "P3", "P4", "QA2", "P5", "QA3", "P5B_VOICE", "ANIM", "QA-A", "P6", "QA4")
GATE_STAGES = {"QA1": "QAR-1", "QA2": "QAR-2", "QA3": "QAR-3", "QA-A": "QAR-A", "QA4": "QAR-4"}
TEXT_ONLY_LAST = "QA2"
SCRIPT_LAST = "QA1"      # DES-71 §2.6b: endpoint `script` ends at the locked script (QA1)
ENDPOINT_LAST = {"text": TEXT_ONLY_LAST, "script": SCRIPT_LAST}

DIRS = {
    "brief": ("00_brief",),
    "story": ("01_story", "01_script"),
    "bible": ("02_bible", "02_assets"),
    "conti": ("03_conti",),
    "board": ("04_board",),
    "sheet": ("05_sheet", "05_panels", "05_sheets"),
    "prompt": ("06_prompt",),
}

# route -> stages that do not apply to that route (DES-36 §7).
ROUTE_SKIPS: dict[str, tuple[str, ...]] = {
    "R-ANIMATIC": ("P5B_VOICE", "P6", "QA4"),
    "R-STILLS": ("P5B_VOICE", "P6", "QA4"),
    "R-WEBTOON-SHORTS": ("P5B_VOICE", "P6", "QA4"),
    "R-CAPTION-ONLY": PRE_STAGES,
    "R-REMIX-SHORTS": PRE_STAGES,
    "R-CODE-MOTION": PRE_STAGES,
    "R-BRANDED-SHORTS-EDIT": PRE_STAGES,
    "R-LONG-TO-SHORTS": PRE_STAGES,
    "R-DUB-LOCALIZE": PRE_STAGES,
    "R-REVIEW": PRE_STAGES,
}

# DES-100: Precision-by-default (`standard`) with selective Start/End frame lock + prev_tail chaining;
# opt-in `frame_driven` rough preproduction when explicitly requested (e.g. "러프로", "초고속 테스트").
PREPROD_MODES = ("standard", "frame_driven")
FRAME_DRIVEN_SKIPS: tuple[str, ...] = ("DNT", "P3", "QA2", "P5", "QA3", "ANIM", "QA-A", "P6", "QA4")
STANDARD_ONLY_ROUTES = frozenset({"R-ANIMATIC", "R-STILLS", "R-WEBTOON-SHORTS"})
PRECISION_REQUEST_RE = re.compile(
    r"(?:정밀(?:하게|한|히|\s*프리|\s*모드|\s*콘티|\s*설계)?|풀\s*(?:프리|콘티|게이트|스토리보드)|"
    r"스토리보드\s*(?:시트|PDF)(?:까지|만)?|콘티\s*PDF(?:까지|만)?|애니매틱(?:까지|만|\s*검수)?|"
    r"15단계|외주\s*납품|프리프로덕션만|standard\s*(?:mode|프리|모드)|full[\s_-]?preprod|detailed\s+preprod)",
    re.I,
)
FRAME_DRIVEN_REQUEST_RE = re.compile(
    r"(?:러프(?:로|하게|\s*(?:프리|보드|콘티|컷|모드))|초고속\s*(?:테스트|제작)|프레임\s*주도|rough[\s_-]?preprod|frame[\s_-]?driven)",
    re.I,
)

# artifact id prefix -> stage (B5 registration lock). QAR handled separately.
PREFIX_STAGE = {
    "BRF": "P0", "BMK": "P0", "BOR": "P0",
    "SYN": "P1", "PLT": "P1", "SCR": "P1", "STK": "P1", "EPQ": "P1", "HK": "P1",
    "WLD": "P2", "CHR": "P2", "WRD": "P2", "LOC": "P2", "SET": "P2", "ENV": "P2", "PRP": "P2", "MDL": "P2",
    "MOC": "P3",
    "SND": "P2", "VOC": "P2", "AMB": "P2", "SFX": "P2", "MUS": "P2", "MSC": "P2",
    "DNT": "DNT",
    "DPLAN": "P2",
    "CNT": "P3", "CTY": "P3", "CAM": "P3", "LGT": "P3", "LOOK": "P3", "VFX": "P3",
    "STB": "P4",
    "IMG": "P5", "SHT": "P5",
    "GEN": "P6", "VPR": "P6", "APR": "P6", "MPR": "P6", "SPR": "P6",  # MPR: music brief, written after the VPRs (DES-38); SPR: SFX brief (DES-78)
}
QAR_STAGE = {"1": "QA1", "2": "QA2", "3": "QA3", "A": "QA-A", "4": "QA4"}
NO_LOCK_PREFIXES = {"RUL", "TAK", "EDL", "QAR"}  # QAR numbered handled; others never locked

ACCEPT = ("pass", "pass_with_residual")
FAIL_WORDS = ("REVISE", "RETHINK", "FAIL", "FAILED", "REJECTED")
VERDICT_LINE = re.compile(r"^\s*(?:[-*>]\s*)*(verdict|판정|결과)\s*[:：]\s*(.+?)\s*$", re.I)
UNFILLED = re.compile(r"[|/]|\b(?:TBD|TODO)\b|<|>")


def _plain(line: str) -> str:
    """Drop markdown emphasis/backticks so '**Verdict:** PASS' and '판정: **PASS**' parse alike."""
    return re.sub(r"[*`_]", "", line)


def lock_enabled() -> bool:
    return os.environ.get("CP2_STAGE_LOCK", "on").strip().lower() != "off"


# ---------------------------------------------------------------- helpers
def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _files(project: Path, group: str, pattern: str = "*", recursive: bool = False) -> list[Path]:
    out: list[Path] = []
    for name in DIRS[group]:
        base = project / name
        if base.is_dir():
            it = base.rglob(pattern) if recursive else base.glob(pattern)
            out.extend(sorted(p for p in it if p.is_file()))
    return out


def _first(project: Path, groups: tuple[str, ...], name: str) -> Path | None:
    for group in groups:
        for p in _files(project, group, name):
            return p
    return None


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def natural_suffix_key(name: str, prefix: str) -> tuple[int, ...]:
    """Order QAR report names: bare < -r2 < -r10 (numeric, not lexicographic)."""
    stem = name[: -len(Path(name).suffix)] if Path(name).suffix else name
    tail = stem[len(prefix):] if stem.startswith(prefix) else stem
    return tuple(int(n) for n in re.findall(r"\d+", tail))


# ---------------------------------------------------------------- ledger view
@dataclass
class LedgerView:
    exists: bool
    artifacts: dict[str, list[dict]]
    gate_strict: bool = False

    @classmethod
    def load(cls, project: Path) -> "LedgerView":
        data = _read_json(project / "ledger.json")
        if not isinstance(data, dict) or not isinstance(data.get("artifacts"), dict):
            return cls(False, {})
        return cls(True, data["artifacts"], data.get("gate_strict") is True)

    def latest(self, artifact_id: str) -> dict | None:
        versions = self.artifacts.get(artifact_id)
        return versions[-1] if versions else None


# ---------------------------------------------------------------- QAR parsing (DES-36 §5)
def _qar_report(project: Path, prefix: str, ledger: LedgerView) -> Path | None:
    """Newest QAR report: the ledger-registered file and any qa/<prefix>*.md compete by round number,
    so a newer unregistered REVISE cannot be hidden by an older registered PASS (D7)."""
    candidates: list[Path] = []
    rec = ledger.latest(prefix)
    if rec and (project / rec["path"]).is_file():
        candidates.append(project / rec["path"])
    qa_dir = project / "qa"
    if qa_dir.is_dir():
        candidates += [p for p in qa_dir.glob(f"{prefix}*.md") if re.fullmatch(rf"{re.escape(prefix)}(?:[^0-9A-Za-z].*)?", p.stem)]
    if not candidates:
        return None
    return sorted(set(candidates), key=lambda p: (natural_suffix_key(p.name, prefix), p.name))[-1]


def _kv(head: str, key_pattern: str) -> str | None:
    m = re.search(rf"^\s*(?:[-*>]\s*)*(?:{key_pattern})\s*[:：]\s*(.*?)\s*$", head, re.I | re.M)
    return m.group(1).strip() if m else None


def qar_report(project: Path, header: dict | None, prefix: str, ledger: LedgerView | None = None) -> dict:
    """Return {status, path, reviewer_mode, round}. status in pass|pass_with_residual|blocked|fail|missing."""
    ledger = ledger or LedgerView.load(project)
    path = _qar_report(project, prefix, ledger)
    info = {"status": "missing", "path": None, "reviewer_mode": None, "round": None}
    if path is not None:
        head = "\n".join(_text(path).splitlines()[:60])
        info["path"] = path.relative_to(project).as_posix()
        info["reviewer_mode"] = (_kv(head, "reviewer_mode") or "").lower() or None
        rnd = _kv(head, r"round|회차")
        info["round"] = int(rnd) if rnd and rnd.isdigit() else None
        verdict = None
        for line in head.splitlines():
            m = VERDICT_LINE.match(_plain(line))
            if m:
                verdict = m.group(2).upper()
                break
        if verdict is not None and UNFILLED.search(verdict):
            verdict = None                        # unfilled template value such as "PASS | REVISE" (D8)
        exception = _kv(head, r"blocking_exception|blocked_reason|차단_예외")
        residual = _kv(head, r"residual_risk|잔여_위험")
        if verdict is None:
            info["status"] = "missing"
        elif "BLOCKED" in verdict or (exception and exception.lower() not in ("", "none", "없음", "-", "n/a")):
            info["status"] = "blocked"
        elif re.match(r"PASS\b", verdict) or verdict in ("PASS",):
            info["status"] = "pass_with_residual" if "RESIDUAL" in verdict else "pass"
        elif any(w in verdict for w in FAIL_WORDS):
            final_round = (info["round"] or 0) >= 2
            best = (_kv(head, r"proceed_with_best_variant|최고안_진행") or "").lower() in ("true", "yes", "예")
            if final_round and residual and residual.lower() not in ("none", "없음", "-", "n/a"):
                info["status"] = "pass_with_residual"
            elif prefix == "QAR-1" and "RETHINK" in verdict and final_round and best:
                info["status"] = "pass_with_residual"
            else:
                info["status"] = "fail"
        else:
            info["status"] = "missing"  # pending / unknown verdict word
        return info
    return info                                   # header QAR lists are not evidence (D1): a report file is required


# ---------------------------------------------------------------- script/DNT content checks (§6.2)
SCENE_HEAD = re.compile(r"^#{1,6}\s*(S\d{2})\b", re.M)
BEAT_HEAD = re.compile(r"^#{1,6}\s*(B\d{2})\b", re.M)
DIALOGUE_LINE = re.compile(r"^\s*-\s*(D\d{3})\s*:\s*(\S.*)$", re.M)


def _sections(text: str, head: re.Pattern[str]) -> dict[str, str]:
    marks = list(head.finditer(text))
    out: dict[str, str] = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out[m.group(1)] = text[m.end():end]
    return out


def check_script(project: Path) -> list[dict]:
    """SYN logline, PLT beats assigned to SCR scenes, SCR Dnnn lines."""
    found: list[dict] = []

    def add(code: str, target: str, message: str) -> None:
        found.append({"code": code, "target": target, "message": message})

    syn, plt, scr = (_first(project, ("story",), f"{n}*.md") for n in ("SYN", "PLT", "SCR"))
    if syn is None:
        add("SC01", "SYN", "SYN is missing")
    else:
        text = _text(syn)
        secs = _sections(text, re.compile(r"^#{1,6}\s*(로그라인|logline)\s*$", re.M | re.I))
        inline = re.search(r"^\s*(?:[-*]\s*)?(?:로그라인|logline)\s*[:：]\s*\S", text, re.M | re.I)
        if not (inline or any(v.strip() for v in secs.values())):
            add("SC02", "SYN", "SYN needs a non-empty logline")
        # DES-17 round 12: serial is derived from episode_structure
        # (GPR/index), not only the manual `serial` flag, and tokens must
        # appear in field form outside comments/code fences.
        scripts_dir = Path(__file__).resolve().parents[1]
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        import serial_continuity as _sc  # noqa: PLC0415

        if _sc.derive_serial_project(project)["serial"]:
            for token in ("STK", "antagonist", "EPQ-01"):
                if not _sc.has_field(text, token):
                    add("SC07", "SYN", f"serial brief requires {token} field (DES-17)")
    scenes: set[str] = set()
    if scr is None:
        add("SC03", "SCR", "SCR is missing")
    else:
        text = _text(scr)
        scenes = set(SCENE_HEAD.findall(text))
        if not scenes:
            add("SC04", "SCR", "SCR needs at least one Snn scene heading")
        ids = DIALOGUE_LINE.findall(text)
        names = [i for i, _ in ids]
        if len(names) != len(set(names)):
            add("SC05", "SCR", "duplicate Dnnn dialogue id")
        silent = re.search(r"no_dialogue|무대사|무성", text, re.I)
        if not names and not silent:
            add("SC06", "SCR", "SCR needs '- Dnnn:' lines or an explicit no_dialogue/무대사 marker")
    if plt is None:
        add("SC08", "PLT", "PLT is missing")
    else:
        beats = _sections(_text(plt), BEAT_HEAD)
        if not beats:
            add("SC09", "PLT", "PLT needs at least one Bnn beat")
        for beat, body in beats.items():
            ref = set(re.findall(r"\bS\d{2}\b", body))
            if scenes and not (ref & scenes):
                add("SC10", beat, f"{beat} is not assigned to an SCR scene")
            if not scenes and not ref:
                add("SC10", beat, f"{beat} names no scene")
    return found


def check_dnt(project: Path) -> list[dict]:
    found: list[dict] = []

    def add(code: str, target: str, message: str) -> None:
        found.append({"code": code, "target": target, "message": message})

    scr = _first(project, ("story",), "SCR*.md")
    scenes = sorted(set(SCENE_HEAD.findall(_text(scr)))) if scr else []
    dnt = _first(project, ("conti", "bible", "story", "brief"), "DNT*.md")
    if dnt is None:
        add("DN01", "DNT", "DNT is missing")
        return found
    sections = _sections(_text(dnt), SCENE_HEAD)
    for scene in scenes:
        body = sections.get(scene)
        if body is None:
            add("DN02", scene, f"DNT has no section for {scene}")
            continue
        for k in range(1, 6):
            m = re.search(rf"^\s*{k}\.\s*(.*?)\s*$((?:\n(?!\s*\d\.|#).*)*)", body, re.M)
            first = m.group(1) if m else ""
            value = first.split(":", 1)[1] if ":" in first else (first.split("：", 1)[1] if "：" in first else "")
            rest = (m.group(2) if m else "").strip()
            if not m or not (value.strip() or rest):
                add("DN03", f"{scene}.{k}", f"DNT {scene} item {k} is missing or empty")
    return found


# ---------------------------------------------------------------- stage exit predicates
def _timeline_findings(project: Path) -> list[str]:
    header = _read_json(project / "04_board/index-header.json") or {}
    runtime = header.get("runtime_s")
    if runtime in (None, ""):
        return ["index-header.json runtime_s is missing"]
    scripts = Path(__file__).resolve().parents[1]
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import timeline_check  # noqa: PLC0415

    try:
        with (project / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
        if not rows:
            return ["04_board/index.csv has no cuts"]
        # DES-100: rough board in frame_driven mode may omit t_start/t_end until frame lock.
        if preprod_mode(project) == "frame_driven" and not all(
            (r.get("t_start") or "").strip() and (r.get("t_end") or "").strip() for r in rows
        ):
            return []
        # speech timing (DES-07 §3 rule 7): a cut that cannot fit its line at a speakable rate must fail P4.
        script = _first(project, ("story",), "SCR*.md")
        speech = timeline_check.read_speech(script) if script else []
        res = timeline_check.check_timeline(rows, str(runtime), speech)
    except (OSError, ValueError, KeyError, csv.Error) as error:
        return [f"timeline unreadable: {error}"]
    problems = [f"{f['code']} {f['target']}: {f['message']}" for f in res if f["severity"] == "error" and f["code"] in ("TL01", "TL02", "TL03", "TL04")]
    # 대화 유무 판정은 파이프라인 공통 규약을 따른다: 값이 "none"으로 시작하면 무대사
    # (drama_rhythm_lint.py·shot_grammar.py와 동일). 정확히 "none"만 보던 이전 구현은
    # "none(no_dialogue)" 표기를 대사로 오인해 no_dialogue 프로젝트에서 SP01을 오발했다.
    def _row_has_dialogue(r: dict) -> bool:
        v = (r.get("dialogue") or "").strip()
        return bool(v) and not v.lower().startswith("none")
    has_dialogue = any(_row_has_dialogue(r) for r in rows)
    silent = all((r.get("cut_audio_path") or "").strip() in ("silent", "") for r in rows) and (header.get("audio_path") == "silent")
    if has_dialogue and not speech and not silent:
        problems.append("SP01 SCR: no speech-timing block; dialogue cut lengths are unverified (DES-07 §3 rule 7)")
    if (project / "04_board/cut-state.json").is_file():
        from cp2 import state_lint  # noqa: PLC0415
        for finding in state_lint.lint(project):
            problems.append(f"{finding['code']} {finding['cut']}: {finding['msg']}")
    return problems


VOICE_MANIFEST_CANDIDATES = (
    "05_voice/voice-manifest.json",
    "04_board/voice-manifest.json",
    "06_prompt/voice-manifest.json",
    "05_sheet/voice-manifest.json",
    "02_bible/voice/voice-manifest.json",
    "02_assets/voice/voice-manifest.json",
    "02_bible/voice-manifest.json",
    "02_assets/voice-manifest.json",
)


def _check_anim_bible_gate(project: Path, stage: str, ctx: dict, found: list[str], missing: list[str], problems: list[str], rel: Callable[[Path], str]) -> None:
    proj_route = _route(project)
    if proj_route not in ("R-ANIM-2D", "R-ANIM-3D") or stage not in ("P2", "P4", "P6"):
        return
    gate_strict = ctx.get("gate_strict") if isinstance(ctx, dict) else None
    if gate_strict is None:
        gate_strict = LedgerView.load(project).gate_strict
    scripts_dir = str(Path(__file__).resolve().parents[1])
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    chk_stage = {"P2": "p2", "P4": "board", "P6": "p6"}[stage]
    if proj_route == "R-ANIM-2D":
        bpath = project / "02_bible/ANIM2D_BIBLE.json"
        if not bpath.is_file() and not gate_strict:
            return
        import anim2d_bible  # noqa: PLC0415
        if bpath.is_file():
            found.append(rel(bpath))
        else:
            missing.append("ANIM2D_BIBLE.json")
        res = anim2d_bible.check_project(project, stage=chk_stage)
        miss_code = "ATD01"
    else:
        bpath = project / "02_bible/LOOKDEV.json"
        if not bpath.is_file() and not gate_strict:
            return
        import anim3d_lookdev  # noqa: PLC0415
        if bpath.is_file():
            found.append(rel(bpath))
        else:
            missing.append("LOOKDEV.json")
        res = anim3d_lookdev.check_project(project, stage=chk_stage)
        miss_code = "LKD01"
    for f in res.get("findings") or []:
        if f.get("severity") != "error":
            continue
        if f.get("code") == miss_code and not bpath.is_file():
            continue
        problems.append(f"{f['code']}: {f['message']}")


def _stage_artifacts(project: Path, stage: str, ctx: dict) -> tuple[list[str], list[str], list[str]]:
    """Return (found files, missing names, problems) for a non-gate stage."""
    found: list[str] = []
    missing: list[str] = []
    problems: list[str] = []

    def rel(p: Path) -> str:
        return p.relative_to(project).as_posix()

    def need(label: str, paths: list[Path]) -> bool:
        if paths:
            found.extend(rel(p) for p in paths)
            return True
        missing.append(label)
        return False

    if stage == "P0":
        gpr = project / "00_brief/GPR.json"
        idx = project / "00_brief/index.json"
        need("00_brief/GPR.json|index.json", [p for p in (gpr, idx) if p.is_file()])
        need("BRF", _files(project, "brief", "BRF*.md"))
        need("BOR", _files(project, "brief", "BOR*.md"))
        bmk = _files(project, "brief", "BMK*.md")
        header = _read_json(project / "04_board/index-header.json") or {}
        if len(bmk) >= 3 or _files(project, "brief", "BMK-unknown*") or header.get("bmk_unknown_reason"):
            found.extend(rel(p) for p in bmk)
        else:
            missing.append("BMK>=3|unknown")
            found.extend(rel(p) for p in bmk)
        data = _read_json(idx) if idx.is_file() else None
        if isinstance(data, dict) and data.get("ready") is False:
            problems.append("00_brief/index.json ready=false")
    elif stage == "P1":
        for label in ("SYN", "PLT", "SCR"):
            need(label, _files(project, "story", f"{label}*.md"))
        if not missing:
            problems.extend(f"{f['code']} {f['target']}: {f['message']}" for f in check_script(project))
        if _is_ad(project):  # DES-40: 광고 청사진
            f2, m2, p2 = _check_ad_blueprint(project)
            found.extend(f2); missing.extend(m2); problems.extend(p2)
    elif stage == "P2":
        need("WLD", _files(project, "bible", "WLD*.md"))
        need("CHR", _files(project, "bible", "CHR-*.md"))
        need("SND", _files(project, "bible", "SND*.md"))
        dplan = project / "02_bible/DIRECTING_PLAN.json"
        gate_strict = ctx.get("gate_strict") if isinstance(ctx, dict) else None
        if gate_strict is None:
            gate_strict = LedgerView.load(project).gate_strict
        if dplan.is_file() or gate_strict:
            need("DPLAN", [dplan] if dplan.is_file() else [])
        inv = project / "bible-inventory.json"
        if not inv.is_file():
            for name in DIRS["bible"]:
                cand = project / name / "bible-inventory.json"
                if cand.is_file():
                    inv = cand
                    break
        inv = inv if inv.is_file() else None
        if inv is None:
            missing.append("bible-inventory.json")
        else:
            found.append(rel(inv))
            data = _read_json(inv)
            entries = (data or {}).get("entries") if isinstance(data, dict) else None
            if not isinstance(entries, list) or not entries:
                problems.append("bible-inventory.json has no entries")
            else:
                for e in entries:
                    if not isinstance(e, dict) or not e.get("ref"):
                        problems.append(f"bible inventory entry unassigned: {e.get('entity') if isinstance(e, dict) else e}")
        _check_anim_bible_gate(project, stage, ctx, found, missing, problems, rel)
    elif stage == "DNT":
        dnt = _first(project, ("conti", "bible", "story", "brief"), "DNT*.md")
        if need("DNT", [dnt] if dnt else []):
            problems.extend(f"{f['code']} {f['target']}: {f['message']}" for f in check_dnt(project))
    elif stage == "P3":
        need("CNT", _files(project, "conti", "CNT*.md"))
        need("CTY", _files(project, "conti", "CTY*.md"))
    elif stage == "P4":
        stb_files = _files(project, "board", "STB*.md")
        if preprod_mode(project) == "frame_driven":
            found.extend(rel(p) for p in stb_files)
        else:
            need("STB", stb_files)
        ok_csv = need("04_board/index.csv", [p for p in [project / "04_board/index.csv"] if p.is_file()])
        ok_hdr = need("04_board/index-header.json", [p for p in [project / "04_board/index-header.json"] if p.is_file()])
        if ok_csv and ok_hdr:
            problems.extend(_timeline_findings(project))
        _check_anim_bible_gate(project, stage, ctx, found, missing, problems, rel)
    elif stage == "P5":
        need("sheet images", _files(project, "sheet", "*", recursive=True))
    elif stage == "P5B_VOICE":
        cands = [project / rel_p for rel_p in VOICE_MANIFEST_CANDIDATES]
        need("voice-manifest.json", [p for p in cands if p.is_file()])
    elif stage == "P6":
        gen_evidence = [p for p in _files(project, "prompt", "GEN*.md", recursive=True)] or _batch_generation_plan(project)
        need("GEN", gen_evidence)
        need("VPR", _files(project, "prompt", "VPR*.md", recursive=True))
        _check_anim_bible_gate(project, stage, ctx, found, missing, problems, rel)
    elif stage == "ANIM":
        anim = animatic_gate.evaluate(project, route=_route(project))
        found.extend(list(anim.get("found") or []))
        missing.extend(list(anim.get("missing") or []))
        problems.extend(list(anim.get("problems") or []))
    return found, missing, problems


def _inside_project(project: Path, relative: object) -> Path | None:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        return None
    candidate = (project / relative).resolve()
    try:
        candidate.relative_to(project.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def _batch_generation_plan(project: Path) -> list[Path]:
    """Machine batch manifest is generation-plan evidence; a GEN-01 fixed-block baseline JSON is not."""
    batch = project / "batch.json"
    data = _read_json(batch)
    packets = data.get("packets") if isinstance(data, dict) else None
    if not batch.is_file() or not isinstance(packets, list) or not packets:
        return []
    for packet in packets:
        if not isinstance(packet, dict):
            return []
        if _inside_project(project, packet.get("prompt")) is None or _inside_project(project, packet.get("map")) is None:
            return []
    return [batch]


def _has_dialogue_rows(project: Path) -> bool | None:
    """True when any cut carries a dialogue line; False when every row is none(...); None when unknown."""
    import csv as _csv
    index = project / "04_board/index.csv"
    if not index.is_file():
        return None
    try:
        with index.open(newline="", encoding="utf-8-sig") as stream:
            rows = list(_csv.DictReader(stream))
    except (OSError, UnicodeDecodeError):
        return None
    if not rows or "dialogue" not in rows[0]:
        return None
    for row in rows:
        value = (row.get("dialogue") or "").strip()
        if value and not value.startswith("none"):
            return True
    return False


def _voice_required(project: Path) -> bool:
    header = _read_json(project / "04_board/index-header.json") or {}
    audio_path = header.get("audio_path")
    if _has_dialogue_rows(project) is False:
        return False
    if audio_path in ("hybrid", "separate"):
        return True
    if audio_path == "native":
        ref = header.get("model_facts_ref")
        facts = _read_json(project / ref) if isinstance(ref, str) else None
        clone = None
        vr = ((facts or {}).get("facts") or {}).get("voice_reference") if isinstance(facts, dict) else None
        if isinstance(vr, dict) and isinstance(vr.get("value"), dict):
            clone = vr["value"].get("custom_audio_clone")
        if clone is False:
            return _recurring_speakers(project)
    return False


def _single_gen_multishot(project: Path, header: dict, rows: list[dict]) -> bool:
    """True when all dialogue cuts fit inside a single GEN (no cross-GEN voice drift)."""
    gen_ids = {(r.get("gen") or "").strip().split("@", 1)[0] for r in rows if (r.get("dialogue") or "").strip() not in ("", "none")}
    gen_ids.discard("")
    if gen_ids:
        return len(gen_ids) == 1
    if header.get("multishot_single_gen") is True:
        runtime = header.get("runtime_s")
        ref = header.get("model_facts_ref")
        facts = _read_json(project / ref) if isinstance(ref, str) else None
        max_dur = ((facts or {}).get("facts") or {}).get("max_duration_s", {}).get("value") if isinstance(facts, dict) else None
        if isinstance(runtime, (int, float)) and isinstance(max_dur, (int, float)) and runtime <= max_dur:
            return True
    return False


def _recurring_speakers(project: Path) -> bool:
    header = _read_json(project / "04_board/index-header.json") or {}
    try:
        with (project / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
    except OSError:
        return False
    if _single_gen_multishot(project, header, rows):
        return False
    counts: dict[str, int] = {}
    for row in rows:
        dialogue = (row.get("dialogue") or "").strip()
        if not dialogue or dialogue.startswith("none"):
            continue
        spk = set(re.findall(r"CHR-[0-9]+|NAR", (row.get("speakers_onscreen") or "") + " " + (row.get("speakers_offscreen") or "")))
        for s in spk:
            counts[s] = counts.get(s, 0) + 1
    return any(n >= 2 for n in counts.values())


# ---------------------------------------------------------------- waivers
def collect_waivers(project: Path, ledger: LedgerView) -> dict[str, dict]:
    """RUL records with waived_stage + reason + approved_by (ledger-registered only)."""
    out: dict[str, dict] = {}
    for art, versions in ledger.artifacts.items():
        if not art.startswith("RUL-") or not versions or versions[-1].get("status") != "current":
            continue
        text = _text(project / versions[-1]["path"])
        stage = _kv(text, "waived_stage")
        reason = _kv(text, "reason")
        who = _kv(text, "approved_by")
        if not (stage and reason and who and stage in PRE_STAGES):
            continue
        if stage in GATE_STAGES and who.strip().lower() not in ("user", "사용자"):
            continue                              # QA gates can only be waived with the user's own approval (D3)
        out[stage] = {"rul": art, "reason": reason, "approved_by": who}
    return out


def _route(project: Path) -> str | None:
    for name in ("00_brief/GPR.json", "00_brief/index.json"):
        data = _read_json(project / name)
        if isinstance(data, dict) and isinstance(data.get("route"), str):
            return data["route"]
    return None


def resolve_default_preprod_mode(
    *,
    request: str | None = None,
    route: str | None = None,
    scope: str = "full",
    explicit: str | None = None,
) -> tuple[str, str]:
    """Resolve DES-100 preprod_mode for a NEW project.

    Default for new AI video production is 'standard' (full precision preproduction design +
    selective Start/End frame locking FD01-FD04 and prev_tail clip chaining in production).
    Switches to 'frame_driven' (lightweight rough preprod) only when:
    - explicitly requested ('frame_driven'), or
    - request asks for rough/fast mode ('러프로', '러프 프리', '초고속 테스트', 'frame_driven')
      on a non-standard-only route and scope != 'pre'.
    """
    if explicit in PREPROD_MODES:
        return explicit, "explicit"
    if route in STANDARD_ONLY_ROUTES:
        return "standard", f"route:{route}"
    if scope == "pre":
        return "standard", "scope:pre"
    text = str(request or "")
    if text and PRECISION_REQUEST_RE.search(text):
        return "standard", "request_precision"
    if text and FRAME_DRIVEN_REQUEST_RE.search(text):
        return "frame_driven", "request_frame_driven"
    return "standard", "default_new_project"


def preprod_mode(project: Path | str) -> str:
    """Resolve DES-100 preprod_mode from project files ('standard' fallback for legacy projects)."""
    root = Path(project)
    for name in ("00_brief/index.json", "00_brief/direction-brief.json", "04_board/index-header.json", "project_home.json"):
        data = _read_json(root / name)
        if isinstance(data, dict):
            val = str(data.get("preprod_mode") or "").strip().lower()
            if val in PREPROD_MODES:
                return val
    return "standard"


def _gpr(project: Path) -> dict:
    data = _read_json(project / "00_brief/GPR.json")
    return data if isinstance(data, dict) else {}


def _is_ad(project: Path) -> bool:
    """DES-40: only a GPR that declares format `cf` makes the ad blueprint a P1 requirement."""
    fmts = ((_gpr(project).get("axes") or {}).get("format") or {}).get("values") or []
    return "cf" in fmts


def _check_ad_blueprint(project: Path) -> tuple[list[str], list[str], list[str]]:
    found: list[str] = []
    missing: list[str] = []
    problems: list[str] = []
    path = _first(project, ("story",), "ad_blueprint.json")
    if path is None:
        missing.append("ad_blueprint.json")
        return found, missing, problems
    found.append(path.relative_to(project).as_posix())
    scripts = Path(__file__).resolve().parents[1]
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import ad_blueprint_check  # noqa: PLC0415

    data = _read_json(path)
    if not isinstance(data, dict):
        problems.append("ad_blueprint.json is not a JSON object")
        return found, missing, problems
    anti = "O-ANTI-AD" in (_gpr(project).get("overlays") or [])
    rep = ad_blueprint_check.check(data, anti_ad=anti)
    problems.extend(f"{e['code']} {e['target']}: {e['message']}" for e in rep["errors"])
    return found, missing, problems


def stage_of_artifact(artifact_id: str) -> str | None:
    """Stage of a bare artifact ID for the registration lock, or None when unknown/unlocked."""
    prefix = artifact_id.split("-", 1)[0].split("@", 1)[0]
    if prefix == "QAR":
        return QAR_STAGE.get(artifact_id.split("-", 1)[1][:1]) if "-" in artifact_id else None
    if prefix == "REF":
        tail = artifact_id.lower()
        if any(k in tail for k in ("-voice", "speech-video", "-rights", "-review", "ref-nar")):
            return "P2"
        return "P5"
    if prefix in NO_LOCK_PREFIXES:
        return None
    return PREFIX_STAGE.get(prefix)


def _check_story_logic_season_boundary(project: Path) -> list[str]:
    """DES-69 §7 stage 2: enforce LG03/LG05 at final episode / season boundary."""
    ledger_path = project / "story-logic.json"
    if not ledger_path.is_file():
        return []
    scripts_dir = Path(__file__).resolve().parents[1]
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    import story_logic  # noqa: PLC0415
    try:
        data = story_logic.load_ledger(project)
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict):
        return []
    final_ep = str(data.get("final_episode") or "").strip()
    ep_ids = {str(e.get("id") or "").strip() for e in (data.get("episodes") or []) if isinstance(e, dict)}
    if not final_ep or final_ep not in ep_ids:
        return []
    res = story_logic.check(project, stage="full")
    findings = res.get("findings", []) if isinstance(res, dict) else res
    return [
        f"QA-LOGIC {f['code']}: {f['message']}"
        for f in findings
        if f.get("code") in ("LG03", "LG05") and f.get("severity") == "error"
    ]


# ---------------------------------------------------------------- evaluation
# DES-96 §8: which consistency scope each QA gate requires.
CONSISTENCY_SCOPE = {"QA1": "story", "QA2": "board", "QA3": "images", "QA4": "images"}


def _consistency_blockers(
    project: Path, stage: str, stages: dict, *, scope_override: str | None = None
) -> list[str]:
    scripts = Path(__file__).resolve().parents[1]
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        import consistency_gate  # noqa: PLC0415

        if not consistency_gate.enforced(project):
            return []
        scope = scope_override or CONSISTENCY_SCOPE[stage]
        if scope_override is None and stage == "QA4" and not stages["QA3"]["required"]:
            scope = "board"                       # route without storyboard sheets
        return consistency_gate.blockers(project, scope)
    except Exception as error:  # a checker that cannot run has not passed anything
        return [f"consistency check failed to run: {type(error).__name__}: {error}"]


def evaluate(project: Path | str, *, goal: str = "final", endpoint: str = "full") -> dict:
    project = Path(project).resolve()
    ledger = LedgerView.load(project)
    header = _read_json(project / "04_board/index-header.json")
    route = _route(project)
    mode = preprod_mode(project)
    waivers = collect_waivers(project, ledger)
    skips = set(ROUTE_SKIPS.get(route or "", ()))
    last = ENDPOINT_LAST.get(endpoint, "QA4")
    horizon = PRE_STAGES[: PRE_STAGES.index(last) + 1]

    stages: dict[str, dict] = {}
    warnings: list[str] = []
    qars: dict[str, dict] = {}
    for stage in PRE_STAGES:
        entry: dict[str, Any] = {"required": True, "exit": False, "found": [], "missing": [], "problems": [], "waived": None, "skipped": None}
        if stage not in horizon:
            entry.update(required=False, skipped="endpoint")
        elif stage in skips:
            entry.update(required=False, skipped=f"route:{route}")
        elif mode == "frame_driven" and stage in FRAME_DRIVEN_SKIPS:
            entry.update(required=False, skipped="preprod_mode:frame_driven")
        elif stage == "P5B_VOICE" and not _voice_required(project):
            entry.update(required=False, skipped="voice-lock:not-required")
        if stage in GATE_STAGES:
            info = qar_report(project, header, GATE_STAGES[stage], ledger)
            qars[GATE_STAGES[stage]] = info
            if info["path"]:
                entry["found"].append(info["path"])
            if info["status"] not in ACCEPT:
                entry["missing"].append(GATE_STAGES[stage]) if info["status"] == "missing" else entry["problems"].append(f"{GATE_STAGES[stage]} {info['status']}")
            elif stage == "QA-A":
                # DES-64: a PASS QAR-A must pin the current build + review and the review must be PASS for every cut
                matched, why = animatic_gate.qar_matches(project)
                if not matched:
                    entry["problems"].append(f"QAR-A stale: {why}")
            if stage == "QA1":
                entry["problems"].extend(_check_story_logic_season_boundary(project))
            entry["qar"] = info["status"]
        else:
            found, missing, problems = _stage_artifacts(project, stage, {})
            entry.update(found=found, missing=missing, problems=problems)
            # ledger cross-check for registered artifacts
            if ledger.exists:
                for f in found:
                    if not f.endswith(".md"):
                        continue
                    stem = Path(f).stem
                    rec = ledger.latest(stem)
                    if rec is None:
                        if _is_ledger_id(stem):
                            entry["problems"].append(f"unregistered: {stem}")
                        continue
                    if rec.get("status") != "current":
                        entry["problems"].append(f"stale: {stem}")
                    else:
                        target = project / rec["path"]
                        if not target.is_file() or _sha(target) != rec.get("sha256"):
                            entry["problems"].append(f"sha256 mismatch: {stem}")
        ok = not entry["missing"] and not entry["problems"]
        blocked_qar = stage in GATE_STAGES and qars.get(GATE_STAGES[stage], {}).get("status") == "blocked"
        if stage in waivers and entry["required"] and not blocked_qar:    # rights/safety blocks cannot be waived (D2)
            entry["waived"] = waivers[stage]
            ok = True
        if not entry["required"]:
            ok = True
        # DES-96: applied after waivers on purpose — neither a waiver nor a residual-risk QAR closes it.
        if entry["required"] and stage in CONSISTENCY_SCOPE:
            blocked = _consistency_blockers(project, stage, stages)
            if blocked:
                entry["problems"].extend(blocked)
                ok = False
        elif entry["required"] and mode == "frame_driven" and stage == "P4":
            blocked = _consistency_blockers(project, "P4", stages, scope_override="frame_driven")
            if blocked:
                entry["problems"].extend(blocked)
                ok = False
        entry["exit"] = ok
        stages[stage] = entry

    required = [s for s in PRE_STAGES if stages[s]["required"]]
    current = next((s for s in required if not stages[s]["exit"]), None)
    pre_complete = current is None and endpoint not in ENDPOINT_LAST and ROUTE_SKIPS.get(route or "") != PRE_STAGES and ledger.exists
    entry_blockers: list[str] = []
    if current is not None:
        entry_blockers.append(f"stage {current} not complete")
    if endpoint == "text":
        entry_blockers.append("text-only endpoint: production entry not in scope")
    if endpoint == "script":
        entry_blockers.append("script endpoint: production entry not in scope")
    if current is None and not ledger.exists and endpoint not in ENDPOINT_LAST:
        entry_blockers.append("ledger.json missing: artifacts are unregistered")
    if ROUTE_SKIPS.get(route or "") == PRE_STAGES:
        entry_blockers.append(f"route {route} does not use the preproduction pipeline")

    orphaned: list[str] = []
    stale: list[str] = []
    unregistered: list[str] = []
    reuse: list[str] = []
    if current is not None:
        after = PRE_STAGES[PRE_STAGES.index(current) + 1:]
        for s in after:
            if stages[s]["found"] or stages[s].get("qar") in ACCEPT:
                orphaned.extend(stages[s]["found"])
    for s, e in stages.items():
        for p in e["problems"]:
            if p.startswith("stale:"):
                stale.append(p.split(": ", 1)[1])
            elif p.startswith("unregistered:"):
                unregistered.append(p.split(": ", 1)[1])
        if e["exit"] and e["required"]:
            reuse.extend(Path(f).stem for f in e["found"] if _is_ledger_id(Path(f).stem))
    for qid, info in qars.items():
        if info["reviewer_mode"] == "inline":
            if qid == "QAR-1":
                warnings.append("QAR-1: reviewer_mode=inline cannot finalize Lane D (R10-R16); re-run with subagent/external/human (DES-97)")
            else:
                warnings.append(f"{qid}: reviewer_mode=inline (not an independent review)")
        if not ledger.exists:
            pass
    if not (project / "consistency/contract.json").is_file():
        warnings.append("consistency: not enforced for this project (consistency.py init turns it on, DES-96)")
    if not ledger.exists:
        warnings.append("no_ledger: artifacts judged by file presence only; register them with ledger.py")
    return {
        "project": str(project),
        "pipeline_exempt": ROUTE_SKIPS.get(route or "") == PRE_STAGES,
        "route": route,
        "preprod_mode": mode,
        "endpoint": endpoint,
        "ledger": ledger.exists,
        "stages": stages,
        "required": required,
        "current": current,
        "pre_complete": bool(pre_complete),
        "entry_blockers": entry_blockers,
        "orphaned": sorted(dict.fromkeys(orphaned)),
        "stale": sorted(dict.fromkeys(stale)),
        "unregistered": sorted(dict.fromkeys(unregistered)),
        "reuse": sorted(dict.fromkeys(reuse)),
        "waivers": waivers,
        "qar": qars,
        "warnings": warnings,
    }


def _is_ledger_id(stem: str) -> bool:
    try:
        from cp2.ids import RefError, parse_ref  # noqa: PLC0415
    except ImportError:  # pragma: no cover
        return False
    try:
        parse_ref(stem)
    except RefError:
        return False
    return True


# ---------------------------------------------------------------- registration lock (B5)
def check_registration(project: Path | str, artifact_id: str, *, consumes: list[str] | None = None) -> dict | None:
    """Return None when registration is allowed, else a blocker dict (B5).

    Forward registrations need every earlier required stage satisfied. Registrations in
    the same stage, earlier stages (rework) and unknown IDs are always allowed.
    """
    target = stage_of_artifact(artifact_id)
    if target is None or target not in PRE_STAGES:
        return None
    ev = evaluate(project)
    order = PRE_STAGES.index(target)
    for s in PRE_STAGES[:order]:
        e = ev["stages"][s]
        if e["required"] and not e["exit"]:
            return {
                "blocked_by": s,
                "missing": e["missing"] + e["problems"],
                "next_action": f"complete stage {s} (see stage_bridge.py --plan) before registering {artifact_id}",
            }
    return None
