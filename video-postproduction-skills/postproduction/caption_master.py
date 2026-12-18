"""Native FilmCraft caption track: approved cues -> sidecar (+ optional burn-in), then independent checks.

Checks: sidecar parses back to exactly the approved frames/text, frame count is unchanged, burned text sits
inside title-safe (5 % margins) at every cue, and frames outside cues are left untouched.
"""
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Literal

from postproduction.caption_zones import HardZones, violating_boxes
from postproduction.common import Digest, Frozen, Nonempty
from postproduction.errors import ContractError
from postproduction.finish_ops import sha256_file
from postproduction.probe_models import Projection
from postproduction.subtitles import SubCue, lint_subtitles, parse_sidecar, wrap_text

SAFE_MARGIN = 0.05
DIFF_LEVEL = 40
# 큐 밖 프레임 변경률 상한(%). 측정만 하고 판정하지 않던 것을 문서 계약대로 강제한다.
GAP_CHANGED_MAX_PCT = 0.5


class _ImportResult(Projection):
    items: tuple[int, ...]


class CaptionReport(Frozen):
    op: Literal["caption_master"] = "caption_master"
    input_sha256: Digest
    output_sha256: Digest
    sidecar_path: Nonempty
    sidecar_sha256: Digest
    command: tuple[str, ...]
    measurements: dict[str, float]


def _probe(path: Path) -> tuple[int, int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,nb_read_frames", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True, timeout=300).stdout.strip().rstrip(",")
    w, h, n = (int(x) for x in out.split(","))
    return w, h, n


def _run_fc(binary: str, args: list[str], script: list[dict[str, object]], work: Path) -> list[dict[str, object]]:
    path = work / f"step{len(list(work.glob('step*.jsonl')))}.jsonl"
    _ = path.write_text("\n".join(json.dumps(s, ensure_ascii=False) for s in script) + "\n")
    done = subprocess.run([binary, *args, "run", str(path)], capture_output=True, text=True, timeout=1800, check=False)
    lines: list[dict[str, object]] = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    if done.returncode or len(lines) != len(script) or not all(line.get("ok") is True for line in lines):
        raise ContractError("native", f"FilmCraft caption step failed: {done.stderr[-300:] or done.stdout[-300:]}")
    return lines


def _gray(path: Path, frame: int, fps: int, w: int, h: int) -> bytes:
    t = float(Fraction(frame, fps) + Fraction(1, 2 * fps))
    return subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.6f}", "-i", str(path), "-frames:v", "1",
                           "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                          capture_output=True, check=True, timeout=120).stdout


