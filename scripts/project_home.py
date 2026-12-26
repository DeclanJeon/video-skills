"""프로젝트 홈(폴더 분류) — DES-42-HOME.

영상 프로젝트를 `<Media_Studio>/<장르 버킷>/<project_id>/` 안에만 만들게 한다. 분류 근거는
`genre_profile.py`의 S0 판정 결과(route·format·subgenre·episode_structure)이고, 규칙표는
`references/folder-taxonomy.json`이 정본이다. 규칙에 없는 장르가 나오면 새 번호 폴더를
제안하고, 승인되면 등록해 다음부터 그 폴더로 보낸다.

CLI:
  classify --request "<문장>" [--scope pre|full] [--root DIR] [--json]
  classify --gpr <S0 JSON 파일> [--root DIR] [--json]
  create   --id <project_id> --request "<문장>" [--root DIR]
  check    --project <경로> --request "<문장>" [--root DIR]
  buckets  [--root DIR]
  add-bucket --id <id> --label <라벨> [--number N] [--kind production]

종료 코드: 0 정상, 2 새 장르(버킷 없음), 3 잘못된 입력.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REGISTRY_NAME = "folder-taxonomy.json"
LOCAL_REGISTRY_DIR = "_taxonomy"
_REPO_REGISTRY = Path(__file__).resolve().parents[1] / "references" / REGISTRY_NAME


class RegistryError(ValueError):
    """폴더 분류 규칙을 지킬 수 없는 입력."""


# ── 레지스트리 ──────────────────────────────────────────────────────────────

def _local_registry_path(root: Path) -> Path:
    return Path(root) / LOCAL_REGISTRY_DIR / REGISTRY_NAME


def load_registry(root: str | os.PathLike | None = None) -> dict:
    """프로젝트 루트에 로컬 사본이 있으면 그것을, 없으면 저장소 정본을 읽는다."""
    path = _local_registry_path(Path(root).expanduser()) if root else None
    if path is None or not path.is_file():
        path = _REPO_REGISTRY
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("buckets") or not data.get("rules"):
        raise RegistryError(f"분류표가 비었습니다: {path}")
    return data


def _save_registry(registry: dict, root: Path) -> Path:
    path = _local_registry_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def bucket_by_id(registry: dict, bucket_id: str) -> dict | None:
    return next((b for b in registry["buckets"] if b["id"] == bucket_id), None)


def next_free_number(registry: dict, lo: int, hi: int) -> int:
    used = {b["number"] for b in registry["buckets"]}
    for n in range(lo, hi + 1):
        if n not in used:
            return n
    raise RegistryError(f"{lo}~{hi} 범위에 빈 번호가 없습니다. 번호 체계를 먼저 넓히세요.")


def add_bucket(proposal: dict, root=None, registry: dict | None = None) -> dict:
    """새 버킷을 등록하고 폴더를 만든다. root를 주면 그 루트의 로컬 분류표에 기록한다."""
    registry = registry or load_registry(root)
    number = int(proposal["number"])
    label = (proposal.get("label") or "").strip()
    slug = (proposal.get("slug") or "").strip()
    bucket_id = proposal.get("id") or f"{number:02d}_{slug}"
    if not slug:
        slug = _slug(bucket_id.split("_", 1)[-1] if "_" in bucket_id else bucket_id)
    if bucket_by_id(registry, bucket_id) or any(b["number"] == number for b in registry["buckets"]):
        raise RegistryError(f"이미 쓰는 번호/이름입니다: {bucket_id}")
    if not label:
        raise RegistryError("새 버킷에는 label이 필요합니다.")
    bucket = {"number": number, "id": bucket_id, "label": label,
              "kind": proposal.get("kind", registry["new_bucket"]["kind"]),
              "desc": proposal.get("desc") or f"{label} — 규칙 추가 시점에 생성"}
    registry["buckets"].append(bucket)
    registry["buckets"].sort(key=lambda b: b["number"])
    if slug and not any(r.get("bucket") == bucket_id for r in registry["rules"]):
        registry["rules"].append({"id": f"genre-{slug}", "priority": 65,
                                  "match": proposal.get("match") or {"any": [slug]},
                                  "bucket": bucket_id,
                                  "reason": "처음 나온 장르라 새 버킷으로 등록했다(add-bucket)."})
        registry["rules"].sort(key=lambda r: -r["priority"])
    root_path = Path(root).expanduser() if root else Path(registry["root_default"]).expanduser()
    (root_path / bucket_id).mkdir(parents=True, exist_ok=True)
    _save_registry(registry, root_path)
    return bucket


# ── 신호 추출 ───────────────────────────────────────────────────────────────

def _values(slot) -> list[str]:
    if isinstance(slot, dict):
        return list(slot.get("values") or [])
    if isinstance(slot, list):
        return list(slot)
    if isinstance(slot, str):
        return [slot]
    return []


def signals_of(gpr: dict) -> dict:
    axes = gpr.get("axes") or {}
    sig = {"route": gpr.get("route") or ""}
    for axis in ("format", "subgenre", "genre", "platform", "episode_structure", "length_class"):
        sig[axis] = _values(axes.get(axis))
    return sig


def _rule_matches(rule: dict, sig: dict) -> bool:
    match = rule.get("match") or {}
    if not match:
        return True
    for key, wanted in match.items():
        if key == "any":  # 어느 축에 있든 잡는다 — add-bucket이 만드는 새 장르 규칙
            if not set(wanted) & {v for k, vals in sig.items() if isinstance(vals, list) for v in vals}:
                return False
            continue
        if not wanted:
            continue
        have = sig.get(key)
        have_list = have if isinstance(have, list) else [have]
        if not set(wanted) & set(have_list):
            return False
    return True


def _pick_rule(registry: dict, sig: dict) -> dict | None:
    for rule in sorted(registry["rules"], key=lambda r: -r["priority"]):
        if _rule_matches(rule, sig):
            return rule
    return None


def _vocabulary(registry: dict) -> set[str]:
    known = set(registry.get("generic_signals") or [])
    for rule in registry["rules"]:
        for values in (rule.get("match") or {}).values():
            known |= set(values)
    return known


def _unknown_genre(registry: dict, sig: dict) -> str | None:
    """규칙표에 한 번도 나오지 않은 장르 값 — 새 버킷 후보."""
    known = _vocabulary(registry)
    for axis in ("subgenre", "format"):
        for value in sig.get(axis) or []:
            if value and value not in known:
                return axis, value
    return None


def profile(request: str) -> dict:
    """S0 판정을 직접 돌린다(제작 요청 첫 단계와 같은 결과)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts"))
    import genre_profile  # noqa: PLC0415

    built = genre_profile.build(request)
    decided = genre_profile.decide(built)
    out = dict(built)
    out.update(decided)
    return out


