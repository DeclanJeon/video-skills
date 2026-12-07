"""W5-2: convert measured corpus entries into evidence cards.

Input: the genre-corpus manifest (`manifest_all.json`) whose entries carry per-window
shot-code result files. Output: one draft evidence card per corpus video in
references/evidence-cards/, with measured shot statistics as the claim evidence.

Claims stay in measured form ("closeup ratio X across N shots") — interpretation into
rules is a separate human/department step, recorded via used_by_rules afterwards.
"""
import argparse
import json
import sys
from pathlib import Path

# shot rows: "<idx> <size> <light> <key> <framing> <person> <motion> [F]" — size column codes
CLOSEUP_SIZES = {"I", "S"}   # intense/close shot sizes in the corpus coding


def parse_result(path: Path) -> list[list[str]]:
    rows = []
    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if parts and parts[0].isdigit() and len(parts) >= 7:
            rows.append(parts)
    return rows


def stats_for(files: list[str], *, rebase: Path | None = None) -> dict | None:
    rows: list[list[str]] = []
    for f in files:
        path = Path(f)
        if not path.is_file() and rebase is not None:
            # manifests often outlive a corpus move: rebase stale absolute paths by tail-matching
            candidate = None
            parts = path.parts
            for depth in range(2, min(len(parts), 5) + 1):
                probe = rebase.joinpath(*parts[-depth:])
                if probe.is_file():
                    candidate = probe
                    break
            if candidate is not None:
                path = candidate
        if path.is_file():
            rows.extend(parse_result(path))
    if not rows:
        return None
    closeups = sum(1 for r in rows if r[1] in CLOSEUP_SIZES)
    persons = sum(1 for r in rows if r[5] == "1")
    return {"shots": len(rows), "closeup_ratio": round(closeups / len(rows), 3),
            "person_ratio": round(persons / len(rows), 3)}


def convert(manifest_path: Path, out_dir: Path, *, genre: str | None = None) -> list[Path]:
    data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        # manifests are sometimes {"entries": [...]} and sometimes {<batch>: [...]}
        entries = data.get("entries") or [e for v in data.values() if isinstance(v, list) for e in v]
    else:
        entries = []
    written = []
    for entry in entries:
        if genre and entry.get("genre") != genre:
            continue
        stats = stats_for(entry.get("files") or [], rebase=Path(manifest_path).resolve().parent)
        if stats is None:
            continue
        vid = entry["vid"]
        card = {
            "evidence_id": f"REF-CORPUS-{vid.upper().replace('_', '-')}",
            "source": f"corpus:{vid}",
            "platform": "youtube",
            "collected_at": "2026-12",
            "license": "unknown",
            "rights": "analysis_only",
            "confidence": "secondary",
            "claim": (f"corpus measurement: genre={entry.get('genre')} closeup_ratio={stats['closeup_ratio']} "
                      f"person_ratio={stats['person_ratio']} across {stats['shots']} shots"),
            "applies_to": ["concept-benchmark", "storyboard-artist"],
            "used_by_rules": [],
            "measurement": stats,
        }
        out = Path(out_dir) / f"{card['evidence_id']}.json"
        out.write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(out)
    return written


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "references" / "evidence-cards")
    parser.add_argument("--genre", default=None)
    args = parser.parse_args(argv)
    written = convert(args.manifest, args.out, genre=args.genre)
    print(json.dumps({"written": len(written)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
