# 오픈소스 영상편집·모션 스킬 리서치 통합 (02 — DES-84)

> **목적:** `video-postproduction-skills`의 빈약했던 부서별 실무 편집 크래프트(`picture-editor`, `motion-compositor`, `color-finisher`, `sound-editor-mixer`, `finishing-operator`, `postproduction-qa`, `postproduction-supervisor`)와 실행 연산(`postproduction/edit_ops.py`)을 검증된 퍼미시브 오픈소스·오픈 디자인 자료에서 증류해 보강한다.
> **불변 경계:** `DES-76`/`DES-77`의 **순수 비생성 후반작업**(외부 생성형 AI 호출 0건, Wave 1 영상 + Wave 2 AI 음성/BGM/SFX 수령 후 로컬 편집·합성·그레이딩·48kHz 믹싱·QA·납품) 및 `NSV01`–`NSV04` 비무음 원칙을 그대로 유지한다.

## 1. 조사 대상 저장소 및 라이선스·출처 표

| 저장소 / 표준 | 라이선스 | 핵심 채택 내용 | 비고 / 표기 |
|---|---|---|---|
| `kajisho5/ffmpeg-skill` | `MIT` | `probe → lossless → plan → chain → check → verify → look` 워크플로, BT.601→BT.709·알파·VFR·HDR/Log 함정, 디바이스별 소스 매트릭스, 콘택트 시트 시각 QA | `references/gotchas.md`, `references/devices.md`, `references/flags.md` |
| `LottieFiles/motion-design-skill` | `MIT` | 요소별 듀레이션·거리 스케일링, Enter/Exit 비대칭(`65–75%`), MD3/Apple/Bounce/Elastic cubic-bezier, 스프링 stiffness/damping, stagger `<500ms`, overshoot 예산 | `reference/timing-easing-tables.md` |
| `iamaanahmad/agents-video-editing-skills` | `MIT` | FFmpeg 트리밍/조인/속도/CRF 테이블, 오디오 믹스·덕킹·라우드니스, 멀티플랫폼 인코딩 가이드라인, QA 통과 기준 | `ffmpeg-essentials`, `audio-mixing`, `video-qa`, `platform-export` |
| `social-media-skills/video-editing-skill` | `MIT` | `youtube`/`tight`/`podcast` 무음·멈춤 축소 스타일 표, 말더듬/재시도(`stutter`/`retake`) 제거 및 마지막 테이크 유지, 필러 고립 가드 | `references/editing-rules.md` |
| `Vincentwei1021/video-shotcraft` | `Apache-2.0` | 디자인 시스템 토큰 재스킨, 샷 레시피 카드, 비트 싱크·SFX 프레임 고정 | `SKILL.md` |
| `vidmoat/skills` | `Apache-2.0` (코드) / `CC-BY-4.0` (문서) | J/L컷 분리 규칙·핸들 제약, Walter Murch 우선순위 기반 페이싱·안티 메트로놈, 3-way Lift/Gamma/Gain 그레이딩, 타이밍 기반 덕킹 vs 사이드체인, 읽기 유지 공식, 8종 인서트 컴포넌트, 스피드 램프 소스 시간 적분, 심리스 루프 | **[CC-BY-4.0 저작자 표시 필수]** — 아래 §2 참조 |
| `AcademySoftwareFoundation/OpenTimelineIO` | `Apache-2.0` | NLE 교환 포맷(`.otio`) 라운드트립 | `export_otio` 기구현 |
| `WyattBlue/auto-editor` | `Unlicense` | 오디오 무음 기반 자동 컷 후보 제안 개념 | `detect_silences` 제안형 설계 |
| `Breakthrough/PySceneDetect` | `BSD-3-Clause` | 씬 경계·하드컷 탐지 개념 | `suggest_trims` 보강 참고 |

## 2. `CC-BY-4.0` 저작자 표시 및 변경 고지

