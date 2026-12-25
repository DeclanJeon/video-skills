#!/usr/bin/env python3
"""장르별 레퍼런스 통계(제목·썸네일 특징) + 판독용 콘택트 시트 생성. 네트워크 없음.
  python3 analyze.py stats    # <장르>/_stats.json, 전체 _index/stats.md
  python3 analyze.py sheets   # <장르>/sheets/NN.jpg (20장씩, 4x5)
"""
import json, re, sys, statistics as st
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import collect
ROOT = collect.ROOT


def recs(g):
    p = ROOT / g / "metadata.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def title_feats(t):
    t = t or ""
    return {"len": len(t), "digit": bool(re.search(r"\d", t)), "brk": bool(re.search(r"[\[\(【《]", t)), "hash": "#" in t,
            "q": "?" in t, "ex": "!" in t, "hangul": len(re.findall(r"[가-힣]", t)) / max(1, len(t)),
            "emoji": bool(re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", t)), "tilde": bool(re.search(r"[|ㅣ/]", t))}


def img_feats(path):
    try:
        im = Image.open(path).convert("RGB"); im.thumbnail((320, 320))
        a = np.asarray(im).astype(float) / 255; hsv = np.asarray(im.convert("HSV")).astype(float) / 255
        gray = a.mean(axis=2); gx = np.abs(np.diff(gray, axis=1)).mean(); gy = np.abs(np.diff(gray, axis=0)).mean()
        hue = hsv[..., 0]; warm = float(((hue < 0.12) | (hue > 0.92)).mean())
        return {"bright": float(gray.mean()), "contrast": float(gray.std()), "sat": float(hsv[..., 1].mean()), "edge": float(gx + gy), "warm": warm,
                "dark": float((gray < 0.2).mean()), "aspect": im.size[0] / im.size[1]}
    except Exception:
        return None


def avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 3) if xs else None


def cmd_stats():
    out = ["# 장르별 통계 (자동 산출)\n", "제목·썸네일의 **관찰 통계**이며 클릭률 인과가 아니다. 표본은 검색 노출 상위(인기 편향).\n"]
    allstats = {}
    for g in collect.load_cfg()["genres"]:
        rs = recs(g)
        if not rs: continue
        tf = [title_feats(r["title"]) for r in rs]
        imf = [img_feats(ROOT / g / "thumbs" / f"{r['id']}.jpg") for r in rs]; imf = [x for x in imf if x]
        words = {}
        for r in rs:
            for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", r["title"] or ""):
                words[w.lower()] = words.get(w.lower(), 0) + 1
        top = sorted(words.items(), key=lambda kv: -kv[1])[:15]
        s = {"n": len(rs), "long": sum(r["format"] == "long" for r in rs), "short": sum(r["format"] == "short" for r in rs),
             "title_len_median": st.median([x["len"] for x in tf]), "title_digit": avg([x["digit"] for x in tf]), "title_brackets": avg([x["brk"] for x in tf]),
             "title_hashtag": avg([x["hash"] for x in tf]), "title_question": avg([x["q"] for x in tf]), "title_exclaim": avg([x["ex"] for x in tf]),
             "title_emoji": avg([x["emoji"] for x in tf]), "title_hangul_ratio": avg([x["hangul"] for x in tf]), "top_words": top,
             "thumb": {k: avg([x[k] for x in imf]) for k in ("bright", "contrast", "sat", "edge", "warm", "dark")}, "thumb_n": len(imf)}
        allstats[g] = s; (ROOT / g / "_stats.json").write_text(json.dumps(s, ensure_ascii=False, indent=1))
        out.append(f"## {g}\n- 표본 {s['n']} (long {s['long']}, short {s['short']}), 썸네일 측정 {s['thumb_n']}\n- 제목 길이 중앙값 {s['title_len_median']}자 · 숫자 {s['title_digit']} · 괄호 {s['title_brackets']} · 해시태그 {s['title_hashtag']} · ? {s['title_question']} · ! {s['title_exclaim']} · 이모지 {s['title_emoji']} · 한글비율 {s['title_hangul_ratio']}\n- 썸네일 평균: {s['thumb']}\n- 상위 단어: {', '.join(f'{w}({c})' for w, c in top)}\n")
    (ROOT / "_index").mkdir(exist_ok=True); (ROOT / "_index" / "stats.md").write_text("\n".join(out)); print("\n".join(out)[:3000])


def cmd_sheets():
    W, H, C, R = 320, 180, 4, 5
    for g in collect.load_cfg()["genres"]:
        rs = recs(g)
        if not rs: continue
        d = ROOT / g / "sheets"; d.mkdir(exist_ok=True)
        for si in range(0, len(rs), C * R):
            chunk = rs[si:si + C * R]; sheet = Image.new("RGB", (W * C, (H + 14) * R), (20, 20, 20)); dr = ImageDraw.Draw(sheet)
            for i, r in enumerate(chunk):
                x, y = (i % C) * W, (i // C) * (H + 14)
                try:
                    im = Image.open(ROOT / g / "thumbs" / f"{r['id']}.jpg").convert("RGB").resize((W, H)); sheet.paste(im, (x, y + 14))
                except Exception: pass
                dr.text((x + 3, y + 1), f"{si + i + 1:03d} {r['id']} {r['format']}", fill=(255, 255, 0))
            sheet.save(d / f"{si // (C * R) + 1:02d}.jpg", quality=82)
        print(g, len(list(d.glob('*.jpg'))), "sheets")


if __name__ == "__main__":
    {"stats": cmd_stats, "sheets": cmd_sheets}[sys.argv[1]]()
