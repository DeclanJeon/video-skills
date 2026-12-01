"""판독 스키마 v3 (샷당 1줄): num size angle light temp faces expr text [flags]

카메라 움직임은 v3에서 뺐다(신뢰도 미달, genre-kb/reliability.json).
v2 줄(motion 포함, 9필드+)은 from_v2()로 변환한다.
"""
from __future__ import annotations
from dataclasses import dataclass

SIZE = set("ECMSWXIOP")
ANGLE = set("ehold")
LIGHT = set("HLM")
TEMP = set("wcn")
EXPR = set("nscaktfx")
TEXT = set("ctub0")
FLAGS = set("FMO")  # F 거짓분할, M 놓친컷 의심, O 아웃트로/군더더기


class SchemaError(ValueError):
    pass


@dataclass(frozen=True)
class Shot:
    num: int
    size: str
    angle: str
    light: str
    temp: str
    faces: int
    expr: str
    text: str
    flags: str = ""


def parse_line(line: str) -> Shot:
    p = line.split()
    if len(p) < 8:
        raise SchemaError(f"필드 부족({len(p)}<8): {line!r}")
    try:
        num = int(p[0])
        faces = int(p[5])
    except ValueError as e:
        raise SchemaError(f"숫자 필드 오류: {line!r}") from e
    size, angle, light, temp, expr, text = p[1], p[2], p[3], p[4], p[6], p[7]
    flags = "".join(p[8:])
    checks = [(size, SIZE, "size"), (angle, ANGLE, "angle"), (light, LIGHT, "light"),
              (temp, TEMP, "temp"), (expr, EXPR, "expr"), (text, TEXT, "text")]
    for val, allowed, name in checks:
        if len(val) != 1 or val not in allowed:
            raise SchemaError(f"{name} 값 오류 {val!r}: {line!r}")
    if not 0 <= faces <= 3:
        raise SchemaError(f"faces 범위 오류: {line!r}")
    bad = set(flags) - FLAGS
    if bad:
        raise SchemaError(f"플래그 오류 {sorted(bad)}: {line!r}")
    return Shot(num, size, angle, light, temp, faces, expr, text, flags)


def parse_text(text: str, expected: int | None = None) -> list[Shot]:
    """모델 출력 전체를 파싱. 코드펜스·빈 줄·주석(#)은 무시한다."""
    shots = []
    for raw in text.splitlines():
        s = raw.strip().strip("`")
        if not s or s.startswith("#") or s.lower() in ("text", "txt"):
            continue
        shots.append(parse_line(s))
    nums = [s.num for s in shots]
    if len(set(nums)) != len(nums):
        raise SchemaError("샷 번호 중복")
    if expected is not None and nums != list(range(1, expected + 1)):
        raise SchemaError(f"샷 번호가 1..{expected}와 다름: {nums}")
    return shots


def from_v2(line: str) -> Shot:
    """v2(num size angle motion light temp faces expr text [flags]) → v3"""
    p = line.split()
    if len(p) < 9:
        raise SchemaError(f"v2 필드 부족: {line!r}")
    return parse_line(" ".join([p[0], p[1], p[2]] + p[4:]))


META_ORIGIN = {"ai", "human", "unsure"}
META_FIT = {"yes", "partial", "no"}


def parse_result(text: str, expected: int | None = None, need_meta: bool = False) -> tuple[dict | None, list[Shot]]:
    """판독 결과 = (선택) `#META ai|human|unsure yes|partial|no [메모]` 한 줄 + 샷 줄들.

    P-12: AI 여부와 장르(배경) 적합은 시트를 본 뒤에만 확정한다. 첫 구간 시트(w0)는 META가 필수다.
    """
    meta = None
    for raw in text.splitlines():
        s = raw.strip().strip("`")
        if s.upper().startswith("#META"):
            p = s.split(maxsplit=3)
            # 값이 분명한 유일한 편차: `origin=ai fit=partial` 처럼 키=값으로 쓴 경우
            for i, key in ((1, "origin="), (2, "fit=")):
                if len(p) > i and p[i].lower().startswith(key):
                    p[i] = p[i][len(key):]
            if len(p) < 3 or p[1].lower() not in META_ORIGIN or p[2].lower() not in META_FIT:
                raise SchemaError(f"META 형식 오류(ai|human|unsure yes|partial|no): {s!r}")
            meta = {"origin": p[1].lower(), "fit": p[2].lower(), "note": p[3] if len(p) > 3 else ""}
    if need_meta and meta is None:
        raise SchemaError("META 줄 누락(첫 구간 시트는 필수)")
    return meta, parse_text(text, expected)
