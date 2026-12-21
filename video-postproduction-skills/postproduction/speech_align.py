"""Acoustic speech-activity extraction, script-to-speech alignment, active-word ASS & collision guard (DES-86).

All operations are 100% local and non-generative (FFmpeg silencedetect + pure Python).
Refuses silent audio rather than inventing blind uniform subtitle timestamps.
"""
from __future__ import annotations

from collections.abc import Mapping
import math
from pathlib import Path
import re
from typing import cast

from postproduction.errors import ContractError
from postproduction.finish_ops import (
    OpResult,
    _duration,  # pyright: ignore[reportPrivateUsage]
    _has_audio,  # pyright: ignore[reportPrivateUsage]
    _require_file,  # pyright: ignore[reportPrivateUsage]
    _run,  # pyright: ignore[reportPrivateUsage]
    sha256_file,
)
from postproduction.motion_inserts import InsertAnchor, InsertArchetype, insert_bounding_box
from postproduction.subtitles import Language, MAX_SECONDS, MIN_SECONDS, SubCue, text_width, wrap_text


def extract_speech_ranges(
    src: Path,
    *,
    noise_db: float = -35.0,
    min_silence_s: float = 0.22,
    pad_s: float = 0.05,
    min_speech_s: float = 0.12,
    ffmpeg: str = "ffmpeg",
) -> tuple[tuple[float, float], ...]:
    """Invert FFmpeg silencedetect spans into merged active speech intervals."""
    _require_file(src)
    if not _has_audio(src):
        raise ContractError("audio", "extract_speech_ranges requires an audio stream")
    dur = _duration(src)
    if dur <= 0.0:
        return ()
    err = _run([
        ffmpeg, "-hide_banner", "-nostats", "-i", str(src),
        "-af", f"silencedetect=noise={noise_db:.1f}dB:d={min_silence_s:.3f}",
        "-vn", "-f", "null", "-",
    ]).stderr

    events: list[tuple[str, float]] = [
        (m.group(1), float(m.group(2)))
        for m in re.finditer(r"silence_(start|end):\s*([0-9.]+)", err)
    ]
    silences: list[tuple[float, float]] = []
    open_s: float | None = None
    for kind, ts in events:
        if kind == "start" and open_s is None:
            open_s = max(0.0, ts)
        elif kind == "end" and open_s is not None:
            silences.append((open_s, min(dur, ts)))
            open_s = None
    if open_s is not None:
        silences.append((open_s, dur))

    # Invert silences into active speech islands
    islands: list[tuple[float, float]] = []
    cursor = 0.0
    for sa, sb in sorted(silences):
        if sa > cursor:
            islands.append((cursor, sa))
        cursor = max(cursor, sb)
    if cursor < dur:
        islands.append((cursor, dur))

    padded: list[tuple[float, float]] = []
    for a, b in islands:
        pa = max(0.0, a - pad_s)
        pb = min(dur, b + pad_s)
        if pb - pa >= min_speech_s:
            padded.append((pa, pb))
    if not padded:
        return ()

    merged: list[tuple[float, float]] = [padded[0]]
    for a, b in padded[1:]:
        pa, pb = merged[-1]
        if a <= pb + 0.10:
            merged[-1] = (pa, max(pb, b))
        else:
            merged.append((a, b))
    return tuple((round(a, 4), round(b, 4)) for a, b in merged)


def _cum_time_to_wall(target_active: float, islands: tuple[tuple[float, float], ...]) -> float:
    acc = 0.0
    for a, b in islands:
        span = b - a
        if target_active <= acc + span:
            return a + max(0.0, target_active - acc)
        acc += span
    return islands[-1][1]


