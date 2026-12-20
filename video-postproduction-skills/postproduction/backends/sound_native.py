"""SoundCraft's own command/inspection/sample semantics, not FilmCraft JSONL or AAF."""
import json
from pathlib import Path
from typing import Final

from pydantic import ValidationError

from postproduction.backends.process import IsolatedProcess, SandboxScope
from postproduction.backends.sound_models import (
    AudioImports, NativeAudioImport, SoundPlan, SoundSummary, effective_cue_length,
)
from postproduction.common import ClockRate
from postproduction.errors import ContractError
from postproduction.probe_models import Projection

REQUIRED: Final = ("session.new","setup.session","file.import_video","file.import_audio","mix.volume","file.bounce_mix")

SUPPORTED_FPS: Final[dict[tuple[int, int], str]] = {
    (24000, 1001): "23.976",
    (24, 1): "24",
    (25, 1): "25",
    (30000, 1001): "29.97",
    (30, 1): "30",
    (50, 1): "50",
    (60, 1): "60",
}


def format_frame_rate(fps: ClockRate) -> str:
    """Return canonical SoundCraft frame_rate string for supported picture rates."""
    key = (fps.num, fps.den)
    if key not in SUPPORTED_FPS:
        raise ContractError("format", f"unsupported SoundCraft frame_rate: {fps.num}/{fps.den}")
    return SUPPORTED_FPS[key]


def bus_groups(plan: SoundPlan, actual: tuple[NativeAudioImport, ...]) -> dict[str, tuple[int, ...]]:
    """Group imported native track IDs by logical mix bus (DX/MX/FX/AMB)."""
    grouped: dict[str, list[int]] = {}
    for cue, item in zip(plan.recipe.cues, actual):
        grouped.setdefault(cue.bus, []).append(item.track)
    return {bus: tuple(tracks) for bus, tracks in sorted(grouped.items())}


def runner(plan: SoundPlan, root: Path) -> IsolatedProcess:
    reads = (root/plan.recipe.picture.path,*(root/s.asset.path for s in plan.stems))
    return IsolatedProcess(SandboxScope(plan.workspace,plan.owner,reads,memory_bytes=8589934592))


def import_argv(plan: SoundPlan, root: Path) -> tuple[str, ...]:
    """Numeric at fields are observed sample positions; new tracks come from actual imports."""
    commands = [
        ("session.new",{"name":"Owned sound mix","sample_rate":plan.recipe.sample_rate,"bit_depth":24,"template":"blank"}),
        ("setup.session",{"frame_rate":format_frame_rate(plan.recipe.picture_fps)}),
        ("file.import_video",{"path":str(root/plan.recipe.picture.path),"at":0}),
    ]
    for cue in plan.recipe.cues:
        stem = next(s for s in plan.stems if s.id == cue.stem_id)
        uses_trim_or_loop = cue.source_in_sample > 0 or cue.length_samples is not None or cue.loop
        import_at = 0 if uses_trim_or_loop else cue.at_sample
        commands.append(("file.import_audio", {"path": str(root / stem.asset.path), "at": import_at}))
    argv = [plan.capability.binary_path,"run"]
    for name,params in commands:
        argv.extend(("--cmd",name+"="+json.dumps(params)))
    argv.extend(("--save",str(plan.workspace/"imported.scraft"),"--inspect","--compact"))
    return tuple(argv)


def summary(data: bytes) -> SoundSummary:
    """--compact --inspect final line is actual session JSON; command results have ID prefixes."""
    try:
        lines = data.decode().splitlines()
        return SoundSummary.model_validate_json(lines[-1])
    except (ValidationError,IndexError,UnicodeError) as exc:
        raise ContractError("readback", "SoundCraft compact session inspection is missing/malformed") from exc


def imports(data: bytes) -> tuple[NativeAudioImport, ...]:
    """Use actual per-command resource returns rather than track5/8 or clip6/9 assumptions."""
    result: list[NativeAudioImport] = []
    for line in data.decode().splitlines():
        if line.startswith("file.import_audio: "):
            actual = AudioImports.model_validate_json(line.removeprefix("file.import_audio: "))
            if len(actual.imported) != 1:
                raise ContractError("readback", "expected exactly one actual source/track/clip per cue import")
            result.append(actual.imported[0])
    return tuple(result)


