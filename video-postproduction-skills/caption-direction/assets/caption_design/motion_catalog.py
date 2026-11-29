"""New recipe evidence expires on runtime/source change, rather than staying green."""
from __future__ import annotations
from pathlib import Path
from .values import Model, Renderer, NEW_RECIPES, NewRecipeId, file_hash, UnsupportedCapability
from .models import MotionRecipe, RendererEvidence, PhasePolicy
from .capabilities import runtime_signature
from .implementation import renderer_fingerprint

class RendererReceipt(Model):
    renderer: Renderer
    fingerprint: str
    runtime_signature: str
    recipes: tuple[NewRecipeId,...]
    evidence_refs: tuple[str,...]

class RenderReceipt(Model):
    renderers: tuple[RendererReceipt,...]


def receipt_path() -> Path:
    return Path(__file__).with_name('render-evidence.json')


def evidence_signature() -> str:
    path=receipt_path()
    return file_hash(path) if path.is_file() else 'unrecorded'


def expanded_recipes() -> tuple[MotionRecipe,...]:
    path=receipt_path()
    receipt=RenderReceipt.model_validate_json(path.read_text(encoding='utf-8')) if path.is_file() else RenderReceipt(renderers=())
    current: dict[Renderer,tuple[str,str]|None]={}
    for renderer in ('ass','effectcraft'):
        try:
            current[renderer]=(renderer_fingerprint(renderer),runtime_signature(renderer))
        except UnsupportedCapability:
            current[renderer]=None
    entries: list[MotionRecipe]=[]
    intents=('quiet continuity','information change','controlled reveal','small emphasis','brief emphasis',
        'follow supplied speech cues','phrase emphasis','title focus')
    for name,intent in zip(NEW_RECIPES,intents):
        evidence: list[RendererEvidence]=[]
        for renderer in ('ass','effectcraft'):
            record=next((r for r in receipt.renderers if r.renderer==renderer),None)
            verified=record is not None and name in record.recipes and (record.fingerprint,record.runtime_signature)==current[renderer]
            refs=('assets/tests/test_motion_ass.py::test_actual_ass_motion_matrix',) if renderer=='ass' else ('assets/tests/test_motion_native.py::test_actual_native_motion_matrix',)
            evidence.append(RendererEvidence(renderer=renderer,state='blocked' if current[renderer] is None else ('render_verified' if verified else 'implemented'),evidence_refs=refs))
        verified=all(e.state=='render_verified' for e in evidence)
        entries.append(MotionRecipe(id=name,intent=intent,target_unit='phrase',renderers=('ass','effectcraft'),
            backend_evidence=tuple(evidence),evidence_state='render_verified' if verified else 'implemented',
            evidence_refs=tuple(ref for e in evidence for ref in e.evidence_refs),
            prerequisites=('exact_font','accepted_current_hash','resolved_motion',*(('reveals',) if name=='karaoke_highlight' else ())),
            phases=PhasePolicy(hold_min_ms=200),max_scale=1.15 if name=='bounce' else 1,
            applicability=(intent,),avoid=('semantic/UI overlap','insufficient readable interval'),
            compatibility=('one stable complete phrase','no per-word transforms'),
            bounds_policy='resolved_motion_envelope',duration_policy='readable_motion'))
    return tuple(entries)
