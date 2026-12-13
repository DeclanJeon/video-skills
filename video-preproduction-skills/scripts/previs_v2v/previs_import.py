"""Reuse of an already generated previs clip (DES-60 §4.3): evidence check only, never a silent import.

A finished `previs-v2v-manifest.json` may enter production as an approved reuse take only when all three hold:
camera QA PASS, the clip bytes match the manifest hash, and a human visual-QA record exists. The result is the
evidence the operator feeds to `production reuse`; this module writes nothing.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

VISUAL_QA_NAME = "visual-qa.json"


def evaluate(project: Path, cut: str) -> dict:
    cd = Path(project) / "04_board" / "previs" / cut
    manifest_path = cd / "previs-v2v-manifest.json"
    if not manifest_path.is_file():
        return {"status": "pending", "reasons": ["no previs-v2v-manifest.json"]}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    out = (manifest.get("v2v") or {}).get("output") or {}
    clip = cd / out["path"] if out.get("path") else None
    reasons: list[str] = []
    if (manifest.get("camera_qa") or {}).get("verdict") != "PASS":
        reasons.append("camera QA is not PASS")
    if clip is None or not clip.is_file() or hashlib.sha256(clip.read_bytes()).hexdigest() != out.get("sha256"):
        reasons.append("clip bytes do not match the manifest hash")
    visual = cd / VISUAL_QA_NAME
    try:
        verdict = json.loads(visual.read_text(encoding="utf-8")).get("verdict") if visual.is_file() else None
    except ValueError:
        verdict = None
    if verdict != "PASS":
        reasons.append("no human visual-QA PASS record")
    if reasons:
        return {"status": "pending", "reasons": reasons}
    return {"status": "ready", "reasons": [], "clip": clip.relative_to(project).as_posix(), "clip_sha256": out["sha256"],
            "manifest": manifest_path.relative_to(project).as_posix(),
            "visual_qa": visual.relative_to(project).as_posix(), "origin": "approved_reuse"}
