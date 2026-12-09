#!/usr/bin/env python3
"""R-BRANDED-SHORTS-EDIT E2E execution CLI (W11).

Subcommands:
  analyze-clip       Quantitative clip forensics (HEX, dark ratio, face track, 4-axis queries)
  prepare-whisperx   Generate 1-session batch Colab T4 job plan for source + ref audios
  extract-refs       Decompose 1..5 reference shorts into 12-axis Style Cards + Guide/Style/*.md
  lock               Freeze human curation selection -> style_lock.json + requirements.md + edit-spec.json
  init-pipeline      Scaffold roughcut/storyboard/sound curation gate artifacts
  approve-pipeline   Human-approve roughcut, storyboard, or sound stage
  check-pipeline     Validate creator pipeline gates before proxy/master render
  hardware-report    Record actual CPU/OS/ffmpeg/encoder/GPU probe before master
  render             Render 540x960 proxy or 1080x1920 master (proxy required before master)
  patch              Apply part_id + timecode delta without style regression
  verify-style       Check rendered MP4 against style_lock.json (exit 1 on regression)
  export-pack        Export reusable style pack
  apply-pack         Apply style pack to a new clip or R-LONG-TO-SHORTS manifest
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from backends import analysis  # noqa: E402
from branded_shorts_kit.curation import lock_style  # noqa: E402
from branded_shorts_kit.edit_pipeline import approve_pipeline, check_pipeline, hardware_report, init_pipeline  # noqa: E402
from branded_shorts_kit.forensics import analyze_clip  # noqa: E402
from branded_shorts_kit.ref_library import extract_refs, merge_observations  # noqa: E402
from branded_shorts_kit.render import apply_pack, export_pack, patch_spec, render_branded  # noqa: E402
from branded_shorts_kit.verify_style import verify_style  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="R-BRANDED-SHORTS-EDIT execution CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    a = sub.add_parser("analyze-clip")
    a.add_argument("media", type=Path)
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--rights-confirmed", action="store_true")
    a.add_argument("--rights-statement", default="")
    a.add_argument("--topic", default="")
    a.add_argument("--metaphor", action="append", default=[])
    a.add_argument("--existing-ass", type=Path, default=None)
    a.add_argument("--whisperx-words", type=Path, default=None)

    w = sub.add_parser("prepare-whisperx")
    w.add_argument("--out", type=Path, required=True)
    w.add_argument("--audio", type=Path, nargs="+", required=True)
    w.add_argument("--language", default=None)
    w.add_argument("--model-size", default="large-v3")
    w.add_argument("--session-name", default=None)

    e = sub.add_parser("extract-refs")
    e.add_argument("refs", type=Path, nargs="+")
    e.add_argument("--out", type=Path, required=True)
    e.add_argument("--max-refs", type=int, default=5)

    mo = sub.add_parser("merge-observations")
    mo.add_argument("--project", type=Path, required=True)
    mo.add_argument("--observations", type=Path, required=True)

    lk = sub.add_parser("lock")
    lk.add_argument("--project", type=Path, required=True)
    lk.add_argument("--selection", type=Path, required=True)
    lk.add_argument("--approved-by", default=None)

    ip = sub.add_parser("init-pipeline")
    ip.add_argument("--project", type=Path, required=True)

    apv = sub.add_parser("approve-pipeline")
    apv.add_argument("--project", type=Path, required=True)
    apv.add_argument("--stage", choices=("roughcut", "storyboard", "sound"), required=True)
    apv.add_argument("--approved-by", required=True)

    cp = sub.add_parser("check-pipeline")
    cp.add_argument("--project", type=Path, required=True)
    cp.add_argument("--mode", choices=("proxy", "master"), default="proxy")

    hr = sub.add_parser("hardware-report")
    hr.add_argument("--project", type=Path, required=True)

    rn = sub.add_parser("render")
    rn.add_argument("--project", type=Path, required=True)
    rn.add_argument("--mode", choices=("proxy", "master"), default="proxy")
    rn.add_argument("--allow-skip-proxy", action="store_true")
    rn.add_argument("--waiver-reason", default="")

    pt = sub.add_parser("patch")
    pt.add_argument("--project", type=Path, required=True)
    pt.add_argument("--part-id", required=True)
    pt.add_argument("--start", type=float, required=True)
    pt.add_argument("--end", type=float, required=True)
    pt.add_argument("--note", required=True)
    pt.add_argument("--params-json", default="{}")

    vs = sub.add_parser("verify-style")
    vs.add_argument("--video", type=Path, required=True)
    vs.add_argument("--style-lock", type=Path, required=True)
    vs.add_argument("--out", type=Path, required=True)
    vs.add_argument("--expected-mode", choices=("proxy", "master"), default="master")

    ep = sub.add_parser("export-pack")
    ep.add_argument("--project", type=Path, required=True)
    ep.add_argument("--pack-id", required=True)
    ep.add_argument("--packs-dir", type=Path, default=None)

    ap = sub.add_parser("apply-pack")
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--pack", type=Path, required=True)
    ap.add_argument("--approved-by", required=True)
    ap.add_argument("--source-video", type=Path, default=None)
    ap.add_argument("--from-longform", type=Path, default=None)
    ap.add_argument("--clip-id", default=None)

    args = parser.parse_args(argv)

    if args.command == "analyze-clip":
        res = analyze_clip(
            args.media, args.out,
            rights_confirmed=args.rights_confirmed,
            rights_statement=args.rights_statement,
            topic=args.topic,
            metaphors=args.metaphor,
            existing_ass=args.existing_ass,
            whisperx_words=args.whisperx_words,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "prepare-whisperx":
        plan = analysis.build_whisperx_colab_job(
            args.out, args.audio,
            language=args.language,
            model_size=args.model_size,
            session_name=args.session_name,
        )
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0

    if args.command == "extract-refs":
        res = extract_refs(args.refs, args.out, max_refs=args.max_refs)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "merge-observations":
        res = merge_observations(args.project, args.observations)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "lock":
        res = lock_style(args.project, args.selection, approved_by=args.approved_by)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "init-pipeline":
        print(json.dumps(init_pipeline(args.project), ensure_ascii=False, indent=2))
        return 0

    if args.command == "approve-pipeline":
        print(json.dumps(approve_pipeline(args.project, args.stage, args.approved_by), ensure_ascii=False, indent=2))
        return 0

    if args.command == "check-pipeline":
        print(json.dumps(check_pipeline(args.project, mode=args.mode), ensure_ascii=False, indent=2))
        return 0

    if args.command == "hardware-report":
        print(json.dumps(hardware_report(args.project), ensure_ascii=False, indent=2))
        return 0

    if args.command == "render":
        res = render_branded(
            args.project,
            mode=args.mode,
            allow_skip_proxy=args.allow_skip_proxy,
            waiver_reason=args.waiver_reason,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "patch":
        params = json.loads(args.params_json)
        res = patch_spec(
            args.project,
            part_id=args.part_id,
            start_s=args.start,
            end_s=args.end,
            note=args.note,
            params=params,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "verify-style":
        res = verify_style(args.video, args.style_lock, args.out, expected_mode=args.expected_mode)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1

    if args.command == "export-pack":
        res = export_pack(args.project, args.pack_id, packs_dir=args.packs_dir)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "apply-pack":
        res = apply_pack(
            args.project, args.pack,
            approved_by=args.approved_by,
            source_video=args.source_video,
            from_longform=args.from_longform,
            clip_id=args.clip_id,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
