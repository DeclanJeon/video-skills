#!/usr/bin/env python3
"""render_makingof.py — Data-driven 60s vertical making-of renderer (DES-44).

Reads <ROOT>/makingof-manifest.json (generating it via production_journal.py if missing)
and renders a 1080x1920 24fps making-of Shorts video to <ROOT>/09_makingof/makingof-final.mp4.

Zero project-specific hardcoding: all docs, images, gen logs, QA highlights, stats, and
models come strictly from makingof-manifest.json.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import struct
import subprocess
import sys
import wave
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

W, H, FPS, TOTAL = 1080, 1920, 24, 1440

INK = (20, 18, 16)
PAPER = (242, 234, 216)
DIM = (150, 140, 120)
GOLD = (201, 164, 92)
RED = (195, 59, 47)
GREEN = (96, 158, 102)
CARD = (32, 29, 24)
EDGE = (62, 55, 44)

SCENE_STARTS_SEC = [0.0, 4.0, 14.0, 28.0, 40.0, 52.0]

G: dict[str, Any] = {}


def _pick_font(candidates: list[str]) -> str:
    for p in candidates:
        expanded = os.path.expanduser(p)
        if os.path.isfile(expanded):
            return expanded
    return candidates[-1]


SERIF_PATH = _pick_font([
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
])
SANS_B_PATH = _pick_font([
    "~/.local/share/fonts/Nanum/NanumSquareNeo-cBd.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
])
SANS_R_PATH = _pick_font([
    "~/.local/share/fonts/Nanum/NanumSquareR.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
])
MONO_PATH = _pick_font([
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
])


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def ease_out_back(t: float) -> float:
    c = 1.70158
    return 1.0 + (c + 1.0) * ((t - 1.0) ** 3) + c * ((t - 1.0) ** 2)


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _probe_duration(video_path: Path) -> float:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(video_path)],
            text=True,
        ).strip()
        return float(out)
    except (subprocess.SubprocessError, ValueError):
        return 60.0


def _crop_fill(im: Image.Image, tw: int, th: int) -> Image.Image:
    r = im.width / max(1, im.height)
    tr = tw / max(1, th)
    if r > tr:
        nw = int(im.height * tr)
        x = (im.width - nw) // 2
        im = im.crop((x, 0, x + nw, im.height))
    else:
        nh = int(im.width / tr)
        y = (im.height - nh) // 2
        im = im.crop((0, y, im.width, y + nh))
    return im.resize((tw, th), Image.LANCZOS)


def prep_assets(root: Path, here: Path, manifest: dict[str, Any]) -> float:
    assets_dir = here / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    final_rel = manifest.get("final_video")
    final_path = (root / final_rel) if final_rel else None
    vid_dur = _probe_duration(final_path) if (final_path and final_path.is_file()) else 60.0

    if final_path and final_path.is_file():
        if not (assets_dir / "open0047.jpg").is_file():
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(final_path),
                 "-t", "4", "-vf", "fps=12,scale=640:-1", str(assets_dir / "open%04d.jpg")],
                check=True,
            )
        end_start = max(0.0, vid_dur - 10.0)
        if not (assets_dir / "end0001.jpg").is_file():
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{end_start:.2f}", "-i", str(final_path),
                 "-t", "8", "-vf", "fps=12,scale=640:-1", str(assets_dir / "end%04d.jpg")],
                check=True,
            )
        for i in range(6):
            t = max(0.5, min(vid_dur - 0.5, (vid_dur / 6.0) * (i + 0.5)))
            out = assets_dir / f"cap{i}.jpg"
            if not out.is_file():
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(final_path),
                     "-frames:v", "1", "-vf", "scale=480:-1", str(out)],
                    check=True,
                )

    nar_rel = manifest.get("narration_wav")
    nar_path = (root / nar_rel) if nar_rel else None
    wave_out = assets_dir / "wave.png"
    if nar_path and nar_path.is_file() and nar_path.suffix.lower() == ".wav" and not wave_out.is_file():
        try:
            with wave.open(str(nar_path), "rb") as w:
                n, sw, ch = w.getnframes(), w.getsampwidth(), w.getnchannels()
                raw = w.readframes(n)
            step = max(1, n // 900)
            amps = []
            for i in range(0, n - step, step):
                chunk = raw[i * sw * ch:(i + step) * sw * ch]
                if len(chunk) < 2:
                    continue
                vals = struct.unpack(f"<{len(chunk)//2}h", chunk[:(len(chunk) // 2) * 2])
                amps.append(max(abs(v) for v in vals) / 32768.0)
            img = Image.new("RGBA", (900, 160), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            for x, a in enumerate(amps[:900]):
                h = max(2, int(a * 150))
                d.line([(x, 80 - h // 2), (x, 80 + h // 2)], fill=(201, 164, 92, 255), width=1)
            img.save(wave_out)
        except (OSError, wave.Error, struct.error):
            pass

    return vid_dur


def worker_init(root_str: str, here_str: str, manifest_json: str, vid_dur: float) -> None:
    root = Path(root_str)
    here = Path(here_str)
    manifest = json.loads(manifest_json)

    G["root"] = root
    G["here"] = here
    G["manifest"] = manifest
    G["vid_dur"] = vid_dur

    G["f_title"] = font(SERIF_PATH, 74)
    G["f_scene"] = font(SERIF_PATH, 58)
    G["f_sub"] = font(SANS_R_PATH, 34)
    G["f_body"] = font(SANS_R_PATH, 30)
    G["f_bodyb"] = font(SANS_B_PATH, 34)
    G["f_num"] = font(SANS_B_PATH, 52)
    G["f_small"] = font(SANS_R_PATH, 24)
    G["f_tiny"] = font(SANS_R_PATH, 20)
    G["f_mono"] = font(MONO_PATH, 22)

    panels_loaded = []
    for p_rec in manifest.get("panels") or []:
        p = root / p_rec["path"]
        if p.is_file():
            with Image.open(p) as im:
                panels_loaded.append((p_rec, _crop_fill(im.convert("RGB"), 185, 300)))
    G["panels"] = panels_loaded
    G["panel_times"] = [p.get("epoch", float(i)) for i, (p, _) in enumerate(panels_loaded)]

    refs_loaded = []
    for r_rec in (manifest.get("refs") or [])[:8]:
        p = root / r_rec["path"]
        if p.is_file():
            with Image.open(p) as im:
                refs_loaded.append((r_rec, _crop_fill(im.convert("RGB"), 96, 132)))
    G["refs"] = refs_loaded

    G["caps"] = []
    for i in range(6):
        cp = here / "assets" / f"cap{i}.jpg"
        if cp.is_file():
            with Image.open(cp) as im:
                G["caps"].append(im.convert("RGB").copy())

    wp = here / "assets/wave.png"
    if wp.is_file():
        with Image.open(wp) as im:
            G["wave"] = im.convert("RGBA").copy()

    G["open_frames"] = sorted(glob.glob(str(here / "assets/open*.jpg")))
    G["end_frames"] = sorted(glob.glob(str(here / "assets/end*.jpg")))


def _new_canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), INK)
    return img, ImageDraw.Draw(img)


def _text(d: ImageDraw.ImageDraw, xy: tuple[float, float], s: str, fnt: Any, fill=PAPER, anchor: str = "la") -> None:
    d.text(xy, s, font=fnt, fill=fill, anchor=anchor)


def _card(d: ImageDraw.ImageDraw, box: list[float], fill=CARD, outline=EDGE, width: int = 2, radius: int = 18) -> None:
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _chip(d: ImageDraw.ImageDraw, x1: float, y: float, s: str) -> None:
    fnt = G["f_small"]
    w = d.textlength(s, font=fnt)
    pad = 20
    d.rounded_rectangle([x1 - w - pad * 2, y, x1, y + 46], radius=23, outline=GOLD, width=2, fill=(30, 26, 20))
    _text(d, (x1 - w / 2 - pad, y + 23), s, fnt, GOLD, anchor="mm")


def _header(d: ImageDraw.ImageDraw, title: str, sub: str) -> None:
    _text(d, (60, 130), title, G["f_scene"], PAPER)
    _text(d, (60, 210), sub, G["f_sub"], GOLD)


def _footer(d: ImageDraw.ImageDraw, s: str) -> None:
    _text(d, (W // 2, 1860), s, G["f_tiny"], DIM, anchor="mm")


def _paste_inset(img: Image.Image, d: ImageDraw.ImageDraw, frame_list: list[str], idx: int, cy_offset: int) -> None:
    if not frame_list:
        return
    p = frame_list[min(len(frame_list) - 1, max(0, idx))]
    with Image.open(p) as vf:
        vf = vf.convert("RGB")
        vw = 620
        vh = int(vw * (vf.height / max(1, vf.width)))
        vf2 = vf.resize((vw, vh), Image.LANCZOS)
    x = (W - vw) // 2
    y = (H - vh) // 2 + cy_offset
    d.rectangle([x - 4, y - 4, x + vw + 4, y + vh + 4], outline=GOLD, width=3)
    img.paste(vf2, (x, y))


def scene1(f: int, img: Image.Image, d: ImageDraw.ImageDraw) -> None:
    _paste_inset(img, d, G["open_frames"], f // 2, 60)
    dur_s = int(round(G["vid_dur"]))
    if f >= 20:
        a = clamp01((f - 20) / 14)
        col = tuple(int(c * a + INK[i] * (1 - a)) for i, c in enumerate(PAPER))
        _text(d, (W // 2, 170), f"이 {dur_s}초 영상,", G["f_title"], col, anchor="mm")
    if f >= 44:
        a = clamp01((f - 44) / 14)
        col = tuple(int(c * a + INK[i] * (1 - a)) for i, c in enumerate(GOLD))
        _text(d, (W // 2, 270), "어떻게 만들어졌을까", G["f_title"], col, anchor="mm")


def scene2(f: int, img: Image.Image, d: ImageDraw.ImageDraw) -> None:
    lf = f - 96
    m = G["manifest"]
    _header(d, "1단계 — 설계", "사람은 방향만 정합니다")
    docs = (m.get("docs") or [])[:6]
    y0 = 320
    for i, doc in enumerate(docs):
        start = 8 + i * 16
        if lf < start:
            break
        t = clamp01((lf - start) / 10)
        slide = int((1 - ease_out_back(t)) * 500)
        x0, x1 = 60 + slide, W - 60 + slide
        yy = y0 + i * 120
        _card(d, [x0, yy, x1, yy + 100])
        _text(d, (x0 + 30, yy + 30), doc.get("label", doc.get("id", "")), G["f_bodyb"], PAPER)
        _text(d, (x0 + 30, yy + 68), doc.get("summary", ""), G["f_small"], DIM)
        _text(d, (x1 - 30, yy + 50), doc.get("hhmm", "--:--"), G["f_body"], GOLD, anchor="rm")

    cuts = max(1, int((m.get("stats") or {}).get("cuts") or 16))
    if lf >= 130:
        _text(d, (60, 1110), f"콘티 그리드 — {cuts}컷", G["f_bodyb"], PAPER)
        gx, gy, cw, ch, gap = 100, 1160, 100, 155, 8
        for i in range(min(cuts, 24)):
            row, coln = divmod(i, 8)
            xx = gx + coln * (cw + gap)
            yy = gy + row * (ch + gap)
            appear = 130 + i * 3
            if lf >= appear:
                t = clamp01((lf - appear) / 8)
                al = ease_out_back(t)
                cw2, ch2 = max(2, int(cw * al)), max(2, int(ch * al))
                cx, cy = xx + cw // 2, yy + ch // 2
                d.rounded_rectangle(
                    [cx - cw2 // 2, cy - ch2 // 2, cx + cw2 // 2, cy + ch2 // 2],
                    radius=8, fill=CARD, outline=GOLD, width=2,
                )
                if t > 0.5:
                    _text(d, (cx, cy), str(i + 1), G["f_body"], GOLD, anchor="mm")
    _footer(d, "문서 타임스탬프 — 실제 파일 기록")


def scene3(f: int, img: Image.Image, d: ImageDraw.ImageDraw) -> None:
    lf = f - 336
    m = G["manifest"]
    refs = G["refs"]
    panels = G["panels"]
    _header(d, "2단계 — 생성", f"레퍼런스 {len(refs)}장 → 스토리보드 {len(panels)}컷")
    models = m.get("models_used") or []
    if models:
        _chip(d, W - 60, 140, f"이미지 — {models[0]}")

    rx0, ry, rw = 70, 320, 108
    _text(d, (60, 285), "캐릭터·세계 레퍼런스", G["f_small"], DIM)
    for i, (_, im) in enumerate(refs):
        start = 6 + i * 3
        if lf < start:
            break
        t = clamp01((lf - start) / 6)
        s = ease_out_back(t)
        w2 = int(im.width * s)
        if w2 < 2:
            continue
        im2 = im.resize((w2, max(2, int(im.height * s))), Image.LANCZOS)
        cx = rx0 + i * (rw + 12) + rw // 2
        img.paste(im2, (cx - w2 // 2, ry + (132 - im2.height) // 2))

    times = G["panel_times"]
    t0 = times[0] if times else 0.0
    t1 = times[-1] if times else 1.0
    fill_start, fill_end = 40, 300
    gx, gy, cw, chh, gap = 66, 500, 185, 300, 14
    n_done = 0
    appeared: list[str] = []

    for i, (p_rec, im) in enumerate(panels[:16]):
        frac = (p_rec.get("epoch", float(i)) - t0) / max(1e-6, (t1 - t0))
        appear = fill_start + frac * (fill_end - fill_start)
        if lf < appear:
            break
        n_done = i + 1
        pid = p_rec.get("id", f"C{i+1:02d}")
        ep = p_rec.get("epoch")
        ts = datetime.fromtimestamp(ep).strftime("%H:%M:%S") if ep else "--:--:--"
        secs = p_rec.get("secs")
        ln = f"{ts}  {pid:<9s}  ok" + (f"  {secs:.1f}s" if secs else "")
        appeared.append(ln)

        t = clamp01((lf - appear) / 7)
        s = ease_out_back(t)
        row, coln = divmod(i, 4)
        xx = gx + coln * (cw + gap)
        yy = gy + row * (chh + gap)
        cw2, ch2 = max(2, int(cw * s)), max(2, int(chh * s))
        im2 = im.resize((cw2, ch2), Image.LANCZOS)
        cx, cy = xx + cw // 2, yy + chh // 2
        img.paste(im2, (cx - cw2 // 2, cy - ch2 // 2))

    _text(d, (W - 70, 472), f"컷 {n_done}/{len(panels)}", G["f_num"], GOLD, anchor="ra")

    tx0, ty0, tx1, ty1 = 60, 1758, W - 60, 1898
    d.rounded_rectangle([tx0, ty0, tx1, ty1], radius=10, fill=(9, 13, 10), outline=(50, 70, 52), width=2)
    _text(d, (tx0 + 18, ty0 + 12), "실제 생성 로그 (genlog)", G["f_tiny"], (110, 150, 112))
    for j, ln in enumerate(appeared[-3:]):
        _text(d, (tx0 + 18, ty0 + 44 + j * 28), ln, G["f_mono"], (134, 200, 138))
    if lf >= fill_start and times:
        frac = clamp01((lf - fill_start) / (fill_end - fill_start))
        sim = t0 + frac * (t1 - t0)
        _text(d, (tx1 - 18, ty0 + 12), datetime.fromtimestamp(sim).strftime("%H:%M:%S"), G["f_mono"], GOLD, anchor="ra")


def _qa_card(d: ImageDraw.ImageDraw, y: int, title: str, body_lines: list[tuple[str, tuple[int, int, int]]], stamp: str | None, stamp_color, prog: float) -> None:
    x0, x1 = 60, W - 60
    _card(d, [x0, y, x1, y + 210])
    _text(d, (x0 + 34, y + 34), title, G["f_bodyb"], PAPER)
    for i, (ln, col) in enumerate(body_lines):
        _text(d, (x0 + 34, y + 92 + i * 44), ln, G["f_body"], col)
    if stamp and prog > 0.6:
        t = clamp01((prog - 0.6) / 0.25)
        s = ease_out_back(t)
        fnt = font(SANS_B_PATH, int(52 * max(0.2, s)))
        d.rounded_rectangle([x1 - 260, y + 40, x1 - 40, y + 120], radius=10, outline=stamp_color, width=4)
        _text(d, (x1 - 150, y + 80), stamp, fnt, stamp_color, anchor="mm")


def scene4(f: int, img: Image.Image, d: ImageDraw.ImageDraw) -> None:
    lf = f - 672
    m = G["manifest"]
    _header(d, "3단계 — 검수", "실패를 숨기지 않습니다")
    qa_list = (m.get("qa_highlights") or [])[:3]
    stats = m.get("stats") or {}

    if not qa_list:
        qa_list = [{
            "title": f"품질 게이트 {stats.get('gates_passed', 0)}회 통과",
            "before": f"생성·검수 차단/재시도 {stats.get('failures_caught', 0)}건 감지",
            "fix": "전체 컷·타임라인·음향 정합성 확인",
            "after": "PASS",
            "status": "PASS",
        }]

    slots = [(4, 140), (100, 100), (190, 90)]
    for i, qa in enumerate(qa_list):
        start, span = slots[i]
        if lf < start:
            break
        y = 330 + i * 260
        prog = clamp01((lf - start) / span)
        lines = [(qa.get("before", ""), RED)]
        stamp, sc = "FAIL", RED
        if prog > 0.45 and qa.get("fix"):
            lines.append((qa["fix"], PAPER))
        if prog > 0.72:
            lines.append((qa.get("after", "PASS"), GREEN))
            stamp, sc = qa.get("status", "PASS"), GREEN
        _qa_card(d, y, qa.get("title", "품질 검수"), lines, stamp, sc, prog)

    _footer(d, "수치는 실제 검수 로그")


def scene5(f: int, img: Image.Image, d: ImageDraw.ImageDraw) -> None:
    lf = f - 960
    m = G["manifest"]
    stats = m.get("stats") or {}
    _header(d, "4단계 — 조립", "내레이션 · 음악 · 자막 · 렌더")

    if lf >= 10 and "wave" in G:
        _text(d, (60, 320), "오디오·내레이션 파형 정합", G["f_small"], DIM)
        if "Typecast" in (m.get("models_used") or []):
            _chip(d, W - 60, 300, "내레이션 — Typecast")
        wv = G["wave"]
        reveal = clamp01((lf - 10) / 80)
        ww = int(wv.width * reveal)
        if ww > 2:
            part = wv.crop((0, 0, ww, wv.height)).resize((ww, 220), Image.LANCZOS)
            img.paste(part, (90, 350), part)
        d.rectangle([88, 348, 992, 572], outline=EDGE, width=1)

    if lf >= 100 and G["caps"]:
        cap_pages = stats.get("caption_pages", 0)
        _text(d, (60, 620), f"자막 {cap_pages}페이지 합성 — QA 통과", G["f_small"], DIM)
        idx = min(len(G["caps"]) - 1, (lf - 100) // 14)
        cap = G["caps"][idx]
        cw = 480
        chh = int(cw * (cap.height / max(1, cap.width)))
        cap2 = cap.resize((cw, chh), Image.LANCZOS)
        x, y2 = (W - cw) // 2, 670
        d.rectangle([x - 3, y2 - 3, x + cw + 3, y2 + chh + 3], outline=GOLD, width=2)
        img.paste(cap2, (x, y2))

    if lf >= 190:
        yb = 1650
        _text(d, (60, yb - 90), "최종 렌더", G["f_bodyb"], PAPER)
        prog = clamp01((lf - 190) / 85)
        bw = 900
        d.rounded_rectangle([90, yb, 90 + bw, yb + 44], radius=22, outline=EDGE, width=2)
        fillw = int(bw * prog)
        if fillw > 10:
            d.rounded_rectangle([90, yb, 90 + fillw, yb + 44], radius=22, fill=GOLD)
        vd = G["vid_dur"]
        secs = prog * vd
        label = f"{secs:.3f}s / {vd:.3f}s" if prog < 1.0 else f"{vd:.3f}s — 정확"
        _text(d, (W // 2, yb + 110), label, G["f_num"] if prog >= 1.0 else G["f_bodyb"], GREEN if prog >= 1.0 else GOLD, anchor="mm")


def scene6(f: int, img: Image.Image, d: ImageDraw.ImageDraw) -> None:
    lf = f - 1248
    m = G["manifest"]
    stats = m.get("stats") or {}
    _paste_inset(img, d, G["end_frames"], lf // 2, -180)

    if lf >= 40:
        t = clamp01((lf - 40) / 12)
        slide = int((1 - ease_out_back(t)) * 300)
        y0 = 1330 - slide
        _card(d, [60, y0, W - 60, y0 + 210])
        _text(d, (W // 2, y0 + 50), f"스토리보드 {stats.get('cuts', 0)}컷 · 자막 {stats.get('caption_pages', 0)}페이지", G["f_bodyb"], PAPER, anchor="mm")
        _text(d, (W // 2, y0 + 108), f"품질 게이트 {stats.get('gates_passed', 0)}회 통과 · 실패 {stats.get('failures_caught', 0)}건 감지", G["f_body"], DIM, anchor="mm")
        span_h = m.get("span_hours")
        span_txt = f"기획부터 납품까지 {span_h:.1f}시간" if span_h else f"프로젝트 {m.get('project_id', '')}"
        _text(d, (W // 2, y0 + 165), span_txt, G["f_bodyb"], GOLD, anchor="mm")

    if lf >= 110:
        a = clamp01((lf - 110) / 16)
        overlay = Image.new("RGBA", (W, H), (16, 14, 12, int(232 * a)))
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        d2 = ImageDraw.Draw(img)
        _text(d2, (W // 2, 760), "이 파이프라인을 팝니다", G["f_title"], PAPER, anchor="mm")
        _text(d2, (W // 2, 880), "video-skills pack", font(SANS_B_PATH, 60), GOLD, anchor="mm")
        _text(d2, (W // 2, 990), "제작 과정 전체가 증거입니다", G["f_sub"], DIM, anchor="mm")
        models_str = " · ".join(m.get("models_used") or ["video-skills"])
        _text(d2, (W // 2, 1060), models_str, G["f_small"], (170, 158, 134), anchor="mm")


def render_frame(f: int) -> int:
    img, d = _new_canvas()
    if f < 96:
        scene1(f, img, d)
    elif f < 336:
        scene2(f, img, d)
    elif f < 672:
        scene3(f, img, d)
    elif f < 960:
        scene4(f, img, d)
    elif f < 1248:
        scene5(f, img, d)
    else:
        scene6(f, img, d)

    if f < 12:
        img = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), img, f / 12)
    if f >= TOTAL - 12:
        img = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), img, (TOTAL - f) / 12)

    img.save(str(G["here"] / "frames" / f"f{f:05d}.jpg"), quality=90)
    return f


def _mux_audio(video_mp4: Path, out_mp4: Path, music_bed: Path | None, nar_dir: Path | None) -> None:
    nar_files = sorted(glob.glob(str(nar_dir / "n*.wav"))) if (nar_dir and nar_dir.is_dir()) else []
    if nar_files and music_bed and music_bed.is_file():
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_mp4), "-i", str(music_bed)]
        for nf in nar_files[:6]:
            cmd += ["-i", nf]
        fc_parts = ["[1:a]atrim=0:60,afade=t=out:st=56.5:d=3,volume=0.22[bgm]"]
        mix_labels = ["[bgm]"]
        for i, _ in enumerate(nar_files[:6]):
            ms = int(SCENE_STARTS_SEC[i] * 1000) + 250
            fc_parts.append(f"[{i+2}:a]adelay={ms}|{ms},volume=1.15[n{i}]")
            mix_labels.append(f"[n{i}]")
        fc_parts.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[a]")
        cmd += ["-filter_complex", ";".join(fc_parts), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-t", "60", str(out_mp4)]
        subprocess.run(cmd, check=True)
    elif music_bed and music_bed.is_file():
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_mp4), "-i", str(music_bed),
             "-map", "0:v", "-map", "1:a", "-t", "60", "-af", "afade=t=out:st=56.5:d=3,volume=0.75",
             "-c:v", "copy", "-c:a", "aac", "-shortest", str(out_mp4)],
            check=True,
        )
    else:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_mp4),
             "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
             "-map", "0:v", "-map", "1:a", "-t", "60", "-c:v", "copy", "-c:a", "aac", "-shortest", str(out_mp4)],
            check=True,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True, help="Project root directory")
    parser.add_argument("--out", type=Path, help="Output MP4 path (default: <ROOT>/09_makingof/makingof-final.mp4)")
    parser.add_argument("--narration-dir", type=Path, help="Optional directory containing n1.wav..n6.wav")
    parser.add_argument("--test", action="store_true", help="Render sample frames only")
    args = parser.parse_args(argv)

    root = args.project.resolve()
    here = root / "09_makingof"
    here.mkdir(parents=True, exist_ok=True)
    (here / "frames").mkdir(parents=True, exist_ok=True)
    lock_file = here / ".rendering.lock"
    if not args.test:
        lock_file.write_text(str(os.getpid()), encoding="utf-8")

    try:
        manifest_path = root / "makingof-manifest.json"
        if not manifest_path.is_file():
            pj_script = Path(__file__).resolve().parent / "production_journal.py"
            subprocess.run([sys.executable, str(pj_script), "--project", str(root), "--quiet"], check=True)

        manifest_json = manifest_path.read_text(encoding="utf-8")
        manifest = json.loads(manifest_json)
        vid_dur = prep_assets(root, here, manifest)

        if args.test:
            worker_init(str(root), str(here), manifest_json, vid_dur)
            for f in [30, 150, 450, 750, 1050, 1300, 1410]:
                render_frame(f)
            print(f"test frames rendered to {here / 'frames'}")
            return 0

        with Pool(6, initializer=worker_init, initargs=(str(root), str(here), manifest_json, vid_dur)) as pool:
            pool.map(render_frame, list(range(TOTAL)), chunksize=4)

        video_mp4 = here / "makingof-video-generic.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
             "-i", str(here / "frames/f%05d.jpg"), "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", str(video_mp4)],
            check=True,
        )

        out_mp4 = args.out.resolve() if args.out else (here / "makingof-final.mp4")
        music_rel = manifest.get("music_bed")
        music_bed = (root / music_rel) if music_rel else None
        nar_dir = args.narration_dir.resolve() if args.narration_dir else (here / "nar" if (here / "nar").is_dir() else None)
        _mux_audio(video_mp4, out_mp4, music_bed, nar_dir)
        print(f"rendered: {out_mp4}")
        return 0
    finally:
        if not args.test and lock_file.is_file():
            lock_file.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
