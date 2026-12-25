#!/usr/bin/env python3
"""장르별 레퍼런스 통계(원어 제목·방향·채널 다양성·여백 제거 썸네일 특징) + 판독용 콘택트 시트 생성. 네트워크 없음.
  python3 analyze.py stats    # <장르>/_stats.json, 전체 _index/stats.md
  python3 analyze.py sheets   # <장르>/sheets/NN.jpg (20장씩, 4x5)
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import statistics as st
import sys
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

import collect

ROOT = collect.ROOT


def recs(g: str) -> list[dict[str, Any]]:
    p = ROOT / g / "metadata.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def title_feats(t: str | None) -> dict[str, Any]:
    t = t or ""
    return {
        "len": len(t),
        "digit": bool(re.search(r"\d", t)),
        "brk": bool(re.search(r"[\[\(【《]", t)),
        "hash": "#" in t,
        "q": "?" in t,
        "ex": "!" in t,
        "hangul": len(re.findall(r"[가-힣]", t)) / max(1, len(t)),
        "emoji": bool(re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", t)),
        "tilde": bool(re.search(r"[|ㅣ/]", t)),
    }


def crop_active_region(im: Image.Image, *, orientation: str | None = None) -> tuple[Image.Image, bool]:
    """Strip dark/uniform letterbox/pillarbox bars — or center 9:16 active crop for vertical Shorts thumbs."""
    rgb = im.convert("RGB")
    arr = np.asarray(rgb, dtype=np.float32)
    h, w, _ = arr.shape
    if h < 16 or w < 16:
        return rgb, False

    row_mean = arr.mean(axis=(1, 2))
    row_std = arr.std(axis=(1, 2))
    col_mean = arr.mean(axis=(0, 2))
    col_std = arr.std(axis=(0, 2))

    row_bar = (row_mean < 18.0) & (row_std < 12.0)
    col_bar = (col_mean < 18.0) & (col_std < 12.0)

    top = 0
    while top < h and row_bar[top]:
        top += 1
    bottom = h
    while bottom > top and row_bar[bottom - 1]:
        bottom -= 1

    left = 0
    while left < w and col_bar[left]:
        left += 1
    right = w
    while right > left and col_bar[right - 1]:
        right -= 1

    new_w, new_h = right - left, bottom - top
    cropped = False
    if new_w >= max(16, int(w * 0.25)) and new_h >= max(16, int(h * 0.40)):
        trimmed_x = (w - new_w) >= max(4, int(w * 0.04))
        trimmed_y = (h - new_h) >= max(4, int(h * 0.04))
        if trimmed_x or trimmed_y:
            rgb = rgb.crop((left, top, right, bottom))
            cropped = True

    # YouTube embeds 9:16 vertical Shorts thumbnails inside 16:9 frames with darkened blurred pillarboxes
    # whose RGB mean (~30-50) escapes pure-black bar detection. When orientation is known to be vertical
    # and the image is still landscape, extract the center 9:16 window directly.
    cw_cur, ch_cur = rgb.size
    if orientation == "vertical" and cw_cur > ch_cur:
        target_w = max(16, int(round(ch_cur * 9.0 / 16.0)))
        if target_w < cw_cur:
            x0 = (cw_cur - target_w) // 2
            rgb = rgb.crop((x0, 0, x0 + target_w, ch_cur))
            cropped = True

    return rgb, cropped


def img_feats(path: Path, *, orientation: str | None = None) -> dict[str, Any] | None:
    try:
        im = Image.open(path).convert("RGB")
        active, cropped = crop_active_region(im, orientation=orientation)
        active.thumbnail((320, 320))
        a = np.asarray(active).astype(float) / 255.0
        hsv = np.asarray(active.convert("HSV")).astype(float) / 255.0
        gray = a.mean(axis=2)
        gx = np.abs(np.diff(gray, axis=1)).mean()
        gy = np.abs(np.diff(gray, axis=0)).mean()
        hue = hsv[..., 0]
        warm = float(((hue < 0.12) | (hue > 0.92)).mean())
        return {
            "bright": float(gray.mean()),
            "contrast": float(gray.std()),
            "sat": float(hsv[..., 1].mean()),
            "edge": float(gx + gy),
            "warm": warm,
            "dark": float((gray < 0.2).mean()),
            "aspect": round(active.size[0] / max(1, active.size[1]), 3),
            "cropped_bars": cropped,
        }
    except Exception:
        return None


def avg(xs: list[Any]) -> float | None:
    vals = [x for x in xs if x is not None]
    return round(sum(vals) / len(vals), 3) if vals else None


def _summarize_thumbs(rs: list[dict[str, Any]], genre: str) -> dict[str, Any]:
    imf = [img_feats(ROOT / genre / "thumbs" / f"{r['id']}.jpg", orientation=r.get("orientation")) for r in rs]
    imf = [x for x in imf if x]
    if not imf:
        return {"n": 0}
    return {
        "n": len(imf),
        "cropped_bars_n": sum(1 for x in imf if x["cropped_bars"]),
        **{k: avg([x[k] for x in imf]) for k in ("bright", "contrast", "sat", "edge", "warm", "dark")},
    }


def cmd_stats() -> None:
    out = [
        "# 장르별 통계 (자동 산출 — 원어 제목 · 방향 분리 · 여백 제거)\n",
        "제목·썸네일의 **관찰 통계**이며 클릭률 인과가 아니다. 표본은 검색 노출 상위(인기 편향)이며, 썸네일 통계는 검은 레터박스·필러박스를 제거한 활성 영역 기준이다.\n",
    ]
    for g in collect.load_cfg()["genres"]:
        rs = recs(g)
        if not rs:
            continue
        long_rs = [r for r in rs if r.get("format") == "long"]
        short_rs = [r for r in rs if r.get("format") == "short"]
        vert_rs = [r for r in rs if r.get("orientation") == "vertical"]
        horiz_rs = [r for r in rs if r.get("orientation") == "horizontal"]
        native_rs = [r for r in rs if r.get("title_source") == "oembed_native"]

        # Channel diversity
        ch_counts: dict[str, int] = {}
        for r in rs:
            ck = (r.get("uploader") or "").strip().lower() or r["id"]
            ch_counts[ck] = ch_counts.get(ck, 0) + 1
        top3_share = round(sum(sorted(ch_counts.values(), reverse=True)[:3]) / max(1, len(rs)), 3)

        # Title stats strictly on native titles when available
        title_pool = native_rs if native_rs else rs
        tf = [title_feats(r["title"]) for r in title_pool]
        words: dict[str, int] = {}
        for r in title_pool:
            for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", r["title"] or ""):
                words[w.lower()] = words.get(w.lower(), 0) + 1
        top = sorted(words.items(), key=lambda kv: -kv[1])[:15]

        thumb_all = _summarize_thumbs(rs, g)
        thumb_long = _summarize_thumbs(long_rs, g)
        thumb_short = _summarize_thumbs(short_rs, g)

        s = {
            "n": len(rs),
            "long": len(long_rs),
            "short": len(short_rs),
            "vertical": len(vert_rs),
            "horizontal": len(horiz_rs),
            "short_vertical": sum(1 for r in short_rs if r.get("orientation") == "vertical"),
            "oembed_native_n": len(native_rs),
            "oembed_native_ratio": round(len(native_rs) / max(1, len(rs)), 3),
            "unique_channels": len(ch_counts),
            "top3_channel_share": top3_share,
            "title_len_median": st.median([x["len"] for x in tf]),
            "title_digit": avg([x["digit"] for x in tf]),
            "title_brackets": avg([x["brk"] for x in tf]),
            "title_hashtag": avg([x["hash"] for x in tf]),
            "title_question": avg([x["q"] for x in tf]),
            "title_exclaim": avg([x["ex"] for x in tf]),
            "title_emoji": avg([x["emoji"] for x in tf]),
            "title_hangul_ratio": avg([x["hangul"] for x in tf]),
            "top_words": top,
            "thumb": thumb_all,
            "thumb_long": thumb_long,
            "thumb_short": thumb_short,
        }
        (ROOT / g / "_stats.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        out.append(
            f"## {g}\n"
            f"- 표본 {s['n']} (long {s['long']}, short {s['short']} 중 세로 {s['short_vertical']}; 전체 세로 {s['vertical']}, 가로 {s['horizontal']})\n"
            f"- 원어 제목 확인 {s['oembed_native_n']}/{s['n']} ({s['oembed_native_ratio']}) · 고유 채널 {s['unique_channels']}개 (상위 3채널 비중 {s['top3_channel_share']})\n"
            f"- 제목(원어 기준): 길이 중앙값 {s['title_len_median']}자 · 숫자 {s['title_digit']} · 괄호 {s['title_brackets']} · 해시태그 {s['title_hashtag']} · ? {s['title_question']} · ! {s['title_exclaim']} · 이모지 {s['title_emoji']} · 한글비율 {s['title_hangul_ratio']}\n"
            f"- 썸네일 활성영역(여백제거 {thumb_all.get('cropped_bars_n', 0)}/{thumb_all.get('n', 0)}): long={thumb_long} | short={thumb_short}\n"
            f"- 상위 단어: {', '.join(f'{w}({c})' for w, c in top)}\n"
        )
    (ROOT / "_index").mkdir(exist_ok=True)
    (ROOT / "_index" / "stats.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out)[:3500])


def cmd_sheets() -> None:
    W, H, C, R = 320, 180, 4, 5
    for g in collect.load_cfg()["genres"]:
        rs = recs(g)
        if not rs:
            continue
        d = ROOT / g / "sheets"
        d.mkdir(exist_ok=True)
        for old in d.glob("*.jpg"):
            old.unlink()
        for si in range(0, len(rs), C * R):
            chunk = rs[si : si + C * R]
            sheet = Image.new("RGB", (W * C, (H + 14) * R), (20, 20, 20))
            dr = ImageDraw.Draw(sheet)
            for i, r in enumerate(chunk):
                x, y = (i % C) * W, (i // C) * (H + 14)
                try:
                    im = Image.open(ROOT / g / "thumbs" / f"{r['id']}.jpg").convert("RGB").resize((W, H))
                    sheet.paste(im, (x, y + 14))
                except Exception:
                    pass
                o_tag = {"vertical": "V", "horizontal": "H", "square": "SQ"}.get(r.get("orientation") or "", "?")
                f_tag = "L" if r.get("format") == "long" else "S"
                dr.text((x + 3, y + 1), f"{si + i + 1:03d} {r['id']} {f_tag}/{o_tag}", fill=(255, 255, 0))
            sheet.save(d / f"{si // (C * R) + 1:02d}.jpg", quality=82)
        print(g, len(list(d.glob("*.jpg"))), "sheets")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2].startswith("--root="):
        ROOT = Path(sys.argv[2].split("=", 1)[1])
        collect.ROOT = ROOT
    {"stats": cmd_stats, "sheets": cmd_sheets}[sys.argv[1]]()
