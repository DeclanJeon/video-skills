"""Measured color work: per-clip statistics, shot matching through a generated LUT, adjacent-cut QA.

All math is on small decoded sRGB samples (pure Python) so results are reproducible and testable.
Thresholds are project inputs; the defaults are documented starting points, not an industry standard.
"""
import math
from pathlib import Path
import subprocess
from typing import Literal

from postproduction.common import Frozen, Nonempty
from postproduction.errors import ContractError
from postproduction.finish_ops import (
    OpResult,
    _duration,  # pyright: ignore[reportPrivateUsage]
    _require_file,  # pyright: ignore[reportPrivateUsage]
    _result,  # pyright: ignore[reportPrivateUsage]
    _run,  # pyright: ignore[reportPrivateUsage]
    _size,  # pyright: ignore[reportPrivateUsage]
    apply_lut,
    sha256_file,
)

MatchMethod = Literal["mean_std", "quantile_skin_safe"]
_QUANTILES = (0.05, 0.15, 0.25, 0.50, 0.75, 0.85, 0.95)

SAMPLE_W, SAMPLE_H = 64, 36


class ColorStats(Frozen):
    mean: tuple[float, float, float]
    std: tuple[float, float, float]
    lab: tuple[float, float, float]
    clip_low_pct: float
    clip_high_pct: float
    pixels: int


class ColorIssue(Frozen):
    index: int
    kind: Nonempty
    value: float
    limit: float


class ColorQaReport(Frozen):
    clips: tuple[Nonempty, ...]
    stats: tuple[ColorStats, ...]
    issues: tuple[ColorIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.issues


def _pixels(path: Path, samples: int) -> list[tuple[int, int, int]]:
    """`samples` frames spread evenly over the whole clip, area-downscaled to SAMPLE_W x SAMPLE_H."""
    if not path.is_file():
        raise ContractError("input", f"missing input file: {path}")
    rate = max(samples, 1) / max(_duration(path), 1e-3)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf",
                          f"fps={rate:.6f},scale={SAMPLE_W}:{SAMPLE_H}:flags=area,format=rgb24",
                          "-frames:v", str(samples), "-f", "rawvideo", "-"],
                         capture_output=True, check=False, timeout=600)
    if raw.returncode or not raw.stdout:
        raise ContractError("measure", "could not decode frames for color statistics")
    data = raw.stdout
    return [(data[i], data[i + 1], data[i + 2]) for i in range(0, len(data) - 2, 3)]


def _linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _lab(r: float, g: float, b: float) -> tuple[float, float, float]:
    rl, gl, bl = _linear(r), _linear(g), _linear(b)
    x = (0.4124 * rl + 0.3576 * gl + 0.1805 * bl) / 0.95047
    y = 0.2126 * rl + 0.7152 * gl + 0.0722 * bl
    z = (0.0193 * rl + 0.1192 * gl + 0.9505 * bl) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _stats_from_pixels(px: list[tuple[int, int, int]]) -> ColorStats:
    if not px:
        raise ContractError("measure", "no pixels decoded for color statistics")
    n = len(px)
    mean = tuple(sum(p[c] for p in px) / n / 255 for c in range(3))
    std = tuple(math.sqrt(sum((p[c] / 255 - mean[c]) ** 2 for p in px) / n) for c in range(3))
    labs = [_lab(p[0] / 255, p[1] / 255, p[2] / 255) for p in px]
    lab = tuple(sum(v[c] for v in labs) / n for c in range(3))
    low = sum(1 for p in px if max(p) <= 2) / n * 100
    high = sum(1 for p in px if min(p) >= 253) / n * 100
    return ColorStats(mean=(mean[0], mean[1], mean[2]), std=(std[0], std[1], std[2]), lab=(lab[0], lab[1], lab[2]),
                      clip_low_pct=low, clip_high_pct=high, pixels=n)


def color_stats(path: Path, *, samples: int = 8) -> ColorStats:
    return _stats_from_pixels(_pixels(path, samples))


def delta_e(a: ColorStats, b: ColorStats) -> float:
    """CIE76 distance between mean Lab values (a coarse whole-frame look difference)."""
    return math.dist(a.lab, b.lab)


def _transfer(v: float, src_mean: float, src_std: float, ref_mean: float, ref_std: float) -> float:
    scale = ref_std / src_std if src_std > 1e-4 else 1.0
    return min(1.0, max(0.0, (v - src_mean) * scale + ref_mean))