본 패키지의 `picture-editor/references/`, `motion-compositor/references/`, `color-finisher/references/`, `sound-editor-mixer/references/` 내 일부 편집 크래프트 원칙(J/L컷 분리·핸들 규칙, 포맷별 샷 길이 중앙값, 8종 인서트 컴포넌트, 읽기 유지 시간 공식, 3-way Lift/Gamma/Gain 수치 예시, 스피드 램프 적분 규칙, 타이밍 기반 덕킹 수식 개념)은 **`vidmoat/skills`** (https://github.com/vidmoat/skills, 텍스트 `CC-BY-4.0`: https://creativecommons.org/licenses/by/4.0/, 코드 `Apache-2.0`)에서 참고·번안하고, `DES-30`/`DES-31`/`DES-32`/`DES-33`/`DES-40`/`DES-68`/`DES-76`/`DES-77` 한국어 파이프라인 계약에 맞게 재구성·수정했다. 원문의 특정 SaaS/MCP 명령어(`setColor`, `designInserts`, `agentWorkspace` 등)는 로컬 FFmpeg 및 `video-postproduction-skills` 실행 연산(`postproduction/edit_ops.py`, `finish_ops.py`)으로 치환했다.

## 3. 역할 및 실행 연산 매핑

| 부서 / 모듈 | 신규 레퍼런스 및 반영 사항 |
|---|---|
| `picture-editor` | [editorial-craft-and-pacing.md](../../picture-editor/references/editorial-craft-and-pacing.md), [split-edits-dead-air-and-broll.md](../../picture-editor/references/split-edits-dead-air-and-broll.md) |
| `motion-compositor` | [motion-choreography-and-easing.md](../../motion-compositor/references/motion-choreography-and-easing.md), [inserts-overlays-and-alpha-compositing.md](../../motion-compositor/references/inserts-overlays-and-alpha-compositing.md) |
| `color-finisher` | [color-pipeline-looks-and-hdr.md](../../color-finisher/references/color-pipeline-looks-and-hdr.md) |
| `sound-editor-mixer` | [ducking-cleanup-and-mastering-ffmpeg.md](../../sound-editor-mixer/references/ducking-cleanup-and-mastering-ffmpeg.md) |
| `finishing-operator` | [post-chain-and-interchange.md](../../finishing-operator/references/post-chain-and-interchange.md) |
| `postproduction-qa` | [technical-visual-and-listening-qc.md](../../postproduction-qa/references/technical-visual-and-listening-qc.md) |
| `postproduction/edit_ops.py` | `detect_silences`, `duck_music`, `speed_ramp`, `overlay_pip`, `color_balance_grade`, `tonemap_hdr_to_sdr`, `render_contact_sheet` |

## 4. `[craft-convention]` vs 검증 규격 구분 원칙

- **`[verified-spec]`**: `EBU R128` / `ITU-R BS.1770-4` 라우드니스 측정법, YouTube 업로드 Closed GOP(`0.5s`, B-frame 2), `BT.709` 매트릭스 태그, `NSV01`–`NSV04` 비무음 계약.
- **`[craft-convention]`**: 포맷별 평균 샷 길이, 멈춤 유지 시간(`youtube`/`tight`/`podcast`), 읽기 유지 공식(`0.6 + 0.25×단어수`), easing/spring 표, 컬러 룩 예시값. 프로젝트 승인 브리프나 `DES-30`/`DES-31`/`DES-40` 계약이 있으면 그 값이 우선한다.
- **`PROFILES` 불변성**: `postproduction/finish_ops.py`의 `PROFILES` 5종 키(`youtube_1080p`, `shorts_vertical`, `reels_vertical`, `tiktok_vertical`, `master_prores`)는 `07-delivery-profiles.md`와 테스트 계약으로 고정되어 있다. 추가 플랫폼 레시피(4:5 피드, X, LinkedIn, WebM VP9/Opus, 방송 `-23 LUFS`)는 `post-chain-and-interchange.md`의 `[guidance]`로 분리해 문서화한다.
