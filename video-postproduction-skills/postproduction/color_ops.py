"""Measured color work: per-clip statistics, shot matching through a generated LUT, adjacent-cut QA.

All math is on small decoded sRGB samples (pure Python) so results are reproducible and testable.
Thresholds are project inputs; the defaults are documented starting points, not an industry standard.
"""
import math
from pathlib import Path
import subprocess

from postproduction.common import Frozen, Nonempty
from postproduction.errors import ContractError
from postproduction.finish_ops import OpResult, _duration, apply_lut, sha256_file  # pyright: ignore[reportPrivateUsage]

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


def color_stats(path: Path, *, samples: int = 8) -> ColorStats:
    px = _pixels(path, samples)
    n = len(px)
    mean = tuple(sum(p[c] for p in px) / n / 255 for c in range(3))
    std = tuple(math.sqrt(sum((p[c] / 255 - mean[c]) ** 2 for p in px) / n) for c in range(3))
    labs = [_lab(p[0] / 255, p[1] / 255, p[2] / 255) for p in px]
    lab = tuple(sum(v[c] for v in labs) / n for c in range(3))
    low = sum(1 for p in px if max(p) <= 2) / n * 100
    high = sum(1 for p in px if min(p) >= 253) / n * 100
    return ColorStats(mean=(mean[0], mean[1], mean[2]), std=(std[0], std[1], std[2]), lab=(lab[0], lab[1], lab[2]),
                      clip_low_pct=low, clip_high_pct=high, pixels=n)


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


def shot_match(reference: Path, target: Path, dst: Path, cube: Path) -> OpResult:
    """Generate and apply a matching LUT; fails unless the result is measurably closer to the reference."""
    ref, before = color_stats(reference), color_stats(target)
    write_match_cube(before, ref, cube)
    applied = apply_lut(target, cube, dst)
    after = color_stats(dst)
    d0, d1 = delta_e(ref, before), delta_e(ref, after)
    if d1 >= d0:
        raise ContractError("color", f"shot match did not reduce ΔE ({d0:.2f} -> {d1:.2f})")
    return OpResult(op="shot_match", input_sha256=sha256_file(target), output_sha256=applied.output_sha256,
                    command=applied.command,
                    measurements={"delta_e_before": d0, "delta_e_after": d1, "reference_l": ref.lab[0],
                                  "lut_bytes": float(cube.stat().st_size)})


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
