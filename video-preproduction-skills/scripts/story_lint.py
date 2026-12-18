#!/usr/bin/env python3
"""Story structure lint for SYN / PLT / SCR (DES-70 §3.6). Warning mode: nothing here blocks a stage.

  SL00  info     legacy project (no story_contract: 2), unknown length tier, assumed story_mode
  SL01  warning  story_core missing/invalid or a required field is empty (abstract `stakes.visible_as` included)
  SL02  warning  controlling_idea without value or cause
  SL03  warning  a beat changes no value (or states none); hook, setup and button beats are exempt
  SL04  warning  a beat names no conflict
  SL05  warning  two or more consecutive `and_then` links (list-like plot)
  SL06  warning  planted/paid-off setups that do not pair up (skipped when a THR ledger exists: DES-69 owns it)
  SL07  warning  crisis/climax without the protagonist's choice
  SL08  warning  no value axis changes over the whole story
  SL09  warning  unknown/missing beat function, duplicate beat id, function vs window disagreement
  SL10  warning  SCR scene without goal/obstacle/turn head, or a head pointing at a beat PLT lacks
  SL11  info     no bookends declared (micro tier)
  SL12  info     a beat sits outside the position seed of its function in the length tier

The tool reads structure, never meaning: `lenses_not_checked` always lists what it cannot see.
Usage: story_lint.py --project ROOT [--json] [--strict]   (exit 1 only with --strict and an error finding; 2 unreadable project)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import story_doc as sd  # noqa: E402

SCHEMA = "story-lint-v1"
STRICT_CODES = {"SL01", "SL03", "SL09"}

_MICRO = ["logline", "protagonist.want", "opposition.on_screen", "stakes.STK", "stakes.visible_as", "ending.type"]
_SHORT = _MICRO + ["controlling_idea", "bookends"]
_MID = _SHORT + ["protagonist.need", "protagonist.flaw", "protagonist.decision_rule", "opposition.wants_same"]
REQUIRED_BY_TIER: dict[str, list[str]] = {"micro": _MICRO, "short": _SHORT, "mid": _MID, "long": _MID, "serial": _MID}
REQUIRED_BY_MODE: dict[str, list[str]] = {"argument": ["logline", "controlling_idea"], "ad": ["logline", "ending.type"]}

ABSTRACT_STAKES = {"명예", "행복", "자존심", "사랑", "인생", "미래", "꿈", "희망", "자유"}
_CONCRETE_REF = re.compile(r"\b(?:CHR|PRP|LOC|SET)-\w+")
_PLACEHOLDER = re.compile(r"^\s*<.*>\s*$")

CONFLICT_FUNCTIONS = {"inciting", "escalation", "contact", "reveal", "turn", "crisis", "climax"}
CHOICE_FUNCTIONS = {"crisis", "climax"}
VALUE_EXEMPT = {"hook", "setup", "button"}  # button shows aftermath; DES-70 §3.6 lists hook/setup, button added in implementation

LENSES_CHECKED = [
    "story_core required fields by length tier", "beat value shift / conflict / link / choice fields",
    "setup-payoff pairing (when no THR ledger)", "beat function vocabulary and duplicates", "SCR scene heads",
]
LENSES_NOT_CHECKED = [
    "rules/timeline/state carryover (DES-69 QA-LOGIC)",
    "semantic judgement (QA1 lane D)",
]


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def thr_ids(project: Path) -> set[str] | None:
    """Thread ids of the DES-69 ledger `story-logic.json`; None when it is missing, unreadable or lists no thread."""
    data = _read_json(project / "story-logic.json")
    threads = data.get("threads") if isinstance(data, dict) else None
    if not isinstance(threads, list):
        return None
    ids = {str(t["id"]) for t in threads if isinstance(t, dict) and t.get("id")}
    return ids or None


def thr_present(project: Path) -> bool:
    """True when a thread ledger (DES-69) owns setup/payoff tracking for this project."""
    if thr_ids(project) is not None:
        return True
    for d in ("02_bible", "01_story", "01_script"):
        base = project / d
        if base.is_dir() and any(base.glob("THR*.md")):
            return True
    bible = _read_json(project / "series-bible.json")
    return isinstance(bible, dict) and bool(bible.get("threads"))


def _dig(data: dict, dotted: str) -> Any:
    cur: Any = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _filled(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip()) and not _PLACEHOLDER.match(value)
    if isinstance(value, (dict, list)):
        return bool(value)
    return True


def _abstract(visible: str) -> bool:
    v = visible.strip()
    if _CONCRETE_REF.search(v):
        return False
    return v in ABSTRACT_STAKES or len(re.sub(r"\s", "", v)) <= 2


def _duration(project: Path, core: dict) -> float | None:
    gpr = _read_json(project / "00_brief/GPR.json")
    if isinstance(gpr, dict):
        axis = (gpr.get("axes") or {}).get("duration_s")
        if isinstance(axis, dict) and isinstance(axis.get("value"), (int, float)):
            return float(axis["value"])
    return None


def lint(project: Path, strict: bool = False) -> dict[str, Any]:
    findings: list[dict[str, str]] = []

    def add(code: str, severity: str, target: str, message: str, fix_hint: str = "") -> None:
        findings.append({"code": code, "severity": severity, "target": target, "message": message, "fix_hint": fix_hint})

    index = _read_json(project / "00_brief/index.json")
    index = index if isinstance(index, dict) else {}
    story_mode = index.get("story_mode") or "drama"
    serial = bool(index.get("serial"))
    docs = sd.load_story(project)
    core = docs.story_core
    result: dict[str, Any] = {
        "schema": SCHEMA, "contract": None, "story_mode": story_mode, "length_tier": None, "findings": findings,
        "lenses_checked": LENSES_CHECKED, "lenses_not_checked": LENSES_NOT_CHECKED,
    }

    def finish() -> dict[str, Any]:
        if strict:
            for f in findings:
                if f["code"] in STRICT_CODES and f["severity"] == "warning":
                    f["severity"] = "error"
        w = sum(1 for f in findings if f["severity"] in ("warning", "error"))
        i = sum(1 for f in findings if f["severity"] == "info")
        result["summary_line"] = f"구조 점검: 경고 {w}건 · 안내 {i}건" + (" (" + ", ".join(sorted({f['code'] for f in findings})) + ")" if findings else "")
        return result

    if docs.story_core_error:
        add("SL01", "warning", "story_core", docs.story_core_error, "SYN의 ## story_core 아래 ```json 블록을 올바른 JSON으로 고친다")
        return finish()
    if core is None:
        add("SL00", "info", "SYN", "story_core 블록 없음 — legacy 프로젝트로 보고 구조 검사를 건너뜀")
        return finish()
    if core.get("story_contract") != 2:
        add("SL00", "info", "story_core", f"story_contract={core.get('story_contract')!r} (2가 아님) — legacy로 보고 구조 검사를 건너뜀")
        return finish()
    result["contract"] = 2

    if "story_mode" not in index:
        add("SL00", "info", "00_brief/index.json", "story_mode 미지정 — drama로 가정")

    # ---- length tier
    duration = _duration(project, core)
    tier: str | None
    if core.get("length_tier"):
        tier = str(core["length_tier"])
        if tier not in sd.load_structure_profiles()["tiers"]:
            add("SL01", "warning", "story_core.length_tier", f"알 수 없는 length_tier {tier!r}")
            tier = sd.length_tier(duration, serial)
        elif not _filled(core.get("length_tier_reason")):
            add("SL01", "warning", "story_core.length_tier", "length_tier를 직접 지정하면 length_tier_reason이 필요하다")
    else:
        tier = sd.length_tier(duration, serial)
    if tier is None:
        add("SL00", "info", "length_tier", "길이를 알 수 없어(tier unknown) micro 최소 요구로 검사")
        tier = "micro"
    result["length_tier"] = tier

    # ---- SL01 / SL02 required fields
    required = REQUIRED_BY_MODE.get(story_mode) or REQUIRED_BY_TIER[tier]
    for path in required:
        if not _filled(_dig(core, path)):
            add("SL01", "warning", f"story_core.{path}", f"필수 필드 {path} 가 비어 있다 (length_tier={tier})", "값을 채운다")
    visible = _dig(core, "stakes.visible_as")
    if isinstance(visible, str) and _filled(visible) and _abstract(visible):
        add("SL01", "warning", "story_core.stakes.visible_as", f"visible_as {visible!r} 는 화면에서 보이는 사람·물건·장소가 아니다",
            "CHR-/PRP-/LOC- 참조나 구체 명사로 쓴다")
    ci = core.get("controlling_idea")
    if isinstance(ci, dict) and ("value" in ci or "cause" in ci):
        for key in ("value", "cause"):
            if not _filled(ci.get(key)):
                add("SL02", "warning", f"story_core.controlling_idea.{key}", f"controlling_idea.{key} 가 비어 있다")

    registry = sd.load_beat_registry()
    profiles = sd.load_structure_profiles()
    beats = docs.beats
    if not beats:
        add("SL00", "info", "PLT", "PLT에서 비트(## Bnn)를 찾지 못해 비트 검사를 건너뜀")
    ad = story_mode == "ad"
    argument = story_mode == "argument"

    # ---- beat level
    for dup in docs.duplicate_beats:
        add("SL09", "warning", dup, f"비트 id {dup} 가 중복되어 첫 번째만 읽었다")
    run = 0
    for b in beats:
        fn = b.function
        if not fn:
            add("SL09", "warning", b.id, "function 이 없다", "story-beat-functions.yaml 의 id 중 하나를 적는다")
        elif fn not in registry:
            add("SL09", "warning", b.id, f"function {fn!r} 는 레지스트리에 없다", "story-beat-functions.yaml 의 id 를 쓴다")
        elif b.window and registry[fn]["window"] != b.window:
            add("SL09", "warning", b.id, f"function {fn} 의 window 는 {registry[fn]['window']} 인데 {b.window} 로 선언되었다")
        known = fn if fn in registry else None
        if known and not ad and known not in VALUE_EXEMPT:
            if b.value is None:
                add("SL03", "warning", b.id, "value 가 없거나 형식이 맞지 않다 (`<가치 축> + → -`)")
            elif b.value.start == b.value.end:
                add("SL03", "warning", b.id, f"가치 {b.value.axis} 가 {b.value.start} → {b.value.end} 로 바뀌지 않는다")
        if known in CONFLICT_FUNCTIONS and not ad and not argument and not b.fields.get("conflict"):
            add("SL04", "warning", b.id, "conflict 가 없다 (`A >< B (무엇을 두고)`)")
        if b.link == "and_then":
            run += 1
            if run == 2:
                add("SL05", "warning", b.id, "and_then 연결이 연속되어 사건 나열로 읽힌다", "but 또는 therefore 로 이을 수 있는지 본다")
        else:
            run = 0
        if known in CHOICE_FUNCTIONS and not ad and not argument and not b.fields.get("choice"):
            add("SL07", "warning", b.id, f"{known} 비트에 주인공의 choice 가 없다")

    # ---- SL08: net value change over all axes
    if not ad:
        axes: dict[str, list[sd.Beat]] = {}
        for b in beats:
            if b.value:
                axes.setdefault(b.value.axis, []).append(b)
        if len(axes) >= 1 and sum(len(v) for v in axes.values()) >= 2 and all(v[0].value.start == v[-1].value.end for v in axes.values()):
            ending = core.get("ending") if isinstance(core.get("ending"), dict) else {}
            open_ok = ending.get("type") == "open" and _filled(ending.get("open_reason"))
            add("SL08", "info" if open_ok else "warning", "PLT", "모든 가치 축의 순변화가 0이다 (시작과 끝이 같다)",
                "열린 결말이면 ending.open_reason 에 사유를 적는다" if not open_ok else "")

    # ---- SL06 setups
    if not ad:
        _check_setups(docs, project, add)

    # ---- SL10 scene heads
    ids = {b.id for b in beats}
    for sid, head in docs.scenes.items():
        missing = [name for name, val in (("목표", head.goal), ("장애", head.obstacle), ("전환", head.turn_beat)) if not val]
        if missing:
            add("SL10", "warning", sid, "씬 머리 누락: " + ", ".join(missing))
        elif beats and head.turn_beat not in ids:
            add("SL10", "warning", sid, f"전환 {head.turn_beat} 는 PLT 에 없는 비트다")

    # ---- SL11 / SL12
    if tier == "micro" and story_mode in ("drama", "mv") and not _filled(core.get("bookends")) and not any(f["target"] == "story_core.bookends" for f in findings):
        add("SL11", "info", "story_core.bookends", "bookends 미선언 (루프형이 아니면 시작·끝 이미지의 대비를 적어 둔다)")
    windows = (profiles.get("function_windows") or {}).get(tier)
    if windows and duration:
        for b in beats:
            if b.function in registry and b.t and b.function in windows:
                mid = (b.t[0] + b.t[1]) / 2 / duration * 100
                lo, hi = windows[b.function]
                if not lo <= mid <= hi:
                    add("SL12", "info", b.id, f"{b.function} 비트 중간이 {mid:.0f}% 지점 — {tier} 시드 {lo}-{hi}% 밖 (참고용)")
    return finish()


def _check_setups(docs: sd.StoryDocs, project: Path, add) -> None:
    order = {b.id: b.order for b in docs.beats}
    thr = thr_present(project)
    ledger_ids = thr_ids(project)
    planted: dict[str, str] = {}
    paid: dict[str, str] = {}
    for b in docs.beats:
        for kind, spid in b.setup_refs:
            (planted if kind == "plants" else paid).setdefault(spid, b.id)
    rows = {r["id"]: r for r in docs.setups}
    for spid, r in rows.items():
        if r["plant"]:
            planted.setdefault(spid, r["plant"])
        if r["payoff"]:
            paid.setdefault(spid, r["payoff"])
        if thr and not r["thr"]:
            add("SL06", "info", spid, f"{spid} 는 THR 에 등록되지 않았다 (THR 이 정본)")
        elif thr and ledger_ids is not None and r["thr"] not in ledger_ids:
            add("SL06", "info", spid, f"{spid} 의 thr {r['thr']} 가 story-logic.json threads 에 없다")
    if thr:
        return
    for spid in sorted(set(planted) | set(paid)):
        p, q = planted.get(spid), paid.get(spid)
        if p and not q:
            add("SL06", "warning", spid, f"{spid} 를 {p} 에서 심었지만 회수하는 비트가 없다")
        elif q and not p:
            add("SL06", "warning", spid, f"{spid} 를 {q} 에서 회수하지만 심은 비트가 없다")
        elif p in order and q in order and order[q] <= order[p]:
            add("SL06", "warning", spid, f"{spid} 의 회수({q})가 심기({p})보다 앞이거나 같다")
        elif (p and p not in order) or (q and q not in order):
            add("SL06", "warning", spid, f"{spid} 가 PLT 에 없는 비트를 가리킨다")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="promote SL01/SL03/SL09 to errors (exit 1)")
    args = ap.parse_args(argv)
    if not args.project.is_dir():
        print(f"error: project directory not found: {args.project}", file=sys.stderr)
        return 2
    result = lint(args.project, strict=args.strict)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result["summary_line"])
        for f in result["findings"]:
            print(f"  {f['severity']:7} {f['code']} {f['target']}: {f['message']}")
    return 1 if args.strict and any(f["severity"] == "error" for f in result["findings"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
