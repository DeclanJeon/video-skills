#!/usr/bin/env python3
"""direction-brief.json 검증기 — S0b Direction Brief Lock 산출물 검사 (DES-63 §2.1).

방향 확정을 대화가 아니라 파일(<ROOT>/00_brief/direction-brief.json)로 남기고,
핵심 3축(① 목적·플랫폼·타깃 ④ 핵심 주체·스토리·메시지 ⑦ 제약·종료점)이
사용자 explicit/choice/delegated로 확정됐는지 기계 검사한다.
도구 기본값(assumed)은 확정으로 치지 않는다.

도입 단계라 기본은 warning 모드다: 차단 사유가 있어도 경고만 내고 종료 코드 0.
차단 승격은 --strict 플래그로만 한다 (시범 후 재판단).

사용:
  direction_brief.py check --project <ROOT> [--json] [--strict]
                           [--blocking-axes purpose,subject_message,constraints_endpoint]
  direction_brief.py init --project <ROOT> --request "<요청>" [--route R-LIVE]
                          [--project-id ID] [--skill-mode beginner|guided|expert]
                          [--genre-profile <genre_profile.py --json 출력 파일>]
  direction_brief.py template --out <path>
  direction_brief.py diff --old <brief.json> --new <brief.json> [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA = "direction-brief@v1"
KST = timezone(timedelta(hours=9))

AXES: dict[str, str] = {
    "purpose": "① 목적·플랫폼·타깃",
    "reference": "② 레퍼런스 영상/링크/분위기",
    "format_style": "③ 포맷·장르·화풍",
    "subject_message": "④ 핵심 주체·스토리·메시지",
    "length_rhythm": "⑤ 길이·호흡·카메라 무드",
    "sound_subtitle": "⑥ 사운드·대사·자막 크기",
    "constraints_endpoint": "⑦ 제약·금지사항·종료점",
}
DEFAULT_BLOCKING_AXES = ["purpose", "subject_message", "constraints_endpoint"]
SOURCES = {"explicit", "choice", "delegated", "assumed", "unset"}
PASS_SOURCES = {"explicit", "choice", "delegated"}
SKILL_MODES = {"beginner", "guided", "expert"}
PREPROD_MODES = {"standard", "frame_driven"}
AUTONOMY_MODES = {"checkpoint_3", "legacy_stepwise"}
REFERENCE_KINDS = {"none", "link", "file", "mood_only"}
BORROW_SCOPES = {"camera_rhythm", "layout_subtitle", "reverse_report_first"}
# Round 15: per-reference intake record (references[]). Rights gaps are
# warnings (warning mode), never retro-blocking for legacy briefs.
INTENDED_USES = {"personal", "monetized", "ad", "client_delivery", "internal"}
REFERENCE_ASSET_KINDS = {"video", "image", "audio", "identity", "voice", "other"}
CONSENT_STATUSES = {"n/a", "granted", "unverified", "denied"}

# genre_profile.py axes 키 → direction-brief 축. explicit만 확정으로 복사하고
# default/derived는 assumed로 기록한다 (확정 아님).
GENRE_AXIS_MAP = {
    "platform": "purpose",
    "format": "format_style",
    "medium_family": "format_style",
    "aspect": "format_style",
    "duration_s": "length_rhythm",
    "length_class": "length_rhythm",
}

# 방향 변경 시 재검수할 영향 단계 (DES-63 §2.1 diff)
IMPACT_STAGES = {
    "purpose": ["P0", "P3"],
    "reference": ["P0", "P3"],
    "format_style": ["P2", "P3"],
    "subject_message": ["P0", "P1", "P2"],
    "length_rhythm": ["P3"],
    "sound_subtitle": ["P5B_VOICE"],
    "constraints_endpoint": ["QAF"],
}


def now_iso() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def empty_axis() -> dict[str, Any]:
    return {"value": "", "source": "unset", "confidence": None,
            "evidence": [], "structured": {}}


def _resolve_preprod_mode(request: str, route: str, explicit: str | None) -> tuple[str, str]:
    pre_scripts = str(Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts")
    if pre_scripts not in sys.path:
        sys.path.insert(0, pre_scripts)
    from cp2 import stage_gate  # noqa: PLC0415

    exp = None if explicit in (None, "", "auto") else explicit
    return stage_gate.resolve_default_preprod_mode(request=request, route=route or None, explicit=exp)


def skeleton(request: str = "", route: str = "", project_id: str = "",
             skill_mode: str = "guided", preprod_mode: str | None = None,
             autonomy_mode: str = "checkpoint_3",
             with_comments: bool = False) -> dict[str, Any]:
    ts = now_iso()
    resolved_pmode, _pmode_reason = _resolve_preprod_mode(request, route, preprod_mode)
    brief: dict[str, Any] = {
        "schema": SCHEMA,
        "project_id": project_id,
        "created_at": ts,
        "updated_at": ts,
        "request_raw": request,
        "route": route,
        "skill_mode": skill_mode,
        "preprod_mode": resolved_pmode,
        "autonomy_mode": autonomy_mode,
        "axes": {axis_id: empty_axis() for axis_id in AXES},
        "reference": {"kind": "none", "url_or_path": "",
                      "borrow_scope": None, "source": "unset"},
        # Round 15: one intake record per reference actually looked at.
        # {url_or_path, sha256, owner, license, consent_status, asset_kind,
        #  borrow_scope, axes_taken[], axes_rejected[]}
        "references": [],
        "intended_use": None,  # personal|monetized|ad|client_delivery|internal
        "open_axes": list(AXES),
        "approval": None,
        "tool_recommendations": [],
        "history": [],
        "notes": "",
    }
    if with_comments:
        for axis_id, label in AXES.items():
            brief["axes"][axis_id]["_comment"] = (
                f"{label}. value=자유 텍스트, source=explicit(직접 말함)/choice(선택지에서 고름)"
                "/delegated('알아서' 위임)/assumed(도구 기본값, 확정 아님)/unset(미정). "
                "핵심 3축(purpose·subject_message·constraints_endpoint)은 assumed/unset이면 게이트에서 걸린다."
            )
        brief["_comment"] = (
            "direction-brief.json 템플릿. _comment 필드는 검증기가 무시한다. "
            "approval은 사용자 승인 원문을 받은 뒤에만 채운다."
        )
    return brief


def brief_path(project: Path) -> Path:
    return project / "00_brief" / "direction-brief.json"


def open_axes_of(brief: dict[str, Any]) -> list[str]:
    axes = brief.get("axes") if isinstance(brief.get("axes"), dict) else {}
    out = []
    for axis_id in AXES:
        axis = axes.get(axis_id)
        if not isinstance(axis, dict) or axis.get("source") not in PASS_SOURCES \
                or not str(axis.get("value") or "").strip():
            out.append(axis_id)
    return out


def validate(brief: Any, blocking_axes: list[str]) -> dict[str, Any]:
    """스키마·게이트 검사. blocking=차단 사유, warnings=경고 (모드 적용 전 원본 판정)."""
    blocking: list[str] = []
    warnings: list[str] = []
    if not isinstance(brief, dict):
        return {"blocking": ["direction-brief.json 최상위가 객체가 아님"],
                "warnings": [], "open_axes": list(AXES), "mode": None}

    if brief.get("schema") != SCHEMA:
        blocking.append(f"schema 불일치: {brief.get('schema')!r} (기대 {SCHEMA!r})")
    for field in ("project_id", "created_at", "updated_at", "request_raw", "route"):
        if not isinstance(brief.get(field), str) or not brief[field].strip():
            blocking.append(f"필수 필드 누락/빈 값: {field}")
    if brief.get("skill_mode") not in SKILL_MODES:
        blocking.append(f"skill_mode 값 오류: {brief.get('skill_mode')!r} "
                        f"(허용 {sorted(SKILL_MODES)})")
    pmode = brief.get("preprod_mode")
    if pmode is not None and pmode not in PREPROD_MODES:
        blocking.append(f"preprod_mode 값 오류: {pmode!r} "
                        f"(허용 {sorted(PREPROD_MODES)})")
    amode = brief.get("autonomy_mode")
    if amode is not None and amode not in AUTONOMY_MODES:
        blocking.append(f"autonomy_mode 값 오류: {amode!r} "
                        f"(허용 {sorted(AUTONOMY_MODES)})")

    axes = brief.get("axes")
    if not isinstance(axes, dict):
        blocking.append("axes 누락 또는 객체 아님")
        axes = {}
    for axis_id, label in AXES.items():
        axis = axes.get(axis_id)
        if not isinstance(axis, dict):
            blocking.append(f"{axis_id}({label}): 축 누락")
            continue
        value = axis.get("value")
        source = axis.get("source")
        if not isinstance(value, str):
            blocking.append(f"{axis_id}({label}): value가 문자열 아님")
            value = ""
        if source not in SOURCES:
            blocking.append(f"{axis_id}({label}): source 값 오류 {source!r} "
                            f"(허용 {sorted(SOURCES)})")
            continue
        conf = axis.get("confidence")
        if conf is not None and not (isinstance(conf, (int, float))
                                     and not isinstance(conf, bool) and 0.0 <= conf <= 1.0):
            blocking.append(f"{axis_id}({label}): confidence 범위 오류 {conf!r} (0.0–1.0 또는 null)")
        confirmed = source in PASS_SOURCES and bool(value.strip())
        if not confirmed:
            reason = (f"{axis_id}({label}): source={source}"
                      + ("" if value.strip() else ", value 비어 있음")
                      + " — 인터뷰로 확정하거나 '알아서' 위임을 delegated로 기록")
            if axis_id in blocking_axes:
                blocking.append(reason)
            else:
                warnings.append(reason)

    ref = brief.get("reference")
    if not isinstance(ref, dict):
        blocking.append("reference 누락 또는 객체 아님")
    else:
        kind = ref.get("kind")
        if kind not in REFERENCE_KINDS:
            blocking.append(f"reference.kind 값 오류: {kind!r} (허용 {sorted(REFERENCE_KINDS)})")
        if kind in ("link", "file") and not str(ref.get("url_or_path") or "").strip():
            warnings.append(f"reference.kind={kind}인데 url_or_path 비어 있음")
        scope = ref.get("borrow_scope")
        if scope is not None and scope not in BORROW_SCOPES:
            blocking.append(f"reference.borrow_scope 값 오류: {scope!r} "
                            f"(허용 {sorted(BORROW_SCOPES)} 또는 null)")
        elif kind in ("link", "file", "mood_only") and scope is None:
            warnings.append("reference 있음, borrow_scope(차용 범위) 미정 — "
                            "camera_rhythm/layout_subtitle/reverse_report_first 중 선택")
        if ref.get("source") not in SOURCES:
            blocking.append(f"reference.source 값 오류: {ref.get('source')!r}")

    intended = brief.get("intended_use")
    if intended is not None and intended not in INTENDED_USES:
        warnings.append(f"intended_use 값 오류: {intended!r} (허용 {sorted(INTENDED_USES)} 또는 null) — "
                        "수익화 여부 한 질문으로 정하면 권리 판정 프로파일이 된다")

    refs = brief.get("references")
    if refs is not None:
        if not isinstance(refs, list):
            blocking.append("references가 배열이 아님 (건별 인테이크 기록 배열)")
        else:
            import re as _re
            for i, item in enumerate(refs):
                label = f"references[{i}]"
                if not isinstance(item, dict):
                    blocking.append(f"{label}: 객체가 아님")
                    continue
                if not str(item.get("url_or_path") or "").strip():
                    warnings.append(f"{label}: url_or_path 비어 있음 — 어느 레퍼런스인지 추적 불가")
                sha = item.get("sha256")
                if sha is not None and not (isinstance(sha, str) and _re.fullmatch(r"[0-9a-f]{64}", sha)):
                    warnings.append(f"{label}: sha256 형식 오류 (64자리 hex 또는 null)")
                elif not sha:
                    warnings.append(f"{label}: sha256 없음 — 본 파일이 그 파일인지 고정 불가")
                if not str(item.get("owner") or "").strip():
                    warnings.append(f"{label}: owner(소유자/출처) 미기록")
                if not str(item.get("license") or "").strip() and not str(item.get("consent_status") or "").strip():
                    warnings.append(f"{label}: license/consent 미기록 — 권리 확인 전 차용 금지, unverified로 정직 표기")
                consent = item.get("consent_status")
                if consent is not None and consent not in CONSENT_STATUSES:
                    warnings.append(f"{label}: consent_status 값 오류 {consent!r} (허용 {sorted(CONSENT_STATUSES)})")
                if item.get("asset_kind") in ("identity", "voice") and consent != "granted":
                    warnings.append(f"{label}: {item.get('asset_kind')} 레퍼런스인데 consent granted 아님 "
                                    f"({consent!r}) — 제작 전 동의 확인 필요")
                scope = item.get("borrow_scope")
                if scope is not None and scope not in BORROW_SCOPES:
                    warnings.append(f"{label}: borrow_scope 값 오류 {scope!r} (허용 {sorted(BORROW_SCOPES)} 또는 null)")
                elif scope is None:
                    warnings.append(f"{label}: borrow_scope(차용 범위) 미정")
                for field in ("axes_taken", "axes_rejected"):
                    if not isinstance(item.get(field), list) or not item[field]:
                        warnings.append(f"{label}: {field} 비어 있음 — 가져오는 축/안 가져오는 축을 건별로 명시")

    approval = brief.get("approval")
    if approval is None:
        blocking.append("approval 없음 — 7줄 요약표를 보여주고 사용자 승인을 기록해야 함 "
                        "(검증기는 형식만 보장, 승인 위조는 막지 못함)")
    elif not isinstance(approval, dict):
        blocking.append("approval이 객체 또는 null이 아님")
    else:
        for field in ("approved_by", "approved_at", "approval_text", "summary_shown"):
            if not isinstance(approval.get(field), str) or not approval[field].strip():
                blocking.append(f"approval.{field} 누락/빈 값")

    computed_open = open_axes_of(brief)
    declared_open = brief.get("open_axes")
    if declared_open != computed_open:
        warnings.append(f"open_axes 불일치: 파일 {declared_open!r} vs 재계산 {computed_open!r} "
                        "(파일은 고치지 않음)")

    return {"blocking": blocking, "warnings": warnings,
            "open_axes": computed_open, "mode": brief.get("skill_mode")}


def cmd_check(args: argparse.Namespace) -> int:
    blocking_axes = ([a.strip() for a in args.blocking_axes.split(",") if a.strip()]
                     if args.blocking_axes else list(DEFAULT_BLOCKING_AXES))
    unknown = [a for a in blocking_axes if a not in AXES]
    path = brief_path(Path(args.project))
    result: dict[str, Any] = {
        "ok": True, "mode": "strict" if args.strict else "warning",
        "path": str(path), "legacy": False,
        "blocking": [], "warnings": [], "open_axes": [], "skill_mode": None,
    }
    if unknown:
        result["warnings"].append(f"알 수 없는 blocking 축 무시: {unknown}")
        blocking_axes = [a for a in blocking_axes if a in AXES]

    if not path.is_file():
        # 구 프로젝트(브리프 도입 전)는 warning으로 시작, 강제 소급 없음.
        result["legacy"] = True
        result["open_axes"] = list(AXES)
        msg = (f"direction-brief.json 없음: {path} — S0b 인터뷰 후 "
               "direction_brief.py init으로 생성 (구 프로젝트면 warning으로 통과)")
        if args.strict:
            result["blocking"].append(msg)
        else:
            result["warnings"].append(msg)
    else:
        try:
            brief = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            msg = f"JSON 파싱 오류 {path}:{e.lineno}:{e.colno} {e.msg} — 직접 편집한 부분을 확인"
            if args.strict:
                result["blocking"].append(msg)
            else:
                result["warnings"].append(msg)
            brief = None
        if brief is not None:
            verdict = validate(brief, blocking_axes)
            result["open_axes"] = verdict["open_axes"]
            result["skill_mode"] = verdict["mode"]
            result["warnings"].extend(verdict["warnings"])
            if args.strict:
                result["blocking"].extend(verdict["blocking"])
            else:
                # warning 모드: 차단 사유는 would_block으로만 알리고 통과시킨다.
                result["would_block"] = verdict["blocking"]
                result["warnings"].extend(
                    f"[warning 모드, --strict면 차단] {b}" for b in verdict["blocking"])

    result["ok"] = not result["blocking"]
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"direction-brief check: {'OK' if result['ok'] else 'BLOCKED'} "
              f"(mode={result['mode']}, legacy={result['legacy']}, path={path})")
        for b in result["blocking"]:
            print(f"  BLOCK: {b}")
        for w in result["warnings"]:
            print(f"  warn: {w}")
        if result["open_axes"]:
            print(f"  open_axes: {', '.join(result['open_axes'])}")
    return 0 if result["ok"] else 1


def apply_genre_profile(brief: dict[str, Any], profile: dict[str, Any]) -> None:
    """genre_profile axes를 브리프 초안에 복사. explicit만 확정, 나머지는 assumed."""
    if profile.get("route") and not brief["route"]:
        brief["route"] = profile["route"]
    for gkey, axis_id in GENRE_AXIS_MAP.items():
        gaxis = (profile.get("axes") or {}).get(gkey)
        if not isinstance(gaxis, dict):
            continue
        axis = brief["axes"][axis_id]
        values = gaxis.get("values") or ([gaxis["value"]] if "value" in gaxis else [])
        text = ", ".join(str(v) for v in values)
        if not text:
            continue
        axis["value"] = f"{axis['value']}; {gkey}={text}" if axis["value"] else f"{gkey}={text}"
        axis["structured"][gkey] = values[0] if len(values) == 1 else values
        axis["evidence"].extend(str(e) for e in gaxis.get("evidence") or [])
        conf = gaxis.get("confidence")
        if isinstance(conf, (int, float)):
            axis["confidence"] = conf if axis["confidence"] is None else min(axis["confidence"], conf)
        # 한 축에 explicit와 default가 섞이면 약한 쪽(assumed)이 이긴다.
        if gaxis.get("source") == "explicit" and axis["source"] in ("unset", "explicit"):
            axis["source"] = "explicit"
        else:
            axis["source"] = "assumed"


def write_summary_md(brief: dict[str, Any], md_path: Path) -> None:
    lines = [
        "<!-- 보기용 요약. 정본은 direction-brief.json이며 이 파일을 고쳐도 JSON에 반영되지 않는다. -->",
        "",
        f"# Direction Brief — {brief.get('project_id') or '(project_id 미정)'}",
        "",
        f"- 요청 원문: {brief.get('request_raw', '')}",
        f"- route: {brief.get('route', '')} · skill_mode: {brief.get('skill_mode', '')} · preprod_mode: {brief.get('preprod_mode', 'standard')}",
        "",
        "| 축 | 값 | source |",
        "|---|---|---|",
    ]
    for axis_id, label in AXES.items():
        axis = brief["axes"][axis_id]
        value = str(axis.get("value") or "(미정)").replace("|", "\\|")
        lines.append(f"| {label} | {value} | {axis.get('source')} |")
    approval = brief.get("approval")
    lines += ["", f"승인: {approval['approval_text'] if approval else '미승인'}"]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def cmd_init(args: argparse.Namespace) -> int:
    project = Path(args.project)
    path = brief_path(project)
    if path.is_file() and not args.force:
        print(json.dumps({"ok": False, "error": f"이미 존재: {path} (덮어쓰려면 --force)"},
                         ensure_ascii=False))
        return 1
    resolved_pmode, pmode_reason = _resolve_preprod_mode(
        args.request, args.route or "", args.preprod_mode
    )
    brief = skeleton(request=args.request, route=args.route or "",
                     project_id=args.project_id or project.name,
                     skill_mode=args.skill_mode,
                     preprod_mode=resolved_pmode)
    if args.genre_profile:
        profile = json.loads(Path(args.genre_profile).read_text(encoding="utf-8"))
        apply_genre_profile(brief, profile)
        if args.preprod_mode in (None, "", "auto"):
            resolved_pmode, pmode_reason = _resolve_preprod_mode(
                args.request, brief.get("route") or "", None
            )
            brief["preprod_mode"] = resolved_pmode
    brief["open_axes"] = open_axes_of(brief)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(brief, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_summary_md(brief, path.with_name("direction-brief.md"))
    print(json.dumps({"ok": True, "path": str(path), "preprod_mode": brief["preprod_mode"],
                      "preprod_mode_reason": pmode_reason, "open_axes": brief["open_axes"],
                      "next": "빠진 축 인터뷰 → 7줄 요약표 승인 → direction_brief.py check"},
                     ensure_ascii=False))
    return 0


def cmd_template(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(skeleton(with_comments=True), ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(json.dumps({"ok": True, "path": str(out),
                      "next": "축 value/source를 채워 <ROOT>/00_brief/direction-brief.json으로 두고 check 실행"},
                     ensure_ascii=False))
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    old = json.loads(Path(args.old).read_text(encoding="utf-8"))
    new = json.loads(Path(args.new).read_text(encoding="utf-8"))
    changes = []
    for axis_id, label in AXES.items():
        o = (old.get("axes") or {}).get(axis_id) or {}
        n = (new.get("axes") or {}).get(axis_id) or {}
        if o.get("value") != n.get("value") or o.get("source") != n.get("source"):
            changes.append({
                "axis": axis_id, "label": label,
                "from": o.get("value", ""), "to": n.get("value", ""),
                "from_source": o.get("source"), "to_source": n.get("source"),
                "impact_stages": IMPACT_STAGES[axis_id],
            })
    result = {"changed_axes": [c["axis"] for c in changes], "changes": changes,
              "impact_stages": sorted({s for c in changes for s in c["impact_stages"]}),
              "note": "변경 승인 시 history에 기록하고 영향 단계만 재검수 (전체 재제작 금지)"}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        for c in changes:
            print(f"{c['label']}: {c['from']!r} → {c['to']!r} (영향 {c['impact_stages']})")
        if not changes:
            print("변경 없음")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check", help="direction-brief.json 검사 (기본 warning 모드)")
    p.add_argument("--project", required=True)
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true",
                   help="차단 승격: 핵심 3축 assumed/unset·승인 없음·파일 없음을 차단 (기본은 경고만)")
    p.add_argument("--blocking-axes", help="차단 축 override (쉼표 구분). 기본 purpose,subject_message,constraints_endpoint")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("init", help="브리프 초안 생성 (genre_profile explicit만 확정으로 복사)")
    p.add_argument("--project", required=True)
    p.add_argument("--request", required=True)
    p.add_argument("--route")
    p.add_argument("--project-id")
    p.add_argument("--skill-mode", choices=sorted(SKILL_MODES), default="guided")
    p.add_argument("--preprod-mode", choices=["auto", *sorted(PREPROD_MODES)], default="auto",
                   help="프리프로덕션 모드: auto(신규 기본 standard 정밀 설계 + 선택적 Start/End 프레임 잠금·체이닝, 러프/초고속 요청 시 frame_driven) | standard | frame_driven (DES-100)")
    p.add_argument("--genre-profile", help="genre_profile.py --json 출력 파일 경로")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("template", help="전문가 직접 편집용 빈 스키마 생성")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_template)

    p = sub.add_parser("diff", help="방향 변경 축과 영향 단계 계산")
    p.add_argument("--old", required=True)
    p.add_argument("--new", required=True)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_diff)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
