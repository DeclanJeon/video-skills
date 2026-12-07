#!/usr/bin/env python3
"""face_gate.py — 캐릭터 일관성 QA 게이트.

생성 스틸/프레임의 얼굴이 identity master와 같은 인물인지 코사인 유사도로 검증한다.
OpenCV YuNet(검출) + SFace(임베딩) 사용. SFace cosine 동일인 임계값 0.363 권장이나,
캐릭터 앵커 보존 목적의 생성물 검수에는 여유를 두고 기본 0.30을 사용한다.

Usage:
  python3 face_gate.py MASTER TARGET [TARGET...] [--threshold 0.30] [--json]
Exit code: 0 = all pass, 1 = any fail, 2 = usage/model error
"""
import argparse
import json
import sys
from pathlib import Path

MODEL_DIR = Path(__file__).parent / "models"
DET = MODEL_DIR / "face_detection_yunet_2023mar.onnx"
REC = MODEL_DIR / "face_recognition_sface_2021dec.onnx"


def _load():
    import cv2
    if not DET.exists() or not REC.exists():
        sys.exit("models missing: run scripts/models download first")
    return cv2, None


def detect_faces(cv2, img_path):
    img = cv2.imread(str(img_path))
    if img is None:
        return img, []
    h, w = img.shape[:2]
    det = cv2.FaceDetectorYN.create(str(DET), "", (w, h), score_threshold=0.6)
    _, faces = det.detect(img)
    return img, [] if faces is None else list(faces)


def embedding(cv2, recognizer, img, face):
    aligned = recognizer.alignCrop(img, face)
    return recognizer.feature(aligned)


def analyze(master_path, target_path):
    import cv2
    rec = cv2.FaceRecognizerSF.create(str(REC), "")
    m_img, m_faces = detect_faces(cv2, master_path)
    t_img, t_faces = detect_faces(cv2, target_path)
    if not m_faces:
        return {"target": str(target_path), "error": "no_face_in_master"}
    if not t_faces:
        return {"target": str(target_path), "error": "no_face_detected", "similarity": 0.0, "faces": 0}
    m_emb = embedding(cv2, rec, m_img, m_faces[0])
    best = 0.0
    for f in t_faces:
        t_emb = embedding(cv2, rec, t_img, f)
        sim = float(rec.match(m_emb, t_emb, cv2.FaceRecognizerSF_FR_COSINE))
        best = max(best, sim)
    return {"target": str(target_path), "similarity": round(best, 4), "faces": len(t_faces)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("master")
    ap.add_argument("targets", nargs="+")
    ap.add_argument("--threshold", type=float, default=0.30)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    _load()
    results = [analyze(args.master, t) for t in args.targets]
    for r in results:
        r["pass"] = bool(r.get("similarity", 0) >= args.threshold)

    if args.json:
        print(json.dumps(results, ensure_ascii=False))
    else:
        for r in results:
            if "error" in r and r["error"] != "no_face_detected":
                print(f"ERROR {r['target']}: {r['error']}")
            else:
                mark = "PASS" if r["pass"] else "FAIL"
                print(f"{mark} {r['target']}: sim={r.get('similarity', 0):.3f} (thr {args.threshold}, faces {r.get('faces', 0)})")
    sys.exit(0 if all(r["pass"] for r in results) else 1)


if __name__ == "__main__":
    main()