def _diff_box(a: bytes, b: bytes, w: int) -> tuple[int, tuple[int, int, int, int] | None]:
    xs: list[int] = []
    ys: list[int] = []
    for i, (p, q) in enumerate(zip(a, b, strict=False)):
        if abs(p - q) > DIFF_LEVEL:
            ys.append(i // w)
            xs.append(i % w)
    if not xs:
        return 0, None
    return len(xs), (min(xs), min(ys), max(xs), max(ys))


def caption_master(src: Path, cues: tuple[SubCue, ...], dst: Path, *, fps: int, sidecar: Literal["srt", "vtt"],
                   burn: bool, binary: str = "filmcraft-cli", platform_zones: HardZones | None = None,
                   language: str = "ko", gap_changed_max_pct: float = GAP_CHANGED_MAX_PCT) -> CaptionReport:
    issues = lint_subtitles(cues, fps=fps, language=language)
    if issues:
        raise ContractError("subtitle", "; ".join(f"#{i.index} {i.kind}: {i.detail}" for i in issues))
    if not src.is_file():
        raise ContractError("input", f"missing input file: {src}")
    if dst.exists():
        raise ContractError("output", "refusing to overwrite an existing file")
    w, h, frames = _probe(src)
    work = Path(tempfile.mkdtemp(prefix=".caption-", dir=dst.parent))
    try:
        project = work / "captions.fcproj"
        first = _run_fc(binary, ["--save-as", str(project)], [
            {"id": "file.newProject", "params": {"name": "captions"}},
            {"id": "file.newSequence", "params": {"name": "Captions", "width": w, "height": h, "fps": fps,
                                                  "sampleRate": 48000, "video": 1, "audio": 1}},
            {"id": "file.import", "params": {"paths": [str(src.absolute())]}},
        ], work)
        imported = _ImportResult.model_validate(first[2].get("result"))
        items = imported.items
        if len(items) != 1:
            raise ContractError("native", "FilmCraft did not import exactly one item")
        steps: list[dict[str, object]] = [
            {"id": "timeline.place", "params": {"item": items[0], "track": "V1", "frame": 0, "insert": False}},
            {"id": "captions.newTrack", "params": {"format": "Subtitle", "name": language.upper(), "language": language}},
        ]
        for c in cues:
            steps.append({"id": "captions.add", "params": {
                "track": "C1", "text": "\n".join(wrap_text(c.text, language=language)),
                "seconds": float(Fraction(c.start_frame, fps)),
                "durationSeconds": float(Fraction(c.end_frame - c.start_frame, fps))}})
        steps.append({"id": "file.exportMedia", "params": {"path": str(dst.absolute()), "format": "h264",
                                                         "captionSidecar": sidecar, "burnCaptions": burn,
                                                         "wait": True}})
        _ = _run_fc(binary, ["--project", str(project), "--save"], steps, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    side = dst.with_suffix(f".{sidecar}")
    if not dst.is_file() or not side.is_file():
        raise ContractError("native", "FilmCraft export or sidecar missing")
    back = parse_sidecar(side.read_text(encoding="utf-8"), fps=fps)
    expected = [(c.start_frame, c.end_frame, " ".join(wrap_text(c.text, language=language))) for c in cues]
    matches = [(c.start_frame, c.end_frame, c.text) for c in back] == expected
    if not matches:
        raise ContractError("subtitle", "native sidecar differs from the approved cues")
    _, _, out_frames = _probe(dst)
    if out_frames != frames:
        raise ContractError("frames", f"caption export changed frame count {frames} -> {out_frames}")
    m: dict[str, float] = {"frames": float(out_frames), "sidecar_matches": 1.0, "burned": 1.0 if burn else 0.0}
    if burn:
        sw, sh = w // 2, h // 2
        safe = (sw * SAFE_MARGIN, sh * SAFE_MARGIN, sw * (1 - SAFE_MARGIN), sh * (1 - SAFE_MARGIN))
        with_text, inside = 0, True
        boxes: list[tuple[int, int, int, int]] = []
        for c in cues:
            mid = (c.start_frame + c.end_frame) // 2
            count, box = _diff_box(_gray(src, mid, fps, sw, sh), _gray(dst, mid, fps, sw, sh), sw)
            if count and box is not None:
                boxes.append(box)
                with_text += 1
                inside = inside and box[0] >= safe[0] and box[1] >= safe[1] and box[2] <= safe[2] and box[3] <= safe[3]
        # 큐 밖 프레임을 여러 지점에서 표본해 최대 변경률을 잰다(한 프레임만 보면 놓친다).
        gap_frames = [f for f in range(frames)
                      if all(not c.start_frame <= f < c.end_frame for c in cues)]
        if len(gap_frames) > 8:
            step = len(gap_frames) / 8
            gap_frames = [gap_frames[int(i * step)] for i in range(8)]
        changed = 0.0
        for gap in gap_frames:
            count, _ = _diff_box(_gray(src, gap, fps, sw, sh), _gray(dst, gap, fps, sw, sh), sw)
            changed = max(changed, count / (sw * sh) * 100)
        if with_text != len(cues):
            raise ContractError("burn", f"burned text found on {with_text}/{len(cues)} cues")
        if not inside:
            raise ContractError("burn", "burned caption leaves the title-safe area")
        if changed > gap_changed_max_pct:
            raise ContractError(
                "burn",
                f"frames outside cues changed {changed:.3f}% > {gap_changed_max_pct}% limit "
                + "(gap_changed_pct); burned captions must leave gap frames untouched")
        if platform_zones is not None:
            bad = violating_boxes(boxes, sw, sh, platform_zones)
            if bad:
                raise ContractError("burn", f"burned caption enters a platform UI zone on {len(bad)}/{len(boxes)} cues")
        m |= {"cues_with_text": float(with_text), "title_safe": 1.0, "gap_changed_pct": changed,
              "gap_changed_max_pct": float(gap_changed_max_pct)}
    return CaptionReport(input_sha256=sha256_file(src), output_sha256=sha256_file(dst), sidecar_path=str(side),
                         sidecar_sha256=sha256_file(side), command=(binary, "run"), measurements=m)
