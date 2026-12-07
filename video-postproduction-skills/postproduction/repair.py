"""Local take repair: replace one defect word's window instead of discarding the take.

Discarding a take because one word is wrong costs a full regeneration. This module keeps the
accepted take, replaces only the measured word window with a supplied patch, and reports the
checks it can prove. ASR difference, F0 continuity and lip sync are *not* measured here; they
stay unverified until a real listener or recognizer runs, and are named as such in the verdict.
"""
from array import array
import json
from math import log10, sqrt
from pathlib import Path
import struct
import subprocess
import wave
from typing import TypedDict, cast

from postproduction.common import Frozen
from postproduction.errors import ContractError

PAD_S = 0.08
NEIGHBOURS = 1
MIN_TAIL_LOCK = 1
LEVEL_TOLERANCE_DB = 1.5
DURATION_TOLERANCE_S = 0.02
OPTIONS = ('reuse_take', 'tts_same_speaker', 'regenerate_segment')
UNVERIFIED = ('asr_diff', 'f0_delta', 'lip_sync')


class AlignmentWord(TypedDict):
    word: str
    start_s: float
    end_s: float


def _alignment_words(alignment: list[dict[str, object]]) -> list[AlignmentWord]:
    words: list[AlignmentWord] = []
    for entry in alignment:
        word = entry.get('word')
        if not isinstance(word, str) or not word:
            continue
        start = entry.get('start_s')
        end = entry.get('end_s')
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)):
            raise ContractError('repair', 'invalid word timings: start_s/end_s must be numbers')
        words.append({'word': word, 'start_s': float(start), 'end_s': float(end)})
    return words


class RepairWindow(Frozen):
    start_s: float
    end_s: float


class RepairPlan(Frozen):
    defect_word: str
    window: RepairWindow
    locked_before: tuple[str, ...]
    locked_after: tuple[str, ...]
    options: tuple[str, ...]


class RepairMetric(Frozen):
    name: str
    value: float
    limit: float
    passed: bool


class RepairQa(Frozen):
    verdict: str
    metrics: tuple[RepairMetric, ...]
    reasons: tuple[str, ...]
    unverified: tuple[str, ...]


def plan_repair(alignment: list[dict[str, object]], defect_word: str, pad_s: float = PAD_S,
                neighbours: int = NEIGHBOURS) -> RepairPlan:
    """Locate the defect word and lock its neighbours so nothing else may change."""
    words = _alignment_words(alignment)
    matches = [index for index, entry in enumerate(words) if entry['word'] == defect_word]
    if not matches:
        raise ContractError('repair', f'defect word {defect_word!r} is not in the alignment')
    if len(matches) > 1:
        raise ContractError('repair', f'defect word {defect_word!r} is ambiguous; pass a unique word')
    index = matches[0]
    before = words[max(0, index - neighbours):index]
    after = words[index + 1:index + 1 + neighbours]
    if len(before) < min(neighbours, MIN_TAIL_LOCK) or len(after) < min(neighbours, MIN_TAIL_LOCK):
        raise ContractError('repair', 'defect word touches the utterance edge; no neighbour to lock')
    try:
        start = float(words[index]['start_s'])
        end = float(words[index]['end_s'])
    except (KeyError, TypeError, ValueError) as error:
        raise ContractError('repair', f'invalid word timings: {error}') from error
    if end <= start:
        raise ContractError('repair', 'defect word has an empty time range')
    return RepairPlan(
        defect_word=defect_word,
        window=RepairWindow(start_s=round(start - pad_s, 4), end_s=round(end + pad_s, 4)),
        locked_before=tuple(entry['word'] for entry in before),
        locked_after=tuple(entry['word'] for entry in after),
        options=OPTIONS,
    )


