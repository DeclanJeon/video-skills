#!/usr/bin/env python3
"""Reproducible YouTube Shorts collection for corpus studies (DES-62 §3.2). Metadata first, downloads only when approved.

  list      candidates from hashtag /shorts tabs (metadata only, no media)
  enrich    add duration/title/uploader for candidates (one metadata call each, capped)
  select    seeded stratified sample: route x length bucket, per-stratum minimum, shortfalls reported
  download  fetch the selected videos (<=N p) - refuses to run without --approved (the G-DL gate)

Originals belong outside the repository (default ~/Documents/research/); the repo keeps only derived numbers and the manifest.
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Callable

Runner = Callable[[list], tuple]  # cmd -> (returncode, stdout, stderr)
BUCKETS = (("15-25", 15, 25), ("25-45", 25, 45), ("45-60", 45, 60))
BIAS_NOTES = ["candidates come from hashtag tab ranking (exposure bias, survivor bias)",
              "AI-generated vs live-action is not distinguished at collection time",
              "downloads are capped resolution; caption/face reading needs a separate >=720p sample"]


def default_runner(cmd: list) -> tuple:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    except subprocess.TimeoutExpired:          # one stalled video must not abort a batch: report it as a failure (rc 124, the `timeout` convention)
        return 124, "", "timed out after 240 s"
    return p.returncode, p.stdout, p.stderr


def yt_dlp_path() -> str:
    found = shutil.which("yt-dlp")
    if found:
        return found
    fallback = Path.home() / ".local/opt/flucto-cli/bin/yt-dlp"
    if fallback.is_file():
        return str(fallback)
    raise FileNotFoundError("yt-dlp not found (install it or put it on PATH)")


def length_bucket(duration: float | None) -> str | None:
    if duration is None:
        return None
    for name, lo, hi in BUCKETS:
        if lo <= duration < hi or (name == "45-60" and duration == hi):
            return name
    return None


def hashtag_url(tag: str) -> str:
    return f"https://www.youtube.com/hashtag/{urllib.parse.quote(tag.lstrip('#'))}/shorts"


def list_hashtag(run: Runner, yt: str, tag: str, limit: int = 40) -> list[dict]:
    rc, out, _ = run([yt, "--flat-playlist", "-J", "--no-warnings", "--playlist-end", str(limit), hashtag_url(tag)])
    if rc != 0 or not out.strip():
        return []
    try:
        entries = json.loads(out).get("entries", [])
    except ValueError:
        return []
    return [{"id": e["id"], "tag": tag.lstrip("#"), "title": e.get("title"), "duration": e.get("duration")} for e in entries if e.get("id")]


def enrich(run: Runner, yt: str, row: dict) -> dict:
    rc, out, _ = run([yt, "--skip-download", "-J", "--no-warnings", f"https://www.youtube.com/shorts/{row['id']}"])
    if rc != 0:
        return {**row, "enrich_error": True}
    try:
        d = json.loads(out)
    except ValueError:
        return {**row, "enrich_error": True}
    return {**row, "title": d.get("title") or row.get("title"), "duration": d.get("duration"), "uploader": d.get("uploader"),
            "view_count": d.get("view_count"), "upload_date": d.get("upload_date")}


def stratified_sample(rows: list[dict], per_stratum: int, seed: int, route_key: str = "tag") -> tuple[list[dict], dict]:
    """Group by (route, length bucket); sample up to `per_stratum` per group with a seeded RNG. Rows without a usable
    duration are excluded, never guessed. Returns (selected, shortfall) where shortfall maps stratum -> missing count."""
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        b = length_bucket(r.get("duration"))
        if b and not r.get("enrich_error"):
            groups.setdefault((r[route_key], b), []).append(r)
    rng = random.Random(seed)
    selected, shortfall = [], {}
    for key in sorted(groups):
        pool = sorted(groups[key], key=lambda r: r["id"])      # sort first: the sample must not depend on input order
        take = rng.sample(pool, min(per_stratum, len(pool)))
        selected += [{**r, "stratum": f"{key[0]}|{key[1]}"} for r in take]
        if len(pool) < per_stratum:
            shortfall[f"{key[0]}|{key[1]}"] = per_stratum - len(pool)
    return selected, shortfall


def build_manifest(selected: list[dict], shortfall: dict, *, seed: int, per_stratum: int, tags: list[str], now: float | None = None) -> dict:
    strata: dict[str, int] = {}
    for r in selected:
        strata[r["stratum"]] = strata.get(r["stratum"], 0) + 1
    return {"format": "short-corpus-selection/1", "seed": seed, "per_stratum": per_stratum, "tags": tags,
            "collected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now if now is not None else time.time())),
            "n_selected": len(selected), "strata": strata, "shortfall": shortfall, "bias_notes": BIAS_NOTES,
            "selected": [{k: r.get(k) for k in ("id", "tag", "title", "duration", "uploader", "view_count", "stratum")} for r in selected]}


def download(run: Runner, yt: str, vid: str, out_dir: Path, max_height: int = 480, approved: bool = False) -> str:
    if not approved:
        raise PermissionError("downloading media needs explicit approval (G-DL): pass approved=True / --approved")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{vid}.mp4"
    if target.exists():
        return "exists"
    fmt = f"best[height<={max_height}][ext=mp4]/best[height<={max_height}]/worst"
    rc, _, err = run([yt, "-f", fmt, "--no-warnings", "-o", str(out_dir / f"{vid}.%(ext)s"), f"https://www.youtube.com/shorts/{vid}"])
    return "ok" if rc == 0 and target.exists() else "failed"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--tags", nargs="+", required=True); p.add_argument("--limit", type=int, default=40); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("enrich"); p.add_argument("--candidates", type=Path, required=True); p.add_argument("--max", type=int, default=300); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("select"); p.add_argument("--candidates", type=Path, required=True); p.add_argument("--per-stratum", type=int, default=8)
    p.add_argument("--seed", type=int, required=True); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("download"); p.add_argument("--manifest", type=Path, required=True); p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--max-height", type=int, default=480); p.add_argument("--approved", action="store_true", help="the G-DL approval is given")
    a = ap.parse_args(argv)
    yt = yt_dlp_path()
    if a.cmd == "list":
        rows = [r for t in a.tags for r in list_hashtag(default_runner, yt, t, a.limit)]
        a.out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(rows)} candidates -> {a.out}")
    elif a.cmd == "enrich":
        rows = json.loads(a.candidates.read_text(encoding="utf-8"))
        done = [enrich(default_runner, yt, r) if r.get("duration") is None else r for r in rows[: a.max]]
        a.out.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(done)} rows, {sum(1 for r in done if r.get('enrich_error'))} errors -> {a.out}")
    elif a.cmd == "select":
        rows = json.loads(a.candidates.read_text(encoding="utf-8"))
        sel, short = stratified_sample(rows, a.per_stratum, a.seed)
        manifest = build_manifest(sel, short, seed=a.seed, per_stratum=a.per_stratum, tags=sorted({r["tag"] for r in rows}))
        a.out.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"selected {len(sel)}; shortfall strata: {len(short)} -> {a.out}")
    else:
        try:
            ids = [r["id"] for r in json.loads(a.manifest.read_text(encoding="utf-8"))["selected"]]
            res = [download(default_runner, yt, i, a.out_dir, a.max_height, approved=a.approved) for i in ids]
        except PermissionError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 2
        print({k: res.count(k) for k in set(res)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
