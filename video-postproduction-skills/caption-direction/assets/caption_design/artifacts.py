"""Inspect actual output bytes/dimensions and decoded video frame extent."""
from __future__ import annotations
from fractions import Fraction
from pathlib import Path
from typing import ClassVar
from PIL import Image
from pydantic import BaseModel,ConfigDict,Field
from .models import ArtifactInfo,FPS,file_hash
from .analysis import run_local

class VideoStream(BaseModel):
    model_config: ClassVar[ConfigDict]=ConfigDict(extra="ignore",frozen=True,allow_inf_nan=False)
    width: int=Field(gt=0)
    height: int=Field(gt=0)
    nb_read_frames: int=Field(gt=0)
    avg_frame_rate: str

class VideoProbe(BaseModel):
    model_config: ClassVar[ConfigDict]=ConfigDict(extra="ignore",frozen=True)
    streams: tuple[VideoStream,...]

def inventory(images: tuple[Path,...],frames: tuple[int,...],video: Path | None) -> tuple[ArtifactInfo,...]:
    artifacts: list[ArtifactInfo]=[]
    for path,frame in zip(images,frames):
        with Image.open(path) as image:
            width,height=image.size
        artifacts.append(ArtifactInfo(path=path,kind="image",sha256=file_hash(path),width=width,height=height,source_frame=frame))
    if video is not None:
        probe=VideoProbe.model_validate_json(run_local(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_streams","-of","json",str(video)]))
        stream=probe.streams[0]
        rate=Fraction(stream.avg_frame_rate)
        fps=FPS(num=rate.numerator,den=rate.denominator)
        artifacts.append(ArtifactInfo(path=video,kind="video",sha256=file_hash(video),width=stream.width,height=stream.height,
            frame_count=stream.nb_read_frames,duration_s=fps.seconds(stream.nb_read_frames),fps=fps))
    return tuple(artifacts)
