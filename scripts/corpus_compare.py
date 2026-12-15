#!/usr/bin/env python3
"""Corpus profile + own-series gap report from reverse-analysis-v1 JSON files.

Descriptive only: the awarded corpus has no non-winning control group, so the
reported medians/bands are observed reference distributions, not causal proof
or a pass/fail criterion.

Usage:
  corpus_compare.py --corpus-dir DIR --own-dir DIR --out-profile PROFILE.json
                    [--out-gap-json GAP.json] --out-md GAP-REPORT.md
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from pathlib import Path

DQP_BEGIN = "<!-- DES-67:DQP:BEGIN -->"
DQP_END = "<!-- DES-67:DQP:END -->"


def _get(d, *keys):
    cur = d
    for key in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


def _shot_count(d):
    sc = _get(d, "rhythm", "shot_count")
    if isinstance(sc, (int, float)) and not isinstance(sc, bool) and sc > 0:
        return sc
    return 0


def _scale_share(d, *classes):
    sc = _shot_count(d)
    if sc <= 0:
        return None
    sm = _get(d, "size_mix")
    if not isinstance(sm, dict):
        sm = {}
    total = 0.0
    for cls in classes:
        val = sm.get(cls, 0)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            total += val
    return total / sc


METRICS = [
    ("asl_s", "rhythm", lambda d: _get(d, "rhythm", "asl_s")),
    ("median_shot_s", "rhythm", lambda d: _get(d, "rhythm", "median_s")),
    ("frac_lt_1s", "rhythm", lambda d: _get(d, "rhythm", "frac_lt_1s")),
    ("frac_lt_2_5s", "rhythm", lambda d: _get(d, "rhythm", "frac_lt_2_5s")),
    ("frac_gt_8s", "rhythm", lambda d: _get(d, "rhythm", "frac_gt_8s")),
    ("cuts_per_min", "rhythm", lambda d: _get(d, "rhythm", "cuts_per_min")),
    ("hook_first_15s_shots", "rhythm", lambda d: _get(d, "rhythm", "hook_first_15s_shots")),
    ("hook_first_15s_asl", "rhythm", lambda d: _get(d, "rhythm", "hook_first_15s_asl")),
    ("cu_only_share", "scale", lambda d: _scale_share(d, "ECU/CU")),
    ("cu_share", "scale", lambda d: _scale_share(d, "ECU/CU", "MCU")),
    ("mcu_share", "scale", lambda d: _scale_share(d, "MCU")),
    ("ws_insert_share", "scale", lambda d: _scale_share(d, "WS/EIS", "NOFACE/insert")),
    ("mean_luma", "color", lambda d: _get(d, "color", "mean_luma")),
    ("mean_sat", "color", lambda d: _get(d, "color", "mean_sat")),
    ("mean_warmth", "color", lambda d: _get(d, "color", "mean_warmth")),
    ("mean_contrast", "color", lambda d: _get(d, "color", "mean_contrast")),
    ("mean_colorfulness", "color", lambda d: _get(d, "color", "mean_colorfulness")),
    ("mean_motion_diff", "motion", lambda d: _get(d, "motion", "mean_diff")),
    ("p90_motion_diff", "motion", lambda d: _get(d, "motion", "p90_diff")),
    ("static_ratio", "motion", lambda d: _get(d, "motion", "static_ratio")),
    ("high_motion_ratio", "motion", lambda d: _get(d, "motion", "high_motion_ratio")),
    ("silence_ratio", "audio", lambda d: _get(d, "audio", "silence_ratio")),
    ("mean_db", "audio", lambda d: _get(d, "audio", "mean_db")),
    ("dynamic_range_db", "audio", lambda d: _get(d, "audio", "dynamic_range_db")),
    ("onset_rate_per_min", "audio", lambda d: _get(d, "audio", "onset_rate_per_min")),
    ("tempo_bpm_estimate", "audio", lambda d: _get(d, "audio", "tempo_bpm_estimate")),
    ("voice_band_ratio", "audio", lambda d: _get(d, "audio", "voice_band_ratio")),
    ("speech_modulation_index", "audio", lambda d: _get(d, "audio", "speech_modulation_index")),
    ("wpm_over_video", "speech", lambda d: _get(d, "asr", "wpm_over_video")),
    ("speech_coverage", "speech", lambda d: _get(d, "asr", "speech_coverage")),
]


def _vals(rows, fn):
    out = []
    for d in rows:
        try:
            v = fn(d)
        except Exception:
            v = None
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append(float(v))
    return out


def stats(vals):
    if not vals:
        return {"n": 0, "median": None, "p25": None, "p75": None, "min": None, "max": None}
    s = sorted(vals)

    def q(p):
        if len(s) == 1:
            return s[0]
        k = (len(s) - 1) * p
        f = int(k)
        c = min(f + 1, len(s) - 1)
        return s[f] + (s[c] - s[f]) * (k - f)

    return {
        "n": len(s),
        "median": round(statistics.median(s), 4),
        "p25": round(q(0.25), 4),
        "p75": round(q(0.75), 4),
        "min": round(s[0], 4),
        "max": round(s[-1], 4),
    }


def load_rows(folder: Path, label: str):
    """Recursively load reverse-analysis-v1 JSON rows for one label."""
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"directory not found or not a directory: {folder}")
    if not os.access(folder, os.R_OK | os.X_OK):
        raise PermissionError(f"directory is not readable: {folder}")
    try:
        candidates = sorted(folder.rglob("*.json"))
    except OSError as exc:
        raise PermissionError(f"cannot walk directory {folder}: {exc}") from exc

    rows = []
    seen = set()
    for f in candidates:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(d, dict) or d.get("schema") != "reverse-analysis-v1":
            continue
        if d.get("label") != label:
            print(
                f"WARNING: skipping {f}: label={d.get('label')!r}, expected {label!r}",
                file=sys.stderr,
            )
            continue
        key = str(f.resolve())
        if key in seen:
            continue
        seen.add(key)
        rows.append(d)
    return rows


def profile(rows):
    films = []
    for d in rows:
        films.append(
            {
                "id": d.get("id"),
                "duration_s": _get(d, "meta", "duration_s"),
                "rhythm": d.get("rhythm"),
                "size_mix": d.get("size_mix"),
                "color": d.get("color"),
                "motion": d.get("motion"),
                "audio": {
                    k: _get(d, "audio", k)
                    for k in (
                        "silence_ratio",
                        "mean_db",
                        "dynamic_range_db",
                        "onset_rate_per_min",
                        "tempo_bpm_estimate",
                    )
                },
                "wpm_over_video": _get(d, "asr", "wpm_over_video"),
            }
        )
    out = {"schema": "corpus-profile-v1", "film_count": len(rows), "films": films, "metrics": {}}
    for name, family, fn in METRICS:
        out["metrics"][name] = {"family": family, **stats(_vals(rows, fn))}
    return out


def gap_report(prof, own_rows, corpus_rows):
    lines = ["# Gap report — own series vs awarded corpus", ""]
    lines.append(f"- corpus films: {len(corpus_rows)} · own episodes: {len(own_rows)}")
    if not corpus_rows and not own_rows:
        lines.append("- 0 films/0 episodes — unmeasured")
    lines.append(
        "- 정직 규칙: 수상작 코퍼스에는 비수상 대조군이 없다 → 아래 값은 기술(descriptive) 통계이며 "
        "관찰된 참고 분포일 뿐, 인과적 성공 요인이나 합격 기준이 아니다."
    )
    lines.append("")
    lines.append("## 지표별 분포와 판정")
    lines.append("")
    lines.append("| 지표 | family | 수상작 median [p25–p75] (n) | 자사 median (n) | 차이 | 판정 |")
    lines.append("|---|---|---|---|---|---|")
    gaps = {}
    for name, family, fn in METRICS:
        cs = stats(_vals(corpus_rows, fn))
        os_ = stats(_vals(own_rows, fn))
        if not cs["n"] or not os_["n"]:
            c_cell = (
                f"{cs['median']} [{cs['p25']}–{cs['p75']}] ({cs['n']})"
                if cs["n"]
                else "unmeasured (n=0)"
            )
            o_cell = f"{os_['median']} ({os_['n']})" if os_["n"] else "unmeasured (n=0)"
            lines.append(f"| {name} | {family} | {c_cell} | {o_cell} | — | unmeasured |")
            continue
        delta = round(os_["median"] - cs["median"], 4)
        rel = round(delta / (abs(cs["median"]) + 1e-9), 3)
        if os_["median"] < cs["p25"]:
            verdict = "below_band"
        elif os_["median"] > cs["p75"]:
            verdict = "above_band"
        else:
            verdict = "within_band"
        gaps[name] = {
            "family": family,
            "corpus_median": cs["median"],
            "corpus_p25": cs["p25"],
            "corpus_p75": cs["p75"],
            "own_median": os_["median"],
            "delta": delta,
            "relative_delta": rel,
            "verdict": verdict,
            "own_n": os_["n"],
            "corpus_n": cs["n"],
        }
        lines.append(
            f"| {name} | {family} | {cs['median']} [{cs['p25']}–{cs['p75']}] ({cs['n']}) | "
            f"{os_['median']} ({os_['n']}) | {delta:+.4f} ({rel:+.0%}) | {verdict} |"
        )
    lines.append("")
    lines.append("## 가장 큰 격차 (상대 차이 절대값 순)")
    ranked = sorted(
        [(k, v) for k, v in gaps.items() if v["own_n"] and v["corpus_n"]],
        key=lambda kv: -abs(kv[1]["relative_delta"]),
    )
    if ranked:
        for k, v in ranked[:12]:
            lines.append(
                f"- **{k}** ({v['family']}): own {v['own_median']} vs corpus {v['corpus_median']} "
                f"(p25–p75 {v['corpus_p25']}–{v['corpus_p75']}) → {v['verdict']}"
            )
    else:
        lines.append("- 비교 가능한 지표가 없다(unmeasured).")
    lines.append("")
    lines.append("## 지표 정의")
    lines.append("")
    lines.append(
        '- `cu_share = (size_mix.get("ECU/CU", 0) + size_mix.get("MCU", 0)) / rhythm.shot_count`'
    )
    lines.append('- `cu_only_share = size_mix.get("ECU/CU", 0) / rhythm.shot_count`')
    lines.append(
        "- `rhythm.shot_count == 0`(또는 0값 키 생략)인 경우 `max(1, …)` 폴백 없이 두 지표를 "
        "`n=0`·`unmeasured`로 처리한다."
    )
    lines.append(
        "- 판정은 자사 median < corpus p25 → `below_band`, > corpus p75 → `above_band`, "
        "그 외 `within_band`다."
    )
    lines.append("")
    lines.append("## 재현 명령")
    lines.append("")
    lines.append("```bash")
    lines.append(
        "python3 scripts/corpus_compare.py --corpus-dir analysis/corpus --own-dir analysis/own \\"
    )
    lines.append(
        "  --out-profile analysis/corpus-profile.json --out-gap-json analysis/gap-report.json \\"
    )
    lines.append("  --out-md analysis/GAP-REPORT.md")
    lines.append("```")
    lines.append("")
    lines.append("## 해석 주의와 한계")
    lines.append("")
    lines.append(
        "- 비수상 대조군이 없으므로 모든 값은 기술 통계이며, 수상작 분포와의 차이를 "
        "장르 판별이나 인과적 합격 예측으로 사용하지 않는다."
    )
    lines.append(
        "- 포맷 차이: 수상작은 1280×540~1920×804(16:9 10편 + 2.327~2.388:1 10편), "
        "203.4~432.8초(3.4~7.2분) 단편이고 자사 시리즈는 1080×1920(9:16) "
        "마이크로드라마(79.5~89.0초)다. 리듬·스케일 수치의 절대 비교는 화면비·길이 차이를 포함한다."
    )
    lines.append(
        "- 방법론 차이: 이 수치는 프레임 스트림 컷 검출(히스토그램 상관 이탈/픽셀 diff + 0.25초 NMS) "
        "기반이며, DES-21의 `scene>0.15` 분할·ffmpeg `scene 0.30`·VLM 3구간 표본과 직접 비교하지 않는다."
    )
    lines.append(
        "- 얼굴 면적 프록시는 비인물·원거리 샷에서 과소 추정, 9:16 인물 드라마에서 과대 추정될 수 있다."
    )
    lines.append(
        "- 따라서 격차는 '실패 판정'이 아니라 연출 문법 검토 질문이다(예: 훅 15초 컷 밀도, "
        "실루엣·색 대비, 침묵 설계, 사운드 온셋 밀도)."
    )
    lines.append("")
    return "\n".join(lines), gaps


def _extract_dqp_block(out_md: Path):
    if not out_md.exists():
        return None
    text = out_md.read_text(encoding="utf-8")
    bcount = text.count(DQP_BEGIN)
    ecount = text.count(DQP_END)
    if bcount == 0 and ecount == 0:
        return None
    if bcount != 1 or ecount != 1:
        raise ValueError("DES-67 DQP marker block must appear exactly once (BEGIN/END)")
    b = text.index(DQP_BEGIN)
    e = text.index(DQP_END)
    if e < b:
        raise ValueError("DES-67 DQP END marker appears before BEGIN marker")
    return text[b : e + len(DQP_END)]


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Build descriptive corpus profile and own-series gap report from reverse-analysis-v1 JSON files."
    )
    ap.add_argument("--corpus-dir", required=True, help="directory with corpus reverse-analysis-v1 JSON files")
    ap.add_argument("--own-dir", required=True, help="directory with own reverse-analysis-v1 JSON files")
    ap.add_argument("--out-profile", required=True, help="output corpus-profile-v1 JSON path")
    ap.add_argument("--out-gap-json", help="optional output gap-report-v1 JSON path")
    ap.add_argument("--out-md", required=True, help="output GAP-REPORT.md path")
    a = ap.parse_args(argv)

    out_md = Path(a.out_md)
    try:
        dqp_block = _extract_dqp_block(out_md)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        print(f"ERROR: invalid existing DQP marker block in {out_md}: {exc}", file=sys.stderr)
        return 2

    try:
        corpus = load_rows(Path(a.corpus_dir), "corpus")
        own = load_rows(Path(a.own_dir), "own")
    except (FileNotFoundError, PermissionError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if not corpus and not own:
        print(
            "WARNING: no valid reverse-analysis-v1 JSON files found (0 films/0 episodes — unmeasured)",
            file=sys.stderr,
        )

    prof = profile(corpus)
    md, gaps = gap_report(prof, own, corpus)
    if dqp_block is not None:
        md = md.rstrip("\n") + "\n\n" + dqp_block + "\n"

    out_profile = Path(a.out_profile)
    out_profile.parent.mkdir(parents=True, exist_ok=True)
    out_profile.write_text(json.dumps(prof, ensure_ascii=False, indent=1), encoding="utf-8")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(md, encoding="utf-8")
    if a.out_gap_json:
        out_gap = Path(a.out_gap_json)
        out_gap.parent.mkdir(parents=True, exist_ok=True)
        out_gap.write_text(
            json.dumps(
                {
                    "schema": "gap-report-v1",
                    "corpus_films": len(corpus),
                    "own_episodes": len(own),
                    "gaps": gaps,
                },
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
    print(json.dumps({"corpus": len(corpus), "own": len(own), "metrics": len(gaps)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
