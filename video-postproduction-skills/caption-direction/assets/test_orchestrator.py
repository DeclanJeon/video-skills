#!/usr/bin/env python3
"""orchestrator.py 회귀 테스트. python3 test_orchestrator.py"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orchestrator as O  # noqa: E402

CASES = []


def case(name):
    def deco(fn):
        CASES.append((name, fn))
        return fn
    return deco


def mkw(pairs):
    return [{"text": t, "start": s, "end": e} for t, s, e in pairs]


def fast_short():
    """0.45s 균일, 구두점 없음, 갭 0."""
    out, t = [], 0.0
    for w in "이 게임은 공식이 아닙니다 2004년 포켓몬을 AI가 3D로 갈아엎었습니다".split():
        out.append((w, round(t, 2), round(t + 0.45, 2)))
        t += 0.45
    return mkw(out)


def calm_explain():
    """완성 문장 + 0.9s 갭 + 짧은 어절."""
    out, t = [], 0.0
    for sent in ["잠들기 직전에 몸이 움찔하는 이유가 있습니다.",
                 "이것을 수면 시작 반사라고 부릅니다.",
                 "뇌가 근육을 잠깐 놓치기 때문입니다."]:
        for w in sent.split():
            out.append((w, round(t, 2), round(t + 0.28, 2)))
            t += 0.28
        t += 0.9
    return mkw(out)


@case("빠른 쇼츠 → fast + dynamic")
def _():
    w = fast_short()
    pl = O.plan(w, None)
    assert pl["decision"]["pace"] == "fast", pl["decision"]["pace"]
    assert pl["decision"]["style"] in ("dynamic", "dynamic_strong"), pl["decision"]["style"]
    return f"{pl['decision']['pace']}/{pl['decision']['style']}"


@case("calm 해설 → calm + wipe (cps만 보면 오판하는 케이스)")
def _():
    w = calm_explain()
    pl = O.plan(w, None)
    assert pl["decision"]["pace"] == "calm", pl["decision"]["pace"]
    assert pl["decision"]["style"] == "wipe", \
        f"wipe 기대, {pl['decision']['style']} (cps 오판 회귀)"
    return "calm/wipe"


@case("음성 없음 → marker (읽기 속도 우선)")
def _():
    pl = O.plan(calm_explain(), None, voiceover=False)
    assert pl["decision"]["style"] == "marker", pl["decision"]["style"]


@case("구두점 없으면 경고")
def _():
    pl = O.plan(fast_short(), None)
    assert any("문장부호" in x for x in pl["warnings"]), pl["warnings"]


@case("임팩트형만 GmarketSans")
def _():
    pl = O.plan(fast_short(), None)
    if pl["decision"]["style"] == "dynamic_strong":
        assert pl["decision"]["font"] == "gmarketsans"
    pl2 = O.plan(calm_explain(), None)
    assert pl2["decision"]["font"] == "pretendard", pl2["decision"]["font"]


@case("marker는 밴드를 위로 (블록이 아래로 커짐)")
def _():
    b_marker, _ = O.decide_band("marker")
    b_other, _ = O.decide_band("dynamic")
    assert b_marker < b_other, (b_marker, b_other)


@case("승인 없이는 렌더 거부")
def _():
    pl = O.plan(calm_explain(), None)
    try:
        O.render(calm_explain(), pl, "/tmp/_orch_should_fail.ass")
    except PermissionError:
        return "PermissionError 확인"
    raise AssertionError("승인 없이 렌더됨")


@case("가로 영상 + shorts → 경고")
def _():
    v = {"width": 1920, "height": 1080, "orientation": "horizontal",
         "duration_s": 30, "fps": 30, "has_audio": True}
    pl = O.plan(calm_explain(), v)
    assert any("가로 영상" in x for x in pl["warnings"]), pl["warnings"]


@case("전사 없이 영상만 → 기본값 + 경고")
def _():
    v = {"width": 1080, "height": 1920, "orientation": "vertical",
         "duration_s": 20, "fps": 30, "has_audio": False}
    pl = O.plan(None, v)
    assert pl["decision"]["pace"] and pl["decision"]["style"]
    assert any("전사 없음" in x for x in pl["warnings"])


def main():
    fails = 0
    for name, fn in CASES:
        try:
            detail = fn()
            print(f"  PASS  {name}: {detail}")
        except AssertionError as e:
            fails += 1
            print(f"  FAIL  {name}: {e}")
        except Exception as e:
            fails += 1
            print(f"  ERROR {name}: {type(e).__name__}: {e}")
    print()
    print(f"{len(CASES) - fails}/{len(CASES)} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
