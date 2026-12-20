"""Independent concrete audio full decode/sample/layout/level measurement, not listening or source authenticity."""
from array import array
from dataclasses import dataclass
import math
from pathlib import Path
import subprocess
import sys

from pydantic import ValidationError

from postproduction.audio_models import StemAsset
from postproduction.common import Pin
from postproduction.errors import ContractError
from postproduction.files import verified_file
from postproduction.probe_models import Projection


class AudioStream(Projection):
    codec_type: str
    sample_rate: int = 0
    channels: int = 0
    nb_frames: str = ""
    r_frame_rate: str = ""
    avg_frame_rate: str = ""
    duration: str = ""


class AudioDocument(Projection):
    streams: tuple[AudioStream, ...]


@dataclass(frozen=True, slots=True)
class AudioFacts:
    sample_rate: int
    channels: int
    sample_count: int
    sample_peak: float
    rms: float
    samples: tuple[float, ...]


def _decode_pcm_f32(path: Path, *, extra_args: tuple[str, ...] = ()) -> tuple[float, ...]:
    try:
        decoded = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
                "-i", str(path), *extra_args, "-f", "f32le", "-acodec", "pcm_f32le", "-",
            ],
            capture_output=True, check=True, timeout=60,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", "audio probe/full decode failed") from exc
    if len(decoded.stdout) % 4:
        raise ContractError("audio", "invalid decoded audio layout/rate")
    values: array[float] = array("f")
    values.frombytes(decoded.stdout)
    if sys.byteorder != "little":
        values.byteswap()
    samples = tuple(values)
    if not samples or not all(math.isfinite(v) for v in samples):
        raise ContractError("audio", "empty/nonfinite/incomplete decoded audio")
    return samples


def _probe_audio_file(path: Path) -> AudioFacts:
    with path.open("rb") as stream:
        magic = stream.read(12)
    if not ((magic[:4] in {b"RIFF", b"RF64"} and magic[8:12] == b"WAVE") or magic[:4] == b"fLaC"):
        raise ContractError("audio", "concrete WAV/FLAC source required; no playlist or invented mux stems")
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_streams", "-of", "json", str(path)],
            capture_output=True, check=True, timeout=60,
        )
        metadata = AudioDocument.model_validate_json(probe.stdout)
    except (OSError, ValidationError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", "audio probe/full decode failed") from exc
    if len(metadata.streams) != 1 or metadata.streams[0].codec_type != "audio":
        raise ContractError("audio", "exactly one actual audio stream required")
    stream = metadata.streams[0]
    samples = _decode_pcm_f32(path)
    if stream.channels < 1 or stream.sample_rate < 1 or len(samples) % stream.channels:
        raise ContractError("audio", "invalid decoded audio layout/rate")
    return AudioFacts(
        stream.sample_rate,
        stream.channels,
        len(samples) // stream.channels,
        max(abs(v) for v in samples),
        math.sqrt(math.fsum(v * v for v in samples) / len(samples)),
        samples,
    )


def probe_audio(root: Path, pin: Pin) -> AudioFacts:
    """Read existing local WAV/FLAC only; verify exact bytes before and after full float decode."""
    path = verified_file(root, pin)
    facts = _probe_audio_file(path)
    _ = verified_file(root, pin)
    return facts


def _parse_rate(raw: str) -> float | None:
    if "/" not in raw:
        return None
    try:
        num, den = (int(x) for x in raw.split("/", 1))
    except ValueError:
        return None
    return (num / den) if num > 0 and den > 0 else None


def picture_sample_count(metadata: AudioDocument, rate: int = 48000) -> int | None:
    """Exact audio samples covering the video stream.

    Uses exact integer `nb_frames * rate / r_frame_rate` for CFR streams; falls back to
    `round(video.duration * rate)` for VFR containers (where `avg_frame_rate` diverges from
    `r_frame_rate`, e.g., Dreamina/CapCut MP4s) or when `nb_frames` is absent.
    """
    video = next((s for s in metadata.streams if s.codec_type == "video"), None)
    if video is None:
        return None
    r_fps = _parse_rate(video.r_frame_rate)
    avg_fps = _parse_rate(video.avg_frame_rate)
    is_vfr = r_fps is not None and avg_fps is not None and abs(r_fps - avg_fps) / max(r_fps, avg_fps) > 0.02
    if is_vfr or not video.nb_frames.isdigit() or r_fps is None:
        try:
            dur = float(video.duration)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(dur) or dur <= 0:
            return None
        return round(dur * rate)
    num, den = (int(x) for x in video.r_frame_rate.split("/", 1))
    total = int(video.nb_frames) * rate * den
    if total % num:
        raise ContractError("audio", "picture length is not a whole number of audio samples")
    return total // num


def picture_audio_args(samples: int | None) -> tuple[str, ...]:
    """Trim encoder padding and pad short tails so native audio spans exactly the picture."""
    if samples is None:
        return ()
    return ("-af", f"apad=whole_len={samples},atrim=end_sample={samples}")


def native_seam_crossfade_filter(
    clip_count: int,
    duration_s: float = 0.05,
    *,
    sample_rate: int | None = None,
    stereo: bool = False,
) -> str:
    """Build an ffmpeg triangular acrossfade chain to remove hard clicks at multi-GEN native seams.

    When sample_rate or stereo is specified, prepends per-input aresample/aformat normalization so
    mixed 32kHz (Seedance 2.6 Flash), 44.1kHz, and 48kHz clips concatenate cleanly.
    """
    if clip_count < 2:
        raise ContractError("audio", "native_seam_crossfade_filter requires at least 2 clips")
    if not (0.01 <= duration_s <= 0.25):
        raise ContractError("audio", "seam crossfade duration must be within 0.01..0.25 seconds")
    parts: list[str] = []
    if sample_rate is not None or stereo:
        filters: list[str] = []
        if sample_rate is not None:
            filters.append(f"aresample={sample_rate}:async=1")
        if stereo:
            filters.append("aformat=channel_layouts=stereo")
        chain = ",".join(filters)
        for idx in range(clip_count):
            parts.append(f"[{idx}:a]{chain}[ar{idx}]")
        prev = "[ar0]"
        for idx in range(1, clip_count):
            out = "[a]" if idx == clip_count - 1 else f"[a{idx}]"
            parts.append(f"{prev}[ar{idx}]acrossfade=d={duration_s:g}:c1=tri:c2=tri{out}")
            prev = out
        return ";".join(parts)
    prev = "[0:a]"
    for idx in range(1, clip_count):
        out = "[a]" if idx == clip_count - 1 else f"[a{idx}]"
        parts.append(f"{prev}[{idx}:a]acrossfade=d={duration_s:g}:c1=tri:c2=tri{out}")
        prev = out
    return ";".join(parts)


def decode_to_48k_wav(source: Path, dest: Path, *, extra_args: tuple[str, ...] = ()) -> AudioFacts:
    """Decode local audio (MP3/WAV/FLAC/.ogg/AIFF, dropping mjpeg/video streams) to 48kHz stereo WAV."""
    if not source.is_file():
        raise ContractError("audio", "audio source file is missing")
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_streams", "-of", "json", str(source)],
            capture_output=True, check=True, timeout=60,
        )
        metadata = AudioDocument.model_validate_json(probe.stdout)
    except (OSError, ValidationError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", "audio source ffprobe failed") from exc
    if not any(s.codec_type == "audio" for s in metadata.streams):
        raise ContractError("audio", "source contains no audio stream")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        _ = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-xerror", "-y", "-protocol_whitelist", "file,pipe",
                "-i", str(source), "-map", "0:a:0", "-vn", "-ar", "48000", "-ac", "2", *extra_args,
                "-c:a", "pcm_s24le", str(dest),
            ],
            capture_output=True, check=True, timeout=60,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", "ffmpeg 48kHz stereo decode failed") from exc
    return _probe_audio_file(dest)


