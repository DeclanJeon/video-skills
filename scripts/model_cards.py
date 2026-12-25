#!/usr/bin/env python3
"""영상 모델 카드 (DES-93): 제원 파싱·방식 연결·별칭·호스트 덮어쓰기.

  model_cards.py list [--compilable]     카드 목록
  model_cards.py show <model> [--host newtake]
"""
from __future__ import annotations

import argparse
import copy
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1] / "references/model-cards"
CARDS = ROOT / "cards"
FAMILIES = ROOT / "families.yaml"
HOSTS = ROOT / "hosts.yaml"
SINGLE_ROLES = {"start_image", "end_image", "input_video", "input_audio", "video", "ref_image"}
PREVIS_CAMERA_POLICIES = {"concise", "omit_when_video_ref"}
PREVIS_PROFILE_KEYS = {
    "video_tag",
    "image_tag_style",
    "camera_text_policy",
    "needs_colour_key",
    "forbidden_words",
    "blockout_negative_required",
    "video_reference_semantics",
    "verified",
}
EDIT_PROMPT_PROFILE_KEYS = {"video_tag", "image_tag_style", "source_semantics", "short_form", "verified"}


def _validate_previs_profile(name: str, profile: dict) -> None:
    missing = PREVIS_PROFILE_KEYS - set(profile)
    if missing:
        raise ValueError(f"{name}.previs_profile: missing {sorted(missing)}")
    if profile["camera_text_policy"] not in PREVIS_CAMERA_POLICIES:
        raise ValueError(f"{name}.previs_profile.camera_text_policy: unknown policy")
    if profile["verified"] is not False:
        raise ValueError(f"{name}.previs_profile.verified: host generation evidence is required before true")
    if profile["video_reference_semantics"] != "guided_reference":
        raise ValueError(f"{name}.previs_profile.video_reference_semantics: unsupported semantics")
    if not isinstance(profile["video_tag"], str) or not profile["video_tag"].strip():
        raise ValueError(f"{name}.previs_profile.video_tag: required")
    if not isinstance(profile["image_tag_style"], str) or "{n}" not in profile["image_tag_style"]:
        raise ValueError(f"{name}.previs_profile.image_tag_style: must contain {{n}}")
    if not isinstance(profile["forbidden_words"], list):
        raise ValueError(f"{name}.previs_profile.forbidden_words: list required")
    for key in ("needs_colour_key", "blockout_negative_required"):
        if not isinstance(profile[key], bool):
            raise ValueError(f"{name}.previs_profile.{key}: boolean required")


def _validate_edit_prompt_profile(name: str, profile: dict) -> None:
    missing = EDIT_PROMPT_PROFILE_KEYS - set(profile)
    if missing:
        raise ValueError(f"{name}.edit_prompt_profile: missing {sorted(missing)}")
    if profile["verified"] is not False:
        raise ValueError(f"{name}.edit_prompt_profile.verified: host generation evidence is required before true")
    if profile["source_semantics"] != "edit_source":
        raise ValueError(f"{name}.edit_prompt_profile.source_semantics: unsupported semantics")
    if not isinstance(profile["video_tag"], str) or not profile["video_tag"].strip():
        raise ValueError(f"{name}.edit_prompt_profile.video_tag: required")
    if not isinstance(profile["image_tag_style"], str) or "{n}" not in profile["image_tag_style"]:
        raise ValueError(f"{name}.edit_prompt_profile.image_tag_style: must contain {{n}}")
    if not isinstance(profile["short_form"], bool):
        raise ValueError(f"{name}.edit_prompt_profile.short_form: boolean required")


def normalize(model: str) -> str:
    return re.sub(r"[-.\s]+", "_", model.strip().lower())


def load_families(path: Path = FAMILIES) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    families = data["families"]
    common = data.get("common_rules") or []
    for name, fam in families.items():
        if fam.get("previs_profile") is not None:
            _validate_previs_profile(name, fam["previs_profile"])
        if fam.get("edit_prompt_profile") is not None:
            _validate_edit_prompt_profile(name, fam["edit_prompt_profile"])
        fam["rules"] = (fam.get("rules") or []) + (common if fam.get("compilable", True) else [])
        for rule in fam["rules"]:
            if rule.get("level") == "block" and rule.get("evidence") == "creator":
                raise ValueError(f"{name}.{rule['id']}: creator evidence cannot block")
            if rule.get("level") not in ("block", "warn") or rule.get("evidence") not in ("vendor", "higgsfield", "creator"):
                raise ValueError(f"{name}.{rule.get('id')}: bad level/evidence")
    return families


def family_for(model_id: str, families: dict) -> str:
    for name, fam in families.items():
        if any(re.search(p, model_id) for p in fam["match"]):
            return name
    raise KeyError(model_id)


def _role_segments(description: str) -> dict[str, str]:
    body = description.split("Media roles:", 1)[-1]
    out = {}
    for part in body.split("|"):
        m = re.match(r"\s*([a-z_]+)\s*(?:—|-|\(|$)", part)
        if m:
            out[m.group(1)] = part
    return out


