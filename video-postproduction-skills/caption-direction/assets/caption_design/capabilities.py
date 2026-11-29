"""Read-only runtime discovery is explicitly weaker than rendered evidence."""
from __future__ import annotations
import importlib.metadata
import platform
import shutil
import subprocess
from pathlib import Path
from typing import ClassVar, Literal
from pydantic import BaseModel, ConfigDict, TypeAdapter
from .values import Model, Renderer, UnsupportedCapability, canonical_hash, file_hash
from .output import reserve_output

PrimitiveId = Literal['opacity','translation','scale','clip','blur','range_fill','underline']

class RuntimeTool(Model):
    path: Path
    sha256: str
    version: str

class PrimitiveCapability(Model):
    id: PrimitiveId
    status: Literal['schema_observed','render_verified','blocked']
    evidence_refs: tuple[str,...] = ()

class CapabilitySnapshot(Model):
    renderer: Renderer
    runtime: RuntimeTool
    primitives: tuple[PrimitiveCapability,...]

class CapabilityProbeRequest(Model):
    renderer: Renderer
    output_dir: Path

class CommandDeclaration(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra='ignore',frozen=True)
    id: str
    params: str = ''


def runtime_tool(renderer: Renderer) -> RuntimeTool:
    """Bind the executable actually used, not just a cached marketing version."""
    name='ffmpeg' if renderer=='ass' else 'effectcraft-cli'
    resolved=shutil.which(name)
    if resolved is None:
        raise UnsupportedCapability('renderer_missing',name)
    path=Path(resolved).resolve()
    try:
        result=subprocess.run([str(path),'-version' if renderer=='ass' else '--version'],
            capture_output=True,text=True,check=True,timeout=15)
    except (OSError,subprocess.SubprocessError) as exc:
        raise UnsupportedCapability('runtime_discovery_failed',str(exc)) from exc
    return RuntimeTool(path=path,sha256=file_hash(path),version=result.stdout.strip().splitlines()[0])


def runtime_signature(renderer: Renderer) -> str:
    """Include relevant Python packages as well as the renderer executable."""
    packages='|'.join(importlib.metadata.version(name) for name in ('Pillow','numpy','pydantic'))
    return canonical_hash(runtime_tool(renderer))+packages+platform.python_version()


def probe_capabilities(request: CapabilityProbeRequest) -> CapabilitySnapshot:
    """Persist schema evidence only. Rendering promotion needs separate actual tests."""
    runtime=runtime_tool(request.renderer)
    output=reserve_output(request.output_dir,canonical_hash(request))
    statuses: list[PrimitiveCapability]=[]
    if request.renderer=='effectcraft':
        try:
            result=subprocess.run([str(runtime.path),'--empty','commands','--json'],capture_output=True,
                text=True,check=True,timeout=30)
        except (OSError,subprocess.SubprocessError) as exc:
            raise UnsupportedCapability('schema_discovery_failed',str(exc)) from exc
        declarations=TypeAdapter(list[CommandDeclaration]).validate_json(result.stdout)
        names={entry.id for entry in declarations}
        requirements: tuple[tuple[PrimitiveId,tuple[str,...]],...]=(
            ('opacity',('prop.addKey',)),('translation',('prop.addKey',)),('scale',('prop.addKey',)),
            ('clip',('layer.addMask','prop.addKey')),('blur',('layer.addTextAnimator',)),
            ('range_fill',('layer.addTextAnimator',)),('underline',('layer.newShape','prop.addKey')))
        for primitive,commands in requirements:
            statuses.append(PrimitiveCapability(id=primitive,status='schema_observed' if set(commands)<=names else 'blocked',
                evidence_refs=('commands.json',)))
        _=(output/'commands.json').write_text(result.stdout,encoding='utf-8')
    else:
        statuses=[PrimitiveCapability(id=name,status='schema_observed',evidence_refs=('ffmpeg-version',))
            for name in ('opacity','translation','scale','clip','blur','range_fill','underline')]
    snapshot=CapabilitySnapshot(renderer=request.renderer,runtime=runtime,primitives=tuple(statuses))
    _=(output/'capabilities.json').write_text(snapshot.model_dump_json(indent=2),encoding='utf-8')
    return snapshot
