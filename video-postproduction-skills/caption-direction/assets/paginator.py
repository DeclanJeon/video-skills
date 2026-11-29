#!/usr/bin/env python3
"""
숏폼 자막 페이지네이션 — 참조 구현

상수: references/상수표.md §3
규칙: references/분절알고리즘.md

입력: word 목록 [{text, start, end}, ...]  (초 단위)
출력: page 목록 + QC 위반 목록

사용:
    from paginator import paginate, validate
    pages, violations = paginate(words, lang="ko", mode="social")
"""
import re
import unicodedata
from dataclasses import dataclass, field

# ── 상수 (상수표.md §3) ──────────────────────────────────────────
CFG = {
    "max_words_per_page": 5,
    "max_lines":      {"ko": 3, "en": 2},
    "max_chars":      {"ko": 18, "en": 42},
    "max_chars_hard": {"ko": 22, "en": 56},
    "max_duration_ms": 1200,
    "target_duration_ms": {"ko": 600, "en": None},  # 한국 실측만 0.5s 교체 확인
    "min_duration_ms": 300,
    "silence_gap_ms": 400,
    "min_words_per_page": 2,
    "cps": {
        "ko": {"social": (20, 28), "static": (10, 14)},
        "en": {"social": (15, 17), "static": (15, 20)},
    },
}

# 문장 종결로 오인하면 안 되는 영문 약어 (소문자, 끝점 제거한 정규형)
ABBREV = {
    "dr", "mr", "mrs", "ms", "prof", "st", "jr", "sr", "vs", "etc",
    "inc", "ltd", "co", "eg", "ie", "am", "pm", "us", "uk",
    "no", "fig", "jan", "feb", "mar", "apr", "jun", "jul", "aug",
    "sep", "sept", "oct", "nov", "dec",
}
# 양가 판정 대상 (다음 단어를 봐야 함)
AMBIGUOUS = {"etc", "us", "inc", "no"}

# 한글 비종결 어미 (이걸로 끝나면 문장 끝 아님)
KO_NONTERMINAL = (
    "는데", "지만", "면서", "으며", "하며", "이고", "하고", "해서", "에서",
    "으로", "로서", "로써", "라면", "라도", "지만", "거나", "든지", "면서",
    "고", "서", "며", "면", "야", "죠", "까", "네", "게", "든", "지",
)

TERMINAL_PUNCT = ".!?…"


@dataclass
class Word:
    text: str
    start: float
    end: float


@dataclass
class Page:
    words: list = field(default_factory=list)
    hard_break: bool = False   # 진짜 경계(B1/B2)에서 끊겼는가

    @property
    def start(self):
        return self.words[0].start if self.words else 0.0

    @property
    def end(self):
        return self.words[-1].end if self.words else 0.0

    @property
    def duration_ms(self):
        return (self.end - self.start) * 1000

    @property
    def text(self):
        return " ".join(w.text.strip() for w in self.words)

    @property
    def char_count(self):
        return sum(len(w.text.strip()) for w in self.words)

    @property
    def cps(self):
        d = self.end - self.start
        return self.char_count / d if d > 0 else 0


# ── 판정 헬퍼 ────────────────────────────────────────────────────

def _strip_punct(w):
    """약어 정규화: 점·기호 제거 후 소문자. 'U.S.' -> 'us', 'e.g.' -> 'eg'."""
    return re.sub(r"[^\w가-힣ㄱ-ㅎㅏ-ㅣ]", "", w).lower()


def ends_sentence(word_text, next_text=None):
    """B1: 문장 종결 구두점인가. 약어 오탐 방지 포함."""
    t = word_text.rstrip()
    if not t or t[-1] not in TERMINAL_PUNCT:
        return False

    base = _strip_punct(t)
    if base in ABBREV:
        # 양가: 다음 단어로 판단 — 대문자/새 문장 신호면 끊음
        if base in AMBIGUOUS and next_text:
            nxt = next_text.strip()
            if nxt and (nxt[0].isupper() or nxt[0].isdigit()):
                return True
        return False

    # 숫자 소수점 ($1.5, 3.14)
    if re.search(r"\d\.\d", t):
        return False

    # 이니셜 연쇄 (J.)
    if re.fullmatch(r"[A-Za-z]\.", t):
        return False

    return True


