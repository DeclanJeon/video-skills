#!/usr/bin/env python3
"""Generic ground-truth forced alignment (acoustic speech-activity curve) + emoji-guarded ASS caption exporter."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np

try:
    from .style_loader import check_no_emojis
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from style_loader import check_no_emojis


def check_clauses_no_emoji(clauses: list[str]) -> list[str]:
    bad: list[str] = []
    for idx, c in enumerate(clauses):
        found = check_no_emojis(c)
        if found:
            bad.append(f"clause[{idx}] contains unsupported emoji glyphs: {found}")
    return bad


def _speech_time_map(wav_path: Path, hop_ms: int = 20) -> tuple[np.ndarray, float]:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    s = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        s = s.reshape(-1, ch).mean(axis=1)
    dur = len(s) / max(1, sr)
    hop = max(1, int(sr * hop_ms / 1000.0))
    n = max(1, len(s) // hop)
    rms = np.array([math.sqrt(float(np.mean(s[i * hop : (i + 1) * hop] ** 2))) for i in range(n)], dtype=np.float32)
    thr = max(0.012, float(np.percentile(rms, 85)) * 0.12)
    active = (rms > thr).astype(np.float32)
    weights = active + 0.06
    cum = np.cumsum(weights)
    cum = cum / max(1e-6, float(cum[-1]))
    return cum, dur


def _spoken_weight(text: str) -> float:
    t = re.sub(r"['\"()·]", "", text)
    w = 0.0
    for ch in t:
        if ch.isspace():
            w += 0.15
        elif ch in ",":
            w += 1.4
        elif ch in ".?!":
            w += 2.2
        elif ch.isdigit():
            w += 1.25
        else:
            w += 1.0
    return max(2.0, w)


def sanitize_caption_text(text: str) -> str:
    """Strip stray markdown formatting characters (` ** __) so raw markdown never leaks into subtitles."""
    s = text.replace("`", "").replace("**", "").replace("__", "")
    return re.sub(r"\s+", " ", s).strip()


def wrap_text(text: str, max_chars: int = 24, max_lines: int = 2, *, orphan_guard: bool = True) -> list[str]:
    text = sanitize_caption_text(text)
    if len(text) <= max_chars:
        return [text]
    words = text.split()
    if orphan_guard and max_lines == 2 and len(words) > 2:
        best_split = None
        best_diff = 999
        for k in range(1, len(words)):
            l1 = " ".join(words[:k])
            l2 = " ".join(words[k:])
            if len(l1) <= max_chars + 2 and len(l2) <= max_chars + 2:
                if len(l2.strip("\"'.,?!—")) <= 3:
                    continue
                diff = abs(len(l1) - len(l2))
                if diff < best_diff:
                    best_diff = diff
                    best_split = [l1, l2]
        if best_split:
            return best_split
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if len(cand) <= max_chars or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) <= max_lines:
        return lines
    mid = len(text) // 2
    best_sp = min((i for i, c in enumerate(text) if c == " "), key=lambda i: abs(i - mid), default=mid)
    return [text[:best_sp].strip(), text[best_sp:].strip()]


def align_clauses_to_wav(
    clauses: list[str],
    wav_path: str | Path,
    *,
    offset_sec: float = 0.0,
    max_chars: int = 26,
    strict_no_emoji: bool = True,
) -> list[dict[str, Any]]:
    if strict_no_emoji:
        errs = check_clauses_no_emoji(clauses)
        if errs:
            raise ValueError("; ".join(errs))

    cum, dur = _speech_time_map(Path(wav_path), hop_ms=20)

    def frac_to_sec(f: float) -> float:
        idx = int(np.searchsorted(cum, min(0.99999, max(0.0, f))))
        return min(dur, idx * 0.02)

    weights = [_spoken_weight(c) for c in clauses]
    tot = sum(weights) or 1.0
    pages: list[dict[str, Any]] = []
    acc = 0.0
    for c, w in zip(clauses, weights):
        f0 = acc / tot
        acc += w
        f1 = acc / tot
        t0 = offset_sec + frac_to_sec(f0)
        t1 = offset_sec + frac_to_sec(f1)
        if t1 <= t0 + 0.35:
            t1 = t0 + 0.35
        pages.append({
            "start": round(t0, 2),
            "end": round(t1, 2),
            "lines": wrap_text(c, max_chars=max_chars, max_lines=2),
        })
    for i in range(len(pages) - 1):
        if pages[i]["end"] > pages[i + 1]["start"]:
            pages[i]["end"] = round(max(pages[i]["start"] + 0.25, pages[i + 1]["start"] - 0.02), 2)
    return pages


