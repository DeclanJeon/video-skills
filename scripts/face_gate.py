#!/usr/bin/env python3
"""face_gate.py — 캐릭터 얼굴 일관성 QA 게이트 v2 (DES-63 §4.3).

생성 스틸/영상의 얼굴이 gallery 앵커(canon + golden_anchors)와 같은
인물인지 SFace 코사인 유사도로 검증한다.

판정은 3밴드다: >= pass(기본 0.363, SFace 권장 동일인) pass /
review(기본 0.30)~pass 사이는 육안 확인 큐 / review 미만 fail.
다인 컷은 --expect 인물별 서로 다른 얼굴에 1:1 배정(greedy)해
배경의 맞는 얼굴 하나로 주연 불일치가 통과하는 구멍(DRF-07)을 막는다.

도입 단계라 gallery 모드 기본은 warning이다: fail이어도 경고만 내고
종료 코드 0. 차단 승격은 --strict로만 한다. 단, canon SHA-256
불일치만은 모드와 무관하게 항상 error(종료 코드 1)다.
구 방식(MASTER TARGET...)은 하위 호환으로 유지하며 기존처럼
--threshold 미만이면 종료 코드 1이다.

비실사 화풍(애니·일러스트)은 SFace 전제가 깨지므로 --project의
direction-brief 화풍 축이나 --style로 감지해 unmeasured로 끈다.

Usage:
  # 구 방식
  face_gate.py MASTER TARGET [TARGET...] [--threshold 0.30] [--json]
  # gallery 방식 (반복 인물)
  face_gate.py --gallery CHR-01=<gallery.json> [--gallery CHR-02=...]
               --expect CHR-01[,CHR-02] TARGET [TARGET...]
               [--face-visible required|optional|absent]
               [--project <ROOT>] [--cut-id CUT-03] [--strict] [--json]
  # 영상 직접 입력 (프레임 샘플링)
  face_gate.py --gallery CHR-01=<gallery.json> --expect CHR-01
               --video <take.mp4> [--samples 5] [--strict] [--json]

결과는 --project가 있으면 <ROOT>/face-qa.json에 누적된다
{cut_id, chr, sim, band, anchor_used, frame_ts, verdict}.
기계 판정은 육안 확인 큐일 뿐 자동 결함 등록이 아니다.
Exit code: 0 = pass/warning, 1 = fail(strict) 또는 canon 무결성 error,
           2 = usage/model error
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
import gallery_check as gc  # noqa: E402

MODEL_DIR = Path(__file__).parent / "models"
DET = MODEL_DIR / "face_detection_yunet_2023mar.onnx"
REC = MODEL_DIR / "face_recognition_sface_2021dec.onnx"

NON_LIVE_KEYWORDS = ("anime", "애니", "illustration", "일러스트", "cartoon",
                     "카툰", "2d", "수채", "구아슈", "그림책", "웹툰", "toon")


# ---------- 순수 판정 로직 (테스트 대상) ----------

def band_of(sim: float, pass_thr: float = gc.DEFAULT_PASS,
            review_thr: float = gc.DEFAULT_REVIEW) -> str:
    if sim >= pass_thr:
        return "pass"
    if sim >= review_thr:
        return "review"
    return "fail"


def assign_faces(sim_matrix: list[list[float]]) -> list[tuple[int, int, float]]:
    """인물×얼굴 유사도 행렬을 greedy 1:1 배정한다.

    반환: [(인물 index, 얼굴 index, sim)] — 각 얼굴은 한 인물에만 배정된다.
    """
    pairs = sorted(
        ((sim, i, j) for i, row in enumerate(sim_matrix)
         for j, sim in enumerate(row)),
        reverse=True)
    used_chr: set[int] = set()
    used_face: set[int] = set()
    out: list[tuple[int, int, float]] = []
    for sim, i, j in pairs:
        if i in used_chr or j in used_face:
            continue
        used_chr.add(i)
        used_face.add(j)
        out.append((i, j, sim))
    return sorted(out)


def drift_slope(points: list[tuple[float, float]]) -> float:
    """(시각, 유사도) 점들의 최소제곱 기울기. 음수면 시간축 드리프트 진행."""
    if len(points) < 2:
        return 0.0
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    denom = sum((x - mx) ** 2 for x in xs)
    if denom == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in points) / denom


def sample_timestamps(duration_s: float, samples: int,
                      scene_cuts: list[float] | None = None) -> list[float]:
    """시작·중간·끝 + 균등 샘플 + 씬 컷 직후를 합쳐 정렬·중복 제거한다."""
    if duration_s <= 0:
        return [0.0]
    stamps = {0.0, duration_s / 2, max(0.0, duration_s - 0.05)}
    n = max(samples, 3)
    for k in range(n):
        stamps.add(duration_s * k / (n - 1) if n > 1 else 0.0)
    for cut in scene_cuts or []:
        if 0 <= cut < duration_s:
            stamps.add(min(duration_s - 0.01, cut + 0.1))
    return sorted(round(min(s, duration_s), 3) for s in stamps)


def is_non_live_style(text: str) -> bool:
    low = text.lower()
    return any(kw in low for kw in NON_LIVE_KEYWORDS)


def verdict_for(band: str, face_visible: str, faces_found: int) -> str:
    if face_visible == "absent":
        return "absent_expected"
    if faces_found == 0:
        return "unmeasured" if face_visible == "optional" else "fail"
    return band


# ---------- OpenCV 층 ----------

def _load_cv2():
    import cv2
    if not DET.exists() or not REC.exists():
        sys.exit("models missing: run scripts/models download first")
    return cv2


def detect_faces(cv2, img):
    if img is None:
        return []
    h, w = img.shape[:2]
    det = cv2.FaceDetectorYN.create(str(DET), "", (w, h), score_threshold=0.6)
    _, faces = det.detect(img)
    return [] if faces is None else list(faces)


def embeddings_of(cv2, rec, img) -> list[Any]:
    return [rec.feature(rec.alignCrop(img, f)) for f in detect_faces(cv2, img)]


def cosine(cv2, rec, a, b) -> float:
    return float(rec.match(a, b, cv2.FaceRecognizerSF_FR_COSINE))


def anchor_embeddings(cv2, rec, gallery: dict[str, Any],
                      gallery_path: Path) -> list[dict[str, Any]]:
    """canon + golden_anchors 전체의 임베딩(첫 얼굴)을 모은다."""
    base = gallery_path.parent
    sources: list[tuple[str, str]] = []
    canon = gallery.get("canon") or {}
    if canon.get("path"):
        sources.append(("canon", str(canon["path"])))
    for i, anchor in enumerate(gallery.get("golden_anchors") or []):
        if isinstance(anchor, dict) and anchor.get("path"):
            label = anchor.get("angle") or anchor.get("lighting") or f"golden[{i}]"
            sources.append((f"golden:{label}", str(anchor["path"])))
    out = []
    for label, raw in sources:
        f = Path(raw) if Path(raw).is_absolute() else base / raw
        img = cv2.imread(str(f))
        embs = embeddings_of(cv2, rec, img) if img is not None else []
        if embs:
            out.append({"anchor": label, "path": str(f), "emb": embs[0]})
    return out


def best_anchor_sim(cv2, rec, anchors: list[dict[str, Any]], face_emb) -> tuple[float, str]:
    best, label = -1.0, ""
    for a in anchors:
        sim = cosine(cv2, rec, a["emb"], face_emb)
        if sim > best:
            best, label = sim, a["anchor"]
    return best, label


def judge_image(cv2, rec, img, characters: list[dict[str, Any]],
                face_visible: str) -> list[dict[str, Any]]:
    """한 이미지(프레임)에 대해 기대 인물별 판정을 낸다."""
    face_embs = embeddings_of(cv2, rec, img)
    # 인물×얼굴 행렬: 각 셀은 그 인물의 앵커 집합 최고 유사도
    matrix: list[list[float]] = []
    anchor_labels: list[list[str]] = []
    for ch in characters:
        row, labels = [], []
        for emb in face_embs:
            sim, label = best_anchor_sim(cv2, rec, ch["anchors"], emb)
            row.append(sim)
            labels.append(label)
        matrix.append(row)
        anchor_labels.append(labels)
    assigned = {i: (j, sim) for i, j, sim in assign_faces(matrix)}
    results = []
    for i, ch in enumerate(characters):
        prof = ch["threshold_profile"]
        if i in assigned:
            j, sim = assigned[i]
            band = band_of(sim, prof["pass"], prof["review"])
            results.append({"chr": ch["chr"], "sim": round(sim, 4), "band": band,
                            "anchor_used": anchor_labels[i][j],
                            "face_index": j, "faces": len(face_embs),
                            "verdict": verdict_for(band, face_visible, len(face_embs))})
        else:
            results.append({"chr": ch["chr"], "sim": None, "band": "fail",
                            "anchor_used": None, "face_index": None,
                            "faces": len(face_embs),
                            "verdict": verdict_for("fail", face_visible, len(face_embs)),
                            "note": "no distinct face assigned (DRF-07 candidate)"
                            if face_embs else "no face detected"})
    return results


def scene_cut_timestamps(cv2, video: Path, max_cuts: int = 12) -> list[float]:
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    cuts: list[float] = []
    prev = None
    idx = 0
    step = max(1, int(fps // 2)) if fps else 15
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % step == 0:
            small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (64, 36))
            if prev is not None:
                diff = float(cv2.absdiff(small, prev).mean())
                if diff > 28.0 and fps:
                    cuts.append(idx / fps)
                    if len(cuts) >= max_cuts:
                        break
            prev = small
        idx += 1
    cap.release()
    return cuts


def judge_video(cv2, rec, video: Path, characters: list[dict[str, Any]],
                face_visible: str, samples: int) -> list[dict[str, Any]]:
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    duration = frames / fps if fps else 0.0
    cap.release()
    stamps = sample_timestamps(duration, samples, scene_cut_timestamps(cv2, video))
    per_chr: dict[str, list[dict[str, Any]]] = {c["chr"]: [] for c in characters}
    cap = cv2.VideoCapture(str(video))
    for ts in stamps:
        cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000)
        ok, frame = cap.read()
        if not ok:
            continue
        for r in judge_image(cv2, rec, frame, characters, face_visible):
            r = dict(r, frame_ts=round(ts, 3))
            per_chr[r["chr"]].append(r)
    cap.release()
    out = []
    for ch in characters:
        rows = per_chr[ch["chr"]]
        sims = [r["sim"] for r in rows if r["sim"] is not None]
        prof = ch["threshold_profile"]
        summary = {
            "chr": ch["chr"],
            "frames": rows,
            "sim_min": round(min(sims), 4) if sims else None,
            "sim_median": round(statistics.median(sims), 4) if sims else None,
            "drift_slope_per_s": round(drift_slope(
                [(r["frame_ts"], r["sim"]) for r in rows if r["sim"] is not None]), 5),
        }
        # 영상 판정은 중앙값 밴드, 단 최저값이 fail이면 review로 끌어올린다
        if not sims:
            summary["band"] = "fail"
            summary["verdict"] = verdict_for("fail", face_visible, 0)
        else:
            band = band_of(summary["sim_median"], prof["pass"], prof["review"])
            if band == "pass" and summary["sim_min"] < prof["review"]:
                band = "review"
            summary["band"] = band
            summary["verdict"] = verdict_for(band, face_visible, 1)
        out.append(summary)
    return out


# ---------- 구 방식 (하위 호환) ----------

def analyze(master_path, target_path):
    cv2 = _load_cv2()
    rec = cv2.FaceRecognizerSF.create(str(REC), "")
    m_img = cv2.imread(str(master_path))
    t_img = cv2.imread(str(target_path))
    m_embs = embeddings_of(cv2, rec, m_img) if m_img is not None else []
    t_embs = embeddings_of(cv2, rec, t_img) if t_img is not None else []
    if not m_embs:
        return {"target": str(target_path), "error": "no_face_in_master"}
    if not t_embs:
        return {"target": str(target_path), "error": "no_face_detected",
                "similarity": 0.0, "faces": 0}
    best = max(cosine(cv2, rec, m_embs[0], e) for e in t_embs)
    return {"target": str(target_path), "similarity": round(best, 4),
            "faces": len(t_embs)}


# ---------- gallery 모드 ----------

def parse_gallery_args(raw: list[str]) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for item in raw:
        if "=" in item:
            chr_id, path = item.split("=", 1)
            out[chr_id.strip()] = Path(path.strip())
        else:
            p = Path(item)
            out[p.parent.name] = p
    return out


def style_text_of(project: Path | None, style: str | None) -> str:
    if style:
        return style
    if project:
        brief = project / "00_brief" / "direction-brief.json"
        if brief.exists():
            try:
                data = json.loads(brief.read_text(encoding="utf-8"))
                axis = (data.get("axes") or {}).get("format_style") or {}
                return str(axis.get("value", ""))
            except (OSError, json.JSONDecodeError):
                return ""
    return ""


def append_face_qa(project: Path, rows: list[dict[str, Any]]) -> Path:
    path = project / "face-qa.json"
    existing: list[Any] = []
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            existing = loaded if isinstance(loaded, list) else loaded.get("entries", [])
        except (OSError, json.JSONDecodeError):
            existing = []
    existing.extend(rows)
    path.write_text(json.dumps({"schema": "face-qa@v1", "entries": existing},
                               ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    return path


def run_gallery_mode(args) -> int:
    gallery_map = parse_gallery_args(args.gallery)
    expect = [c.strip() for c in (args.expect or "").split(",") if c.strip()] \
        or list(gallery_map)
    project = Path(args.project) if args.project else None

    characters_meta: list[dict[str, Any]] = []
    integrity_errors: list[str] = []
    for chr_id in expect:
        gp = gallery_map.get(chr_id)
        if gp is None:
            integrity_errors.append(f"{chr_id}: no --gallery given")
            continue
        try:
            gallery = json.loads(gp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            integrity_errors.append(f"{chr_id}: gallery unreadable: {exc}")
            continue
        check = gc.validate_gallery(gallery, gp)
        integrity_errors.extend(check["errors"])  # canon SHA 등은 항상 error
        characters_meta.append({"chr": chr_id, "gallery": gallery, "path": gp,
                                "threshold_profile": check["threshold_profile"],
                                "warnings": check["warnings"]})

    style = style_text_of(project, args.style)
    unmeasured_style = bool(style) and is_non_live_style(style)

    results: list[dict[str, Any]] = []
    qa_rows: list[dict[str, Any]] = []
    if not integrity_errors and not unmeasured_style:
        cv2 = _load_cv2()
        rec = cv2.FaceRecognizerSF.create(str(REC), "")
        characters = []
        for meta in characters_meta:
            anchors = anchor_embeddings(cv2, rec, meta["gallery"], meta["path"])
            if not anchors:
                integrity_errors.append(
                    f"{meta['chr']}: no anchor face detected in canon/golden_anchors")
            characters.append({**meta, "anchors": anchors})
        if not integrity_errors:
            if args.video:
                video = Path(args.video)
                summaries = judge_video(cv2, rec, video, characters,
                                        args.face_visible, args.samples)
                for s in summaries:
                    results.append({"target": str(video), **s})
                    for fr in s["frames"]:
                        qa_rows.append({"cut_id": args.cut_id or video.stem,
                                        "chr": fr["chr"], "sim": fr["sim"],
                                        "band": fr["band"],
                                        "anchor_used": fr["anchor_used"],
                                        "frame_ts": fr["frame_ts"],
                                        "verdict": fr["verdict"]})
            else:
                for target in args.targets:
                    img = cv2.imread(str(target))
                    if img is None:
                        results.append({"target": str(target),
                                        "error": "unreadable_image"})
                        continue
                    for r in judge_image(cv2, rec, img, characters,
                                         args.face_visible):
                        results.append({"target": str(target), **r})
                        qa_rows.append({"cut_id": args.cut_id or Path(target).stem,
                                        "chr": r["chr"], "sim": r["sim"],
                                        "band": r["band"],
                                        "anchor_used": r["anchor_used"],
                                        "frame_ts": None,
                                        "verdict": r["verdict"]})
    elif unmeasured_style:
        for chr_id in expect:
            results.append({"chr": chr_id, "verdict": "unmeasured",
                            "band": "unmeasured",
                            "note": f"non-live style ({style}); SFace gate off"})

    if project and qa_rows:
        append_face_qa(project, qa_rows)

    verdicts = [r.get("verdict") for r in results]
    has_fail = any(v == "fail" for v in verdicts)
    has_review = any(v == "review" for v in verdicts)
    blocked = bool(integrity_errors) or (args.strict and has_fail)
    report = {"schema": "face-gate@v2",
              "mode": "strict" if args.strict else "warning",
              "expect": expect, "face_visible": args.face_visible,
              "integrity_errors": integrity_errors,
              "gallery_warnings": [w for m in characters_meta
                                   for w in m["warnings"]],
              "results": results, "has_fail": has_fail,
              "has_review": has_review, "would_block": has_fail,
              "blocked": blocked}
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for e in integrity_errors:
            print(f"ERROR {e}")
        for r in results:
            sim = r.get("sim", r.get("sim_median"))
            sim_txt = f"{sim:.3f}" if isinstance(sim, (int, float)) else "-"
            print(f"{str(r.get('verdict', '?')).upper()} {r.get('target', '')} "
                  f"{r.get('chr', '')}: sim={sim_txt} band={r.get('band')} "
                  f"anchor={r.get('anchor_used', '')}")
        if has_review:
            print("review 밴드: canon과 해당 프레임을 나란히 놓고 육안 확인 필요")
        if has_fail and not args.strict:
            print("warning 모드: fail이어도 차단하지 않음 (--strict에서만 차단)")
    return 1 if blocked else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("master", nargs="?",
                    help="구 방식 마스터 이미지 (gallery 모드에서는 첫 타깃)")
    ap.add_argument("targets", nargs="*")
    ap.add_argument("--threshold", type=float, default=0.30,
                    help="구 방식 전용 임계값")
    ap.add_argument("--gallery", action="append",
                    help="CHR-01=<gallery.json> (반복 가능)")
    ap.add_argument("--expect", help="기대 인물 목록 CHR-01,CHR-02")
    ap.add_argument("--face-visible", choices=["required", "optional", "absent"],
                    default="required")
    ap.add_argument("--video", help="영상 파일 직접 입력 (프레임 샘플링)")
    ap.add_argument("--samples", type=int, default=5)
    ap.add_argument("--project", help="프로젝트 루트 (face-qa.json 누적·화풍 판정)")
    ap.add_argument("--cut-id")
    ap.add_argument("--style", help="화풍 텍스트 (비실사면 게이트 unmeasured)")
    ap.add_argument("--strict", action="store_true",
                    help="fail 시 차단 (기본은 warning 모드)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.gallery:
        # gallery 모드에서는 위치 인자 전부가 타깃이다.
        args.targets = ([args.master] if args.master else []) + args.targets
        if not args.targets and not args.video:
            ap.error("gallery 모드에는 타깃 이미지나 --video가 필요하다")
        return run_gallery_mode(args)

    if not args.master or not args.targets:
        ap.error("MASTER TARGET... 또는 --gallery 모드가 필요하다")
    _load_cv2()
    results = [analyze(args.master, t) for t in args.targets]
    for r in results:
        r["pass"] = bool(r.get("similarity", 0) >= args.threshold)
        r["band"] = band_of(r.get("similarity", 0))
    if args.json:
        print(json.dumps(results, ensure_ascii=False))
    else:
        for r in results:
            if "error" in r and r["error"] != "no_face_detected":
                print(f"ERROR {r['target']}: {r['error']}")
            else:
                mark = "PASS" if r["pass"] else "FAIL"
                print(f"{mark} {r['target']}: sim={r.get('similarity', 0):.3f} "
                      f"(thr {args.threshold}, faces {r.get('faces', 0)})")
    return 0 if all(r["pass"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