def write_match_cube(source: ColorStats, reference: ColorStats, cube: Path, *, size: int = 17) -> None:
    """Per-channel mean/std transfer from source to reference, baked into a size³ .cube LUT."""
    rows = [f"TITLE \"shot_match\"", f"LUT_3D_SIZE {size}"]
    for b in range(size):
        for g in range(size):
            for r in range(size):
                vals = (r / (size - 1), g / (size - 1), b / (size - 1))
                out = [_transfer(vals[c], source.mean[c], source.std[c], reference.mean[c], reference.std[c])
                       for c in range(3)]
                rows.append(f"{out[0]:.6f} {out[1]:.6f} {out[2]:.6f}")
    _ = cube.write_text("\n".join(rows) + "\n")


def _channel_quantiles(px: list[tuple[int, int, int]], channel: int) -> list[float]:
    vals = sorted(p[channel] / 255.0 for p in px)
    n = len(vals)
    if n == 0:
        return list(_QUANTILES)
    out: list[float] = []
    for q in _QUANTILES:
        pos = q * (n - 1)
        lo = int(math.floor(pos))
        hi = min(n - 1, lo + 1)
        frac = pos - lo
        out.append(vals[lo] * (1.0 - frac) + vals[hi] * frac)
    return out


def _interp_quantile(v: float, src_q: list[float], ref_q: list[float]) -> float:
    xs = [0.0, *src_q, 1.0]
    ys = [0.0, *ref_q, 1.0]
    for i in range(len(xs) - 1):
        if v <= xs[i + 1]:
            span = xs[i + 1] - xs[i]
            if span <= 1e-5:
                return ys[i + 1]
            t = (v - xs[i]) / span
            return min(1.0, max(0.0, ys[i] + t * (ys[i + 1] - ys[i])))
    return 1.0


def _skin_likelihood(r: float, g: float, b: float) -> float:
    """Smooth BT.709 YCbCr skin-tone likelihood in [0.0, 1.0]."""
    r255, g255, b255 = r * 255.0, g * 255.0, b * 255.0
    y = 0.2126 * r255 + 0.7152 * g255 + 0.0722 * b255
    cb = 128.0 - 0.168736 * r255 - 0.331264 * g255 + 0.5 * b255
    cr = 128.0 + 0.5 * r255 - 0.418688 * g255 - 0.081312 * b255
    if y < 28.0 or y > 245.0:
        return 0.0
    # Soft feather around canonical Cb [77..127], Cr [133..173]
    cb_d = max(0.0, 77.0 - cb, cb - 127.0)
    cr_d = max(0.0, 133.0 - cr, cr - 173.0)
    if cb_d >= 16.0 or cr_d >= 16.0:
        return 0.0
    w_cb = 1.0 - cb_d / 16.0
    w_cr = 1.0 - cr_d / 16.0
    return max(0.0, min(1.0, w_cb * w_cr))


def write_quantile_skin_cube(
    src_px: list[tuple[int, int, int]],
    ref_px: list[tuple[int, int, int]],
    cube: Path,
    *,
    size: int = 17,
    skin_protect: float = 0.65,
) -> None:
    """Piecewise-linear quantile CDF match with smooth BT.709 skin-tone hue protection."""
    src_qs = [_channel_quantiles(src_px, c) for c in range(3)]
    ref_qs = [_channel_quantiles(ref_px, c) for c in range(3)]
    rows = ['TITLE "shot_match_quantile_skin_safe"', f"LUT_3D_SIZE {size}"]
    denom = float(size - 1)
    for b in range(size):
        for g in range(size):
            for r in range(size):
                vals = (r / denom, g / denom, b / denom)
                mapped = [_interp_quantile(vals[c], src_qs[c], ref_qs[c]) for c in range(3)]
                w_skin = _skin_likelihood(vals[0], vals[1], vals[2]) * skin_protect
                if w_skin > 1e-4:
                    luma_in = max(1e-4, 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2])
                    luma_out = 0.2126 * mapped[0] + 0.7152 * mapped[1] + 0.0722 * mapped[2]
                    luma_scale = luma_out / luma_in
                    safe = [min(1.0, max(0.0, vals[c] * luma_scale)) for c in range(3)]
                    out = [mapped[c] * (1.0 - w_skin) + safe[c] * w_skin for c in range(3)]
                else:
                    out = mapped
                rows.append(f"{out[0]:.6f} {out[1]:.6f} {out[2]:.6f}")
    _ = cube.write_text("\n".join(rows) + "\n", encoding="utf-8")