def _cap(role: str, text: str) -> int | None:
    for pattern in (r"\(array,\s*max\s+(\d+)\)", r"\(max\s+(\d+)\)", r"\(\d+\s*-\s*(\d+)\)"):
        m = re.search(pattern, text)
        if m:
            return int(m.group(1))
    words = {"seven": 7, "four": 4, "two": 2, "three": 3}
    m = re.search(r"(?:[Uu]p to|at most|At most)\s+(\d+|seven|four|three|two)\b(?!\s*(?:seconds|across|media))", text)
    if m:
        return words.get(m.group(1), None) or int(m.group(1))
    if role in SINGLE_ROLES or re.search(r"[Ee]xactly one", text):
        return 1
    return None


def parse_spec(item: dict) -> dict:
    """models_explore 항목 → 컴파일에 필요한 제원. 읽지 못한 값은 넣지 않는다."""
    params = {p["name"]: p for p in item.get("parameters") or []}
    spec: dict = {"roles": {}, "params": sorted(params)}
    duration = params.get("duration") or {}
    options = duration.get("options") or item.get("durations")
    span = item.get("duration_range") or {}
    if options:
        values = sorted(int(float(x)) for x in options)
        spec["duration"] = {"min": values[0], "max": values[-1], "options": values}
    else:
        lo, hi = duration.get("min", span.get("min")), duration.get("max", span.get("max"))
        if hi is not None:
            spec["duration"] = {"min": lo if lo and lo > 0 else 1, "max": hi}
    for key, name in (("resolutions", "resolution"), ("modes", "mode")):
        if (params.get(name) or {}).get("options"):
            spec[key] = [str(x) for x in params[name]["options"]]
    if item.get("aspect_ratios"):
        spec["aspect_ratios"] = list(item["aspect_ratios"])
    if "generate_audio" in params or "sound" in params:
        spec["audio_param"] = True
    for media in item.get("medias") or []:
        text = media.get("description") or ""
        segments = _role_segments(text)
        for role in media.get("roles") or []:
            if role == "image":
                continue
            entry = {}
            cap = _cap(role, segments.get(role, ""))
            if cap is not None:
                entry["max"] = cap
            spec["roles"][role] = entry
        total = re.search(r"(?:max|[Aa]t most)\s+(\d+)\s+(media total\s+)?across\s+image_references", text)
        if total:
            spec["media_total" if total.group(2) else "image_total"] = int(total.group(1))
    return spec


def conflicts(spec: dict, family: dict) -> list[str]:
    """방식이 필요로 하는 기능이 제원에 없으면 그 목록."""
    need = family.get("requires") or {}
    return ([f"role {r}" for r in need.get("roles", []) if r not in spec.get("roles", {})]
            + [f"mode {m}" for m in need.get("modes", []) if m not in spec.get("modes", [])])


def load_cards(cards_dir: Path = CARDS) -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(cards_dir).glob("*.json"))}


def load_card(model_id: str, cards_dir: Path = CARDS) -> dict:
    return json.loads((Path(cards_dir) / f"{model_id}.json").read_text(encoding="utf-8"))


def resolve(model: str, *, cards_dir: Path = CARDS, host: str | None = None, hosts_path: Path = HOSTS) -> dict:
    hosts = yaml.safe_load(Path(hosts_path).read_text(encoding="utf-8")) or {}
    key = normalize(model)
    key = (hosts.get("aliases") or {}).get(key, key)
    path = Path(cards_dir) / f"{key}.json"
    if not path.is_file():
        raise KeyError(f"model card not found: {model} (-> {key})")
    card = json.loads(path.read_text(encoding="utf-8"))
    override = ((hosts.get("hosts") or {}).get(host or "") or {}).get(key)
    if override:
        card = copy.deepcopy(card)
        for field, value in override.items():
            if field == "roles":
                for role, limits in value.items():
                    card["spec"]["roles"].setdefault(role, {}).update(limits)
                card["spec"].pop("image_total", None)
            else:
                card["spec"][field] = value
        card["host"] = host
    return card


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--compilable", action="store_true")
    show = sub.add_parser("show")
    show.add_argument("model")
    show.add_argument("--host", default=None)
    args = ap.parse_args(argv)
    families = load_families()
    if args.cmd == "show":
        card = resolve(args.model, host=args.host)
        card["rules"] = families[card["family"]]["rules"]
        print(json.dumps(card, ensure_ascii=False, indent=2))
        return 0
    for mid, card in load_cards().items():
        fam = families[card["family"]]
        if args.compilable and (not fam.get("compilable", True) or card["status"] != "active"):
            continue
        spec = card["spec"]
        duration = spec.get("duration") or {}
        print(f"{mid}\t{card['status']}\t{card['family']}\t{duration.get('min', '-')}-{duration.get('max', '-')}s\t"
              f"img={spec.get('roles', {}).get('image_references', {}).get('max', '-')}\t"
              f"{'compile' if fam.get('compilable', True) else 'card-only'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
