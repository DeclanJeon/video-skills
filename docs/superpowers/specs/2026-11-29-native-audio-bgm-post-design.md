# Native Audio Priority, Fallback, and Postproduction-Owned BGM/OST Architecture Design

**Date:** 2026-11-29  
**Status:** Design Specification (pre-implementation; based on `survey-01`–`survey-04`)  
**Scope:** `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills` (`SKILL.md`, `references/`, `video-preproduction-skills/`, `video-production-skills/`, `video-postproduction-skills/`)

---

## 0. 배경·현황 요약 (실측 근거)

`survey-01`~`survey-04` 실측 조사로 확인된 현재 아키텍처의 사실과 구조적 공백은 다음과 같다.

1. **오디오 경로 분기 및 모델 판정 (`native` / `separate` 이분법, `hybrid` 부재)**
   - `video-preproduction-skills/scripts/cp2/model_facts.py:3, 26-29`: `REQUIRED = ('max_duration_s', 'aspects')`만 제출 차단 필수 키로 두고, `initial_audio_path()`는 `native_audio`가 `verified` & `True`이면 `'native'`, 그 외(`false`/`unverified`/`expired`)는 모두 `'separate'`를 반환한다. `hybrid` 분기나 `dialogue_languages`·음성 참조 판정은 없다.
   - `video-preproduction-skills/docs/design/07-video-prompt-spec.md:187-196` (§9): `index-header.json`의 `audio_path`는 `native` 또는 `separate`만 정의한다.
   - `video-preproduction-skills/scripts/index_lint.py:131-133, 157-158`: `audio_path` 누락만 `IX07`로 검사하고, `--stage prompt`에서 `audio_path == 'separate'`일 때 `audio_prompt`(`APR-nn`) 필수를 검사할 뿐(`IX01`), `audio_path` 허용 enum이나 `model_facts`와의 일치 여부는 검증하지 않는다.
   - `video-preproduction-skills/scripts/prompt_lint.py:341-352`: `L15`는 `audio_path == 'separate'`일 때만 B6의 대사 원생 생성 문구를 차단하고, `L10`은 `max_duration_s`·`aspects`만 확인한다.
2. **BGM/OST 영상 프롬프트 유입 허용 및 차단 린트 부재**
   - `video-preproduction-skills/docs/design/07-video-prompt-spec.md:53, 73, 193`: B6 템플릿에 `<음악·효과음·내레이션 방침>` 슬롯이 있고, `native` 경로 표(`L193`)는 B6에 `"음악 방침 전부"`를 기재하도록 안내한다. `03-artifact-index.md:33`과 `sound-designer/assets/APR-template.md:7`에도 `#music` 슬롯이 열려 있다.
   - `video-preproduction-skills/scripts/prompt_lint.py:1-395`, `index_lint.py:1-224`: BGM/OST/음악 생성 요청을 차단하는 린트 규칙이 전혀 없다. 오히려 `tests/test_prompt_lint.py:220-224`는 `B6='Music follows the final frame of shot 1.'`가 경고 없이 통과함을 테스트하고 있다.
3. **캐릭터 목소리 참조(Voice / Speaking-Video Reference) 규약 부재**
   - `03-artifact-index.md:18, 24, 110` 및 `character-designer/assets/CHR-template.md:13-15`에는 `CHR-nn#voice-identity`와 `VOC-nn` 텍스트 서술 핀(`index_lint.py:183-184`)만 존재한다.
   - `model-facts/_schema.md:13`은 `reference_images_max`만 정의하고, `VPR-map-template.json:26`의 `references`는 이미지/셀 참조만 상정한다. `video-production-skills/production/upstream.py:17-19, 65-68`에는 `Speech.voice_artifact_id`는 있으나 `Character` 단위 음성·발화 영상 참조 슬롯과 전 클립 동일 참조 강제 규칙이 없다.
4. **프로덕션 커버리지·혼합 오디오·스키마 제약**
   - `video-production-skills/schemas/*.schema.json` 12종(모두 `additionalProperties: false`)에 `audio_mode`·`audio_path`·`post_deferred`·`bgm` 필드가 없다(`Clip.audio_required`, `Capability.audio`, `ApprovedConfig.audio_requested`, `Take.has_audio`, `Playback.audio_listened` 불리언만 존재).
   - `production/upstream.py:111-138` (`derive_coverage`)는 `shot.audio_cue_ids`와 `shot.speech` 전부를 무조건 `modality="audio"` `Requirement`로 생성하고, `derive_asset_uses`(`L191-202`)·`verify_scope`(`L261-265`)·`approval.py:15-17`·`bindings.py:25-27`가 이를 영상 생성 클립의 `capability.audio == True` 및 `Take.has_audio == True` 요구로 직결시킨다.
   - `production/render.py:66-68`은 배치 내 모든 클립의 `(p.width, p.height, p.fps, p.has_audio)` 일치를 강제해 유음(`has_audio=True`)과 무음(`has_audio=False`) 클립 혼재를 `ContractError("conform", ...)`로 전면 차단한다. `production/quality.py:67-69`는 프레임 길이와 `has_audio`/`audio_listened` 불리언만 검사하고 대사 중간 절단이나 무음 서사 검수(`DES-14`) 구조화 필드가 없다.
5. **포스트프로덕션 BGM/OST·큐시트·권리·유음 영상 믹싱 공백**
   - `video-postproduction-skills/sound-editor-mixer/SKILL.md:17-18`에 원칙만 있고 BGM 설계·소싱·큐시트·덕킹/루프/트림 절차와 스키마가 없다. `backends/sound_models.py:15-37`의 `SoundCue`는 `(id, stem_id, at_sample, gain_db)`만 가지며, `backends/sound_readback.py:30-32`와 `backends/soundcraft.py:82-83`이 전체 스템 무트리밍 배치(`offset=0`, `length=stem.sample_count`)만 허용한다.
   - `backends/soundcraft.py:69-70`이 `if picture.has_audio: raise ContractError("picture", "initial picture reference must be silent...")`로 **유음(`native`) 영상 위에 BGM/SFX를 믹스하는 경로를 차단**하고, `backends/finishing_native.py:49-58`·`backends/finishing_audio.py:30-58`은 단일 `mix.wav` 결합·파형 비교만 지원한다.
   - `delivery_attribution.py:38-42`의 `attribution_records()`는 `Tool.EFFECTCRAFT`의 `TextRecipe`만 수집하므로 오디오/BGM 크레딧·라이선스가 `records/attribution.json`에 수집되지 않는다.
   - `caption-direction/assets/caption_design/selector.py:45` *(미커밋 수정본)*가 이미 `audio_mode: Literal["vo", "silent"]`를 사용 중이므로, 파이프라인 전체 오디오 경로 필드명은 기존 `audio_path`를 유지해 충돌을 피해야 한다.
6. **테스트 기준선 및 하위호환 현황 (`survey-04`)**
   - 3개 패키지 기준선(`PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider`): `video-preproduction-skills` **273 passed**, `video-production-skills` **154 passed**, `video-postproduction-skills` **439 passed** = **총 866 passed, 0 failed, 0 skipped**.
   - `video-skills` 저장소 내부 `EP01` 산출물은 **0건(`NO_EP01_IN_VIDEO_SKILLS`)**이며, 기존 `separate` 픽스처(`ex02-gen-split`, `synthetic-silent-20s`, `video-production-skills/examples/*.json`, `provided_separate` 스템 테스트)가 다수 존재한다.

---

## 1. 3원칙 정의

### 1.1 공용 오디오 실행 경로 모델 (`audio_path`)
전 단계(오케스트레이터·프리·프로·포스트)의 오디오 실행 경로 식별자는 기존 프리프로덕션 정본 키인 **`audio_path`** 를 채택하고 값을 3종으로 확장한다(무대사 작품은 `audio_path`에 더해 컷/작품 수준 무발화 플래그로 구분).

| `audio_path` 값 | 정의 | 영상 모델 내부 생성 | 별도 생성/포스트 믹싱 | BGM/OST 소유 |
|---|---|---|---|---|
| `native` | 원생 오디오 우선 경로 (기본 목표) | 대사 + 비언어 발성 + SFX + 현장 AMB | 없음 (단, 포스트에서 BGM/OST 및 최종 라우드니스 합성) | **포스트 전담** |
| `hybrid` | 혼합 경로 (`hybrid_sfx_native` 또는 `hybrid_cut_level`) | 일부 컷 대사+SFX 또는 전 컷 SFX/AMB만 네이티브 | 미지원/실패 컷의 대사(TTS/녹음) 또는 보충 SFX 별도 생성·믹싱 | **포스트 전담** |
| `separate` | 분리 오디오 경로 (하위호환 및 전면 fallback) | 무음 영상 생성 (`has_audio=False` 또는 오디오 트랙 미사용) | 대사(TTS/녹음) + SFX + AMB 별도 생성·실측 후 믹싱 | **포스트 전담** |

- **결정 단위**: 프로젝트 기본 경로는 `index-header.json`의 `audio_path`(`"native" | "separate" | "hybrid"`)로 선언하고, `hybrid`일 때만 컷/클립 단위 `cut_audio_path` (`"native" | "separate" | "silent"`)를 `index.csv`와 프로덕션 `Clip`에 명시한다.
- **네이밍 충돌 회피**: `video-postproduction-skills/caption-direction/`의 `ProductionKit.audio_mode: Literal["vo", "silent"]`(`selector.py:45`)는 자막 프리셋 라우팅용 로컬 필드로 그대로 보존하고, 파이프라인 오디오 실행 모드는 전 영역에서 `audio_path`로 통일한다.

