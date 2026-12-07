"""W7-1: build a publish handoff package manifest.

Collects finished-video artifacts into `publish-package.json` — paths + sha256,
never an upload. Social/upload stays outside video-skills; this is the boundary
artifact handed to whoever publishes.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

FIELDS = ["video", "thumbnail", "subtitles", "cue_sheet", "titles", "description", "chapters", "hashtags", "qa_evidence", "attribution"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _entry(project: Path, rel: str | None) -> dict | None:
    if not rel:
        return None
    path = project / rel
    if not path.is_file():
        return {"path": rel, "missing": True}
    return {"path": rel, "sha256": sha256(path), "bytes": path.stat().st_size}


def build(project: Path, inputs: dict) -> dict:
    project = project.resolve()
    package: dict = {"version": 1, "upload_permitted": False, "missing": []}
    for key in ("video", "thumbnail", "subtitles", "cue_sheet"):
        entry = _entry(project, inputs.get(key))
        if entry is not None:
            package[key] = entry
            if entry.get("missing"):
                package["missing"].append(key)
    for key in ("titles", "description", "chapters", "hashtags", "attribution"):
        if inputs.get(key) is not None:
            package[key] = inputs[key]
    if inputs.get("qa_evidence"):
        package["qa_evidence"] = inputs["qa_evidence"]
    if "video" not in package or package["video"].get("missing"):
        package["missing"].append("video")
    package["publish_ready"] = not package["missing"]
    return package


def write_package(project: Path, inputs: dict) -> Path:
    package = build(project, inputs)
    out = project / "publish-package.json"
    out.write_text(json.dumps(package, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--video")
    parser.add_argument("--thumbnail")
    parser.add_argument("--subtitles")
    parser.add_argument("--cue-sheet", dest="cue_sheet")
    parser.add_argument("--title", dest="titles", action="append", default=[])
    parser.add_argument("--description", default=None)
    parser.add_argument("--hashtag", dest="hashtags", action="append", default=[])
    args = parser.parse_args(argv)
    inputs = {k: v for k, v in vars(args).items() if k not in ("project",) and v}
    out = write_package(args.project, inputs)
    print(json.dumps({"written": str(out), "publish_ready": json.loads(out.read_text())["publish_ready"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
