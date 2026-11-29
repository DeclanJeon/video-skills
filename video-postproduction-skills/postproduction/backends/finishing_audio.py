"""Independent AAC output waveform/sample/offset verification against actual native WAV mix; not listening QA."""
from array import array
import math
from pathlib import Path
import subprocess
import sys

from pydantic import ValidationError

from postproduction.audio import probe_audio
from postproduction.common import Pin
from postproduction.errors import ContractError
from postproduction.files import verified_file
from postproduction.finishing_models import FinishingPlan
from postproduction.probe_models import Projection


class MixStream(Projection):
    codec_type: str
    channels: int = 0
    sample_rate: int = 0
    duration: float = 0
    start_time: float = 0


class MixStreams(Projection):
    streams: tuple[MixStream, ...]


def _decode_f32le(path: Path, duration: float | None = None) -> array[float]:
    cmd = ["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0"]
    if duration is not None:
        cmd += ["-t", str(duration)]
    cmd += ["-f", "f32le", "-acodec", "pcm_f32le", "-"]
    data = subprocess.run(cmd, capture_output=True, check=True, timeout=30).stdout
    values: array[float] = array("f")
    values.frombytes(data)
    if sys.byteorder != "little":
        values.byteswap()
    return values


def _reference_audio(plan: FinishingPlan, root: Path) -> tuple[int, int, int, tuple[float, ...]]:
    if plan.inputs.mix_mode == "soundcraft_mix":
        if plan.inputs.mix is None:
            raise ContractError("audio", "soundcraft_mix requires real native WAV mix")
        ref = probe_audio(root, plan.inputs.mix.pin)
        return ref.sample_rate, ref.channels, ref.sample_count, ref.samples
    pic_path = verified_file(root, plan.inputs.picture.pin)
    try:
        meta = subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(pic_path)],
            capture_output=True,
            check=True,
            timeout=20,
        )
        audios = tuple(s for s in MixStreams.model_validate_json(meta.stdout).streams if s.codec_type == "audio")
        if len(audios) != 1 or audios[0].sample_rate <= 0 or audios[0].channels <= 0:
            raise ContractError("audio", "native_picture_audio source must expose one valid audio stream")
        samples = _decode_f32le(pic_path)
    except (OSError, ValidationError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", "native picture reference audio decode failed") from exc
    return audios[0].sample_rate, audios[0].channels, len(samples) // audios[0].channels, tuple(samples)


def verify_mix(plan: FinishingPlan, output: Pin, root: Path) -> None:
    profile = plan.inputs.profile
    duration = plan.inputs.total_frames*profile.fps.den/profile.fps.num
    path = verified_file(root,output)
    try:
        metadata = subprocess.run(["ffprobe","-v","error","-show_streams","-of","json",str(path)],
                                  capture_output=True,check=True,timeout=20)
        audios = tuple(s for s in MixStreams.model_validate_json(metadata.stdout).streams if s.codec_type=="audio")
    except (OSError,ValidationError,subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", "independent final mix metadata probe failed") from exc
    if plan.inputs.mix_mode == "silent_master":
        if audios:
            raise ContractError("audio", "silent_master output must not contain any audio stream")
        return
    ref_rate, ref_channels, ref_sample_count, ref_samples = _reference_audio(plan, root)
    try:
        if len(audios)!=1 or (audios[0].sample_rate,audios[0].channels)!=(ref_rate,ref_channels):
            raise ContractError("audio", "actual final mix channel/rate differs from approved native source")
        if abs(audios[0].start_time)>1/ref_rate or abs(audios[0].duration-duration)>2048/ref_rate:
            raise ContractError("audio", "actual final audio start/sample extent differs from picture lock")
        values = _decode_f32le(path, duration=duration+2048/ref_rate)
    except (OSError,ValidationError,subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", "independent final mix full decode failed") from exc
    count = ref_sample_count*ref_channels
    if not count<=len(values)<=count+2048*ref_channels or not all(math.isfinite(v) for v in values):
        raise ContractError("audio", "actual final decoded sample count/nonfinite output differs")
    compare_len = min(len(values), len(ref_samples))
    error = math.fsum((values[i]-ref_samples[i])**2 for i in range(compare_len))
    energy = math.fsum(ref_samples[i]*ref_samples[i] for i in range(compare_len))
    if (energy and math.sqrt(error/energy)>0.1) or (not energy and max((abs(v) for v in values), default=0.0)>0.0001):
        raise ContractError("audio", "actual final waveform/gain/sample offset differs from real native mix, not just meters")
