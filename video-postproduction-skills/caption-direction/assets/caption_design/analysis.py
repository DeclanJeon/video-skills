"""Bounded local sampling; geometry/provenance, never imaginary detectors."""
from __future__ import annotations
import subprocess
from typing import ClassVar
from pathlib import Path
from fractions import Fraction
from numpy.typing import NDArray
import numpy as np
from pydantic import BaseModel, ConfigDict, Field,field_validator
from .models import (AnalysisReport, AnalysisRequest, Bounds, Evidence, FPS,
                     InputError, Sample, SourceRef, file_hash,UnsupportedCapability)
from .values import SourceId

class ProbeStream(BaseModel):
    model_config: ClassVar[ConfigDict]=ConfigDict(extra="ignore",allow_inf_nan=False)
    codec_type: str
    width: int = 0
    height: int = 0
    avg_frame_rate: str = "0/0"
    r_frame_rate: str = "0/0"
    nb_read_frames: int | None = Field(default=None,gt=0)
    @field_validator("nb_read_frames",mode="before")
    @classmethod
    def count_or_unknown(cls,value: int | str | None) -> int | str | None:
        return None if value=="N/A" else value

class ProbeFormat(BaseModel):
    model_config: ClassVar[ConfigDict]=ConfigDict(extra="ignore",allow_inf_nan=False)
    duration: float = Field(gt=0)

class Probe(BaseModel):
    model_config: ClassVar[ConfigDict]=ConfigDict(extra="ignore")
    streams: tuple[ProbeStream,...]
    format: ProbeFormat

def run_local(args: list[str]) -> bytes:
    """Run the observed local media tools without a shell, with a finite timeout."""
    try:
        return subprocess.run(args,capture_output=True,check=True,timeout=60).stdout
    except (OSError,subprocess.SubprocessError) as exc:
        raise InputError("local_tool_failed",str(exc)) from exc

def probe_source(path: Path, *, count_frames: bool = False) -> Probe:
    """Reject ambiguous multi-video inputs across sampling and both renderers."""
    args=["ffprobe","-v","error"]
    if count_frames:
        args.append("-count_frames")
    probe=Probe.model_validate_json(run_local([*args,"-show_streams","-show_format","-of","json",str(path)]))
    videos=tuple(s for s in probe.streams if s.codec_type=="video")
    if not videos:
        raise InputError("video_stream_missing")
    if len(videos)!=1:
        raise UnsupportedCapability("single_video_stream_required",str(path))
    return probe


def screen_colour(rgb: NDArray[np.float64]) -> tuple[float,float,float]:
    """Hue, saturation and cool/warm balance of a decoded frame, ignoring near-grey pixels.

    A caption palette has to belong to the footage, so the analysis has to carry the footage's own
    colour rather than only its brightness. Grey and near-black pixels dominate news walls and
    interview backgrounds; averaging their raw RGB would describe the room, not the look. Only
    pixels with real chroma vote, weighted by how colourful they are.
    """
    flat=rgb.reshape(-1,3)
    maxc=flat.max(axis=1)
    minc=flat.min(axis=1)
    delta=maxc-minc
    sat=np.where(maxc>1e-6,delta/np.maximum(maxc,1e-6),0.0)
    keep=sat>0.18
    if not keep.any():
        return 0.0,0.0,0.0
    r,g,b=(flat[keep,0],flat[keep,1],flat[keep,2])
    d=delta[keep]
    m=maxc[keep]
    with np.errstate(divide="ignore",invalid="ignore"):
        hue=np.select(
            [m==r,m==g],
            [((g-b)/np.maximum(d,1e-9))%6,((b-r)/np.maximum(d,1e-9))+2],
            default=((r-g)/np.maximum(d,1e-9))+4,
        )*60.0
    weights=sat[keep]
    # Circular mean: hue is an angle, so 350 and 10 degrees are close, not 340 apart.
    rad=np.radians(hue)
    sin_mean=float((np.sin(rad)*weights).sum()/weights.sum())
    cos_mean=float((np.cos(rad)*weights).sum()/weights.sum())
    mean_hue=float(np.degrees(np.arctan2(sin_mean,cos_mean))%360.0)
    mean_sat=float(np.average(sat[keep],weights=weights))
    warmth=float(((r-b)*weights).sum()/weights.sum())
    return mean_hue,min(1.0,mean_sat),max(-1.0,min(1.0,warmth))


