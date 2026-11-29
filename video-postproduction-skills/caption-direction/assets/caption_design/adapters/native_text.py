"""Keep approved hard lines and map source offsets into one native phrase."""
from __future__ import annotations
from bisect import bisect_left
from dataclasses import dataclass
from ..models import LayoutConflict

@dataclass(frozen=True,slots=True)
class NativeText:
    text: str
    source_positions: tuple[int,...]
    def end_offset(self,logical_end: int) -> int:
        return bisect_left(self.source_positions,logical_end)

def prepare_text(text: str,lines: tuple[str,...]) -> NativeText:
    parts: list[str]=[]
    positions: list[int]=[]
    previous=0
    for index,line in enumerate(lines):
        start=text.find(line,previous)
        if not line or start<0 or text[previous:start].strip():
            raise LayoutConflict('invalid_render_lines')
        if index:
            parts.append('\n');positions.append(previous)
        parts.append(line);positions.extend(range(start,start+len(line)))
        previous=start+len(line)
    if not parts or text[previous:].strip():
        raise LayoutConflict('incomplete_render_lines')
    return NativeText(''.join(parts),tuple(positions))
