"""Remote: upscale a video frame-by-frame with a Real-ESRGAN family model to 1080p by default; audio copied.

Method disclosure (DES-63 round 6): ai_remote per-frame upscale; temporal
consistency is NOT guaranteed (flicker possible) and explicit approval is
required. --raw-scale (arbitrary multiplier, bypasses the 1080p rule) only
runs with an explicit --raw-scale-approval "<record>" argument. Output
fps/duration/audio sync are measured with ffprobe and reported in the result
JSON; on failure the partial output is marked invalid (<dst>.invalid.json).
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request

MODELS = {
    "realesr-general-x4v3": (
        "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth",
        "8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292",
    ),
    "RealESRGAN_x4plus": (
        "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth",
        "4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1",
    ),
}

DEFAULT_TARGET_SHORT_EDGE = 1080


def _round_even(value: float) -> int:
    return max(2, int(round(value / 2.0)) * 2)


def target_1080p_dimensions(width: int, height: int, *, target_short_edge: int = DEFAULT_TARGET_SHORT_EDGE) -> tuple[int, int]:
    """Compute canonical 1080p target dimensions preserving aspect ratio with even pixels.

    16:9 landscape (e.g. 854x480, 832x480, 1280x720) -> (1920, 1080)
    9:16 portrait  (e.g. 480x854, 480x832, 720x1280) -> (1080, 1920)
    1:1 square     (e.g. 480x480)                    -> (1080, 1080)
    Other aspects: short edge = target_short_edge (1080), long edge rounded to nearest even int.
    """
    if width <= 0 or height <= 0:
        raise ValueError(f"invalid source dimensions: {width}x{height}")
    short = _round_even(float(target_short_edge))
    if width == height:
        return (short, short)
    if width > height:
        ratio = width / height
        if short == 1080 and abs(ratio - (16.0 / 9.0)) < 0.08:
            return (1920, 1080)
        return (_round_even(ratio * short), short)
    ratio = height / width
    if short == 1080 and abs(ratio - (16.0 / 9.0)) < 0.08:
        return (1080, 1920)
    return (short, _round_even(ratio * short))


def resolve_output_dimensions(width: int, height: int, target: str = "1080p", *, raw_scale: bool = False) -> tuple[int, int]:
    """Resolve output size; defaults to 1080p unless raw_scale=True with an integer multiplier."""
    norm = target.strip().lower()
    if norm in ("", "1080p", "1080", "fhd"):
        return target_1080p_dimensions(width, height, target_short_edge=DEFAULT_TARGET_SHORT_EDGE)
    if raw_scale and norm.isdigit():
        scale = int(norm)
        if scale < 1:
            raise ValueError(f"invalid scale: {scale}")
        return (_round_even(width * scale), _round_even(height * scale))
    if norm.isdigit():
        # Legacy positional scale argument still targets 1080p unless --raw-scale is passed.
        return target_1080p_dimensions(width, height, target_short_edge=DEFAULT_TARGET_SHORT_EDGE)
    raise ValueError(f"unsupported upscale target: {target!r} (expected '1080p')")


TEMPORAL_DISCLOSURE = "ai_remote per-frame upscale; temporal consistency not guaranteed (flicker possible)"


def parse_cli(args: list[str]) -> dict:
    """Parse CLI; --raw-scale without an approval record is refused."""
    raw_scale = "--raw-scale" in args
    args = [a for a in args if a != "--raw-scale"]
    approval = None
    if "--raw-scale-approval" in args:
        idx = args.index("--raw-scale-approval")
        if idx + 1 >= len(args) or not args[idx + 1].strip():
            raise ValueError("--raw-scale-approval requires a non-empty approval record")
        approval = args[idx + 1].strip()
        args = args[:idx] + args[idx + 2:]
    if raw_scale and not approval:
        raise ValueError(
            "--raw-scale bypasses the 1080p rule and requires explicit approval: "
            'pass --raw-scale-approval "<who approved what, when>"'
        )
    if len(args) < 3:
        raise ValueError("usage: upscale.py <src> <dst> <model_name> [1080p|scale] [--raw-scale --raw-scale-approval TEXT]")
    return {
        "src": args[0], "dst": args[1], "model": args[2],
        "target": args[3] if len(args) >= 4 else "1080p",
        "raw_scale": raw_scale, "raw_scale_approval": approval,
    }


def _fps(rate: str | None) -> float | None:
    if not rate:
        return None
    try:
        num, _, den = str(rate).partition("/")
        value = float(num) / float(den) if den else float(num)
        return round(value, 3) if value > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def probe_media(path: str) -> dict:
    """ffprobe fps/duration/audio-duration for sync verification (None when absent)."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,r_frame_rate,avg_frame_rate,duration",
         "-show_entries", "format=duration", "-of", "json", path],
        capture_output=True, text=True, check=False,
    )
    meta: dict = {"width": None, "height": None, "fps": None, "duration_s": None, "audio_duration_s": None}
    if out.returncode != 0 or not out.stdout.strip():
        return meta
    data = json.loads(out.stdout)
    for stream in data.get("streams") or []:
        if stream.get("codec_type") == "video" and meta["width"] is None:
            meta["width"] = stream.get("width")
            meta["height"] = stream.get("height")
            meta["fps"] = _fps(stream.get("avg_frame_rate") or stream.get("r_frame_rate"))
            if stream.get("duration"):
                meta["duration_s"] = round(float(stream["duration"]), 3)
        elif stream.get("codec_type") == "audio" and stream.get("duration"):
            meta["audio_duration_s"] = round(float(stream["duration"]), 3)
    fmt_dur = (data.get("format") or {}).get("duration")
    if meta["duration_s"] is None and fmt_dur:
        meta["duration_s"] = round(float(fmt_dur), 3)
    return meta


