#!/usr/bin/env python3
"""자막 연출 오케스트레이터.

영상/전사 특성을 분석해 자막 프리셋을 고르고, 분절·ASS 생성까지 한 번에 수행한다.
사람이 Intake 표를 손으로 읽던 단계를 코드로 옮긴 것.

사용:
    python3 orchestrator.py analyze --video src.mp4
    python3 orchestrator.py analyze --srt cap.srt
    python3 orchestrator.py analyze --transcript words.json
    python3 orchestrator.py plan    --transcript words.json --json
    python3 orchestrator.py render  --transcript words.json --out cap.ass

설계 원칙:
- 추천은 항상 **근거(reasons)** 를 함께 낸다. 근거 없는 자동 선택은 신뢰할 수 없다.
- 승인 없는 렌더를 막는다: render는 plan을 명시적으로 받거나 --accept를 요구한다.
- 모르는 값은 추측하지 않고 `unknown`으로 남기고 사람에게 넘긴다.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paginator as P  # noqa: E402


# --------------------------------------------------------------------------
# 1. 입력 분석
# --------------------------------------------------------------------------
def probe_video(path):
    """ffprobe로 영상 물리 특성 추출."""
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    cmd = ["ffprobe", "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", path]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe 실패: {out.stderr[:200]}")
    d = json.loads(out.stdout)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v:
        raise RuntimeError("비디오 스트림 없음")
    w, h = int(v["width"]), int(v["height"])
    dur = float(d.get("format", {}).get("duration") or v.get("duration") or 0)
    fps = 0.0
    if v.get("avg_frame_rate") and v["avg_frame_rate"] != "0/0":
        n, m = v["avg_frame_rate"].split("/")
        fps = float(n) / float(m or 1)
    return {
        "width": w, "height": h, "duration_s": round(dur, 2), "fps": round(fps, 2),
        "aspect": round(w / h, 3) if h else None,
        "orientation": "vertical" if h > w else ("horizontal" if w > h else "square"),
        "has_audio": a is not None,
    }


def load_transcript(path):
    """JSON 단어 타임코드 / SRT 로드."""
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return [{"text": w["text"], "start": float(w["start"]), "end": float(w["end"])}
                for w in data]
    if path.endswith(".srt"):
        return _parse_srt(path)
    raise ValueError("지원 형식: .json / .srt")


def _ts(t):
    h, m, rest = t.strip().replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)


def _parse_srt(path):
    """SRT를 '단어 근사' 로 변환 (길이 비례 분배). 정확도 낮음을 호출자가 알아야 한다."""
    with open(path, encoding="utf-8", errors="replace") as f:
        raw = f.read()
    blocks = re.split(r"\n\s*\n", raw.strip())
    words = []
    for b in blocks:
        lines = [l for l in b.splitlines() if l.strip()]
        if len(lines) < 3:
            continue
        m = re.search(r"(\d\d:\d\d:\d\d[,.]\d+)\s*-->\s*(\d\d:\d\d:\d\d[,.]\d+)", b)
        if not m:
            continue
        s, e = _ts(m.group(1)), _ts(m.group(2))
        text = " ".join(l for l in lines[1:] if "-->" not in l).strip()
        toks = text.split()
        if not toks:
            continue
        per = (e - s) / len(toks)
        for i, t in enumerate(toks):
            words.append({"text": t, "start": round(s + i * per, 3),
                          "end": round(s + (i + 1) * per, 3)})
    return words


def transcript_stats(words):
    """전사 통계 — pace와 스타일 판단의 근거."""
    if not words:
        return {}
    durs = [w["end"] - w["start"] for w in words]
    chars = [len(w["text"].strip()) for w in words]
    total_chars = sum(chars)
    span = max(w["end"] for w in words) - min(w["start"] for w in words)

    # 발화 구간만의 길이 (무음 제외)
    speech = sum(d for d in durs if d > 0)
    speech_cps = total_chars / speech if speech > 0 else 0
    wall_cps = total_chars / span if span > 0 else 0

    # 무음 갭
    gaps = []
    sw = sorted(words, key=lambda w: w["start"])
    for i in range(1, len(sw)):
        g = (sw[i]["start"] - sw[i - 1]["end"]) * 1000
        if g > 0:
            gaps.append(g)
    gaps.sort()
    med_gap = gaps[len(gaps) // 2] if gaps else 0

    # 문장 수 (구두점 기준)
    sentences = sum(1 for w in words if re.search(r"[.!?…]", w["text"]))
    if sentences == 0:
        sentences = 1

    return {
        "word_count": len(words),
        "total_chars": total_chars,
        "span_s": round(span, 2),
        "speech_cps": round(speech_cps, 2),
        "wall_cps": round(wall_cps, 2),
        "median_word_ms": round(sorted(durs)[len(durs) // 2] * 1000) if durs else 0,
        "median_gap_ms": round(med_gap),
        "sentences": sentences,
        "has_punctuation": sentences > 1,
    }


# --------------------------------------------------------------------------
# 2. 판단 규칙 (근거를 함께 산출)
# --------------------------------------------------------------------------
def decide_pace(stats, video=None):
    """fast / calm 판정. 발화 속도와 무음 갭이 핵심."""
    reasons = []
    cps = stats.get("speech_cps", 0)
    gap = stats.get("median_gap_ms", 0)

    if cps >= 9 or gap >= 700:
        reasons.append(f"발화 {cps}자/초, 무음 갭 중앙값 {gap}ms → 문장 단위 호흡")
        pace = "calm"
    elif cps >= 5:
        reasons.append(f"발화 {cps}자/초 → 0.5초 내외 교체 리듬")
        pace = "fast"
    else:
        reasons.append(f"발화 {cps}자/초로 느림 — 자막 주도형일 가능성")
        pace = "calm"

    if video and video.get("duration_s", 0) <= 20 and cps >= 5:
        reasons.append(f"{video['duration_s']}초 짧은 영상 → 리듬 우선")
        pace = "fast"
    return pace, reasons


def decide_style(stats, video=None, voiceover=True):
    """강조 스타일 선택. voiceover=False면 자막이 서사를 운반한다."""
    reasons = []
    sentences = stats.get("sentences", 1)
    words = stats.get("word_count", 0)
    cps = stats.get("speech_cps", 0)
    per_sentence = words / sentences if sentences else words

    if not voiceover:
        reasons.append("음성 없음 → 자막이 서사를 운반. 읽기 속도 우선")
        return "marker", reasons

    if sentences >= 3 and stats.get("median_gap_ms", 0) >= 700:
        reasons.append("완성 문장과 긴 무음 갭 → 문장 단위 해설 리빌")
        return "wipe", reasons

    if cps >= 12 and per_sentence <= 6:
        reasons.append(f"빠른 발화({cps}자/초) + 짧은 문장({per_sentence:.1f}어절) → 단어 단위 임팩트")
        return "dynamic_strong", reasons

    if cps >= 8:
        reasons.append(f"중간 속도({cps}자/초) → 카라오케 채움 + 팝인")
        return "dynamic", reasons

    if sentences >= 3 and per_sentence >= 8:
        reasons.append(f"완성 문장 위주({per_sentence:.1f}어절/문장) → 문장 리빌")
        return "wipe", reasons

    reasons.append(f"느린 발화({cps}자/초) → 정보 가독성 우선")
    return "marker", reasons


def decide_font(style, lang="ko", video=None):
    """폰트 선택. 임팩트형만 GmarketSans."""
    if style in ("dynamic_strong",):
        return "gmarketsans", ["임팩트형 → 넓은 GmarketSans Bold (8자/줄)"]
    return "pretendard", ["기본 → Pretendard Bold (가독성·자간 균형)"]


def decide_band(style, has_captions_zone=True):
    """자막 밴드. 기본 68.5%(실측), 마커형은 살짝 위로."""
    if style == "marker":
        return 0.665, ["블록 배경이 아래로 확장되므로 중심을 0.685 → 0.665로 올림"]
    return 0.685, ["실측 밴드 65–72%의 중심"]


def plan(words=None, video=None, voiceover=True, lang="ko", platform="shorts",
         mode="social"):
    """전체 계획 산출. words 없이 video만 있어도 물리 기반 추천은 가능."""
    warnings = []
    stats = transcript_stats(words) if words else {}
    if not words:
        warnings.append("전사 없음 — pace/style은 영상 길이 기반 기본값")
    if stats and not stats.get("has_punctuation"):
        warnings.append("문장부호 없음 — 페이지가 두 문장을 넘나들 수 있다. 구두점을 넣어라")

    pace, pace_r = decide_pace(stats, video) if stats else ("fast", ["전사 없음 → 기본 fast"])
    style, style_r = decide_style(stats, video, voiceover) if stats else \
        ("dynamic_strong", ["전사 없음 → 기본 임팩트형"])
    font, font_r = decide_font(style, lang, video)
    band, band_r = decide_band(style)

    if video and video.get("orientation") == "horizontal" and platform == "shorts":
        warnings.append("가로 영상 → 9:16 캔버스에 넣으면 밴드가 작아진다. 크롭/블러 배치 검토")

    return {
        "inputs": {"lang": lang, "platform": platform, "mode": mode,
                   "voiceover": voiceover},
        "video": video or {},
        "stats": stats,
        "decision": {"pace": pace, "style": style, "font": font, "band_center": band},
        "reasons": {"pace": pace_r, "style": style_r, "font": font_r, "band": band_r},
        "warnings": warnings,
    }


# --------------------------------------------------------------------------
# 3. 렌더
# --------------------------------------------------------------------------
def render(words, pl, out_path, accept=False):
    """plan을 받아 ASS 생성. accept 없이는 실행을 거부한다."""
    if not accept:
        raise PermissionError(
            "계획 승인 필요. plan을 확인한 뒤 accept=True 또는 --accept로 실행하라.")

    d = pl["decision"]
    pages, violations = P.paginate(words, lang=pl["inputs"]["lang"], pace=d["pace"])
    if not pages:
        raise RuntimeError("페이지가 생성되지 않음 (전사 확인)")

    # marker는 페이지당 1줄이 자연스럽다 (블록이 커서 2줄이면 밴드 초과)
    if d["style"] == "marker":
        for pg in pages:
            if len(pg.text.split()) > 6:
                pass  # paginate의 max_chars가 이미 제한

    P.write_ass(pages, out_path, style=d["style"], lang=pl["inputs"]["lang"],
                font=d["font"], band_center=d["band_center"])
    return {"pages": len(pages), "violations": violations, "path": out_path}


# --------------------------------------------------------------------------
# 4. CLI
# --------------------------------------------------------------------------
def _print_plan(pl):
    d, s = pl["decision"], pl["stats"]
    print("\n=== 자막 연출 계획 ===")
    if pl["video"]:
        v = pl["video"]
        print(f"영상: {v['width']}x{v['height']} ({v['orientation']}) "
              f"{v['duration_s']}s {v['fps']}fps audio={v['has_audio']}")
    if s:
        print(f"전사: {s['word_count']}어절 / {s['sentences']}문장 / "
              f"발화 {s['speech_cps']}자·초 / 갭중앙 {s['median_gap_ms']}ms")
    print()
    print(f"  pace  : {d['pace']}")
    for r in pl["reasons"]["pace"]:
        print(f"          · {r}")
    print(f"  style : {d['style']}")
    for r in pl["reasons"]["style"]:
        print(f"          · {r}")
    print(f"  font  : {d['font']}")
    for r in pl["reasons"]["font"]:
        print(f"          · {r}")
    print(f"  band  : {d['band_center']}")
    for r in pl["reasons"]["band"]:
        print(f"          · {r}")
    if pl["warnings"]:
        print("\n⚠️  경고:")
        for w in pl["warnings"]:
            print(f"   - {w}")
    print("\n승인하려면: render --accept")


def main():
    # v2 dispatch is additive: legacy analyze/render retain their original API.
    if len(sys.argv) > 1 and sys.argv[1] in {"design", "check", "compile", "preview"}:
        from caption_design.cli import main as design_main
        design_main()
        return 0
    ap = argparse.ArgumentParser(description="자막 연출 오케스트레이터")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="영상/전사 분석 후 계획 출력")
    a.add_argument("--video")
    a.add_argument("--srt")
    a.add_argument("--transcript")
    a.add_argument("--lang", default="ko")
    a.add_argument("--voiceover", default="yes", choices=["yes", "no"])
    a.add_argument("--json", action="store_true")

    r = sub.add_parser("render", help="계획대로 ASS 생성")
    r.add_argument("--transcript", required=True)
    r.add_argument("--video")
    r.add_argument("--lang", default="ko")
    r.add_argument("--voiceover", default="yes", choices=["yes", "no"])
    r.add_argument("--out", required=True)
    r.add_argument("--accept", action="store_true")

    args = ap.parse_args()

    words = None
    if getattr(args, "transcript", None):
        words = load_transcript(args.transcript)
    elif getattr(args, "srt", None):
        words = load_transcript(args.srt)
    video = probe_video(args.video) if getattr(args, "video", None) else None

    pl = plan(words, video, voiceover=(args.voiceover == "yes"), lang=args.lang)

    if args.cmd == "analyze":
        if args.json:
            print(json.dumps(pl, ensure_ascii=False, indent=2))
        else:
            _print_plan(pl)
        return 0

    if args.cmd == "render":
        res = render(words, pl, args.out, accept=args.accept)
        _print_plan(pl)
        print(f"\n✅ {res['pages']}페이지 → {res['path']}")
        if res["violations"]:
            print(f"   QC 참고: {len(res['violations'])}건")
            for v in res["violations"][:5]:
                print(f"   - {v}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
