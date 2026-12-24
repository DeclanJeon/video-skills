# 모델별 영상 프롬프트 조립 플레이북

프리프로덕션(`P1`–`P5`)의 구조화 산출물을 조합해 **모델 중립 8블록 정본 IR(`VPR-nn.md` + `.map.json`)**을 만들고, 이를 타깃 영상 모델별 최적 제출문(`.compiled.txt` + `.payload.json`)으로 컴파일하는 범용 운영 규격이다.

> **제출문 품질 필수:** 컷별 카메라·연기·효과음·대사·참조 역할을 갖춘 [씬 프롬프트 공식](scene-prompt-formula.md)을 적용한 뒤 제출한다.

## 1. 엔드투엔드 데이터 흐름

```text
00_brief/direction-brief.json · GPR.json · DIR/video-prompt-engineer.json
01_story/SCR.md (Dnnn 원문)
02_bible/CHR · WRD · LOC · ENV · LGT · CTY · SND · LOOK · DNT · WLD · DIRECTING_PLAN.json
04_board/index.csv · index-header.json · direction-packet-v1.json · sonic-dramaturgy-compile.json · MSC-*.map.json
            │
            ▼  video-preproduction-skills/scripts/prompt_assemble.py (plan | build)
06_prompt/VPR-nn.md + VPR-nn.map.json + batch.json  (정본 8블록 IR, L5 해시 고정)
            │
            ▼  video-preproduction-skills/scripts/prompt_lint.py (L1–L33, VPC01–VPC03)
            ▼  scripts/model_prompt_adapter.py compile --model <ID>
               (또는 scripts/generation_manifest.py freeze --model <ID>)
VPR-nn.<model>.compiled.txt + VPR-nn.<model>.payload.json
```

## 2. 모델별 최적 프롬프트 조합표 (FrameAtlas · 공식 문서 · 실전 QA5 반영)

| 모델 계열 | 대표 ID | 참조 슬롯 토큰 | 대사 · SFX 직렬화 | 네거티브 처리 | 길이·토큰 한도 (한글/CJK 1.6자/토큰) | 해상도 기본·권장 | 핵심 주의점 |
|---|---|---|---|---|---|---|---|
| **Seedance 2.6 / 2.5** | `seedance-2.6-flash`, `seedance-2.6`, `star-video2.6-flash`, `seedance-2.5` | `@image1`/`@video1`/`@audio1` (`reference_token_style: spaced` 시 `@Image 1`) | 비중국어 대사 `<화자>(@audio1)가 한국어로 말한다 {대사}` / 영문 `speaks in English: {dialogue}`; 현장음 `<빗소리>` | `inline_block` (유성: `no subtitles, no BGM`, 무음: `no subtitles, no audio` + B6 제거) | 5,000자 (작업 예산 3,000자); 2.6은 `20s`, 2.5는 `15s` | 2.6: `720p`/`1080p` (`720p` 최저 자동 선택), 2.5: `480p` | 멀티샷 `<1.0s` 리액션 샷 누락(`VPC01`), 캐릭터시트 분할 화면·이름표 노출 차단, 단샷 복수 카메라 무빙 회피(`VPC02`) |
| **Google Veo 3.1 / Flow** | `veo-3.1`, `veo-3`, `omni-1.2-flash` | `[Image 1]` / `[Video 1]` / `[Audio 1]` | `Dialogue:` / `Ambient:` / `SFX:` 구조화 (`generate_audio` 연동) | `positive_rewrite` (금지어 목록을 긍정 서술로 치환) | 1,024토큰 (`cjk_chars_per_token: 1.6` 적용 시 한글 약 1,638자) | `720p`/`1080p` | 영문 프롬프트 강권장, 무기/타격 안전 필터 엄격, `direction_compile.py` 영어 형제 절(`expression_en`, `light_en`, `extras_en`) 활용 |
| **Kling** | `kling-3.0`, `kling-2.6`, `kling-2.1`, `kling-2.0` | `<<<image_1>>>` / `<<<video_1>>>` / `<<<audio_1>>>` | 인라인 따옴표 대사 + 구조화 샷 리스트 | `separate_field` (`negative_prompt` 최대 2,500자) | 2,500자 | `480p`/`720p`/`1080p` | 멀티샷·액션 물리 우수; `flf2v` 시 `image_tail` 연동 |
| **Alibaba Wan / HappyWan** | `wan-3.0`, `wan-2.6`, `wan-2.2`, `happywan` | `Image 1` / `Video 1` / `Audio 1` (평문 설명) | 인라인 대사 + `dialogue_language` 기반 자연 발화·립싱크 문구 자동 보강 | Wan API: `separate_field`(최대 **500자** 클린 컷), HappyWan UI: `inline_block` | 현행 5,000자 / 2.6: 1,500자 / 2.2: 800자 / HappyWan 추정 2,500자(예산 2,200자) | `480p`/`720p`/`1080p` | `prompt_extend: false` 기본 유지(대사 의역·`Audio N` 드롭 방지) |
| **MiniMax Hailuo** | `hailuo-3`, `minimax-h3`, `hailuo-02` | `[Ref 1]` | 단일 샷 중심 인라인 | `positive_rewrite` | 2,000자 | `512p`/`768p`/`1080p` | 인라인 카메라 태그 `[Push in]`/`[Pan left]`/`[Truck right]`/`[Pedestal down]`/`[Shake]` 자동 삽입, 샷당 주 무빙 1개 |
| **Runway** | `runway-gen4.5`, `runway-gen4-turbo`, `runway-gen3-alpha` | `Reference Image 1` | `separate_only` (대사 인용 제거→무음 입다묾 비트 변환) | `positive_rewrite` | **1,000자(UTF-16)** | `720p` | `photorealistic`/`hyper-realistic`/`4K`/`8K` 버즈워드 자동 제거, `i2v`에서 정적 피사체/배경 재서술 금지 |
| **Luma** | `luma-uni-1`, `luma-ray-3`, `luma-ray-2` | `Keyframe 1` (`frame0`/`frame1`) | `separate_only` (무음 비트 변환) | `positive_rewrite` | 추정 2,000자 | `540p`/`720p`/`1080p` | 자연어 동작·시작/끝 키프레임 앵커 중심 |
| **Generic (미선택)** | `generic` | `Image 1` / `Video 1` / `Audio 1` | 인라인 따옴표 대사 | `inline_block` | 정책 상한 2,500자 (예산 2,000자) | `draft`/`480p` | 핵심 규칙(참조·캐스트·사운드·제외) 선배치, 모델 확정 후 재컴파일 |