---

### 1.2 원칙 A (`native` 우선 + 캐릭터 목소리/발화영상 참조 결속 규약)

#### A-1. 발동 조건
다음 3가지가 모두 충족되면 프로젝트(또는 해당 컷)의 기본 `audio_path`는 `native`로 결정한다.
1. `model_facts`의 `native_audio`가 `effective_status == "verified"`이고 `value is True`.
2. 작품에 대사가 있는 경우 `model_facts.dialogue_languages`가 `effective_status == "verified"`이고 작품의 `dialogue_language`가 목록에 포함됨.
3. 캐릭터 목소리 참조가 필요한 다중 클립/다중 컷 대사극에서, 모델이 음성/발화영상 참조를 지원하거나(`voice_reference.supported == True` 또는 `speech_video_reference.supported == True`), 미지원 모델인 경우 §1.3 파일럿 실험에서 음색 일관성 PASS를 획득함.

- **생성 범위**: `native` 모드에서는 **대사(`Dnnn`) + 비언어음(호흡·삼킴·울음) + 동작 SFX + 현장 룸톤/AMB**를 영상 모델 내부에서 동시 생성한다. `BGM/OST`는 §1.4 원칙 C에 따라 금지한다.

#### A-2. 캐릭터 목소리·발화영상 참조 결속 규약
동일 캐릭터가 여러 `GEN`/`VPR`/`Clip`에 나뉘어 생성될 때 음색이 바뀌지 않도록 4계층 결속 규약을 둔다.

1. **바이블·원장 등록 계층 (P2/선행 자산)**:
   - 텍스트 정본: `CHR-nn#voice-identity` + `VOC-nn` (음역·질감·말투·금지 사투리 등).
   - 물리 참조 자산(`REF-*` 기존 가변 tail 문법 재사용, `cp2/ids.py:47`):
     - **음성 샘플 참조 (`REF-CHR-nn-voice`)**: 무배경음(clean dry) 5~15초 내외 WAV/FLAC 또는 모델 허용 오디오 파일.
     - **발화 영상 참조 (`REF-CHR-nn-speech-video`)**: 동일 캐릭터의 정면/준정면 발화 클립 MP4(입·얼굴 정체성 + 목표 음색이 결합된 짧은 레퍼런스 영상, 이전 승인 테이크 또는 전용 보이스 테스트 클립 재사용 가능).
   - 권리·동의 게이트: 모든 실존 성우/배우 음성 또는 복제 소스는 `REF-CHR-nn-voice-rights` (`rights_status="cleared"`, 상업·AI 컨디셔닝 동의 범위 명시)를 먼저 등록하고 미디어가 이를 `consumes`로 소비한다(`DES-11 §3` 순서 준수). 미승인 음성 클론은 금지한다.
2. **모델 사실 스키마 계층 (`model-facts/_schema.md`)**:
   - 신규 `facts` 필드:
     - `voice_reference`: `{"value": {"supported": false, "formats": [], "max_per_request": 0, "min_s": null, "max_s": null}, "status": "unverified"}`
     - `speech_video_reference`: `{"value": {"supported": false, "formats": [], "max_per_request": 0, "min_s": null, "max_s": null}, "status": "unverified"}`
     - `max_dialogue_s`: `{"value": null, "status": "unverified"}` (단일 생성 내 안정적 발화 유지 상한 초)
3. **프롬프트·사이드카·프로덕션 바인딩 계층**:
   - `index.csv`: 기존 `voice` 열(`VOC-nn@vN`)에 더해 선택/조건부 열 `voice_ref`(`REF-CHR-nn-voice@vN` 또는 `REF-CHR-nn-speech-video@vN` 또는 `none(이유)`)을 둔다. `audio_path`가 `native`이고 모델이 음성/발화영상 참조를 지원하며 해당 컷에 대사가 있으면 `voice_ref`는 필수다.
   - `VPR-nn.map.json`: `sources.B3`에 `VOC-nn@vN`을 유지하고, `voice_references` 맵(`{"CHR-01": {"kind": "voice_sample" | "speech_video", "ref": "REF-CHR-01-voice@v1", "sha256": "..."}}`)을 신설한다.
   - `video-production-skills`: `Upstream`의 `Character`에 `voice_reference_asset_id: str | None = None`, `speech_video_reference_asset_id: str | None = None`를 추가해 `derive_asset_uses`가 `role="voice_sample" | "speech_video"`, `modality="audio" | "video"`로 `AssetUse`를 도출하고 `Clip.assets`/`bindings`에 결속한다.
4. **전 클립 동일 참조 강제 규칙**:
   - 동일 프로젝트에서 동일 `CHR-nn`이 2개 이상의 `VPR`/`GEN` 또는 `Clip`에서 발화할 때:
     - `prompt_batch_check.py` (규칙 `PBG05` 신설): 모든 패킷에 걸쳐 동일 `speaker` ID가 가리키는 `voice_references[speaker]`(ref ID와 `sha256`)가 **전 패킷 동일**해야 통과한다.
     - `production/contracts.py` (`validate_batch`): 동일 `character_id`를 참조하는 모든 클립의 `voice_sample`/`speech_video` 핀과 `sha256`이 불일치하면 `ContractError("reference", ...)`로 차단한다.
     - 예외: 작중 인물의 연령 변화·변조(예: 전화기/확성기/변신)가 `SCR`과 `RUL`로 명시 승인된 경우만 새 `CHR`/`VOC` 상태 또는 `RUL` 예외 핀을 허용한다.

---

### 1.3 원칙 B (`separate` / `hybrid` fallback 전이 조건)

`native`를 기본 목표로 하되, 아래 조건 중 하나라도 발생하면 `separate` 또는 `hybrid`로 명시적 전이한다. 임의 전환이나 조용한 무음 대체는 금지한다(`DES-13 §4`, `phase-contract.md:15`).

| 전이 트리거 | 판정 입력 및 기준 | 실험 방법·합격 기준 (해당 시) | 전이 대상 | 결정 주체·기록 위치 | 되돌림·후속 처리 |
|---|---|---|---|---|---|
| **T1. 모델 원생 대사 미지원 / 미확인 / 만료** | `model_facts.native_audio`가 `false`, `unverified`, `expired` | 문서 확인 또는 `EXP-` 1회 테스트 | `separate` (모델이 SFX 네이티브만 `verified`면 `hybrid_sfx_native` 선택 가능) | P2 `sound-designer` 제안 → `production-director` `index-header.json` 확정 + `RUL` | `APR-nn` 작성 → 승인 후 선행 음성 생성·실측 → `AD` 시간표 보정 → `VPR` |
| **T2. 작품 언어 미지원** | `dialogue_language`가 `model_facts.dialogue_languages`에 없음(또는 `unverified`) | — | `separate` 또는 `hybrid_sfx_native` | `production-director` (`RUL` + `index-header.json`) | 위와 동일 |
| **T3. 언어/발음·립싱크 파일럿 실험 실패** | `DES-13 §5` 시험 생성 테이크 1~2건 (`ExecutionSafety.pilot_result`) | **방법**: 대표 발화 컷 1~2개 생성 후 전구간 독립 청취(`human_listening`). **합격 기준**: 원문 대사 100% 가청·누락/치환/기괴 발음 0건, 화자 혼선 0건, 립싱크 오차 허용(`+45ms ~ -125ms` 이내) | `separate` 또는 `hybrid_sfx_native`(대사만 별도 TTS/녹음) | `take-reviewer`/`production-qa` `REVISE` → `production-director` `RUL` 및 프로덕션 `ScopeGrant` | 기존 `VPR`/`GEN` `stale` 전파, `APR` 생성·실측, `index-header.json` 및 `ExecutionSafety.pilot_result` 갱신 |
| **T4. 성우 음색 일관성 실험 실패** | 동일 화자 2컷 이상 비교 파일럿 (특히 `voice_reference` 미지원 모델) | **방법**: 동일 캐릭터 연속 2컷(또는 1컷 + 1리버스컷) 생성 후 A/B 청취 비교. **합격 기준**: 화자 음역·질감·말투 연속성 유지, 성별/연령대 급변 0건 | `separate` 또는 `hybrid`(기준 화자만/전 화자 별도 TTS+립싱크 or 오프스크린) | `continuity-reviewer`/`production-qa` → `production-director` `RUL` + `ScopeGrant` | 영향 컷 `audio_path` 전환, `ScopeGrant`로 coverage/asset 변경 승인 |
| **T5. 컷 특성상 부분 혼합 필요** | 컷별 발화/비발화·오프스크린 내레이션·고난도 다화자 동시 발화(`overlap`) | 컷 단위 판정 (`onscreen: false` 내레이션 컷, 2인 이상 동시 대사 겹침 컷 등) | `hybrid_cut_level` (해당 컷만 `separate`, 나머지 컷 `native`, 인서트 `silent`) | `sound-designer`·`assistant-director` P3 합의 → `production-director` 확정 | 프로덕션 `Clip.audio_path` 컷별 지정, `render.py` 무음 conform 적용 |

