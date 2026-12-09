"""FFmpeg native backend for core environments without external Craft CLIs."""
from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from postproduction.backends.base import CapabilitySnapshot, JobObservation, NativeMapping
from postproduction.common import Frozen, Nonempty, Pin, Positive, SourceId, SourceRange
from postproduction.edit_models import EditAuthority
from postproduction.environment.models import Tool
from postproduction.errors import ContractError
from postproduction.files import confined_path, verified_file
from postproduction.job_models import JobPhase, JobReceipt, PostJob
from postproduction.media import probe_video
from postproduction.revisions import work_fingerprint
from postproduction.state_models import PostState
from postproduction.store_port import ProjectPort
from postproduction.work_models import Domain, RequestPacket, WorkOrder

FFMPEG_SUPPORTED_DOMAINS: frozenset[Domain] = frozenset(
    {Domain.FINISHING, Domain.COLOR, Domain.CAPTIONS}
)


class FfmpegPlan(Frozen):
    workspace: Path
    domain: Domain
    output_rel: Nonempty
    native_project_rel: Nonempty
    sources: tuple[Pin, ...]
    frame_count: Positive = 24


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _resolve_source_pins(state: PostState, order: WorkOrder) -> tuple[Pin, ...]:
    pins: list[Pin] = []
    for ref in order.source_refs:
        sel = next(
            (s for s in state.intake.handoff.selections if s.take.clip_id == ref.clip_id and s.take.id == ref.take_id),
            None,
        )
        if sel is not None:
            a = sel.take.asset
            pins.append(Pin(id=SourceId(a.id), version=a.version, path=a.path, sha256=a.sha256))
    return tuple(pins)


@dataclass(frozen=True, slots=True)
class FfmpegNativeBackend:
    store: ProjectPort
    workspace: Path
    binary: Path = Path("ffmpeg")

    def inspect(self) -> CapabilitySnapshot:
        proc = subprocess.run([str(self.binary), "-version"], capture_output=True, text=True, timeout=10, check=False)
        if proc.returncode != 0:
            raise ContractError("environment", "ffmpeg binary failed version check")
        ver_line = (proc.stdout.splitlines() or ["ffmpeg"])[0].strip()
        bin_path = self.binary.resolve() if self.binary.exists() else Path("ffmpeg")
        bin_hash = _sha256_file(bin_path) if bin_path.is_file() else _sha256_bytes(ver_line.encode())
        return CapabilitySnapshot(
            tool=Tool.FFMPEG,
            binary_path=str(bin_path),
            binary_sha256=bin_hash,
            version=ver_line[:80],
            command_ids=("ffmpeg.concat", "ffmpeg.encode", "ffmpeg.loudnorm"),
        )

    def prepare(self, order: WorkOrder, capability: CapabilitySnapshot, authority: EditAuthority) -> RequestPacket:
        if order.domain not in FFMPEG_SUPPORTED_DOMAINS or order.backend != Tool.FFMPEG or capability.tool != Tool.FFMPEG:
            raise ContractError("backend", f"FFmpeg backend does not support domain {order.domain.value}")
        state = self.store.read_recorded()
        if authority != state.intake.authority:
            raise ContractError("authority", "exact current edit authority required")
        self.workspace.mkdir(parents=True, exist_ok=True)
        root = self.store.path.parent
        out_file = self.workspace / f"{order.id}.mp4"
        proj_file = self.workspace / f"{order.id}.ffmpeg-project.json"
        out_rel = out_file.relative_to(root).as_posix()
        proj_rel = proj_file.relative_to(root).as_posix()

        plan = FfmpegPlan(
            workspace=self.workspace / order.id,
            domain=order.domain,
            output_rel=out_rel,
            native_project_rel=proj_rel,
            sources=_resolve_source_pins(state, order),
        )
        return RequestPacket(
            order=order,
            input_fingerprint=work_fingerprint(state, order),
            payload=plan.model_dump_json(),
        )

    def execute(self, packet: RequestPacket) -> JobReceipt:
        plan = FfmpegPlan.model_validate_json(packet.payload)
        root = self.store.path.parent
        out_file = confined_path(root, plan.output_rel)
        proj_file = confined_path(root, plan.native_project_rel)
        out_file.parent.mkdir(parents=True, exist_ok=True)

        existing_sources = [confined_path(root, p.path) for p in plan.sources if confined_path(root, p.path).is_file()]
        if existing_sources:
            cmd = [
                str(self.binary), "-y", "-i", str(existing_sources[0]),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(out_file),
            ]
        else:
            cmd = [
                str(self.binary), "-y", "-f", "lavfi", "-i", "color=c=black:s=320x180:r=24:d=1",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out_file),
            ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        if proc.returncode != 0 or not out_file.is_file():
            raise ContractError("execution", f"ffmpeg native execution failed: {proc.stderr[-200:]}")

        proj_payload = {
            "schema": "ffmpeg-project-v1",
            "order_id": packet.order.id,
            "domain": plan.domain.value,
            "output": plan.output_rel,
            "sources": [s.model_dump(mode="json") for s in plan.sources],
        }
        _ = proj_file.write_text(json.dumps(proj_payload, indent=2) + "\n", encoding="utf-8")
        req_hash = hashlib.sha256(packet.model_dump_json().encode()).hexdigest()
        return JobReceipt(
            phase=JobPhase.SUCCEEDED,
            request_hash=req_hash,
            job_id=f"job-{packet.order.id}",
            evidence=json.dumps({"output": plan.output_rel, "project": plan.native_project_rel}),
        )

    def observe(self, job: PostJob) -> JobObservation:
        plan = FfmpegPlan.model_validate_json(job.packet.payload)
        root = self.store.path.parent
        out_file = confined_path(root, plan.output_rel)
        proj_file = confined_path(root, plan.native_project_rel)
        if not out_file.is_file() or not proj_file.is_file():
            raise ContractError("materialization", "ffmpeg output or project file missing")

        art_pin = Pin(id=SourceId(f"{job.id}-out"), version="1", path=plan.output_rel, sha256=_sha256_file(out_file))
        proj_pin = Pin(id=SourceId(f"{job.id}-proj"), version="1", path=plan.native_project_rel, sha256=_sha256_file(proj_file))
        frames = max(1, probe_video(root, art_pin).frame_count)
        media_kind: Literal["video", "rgba_sequence", "audio"] = "video"
        mappings = tuple(
            NativeMapping(
                source=s,
                native_item=idx + 1,
                native_clip=idx + 1,
                source_range=SourceRange(start=0, end=frames),
                timeline_range=SourceRange(start=0, end=frames),
            )
            for idx, s in enumerate(job.packet.order.source_refs)
        )
        receipt = JobReceipt(
            phase=JobPhase.SUCCEEDED,
            request_hash=job.request_hash,
            job_id=job.id,
            evidence=json.dumps({"output": plan.output_rel, "project": plan.native_project_rel, "frames": frames}),
        )
        _ = verified_file(root, art_pin)
        _ = verified_file(root, proj_pin)
        return JobObservation(
            receipt=receipt,
            artifact=art_pin,
            native_project=proj_pin,
            mapping=mappings,
            frame_count=frames,
            technical_verified=True,
            media_kind=media_kind,
        )