def assess_sync(src_meta: dict, dst_meta: dict, *, tolerance_s: float = 0.15) -> dict:
    """Compare input/output fps, duration and audio sync; unknown stays unknown, never PASS."""
    def _diff(a, b):
        return round(abs(a - b), 3) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else None

    fps_diff = _diff(src_meta.get("fps"), dst_meta.get("fps"))
    dur_diff = _diff(src_meta.get("duration_s"), dst_meta.get("duration_s"))
    audio_diff = _diff(dst_meta.get("audio_duration_s"), dst_meta.get("duration_s"))
    checks = {
        "fps_match": None if fps_diff is None else fps_diff <= 0.05,
        "duration_match": None if dur_diff is None else dur_diff <= tolerance_s,
        "audio_sync": None if audio_diff is None else audio_diff <= tolerance_s,
    }
    known = [v for v in checks.values() if v is not None]
    return {
        "src": src_meta, "dst": dst_meta,
        "fps_diff": fps_diff, "duration_diff_s": dur_diff, "audio_vs_video_diff_s": audio_diff,
        "checks": checks,
        "sync_ok": bool(known) and all(known),
        "sync_verified": len(known) == len(checks),
    }


def mark_invalid(dst: str, reason: str, verification: dict | None = None) -> str:
    """Mark a partial/failed output invalid next to the file; returns the marker path."""
    marker = f"{dst}.invalid.json"
    with open(marker, "w", encoding="utf-8") as fh:
        json.dump({"valid": False, "output": dst, "reason": reason, "verification": verification}, fh, indent=2)
        fh.write("\n")
    return marker


def main(argv: list[str] | None = None) -> int:
    import torch  # noqa: PLC0415
    from spandrel import ModelLoader  # noqa: PLC0415

    try:
        cli = parse_cli(list(sys.argv[1:] if argv is None else argv))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    src, dst, name = cli["src"], cli["dst"], cli["model"]
    target, raw_scale = cli["target"], cli["raw_scale"]

    url, digest = MODELS[name]
    path = f"/content/{name}.pth"
    if not os.path.exists(path):
        urllib.request.urlretrieve(url, path)
    assert hashlib.sha256(open(path, "rb").read()).hexdigest() == digest, "model hash mismatch"
    model = ModelLoader().load_from_file(path).cuda().eval().half()
    probe = json.loads(
        subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", src],
            capture_output=True, text=True, check=True,
        ).stdout
    )["streams"][0]
    w, h, rate = int(probe["width"]), int(probe["height"]), probe["r_frame_rate"]
    ow, oh = resolve_output_dimensions(w, h, target=target, raw_scale=raw_scale)

    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ow}x{oh}", "-r", rate, "-i", "-",
            "-i", src, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
            "-pix_fmt", "yuv420p", "-c:a", "copy", dst,
        ],
        stdin=subprocess.PIPE,
    )
    assert dec.stdout is not None and enc.stdin is not None
    n, t = 0, time.time()
    with torch.no_grad():
        while True:
            buf = dec.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            x = torch.frombuffer(bytearray(buf), dtype=torch.uint8).view(h, w, 3).permute(2, 0, 1)[None].cuda().half().div(255)
            y = model(x)
            if y.shape[-1] != ow or y.shape[-2] != oh:
                y = torch.nn.functional.interpolate(y, size=(oh, ow), mode="bicubic", align_corners=False)
            enc.stdin.write(y.clamp(0, 1).mul(255).round().byte()[0].permute(1, 2, 0).contiguous().cpu().numpy().tobytes())
            n += 1
    enc.stdin.close()
    enc.wait()
    dec.wait()
    verification = assess_sync(probe_media(src), probe_media(dst)) if os.path.exists(dst) else None
    ok = enc.returncode == 0 and dec.returncode == 0 and bool(verification and verification["sync_ok"])
    result = {
        "valid": ok,
        "frames": n,
        "seconds": round(time.time() - t, 2),
        "in": [w, h],
        "out": [ow, oh],
        "target": "1080p" if not raw_scale else target,
        "raw_scale_approval": cli["raw_scale_approval"],
        "method": "ai_remote",
        "disclosure": TEMPORAL_DISCLOSURE,
        "model": name,
        "model_sha256": digest,
        "verification": verification,
    }
    if not ok:
        reason = (
            f"encoder/decoder failed (enc={enc.returncode}, dec={dec.returncode})"
            if enc.returncode != 0 or dec.returncode != 0
            else "output fps/duration/audio sync verification failed or unverifiable"
        )
        result["invalid_marker"] = mark_invalid(dst, reason, verification)
        result["invalid_reason"] = reason
    print(json.dumps(result))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
