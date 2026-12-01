# 자막 연출 연동 계약 (`caption-editor` ↔ `caption-direction`)

이 문서는 `caption-editor`가 승인된 원문·타임코드(`CaptionCue`)를 `caption-direction`의 실측 스타일·검증·렌더 엔진으로 넘기는 계약을 고정한다. 취향으로 상수를 바꾸지 않는다.

## 1. 정본 문서와 모듈

| 항목 | 정본 위치 (`video-postproduction-skills/` 기준) |
|---|---|
| 실측 스타일 카탈로그 (29종: KR 17 · US/OTT 5 · JP 4 · CN 2 · EU 1) | [`caption-direction/references/스타일_실측카탈로그.md`](../../caption-direction/references/스타일_실측카탈로그.md) |
| 상수표·분절·강조 규칙 | `caption-direction/references/상수표.md` · `분절알고리즘.md` · `강조규칙.md` |
| 실측 프로필 JSON (29종) | `caption-direction/profiles/*.json` |
| 공유 검증·프로필 로더 | `caption-direction/assets/caption_design/profiles.py` |
| `CaptionCue` → `DesignRequest` 브리지 | `caption-direction/assets/caption_design/post_bridge.py` |
| ASS / PNG 빠른 컴파일러 | `caption-direction/scripts/build_ass.py` · `render_caption_pngs.py` |

## 2. 실측 프로필 선택 규칙

캔버스 비율이 1차 분기를, 장르·시각 우선순위가 2차 분기를 결정한다.

### 9:16 세로 (1080×1920 기준, 하단 77% 이내)

| 프로필 ID | 용도 | 밴드 (y%) | 폰트 | 배경판 / 정렬 | 줄·페이지 | 기본 CPS 모드 |
|---|---|---|---|---|---|---|
| `shorts-ko-impact-vo` | 빠른 VO 정보·토킹헤드 (별칭: `shorts-ko-1080x1920`) | 65–72% | 95px | 무박스 · 중앙 | 2줄 / 18자 | `vo` (20–28) |
| `shorts-ko-silent-story` | 무음·자막 주도형 스토리 | 65–72% | 95px | 무박스 · 중앙 | 2줄 / 18자 | `silent` (3–6) |
| `shorts-ko-drama-split` | 숏드라마 (내레이션 `#FFE600` / 대사 `#FFFFFF`) | 63–67% | 62px | 무박스 · 중앙 | **1줄** / 14자 | `vo` (12–22) |
| `shorts-ko-variety-speaker` | 다중 화자 예능·리액션 | 58–68% | 80px | 92% 블랙바 · 중앙 | 2줄 / 20자 | `vo` (14–26) |
| `shorts-ko-horizon-review` | 음식·제품 클로즈업·PiP 리뷰 | **49–57%** | 54px | 무박스 · 중앙 | 2줄 / 36자 | `vo` (12–22) |
| `shorts-ko-clean-bilingual` | 감성·한영 이중언어 릴스 | **71–77%** | 48px | 무박스 · 중앙 | 2줄 / 34자 | `vo` (10–18) |

### 16:9 가로 (1920×1080 기준)

| 프로필 ID | 용도 | 밴드 (y%) | 폰트 | 배경판 / 정렬 | 줄·페이지 | 기본 CPS 모드 |
|---|---|---|---|---|---|---|
| `longform-ko-tech-scrim` | IT·제품 리뷰 (별칭: `longform-ko-1920x1080`) | 86–92.5% | 44px | 50% 밀착 스크림 · 중앙 | 2줄 / 38자 | `vo` (11–17) |
| `longform-ko-explainer-bar` | 지식·경제 해설 | 83.5–90.5% | 40px | 78% 고정 다크 바 · 중앙 | 2줄 / 34자 | `vo` (11–17) |
| `longform-ko-cozy-vlog` | 감성·자취·요리 브이로그 | 84.5–89.5% | 48px | 무박스(3px 테두리) · 중앙 | 2줄 / 34자 | `vo` (8–15) |
| `longform-ko-news-ticker` | 자막뉴스·다큐 리포트 | 83–91% | 50px | 98% 전폭 화이트 바 · **좌측** | 2줄 / 40자 | `vo` (11–17) |
| `longform-ko-rapid-impact` | 16:9 고속 화면 팁 | **37–49%** | 84px | 80% 밀착 다크 박스 · 중앙 | **1줄** / 10자 | `vo` (14–26) |

