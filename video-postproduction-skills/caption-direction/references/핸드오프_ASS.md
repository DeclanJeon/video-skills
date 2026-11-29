# 핸드오프: ASS 자막

FFmpeg/libass로 번인할 때의 산출물. **단어별 하이라이트는 ASS가 가장 쉽다** (SRT로는 불가).

출처: libass 소스(`ass_parse.c`) + libass ASS File Format Guide — 직접 확인함

---

## 1. 카라오케 태그 (검증됨)

| 태그 | 동작 | 단위 |
|---|---|---|
| `\k<cs>` | 즉시 전환 (sweep 없음) | **centisecond** |
| `\kf<cs>` / `\K<cs>` | 부드러운 좌→우 채움 | centisecond |
| `\ko<cs>` | 테두리만 먼저, 채움은 이후 | centisecond |
| `\kt<cs>` | 다음 음절의 **절대 시작시각** (이벤트 시작 기준) | centisecond |

### 핵심 사실 (libass 소스에서 확인)
- `\k` 계열 인자는 **×10 되어 centisecond로 변환**된다
- `\k`/`\ko` 는 `tm_end = tm_start` → **순간 전환**
- `\kf`만 실제 보간(sweep). 색 경계선이 단어 박스 폭을 따라 이동
- `\kt`가 없으면 시작시각은 **이전 음절 duration의 누적합**
- `\kt`가 있으면 절대 지정. 누적 오차를 없앨 수 있다

### 색 역할
| 태그 | 의미 |
|---|---|
| `\1c` / PrimaryColour | 채워진(발화 완료) 부분 |
| `\2c` / SecondaryColour | 아직 안 채워진 부분 |
| `\3c` | 테두리 |
| `\4c` | 그림자 |

---

## 2. 최소 ASS 골격

```
[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Short,Pretendard,95,&H0000D4FF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,9,3,5,120,120,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.25,0:00:02.10,Short,,0,0,0,,{\pos(540,1315)}{\kf35}이{\kf30}건 {\kf40}진짜
```

✅ **이 골격은 실제 렌더 검증됨.** ko는 `Fontsize 95`, `Outline 9`.

### 좌표 계산
- `Alignment: 5` = 가운데 정렬 (an5)
- `MarginV` = 아래에서 띄울 px
- ko 밴드 65–72% → 블록 중심 y≈1315. `\pos(540,1315)` + `Alignment: 5`

### 색상 표기 (ASS는 &HBBGGRR)
| 목적 | 값 |
|---|---|
| 흰색 fill (base) | `&H00FFFFFF` |
| 검정 아웃라인 | `&H00000000` |
| `#FFD400` 강조 | `&H0000D4FF` ← **BGR 순서 주의** |
| 반투명 그림자 | `&H80000000` |

`#FFD400`(RGB) → B=00, G=D4, R=FF → `&H0000D4FF`

---

## 3. 스타일 → 태그 매핑

### 3-1. Karaoke 진행형

⚠️ **`\kf`는 반드시 자체 중괄호 블록 안에 넣는다.**
이건 실제 렌더에서 확인된 비직관적 동작이다.

```
✅ 맞음:  {\pos(540,1315)}{\kf40}얼마나{\kf40}많이{\kf50}김희진
❌ 틀림:  {\pos(540,1315)}\kf40얼마나\kf40많이\kf50김희진
```

**틀린 형식의 증상**: 태그 문자열이 **자막 글자로 그대로 인쇄된다**.
`\kf40망이\kf50김희진` 처럼 화면에 보인다. 오류 메시지가 없어서 놓치기 쉽다.

### 색 역할 — 채움 방향을 결정한다