def analyze(request: AnalysisRequest) -> AnalysisReport:
    path=request.video.resolve()
    if not path.is_file():
        raise InputError("source_missing",str(path))
    before=file_hash(path)
    probe=probe_source(path,count_frames=True)
    videos=[s for s in probe.streams if s.codec_type=="video"]
    if not videos:
        raise InputError("video_stream_missing")
    stream=videos[0]
    try:
        rate,nominal=Fraction(stream.avg_frame_rate),Fraction(stream.r_frame_rate)
    except (ValueError,ZeroDivisionError) as exc:
        raise UnsupportedCapability("source_cfr_required") from exc
    if rate<=0 or rate!=nominal:
        raise UnsupportedCapability("source_cfr_required")
    fps=FPS(num=rate.numerator,den=rate.denominator)
    if stream.nb_read_frames is None:
        raise InputError("video_frame_extent_unknown")
    duration=stream.nb_read_frames
    canvas=Bounds(x=0,y=0,width=stream.width,height=stream.height)
    roi=request.roi or Bounds(x=stream.width*.08,y=stream.height*.65,width=stream.width*.84,height=stream.height*.15)
    # A boundary parse checks all incoming annotations before any image extraction.
    report=AnalysisReport(width=stream.width,height=stream.height,fps=fps,duration_frames=duration,
        sources=(SourceRef(id=SourceId("video"),path=path,sha256=before),),events=request.events,
        evidence=request.annotations,avoid=request.avoid,alignment=request.alignment)
    if not canvas.contains(roi):
        # Reuse the shared report boundary to retain its structured validation error.
        return AnalysisReport.model_validate({**report.model_dump(),"samples":[{"frame":0,"region":roi.model_dump(),"luminance":0,"edge_density":0,"frame_difference":0,"reference":"invalid"}]})
    indices=sorted({round(i*(duration-1)/(request.sample_count-1)) for i in range(request.sample_count)})
    samples: list[Sample]=[]
    previous: NDArray[np.float64] | None = None
    for frame in indices:
        raw=run_local(["ffmpeg","-v","error","-ss",str(fps.seconds(frame)),"-i",str(path),"-frames:v","1","-vf",f"crop={int(roi.width)}:{int(roi.height)}:{int(roi.x)}:{int(roi.y)},scale=96:64","-pix_fmt","rgb24","-f","rawvideo","-"])
        if len(raw)!=96*64*3:
            raise InputError("frame_decode_failed",str(frame))
        rgb=np.frombuffer(raw,dtype=np.uint8).reshape(64,96,3).astype(float)/255
        linear=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
        lum: NDArray[np.float64]=linear @ np.array([.2126,.7152,.0722])
        edges=(np.abs(np.diff(lum,axis=1))>.08).mean()
        diff=0.
        if previous is not None:
            delta: NDArray[np.float64]=abs(rgb-previous)
            diff=float(delta.mean())
        hue,saturation,warmth=screen_colour(rgb)
        samples.append(Sample(frame=frame,region=roi,luminance=float(lum.mean()),edge_density=float(edges),frame_difference=diff,hue=hue,saturation=saturation,warmth=warmth,reference=f"{path}#frame={frame};roi={int(roi.x)},{int(roi.y)},{int(roi.width)},{int(roi.height)}"))
        previous=rgb
    if file_hash(path)!=before:
        raise InputError("source_changed_during_analysis",str(path))
    evidence=list(request.annotations)
    for key in ("faces","products","game_ui","emotion"):
        if not any(e.property==key for e in evidence):
            evidence.append(Evidence(property=key,origin="observed"))
    ordered=sorted(request.events,key=lambda e:e.start_frame)
    if any(a.end_frame>b.start_frame for a,b in zip(ordered,ordered[1:])):
        evidence.append(Evidence(property="overlapping_events",value=True,origin="measured",reference="input:event_intervals"))
    return AnalysisReport.model_validate({**report.model_dump(),"samples":samples,"evidence":evidence})
