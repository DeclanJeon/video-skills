#!/usr/bin/env python3
"""DES-104 W2: Provider-Portable Voice Design Validator & Multi-Provider Compiler (`VD01`-`VD04`).

Reads canonical `02_bible/voices/VOC-*.voice-design.json` (`voice-design/1`) specs and
compiles the exact same character voice into ready-to-use payloads for:
  1. `elevenlabs`   -> `creative_design_voice` (`voice_description` 20-1000 EN chars + `sample_text` >=100 chars)
  2. `fish_audio`   -> reference seed script + acoustic/F0 tags for Fish Audio cloning
  3. `typecast`     -> actor filter query + safe emotion/tempo/pitch parameters (never pitch=-3)
  4. `native_video` -> Seedance/Veo/Kling B3/B6 bilingual vocal anchor clauses (consumed by acting_planner.py)

Lint codes:
  VD01  error    speaking CHR missing VOC-nn.voice-design.json or required acoustic fields
  VD02  warning  audition_lines missing 3 states (neutral/peak/crisis) or combined sample <100 chars
  VD03  warning  two voices share overlapping F0 center (<=25Hz) without distinct timbre tags
  VD04  error    missing real-person/celebrity imitation prohibition or named celebrity detected

Usage:
  python3 video-preproduction-skills/scripts/voice_design_compiler.py check --project <ROOT> [--json]
  python3 video-preproduction-skills/scripts/voice_design_compiler.py compile --project <ROOT> [--provider all|elevenlabs|fish_audio|typecast|native_video] [--write] [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

PROVIDERS = ("elevenlabs", "fish_audio", "typecast", "native_video")
AUDIO_EXTS = frozenset({".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"})
VIDEO_EXTS = frozenset({".mp4", ".mov", ".webm"})
_PROHIBITION_RE = re.compile(r"실존|성우|배우\s*모방|celebrity|real\s+(?:actor|person|voice\s+actor)", re.I)
_CELEB_HINT_RE = re.compile(r"\b(?:(?i:sounds?\s+like|like|imitat(?:e|ing))\s+)[A-Z][a-z]+\s+[A-Z][a-z]+\b")
_SPEAKER_META_RE = re.compile(r"^\s*meta\s*:\s*([^|\n]+)", re.M)
_CJK_RE = re.compile(r"[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]")


def _en_text(primary: Any, fallback_raw: Any, default: str) -> str:
    """Return an English-only clause for English voice/video prompts (never leak raw CJK)."""
    for cand in (primary, fallback_raw):
        s = str(cand or "").strip()
        if s and not _CJK_RE.search(s):
            return s
    return default


def _collect_voice_files(project: Path) -> list[Path]:
    found: list[Path] = []
    seen: set[str] = set()
    for d in (
        project / "02_bible" / "voices",
        project.parent / "00_season_bible" / "voices",
        project / "00_season_bible" / "voices",
    ):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("VOC-*.voice-design.json")):
            if p.stem not in seen:
                seen.add(p.stem)
                found.append(p)
    return found


def _load_voice_specs(project: Path) -> list[tuple[Path, dict[str, Any]]]:
    specs: list[tuple[Path, dict[str, Any]]] = []
    for p in _collect_voice_files(project):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                specs.append((p, data))
        except (OSError, json.JSONDecodeError):
            specs.append((p, {"_parse_error": True, "voc_id": p.stem.split(".")[0]}))
    return specs


def load_voice_design_by_chr(project: Path) -> dict[str, dict[str, Any]]:
    """Map CHR IDs (e.g. 'CHR-01') to their loaded voice-design/1 spec."""
    mapping: dict[str, dict[str, Any]] = {}
    for _, spec in _load_voice_specs(project):
        if spec.get("_parse_error"):
            continue
        cref = str(spec.get("character_ref") or "").split("@", 1)[0].strip()
        if cref:
            mapping[cref] = spec
    return mapping


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def discover_character_voice_assets(project: Path) -> dict[str, dict[str, Any]]:
    """Discover all available character voice reference assets (audio/speech-video) per CHR-nn.

    Priority order per character:
      1. `02_bible/voices/` (REF-CHR-nn-voice.* or CHR-nn.*)
      2. `05_sheet/REF/` (REF-CHR-nn-voice.* or REF-CHR-nn-speech-video.*)
      3. `07_takes/extracted_voices/CHR-nn/` (REF-CHR-nn-extracted-voice.wav)
      4. `00_season_bible/voices/` (season-inherited voice samples)
      5. `VOC-*.voice-design.json` -> `provider_seed_assets.voice_sample_path` / `speech_video_path`
    """
    root = project.resolve()
    found: dict[str, dict[str, Any]] = {}

    def _register(cid: str, path: Path, kind: str, source: str) -> None:
        if cid in found or not path.is_file():
            return
        try:
            rel = path.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = str(path.resolve())
        found[cid] = {
            "character_id": cid,
            "ref_id": f"REF-{cid}-speech-video" if kind == "speech_video" else f"REF-{cid}-voice",
            "kind": kind,
            "path": rel,
            "abs_path": str(path.resolve()),
            "sha256": _file_sha256(path),
            "source": source,
        }

    scan_dirs = [
        (root / "02_bible" / "voices", "bible_voices"),
        (root / "05_sheet" / "REF", "sheet_ref"),
        (root.parent / "00_season_bible" / "voices", "season_voices"),
        (root / "00_season_bible" / "voices", "season_voices"),
    ]
    chr_pat = re.compile(r"(CHR-\d{2,})", re.I)
    for d, src in scan_dirs:
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            if ext not in AUDIO_EXTS and ext not in VIDEO_EXTS:
                continue
            m = chr_pat.search(p.stem)
            if not m:
                continue
            cid = m.group(1).upper()
            if ext in AUDIO_EXTS:
                _register(cid, p, "voice_sample", src)
            elif ext in VIDEO_EXTS and ("speech" in p.stem.lower() or "voice" in p.stem.lower()):
                _register(cid, p, "speech_video", src)

    ev_dir = root / "07_takes" / "extracted_voices"
    if ev_dir.is_dir():
        for sub in sorted(ev_dir.iterdir()):
            if not sub.is_dir():
                continue
            m = chr_pat.search(sub.name)
            if not m:
                continue
            cid = m.group(1).upper()
            for p in sorted(sub.iterdir()):
                if p.is_file() and p.suffix.lower() in AUDIO_EXTS:
                    _register(cid, p, "voice_sample", "extracted_voices")
                    break

    for cid, spec in load_voice_design_by_chr(root).items():
        psa = spec.get("provider_seed_assets") if isinstance(spec.get("provider_seed_assets"), dict) else {}
        for key, kind in (("voice_sample_path", "voice_sample"), ("speech_video_path", "speech_video")):
            raw_p = str(psa.get(key) or "").strip()
            if not raw_p:
                continue
            cand = Path(raw_p) if Path(raw_p).is_absolute() else (root / raw_p)
            if cand.is_file():
                _register(cid, cand, kind, "voice_design_spec")
    return found


def _speaking_chr_ids(project: Path) -> list[str]:
    """Identify CHR-nn IDs that have dialogue in SCR.md (via bible-inventory.json mapping)."""
    scr_text = ""
    for sub in ("01_story", "01_script"):
        d = project / sub
        if d.is_dir():
            cands = sorted(d.glob("SCR*.md"))
            if cands:
                scr_text = cands[0].read_text(encoding="utf-8", errors="ignore")
                break
    if not scr_text:
        return []
    speakers = {m.group(1).strip() for m in _SPEAKER_META_RE.finditer(scr_text) if m.group(1).strip()}
    if not speakers:
        return []

    inv_path = project / "02_bible" / "bible-inventory.json"
    if not inv_path.is_file():
        return []
    try:
        inv = json.loads(inv_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    out: list[str] = []
    for ent in inv.get("entries") or []:
        if str(ent.get("kind") or "").upper() != "CHR":
            continue
        name = str(ent.get("entity") or "").strip()
        cid = str(ent.get("ref") or "").split("@", 1)[0].strip()
        if cid and (name in speakers or cid in speakers) and cid not in out:
            out.append(cid)
    return out


def compile_for_elevenlabs(spec: dict[str, Any]) -> dict[str, Any]:
    demo = spec.get("demographics") or {}
    ac = spec.get("acoustics") or {}
    dlv = spec.get("delivery") or {}
    emo = spec.get("emotion_modulation") or {}
    gender = str(demo.get("gender_presentation") or "adult")
    age = str(demo.get("apparent_age_range") or "25-35")
    reg = str(ac.get("register") or "mid").replace("_", " ")
    f0 = ac.get("f0_hz_range") or []
    f0_str = f"{f0[0]}-{f0[1]} Hz fundamental" if len(f0) == 2 else ""
    timbre = ", ".join(str(t).replace("_", " ") for t in (ac.get("timbre_tags") or []))
    res = str(ac.get("resonance") or "natural neutral").replace("_", " ")
    breath = str(ac.get("breathiness") or "low")
    rough = str(ac.get("roughness") or "subtle")
    wpm = dlv.get("baseline_wpm_en") or 145
    cadence = _en_text(dlv.get("cadence_en"), dlv.get("cadence"), "steady natural cinematic phrasing")
    ceil = _en_text(emo.get("forbidden_ceiling_en"), emo.get("forbidden_ceiling"), "no theatrical screaming or cartoon pitch spikes")

    desc = (
        f"A {gender} voice aged {age}, {reg} register"
        + (f" ({f0_str})" if f0_str else "")
        + (f", timbre: {timbre}" if timbre else "")
        + f". {res} resonance, {breath} breathiness, {rough} vocal roughness. "
        + f"Natural pacing around {wpm} WPM; {cadence}. Guardrail: {ceil}. "
        + "Original grounded human voice, never imitating any real actor or celebrity."
    )
    desc = re.sub(r"\s+", " ", desc).strip()[:980]

    aud = spec.get("audition_lines") or {}
    lines = [str(v).strip() for v in aud.values() if str(v).strip()]
    sample_text = " ".join(lines)
    if len(sample_text) < 100:
        pad = (
            " Please listen closely to every subtle shift in breath and emphasis, "
            "keeping the vocal texture calm, distinct, and consistent across all lines."
        )
        sample_text = (sample_text + pad).strip()
    return {
        "provider": "elevenlabs",
        "tool": "creative_design_voice",
        "voice_description": desc,
        "sample_text": sample_text[:1000],
        "language": str(spec.get("language") or "ko"),
    }


def compile_for_fish_audio(spec: dict[str, Any]) -> dict[str, Any]:
    ac = spec.get("acoustics") or {}
    dlv = spec.get("delivery") or {}
    aud = spec.get("audition_lines") or {}
    return {
        "provider": "fish_audio",
        "voc_id": spec.get("voc_id"),
        "language": str(spec.get("language") or "ko"),
        "target_f0_hz": ac.get("f0_hz_range") or [],
        "timbre_tags": list(ac.get("timbre_tags") or []),
        "nonverbal_quirks": list(dlv.get("nonverbal_quirks") or []),
        "reference_script": [str(v).strip() for v in aud.values() if str(v).strip()],
        "seed_ref_id": (spec.get("provider_seed_assets") or {}).get("fish_audio_ref_id"),
    }


def compile_for_typecast(spec: dict[str, Any]) -> dict[str, Any]:
    demo = spec.get("demographics") or {}
    ac = spec.get("acoustics") or {}
    dlv = spec.get("delivery") or {}
    wpm_ko = float(dlv.get("baseline_wpm_ko") or 240)
    tempo = round(max(0.8, min(1.25, wpm_ko / 240.0)), 2)
    return {
        "provider": "typecast",
        "voc_id": spec.get("voc_id"),
        "actor_filter": {
            "gender": str(demo.get("gender_presentation") or "neutral"),
            "age_range": str(demo.get("apparent_age_range") or "20-35"),
            "register": str(ac.get("register") or "mid"),
            "timbre_tags": list(ac.get("timbre_tags") or []),
        },
        "synthesis_defaults": {
            "emotion_preset": "smart",
            "tempo": tempo,
            "pitch": 0,  # DES-22 / voice-design.md: never use pitch=-3 (distortion)
            "remove_silence_ms": 0,
        },
        "seed_actor_id": (spec.get("provider_seed_assets") or {}).get("typecast_actor_id"),
    }


def compile_for_native_video(spec: dict[str, Any]) -> dict[str, Any]:
    demo = spec.get("demographics") or {}
    ac = spec.get("acoustics") or {}
    dlv = spec.get("delivery") or {}
    emo = spec.get("emotion_modulation") or {}
    age = str(demo.get("apparent_age_range") or "")
    gender = str(demo.get("gender_presentation") or "")
    reg = str(ac.get("register") or "").replace("_", " ")
    timbre = ", ".join(str(t).replace("_", " ") for t in (ac.get("timbre_tags") or []))
    cadence = str(dlv.get("cadence") or "")
    quirks = ", ".join(str(q) for q in (dlv.get("nonverbal_quirks") or [])[:2])
    ceil = str(emo.get("forbidden_ceiling") or "")
    ceil_en = _en_text(emo.get("forbidden_ceiling_en"), emo.get("forbidden_ceiling"), "no theatrical screaming")
    cadence_en = _en_text(dlv.get("cadence_en"), dlv.get("cadence"), "")

    ko_clause = " · ".join(
        x for x in (
            f"{age}세 {gender} {reg}".strip(),
            f"질감({timbre})" if timbre else "",
            cadence,
            f"특징({quirks})" if quirks else "",
            f"제한({ceil})" if ceil else "",
        )
        if x
    )
    en_clause = ", ".join(
        x for x in (
            f"{gender} voice aged {age}" if age else f"{gender} voice",
            f"{reg} register" if reg else "",
            timbre,
            cadence_en,
            f"ceiling: {ceil_en}" if ceil_en else "",
        )
        if x
    )
    return {
        "provider": "native_video",
        "voc_id": spec.get("voc_id"),
        "character_ref": spec.get("character_ref"),
        "anchor_ko": ko_clause,
        "anchor_en": en_clause,
        "target_f0_hz": ac.get("f0_hz_range") or [],
    }


def compile_spec(spec: dict[str, Any], provider: str = "all") -> dict[str, Any]:
    dispatch = {
        "elevenlabs": compile_for_elevenlabs,
        "fish_audio": compile_for_fish_audio,
        "typecast": compile_for_typecast,
        "native_video": compile_for_native_video,
    }
    if provider == "all":
        return {k: fn(spec) for k, fn in dispatch.items()}
    if provider not in dispatch:
        raise ValueError(f"Unsupported provider: {provider!r} (expected one of {PROVIDERS} or 'all')")
    return {provider: dispatch[provider](spec)}


def lint_project(project: Path) -> dict[str, Any]:
    root = project.resolve()
    specs = _load_voice_specs(root)
    findings: list[dict[str, str]] = []
    covered_chrs: set[str] = set()
    f0_entries: list[tuple[str, float, set[str]]] = []

    def add(code: str, target: str, message: str, severity: str = "warning") -> None:
        findings.append({"code": code, "severity": severity, "target": target, "message": message})

    for path, spec in specs:
        vid = str(spec.get("voc_id") or path.stem.split(".")[0])
        if spec.get("_parse_error"):
            add("VD01", vid, f"{path.name} is not valid JSON", severity="error")
            continue
        cref = str(spec.get("character_ref") or "").split("@", 1)[0].strip()
        if cref:
            covered_chrs.add(cref)

        demo = spec.get("demographics") or {}
        ac = spec.get("acoustics") or {}
        f0 = ac.get("f0_hz_range")
        missing_req = []
        if not demo.get("apparent_age_range"):
            missing_req.append("demographics.apparent_age_range")
        if not (isinstance(f0, list) and len(f0) == 2 and all(isinstance(x, (int, float)) for x in f0) and f0[0] < f0[1]):
            missing_req.append("acoustics.f0_hz_range([min,max])")
        if not (isinstance(ac.get("timbre_tags"), list) and ac.get("timbre_tags")):
            missing_req.append("acoustics.timbre_tags")
        if missing_req:
            add("VD01", vid, f"{vid} missing required voice design fields: {', '.join(missing_req)}", severity="error")
        else:
            center = (float(f0[0]) + float(f0[1])) / 2.0
            tags = {str(t).strip().lower() for t in ac["timbre_tags"] if str(t).strip()}
            f0_entries.append((vid, center, tags))

        # VD02: audition_lines 3 states & >=100 chars
        aud = spec.get("audition_lines") or {}
        if not isinstance(aud, dict) or len([v for v in aud.values() if str(v).strip()]) < 3:
            add("VD02", vid, f"{vid} audition_lines should include >=3 contrasting states (neutral/peak/crisis)")
        else:
            joined = " ".join(str(v).strip() for v in aud.values() if str(v).strip())
            if len(joined) < 100:
                add("VD02", vid, f"{vid} combined audition_lines length ({len(joined)}) < 100 chars (ElevenLabs design minimum)")

        # VD04: prohibition against real-person imitation + no celebrity name leakage
        prohibs = " ".join(str(x) for x in (spec.get("prohibitions") or []))
        if not _PROHIBITION_RE.search(prohibs):
            add("VD04", vid, f"{vid} prohibitions must explicitly forbid real actor / celebrity imitation", severity="error")
        spec_no_prohib = {k: v for k, v in spec.items() if k != "prohibitions"}
        if _CELEB_HINT_RE.search(json.dumps(spec_no_prohib, ensure_ascii=False)):
            add("VD04", vid, f"{vid} contains celebrity/real-person likeness phrasing ('like <Name>')", severity="error")

    # VD01: every speaking CHR in SCR.md must have a VOC spec when voices/ directory or DES-104 check is run
    for cid in _speaking_chr_ids(root):
        if cid not in covered_chrs:
            add("VD01", cid, f"speaking character {cid} has no VOC-*.voice-design.json under 02_bible/voices/", severity="error")

    # VD03: speaker acoustic separation check (F0 centers <= 25Hz AND high timbre overlap)
    for i in range(len(f0_entries)):
        for j in range(i + 1, len(f0_entries)):
            v1, c1, t1 = f0_entries[i]
            v2, c2, t2 = f0_entries[j]
            if abs(c1 - c2) <= 25.0:
                overlap = len(t1 & t2) / max(1, len(t1 | t2))
                if overlap >= 0.5:
                    add(
                        "VD03",
                        f"{v1}:{v2}",
                        f"{v1} ({c1:.0f}Hz) and {v2} ({c2:.0f}Hz) overlap in F0 (<=25Hz) and timbre ({overlap:.0%}); widen pitch or texture contrast",
                    )

    return {
        "ok": not any(f["severity"] == "error" for f in findings),
        "doc": "DES-104",
        "voice_count": len(specs),
        "covered_characters": sorted(covered_chrs),
        "finding_count": len(findings),
        "findings": findings,
    }


def compile_project(project: Path, *, provider: str = "all", write: bool = False) -> dict[str, Any]:
    root = project.resolve()
    specs = _load_voice_specs(root)
    compiled: dict[str, Any] = {}
    for path, spec in specs:
        if spec.get("_parse_error"):
            continue
        vid = str(spec.get("voc_id") or path.stem.split(".")[0])
        compiled[vid] = compile_spec(spec, provider=provider)
    out = {
        "format": "voice-design-compiled/1",
        "doc": "DES-104",
        "provider": provider,
        "voice_count": len(compiled),
        "voices": compiled,
    }
    if write:
        out_path = root / "02_bible" / "voices" / "compiled-voice-providers.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out["written_path"] = str(out_path)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_chk = sub.add_parser("check", help="Validate VOC-*.voice-design.json files (VD01-VD04)")
    p_chk.add_argument("--project", type=Path, required=True)
    p_chk.add_argument("--json", action="store_true", dest="as_json")

    p_cmp = sub.add_parser("compile", help="Compile VOC-*.voice-design.json into provider-specific voice payloads")
    p_cmp.add_argument("--project", type=Path, required=True)
    p_cmp.add_argument("--provider", choices=(*PROVIDERS, "all"), default="all")
    p_cmp.add_argument("--write", action="store_true")
    p_cmp.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)

    if args.cmd == "check":
        res = lint_project(args.project)
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"voice-design-check: voices={res['voice_count']} findings={res['finding_count']} ok={res['ok']}")
        return 0 if res["ok"] else 1

    res = compile_project(args.project, provider=args.provider, write=args.write)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
