#!/usr/bin/env python3
"""voice_gate.py — 화자 목소리 일관성 QA 게이트.

클립 오디오의 기본주파수(f0) 중앙값을 autocorrelation으로 측정하고,
레퍼런스(첫 승인 컷) 대비 허용 편차 안인지 검증한다.

Usage:
  # 레퍼런스 측정
  python3 voice_gate.py measure CLIP.mp4 [--json]
  # 게이트: ref 컷 기준 ±tolerance% 안인지
  python3 voice_gate.py gate REF.wav TARGET1 [TARGET2...] [--tolerance 12]
Exit: 0 pass / 1 fail / 2 error
"""
import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path


def to_wav16(src, dst):
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(dst)],
        check=True)


def measure_f0(wav_path):
    import numpy as np
    with wave.open(str(wav_path)) as w:
        if w.getsampwidth() != 2:
            return {"error": f"unsupported_sample_width_{w.getsampwidth() * 8}bit"}
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
    if x.size == 0:
        return {"error": "empty_audio"}
    x /= (np.abs(x).max() + 1e-9)
    f0s = []
    win = int(0.04 * sr)
    for i in range(0, len(x) - win, int(0.02 * sr)):
        seg = x[i:i + win]
        if np.sqrt((seg ** 2).mean()) < 0.02:
            continue
        ac = np.correlate(seg, seg, "full")[win - 1:]
        ac /= (ac[0] + 1e-9)
        lo, hi = int(sr / 400), int(sr / 70)
        peak = lo + int(np.argmax(ac[lo:hi]))
        if ac[peak] > 0.3:
            f0s.append(sr / peak)
    if not f0s:
        return {"error": "no_voiced_frames"}
    import numpy as np
    f0s = np.array(f0s)
    sp = np.abs(np.fft.rfft(x))
    fr = np.fft.rfftfreq(len(x), 1 / sr)
    cent = float((sp * fr).sum() / (sp.sum() + 1e-9))
    return {
        "f0_median": round(float(np.median(f0s)), 1),
        "f0_p25": round(float(np.percentile(f0s, 25)), 1),
        "f0_p75": round(float(np.percentile(f0s, 75)), 1),
        "spectral_centroid": round(cent, 1),
        "voiced_frames": int(len(f0s)),
    }


def measure_any(path):
    path = Path(path)
    if path.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm"):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as t:
            tmp_path = Path(t.name)
        try:
            to_wav16(path, tmp_path)
            return measure_f0(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)
    return measure_f0(path)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("src")
    g = sub.add_parser("gate")
    g.add_argument("ref")
    g.add_argument("targets", nargs="+")
    g.add_argument("--tolerance", type=float, default=12.0, help="percent")
    args = ap.parse_args()

    if args.cmd == "measure":
        print(json.dumps(measure_any(args.src), ensure_ascii=False))
        return

    ref = measure_any(args.ref)
    if "error" in ref:
        sys.exit(f"ref error: {ref['error']}")
    f0r = ref["f0_median"]
    lo = f0r * (1 - args.tolerance / 100)
    hi = f0r * (1 + args.tolerance / 100)
    print(f"ref f0 {f0r}Hz, accept {lo:.0f}-{hi:.0f}Hz (±{args.tolerance}%)")
    ok = True
    for t in args.targets:
        r = measure_any(t)
        if "error" in r:
            print(f"ERROR {t}: {r['error']}")
            ok = False
            continue
        p = lo <= r["f0_median"] <= hi
        ok &= p
        print(f"{'PASS' if p else 'FAIL'} {t}: f0 {r['f0_median']}Hz centroid {r['spectral_centroid']}Hz")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