def _ass_ts(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _hex_to_ass_bgr(hex_color: str) -> str:
    """Convert `#RRGGBB` into ASS `&H00BBGGRR&` color literal."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"expected #RRGGBB hex color, got: {hex_color}")
    r, g, b = cleaned[0:2], cleaned[2:4], cleaned[4:6]
    return f"&H00{b.upper()}{g.upper()}{r.upper()}"


def _apply_ass_highlights(
    text: str,
    *,
    is_quote: bool,
    accent_words: list[str] | None = None,
    danger_words: list[str] | None = None,
    primary_bgr: str | None = None,
    accent_bgr: str | None = None,
) -> str:
    base_tag = r"{\c&H8ED5F5&}" if is_quote else f"{{\\c{primary_bgr or '&HEAF0F2'}&}}"
    acc_tag = f"{{\\c{accent_bgr or '&H6AFF39'}&}}"
    applied = 0
    for w in danger_words or []:
        if w and w in text and applied < 2:
            text = text.replace(w, f"{{\\c&H5C5CFF&}}{w}{base_tag}", 1)
            applied += 1
    for w in accent_words or []:
        if w and w in text and applied < 2:
            text = text.replace(w, f"{acc_tag}{w}{base_tag}", 1)
            applied += 1
    return text


def export_ass(
    pages: list[dict[str, Any]],
    out_ass: str | Path,
    *,
    play_res: tuple[int, int] = (1920, 1080),
    font_name: str = "NanumSquare Neo Bold",
    font_size: int = 46,
    margin_v: int = 58,
    scrim: bool = False,
    quote_style: bool = False,
    accent_words: list[str] | None = None,
    danger_words: list[str] | None = None,
    lead_frames: int = 0,
    fps: float = 30.0,
    primary_hex: str | None = None,
    accent_hex: str | None = None,
    kinetic_pop: bool = False,
    alignment: int = 2,
) -> Path:
    pw, ph = play_res
    primary_bgr = _hex_to_ass_bgr(primary_hex) if primary_hex else None
    accent_bgr = _hex_to_ass_bgr(accent_hex) if accent_hex else None
    if scrim:
        p_col = primary_bgr or "&H00EAF0F2"
        styles_block = (
            f"Style: Default,{font_name},{max(48, font_size)},{p_col},&H000000FF,&H400B0F14,&H400B0F14,"
            f"-1,0,0,0,100,100,0,0,3,13,0,{alignment},140,140,{margin_v},1\n"
            f"Style: Quote,NanumMyeongjo,{max(46, font_size - 2)},&H008ED5F5,&H000000FF,&H330B0F14,&H330B0F14,"
            f"-1,0,0,0,100,100,0,0,3,13,0,{alignment},140,140,{margin_v},1\n"
        )
    else:
        p_col = primary_bgr or "&H00FFFFFF"
        styles_block = (
            f"Style: Default,{font_name},{font_size},{p_col},&H0000FFFF,&H000A0E17,&H90000000,"
            f"-1,0,0,0,100,100,0,0,1,3,1,{alignment},40,40,{margin_v},1\n"
        )
    header = (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {pw}\nPlayResY: {ph}\nWrapStyle: 2\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        + styles_block + "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    lead_sec = float(lead_frames) / max(1.0, float(fps)) if lead_frames else 0.0
    shifted: list[tuple[float, float, dict[str, Any]]] = []
    for p in pages:
        s0 = max(0.0, float(p["start"]) + lead_sec)
        e0 = max(s0 + 0.15, float(p["end"]))
        if shifted and s0 < shifted[-1][1]:
            s0 = shifted[-1][1]
            e0 = max(s0 + 0.15, e0)
        shifted.append((s0, e0, p))

    events = []
    for s0, e0, p in shifted:
        raw = r"\N".join(p["lines"])
        is_q = quote_style and (raw.startswith('"') or raw.endswith('"'))
        style_name = "Quote" if (scrim and is_q) else "Default"
        txt = _apply_ass_highlights(
            raw,
            is_quote=is_q,
            accent_words=accent_words,
            danger_words=danger_words,
            primary_bgr=primary_bgr,
            accent_bgr=accent_bgr,
        )
        prefix = ""
        if kinetic_pop:
            prefix += r"{\fscx92\fscy92\t(0,110,\fscx104\fscy104)\t(110,190,\fscx100\fscy100)}"
        elif scrim:
            prefix += r"{\fad(75,55)}"
        txt = prefix + txt
        events.append(f"Dialogue: 0,{_ass_ts(s0)},{_ass_ts(e0)},{style_name},,0,0,0,,{txt}")
    out = Path(out_ass)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    ap.add_argument("--wav", required=True)
    ap.add_argument("--script-json", required=True, help="JSON list of clause strings")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-ass", default=None)
    ap.add_argument("--max-chars", type=int, default=26)
    ap.add_argument("--offset-sec", type=float, default=0.0)
    args = ap.parse_args(argv)

    clauses = json.loads(Path(args.script_json).read_text(encoding="utf-8"))
    pages = align_clauses_to_wav(clauses, args.wav, offset_sec=args.offset_sec, max_chars=args.max_chars)
    out_j = Path(args.out_json)
    out_j.parent.mkdir(parents=True, exist_ok=True)
    out_j.write_text(json.dumps({"pages": pages}, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.out_ass:
        export_ass(pages, args.out_ass)
    print(json.dumps({"pages": len(pages), "out_json": str(out_j)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
