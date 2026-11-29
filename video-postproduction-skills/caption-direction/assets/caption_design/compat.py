"""Lossless historical-plan inspection; never an approval migration."""
from __future__ import annotations
from pathlib import Path
import hashlib
from typing import ClassVar
from pydantic import BaseModel, ConfigDict
from .values import Finding, Model

class VersionHeader(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra='ignore', frozen=True)
    schema_version: str

class LegacyPlanInspection(Model):
    payload: str
    source_sha256: str
    finding: Finding = Finding(code='plan_revision_required',severity='error',
        detail='2.0 is inspection-only; regenerate from the original DesignRequest and approve the new plan')

def inspect_legacy_plan(path: Path) -> LegacyPlanInspection | None:
    raw=path.read_bytes()
    payload=raw.decode('utf-8')
    if VersionHeader.model_validate_json(payload).schema_version!='2.0':
        return None
    return LegacyPlanInspection(payload=payload,source_sha256=hashlib.sha256(raw).hexdigest())
