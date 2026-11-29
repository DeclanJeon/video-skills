"""Exclusive ownership of a new/empty artifact root, never overwrite user media."""
from __future__ import annotations
from pathlib import Path
from .values import RenderFailure
from .models import PreviewRequest

def preview_frames(request: PreviewRequest) -> tuple[int,...]:
    total=request.plan.analysis.duration_frames
    frames=tuple(dict.fromkeys(request.frames or (0,total//2,total-1)))
    if any(frame<0 or frame>=total for frame in frames):
        raise RenderFailure("preview_frame_outside_source")
    return frames

def reserve_output(path: Path,plan_hash: str) -> Path:
    out=path.resolve()
    try:
        out.mkdir(parents=True,exist_ok=True)
        if next(out.iterdir(),None) is not None:
            raise RenderFailure('output_not_empty',str(out))
        with (out/'.caption-design-owner').open('x',encoding='utf-8') as stream:
            _=stream.write(plan_hash)
    except OSError as exc:
        raise RenderFailure('output_reservation_failed',str(exc)) from exc
    return out