- **원복(되돌림) 조건**: 모델 업그레이드/문서 갱신으로 `model_facts`가 `verified: true`가 되고 새 파일럿(`pilot_result`)을 PASS한 경우에만, 아직 실제 생성에 착수하지 않은 미고정 클립에 한해 `production-director`의 `RUL` 및 `ScopeGrant` 승인을 거쳐 `native`로 복귀할 수 있다. 이미 `approved`된 `separate` 테이크가 있는 컷은 덮어쓰지 않는다.

---

### 1.4 원칙 C (BGM/OST 전 경로 영상 생성 금지 · 포스트프로덕션 전담)

1. **전 경로 생성 금지**: `audio_path`가 `native`, `separate`, `hybrid` 어느 경우든 영상 생성 프롬프트(`VPR` B1~B8)와 영상 단계 오디오 생성(`APR`의 `generation_input`)에는 **비배경음악(non-diegetic) BGM/OST 생성 지시를 넣지 않는다**.
2. **`use_stage` 강제**: `SND`, `audio-source-manifest-template.csv`, `CNT.layers.sound.cues`에 등록되는 모든 `MUS-nn`(BGM/OST) 큐는 **`use_stage = "post_only"`** 로 강제한다. (`generation_input` 지정 금지, `index_lint` 차단).
3. **역할 분리**:
   - **프리프로덕션 (`sound-designer`)**: P2/P3에서 BGM/OST의 *서사적 기능·진입/퇴장 지점·대사 회피/덕킹 의도·금지 사항*을 `SND`와 `CNT.layers.sound.cues`에 설계하고(필요 시 스톡 후보 탐색·권리 확인·파일 확보까지 수행 가능), `post_only` 핀으로 인계한다. 단, 영상 프롬프트(`VPR`)나 프로덕션 영상 생성(`generation-operator`)에는 전달하지 않는다.
   - **프로덕션 (`video-production-skills`)**: `post_deferred`(`use_stage == "post_only"`) BGM/OST 큐를 영상 생성 `modality="audio"` 요구에서 제외하고, 메타데이터(`post_deferred_cues`)만 `Handoff`로 포스트에 전달한다.
   - **포스트프로덕션 (`video-postproduction-skills`)**: 확정된 편집 컷(`picture lock`) 길이에 맞춰 BGM/OST 최종 선곡/소싱(또는 승인된 생성 요청), 큐시트 확정, 권리·Content ID·크레딧 기록, 트림·루프·페이드·대사 위 덕킹 믹싱, `DX`/`MX`/`FX` 버스 및 최종 `LUFS`/True Peak 검수를 전담한다.

---

## 2. 파일별 수정 계획표

> 표기: 각 행의 `현재 상태`는 `survey-01`~`survey-04`에서 직접 확인한 `경로:줄` 근거를 인용한다.

### 2.1 오케스트레이터 (`video-skills` 루트)

| 파일 경로 | 현재 상태 (경로:줄) | 변경 내용 | 신규 필드·함수·에러 코드 | 영향 테스트 |
|---|---|---|---|---|
| `SKILL.md` | `L19`(짜집기 쇼츠), `L35`(별도 오디오 선행 작업만 언급), `L37`(장비 콜시트), `L43`(원장 분리) | ① 오디오 3원칙(`native` 우선·참조 결속, `separate`/`hybrid` fallback, BGM/OST 포스트 전담) 라우팅 원칙 명시. ② `L35` "별도 오디오 경로"를 fallback(`separate`/`hybrid`) 전이 시에만 선행 음성 작업 배정하도록 한정. ③ `suno-music` 등 음악 생성은 포스트 전담 범위임을 명시 | — | 문서 구조/링크 검증 |
| `references/phase-contract.md` | `L13-17`(QA4 전 `separate` 선행 작업만 기술), `L19-21`(사운드 소스 인계), `L28-31`(projection `speech[].id`, `audio_cue_ids`), `L51`(`suno-music` source-only), `L60`(G5 오디오 청취) | ① `§QA4 전 separate 오디오 선행 작업`을 "`native` 우선 검증 → 실패/미지원 시 `separate`/`hybrid` 전이 후 선행 음성 작업"으로 확장. ② `native` 시 캐릭터 음성/발화영상 참조(`REF-CHR-*-voice` / `speech-video`) 등록·projection `asset_uses` 포함 규약 추가. ③ `MUS`는 `post_only`(`post_deferred`)로 projection에서 영상 생성 요구 제외 후 `post_cues`로 인계. ④ `suno-music` 호출을 포스트 단계 승인 배정으로 한정 | `audio_path` (`native`/`separate`/`hybrid`), `post_deferred`, `voice_reference`, `speech_video_reference` | `qa/boundary-check.py` 및 통합 계약 |
| `references/postproduction-slot.md` | `L11`(G5 오디오 청취), `L19-20`(IntakeRequest 음향/stem profile) | ① `IntakeRequest` 인계 항목에 업스트림 `audio_path`, `post_deferred` BGM/SFX 큐시트 요약, `native` 클립 내장 오디오/별도 `hybrid` stem 구분 명세 추가. ② 포스트 BGM 큐시트·권리·믹싱·어트리뷰션 완료를 `master_delivered` 필수 조건에 명시 | `audio_path`, `post_cues`, `CueSheet` | `video-postproduction-skills/tests/test_intake.py`, `test_delivery.py` |

### 2.2 프리프로덕션 (`video-preproduction-skills/`)

