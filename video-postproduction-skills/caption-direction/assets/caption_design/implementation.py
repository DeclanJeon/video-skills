"""Conservative source-only identity; excludes mutable render-evidence receipts."""
from __future__ import annotations
import hashlib
from pathlib import Path
from .values import Renderer


def renderer_fingerprint(renderer: Renderer) -> str:
    root=Path(__file__).parent
    digest=hashlib.sha256(renderer.encode())
    for path in sorted(p for p in root.rglob('*.py') if p.name!='cli.py'):
        digest.update(str(path.relative_to(root)).encode());digest.update(path.read_bytes())
    return digest.hexdigest()
