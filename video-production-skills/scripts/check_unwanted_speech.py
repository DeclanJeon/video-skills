#!/usr/bin/env python3
"""Detect unwanted speech in a generated take (QA5 defect ``unwanted_speech``).

Native-audio models sometimes invent mumbling or extra voices in shots that have no dialogue.
The comparison is a pure function so it can be tested without a speech recognizer; the
recognizer (OpenAI Whisper, optional) is only used by the CLI. Exit codes: 0 ok, 1 defect,
2 input error, 3 unverified (no recognizer or no audio to judge).
"""
from __future__ import annotations

import argparse
import difflib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

MIN_RATIO = 0.75
MAX_EXTRA_WORDS = 2


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_']+(?:'[^\W_']+)?", text.lower())


def judge(expected: list[str], heard: str, *, min_ratio: float = MIN_RATIO, max_extra: int = MAX_EXTRA_WORDS) -> dict:
    """Compare a transcript with the expected dialogue lines. Pure and deterministic."""
    exp, got = words(" ".join(expected)), words(heard)
    extra = [w for w in got if w not in exp]
    ratio = difflib.SequenceMatcher(None, exp, got).ratio() if (exp or got) else 1.0
    reasons: list[str] = []
    if not exp:
        if len(got) > max_extra:
            reasons.append(f"speech in a shot with no dialogue ({len(got)} words)")
    else:
        if ratio < min_ratio:
            reasons.append(f"dialogue match {ratio:.2f} < {min_ratio}")
        if len(extra) > max_extra:
            reasons.append(f"{len(extra)} words not in the script")
    return {"verdict": "REVIEW" if reasons else "PASS", "defects": ["unwanted_speech"] if reasons else [],
            "match_ratio": round(ratio, 2), "extra_words": len(extra), "reasons": reasons}


def has_audio_stream(path: Path) -> bool:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return "audio" in out.stdout


def transcribe(path: Path, language: str = "en", model: str = "base") -> str | None:
    """Return the transcript, or None when no recognizer is installed."""
    whisper = shutil.which("whisper")
    if whisper is None or shutil.which("ffmpeg") is None:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
        subprocess.run([whisper, str(wav), "--model", model, "--language", language, "--output_format", "json",
                        "--output_dir", tmp, "--fp16", "False"], capture_output=True, check=True, timeout=900)
        return json.loads((Path(tmp) / "a.json").read_text(encoding="utf-8"))["text"].strip()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--take", type=Path, required=True)
    ap.add_argument("--expect", action="append", default=[], help="expected dialogue line (repeat); none = no dialogue")
    ap.add_argument("--silent", action="store_true", help="the cut is approved silent; any audio stream is reported")
    ap.add_argument("--language", default="en")
    ap.add_argument("--transcript", type=Path, help="use this transcript instead of running a recognizer")
    args = ap.parse_args(argv)
    if not args.take.is_file():
        print(json.dumps({"error": f"missing take {args.take}"}))
        return 2
    heard = args.transcript.read_text(encoding="utf-8") if args.transcript else None
    if heard is None:
        if not has_audio_stream(args.take):
            result = {"verdict": "PASS" if args.silent or not args.expect else "REVIEW", "defects": [] if args.silent or not args.expect else ["dialogue"],
                      "reasons": ["no audio stream"] if args.silent else ["no audio stream but dialogue is expected"]}
            print(json.dumps(result, ensure_ascii=False))
            return 0 if result["verdict"] == "PASS" else 1
        heard = transcribe(args.take, args.language)
        if heard is None:
            print(json.dumps({"verdict": "UNVERIFIED", "reasons": ["no speech recognizer (whisper) installed"]}))
            return 3
    result = judge(args.expect, heard, max_extra=0 if args.silent else MAX_EXTRA_WORDS)
    result["heard"] = heard
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["verdict"] != "PASS" else 0


if __name__ == "__main__":
    sys.exit(main())
