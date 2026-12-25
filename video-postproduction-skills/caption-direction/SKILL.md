---
name: caption-direction
description: Use when directing Korean or English video captions across Shorts (9:16) or Longform (16:9), choosing measured subtitle style profiles, coordinating typography, color, motion and graphics, or verifying rendered caption results.
disable-model-invocation: true
---

# 자막 연출 — 포스트프로덕션 통합 엔진

`video-postproduction-skills`의 공식 자막 연출 역할이다. 원문·화자·타임라인 매핑(`SourceCaption → CaptionCue`)은 [caption-editor](../caption-editor/SKILL.md)가 소유하고, **스타일 프로필 선택·조판·색·모션(13종)·그래픽(5종)·ASS/EffectCraft/PNG 렌더·시각 QA**는 이 역할이 단일 엔진(`caption_design`)으로 수행한다.

## 1. 3축 통합 라이브러리 (프레임 12종 · 자막 스타일 33종 · 모션그래픽 17종 = 총 62종)

매번 수치를 새로 찍지 않고, 영상 규격·국가(`region`)·장르·소스 비율·템포에 따라 **3개 라이브러리에서 검증된 조합을 선택해 적용**한다. 상세 규격은 [글로벌 62종 카탈로그](references/글로벌_국가별_스타일_50선.md) · [3축 라이브러리 안내](references/템플릿_모션_라이브러리.md) · [실측 스타일 카탈로그](references/스타일_실측카탈로그.md)를 따른다.

| 축 | 위치 | 수량 | 역할 |
|---|---|---|---|
| **프레임 템플릿** | `templates/*.json` + `scripts/render_template.py` | **12종** (+ 외부 로컬 PNG 플러그인) | 숏폼 9종(훅 바·브라우저·필름·카드뉴스·속보·2분할·REC·세로쓰기 레일·풀프레임) + 롱폼 3종(클린·Vox 종이·Vox 차콜) |
| **자막 스타일 프로필** | `profiles/*.json` | **33종** (KR 21 · US/OTT 5 · JP 4 · CN 2 · EU 1) | 국가×장르×캔버스 실측 기반 밴드·폰트·배경판·정렬·CPS·강조 계약 |
| **모션그래픽 프리셋** | `motions/*.json` + `catalogs/motion-recipes-v1.json` | **17종** 프리셋 (카탈로그 18종 레시피: 13종 모션 + 5종 그래픽) | 페이드·팝·카라오케·슬라이드·뉴스·예능·블러·휩·3D플립·드롭·스냅·글리치·형광펜·츳코미·화자·타자기·데이터 그래픽 |

전체 조회·자동 선택:
```bash
python3 caption-direction/scripts/compose_kit.py --list-all
python3 caption-direction/scripts/compose_kit.py --format shorts --genre info --source-aspect 16:9 --cues cues.json --out out_kit
python3 caption-direction/scripts/compose_kit.py --format shorts --genre vlog --has-speech --audience kr --cues cues.json --out out_kr_speech
python3 caption-direction/scripts/compose_kit.py --format shorts --genre info --has-speech --audience global --cues cues.json --out out_en_speech
```

- **템플릿/영상 영역 분리 (여백 부족 시 예외 허용)**: 프레임형 템플릿(상단 훅 바·브라우저·속보·필름·카드뉴스·2분할·Vox)은 기본적으로 `content_windows` 바깥의 전용 템플릿 영역(`caption_band_range`)으로 자막 밴드를 자동 정렬해 자막이 영상 본문을 침범하지 않는다. 단, 외부 PNG 프레임 등에서 하단 전용 안전 여백이 자막 최소 높이보다 좁아 배치가 불가피한 경우(`unavoidable_video_overlap`)에는 예외적으로 영상 하단 안전 영역에 가독성 백킹과 함께 겹쳐 배치하고 경고를 남긴다.
- **발화 언어·전문(Verbatim)·싱크 규칙 (`--has-speech --audience`)**: 사람이 직접 말하는 영상은 대사를 요약·누락하지 않고 1.2~2.0초 호흡 단위 또는 원본 `.srt` 타임스탬프(구간 오프셋 보정) 1:1 매핑으로 오디오와 ±0.1초 이내로 동기화해 원문 100%를 표시한다. 한국인 대상(`kr`)이면 **한국어 + 영어 2줄 자막**(`ko+en`, 1줄 KR 48px + 2줄 EN 38px), 해외 대상(`global`)이면 **영어 단독 자막**(`en_only`)으로 자동 라우팅한다. 프리프로덕션 콜시트에 `DIR/caption-direction.json`이 첨부된 경우 `must`·`never` 지시를 함께 준수한다.
- **영상 비크롭(`--video-fit contain`) 원칙**: 프레임형 템플릿 창은 기본 `contain`(비율 유지 축소 + 배경 패딩)으로 합성해 원본 영상이 프레임 경계에 의해 잘리지 않게 보호한다.

## 2. 실행 경로 (단일 검증·단일 프로필 공유)

