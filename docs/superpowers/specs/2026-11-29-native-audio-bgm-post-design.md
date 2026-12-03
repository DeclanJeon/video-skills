# Native Audio Priority, Fallback, and Postproduction-Owned BGM/OST Architecture Design

**Date:** 2026-11-29  
**Status:** Design Specification (QA #121 개정 반영 완료 — Phase 1–4 구현 착수 가능; 기준 HEAD `bb2aea1`)  
**Scope:** `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills` (`SKILL.md`, `references/`, `docs/`, `qa/`, `video-preproduction-skills/`, `video-production-skills/`, `video-postproduction-skills/`)

---

## 0. 배경·현황 요약 (실측 근거)

> **근거 출처 주석 (`QA-m03`):** 초판에서 인용한 `survey-01`~`survey-04` 문서는 현재 `video-skills` 저장소 내부에 존재하지 않는 **저장소 밖 근거(미확인)**이므로, 본 개정판은 `#121` 독립 QA 교차검증(`design_qa_report.md`)에서 실제 코드·스키마·테스트를 직접 열람해 재확인한 `경로:줄` 및 실측 결과를 정본 근거로 사용한다. 현재 저장소 기준선은 `HEAD bb2aea1` (`df02473`·`bb2aea1` `caption-direction` 통합 커밋 완료, 워킹 트리 clean)이다.

실측 조사로 확인된 현재 아키텍처의 사실과 구조적 공백은 다음과 같다.

1. **오디오 경로 분기 및 모델 판정 (`native` / `separate` 이분법, `hybrid` 부재)**
   - `video-preproduction-skills/scripts/cp2/model_facts.py:3, 26-29`: `REQUIRED = ('max_duration_s', 'aspects')`만 제출 차단 필수 키로 두고, `initial_audio_path(registry, today=None)`는 `native_audio`가 `verified` & `True`이면 `'native'`, 그 외(`false`/`unverified`/`expired`)는 모두 `'separate'`를 반환한다. `hybrid` 분기나 `dialogue_languages`·음성 참조 판정은 없다.
   - `video-preproduction-skills/docs/design/07-video-prompt-spec.md:187-196` (§9): `index-header.json`의 `audio_path`는 `native` 또는 `separate`만 정의한다.
   - `video-preproduction-skills/scripts/index_lint.py:131-133, 157-158`: `audio_path` 누락만 `IX07`로 검사하고, `--stage prompt`에서 `audio_path == 'separate'`일 때 `audio_prompt`(`APR-nn`) 필수를 검사할 뿐(`IX01`), `audio_path` 허용 enum이나 `model_facts`와의 일치 여부는 검증하지 않는다.
   - `video-preproduction-skills/scripts/prompt_lint.py:341-352`: `L15`는 `audio_path == 'separate'`일 때만 B6의 대사 원생 생성 문구를 차단하고, `L10`은 `max_duration_s`·`aspects`만 확인한다(`L349`는 `effective_status(x, 30)`으로 TTL 30일을 하드코딩하고 있다, `QA-m01`).
2. **BGM/OST 영상 프롬프트 유입 허용 및 차단 린트 부재**
   - `video-preproduction-skills/docs/design/07-video-prompt-spec.md:53, 73, 193`: B6 템플릿에 `<음악·효과음·내레이션 방침>` 슬롯이 있고, `native` 경로 표(`L193`)는 B6에 `"음악 방침 전부"`를 기재하도록 안내한다. `03-artifact-index.md:33`과 `sound-designer/assets/APR-template.md:7`에도 `#music` 슬롯이 열려 있다.
   - `video-preproduction-skills/scripts/prompt_lint.py:1-395`, `index_lint.py:1-224`: BGM/OST/음악 생성 요청을 차단하는 린트 규칙이 전혀 없다. 오히려 `tests/test_prompt_lint.py:211` (`'Music rises in the last 2 seconds.'`) 및 `L220-224` (`'Music follows the final frame of shot 1.'`)가 경고 없이 통과함을 테스트하고 있다(`QA-m01`).
   - `sound-designer/references/stock-audio-sourcing.md:5-51`, `docs/sound-sourcing-plan.md:5-7`, `02-crew-roster.md:48`, `08-v1-migration.md:29`, `09-reference-prompt-learning.md:67` (`PP-21`) 등 프리 문서 다수가 P2 BGM 스톡 확보 및 `suno-music` 감독 배정을 전제하고 있다(`QA-M24`, `QA-M25`).
3. **캐릭터 목소리 참조(Voice / Speaking-Video Reference) 규약 및 Flow 슬롯 제약 부재**
   - `03-artifact-index.md:18, 24, 110` 및 `character-designer/assets/CHR-template.md:13-15`에는 `CHR-nn#voice-identity`와 `VOC-nn` 텍스트 서술 핀(`index_lint.py:183-184`)만 존재하고, 내레이터 `NAR` (`03-artifact-index.md:39`)의 음성 참조 규약이 없다(`QA-M20`).
   - `model-facts/_schema.md:13`은 `reference_images_max`만 정의하고, `VPR-map-template.json:26`의 `references`는 이미지/셀 참조만 상정한다. `gflow 0.107.0` 실측상 사용자 순수 오디오 파일 업로드는 관측되지 않고(프리셋 30종 + 비디오 요청 `reference_audio`만 존재), 모델·모드별 참조 상한(`veo_3_1_lite/fast=3`, `omni_1_2_flash=7`, `veo_3_1_quality=0`, `video edit=1영상+5이미지`, `video extend=1영상+3이미지`, `i2v=엔티티 거부`)이 상이하다(`QA-B08`).
   - `video-production-skills/production/upstream.py:17-19, 65-68`에는 `Speech.voice_artifact_id`는 있으나 `Character` 단위 음성·발화영상 참조 슬롯과 전 클립 동일 참조 강제 규칙이 없다.
4. **프로덕션 커버리지·혼합 오디오·해시·스키마 제약**
   - `video-production-skills/schemas/*.schema.json` 12종(최상위 객체 11종 및 `bindings.schema.json` 내 `$defs` 객체 전부 `additionalProperties: false`; `bindings.schema.json` 최상위는 `type: "array"`, `QA-m02`)에 `audio_path`·`post_deferred_cues` 필드가 없다. 특히 `approval.py:11-12` (`clip_configuration_hash()`)와 `contracts.py:92` (`fingerprint()`)가 `clip.model_dump(mode="json")`을 `exclude_defaults` 없이 해시하므로, `Clip`(`models.py:68-77`)에 기본값 필드를 그냥 추가하면 `examples/authority.json:15`의 `clip_hash`(`8f4aa7af...`)와 기존 승인 해시가 파괴된다(`QA-B01`).
   - `production/upstream.py:111-138` (`derive_coverage`)는 `shot.audio_cue_ids`와 `shot.speech` 전부를 무조건 `modality="audio"` `Requirement`로 생성하고, `derive_asset_uses`(`L152-234`, `AssetUse` 방출 `L231`, `QA-m02`)·`verify_scope`(`L242-265`)·`approval.py:15-17`·`bindings.py:25-27`가 이를 영상 생성 클립의 `capability.audio == True` 요구로 직결시킨다.
   - `production/render.py:66-68`은 배치 내 모든 클립의 `(p.width, p.height, p.fps, p.has_audio)` 일치를 강제해 유음과 무음 클립 혼재를 `ContractError("conform", ...)`로 차단하며, `L74-84`의 파트별 인코드 후 `concat -c copy`는 호스트에서 AAC `Non-monotonic DTS` 실패 이력(`video-postproduction-skills/tests/support.py:30-32`)이 있다(`QA-M12`).
   - `production/models.py`를 변경하면 이를 `$defs`에 내장하는 `video-postproduction-skills/schemas/post-state.schema.json` 및 `intake-revision.schema.json` (`intake_models.py:3`, `schema_catalog.py:19,24`)까지 연쇄 drift가 발생한다(`QA-B02`).
5. **포스트프로덕션 BGM/OST·큐시트·권리·유음 영상 믹싱 공백**
   - `video-postproduction-skills/sound-editor-mixer/SKILL.md:10-21` (`L17-18`)에 원칙만 있고 BGM 설계·소싱·큐시트·덕킹/루프/트림 절차와 `CueSheet` 스키마가 없다. `backends/sound_models.py:15-36` (`SoundCue` `L15-19`, `SoundRecipe` `L22-36`, `QA-m02`)의 `SoundCue`는 `(id, stem_id, at_sample, gain_db)`만 가지며, `backends/sound_readback.py:30-32`와 `backends/soundcraft.py:82-83`이 전체 스템 무트리밍 배치(`offset=0`, `length=stem.sample_count`)만 허용한다.
   - `backends/soundcraft.py:69-70`이 `picture.has_audio`를 거부하고, `audio.py:38-80`은 WAV/FLAC만 디코드하며 `.ogg`/비표준 샘플레이트/`mjpeg` 부가 스트림을 처리하지 못한다(`QA-M22`). `backends/finishing_native.py:49-58`·`backends/finishing_audio.py:30-58`·`backends/finishing.py:128-130`·`postproduction/finishing.py:37-45`·`quality.py:82,84-85`는 `mix.kind == "audio"` 및 `facts.has_audio == True`를 하드코딩하고 있다(`QA-B04`).
   - `delivery_attribution.py:17-25, 38-42`의 `AttributionRecord`는 `Tool.EFFECTCRAFT`의 `TextRecipe`만 수집하며 `style: Pin`과 `reference_use`를 필수로 요구해 오디오/BGM 크레딧을 담을 수 없다(`QA-M08`).
   - `caption-direction/assets/caption_design/selector.py:45`가 `audio_mode: Literal["vo", "silent"]`를 사용 중이므로 파이프라인 전체 오디오 경로 필드명은 `audio_path`로 분리한다(`caption-direction` 통합 수정본은 `HEAD bb2aea1`에 커밋 완료됨, `QA-M15`).
6. **테스트 기준선 및 하위호환 현황 (실측, `QA-M10`, `QA-M05`, `QA-m03`)**
   - `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` 실측 기준선:
     - `video-preproduction-skills`: **`273 passed`**, `check_skills.py --json`: `20 skills, 613/2500 tokens, findings: []`.
     - `video-production-skills`: **`154 passed`**, `check_package.py --json`: `findings: []`, `basedpyright production`: `0 errors`.
     - `video-postproduction-skills`: **`433 passed` + 기존 호스트 버전차 실패 6건** (`filmcraft 0.21.0` `schema_version=19` vs `film_readback.py:18` `17` **5 errors** + `effectcraft 0.26.0` `test_review_progress.py:8` **1 failed** = 총 439항목), `check_package.py --json`: `ok: true, roles: 9`, `basedpyright postproduction`: `0 errors`.
     - `video-postproduction-skills/caption-direction/assets` (`pyproject.toml:9` `testpaths = ["tests"]`에 의해 루트 pytest에서 제외된 별도 스위트): **`282 passed`**.
     - 오케스트레이터 경계 검사: `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest qa/boundary-check.py -q -p no:cacheprovider` → **`3 passed`** (`qa/boundary-check.py`에는 `__main__` 블록이 없어 `python3 qa/boundary-check.py` 단독 실행은 무동작한다, `QA-M05`).
   - `video-skills` 저장소 내부 `EP01` 산출물은 `0건`이며, 외부 실작품 `/home/declan/Documents/Media_Studio/완전체의_멸종_EP01`(`v2/`, `production/`, `아카이브/`) 및 기존 `separate` 픽스처와의 호환 규칙은 §3.5에 정의한다.

---

## 1. 3원칙 정의

### 1.1 공용 오디오 실행 경로 모델 (`audio_path`)
전 단계(오케스트레이터·프리·프로·포스트)의 오디오 실행 경로 식별자는 기존 프리프로덕션 정본 키인 **`audio_path`** 를 채택하고 값을 3종으로 확장한다(`QA-M17`).

| `audio_path` 값 | `hybrid_strategy` | 정의 | 영상 모델 내부 생성 | 별도 생성/포스트 믹싱 | BGM/OST 소유 |
|---|---|---|---|---|---|
| `native` | `None` (미사용) | 원생 오디오 우선 경로 (기본 목표) | 대사 + 비언어 발성 + SFX + 현장 AMB | 없음 (포스트에서 BGM/OST 및 최종 라우드니스 합성) | **포스트 전담** |
| `hybrid` | `"sfx_native"` (`QA-M16`, `QA-M17`) | 부분 원생 혼합 (모드 A: SFX/AMB만 네이티브 + 대사 별도, 또는 모드 B: 대사만 네이티브 + 보충 SFX/AMB 포스트 합성) | 대사 또는 SFX/AMB 중 검증된 층만 네이티브 | 미지원/실패한 대사(TTS/녹음) 또는 보충 SFX/AMB 별도 생성·믹싱 | **포스트 전담** |
| `hybrid` | `"cut_level"` (`QA-M17`) | 컷 단위 혼합 경로 | `cut_audio_path == "native"` 컷만 네이티브 | `cut_audio_path == "separate"` 컷의 대사/SFX 별도 생성·믹싱 (`"silent"` 컷은 무음) | **포스트 전담** |
| `separate` | `None` (미사용) | 분리 오디오 경로 (하위호환 및 전면 fallback) | 무음 영상 생성 (`has_audio=False` 또는 실질 무음 트랙) | 대사(TTS/녹음) + SFX + AMB 별도 생성·실측 후 믹싱 | **포스트 전담** |

- **결정 단위 및 정본 필드 단일화 (`QA-M17`)**:
  - 프로젝트 기본 경로는 `index-header.json`·`Batch`·`State`·`Handoff`·`IntakeRequest`의 `audio_path: Literal["native", "separate", "hybrid"]`로 선언한다.
  - `audio_path == "hybrid"`일 때는 반드시 `hybrid_strategy: Literal["sfx_native", "cut_level"]`를 지정한다(기존 비공식 약칭 `hybrid_sfx_native`·`hybrid_cut_level`은 스키마 값으로 쓰지 않고 `audio_path="hybrid"` + `hybrid_strategy`로 정식화한다).
  - 컷/클립 수준의 발화·오디오 상태는 단일 정본 2필드로 표현한다:
    1. `cut_audio_path: Literal["native", "separate", "silent"]` (`hybrid` + `cut_level` 시 필수; 미지정 시 프로젝트 `audio_path` 또는 무발화 규칙에 따름)
    2. `has_speech: bool` (실제 발화 대사 존재 여부; `caption-direction` 호출 시 `audio_path`와 무관하게 `has_speech == True`이면 `audio_mode="vo"`, `False`이면 `audio_mode="silent"`로 매핑한다, `QA-m05`).
- **네이밍 충돌 회피**: `video-postproduction-skills/caption-direction/assets/caption_design/selector.py:45`의 `ProductionKit.audio_mode: Literal["vo", "silent"]`는 자막 프리셋 라우팅용 로컬 필드로 그대로 보존하고, 파이프라인 오디오 실행 모드는 전 영역에서 `audio_path`로 통일한다.

---

### 1.2 원칙 A (`native` 우선 + 캐릭터 목소리/발화영상 참조 결속 규약)

#### A-1. 2단계 발동 조건 (`QA-M07`)
`13-execution-safety-contract.md:39`에 따라 실제 영상 생성 파일럿은 P6/QA4 이후(`AP-VID` 승인 후)에만 실행 가능하므로, `native` 판정은 순환 모순을 없애기 위해 **2단계**로 분리한다.

1. **Stage 1 — 프리프로덕션 설계 판정 (`P2/P6`, `model_facts.py` 기반)**:
   - `model_facts.native_audio`가 `effective_status == "verified"`이고 `value is True`.
   - 작품에 대사가 있는 경우(`has_speech` 컷 ≥ 1), `model_facts.dialogue_languages`가 `effective_status == "verified"`이고 작품의 `dialogue_language`가 목록에 포함됨.
   - 두 조건이 충족되면 모델이 `voice_reference`/`speech_video_reference`를 지원하고 단일/참조 결속이 완결된 경우 `native (verified_design)`, 참조 미지원 모델이거나 다중 클립 발화인 경우 **`native (provisional, pilot_required)`** 로 설계·인계한다(조건 미충족 시 T1/T2로 `separate` 또는 `hybrid` 전이).
2. **Stage 2 — 프로덕션 파일럿 확정 (`AP-VID` 승인 직후, `execution-safety.json`)**:
   - `ExecutionSafety`는 파이썬 클래스가 아니라 `production-director/assets/execution-safety-template.json:24`의 `pilot_result` JSON 계약 키로 관리한다(`QA-M07`).
   - `pilot_required` 상태에서 대표 발화 컷 1~2건 파일럿 생성·전구간 실청취 후 `pilot_result`가 `PASS`이면 **`native (verified)`** 로 본 배치를 진행하고, 실패하면 §1.3의 T3/T4/T6 규칙에 따라 `separate` 또는 `hybrid`로 확정 전이한다.

- **생성 범위**: `native` 모드에서는 **대사(`Dnnn`) + 비언어음(호흡·삼킴·울음) + 동작 SFX + 현장 룸톤/AMB**를 영상 모델 내부에서 동시 생성한다. `BGM/OST`는 §1.4 원칙 C에 따라 전 경로에서 금지한다.

#### A-2. 캐릭터·내레이터 목소리/발화영상 참조 결속 및 Flow 슬롯 배분 계약 (`QA-B08`, `QA-M20`)
동일 캐릭터가 여러 `GEN`/`VPR`/`Clip`에 나뉘어 생성될 때 음색이 바뀌지 않도록 4계층 결속 규약과 슬롯 배분 계약을 둔다.

1. **바이블·원장 등록 계층 (P2/선행 자산)**:
   - 텍스트 정본: `CHR-nn#voice-identity` + `VOC-nn` (음역·질감·말투·금지 사투리 등).
   - 물리 참조 자산(`REF-*` 기존 가변 tail 문법 재사용, `cp2/ids.py:47`, 하이픈만 허용 `_` 불가):
     - **음성 샘플 참조 (`REF-CHR-nn-voice`, 오프스크린 내레이터 전용 `REF-NAR-voice` 허용, `QA-M20`)**: 무배경음(clean dry) 5~15초 내외 WAV/FLAC 또는 모델 허용 오디오 파일.
     - **발화 영상 참조 (`REF-CHR-nn-speech-video`)**: 동일 캐릭터의 정면/준정면 발화 클립 MP4(입·얼굴 정체성 + 목표 음색이 결합된 짧은 레퍼런스 영상, 이전 승인 테이크 또는 전용 보이스 테스트 클립 재사용 가능).
   - **권리·동의·청취 게이트**: 모든 실존 성우/배우 음성 또는 복제 소스는 `REF-CHR-nn-voice-rights` (`rights_status="cleared"`, 원천 제공자·상업·AI 컨디셔닝/클론 동의 범위 명시) 및 사람 실청취 리뷰 `REF-CHR-nn-voice-review`를 먼저 등록하고 미디어가 이를 `consumes`로 소비한다(`11-sound-sourcing-integration.md:52` 순서 준수). 미승인 음성 클론 및 **무단 정지화면+오디오 MP4 래핑 우회는 금지한다**(예외는 사용자 명시 승인 + `REF-*-rights` 핀 확보 시에만 허용, `QA-B08`).
2. **모델 사실 스키마 및 Flow 슬롯 제약 (`model-facts/_schema.md`, `QA-B08`)**:
   - 신규 `facts` 필드:
     - `voice_reference`: `{"value": {"supported": false, "formats": [], "max_per_request": 0, "min_s": null, "max_s": null}, "status": "unverified"}`
     - `speech_video_reference`: `{"value": {"supported": false, "formats": [], "max_per_request": 0, "min_s": null, "max_s": null}, "status": "unverified"}`
     - `native_sfx`: `{"value": false, "status": "unverified"}`
     - `max_dialogue_s`: `{"value": null, "status": "unverified"}`
     - `mode_reference_caps`: `{"value": {"i2v": {"images": 0, "videos": 0, "audio": 0, "entities": false}, "r2v": {"images": 0, "videos": 0, "audio": 0, "entities": false}, "video_edit": {"images": 0, "videos": 0, "audio": 0}, "video_extend": {"images": 0, "videos": 0, "audio": 0}}, "status": "unverified"}`
   - *`gflow 0.107.0` 실측 반영*: 사용자 순수 오디오 파일 업로드는 `gflow`에서 관측/지원되지 않으며(30종 프리셋 보이스 및 비디오 요청 `reference_audio`만 존재), `r2v` 캡은 모델별 상이(`omni_1_2_flash=7`, `veo_3_1_lite/fast=3`, `veo_3_1_quality=0`), `video_edit`은 동영상 1+이미지 5, `video_extend`는 동영상 1+이미지 3, `i2v`는 엔티티/참조를 거부한다.
   - **슬롯 배분 우선순위 계약 (`bindings.py`, `QA-B08`)**: `len(bindings) > mode_cap` (또는 `capability.max_references`) 충돌 시:
     1. **시각 정체성 우선**: `CHR`/`WRD`/`LOC` 이미지 앵커 슬롯을 최우선 배정한다.
     2. **주화자 1인 발화영상 참조**: 잔여 슬롯과 `videos` 캡(예: `video_edit` 최대 1개) 내에서 해당 컷의 주화자 1인에게만 `speech_video_reference`를 배정한다.
     3. **초과분 fallback**: 2~3인 다중 발화 컷이나 슬롯 부족 컷은 ① 화자별 단일 화자 컷으로 분할, ② 부화자 오프스크린(`onscreen: false`) 처리, 또는 ③ `hybrid` (`hybrid_strategy="cut_level"`, `cut_audio_path="separate"`)로 fallback한다.
3. **프롬프트·사이드카·프로덕션 바인딩 계층**:
   - `index.csv`: 기존 `voice` 열(`VOC-nn@vN`)에 더해 선택/조건부 열 `voice_ref`(`REF-CHR-nn-voice@vN` / `REF-CHR-nn-speech-video@vN` / `REF-NAR-voice@vN` 또는 `none(이유)`)를 둔다(`storyboard-artist/assets/index-template.csv` 및 `index_lint.py` `REF_FIELDS` 반영, `QA-M04`).
   - `VPR-nn.map.json`: `sources.B3`에 `VOC-nn@vN`을 유지하고, `voice_references` 맵(`{"CHR-01": {"kind": "voice_sample" | "speech_video", "ref": "REF-CHR-01-voice@v1", "sha256": "..."}, "NAR": {...}}`)을 신설한다.
   - `video-production-skills`: `Upstream`의 `Character`에 `voice_reference_asset_id: str | None = None`, `speech_video_reference_asset_id: str | None = None`를 추가해 `derive_asset_uses`가 `role="voice_sample" | "speech_video"`, `modality="audio" | "video"`로 `AssetUse`를 도출하고 `Clip.assets`/`bindings`에 결속한다.
4. **전 클립 동일 참조 강제 규칙 (`QA-M03`, `QA-m01`)**:
   - 동일 프로젝트에서 동일 `CHR-nn`(또는 `NAR`)이 2개 이상의 `VPR`/`GEN` 또는 `Clip`에서 발화할 때:
     - `cp2/prompt_batch.py` (`PBG05` 신설, `prompt_batch_check.py` CLI 래퍼 호출, `QA-m01`): `audio_path in ('native', 'hybrid')`이고(`voice_references`가 존재하거나 `model_facts.voice_reference.supported is True`일 때만 조건부 발동), 모든 패킷에 걸쳐 동일 `speaker` ID가 가리키는 `voice_references[speaker]`(ref ID와 `sha256`)가 **전 패킷 동일**해야 통과한다.
     - `production/contracts.py` (`validate_batch`): 동일 `character_id`를 참조하는 모든 클립의 `voice_sample`/`speech_video` 핀과 `sha256`이 불일치하면 `ContractError("reference", ...)`로 차단한다.
     - 예외: 작중 인물의 연령 변화·변조(전화기·확성기·변신)가 `SCR`과 `RUL`로 명시 승인된 경우, 사이드카에 `voice_ref_exception_rul: "RUL-nn@vN"` 핀을 명시하거나 `prompt_batch_check.py`가 프로젝트 원장을 대조해 예외를 허용한다(`QA-M03`).

---

### 1.3 원칙 B (`separate` / `hybrid` fallback 전이 조건)

`native`를 기본 목표로 하되, 아래 조건 **T1–T6** 또는 **자동 fallback 트리거**가 발생하면 `separate` 또는 `hybrid`로 명시적 전이한다. 임의 전환이나 조용한 무음 대체는 금지한다(`13-execution-safety-contract.md:31-36`, `references/phase-contract.md:15`).

| 전이 트리거 | 판정 입력 및 기준 | 실험 방법·합격 기준 (해당 시) | 전이 대상 (`audio_path` / `hybrid_strategy`) | 결정 주체·기록 위치 | 되돌림·후속 처리 |
|---|---|---|---|---|---|
| **T1. 모델 원생 대사 미지원 / 미확인 / 만료** | `model_facts.native_audio`가 `false`, `unverified`, `expired` | 문서 확인 또는 승인된 `EXP-` 1회 테스트 | `separate` (모델이 `native_sfx`만 `verified: true`면 `hybrid` + `sfx_native` 선택 가능) | P2 `sound-designer` 제안 → `production-director` `index-header.json` 확정 + `RUL` | `APR-nn` 작성 → `AP-AUD` 승인 후 선행 음성 생성·실측 → `AD` 시간표 보정 → `VPR` |
| **T2. 작품 언어 미지원** | `dialogue_language`가 `model_facts.dialogue_languages`에 없음(또는 `unverified`) | — | `separate` 또는 `hybrid` + `sfx_native` | `production-director` (`RUL` + `index-header.json`) | 위와 동일 |
| **T3. 언어/발음·립싱크 파일럿 실험 실패** | `AP-VID` 이후 시험 생성 테이크 1~2건 (`execution-safety.json` `pilot_result`) | **방법**: 대표 발화 컷 1~2개 생성 후 전구간 독립 청취(`human_listening`). **합격 기준**: 원문 대사 100% 가청·누락/치환/기괴 발음 0건, 화자 혼선 0건, 립싱크 오차 허용(`+45ms ~ -125ms`, `DES-14`) | `separate` 또는 `hybrid` + `sfx_native`(대사만 별도 TTS/녹음) | `take-reviewer`/`production-qa` `REVISE` → `production-director` `RUL` + 프로덕션 `Authority` 개정 | 기존 온스크린 발화 `native` 테이크는 **폐기 후 무음(`has_audio=False`) 재생성** (오프스크린/입 비노출 컷만 `-an` 재사용 허용, `QA-M18`). 단, 결함이 한 단어 발음·누락·해당 단어 립싱크로 국한되면 폐기 전에 [테이크 수리](../../../video-postproduction-skills/references/take-repair.md)를 먼저 시도한다. `VPR`/`GEN` `stale` 전파, `APR` 생성·실측 |
| **T4. 성우 음색 일관성 실험 실패** | 동일 화자 2컷 이상 비교 파일럿 (특히 `voice_reference` 미지원 모델) | **방법**: 동일 캐릭터 연속 2컷(또는 1컷 + 1리버스컷) 생성 후 A/B 청취 비교. **합격 기준**: 화자 음역·질감·말투 연속성 유지, 성별/연령대 급변 0건 | `separate` 또는 `hybrid` + `cut_level`/`sfx_native` | `continuity-reviewer`/`production-qa` → `production-director` `RUL` + 프로덕션 `Authority` 개정 | 영향 컷 `audio_path` 전환, 위 T3와 동일하게 온스크린 립싱크 테이크 폐기·무음 재생성 (`QA-M18`) |
| **T5. 컷 특성상 부분 혼합 필요** | 컷별 발화/비발화·오프스크린 내레이션·고난도 다화자 동시 발화(`overlap`)·슬롯 초과(`QA-B08`) | 컷 단위 판정 (`onscreen: false` 내레이션, 2인 이상 `overlap`, `mode_reference_caps` 초과) | `hybrid` + `cut_level` (해당 컷 `cut_audio_path="separate"`, 나머지 `"native"`, 무음 인서트 `"silent"`) | `sound-designer`·`assistant-director` P3 합의 → `production-director` 확정 | 프로덕션 `Clip.audio_path` 컷별 지정, `render.py` 단일 패스 재인코드 conform 적용 (`QA-M12`) |
| **T6. `native` 대사 통과 · SFX/AMB만 실패/결함 (`QA-M16`)** | 파일럿/QA5에서 대사 발음·립싱크는 PASS이나 효과음(SFX)·현장 룸톤(AMB) 누락/왜곡 | 대사 가청·립싱크 PASS + SFX/AMB 결함 판정 | `hybrid` + `sfx_native` (대사 네이티브 유지 + 보충 SFX/AMB 포스트 합성) | `take-reviewer`/`production-qa` → `production-director` `RUL` + `Handoff` 보충 큐 인계 | 기존 대사 클립 유지, 부족 SFX/AMB 큐만 `post_only` 스템으로 포스트 믹스 편입 |

- **반복 `unwanted_bgm` 자동 fallback 규칙 (`QA-M19`)**: 포스트는 `audio.py:73` 및 `sound-editor-mixer/SKILL.md:14` 원칙에 따라 혼합 오디오에서 BGM을 사후 분리할 수 없다. 따라서 프로덕션 `quality.py`에서 `native` 컷 테이크에 비승인 BGM 유입(`unwanted_bgm`) 결함이 **연속 2회** 발생하면, 해당 컷(또는 프로젝트)을 `separate` (`hybrid` + `cut_level` 시 `cut_audio_path="separate"`)로 자동 fallback 전환하고 `RUL`에 사유를 기록한다.
- **`ScopeGrant` vs `Authority` 역할 분리 (`QA-M06`)**: `production/scope.py:9-50`의 `revise_scope()`는 `coverage_source`가 바뀔 때만 사용하며 기존 `selections`를 `valid=False`로 무효화하고 `join_reviews`를 `()`로 비운다. 따라서 커버리지(`SCR`/샷/대사)는 그대로인데 `audio_path`만 `native ↔ separate/hybrid`로 전환/원복할 때는 `ScopeGrant`를 오용하지 말고, **컷별 `Authority` 개정 및 `ScopeChangeRecord`/전이 이력**으로 추적한다(단, 컷이 `native`↔`separate` 전환에 따라 `Clip.assets` 필수 핀이나 `coverage`가 실제로 바뀔 때만 `ScopeGrant`를 동반한다).
- **원복(되돌림) 조건**: 모델 업그레이드/문서 갱신으로 `model_facts`가 `verified: true`가 되고 새 파일럿(`pilot_result`)을 PASS한 경우에만, 아직 실제 생성에 착수하지 않은 미고정 클립에 한해 `production-director`의 `RUL` 및 `Authority` 승인을 거쳐 `native`로 복귀할 수 있다. 이미 `approved`된 `separate` 테이크가 있는 컷은 덮어쓰지 않는다.

---

### 1.4 원칙 C (BGM/OST 전 경로 영상 생성 금지 · 포스트프로덕션 전담)

1. **전 경로 생성 금지**: `audio_path`가 `native`, `separate`, `hybrid` 어느 경우든 영상 생성 프롬프트(`VPR` B1~B8), 이미지 생성 프롬프트(`IMG` I1~I7, `QA-m06`), 그리고 영상 단계 오디오 생성(`APR`의 `generation_input`)에는 **비배경음악(non-diegetic) BGM/OST 생성 지시를 넣지 않는다**.
2. **`use_stage` 강제**: `SND`, `audio-source-manifest-template.csv`, `CNT.layers.sound.cues`에 등록되는 모든 `MUS-nn`(BGM/OST) 큐는 **`use_stage = "post_only"`** 로 강제한다(`generation_input` 지정 금지, `index_lint` `IX09` 차단).
3. **역할 분리 (`QA-M24`, `QA-M19`)**:
   - **오케스트레이터 (`references/phase-contract.md:15`)**: `"음성/음악/SFX"`에서 **`"음악"`을 삭제**해 `"음성/SFX 실행자에 승인된 콜시트"`로 한정한다. `remix-shorts-flucto.md` 경로(외부 유튜브 클립 합성)는 원음 내 저작권 음악 감지·Content ID 고지 및 경량 `CueSheet`/면제 조건을 명시한다(`QA-M26`).
   - **프리프로덕션 (`sound-designer`)**: P2/P3에서 BGM/OST의 *서사적 기능·진입/퇴장 지점·대사 회피/덕킹 의도·금지 사항*을 `SND`와 `CNT.layers.sound.cues`에 설계(`design_only`/`post_only`)하고, 필요 시 스톡 후보 탐색만 수행한다(기존 `stock-audio-sourcing.md`, `docs/sound-sourcing-plan.md`의 P2 BGM 다운로드 완료 의무는 삭제하고 `suno-music` 배정은 `02-crew-roster.md:48`·`08-v1-migration.md:29`에서 포스트로 이관한다).
   - **프로덕션 (`video-production-skills`)**: `post_deferred`(`cue_kind == "bgm"` 또는 `use_stage == "post_only"` 또는 `post_deferred is True`, 레거시 `MUS-*` 포함) BGM/OST 큐를 영상 생성 `modality="audio"` 요구에서 제외하고, 메타데이터(`post_deferred_cues`)만 `Handoff`로 포스트에 전달한다.
   - **포스트프로덕션 (`video-postproduction-skills`)**: 확정된 편집 컷(`picture lock`) 길이에 맞춰 BGM/OST 최종 선곡/소싱(또는 사용자 승인된 AI 음악 생성 `suno-music`) → 청취 → 권리·Content ID·크레딧(`CueSheet`, `timeline_digest` 핀 포함) 확정 → 트림·루프·페이드·대사 위 덕킹 믹싱 → `DX`/`MX`/`FX` 버스 및 `LUFS`/True Peak 검수를 전담한다.
   - **예외: 비트 리듬 주도 편집 (`beat_locked_edit: bool = False`, `QA-M21`)**: 쇼츠/뮤직비디오형 비트 동기 몽타주는 `EditBrief.beat_locked_edit = True`로 명시한 경우에 한해 포스트 초입에서 `MUS` 사전 선정·비트 마커 확정 후 `picture-editor`가 비트에 맞춰 컷 편집하고, 이후 `CueSheet`에 최종 `timeline_digest`를 고정하는 역방향 경로를 허용한다.

---

## 2. 파일별 수정 계획표

> 각 행의 `현재 상태`는 실제 파일에서 확인한 `경로:줄`을 인용한다. `#121` QA §6에서 식별된 누락 파일을 전수 편입했다.

### 2.1 오케스트레이터 (`video-skills` 루트)

| 파일 경로 | 현재 상태 (경로:줄) | 변경 내용 | 신규 필드·함수·에러 코드 | 영향 테스트 |
|---|---|---|---|---|
| `SKILL.md` | `L19`(짜집기 쇼츠), `L35`(별도 오디오 선행 작업만 언급), `L37`(장비 콜시트), `L43`(원장 분리) | ① 오디오 3원칙(`native` 우선·참조 결속, `separate`/`hybrid` fallback, BGM/OST 포스트 전담) 라우팅 원칙 명시. ② `L35` "별도 오디오 경로"를 fallback(`separate`/`hybrid`) 전이 시에만 선행 음성 작업 배정하도록 한정. ③ `suno-music` 등 음악 생성은 포스트 전담 범위임을 명시 | — | `pytest qa/boundary-check.py` |
| `references/phase-contract.md` | `L13-17`(`L15` `"음성/음악/SFX"`), `L19-21`(사운드 인계), `L28-31`(`speech[].id`, `audio_cue_ids`), `L51`(`suno-music` source-only), `L60`(G5 오디오 청취) | ① `L15`에서 **`"음악"` 제거**(`"음성/SFX"`, `QA-M19`) 및 "`native` 우선 검증 → 실패/미지원 시 `separate`/`hybrid` 전이 후 선행 음성 작업"으로 확장. ② `native` 시 `REF-CHR-*-voice`/`speech-video`/`REF-NAR-voice` 등록·projection `asset_uses` 포함 규약 및 `AP-AUD` 승인 연계(`QA-m06`) 추가. ③ `MUS`는 `post_only`(`post_deferred`)로 projection에서 영상 생성 요구 제외 후 `post_deferred_cues`로 인계. ④ `suno-music` 호출을 포스트 단계 승인 배정으로 한정 | `audio_path` (`native`/`separate`/`hybrid`), `hybrid_strategy`, `post_deferred_cues`, `voice_reference`, `speech_video_reference` | `qa/boundary-check.py` 및 통합 계약 |
| `references/postproduction-slot.md` | `L11`(G5 오디오 청취), `L19-20`(IntakeRequest 음향/stem profile) | ① `IntakeRequest` 인계 항목에 `audio_path`, `clip_audio_paths`, `post_deferred_cues` 요약, `native` 클립 내장 오디오(`extracted_from_native`)/`hybrid` stem 구분 명세 추가. ② 포스트 `CueSheet`·권리·믹싱·어트리뷰션 완료를 `master_delivered` 필수 조건에 명시 | `audio_path`, `clip_audio_paths`, `post_deferred_cues`, `CueSheet` | `video-postproduction-skills/tests/test_intake.py`, `test_delivery.py` |
| `references/remix-shorts-flucto.md` *(QA §6 추가, `QA-M26`)* | `L17-25`(P1–P6 및 `audio_path` 없이 `flucto download` 클립 `-14 LUFS` 직행 믹스) | 외부 유튜브 클립 내 원음 음악/BGM의 Content ID·라이선스 확인 의무와 `audio_path="separate"`/`remix` 예외 시 경량 `CueSheet` 또는 비음악 증빙 조건 명시 | `CueSheet` 경량 예외 | 문서 계약 검증 |
| `docs/sound-sourcing-plan.md` & `docs/design.md` *(QA §6 추가, `QA-M24`, `QA-M26`)* | `sound-sourcing-plan.md:5-24`(P2에서 BGM·OST 스톡 다운로드 완료 요구) | P2 음원 확보 의무를 `AMB`/`SFX`/`VOC` 중심 및 `MUS` `post_only` 설계/후보 탐색으로 축소하고, BGM 최종 선곡·다운로드·`suno-music`·권리 확정을 포스트 전담(원칙 C)으로 정합 | — | 문서 정합 검증 |
| `qa/boundary-check.py` *(QA §6 추가, `QA-M05`)* | `L5`(`# How to run: python3 -m pytest qa/boundary-check.py -q`), `__main__` 없음 | 필요 시 신규 경계 검증 케이스(`audio_path`, `post_deferred_cues`, `"음악"` 제거) 추가; 실행 명령은 반드시 **`pytest qa/boundary-check.py`** 사용 | — | `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest qa/boundary-check.py -q -p no:cacheprovider` |

### 2.2 프리프로덕션 (`video-preproduction-skills/`)

| 파일 경로 | 현재 상태 (경로:줄) | 변경 내용 | 신규 필드·함수·에러 코드 | 영향 테스트 |
|---|---|---|---|---|
| `docs/design/07-video-prompt-spec.md` | `L22`, `L31`, `L50-54`, `L73`, `L87`, `L111`, `L120`(`C02a/C02b`), `L129-130`, `L135-156`(`L1`-`L20` 표, `QA-m01`), `L160-180`(사이드카 JSON 전체, `QA-m01`), `L187-196`(§9 `native`/`separate`) | ① **B6 규약 개편**: `<음악 방침>` 제거, 전 경로 BGM/OST 금지 선언(예외: `diegetic` 화면 내 음원만). ② **B3/사이드카**: `voice_references`(`CHR-nn` 및 `NAR`, `QA-M20`), `diegetic_music`, `hybrid_strategy`, `cut_audio_path`, `has_speech` 추가. ③ **§3/§4**: 클립 분할 시 대사 중간 절단 금지 규칙 및 `index.csv` 원컷(`Snn-Cnn`) 유지 + 사이드카 `split_from` 분할 규약(`QA-B06`) 명시. ④ **§5 (`L129-130`)**: 한/영 프롬프트 쌍(`SILENT`/`Nobody speaks`, `onscreen == False` 억제 문구) 정본 명시(`QA-m06`). ⑤ **§6 (`L135-156`)**: **`L23` 제거·번호 일원화(`QA-M02`)** — `L4` 확장(`onscreen: false` 억제 KR+EN), `L5` 확장(`hybrid`/`silent` 시 `B6`/`B1`/`B3`/`B7` 분기), `L10` 확장(`native_audio`·`dialogue_languages` verified), `L15` 확장(`separate`/`sfx_native` 대사 원생 금지 + 명시적 `cut_audio_path=="silent"` 4중 `SILENT`), `L21`(BGM 금지 + 부정선언 예외), `L22`(음성참조 결속)로 `prompt_lint.py`와 1:1 일치(`QA-m04`). ⑥ **§9**: `native` → `separate`/`hybrid` 3분기 표 개편 | `audio_path`, `hybrid_strategy`, `cut_audio_path`, `has_speech`, `split_from`, `voice_references`, `diegetic_music`, `L21`, `L22` | `test_prompt_lint.py`, `test_prompt_batch.py` |
| `docs/design/11-sound-sourcing-integration.md` & `sound-designer/references/stock-audio-sourcing.md` *(QA §6 추가, `QA-M24`)* | `11:L23, 30-31, 44-52, 60, 65-66`; `stock-audio-sourcing.md:5-51`(P2에서 BGM 스톡 다운로드 완료 의무) | ① `MUS-nn`(BGM/OST)은 전 경로 **`use_stage = "post_only"` 강제**(`generation_input` 승격 금지). ② `stock-audio-sourcing.md`의 P2 `MUS` 의무를 `design_only`/`post_only` 설계 및 후보 조사로 축소, 실제 선곡/구매/Suno는 포스트로 이관. ③ `REF-CHR-*-voice`/`speech-video`/`REF-NAR-voice`의 `rights → media → review` 등록 그래프 편입 | `use_stage` 제약(`MUS -> post_only`), `REF-CHR-*-voice/speech-video`, `REF-NAR-voice` | `test_sound_sourcing_contracts.py` |
| `docs/design/03-artifact-index.md` & `06-image-prompt-spec.md` *(QA §6 추가, `QA-m06`)* | `03:L18, 24, 33, 39(NAR), 89, 111, 120`; `06:L80-88`(이미지 금지 목록) | ① `03` `APR-nn`에서 `#music` 제거, `index.csv` 선택 열 `voice_ref`·`audio_path` 3종·`hybrid_strategy`·`NAR` (`REF-NAR-voice`) 문서화. ② `06-image-prompt-spec.md` §2.9 금지 목록에 음향/음악 지시 배제 1줄 추가 | `voice_ref`, `REF-NAR-voice` | `test_index_lint.py`, `test_artifact_templates.py` |
| `docs/design/13-execution-safety-contract.md` & `production-director/assets/execution-safety-template.json` | `13:L13-14, 31-36, 39`; `template:L5-13, L24`(`pilot_result`) | `audio_policy`/`dialogue_source` ↔ `audio_path`/`hybrid_strategy` 매핑 표 추가, Stage 1(`provisional`)→Stage 2(`pilot_result` PASS 후 `verified`, `QA-M07`) 절차, `sfx_source`, `bgm_owner: "post"`, `voice_ref_pins`, `audio_consistency_verdict` 추가 | `sfx_source`, `bgm_owner`, `voice_ref_pins`, `audio_consistency_verdict` | `test_execution_safety_contract.py` |
| `model-facts/_schema.md` | `L8-26`(`native_audio`, `dialogue_languages`, `reference_images_max`, `max_duration_s`, `aspects`, `ttl_days`) | `voice_reference`, `speech_video_reference`, `native_sfx`, `max_dialogue_s`, **`mode_reference_caps`** (`i2v`/`r2v`/`video_edit`/`video_extend`, `QA-B08`) 추가 | `voice_reference`, `speech_video_reference`, `native_sfx`, `max_dialogue_s`, `mode_reference_caps` | `test_model_facts.py` |
| `scripts/cp2/model_facts.py` | `L3`(`REQUIRED`), `L19`(`ttl_days`), `L26-29`(`def initial_audio_path(registry, today=None)`) | ① **`today=None`을 반드시 2번째 위치 인자로 유지**하고 신규 인자는 keyword-only(`*`)로 선언(`QA-B07`): `def initial_audio_path(registry, today=None, *, dialogue_language=None, require_voice_ref=False, pilot_passed=None):` → 기존 `initial_audio_path(reg(), D)` 호출 100% 호환. ② `native_audio` verified True + `dialogue_language` in `dialogue_languages`(verified) + (`pilot_passed is not False`) → `'native'`; `native_sfx`만 verified True이거나 pilot 부분 실패 시 `'hybrid'` 반환; 미지원/실패 시 `'separate'`. ③ `audio_gate(registry, audio_path, dialogue_language, today=None)` 추가 | `initial_audio_path()` 시그니처 고정, `audio_gate()` | `test_model_facts.py` (`L18, 19, 29` 유지 + 신규 테스트) |
| `scripts/index_lint.py` | `L15-24`, `L131-133`(`audio_path`), `L151`(`parse_cut(cut)`), `L157-158`(`separate` `audio_prompt`), `L170-176`(`REF_FIELDS` 해시·상태 검사, `QA-m01`) | ① `REF_FIELDS`에 `voice_ref='REF'` 추가. ② **`IX08`과 `IX11` 역할 분리(`QA-M04`)**: `IX08`은 `header['audio_path']` enum(`native \| separate \| hybrid`) 및 `hybrid_strategy` 정합 검증 전용으로 두고, **`IX11`**(`--stage prompt` 전용)은 `index-header.json`의 선택 필드 `model_facts_ref`(또는 `model_id`)가 있을 때만 `audio_path == 'native'`와 `native_audio`/`dialogue_languages` 모순을 검사. ③ **`IX09`**: `REF-SOUND-SOURCES` 또는 `SND` 메타데이터에 `use_stage`가 선언된 경우에만 `MUS-*`의 `generation_input`을 차단(바이너리 단독 `MUS-01@v1` 기존 테스트 호환). ④ **`IX10`**: `model_facts`에서 `voice_reference`/`speech_video_reference` 지원(`supported == True`)이 명시된 프로젝트이고 대사 존재 시 `voice_ref` 검사(미지정 시 통과). ⑤ `L151` `parse_cut(cut)`은 **`index.csv` 원컷(`Snn-Cnn`) 유지를 위해 무변경**(`QA-B06`) | `IX08` (enum), `IX09` (MUS non-post_only), `IX10` (voice_ref 조건부), `IX11` (model_facts 모순) | `test_index_lint.py`, `test_sound_sourcing_contracts.py` |
| `scripts/prompt_lint.py` | `L17-24` (`FIXED`), `L91-134` (`prose_findings`), `L136-160` (`reaction_order`), `L245-371` (`L1`-`L20`, `L267` 단일 `speaker`, `L341-352` `L15`/`L10`, `L349` TTL 30 하드코딩, `QA-m01`) | ① **`L21` (BGM/OST 금지, severity=`error`, `QA-B09`)**: `B1`–`B8` 스캔 전 **부정 금지 선언 전처리**(`no/without/avoid ... (music\|background music\|score\|soundtrack\|bgm\|ost)`, `무음악`, `배경음악[·\s]*없음`, `음악[을\s]*합성하지 않`, `BGM[·\s]*금지/없음`) 우선 제거, `"score"`는 음악 문맥(`background/film/musical/orchestral score` 또는 B6/B7)으로 한정, `B7` 부정 차단 블록과 사이드카 `diegetic_music` + `"no background score/BGM"` 면제 처리 → EP01 `VPR-01..06` 및 픽스처 오탐 0건. ② **`L22` (음성참조·겹침대사, `QA-M20`)**: `audio_path in ('native','hybrid')` + 대사 존재 + `voice_references` 활성 시 누락/해시 불일치 차단; `overlap` 다중 화자는 `speakers: list[str]` 또는 `separate` 요구. ③ **`L4` 확장 (`QA-M20`, `QA-m06`)**: `onscreen == False` 세그먼트에 한/영 억제 문구(입 다물기 / `does not speak` / `off-screen voice only`) 누락 시 경고/차단. ④ **`L5` 확장 (`QA-M01`)**: `audio_path == 'hybrid'` 또는 `cut_audio_path == 'silent'` 혼재 시 `B6`(및 4중 `SILENT` 선언이 붙는 `B1`/`B3`/`B7`) 해시 비교 분기/면제(`FIXED_GLOBAL` 분리 또는 `cut_audio_path`별 기준선 허용). ⑤ **`L15` 확장 (`QA-M02`)**: `separate` 또는 `sfx_native`에서 대사 원생 생성 금지; 무음 4중 `SILENT` 검사는 **사이드카에 명시적 `cut_audio_path == "silent"` (또는 `shot.silent_cut is True`)인 컷에만 한정**(한/영 정규식 쌍, `QA-m06`)해 기존 `ex02-fixed-34s`/`ex02-gen-split` 보존. ⑥ **`L10` 확장 (`QA-m01`, `QA-m04`)**: `L349`를 `facts.get('ttl_days', 30)`으로 수정, `audio_path == 'native'` 시 `native_audio`·`dialogue_languages` verified 검사(미검증 시 `'unverified'`, exit `3`) | `L21`, `L22`, `L4`/`L5`/`L10`/`L15` 확장 (`L23` 미사용) | `test_prompt_lint.py` (`L211` 및 `L223` `'Music ...'` 문구를 `'Ambience ...'`로 동반 이관, `QA-m01`) |
| `scripts/cp2/prompt_batch.py` & `scripts/prompt_batch_check.py` | `prompt_batch.py:15-51` (`PBG01`–`PBG04`, `QA-m01`); `prompt_batch_check.py:1-58` | ① **`QA-B06` (`index.csv` 원컷 유지 + 사이드카 `split_from`)**: `cp2/ids.py:26` `_CUT`과 `timeline_check.py:42`·`index_lint.py:151`은 **무변경**(`index.csv`는 `Snn-Cnn` 유지). 분할 생성 세그먼트는 사이드카 `shots[]`에서 `split_from: "Snn-Cnn"`(또는 `cut: "Snn-Cnn"` + `split_part`)으로 원컷을 가리키며, `PBG02`/`PBG03`이 동일 `split_from` 세그먼트들의 **시간 구간 분리합집합(`A∩B=∅, A∪B=board[cut]`)과 대사 분리합집합(`A∩B=∅, A∪B=board[cut].dialogue`)**을 합산 검증한다. ② **`PBG06`**: 분할 세그먼트 간 단일 `Dnnn` 중복/중간 절단 및 active speech 구간 내(`>= 0.3s` 무발화 틈 미확보) 분할을 `error`로 차단. ③ **`PBG05` (`QA-M03`, `QA-m01`)**: `packet.get('audio_path') in ('native','hybrid')`이고 (`voice_references` 존재 또는 `model_facts.voice_reference.supported is True`)일 때만 발동해 기존 `timeline`/`ex02-gen-split` 보존; `voice_ref_exception_rul` 핀 또는 `prompt_batch_check.py` 원장 대조로 `RUL` 변조 예외 허용 | `PBG05`, `PBG06`, `split_from`, `voice_ref_exception_rul` | `test_prompt_batch.py` |
| `scripts/cp2/ids.py` & `scripts/timeline_check.py` *(QA-B06 검증 확정)* | `ids.py:26, 55-60` (`_CUT = Snn-Cnn`), `timeline_check.py:42` | **코드 무변경 (`QA-B06` 확정 근거)**: `index.csv`는 원컷 `Snn-Cnn`을 유지하므로 `ids.py:26` `_CUT`·`timeline_check.py:42`·`index_lint.py:151`을 변경하지 않는다(`REF-CHR-nn-voice`/`REF-NAR-voice`는 `ids.py:47` 기존 `REF` 가변 tail이 이미 수용) | 무변경 (사이드카 `split_from` 채택) | `test_timeline_check.py`, `test_index_lint.py` |
| 템플릿·스킬·예시·설계문서 일괄 (`QA §6` 편입: `QA-M04`, `QA-M24`, `QA-M25`, `QA-M26`, `QA-m04`, `QA-m06`, `QA-m07`) | `storyboard-artist/assets/index-template.csv`, `index-header-template.json`, `SND/APR/VPR/VPR-map/CNT` 템플릿, `production-director`·`sound-designer`·`video-prompt-engineer`·`storyboard-artist`·`assistant-director`·`production-qa`·`performance-director`·`film-editor`, `docs/design/skill-descriptions.json`, `00/01/02/04/05/08/09/12/14`, `ledger-schema.md`, `docs/examples/{ref-prompt-01,synthetic-*}` | ① `index-template.csv`에 `voice_ref` 열, `index-header-template.json`에 `hybrid_strategy`·`model_facts_ref` 추가. ② `SND-template.md`·`APR-template.md`(#music 제거)·`VPR-template.md`(B6 BGM 금지)·`VPR-map-template.json`(`voice_references`/`diegetic_music`/`split_from`)·`CNT-template.md`(분할/대사절단 금지) 갱신. ③ `01-pipeline-and-gates.md:148-154`에 **`AP-AUD`**(유료 TTS/음성클론 승인 게이트) 추가, `02-crew-roster.md:48`·`08-v1-migration.md:29`에서 `suno-music` 포스트 이관. ④ `09-reference-prompt-learning.md:67` (`PP-21`) 및 `examples/` 3종(`masked-skeleton.md`, `slot-map.md`, `synthetic-laundromat-34s/fixture.md`, `synthetic-silent-20s/fixture.md`)을 3원칙·`post_only` 기준으로 개정. ⑤ `12-action-direction-contract.md:46` 오디오 단락에 BGM 금지/B6 정합, `14-nonverbal-visual-storytelling-contract.md:55-70` & `production-qa`/`performance-director`/`film-editor`/`assistant-director`/`ledger-schema.md:29`에 `DES-14`·`PBG06`·`REF-CHR-*-voice` 순서 반영. ⑥ **`video-prompt-engineer` frontmatter `description`은 `29/40` 단어(`SK03` 여유 11단어)를 유지하도록 최소 수정하고 변경 시 `docs/design/skill-descriptions.json` 동시 갱신**(`QA-m04`) | `voice_ref`, `hybrid_strategy`, `model_facts_ref`, `split_from`, `AP-AUD` | `test_artifact_templates.py`, `check_skills.py --json` (`SK03`/`SK05`/`SK06`) |

### 2.3 프로덕션 (`video-production-skills/`)

| 파일 경로 | 현재 상태 (경로:줄) | 변경 내용 | 신규 필드·함수·에러 코드 | 영향 테스트 |
|---|---|---|---|---|
| `production/upstream.py` | `L14`(`Upstream` `extra="ignore"`), `L17-19`(`Speech`), `L26-34`(`Shot`), `L65-68`(`Character`), `L80-85`(`Cue`), `L99-108`(`AssetUse`/`CoverageEnvelope` `Frozen`), `L111-138`(`derive_coverage`), `L152-234`(`derive_asset_uses`, `L231` 방출, `QA-m02`), `L242-265`(`verify_scope`) | ① `Cue`에 `cue_kind: Literal["sfx","ambience","bgm","diegetic"] = "sfx"`, `use_stage: Literal["generation_input","post_only","design_only"] = "generation_input"`, `post_deferred: bool = False` 추가. `Shot`에 `audio_path: AudioPath \| None = None`, `has_speech: bool \| None = None` 추가. `Character`에 `voice_reference_asset_id: str \| None = None`, `speech_video_reference_asset_id: str \| None = None` 추가. ② **`derive_coverage` `post_deferred` BGM 및 레거시 예외 (`QA-B10`, `QA-M09`)**: `cue_kind == "bgm"` OR `use_stage == "post_only"` OR `post_deferred is True` OR **(레거시 예외: `cue_kind`/`use_stage` 미지정 큐 중 `MUS-*` 접두사)** 인 큐는 `modality="audio"` `Requirement`에서 제외하고 `CoverageEnvelope.deferred_post_cues`로 분리한다. 대사 `speech`는 포스트 `intake_checks.py:46`·`quality_checks.py:59`와의 호환을 위해 `modality="audio"`를 유지하되 `Clip.audio_path`로 영상 생성 필요 여부를 분기한다(`QA-M09`). ③ **`derive_asset_uses` (`QA-B10`)**: `post_only`/`MUS-*` BGM 자산 및 `shot_id=None, start_s=None, end_s=None` 미연결 전역 큐가 전 샷 `AssetUse`로 자동 방출되지 않게 차단하고(`shot.audio_cue_ids` 또는 `_overlaps` 일치 시에만), `voice_reference_asset_id`/`speech_video_reference_asset_id`는 `native`/`hybrid` 발화 샷에 대해 `AssetUse` 방출 | `Cue.cue_kind`, `Cue.use_stage`, `Cue.post_deferred`, `Character.*_reference_asset_id`, `CoverageEnvelope.deferred_post_cues` | `tests/test_adapters.py`, `tests/test_coverage.py`, `tests/test_review_regressions.py` |
| `production/models.py` | `L29`(`Frozen`), `L50-55`(`Requirement`), `L68-77`(`Clip`, `QA-m02`), `L100-135`(`Playback`, `Take`), `L175-202`(`Capability`, `ApprovedConfig`), `L222-247`(`Binding`, `Prepared`), `L286-332`(`FlowReview`, `State`, `Handoff`) | ① `AudioPath = Literal["native", "separate", "hybrid"]`, `HybridStrategy = Literal["sfx_native", "cut_level"]`, `CutAudioPath = Literal["native", "separate", "silent"]`, `DeferredCue` (`Frozen`, `id` + `pin: Pin \| None` 또는 통일 규격, `QA-B03`) 정의. ② **`Clip`**: `audio_path: AudioPath = "separate"`, `hybrid_strategy: HybridStrategy \| None = None`, `cut_audio_path: CutAudioPath \| None = None`, `has_speech: bool = False`, `character_voice_refs: tuple[VoiceRefBinding, ...] = ()`, `post_deferred_cues: tuple[DeferredCue, ...] = ()`. ③ **`Capability`**: `voice_reference: bool = False`, `speech_video_reference: bool = False`, `dialogue_languages: tuple[Nonempty, ...] = ()`, `mode_reference_caps: dict[str, int] \| None = None` (`Frozen` 매핑 또는 전용 모델). ④ **`ApprovedConfig`/`Prepared`/`Take`**: `audio_path: AudioPath = "separate"`, `Take.external_audio_stems: tuple[Pin, ...] = ()`. ⑤ **`Playback`/`Handoff`**: `Playback.silent_narrative_watched: bool = False` (`DES-14`), `Handoff.audio_path: AudioPath = "separate"`, `Handoff.post_deferred_cues: tuple[DeferredCue, ...] = ()` | `AudioPath`, `HybridStrategy`, `CutAudioPath`, `VoiceRefBinding`, `DeferredCue`, `silent_narrative_watched`, `external_audio_stems` | 전 테스트 (`tests/conftest.py`, `tests/test_package.py`) |
| `production/approval.py` & `production/contracts.py` | `approval.py:11-12` (`clip_configuration_hash`), `L15-17` (`requested_audio`), `L20-32`; `contracts.py:11-60`, `L86-96` (`L92` `fingerprint`) | ① **하위호환 해시 보존 규칙 (`QA-B01`)**: `clip_configuration_hash()`(`approval.py:11-12`)와 `fingerprint()`(`contracts.py:92`)는 `clip.model_dump(mode="json")` 생성 시 신규 하위호환 필드(`audio_path`, `hybrid_strategy`, `cut_audio_path`, `has_speech`, `character_voice_refs`, `post_deferred_cues`)가 기본값(`"separate"`, `None`, `False`, `()`)일 때 **직렬화 페이로드에서 제외**한다. 이로써 `examples/authority.json:15` (`clip_hash: 8f4aa7af...`) 및 기존 `Selection.reviewed_fingerprint`가 100% 보존된다. ② **`requested_audio()` (`QA-B10`)**: `clip.audio_path == "separate"`(또는 `cut_audio_path in ("separate", "silent")`)일 때는 coverage의 `modality == "audio"`를 스캔하지 않고 `clip.audio_required`만 반환한다(EP01 `21/21` 호환). `native` 또는 `cut_audio_path == "native"`일 때만 coverage `audio` 요구를 합산한다. ③ `contracts.py` `validate_batch`: 동일 `character_id`의 `character_voice_refs` 핀·SHA-256 일치 검증(`ContractError("reference", ...)`) 및 분할 클립 대사 ID 중복/절단 차단 | 하위호환 해시 제외 규칙, `ContractError("reference", ...)` | `tests/test_bindings.py`, `tests/test_coverage.py`, `tests/test_revisions.py`, `tests/test_package.py` |
| `production/bindings.py` | `L25-27`(`needs_audio` → `capability.audio`), `L28`(`max_references`), `L43-46`, `L67-68` | ① `requested_audio(state, clip_id)` 기반 `capability.audio` 검사(`separate` 시 `capability.audio == False` 허용). ② `native` + 캐릭터 음성참조 존재 시 `capability.voice_reference`/`speech_video_reference` 지원 검증. ③ **Flow 슬롯 배분 우선순위 (`QA-B08`)**: 시각 정체성 > 주화자 1인 영상 참조 > 초과분 `cut_level` `separate` fallback; 무단 정지화면+오디오 MP4 래핑 차단 | `ContractError("voice_ref", ...)`, `ContractError("slot_cap", ...)` | `tests/test_bindings.py`, `tests/test_review_regressions.py` |
| `production/quality.py` | `L62-63`, `L67-69`(`requested_audio` vs `take.has_audio`/`audio_listened`), `L78`(`conditional` 금지 결함) | ① **모드별·더미 AAC 구분 검수 (`QA-M23`)**: `native` 발화/SFX 컷 → `take.has_audio == True` & `playback.audio_listened == True` 필수. `separate` 또는 `silent` 컷에서 `take.has_audio == True`가 관측되면(EP01 `raw_*.mp4`처럼 더미 2스트림 AAC 부착), `ffmpeg volumedetect`/`ebur128`로 실질 무음(`max_volume < -60 dBFS`)과 환각 발화/BGM(`unwanted_audio`/`unwanted_bgm`)을 구분해 실질 무음은 통과/무음화하고 유음 환각은 반려한다. ② `conditional` 금지 결함에 `"voice_drift"`, `"unwanted_bgm"` 추가, **연속 2회 `unwanted_bgm` 시 `separate` 자동 fallback 트리거**(`QA-M19`). ③ `DES-14` 무성 핵심 컷이면 `playback.silent_narrative_watched == True` 요구 | `unwanted_bgm`, `voice_drift`, `silent_narrative_watched` | `tests/test_quality.py`, `tests/test_consumed_approval.py` |
| `production/render.py` & `production/media.py` | `render.py:24` (`RenderManifest`, `QA-m05`), `L66-68` (`has_audio` 혼재 차단), `L74-84` (`atrim`/`-an` → `concat -c copy`); `media.py:68` | ① **단일 패스 `-filter_complex concat` conform (`QA-M12`)**: 배치 내 `width`/`height`/`fps`/`cfr`는 일치하나 `has_audio`가 혼재한 경우(유음 `native` + 무음 `silent`/`separate`), 기존 `concat -c copy` (`Non-monotonic DTS` 및 AAC priming 드리프트 위험)를 대체해 **유음 클립 ≥ 1개일 때 무음 클립에 `anullsrc`를 붙이고 `aresample`/`aformat`(`target_sr`, `stereo`)으로 통일한 단일 패스 `-filter_complex "...concat=n=N:v=1:a=1..."` 재인코드**를 수행한다. ② `RenderManifest`에 `audio_conform_applied: bool = False`, `silent_padded_clips: tuple[Nonempty, ...] = ()`, `audio_sample_rate: int \| None = None`, `audio_channels: int \| None = None` 기록. ③ `media.py:68` `MediaProbe`에 `audio_sample_rate`, `audio_channels` 옵셔널 확장 | `RenderManifest.audio_conform_applied`, `silent_padded_clips`, `MediaProbe.audio_sample_rate` | `tests/test_media.py`, `tests/test_cli.py`, `tests/test_review_regressions.py` |
| `production/handoff.py`, `adapters.py`, `scope.py`, `revisions.py` *(QA §6, `QA-M06`, `QA-M13`, `QA-m02`, `QA-m05`)* | `handoff.py:96, 104`, `adapters.py:97-112`, `scope.py:9-50`, `revisions.py` | ① `Handoff`에 `audio_path`, `post_deferred_cues`를 결정론적으로 생성해 `build_handoff(state, ...) == handoff` 불변식(`intake.py:51-52`) 유지(`QA-M13`). ② `audit_native`에 `audio`/`voice_reference` 포인터 감사 추가. ③ `scope.py` `revise_scope()`는 `coverage_source` 변경 전용으로 유지하고, `audio_path` fallback/원복 추적은 `Authority` 개정 및 `revisions.py` 이력으로 분리(`QA-M06`) | `Handoff.audio_path`, `Handoff.post_deferred_cues` | `tests/test_handoff.py`, `tests/test_reuse_scope.py`, `tests/test_adapters.py` |
| `schemas/*.schema.json` (12종) + **포스트 `post-state`/`intake-revision` 스키마** + `tests/test_package.py` + `examples/authority.json` | `check_package.py:55-59` (12종 검사); `test_package.py:35` (`state.schema.json`만 직접 비교, `QA-M14`); `bindings.schema.json` 최상위 `array`(`QA-m02`); 포스트 `post-state.schema.json`·`intake-revision.schema.json` (`QA-B02`) | ① 프로덕션 스키마 12종 전부 재생성(최상위 객체 11종 + 모든 `$defs` `additionalProperties: false`, `bindings.schema.json` 최상위 `array`). ② **`production/models.py`를 `$defs`에 내장하는 `video-postproduction-skills/schemas/post-state.schema.json`과 `intake-revision.schema.json`을 Phase 2에서 동반 재생성**(`QA-B02`). ③ `test_package.py`가 12종 스키마 전수를 검증하도록 확장(`QA-M14`). ④ `examples/authority.json`은 `QA-B01` 해시 제외 규칙으로 무수정 통과 보존 | 재생성된 스키마 12+2종 | `tests/test_package.py`, `check_package.py` |
| `*/SKILL.md`, `docs/operations.md`, `docs/design/00..04` *(QA §6 추가, `QA-M26`)* | `operations.md:23, 39`; `docs/design/{00-overview.md, 01-batch-contract.md, 02-reference-continuity.md, 03-execution-recovery.md, 04-qa-handoff.md}` | 스킬(`production-supervisor`, `generation-operator`, `take-reviewer`, `continuity-reviewer`, `production-handoff`), `operations.md`, 및 설계 정본 5종에 `audio_path` 3분기, Flow 슬롯 우선순위, `unwanted_bgm`/`voice_drift`, `render-review` conform, `post_deferred_cues` 인계 규칙 동기화 | — | `tests/test_package.py` |

### 2.4 포스트프로덕션 (`video-postproduction-skills/`)

| 파일 경로 | 현재 상태 (경로:줄) | 변경 내용 | 신규 필드·함수·에러 코드 | 영향 테스트 |
|---|---|---|---|---|
| `SKILL.md`, `postproduction-supervisor/SKILL.md`, `sound-editor-mixer/SKILL.md`, `postproduction-qa/SKILL.md`, `finishing-operator/SKILL.md`, `picture-editor/SKILL.md`, `caption-editor/SKILL.md`, `docs/operations.md`, `references/execution-contract.md`, `docs/design/{00,01,02,04,06}` *(QA §6 추가, `QA-M26`, `QA-m06`)* | `sound-editor-mixer:10-21`, `postproduction-qa:15-18`, `finishing-operator:10-17`, `execution-contract.md:24` | ① `sound-editor-mixer`: `post_deferred` BGM + `picture lock` 기반 스톡 소싱(또는 승인된 `suno-music`) → 청취 → 라이선스/Content ID 확인 → `CueSheet` 작성; **`native` 클립 간 통합 LUFS 측정/게인 평준화(`mix.volume`)·`AMB` 룸톤 베드·5~15ms 페이드 지침 추가(`QA-m06`)**. ② `picture-editor`: `protected_speech_ranges` 트림 가드(`QA-M20`) 및 `beat_locked_edit` 역방향 경로(`QA-M21`). ③ `references/execution-contract.md:24` 및 `docs/design/*` 5종에 `extracted_from_native`, `.ogg`/MP3 디코드, `CueSheet`·`PG6` 정본 반영 | — | `tests/test_package.py` |
| `postproduction/intake_models.py`, `intake.py`, `intake_checks.py`, `admission.py`, `edit_models.py`, `authority.py`, `state_models.py` *(QA-B03, QA-M08, QA-M09, QA-M11, QA-M13, QA-M20)* | `intake_models.py:3, 34, 47-58`; `intake.py:45-47, 51-53`; `intake_checks.py:46`; `admission.py:16-18, 71, 97, 108`; `edit_models.py:34-38` (`QA-m02`) | ① **`Frozen` & 타입 통일 (`QA-B03`)**: `ClipAudioPathEntry(Frozen)` (`clip_id: Nonempty`, `audio_path: Literal["native","separate","silent"]`, `has_speech: bool = False`)를 정의해 `IntakeRequest.clip_audio_paths: tuple[ClipAudioPathEntry, ...] = ()`로 선언(`dict` 금지). `IntakeRequest.post_deferred_cues: tuple[DeferredCue, ...] = ()`로 `Handoff.post_deferred_cues`와 타입을 일치시키고, `admission.py:16-18` `local_pin()` 어댑터로 `production.models.Pin` → `postproduction.common.Pin`을 변환한다. ② **`EditBrief` (`L34-38`)**: `bgm_policy`, `cue_sheet: Pin \| None = None`, `beat_locked_edit: bool = False` (`QA-M21`) 추가. ③ **`authority.py` & `PostState`/`IntakeRevision` (`QA-M08`, `QA-M11`)**: 포스트에서 신규 소싱·트림된 BGM 스템을 `PostState.post_stems` 또는 `IntakeRevision` 및 `AudioRightsGrant`로 등록해 `soundcraft.py:72`·`delivery_scope.py:47`·`delivery.py:64-66`·`editable_inventory.py:21`에서 정상 조회되도록 경로 개설. ④ **`intake.py:45-47, 51-53` (`QA-M13`)**: `build_handoff()` 결정론적 출력 보존 및 기존 아카이브 `schema_pin` 이관 조건 명시. ⑤ **`intake_checks.py:46` & `quality_checks.py:59` (`QA-M09`)**: `requirement.modality == "audio"` 유지 및 필요 시 `("audio", "separate_audio")` 호환, `protected_speech_ranges` (`EventAnchor` 또는 `film_readback.py`) 가드 추가(`QA-M20`) | `ClipAudioPathEntry`, `DeferredCue`, `IntakeRequest.audio_path`, `clip_audio_paths`, `post_deferred_cues`, `EditBrief.cue_sheet`, `beat_locked_edit`, `PostState.post_stems`, `AudioRightsGrant`, `protected_speech_ranges` | `tests/test_intake.py`, `tests/test_audio.py`, `tests/test_delivery.py` |
| **신규 큐시트 스키마** (`postproduction/cue_sheet_models.py`, `schemas/cue-sheet.schema.json`, `schema_catalog.py`, `manifest.json`, `package_models.py`, `package_checks.py`) + **기존 스키마 재생성** (`QA-B02`) | `schema_catalog.py:18-26` (14종); `manifest.json:46-61`; 신규 모델 부재 | ① **`CueSheet` (`format: "post-cuesheet/1"`) 및 `MusicCueEntry`**: `cue_id`, `title`, `composer_or_artist`, `source_url`, `asset: Pin`, `license_name_version`, `license_evidence: Pin`, `content_id_status` (`cleared \| claim_risk_monitored \| unknown \| blocked`), `credit_text`, `redistribute_with_editable: bool`, `use_purpose` (`bgm \| ost \| diegetic \| sfx`), `timeline_in_tc`/`timeline_out_tc`, `source_in_s`/`source_out_s`, `loop: bool`, `duck_under_dialogue_db: float`, **`timeline_digest: Nonempty`** (`QA-M21`: P7 타임라인 변경 시 큐시트·덕킹 엔벨로프 자동 `stale` 판정). ② **`schema_catalog.py` 동기화 및 `schemas/*.schema.json` 전수 재생성 (`QA-B02`)**: 신규 `cue-sheet.schema.json` + 수정된 `post-state.schema.json`, `intake-revision.schema.json`, `intake-request.schema.json`, `finishing-recipe.schema.json`(및 `edit-proposal.schema.json` 수정 시 포함) 전부 재생성 | `CueSheet`, `MusicCueEntry`, `timeline_digest`, `schemas/cue-sheet.schema.json` | `tests/test_package.py`, 신규 `tests/test_cue_sheet.py` |
| `postproduction/delivery_attribution.py`, `delivery.py`, `delivery_scope.py`, `delivery_models.py`, `quality.py`, `quality_models.py`, `quality_checks.py`, `conditions.py` *(QA §6, `QA-B04`, `QA-M08`, `QA-m05`)* | `delivery_attribution.py:17-25, 38-42`; `quality.py:82,84-85,99-103`; `delivery.py:59-66`; `conditions.py:41` | ① **`AttributionRecord` 스키마 확장 (`QA-M08`)**: `asset_kind: Literal["caption_style", "audio_music", "audio_stem"] = "caption_style"`, `style: Pin \| None = None`, `reference_use: Literal["concept_only", "licensed_pixels"] \| None = None`, `cue_id: Nonempty \| None = None`, `content_id_status: str \| None = None`로 재설계해 `Tool.EFFECTCRAFT`와 `Tool.SOUNDCRAFT`/`CueSheet`를 함께 수집(`records/attribution.json`). ② `delivery_scope.preflight()` & `PG6`: `CueSheet` 권리/크레딧 미확인(`unknown`/`blocked`) 차단. ③ `conditions.py:41`, `delivery.py:59-63`, `quality_models.py`, `delivery_models.py`의 무음/네이티브 오디오 분기 정합 | `AttributionRecord.asset_kind`, `content_id_status`, `cue_id` | `tests/test_review_attribution.py`, `tests/test_delivery.py`, `tests/test_quality.py` |
| `postproduction/audio.py`, `audio_models.py` (`QA-B05`, `QA-M11`, `QA-M22`) | `audio_models.py:7-15` (`role` 6종, `origin` 3종); `audio.py:38-80` (WAV/FLAC 전용, `L73-74` 차단) | ① **`audio_models.py` 확장 (`QA-B05`, `QA-M11`)**: `StemAsset.role`에 **`"DX_FX"` 추가**, `StemAsset.origin`에 **`"extracted_from_native"`** 및 **`"derived_from_cue"`** 추가, `source_video: Pin \| None = None` 및 `source_stem_pin: Pin \| None = None` 추가. ② **`audio.py` (`QA-B05`, `QA-M22`)**: `verify_stem()`(`L73-74`)이 `origin == "extracted_from_native"` (`source_video` 검증 + 추출 파형 일치) 및 `origin == "derived_from_cue"` (`source_stem_pin` + 큐 계보 확인)를 허용하게 수정. 포스트 소싱 오디오(MP3/WAV/FLAC/**`.ogg` Vorbis 32k/44.1k/96kHz**)는 `ffmpeg -map 0:a:0 -vn`으로 `mjpeg`/비오디오 메타 스트림을 제거하고 **`48kHz stereo`** WAV로 사전 디코드해 등록(`decode_to_48k_wav()` / `extract_native_audio()`) | `role="DX_FX"`, `origin="extracted_from_native"`, `origin="derived_from_cue"`, `source_video`, `source_stem_pin`, `extract_native_audio()` | `tests/test_audio.py` |
| `postproduction/backends/sound_models.py`, `sound_native.py`, `sound_readback.py`, `soundcraft.py` (`QA-M11`, `QA-m02`, `QA-m05`) | `sound_models.py:15-36` (`QA-m02`); `sound_readback.py:30-33, 46-57`; `soundcraft.py:69-70, 72, 82-83`; `sound_native.py:12` | ① **`SoundCue` 확장**: `source_in_sample: Frame = 0`, `length_samples: Positive \| None = None`, `bus: Literal["DX", "MX", "FX", "AMB"] = "DX"`, `fade_in_samples: Frame = 0`, `fade_out_samples: Frame = 0`, `gain_envelope: tuple[GainKeyframe, ...] = ()`. ② **`SoundRecipe` 확장**: `allow_picture_audio: bool = False` (기본 `False` 하위호환 유지). ③ **`soundcraft.py` (`L69-70, 72, 82-83`)**: `allow_picture_audio=True`일 때 유음 `picture.has_audio` 허용, `state.intake.request.stems` + `state.post_stems` 모두에서 스템 조회(`QA-M11`), `L82` 길이 검사를 `length_samples` 기반으로 수정. ④ **`sound_readback.py`**: 트림·페이드·구간별 게인 엔벨로프 오라클 수식 반영(CLI 런타임 미지원 시 FFmpeg 사전 가공 `origin="derived_from_cue"` 스템 경로 병용) | `SoundCue.source_in_sample`, `length_samples`, `bus`, `fade_in/out_samples`, `gain_envelope`, `SoundRecipe.allow_picture_audio` | `tests/test_soundcraft.py` (`allow_picture_audio=False` 불변 + 신규 테스트) |
| `postproduction/finishing_models.py`, `finishing.py`, `finishing_admission.py`, `finishing_binding.py`, `backends/finishing.py`, `backends/finishing_native.py`, `backends/finishing_audio.py`, `quality.py`, `delivery.py`, `backends/filmcraft.py`, `film_native.py`, `film_readback.py`, `tests/support.py` (`QA-B04`, `QA-m02`, `QA-m05`) | `finishing_models.py:12-18` (`mix: Nonempty`); `finishing.py:25-60` (`L38` `mix.kind=="audio"`); `finishing_admission.py:21`; `finishing_binding.py:31-40`; `backends/finishing.py:128-130` (`QA-m02`); `backends/finishing_native.py:30, 49-58, 65`; `backends/finishing_audio.py:30-58`; `quality.py:82, 84-85`; `delivery.py:59-63`; `filmcraft.py:148, 173` | **전 모듈 일괄 `mix_mode` 분기 (`QA-B04`)**: `FinishingRecipe.mix: Nonempty \| None = None` 및 `mix_mode: Literal["soundcraft_mix", "native_picture_audio", "silent_master"] = "soundcraft_mix"` 신설. ① `finishing.py`/`finishing_admission.py`/`finishing_binding.py`: `mix_mode != "soundcraft_mix"`이면 `mix` 아티팩트/`verify_mix_binding` 생략, `silent_master`는 `Change.AUDIO` 면제, `native_picture_audio`는 `picture` 오디오 트랙 존재 검증. ② `backends/finishing_native.py`: `native_picture_audio` 시 `V1 audio=True`·`A1` 생략, `silent_master` 시 `V1 audio=False`·`A1` 생략. ③ `backends/finishing_audio.py` & `backends/finishing.py:128-130`: `verify_mix()` 및 `facts.has_audio` 검사를 `mix_mode`로 분기(`silent_master`는 `has_audio == False` 허용). ④ `postproduction/quality.py:82, 84-85` (`PG5`): `verify_encoding(..., audio_required=(mix_mode != "silent_master"))` 및 `facts.has_audio == (mix_mode != "silent_master")`. ⑤ `delivery.py:59-63`: `mix is None` 처리. ⑥ `FilmCraftBackend` (`filmcraft.py`/`film_native.py`): 유음+무음 혼재 시 타임라인 무음 처리 일관화 | `FinishingRecipe.mix: Nonempty \| None`, `FinishingRecipe.mix_mode` | `tests/test_finishing.py`, `tests/test_review_finishing_binding.py`, `tests/test_filmcraft.py`, `tests/test_quality.py` |
| `caption-direction/assets/caption_design/selector.py` & `caption-direction/scripts/compose_kit.py` *(경로 보정, `QA-m02`, `QA-m05`)* | `selector.py:45`, `caption-direction/scripts/compose_kit.py:145, 174, 203` | **코드 충돌 회피 유지 + 매핑 규칙 명시**: `audio_mode: Literal["vo", "silent"]`는 그대로 보존하고, 호출 측에서 `audio_path`와 무관하게 실제 발화 여부(`has_speech`)에 따라 `audio_mode` (`"vo"` vs `"silent"`)를 매핑한다(`QA-m05`) | 없음 (충돌 회피 + 매핑 규칙) | `caption-direction/assets/tests/` (`282 passed` 유지) |

---

## 3. 엣지케이스 분석

### 3.1 오프스크린 내레이션(`onscreen: false` / `NAR`), 다중 화자(`overlap`), 무음컷(`Silent Cut`)
- **오프스크린 내레이션 (`NAR` 또는 `onscreen: false`, `QA-M20`, `QA-m06`)**:
  - *규약*:
    1. `03-artifact-index.md:39`의 내레이터 `NAR`은 `REF-NAR-voice` 및 `voice_references["NAR"]`를 정식 허용한다(`QA-M20`).
    2. `native` 시 B5에 한/영 억제 문구(한국어: `"화면 안 인물은 입을 다물고 말하지 않는다. 목소리는 화면 <방향/오프스크린>에서만 들린다"` / 영어: `"On-screen characters keep their mouths closed and do not speak; off-screen voice only from <direction>"`)를 필수 기재하고, **`prompt_lint.py` `L4` 확장**(또는 `L22`)에서 `onscreen == False` 세그먼트에 대해 한·영 정규식 쌍으로 검사한다(`QA-M20`, `QA-m06`).
    3. 파일럿에서 화면 내 인물이 입을 움직이는 결함이 반복되면 T3에 따라 해당 컷을 `audio_path="hybrid"`, `hybrid_strategy="cut_level"`, `cut_audio_path="separate"`로 전이해 무음 영상 생성 + 별도 내레이션 TTS/성우 스템을 포스트에서 얹는다.
- **다중 화자 · 동시 겹침 대사 (`overlap`, `QA-B08`, `QA-M20`)**:
  - *규약*: `prompt_lint.py:267`의 세그먼트 단일 `speaker` 제약을 보완해, 2인 이상 동시 발화(`overlap:D004+D005`) 세그먼트는 사이드카에 `speakers: list[str]`를 선언하고 `mode_reference_caps` 초과 또는 `video_edit` 1동영상 제한 충돌 시 T5(`hybrid` + `cut_level`, `cut_audio_path="separate"`)로 분리 처리한다.
- **무음컷·무발화컷 (Silent / Non-speech Cut, `QA-M02`, `QA-M23`, `QA-m06`)**:
  - *규약*:
    1. **프리 (`L15`, `QA-M02`)**: 사이드카에 명시적으로 **`cut_audio_path == "silent"` (또는 `shot.silent_cut is True`)** 가 지정된 컷에만 `07-video-prompt-spec.md:111`의 4중 `SILENT` 선언(B1·B3·B5·B7, 한/영 쌍 `"SILENT" / "Nobody speaks, no dialogue, no voice, no background music"`, `QA-m06`)을 강제한다(일반 비발화 세그먼트에는 미적용하여 기존 `ex02-fixed-34s`/`ex02-gen-split` 보존). SFX/AMB만 필요한 무발화 컷은 `"Nobody speaks, no dialogue, no voice, no background music; <SFX/AMB> only"`를 사용한다.
    2. **프로 (`quality.py`, `render.py`)**: `separate`/`silent` 컷에 `take.has_audio == True`가 관측되면 `ffmpeg volumedetect`로 실질 무음(`max_volume < -60 dBFS`) 여부를 판별해 더미 AAC 트랙은 통과시키고, 유음 환각/BGM 유입만 `unwanted_speech`/`unwanted_bgm`으로 반려한다(`QA-M23`). `render.py`는 단일 패스 `-filter_complex concat`과 `anullsrc` 패딩으로 유음/무음 혼재 conform을 통과시킨다(`QA-M12`).
    3. **포스트 (`DES-14`)**: `native` 컷 간 무핸들 `(0,0)` 구조(`handoff.py:104`)에서 생기는 룸톤 단절 및 클립 간 음압 편차는 `sound-editor-mixer`가 클립별 통합 LUFS 평준화(`mix.volume`)·`AMB` 룸톤 베드·5~15ms 페이드로 보강하고(`QA-m06`), `postproduction-qa`가 무음 1회 재생 후 유음 대조(`DES-14`)로 검수한다.

### 3.2 성우 음색 일관성 부재 (참조 미지원 모델 · 클립 간 음색 드리프트)
- **참조 지원 모델**: `voice_reference` / `speech_video_reference` 핀을 §1.2 A-2 슬롯 배분 우선순위에 따라 결속한다.
- **참조 미지원 모델 (`QA-M07`, `QA-M18`)**:
  - 1개 GEN 독백(`single-GEN monologue`)은 `CHR#voice-identity` + `VOC-nn` + 파일럿(`pilot_result`)으로 `native` 진행 가능.
  - 2개 이상의 `GEN`/`Clip`에 걸친 동일 화자는 `native (provisional, pilot_required)`로 인계해 P6/QA4 이후 `AP-VID` 파일럿(2컷 연속 생성 + `continuity-reviewer` 교차 청취)을 수행한다. 실패 시 T4로 `separate`/`hybrid` fallback하며, **이미 생성된 온스크린 발화 `native` 테이크는 폐기 후 무음 재생성**한다(`QA-M18`).
- **음성 참조 품질/동의 부재**: 승인된 `REF-*-rights` 및 `REF-*-review` 없이 무단 음성 클론을 만들지 않는다(사용자 승인 필요).

### 3.3 클립 분할 시 대사 중간 절단 방지 (P6 `split_from` + P7 `protected_speech_ranges`)
- **P6 `GEN` 분할 규약 — `index.csv` 원컷 유지 + 사이드카 `split_from` (`QA-B06`)**:
  - `index.csv`는 반드시 보드의 원컷 ID(`Snn-Cnn`)만 유지한다. 따라서 `cp2/ids.py:26` `_CUT` 정규식(`Snn-Cnn`), `index_lint.py:151`, `video-preproduction-skills/scripts/timeline_check.py:42`는 **변경하지 않는다**.
  - 한 컷이 `model_facts.max_duration_s`보다 길어 복수 `GEN`으로 나눌 때는 프롬프트 배치 사이드카(`VPR-nn.map.json` `shots[]`)에서 **`split_from: "Snn-Cnn"`** (및 구간 인덱스)으로 원컷을 가리킨다.
  - **무발화 경계 분할 원칙**: 대사(`Dnnn`)가 진행 중인 구간 내부 분할은 금지하며, `Nobody speaks` 무발화 틈(`>= 0.3s`) 또는 문장 종결 후에만 분할한다. 단일 `Dnnn` 자체가 `max_duration_s` 초과 시 `SCR` 문장을 2개 `D` ID로 분할하거나 `separate`/`hybrid` 연속 TTS로 전환한다.
  - **기계 검사 (`cp2/prompt_batch.py`)**: `PBG02`/`PBG03`은 동일 `split_from`을 공유하는 분할 세그먼트들을 합산해 시간 구간 분리합집합(`A ∩ B = ∅`, `A ∪ B = board[cut]`)과 대사 분리합집합(`A ∩ B = ∅`, `A ∪ B = board[cut].dialogue`)을 검증하고, **`PBG06`** 이 단일 `Dnnn` 분할·중복·active speech 내부 분할을 `error`로 차단한다.
- **P7 포스트 편집 트리밍 가드 (`QA-M20`)**:
  - `picture-editor`가 `native` 유음 클립을 `Trim`/`SourceRange`로 재단할 때 대사(`Dnnn`) 발화 구간 중간이 잘리지 않도록 `intake_models.py` (`EventAnchor` 확장 또는 `protected_speech_ranges`) 및 `backends/film_readback.py`에서 보호 구간 침범을 차단한다.

### 3.4 화면 내 음원 (Diegetic Music) & 부정 선언 예외 (`QA-B09`)
- 극 중 공간에서 직접 발생하는 음악(라디오·TV·악기 연주)만 `SND`에서 `cue_kind = "diegetic_source"` + 소품(`PRP-nn`) 연결로 허용한다.
- **BGM 금지 린트(`L21`) 예외 요건 (`QA-B09`)**:
  1. **부정 선언 전처리 우선 면제**: `"no music"`, `"no background music"`, `"no background score/BGM"`, `"without music/score/soundtrack"`, `"무음악"`, `"배경음악 없음"`, `"음악을 합성하지 않고"`, `"BGM 금지"` 등 부정 금지 선언 문맥은 `L21` 스캔 전 제거한다. `"score"`는 음악 문맥(`background/film/musical/orchestral score` 또는 `B6`/`B7` 블록)으로 한정해 일반 영어 단어 `"score"` 오탐을 막는다.
  2. **Diegetic 면제**: 사이드카에 `diegetic_music: [{"shot": "S01-C02", "cue": "SFX-03@v1", "source_prop": "PRP-04"}]`가 등록되어 있고 B6가 `"diegetic <사물> sound only, no background score/BGM"` 형태를 갖춘 경우만 허용한다.
  3. 실존 상업곡 무단 재생은 금지하며 포스트 교체 필요 시 무음/클린 룸톤 촬영 후 포스트에서 `diegetic` 스템으로 합성한다.

### 3.5 기존 `separate` 프로젝트 · EP01 실작품 · 회귀 테스트 하위호환 (`QA-B01`, `QA-B10`, `QA-B11`, `QA-M22`, `QA-M23`)
- **기존 `separate` 프로젝트/픽스처**:
  - `tests/fixtures/ex02-gen-split/VPR-01.map.json:144-145`, `VPR-02.map.json:124-125`, `docs/examples/synthetic-silent-20s/fixture.md:22`, `qa/wo-07/*`, `qa/wo-09/*`는 `audio_path == "separate"`로 정상 동작을 유지한다.
  - `video-production-skills/examples/*.json` (`state.json`, `coverage.json`, `capability.json`, `authority.json`, `bindings.json`): `models.py` 신규 필드는 기본값(`audio_path="separate"`, `()`, `False`)을 가지며, **`approval.py:11-12` (`clip_configuration_hash`) 및 `contracts.py:92` (`fingerprint`)가 기본값 신규 필드를 직렬화에서 제외(`QA-B01`)** 하므로 `examples/authority.json:15` (`clip_hash: 8f4aa7af...`)가 무수정 보존된다.
  - `StemAsset.origin = "provided_separate"`, `fixture(..., with_audio=False)`, `SoundRecipe.allow_picture_audio = False` 기본값을 유지해 기존 `test_soundcraft.py` 계약을 깨뜨리지 않는다.
- **EP01 실작품 하위호환 및 마이그레이션 (`QA-B10`, `QA-B11`, `QA-M22`, `QA-M23`)**:
  - `video-skills` 내부에는 EP01 산출물이 0건이다. 외부 EP01(`/home/declan/Documents/Media_Studio/완전체의_멸종_EP01`)에 대해서는 다음 5가지를 보장한다:
    1. **프롬프트 `L21` 무오탐 (`QA-B09`)**: `VPR-01..06.md`의 `"무음악 정적"`, `"음악을 합성하지 않고"` 및 `SC-01..21.txt`의 `"no music"`이 부정 선언 전처리로 `L21` error `0`을 유지한다.
    2. **프로덕션 `requested_audio()` 및 레거시 `MUS-*` 재투영 호환 (`QA-B10`)**: `state-v1.json`의 21클립(`audio_required=False`, `audio_path` 미기재 → `"separate"`)에 대해 `requested_audio()`가 `21/21 False`를 반환하도록 분기한다. `production-input-v1.json`처럼 `cue_kind`/`use_stage`가 없는 레거시 큐는 `MUS-*` 접두사/`audio_path=="separate"` 조건으로 `post_deferred` 제외 및 `shot_id=None` 자동 결속을 차단한다.
    3. **더미 무음 AAC & `v2/`·`ProjectSnapshot`·괄호 로케이터 (`QA-M23`)**: `아카이브/06_takes/*.mp4`의 더미 2스트림 `aac`는 `volumedetect` 실질 무음(`<-60 dBFS`)으로 구분하고, `v2/` 서브루트·`{"production": State}` (`ProjectSnapshot`) 언랩·`APR-01@v4(voice-D001)` 괄호 로케이터(`index_lint.py:176`) 호환을 유지한다.
    4. **스톡 오디오 `.ogg`/32k/96kHz/`mjpeg` 디코드 (`QA-M22`)**: `post_audio/` 내 `.ogg` Vorbis 및 `mjpeg` 커버 포함 MP3를 `ffmpeg -map 0:a:0 -vn`으로 `48kHz stereo` WAV로 디코드한다.
    5. **EP01 성우 음성 `REF-CHR-*-voice` 이관 3대 선행 게이트 (`QA-B11`)**: `D001/D005/D010` (`CHR-01`), `D002` (`CHR-02`), `D004` (`CHR-03`) 클린 드라이 WAV가 물리적으로 존재하나, 현재 `voice_id=null`·권리/동의 미비·사람 청취 0건·`D004` CER `0.1379`/`D007` `-4.4`반음 편차 상태이므로 다음 3게이트를 모두 통과하기 전에는 `REF-CHR-*-voice`로 등록할 수 없다:
       - ① 원천 TTS 제공자 라이선스 + 상업·AI 음성 컨디셔닝/클론 동의(`REF-CHR-nn-voice-rights`, `rights_status="cleared"`)
       - ② 사람 귀 실청취 검증(`REF-CHR-nn-voice-review`)
       - ③ 5–15s 클린 발음·음질 적합성 확인(`D004`/`D007` 재검토 또는 제외). 미충족 시 `separate` + 사용자 승인 신규 TTS 캐스팅으로 fallback한다.
- **기존 테스트 무회귀 원칙 (`QA-m01`)**:
  - `video-preproduction-skills/tests/test_prompt_lint.py:211` (`'Music rises in the last 2 seconds.'`) 및 `L223` (`'Music follows the final frame of shot 1.'`) 2건만 비음악 사운드 문구(`'Ambience rises...'` / `'Ambience follows...'`)로 이관하고, `L21` 차단·면제 테스트를 별도로 추가한다. 나머지 기존 통과 테스트는 100% 무수정 통과해야 한다.

---

## 4. 단계별 구현·검증 계획

### Phase 1 — 오케스트레이터·프리프로덕션 (문서·스키마·린트)
- **대상 파일**:
  - 루트: `SKILL.md`, `references/phase-contract.md`, `references/postproduction-slot.md`, `references/remix-shorts-flucto.md`, `docs/sound-sourcing-plan.md`, `docs/design.md`, `qa/boundary-check.py`
  - 프리: `docs/design/{00-overview.md, 01-pipeline-and-gates.md, 02-crew-roster.md, 03-artifact-index.md, 04-qa1-audience-reaction.md, 05-conti-collaboration.md, 06-image-prompt-spec.md, 07-video-prompt-spec.md, 08-v1-migration.md, 09-reference-prompt-learning.md, 11-sound-sourcing-integration.md, 12-action-direction-contract.md, 13-execution-safety-contract.md, 14-nonverbal-visual-storytelling-contract.md, skill-descriptions.json}`, `sound-designer/references/stock-audio-sourcing.md`, `production-ledger/references/ledger-schema.md`, `model-facts/_schema.md`, `scripts/cp2/model_facts.py`, `scripts/index_lint.py`, `scripts/prompt_lint.py`, `scripts/cp2/prompt_batch.py`, `scripts/prompt_batch_check.py`, `production-director/`·`sound-designer/`·`video-prompt-engineer/`·`storyboard-artist/`·`assistant-director/`·`production-qa/`·`performance-director/`·`film-editor/` 스킬 및 템플릿(`index-template.csv`, `index-header-template.json`, `SND/APR/VPR/VPR-map/CNT/execution-safety`), `docs/examples/{ref-prompt-01/*, synthetic-laundromat-34s/fixture.md, synthetic-silent-20s/fixture.md}` (`cp2/ids.py`·`timeline_check.py`는 `split_from` 채택으로 무변경).
- **선행 실패 테스트 (TDD Red)**:
  - `tests/test_model_facts.py`: `test_initial_audio_path_preserves_positional_today_arg` (`QA-B07`), `test_initial_audio_path_returns_hybrid_when_sfx_only_or_pilot_partial`, `test_initial_audio_path_falls_back_to_separate_when_language_unsupported`
  - `tests/test_index_lint.py`: `test_index_rejects_invalid_audio_path_IX08`, `test_index_checks_model_facts_conflict_on_prompt_stage_IX11`, `test_index_blocks_mus_as_generation_input_IX09`, `test_index_requires_voice_ref_when_native_model_supports_it_IX10`
  - `tests/test_prompt_lint.py`: `test_prompt_blocks_bgm_ost_in_all_audio_paths_L21`, `test_prompt_allows_negated_music_and_diegetic_pin_L21` (`QA-B09`), `test_prompt_blocks_missing_voice_ref_on_native_L22`, `test_prompt_checks_bilingual_offscreen_suppression_L4`, `test_prompt_requires_quad_silent_only_on_explicit_silent_cut_L15`, `test_prompt_allows_hybrid_b6_divergence_L5`
  - `tests/test_prompt_batch.py`: `test_batch_rejects_mismatched_character_voice_ref_PBG05`, `test_batch_supports_split_from_partition_and_blocks_mid_dialogue_split_PBG06` (`QA-B06`)
- **검증 명령**:
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills/video-preproduction-skills && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` (기준선 **273** + 신규 통과)
  - `PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_skills.py --json` (`SK03`/`SK05`/`SK06` `findings: []`)
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest qa/boundary-check.py -q -p no:cacheprovider` (`3+ passed`, `QA-M05`)
- **완료 조건**: 신규 테스트 전부 PASS, 기존 273개 회귀 없음(`test_prompt_lint.py:211, 223` 이관 외 무변경), `07-video-prompt-spec.md` §6 표 ↔ `prompt_lint.py` 규칙 1:1 일치(`QA-m04`), `video-prompt-engineer` `description` `≤40`단어 및 `skill-descriptions.json` 동기화.

### Phase 2 — 프로덕션 (모델·스키마·커버리지·컨폼·검수)
- **대상 파일**:
  - `video-production-skills/production/{upstream.py, models.py, approval.py, bindings.py, contracts.py, quality.py, render.py, media.py, handoff.py, adapters.py, scope.py, revisions.py}` (`scope.py` 포함, `QA-m02`)
  - `video-production-skills/schemas/*.schema.json` (12종 재생성) + **`video-postproduction-skills/schemas/{post-state.schema.json, intake-revision.schema.json}` 동반 재생성 (`QA-B02`)** (각 모델 `model_json_schema()` 덤프 재생성 절차 사용, `QA-M14`)
  - `video-production-skills/tests/test_package.py` (12종 스키마 전수 검증 확장, `QA-M14`), `*/SKILL.md`, `docs/operations.md`, `docs/design/{00-overview.md, 01-batch-contract.md, 02-reference-continuity.md, 03-execution-recovery.md, 04-qa-handoff.md}` (`examples/authority.json` 무수정 보존, `QA-B01`)
- **선행 실패 테스트 (TDD Red)**:
  - `tests/test_adapters.py`: `test_derive_coverage_excludes_post_deferred_bgm_and_legacy_mus_from_audio_requirement` (`QA-B10`), `test_derive_asset_uses_binds_character_voice_and_speech_video_refs`
  - `tests/test_bindings.py`: `test_bindings_enforces_slot_cap_priority_and_consistent_voice_ref` (`QA-B08`), `test_bindings_allows_separate_when_capability_audio_false`, `test_requested_audio_returns_false_for_legacy_separate_state` (`QA-B10`)
  - `tests/test_revisions.py` / `test_package.py`: `test_clip_hash_and_fingerprint_preserve_authority_example_when_defaults_used` (`QA-B01`), `test_all_12_schemas_match_runtime` (`QA-M14`)
  - `tests/test_quality.py`: `test_quality_rejects_unwanted_bgm_triggers_auto_fallback_after_two_strikes` (`QA-M19`), `test_quality_treats_dummy_silent_aac_as_silent_on_separate_cut` (`QA-M23`)
  - `tests/test_media.py`: `test_render_review_conforms_mixed_has_audio_and_silent_clips_with_filter_complex_concat` (`QA-M12`)
- **검증 명령**:
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills/video-production-skills && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` (기준선 **154** + 신규 통과)
  - `PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_package.py --json` (`findings: []`)
  - `basedpyright production` (`0 errors`)
  - `cd ../video-postproduction-skills && PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_package.py --json` (Phase 2 직후 `post-state.schema.json`·`intake-revision.schema.json` 동기화 확인, `QA-B02`)
- **완료 조건**: 프로 12종 및 포스트 연동 2종 스키마 drift 0건, `examples/*.json` 및 기존 154개 테스트 100% 통과, `basedpyright` 0 errors.

### Phase 3 — 포스트프로덕션 (BGM/OST 설계·소싱·큐시트·권리·유음 믹싱·피니싱)
- **대상 파일**:
  - `video-postproduction-skills/{SKILL.md, manifest.json, docs/operations.md, references/execution-contract.md, docs/design/{00-overview.md, 01-input-timeline-contract.md, 02-backends-and-execution.md, 04-gates-and-delivery.md, 06-environment-and-installation.md}}`, `{postproduction-supervisor, sound-editor-mixer, postproduction-qa, finishing-operator, picture-editor, caption-editor}/SKILL.md`
  - `postproduction/{intake_models.py, intake.py, intake_checks.py, admission.py, edit_models.py, authority.py, state_models.py, cue_sheet_models.py(신규), schema_catalog.py, package_models.py, package_checks.py, delivery_attribution.py, delivery.py, delivery_scope.py, delivery_models.py, quality.py, quality_models.py, quality_checks.py, conditions.py, audio.py, audio_models.py, finishing_models.py, finishing.py, finishing_admission.py, finishing_binding.py}`
  - `postproduction/backends/{sound_models.py, sound_native.py, sound_readback.py, soundcraft.py, finishing.py, finishing_native.py, finishing_audio.py, filmcraft.py, film_native.py, film_readback.py}`, `tests/support.py`
  - **`schemas/cue-sheet.schema.json` (신규) + 변경 모델 전체 대응 `schemas/*.schema.json` 재생성 (`post-state`, `intake-revision`, `intake-request`, `finishing-recipe`, 필요 시 `edit-proposal`, `QA-B02`)**
- **선행 실패 테스트 (TDD Red)**:
  - `tests/test_intake.py`: `test_intake_accepts_frozen_clip_audio_paths_and_local_pin_deferred_cues` (`QA-B03`)
  - `tests/test_cue_sheet.py`: `test_cue_sheet_validates_music_rights_content_id_timecodes_and_timeline_digest` (`QA-M21`), `test_cue_sheet_blocks_unknown_or_blocked_license`
  - `tests/test_review_attribution.py`: `test_attribution_collects_soundcraft_and_bgm_credits_into_manifest` (`QA-M08`)
  - `tests/test_audio.py`: `test_extract_native_audio_dx_fx_and_decode_ogg_mjpeg_to_48k_stereo` (`QA-B05`, `QA-M22`)
  - `tests/test_soundcraft.py`: `test_soundcraft_mixes_native_picture_audio_with_ducked_bgm_trim_and_post_stems` (`QA-M11`), `test_soundcraft_rejects_unapproved_picture_audio_by_default`
  - `tests/test_finishing.py` & `test_quality.py`: `test_finishing_and_pg5_support_native_picture_audio_and_silent_master` (`QA-B04`), `test_picture_trim_blocks_splitting_protected_speech_range` (`QA-M20`)
- **검증 명령 (`QA-M10`)**:
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills/video-postproduction-skills && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` (기준선 **433 passed** + 신규 통과; 호스트 백엔드 버전차 기존 실패 6건[`filmcraft 0.21.0` `schema_version=19` vs `17` 5 errors + `effectcraft 0.26.0` `test_review_progress.py:8` 1 failed]은 아키텍처 무관 환경 편차로 분리 기록)
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills/video-postproduction-skills/caption-direction/assets && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` (**282 passed** 무회귀 확인, `QA-M10`)
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills/video-postproduction-skills && PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_package.py --json` (`ok: true`)
  - `basedpyright postproduction` (`0 errors`)
- **완료 조건**: `check_package.py` `ok: true`, `basedpyright` 0 errors, 포스트 신규+회귀(호스트 6건 분리) 및 `caption-direction` 282 passed 무회귀.

### Phase 4 — 전 단계 통합 · 하위호환 · EP01 읽기 전용 호환 검증
- **대상**: 프리 → 프로 → 포스트 E2E 시나리오 4종(`native` 대사+SFX+포스트 BGM, `hybrid` `cut_level` 유음+무발화+오프스크린 혼합, `separate` fallback 전이, 기존 `separate`/EP01 읽기 전용 호환).
- **검증 명령 (`QA-M05`, `QA-M10`)**:
  - pre(`273+신규`), prod(`154+신규`), post(`433+신규`, 기존 호스트 버전차 6건 분리), `caption-direction/assets`(`282 passed`) 전부 `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider` 실행.
  - `cd /home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest qa/boundary-check.py -q -p no:cacheprovider` (`3+ passed`).
  - EP01 읽기 전용 호환 검증(`/home/declan/Documents/Media_Studio/완전체의_멸종_EP01` 파일 무변경 확인, `VPR-01..06.md` `L21` 오탐 0건, `state-v1.json` `requested_audio() == False` 21/21, `production-input-v1.json` `MUS-*` `post_deferred` 분리).

---

## 5. 미결 사항 · 사용자 승인 필요 사항

1. **유료 음악 생성·유료 TTS·음성 클론·MP4 래핑 실행 승인 (`사용자 승인 필요`)**:
   - 포스트에서 스톡 무료 음원 대신 **`suno-music` 등 유료 AI 음악 생성**을 호출하거나, fallback(`separate`/`hybrid`) 단계에서 **ElevenLabs / Typecast / Fish Audio 등 유료 TTS(`AP-AUD`) 및 성우 음성 클론**을 실행하거나, 순수 오디오 미지원 환경에서 예외적 정지화면+오디오 MP4 래핑을 사용하려면, 매 실행 전 과금·계정·권리·초상/음성 동의에 대한 **사용자 명시 승인**이 필요하다. 게시(`publish`)·삭제(`delete`)·키 범위 변경(`key_scope`) 역시 사용자 승인 없이 실행하지 않는다.
2. **모델별 실제 오디오·참조 기능 검증 상태 (`UNVERIFIED`)**:
   - 각 영상 생성 모델/엔드포인트의 `native_audio`, `dialogue_languages`, `voice_reference`, `speech_video_reference`, `native_sfx`, `max_dialogue_s`, `mode_reference_caps` 실측 상한 수치는 구현 후 공식 문서 확인 또는 승인된 단건 실험(`EXP-*`)으로 검증하기 전까지 모두 **`UNVERIFIED`** 로 둔다.
3. **SoundCraft CLI 오토메이션/트림/덕킹 실제 실행 동작 (`QA-m05`)**:
   - `/usr/bin/soundcraft-cli describe` 상 `edit.trim_clip`, `edit.fades_create`, `clip.loop`, `automation.set_point` 명령 스키마가 실제로 존재함은 확인되었다. 다만 `sound_native.py:12`는 6개 기본 명령만 화이트리스트로 검증하므로, 실제 세션 실행 시 오디오 출력 및 `sound_readback` 파형 일치는 Phase 3 구현 시 실측 전까지 **`UNVERIFIED`** 로 두며, 미지원·불일치 시 FFmpeg 기반 사전 가공 스템(`origin="derived_from_cue"`, `source_stem_pin`)을 `PostState`/`IntakeRevision`에 등록해 SoundCraft에 배치하는 우회 경로를 정본 대안으로 둔다.
4. **현재 저장소 상태 및 병합 순서 (`QA-M15`, `QA-m03`)**:
   - 이전 작업 트리에 존재하던 `caption-direction` 통합 수정본(당시 `git status --short` 14줄 중 `caption-direction` 관련 top-level 10줄 + 타 문서 3줄 + 본 설계서 1줄로 인해 '13개'로 혼기되었음)은 **`df02473` 및 `HEAD bb2aea1`로 이미 커밋되어 현재 워킹 트리가 clean 상태**다. 따라서 `SKILL.md`, `video-postproduction-skills/SKILL.md`, `manifest.json`, `package_models.py`, `package_checks.py`, `tests/test_package.py`의 **선행 미커밋 병합 충돌 위험(`QA-M15`)은 해소**되었으며, Phase 1–4는 깨끗한 `HEAD bb2aea1` 기준선 위에서 진행한다.

---

## 부록 A. QA #121 추적표 (44건 보완점 · 18항목 체크리스트 100% 커버리지)

### A.1 보완점 44건 추적표 (`QA-B01`~`QA-B11`, `QA-M01`~`QA-M26`, `QA-m01`~`QA-m07`)

| QA ID | 심각도 | 반영 절 | 반영 내용 한 줄 요약 |
|---|---|---|---|
| **QA-B01** | Blocking | §0.4, §2.3, §3.5, §4 Phase 2 | `clip_configuration_hash()`·`fingerprint()`에서 신규 기본값 필드 직렬화 제외로 `examples/authority.json:15` 해시 보존 |
| **QA-B02** | Blocking | §0.4, §2.3, §2.4, §4 Phase 2·3 | Phase 2에 포스트 `post-state.schema.json`·`intake-revision.schema.json` 동반 재생성, Phase 3에 변경 모델 전체 스키마 재생성 명시 |
| **QA-B03** | Blocking | §2.3, §2.4, §4 Phase 3 | `IntakeRequest.clip_audio_paths`를 `tuple[ClipAudioPathEntry, ...]`(`Frozen`)로 교정, `Handoff`/`IntakeRequest` `post_deferred_cues` 및 `local_pin()` 통일 |
| **QA-B04** | Blocking | §0.5, §2.4, §4 Phase 3 | `FinishingRecipe.mix: Nonempty \| None = None` 허용 및 `finishing*`/`quality.py:82,84-85`(`PG5`)/`delivery.py` 전수 `mix_mode` 분기 |
| **QA-B05** | Blocking | §2.4, §4 Phase 3 | `StemAsset.role`에 `"DX_FX"`·`origin`에 `"extracted_from_native"`·`source_video` 추가 및 `audio.py:73-74` `verify_stem` 허용 |
| **QA-B06** | Blocking | §2.2, §3.3, §4 Phase 1 | `index.csv` 원컷(`Snn-Cnn`) 유지(`cp2/ids.py`·`timeline_check.py`·`index_lint.py:151` 무변경) + 사이드카 `split_from` + `PBG02`/`PBG03`/`PBG06` 분리합집합 검증 확정 |
| **QA-B07** | Blocking | §2.2, §4 Phase 1 | `initial_audio_path(registry, today=None, *, dialogue_language=None, require_voice_ref=False, pilot_passed=None)`로 `today` 2번째 위치인자 보존 |
| **QA-B08** | Blocking | §0.3, §1.2 A-2, §1.3(T5), §2.2, §2.3, §3.1, §4 Phase 2 | `mode_reference_caps` 신설, `gflow` 오디오 업로드 불가 반영, 시각 정체성>주화자 1영상>초과 `cut_level` fallback, 무단 MP4 래핑 금지 |
| **QA-B09** | Blocking | §2.2, §3.4, §3.5, §4 Phase 1 | `L21`에 부정 금지 선언(`no music`, `무음악`, `합성하지 않고` 등) 전처리 및 `"score"` 음악 문맥/B6·B7 구분으로 EP01 오탐 제거 |
| **QA-B10** | Blocking | §2.3, §3.5, §4 Phase 2 | `requested_audio()` `audio_path=="separate"` 분기 및 `upstream.py` 레거시 `MUS-*` 접두사/`shot_id=None` 자동 결속 예외 명시 |
| **QA-B11** | Blocking | §3.5, §4 Phase 4 | EP01 `REF-CHR-*-voice` 이관 3대 선행 게이트(`REF-*-rights` 동의·사람 실청취 `REF-*-review`·음질/발음 검증) 및 미충족 시 `separate` TTS fallback |
| **QA-M01** | Major | §2.2, §4 Phase 1 | `prompt_lint.py` `L5`(`FIXED`)에서 `hybrid`/무음컷 혼재 시 `B6`·`SILENT` 선언 블록(`B1`/`B3`/`B7`) 비교 분기/면제 명시 |
| **QA-M02** | Major | §2.2, §3.1, §4 Phase 1 | `L23` 제거·번호 일원화(`L15`/`L21`/`L22`/`PBG06`) 및 `L15` 4중 `SILENT` 검사를 명시적 `cut_audio_path == "silent"` 컷에 한정 |
| **QA-M03** | Major | §1.2 A-2, §2.2 | `PBG05`를 `native`/`hybrid` + `voice_references` 활성 시에만 발동하고 `voice_ref_exception_rul`/원장 대조로 `RUL` 예외 허용 |
| **QA-M04** | Major | §1.2 A-2, §2.2, §4 Phase 1 | `IX08`(enum)과 `IX11`(prompt 단계 `model_facts_ref` 대조) 분리, `IX09`/`IX10` 조건부 발동, `index-template.csv`·`REF_FIELDS` `voice_ref` 추가 |
| **QA-M05** | Major | §0.6, §2.1, §4 Phase 1·4 | `qa/boundary-check.py` 검증 명령을 `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest qa/boundary-check.py -q -p no:cacheprovider`로 교정 |
| **QA-M06** | Major | §1.3, §2.3 | `scope.py` `revise_scope()`(`coverage_source` 개정 전용)와 컷별 `audio_path` 전이/원복 `Authority` 이력 추적 역할 분리 |
| **QA-M07** | Major | §1.2 A-1, §1.3, §2.2, §3.2 | `native` 결정을 P2/P6 `provisional` → `AP-VID` 파일럿(`execution-safety.json` `pilot_result`) 통과 후 `verified` 2단계로 분리 |
| **QA-M08** | Major | §0.5, §2.4, §4 Phase 3 | `AttributionRecord` `style`/`reference_use` 옵셔널화 + `asset_kind` 확장, 포스트 BGM용 `AudioRightsGrant`/`IntakeRevision` 경로 추가 |
| **QA-M09** | Major | §2.3, §2.4 | `separate` 대사 `Requirement` `modality="audio"` 유지(또는 `intake_checks.py:46`·`quality_checks.py:59` 동시 갱신)로 청취/앵커 검사 우회 방지 |
| **QA-M10** | Major | §0.6, §4 Phase 3·4 | `caption-direction/assets`(`282 passed`) 별도 스위트 분리 및 호스트 `filmcraft 0.21.0`/`effectcraft 0.26.0` 기존 6건 실패 분리 기록 |
| **QA-M11** | Major | §2.4, §4 Phase 3, §5.3 | `PostState.post_stems`/`IntakeRevision` 등록 경로, `soundcraft.py:82` `length_samples`, `sound_readback` 오라클 수식, `origin="derived_from_cue"` 명시 |
| **QA-M12** | Major | §0.4, §1.3(T5), §2.3, §3.1, §4 Phase 2 | `render.py` `concat -c copy`를 단일 패스 `-filter_complex "...concat=n=N:v=1:a=1..."` (`aresample`/`aformat` + `anullsrc`) 재인코드로 교체 |
| **QA-M13** | Major | §2.3, §2.4 | `build_handoff()` 결정론적 출력으로 `intake.py:51-52` 불변식 보존 및 기존 아카이브 `schema_pin` 이관 조건 명시 |
| **QA-M14** | Major | §2.3, §4 Phase 2 | `CoverageEnvelope` `Frozen` → `coverage.schema.json` 동기화, `test_package.py` 12종 스키마 전수 검증 및 `model_json_schema()` 덤프 절차 명시 |
| **QA-M15** | Major | §0, §5.4 | `HEAD bb2aea1` 커밋·clean 작업 트리로 `SKILL.md`·`video-postproduction-skills/SKILL.md`·`manifest.json`·`package_models.py`·`tests/test_package.py` 충돌 해소 기록 |
| **QA-M16** | Major | §1.1, §1.3(T6) | §1.3 `T6`(대사 PASS·SFX/AMB만 결함) 추가 및 §1.1 `hybrid` 정의에 "대사 네이티브+보충 SFX 포스트 합성" 포함 |
| **QA-M17** | Major | §1.1, §1.3, §2.2, §2.3 | `hybrid_strategy: Literal["sfx_native", "cut_level"]` 정식 필드화 및 `has_speech: bool`·`cut_audio_path` 2필드 정본 통일 |
| **QA-M18** | Major | §1.3(T3/T4), §3.2 | T3/T4 fallback 시 기존 온스크린 발화 `native` 테이크 폐기·무음 재생성(오프스크린/입 비노출 컷만 `-an` 재사용) 규정. 국소 결함(한 단어)은 폐기 전 수리 시도가 선행 조건 |
| **QA-M19** | Major | §1.3, §1.4, §2.1, §2.3, §4 Phase 2 | `unwanted_bgm` 연속 2회 시 `separate` 자동 fallback 트리거 신설 및 `references/phase-contract.md:15`에서 `"음악"` 제거 명시 |
| **QA-M20** | Major | §0.3, §1.2 A-2, §2.2, §2.4, §3.1, §3.3, §4 Phase 3 | `REF-NAR-voice` 허용, `L4` `onscreen==False` 한·영 억제 검사, `overlap` `speakers` 처리, P7 `protected_speech_ranges` 트림 가드 추가 |
| **QA-M21** | Major | §1.4, §2.4, §4 Phase 3 | `CueSheet.timeline_digest` 핀(재편집 시 자동 `stale`) 및 역방향 비트 몽타주 `beat_locked_edit: bool = False` 경로 정의 |
| **QA-M22** | Major | §0.5, §2.4, §3.5, §4 Phase 3 | `.ogg` Vorbis(32k/44.1k/96kHz) 및 `mjpeg`/비오디오 스트림 포함 파일의 `-map 0:a:0 -vn` `48kHz stereo` 사전 디코드 지원 |
| **QA-M23** | Major | §2.3, §3.1, §3.5, §4 Phase 2 | `separate`/`silent` 더미 AAC(`volumedetect < -60dBFS`) 실질 무음 구분 및 EP01 `v2/`·`ProjectSnapshot`·괄호 로케이터 호환 명시 |
| **QA-M24** | Major | §0.2, §1.4, §2.1, §2.2, §4 Phase 1 | `stock-audio-sourcing.md`, `docs/sound-sourcing-plan.md`, `02-crew-roster.md:48`, `08-v1-migration.md:29`를 §2에 편입(`suno-music` 포스트 이관) |
| **QA-M25** | Major | §0.2, §2.2, §4 Phase 1 | `09-reference-prompt-learning.md:67` (`PP-21`) 및 `docs/examples/ref-prompt-01/*`, `synthetic-*/fixture.md`를 3원칙·`post_only` 기준으로 편입 |
| **QA-M26** | Major | §1.4, §2.1–§2.4, §4 Phase 1–3 | `remix-shorts-flucto.md`, `12-action-direction-contract.md`, `14-nonverbal-visual-storytelling-contract.md`, `production-qa`/`performance-director`/`film-editor`/`picture-editor`/`caption-editor`, 프로·포스트 `docs/design/*`, `execution-contract.md:24` 편입 |
| **QA-m01** | Minor | §0.1–0.2, §1.2 A-2, §2.2, §3.5 | `07-video-prompt-spec.md:135-156,160-180`·`index_lint.py:170-176`·`prompt_lint.py:91-160,349(ttl_days)`·`cp2/prompt_batch.py:15-51` 정정, `test_prompt_lint.py:211` 병기, `cp2/prompt_batch.py` 표기 통일 |
| **QA-m02** | Minor | §0.4–0.5, §2.3, §2.4, §3.3, §4 Phase 2 | `backends/finishing.py:128-130`·`caption-direction/scripts/compose_kit.py`·`video-preproduction-skills/scripts/timeline_check.py`·`upstream.py:231`·`models.py:68-77`·`sound_models.py:15-36`·`edit_models.py:34-38` 정정, `bindings.schema.json` `array` 구분, Phase 2 `scope.py` 포함 |
| **QA-m03** | Minor | §0, §5.4 | `survey-01`~`survey-04`를 "저장소 밖 근거·미확인"으로 표기하고 §5.4 미커밋 파일 수치(top-level 10줄 vs 비관련 3줄 → `HEAD bb2aea1` clean) 정정 |
| **QA-m04** | Minor | §2.2, §4 Phase 1 | `video-prompt-engineer` `description` `29/40`단어(`SK03`) 주의 및 `skill-descriptions.json` 동기화, `L10` `unverified` exit `3`·`07` §6 ↔ `prompt_lint.py` 1:1 대조 완료 조건 추가 |
| **QA-m05** | Minor | §1.1, §2.3, §2.4, §5.3 | `RenderManifest`·`revisions.py`·`conditions.py:41`·`quality_models.py`·`delivery_models.py`·`tests/support.py` 반영, `has_speech -> audio_mode` 매핑 명시, `/usr/bin/soundcraft-cli describe` 명령 정의 확인 반영 |
| **QA-m06** | Minor | §1.3, §2.1, §2.2, §2.4, §3.1 | `AP-AUD` 유료 TTS/클론 게이트(`01-pipeline-and-gates.md:148-154`), `sound-editor-mixer` LUFS 평준화/룸톤/페이드, 한/영 정본 문구 쌍, `06-image-prompt-spec.md` 음악 금지 1줄 추가 |
| **QA-m07** | Minor | §2.2, §4 Phase 1 | `assistant-director/SKILL.md:22`, `CNT-template.md:21-26`, `ledger-schema.md:29`, `01-pipeline-and-gates.md:50-68`, `04-qa1-audience-reaction.md:26,43`, `05-conti-collaboration.md:91-94` §2.2 편입 |

### A.2 QA §7 체크리스트 18항목 반영 확인표

| 체크리스트 # | 원 QA 체크리스트 항목 (`design_qa_report.md` §7) | 반영 절 | 상태 |
|---|---|---|---|
| **1** | Phase 1: `QA-B06` (`C02a/C02b` 분할 확정 + `PBG02`/`PBG03`/`PBG06` 통합 검증식) | §2.2, §3.3, §4 Phase 1 | 반영 완료 |
| **2** | Phase 1: `QA-B07` (`initial_audio_path(registry, today=None, *, ...)` 시그니처) | §2.2, §4 Phase 1 | 반영 완료 |
| **3** | Phase 1: `QA-B08`, `QA-M07` (`mode_reference_caps` + `provisional` → `verified` 2단계) | §1.2 A-1/A-2, §2.2, §3.2 | 반영 완료 |
| **4** | Phase 1: `QA-B09` (`L21` 부정 선언 및 `"score"` 문맥 예외 전처리) | §2.2, §3.4, §3.5, §4 Phase 1 | 반영 완료 |
| **5** | Phase 1: `QA-M01`, `QA-M02`, `QA-M03`, `QA-M04` (`L5`, `L23` 제거/`L15` 한정, `PBG05`, `IX08`–`IX11`·`index-template.csv`) | §1.2 A-2, §2.2, §3.1, §4 Phase 1 | 반영 완료 |
| **6** | Phase 1: `QA-M19`, `QA-M20`, `QA-M24`, `QA-M25`, `QA-M26`, `QA-m01`, `QA-m04`, `QA-m06`, `QA-m07` | §0, §1.4, §2.1, §2.2, §3.1, §3.5, §4 Phase 1 | 반영 완료 |
| **7** | Phase 2: `QA-B01` (`approval.py`·`contracts.py` 기본값 직렬화 제외, `examples/authority.json` 보존) | §0.4, §2.3, §3.5, §4 Phase 2 | 반영 완료 |
| **8** | Phase 2: `QA-B02`, `QA-M14` (`post-state.schema.json`·`intake-revision.schema.json` 동반 재생성, `test_package.py` 12종 검증) | §0.4, §2.3, §4 Phase 2 | 반영 완료 |
| **9** | Phase 2: `QA-B08`, `QA-M16`, `QA-M17`, `QA-M18`, `QA-M19` (Flow 슬롯 계약, `T6`, `hybrid_strategy`, T3/T4 립싱크 테이크 처리, 반복 `unwanted_bgm` fallback) | §1.1, §1.2 A-2, §1.3, §2.3, §3.2, §4 Phase 2 | 반영 완료 |
| **10** | Phase 2: `QA-B10`, `QA-M23` (EP01 레거시 `MUS-*`/`shot_id=None` 제외, `requested_audio()` 분기, `volumedetect` 더미 AAC 판별) | §2.3, §3.1, §3.5, §4 Phase 2 | 반영 완료 |
| **11** | Phase 2: `QA-M06`, `QA-M09`, `QA-M12`, `QA-M13`, `QA-M26`, `QA-m02` (`ScopeGrant` 분리, `modality="audio"` 정합, `render.py` `-filter_complex`, `build_handoff`, `docs/design/*`·`scope.py`·`revisions.py`) | §1.3, §2.3, §3.1, §4 Phase 2 | 반영 완료 |
| **12** | Phase 3: `QA-B03` (`clip_audio_paths` `Frozen` tuple, `post_deferred_cues` 타입·`local_pin()` 어댑터 통일) | §2.3, §2.4, §4 Phase 3 | 반영 완료 |
| **13** | Phase 3: `QA-B04` (`FinishingRecipe.mix: Nonempty \| None`, `mix_mode`별 `finishing*`·`PG5`·`delivery.py` 분기) | §0.5, §2.4, §4 Phase 3 | 반영 완료 |
| **14** | Phase 3: `QA-B05`, `QA-M22` (`StemAsset.role="DX_FX"`, `extracted_from_native`, `audio.py` 완화 및 `.ogg`/비표준 샘플레이트/`mjpeg` `48kHz stereo` 디코드) | §2.4, §3.5, §4 Phase 3 | 반영 완료 |
| **15** | Phase 3: `QA-M08`, `QA-M11`, `QA-M20`, `QA-M21`, `QA-m05`, `QA-m06` (`AttributionRecord`, `PostState` BGM 등록, `protected_speech_ranges`, `CueSheet.timeline_digest`·`beat_locked_edit`, LUFS/룸톤/페이드, `has_speech -> audio_mode`) | §1.1, §1.4, §2.4, §3.1, §3.3, §4 Phase 3, §5.3 | 반영 완료 |
| **16** | Phase 3: `QA-B02`, `QA-M10`, `QA-M15`, `QA-M26` (`schemas/*.schema.json` 전수 재생성, `caption-direction` `HEAD bb2aea1` 정리 반영, 포스트 `docs/design/*`·`execution-contract.md`) | §0, §2.4, §4 Phase 3, §5.4 | 반영 완료 |
| **17** | Phase 4: `QA-B11` (EP01 `REF-CHR-*-voice` 이관 3대 선행 게이트 + 미충족 시 `separate` TTS fallback) | §3.5, §4 Phase 4 | 반영 완료 |
| **18** | Phase 4: `QA-M05`, `QA-M10`, `QA-m03` (`pytest qa/boundary-check.py`, `caption-direction` 282 분리, 호스트 6건 실패 분리, `survey-*` 미확인 표기) | §0, §0.6, §4 Phase 4 | 반영 완료 |
