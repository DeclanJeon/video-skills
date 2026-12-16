"""Remote: upscale a video frame-by-frame with a Real-ESRGAN family model to 1080p by default; audio copied."""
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


def main(argv: list[str] | None = None) -> int:
    import torch  # noqa: PLC0415
    from spandrel import ModelLoader  # noqa: PLC0415

    args = list(sys.argv[1:] if argv is None else argv)
    raw_scale = "--raw-scale" in args
    args = [a for a in args if a != "--raw-scale"]
    if len(args) < 3:
        print("usage: upscale.py <src> <dst> <model_name> [1080p|scale] [--raw-scale]", file=sys.stderr)
        return 2
    src, dst, name = args[0], args[1], args[2]
    target = args[3] if len(args) >= 4 else "1080p"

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
    assert enc.returncode == 0 and dec.returncode == 0
    print(json.dumps({
        "frames": n,
        "seconds": round(time.time() - t, 2),
        "in": [w, h],
        "out": [ow, oh],
        "target": "1080p" if not raw_scale else target,
        "model": name,
        "model_sha256": digest,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