def _resolve_gpr(text: str | None, gpr: dict | None) -> dict:
    if gpr:
        return gpr
    if not text:
        raise RegistryError("--request 또는 --gpr 중 하나는 필요합니다.")
    return profile(text)


# ── 분류 ────────────────────────────────────────────────────────────────────

def classify(text: str | None = None, gpr: dict | None = None, scope: str = "full",
             root=None, registry: dict | None = None, genre: str | None = None) -> dict:
    """요청/판정 결과 → {action, bucket, target, rule, signals, reason}.

    `genre`는 S0가 이름을 못 붙인 새 장르를 감독이 직접 지정할 때 쓴다(예: asmr_visual).
    지정된 값은 format·subgenre 양쪽 신호로 들어가 규칙과 새 버킷 판정이 모두 잡는다.
    """
    registry = registry or load_registry(root)
    data = _resolve_gpr(text, gpr)
    sig = signals_of(data)
    if genre:
        g = _slug(genre)
        sig["format"] = [g] + [v for v in sig.get("format") or [] if v != g]
        sig["subgenre"] = [g] + [v for v in sig.get("subgenre") or [] if v != g]
    root_path = Path(root).expanduser() if root else Path(registry["root_default"]).expanduser()
    base = {"signals": sig, "root": str(root_path), "route": sig.get("route")}

    if sig.get("route") in registry.get("no_project_routes", []):
        return {**base, "action": "no_project", "bucket": None, "target": None, "rule": None,
                "reason": "자막만 입히는 요청은 프로젝트를 만들지 않는다(DES-34)."}

    if scope == "pre":
        bucket_id = registry["scope_buckets"]["pre"]
        return {**base, "action": "create", "bucket": bucket_id, "target": str(root_path / bucket_id),
                "rule": "scope-pre", "reason": "영상 산출 없이 문서만 요청했으므로 기획 버킷."}

    rule = _pick_rule(registry, sig)
    if rule is None:
        return {**base, "action": "no_project", "bucket": None, "target": None, "rule": None,
                "reason": "분류 규칙을 찾지 못했습니다."}

    # 기본 규칙까지 내려왔는데 장르 값이 처음 보는 것이면 → 새 번호 폴더를 제안한다.
    if rule["id"] == registry.get("fallback_rule"):
        unknown = _unknown_genre(registry, sig)
        if unknown:
            axis, value = unknown
            lo, hi = registry["numbering"]["new_bucket_range"]
            number = next_free_number(registry, lo, hi)
            slug = _slug(value)
            proposal = {"number": number, "id": f"{number:02d}_{slug}",
                        "label": value.replace("_", " "),
                        "kind": registry["new_bucket"]["kind"], "slug": slug,
                        "match": {axis: [value]}}
            return {**base, "action": "new_bucket", "bucket": None, "target": None, "rule": rule["id"],
                    "proposal": proposal,
                    "reason": f"'{value}' 장르가 처음 나왔습니다. {proposal['id']} 폴더를 만들어 등록하세요."}

    if bucket_by_id(registry, rule["bucket"]) is None:
        demand = rule.get("create_on_demand")
        if not demand:
            raise RegistryError(f"규칙 {rule['id']}이 없는 버킷 {rule['bucket']}을 가리킵니다.")
        prefix, _, rest = rule["bucket"].partition("_")
        if prefix.isdigit() and rest:
            number = int(prefix)
            slug = _slug(rest)
        else:
            lo, hi = registry["numbering"]["new_bucket_range"]
            number = next_free_number(registry, lo, hi)
            slug = _slug(rest or demand.get("slug") or rule["id"])
        proposal = {"number": number, "id": f"{number:02d}_{slug}", "label": demand["label"],
                    "kind": demand.get("kind", registry["new_bucket"]["kind"]),
                    "match": rule.get("match") or {}}
        return {**base, "action": "new_bucket", "bucket": None, "target": None, "rule": rule["id"],
                "proposal": proposal,
                "reason": f"'{proposal['label']}' 장르가 처음 나왔습니다. {proposal['id']} 폴더를 만들어 등록하세요."}

    return {**base, "action": "create", "bucket": rule["bucket"], "target": str(root_path / rule["bucket"]),
            "rule": rule["id"], "reason": rule.get("reason", "")}