def splice_audio(main: Path, patch: Path, window: RepairWindow, out: Path,
                 crossfade_ms: int = 20) -> Path:
    """Replace exactly the window of ``main`` with ``patch``, resized to the same frame count."""
    main_paths, layout = _read_wav(main)
    patch_paths, patch_layout = _read_wav(patch)
    if layout != patch_layout:
        raise ContractError('repair', f'patch layout {patch_layout} differs from take {layout}')
    rate, channels = layout
    first = int(round(window.start_s * rate))
    last = int(round(window.end_s * rate))
    if not 0 <= first < last <= len(main_paths):
        raise ContractError('repair', 'repair window is outside the take')
    target = last - first
    fitted = patch_paths[:target] + [0] * max(0, target - len(patch_paths))
    fade = max(0, min(int(round(crossfade_ms / 1000 * rate)), target // 2))
    merged = list(main_paths)
    for offset in range(target):
        weight = 1.0
        if fade and offset < fade:
            weight = offset / fade
        elif fade and offset >= target - fade:
            weight = (target - offset - 1) / fade
        mixed = round(fitted[offset] * weight + main_paths[first + offset] * (1 - weight))
        merged[first + offset] = max(-32768, min(32767, mixed))
    values = array('h', merged)
    if struct.pack('=i', 1) != struct.pack('<i', 1):
        values.byteswap()
    with wave.open(str(out), 'wb') as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(values.tobytes())
    return out


def splice_media(main: Path, patch: Path, window: RepairWindow, out: Path,
                 crossfade_ms: int = 20) -> Path:
    """Keep the picture bit-identical and swap only the audio of the repaired window."""
    work = out.parent
    stem = work / f'.{out.stem}-repair'
    source_wav = work / f'{stem.name}-take.wav'
    patched_wav = work / f'{stem.name}-patched.wav'
    _ = _run(['ffmpeg', '-v', 'error', '-xerror', '-y', '-i', str(main), '-vn', '-acodec', 'pcm_s16le',
          str(source_wav)])
    rate, channels = _read_wav(source_wav)[1]
    matched = work / f'{stem.name}-patch.wav'
    _ = _run(['ffmpeg', '-v', 'error', '-xerror', '-y', '-i', str(patch), '-ar', str(rate), '-ac',
          str(channels), '-acodec', 'pcm_s16le', str(matched)])
    _ = splice_audio(source_wav, matched, window, patched_wav, crossfade_ms)
    _ = _run(['ffmpeg', '-v', 'error', '-xerror', '-y', '-i', str(main), '-i', str(patched_wav),
          '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-shortest', str(out)])
    for temporary in (source_wav, patched_wav, matched):
        temporary.unlink(missing_ok=True)
    return out


def measure_audio(path: Path) -> dict[str, float]:
    """Duration and level of a take, measured rather than assumed."""
    duration = _duration(path)
    return {'duration_s': duration, 'rms_dbfs': _rms_dbfs(path)}


def qa_repair(before: Path, after: Path, window: RepairWindow, crossfade_ms: int = 20) -> RepairQa:
    """Prove what changed: nothing outside the window, same length, comparable level."""
    source, layout = _read_wav(before)
    repaired, after_layout = _read_wav(after)
    if layout != after_layout:
        raise ContractError('repair', 'repaired take changed sample rate or channel count')
    rate = layout[0]
    fade = int(round(crossfade_ms / 1000 * rate))
    first = max(0, int(round(window.start_s * rate)) - fade)
    last = min(len(source), int(round(window.end_s * rate)) + fade)
    outside_unchanged = source[:first] == repaired[:first] and source[last:] == repaired[last:]
    duration_delta = abs(len(repaired) - len(source)) / rate
    level_delta = abs(_paths_dbfs(source) - _paths_dbfs(repaired))
    metrics = (
        RepairMetric(name='outside_window_unchanged', value=float(outside_unchanged),
                     limit=1.0, passed=outside_unchanged),
        RepairMetric(name='duration_delta_s', value=duration_delta,
                     limit=DURATION_TOLERANCE_S, passed=duration_delta <= DURATION_TOLERANCE_S),
        RepairMetric(name='level_delta_db', value=abs(level_delta),
                     limit=LEVEL_TOLERANCE_DB, passed=abs(level_delta) <= LEVEL_TOLERANCE_DB),
    )
    reasons = tuple(metric.name for metric in metrics if not metric.passed)
    return RepairQa(verdict='PASS' if not reasons else 'FAIL', metrics=metrics, reasons=reasons,
                    unverified=UNVERIFIED)


def _read_wav(path: Path) -> tuple[list[int], tuple[int, int]]:
    try:
        with wave.open(str(path), 'rb') as handle:
            if handle.getsampwidth() != 2:
                raise ContractError('repair', 'only 16-bit PCM takes can be spliced locally')
            frames = handle.readframes(handle.getnframes())
            layout = (handle.getframerate(), handle.getnchannels())
    except wave.Error as error:
        raise ContractError('repair', f'{path.name} is not a readable PCM wav: {error}') from error
    return list(array('h', frames)), layout


def _paths_dbfs(samples: list[int]) -> float:
    if not samples:
        return -120.0
    energy = sum(value * value for value in samples) / len(samples)
    return round(20 * log10(sqrt(energy) / 32768) if energy else -120.0, 3)


def _rms_dbfs(path: Path) -> float:
    try:
        samples, _ = _read_wav(path)
    except ContractError:
        output = _run(['ffmpeg', '-v', 'error', '-i', str(path), '-af', 'astats=metadata=1:reset=0',
                       '-f', 'null', '-'])
        for line in output.splitlines():
            if 'RMS level dB' in line:
                return float(line.rsplit(':', 1)[1].strip())
        raise ContractError('repair', 'RMS level could not be measured')
    return _paths_dbfs(samples)


def _duration(path: Path) -> float:
    output = _run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                   '-of', 'json', str(path)])
    parsed = cast(object, json.loads(output))
    if not isinstance(parsed, dict):
        raise ContractError('repair', 'ffprobe duration output is not an object')
    parsed_map = cast(dict[str, object], parsed)
    format_info = cast(object, parsed_map.get('format'))
    if not isinstance(format_info, dict):
        raise ContractError('repair', 'ffprobe format object is missing')
    format_map = cast(dict[str, object], format_info)
    duration = format_map.get('duration')
    if not isinstance(duration, (str, int, float)):
        raise ContractError('repair', 'ffprobe duration is missing')
    return round(float(duration), 4)


def _run(argv: list[str]) -> str:
    try:
        return subprocess.run(argv, check=True, capture_output=True, text=True).stdout
    except FileNotFoundError as error:
        raise ContractError('repair', f'{argv[0]} is not installed') from error
    except subprocess.CalledProcessError as error:
        stderr = cast(str | None, error.stderr) or cast(str | None, error.output) or ''
        raise ContractError('repair', f'{argv[0]} failed: {stderr.strip()[:400]}') from error
