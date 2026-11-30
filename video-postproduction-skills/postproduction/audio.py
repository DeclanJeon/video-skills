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
    duration: float | None = None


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


def _probe_streams(path: Path, failure: str) -> AudioDocument:
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_streams", "-of", "json", str(path)],
            capture_output=True, check=True, timeout=60,
        )
        return AudioDocument.model_validate_json(probe.stdout)
    except (OSError, ValidationError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ContractError("audio", failure) from exc


def native_audio_bound(metadata: AudioDocument, rate: int) -> tuple[str, ...]:
    """ffmpeg args ending native audio where the container declares it ends (trim only, never pad).

    Codecs such as AAC pad the last frame past the declared audio duration; that padding is not
    native content and would overrun the exact picture/mix range. Extraction and verification share
    this bound so an extracted stem always matches its source_video decode.
    """
    declared = next((s.duration for s in metadata.streams if s.codec_type == "audio"), None)
    if declared is None or declared <= 0:
        return ()
    return ("-af", f"aresample={rate},atrim=end_sample={round(declared * rate)}")


def decode_to_48k_wav(source: Path, dest: Path, *, audio_filter: tuple[str, ...] = ()) -> AudioFacts:
    """Decode local audio (MP3/WAV/FLAC/.ogg/AIFF, dropping mjpeg/video streams) to 48kHz stereo WAV."""
    if not source.is_file():
        raise ContractError("audio", "audio source file is missing")
    metadata = _probe_streams(source, "audio source ffprobe failed")
    if not any(s.codec_type == "audio" for s in metadata.streams):
        raise ContractError("audio", "source contains no audio stream")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        _ = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-xerror", "-y", "-protocol_whitelist", "file,pipe",
                "-i", str(source), "-map", "0:a:0", "-vn", "-ar", "48000", "-ac", "2",
                *audio_filter,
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
    metadata = _probe_streams(source_video, "native video ffprobe failed")
    if not any(s.codec_type == "video" for s in metadata.streams) or not any(
        s.codec_type == "audio" for s in metadata.streams
    ):
        raise ContractError("audio", "native video must contain both video and audio streams")
    return decode_to_48k_wav(source_video, dest, audio_filter=native_audio_bound(metadata, 48000))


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
                        *native_audio_bound(_probe_streams(video_path, "native video ffprobe failed"), actual.sample_rate)),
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