def align_script_to_speech(
    src: Path,
    lines: tuple[str, ...],
    *,
    fps: int = 24,
    language: Language = "ko",
    noise_db: float = -35.0,
    ffmpeg: str = "ffmpeg",
) -> tuple[SubCue, ...]:
    """Align script lines onto detected acoustic speech islands (refuses silent audio)."""
    if fps <= 0:
        raise ContractError("spec", "fps must be positive")
    clean_lines = tuple(" ".join(ln.split()) for ln in lines if ln.strip())
    if not clean_lines:
        raise ContractError("alignment", "align_script_to_speech requires at least one non-empty line")
    islands = extract_speech_ranges(src, noise_db=noise_db, ffmpeg=ffmpeg)
    if not islands:
        raise ContractError("alignment", "no active speech energy detected; refusing blind uniform subtitle timing")

    # Validate lines fit wrapping rules up front
    for ln in clean_lines:
        _ = wrap_text(ln, language=language)

    total_active = sum(b - a for a, b in islands)
    weights = [max(0.5, text_width(ln, language)) for ln in clean_lines]
    total_weight = sum(weights)
    dur_s = _duration(src)
    total_frames = max(1, round(dur_s * fps))
    if len(clean_lines) > total_frames:
        raise ContractError("alignment", f"more script lines ({len(clean_lines)}) than video frames ({total_frames})")

    # Cumulative active-time end points with pause snapping
    island_cum_ends: list[tuple[float, float]] = []
    running = 0.0
    for a, b in islands:
        running += b - a
        island_cum_ends.append((running, b))

    raw_spans: list[tuple[float, float]] = []
    w_acc = 0.0
    prev_active = 0.0
    for idx, w in enumerate(weights):
        w_acc += w
        if idx == len(weights) - 1:
            end_active = total_active
        else:
            target_active = total_active * (w_acc / total_weight)
            end_active = target_active
            snap_tol = max(0.25, (total_active * (w / total_weight)) * 0.25)
            for cum_end, _wall_end in island_cum_ends:
                if abs(cum_end - target_active) <= snap_tol and cum_end > prev_active + 0.15:
                    end_active = cum_end
                    break
        t_start = _cum_time_to_wall(prev_active, islands)
        t_end = _cum_time_to_wall(end_active, islands)
        raw_spans.append((t_start, max(t_start + 0.2, t_end)))
        prev_active = end_active

    min_f = math.ceil(float(MIN_SECONDS) * fps)
    max_f = int(float(MAX_SECONDS) * fps)
    if total_frames < min_f:
        raise ContractError("alignment", f"clip duration ({total_frames}f) is shorter than MIN_SECONDS ({min_f}f)")

    def _allocate(lines_seq: list[str]) -> list[SubCue]:
        ws = [max(1, len(re.sub(r"\s+", "", ln))) for ln in lines_seq]
        tot_w = float(sum(ws))
        spans: list[tuple[float, float]] = []
        p_act = 0.0
        acc = 0.0
        for idx_l, wt in enumerate(ws):
            acc += wt
            if idx_l == len(ws) - 1:
                e_act = total_active
            else:
                t_act = total_active * (acc / tot_w)
                e_act = t_act
                tol = max(0.25, (total_active * (wt / tot_w)) * 0.25)
                for cum_end, _wall_end in island_cum_ends:
                    if abs(cum_end - t_act) <= tol and cum_end > p_act + 0.15:
                        e_act = cum_end
                        break
            ts0 = _cum_time_to_wall(p_act, islands)
            te0 = _cum_time_to_wall(e_act, islands)
            spans.append((ts0, max(ts0 + 0.2, te0)))
            p_act = e_act
        out_cues: list[SubCue] = []
        prev_ef = 0
        for idx_l, (ln, (ts0, te0)) in enumerate(zip(lines_seq, spans)):
            sf = max(prev_ef, min(total_frames - 1, round(ts0 * fps)))
            ef = max(sf + 1, min(total_frames, round(te0 * fps)))
            if ef - sf < min_f:
                next_lim = total_frames if idx_l == len(lines_seq) - 1 else min(total_frames, round(spans[idx_l + 1][0] * fps))
                ef = max(ef, min(max(next_lim, sf + 1), sf + min_f))
            if ef - sf > max_f:
                ef = sf + max_f
            out_cues.append(SubCue(start_frame=sf, end_frame=ef, text=ln))
            prev_ef = ef
        return out_cues

    work_lines = list(clean_lines)
    cues = _allocate(work_lines)
    while len(work_lines) > 1 and any((c.end_frame - c.start_frame) < min_f for c in cues):
        short_idx = min(range(len(cues)), key=lambda k: cues[k].end_frame - cues[k].start_frame)
        pair_i = short_idx if short_idx < len(work_lines) - 1 else short_idx - 1
        merged = f"{work_lines[pair_i]} {work_lines[pair_i + 1]}".strip()
        try:
            _ = wrap_text(merged, language=language)
        except ContractError:
            raise ContractError(
                "alignment",
                f"lines exceed readable MIN_SECONDS budget ({min_f}f at {fps}fps) and cannot wrap cleanly",
            ) from None
        work_lines[pair_i : pair_i + 2] = [merged]
        cues = _allocate(work_lines)
    if any((c.end_frame - c.start_frame) < min_f for c in cues):
        raise ContractError("alignment", f"lines exceed readable MIN_SECONDS budget ({min_f}f at {fps}fps)")
    return tuple(cues)


def _hex_to_ass_color(hex_color: str) -> str:
    cleaned = hex_color.strip().lstrip("#")
    if re.fullmatch(r"[0-9A-Fa-f]{6}", cleaned) is None:
        raise ContractError("spec", f"color must be #RRGGBB hex, got {hex_color!r}")
    rr, gg, bb = cleaned[0:2].upper(), cleaned[2:4].upper(), cleaned[4:6].upper()
    return f"&H00{bb}{gg}{rr}"


def _sec_to_ass_ts(seconds: float) -> str:
    cs_total = max(0, int(round(seconds * 100.0)))
    hh, rem = divmod(cs_total, 360000)
    mm, rem = divmod(rem, 6000)
    ss, cs = divmod(rem, 100)
    return f"{hh}:{mm:02d}:{ss:02d}.{cs:02d}"