| | `PrimaryColour` | `SecondaryColour` | 결과 |
|---|---|---|---|
| 일반적인 하이라이트 | **강조색**(#FFD400) | base(흰색) | 미발화=흰색 → 발화되면 노랑으로 채워짐 ✅ |
| 반대 설정 | 흰색 | 노랑 | 시작이 전부 노랑 → 발화되면 흰색으로 빠짐 ❌ |

**권장**: Primary=강조색, Secondary=base색.

### 검증된 진행 (실제 렌더 측정)
| t | 채움 경계 |
|---|---|
| 0.1s | 5.8% |
| 0.5s | 27.1% |
| 1.0s | 47.9% |
| 1.6s | 75.9% |
| 2.1s | 96.9% |

단조 증가 확인. 타임라인과 정확히 동기화됨.

- 각 단어 duration은 `(end-start)*100` 반올림, 최소 1
- 한 페이지의 모든 단어를 이어 붙인다

### 3-2. Word-highlight
활성 단어만 색 변경. 두 가지 방법:
```
# 방법 A: \t 인라인 애니메이션 (부드러움)
{\1c&HFFFFFF&}앞{\t(0,120,\1c&H0000D4FF&)}지금{\1c&HFFFFFF&}뒤
```
```
# 방법 B: 단어마다 별도 Dialogue 이벤트 (정밀)
Dialogue: 0,0:00:01.00,0:00:01.30,Short,,0,0,0,,{\1c&H0000D4FF&}지금
```
A는 단순, B는 정확. 30fps 이하 정밀도면 B 권장.

### 3-3. Pop
```
{\fscx90\fscy90\t(0,120,\fscx100\fscy100)}단어
```
`\t` duration은 `entrance_ms` (100–250) 범위 내.

### 3-4. Phrase-minimal
태그 없음. 이벤트만.

### 3-5. 엑시트 애니메이션 없음
`\fad`를 out에 쓰지 않는다. 이벤트가 그냥 끝난다.
입력만 원하면 `\fad(120,0)` — out=0.

---

## 4. 번인 명령

```bash
# 기본
ffmpeg -i in.mp4 -vf "ass=subtitles.ass" -c:a copy out.mp4

# 폰트 지정 (시스템에 없을 때)
ffmpeg -i in.mp4 -vf "ass=subtitles.ass:fontsdir=./fonts" -c:a copy out.mp4

# 세로 크롭 + 번인
ffmpeg -i in.mp4 -vf "crop=608:1080,ass=subtitles.ass" -c:a copy out.mp4
```

**주의**: `ass=` 필터는 libass를 쓴다. `subtitles=` 도 동일. `-c:a copy` 로 오디오 재인코딩 회피.

---

## 5. 한글 폰트

| 조건 | 조치 |
|---|---|
| 시스템에 Pretendard 있음 | `Fontname: Pretendard` |
| 없음 | `fontsdir=./fonts` + `.ttf` 동봉 |
| 미지정 | libass가 fallback → **굵기 무시될 수 있음** |

**반드시 실제 렌더 1프레임을 뽑아 확인한다.** 폰트 fallback은 조용히 실패한다.

```bash
ffmpeg -i out.mp4 -vf "select=eq(n\,45)" -frames:v 1 check.png
```

---

## 6. 검증 체크리스트

- [ ] `\kf` 인자가 centisecond (ms/10)
- [ ] **`\kf`가 자체 중괄호 블록 안에 있는가** (아니면 태그가 글자로 인쇄됨)
- [ ] PrimaryColour=강조색, SecondaryColour=base색 (채움 방향)
- [ ] `\kt`로 절대 타이밍 지정했는가 (누적오차 방지)
- [ ] 색상이 `&HBBGGRR` 순서인가
- [ ] `PlayResX/Y` = 1080/1920
- [ ] `WrapStyle: 2` (자동 줄바꿈 없음 → 내가 정한 분절 유지)
- [ ] `ScaledBorderAndShadow: yes`
- [ ] 폰트 fallback 안 일어났는가 (렌더 확인)
- [ ] ko 밴드 65–72% 안에 들어갔는가
- [ ] 아웃라인 8–10% of font size (ko 95px면 8–10px)
- [ ] **좌우로 잘리지 않았는가** (실제 렌더 프레임에서 확인)

---

## 7. 알려진 함정

| 함정 | 증상 | 해결 |
|---|---|---|
| **`\kf`가 블록 밖** | **태그가 글자로 화면에 찍힘** | `{\kf40}` 블록으로 감싸기 |
| 색 역할 반대 | 시작부터 전부 강조색 | Primary=강조, Secondary=base |
| `ScaleBorderAndShadow` 미설정 | 스트로크 두께가 해상도마다 다름 | `yes` |
| `WrapStyle` 기본값 | 내 분절 무시하고 자동 줄바꿈 | `2` |
| `\k` 를 ms로 착각 | 100배 느린 카라오케 | /10 |
| 색상 RGB 순서 | 빨강/파랑 뒤바뀜 | BBGGRR |
| 폰트 없음 | 굵기·자간 다름 | fontsdir + 렌더 확인 |
| `\t` 남용 | 성능 저하·렌더 불일치 | 단어별 이벤트로 분리 |
| 정렬 `an2` 하단 기준 | 밴드 계산 어긋남 | `an5` 중심 기준 권장 |
| font size 과대 | 좌우 잘림 | ko는 85–105px (상수표) |
