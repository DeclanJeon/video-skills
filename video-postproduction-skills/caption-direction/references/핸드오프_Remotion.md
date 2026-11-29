# 핸드오프: Remotion (React)

애니메이션·레이아웃을 정밀 제어할 때. 단어별 상태 전환이 가장 유연하다.

---

## 1. 언제 Remotion인가

| 조건 | 선택 |
|---|---|
| 단어별 하이라이트 + 복잡한 모션 | **Remotion** |
| 단순 카라오케, FFmpeg만 있고 Node 없음 | ASS |
| 사람이 직접 편집하거나 앱에서 조정 | CapCut 수동 |
| 1회성, 환경 구축 회피 | ASS |

Remotion은 Node 빌드가 필요하고 렌더가 느리다. 위 조건이 아니면 과하다.

---

## 2. 데이터 구조

```ts
type Word  = { text: string; start: number; end: number };  // 초 단위
type Page  = { words: Word[]; start: number; end: number };
```

`start`/`end`는 **초(float)**. ms 아님. Whisper 출력이 초 단위다.

### 변환 규칙
- 공백 민감: 배열이 leading space를 쓰는지 먼저 판별 (`분절알고리즘.md` §6-1)
- 상대 시간 → 절대 시간 변환 시 **페이지 시작이 아니라 컴포지션 시작** 기준. 여기가 자막이 일찍/늦게 뜨는 원인 1순위

---

## 3. 컴포지션

```tsx
// constants.ts — 상수표.md 값을 그대로 옮긴다
export const CANVAS = { width: 1080, height: 1920, fps: 30 };

export const STYLE = {
  fontFamily: 'Pretendard, "Noto Sans KR", sans-serif',
  fontWeight: 900,
  fontSize: 150,              // 135-172 범위
  color: '#FFFFFF',
  stroke: { width: 13, color: '#000000' },   // font size의 8-10%
  accent: '#FFD400',
};

// ko 실측 밴드 65-72% -> 중심 68.5%
export const BAND = {
  topPct: 0.65,
  heightPct: 0.069,
};
```

```tsx
export const Composition = ({ pages }) => (
  <AbsoluteFill style={{ backgroundColor: 'black' }}>
    {pages.map((page, i) => (
      <CaptionPage key={i} page={page} />
    ))}
  </AbsoluteFill>
);
```

---

## 4. 페이지 렌더

```tsx
const CaptionPage = ({ page }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  // 이벤트 구간 밖이면 렌더 안 함
  if (t < page.start || t > page.end) return null;

  // 진입 애니메이션 (100-250ms)
  const entered = interpolate(t, [page.start, page.start + 0.12], [0, 1], {
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.poly(5)),   // ease-out-quint 근사
  });

  return (
    <div style={{
      position: 'absolute',
      top: `${BAND.topPct * 100}%`,       // 65%
      left: 0, right: 0,
      height: `${BAND.heightPct * 100}%`,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      opacity: entered,
      transform: `scale(${0.9 + 0.1 * entered})`,   // pop 90->100
      // 엑시트 애니메이션 없음
    }}>
      {page.words.map((w, i) => (
        <Word key={i} word={w} t={t} />
      ))}
    </div>
  );
};
```

**주의**: `top: 65%`는 블록 **상단**이다. flex center로 세로 중앙을 맞춘다.
`justifyContent`는 **word 줄바꿈까지 고려**해야 한다. 3줄이면 flex-wrap 필요.

---

## 5. 단어 상태

```tsx
const Word = ({ word, t }) => {
  const active   = t >= word.start && t < word.end;
  const appeared = t >= word.start;

  return (
    <span style={{
      fontWeight: STYLE.fontWeight,
      color: active ? STYLE.accent : STYLE.color,
      // 미등장 단어는 숨기지 않고 base 색으로 (카라오케)
      // 숨기는 스타일이면 opacity 0
      WebkitTextStroke: `${STYLE.stroke.width}px ${STYLE.stroke.color}`,
      paintOrder: 'stroke fill',        // 스트로크가 글자 안쪽으로 안 들어가게
    }}>
      {word.text.trim()}
    </span>
  );
};
```

**`paintOrder: 'stroke fill'` 필수.** 없으면 굵은 스트로크가 글자를 먹는다.

---

## 6. 스타일별 구현

### 6-1. Karaoke 진행형
```tsx
// left-to-right 채움: background-clip:text + gradient
const progress = clamp((t - word.start) / (word.end - word.start), 0, 1);
background: `linear-gradient(90deg, ${accent} ${progress*100}%, ${base} ${progress*100}%)`,
WebkitBackgroundClip: 'text',
WebkitTextFillColor: 'transparent',
```

### 6-2. Word-highlight
활성 단어만 `color: accent` + `scale(1.05)`. 나머지는 base.
`spring` 또는 `interpolate` 120ms.

### 6-3. Pop
```tsx
const p = spring({ frame: frame - word.startFrame, fps, config: { damping: 12, stiffness: 200 } });
transform: `scale(${0.9 + 0.1 * p})`
```

### 6-4. Phrase-minimal
페이지 단위 fade-in만. 단어 상태 불필요.

---

## 7. 렌더

```bash
npx remotion render src/index.tsx Short out.mp4 --codec=h264
```

폰트는 `@remotion/google-fonts` 또는 `staticFile`로 로드. **시스템 폰트에 의존하지 않는다** — 렌더 서버에 없으면 fallback.

---

## 8. 검증

- [ ] 첫 프레임에서 자막이 안 보이는가 (lead 40ms)
- [ ] 활성 단어가 오디오보다 빠르지 않은가
- [ ] `paintOrder: stroke fill` 적용됐는가
- [ ] 폰트 로드 실패 안 했는가 (렌더 1프레임 확인)
- [ ] 밴드 65–72% 안인가
- [ ] 엑시트 애니메이션 없는가
- [ ] 3줄일 때 wrap이 넘치지 않는가

---

## 9. 참고 오픈소스 (실제 구현 확인용)

| 레포 | 참고할 것 |
|---|---|
| `Fats403/remotion-captions-kit` | 페이지네이션 알고리즘이 코드로 있음. 6 프리셋 |
| `neutral-Stage/remotion-captioneer` | 14 스타일 + STT 연동 + CLI |
| `vshukla7/remotion-captions-themes` | 11 테마. `kinetic-01` 레이아웃 계산 |

`@remotion/captions`의 `createTikTokStyleCaptions()`는 **시간창으로만 묶는다.** 그대로 쓰면 문장이 넘나들어진다. `분절알고리즘.md`의 규칙을 먼저 적용하고 결과를 먹인다.
