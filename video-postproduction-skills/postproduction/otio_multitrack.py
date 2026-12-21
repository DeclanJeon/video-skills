"""Multi-track OpenTimelineIO & pure-Python CMX 3600 EDL interchange (DES-85).

Supports video tracks (V1/V2), audio stem tracks (DX/FX/AMB/MX), dissolves/transitions, and
timeline markers. `export_edl` runs with zero external dependencies and verifies event count;
`export_otio_multitrack` delegates to `scripts/otio_bridge.py` under an OpenTimelineIO Python.
"""
import os
from pathlib import Path
import re
from typing import Annotated, Literal, Self
import xml.etree.ElementTree as ET

from pydantic import Field, model_validator

from postproduction.common import Frozen, Nonempty
from postproduction.errors import ContractError
from postproduction.finish_ops import (
    DEFAULT_OTIO_PYTHON,
    OpResult,
    _BRIDGE,  # pyright: ignore[reportPrivateUsage]
    _require_file,  # pyright: ignore[reportPrivateUsage]
    _result,  # pyright: ignore[reportPrivateUsage]
    _run,  # pyright: ignore[reportPrivateUsage]
)

TrackRole = Literal["V1", "V2", "DX", "VO", "FX", "AMB", "MX"]


class NleClip(Frozen):
    name: Nonempty
    media: Nonempty
    media_frames: Annotated[int, Field(strict=True, gt=0)]
    start_frame: Annotated[int, Field(strict=True, ge=0)]
    frames: Annotated[int, Field(strict=True, gt=0)]
    record_in_frame: Annotated[int, Field(strict=True, ge=0)] | None = None

    @model_validator(mode="after")
    def inside_media(self) -> Self:
        if self.start_frame + self.frames > self.media_frames:
            raise ValueError("clip extends past its media duration")
        return self


class NleTransition(Frozen):
    after_clip_index: Annotated[int, Field(strict=True, ge=0)]
    name: Literal["SMPTE_Dissolve", "Dip_To_Black"] = "SMPTE_Dissolve"
    in_offset_frames: Annotated[int, Field(strict=True, ge=0)] = 4
    out_offset_frames: Annotated[int, Field(strict=True, ge=0)] = 4


class NleMarker(Frozen):
    name: Nonempty
    frame: Annotated[int, Field(strict=True, ge=0)]
    color: Literal["RED", "GREEN", "BLUE", "CYAN", "YELLOW", "WHITE"] = "CYAN"
    comment: str = ""


class NleTrack(Frozen):
    name: TrackRole
    kind: Literal["video", "audio"]
    clips: tuple[NleClip, ...] = ()
    transitions: tuple[NleTransition, ...] = ()


class MultiTrackSpec(Frozen):
    name: Nonempty
    fps: Annotated[int, Field(strict=True, gt=0)]
    tracks: Annotated[tuple[NleTrack, ...], Field(min_length=1)]
    markers: tuple[NleMarker, ...] = ()


def frames_to_smpte(frame: int, fps: int) -> str:
    """Convert non-drop frame index into `HH:MM:SS:FF` SMPTE timecode."""
    total_s, ff = divmod(max(0, frame), fps)
    total_m, ss = divmod(total_s, 60)
    hh, mm = divmod(total_m, 60)
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"


def parse_edl_events(edl_path: Path) -> list[dict[str, str]]:
    """Parse CMX 3600 edit event lines back from an exported `.edl` file."""
    pat = re.compile(r"^(\d{3})\s+(\S+)\s+(V|AA)\s+(C|D)(?:\s+(\d+))?\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)$")
    events: list[dict[str, str]] = []
    for line in edl_path.read_text(encoding="utf-8").splitlines():
        m = pat.match(line.strip())
        if m is not None:
            events.append({
                "event": m.group(1),
                "reel": m.group(2),
                "track": m.group(3),
                "edit": m.group(4),
                "src_in": m.group(6),
                "src_out": m.group(7),
                "rec_in": m.group(8),
                "rec_out": m.group(9),
            })
    return events


