#!/usr/bin/env python3
"""color_grade.py — P7 포스트프로덕션 전용 컷별 측정 → 씬 타겟 보정 → 통일 필름 커브(DES-85).

Note: 색보정 필터 생성·적용은 포스트프로덕션(`P7`, `color-finisher`) 전담이다.
`GEN`/`QA5` 프로덕션 단계에서는 실행하지 않는다.

1) measure: 컷/프레임의 meanY, 온도(R-B), 채도를 측정
2) grade:   측정값을 타겟으로 보정하는 ffmpeg 필터 문자열 생성

Usage:
  python3 color_grade.py measure IMG [IMG...]
  python3 color_grade.py filter --meanY 80 --temp 34 --target-meanY 85 --target-temp 30
"""
import argparse
import sys


def measure_img(path):
    import numpy as np
    from PIL import Image
    im = np.array(Image.open(path).convert("RGB").resize((160, 90))).astype(float)
    r, g, b = im[:, :, 0].mean(), im[:, :, 1].mean(), im[:, :, 2].mean()
    y = 0.299 * r + 0.587 * g + 0.114 * b
    mx = im.max(axis=2)
    mn = im.min(axis=2)
    sat = float(((mx - mn) / (mx + 1e-9)).mean() * 100)
    return {"path": str(path), "meanY": round(float(y), 1), "temp": round(float(r - b), 1), "sat": round(sat, 1)}


def grade_filter(mean_y, temp, target_mean_y, target_temp, sat_ratio=1.0):
    """ffmpeg eq/colorbalance 필터 문자열. 밝기는 gamma, 온도는 colorbalance midtones."""
    gamma = max(0.7, min(1.4, target_mean_y / max(mean_y, 1)))
    # temp diff positive = 소스가 타겟보다 따뜻함 → 빨강 줄이고 파랑 올림
    d = (target_temp - temp) / 100.0  # 스케일 경험치
    rs = max(-0.3, min(0.3, d * 0.6))
    bs = max(-0.3, min(0.3, -d * 0.6))
    parts = [f"eq=gamma={gamma:.3f}:saturation={sat_ratio:.2f}",
             f"colorbalance=rm={rs:.3f}:bm={bs:.3f}:gm=0"]
    return ",".join(parts)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("imgs", nargs="+")
    f = sub.add_parser("filter")
    f.add_argument("--meanY", type=float, required=True)
    f.add_argument("--temp", type=float, required=True)
    f.add_argument("--target-meanY", type=float, required=True)
    f.add_argument("--target-temp", type=float, required=True)
    f.add_argument("--sat", type=float, default=1.0)
    args = ap.parse_args()

    if args.cmd == "measure":
        for im in args.imgs:
            r = measure_img(im)
            print(f"{r['path']}: meanY {r['meanY']} temp {r['temp']:+} sat {r['sat']}%")
    else:
        print(grade_filter(args.meanY, args.temp, args.target_meanY, args.target_temp, args.sat))


if __name__ == "__main__":
    main()
