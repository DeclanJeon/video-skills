#!/usr/bin/env python3
"""Genre tone references (DES-62 §4.12): 2-3 references per brief, each with axes taken and rejected, each tied to an observation.

BRF carries an optional `## tone_refs` JSON block:
  {"tone_refs": [{"ref": "BMK-03" | "https://...", "role": "tone|structure|visual|sound", "axes_taken": ["pacing"], "axes_rejected": ["dialogue_density"],
                  "borrow_limit": "principles only, never scenes, lines or framing", "selection": {"genre": ["melodrama"]}?}]}

  TN01  not 2-3 references
  TN02  a reference with no axes_taken, no axes_rejected or no borrow_limit (copying a whole work)
  TN03  a BMK reference whose source lacks URL / publish date / collection date / comparison conditions (a bare URL is recorded as `unknown`, never `observed`)
  TN04  the combined selection of the references hits a concept_check rule that no single reference hits

Counts 2-3 and the role names are checklist practice (confidence I). Nothing here judges taste; `bor_draft` only tabulates.

Round 15: `check` exits 1 when any warning-severity finding exists (info
findings stay exit 0), so stage_bridge/CI can actually see the warnings
instead of a silent exit 0. `--json` prints findings as JSON.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROLES = ("tone", "structure", "visual", "sound")
MIN_REFS, MAX_REFS = 2, 3
OBS_FIELDS = {"URL": r"https?://\S+", "게시일": r"\d{4}-\d{2}-\d{2}", "수집일": r"\d{4}-\d{2}-\d{2}", "비교 조건": r"\S"}
BMK_ID = re.compile(r"^BMK-\d+$")


def read_refs(brf_text: str) -> list[dict]:
    import bible_blocks
    data = bible_blocks.extract(brf_text, "tone_refs")
    if data is None:
        return []
    refs = data.get("tone_refs")
    if not isinstance(refs, list):
        raise ValueError("## tone_refs needs a 'tone_refs' list")
    return refs


def observation(bmk_text: str | None) -> dict:
    """{'status': 'observed'|'unknown', 'missing': [...]}: observed only when every source field is present and non-empty."""
    if not bmk_text:
        return {"status": "unknown", "missing": list(OBS_FIELDS)}
    m = re.search(r"^##[ \t]+출처[ \t]*\r?\n(.*?)(?=^##[ \t]|\Z)", bmk_text, re.M | re.S)
    body = m.group(1) if m else ""
    missing = [k for k, pat in OBS_FIELDS.items() if not re.search(rf"{re.escape(k)}[ \t]*[:：][ \t]*{pat}", body)]
    return {"status": "observed" if not missing else "unknown", "missing": missing}


def check(refs: list[dict], bmk_texts: dict[str, str] | None = None) -> list[dict]:
    bmk_texts = bmk_texts or {}
    out: list[dict] = []
    if not MIN_REFS <= len(refs) <= MAX_REFS:
        out.append({"code": "TN01", "severity": "warning", "message": f"{len(refs)} tone references (expected {MIN_REFS}-{MAX_REFS}): one invites copying a single work, four or more dilutes the tone"})
    for i, r in enumerate(refs):
        ref = str(r.get("ref") or "").strip()
        label = ref or f"tone_refs[{i}]"
        if r.get("role") not in ROLES:
            out.append({"code": "TN02", "severity": "warning", "ref": label, "message": f"{label}: role must be one of {ROLES}"})
        for k in ("axes_taken", "axes_rejected"):
            if not isinstance(r.get(k), list) or not r[k]:
                out.append({"code": "TN02", "severity": "warning", "ref": label, "message": f"{label}: {k} must name at least one axis (do not take a whole work)"})
        if not str(r.get("borrow_limit") or "").strip():
            out.append({"code": "TN02", "severity": "warning", "ref": label, "message": f"{label}: borrow_limit is required"})
        if BMK_ID.match(ref):
            obs = observation(bmk_texts.get(ref))
            if obs["status"] != "observed":
                out.append({"code": "TN03", "severity": "warning", "ref": label, "message": f"{label}: BMK source lacks {', '.join(obs['missing'])}: recorded as unknown"})
        else:
            out.append({"code": "TN03", "severity": "info", "ref": label, "message": f"{label}: not a BMK observation: recorded as unknown, not observed"})
    out += _combination(refs)
    return out


def _merge(sels: list[dict]) -> dict:
    merged: dict = {}
    for s in sels:
        for k, v in s.items():
            if k == "direction" and isinstance(v, dict):
                d = merged.setdefault("direction", {})
                for dk, dv in v.items():
                    cur = d.setdefault(dk, [])
                    cur += [x for x in (dv if isinstance(dv, list) else [dv]) if x not in cur]
            else:
                cur = merged.setdefault(k, [])
                cur += [x for x in (v if isinstance(v, list) else [v]) if x not in cur]
    return merged


def _combination(refs: list[dict]) -> list[dict]:
    sels = [r["selection"] for r in refs if isinstance(r.get("selection"), dict)]
    if len(sels) < 2:
        return []
    import concept_check as cc
    rules = cc.DEFAULT_RULES
    single = {i["rule"] for s in sels for i in cc.compatibility(s, rules)}
    out = []
    for i in cc.compatibility(_merge(sels), rules):
        if i["rule"] not in single and i["severity"] in ("error", "warn", "warning"):
            out.append({"code": "TN04", "severity": "warning", "rule": i["rule"], "message": f"the combined references hit {i['rule']}: {i['message']}"})
    return out


def bor_draft(refs: list[dict]) -> str:
    """A table for the BOR author: where each role comes from. A draft: the author confirms and may reject any row."""
    lines = ["> 초안: 확정은 작성자 (tone_refs_check.bor_draft)", "", "| 역할 | 레퍼런스 | 가져오는 축 | 가져오지 않는 축 | 차용 한계 |", "|---|---|---|---|---|"]
    for r in refs:
        lines.append(f"| {r.get('role', '')} | {r.get('ref', '')} | {', '.join(r.get('axes_taken') or [])} | {', '.join(r.get('axes_rejected') or [])} | {r.get('borrow_limit', '')} |")
    return "\n".join(lines) + "\n"


def attach_structure(bmk_text: str, measure: dict, measure_file: str) -> str:
    """Append (or replace) a `## 구조 수치` section: tool-measured numbers of the reference video, labelled as measured by the tool."""
    c = measure.get("cuts_by_window") or {}
    lines = ["## 구조 수치", "", f"측정 도구: scripts/corpus/shorts_structure_measure.py (파일 `{measure_file}`, 원본 영상은 저장소 밖)", "",
             f"- 길이 {measure.get('duration')}초, 컷 {measure.get('n_shots')}개, 첫 컷 {measure.get('first_cut_s')}초, 평균 컷 길이 {measure.get('asl_s')}초",
             f"- 구간별 컷 수 {json.dumps(c, ensure_ascii=False)}",
             f"- 첫 소리 {(measure.get('audio') or {}).get('first_sound_s')}초, 라우드니스 {measure.get('loudness_lufs')} LUFS", "",
             "한계: 컷 검출은 장면 전환 임계 기반이며 오검출이 있을 수 있고, 위 수치는 관측이지 규칙이 아니다."]
    section = "\n".join(lines) + "\n"
    stripped = re.sub(r"^##[ \t]+구조 수치[ \t]*\r?\n.*?(?=^##[ \t]|\Z)", "", bmk_text, flags=re.M | re.S).rstrip("\n")
    return stripped + "\n\n" + section


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check"); p.add_argument("--brf", type=Path, required=True); p.add_argument("--bmk-dir", type=Path)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("bor-draft"); p.add_argument("--brf", type=Path, required=True)
    p = sub.add_parser("attach"); p.add_argument("--bmk", type=Path, required=True); p.add_argument("--measure", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "attach":
        m = json.loads(a.measure.read_text(encoding="utf-8"))
        m = m[0] if isinstance(m, list) else m
        a.bmk.write_text(attach_structure(a.bmk.read_text(encoding="utf-8"), m, a.measure.name), encoding="utf-8")
        print(f"attached to {a.bmk}")
        return 0
    refs = read_refs(a.brf.read_text(encoding="utf-8"))
    if a.cmd == "bor-draft":
        print(bor_draft(refs), end="")
        return 0
    texts = {p.stem: p.read_text(encoding="utf-8") for p in a.bmk_dir.glob("BMK-*.md")} if a.bmk_dir else {}
    found = check(refs, texts)
    if a.json:
        print(json.dumps(found, ensure_ascii=False, indent=1))
    else:
        print("\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in found) or "OK")
    return 1 if any(f["severity"] == "warning" for f in found) else 0


if __name__ == "__main__":
    raise SystemExit(main())