def export_edl(spec_path: Path, dst: Path) -> OpResult:
    """Write a CMX 3600 `.edl` from a `MultiTrackSpec` JSON and verify parsed event count."""
    _require_file(spec_path)
    try:
        spec = MultiTrackSpec.model_validate_json(spec_path.read_bytes())
    except ValueError as exc:
        raise ContractError("cutlist", f"invalid multitrack spec: {exc}") from exc
    if dst.suffix.lower() != ".edl":
        raise ContractError("format", "export_edl output must end with .edl")

    lines: list[str] = [f"TITLE: {spec.name}", "FCM: NON-DROP FRAME", ""]
    ev_num = 1
    for track in spec.tracks:
        tr_code = "V" if track.kind == "video" else "AA"
        trans_by_idx = {t.after_clip_index: t for t in track.transitions}
        rec_cursor = 0
        for idx, clip in enumerate(track.clips):
            rec_in = clip.record_in_frame if clip.record_in_frame is not None else rec_cursor
            rec_out = rec_in + clip.frames
            src_in = clip.start_frame
            src_out = src_in + clip.frames
            reel = re.sub(r"[^A-Za-z0-9]", "", clip.name).upper()[:8] or f"CLIP{ev_num:03d}"
            tr = trans_by_idx.get(idx - 1) if idx > 0 else None
            if tr is not None:
                dur = tr.in_offset_frames + tr.out_offset_frames
                lines.append(
                    f"{ev_num:03d}  {reel:<8} {tr_code:<2}    D    {dur:03d} "
                    + f"{frames_to_smpte(src_in, spec.fps)} {frames_to_smpte(src_out, spec.fps)} "
                    + f"{frames_to_smpte(rec_in, spec.fps)} {frames_to_smpte(rec_out, spec.fps)}"
                )
            else:
                lines.append(
                    f"{ev_num:03d}  {reel:<8} {tr_code:<2}    C        "
                    + f"{frames_to_smpte(src_in, spec.fps)} {frames_to_smpte(src_out, spec.fps)} "
                    + f"{frames_to_smpte(rec_in, spec.fps)} {frames_to_smpte(rec_out, spec.fps)}"
                )
            lines.append(f"* FROM CLIP NAME: {clip.name} [{track.name}] ({clip.media})")
            lines.append("")
            rec_cursor = rec_out
            ev_num += 1

    for marker in spec.markers:
        lines.append(f"* MARKER: {frames_to_smpte(marker.frame, spec.fps)} {marker.color} {marker.name} {marker.comment}".rstrip())

    _ = dst.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    parsed = parse_edl_events(dst)
    expected_events = sum(len(t.clips) for t in spec.tracks)
    if len(parsed) != expected_events:
        raise ContractError("roundtrip", f"EDL parsed {len(parsed)} events, expected {expected_events}")
    return _result("export_edl", spec_path, dst, ["edl-cmx3600", spec_path.name, dst.name], {
        "tracks": float(len(spec.tracks)),
        "events": float(len(parsed)),
        "markers": float(len(spec.markers)),
        "roundtrip_equal": 1.0,
    })


def export_otio_multitrack(spec_path: Path, dst: Path, *, python: Path | None = None) -> OpResult:
    """Export a multi-track `.otio` timeline (video/audio/transitions/markers) and verify roundtrip."""
    _require_file(spec_path)
    try:
        spec = MultiTrackSpec.model_validate_json(spec_path.read_bytes())
    except ValueError as exc:
        raise ContractError("cutlist", f"invalid multitrack spec: {exc}") from exc
    interpreter = python or Path(os.environ.get("POSTPRODUCTION_OTIO_PYTHON", str(DEFAULT_OTIO_PYTHON)))
    if not interpreter.is_file():
        raise ContractError("environment", f"OpenTimelineIO interpreter missing: {interpreter}")
    export_cmd = [str(interpreter), str(_BRIDGE), "export-multi", str(spec_path), str(dst)]
    _ = _run(export_cmd)
    read_out = _run([str(interpreter), str(_BRIDGE), "read-multi", str(dst)]).stdout
    again = MultiTrackSpec.model_validate_json(read_out)
    if len(again.tracks) != len(spec.tracks) or sum(len(t.clips) for t in again.tracks) != sum(len(t.clips) for t in spec.tracks):
        raise ContractError("roundtrip", "re-imported multitrack .otio track/clip counts differ from input")
    for orig_t, re_t in zip(spec.tracks, again.tracks):
        for orig_c, re_c in zip(orig_t.clips, re_t.clips):
            if orig_c.record_in_frame is not None and re_c.record_in_frame != orig_c.record_in_frame:
                raise ContractError(
                    "roundtrip",
                    f"re-imported .otio clip {orig_c.name!r} record_in_frame drifted ({re_c.record_in_frame} != {orig_c.record_in_frame})",
                )
    return _result("export_otio_multitrack", spec_path, dst, export_cmd, {
        "tracks": float(len(spec.tracks)),
        "clips": float(sum(len(t.clips) for t in spec.tracks)),
        "markers": float(len(spec.markers)),
        "roundtrip_equal": 1.0,
    })


def parse_fcpxml_summary(fcpxml_path: Path) -> dict[str, int]:
    """Parse an exported FCPXML v1.10 document and count clips, transitions, and markers."""
    root = ET.fromstring(fcpxml_path.read_text(encoding="utf-8"))
    return {
        "asset_clips": len(root.findall(".//asset-clip")),
        "transitions": len(root.findall(".//transition")),
        "markers": len(root.findall(".//marker")),
        "assets": len(root.findall(".//resources/asset")),
    }