def _slug(value: str) -> str:
    s = re.sub(r"[^0-9A-Za-z가-힣_-]+", "-", str(value)).strip("-_")
    return s or "new"


def _safe_segment(segment: str) -> str:
    seg = (segment or "").strip()
    if not seg or seg in {".", ".."} or "/" in seg or "\\" in seg or seg.startswith("."):
        raise RegistryError(f"project_id로 쓸 수 없습니다: {segment!r}")
    return seg


def _safe_project_id(project_id: str) -> str:
    return _safe_segment(project_id)


def _normalize_season(value: str) -> str:
    v = _safe_segment(value).lower()
    m = re.fullmatch(r"s?0*([1-9]\d*)", v)
    return f"s{int(m.group(1))}" if m else v


def _normalize_episode(value: str) -> str:
    v = _safe_segment(value).lower()
    if v in {"00_season_bible", "season_bible", "bible", "master"}:
        return "00_season_bible"
    m = re.fullmatch(r"(?:ep)?0*([1-9]\d*)(?:-(v\d+))?", v)
    if m:
        ep = f"ep{int(m.group(1)):02d}"
        return f"{ep}-{m.group(2)}" if m.group(2) else ep
    return v


def resolve_project_subpath(
    project_id: str,
    bucket: str,
    *,
    series: str | None = None,
    season: str | None = None,
    episode: str | None = None,
    flat: bool = False,
) -> tuple[str, Path, dict]:
    """Resolve safe relative subpath inside bucket, automatically nesting `10_시리즈`.

    Returns `(leaf_id, rel_subpath, meta)` where `meta` contains optional
    `series_id`, `season`, `unit`, and `rel_path`.
    """
    raw = (project_id or "").strip()
    if not raw or "\\" in raw or raw.startswith("/") or raw.endswith("/") or "//" in raw:
        raise RegistryError(f"project_id로 쓸 수 없습니다: {project_id!r}")

    parts = raw.split("/")
    for seg in parts:
        _safe_segment(seg)

    # Non-series buckets remain strictly single-segment
    if bucket != "10_시리즈":
        if len(parts) != 1:
            raise RegistryError(f"project_id로 쓸 수 없습니다: {project_id!r}")
        return parts[0], Path(parts[0]), {}

    if flat:
        if len(parts) != 1:
            raise RegistryError(f"--flat에는 단일 project_id만 허용합니다: {project_id!r}")
        return parts[0], Path(parts[0]), {}

    # 1. Explicit --series / --season / --episode flags
    if series or season or episode:
        if not series:
            raise RegistryError("--season 또는 --episode를 쓸 때는 --series가 필요합니다.")
        sid = _safe_segment(series)
        if season and episode:
            s = _normalize_season(season)
            u = _normalize_episode(episode)
            rel = Path(sid) / s / u
            meta = {"series_id": sid, "season": s, "unit": u, "rel_path": rel.as_posix()}
            return f"{sid}-{s}-{u}", rel, meta
        if season:
            s = _normalize_season(season)
            u = "00_season_bible"
            rel = Path(sid) / s / u
            meta = {"series_id": sid, "season": s, "unit": u, "rel_path": rel.as_posix()}
            return f"{sid}-{s}", rel, meta
        if episode:
            u = _normalize_episode(episode)
            rel = Path(sid) / u
            meta = {"series_id": sid, "unit": u, "rel_path": rel.as_posix()}
            return f"{sid}-{u}", rel, meta
        rel = Path(sid)
        return sid, rel, {"series_id": sid, "rel_path": rel.as_posix()}

    # 2. Bounded explicit relative subpath in 10_시리즈 (1..3 segments)
    if len(parts) > 1:
        if len(parts) > 3:
            raise RegistryError(f"시리즈 하위 경로는 최대 3단계까지 허용합니다: {project_id!r}")
        rel = Path(*parts)
        meta: dict[str, str] = {"series_id": parts[0], "rel_path": rel.as_posix()}
        if len(parts) == 3:
            meta["season"] = parts[1]
            meta["unit"] = parts[2]
        elif len(parts) == 2:
            meta["unit"] = parts[1]
        return "-".join(parts), rel, meta

    # 3. Automatic decomposition of flat `<series>-s<N>[-ep<NN>[-vK]]` IDs inside 10_시리즈
    pid = parts[0]
    m_se = re.fullmatch(r"(.+?)-s0*([1-9]\d*)-ep0*([1-9]\d*)(?:-(v\d+))?", pid, flags=re.IGNORECASE)
    if m_se:
        sid = _safe_segment(m_se.group(1))
        s = f"s{int(m_se.group(2))}"
        ep = f"ep{int(m_se.group(3)):02d}"
        u = f"{ep}-{m_se.group(4).lower()}" if m_se.group(4) else ep
        rel = Path(sid) / s / u
        return pid, rel, {"series_id": sid, "season": s, "unit": u, "rel_path": rel.as_posix()}

    m_sp = re.fullmatch(r"(.+?)-s0*([1-9]\d*)-(pilot(?:-v\d+)?)", pid, flags=re.IGNORECASE)
    if m_sp:
        sid = _safe_segment(m_sp.group(1))
        s = f"s{int(m_sp.group(2))}"
        u = m_sp.group(3).lower()
        rel = Path(sid) / s / u
        return pid, rel, {"series_id": sid, "season": s, "unit": u, "rel_path": rel.as_posix()}

    m_s = re.fullmatch(r"(.+?)-s0*([1-9]\d*)(?:-(?:bible|master))?", pid, flags=re.IGNORECASE)
    if m_s:
        sid = _safe_segment(m_s.group(1))
        s = f"s{int(m_s.group(2))}"
        u = "00_season_bible"
        rel = Path(sid) / s / u
        return pid, rel, {"series_id": sid, "season": s, "unit": u, "rel_path": rel.as_posix()}

    m_ep = re.fullmatch(r"(.+?)-ep0*([1-9]\d*)(?:-(v\d+))?", pid, flags=re.IGNORECASE)
    if m_ep:
        sid = _safe_segment(m_ep.group(1))
        ep = f"ep{int(m_ep.group(2)):02d}"
        u = f"{ep}-{m_ep.group(3).lower()}" if m_ep.group(3) else ep
        rel = Path(sid) / u
        return pid, rel, {"series_id": sid, "unit": u, "rel_path": rel.as_posix()}

    return pid, Path(pid), {}