| 파일 경로 | 현재 상태 (경로:줄) | 변경 내용 | 신규 필드·함수·에러 코드 | 영향 테스트 |
|---|---|---|---|---|
| `docs/design/07-video-prompt-spec.md` | `L22`(B1 오디오 방식), `L31`(B3 목소리 서술), `L50-54`(B6 음악·내레이션 방침), `L73`(B6 정본 `SND`), `L111`(무음 4중 선언), `L120`(`C02a/C02b` 분할), `L135-157`(`L1`–`L20`), `L164-179`(사이드카), `L187-196`(§9 `native`/`separate`) | ① **B6 규약 개편**: `<음악 방침>` 제거, BGM/OST 생성 금지 선언(예외: `diegetic` 화면 내 음원만 허용). ② **B3/사이드카**: 캐릭터 음성·발화영상 참조(`voice_references`) 바인딩 및 전 GEN 동일 해시 규칙 추가. ③ **§3/§4**: 클립 분할 시 대사 중간 절단 금지 규칙 신설(`C02a/C02b` 분할 경계는 무발화 구간만 허용). ④ **§6**: `L21`(BGM 금지)·`L22`(음성참조 누락/불일치)·`L23`(무음 4중 선언/대사절단) 추가. ⑤ **§9**: `native` 우선 → `separate`/`hybrid` 3분기 표로 개편 | `audio_path: native\|separate\|hybrid`, `voice_references`, `diegetic_music_ref`, `L21`–`L23` | `test_prompt_lint.py`, `test_prompt_batch.py` |
| `docs/design/11-sound-sourcing-integration.md` | `L23, 30-31, 44-52, 60, 65-66`(`use_stage`: `generation_input`/`post_only`/`design_only`, `post_only BGM` 사례, `AMB/SFX/MUS` 등록 순서) | ① `MUS-nn`(BGM/OST)은 전 경로에서 **`use_stage = "post_only"` 강제**(`generation_input` 승격 금지). ② `native` 시 SFX는 영상 모델 내부 생성 우선, 보충용 스톡 SFX만 `post_only` 허용, `hybrid`/`separate` 시 생성 입력용 SFX/음성만 `generation_input` 허용. ③ 캐릭터 음성 참조(`REF-CHR-*-voice`, `REF-CHR-*-speech-video`)의 권리(`REF-*-rights`)·리뷰(`REF-*-review`) 등록 그래프 편입 | `use_stage` 제약(`MUS -> post_only`), `REF-CHR-*-voice/speech-video` | `test_sound_sourcing_contracts.py` |
| `docs/design/03-artifact-index.md` | `L18`(`CHR#voice-identity`), `L24`(`SND`), `L33`(`APR-nn` `#music` 포함), `L89`(`audio_path`), `L111`(`music`), `L120`(`audio_prompt`) | ① `APR-nn` 하위 항목에서 `#music` 제거(대사 `#voice-Dnnn`, 별도 효과 `#sfx`만 유지; 음악은 포스트 이관). ② `index.csv` 선택 열 `voice_ref` 및 `audio_path` 3종(`native`/`separate`/`hybrid`) 문서화. ③ `music` 열의 `MUS-nn` 핀은 `post_only` 설계/인계 전용임을 명시 | `voice_ref` 열, `APR-nn` 축소 | `test_index_lint.py`, `test_artifact_templates.py` |
| `docs/design/13-execution-safety-contract.md` & `production-director/assets/execution-safety-template.json` | `13:L13-14, 31-36`; `template:L5-13`(`audio_policy`, `dialogue_source: native\|post\|none`, `post_plan_ref`) | `audio_policy`/`dialogue_source`와 `audio_path`(`native`/`separate`/`hybrid`) 매핑 표 추가, `pilot_result`에 언어/음색 일관성 실험 판정 필드(`audio_consistency_verdict`) 및 `bgm_owner: "post"` 반영 | `sfx_source`, `bgm_owner`, `voice_ref_pins`, `audio_consistency_verdict` | `test_execution_safety_contract.py` |
| `model-facts/_schema.md` | `L8-26`(`native_audio`, `dialogue_languages`, `reference_images_max`, `max_duration_s`, `aspects`, `ttl_days`) | `voice_reference`(오디오 참조 지원·포맷·개수·길이), `speech_video_reference`(발화 영상 참조 지원·포맷·개수·길이), `native_sfx`(선택적 SFX 별도 판별), `max_dialogue_s` 필드 추가. `native` 모드 시 `native_audio`+`dialogue_languages` verified 필수화 | `voice_reference`, `speech_video_reference`, `native_sfx`, `max_dialogue_s` | `test_model_facts.py` |
| `scripts/cp2/model_facts.py` | `L3`(`REQUIRED = ('max_duration_s', 'aspects')`), `L26-29`(`initial_audio_path` 2분기) | ① `initial_audio_path(registry, dialogue_language=None, require_voice_ref=False, pilot_passed=None, today=None)` 확장: `native_audio` verified True + `dialogue_language` in `dialogue_languages`(verified) + (`pilot_passed is not False`) → `'native'`; `native_sfx`만 verified True이거나 pilot 부분 실패 시 `'hybrid'` 후보 반환 가능; 미지원/실패 시 `'separate'`. ② 기존 2인자 호출 `initial_audio_path(registry, today)` 하위호환 유지(언어 미지정 시 기존 테스트와 동일하게 `'native'`/`'separate'` 동작). ③ `audio_gate(registry, audio_path, dialogue_language, today)` 추가 | `initial_audio_path()` 확장(기본값 하위호환), `audio_gate()` | `test_model_facts.py` (기존 17-29행 테스트 유지 + 신규 3분기 테스트) |
| `scripts/index_lint.py` | `L15-24`, `L131-133`(`audio_path` 비어있음만 `IX07`), `L157-158`(`separate`일 때만 `audio_prompt` 필수), `L170-205`(`music` 해시·상태만 검사) | ① `header['audio_path']` enum 검증(`native`, `separate`, `hybrid`; 미일치 시 `IX08`). ② 사이드카/헤더 `model_facts`가 있으면 `audio_path == 'native'`와 `native_audio`/`dialogue_languages` 모순 검사(`IX08`). ③ `use_stage`가 기록된 `REF-SOUND-SOURCES` 또는 `MUS-nn`에 `generation_input`이 지정되면 `IX09` 차단(`MUS`는 `post_only` 또는 `none(...)`만 허용). ④ `hybrid`일 때 대사가 별도면 `audio_prompt` 필수, `native` + `voice_reference` 지원 시 `voice_ref` 검사 | `IX08`(audio_path/model_facts 불일치), `IX09`(MUS non-post_only 차단), `IX10`(voice_ref 누락) | `test_index_lint.py`, `test_sound_sourcing_contracts.py` |
| `scripts/prompt_lint.py` | `L17-24`, `L245-371` (`L1`–`L20`; BGM 금지 규칙 없음; `L15`는 `separate`만; `L10`은 `max_duration_s`·`aspects`만) | ① **신규 BGM 금지 린트 (`L21`, severity=`error`)**: 전 `audio_path`에서 `B1`–`B8` 내 비배경음(BGM/OST/background music/score/soundtrack/배경음악/배경음원/OST) 생성 요구 탐지 시 차단. **예외 처리**: 사이드카 `diegetic_music` 선언(`shot`별 `diegetic: true` + `SND` `cue_kind="diegetic_source"`)이 있고, 문맥이 `"no background score"` / `"diegetic <사물> sound only"`로 한정된 경우만 허용. ② **`L22` (음성 참조/일관성)**: `audio_path in ('native', 'hybrid')`이고 대사 존재 시 `voice_references` 누락/해시 불일치 차단. ③ **`L15` 확장**: `separate` 또는 `hybrid_sfx_native`에서 대사 원생 생성 금지, `SILENT` 무음컷에서 B1·B3·B5·B7 무음 4중 선언 누락/음성 지시 차단. ④ **`L10` 확장**: `audio_path == 'native'` 시 `model_facts.native_audio` 및 `dialogue_language` verified 검사(미검증 `unverified`) | `L21` (BGM/OST 생성 금지), `L22` (음성참조 결속), `L15`/`L10` 확장 | `test_prompt_lint.py` (특히 `L223` `'Music follows the final frame of shot 1.'` fixture 검토/마이그레이션 필요) |
| `scripts/cp2/prompt_batch.py` & `prompt_batch_check.py` | `prompt_batch.py:29-51` (`PBG01`–`PBG04`; `actual` vs `board` 1:1 비교) | ① `PBG05`: 전 패킷에 걸쳐 동일 캐릭터(`CHR-nn`)의 `voice_references` 핀/SHA-256 일치 검사. ② `PBG06`: `C02a/C02b` 컷 분할 시 분할 경계에서 동일 `Dnnn` 대사가 두 패킷에 걸쳐 중간 절단되지 않았는지 검사 및 분할 컷 대사 합집합 대조 지원 | `PBG05` (캐릭터 음성참조 드리프트), `PBG06` (대사 중간 절단/분할 불일치) | `test_prompt_batch.py` |
| `production-director/SKILL.md`, `sound-designer/SKILL.md`, `sound-designer/assets/SND-template.md`, `sound-designer/assets/APR-template.md`, `video-prompt-engineer/SKILL.md`, `video-prompt-engineer/assets/VPR-template.md`, `VPR-map-template.json`, `storyboard-artist/assets/index-header-template.json` | `sound-designer:L19-25`, `SND:L5-22`, `APR:L7`, `VPR-map:L23-26`, `VPR:L21-22` | ① `SND-template.md`: `audio_path` 3종, fallback 근거, `voice_ref` 매핑, `MUS` `post_only` 고정 문구 추가. ② `APR-template.md`: `음악 별도` 문구 제거(대사/SFX만). ③ `VPR-map-template.json`: `voice_references`, `diegetic_music` 기본 빈 슬롯 추가. ④ `VPR-template.md` B6: BGM 금지 주석 추가. ⑤ `production-director`/`sound-designer`/`video-prompt-engineer` 절차에 3원칙·파일럿 fallback·대사절단 방지 반영 | `voice_references`, `diegetic_music` | `test_artifact_templates.py`, `check_skills.py` |

### 2.3 프로덕션 (`video-production-skills/`)

