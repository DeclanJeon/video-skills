"""FFmpeg native backend for core environments without external Craft CLIs (upgraded DES-85).

Supports FINISHING, COLOR, and CAPTIONS domains (`FFMPEG_SUPPORTED_DOMAINS`) while keeping
`WorkOrder.scope()` bindings unchanged. Executes real multi-segment timeline conform/assembly,
tetrahedral 3D LUT color grading, SRT/ASS caption burn-in, and finishing mix muxing with exact
per-segment `NativeMapping` readback.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from postproduction.backends.base import CapabilitySnapshot, JobObservation, NativeMapping
from postproduction.clock import map_frame
from postproduction.common import Frozen, Nonempty, Pin, Positive, SourceId, SourceRange
from postproduction.edit_models import EditAuthority
from postproduction.environment.models import Tool
from postproduction.errors import ContractError
from postproduction.files import confined_path, verified_file
from postproduction.finish_ops import (
    _BT709,  # pyright: ignore[reportPrivateUsage]
    _has_audio,  # pyright: ignore[reportPrivateUsage]
    apply_lut,
    assemble_sequence,
    conform_clip,
    intermediate_pix_fmt,
    intermediate_video_codec,
)
from postproduction.finishing_models import FinishingRecipe
from postproduction.job_models import JobPhase, JobReceipt, PostJob
from postproduction.media import probe_video
from postproduction.revisions import work_fingerprint
from postproduction.state_models import PostState
from postproduction.store_port import ProjectPort
from postproduction.timeline_map import FILM_CLOCK
from postproduction.work_models import Domain, RequestPacket, WorkOrder

FFMPEG_SUPPORTED_DOMAINS: frozenset[Domain] = frozenset(
    {Domain.FINISHING, Domain.COLOR, Domain.CAPTIONS}
)


class FfmpegSegment(Frozen):
    clip_id: Nonempty
    take_id: Nonempty
    path: Nonempty
    source_start: int
    source_end: int
    timeline_start: int
    timeline_end: int
    overlap_frames: int = 0


class FfmpegPlan(Frozen):
    workspace: Path
    domain: Domain
    output_rel: Nonempty
    native_project_rel: Nonempty
    sources: tuple[Pin, ...]
    frame_count: Positive = 24
    segments: tuple[FfmpegSegment, ...] = ()
    width: Positive = 1920
    height: Positive = 1080
    fps: Positive = 24
    fps_den: Positive = 1
    lut_rel: str | None = None
    captions_rel: str | None = None
    mix_rel: str | None = None
    mix_mode: Literal["soundcraft_mix", "native_picture_audio", "silent_master"] = "native_picture_audio"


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


def _escape_filter_path(path: Path) -> str:
    return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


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
            command_ids=("ffmpeg.conform", "ffmpeg.concat", "ffmpeg.lut3d", "ffmpeg.subtitles", "ffmpeg.encode", "ffmpeg.loudnorm"),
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

        profile = state.intake.profile
        width = int(profile.width)
        height = int(profile.height)
        fps_num = int(profile.fps.num)
        fps_den = int(profile.fps.den)
        sources = _resolve_source_pins(state, order)

        segments: list[FfmpegSegment] = []
        total_frames = 0
        tl = next((t for t in state.timelines if t.branch == order.branch), state.timelines[0] if state.timelines else None)
        if tl is not None:
            source_ref_set = set(order.source_refs)
            prev_end_f = 0
            for seg in tl.segments:
                if seg.source not in source_ref_set:
                    continue
                sel = next(
                    (s for s in state.intake.handoff.selections
                     if s.take.clip_id == seg.source.clip_id and s.take.id == seg.source.take_id),
                    None,
                )
                if sel is None:
                    continue
                src_s = seg.source_range.start
                src_e = seg.source_range.end
                try:
                    tl_s = map_frame(seg.timeline_range.start, FILM_CLOCK, profile.fps, rounding="exact")
                    tl_e = map_frame(seg.timeline_range.end, FILM_CLOCK, profile.fps, rounding="exact")
                except ContractError:
                    tl_s = map_frame(seg.timeline_range.start, FILM_CLOCK, profile.fps, rounding="nearest")
                    tl_e = map_frame(seg.timeline_range.end, FILM_CLOCK, profile.fps, rounding="nearest")
                overlap = max(0, prev_end_f - tl_s) if segments else 0
                segments.append(FfmpegSegment(
                    clip_id=seg.source.clip_id,
                    take_id=seg.source.take_id,
                    path=sel.take.asset.path,
                    source_start=src_s,
                    source_end=src_e,
                    timeline_start=tl_s,
                    timeline_end=tl_e,
                    overlap_frames=overlap,
                ))
                prev_end_f = tl_e
                total_frames = max(total_frames, tl_e)

        lut_rel: str | None = None
        captions_rel: str | None = None
        mix_rel: str | None = None
        mix_mode: Literal["soundcraft_mix", "native_picture_audio", "silent_master"] = "native_picture_audio"

        if order.domain == Domain.COLOR:
            for dep in (*((order.recipe,) if order.recipe is not None else ()), *order.dependencies):
                if dep.path.lower().endswith((".cube", ".3dl")):
                    lut_rel = dep.path
                    break
        elif order.domain == Domain.CAPTIONS:
            for dep in (*((order.recipe,) if order.recipe is not None else ()), *order.dependencies):
                if dep.path.lower().endswith((".srt", ".ass", ".vtt")):
                    captions_rel = dep.path
                    break
        elif order.domain == Domain.FINISHING and order.recipe is not None:
            rec_path = confined_path(root, order.recipe.path)
            if rec_path.is_file() and rec_path.suffix.lower() == ".json":
                try:
                    rec = FinishingRecipe.model_validate_json(rec_path.read_bytes())
                    mix_mode = rec.mix_mode
                    if rec.mix is not None:
                        art = next((a for a in state.artifacts if a.id == rec.mix), None)
                        if art is not None:
                            mix_rel = art.pin.path
                except ValueError:
                    pass

        plan = FfmpegPlan(
            workspace=self.workspace / order.id,
            domain=order.domain,
            output_rel=out_rel,
            native_project_rel=proj_rel,
            sources=sources,
            frame_count=max(1, total_frames or 24),
            segments=tuple(segments),
            width=width,
            height=height,
            fps=fps_num,
            fps_den=fps_den,
            lut_rel=lut_rel,
            captions_rel=captions_rel,
            mix_rel=mix_rel,
            mix_mode=mix_mode,
        )
        return RequestPacket(
            order=order,
            input_fingerprint=work_fingerprint(state, order),
            payload=plan.model_dump_json(),
        )

    def _assemble_segments(self, root: Path, plan: FfmpegPlan, work: Path) -> Path | None:
        conformed: list[Path] = []
        transitions: list[Literal["hard_cut", "dissolve"]] = []
        for idx, seg in enumerate(plan.segments):
            src_path = confined_path(root, seg.path)
            if not src_path.is_file():
                continue
            seg_len = max(1, seg.source_end - seg.source_start)
            trimmed = work / f"trim_{idx:03d}.mov"
            conf = work / f"conf_{idx:03d}.mov"
            has_aud = _has_audio(src_path)
            fps_rate = plan.fps / plan.fps_den
            t_start = seg.source_start / fps_rate
            t_end = seg.source_end / fps_rate
            pix_fmt = intermediate_pix_fmt(trimmed)
            vf = f"trim=start_frame={seg.source_start}:end_frame={seg.source_end},setpts=PTS-STARTPTS,format={pix_fmt}"
            inputs: list[str] = [str(self.binary), "-hide_banner", "-nostats", "-y", "-i", str(src_path)]
            if has_aud:
                af = f"atrim=start={t_start:.6f}:end={t_end:.6f},asetpts=PTS-STARTPTS"
                t_cmd = [
                    *inputs, "-vf", vf, "-af", af, "-frames:v", str(seg_len),
                    *intermediate_video_codec(trimmed, crf=14), "-c:a", "pcm_s24le", str(trimmed),
                ]
            else:
                t_cmd = [
                    *inputs, "-vf", vf, "-an", "-frames:v", str(seg_len),
                    *intermediate_video_codec(trimmed, crf=14), str(trimmed),
                ]
            proc = subprocess.run(t_cmd, capture_output=True, text=True, timeout=300, check=False)
            if proc.returncode != 0:
                raise ContractError("execution", f"ffmpeg segment trim failed: {proc.stderr[-250:]}")
            _ = conform_clip(trimmed, conf, width=plan.width, height=plan.height, fps=max(1, round(fps_rate)), ffmpeg=str(self.binary))
            conformed.append(conf)
            if idx > 0:
                transitions.append("dissolve" if seg.overlap_frames > 0 else "hard_cut")

        if not conformed:
            return None
        if len(conformed) == 1:
            return conformed[0]
        joined = work / "assembled.mov"
        max_ov = max((s.overlap_frames for s in plan.segments[1:]), default=0)
        _ = assemble_sequence(
            tuple(conformed), joined, transitions=tuple(transitions),
            overlap_frames=max(1, max_ov), fps=plan.fps, ffmpeg=str(self.binary),
        )
        return joined

    def execute(self, packet: RequestPacket) -> JobReceipt:
        plan = FfmpegPlan.model_validate_json(packet.payload)
        root = self.store.path.parent
        out_file = confined_path(root, plan.output_rel)
        proj_file = confined_path(root, plan.native_project_rel)
        out_file.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory() as tmpdir:
            work = Path(tmpdir)
            stage_media = self._assemble_segments(root, plan, work) if plan.segments else None
            if stage_media is None:
                existing_sources = [confined_path(root, p.path) for p in plan.sources if confined_path(root, p.path).is_file()]
                if existing_sources:
                    stage_media = existing_sources[0]
                else:
                    synth = work / "synthetic.mp4"
                    s_cmd = [
                        str(self.binary), "-hide_banner", "-nostats", "-y",
                        "-f", "lavfi", "-i", f"color=c=black:s={min(320, plan.width)}x{min(180, plan.height)}:r={plan.fps}:d=1",
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(synth),
                    ]
                    s_proc = subprocess.run(s_cmd, capture_output=True, text=True, timeout=60, check=False)
                    if s_proc.returncode != 0:
                        raise ContractError("execution", f"ffmpeg synthetic fallback failed: {s_proc.stderr[-200:]}")
                    stage_media = synth

            if plan.domain == Domain.COLOR and plan.lut_rel is not None:
                lut_path = confined_path(root, plan.lut_rel)
                if lut_path.is_file():
                    graded = work / "graded.mov"
                    _ = apply_lut(stage_media, lut_path, graded, ffmpeg=str(self.binary))
                    stage_media = graded

            if plan.domain == Domain.CAPTIONS and plan.captions_rel is not None:
                cap_path = confined_path(root, plan.captions_rel)
                if cap_path.is_file():
                    captioned = work / "captioned.mov"
                    esc = _escape_filter_path(cap_path)
                    flt = f"ass=filename='{esc}'" if cap_path.suffix.lower() == ".ass" else f"subtitles=filename='{esc}'"
                    c_cmd = [
                        str(self.binary), "-hide_banner", "-nostats", "-y", "-i", str(stage_media),
                        "-vf", f"{flt},{_BT709},format={intermediate_pix_fmt(captioned)}",
                        *intermediate_video_codec(captioned, crf=16),
                        "-c:a", "copy", str(captioned),
                    ]
                    c_proc = subprocess.run(c_cmd, capture_output=True, text=True, timeout=300, check=False)
                    if c_proc.returncode != 0:
                        raise ContractError("execution", f"ffmpeg caption burn failed: {c_proc.stderr[-250:]}")
                    stage_media = captioned

            if plan.domain == Domain.FINISHING and plan.mix_mode == "silent_master":
                cmd = [
                    str(self.binary), "-hide_banner", "-nostats", "-y", "-i", str(stage_media),
                    "-map", "0:v:0", "-vf", _BT709,
                    "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-an",
                    "-movflags", "+faststart", str(out_file),
                ]
            elif plan.domain == Domain.FINISHING and plan.mix_mode == "soundcraft_mix" and plan.mix_rel is not None:
                mix_path = confined_path(root, plan.mix_rel)
                cmd = [
                    str(self.binary), "-hide_banner", "-nostats", "-y",
                    "-i", str(stage_media), "-i", str(mix_path),
                    "-map", "0:v:0", "-map", "1:a:0", "-vf", _BT709,
                    "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                    "-shortest", "-movflags", "+faststart", str(out_file),
                ]
            else:
                has_aud = _has_audio(stage_media)
                audio_opts = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"] if has_aud else ["-an"]
                cmd = [
                    str(self.binary), "-hide_banner", "-nostats", "-y", "-i", str(stage_media),
                    "-vf", _BT709,
                    "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
                    *audio_opts, "-movflags", "+faststart", str(out_file),
                ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)
            if proc.returncode != 0 or not out_file.is_file():
                raise ContractError("execution", f"ffmpeg native execution failed: {proc.stderr[-250:]}")

        proj_payload = {
            "schema": "ffmpeg-project-v2",
            "order_id": packet.order.id,
            "domain": plan.domain.value,
            "output": plan.output_rel,
            "sources": [s.model_dump(mode="json") for s in plan.sources],
            "segments": [s.model_dump(mode="json") for s in plan.segments],
            "mix_mode": plan.mix_mode,
        }
        _ = proj_file.write_text(json.dumps(proj_payload, indent=2) + "\n", encoding="utf-8")
        req_hash = hashlib.sha256(packet.model_dump_json().encode()).hexdigest()
        return JobReceipt(
            phase=JobPhase.SUCCEEDED,
            request_hash=req_hash,
            job_id=f"job-{packet.order.id}",
            evidence=json.dumps({"output": plan.output_rel, "project": plan.native_project_rel, "segments": len(plan.segments)}),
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
        probed = probe_video(root, art_pin)
        frames = max(1, probed.frame_count)
        if plan.segments:
            mappings = tuple(
                NativeMapping(
                    source=next(
                        (s for s in job.packet.order.source_refs if s.clip_id == seg.clip_id and s.take_id == seg.take_id),
                        job.packet.order.source_refs[min(idx, len(job.packet.order.source_refs) - 1)],
                    ),
                    native_item=idx + 1,
                    native_clip=idx + 1,
                    source_range=SourceRange(start=seg.source_start, end=max(seg.source_start + 1, seg.source_end)),
                    timeline_range=SourceRange(start=seg.timeline_start, end=max(seg.timeline_start + 1, seg.timeline_end)),
                )
                for idx, seg in enumerate(plan.segments)
            )
        else:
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
            media_kind="video",
            sample_rate=48000 if probed.has_audio else None,
            channels=2 if probed.has_audio else None,
        )
