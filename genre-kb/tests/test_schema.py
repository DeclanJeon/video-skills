import pytest
from ann_schema import SchemaError, parse_line, parse_text, from_v2


def test_valid_line_and_flags():
    s = parse_line("05 W e L c 2 n c MF")
    assert (s.num, s.size, s.light, s.faces, s.flags) == (5, "W", "L", 2, "MF")


@pytest.mark.parametrize("bad", [
    "01 W e L c 2 n",            # 필드 부족
    "01 Z e L c 2 n c",          # 크기 코드 오류
    "01 W e L c 9 n c",          # 얼굴 수 범위
    "01 W e L c 2 n c X",        # 플래그 오류
    "xx W e L c 2 n c",          # 번호 오류
    "01 W e Q c 2 n c",          # 조도 오류
])
def test_invalid_lines_raise(bad):
    with pytest.raises(SchemaError):
        parse_line(bad)


def test_parse_text_ignores_fences_and_checks_numbering():
    txt = "```\n01 C e L w 1 n 0\n02 W e H n 2 x c M\n```"
    shots = parse_text(txt, expected=2)
    assert [s.num for s in shots] == [1, 2]
    with pytest.raises(SchemaError):
        parse_text(txt, expected=3)             # 개수 불일치
    with pytest.raises(SchemaError):
        parse_text("01 C e L w 1 n 0\n01 C e L w 1 n 0")   # 번호 중복


def test_from_v2_drops_motion():
    s = from_v2("05 W e p L c 2 n c M")         # v2: motion=p
    assert s.light == "L" and s.flags == "M" and s.faces == 2
