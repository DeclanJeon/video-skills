#!/usr/bin/env python3
"""영상 → 3구간 윈도우(0%·40%·75%) → 샷당 3프레임 시트 이미지.

파일럿 결과 P-1(ffmpeg scene>0.15 정본), P-3(3프레임), P-11(구간 표집 필수).
네트워크 없음. ffmpeg/ffprobe, Pillow 필요.
usage: sample_sheets.py VIDEO --id ID --out DIR [--shots 10]
"""
from __future__ import annotations
import argparse, json, re, subprocess, sys
from pathlib import Path

FRACS = (0.0, 0.40, 0.75)
MIN_SHOT_S = 0.12


def probe_duration(path: str) -> float:
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", path])
    return float(out)


def detect_cuts(path: str, t0: float, length: float, thr: float = 0.15) -> list[float]:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", f"{t0:.3f}", "-t", f"{length:.3f}", "-i", path,
                        "-vf", f"select='gt(scene,{thr})',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [t0 + float(x) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


def build_windows(path: str, duration: float | None = None, shots_per: int = 10,
                  span: float = 80.0, thr: float = 0.15) -> list[dict]:
    d = duration if duration is not None else probe_duration(path)
    wins = []
    for wi, frac in enumerate(FRACS):
        t0 = 0.0 if wi == 0 else d * frac
        cuts = sorted(c for c in detect_cuts(path, t0, span, thr) if c >= t0)
        edges = [t0] + cuts[:shots_per]
        end = cuts[shots_per] if len(cuts) > shots_per else min(d, t0 + span)
        edges.append(end)
        shots = [{"start": round(edges[i], 3), "end": round(edges[i + 1], 3)}
                 for i in range(len(edges) - 1) if edges[i + 1] - edges[i] >= MIN_SHOT_S][:shots_per]
        if shots:
            wins.append({"w": wi, "shots": shots})
    return wins


def grab_frame(path: str, t: float, out: Path, fw: int, fh: int, backoff=(0.0, 0.15, 0.4, 1.0)) -> bool:
    """t 시점 프레임 1장. 영상 끝에 너무 가까워 실패하면 시점을 앞으로 물려 재시도한다."""
    for b in backoff:
        out.unlink(missing_ok=True)
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(0, t - b):.3f}", "-i", path,
                            "-frames:v", "1", "-vf", f"scale={fw}:{fh}", str(out)], capture_output=True)
        if r.returncode == 0 and out.exists() and out.stat().st_size > 0:
            return True
    return False


def render_sheet(path: str, shots: list[dict], out: Path, cols: int = 2, fw: int = 320, fh: int = 180) -> Path:
    from PIL import Image, ImageDraw
    rows = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (fw * 3 * cols, fh * rows), "black")
    d = ImageDraw.Draw(sheet)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.jpg")
    for i, s in enumerate(shots):
        dur = s["end"] - s["start"]
        m = min(0.1, dur * 0.15)
        ts = [s["start"] + m, (s["start"] + s["end"]) / 2, s["end"] - m]
        x0, y0 = (i % cols) * fw * 3, (i // cols) * fh
        for k, t in enumerate(ts):
            if grab_frame(path, t, tmp, fw, fh):
                sheet.paste(Image.open(tmp), (x0 + k * fw, y0))
            else:                                   # 끝내 실패하면 검은 칸 + 표시(전체 실패 방지)
                d.text((x0 + k * fw + 8, y0 + 40), "NO FRAME", fill="red")
            d.line([x0 + k * fw, y0, x0 + k * fw, y0 + fh], fill="red")
        d.rectangle([x0, y0, x0 + 250, y0 + 20], fill="black")
        d.text((x0 + 4, y0 + 2), f"#{i + 1:02d} {s['start']:.1f}-{s['end']:.1f}s ({dur:.1f}s)", fill="yellow")
    tmp.unlink(missing_ok=True)
    sheet.save(out, quality=80)
    return out


def run(video: str, vid: str, outdir: Path, shots_per: int) -> dict:
    wins = build_windows(video, shots_per=shots_per)
    for w in wins:
        w["sheet"] = str(render_sheet(video, w["shots"], outdir / "sheets" / f"{vid}_w{w['w']}.jpg"))
    meta = {"vid": vid, "video": video, "windows": wins}
    (outdir / f"{vid}.windows.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    ap.add_argument("video"); ap.add_argument("--id", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--shots", type=int, default=10)
    a = ap.parse_args(argv)
    meta = run(a.video, a.id, Path(a.out), a.shots)
    print(json.dumps({"vid": meta["vid"], "windows": [(w["w"], len(w["shots"])) for w in meta["windows"]]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