| 파일 경로 | 현재 상태 (경로:줄) | 변경 내용 | 신규 필드·함수·에러 코드 | 영향 테스트 |
|---|---|---|---|---|
| `production/upstream.py` | `L17-19`(`Speech.voice_artifact_id`), `L26-34`(`Shot`), `L65-68`(`Character`), `L80-85`(`Cue`), `L111-138`(`derive_coverage`: 모든 `audio_cue_ids`·`speech`를 `modality="audio"` 생성), `L152-235`(`derive_asset_uses`), `L242-265`(`verify_scope`) | ① **모델 확장(`Upstream` `extra="ignore"` 유지)**: `Cue`에 `cue_kind: Literal["sfx","ambience","bgm","diegetic"] = "sfx"`, `use_stage: Literal["generation_input","post_only","design_only"] = "generation_input"`, `post_deferred: bool = False` 추가. `Shot`에 `audio_path: AudioPath \| None = None` 추가. `Character`에 `voice_reference_asset_id: str \| None = None`, `speech_video_reference_asset_id: str \| None = None` 추가. ② **`derive_coverage` `post_deferred` BGM 처리**: `cue.cue_kind == "bgm"` 또는 `cue.use_stage == "post_only"` 또는 `cue.post_deferred is True`인 큐는 **영상 생성용 `modality="audio"` `Requirement`에서 제외**(대신 `Project` 파생 결과 또는 `CoverageEnvelope.deferred_post_cues`로 분리 인계). `separate` 모드 `speech`는 `modality="separate_audio"` 또는 `audio_path`에 따라 영상 생성 오디오 요구에서 분리. ③ **`derive_asset_uses`**: `post_only` BGM 자산은 영상 클립 `Clip.assets` 필수 핀에 넣지 않고(`post_deferred_assets`로 분리), 캐릭터 `voice_reference_asset_id`/`speech_video_reference_asset_id`는 `native`/`hybrid` 발화 샷에 대해 `AssetUse`로 방출 | `Cue.cue_kind`, `Cue.use_stage`, `Cue.post_deferred`, `Character.voice_reference_asset_id`, `Character.speech_video_reference_asset_id`, `CoverageEnvelope.deferred_post_cues` | `tests/test_adapters.py`, `tests/test_review_regressions.py`, `tests/test_coverage.py` |
| `production/models.py` | `L50-55`(`Requirement`), `L68-78`(`Clip.audio_required`), `L100-135`(`Playback`, `Take.has_audio`), `L175-202`(`Capability.audio`, `ApprovedConfig`), `L222-247`(`Binding`, `Prepared`), `L286-332`(`FlowReview`, `Handoff`) | ① `AudioPath = Literal["native", "separate", "hybrid"]` 정의. ② **`Clip`**: `audio_path: AudioPath = "separate"`(기존 `examples/state.json` 하위호환 기본값; 단 신규 `upstream` projection은 `native` 우선 반영), `character_voice_refs: tuple[VoiceRefBinding, ...] = ()`, `post_deferred_cues: tuple[Nonempty, ...] = ()`. ③ **`Capability`**: `voice_reference: bool = False`, `speech_video_reference: bool = False`, `dialogue_languages: tuple[Nonempty, ...] = ()`. ④ **`ApprovedConfig` / `Prepared`**: `audio_path: AudioPath = "separate"`. ⑤ **`Take` / `Playback` / `Handoff`**: `Take.audio_path: AudioPath = "separate"`, `Take.external_audio_stems: tuple[Pin, ...] = ()` (`separate`/`hybrid` 시), `Playback.silent_narrative_watched: bool = False` (`DES-14`), `Handoff.audio_path`, `Handoff.post_deferred_cues: tuple[Nonempty, ...] = ()` | `AudioPath`, `VoiceRefBinding`, `DeferredCue`, `silent_narrative_watched`, `external_audio_stems` | 전 테스트 (`tests/conftest.py`, `tests/test_package.py`) |
| `production/approval.py` & `production/bindings.py` | `approval.py:15-17`(`requested_audio`), `20-32`; `bindings.py:25-27`(`needs_audio` → `capability.audio`), `43-46`, `67-68` | ① `requested_audio_path(state, clip_id)` 신설: `clip.audio_path`와 `coverage` 결합. `requested_audio()`는 `audio_path in ("native", "hybrid")`이고 대사/네이티브 SFX 요구가 있을 때 `True` 반환(하위호환: 기존 `clip.audio_required == True`면 계속 `True`). ② `bindings.py`: `native` 시 `capability.audio == True` 및 캐릭터 음성참조 존재 시 `capability.voice_reference` / `speech_video_reference` 지원 검증; 미지원 시 `ContractError("capability", ...)` 또는 명시적 fallback 요구. ③ `separate` 시 `capability.audio == False` 허용 | `requested_audio_path()`, `ContractError("voice_ref", ...)` | `tests/test_bindings.py`, `tests/test_review_regressions.py` |
| `production/contracts.py` | `L11-60`(`validate_batch`), `L86-96`(`fingerprint`) | ① 동일 `character_id`를 공유하는 모든 클립의 `character_voice_refs` 핀과 SHA-256 일치 검증(`ContractError("reference", ...)`). ② 동일 `Shot` 분할 클립의 대사 ID 중복·절단 방지(`speech_segment_boundary` 검증). ③ `fingerprint()`는 `Clip` 모델 직렬화를 해시하므로 하위호환 기본값으로 기존 해시 영향 최소화 | `ContractError("reference", ...)` | `tests/test_coverage.py`, `tests/test_revisions.py` |
| `production/quality.py` | `L62-63`(duration), `L67-69`(`requested_audio` vs `take.has_audio`/`audio_listened`), `L78`(conditional 금지 결함) | ① **무발화컷·모드별 검수 분기**: `audio_path == "native"`(발화/SFX 컷) → `take.has_audio == True` & `playback.audio_listened == True` 필수. `audio_path == "separate"` 또는 무발화컷(`silent`) → `take.has_audio == False` 허용(만약 모델이 랜덤 오디오/BGM을 생성해 `take.has_audio == True`가 되면 `playback.audio_listened == True`로 환각 발화/BGM 부재 확인 또는 `unwanted_audio`/`unwanted_bgm` 결함 반려). `hybrid` → 네이티브 트랙+외부 스템(`external_audio_stems`) 합쳐 검증. ② `conditional` 금지 결함 집합에 `"voice_drift"`, `"unwanted_bgm"` 추가. ③ `DES-14` 무성 핵심 컷이면 `playback.silent_narrative_watched == True` 요구(기본 `False` 하위호환, 컷 플래그로 활성화) | `unwanted_bgm`, `voice_drift`, `silent_narrative_watched` | `tests/test_quality.py`, `tests/test_consumed_approval.py` |
| `production/render.py` & `production/media.py` | `render.py:66-68`(`has_audio` 혼재 `ContractError("conform")` 차단), `L74-84`(`atrim`/`-an` → `concat -c copy`); `media.py:68`(`has_audio` bool만) | ① **무발화컷 혼합 오디오 conform 지원**: 배치 내 클립 간 `width`/`height`/`fps`/`cfr`는 동일해야 하나, `has_audio`만 `True`/`False`가 혼재한 경우(예: `native` 대사 클립 + 무발화 `silent` 또는 `separate` 클립) 차단을 풀고 **유음 클립이 1개 이상이면 무음 클립에 `ffmpeg -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=<target_sr>` 무음 AAC 스트림을 합성(conform)** 한 뒤 통일된 스펙으로 `concat` 수행. ② `RenderManifest`에 `audio_conform_applied: bool`, `silent_padded_clips: tuple[Nonempty, ...]`, `audio_sample_rate`, `audio_channels` 기록. ③ `media.py`: `MediaProbe`에 `audio_sample_rate: int \| None = None`, `audio_channels: int \| None = None` 확장(옵셔널) | `RenderManifest.audio_conform_applied`, `silent_padded_clips`, `MediaProbe.audio_sample_rate` | `tests/test_media.py`, `tests/test_cli.py`, `tests/test_review_regressions.py` |
| `production/handoff.py`, `adapters.py`, `scope.py` | `handoff.py:96`(`any(s.take.has_audio...)`), `adapters.py:97-112`(`audit_native`), `scope.py` | ① `Handoff`에 `audio_path`, 클립별 `audio_path`, `external_audio_stems`, `post_deferred_cues` 포함(포스트가 `native`/`separate`/`hybrid`와 포스트 전담 BGM 목록을 즉시 판별). ② `audit_native`에 `audio` / `voice_reference` 포인터 감사 추가. ③ `ScopeGrant`로 `native` → `separate`/`hybrid` fallback 시 승인 추적 | `Handoff.audio_path`, `Handoff.post_deferred_cues` | `tests/test_handoff.py`, `tests/test_reuse_scope.py`, `tests/test_adapters.py` |
| `schemas/*.schema.json` (12종) & `scripts/check_package.py` | `check_package.py:55-59`가 12개 JSON 스키마와 런타임 모델 일치를 검사(`survey-02:79`) | `models.py`·`scope.py`·`upstream.py` 수정 후 12개 `schemas/*.schema.json` 전부 재생성 (`additionalProperties: false` 유지, 신규 필드는 default/optional로 기존 `examples/*.json` 100% 통과) | 재생성된 스키마 12종 | `tests/test_package.py:32-41` |
| `production-supervisor/SKILL.md`, `generation-operator/SKILL.md`, `take-reviewer/SKILL.md`, `continuity-reviewer/SKILL.md`, `production-handoff/SKILL.md`, `docs/operations.md` | `operations.md:23, 39` 등 | ① `generation-operator`: `native` 음성/발화영상 참조 바인딩 및 `post_only` BGM 미전송. ② `take-reviewer`: BGM 유입/음색 드리프트 반려 및 무음 서사 검수(`DES-14`). ③ `continuity-reviewer`: 클립 간 성우 음색 연속성·대사 절단 검수. ④ `operations.md`: `render-review` 유음/무음 무음패딩 conform 및 승인된 fallback 허용 반영 | — | `tests/test_package.py:8-17` |

### 2.4 포스트프로덕션 (`video-postproduction-skills/`)

