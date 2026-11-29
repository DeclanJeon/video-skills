#!/usr/bin/env python3
"""paginator.py 회귀 테스트. python3 test_paginator.py"""
import sys
import paginator as P


def mk(pairs):
    return [{"text": t, "start": s, "end": e} for t, s, e in pairs]


CASES = []


def case(name):
    def deco(fn):
        CASES.append((name, fn))
        return fn
    return deco


@case("한국 실측 리듬: 0.5s 단위 1어절 페이지 유지")
def _():
    words = mk([
        ("얼마나 많이", 0.0, 0.5),
        ("김희진 신경과 교수", 0.5, 1.0),
        ("적어도", 1.0, 1.5),
    ])
    pages, v = P.paginate(words, lang="ko")
    assert len(pages) == 3, f"3페이지 기대, {len(pages)}"
    assert all(abs(p.duration_ms - 500) < 1 for p in pages), "모두 500ms여야"
    assert not [x for x in v if "고아" in x], f"리듬 페이지를 고아로 오판: {v}"
    return "3 pages, 500ms 각각, 고아 오판 없음"


@case("플래시 병합: 150ms x3 → 1페이지")
def _():
    words = mk([("Yes.", 3.0, 3.15), ("No.", 3.15, 3.30), ("Maybe.", 3.30, 3.45)])
    pages, v = P.paginate(words, lang="en")
    assert len(pages) == 1, f"병합 기대, {len(pages)}페이지"
    assert "Yes." in pages[0].text and "Maybe." in pages[0].text
    return f"1 page: {pages[0].text}"


@case("영문 약어: Dr. Chen 유지")
def _():
    words = mk([("Dr.", 0, 0.2), ("Chen", 0.2, 0.5), ("left", 0.5, 0.7), ("the", 0.7, 0.85)])
    pages, _ = P.paginate(words, lang="en")
    assert "Dr. Chen" in pages[0].text, f"약어에서 잘못 끊김: {pages[0].text}"
    return f"page0 = {pages[0].text}"


@case("양가 약어: U.S. 뒤 대문자면 끊음")
def _():
    words = mk([
        ("left", 0, 0.2), ("the", 0.2, 0.4), ("U.S.", 0.4, 0.7),
        ("Then", 1.2, 1.4), ("it", 1.4, 1.6),
    ])
    pages, _ = P.paginate(words, lang="en")
    joined = [p.text for p in pages]
    assert "U.S." in joined[0], f"U.S.가 첫 페이지에 없음: {joined}"
    assert any(t.startswith("Then") for t in joined), f"Then이 새 페이지 아님: {joined}"
    return f"분절 = {joined}"


@case("무음 분절: 400ms 이상 갭")
def _():
    words = mk([("하나", 0.0, 0.4), ("둘", 0.9, 1.3)])
    pages, _ = P.paginate(words, lang="ko")
    assert len(pages) == 2, f"무음에서 안 끊김: {len(pages)}"
    return "무음 400ms+ 에서 분절"


@case("글자수 상한: ko 18 초과 안 함")
def _():
    words = mk([("가" * 12, 0.0, 0.5), ("나" * 12, 0.5, 1.0)])
    pages, _ = P.paginate(words, lang="ko")
    assert all(p.char_count <= P.CFG["max_chars_hard"]["ko"] for p in pages or len(pages) == 1
               for p in pages), f"글자 초과: {[p.char_count for p in pages]}"
    return f"글자수 {[p.char_count for p in pages]}"


@case("빈 입력")
def _():
    pages, v = P.paginate([], lang="ko")
    assert pages == [] and v == []
    return "빈 결과"


@case("정렬 안 된 입력")
def _():
    words = mk([("둘", 0.5, 1.0), ("하나", 0.0, 0.5)])
    pages, _ = P.paginate(words, lang="ko")
    assert pages[0].text == "하나", f"정렬 안 됨: {pages[0].text}"
    return "정렬됨"


@case("공백만 있는 항목 제거")
def _():
    words = mk([("하나", 0.0, 0.5), ("   ", 0.5, 0.6), ("둘", 0.6, 1.0)])
    pages, _ = P.paginate(words, lang="ko")
    assert all(w.text.strip() for p in pages for w in p.words), "공백 단어 잔존"
    return "공백 제거됨"


@case("duration 음수/0 아님")
def _():
    words = mk([("하나", 0.0, 0.5), ("둘", 0.5, 0.5)])
    pages, _ = P.paginate(words, lang="ko")
    assert all(p.duration_ms >= 0 for p in pages), "음수 duration"
    return "duration >= 0"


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
