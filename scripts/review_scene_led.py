"""Scene-led review structure: long original-audio scenes carry the story, narration bridges them.

`prepare(spec)` rewrites the narration beats of a phrase-render spec in place, before rendering:
short phrases are merged, and a narration picture that already appeared (in a scene block or earlier narration,
even from another trailer) is swapped for an unused shot. A shot written "!SRC@t" is one the narration depends on:
it is kept, and it wins when phrases are merged.

Spec keys used: "sources", "shots_map" (shot boundaries, also the substitution pool), "beats",
"same_scene": [source, ...] sources that are one continuous scene (compared by timecode only, since their
pictures all look alike), "exclude": {source: [[lo, hi], ...]} shot start times never substituted in
(logos, title cards, crew footage).
"""
from __future__ import annotations

import subprocess

import numpy as np

SAME_HASH_BITS = 42  # of 256
SAME_SCENE_GAP_S = 1.5


def merge_phrases(phrases: list[str], shots: list[str | None]) -> tuple[list[str], list[str | None]]:
    out: list[str] = []
    picks: list[str | None] = []
    for phrase, shot in zip(phrases, shots):
        length = len(phrase.replace("*", ""))
        previous = len(out[-1].replace("*", "")) if out else 0
        if out and previous + length <= 27 and (previous < 17 or length < 12):
            out[-1] += " " + phrase
            picks[-1] = shot if (shot or "").startswith("!") else (picks[-1] or shot)
        else:
            out.append(phrase)
            picks.append(shot)
    return out, picks


def _frame_hash(path: str, t: float):
    """Difference hash of the picture's middle band (letterbox and burned-in subtitles cropped away)."""
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf",
                          "crop=iw:ih*0.6:0:ih*0.16,scale=17:16,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.uint8)
    if a.size < 272 or a.mean() < 14 or a.std() < 9:  # black or flat frame
        return None
    a = a[:272].reshape(16, 17)
    return (a[:, 1:] > a[:, :-1]).ravel()


def _same(x, y) -> bool:
    return any(p is not None and q is not None and int((p != q).sum()) <= SAME_HASH_BITS for p in x for q in y)


def prepare(spec: dict) -> dict:
    src, shot_map = spec["sources"], spec["shots_map"]
    one_scene = set(spec.get("same_scene", []))
    exclude = spec.get("exclude", {})
    pool = [(source, round(a + 0.08, 2)) for source, shots in shot_map.items() for a, b in shots
            if b - a >= 1.2 and not any(lo < a < hi for lo, hi in exclude.get(source, []))]
    blocks = []
    for beat in spec["beats"]:
        if "dx" in beat:
            source, rng = beat["dx"].split("@")
            blocks.append((source, *(float(x) for x in rng.split("-"))))

    cache: dict = {}

    def key(source, start, length=1.6):
        end = start + length
        for a, b in shot_map.get(source, []):
            if a - 0.05 <= start < b:
                start, end = max(a + 0.04, min(start, b - length)), b
                break
        k = (source, round(start, 2))
        if k not in cache:
            cache[k] = [_frame_hash(src[source], start + f * min(length, end - start)) for f in (0.2, 0.6)]
        return cache[k]

    used, placed = [], []

    def taken(source, at, k) -> bool:
        if any(source == s and a - 0.3 <= at < b for s, a, b in blocks):
            return True
        if source in one_scene:
            return any(s == source and abs(at - t) < SAME_SCENE_GAP_S for s, t in placed)
        return any(_same(k, u) for u in used)

    substituted = missing = 0
    for beat in spec["beats"]:
        if "dx" in beat:
            source, rng = beat["dx"].split("@")
            a, b = (float(x) for x in rng.split("-"))
            used.append(key(source, a, b - a))
            used += [key(source, x + 0.08) for x, _ in shot_map.get(source, []) if a <= x < b]
            continue
        if not beat["shots"]:  # timeline card
            continue
        phrases = [p.strip() for p in beat["vo"].split("/")]
        shots = beat["shots"][:len(phrases)] + [None] * (len(phrases) - len(beat["shots"]))
        phrases, shots = merge_phrases(phrases, shots)
        beat["vo"] = " / ".join(phrases)
        previous = next((x for x in shots if x), "{}@{}".format(*pool[0])).lstrip("!")
        picks = []
        for shot in shots:
            forced = bool(shot) and shot.startswith("!")
            wanted = shot.lstrip("!") if shot else None
            previous = wanted or previous
            source, at = previous.split("@")
            at = float(at) + (0 if wanted else 2)
            k = key(source, at)
            if not (wanted and (forced or (any(p is not None for p in k) and not taken(source, at, k)))):
                substituted += 1
                for other, other_at in sorted(pool, key=lambda c: (c[0] != source, abs(c[1] - at))):
                    other_k = key(other, other_at)
                    if any(p is not None for p in other_k) and not taken(other, other_at, other_k):
                        source, at, k = other, other_at, other_k
                        break
                else:
                    missing += 1
            placed.append((source, at))
            if source not in one_scene:
                used.append(k)
            picks.append(f"{source}@{at}")
        beat["shots"] = picks
    return {"substituted": substituted, "missing": missing}
