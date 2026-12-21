#!/usr/bin/env python3
"""SND cue coverage: every required AMB/SFX/VOC cue must be placed in the final mix, or have a stated reason.

Why: a cue designed in SND can silently never reach the mix (the author reports "not added" and moves on).
QA2/QA4 only look at cue design and sources. This gate reads the required cues from SND.md, requires a
placement record per cue, and, where a stem file is declared, proves the stem is in the mix at that time with
a matched filter (normalised cross-correlation z-score). Without a stem the check can only see that the
span is not silent, which is reported as unverified, never as a pass.

cue-placement.json (paths relative to the file's directory):
  {"SFX-01": {"placed_at": [1.4, 3.3], "stems": [{"path": "stems/wire.wav", "at": 1.5}]},
   "SFX-04": {"placed_at": [[8.6, 9.5], [13.2, 14.1]],
              "stems": [{"path": "stems/cloth.wav", "at": 8.6}, {"path": "stems/cloth2.wav", "at": 13.2}]},
   "SFX-02": {"absent_reason": "intended silence, ruling RUL-05"},
   "SFX-03": {"placed_at": [3.0, 5.0], "stems": [{"path": "stems/heart.wav", "at": 3.0}],
              "detection_waiver": "heavily filtered in the mix; checked by ear on 2026-12-06"}}

Every placed_at span needs a stem whose `at` lies inside it (+-0.5 s); a span without one stays unverified (CC3), and
a stem outside every span is CC4. `detection_waiver` (non-empty text) turns a CC6 detection miss into unverified; it
is a human decision and is echoed in the report. Stems should be the files actually placed; a stem that runs past the
mix end is compared on the part that fits. Pure tones and very low beds correlate poorly (false CC6) - waive with a reason.

Findings: CC1 required cue has no placement record (error) - CC2 absent without a reason (error) -
CC3 placed but only level-checked, no stem evidence (unverified) - CC4 placed_at outside the mix or invalid (error) -
CC5 placement record for a cue that SND does not list at all (warning) -
CC6 declared stem or span not audible at the declared position (error).
A required row whose cue cell does not parse as AMB/SFX/VOC (e.g. `SFX-05 유리`) stops the run as invalid input:
a required cue that silently leaves the set cannot be covered or reported (MUS is post_only and out of scope).
Exit codes: 0 PASS, 1 FAIL, 2 invalid input (including an SND table with no readable required cue), 3 unverified
(also when ffmpeg is needed but missing). A pass does not replace listening.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys
from typing import Any
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_voice_consistency import load_pcm_mono_16k  # noqa: E402

# DES-68 §2.8: the cue-table normalizer is shared with sonic_dramaturgy.py so the legacy EP09-style
# 5-column table (`큐ID | 종류 | 구간·컷 | 용도·연출 | 경로/상태`) is read the same way everywhere.
# Legacy rows carry no required/rights/ducking facts: coverage treats every listed AMB/SFX/VOC cue as
# required-by-design and reports SD15 instead of silently refusing to run.
_PREPRO = Path(__file__).resolve().parents[2] / "video-preproduction-skills" / "scripts"
if (_PREPRO / "sonic_dramaturgy.py").is_file():
    sys.path.insert(0, str(_PREPRO))
    from sonic_dramaturgy import cue_table_format, parse_cues  # noqa: E402
else:  # standalone checkout of the production skills: legacy detection degrades to canonical-only
    def cue_table_format(_text: str) -> str:  # type: ignore[no-redef]
        return "canonical"

    def parse_cues(_text: str) -> dict:  # type: ignore[no-redef]
        return {}

SR = 16000
MIN_Z = 6.0              # matched-filter z-score; calibrated on wolf-knight-romance-15s: stems in the mix 8.5-150, controls <= 4.3
SEARCH_S = 0.4           # tolerance around the declared stem start
CONTEXT_S = 2.5          # context used to estimate the correlation noise floor
SILENT_DBFS = -50.0
CUE_ID = re.compile(r"^(AMB|SFX|VOC)-\d+[a-z]?$")
REQUIRED_CELL = re.compile(r"^\s*(?:필수|required(?:\s*[=:]\s*true)?\b)", re.I)
NOT_REQUIRED = re.compile(r"아님|false|optional|선택", re.I)
SPAN_SLACK_S = 0.5  # a stem may start this far outside its declared span (fade-in, pre-roll)


def _cue_id(cell: str) -> str:
    """`**SFX-01**`, `` `SFX-01` `` and `SFX-01@v2` all name the cue SFX-01."""
    return re.sub(r"@v\d+.*$", "", cell.strip().strip("*`").strip())


SEPARATOR_CELL = re.compile(r"^:?-{2,}:?$")


def _data_rows(snd_text: str) -> list[list[str]]:
    """Table data rows. The header row (the one above a `|---|` separator) and the separator are skipped, so a
    header cell such as `required·근거` is never mistaken for a value."""
    lines = snd_text.splitlines()
    rows: list[list[str]] = []
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and all(SEPARATOR_CELL.match(c.replace(" ", "")) for c in cells if c) and any(cells):
            continue
        nxt = next((l for l in lines[i + 1:] if l.strip()), "")
        if nxt.lstrip().startswith("|"):
            nxt_cells = [c.strip() for c in nxt.strip().strip("|").split("|")]
            if nxt_cells and any(nxt_cells) and all(SEPARATOR_CELL.match(c.replace(" ", "")) for c in nxt_cells if c):
                continue  # this row is the header of a table
        rows.append(cells)
    return rows


def required_cues(snd_text: str) -> list[str]:
    """Required AMB/SFX/VOC cue ids from the SND cue table, in table order (MUS is post_only and never listed).

    Only the third column (`required·근거` in the SND template) decides; other columns may say anything."""
    out: list[str] = []
    for cells in _data_rows(snd_text):
        if len(cells) < 3:
            continue
        cue = _cue_id(cells[0])
        if not CUE_ID.match(cue) or not REQUIRED_CELL.match(cells[2]) or NOT_REQUIRED.search(cells[2]):
            continue
        if cue not in out:
            out.append(cue)
    return out


def unreadable_required_rows(snd_text: str) -> list[str]:
    """Cue cells the author marked required whose id does not parse as AMB/SFX/VOC (e.g. `SFX-05 유리`).

    Such a row would silently leave the required set, which is the same coverage loss this gate exists to catch,
    so `check` refuses to run. `MUS` rows are post_only and never in scope (their `필수` says nothing here)."""
    out: list[str] = []
    for cells in _data_rows(snd_text):
        if len(cells) < 3 or not REQUIRED_CELL.match(cells[2]) or NOT_REQUIRED.search(cells[2]):
            continue
        cue = _cue_id(cells[0])
        if CUE_ID.match(cue) or cue.upper().startswith("MUS"):
            continue
        out.append(cells[0])
    return out


def listed_cues(snd_text: str) -> set[str]:
    """Every AMB/SFX/VOC cue id the SND table lists, required or optional."""
    out: set[str] = set()
    for cells in _data_rows(snd_text):
        if cells:
            first = _cue_id(cells[0])
            if CUE_ID.match(first):
                out.add(first)
    return out


def _spans(entry: dict[str, Any]) -> list[list[float]] | None:
    placed = entry.get("placed_at")
    if not isinstance(placed, list) or not placed:
        return None
    spans = placed if isinstance(placed[0], list) else [placed]
    try:
        return [[float(s[0]), float(s[1])] for s in spans]
    except (TypeError, ValueError, IndexError):
        return None


def _rms_dbfs(x: np.ndarray) -> float:
    if len(x) == 0:
        return -90.0
    rms = float(np.sqrt(np.mean(x ** 2)))
    return -90.0 if rms <= 1e-9 else 20.0 * math.log10(rms)


def stem_z(mix: np.ndarray, stem: np.ndarray, at_s: float) -> tuple[float, float]:
    """(peak normalised correlation, z-score) of the stem inside the mix within +-SEARCH_S of at_s."""
    n = len(stem)
    lo = int(max(at_s - CONTEXT_S, 0) * SR)
    hi = min(int((at_s + CONTEXT_S) * SR) + n, len(mix))
    seg = mix[lo:hi]
    if len(seg) <= n or n < SR // 20 or float(np.sum(stem ** 2)) < 1e-12:
        return 0.0, 0.0
    size = 1 << (len(seg) + n - 1).bit_length()
    corr = np.fft.irfft(np.fft.rfft(seg, size) * np.conj(np.fft.rfft(stem, size)), size)[: len(seg) - n + 1]
    cs = np.concatenate([[0.0], np.cumsum(seg ** 2)])
    energy = np.sqrt(np.maximum(0.0, cs[n:n + len(corr)] - cs[:len(corr)])) + 1e-9
    nc = corr / (energy * math.sqrt(float(np.sum(stem ** 2))) + 1e-9)
    centre = int(at_s * SR) - lo
    a, b = max(centre - int(SEARCH_S * SR), 0), min(centre + int(SEARCH_S * SR), len(nc))
    if b <= a:
        return 0.0, 0.0
    peak = float(nc[a:b].max())
    rest = np.concatenate([nc[:a], nc[b:]])
    if len(rest) < 10:
        return peak, 0.0
    return peak, float((peak - rest.mean()) / (rest.std() + 1e-9))


LONG_STEM_S = 3.0
CHUNK_S = 1.5


def stem_z_any(mix: np.ndarray, stem: np.ndarray, at_s: float) -> tuple[float, float]:
    """Short stems are matched whole when the mix leaves enough room to slide. A long stem (or a stem
    spanning nearly the entire short mix) uses three sub-chunks so `rest` stays populated."""
    min_slide = int(SEARCH_S * SR) + 20
    if len(stem) / SR <= LONG_STEM_S and (len(mix) - len(stem)) >= min_slide:
        return stem_z(mix, stem, at_s)
    n = min(int(CHUNK_S * SR), max(1, len(stem) // 2))
    starts = sorted({0, max((len(stem) - n) // 2, 0), max(len(stem) - n, 0)})
    results = [stem_z(mix, stem[st:st + n], at_s + st / SR) for st in starts]
    return float(np.median([r[0] for r in results])), float(np.median([r[1] for r in results]))


def check(snd_path: Path, placement_path: Path, media: Path, *, min_z: float = MIN_Z) -> dict[str, Any]:
    snd_text = Path(snd_path).read_text(encoding="utf-8")
    fmt = cue_table_format(snd_text)
    legacy = fmt == "legacy"
    if legacy:
        normalized = parse_cues(snd_text)
        required = [c for c in normalized if not c.startswith("MUS")]
        listed = set(required)
    else:
        required = required_cues(snd_text)
        listed = listed_cues(snd_text)
    if not required:
        raise ValueError("no required AMB/SFX/VOC cue could be read from the SND table (third column must start with 필수 or required); refusing to report a pass on zero cues")
    unreadable = unreadable_required_rows(snd_text)
    if unreadable:
        raise ValueError(f"required rows whose cue id does not parse as AMB/SFX/VOC: {unreadable}; fix the id column, "
                         "because a required cue that silently leaves the set cannot be covered or reported")
    placement = json.loads(Path(placement_path).read_text(encoding="utf-8"))
    if not isinstance(placement, dict):
        raise ValueError("placement file must be a JSON object keyed by cue id")
    mix, _ = load_pcm_mono_16k(Path(media))
    duration = len(mix) / SR
    base = Path(placement_path).resolve().parent
    findings: list[dict[str, Any]] = []
    cues: dict[str, dict[str, Any]] = {}

    def add(code: str, cue: str, severity: str, message: str) -> None:
        findings.append({"code": code, "cue": cue, "severity": severity, "message": message})

    if legacy:
        add("SD15", "(snd)", "warning",
            "SND cue table is the legacy 5-column format; every listed AMB/SFX/VOC cue is treated as required-by-design "
            "because the legacy table carries no required column. Migrate to the canonical table")

    for cue in required:
        entry = placement.get(cue)
        if not isinstance(entry, dict):
            add("CC1", cue, "error", "required cue has no placement record")
            cues[cue] = {"status": "missing"}
            continue
        reason = entry.get("absent_reason")
        spans = _spans(entry)
        if spans is None:
            if isinstance(reason, str) and reason.strip():
                cues[cue] = {"status": "absent_with_reason", "reason": reason.strip()}
            else:
                add("CC2", cue, "error", "no placed_at and no absent_reason")
                cues[cue] = {"status": "absent_without_reason"}
            continue
        bad = [s for s in spans if not (0 <= s[0] < s[1] <= duration + 0.05)]
        if bad:
            add("CC4", cue, "error", f"placed_at {bad} is invalid or outside the mix (0-{duration:.2f}s)")
            cues[cue] = {"status": "invalid_span"}
            continue
        stems = entry.get("stems") or []
        if not isinstance(stems, list) or not all(isinstance(x, dict) for x in stems):
            add("CC4", cue, "error", "stems must be a list of {path, at} objects")
            cues[cue] = {"status": "invalid_span"}
            continue
        waiver = entry.get("detection_waiver")
        waived = isinstance(waiver, str) and bool(waiver.strip())
        results: list[dict[str, Any]] = []
        for st in stems:
            try:
                stem_path = (base / st["path"]).resolve() if not Path(st["path"]).is_absolute() else Path(st["path"])
                at = float(st["at"])
                stem, _ = load_pcm_mono_16k(stem_path)
            except (KeyError, TypeError, ValueError, OSError, FileNotFoundError, EOFError) as error:
                if isinstance(error, FileNotFoundError) and "ffmpeg" in str(error):
                    raise
                add("CC6", cue, "error", f"stem unreadable: {error}")
                results.append({"path": str(st.get("path")), "found": False})
                continue
            if at < 0 or at >= duration:
                add("CC4", cue, "error", f"stem at {at}s is outside the mix")
                results.append({"path": str(st["path"]), "found": False})
                continue
            if not any(a - SPAN_SLACK_S <= at <= b + SPAN_SLACK_S for a, b in spans):
                add("CC4", cue, "error", f"stem {st['path']} at {at}s is not inside any declared placed_at span {spans}")
                results.append({"path": str(st["path"]), "found": False})
                continue
            stem = stem[: max(int((duration - at) * SR), 0)]  # a stem longer than what is left of the mix: compare the part that fits
            peak, z = stem_z_any(mix, stem, at)
            found = z >= min_z
            results.append({"path": str(st["path"]), "at": at, "peak": round(peak, 3), "z": round(z, 1), "found": found})
            if not found and waived:
                add("CC3", cue, "unverified", f"stem {st['path']} not detected at {at}s (z={z:.1f}); detection waived: {waiver.strip()}")
            elif not found:
                add("CC6", cue, "error", f"stem {st['path']} not found in the mix at {at}s (z={z:.1f} < {min_z})")
        if stems:
            uncovered = [s_ for s_ in spans if not any(r.get("at") is not None and s_[0] - SPAN_SLACK_S <= r["at"] <= s_[1] + SPAN_SLACK_S for r in results)]
            for a, b in uncovered:
                add("CC3", cue, "unverified", f"span {a}-{b}s has no stem evidence")
            ok = all(r["found"] for r in results)
            if ok:
                status = "stem_found" if not uncovered else "partly_unverified"
            else:
                status = "stem_not_found_waived" if waived and not any(f["code"] == "CC6" and f["cue"] == cue for f in findings) else "stem_not_found"
            cues[cue] = {"status": status, "stems": results}
            continue
        active = all(_rms_dbfs(mix[int(a * SR):int(b * SR)]) > SILENT_DBFS for a, b in spans)
        if not active:
            add("CC6", cue, "error", "placed span is silent in the mix")
            cues[cue] = {"status": "silent_span"}
        else:
            add("CC3", cue, "unverified", "no stem evidence; only checked that the span is not silent")
            cues[cue] = {"status": "level_only"}
    for cue in placement:
        if cue not in listed:
            add("CC5", cue, "warning", "placement record for a cue that SND does not list at all")
    errors = [f for f in findings if f["severity"] == "error"]
    unverified = [f for f in findings if f["severity"] == "unverified"]
    verdict = "FAIL" if errors else ("UNVERIFIED" if unverified else "PASS")
    return {"verdict": verdict, "required": required, "cues": cues, "findings": findings, "mix_duration_s": round(duration, 2),
            "min_z": min_z, "note": "A pass does not replace listening; VOC wording is not checked here (ASR is separate)."}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--snd", type=Path, required=True, help="SND.md with the cue table")
    p.add_argument("--placement", type=Path, required=True, help="cue-placement.json")
    p.add_argument("--media", type=Path, required=True, help="final mix or master (wav/mp4)")
    p.add_argument("--min-z", type=float, default=MIN_Z)
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)
    try:
        result = check(args.snd, args.placement, args.media, min_z=args.min_z)
    except FileNotFoundError as error:
        if "ffmpeg" in str(error):
            print(f"unverified: {error}", file=sys.stderr)
            return 3
        print(f"error: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError, wave.Error) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"verdict: {result['verdict']} - required cues {len(result['required'])}")
        for cue, info in result["cues"].items():
            print(f"  {cue}: {info['status']}")
        for f in result["findings"]:
            print(f"  {f['severity']} {f['code']} {f['cue']}: {f['message']}")
        print(f"  {result['note']}")
    return {"PASS": 0, "FAIL": 1, "UNVERIFIED": 3}[result["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