def export_active_word_ass(
    cues: tuple[SubCue, ...],
    dst: Path,
    *,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    highlight_hex: str = "#38BDF8",
    base_hex: str = "#FFFFFF",
    source_sha256: str | None = None,
) -> OpResult:
    """Export word-by-word active-highlight ASS v4.00+ subtitles preserving exact cue windows."""
    if dst.suffix.lower() != ".ass":
        raise ContractError("format", "export_active_word_ass output must end with .ass")
    if not cues:
        raise ContractError("subtitle", "export_active_word_ass requires at least one cue")
    if fps <= 0:
        raise ContractError("spec", "fps must be positive")

    hl_color = _hex_to_ass_color(highlight_hex)
    bs_color = _hex_to_ass_color(base_hex)
    font_size = max(28, int(round(min(width, height) * 0.056)))
    margin_v = int(round(height * (0.16 if height > width else 0.08)))
    margin_h = int(round(width * 0.08))
    outline = max(2, int(round(font_size * 0.08)))

    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        + "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        + "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,Noto Sans CJK KR,{font_size},{bs_color},{hl_color},&H00000000,&H80000000,"
        + f"-1,0,0,0,100,100,0,0,1,{outline},2,2,{margin_h},{margin_h},{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    events: list[str] = []
    word_events = 0
    for cue in cues:
        words = [w for w in cue.text.split() if w]
        if not words:
            continue
        t0 = cue.start_frame / fps
        t1 = cue.end_frame / fps
        span = max(0.01, t1 - t0)
        weights = [max(1, len(w)) for w in words]
        w_tot = float(sum(weights))
        cursor = t0
        for idx, wt in enumerate(weights):
            seg_end = t1 if idx == len(weights) - 1 else cursor + span * (wt / w_tot)
            parts: list[str] = []
            for j, word in enumerate(words):
                safe_w = word.replace("{", "").replace("}", "")
                if j == idx:
                    parts.append(f"{{\\1c{hl_color}&}}{safe_w}{{\\1c{bs_color}&}}")
                else:
                    parts.append(safe_w)
            events.append(
                f"Dialogue: 0,{_sec_to_ass_ts(cursor)},{_sec_to_ass_ts(seg_end)},Default,,0,0,0,,{' '.join(parts)}"
            )
            cursor = seg_end
            word_events += 1

    _ = dst.write_text("\n".join([*header, *events]) + "\n", encoding="utf-8")
    digest = sha256_file(dst)
    return OpResult(
        op="export_active_ass",
        input_sha256=source_sha256 or digest,
        output_sha256=digest,
        command=("ass-active-word", dst.name),
        measurements={
            "cues": float(len(cues)),
            "word_events": float(word_events),
            "width": float(width),
            "height": float(height),
            "fps": float(fps),
        },
        details={"highlight_hex": highlight_hex, "base_hex": base_hex},
    )


def _boxes_intersect(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def detect_insert_caption_collisions(
    inserts: tuple[Mapping[str, object], ...],
    cues: tuple[SubCue, ...],
    *,
    width: int,
    height: int,
    fps: int,
) -> list[dict[str, object]]:
    """Detect time + 2D bounding-box collisions between motion inserts and subtitle band."""
    if not inserts or not cues or fps <= 0:
        return []
    is_vert = height > width
    cap_box = (
        int(width * 0.08),
        int(height * (0.62 if is_vert else 0.70)),
        int(width * 0.92),
        int(height * (0.86 if is_vert else 0.93)),
    )
    collisions: list[dict[str, object]] = []
    for i_idx, ins in enumerate(inserts):
        arch = cast(InsertArchetype, str(ins.get("archetype") or "keyword"))
        if arch == "end_card":
            continue
        anchor = cast(InsertAnchor, str(ins.get("anchor") or "auto"))
        raw_items = ins.get("items")
        items_count = len(cast(list[object] | tuple[object, ...], raw_items)) if isinstance(raw_items, (list, tuple)) else 0
        raw_start = ins.get("start_s", 0.0)
        raw_dur = ins.get("duration_s", 2.0)
        ins_start = float(raw_start) if isinstance(raw_start, (int, float)) else 0.0
        ins_dur = float(raw_dur) if isinstance(raw_dur, (int, float)) else 2.0
        ins_end = ins_start + max(0.1, ins_dur)
        box = insert_bounding_box(arch, width=width, height=height, items_count=items_count, anchor=anchor)
        if not _boxes_intersect(box, cap_box):
            continue
        for c_idx, cue in enumerate(cues):
            c_start = cue.start_frame / fps
            c_end = cue.end_frame / fps
            if ins_start < c_end and c_start < ins_end:
                collisions.append({
                    "insert_index": i_idx,
                    "cue_index": c_idx,
                    "archetype": arch,
                    "anchor": anchor,
                    "suggested_anchor": "top",
                })
                break
    return collisions