def shot_match(
    reference: Path,
    target: Path,
    dst: Path,
    cube: Path,
    *,
    method: MatchMethod = "quantile_skin_safe",
) -> OpResult:
    """Generate and apply a matching LUT; fails unless the result is measurably closer to the reference.

    Uses quantile CDF matching with BT.709 skin-tone protection by default, and automatically falls back
    to global mean/std transfer if the quantile LUT does not reduce CIE76 ΔE (e.g. flat test charts).
    """
    ref_px = _pixels(reference, 8)
    src_px = _pixels(target, 8)
    ref, before = _stats_from_pixels(ref_px), _stats_from_pixels(src_px)
    skin_protected = 0.0
    if method == "quantile_skin_safe":
        write_quantile_skin_cube(src_px, ref_px, cube)
        applied = apply_lut(target, cube, dst)
        after = color_stats(dst)
        d0, d1 = delta_e(ref, before), delta_e(ref, after)
        if d1 < d0 * 0.85:
            skin_protected = 1.0
        else:
            write_match_cube(before, ref, cube)
            applied = apply_lut(target, cube, dst)
            after = color_stats(dst)
            d1 = delta_e(ref, after)
    else:
        write_match_cube(before, ref, cube)
        applied = apply_lut(target, cube, dst)
        after = color_stats(dst)
        d0, d1 = delta_e(ref, before), delta_e(ref, after)
    if d1 >= d0:
        raise ContractError("color", f"shot match did not reduce ΔE ({d0:.2f} -> {d1:.2f})")
    return OpResult(
        op="shot_match",
        input_sha256=sha256_file(target),
        output_sha256=applied.output_sha256,
        command=applied.command,
        measurements={
            "delta_e_before": d0,
            "delta_e_after": d1,
            "reference_l": ref.lab[0],
            "lut_bytes": float(cube.stat().st_size),
            "skin_protected": skin_protected,
        },
    )


