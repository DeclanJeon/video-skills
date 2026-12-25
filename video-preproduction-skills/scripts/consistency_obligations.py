"""Derive every consistency check from the artifacts themselves (DES-96 §3).

Nothing is hand-listed: a new synopsis claim, script action, cut or panel becomes a new open item,
so an omission is unreviewed rather than silently passing.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import consistency_sources as src
from consistency_sources import Fragment, Model

SCOPES = ("story", "board", "images", "frame_driven")
# layer number = review order (upstream first)
LAYERS = ("story", "assets", "board", "refs", "images", "sheets", "prompts")
MIN_PANEL_SIDE = 256


@dataclass(frozen=True)
class Obligation:
    oid: str
    kind: str
    layer: str
    mode: str                       # code | text | visual
    claim: tuple[Fragment, ...] = ()
    evidence: tuple[Fragment, ...] = ()
    required: bool = True
    problem: str | None = None      # code checks only
    image: str | None = None        # visual checks only, project-relative
    ask: str = ""
    hash: str = ""
    refs: tuple[str, ...] = ()      # visual: sheet images to compare with, project-relative


ASK = {
    "syn_in_plt": "시놉의 이 주장(claim)이 플롯 비트(evidence) 어딘가에 실현돼 있고 서로 모순이 없는가?",
    "plt_in_scr": "이 비트(claim)의 사건·선택·결과가 배정된 대본 씬(evidence)에 실제로 있는가?",
    "scr_grounded": "이 대본 씬(claim)이 시놉·비트(evidence)와 모순되거나, 거기 없는 큰 사건·인물·설정을 만들지 않는가?",
    "action_in_board": "이 대본 지문(claim)이 씬의 콘티 컷(evidence) 어딘가에 화면으로 구현돼 있는가?",
    "cut_grounded": "이 컷(claim)이 대본 씬(evidence)에 없는 사건을 만들거나 뒤집지 않는가?",
    "cut_assets": "이 컷 서술(claim)의 인물·의상·장소·소품이 에셋 바이블(evidence)과 어긋나지 않는가?",
    "continuity": "앞 컷(claim)의 끝 상태에서 다음 컷(evidence)으로 위치·자세·소품·의상이 설명 없이 바뀌지 않는가?",
    "persona": "이 인물의 바이블·페르소나(claim)와 이 씬의 행동·대사(evidence)가 서로 맞는가?",
    "cut_refs_complete": "이 컷 서술(claim)에 나오는 인물·의상·장소·소품 중, 컷의 참조 줄(characters_visible/wardrobe/location/props)에서 빠진 에셋(evidence)이 없는가?",
    "doc_consistent": "이 문서(claim: 세계관·연출·콘티)의 서술이 시놉·플롯·대본(evidence)과 모순되는 것이 없는가?",
    "prompt_matches": "이 생성 프롬프트(claim)가 콘티 컷(evidence)과 다른 인물·의상·장소·행동·대사를 지시하지 않는가?",
    "unused_justified": "이 에셋(claim)은 unused로 선언됐다. 시놉·플롯·대본(evidence)에 이 에셋이 정말 필요 없는가?",
    "ref_matches": "이 캐릭터시트·에셋 참조 이미지가 바이블(claim)의 anchor·서술과 같은가(얼굴 표지·헤어·체형·의상·형태·색)?",
    "entity_facts": "이 에셋(claim)에 대한 서술이 시놉·플롯·대본(evidence)의 언급과 모순되지 않는가?",
    "emotion_fit": "컷의 연기·감정(evidence)이 비트의 감정(claim)에 맞는가? (참고 점수)",
    "panel_identity": "패널 이미지의 인물이 바이블 anchor의 그 인물인가(얼굴 표지·헤어·체형, 인원수 포함)?",
    "panel_wardrobe": "패널의 의상·장신구가 의상 바이블·컷 서술과 같은가?",
    "panel_location": "패널의 장소·시간대·배경 구조가 장소 바이블과 같은가?",
    "panel_props": "패널의 소품이 있어야 할 것은 있고 형태·색·위치가 바이블·컷 서술과 같은가?",
    "panel_action": "패널의 동작·시선·표정·감정이 이 컷 서술의 한 순간이고, 서술에 없는 인물·물건·글자가 끼어들지 않았는가?",
    "panel_continuity": "앞 컷 패널(refs)에서 이 패널(image)로 좌우 위치·화면 방향·어느 손발인지·소품 상태·조명이 설명 없이 바뀌지 않는가? 각 컷 서술(claim=앞 컷, evidence=이 컷)에 적힌 변화는 허용한다.",
    "panel_defects": "이 패널(image)의 결함을 적극적으로 찾는다. refs(앞 컷·캐릭터시트·참조)와 컷 서술(claim)을 놓고: 해부학 오류(다리·꼬리·귀), 오해를 부르는 선·효과, 다른 컷과 다른 화풍·화질 저하, 물건 상태의 앞뒤 모순, 읽히지 않는 동작. 독자가 알아챌 중간 이상 결함이 하나라도 있으면 fail하고 모두 적는다.",
    "panel_framing": "패널의 샷 크기·앵글이 컷 서술(shot_size/panel_scale/샷 지시)과 같은가? 기준: close=얼굴·상반신이 화면 높이 대부분, medium=대상의 몸 일부~전체가 중간 크기로 배경은 보조, wide=대상 전신이 작고 배경이 넓음, low=낮은 시점. 지정이 없으면 서술과 모순되지 않는지 본다.",
}


def digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(" ".join(p.split()) for p in parts).encode("utf-8")).hexdigest()[:16]


def judged(kind: str, target: str, layer: str, claim, evidence, *, required: bool = True,
           image: str | None = None, image_sha: str = "", refs: tuple[str, ...] = (),
           ref_shas: tuple[str, ...] = ()) -> Obligation:
    claim, evidence = tuple(claim), tuple(evidence)
    value = digest(kind, *(f.text for f in claim), "|", *(f.text for f in evidence), image_sha, *ref_shas)
    return Obligation(f"{kind}:{target}", kind, layer, "visual" if image else "text", claim, evidence,
                      required, None, image, ASK[kind], value, refs)


def code(kind: str, target: str, layer: str, problem: str | None, *basis: str) -> Obligation:
    """``basis`` is the content the check looked at, so a user acceptance expires when it changes."""
    return Obligation(f"{kind}:{target}", kind, layer, "code", problem=problem,
                      hash=digest(kind, target, problem or "", *basis))


def story(model: Model) -> list[Obligation]:
    out: list[Obligation] = []
    for prefix, items, empty in (("SYN", model.claims, "SYN is missing or has no story claims"),
                                 ("PLT", model.beats, "PLT is missing or has no Bnn beats"),
                                 ("SCR", model.scenes, "SCR is missing or has no Snn scenes")):
        unread = model.unread.get(prefix) or []
        problem = empty if not items else "; ".join(unread) if unread else None
        out.append(code("story_structure", prefix, "story", problem, model.raw.get(prefix, "")))
    for bid, beat in model.beats.items():
        unknown = [s for s in beat.scenes if s not in model.scenes]
        problem = "beat names no scene" if not beat.scenes else f"beat names unknown scene {unknown}" if unknown else None
        out.append(code("story_structure", bid, "story", problem, beat.fragment.text))
    for sid, scene in model.scenes.items():
        used = any(sid in b.scenes for b in model.beats.values())
        out.append(code("story_structure", sid, "story",
                        "scene has no beat" if not used else
                        "scene has no action line or dialogue" if not (scene.atoms or scene.dialogue) else None,
                        scene.full.text))
    if not (model.claims and model.beats and model.scenes):
        return out
    beats = [b.fragment for b in model.beats.values()]
    for claim in model.claims:
        out.append(judged("syn_in_plt", claim.id, "story", [claim], beats))
    for bid, beat in model.beats.items():
        scenes = [model.scenes[s].full for s in beat.scenes if s in model.scenes]
        if scenes:
            out.append(judged("plt_in_scr", bid, "story", [beat.fragment], scenes))
    for sid, scene in model.scenes.items():
        own = [b.fragment for b in model.beats.values() if sid in b.scenes]
        out.append(judged("scr_grounded", sid, "story", [scene.full], [*model.claims, *own]))
    return out


def mentions(model: Model, ref: str) -> list[Fragment]:
    """Story fragments that talk about an asset; all of them when it is never named."""
    doc = model.assets[ref].text
    title = doc.splitlines()[0] if doc else ""
    name = re.split(r"[,(（·]", re.split(r"\s[—–-]\s", title, maxsplit=1)[-1])[0].strip().lstrip("# ")
    every = [*model.claims, *(b.fragment for b in model.beats.values()), *(s.full for s in model.scenes.values())]
    named = [f for f in every if ref in f.text or (len(name) >= 2 and name != ref and name in f.text)]
    return named or every


def board(model: Model) -> list[Obligation]:
    out: list[Obligation] = []
    out.append(code("board_coverage", "index", "board", None if model.cuts else "04_board/index.csv is missing or has no cuts"))
    ids = [c.id for c in model.cuts]
    for cut in model.cuts:
        missing = [r for r in cut.assets if r not in model.assets]
        out.append(code("refs_resolve", cut.id, "assets",
                        f"unreadable asset reference {cut.bad_refs}" if cut.bad_refs else
                        f"no bible document for {missing}" if missing else
                        "duplicate cut id" if ids.count(cut.id) > 1 else None, *cut.assets, *cut.bad_refs))
        out.append(code("board_coverage", cut.id, "board",
                        None if cut.scene in model.scenes else f"cut belongs to no script scene ({cut.scene})",
                        cut.dossier.text))
    spoken: dict[str, str] = {}
    shown: dict[str, list[str]] = {}
    for cut in model.cuts:
        try:
            value = json.loads(cut.row.get("dialogue_text") or "{}")
        except ValueError:
            value = {}
        for did in re.findall(r"\bD\d{3,}\b", cut.row.get("dialogue") or ""):
            shown.setdefault(did, []).append(str(value.get(did, "")) if isinstance(value, dict) else "")
    for sid, scene in model.scenes.items():
        spoken.update(scene.dialogue)
        out.append(code("board_coverage", sid, "board",
                        None if any(c.scene == sid for c in model.cuts) else "scene has no cut", scene.full.text))
    for did in sorted(set(spoken) | set(shown)):
        if did not in spoken:
            problem = "board line that the script does not have"
        elif did not in shown:
            problem = "script line is not allocated to any cut"
        elif any(" ".join(t.split()) != " ".join(spoken[did].split()) for t in shown[did]):
            problem = "board dialogue_text differs from the script"
        else:
            problem = None
        out.append(code("board_coverage", did, "board", problem, spoken.get(did, ""), *shown.get(did, [])))

    used = {r for c in model.cuts for r in (*c.assets, *c.voices)}
    if model.cuts:
        out.append(code("asset_used", "bible", "assets", None if model.assets else "the project has no asset bible"))
    for ref in model.assets:
        out.append(judged("entity_facts", ref, "assets", [model.assets[ref]], mentions(model, ref)))
        declared = bool(re.search(r"unused\s*\(\s*[^)\s][^)]*\)", model.assets[ref].text))
        out.append(code("asset_used", ref, "assets",
                        None if ref in used or declared or not model.cuts else "asset is defined but no cut references it",
                        model.assets[ref].text))
    story_text = [*model.claims, *(b.fragment for b in model.beats.values()), *(s.full for s in model.scenes.values())]
    for ref, asset in model.assets.items():
        if ref not in used and re.search(r"unused\s*\(", asset.text):
            out.append(judged("unused_justified", ref, "assets", [asset], story_text))
    for doc in model.documents:
        layer = "assets" if doc.file.startswith("02_bible/") else "board"
        out.append(judged("doc_consistent", doc.file, layer, [doc], story_text))
    for sid, scene in model.scenes.items():
        cuts = [c for c in model.cuts if c.scene == sid]
        if not cuts:
            continue
        for atom in scene.atoms:
            out.append(judged("action_in_board", atom.id, "board", [atom], [c.dossier for c in cuts]))
        for ref in model.assets:
            if ref.startswith("CHR-"):
                mine = [c.dossier for c in cuts if ref in c.assets or ref in c.voices]
                if mine:
                    out.append(judged("persona", f"{ref}@{sid}", "board", [model.assets[ref]], [scene.full, *mine]))
        for before, after in zip(cuts, cuts[1:]):
            out.append(judged("continuity", f"{before.id}>{after.id}", "board", [before.dossier], [after.dossier]))
    for cut in model.cuts:
        scene = model.scenes.get(cut.scene)
        if scene:
            own = [model.beats[b].fragment for b in cut.beats if b in model.beats]
            out.append(judged("cut_grounded", cut.id, "board", [cut.dossier], [scene.full, *own]))
            if own:
                out.append(judged("emotion_fit", cut.id, "board", own, [cut.dossier], required=False))
        if model.assets:
            out.append(judged("cut_refs_complete", cut.id, "board", [cut.dossier], list(model.assets.values())))
        docs = [model.assets[r] for r in cut.assets if r in model.assets]
        if docs:
            out.append(judged("cut_assets", cut.id, "board", [cut.dossier], docs))
    return out


def image_problem(path: Path, aspect: str, min_side: int = MIN_PANEL_SIDE) -> str | None:
    try:
        from PIL import Image

        with Image.open(path) as image:
            if image.format != "PNG":
                return "not a PNG"
            image.load()
            width, height = image.size
    except Exception as error:  # any unreadable image is a failed check
        return f"unreadable image: {type(error).__name__}"
    if min(width, height) < min_side:
        return f"panel is too small ({width}x{height})"
    value = (aspect or "").strip()
    if not value or value.lower().startswith("none"):
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*[:x_×/]\s*(\d+(?:\.\d+)?)", value)
    if not match or not float(match.group(1)) or not float(match.group(2)):
        return f"board aspect {value!r} cannot be read"
    wanted = float(match.group(1)) / float(match.group(2))
    if abs(width / height - wanted) / wanted > 0.05:
        return f"aspect {width}x{height} does not match board aspect {value}"
    return None


def readable(path: Path) -> bool:
    return image_problem(path, "", 1) is None


def images(model: Model) -> list[Obligation]:
    out: list[Obligation] = []
    root = model.root
    cells = src.sheet_cells(root)
    seen: dict[str, str] = {}
    good: dict[str, list[tuple[str, str]]] = {}          # asset -> [(sheet image, sha)]
    used = {r for c in model.cuts for r in c.assets}
    for ref, doc in model.assets.items():
        found = model.ref_images.get(ref) or []
        if ref.startswith("CHR-") and ref in used:
            out.append(code("ref_file", ref, "refs", None if found else "character has no character sheet image", doc.text))
        for path in found:
            sha, name = src.sha256_file(path), src.rel(root, path)
            problem = image_problem(path, "")
            out.append(code("ref_file", f"{ref}/{name}", "refs", problem, sha))
            if readable(path):
                good.setdefault(ref, []).append((name, sha))
                out.append(judged("ref_matches", f"{ref}/{name}", "refs", [doc], [], image=name, image_sha=sha))
    for path in model.loose_refs:
        sha, name = src.sha256_file(path), src.rel(root, path)
        out.append(code("ref_file", f"unassigned/{name}", "refs", image_problem(path, ""), sha))
        if readable(path) and model.assets:
            out.append(judged("ref_matches", f"unassigned/{name}", "refs", list(model.assets.values()), [],
                              image=name, image_sha=sha))
    rows = {p: c.row for c in model.cuts for p in c.panels}
    for cut in model.cuts:
        if not cut.panels:
            out.append(code("panel_file", cut.id, "images", "cut has no panel"))
        for panel in cut.panels:
            path, problem = src.panel_file(root, panel, cells)
            sha = src.sha256_file(path) if path else ""
            if path:
                aspect = (cut.row.get("aspect") or "").strip() or model.delivery_aspect
                problem = image_problem(path, aspect)
                if not problem and seen.get(sha, cut.id) != cut.id:
                    problem = f"same image bytes as a panel of {seen[sha]}"
                seen.setdefault(sha, cut.id)
            out.append(code("panel_file", panel, "images", problem, sha, cut.row.get("aspect") or model.delivery_aspect))

            listed = [c for _, c in cells if c.get("panel") == panel]
            out.append(code("sheet_coverage", panel, "sheets",
                            "panel is on no storyboard sheet" if not listed else
                            "panel appears more than once on the sheets" if len(listed) > 1 else
                            "sheet records no image hash (assembled before DES-96); reassemble" if not listed[0].get("sha256") else
                            "sheet was assembled from a different image; reassemble" if listed[0]["sha256"] != sha else None,
                            sha, *(str(c.get("sha256")) for c in listed)))
            if len(listed) == 1 and listed[0].get("row_sha256") != src.sheet_row_hash(rows[panel]):
                out[-1] = code("sheet_coverage", panel, "sheets",
                               out[-1].problem or "board row changed after the sheet was assembled; reassemble",
                               sha, str(listed[0].get("row_sha256")), src.sheet_row_hash(rows[panel]))
            if not path or not readable(path):
                continue                          # nothing to look at; panel_file holds it open
            docs = {p: [model.assets[r] for r in cut.assets if r in model.assets and r.startswith(p)]
                    for p in ("CHR", "WRD", "LOC", "ENV", "PRP", "SET")}
            dims = [("panel_identity", docs["CHR"], True), ("panel_wardrobe", docs["WRD"], True),
                    ("panel_location", docs["LOC"] + docs["ENV"] + docs["SET"], True), ("panel_props", docs["PRP"], True),
                    ("panel_action", [cut.dossier], True), ("panel_framing", [cut.dossier], True)]
            for kind, evidence, required in dims:
                if evidence:
                    extra = [] if evidence == [cut.dossier] else evidence
                    sheets = [pair for r in cut.assets if any(model.assets.get(r) == f for f in evidence)
                              for pair in good.get(r, [])]
                    out.append(judged(kind, panel, "images", [cut.dossier], extra, required=required,
                                      image=src.rel(root, path), image_sha=sha,
                                      refs=tuple(n for n, _ in sheets), ref_shas=tuple(s for _, s in sheets)))
    boarded = {p for c in model.cuts for p in c.panels}
    for _, cell in cells:
        panel = str(cell.get("panel"))
        if panel not in boarded:
            out.append(code("sheet_coverage", panel, "sheets", "sheet shows a panel the board no longer has",
                            str(cell.get("sha256"))))
    current: dict[str, list[tuple[str, str, str]]] = {}   # scene -> [(panel, image, sha)] in board order
    dossiers = {p: c.dossier for c in model.cuts for p in c.panels}
    for cut in model.cuts:
        for panel in cut.panels:
            path, _ = src.panel_file(root, panel, cells)
            if path and readable(path):
                current.setdefault(cut.scene, []).append((panel, src.rel(root, path), src.sha256_file(path)))
    for chain in current.values():
        for (before, old, old_sha), (after, new, new_sha) in zip(chain, chain[1:]):
            out.append(judged("panel_continuity", f"{before}>{after}", "images", [dossiers[before]], [dossiers[after]],
                              image=new, image_sha=new_sha, refs=(old,), ref_shas=(old_sha,)))
    order = [entry for chain in current.values() for entry in chain]
    before_of = {b[0]: a for chain in current.values() for a, b in zip(chain, chain[1:])}
    assets_of = {p: c.assets for c in model.cuts for p in c.panels}
    for panel, image, sha in order:
        previous = before_of.get(panel)
        compare = [(previous[1], previous[2])] if previous else []
        compare += [pair for r in assets_of[panel] for pair in good.get(r, [])]
        out.append(judged("panel_defects", panel, "images", [dossiers[panel]], [], image=image, image_sha=sha,
                          refs=tuple(n for n, _ in compare), ref_shas=tuple(s for _, s in compare)))
    shown = [str(c.get("panel")) for _, c in cells]
    wanted = [p for c in model.cuts for p in c.panels]
    if shown and sorted(shown) == sorted(wanted):
        out.append(code("sheet_coverage", "order", "sheets",
                        None if shown == wanted else "sheet order differs from the board; reassemble", *wanted, *shown))
    for name in sorted({name for name, _ in cells}):
        target = root / "05_sheet" / f"{name}.png"
        sha = src.sha256_file(target) if target.is_file() else ""
        problem = image_problem(target, "", 1) if sha else "sheet image is missing"
        recorded = src.sheet_hash(root, name)
        if not problem and recorded != sha:
            problem = "sheet image is not the one that was assembled; reassemble" if recorded else \
                "sheet records no image hash (assembled before DES-96); reassemble"
        out.append(code("sheet_coverage", name, "sheets", problem, sha))
    for prompt in model.prompts:
        out.append(judged("prompt_matches", prompt.file, "prompts", [prompt], [c.dossier for c in model.cuts]))
    return out


def frame_driven(model: Model) -> list[Obligation]:
    """DES-100 lightweight consistency scope: story + refs_resolve + dialogue immutability + P2 ref sheets.

    Defers detailed board prose (`action_in_board`), storyboard panels (`panel_framing`),
    sheets (`sheet_coverage`), and pre-locked prompts (`prompt_matches`) to production.
    """
    out = story(model)
    root = model.root
    out.append(code("board_coverage", "index", "board", None if model.cuts else "04_board/index.csv is missing or has no cuts"))
    ids = [c.id for c in model.cuts]
    for cut in model.cuts:
        missing = [r for r in cut.assets if r not in model.assets]
        out.append(code("refs_resolve", cut.id, "assets",
                        f"unreadable asset reference {cut.bad_refs}" if cut.bad_refs else
                        f"no bible document for {missing}" if missing else
                        "duplicate cut id" if ids.count(cut.id) > 1 else None, *cut.assets, *cut.bad_refs))
        out.append(code("board_coverage", cut.id, "board",
                        None if cut.scene in model.scenes else f"cut belongs to no script scene ({cut.scene})",
                        cut.dossier.text))
    spoken: dict[str, str] = {}
    shown: dict[str, list[str]] = {}
    for cut in model.cuts:
        try:
            value = json.loads(cut.row.get("dialogue_text") or "{}")
        except ValueError:
            value = {}
        raw_d = cut.row.get("dialogue") or ""
        d_ids = re.findall(r"\bD\d{3,}\b", raw_d)
        if not d_ids and isinstance(value, dict):
            d_ids = [k for k in value if re.fullmatch(r"D\d{3,}", str(k))]
        for did in d_ids:
            shown.setdefault(did, []).append(str(value.get(did, "")) if isinstance(value, dict) else "")
    for sid, scene in model.scenes.items():
        spoken.update(scene.dialogue)
        out.append(code("board_coverage", sid, "board",
                        None if any(c.scene == sid for c in model.cuts) else "scene has no cut", scene.full.text))
    for did in sorted(set(spoken) | set(shown)):
        if did not in spoken:
            problem = "board line that the script does not have"
        elif did not in shown:
            problem = "script line is not allocated to any cut"
        elif any(" ".join(t.split()) != " ".join(spoken[did].split()) for t in shown[did]):
            problem = "board dialogue_text differs from the script"
        else:
            problem = None
        out.append(code("board_coverage", did, "board", problem, spoken.get(did, ""), *shown.get(did, [])))
    if model.cuts:
        out.append(code("asset_used", "bible", "assets", None if model.assets else "the project has no asset bible"))

    used = {r for c in model.cuts for r in c.assets}
    for ref, doc in model.assets.items():
        found = model.ref_images.get(ref) or []
        if ref.startswith("CHR-") and ref in used:
            out.append(code("ref_file", ref, "refs", None if found else "character has no character sheet image", doc.text))
        for path in found:
            sha, name = src.sha256_file(path), src.rel(root, path)
            out.append(code("ref_file", f"{ref}/{name}", "refs", image_problem(path, ""), sha))
            if readable(path):
                out.append(judged("ref_matches", f"{ref}/{name}", "refs", [doc], [], image=name, image_sha=sha))
    for path in model.loose_refs:
        sha, name = src.sha256_file(path), src.rel(root, path)
        out.append(code("ref_file", f"unassigned/{name}", "refs", image_problem(path, ""), sha))
        if readable(path) and model.assets:
            out.append(judged("ref_matches", f"unassigned/{name}", "refs", list(model.assets.values()), [],
                              image=name, image_sha=sha))
    return out


def derive(model: Model, scope: str = "images") -> list[Obligation]:
    if scope not in SCOPES:
        raise ValueError(f"unknown scope: {scope}")
    if scope == "frame_driven":
        return frame_driven(model)
    out = story(model)
    if scope != "story":
        out += board(model)
    if scope == "images":
        out += images(model)
    return out
