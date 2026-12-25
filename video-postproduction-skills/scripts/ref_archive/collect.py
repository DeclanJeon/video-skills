#!/usr/bin/env python3
"""장르별 포스트프로덕션 레퍼런스 수집기 (원어 메타데이터 + 방향 판별 + 썸네일). 영상 본문은 내려받지 않는다.

사용:
  python3 collect.py plan                 # 질의 계획만 출력
  python3 collect.py search [--genre G]   # flucto search 실행 -> _raw/ 캐시 (재실행 시 건너뜀)
  python3 collect.py vertical [--genre G] # vertical_queries로 세로(9:16) 쇼츠 후보 수집 -> <장르>/vertical_raw.json
  python3 collect.py enrich [--genre G]   # YouTube oEmbed로 원어 제목 + 실제 가로/세로 방향 캐시 (_oembed/)
  python3 collect.py select [--genre G]   # 오분류 제외 + 채널당 상한 + 세로 우선 선별 -> <장르>/metadata.jsonl
  python3 collect.py thumbs               # 썸네일 다운로드(재개 가능)
  python3 collect.py frames [--genre G]   # 세로/쇼츠 3프레임 추출 (임시 다운로드 후 영상 삭제)
  python3 collect.py status
저장 루트: --root (기본: 외장 아카이브 20_영상-소재/포스트-레퍼런스-라이브러리)
공개 가시성 != 재사용 권한. 이 아카이브는 비공개 분석용이며 산출물에 복제하지 않는다.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
from pathlib import Path
import subprocess
import time
from typing import Any
import urllib.parse
import urllib.request

ROOT = Path("/run/media/declan/Data/아카이브/20_영상-소재/포스트-레퍼런스-라이브러리")
CFG = Path(__file__).with_name("genres.json")
LONG_MIN_S = 181  # 3분 초과 = long, 이하 short
YTDLP = os.path.expanduser("~/.local/opt/flucto-cli/bin/yt-dlp")


def load_cfg() -> dict[str, Any]:
    return json.loads(CFG.read_text(encoding="utf-8"))


def classify_orientation(width: int | float | None, height: int | float | None) -> str:
    """Classify real video orientation from dimensions (never from duration)."""
    if not width or not height or width <= 0 or height <= 0:
        return "unknown"
    ratio = float(width) / float(height)
    if ratio < 0.9:
        return "vertical"
    if ratio > 1.1:
        return "horizontal"
    return "square"


def _oembed_cache_path(vid: str, root: Path | None = None) -> Path:
    base = (root or ROOT) / "_oembed"
    base.mkdir(parents=True, exist_ok=True)
    return base / f"{vid}.json"


def load_cached_oembed(vid: str, root: Path | None = None) -> dict[str, Any] | None:
    p = (root or ROOT) / "_oembed" / f"{vid}.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def fetch_oembed(vid: str, url: str | None = None, *, root: Path | None = None, refresh: bool = False) -> dict[str, Any]:
    """Fetch original native title and real aspect/orientation via YouTube oEmbed (cached)."""
    cp = _oembed_cache_path(vid, root)
    if not refresh and cp.is_file():
        try:
            cached = json.loads(cp.read_text(encoding="utf-8"))
            if cached.get("title_source") == "oembed_native":
                return cached
        except Exception:
            pass

    target_url = url or f"https://www.youtube.com/watch?v={vid}"
    q = urllib.parse.urlencode({"url": target_url, "format": "json"})
    req = urllib.request.Request(
        f"https://www.youtube.com/oembed?{q}",
        headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "ko-KR,ko;q=0.9"},
    )
    try:
        raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
        d = json.loads(raw)
        w = d.get("width")
        h = d.get("height")
        orient = classify_orientation(w, h)
        aspect = round(float(w) / float(h), 3) if w and h else None
        out = {
            "id": vid,
            "title": d.get("title"),
            "author_name": d.get("author_name"),
            "width": w,
            "height": h,
            "orientation": orient,
            "aspect_ratio": aspect,
            "title_source": "oembed_native",
        }
    except Exception as exc:
        out = {
            "id": vid,
            "title": None,
            "author_name": None,
            "width": None,
            "height": None,
            "orientation": "unknown",
            "aspect_ratio": None,
            "title_source": "oembed_failed",
            "error": str(exc)[:120],
        }
    cp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def _matches_exclude(item: dict[str, Any], exclude_keywords: list[str] | tuple[str, ...]) -> bool:
    if not exclude_keywords:
        return False
    hay = " ".join(
        str(item.get(k) or "") for k in ("title", "raw_title", "uploader", "author_name")
    ).lower()
    return any(kw.lower() in hay for kw in exclude_keywords if kw)


def _channel_key(item: dict[str, Any]) -> str:
    ch = str(item.get("uploader") or item.get("author_name") or "").strip().lower()
    return ch if ch else f"__id:{item.get('id', '')}"


def select_candidates(
    items: list[dict[str, Any]],
    *,
    min_views_long: int = 50000,
    min_views_short: int = 100000,
    target_long: int = 70,
    target_short: int = 45,
    max_per_channel_long: int = 3,
    max_per_channel_short: int = 4,
    exclude_keywords: list[str] | tuple[str, ...] = (),
    exclude_ids: list[str] | tuple[str, ...] | set[str] = (),
    shorts_extra: list[dict[str, Any]] | None = None,
    genre: str = "",
) -> list[dict[str, Any]]:
    """Select genre-clean, channel-capped, orientation-aware long & short candidates."""
    excluded = set(exclude_ids)
    filtered = [
        v for v in items
        if v.get("id") and v["id"] not in excluded and not _matches_exclude(v, exclude_keywords)
    ]

    # 1. Long videos (>180s), view-sorted with per-channel cap
    long_pool = sorted(
        [
            v for v in filtered
            if (v.get("duration") or 0) > 180 and (v.get("view_count") or 0) >= min_views_long
        ],
        key=lambda v: -(v.get("view_count") or 0),
    )
    picked_long: list[dict[str, Any]] = []
    long_ch_counts: dict[str, int] = {}
    used_ids: set[str] = set()
    for v in long_pool:
        if len(picked_long) >= target_long:
            break
        ck = _channel_key(v)
        if long_ch_counts.get(ck, 0) >= max_per_channel_long:
            continue
        long_ch_counts[ck] = long_ch_counts.get(ck, 0) + 1
        used_ids.add(v["id"])
        picked_long.append(_normalize_record(v, fmt="long", genre=genre))

    # 2. Short videos (<=180s or channel/vertical shorts), vertical-first with per-channel cap
    short_pool: list[dict[str, Any]] = []
    seen_short: set[str] = set(used_ids)
    for v in filtered:
        if v["id"] in seen_short:
            continue
        dur = v.get("duration")
        views = v.get("view_count") or 0
        if dur is not None and 0 < dur <= 180 and views >= min_views_short:
            seen_short.add(v["id"])
            short_pool.append(v)

    for v in (shorts_extra or []):
        vid = v.get("id")
        if not vid or vid in seen_short or vid in excluded:
            continue
        if _matches_exclude(v, exclude_keywords):
            continue
        seen_short.add(vid)
        short_pool.append(v)

    def _short_rank(v: dict[str, Any]) -> tuple[int, int, int]:
        orient = v.get("orientation") or "unknown"
        is_vert = 0 if orient == "vertical" else (1 if orient == "square" else 2)
        is_shorts_url = 0 if "/shorts/" in str(v.get("originalUrl") or "") else 1
        return (is_vert, is_shorts_url, -(v.get("view_count") or 0))

    short_pool.sort(key=_short_rank)
    picked_short: list[dict[str, Any]] = []
    short_ch_counts: dict[str, int] = {}
    for v in short_pool:
        if len(picked_short) >= target_short:
            break
        ck = _channel_key(v)
        if short_ch_counts.get(ck, 0) >= max_per_channel_short:
            continue
        short_ch_counts[ck] = short_ch_counts.get(ck, 0) + 1
        picked_short.append(_normalize_record(v, fmt="short", genre=genre))

    return picked_long + picked_short


def _normalize_record(v: dict[str, Any], *, fmt: str, genre: str) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "id": v.get("id"),
        "title": v.get("title"),
        "uploader": v.get("uploader") or v.get("author_name"),
        "view_count": v.get("view_count"),
        "duration": v.get("duration"),
        "timestamp": v.get("timestamp"),
        "originalUrl": v.get("originalUrl") or f"https://www.youtube.com/watch?v={v.get('id')}",
        "_q": v.get("_q"),
        "format": fmt,
        "orientation": v.get("orientation") or "unknown",
        "aspect_ratio": v.get("aspect_ratio"),
        "title_source": v.get("title_source") or "raw_search",
        "genre": genre or v.get("genre") or "",
    }
    if v.get("raw_title") and v.get("raw_title") != rec["title"]:
        rec["raw_title"] = v["raw_title"]
    return rec


def _apply_oembed(v: dict[str, Any], root: Path | None = None) -> dict[str, Any]:
    vid = v.get("id")
    if not vid:
        return v
    oe = load_cached_oembed(vid, root)
    if not oe or oe.get("title_source") != "oembed_native":
        return v
    out = dict(v)
    if oe.get("title") and oe["title"] != out.get("title"):
        out.setdefault("raw_title", out.get("title"))
        out["title"] = oe["title"]
    if oe.get("author_name") and not out.get("uploader"):
        out["uploader"] = oe["author_name"]
    out["orientation"] = oe.get("orientation") or "unknown"
    out["aspect_ratio"] = oe.get("aspect_ratio")
    out["title_source"] = "oembed_native"
    return out


def run_search(q: str, limit: int) -> dict[str, Any]:
    r = subprocess.run(
        ["flucto", "search", q, "--platform", "youtube", "--limit", str(limit), "--json"],
        capture_output=True, text=True, timeout=120,
    )
    return json.loads(r.stdout)


def cmd_plan(a: argparse.Namespace) -> None:
    cfg = load_cfg()
    for g, c in cfg["genres"].items():
        vq = len(c.get("vertical_queries") or [])
        ex = len(c.get("exclude_keywords") or [])
        print(f"{g:22s} {c['label']:24s} queries={len(c['queries'])} vq={vq} excl={ex}")


def cmd_search(a: argparse.Namespace) -> None:
    cfg = load_cfg()
    raw = ROOT / "_raw"
    raw.mkdir(parents=True, exist_ok=True)
    jobs = []
    for g, c in cfg["genres"].items():
        if a.genre and g != a.genre:
            continue
        for i, q in enumerate(c["queries"]):
            out = raw / f"{g}__{i}.json"
            if out.exists() and out.stat().st_size > 50:
                continue
            jobs.append((g, i, q, out))

    def work(j: tuple[str, int, str, Path]) -> tuple[str, str, Any]:
        g, i, q, out = j
        err = ""
        for _ in range(2):
            try:
                d = run_search(q, cfg["limit_per_query"])
                d["_genre"] = g
                d["_q"] = q
                out.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
                return (g, q, len(d.get("videos", [])))
            except Exception as e:
                err = str(e)[:80]
                time.sleep(3)
        return (g, q, f"FAIL {err}")

    with cf.ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(work, jobs):
            print(r, flush=True)


def ytflat(url: str, end: int) -> list[dict[str, Any]]:
    r = subprocess.run(
        [YTDLP, "--flat-playlist", "-J", "--playlist-end", str(end), url],
        capture_output=True, text=True, timeout=150,
    )
    if r.returncode != 0 or not r.stdout.strip():
        return []
    return json.loads(r.stdout).get("entries", []) or []


def cmd_shorts(a: argparse.Namespace) -> None:
    """장르별 상위 채널(검색 조회수 합)의 /shorts 탭에서 숏폼 후보 수집."""
    cfg = load_cfg()

    def work(g: str) -> tuple[str, Any]:
        out = ROOT / g / "shorts_raw.json"
        if out.exists() and out.stat().st_size > 50 and not a.refresh:
            return (g, "cached")
        agg: dict[str, list[Any]] = {}
        for q in cfg["genres"][g]["queries"][:3]:
            try:
                for e in ytflat(f"ytsearch40:{q}", 40):
                    cu = e.get("channel_url")
                    if cu:
                        agg.setdefault(cu, [e.get("channel"), 0])[1] += e.get("view_count") or 0
            except Exception:
                pass
        chans = sorted(agg.items(), key=lambda kv: -kv[1][1])[: a.channels]
        res = []
        for cu, (name, _) in chans:
            try:
                for e in ytflat(cu + "/shorts", a.per_channel):
                    res.append({
                        "id": e["id"],
                        "title": e.get("title"),
                        "uploader": name,
                        "channel_url": cu,
                        "originalUrl": "https://www.youtube.com/shorts/" + e["id"],
                        "_q": "channel-shorts",
                    })
            except Exception:
                pass
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        return (g, len(res))

    genres = [g for g in cfg["genres"] if not a.genre or g == a.genre]
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(work, genres):
            print(r, flush=True)


def cmd_vertical(a: argparse.Namespace) -> None:
    """vertical_queries로 실제 9:16 세로 쇼츠 후보를 검색·방향 검증해 <장르>/vertical_raw.json에 저장."""
    cfg = load_cfg()
    genres = [g for g in cfg["genres"] if not a.genre or g == a.genre]
    for g in genres:
        vqs = cfg["genres"][g].get("vertical_queries") or []
        if not vqs:
            continue
        out = ROOT / g / "vertical_raw.json"
        if out.exists() and out.stat().st_size > 50 and not a.refresh:
            print(g, "cached")
            continue
        seen: set[str] = set()
        raw_cands: list[dict[str, Any]] = []
        for q in vqs:
            for e in ytflat(f"ytsearch30:{q}", 30):
                vid = e.get("id")
                if not vid or vid in seen:
                    continue
                dur = e.get("duration")
                if dur is not None and dur > 180:
                    continue
                seen.add(vid)
                raw_cands.append({
                    "id": vid,
                    "title": e.get("title"),
                    "uploader": e.get("channel") or e.get("uploader"),
                    "view_count": e.get("view_count"),
                    "duration": dur,
                    "originalUrl": f"https://www.youtube.com/shorts/{vid}",
                    "_q": f"vertical:{q}",
                })

        # Verify orientation & native title via oEmbed in parallel
        def check(item: dict[str, Any]) -> dict[str, Any]:
            oe = fetch_oembed(item["id"], item["originalUrl"], root=ROOT)
            merged = dict(item)
            if oe.get("title_source") == "oembed_native":
                if oe.get("title"):
                    merged.setdefault("raw_title", merged.get("title"))
                    merged["title"] = oe["title"]
                if oe.get("author_name") and not merged.get("uploader"):
                    merged["uploader"] = oe["author_name"]
                merged["orientation"] = oe["orientation"]
                merged["aspect_ratio"] = oe["aspect_ratio"]
                merged["title_source"] = "oembed_native"
            return merged

        verified: list[dict[str, Any]] = []
        with cf.ThreadPoolExecutor(max(8, a.workers)) as ex:
            for item in ex.map(check, raw_cands):
                if item.get("orientation") == "vertical":
                    verified.append(item)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(verified, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{g:22s} searched={len(raw_cands)} verified_vertical={len(verified)}", flush=True)


def _iter_genre_raw_items(g: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    raw = ROOT / "_raw"
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    for f in sorted(raw.glob(f"{g}__*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for v in d.get("videos", []):
            vid = v.get("id")
            if not vid or vid in seen:
                continue
            seen.add(vid)
            v = dict(v)
            v["_q"] = d.get("_q")
            items.append(v)

    extra: list[dict[str, Any]] = []
    for fname, default_q in (("vertical_raw.json", "vertical-search"), ("shorts_raw.json", "channel-shorts")):
        p = ROOT / g / fname
        if not p.exists():
            continue
        for v in json.loads(p.read_text(encoding="utf-8")):
            vid = v.get("id")
            if not vid:
                continue
            v = dict(v)
            v.setdefault("_q", default_q)
            v.setdefault("originalUrl", f"https://www.youtube.com/shorts/{vid}")
            extra.append(v)
    return items, extra


def cmd_enrich(a: argparse.Namespace) -> None:
    """후보·선별 영상들의 원어 제목과 실제 방향(vertical/horizontal)을 YouTube oEmbed로 캐시한다."""
    cfg = load_cfg()
    genres = [g for g in cfg["genres"] if not a.genre or g == a.genre]
    todo: dict[str, str] = {}
    for g in genres:
        items, extra = _iter_genre_raw_items(g)
        # Enrich top candidates (long pool + short pool + extras + current metadata)
        c = cfg["genres"][g]
        longs = sorted(
            [v for v in items if (v.get("duration") or 0) > 180 and (v.get("view_count") or 0) >= cfg["min_views_long"]],
            key=lambda v: -(v.get("view_count") or 0),
        )[: cfg["target_long"] * 3]
        shorts = sorted(
            [v for v in items if 0 < (v.get("duration") or 0) <= 180 and (v.get("view_count") or 0) >= cfg["min_views_short"]],
            key=lambda v: -(v.get("view_count") or 0),
        )[: cfg["target_short"] * 3]
        for v in longs + shorts + extra:
            vid = v.get("id")
            if vid and vid not in todo:
                url = v.get("originalUrl") or f"https://www.youtube.com/watch?v={vid}"
                todo[vid] = url
        meta_p = ROOT / g / "metadata.jsonl"
        if meta_p.exists():
            for l in meta_p.read_text(encoding="utf-8").splitlines():
                if not l.strip():
                    continue
                r = json.loads(l)
                if r.get("id") and r["id"] not in todo:
                    todo[r["id"]] = r.get("originalUrl") or f"https://www.youtube.com/watch?v={r['id']}"

    need = [
        (vid, url)
        for vid, url in todo.items()
        if a.refresh or not (load_cached_oembed(vid, ROOT) or {}).get("title_source") == "oembed_native"
    ]
    print(f"oembed pool={len(todo)} need_fetch={len(need)}", flush=True)
    ok = fail = 0
    with cf.ThreadPoolExecutor(max(10, a.workers)) as ex:
        for res in ex.map(lambda kv: fetch_oembed(kv[0], kv[1], root=ROOT, refresh=a.refresh), need):
            if res.get("title_source") == "oembed_native":
                ok += 1
            else:
                fail += 1
    print(f"oembed done: ok={ok} fail={fail}", flush=True)


def cmd_select(a: argparse.Namespace) -> None:
    cfg = load_cfg()
    max_ch_l = int(cfg.get("max_per_channel_long", 3))
    max_ch_s = int(cfg.get("max_per_channel_short", 4))
    genres = [g for g in cfg["genres"] if not a.genre or g == a.genre]

    for g in genres:
        c = cfg["genres"][g]
        items, extra = _iter_genre_raw_items(g)
        items = [_apply_oembed(v, ROOT) for v in items]
        extra = [_apply_oembed(v, ROOT) for v in extra]

        pick = select_candidates(
            items,
            min_views_long=cfg["min_views_long"],
            min_views_short=cfg["min_views_short"],
            target_long=cfg["target_long"],
            target_short=cfg["target_short"],
            max_per_channel_long=int(c.get("max_per_channel_long", max_ch_l)),
            max_per_channel_short=int(c.get("max_per_channel_short", max_ch_s)),
            exclude_keywords=c.get("exclude_keywords") or (),
            exclude_ids=c.get("exclude_ids") or (),
            shorts_extra=extra,
            genre=g,
        )
        gd = ROOT / g
        gd.mkdir(parents=True, exist_ok=True)
        with open(gd / "metadata.jsonl", "w", encoding="utf-8") as fh:
            for rec in pick:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

        n_long = sum(1 for r in pick if r["format"] == "long")
        n_short = sum(1 for r in pick if r["format"] == "short")
        n_vert = sum(1 for r in pick if r["orientation"] == "vertical")
        n_native = sum(1 for r in pick if r["title_source"] == "oembed_native")
        n_ch = len({_channel_key(r) for r in pick})
        print(
            f"{g:22s} picked={len(pick):3d} (L={n_long:2d} S={n_short:2d} V={n_vert:2d}) "
            f"native={n_native:3d} channels={n_ch:2d}"
        )


def fetch_thumb(rec: dict[str, Any]) -> str:
    out = ROOT / rec["genre"] / "thumbs" / f"{rec['id']}.jpg"
    if out.exists() and out.stat().st_size > 1000:
        return "skip"
    out.parent.mkdir(parents=True, exist_ok=True)
    for name in ("maxresdefault", "hqdefault"):
        try:
            req = urllib.request.Request(
                f"https://i.ytimg.com/vi/{rec['id']}/{name}.jpg",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            data = urllib.request.urlopen(req, timeout=20).read()
            if len(data) > 2000:
                out.write_bytes(data)
                return name
        except Exception:
            continue
    return "FAIL"


def cmd_thumbs(a: argparse.Namespace) -> None:
    recs = []
    for g in load_cfg()["genres"]:
        if a.genre and g != a.genre:
            continue
        p = ROOT / g / "metadata.jsonl"
        if p.exists():
            recs += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    stats: dict[str, int] = {}
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(fetch_thumb, recs):
            stats[r] = stats.get(r, 0) + 1
    print(stats)


def grab_frames(rec: dict[str, Any]) -> str:
    """숏폼 1건: 저해상도(<=480p)로 임시 다운로드 -> 3프레임 추출 -> 영상 삭제. 프레임만 보관."""
    import glob
    import tempfile

    outd = ROOT / rec["genre"] / "frames" / rec["id"]
    if outd.exists() and len(list(outd.glob("*.jpg"))) >= 3:
        return "skip"
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(
            [
                YTDLP, "-f", "bv*[height<=480]/b[height<=480]/worst",
                "-S", "res:480", "-o", td + "/v.%(ext)s", "--no-playlist", "--quiet",
                rec["originalUrl"],
            ],
            capture_output=True, text=True, timeout=150,
        )
        vids = glob.glob(td + "/v.*")
        if not vids:
            return "FAIL dl"
        pr = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "format=duration:stream=width,height",
                "-of", "json", vids[0],
            ],
            capture_output=True, text=True,
        )
        try:
            info = json.loads(pr.stdout)
            dur = float(info["format"]["duration"])
            vs = info["streams"][0]
            vw, vh = int(vs["width"]), int(vs["height"])
        except Exception:
            return "FAIL probe"
        outd.mkdir(parents=True, exist_ok=True)
        for i, f in enumerate((0.15, 0.5, 0.85)):
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error", "-ss", f"{dur * f:.2f}",
                    "-i", vids[0], "-frames:v", "1", "-q:v", "3", str(outd / f"{i}.jpg"),
                ],
                timeout=60,
            )
        (outd / "info.json").write_text(
            json.dumps(
                {
                    "id": rec["id"],
                    "title": rec["title"],
                    "duration": dur,
                    "width": vw,
                    "height": vh,
                    "orientation": classify_orientation(vw, vh),
                    "url": rec["originalUrl"],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    return "ok"


def cmd_frames(a: argparse.Namespace) -> None:
    recs = []
    for g in load_cfg()["genres"]:
        if a.genre and g != a.genre:
            continue
        p = ROOT / g / "metadata.jsonl"
        if not p.exists():
            continue
        rs = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        shorts = [r for r in rs if r["format"] == "short"]
        if a.vertical_only:
            shorts = [r for r in shorts if r.get("orientation") == "vertical"]
        recs += shorts[: a.per_genre]
    stats: dict[str, int] = {}
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(lambda r: _safe(grab_frames, r), recs):
            k = r.split()[0] + (" " + r.split()[1] if r.startswith("FAIL") else "")
            stats[k] = stats.get(k, 0) + 1
            print(stats, flush=True)


def _safe(f: Any, r: Any) -> str:
    try:
        return f(r)
    except Exception:
        return "FAIL exc"


def cmd_status(a: argparse.Namespace) -> None:
    tot = tot_v = tot_native = 0
    for g in load_cfg()["genres"]:
        p = ROOT / g / "metadata.jsonl"
        rs = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []
        n = len(rs)
        v = sum(1 for r in rs if r.get("orientation") == "vertical")
        h = sum(1 for r in rs if r.get("orientation") == "horizontal")
        nt = sum(1 for r in rs if r.get("title_source") == "oembed_native")
        t = len(list((ROOT / g / "thumbs").glob("*.jpg"))) if (ROOT / g / "thumbs").exists() else 0
        tot += n
        tot_v += v
        tot_native += nt
        print(f"{g:22s} meta={n:3d} V={v:2d} H={h:3d} native={nt:3d} thumbs={t:3d}")
    print(f"total={tot} vertical={tot_v} native_title={tot_native}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("--genre")
    ap.add_argument("--per-genre", type=int, default=25)
    ap.add_argument("--channels", type=int, default=6)
    ap.add_argument("--per-channel", type=int, default=12)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--vertical-only", action="store_true")
    ap.add_argument("--root")
    a = ap.parse_args()
    if a.root:
        ROOT = Path(a.root)
    globals()["cmd_" + a.cmd](a)