> **지원 종료 모델 안내:** `openai_sora` (`sora-2-pro`, `sora-2`)는 2026-09-24 API 종료로 `deprecated: true` 표기되어 `compare`/`route` 추천 순위에서 감점(`-50`)된다.

## 3. 하우스 정책 가드 (가이드와 충돌 시 우선 적용)

1. **BGM/OST 생성 금지 (`L21`) · 나레이션 분리 (`DES-76`)**: 영상 모델 프롬프트에는 비다이제틱 음악 지시를 넣지 않고 `no BGM` / `no background music/score`를 유지하며, `NAR`(나레이션) 대사는 `06_prompt/narration-plan-v1.json`으로 분리해 **프로덕션 Wave 2**(`scripts/production_audio_assets.py`)에서 AI 합성하고, 포스트프로덕션은 `48kHz` 믹싱·덕킹만 담당한다(DES-77). 단, **참조 음악이 주어지면** `music_rhythm_ref`(`excludes: [bgm]`) 및 BPM·비트 싱크 리듬 지시로 프롬프트 템포를 맞춘다.
2. **자막 생성 금지 (`L7`)**: `【3일 뒤】` 같은 화면 자막 지시를 영상 모델에 넣지 않고 `no subtitles`를 강제한다. 자막은 포스트(`libass`)에서 정본으로 합성한다.
3. **30초 이상 영상 분할 (`DES-07 §4`)**: 모델 단일 생성 상한(`Seedance 2.6` = `20s`, `2.5` = `15s`, `Veo` = `8s`, `Kling` = `10s`)을 넘는 작품은 `prompt_assemble.py`로 대사 경계(`Dnnn`)가 잘리지 않게 복수 `GEN`으로 분할한다.
4. **캐릭터시트 자체 노출 차단**: `attach: character_sheet` 또는 `sheet` 역할 참조는 `character sheet grid, multiple poses, text labels` (`캐릭터시트 분할 격자, 다중 포즈, 이름표 글자`)를 자동으로 제외 목록에 붙인다.
5. **네이티브 오디오 기본값 & 무음 영상 절대 금지 (`DES-76`, `VPC07`, `NSV01`–`NSV04`)**: 특별한 지시가 없으면 캐릭터 보이스·대사·컷별 `SFX`/`VFX` 효과음·호흡·리듬은 모두 프로덕션 영상 생성 시 함께(`audio_path="native"`) 생성하며, `NAR` 구간 컷에서도 호흡·룸톤·물리 효과음을 `Sound:` 줄로 유지한다. `non_silent_enforced=true` 패킷은 `silent`/`no audio` 지시를 차단하며 어떤 영상도 무음으로 추출하지 않는다.

## 조건부 입력 패러다임 & 실행 토폴로지 (2축 분리)

프롬프트 문체와 호출 구조는 **① 조건부 입력 패러다임(컷/GEN 단위)** 과 **② 실행 토폴로지(호스트 단위)** 두 축으로 분리해 자동 감지·라우팅한다.