# ── 생성·검사 ───────────────────────────────────────────────────────────────

def _resolve_new_preprod_mode(
    *, text: str | None, route: str | None, scope: str, explicit: str | None
) -> tuple[str, str]:
    scripts = str(Path(__file__).resolve().parents[1] / "video-preproduction-skills/scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from cp2 import stage_gate  # noqa: PLC0415

    exp = None if explicit in (None, "", "auto") else explicit
    return stage_gate.resolve_default_preprod_mode(request=text, route=route, scope=scope, explicit=exp)


def create_project(project_id: str, text: str | None = None, gpr: dict | None = None,
                   scope: str = "full", root=None, registry: dict | None = None,
                   genre: str | None = None, *, series: str | None = None,
                   season: str | None = None, episode: str | None = None,
                   flat: bool = False, preprod_mode: str | None = None) -> Path:
    registry = registry or load_registry(root)
    plan = classify(text=text, gpr=gpr, scope=scope, root=root, registry=registry, genre=genre)
    if plan["action"] == "new_bucket":
        raise RegistryError(f"새 장르입니다. 먼저 add-bucket으로 {plan['proposal']['id']}를 등록하세요.")
    if plan["action"] != "create":
        raise RegistryError(f"프로젝트를 만들 수 없는 요청입니다: {plan['reason']}")
    pid, rel_subpath, meta = resolve_project_subpath(
        project_id, plan["bucket"], series=series, season=season, episode=episode, flat=flat,
    )
    target = Path(plan["target"]) / rel_subpath
    target.mkdir(parents=True, exist_ok=True)
    record = target / "project_home.json"
    if not record.is_file():
        pmode, pmode_reason = _resolve_new_preprod_mode(
            text=text, route=plan["route"], scope=scope, explicit=preprod_mode
        )
        payload = {
            "project_id": pid,
            "bucket": plan["bucket"],
            "request": text,
            "rule": plan["rule"],
            "scope": scope,
            "route": plan["route"],
            "preprod_mode": pmode,
            "preprod_mode_reason": pmode_reason,
            "autonomy_mode": "checkpoint_3",
            "reason": plan["reason"],
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "doc": registry.get("doc"),
        }
        payload.update(meta)
        record.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _enable_consistency(target)                       # DES-96: new projects only
    return target


def _enable_consistency(target: Path) -> None:
    scripts = str(Path(__file__).resolve().parents[1] / "video-preproduction-skills/scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import consistency_gate  # noqa: PLC0415

    consistency_gate.init(target)


def check_project(project: str | os.PathLike, text: str | None = None, gpr: dict | None = None,
                  scope: str = "full", root=None, registry: dict | None = None,
                  genre: str | None = None) -> dict:
    registry = registry or load_registry(root)
    path = Path(project).expanduser().resolve()
    actual = next((b["id"] for b in registry["buckets"] if b["id"] in path.parts), None)
    if not text and not gpr:
        record = path / "project_home.json"
        if not record.is_file():
            return {"action": "unknown", "actual_bucket": actual, "expected_bucket": None,
                    "reason": "project_home.json이 없습니다. --request로 원래 요청을 주세요."}
        saved = json.loads(record.read_text(encoding="utf-8"))
        text, scope = saved.get("request"), saved.get("scope", scope)
        expected = saved.get("bucket")
        if expected and expected == actual:
            return {"action": "ok", "actual_bucket": actual, "expected_bucket": expected}
        if expected:
            rel_dest = saved.get("rel_path") or path.name
            return {"action": "misplaced", "actual_bucket": actual, "expected_bucket": expected,
                    "target": str(Path(registry["root_default"]).expanduser() / expected / rel_dest),
                    "reason": f"기록된 버킷은 {expected}입니다. 폴더를 옮겼다면 기록도 같이 갱신해야 합니다."}
    plan = classify(text=text, gpr=gpr, scope=scope, root=root, registry=registry, genre=genre)
    if plan["action"] != "create":
        return {"action": "unknown", "actual_bucket": actual, "expected_bucket": None,
                "reason": plan["reason"]}
    if actual == plan["bucket"]:
        return {"action": "ok", "actual_bucket": actual, "expected_bucket": plan["bucket"]}
    return {"action": "misplaced", "actual_bucket": actual, "expected_bucket": plan["bucket"],
            "target": str(Path(plan["target"]) / path.name),
            "reason": f"{plan['bucket']}으로 옮기세요 ({plan['rule']})."}


# ── CLI ─────────────────────────────────────────────────────────────────────

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="영상 프로젝트 홈 분류 (DES-42-HOME)")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("classify", help="요청을 어느 버킷으로 보낼지 판정")
    c.add_argument("--request"); c.add_argument("--gpr", type=Path)
    c.add_argument("--genre", help="S0가 이름 못 붙인 새 장르 값(예: asmr_visual)")
    c.add_argument("--scope", default="full", choices=["full", "pre"])
    c.add_argument("--root", type=Path); c.add_argument("--json", action="store_true")

    cr = sub.add_parser("create", help="버킷 안에 프로젝트 폴더 생성")
    cr.add_argument("--id", required=True); cr.add_argument("--request"); cr.add_argument("--gpr", type=Path)
    cr.add_argument("--scope", default="full", choices=["full", "pre"]); cr.add_argument("--root", type=Path)
    cr.add_argument("--genre", help="S0가 이름 못 붙인 새 장르 값")
    cr.add_argument("--series", help="시리즈 ID (10_시리즈 하위 묶음 폴더)")
    cr.add_argument("--season", help="시즌 (예: s1 또는 1)")
    cr.add_argument("--episode", help="에피소드 (예: ep03, 3, 또는 00_season_bible)")
    cr.add_argument("--flat", action="store_true", help="10_시리즈 자동 중첩 없이 평면 생성")
    cr.add_argument("--preprod-mode", choices=["auto", "frame_driven", "standard"], default="auto",
                    help="프리프로덕션 모드: auto(신규 기본 frame_driven, 정밀 요청·pre·스틸/애니매틱은 standard)")

    ch = sub.add_parser("check", help="기존 프로젝트가 제 버킷에 있는지 검사")
    ch.add_argument("--project", type=Path, required=True)
    ch.add_argument("--request"); ch.add_argument("--gpr", type=Path)
    ch.add_argument("--scope", default="full", choices=["full", "pre"]); ch.add_argument("--root", type=Path)
    ch.add_argument("--genre", help="S0가 이름 못 붙인 새 장르 값")

    b = sub.add_parser("buckets", help="분류표 출력")
    b.add_argument("--root", type=Path); b.add_argument("--json", action="store_true")

    ab = sub.add_parser("add-bucket", help="새 장르 버킷 등록")
    ab.add_argument("--id", required=True); ab.add_argument("--label", required=True)
    ab.add_argument("--number", type=int); ab.add_argument("--kind", default="production")
    ab.add_argument("--root", type=Path)

    a = p.parse_args(argv)
    try:
        if a.cmd == "classify":
            gpr = json.loads(a.gpr.read_text(encoding="utf-8")) if a.gpr else None
            out = classify(text=a.request, gpr=gpr, scope=a.scope, root=a.root, genre=a.genre)
            print(json.dumps(out, ensure_ascii=False, indent=2) if a.json
                  else f"{out['action']}: {out.get('target') or out.get('proposal')}  ({out['reason']})")
            return 2 if out["action"] == "new_bucket" else 0
        if a.cmd == "create":
            gpr = json.loads(a.gpr.read_text(encoding="utf-8")) if a.gpr else None
            print(create_project(a.id, text=a.request, gpr=gpr, scope=a.scope, root=a.root, genre=a.genre,
                                 series=a.series, season=a.season, episode=a.episode, flat=a.flat,
                                 preprod_mode=a.preprod_mode))
            return 0
        if a.cmd == "check":
            gpr = json.loads(a.gpr.read_text(encoding="utf-8")) if a.gpr else None
            out = check_project(a.project, text=a.request, gpr=gpr, scope=a.scope, root=a.root, genre=a.genre)
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0 if out["action"] == "ok" else 2
        if a.cmd == "buckets":
            reg = load_registry(a.root)
            if a.json:
                print(json.dumps(reg, ensure_ascii=False, indent=2))
            else:
                for x in reg["buckets"]:
                    print(f"{x['id']:14s} {x['kind']:10s} {x['label']}")
            return 0
        if a.cmd == "add-bucket":
            reg = load_registry(a.root)
            number = a.number
            if number is None:
                lo, hi = reg["numbering"]["new_bucket_range"]
                number = next_free_number(reg, lo, hi)
            bucket = add_bucket({"number": number, "id": a.id, "label": a.label, "kind": a.kind},
                                root=a.root, registry=reg)
            print(f"등록: {bucket['id']} — {bucket['label']}")
            return 0
    except RegistryError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
