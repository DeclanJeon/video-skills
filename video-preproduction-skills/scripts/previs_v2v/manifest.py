"""previs-v2v-1 manifest: build and validate (DES-35 §10, PV07/PV09)."""
from __future__ import annotations

import hashlib
from pathlib import Path

SCHEMA = "previs-v2v-1"
_TOP = ("schema", "cut", "previs_ref", "spec_sha256", "plate", "v2v", "camera_qa", "audio_stripped")
_PLATE = ("path", "sha256", "w", "h", "fps", "frames")
_V2V = ("model", "output")
_QA = ("auto", "verdict")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_EVIDENCE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")


def evidence_ok(base: Path, rel) -> bool:
    """PV07: visual evidence must be a non-empty image inside the cut directory (no absolute or ../ paths)."""
    if not rel or not isinstance(rel, str):
        return False
    path = Path(rel)
    if path.is_absolute() or path.suffix.lower() not in _EVIDENCE_SUFFIXES:
        return False
    root = Path(base).resolve()
    target = (root / path).resolve()
    return root in target.parents and target.is_file() and target.stat().st_size > 0


def _rel(path: Path | str, base: Path) -> str:
    p = Path(path)
    try:
        return str(p.resolve().relative_to(Path(base).resolve()))
    except ValueError:
        return str(path)


def build_manifest(*, cut: str, previs_ref: str, spec_path: Path, plate_path: Path, plate_meta: dict,
                   v2v: dict, camera_qa: dict, audio_stripped: bool, base: Path,
                   fallback_from: str | None = None, limits: list[str] | None = None) -> dict:
    out_path = Path(v2v["output"]["path"])
    v2v_out = dict(v2v, output={"path": _rel(out_path, base),
                                "sha256": sha256_file(out_path) if out_path.exists() else None})
    return {
        "schema": SCHEMA,
        "cut": cut,
        "previs_ref": previs_ref,
        "spec_sha256": sha256_file(spec_path),
        "plate": dict(plate_meta, path=_rel(plate_path, base), sha256=sha256_file(plate_path)),
        "v2v": v2v_out,
        "camera_qa": dict(camera_qa),
        "audio_stripped": bool(audio_stripped),
        "fallback_from": fallback_from,
        "limits": list(limits or []),
    }


def validate_manifest(m: dict, *, base: Path) -> list[dict]:
    base = Path(base)
    found: list[dict] = []

    def add(code: str, message: str) -> None:
        found.append({"code": code, "message": message})

    missing = [k for k in _TOP if k not in m]
    plate, v2v, qa = m.get("plate") or {}, m.get("v2v") or {}, m.get("camera_qa") or {}
    missing += [f"plate.{k}" for k in _PLATE if k not in plate]
    missing += [f"v2v.{k}" for k in _V2V if k not in v2v]
    out = v2v.get("output") or {}
    missing += [f"v2v.output.{k}" for k in ("path", "sha256") if k not in out]
    missing += [f"camera_qa.{k}" for k in _QA if k not in qa]
    if m.get("schema") != SCHEMA:
        add("PVM01", f"schema must be {SCHEMA}")
    if missing:
        add("PVM01", f"missing keys: {', '.join(missing)}")
    if m.get("audio_stripped") is not True:
        add("PVM02", "audio_stripped must be true (post owns audio)")
    if qa.get("verdict") == "PASS":
        if not evidence_ok(base, qa.get("visual_evidence")):
            add("PVM03", "PASS requires a non-empty image visual_evidence inside the cut directory (PV07)")
    if m.get("fallback_from") and "attempts" not in v2v:
        add("PVM04", "fallback_from requires v2v.attempts (PV09)")
    for label, entry in (("plate", plate), ("v2v.output", out)):
        if "path" in entry and "sha256" in entry:
            p = base / entry["path"]
            if not p.is_file():
                add("PVM05", f"{label} file missing: {entry['path']}")
            elif sha256_file(p) != entry["sha256"]:
                add("PVM05", f"{label} sha256 mismatch: {entry['path']}")
    return found