### 0. 장르·톤 판정 (썸네일·제목·숏폼 레이아웃을 정할 때)
숏폼 프레임 템플릿이나 썸네일·제목 문구를 **새로 고르는** 작업이면 3축 선택 전에 [장르별 패키징 패턴](references/genre-packaging-patterns.md) §1과 §2의 해당 장르 행을 읽고, `장르·톤 → 레이아웃(상시 제목 있음/풀블리드/문구 없음) → 강조색 쓰임`을 3줄로 정해 계획에 적는다. 고정 제목 레이아웃(§3)은 서사·정보·클립형에만 검토한다. 기존 프로젝트의 확정 스타일·콜시트 지시가 있으면 그것이 우선이다. 완성 영상에 자막만 넣는 요청은 이 단계를 건너뛴다.

### A. 풀 자막 연출 세션 (분석 → 전문 스킬 → 승인 해시 → 렌더 → QA)
영상 배경 대비·모션(13종)·데이터 그래픽(5종)·EffectCraft/ASS 통합 연출이 필요하면 먼저 [subtitle-orchestration](skills/subtitle-orchestration/SKILL.md)을 읽고 실행한다. 분석 전에 전문 스킬을 일괄 로딩하지 않는다.

- 실행 계약: [오케스트레이션 명령/출력](references/orchestration-session.md)
- 렌더러 세부: [v2 엔진](references/caption-v2.md) · [모션 2.1](references/caption-motion-v2.1.md)
- `caption-editor` 브리지: `caption_design.post_bridge` (`CaptionCue` → `DesignRequest` / `cues.json`, 원문 변조·단어 타임스탬프 날조 금지)

### B. 빠른 실측 프로필 컴파일 (ASS 우선 · PNG 폴백)
승인된 `cues.json`을 실측 프로필로 즉시 컴파일·검증할 때 사용한다. 두 스크립트는 동일한 `caption_design.profiles.validate_pages()`를 공유한다.

```bash
python3 caption-direction/scripts/build_ass.py cues.json out.ass --profile shorts-ko-impact-vo --mode vo --size-preset large
python3 caption-direction/scripts/render_caption_pngs.py cues.json outdir --profile longform-ko-tech-scrim --mode vo
```

- **자막 크기 프리셋 (`--size-preset` / `--font-size`):** 사용자 선택에 따라 `small`(작게, 9:16 64px / 0.85x), `medium`(보통, 9:16 80px / 1.0x), `large`(크게, 9:16 96px / 1.25x — 모바일 고가독성 권장), `xlarge`(특대, 9:16 112px / 1.45x) 또는 픽셀 직접 지정(`--font-size 96`)을 지원하며, 외곽선(`outline_px`)과 그림자(`shadow_px`)를 비례 보정한다.

- 기본은 `libass` 기반 ASS 경로다. `render_caption_pngs.py`는 `libass`가 없는 빌드 전용 폴백이다.
- **드라마 자막 폴리시(`orphan_word_guard` & 화자/무전 분리)**: `build_ass.py --strict-orphan`으로 2줄째 1어절 고아 단어(`"마."`, `"와요?"`, `"거예요?"`) 단독 배치를 차단하고, 페이지별 `style_variant`(`"radio"` / `"offscreen"` / `"monologue"`)로 무전·오프스크린·독백 색/이탤릭을 구분한다.
- 상세 연동·검수 기준은 [자막 연출 연동 계약](../caption-editor/references/subtitle-direction.md)을 따른다.

## 3. 독립 부분 요청

분석만 요청하면 [video-caption-analysis](skills/video-caption-analysis/SKILL.md), 타이포·색·모션·QA 원리 검토만 요청하면 해당 owner([subtitle-typography](skills/subtitle-typography/SKILL.md) · [subtitle-color-design](skills/subtitle-color-design/SKILL.md) · [subtitle-motion-design](skills/subtitle-motion-design/SKILL.md) · [subtitle-visual-qa](skills/subtitle-visual-qa/SKILL.md))를 읽을 수 있다. 실제 영상 계획 생성·수정·렌더는 상위 오케스트레이션으로 돌아간다.

## 4. 공통 계약

- 자연 공백을 보존해 실제 설치된 폰트로 조판한다. 폰트 바이너리를 역할 폴더에 무단 재배포하지 않고 OS 설치 폰트를 resolve한다.
- 측정·관찰·추론·제안·unknown을 구분한다. 프레임 표본을 전체 재생/청취로 승격하지 않는다.
- 현재 계획 해시에 대한 실제 사용자 승인 전 compile/preview/final export를 실행하지 않는다.
- 미지원 효과·데이터 누락·규칙 위반은 명확히 중단한다. 조용히 정적 대체하거나 전사를 지어내지 않는다.
- 새 출력 디렉터리, 원본 보존, 원본 오디오 정책 확인. 설치·ASR/TTS·유료 생성·글로벌 등록·게시 권한은 포함하지 않는다.
