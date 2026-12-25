#!/usr/bin/env python3
"""장르별 포스트프로덕션 레퍼런스 수집기 (메타데이터 + 썸네일). 영상 본문은 내려받지 않는다.

사용:
  python3 collect.py plan                 # 질의 계획만 출력
  python3 collect.py search [--genre G]   # flucto search 실행 -> _raw/ 캐시 (재실행 시 건너뜀)
  python3 collect.py select               # 장르별 상위 N 선별 -> <장르>/metadata.jsonl
  python3 collect.py thumbs               # 썸네일 다운로드(재개 가능)
  python3 collect.py status
저장 루트: --root (기본: 외장 아카이브 20_영상-소재/포스트-레퍼런스-라이브러리)
공개 가시성 != 재사용 권한. 이 아카이브는 비공개 분석용이며 산출물에 복제하지 않는다.
"""
import argparse, json, os, subprocess, sys, time, urllib.request, concurrent.futures as cf
from pathlib import Path

ROOT = Path("/run/media/declan/Data/아카이브/20_영상-소재/포스트-레퍼런스-라이브러리")
CFG = Path(__file__).with_name("genres.json")
LONG_MIN_S = 181  # 3분 초과 = long, 이하 shorts/short-form 취급 기준은 duration<=180


def load_cfg():
    return json.loads(CFG.read_text())


def run_search(q, limit):
    r = subprocess.run(["flucto", "search", q, "--platform", "youtube", "--limit", str(limit), "--json"],
                       capture_output=True, text=True, timeout=120)
    return json.loads(r.stdout)


def cmd_plan(a):
    for g, c in load_cfg()["genres"].items():
        print(g, c["label"], len(c["queries"]), "queries")


def cmd_search(a):
    cfg = load_cfg(); raw = ROOT / "_raw"; raw.mkdir(parents=True, exist_ok=True)
    jobs = []
    for g, c in cfg["genres"].items():
        if a.genre and g != a.genre: continue
        for i, q in enumerate(c["queries"]):
            out = raw / f"{g}__{i}.json"
            if out.exists() and out.stat().st_size > 50: continue
            jobs.append((g, i, q, out))
    def work(j):
        g, i, q, out = j
        for attempt in range(2):
            try:
                d = run_search(q, cfg["limit_per_query"]); d["_genre"] = g; d["_q"] = q
                out.write_text(json.dumps(d, ensure_ascii=False)); return (g, q, len(d.get("videos", [])))
            except Exception as e:
                err = str(e)[:80]; time.sleep(3)
        return (g, q, f"FAIL {err}")
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(work, jobs): print(r, flush=True)


YTDLP = os.path.expanduser("~/.local/opt/flucto-cli/bin/yt-dlp")


def ytflat(url, end):
    r = subprocess.run([YTDLP, "--flat-playlist", "-J", "--playlist-end", str(end), url], capture_output=True, text=True, timeout=150)
    return json.loads(r.stdout).get("entries", [])


def cmd_shorts(a):
    """장르별 상위 채널(검색 조회수 합)의 /shorts 탭에서 숏폼 후보 수집 (최신순, 조회수 미확인)."""
    cfg = load_cfg()
    def work(g):
        out = ROOT / g / "shorts_raw.json"
        if out.exists() and out.stat().st_size > 50: return (g, "cached")
        agg = {}
        for q in cfg["genres"][g]["queries"][:3]:
            try:
                for e in ytflat(f"ytsearch40:{q}", 40):
                    cu = e.get("channel_url")
                    if cu: agg.setdefault(cu, [e.get("channel"), 0])[1] += e.get("view_count") or 0
            except Exception: pass
        chans = sorted(agg.items(), key=lambda kv: -kv[1][1])[:a.channels]
        res = []
        for cu, (name, _) in chans:
            try:
                for e in ytflat(cu + "/shorts", a.per_channel):
                    res.append({"id": e["id"], "title": e.get("title"), "uploader": name, "channel_url": cu, "originalUrl": "https://www.youtube.com/shorts/" + e["id"]})
            except Exception: pass
        out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(res, ensure_ascii=False)); return (g, len(res))
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(work, [g for g in cfg["genres"] if not a.genre or g == a.genre]): print(r, flush=True)