class NativeVideoAudioRef(Projection):
    track: int


class NativeVideoImportLine(Projection):
    audio: NativeVideoAudioRef | None = None


def video_audio_track(data: bytes) -> int | None:
    """Return auto-imported audio track ID if native picture video carried an audio track."""
    for line in data.decode().splitlines():
        if line.startswith("file.import_video: "):
            try:
                parsed = NativeVideoImportLine.model_validate_json(line.removeprefix("file.import_video: "))
                return parsed.audio.track if parsed.audio is not None else None
            except ValidationError as exc:
                raise ContractError("readback", "malformed SoundCraft import_video output") from exc
    return None


def mix_argv(
    plan: SoundPlan,
    actual: tuple[NativeAudioImport, ...],
    *,
    video_audio_track_id: int | None = None,
) -> tuple[str, ...]:
    if len(actual) != len(plan.recipe.cues):
        raise ContractError("readback", "actual imported audio inventory does not match cues")
    argv = [plan.capability.binary_path, "run", "--in", str(plan.workspace / "imported.scraft")]
    if video_audio_track_id is not None:
        argv.extend(("--cmd", "track.delete=" + json.dumps({"tracks": [video_audio_track_id]})))
    for cue, item in zip(plan.recipe.cues, actual):
        stem = next(s for s in plan.stems if s.id == cue.stem_id)
        effective_len = effective_cue_length(cue, stem)
        unit_len = min(effective_len, stem.sample_count - cue.source_in_sample)
        uses_trim_or_loop = cue.source_in_sample > 0 or cue.length_samples is not None or cue.loop
        if cue.source_in_sample > 0 or unit_len != stem.sample_count:
            argv.extend((
                "--cmd",
                "edit.trim_clip=" + json.dumps({
                    "clip": item.clip,
                    "start": cue.source_in_sample,
                    "end": cue.source_in_sample + unit_len,
                }),
            ))
        if uses_trim_or_loop and cue.at_sample != cue.source_in_sample:
            argv.extend((
                "--cmd",
                "edit.move_clips=" + json.dumps({"clips": [item.clip], "to": cue.at_sample}),
            ))
        if cue.loop and effective_len > unit_len:
            argv.extend((
                "--cmd",
                "clip.loop=" + json.dumps({"clips": [item.clip], "length": effective_len}),
            ))
        cue_end = cue.at_sample + effective_len
        if cue.fade_in_samples > 0:
            argv.extend((
                "--cmd",
                "edit.fades_create=" + json.dumps({
                    "tracks": [item.track],
                    "start": cue.at_sample,
                    "end": cue.at_sample + cue.fade_in_samples,
                    "shape": "linear",
                }),
            ))
        if cue.fade_out_samples > 0:
            argv.extend((
                "--cmd",
                "edit.fades_create=" + json.dumps({
                    "tracks": [item.track],
                    "start": cue_end - cue.fade_out_samples,
                    "end": cue_end,
                    "shape": "linear",
                }),
            ))
        argv.extend(("--cmd", "mix.volume=" + json.dumps({"tracks": [item.track], "db": cue.gain_db})))
        for kf in cue.gain_envelope:
            argv.extend((
                "--cmd",
                "automation.set_point=" + json.dumps({
                    "track": item.track,
                    "param": "volume",
                    "at": kf.at_sample,
                    "value": kf.gain_db,
                }),
            ))
    params = {
        "path": str(plan.workspace / "mix.wav"),
        "format": "wav",
        "bit_depth": "32f",
        "start": 0,
        "end": plan.recipe.sample_count,
        "normalize": False,
        "dither": False,
    }
    argv.extend((
        "--cmd",
        "file.bounce_mix=" + json.dumps(params),
        "--save",
        str(plan.workspace / "mixed.scraft"),
        "--inspect",
        "--compact",
    ))
    return tuple(argv)