| 파일 경로 | 현재 상태 (경로:줄) | 변경 내용 | 신규 필드·함수·에러 코드 | 영향 테스트 |
|---|---|---|---|---|
| `SKILL.md` *(미커밋 수정본)*, `postproduction-supervisor/SKILL.md`, `sound-editor-mixer/SKILL.md`, `postproduction-qa/SKILL.md`, `finishing-operator/SKILL.md`, `docs/operations.md` | `sound-editor-mixer/SKILL.md:10-21` (BGM 소싱/큐시트/덕킹 절차 없음), `postproduction-qa:15-18`, `finishing-operator:10-17` | ① **BGM/OST 설계·소싱 절차 신설**: `sound-editor-mixer`가 `post_deferred` BGM 요구 + `picture lock` 길이를 받아 스톡 탐색(`stock-audio-sourcing.md` 절차 계승) 또는 승인된 AI 음악 생성(`suno-music`) → 청취 → 개별 라이선스/Content ID 확인 → 큐시트(`CueSheet`) 작성 수행. ② `postproduction-supervisor`: `native`/`hybrid`/`separate` 오디오 경로 수령 및 BGM 작업 DAG 편성. ③ `postproduction-qa`: BGM 라이선스/Content ID/덕킹/대사 명료성/무발화컷 음향 점검 강화 | — | `tests/test_package.py` *(미커밋 수정본)* |
| `postproduction/intake_models.py`, `intake.py`, `admission.py`, `edit_models.py`, `authority.py` | `intake_models.py:47-58`(`audio_path` 없음), `admission.py:71, 97, 108`(`has_audio` 불리언만), `edit_models.py:34-39` | ① `IntakeRequest`: `audio_path: Literal["native", "separate", "hybrid"] = "separate"`, `clip_audio_paths: dict[str, Literal["native", "separate", "silent"]] = {}`, `post_deferred_cues: tuple[Pin, ...] = ()` 추가(기존 `stems`와 하위호환). ② `EditBrief`: `bgm_policy`, `cue_sheet: Pin \| None = None` 선택 필드 추가. ③ `authority.py`: 포스트에서 새로 소싱/생성한 BGM 에셋은 별도 포스트 오디오 승인/라이선스 핀으로 `authorize` 검증 통과 가능하게 경로 개설 | `IntakeRequest.audio_path`, `clip_audio_paths`, `post_deferred_cues`, `EditBrief.cue_sheet` | `tests/test_intake.py`, `tests/test_audio.py` |
| **신규 큐시트 스키마** (`postproduction/cue_sheet_models.py`, `schemas/cue-sheet.schema.json`, `schema_catalog.py`, `manifest.json`, `package_checks.py`) | 현재 BGM 큐시트·음악 라이선스 전용 모델/스키마 부재(`survey-03 §Q2`), `schema_catalog.py:18-26` | ① **`CueSheet` (`format: "post-cuesheet/1"`) 및 `MusicCueEntry` 모델 신설**: `cue_id`, `title`(곡명), `composer_or_artist`(저작자), `source_url`, `asset: Pin`, `license_name_version`, `license_evidence: Pin`, `content_id_status` (`cleared \| claim_risk_monitored \| unknown \| blocked`), `credit_text`, `redistribute_with_editable: bool`, `use_purpose` (`bgm \| ost \| diegetic \| sfx`), `timeline_in_tc` / `timeline_out_tc` (타임코드 및 sample/tick), `source_in_s` / `source_out_s`, `loop: bool`, `duck_under_dialogue_db: float`. ② `schema_catalog.py`·`manifest.json`·`schemas/cue-sheet.schema.json` 동기화 | `CueSheet`, `MusicCueEntry`, `schemas/cue-sheet.schema.json` | `tests/test_package.py`, 신규 `tests/test_cue_sheet.py` |
| `postproduction/delivery_attribution.py`, `delivery.py`, `delivery_scope.py`, `quality.py` | `delivery_attribution.py:38-42`(`Tool.EFFECTCRAFT`의 `TextRecipe`만 수집해 `SoundCraft`/BGM 누락), `quality.py:99-103` | ① **`attribution_records()` 확장**: `Tool.EFFECTCRAFT`뿐 아니라 `Tool.SOUNDCRAFT` (및 `CueSheet`)를 순회해 실제 사용된 BGM/SFX/음성 자산의 `credit_text`, `license_evidence`, `content_id_status`를 `AttributionRecord`(확장 `asset_kind: "caption_style" \| "audio_music" \| "audio_stem"`)로 `records/attribution.json`에 함께 수집. ② `delivery_scope.preflight()` & `PG6`: `CueSheet` 내 필수 크레딧/라이선스 미확인(`unknown`/`blocked`) 시 `ContractError("rights", ...)` / `PG6 FAIL` 차단 | `AttributionRecord.asset_kind`, `content_id_status`, `cue_sheet` | `tests/test_review_attribution.py`, `tests/test_delivery.py`, `tests/test_quality.py` |
| `postproduction/audio.py`, `audio_models.py` | `audio.py:38-80`(WAV/FLAC만 디코드, `origin != "provided_separate" and role != "MIX"` 거부) | ① **`extract_native_audio(root, video_pin, out_wav)` 또는 추출 스템 검증 지원**: `native`/`hybrid` 영상(`has_audio=True` MP4)에서 분리 추출한 오디오 트랙을 `StemAsset(origin="extracted_from_native", role="MIX" \| "DX_FX", source_video=Pin)`으로 인정하고 해시·샘플레이트·파형 일치 검증. ② 포스트 소싱 BGM 파일(`MP3`/`WAV`/`FLAC`)은 사전 WAV 디코드(48kHz stereo float/PCM) 변환 후 `StemAsset(origin="provided_separate", role="MX")`로 등록 | `origin="extracted_from_native"`, `extract_native_audio()` | `tests/test_audio.py` |
| `postproduction/backends/sound_models.py`, `sound_native.py`, `sound_readback.py`, `soundcraft.py` | `sound_models.py:15-37`(`SoundCue` 4필드만), `sound_readback.py:30-32`(`offset=0, length=stem.sample_count`), `soundcraft.py:69-70`(`picture.has_audio` 거부), `L82-83`(길이 초과 거부) | ① **`SoundCue` 확장**(하위호환 기본값): `source_in_sample: Frame = 0`, `length_samples: Positive \| None = None`, `bus: Literal["DX", "MX", "FX", "AMB"] = "DX"`, `fade_in_samples: Frame = 0`, `fade_out_samples: Frame = 0`, `gain_envelope: tuple[GainKeyframe, ...] = ()` (BGM 덕킹용). ② **`SoundRecipe` 확장**: `allow_picture_audio: bool = False` (기본 `False`로 기존 테스트 유지; `native`/`hybrid` 시 `True` + 추출된 picture 오디오 스템을 `DX`/`FX` 버스로 입력해 BGM `MX` 버스와 덕킹 믹스). ③ **`soundcraft.py:69-70` 개선**: `allow_picture_audio=True`이거나 추출된 네이티브 오디오 트랙을 명시 입력한 경우 유음 `picture.has_audio` 허용, 트림(`source_in_sample` + `length_samples <= stem.sample_count`)·루프·페이드·덕킹 오토메이션 지원. ④ **`sound_readback.py`**: `check_session()`·`compare_waveform()`이 트림·페이드·구간별 게인 엔벨로프 수식을 정확히 반영 | `SoundCue.source_in_sample`, `length_samples`, `bus`, `fade_in/out_samples`, `gain_envelope`, `SoundRecipe.allow_picture_audio` | `tests/test_soundcraft.py` (기존 테스트 `allow_picture_audio=False`로 불변 + 신규 덕킹/유음/트림 테스트) |
| `postproduction/backends/finishing.py`, `finishing.py`, `finishing_binding.py`, `finishing_native.py`, `finishing_audio.py`, `backends/filmcraft.py` | `finishing_native.py:49-58`(`picture` V1 + `mix.wav` A1 단일 결합), `finishing.py:128-130`(`has_audio == True` 필수), `filmcraft.py:148, 173`(`any(has_audio)` 전체 기준) | ① `native`+BGM 경로: `SoundCraft`가 네이티브 추출 오디오(`DX`/`FX`) + 포스트 `BGM`(`MX`)을 덕킹 믹싱한 최종 `mix.wav`를 출력하면 기존 `FinishingRecipe` (`V1` picture audio-off + `A1` `mix.wav`)로 무리 없이 결합 가능. ② **예외(무BGM `native` 마스터 직행 또는 의도된 무음 마스터)**: `FinishingRecipe.mix_mode: Literal["soundcraft_mix", "native_picture_audio", "silent_master"] = "soundcraft_mix"` 추가. `native_picture_audio`일 때는 `picture`의 오디오를 그대로 유지하고 `verify_mix()`가 picture 오디오 대비 일치를 확인; `silent_master`는 `audio_required=False`로 `PG5` 허용. ③ `FilmCraftBackend`에서 무발화컷(`has_audio=False`) + 유음컷(`has_audio=True`) 혼재 시 타임라인 무음 구간 처리 일관화 | `FinishingRecipe.mix_mode` | `tests/test_finishing.py`, `tests/test_review_finishing_binding.py`, `tests/test_filmcraft.py` |
| `caption-direction/assets/caption_design/selector.py` & `scripts/compose_kit.py` *(미커밋 수정본)* | `selector.py:45` (`audio_mode: Literal["vo", "silent"]`), `compose_kit.py:145, 174, 203` | **코드 변경 없음(충돌 회피)**: 자막 연출용 `audio_mode` (`"vo" \| "silent"`)는 그대로 유지하고, 파이프라인 오디오 실행 모드는 **`audio_path`** (`"native" \| "separate" \| "hybrid"`)를 사용해 명칭 충돌을 회피한다. (문서상 두 필드의 역할 구분만 주석/스펙에 명시) | 없음 (충돌 회피) | `caption-direction/assets/tests/test_templates_and_selector.py` |

---

## 3. 엣지케이스 분석

### 3.1 오프스크린 내레이션(`onscreen: false`) / 무음컷(Silent Cut)
- **오프스크린 내레이션(`NAR` 또는 `onscreen: false`)**:
  - *문제*: 영상 생성 모델이 오프스크린 대사를 화면에 보이는 인물의 입 움직임으로 잘못 합성(lip-sync hallucination)하는 빈도가 높음(`07-video-prompt-spec.md:87`).
  - *규약*:
    1. `native` 시 B5에 `"화면 안 인물은 입을 다물고 말하지 않는다. 목소리는 화면 <방향/오프스크린>에서만 들린다"` 필수 기재(`prompt_lint` 검사: `onscreen == False`인 segment에 해당 억제 문구 부재 시 경고/차단).
    2. 실험(pilot)에서 화면 내 인물이 입을 움직이는 결함이 반복되면 즉시 원칙 B(T3)에 따라 해당 컷을 **`hybrid_cut_level` (`cut_audio_path = "separate"`)** 로 전이해 무음 영상 생성 + 별도 내레이션 TTS/성우 스템을 포스트에서 얹는다.
