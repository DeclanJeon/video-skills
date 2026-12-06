"""W8-3: per-render manifest (RAEA-derived).

Every render output gets an `OUT.render.json` sidecar: inputs, settings, timing,
sha256 of the artifact. Review and cost analysis read the manifest, not memory.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(output: Path, *, inputs: dict, settings: dict, render_seconds: float | None = None) -> Path:
    output = Path(output)
    if not output.is_file():
        raise FileNotFoundError(f"render output missing: {output}")
    manifest = {
        "version": 1,
        "artifact": {"path": output.name, "sha256": sha256(output), "bytes": output.stat().st_size},
        "inputs": inputs,
        "settings": settings,
        "render_seconds": render_seconds,
        "written_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    sidecar = output.with_name(output.name + ".render.json")
    sidecar.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return sidecar


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inputs", default="{}")
    parser.add_argument("--settings", default="{}")
    parser.add_argument("--render-seconds", type=float, default=None)
    args = parser.parse_args(argv)
    sidecar = write_manifest(args.output, inputs=json.loads(args.inputs),
                             settings=json.loads(args.settings), render_seconds=args.render_seconds)
    print(str(sidecar))
    return 0


if __name__ == "__main__":
    sys.exit(main())