def cmd_select(a):
    cfg = load_cfg(); raw = ROOT / "_raw"; sel = {}
    for g, c in cfg["genres"].items():
        seen, items = set(), []
        for f in sorted(raw.glob(f"{g}__*.json")):
            d = json.loads(f.read_text())
            for v in d.get("videos", []):
                vid = v.get("id")
                if not vid or vid in seen: continue
                seen.add(vid); v["_q"] = d["_q"]; items.append(v)
        longs = sorted([v for v in items if (v.get("duration") or 0) > 180 and (v.get("view_count") or 0) >= cfg["min_views_long"]], key=lambda v: -(v.get("view_count") or 0))
        shorts = sorted([v for v in items if 0 < (v.get("duration") or 0) <= 180 and (v.get("view_count") or 0) >= cfg["min_views_short"]], key=lambda v: -(v.get("view_count") or 0))
        pick = longs[: cfg["target_long"]] + shorts[: cfg["target_short"]]
        sr = ROOT / g / "shorts_raw.json"
        if sr.exists():
            have = {v["id"] for v in pick}; extra = []
            for v in json.loads(sr.read_text()):
                if v["id"] in have: continue
                have.add(v["id"]); v.update(duration=None, view_count=None, timestamp=None, _q="channel-shorts"); extra.append(v)
            need = max(0, cfg["target_short"] - len(shorts[: cfg["target_short"]]))
            pick += extra[: need + 0]
        gd = ROOT / g; gd.mkdir(parents=True, exist_ok=True)
        with open(gd / "metadata.jsonl", "w") as fh:
            for v in pick:
                rec = {k: v.get(k) for k in ("id", "title", "uploader", "view_count", "duration", "timestamp", "originalUrl", "_q")}
                rec["format"] = "long" if (v.get("duration") or 0) > 180 else "short"
                rec["genre"] = g
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(g, "candidates", len(items), "long", len(longs), "short", len(shorts), "picked", len(pick))


def fetch_thumb(rec):
    out = ROOT / rec["genre"] / "thumbs" / f"{rec['id']}.jpg"
    if out.exists() and out.stat().st_size > 1000: return "skip"
    out.parent.mkdir(parents=True, exist_ok=True)
    for name in ("maxresdefault", "hqdefault"):
        try:
            req = urllib.request.Request(f"https://i.ytimg.com/vi/{rec['id']}/{name}.jpg", headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=20).read()
            if len(data) > 2000:
                out.write_bytes(data); return name
        except Exception:
            continue
    return "FAIL"


def cmd_thumbs(a):
    recs = []
    for g in load_cfg()["genres"]:
        p = ROOT / g / "metadata.jsonl"
        if p.exists(): recs += [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    stats = {}
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(fetch_thumb, recs): stats[r] = stats.get(r, 0) + 1
    print(stats)


def grab_frames(rec):
    """숏폼 1건: 저해상도(<=480p, 무음)로 임시 다운로드 -> 3프레임 추출 -> 영상 삭제. 프레임만 보관."""
    import tempfile, glob
    outd = ROOT / rec["genre"] / "frames" / rec["id"]
    if outd.exists() and len(list(outd.glob("*.jpg"))) >= 3: return "skip"
    with tempfile.TemporaryDirectory() as td:
        r = subprocess.run([YTDLP, "-f", "bv*[height<=480]/b[height<=480]/worst", "--no-audio" if False else "-S", "res:480", "-o", td + "/v.%(ext)s", "--no-playlist", "--quiet", rec["originalUrl"]], capture_output=True, text=True, timeout=150)
        vids = glob.glob(td + "/v.*")
        if not vids: return "FAIL dl"
        pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", vids[0]], capture_output=True, text=True)
        try: dur = float(pr.stdout.strip())
        except Exception: return "FAIL probe"
        outd.mkdir(parents=True, exist_ok=True)
        for i, f in enumerate((0.15, 0.5, 0.85)):
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{dur*f:.2f}", "-i", vids[0], "-frames:v", "1", "-q:v", "3", str(outd / f"{i}.jpg")], timeout=60)
        (outd / "info.json").write_text(json.dumps({"id": rec["id"], "title": rec["title"], "duration": dur, "url": rec["originalUrl"]}, ensure_ascii=False))
    return "ok"


def cmd_frames(a):
    recs = []
    for g in load_cfg()["genres"]:
        p = ROOT / g / "metadata.jsonl"
        if not p.exists(): continue
        rs = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
        recs += [r for r in rs if r["format"] == "short"][: a.per_genre]
    stats = {}
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(lambda r: _safe(grab_frames, r), recs):
            k = r.split()[0] + (" " + r.split()[1] if r.startswith("FAIL") else ""); stats[k] = stats.get(k, 0) + 1; print(stats, flush=True)


def _safe(f, r):
    try: return f(r)
    except Exception as e: return "FAIL exc"


def cmd_status(a):
    tot = 0
    for g in load_cfg()["genres"]:
        p = ROOT / g / "metadata.jsonl"; n = len(p.read_text().splitlines()) if p.exists() else 0
        t = len(list((ROOT / g / "thumbs").glob("*.jpg"))) if (ROOT / g / "thumbs").exists() else 0
        tot += n; print(f"{g:20s} meta={n:4d} thumbs={t:4d}")
    print("total", tot)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--genre"); ap.add_argument("--per-genre", type=int, default=25); ap.add_argument("--channels", type=int, default=6); ap.add_argument("--per-channel", type=int, default=12); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--root")
    a = ap.parse_args()
    if a.root: ROOT = Path(a.root)
    globals()["cmd_" + a.cmd](a)