### 1. 조건부 입력 패러다임 (`scripts/paradigm_router.py`)

| 패러다임 | 입력 구속 | 프롬프트 문체 (`paradigm_style`) | 핵심 규칙 |
|---|---|---|---|
| `t2v` | 텍스트만 | `t2v_full` | 외형·배경·조명·동작·카메라·사운드 전부 기술 |
| `i2v` | 첫 프레임 1장 | `delta_motion` | 정적 외형/배경 재묘사를 줄이고 **동작 변화·카메라·도착 `end_state`** 에 집중. 가독성 텍스트/UI/소품 인서트 컷은 멀티샷 `r2v`에서 자동 격리 |
| `flf2v` | 첫 프레임 + 끝 프레임 | `transition_bridge` | `B3`/`B4` 정적 묘사 축약/제거 후 **시작 프레임 → 물리적 움직임·카메라 궤적 → 끝 프레임 안착** 브리지로 컴파일. 동일 비율 필수(`VPC04`), 단일 연속 공간 권장(`VPC05`) |
| `keyframe_multi` | 정렬된 키프레임 3~4장 | `keyframe_sequence` | `[Keyframe 1 -> Keyframe 2 -> ...]` 순서로 비트 간 연결 |
| `r2v` | 다중 캐릭터/장소/소품/음성 참조 | `multishot_director` | 8블록 역할 잠금 + 단일 `LOC` 순도 유지 + 초단위 멀티샷 타임라인 |
| `video_edit` | 구동 영상 / 프리비즈 플레이트 | `skin_and_sync` | 원본 모션과 충돌하는 카메라 무빙 억제, 재질·조명·싱크 중심 |
| `video_extend` | 직전 테이크 끝 운동량 | `continuation_delta` | 직전 행동 반복 금지, 운동량·시선 연속 승계 |

- **공유 경계 키프레임(`Cut N Out == Cut N+1 In`)**: 연속 체이닝 컷(`continuous_action`·`angle_change`·`reaction`·`spatial_move`)이 같은 장소에서 이어질 때, 다음 컷의 오프닝 패널을 직전 컷의 `end_frame`(`shared_next_panel`)으로 재사용해 P5 패널 추가 생성 없이 `flf2v` 연속성을 확보한다. 비연속 전환 컷은 P5 계획에 `Snn-Cnn-END` 도착 패널을 별도로 요구한다(`keyframe-plan-v1.json`).

### 2. 실행 토폴로지 & 호스트 레시피 (`references/host-recipes/*.yaml` · `scripts/canvas_graph.py`)

| 호스트 레시피 | 토폴로지 | 바인딩/모드 매핑 | 핵심 제약 |
|---|---|---|---|
| `dreamina_canvas` | `node_canvas` | `{{node:<id>}}` 인라인 + `--ref node:<id>` (`first_last_frame`, `m2v`, `t2v`) | `flf2v`에 Element 노드 금지, Text 노드 인라인 금지(`VPC06`), `t2v`에 참조 금지, `node:<id>` 우선 |
| `newtake_canvas` | `node_canvas` | `port_edge` (`frames2video`, `mixed2video`, `text2video`, `switch`) | 1초 퀀타(3~20s), GEN별 `switch` 노드 생성 |
| `gemflow_flow` | `flat_call` | `@` 멘션 / `/animate` 첫·끝 프레임 / Ingredients / Extend | 공용 `default` 프로젝트 금지, 프로젝트 Memory 격리 |
| `elevenlabs_flow` | `node_canvas` | `port_edge` (`video_t2v`, `video_i2v`, `video_flf`, `video_refs`) | `flf2v` 비율 일치 필수 |
| `comfyui_graph` | `node_canvas` | `port_edge` (`LoadImage` → `FirstLastFrameToVideo` / `ReferenceToVideo` → `SaveVideo`) | `flf2v` 비율 일치 필수 |
| `standard_api` | `flat_call` | 방언별 슬롯(`@image1`, `<<<image_1>>>`, `[Image 1]`) + REST/SDK 파라미터 | Kling `image_tail`, Wan `first_frame_url`/`last_frame_url`, Luma `keyframes`, Runway `promptImage` |

### 3. 빠른 실행

```bash
python3 scripts/paradigm_router.py detect --model seedance-2.6-flash --host dreamina_canvas --json
python3 scripts/paradigm_router.py plan --project <ROOT> --model seedance-2.6-flash --host dreamina_canvas --preprod --write --json
python3 video-preproduction-skills/scripts/prompt_assemble.py build --project <ROOT> --model seedance-2.6-flash --host dreamina_canvas --emit-canvas-graph
python3 scripts/canvas_graph.py transpile --graph <ROOT>/06_prompt/canvas-graph-v1.json --out <ROOT>/06_prompt/dreamina_canvas.transpiled.json
```
