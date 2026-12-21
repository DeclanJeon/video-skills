"""R-LONG-TO-SHORTS execution chain (DES-42): analyze -> propose -> approved render -> package.

  analyze   extract audio, detect silences (canonical ffmpeg), scenes/transcript (optional,
            degraded fallbacks), rank highlight clip proposals
  render    cut clips with ffmpeg — only from a clip plan with explicit human approval;
            an unapproved plan exits 2 and renders nothing
  package   write shorts/manifest.json with sha256 evidence for the publish-package handoff

Nothing here auto-cuts or auto-adopts. Proposals stay proposals until a human approves.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "video-postproduction-skills"))

from backends import analysis  # noqa: E402
from postproduction import longform_shorts as lfs  # noqa: E402
from post_engine_bridge import PROFILES, check_non_silent, encode_delivery, smart_reframe_vertical  # noqa: E402

Record = dict[str, object]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_json(path: Path) -> Record:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------- analyze + propose ----------

def analyze(media: Path, out_dir: Path, *, noise_db: float, min_silence_s: float,
            target_duration_s: float, max_candidates: int, rights_confirmed: bool,
            transcript_ass: Path | None = None) -> Record:
    if not rights_confirmed:
        raise SystemExit("ingest refused: pass --rights-confirmed only after you actually confirmed source rights")
    if not media.is_file():
        raise SystemExit(f"media not found: {media}")
    analysis_dir = out_dir / "analysis"
    analysis_dir.mkdir(parents=True, exist_ok=True)

    audio = analysis.extract_audio(media, analysis_dir / "source.wav")

    silences = analysis.detect_silences(media, noise_db=noise_db, min_silence_s=min_silence_s)
    analysis.write_json(analysis_dir / "silence_proposals.json",
                        analysis.silence_document(media, silences, noise_db=noise_db, min_silence_s=min_silence_s))

    scenes_doc = analysis.detect_scenes(media)
    analysis.write_json(analysis_dir / "scenes.json", scenes_doc)

    if transcript_ass is not None:
        try:
            transcript_doc = analysis.transcript_from_ass(transcript_ass)
        except (ValueError, OSError) as error:
            transcript_doc = {"version": 1, "backend": "ass-captions", "available": False,
                              "reason": f"caption reuse failed: {error}", "words": []}
    else:
        transcript_doc = analysis.transcribe_words(audio)
    transcript_name = "transcript.words.json" if transcript_doc["available"] else "transcript.unavailable.json"
    analysis.write_json(analysis_dir / transcript_name, transcript_doc)

    words = transcript_doc.get("words") or []
    scenes = scenes_doc.get("scenes") or []
    highlights: list[Record] = []
    if words:
        highlights = lfs.propose_highlight_clips(words, scenes, silences,
                                                 target_duration_s=target_duration_s,
                                                 max_candidates=max_candidates)
        ranking_mode = "speech_density"
    else:
        highlights = _silence_ratio_ranking(scenes, silences, target_duration_s=target_duration_s,
                                            max_candidates=max_candidates)
        ranking_mode = "silence_ratio_fallback"
    highlight_doc = {"version": 1, "ranking_mode": ranking_mode, "created_at": _now(),
                     "degraded": ranking_mode != "speech_density",
                     "note": "candidates only — approval_state stays 'proposal' until a human approves",
                     "candidates": highlights}
    analysis.write_json(analysis_dir / "highlight_proposals.json", highlight_doc)

    return {"ok": True, "media": str(media), "analysis_dir": str(analysis_dir),
            "artifacts": sorted(p.name for p in analysis_dir.iterdir()),
            "ranking_mode": ranking_mode, "candidates": len(highlights),
            "degraded": {"scenes": bool(scenes_doc.get("degraded")),
                         "transcript": not transcript_doc["available"]}}


def _silence_ratio_ranking(scenes: list[Record], silences: list[Record], *,
                           target_duration_s: float, max_candidates: int) -> list[Record]:
    """Fallback ranking without a transcript: prefer scene spans with little silence."""
    def ratio(start: float, end: float) -> float:
        span = end - start
        if span <= 0:
            return 1.0
        dead = sum(min(end, float(s["end"])) - max(start, float(s["start"]))
                   for s in silences if start < float(s["end"]) and end > float(s["start"]))
        return max(0.0, dead) / span

    candidates: list[Record] = []
    for index, scene in enumerate(scenes):
        start = float(scene["start"])
        end = min(float(scene["end"]), start + target_duration_s)
        if end - start < 1.0:
            continue
        silence_ratio = ratio(start, end)
        score = round(max(0.0, 1.0 - silence_ratio * 2.0), 3)
        candidates.append({"clip_id": f"highlight-{index + 1:02d}", "start": round(start, 3),
                           "end": round(end, 3), "score": score, "approval_state": "proposal",
                           "silence_ratio": round(silence_ratio, 3),
                           "reasons": ["scene_bounded", "low_silence_ratio"]})
    candidates.sort(key=lambda c: (-float(c["score"]), float(c["start"])))
    return candidates[:max_candidates]


# ---------- render (approval-gated) ----------

def render(plan_path: Path, out_dir: Path, *, allow_upscale: bool = False,
           audio_policy: str | None = None, smart_reframe: bool = False) -> Record:
    plan = _read_json(plan_path)
    errors = lfs.validate_clip_plan(plan)
    if errors:
        print("render refused — clip plan is not approved:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        raise SystemExit(2)
    source = Path(str(plan["source"]))
    if not source.is_file():
        raise SystemExit(f"clip plan source not found: {source}")
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered: list[Record] = []
    for clip in plan["clips"]:  # type: ignore[index]
        cid = str(clip["clip_id"])
        start, end = float(clip["start"]), float(clip["end"])
        target = out_dir / f"{cid}.mp4"
        # Cut to a ProRes intermediate, then deliver through the shorts profile
        # (round 26: no CRF23-default bypass, evidence recorded in receipt).
        intermediate = out_dir / f"{cid}.cut.mov"
        reframed = out_dir / f"{cid}.reframed.mov"
        done = subprocess.run(["ffmpeg", "-y", "-i", str(source), "-ss", str(start), "-to", str(end),
                               "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le",
                               "-c:a", "pcm_s24le", str(intermediate)],
                              capture_output=True, text=True, timeout=1200)
        if done.returncode != 0 or not intermediate.is_file():
            raise SystemExit(f"ffmpeg cut failed for {cid}: {done.stderr[-300:]}")
        enc_src = intermediate
        try:
            if smart_reframe or clip.get("reframe") == "smart_vertical":
                smart_reframe_vertical(intermediate, reframed)
                enc_src = reframed
            evidence = encode_delivery(enc_src, target, PROFILES["shorts_vertical"],
                                       allow_upscale=allow_upscale, audio_policy=audio_policy)
        finally:
            intermediate.unlink(missing_ok=True)
            reframed.unlink(missing_ok=True)
        non_silent_ok: bool | None = None
        if audio_policy not in ("insert_silence", "none"):
            nsv = check_non_silent(target)
            non_silent_ok = bool(nsv.get("ok"))
            if not non_silent_ok:
                target.unlink(missing_ok=True)
                raise SystemExit(f"render refused — silent output detected for {cid} (DES-76): {nsv}")
        rendered.append({"clip_id": cid, "path": target.name, "start": start, "end": end,
                         "duration_s": round(end - start, 3), "sha256": _sha(target),
                         "bytes": target.stat().st_size,
                         "non_silent_ok": non_silent_ok,
                         "encode_evidence": {"measurements": evidence.measurements,
                                             "details": evidence.details}})
    receipt = {"version": 1, "rendered_at": _now(), "source": str(source),
               "plan": str(plan_path), "approved_by": plan.get("approved_by"),
               "clips": rendered}
    (out_dir / "render-receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    return receipt


# ---------- package ----------

def package(out_dir: Path) -> Record:
    receipt_path = out_dir / "render-receipt.json"
    if not receipt_path.is_file():
        raise SystemExit("no render-receipt.json — run render first")
    receipt = _read_json(receipt_path)
    manifest = {"version": 1, "packaged_at": _now(), "source": receipt["source"],
                "approved_by": receipt["approved_by"],
                "note": "evidence manifest for the publish-package handoff; files stay in this directory",
                "clips": receipt["clips"],
                "receipt_sha256": _sha(receipt_path)}
    path = out_dir / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "manifest": str(path), "clips": len(receipt["clips"])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="R-LONG-TO-SHORTS execution chain (DES-42)")
    sub = parser.add_subparsers(dest="command", required=True)

    a = sub.add_parser("analyze")
    a.add_argument("media", type=Path)
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--rights-confirmed", action="store_true")
    a.add_argument("--noise-db", type=float, default=-35.0)
    a.add_argument("--min-silence-s", type=float, default=0.5)
    a.add_argument("--target-duration-s", type=float, default=45.0)
    a.add_argument("--max-candidates", type=int, default=5)
    a.add_argument("--transcript-ass", type=Path, default=None,
                   help="reuse existing ASS captions as line-level transcript instead of whisper")

    r = sub.add_parser("render")
    r.add_argument("clip_plan", type=Path)
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--allow-upscale", action="store_true",
                   help="declare canvas upscale (quality review required)")
    r.add_argument("--audio-policy", choices=["insert_silence", "none"], default=None)
    r.add_argument("--smart-reframe", action="store_true",
                   help="apply DES-86 subject-tracked 16:9->9:16 reframe before delivery encode")

    p = sub.add_parser("package")
    p.add_argument("--out", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.command == "analyze":
        result = analyze(args.media, args.out, noise_db=args.noise_db, min_silence_s=args.min_silence_s,
                         target_duration_s=args.target_duration_s, max_candidates=args.max_candidates,
                         rights_confirmed=args.rights_confirmed, transcript_ass=args.transcript_ass)
    elif args.command == "render":
        result = render(args.clip_plan, args.out, allow_upscale=args.allow_upscale,
                        audio_policy=args.audio_policy, smart_reframe=args.smart_reframe)
    else:
        result = package(args.out)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