- **무음컷·무발화컷(Silent / Non-speech Cut)**:
  - *문제*: `native` 배치 안에서 무발화 인서트 컷에 모델이 임의의 웅얼거림·환각 대사·임의 배경음악을 생성할 수 있고(`07-video-prompt-spec.md:111`), 프로덕션 `render.py:67`은 유음/무음 컷 혼재를 차단한다.
  - *규약*:
    1. **프리**: 대사 없고 효과음도 없는 컷은 `07-video-prompt-spec.md:111`의 4중 `SILENT` 선언(B1·B3·B5·B7)을 `prompt_lint` `L15` 확장에서 구조 검증한다. SFX/AMB만 필요한 무발화 컷은 `"Nobody speaks, no dialogue, no voice, no background music; <SFX/AMB> only"`를 강제한다.
    2. **프로**: `quality.py`에서 무발화 컷 테이크에 의도치 않은 대사/BGM이 유입되면 `unwanted_speech` / `unwanted_bgm`으로 반려한다. `render.py`는 배치 내 유음 컷과 무음 컷이 섞여 있을 때 무음 컷에 무음 AAC(`anullsrc`)를 패딩해 `render_review` conform을 통과시킨다.
    3. **포스트**: 무발화 컷의 공간층(룸톤·호흡·발소리)과 침묵은 보존하고(`sound-editor-mixer/SKILL.md:18`), BGM 진입이 감정 연기를 덮지 않는지 `postproduction-qa`가 무음 1회 재생 후 유음 대조(`DES-14`)로 검수한다.

### 3.2 성우 음색 일관성 부재 (참조 미지원 모델 · 클립 간 음색 드리프트)
- *문제*: 다수의 AI 영상 모델이 오디오/발화영상 참조를 지원하지 않거나(`model_facts.voice_reference.supported == False`), 컷이 바뀌면 동일 캐릭터의 목소리 톤·성별·연령대가 달라진다.
- *규약*:
  1. **참조 지원 모델**: `voice_reference` 또는 `speech_video_reference` 핀을 전 `GEN`/`Clip`에 동일 해시로 강제 결속한다(§1.2 A-2).
  2. **참조 미지원 모델**:
     - 동일 화자가 1개 GEN 안에만 등장하면(`single-GEN monologue`) 텍스트 서술(`CHR#voice-identity` + `VOC-nn`) + 파일럿 검증으로 `native` 진행 가능.
     - 동일 화자가 2개 이상의 `GEN`/`Clip`에 걸쳐 등장하면, **P6/생성 전 파일럿(2컷 연속 생성 + `continuity-reviewer` 교차 청취)** 을 필수로 거친다. 음색 일관성이 깨지면 즉시 원칙 B(T4)에 따라 `separate` 또는 `hybrid`(해당 화자 대사만 일관된 TTS/성우 스템으로 분리 + 립싱크/오프스크린 구성)로 fallback한다.
  3. **음성 참조 품질/동의 부재**: 실존 성우 샘플이나 승인된 이전 테이크가 확보되지 않은 상태에서는 무단 음성 클론을 만들지 않고(사용자 승인 필요), 텍스트 `VOC` + 파일럿 또는 `separate` 승인 TTS로 대체한다.

### 3.3 클립 분할 시 대사 중간 절단 방지
- *문제*: `07-video-prompt-spec.md:120`은 긴 컷을 `C02a/C02b`로 쪼개도록 허용하나, 현재 `prompt_batch.py:42-47`(`PBG02`/`PBG03`)은 보드 컷 ID와 1:1 일치만 허용하며, `GEN` 경계에서 한 문장(`Dnnn`)이 반으로 잘려 음성·억양·립싱크가 끊어지는 것을 막는 기계 검사가 없다.
- *규약*:
  1. **무발화 경계 분할 원칙**: 한 컷 또는 다중 컷을 여러 `GEN`으로 분할할 때, **대사(`Dnnn`)가 진행 중인 구간 내부에서는 분할을 금지**한다. 분할 지점은 반드시 `Nobody speaks` 무발화 틈(`>= 0.3s`) 또는 문장(`Dnnn`) 종결 후에만 둔다.
  2. **단일 대사 길이 초과 처리**: 단일 `Dnnn` 자체가 `model_facts.max_duration_s`(또는 `max_dialogue_s`)보다 길면, ① 작가/조연출이 `SCR` 문장 단위로 발화를 2개 `D` ID로 나누거나(연기 호흡 쉼 포함), ② 해당 컷을 `separate`/`hybrid`로 전환해 연속 TTS 음성을 생성한 뒤 영상을 2클립으로 분할해 덮는다.
  3. **기계 검사 연동**: `prompt_batch.py` (`PBG06` 신설)와 `timeline_check.py`에서 단일 `Dnnn`이 두 `GEN` 패킷에 걸쳐 쪼개져 할당되면 `error`로 차단하고, `C02a`/`C02b` 분할 시 대사 합집합이 원본 보드 `dialogue`와 일치하는지 검증한다.

### 3.4 화면 내 음원 (Diegetic Music)
- *문제*: 라디오, TV, 카페 스피커, 캐릭터의 악기 연주·흥얼거림처럼 극 중 공간에서 직접 발생하는 음악은 BGM/OST와 구별해야 한다.
- *규약*:
  1. `SND`에서 `cue_kind = "diegetic_source"`로 분류되고 컷 내 물리적 발음원(소품 `PRP-nn` 또는 인물 행동)과 연결된 경우에만 영상 프롬프트(B6/B5) 언급을 허용한다.
  2. **BGM 금지 린트(`L21`) 예외 요건**: 사이드카에 `diegetic_music: [{"shot": "S01-C02", "cue": "SFX-03@v1", "source_prop": "PRP-04"}]`가 등록되어 있고, B6 문구가 `"diegetic <사물> sound only, no background score/BGM"` 형태를 갖춘 경우에만 `L21`을 면제한다.
  3. 저작권 침해 위험이 있는 실존 상업곡 가창/재생은 금지하며, 포스트에서 교체·믹싱할 필요가 있으면 무음/클린 룸톤으로 촬영 후 포스트에서 `diegetic` 스템으로 합성한다.

### 3.5 기존 `separate` 프로젝트 및 EP01 · 기존 866 테스트 하위호환
- **기존 `separate` 프로젝트/픽스처**:
  - `video-preproduction-skills/tests/fixtures/ex02-gen-split/VPR-01.map.json:144-145`, `VPR-02.map.json:124-125` (`audio_path: "separate"`, `B6: "Quiet fluorescent hum. Speech supplied separately."`, `onscreen: true/false`), `docs/examples/synthetic-silent-20s/fixture.md:22`, `qa/wo-07/*`, `qa/wo-09/*`는 `audio_path == "separate"`로 정상 동작을 유지한다.
  - `video-production-skills/examples/*.json` (`state.json`, `coverage.json`, `capability.json`, `authority.json`)은 `additionalProperties: false` 스키마를 쓰므로, `production/models.py`에 추가되는 모든 신규 필드(`audio_path`, `character_voice_refs`, `post_deferred_cues`, `external_audio_stems`, `silent_narrative_watched` 등)는 **반드시 기존 동작과 일치하는 기본값(예: `audio_path = "separate"`, 빈 튜플 `()`, `False`)** 을 부여해 기존 JSON이 무수정 상태로 통과하게 한다.
  - `video-postproduction-skills`의 `StemAsset.origin = "provided_separate"`와 `fixture(..., with_audio=False)` 계약을 그대로 유지하며, `SoundRecipe.allow_picture_audio` 기본값은 `False`로 두어 기존 무음 picture 거부 테스트(`test_soundcraft.py`)를 깨뜨리지 않는다.
- **EP01 하위호환 및 마이그레이션**:
  - `survey-04` (`L73-76`) 실측 결과 **`video-skills` 저장소 내부에는 EP01 산출물이 0건(`NO_EP01_IN_VIDEO_SKILLS`)**이다.
  - 외부 작품 저장소에 존재하는 EP01 등 기존 진행/완료 프로젝트에 대해서는:
    1. `index-header.json`에 `audio_path: "separate"`가 명시되어 있거나 `State` JSON에 `audio_path` 필드가 없으면(기본값 `"separate"` 해석), 기존 `separate` 파이프라인 및 기존 `SoundCraft`/`Finishing` 경로를 그대로 사용한다.
    2. 이미 생성·승인된 EP01 테이크/원장에 대해 신규 `native` 전환을 강제하지 않으며, EP02 이후 신규 회차에서만 `native` 우선 기본값을 적용하고 EP01 성우 음성 참조를 `REF-CHR-*-voice`로 추출해 후속 회차 일관성에 활용할 수 있도록 마이그레이션 경로를 둔다.
- **기존 866 테스트 무회귀 원칙**:
  - `video-preproduction-skills/tests/test_prompt_lint.py:220-224` (`test_qualified_content_avoids_free_text_warning`)는 `B6='Music follows the final frame of shot 1.'`를 사용해 `L11,L13,L14,L16,L19,L20` 부재를 검증한다. 신규 `L21` BGM 금지 린트가 추가되면 이 테스트 문구는 `"Ambience follows the final frame of shot 1."` 등 비음악 사운드 예시로 이관하고, 대신 `L21` 차단 테스트와 `diegetic_music` 예외 테스트를 별도로 추가해 의도된 회귀만 정확히 검증한다. 나머지 865개 테스트는 100% 무수정 통과해야 한다.