def _rational(frames: int, fps: int) -> str:
    return "0s" if frames == 0 else f"{frames}/{fps}s"


def _fcpxml_role(track_name: TrackRole) -> str:
    return {
        "DX": "dialogue",
        "VO": "dialogue",
        "FX": "effects",
        "AMB": "effects.ambience",
        "MX": "music",
        "V1": "video",
        "V2": "video",
    }[track_name]


def export_fcpxml(
    spec_path: Path,
    dst: Path,
    *,
    width: int = 1920,
    height: int = 1080,
    project_root: Path | None = None,
) -> OpResult:
    """Export a pure-Python FCPXML v1.10 multi-track timeline and verify XML roundtrip counts."""
    _require_file(spec_path)
    try:
        spec = MultiTrackSpec.model_validate_json(spec_path.read_bytes())
    except ValueError as exc:
        raise ContractError("cutlist", f"invalid multitrack spec: {exc}") from exc
    if dst.suffix.lower() != ".fcpxml":
        raise ContractError("format", "export_fcpxml output must end with .fcpxml")

    fcpxml = ET.Element("fcpxml", {"version": "1.10"})
    resources = ET.SubElement(fcpxml, "resources")
    _ = ET.SubElement(resources, "format", {
        "id": "r1",
        "name": f"FFVideoFormat{height}p{spec.fps}",
        "frameDuration": f"1/{spec.fps}s",
        "width": str(width),
        "height": str(height),
        "colorSpace": "1-1-1 (Rec. 709)",
    })

    # Deduplicate assets by (media, kind)
    asset_ids: dict[tuple[str, str], str] = {}
    res_idx = 2
    for track in spec.tracks:
        for clip in track.clips:
            key = (clip.media, track.kind)
            if key in asset_ids:
                continue
            rid = f"r{res_idx}"
            res_idx += 1
            asset_ids[key] = rid
            base_root = project_root if project_root is not None else spec_path.parent
            if "://" in clip.media:
                media_uri = clip.media
            else:
                mp = Path(clip.media)
                media_uri = (mp if mp.is_absolute() else (base_root / mp)).resolve().as_uri()
            if track.kind == "audio":
                asset_attrs = {
                    "id": rid,
                    "name": clip.name,
                    "start": "0s",
                    "duration": _rational(clip.media_frames, spec.fps),
                    "hasVideo": "0",
                    "hasAudio": "1",
                    "audioSources": "1",
                    "audioChannels": "2",
                    "audioRate": "48000",
                }
            else:
                asset_attrs = {
                    "id": rid,
                    "name": clip.name,
                    "start": "0s",
                    "duration": _rational(clip.media_frames, spec.fps),
                    "hasVideo": "1",
                    "hasAudio": "1",
                    "format": "r1",
                }
            asset = ET.SubElement(resources, "asset", asset_attrs)
            _ = ET.SubElement(asset, "media-rep", {"kind": "original-media", "src": media_uri})

    primary_idx = next((i for i, t in enumerate(spec.tracks) if t.kind == "video"), 0)
    primary = spec.tracks[primary_idx]
    total_frames = 0
    rec_cursor = 0
    for c in primary.clips:
        rec_in = c.record_in_frame if c.record_in_frame is not None else rec_cursor
        rec_cursor = max(rec_cursor, rec_in + c.frames)
        total_frames = max(total_frames, rec_cursor)

    library = ET.SubElement(fcpxml, "library")
    event = ET.SubElement(library, "event", {"name": spec.name})
    project = ET.SubElement(event, "project", {"name": spec.name})
    sequence = ET.SubElement(project, "sequence", {
        "format": "r1",
        "duration": _rational(max(1, total_frames), spec.fps),
        "tcStart": "0s",
        "tcFormat": "NDF",
    })
    spine = ET.SubElement(sequence, "spine")

    trans_by_idx = {t.after_clip_index: t for t in primary.transitions}
    primary_nodes: list[tuple[int, int, int, ET.Element]] = []
    p_cursor = 0
    for idx, clip in enumerate(primary.clips):
        rec_in = clip.record_in_frame if clip.record_in_frame is not None else p_cursor
        if rec_in > p_cursor:
            gap_el = ET.SubElement(spine, "gap", {
                "name": "Gap",
                "offset": _rational(p_cursor, spec.fps),
                "start": "0s",
                "duration": _rational(rec_in - p_cursor, spec.fps),
            })
            primary_nodes.append((p_cursor, rec_in, 0, gap_el))
        el = ET.SubElement(spine, "asset-clip", {
            "ref": asset_ids[(clip.media, primary.kind)],
            "name": clip.name,
            "offset": _rational(rec_in, spec.fps),
            "start": _rational(clip.start_frame, spec.fps),
            "duration": _rational(clip.frames, spec.fps),
            "role": _fcpxml_role(primary.name),
        })
        primary_nodes.append((rec_in, rec_in + clip.frames, clip.start_frame, el))
        tr = trans_by_idx.get(idx)
        if tr is not None:
            tr_dur = tr.in_offset_frames + tr.out_offset_frames
            next_rec = (
                primary.clips[idx + 1].record_in_frame
                if idx + 1 < len(primary.clips) and primary.clips[idx + 1].record_in_frame is not None
                else None
            )
            if next_rec is not None and next_rec < rec_in + clip.frames:
                tr_off = max(0, next_rec)
            else:
                tr_off = max(0, rec_in + clip.frames - tr.in_offset_frames)
            _ = ET.SubElement(spine, "transition", {
                "name": tr.name,
                "offset": _rational(tr_off, spec.fps),
                "duration": _rational(tr_dur, spec.fps),
            })
        p_cursor = max(p_cursor, rec_in + clip.frames)

    def _ensure_host(target_frame: int) -> tuple[ET.Element, int]:
        nonlocal p_cursor
        for p_in, p_out, p_src_start, p_el in primary_nodes:
            if p_in <= target_frame < p_out:
                return p_el, p_src_start + (target_frame - p_in)
        gap_start = max(p_cursor, target_frame)
        gap_end = gap_start + max(1, spec.fps)
        gap_el = ET.SubElement(spine, "gap", {
            "name": "Gap",
            "offset": _rational(p_cursor, spec.fps),
            "start": "0s",
            "duration": _rational(gap_end - p_cursor, spec.fps),
        })
        primary_nodes.append((p_cursor, gap_end, 0, gap_el))
        p_cursor = gap_end
        return gap_el, target_frame - (gap_end - max(1, spec.fps) if target_frame >= gap_start else 0)

    # Secondary video/audio lanes attached onto overlapping primary clip/gap using parent-local offsets (FCPXML v1.10)
    video_lane = 1
    audio_lane = -1
    for t_idx, track in enumerate(spec.tracks):
        if t_idx == primary_idx:
            continue
        lane = video_lane if track.kind == "video" else audio_lane
        if track.kind == "video":
            video_lane += 1
        else:
            audio_lane -= 1
        s_cursor = 0
        for clip in track.clips:
            rec_in = clip.record_in_frame if clip.record_in_frame is not None else s_cursor
            host, local_offset = _ensure_host(rec_in)
            _ = ET.SubElement(host, "asset-clip", {
                "ref": asset_ids[(clip.media, track.kind)],
                "name": clip.name,
                "lane": str(lane),
                "offset": _rational(local_offset, spec.fps),
                "start": _rational(clip.start_frame, spec.fps),
                "duration": _rational(clip.frames, spec.fps),
                "role": _fcpxml_role(track.name),
            })
            s_cursor = rec_in + clip.frames

    for marker in spec.markers:
        host, local_start = _ensure_host(marker.frame)
        note_txt = f"[{marker.color}] {marker.comment}".strip() if marker.color else marker.comment
        _ = ET.SubElement(host, "marker", {
            "start": _rational(local_start, spec.fps),
            "duration": _rational(1, spec.fps),
            "value": marker.name,
            "note": note_txt,
        })

    ET.indent(fcpxml, space="  ")
    xml_text = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n' + ET.tostring(fcpxml, encoding="unicode") + "\n"
    _ = dst.write_text(xml_text, encoding="utf-8")

    summary = parse_fcpxml_summary(dst)
    expected_clips = sum(len(t.clips) for t in spec.tracks)
    expected_trans = sum(len(t.transitions) for i, t in enumerate(spec.tracks) if i == primary_idx)
    if (
        summary["asset_clips"] != expected_clips
        or summary["transitions"] != expected_trans
        or summary["markers"] != len(spec.markers)
    ):
        raise ContractError(
            "roundtrip",
            f"FCPXML mismatch: got {summary}, expected clips={expected_clips} transitions={expected_trans} markers={len(spec.markers)}",
        )
    return _result("export_fcpxml", spec_path, dst, ["fcpxml-1.10", spec_path.name, dst.name], {
        "tracks": float(len(spec.tracks)),
        "clips": float(summary["asset_clips"]),
        "transitions": float(summary["transitions"]),
        "markers": float(summary["markers"]),
        "assets": float(summary["assets"]),
        "roundtrip_equal": 1.0,
    })