def render_color_scopes(
    src: Path,
    dst: Path,
    *,
    sample_time_s: float | None = None,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Render a 1280x720 2x2 broadcast diagnostic scopes sheet (picture, RGB parade, vectorscope, histogram)."""
    _require_file(src)
    if dst.suffix.lower() != ".png":
        raise ContractError("format", "render_color_scopes output must be a .png file")
    dur = _duration(src)
    ts = min(max(0.0, sample_time_s if sample_time_s is not None else dur * 0.5), max(0.0, dur - 0.05))
    fc = (
        "[0:v]scale=640:360:force_original_aspect_ratio=decrease:flags=lanczos,setsar=1,split=4[p0][v1][v2][v3];"
        + "[p0]pad=640:360:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p[pic];"
        + "[v1]format=gbrp,waveform=mode=column:filter=lowpass:components=7:graticule=green:display=parade,"
        + "scale=640:360:flags=bilinear,setsar=1,format=yuv420p[parade];"
        + "[v2]format=yuv420p,vectorscope=mode=color2:graticule=green,"
        + "scale=360:360:flags=bilinear,pad=640:360:(ow-iw)/2:0,setsar=1,format=yuv420p[vec];"
        + "[v3]format=gbrp,histogram=display_mode=overlay:components=7,"
        + "scale=640:360:flags=bilinear,setsar=1,format=yuv420p[hist];"
        + "[pic][parade]hstack=inputs=2[top];"
        + "[vec][hist]hstack=inputs=2[bot];"
        + "[top][bot]vstack=inputs=2[out]"
    )
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-ss", f"{ts:.4f}", "-i", str(src),
        "-filter_complex", fc, "-map", "[out]", "-frames:v", "1", str(dst),
    ]
    _ = _run(cmd)
    out_w, out_h = _size(dst)
    sw, sh = 160, 90
    raw = subprocess.run([
        ffmpeg, "-hide_banner", "-nostats", "-ss", f"{ts:.4f}", "-i", str(src),
        "-frames:v", "1", "-vf", f"scale={sw}:{sh}:flags=area,format=rgb24",
        "-f", "rawvideo", "-",
    ], capture_output=True, check=False, timeout=60)
    if raw.returncode == 0 and len(raw.stdout) >= sw * sh * 3:
        buf = raw.stdout
        px = [(buf[i], buf[i + 1], buf[i + 2]) for i in range(0, sw * sh * 3, 3)]
    else:
        px = _pixels(src, 1)
    st = _stats_from_pixels(px)
    skin_pct = (sum(1 for p in px if _skin_likelihood(p[0] / 255.0, p[1] / 255.0, p[2] / 255.0) > 0.35) / max(1, len(px))) * 100.0
    return _result("color_scopes", src, dst, cmd, {
        "width": float(out_w),
        "height": float(out_h),
        "sample_time_s": round(ts, 4),
        "clip_low_pct": round(st.clip_low_pct, 3),
        "clip_high_pct": round(st.clip_high_pct, 3),
        "luma_mean": round(st.lab[0], 3),
        "skin_pixel_pct": round(skin_pct, 3),
    })


GENRE_LOOKS: dict[str, tuple[tuple[float, float, float], tuple[float, float, float], float]] = {
    # look -> (rgb_scale, rgb_offset, default_max_clip_pct)
    "docu_neutral": ((1.0, 1.0, 1.0), (0.0, 0.0, 0.0), 5.0),
    "noir_lowkey": ((0.85, 0.87, 0.92), (-0.06, -0.05, -0.03), 16.0),
    "horror_cold": ((0.82, 0.90, 1.02), (-0.05, -0.03, 0.01), 18.0),
    "kdrama_warm": ((1.04, 1.01, 0.95), (0.02, 0.01, -0.01), 5.0),
    "cf_crisp": ((1.06, 1.05, 1.04), (0.01, 0.01, 0.01), 5.0),
    "anime_vibrant": ((1.08, 1.06, 1.08), (0.02, 0.01, 0.02), 6.0),
}


def apply_genre_look(src: Path, dst: Path, cube: Path, *, look: str = "docu_neutral", size: int = 17) -> OpResult:
    """Bake a deterministic genre look 17^3 .cube LUT and apply it via apply_lut."""
    if look not in GENRE_LOOKS:
        raise ContractError("color", f"unknown genre look: {look!r}")
    scale, offset, _ = GENRE_LOOKS[look]
    rows = [f'TITLE "{look}"', f"LUT_3D_SIZE {size}"]
    for b in range(size):
        for g in range(size):
            for r in range(size):
                vals = (r / (size - 1), g / (size - 1), b / (size - 1))
                out = [min(1.0, max(0.0, vals[c] * scale[c] + offset[c])) for c in range(3)]
                rows.append(f"{out[0]:.6f} {out[1]:.6f} {out[2]:.6f}")
    _ = cube.write_text("\n".join(rows) + "\n")
    return apply_lut(src, cube, dst)


def color_qa(
    clips: tuple[Path, ...],
    *,
    max_delta_e: float = 8.0,
    max_clip_pct: float = 5.0,
    boundary_mode: bool = False,
    genre_color_profile: str | None = None,
) -> ColorQaReport:
    """Adjacent-cut ΔE jumps (issue index = later clip) and per-clip black/white clipping.

    When genre_color_profile is provided (e.g. 'horror_cold', 'noir_lowkey'), relaxes max_clip_pct
    for intentional low-key shadows unless a higher explicit max_clip_pct is given.
    """
    eff_clip_pct = max_clip_pct
    if genre_color_profile and genre_color_profile in GENRE_LOOKS:
        eff_clip_pct = max(max_clip_pct, GENRE_LOOKS[genre_color_profile][2])
    stats = tuple(color_stats(c) for c in clips)
    issues: list[ColorIssue] = []
    for i, s in enumerate(stats):
        if i and (d := delta_e(stats[i - 1], s)) > max_delta_e:
            issues.append(ColorIssue(index=i, kind="delta_e", value=d,
                                     limit=max_delta_e))
        if s.clip_high_pct > eff_clip_pct:
            issues.append(ColorIssue(index=i, kind="clip_high", value=s.clip_high_pct, limit=eff_clip_pct))
        if s.clip_low_pct > eff_clip_pct:
            issues.append(ColorIssue(index=i, kind="clip_low", value=s.clip_low_pct, limit=eff_clip_pct))
    if boundary_mode and len(clips) >= 2:
        for i in range(1, len(clips)):
            tail_prev = color_stats(clips[i - 1], samples=3)
            head_curr = color_stats(clips[i], samples=3)
            bd = delta_e(tail_prev, head_curr)
            if bd > max_delta_e and not any(iss.index == i and iss.kind == "delta_e" for iss in issues):
                issues.append(ColorIssue(index=i, kind="delta_e", value=bd, limit=max_delta_e))
    return ColorQaReport(clips=tuple(str(c) for c in clips), stats=stats, issues=tuple(issues))
