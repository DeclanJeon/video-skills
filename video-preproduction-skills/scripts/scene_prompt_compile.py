#!/usr/bin/env python3
"""씬 프롬프트 컴파일러 (references/scene-prompt-formula.md).

보드·대본·바이블(SSOT)과 `06_prompt/scene-direction.json`(컷별 연출)으로 제출용 프롬프트를 만든다.
압축하지 않는다. 컷·대사·시간·참조가 하나라도 어긋나면 아무 파일도 쓰지 않는다.

  scene_prompt_compile.py --project <ROOT> [--model ID] [--json]

scene-direction.json:
  {"model": "seedance-2.6-flash",
   "models": {"GEN-05": "happywan"},                       # GEN별 모델(선택)
   "cuts": {"S01-C01": {"camera": "", "action": "", "performance": "", "sfx": ""}},
   "gens": {"GEN-01": {"handoff": "", "space": "", "end": "", "ban": "", "notes": []}},
   "no_lipsync": ["CHR-15"],                               # 입이 없는 화자(선택)
   "extra_cast": {"S01-C01": ["CHR-02", "WRD-01b"]}}       # 보드에 안 적혔지만 화면에 있는 것(선택)
GEN 묶음은 보드 `gen` 열, 참조는 `05_sheet/REF/REF-<ID>-*.png`와 `05_sheet/IMG/<panel>.png`.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import sys
from pathlib import Path

SHORT_CUT_S = 1.0  # 이보다 짧은 컷은 앞 SHOT에 묶는다 (VPC01)
FIELDS = (("camera", "카메라"), ("action", "행동"), ("performance", "연기"), ("sfx", "SFX"))
MAX_IMAGES = (("seedance", 10), ("star-video", 10))


def _ids(value: str | None) -> list[str]:
    return [x.split("@")[0].strip() for x in (value or "").split(";") if re.match(r"\s*(CHR|WRD|LOC|PRP)-", x)]


def _section(path: Path, heading: str) -> str:
    if not path.is_file():
        return ""
    m = re.search(rf"(?ms)^## {heading}\s*\n(.*?)(?=^## |\Z)", path.read_text(encoding="utf-8"))
    return " ".join(m.group(1).split()) if m else ""


def _title(path: Path, fallback: str) -> str:
    if not path.is_file():
        return fallback
    m = re.search(r"(?m)^#\s+\S+\s*[—-]\s*([^(\n]+)", path.read_text(encoding="utf-8"))
    return m.group(1).strip() if m else fallback


def _ref(root: Path, ident: str) -> str | None:
    hits = sorted((root / "05_sheet/REF").glob(f"REF-{ident}[-.]*"))
    return str(hits[0].relative_to(root)) if hits else None


def _screenplay(root: Path) -> tuple[dict, dict, list[str]]:
    text = (root / "01_story/SCR.md").read_text(encoding="utf-8")
    block = re.search(r"```speech-timing\n(.*?)```", text, re.S)
    timing = {x["ids"][0]: x for x in json.loads(block.group(1))} if block else {}
    meta = {}
    for m in re.finditer(r"(?m)^\s*-?\s*(D\d{3}):.*\n\s+meta:\s*(.*)$", text):
        parts = [p.strip() for p in m.group(2).split("|")] + ["", "", ""]
        meta[m.group(1)] = parts[:3]
    return timing, meta, ([] if block or not meta else ["SCR.md: speech-timing block missing"])


def compile_project(root: Path, model: str | None = None) -> dict:
    root = Path(root)
    with (root / "04_board/index.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    direction = json.loads((root / "06_prompt/scene-direction.json").read_text(encoding="utf-8"))
    cuts_dir, gens_dir = direction.get("cuts") or {}, direction.get("gens") or {}
    timing, meta, errors = _screenplay(root)
    bible = root / "02_bible"
    name = lambda i: _title(bible / f"{i}.md", i)

    gens: dict[str, list[dict]] = {}
    for r in rows:
        gens.setdefault(r.get("gen", "").split("@")[0], []).append(r)

    outputs, spoken = [], []
    for gen, cuts in gens.items():
        info = gens_dir.get(gen)
        if info is None:
            errors.append(f"{gen}: gens entry missing in scene-direction.json")
            continue
        use_model = (direction.get("models") or {}).get(gen) or model or direction.get("model") or "generic"
        t0, t1 = float(cuts[0]["t_start"]), float(cuts[-1]["t_end"])
        dur = math.ceil(t1 - t0 - 0.01)
        cast, locs, props, wardrobes = [], [], [], []
        buckets = {"CHR": cast, "LOC": locs, "PRP": props, "WRD": wardrobes}
        for r in cuts:
            found = [i for col in ("characters_visible", "location", "props", "wardrobe") for i in _ids(r.get(col))]
            for ident in found + (direction.get("extra_cast") or {}).get(r["cut"], []):
                bucket = buckets.get(ident.split("-")[0])
                if bucket is not None and ident not in bucket:
                    bucket.append(ident)
        refs: list[tuple[str, str]] = []
        for ident, role in ([(c, "의 얼굴·디자인·비율·재질만 사용. 시트 배경·배치·포즈는 무시") for c in cast]
                            + [(w, " 의상만 사용. 포즈·배경 무시") for w in wardrobes]
                            + [(l, " 공간 구조·조명·색감만 사용. 안의 인물·글자 무시") for l in locs]
                            + [(p, " 소품 형태·재질만 사용") for p in props]):
            path = _ref(root, ident)
            if path:
                refs.append((path, f"{name(ident)}{role}"))
            elif ident.startswith(("CHR", "LOC")):
                errors.append(f"{gen}: reference image missing for {ident}")
        panels = [(r["cut"], p.strip()) for r in cuts for p in (r.get("panels") or "").split(";") if p.strip()]
        cap = next((n for key, n in MAX_IMAGES if key in use_model), 50)
        ordered = sorted(panels, key=lambda cp: (not cp[1].endswith("P1"),))[: max(0, cap - len(refs))]
        for cut_id, panel in [p for p in panels if p in ordered]:
            path = f"05_sheet/IMG/{panel}.png"
            if not (root / path).is_file():
                errors.append(f"{gen}: panel image missing {path}")
                continue
            refs.append((path, f"{cut_id} 키프레임: 구도·위치·빛만 참고. 그 자세로 정지하지 않음"))
        number = {Path(p).stem: i for i, (p, _) in enumerate(refs, 1)}

        shots: list[dict] = []
        for r in cuts:
            cid = r["cut"]
            cd = cuts_dir.get(cid) or {}
            missing = [k for k, _ in FIELDS if not str(cd.get(k) or "").strip()]
            if missing:
                errors.append(f"{cid}: scene-direction missing {', '.join(missing)}")
            a, b = float(r["t_start"]) - t0, float(r["t_end"]) - t0
            body = [f"{label}: {cd.get(key, '')}" for key, label in FIELDS]
            dialogue = json.loads(r["dialogue_text"]) if (r.get("dialogue_text") or "").strip() else {}
            visible = _ids(r.get("characters_visible"))
            for did, line in dialogue.items():
                if did in spoken:
                    body.append(f"대사: 앞 SHOT의 {did}이 끊기지 않고 이어짐")
                    continue
                spoken.append(did)
                tm = timing.get(did)
                if not tm or tm.get("text") != line:
                    errors.append(f"{did}: board line does not match SCR.md speech-timing")
                    continue
                speaker, speed, tone = meta.get(did, ["", "", ""])
                on = any(name(c) and name(c) in speaker for c in visible) and not any(
                    name(c) in speaker for c in _ids(r.get("speakers_offscreen")))
                start, end = tm["start"] - t0, tm["end"] - t0
                if end > dur + 0.01:
                    errors.append(f"{did}: line runs past the end of {gen} ({end:.1f}s > {dur}s)")
                where = "화면 안, 립싱크" if on else "화면 밖 목소리, 화면 속 누구도 입을 움직이지 않음"
                if on and any(name(c) in speaker for c in direction.get("no_lipsync") or []):
                    where = "화면 안 화자, 입은 움직이지 않음"
                body.append(f'대사 {did} [{start:.1f}–{end:.1f}s] {speaker}({speed}, {tone}, {where}): "{line}"')
            keys = " ".join(f"(Image {number[p.strip()]})" for p in (r.get("panels") or "").split(";") if p.strip() in number)
            if keys:
                body.append(f"구도 참고 {keys}")
            if shots and b - a < SHORT_CUT_S:
                shots[-1]["ids"].append(cid)
                shots[-1]["b"] = b
                shots[-1]["body"] += [f"이어서({a:.1f}s~) {cid}", *body]
            else:
                shots.append({"ids": [cid], "a": a, "b": b, "body": body})

        lock = [f"- {name(c)}" + (f" (Image {number[Path(_ref(root, c)).stem]})" if _ref(root, c) else "")
                + f": {_section(bible / f'{c}.md', 'anchor')}" for c in cast]
        lock += [f"- 의상: {_section(bible / f'{w}.md', 'prompt') or _section(bible / f'{w}.md', 'anchor')}" for w in wardrobes]
        lock += [f"- {note}" for note in info.get("notes") or []]
        has_line = any("대사 D" in x for s in shots for x in s["body"])
        prompt = "\n".join([
            "[FORMAT]", f"{dur}초, {direction.get('aspect', '16:9')}, 24fps, {direction.get('look', '실사 영화 톤, 자연 필름 그레인')}. SHOT {len(shots)}개를 하드컷으로 연결(SHOT 안에서는 끊지 않음).",
            "", "[CONTINUITY IN]", info.get("handoff", ""),
            "", "[REFERENCE ROLES]", *[f"Image {i}: {role}." for i, (_, role) in enumerate(refs, 1)], "참조 시트의 격자·다중 포즈·글자는 화면에 나오지 않는다.",
            "", "[CAST LOCK] 아래 개체만 등장, 복제·추가 인물 금지", *lock,
            "", "[SPACE & LIGHT]", info.get("space", ""),
            "", "[SHOTS]", "\n\n".join(f"SHOT {i} | {s['a']:.1f}–{s['b']:.1f}s | {', '.join(s['ids'])}\n" + "\n".join(s["body"]) for i, s in enumerate(shots, 1)),
            "", "[END FRAME]", info.get("end", ""),
            "", "[AUDIO]", "각 SHOT의 SFX를 화면 동작과 같은 프레임에 맞춘다. " + ("따옴표 대사만 지정 시간에 말한다. " if has_line else "대사·내레이션 없음. ") + "배경음악 없음(no BGM, no score, no music).",
            "", "[DO NOT]", f"{info.get('ban', '')}. 자막·캡션·글자·로고·워터마크, 인물 얼굴 변화, 손가락 기형, 참조 이미지의 분할 화면.", ""])
        cap_chars = 5000 if cap == 10 else 25000
        if len(prompt) > cap_chars:
            errors.append(f"{gen}: prompt {len(prompt)} chars > {cap_chars}")
        outputs.append((gen, use_model, dur, t0, cuts, refs, prompt))

    for did in sorted(set(timing) - set(spoken)):
        errors.append(f"{did}: in SCR.md but on no board cut")

    result = {"ok": not errors, "errors": errors, "gens": [o[0] for o in outputs]}
    if errors:
        return result
    out_dir = root / "06_prompt"
    for gen, use_model, dur, t0, cuts, refs, prompt in outputs:
        num = gen.split("-", 1)[1]
        for stale in (f"VPR-{num}.payload.json", f"VPR-{num}.refplan.json", f"VPR-{num}.compiled.txt",
                      f"VPR-{num}.{use_model}.payload.json"):
            if (out_dir / stale).exists():
                (out_dir / "_stale").mkdir(exist_ok=True)
                shutil.move(out_dir / stale, out_dir / "_stale" / stale)
        head = (f"# {gen} — {cuts[0]['cut']}..{cuts[-1]['cut']}\n\n- 모델 `{use_model}` · `{dur}s`\n\n## 업로드 순서 (Image 번호)\n"
                + "".join(f"{i}. `{p}`\n" for i, (p, _) in enumerate(refs, 1)) + "\n## 제출 프롬프트\n\n```\n")
        (out_dir / f"VPR-{num}.md").write_text(head + prompt + "```\n", encoding="utf-8")
        (out_dir / f"VPR-{num}.{use_model}.compiled.txt").write_text(prompt, encoding="utf-8")
        (out_dir / f"VPR-{num}.map.json").write_text(json.dumps(
            {"id": f"VPR-{num}", "gen": gen, "model": use_model, "duration_s": dur, "global_offset_s": t0,
             "cuts": [r["cut"] for r in cuts], "references": [p for p, _ in refs]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = compile_project(args.project, args.model)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"{'OK' if res['ok'] else 'BLOCKED'}: {len(res['gens'])} GEN")
        for e in res["errors"]:
            print(f"ERROR {e}", file=sys.stderr)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