극영화·시네마틱 단편은 번인을 생략하고 클린 마스터 + 사이드카(SRT/VTT)를 기본으로 둔다.

## 3. 실행 경로 (`video-postproduction-skills/`에서 실행)

### 3-1. 기본 경로: ASS (`libass`)

```bash
python3 caption-direction/scripts/build_ass.py cues.json out.ass --profile shorts-ko-impact-vo --mode vo
ffmpeg -i master.mp4 -vf "ass=out.ass" -c:v libx264 -crf 18 -c:a copy out_burn.mp4
```

- `build_ass.py`와 `render_caption_pngs.py`는 동일한 `validate_pages()`로 다음을 **하드 실패**시킨다: 빈 줄, 줄 수·줄당 글자·페이지 글자 초과, 비양수 길이·페이지 겹침, CPS 상한 초과(`--mode vo|silent|auto`), 강조어 개수 초과·본문 누락·**조사/어미/필러 단독 강조**, 얼굴 회피 구간 침범, ASS 예약문자(`{}\`).
- `fade_in_ms`가 켜져 있으면 `t=0` 프레임은 투명(알파 0)이다. 렌더 검증 시 페이드 종료 후 시점(`start + fade_in_ms` 이후)을 샘플링한다.

### 3-2. 폴백 경로: PNG 오버레이 (`libass` 미지원 ffmpeg 빌드 전용)

```bash
python3 caption-direction/scripts/render_caption_pngs.py cues.json capdir --profile longform-ko-tech-scrim --mode vo
bash capdir/ffmpeg-command.sh master.mp4 out_burn.mp4
```

### 3-3. 고급 연출 경로: `caption_design` v2.1 오케스트레이션
배경 대비 측정·모션 13종·데이터 그래픽 5종·EffectCraft 네이티브 출력이 필요하면 `caption_design.post_bridge.cues_to_design_request()`로 `DesignRequest`를 만들고 `caption-direction/references/orchestration-session.md` 절차를 따른다.

## 4. 검수 통과 기준 (숏폼 · 롱폼 공통)

| 항목 | 9:16 숏폼 기준 | 16:9 롱폼 기준 |
|---|---|---|
| 자막 밴드 | 선택한 프로필 `band_range` ±3% 이내, 하단 **y ≤ 77%** 엄수 | 하단형 **y 81–93.5%** 이내 (고속 팁형 `37–49%`) |
| 얼굴·UI 회피 | `face_avoid_y`(600–800) 및 우측 버튼·하단 UI(78%+) 미침범 | 상단 챕터/로고 및 피사체 핵심부 미침범 |
| 밀도·줄수 | 프로필 `max_lines`, `max_chars_per_line`, `max_chars_per_page` 준수 | 1줄 중심, 프로필 상한 준수 |
| CPS | `vo` / `silent` 모드별 프로필 범위 준수 | 11–17 CPS (`cozy-vlog` 8–15, `rapid-impact` 14–26) |
| 강조 | 프로필 `max_emphasis_per_page` 이하, 조사·어미·필러 단독 강조 0건 | 동일 (`cozy-vlog`·`clean-bilingual` 강조색 0건) |
| 렌더 확인 | 페이드 완료 시점 픽셀·강조색·실제 폰트 매칭 확인 | 동일 |

## 5. 금지 사항

- 페이지를 늘리려고 폰트를 임의로 축소하지 않는다(특히 16:9→9:16 재가공 시 38px 축소 금지).
- 강조를 늘리려고 모션을 남발하지 않는다(`강조규칙.md` §7).
- 자동 자막(ASR)을 승인된 원문으로 취급하거나 문장 타임코드로 단어 타임스탬프를 날조하지 않는다.
