"""Approved full-size final export; original audio is copied, never invented."""
from __future__ import annotations
import json
from pathlib import Path
from typing import ClassVar
from pydantic import BaseModel, ConfigDict
from .analysis import run_local
from .artifacts import inventory
from .cli import preview_approved
from .models import CompileRequest, InputError, PreviewRequest, RenderFailure
from .output import reserve_output
from .planner import validate_execution
from .session import CaptionSession
from .session_types import Artifact, ExportReceipt


class AudioStream(BaseModel):
    model_config: ClassVar[ConfigDict]=ConfigDict(extra='ignore',frozen=True)
    codec_type: str


class AudioProbe(BaseModel):
    model_config: ClassVar[ConfigDict]=ConfigDict(extra='ignore',frozen=True)
    streams: tuple[AudioStream,...]


def audio_hash(path: Path) -> str | None:
    probe=AudioProbe.model_validate_json(run_local(['ffprobe','-v','error','-select_streams','a',
        '-show_entries','stream=codec_type','-of','json',str(path)]))
    if not probe.streams:
        return None
    return run_local(['ffmpeg','-v','error','-i',str(path),'-map','0:a','-c','copy',
        '-f','hash','-hash','sha256','-']).decode().strip()


def render_session(session: CaptionSession, output_dir: Path) -> CaptionSession:
    session.audit()
    if session.next_action().kind!='render' or session.plan is None or session.approved_hash is None:
        raise InputError('current_plan_approval_required')
    plan=session.plan
    validate_execution(CompileRequest(plan=plan,accepted_plan_hash=session.approved_hash,output_dir=output_dir))
    out=reserve_output(output_dir,plan.plan_hash)
    # At least start/entrance-end/body/exit-end samples for each event, plus source ends.
    frames: set[int]={0,plan.analysis.duration_frames-1}
    for event in plan.events:
        a,b=event.event.start_frame,event.event.end_frame
        frames.update((a,min(b-1,a+event.phases.entrance_frames),(a+b)//2,b-1))
    result=preview_approved(PreviewRequest(plan=plan,accepted_plan_hash=session.approved_hash,
        output_dir=out/'preview',frames=tuple(sorted(frames)),scale=1,video=True))
    if result.video is None:
        raise RenderFailure('preview_video_missing')
    final=out/'captioned.mp4'
    command=['ffmpeg','-v','error','-n','-i',str(result.video),'-i',str(session.source.path),
        '-map','0:v:0','-map','1:a?','-c','copy','-movflags','+faststart',str(final)]
    with (out/'final-command.json').open('x',encoding='utf-8')as stream:
        json.dump(command,stream,ensure_ascii=False,indent=2)
    _=run_local(command)
    _=run_local(['ffmpeg','-v','error','-xerror','-i',str(final),'-f','null','-'])
    actual=inventory((),(),final)[0]
    a=plan.analysis
    if (actual.width,actual.height,actual.frame_count,actual.fps)!=(a.width,a.height,a.duration_frames,a.fps):
        raise RenderFailure('final_video_extent_mismatch')
    source_audio,final_audio=audio_hash(session.source.path),audio_hash(final)
    if source_audio!=final_audio:
        raise RenderFailure('audio_bitstream_changed')
    video=Artifact.capture(final)
    receipt=ExportReceipt(source_sha256=session.source.sha256,plan_hash=plan.plan_hash,video=video,
        video_info=actual,has_audio=source_audio is not None,source_audio_hash=source_audio,output_audio_hash=final_audio)
    receipt_path=out/'export-receipt.json'
    with receipt_path.open('x',encoding='utf-8')as stream:
        _=stream.write(receipt.model_dump_json(indent=2))
    with (out/'preview-result.json').open('x',encoding='utf-8')as stream:
        _=stream.write(result.model_dump_json(indent=2))
    return session.recorded(session.model_copy(update={'rendered_video':video,'render_receipt':Artifact.capture(receipt_path)}),'render')