def extract_native_audio(source_video: Path, dest: Path) -> AudioFacts:
    """Extract first audio stream from native video container into 48kHz stereo WAV."""
    if not source_video.is_file():
        raise ContractError("audio", "native source video is missing")
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_streams", "-of", "json", str(source_video)],
            capture_output=True, check=True, timeout=60,
        )
        metadata = AudioDocument.model_validate_json(probe.stdout)
    except (OSError, ValidationError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", "native video ffprobe failed") from exc
    if not any(s.codec_type == "video" for s in metadata.streams) or not any(
        s.codec_type == "audio" for s in metadata.streams
    ):
        raise ContractError("audio", "native video must contain both video and audio streams")
    return decode_to_48k_wav(source_video, dest, extra_args=picture_audio_args(picture_sample_count(metadata)))


def _picture_samples(video: Path, rate: int) -> int | None:
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_streams", "-of", "json", str(video)],
            capture_output=True, check=True, timeout=60,
        )
        return picture_sample_count(AudioDocument.model_validate_json(probe.stdout), rate)
    except (OSError, ValidationError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", "native video ffprobe failed") from exc


def verify_stem(root: Path, stem: StemAsset) -> AudioFacts:
    """Validate physical provenance/declared layout; supplied declarations are not legal issuer certification."""
    _ = verified_file(root, stem.independence_evidence)
    if stem.origin == "extracted_from_native":
        if stem.source_video is None:
            raise ContractError("stem", "extracted_from_native stem requires source_video pin")
        video_path = verified_file(root, stem.source_video)
        actual = probe_audio(root, stem.asset)
        if (actual.sample_rate, actual.channels, actual.sample_count) != (
            stem.sample_rate, stem.channels, stem.sample_count
        ):
            raise ContractError("stem", "declared stem inventory differs from actual decoded samples/channels/rate")
        video_samples = _decode_pcm_f32(
            video_path,
            extra_args=("-map", "0:a:0", "-vn", "-ar", str(actual.sample_rate), "-ac", str(actual.channels),
                        *picture_audio_args(_picture_samples(video_path, actual.sample_rate))),
        )
        if len(video_samples) != len(actual.samples) or max(
            abs(a - b) for a, b in zip(video_samples, actual.samples)
        ) > 0.001:
            raise ContractError("stem", "extracted_from_native stem waveform diverges from source_video audio")
        return actual
    if stem.origin == "derived_from_cue":
        if stem.source_stem_pin is None:
            raise ContractError("stem", "derived_from_cue stem requires source_stem_pin")
        _ = probe_audio(root, stem.source_stem_pin)
    elif stem.origin != "provided_separate" and stem.role != "MIX":
        raise ContractError("stem", "derived stereo/mux mix cannot become fabricated DX/MX/FX component stems")
    actual = probe_audio(root, stem.asset)
    if (actual.sample_rate, actual.channels, actual.sample_count) != (
        stem.sample_rate, stem.channels, stem.sample_count
    ):
        raise ContractError("stem", "declared stem inventory differs from actual decoded samples/channels/rate")
    return actual
