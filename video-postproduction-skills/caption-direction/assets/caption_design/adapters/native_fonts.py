"""Native renderer uses system families: verify the selected file, not just a label."""
from __future__ import annotations
import subprocess
from pathlib import Path
from ..models import FontRef,FontResolutionError,file_hash

def system_font_path(font: FontRef) -> Path:
    try:
        result=subprocess.run(["fc-match","--format","%{file}",f"{font.family}:style={font.style}"],capture_output=True,text=True,check=True,timeout=10)
    except (OSError,subprocess.SubprocessError) as exc:
        raise FontResolutionError("system_font_lookup_failed",str(exc)) from exc
    return Path(result.stdout)

def validate_native_font(font: FontRef) -> None:
    selected=system_font_path(font)
    if not selected.is_file() or file_hash(selected)!=font.sha256:
        raise FontResolutionError("native_font_not_installed_exactly",font.family)
