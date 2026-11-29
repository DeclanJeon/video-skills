"""Bound CLI batch size while retaining an exclusively owned editable project."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Callable
from .native_commands import NativeCommand


def execute_batches(project: Path,commands: tuple[NativeCommand,...],runner: Callable[[list[str]],str],
                    prefix: str,initialize: bool) -> str:
    outputs: list[str]=[]
    for index,start in enumerate(range(0,len(commands),8000)):
        payload=project.parent/f'{prefix}-{index:04}.json'
        with payload.open('x',encoding='utf-8') as stream:
            json.dump([c.model_dump() for c in commands[start:start+8000]],stream,ensure_ascii=False)
        args=['--empty','--save-as',str(project)] if initialize and index==0 else ['--project',str(project),'--save']
        outputs.append(runner([*args,'run','--commands',str(payload)]))
    return '\n'.join(outputs)