---

## 4. 단계별 구현·검증 계획

### Phase 1 — 오케스트레이터·프리프로덕션 (문서·스키마·린트)
- **대상 파일**: `SKILL.md`, `references/phase-contract.md`, `references/postproduction-slot.md`, `video-preproduction-skills/docs/design/03-artifact-index.md`, `07-video-prompt-spec.md`, `11-sound-sourcing-integration.md`, `13-execution-safety-contract.md`, `model-facts/_schema.md`, `scripts/cp2/model_facts.py`, `scripts/index_lint.py`, `scripts/prompt_lint.py`, `scripts/cp2/prompt_batch.py`, `production-director/`·`sound-designer/`·`video-prompt-engineer/`·`storyboard-artist/` 템플릿 및 스킬.
- **선행 실패 테스트 (TDD Red)**:
  - `tests/test_model_facts.py`: `test_initial_audio_path_returns_hybrid_when_sfx_only_or_pilot_partial`, `test_initial_audio_path_falls_back_to_separate_when_language_unsupported`
  - `tests/test_index_lint.py`: `test_index_rejects_invalid_audio_path_IX08`, `test_index_blocks_mus_as_generation_input_IX09`, `test_index_requires_voice_ref_when_native_model_supports_it_IX10`
  - `tests/test_prompt_lint.py`: `test_prompt_blocks_bgm_ost_in_all_audio_paths_L21`, `test_prompt_allows_diegetic_music_with_sidecar_pin_L21`, `test_prompt_blocks_missing_voice_ref_on_native_L22`, `test_prompt_requires_quad_silent_on_silent_cut`
  - `tests/test_prompt_batch.py`: `test_batch_rejects_mismatched_character_voice_ref_PBG05`, `test_batch_rejects_mid_dialogue_gen_split_PBG06`
- **검증 명령**:
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills/video-preproduction-skills && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` (기준선 273 + 신규 통과)
  - `PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_skills.py --json` (스킬 설명 토큰 예산 `SK03`/`SK05` 및 링크 `SK06` 0건 확인)
- **완료 조건**: 신규 BGM 금지·음성 참조·fallback·대사절단 방지 테스트 전부 PASS, 기존 273개 테스트 회귀 없음(`test_prompt_lint.py:223` 계획된 문구 이관 외 무변경).

### Phase 2 — 프로덕션 (모델·스키마·커버리지·컨폼·검수)
- **대상 파일**: `video-production-skills/production/upstream.py`, `models.py`, `approval.py`, `bindings.py`, `contracts.py`, `quality.py`, `render.py`, `media.py`, `handoff.py`, `adapters.py`, `schemas/*.schema.json` (12종 재생성), `*/SKILL.md`, `docs/operations.md`.
- **선행 실패 테스트 (TDD Red)**:
  - `tests/test_adapters.py`: `test_derive_coverage_excludes_post_deferred_bgm_from_audio_requirement`, `test_derive_asset_uses_binds_character_voice_and_speech_video_refs`
  - `tests/test_bindings.py`: `test_bindings_requires_consistent_voice_ref_across_clips`, `test_bindings_allows_separate_when_capability_audio_false`
  - `tests/test_quality.py`: `test_quality_rejects_unwanted_bgm_or_voice_drift_defect`, `test_quality_handles_silent_cut_and_separate_take`
  - `tests/test_media.py`: `test_render_review_conforms_mixed_has_audio_and_silent_clips_with_null_aac`
  - `tests/test_package.py`: `test_templates_when_json_schema_matches_runtime` (12종 스키마 일치 + `examples/*.json` 하위호환 로드 검증)
- **검증 명령**:
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills/video-production-skills && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` (기준선 154 + 신규 통과)
  - `PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_package.py --json`
- **완료 조건**: 12종 스키마 drift 0건, 기존 `examples/*.json` 및 154개 테스트 100% 통과, 유음/무음 혼재 `render_review` conform 및 `post_deferred` BGM 분리 통과.

### Phase 3 — 포스트프로덕션 (BGM/OST 설계·소싱·큐시트·권리·유음 믹싱·피니싱)
- **대상 파일**: `video-postproduction-skills/SKILL.md`, `postproduction-supervisor/SKILL.md`, `sound-editor-mixer/SKILL.md`, `postproduction-qa/SKILL.md`, `finishing-operator/SKILL.md`, `docs/operations.md`, `postproduction/intake_models.py`, `intake.py`, `cue_sheet_models.py`(신규), `schema_catalog.py`, `schemas/cue-sheet.schema.json`(신규), `manifest.json`, `delivery_attribution.py`, `delivery_scope.py`, `audio.py`, `audio_models.py`, `backends/sound_models.py`, `sound_native.py`, `sound_readback.py`, `soundcraft.py`, `backends/finishing.py`, `finishing.py`, `finishing_native.py`, `finishing_audio.py`.
- **선행 실패 테스트 (TDD Red)**:
  - `tests/test_cue_sheet.py`: `test_cue_sheet_validates_music_rights_content_id_and_timecodes`, `test_cue_sheet_blocks_unknown_or_blocked_license`
  - `tests/test_review_attribution.py`: `test_attribution_collects_soundcraft_and_bgm_credits_into_manifest`
  - `tests/test_audio.py`: `test_extract_native_audio_from_mp4_matches_stem_inventory`
  - `tests/test_soundcraft.py`: `test_soundcraft_mixes_native_picture_audio_with_ducked_bgm_and_trim`, `test_soundcraft_rejects_unapproved_picture_audio_by_default` (하위호환 확인)
  - `tests/test_finishing.py`: `test_finishing_supports_native_picture_audio_passthrough_mode`
- **검증 명령**:
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills/video-postproduction-skills && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` (기준선 439 + 신규 통과)
  - `PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_package.py --json`
  - `basedpyright postproduction`
- **완료 조건**: `check_package.py` `ok: true`, `basedpyright` 오류 0건, 기존 439개 + `caption-direction` 테스트 무회귀 및 BGM 큐시트·어트리뷰션·유음 믹싱·덕킹 테스트 전부 PASS.

### Phase 4 — 전 단계 통합 · 하위호환 · 회귀 검증
- **대상**: 프리 → 프로 → 포스트 E2E 시나리오 4종 통합 검증 (`native` 대사+SFX+포스트 BGM, `hybrid_cut_level` 유음+무발화+오프스크린 혼합, `separate` fallback 전이, 기존 `separate`/EP01 호환).
- **검증 명령**:
  - 3패키지 전체 `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` 실행 후 합계 `>= 866 passed, 0 failed, 0 skipped` 확인.
  - `python3 qa/boundary-check.py` (오케스트레이터 경계 스크립트) 통과 확인.

---

## 5. 미결 사항 · 사용자 승인 필요 사항

1. **유료 음악 생성·유료 TTS·음성 클론 실행 승인 (사용자 승인 필요)**:
   - 포스트 단계에서 스톡 무료 음원 대신 **`suno-music` 등 유료 AI 음악 생성**을 호출하거나, fallback(`separate`/`hybrid`) 단계에서 **ElevenLabs / Typecast / Fish Audio 등 유료 TTS 및 성우 음성 클론(voice clone)** 을 호출하려면, 매 실행 전 과금·계정·권리·초상/음성 동의에 대한 **사용자 명시 승인**이 필요하다.
2. **모델별 실제 오디오·참조 기능 검증 상태 (`UNVERIFIED`)**:
   - 각 영상 생성 모델/엔드포인트의 `native_audio`, `dialogue_languages`, `voice_reference`, `speech_video_reference`, `max_dialogue_s` 지원 여부와 상한 수치는 현재 저장소에 실측 등록값이 없으므로(`model-facts/_schema.md:26`), 구현 이후 공식 문서 열람 또는 승인된 단건 실험(`EXP-*`)으로 검증하기 전까지 모두 **`UNVERIFIED`** 로 둔다.
3. **SoundCraft CLI 오토메이션/트림/덕킹 커맨드 실제 프로토콜 확인 필요**:
   - `video-postproduction-skills/docs/design/02-backends-and-execution.md:11, 38`에 `SoundCraft` 0.20.1 commands JSON 483개가 언급되어 있으나, 현재 코드(`sound_native.py:12`)는 6개 커맨드(`session.new`, `setup.session`, `file.import_video`, `file.import_audio`, `mix.volume`, `file.bounce_mix`)만 검증되어 있다. 트림·루프·볼륨 오토메이션(덕킹) 커맨드의 실제 CLI 프로토콜 지원 여부는 구현 Phase 3 착수 시 `soundcraft-cli describe`로 실측 확인 전까지 `UNVERIFIED`로 두며, 미지원 시 FFmpeg 기반 사전 트림/덕킹 스템 생성 후 SoundCraft 배치로 우회하는 대안을 확정한다.
4. **기존 미커밋 작업과의 병합 순서**:
   - 현재 `video-skills` 워킹 트리에 존재하는 `caption-direction` 통합 수정본(13개 변경/미추적 항목)은 본 개편의 `audio_path` 명명 체계와 충돌하지 않음을 확인했으나, Phase 3 `manifest.json` 및 `package_checks.py` 수정 시 해당 선행 작업이 먼저 커밋/정리된 상태에서 진행해야 충돌을 피할 수 있다.
