#!/usr/bin/env python3
"""gallery.json 검증기 — 캐릭터 얼굴 앵커 정본 무결성 검사 (DES-63 §4.3).

반복 등장 인물(2컷 이상 또는 시리즈)의 gallery.json은 필수다.
canon SHA-256 불일치(몰래 재생성·교체)와 rejected 해시의 레퍼런스 슬롯
재투입은 모드와 무관하게 항상 error다. 그 외 스키마·누락 문제는 도입
단계라 기본 warning 모드(종료 코드 0)이고, 차단 승격은 --strict로만 한다.

gallery.json은 실존 인물 얼굴 이미지를 가리키므로 프로젝트 로컬에만 두고
git 커밋 대상에서 제외한다(.gitignore). 임베딩은 저장하지 않는다.

스키마 (gallery@v1):
  {
    "schema": "gallery@v1",
    "chr": "CHR-01",
    "recurring": true,
    "canon": {"path": "canon.png", "sha256": "<hex>",
              "approved_at": "...", "approved_by": "user"},
    "golden_anchors": [{"path": "...", "angle": "3/4L", "lighting": "neon",
                        "sim_to_canon": 0.51, "sha256": "<hex, optional>"}],
    "rejected": [{"path": "...", "sha256": "<hex>", "drf": "DRF-07"}],
    "threshold_profile": {"pass": 0.363, "review": 0.30}
  }
구 스키마의 rejected_feedback 키도 rejected로 읽는다(하위 호환).

사용:
  gallery_check.py check --project <ROOT> [--json] [--strict]
                         [--refplan <refplan.json> ...]
  gallery_check.py check --gallery <gallery.json> [--json] [--strict]
  gallery_check.py init --chr CHR-01 --canon <canon.png> --out <gallery.json>
                        [--approved-by user] [--recurring]
  gallery_check.py receipts --log <generation-log.jsonl>
                            [--gallery <gallery.json> ...] [--json] [--strict]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA = "gallery@v1"
KST = timezone(timedelta(hours=9))
DEFAULT_PASS = 0.363   # SFace 권장 동일인 임계값
DEFAULT_REVIEW = 0.30  # 이 아래는 fail, pass 사이는 육안 review
REQUIRED_EMOTION_STATES = ("calm", "panic_fear", "tearful_cry", "fierce_resolve")


def now_iso() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rejected_of(gallery: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for key in ("rejected", "rejected_feedback"):
        val = gallery.get(key)
        if isinstance(val, list):
            out.extend(x for x in val if isinstance(x, dict))
    return out


def threshold_profile(gallery: dict[str, Any]) -> dict[str, float]:
    prof = gallery.get("threshold_profile")
    prof = prof if isinstance(prof, dict) else {}
    try:
        return {"pass": float(prof.get("pass", DEFAULT_PASS)),
                "review": float(prof.get("review", DEFAULT_REVIEW))}
    except (TypeError, ValueError):
        return {"pass": DEFAULT_PASS, "review": DEFAULT_REVIEW}


def _resolve(base: Path, raw: str) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else base / p


def validate_gallery(gallery: dict[str, Any], gallery_path: Path) -> dict[str, Any]:
    """한 gallery를 검사한다. errors는 항상 차단, warnings는 strict에서만 차단."""
    errors: list[str] = []
    warnings: list[str] = []
    base = gallery_path.parent
    chr_id = gallery.get("chr") or base.name

    if gallery.get("schema") not in (SCHEMA, None):
        warnings.append(f"{chr_id}: unknown schema {gallery.get('schema')!r}")
    if gallery.get("schema") is None:
        warnings.append(f"{chr_id}: schema missing (expected {SCHEMA})")

    canon = gallery.get("canon")
    if not isinstance(canon, dict) or not canon.get("path"):
        # 반복 인물의 canon 부재는 경고 모드에서도 would_block 사유다.
        warnings.append(f"{chr_id}: canon missing")
        canon = {}
    else:
        canon_file = _resolve(base, str(canon["path"]))
        if not canon_file.exists():
            errors.append(f"{chr_id}: canon file not found: {canon['path']}")
        elif canon.get("sha256"):
            actual = sha256_of(canon_file)
            if actual != str(canon["sha256"]).lower():
                errors.append(
                    f"{chr_id}: canon SHA-256 mismatch (regenerated or replaced?) "
                    f"recorded={canon['sha256']} actual={actual}")
        else:
            warnings.append(f"{chr_id}: canon.sha256 missing; integrity unchecked")
        if not canon.get("approved_at") or not canon.get("approved_by"):
            warnings.append(f"{chr_id}: canon approval record incomplete "
                            "(approved_at/approved_by)")

    anchors = gallery.get("golden_anchors")
    if anchors is not None and not isinstance(anchors, list):
        warnings.append(f"{chr_id}: golden_anchors must be a list")
        anchors = []
    for i, anchor in enumerate(anchors or []):
        if not isinstance(anchor, dict) or not anchor.get("path"):
            warnings.append(f"{chr_id}: golden_anchors[{i}] missing path")
            continue
        f = _resolve(base, str(anchor["path"]))
        if not f.exists():
            warnings.append(f"{chr_id}: golden anchor not found: {anchor['path']}")
        elif anchor.get("sha256") and sha256_of(f) != str(anchor["sha256"]).lower():
            warnings.append(f"{chr_id}: golden anchor SHA-256 mismatch: {anchor['path']}")

    if gallery.get("recurring"):
        states = {str(anchor.get("emotion_state") or anchor.get("anchor_state") or "").strip()
                  for anchor in (anchors or []) if isinstance(anchor, dict)}
        missing = [state for state in REQUIRED_EMOTION_STATES if state not in states]
        if missing:
            warnings.append(f"{chr_id}: recurring emotion anchor coverage missing: {', '.join(missing)}")

    prof = threshold_profile(gallery)
    if not (0 < prof["review"] < prof["pass"] <= 1):
        warnings.append(f"{chr_id}: threshold_profile must satisfy "
                        f"0 < review < pass <= 1, got {prof}")

    return {"chr": chr_id, "gallery": str(gallery_path),
            "recurring": bool(gallery.get("recurring")),
            "errors": errors, "warnings": warnings,
            "threshold_profile": prof,
            "rejected_sha256": [str(r["sha256"]).lower()
                                for r in rejected_of(gallery) if r.get("sha256")]}


def refplan_asset_hashes(refplan: dict[str, Any], refplan_path: Path) -> list[dict[str, str]]:
    """refplan 안의 레퍼런스 자산 경로/해시를 모은다(구조 변형에 관대하게)."""
    found: list[dict[str, str]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            asset = node.get("asset") or node.get("path") or node.get("file")
            sha = node.get("sha256")
            if isinstance(asset, str) and asset:
                entry = {"asset": asset}
                f = _resolve(refplan_path.parent, asset)
                if isinstance(sha, str) and sha:
                    entry["sha256"] = sha.lower()
                elif f.exists() and f.is_file():
                    entry["sha256"] = sha256_of(f)
                found.append(entry)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(refplan)
    return found


def check_rejected_in_refplans(results: list[dict[str, Any]],
                               refplan_paths: list[Path]) -> list[str]:
    errors: list[str] = []
    rejected = {sha: r["chr"] for r in results for sha in r["rejected_sha256"]}
    if not rejected:
        return errors
    for rp in refplan_paths:
        try:
            plan = json.loads(rp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"refplan unreadable: {rp}: {exc}")
            continue
        for entry in refplan_asset_hashes(plan, rp):
            sha = entry.get("sha256")
            if sha and sha in rejected:
                errors.append(
                    f"{rejected[sha]}: rejected anchor re-entered reference slot "
                    f"in {rp.name}: {entry['asset']}")
    return errors


def find_galleries(project: Path) -> list[Path]:
    root = project / "02_assets" / "characters"
    if not root.is_dir():
        return []
    return sorted(root.glob("*/gallery.json"))


def run_check(gallery_paths: list[Path], refplan_paths: list[Path],
              strict: bool) -> tuple[int, dict[str, Any]]:
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []
    if not gallery_paths:
        warnings.append("no gallery.json found (recurring characters require one; "
                        "single-appearance characters may skip)")
    for gp in gallery_paths:
        try:
            gallery = json.loads(gp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"gallery unreadable: {gp}: {exc}")
            continue
        if not isinstance(gallery, dict):
            errors.append(f"gallery must be a JSON object: {gp}")
            continue
        r = validate_gallery(gallery, gp)
        results.append(r)
        errors.extend(r["errors"])
        warnings.extend(r["warnings"])
    errors.extend(check_rejected_in_refplans(results, refplan_paths))

    would_block = bool(errors or warnings)
    blocked = bool(errors) or (strict and bool(warnings))
    report = {"schema": "gallery-check@v1", "mode": "strict" if strict else "warning",
              "galleries": [{k: v for k, v in r.items() if k != "rejected_sha256"}
                            for r in results],
              "errors": errors, "warnings": warnings,
              "would_block": would_block, "blocked": blocked}
    return (1 if blocked else 0), report


def validate_receipts(entries: list[dict[str, Any]],
                      recurring_chrs: set[str]) -> dict[str, Any]:
    """앵커 전달 영수증 검사.

    생성 로그 각 항목은 anchor_delivered{chr, sha256, slot} 또는
    anchor_failed{chr, reason, override?} 중 하나를 가져야 한다.
    반복 인물의 전달 실패는 override(사용자 명시 선택 기록)가 없으면
    중단·보고 사유다 — 무음 진행 금지.
    """
    errors: list[str] = []
    warnings: list[str] = []
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            warnings.append(f"log[{i}]: not an object")
            continue
        delivered = entry.get("anchor_delivered")
        failed = entry.get("anchor_failed")
        if delivered is None and failed is None:
            # 앵커가 필요한 컷인지 로그만으로 알 수 없으면 경고로 남긴다.
            if entry.get("expect") or entry.get("chr"):
                warnings.append(f"log[{i}]: no anchor receipt "
                                "(anchor_delivered/anchor_failed missing)")
            continue
        if isinstance(delivered, dict):
            for field in ("chr", "sha256", "slot"):
                if not delivered.get(field):
                    warnings.append(f"log[{i}]: anchor_delivered missing {field}")
        if isinstance(failed, dict):
            chr_id = failed.get("chr", "")
            if not failed.get("reason"):
                warnings.append(f"log[{i}]: anchor_failed missing reason")
            override = failed.get("override")
            has_override = bool(isinstance(override, dict)
                                and override.get("approved_by")
                                and override.get("approval_text"))
            if chr_id in recurring_chrs and not has_override:
                errors.append(
                    f"log[{i}]: anchor delivery failed for recurring {chr_id} "
                    "without recorded user override; stop and report "
                    "(silent anchor-less generation forbidden)")
            elif not has_override:
                warnings.append(f"log[{i}]: anchor delivery failed for {chr_id} "
                                f"({failed.get('reason', 'no reason')})")
    return {"errors": errors, "warnings": warnings}


def cmd_check(args: argparse.Namespace) -> int:
    paths: list[Path] = []
    if args.gallery:
        paths.extend(Path(g) for g in args.gallery)
    if args.project:
        paths.extend(find_galleries(Path(args.project)))
    code, report = run_check(paths, [Path(r) for r in (args.refplan or [])],
                             strict=args.strict)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for e in report["errors"]:
            print(f"ERROR {e}")
        for w in report["warnings"]:
            print(f"{'ERROR' if args.strict else 'WARN'} {w}")
        print(f"gallery_check: {len(report['galleries'])} galleries, "
              f"{len(report['errors'])} errors, {len(report['warnings'])} warnings "
              f"({report['mode']} mode)")
    return code


def cmd_init(args: argparse.Namespace) -> int:
    canon = Path(args.canon)
    if not canon.exists():
        print(f"canon not found: {canon}", file=sys.stderr)
        return 2
    out = Path(args.out)
    gallery = {
        "schema": SCHEMA,
        "chr": args.chr,
        "recurring": bool(args.recurring),
        "canon": {"path": canon.name if canon.parent == out.parent else str(canon),
                  "sha256": sha256_of(canon),
                  "approved_at": now_iso(),
                  "approved_by": args.approved_by},
        "golden_anchors": [],
        "rejected": [],
        "threshold_profile": {"pass": DEFAULT_PASS, "review": DEFAULT_REVIEW},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(gallery, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(json.dumps(gallery, ensure_ascii=False, indent=2))
    return 0


def cmd_receipts(args: argparse.Namespace) -> int:
    entries: list[dict[str, Any]] = []
    log = Path(args.log)
    try:
        text = log.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"log unreadable: {exc}", file=sys.stderr)
        return 2
    stripped = text.strip()
    if stripped.startswith("["):
        try:
            entries = json.loads(stripped)
        except json.JSONDecodeError as exc:
            print(f"log JSON invalid: {exc}", file=sys.stderr)
            return 2
    else:
        for line in text.splitlines():
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    entries.append({"_unparsable": line})
    recurring: set[str] = set()
    for g in args.gallery or []:
        gp = Path(g)
        try:
            gallery = json.loads(gp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if gallery.get("recurring"):
            recurring.add(gallery.get("chr") or gp.parent.name)
    # 로그 항목이 스스로 recurring을 선언한 경우도 존중한다.
    for e in entries:
        if isinstance(e, dict) and e.get("recurring"):
            for chr_id in e.get("expect") or ([e["chr"]] if e.get("chr") else []):
                recurring.add(chr_id)
    result = validate_receipts(entries, recurring)
    blocked = bool(result["errors"]) or (args.strict and bool(result["warnings"]))
    report = {"schema": "anchor-receipt-check@v1",
              "mode": "strict" if args.strict else "warning",
              "entries": len(entries), **result, "blocked": blocked}
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for e in result["errors"]:
            print(f"ERROR {e}")
        for w in result["warnings"]:
            print(f"{'ERROR' if args.strict else 'WARN'} {w}")
        print(f"receipts: {len(entries)} entries, {len(result['errors'])} errors, "
              f"{len(result['warnings'])} warnings ({report['mode']} mode)")
    return 1 if blocked else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check")
    p.add_argument("--project")
    p.add_argument("--gallery", action="append")
    p.add_argument("--refplan", action="append")
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("init")
    p.add_argument("--chr", required=True)
    p.add_argument("--canon", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--approved-by", default="user")
    p.add_argument("--recurring", action="store_true")
    p.set_defaults(fn=cmd_init)

    p = sub.add_parser("receipts")
    p.add_argument("--log", required=True)
    p.add_argument("--gallery", action="append")
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true")
    p.set_defaults(fn=cmd_receipts)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
