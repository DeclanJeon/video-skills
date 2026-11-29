"""Conservative executable dependency binding; source changes require new approval."""
from __future__ import annotations
from typing import Final
from .models import ExecutionBinding,RecipeBinding,RecipeId,Renderer
from .motion import recipes
from .values import NEW_RECIPES
from .capabilities import runtime_signature
from .implementation import renderer_fingerprint
from .motion_catalog import evidence_signature

ADAPTER_VERSION: Final = "2"

def bind_execution(renderer: Renderer,selected: tuple[RecipeId,...]) -> ExecutionBinding:
    versions={r.id:r.version for r in recipes()}
    versions.update({name:"1" for name in NEW_RECIPES})
    return ExecutionBinding(adapter_version=ADAPTER_VERSION,fingerprint=renderer_fingerprint(renderer),
        runtime_signature=runtime_signature(renderer),motion_format_version="1",capability_signature=evidence_signature(),
        recipes=tuple(RecipeBinding(id=name,version=versions[name]) for name in sorted(set(selected))))
