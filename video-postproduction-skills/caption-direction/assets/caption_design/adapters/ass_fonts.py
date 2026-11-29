"""Bind libass's actual selected face to the packaged exact font."""
from __future__ import annotations
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from ..models import FontRef,FontResolutionError,file_hash

@dataclass(frozen=True,slots=True)
class AssFace:
    fullname: str
    postscript: str

def resolve_face(font: FontRef) -> AssFace:
    try:
        result=subprocess.run(['fc-query','--format','%{fullname[0]}\n%{postscriptname[0]}',str(font.path)],capture_output=True,text=True,check=True,timeout=10)
    except (OSError,subprocess.SubprocessError) as exc:
        raise FontResolutionError('ass_font_lookup_failed',str(exc)) from exc
    names=result.stdout.splitlines()
    if len(names)!=2 or any(not name or any(c in name for c in ',\r\n\\') for name in names):
        raise FontResolutionError('ass_face_identity_unsupported')
    return AssFace(names[0],names[1])

def verify_selected_font(directory: Path,font: FontRef,face: AssFace) -> None:
    packaged=directory/'fonts'/(font.sha256+font.path.suffix)
    if not packaged.is_file() or file_hash(packaged)!=font.sha256:
        raise FontResolutionError('packaged_font_changed')
    log=(directory/'render.log').read_text(encoding='utf-8',errors='replace')
    for line in log.splitlines():
        if 'fontselect:' not in line:
            continue
        matched=re.search(r' -> (.*), [0-9]+, (.*)$',line)
        if matched is None:
            raise FontResolutionError('unverified_ass_font_selection',line)
        selected=matched.group(1)
        path=Path(selected)
        if path.is_file():
            if file_hash(path)!=font.sha256:
                raise FontResolutionError('ass_font_fallback',selected)
        elif selected!=face.postscript or packaged.name not in log:
            raise FontResolutionError('ass_font_fallback',selected)