def is_clause_boundary(prev_text, next_text):
    """C3: 여기가 절 경계인가 (후퇴 목표)."""
    t = prev_text.strip()
    if t and t[-1] in ",;:—-":
        return True
    if t.lower() in {"but", "and", "so", "then", "because", "근데", "그리고", "그래서"}:
        return True
    # 한글 접속 어미로 끝나면 경계 아님
    if any(t.endswith(e) for e in KO_NONTERMINAL):
        return False
    return False


def estimate_lines(words, lang, max_chars):
    """줄 수 추정. 폰트 메트릭 없이 글자수로 근사."""
    total = sum(len(w.text.strip()) + 1 for w in words)
    if lang == "ko":
        per_line = max_chars // 2 if len(words) > 4 else max_chars
    else:
        per_line = max_chars
    return max(1, -(-total // per_line))


# ── 메인 ─────────────────────────────────────────────────────────

def paginate(raw_words, lang="ko", mode="social", cfg=None):
    c = cfg or CFG
    words = [Word(w["text"], float(w["start"]), float(w["end"])) if isinstance(w, dict) else w
             for w in raw_words]
    words = [w for w in words if w.text.strip()]          # 공백만 제거
    words.sort(key=lambda w: w.start)                      # 정렬

    pages, cur = [], []

    for i, w in enumerate(words):
        cur.append(w)
        if i + 1 >= len(words):
            break
        nxt = words[i + 1]

        dur = (cur[-1].end - cur[0].start) * 1000
        chars = sum(len(x.text.strip()) for x in cur)
        lines = estimate_lines(cur, lang, c["max_chars"][lang])

        hard_sent = ends_sentence(w.text, nxt.text)
        hard_gap = (nxt.start - cur[-1].end) * 1000 >= c["silence_gap_ms"]

        soft = (
            dur + (nxt.end - nxt.start) * 1000 > c["max_duration_ms"]
            or chars + len(nxt.text.strip()) > c["max_chars"][lang]
            or len(cur) >= c["max_words_per_page"]
            or lines > c["max_lines"][lang]
            # 목표 호흡: 한국 숏폼은 ~500ms 단위 교체 (실측).
            # 다음 단어를 더했을 때를 미리 검사한다.
            or (c["target_duration_ms"].get(lang) is not None
                and dur + (nxt.end - nxt.start) * 1000 > c["target_duration_ms"][lang])
        )

        if hard_sent or hard_gap:
            pages.append(Page(cur[:], hard_break=True))
            cur = []
        elif soft:
            # C3: 강제 분절이 절 중간이면 후퇴.
            # 단, 페이지가 이미 충분히 짧으면(자연스러운 호흡) 후퇴하지 않는다.
            # 실측: 한국 숏폼은 0.5s 단위로 교체된다 → 짧은 페이지가 정상.
            short_enough = dur >= c["min_duration_ms"] and len(cur) <= 3
            if (not is_clause_boundary(w.text, nxt.text)
                    and len(cur) > 1 and not short_enough):
                carry = cur.pop()
                pages.append(Page(cur[:], hard_break=False))
                cur = [carry]
            else:
                pages.append(Page(cur[:], hard_break=False))
                cur = []

    if cur:
        pages.append(Page(cur[:], hard_break=True))

    pages = _merge_flash(pages, c)
    pages = _rescue_orphans(pages, c, lang)
    violations = validate(pages, lang, mode, c)
    return pages, violations


def _merge_flash(pages, c):
    """C1: min_duration 미만 페이지를 이웃에 병합.

    예외: 플래시는 hard 경계라도 병합한다. 150ms짜리 깜빡임은
    '문장이 끝났으니까' 라는 이유로 남겨둘 가치가 없기 때문.
    (원명세: min_duration 미만이면 이웃에 합친다)
    """
    if not pages:
        return pages
    out = [pages[0]]
    for p in pages[1:]:
        prev = out[-1]
        if prev.duration_ms < c["min_duration_ms"]:
            prev.words.extend(p.words)
            prev.hard_break = p.hard_break
        else:
            out.append(p)
    # 마지막 페이지가 짧으면 앞으로 병합
    if len(out) > 1 and out[-1].duration_ms < c["min_duration_ms"]:
        last = out.pop()
        out[-1].words.extend(last.words)
        out[-1].hard_break = last.hard_break
    return out


def _rescue_orphans(pages, c, lang="ko"):
    """C2: min_words 미만 페이지 병합 또는 단어 이동.

    ⚠️ 충돌 해소: 한국 숏폼 실측은 ** 0.5s 단위 1어절 페이지**가 기본이다.
    → 리듬이 목표 호흡(target_duration_ms)에 맞은 짧은 페이지는
      고아로 보지 않는다. 구제하지 않는다.

    실질 고아는 '목표 호흡보다 긴 페이지인데 단어가 1개'인 경우만이다.
    그건 실제로 이상한 페이지다.
    """
    if len(pages) < 2:
        return pages

    target = c["target_duration_ms"].get(lang) or 900

    def is_real_orphan(p):
        # 짧은 한 어절 페이지 = 한국 숏폼의 정상 리듬. 고아 아님.
        return len(p.words) < c["min_words_per_page"] and p.duration_ms > target

    out = [pages[0]]
    for p in pages[1:]:
        prev = out[-1]
        if is_real_orphan(p) and not prev.hard_break:
            prev.words.extend(p.words)
            prev.hard_break = p.hard_break
            continue
        if is_real_orphan(prev) and len(p.words) > 1:
            # 단어 1개를 넘겨 양쪽 균형을 맞춘다.
            # p가 비지 않도록 최소 2개일 때만 이동 (빈 페이지 방지)
            move = p.words.pop(0)
            prev.words.append(move)
        out.append(p)
    # 빈 페이지 정리 (방어적)
    return [p for p in out if p.words]


# ── QC ───────────────────────────────────────────────────────────

def validate(pages, lang="ko", mode="social", cfg=None):
    c = cfg or CFG
    v = []
    lo, hi = c["cps"][lang][mode if mode in ("social", "static") else "social"]
    target = c["target_duration_ms"].get(lang) or 900

    for i, p in enumerate(pages):
        tag = f"page{i}"
        if len(p.words) > c["max_words_per_page"]:
            v.append(f"{tag}: 단어 {len(p.words)} > {c['max_words_per_page']}")
        if p.char_count > c["max_chars"][lang]:
            v.append(f"{tag}: 글자 {p.char_count} > {c['max_chars'][lang]}")
        if p.duration_ms < c["min_duration_ms"]:
            v.append(f"{tag}: 길이 {p.duration_ms:.0f}ms < {c['min_duration_ms']}ms (플래시)")

        # 고아 판정: 짧은 1어절 페이지는 한국 숏폼의 정상 리듬이므로 제외.
        if len(p.words) < c["min_words_per_page"] and p.duration_ms > target:
            v.append(f"{tag}: 고아 (단어 {len(p.words)}, {p.duration_ms:.0f}ms)")

        if p.cps > hi:
            v.append(f"{tag}: CPS {p.cps:.1f} > {hi} (실제로 읽기 어려움)")
        elif p.cps < lo:
            # 리듬 페이지(짧은 한 어절)는 '엄지 읽기도록 의도된 것도 아니므로' CPS 경고 제외
            if not (len(p.words) == 1 and p.duration_ms <= target):
                v.append(f"{tag}: CPS {p.cps:.1f} < {lo} (너무 느림)")
    return v


# ── demo ────────────────────────────────────────────────────────

if __name__ == "__main__":
    demo = [
        {"text": "3분이면", "start": 0.20, "end": 0.55},
        {"text": "끝납니다", "start": 0.55, "end": 0.95},
        {"text": "근데", "start": 1.40, "end": 1.65},
        {"text": "문제는", "start": 1.65, "end": 1.95},
        {"text": "이겁니다", "start": 1.95, "end": 2.40},
        {"text": "Yes.", "start": 3.0, "end": 3.15},
        {"text": "No.", "start": 3.15, "end": 3.30},
        {"text": "Maybe.", "start": 3.30, "end": 3.45},
    ]
    pages, viol = paginate(demo, lang="ko", mode="social")
    for i, p in enumerate(pages):
        pa = p.hard_break and "hard" or "soft"
        print(f"page{i} [{p.start:.2f}-{p.end:.2f}] {p.duration_ms:>5.0f}ms "
              f"cps={p.cps:>5.1f} {pa} | {p.text}")
    print("\nQC 위반:")
    for x in viol or ["(없음)"]:
        print(" ", x)
