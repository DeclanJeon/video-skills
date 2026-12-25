# 변경 기록

## 2026-12-26 — DES-102 5대 이중언어 연기·보컬·절제 DB, 대본→연기 자동 플래너 및 모델별 프롬프트 적합성 QA

- **DES-102 M1 (5대 한/영 이중언어 DB):** `emotion-facs-map.csv` 6종→**34종 전종 + 핵심 감정 3단계 강도(`억제/균열/붕괴`)** 47행 확장, `emotion-arc-recipes.yaml`(12종), `listener-reaction-catalog.yaml`(8종), `vocal-delivery-lexicon.yaml`, `cinematic-restraint-presets.yaml`(6종) 신규 구축.
- **DES-102 M2 (모델 적합성 통합 수리):** `cp2/model_fit.py` 신규(`hosts.yaml` > `model_facts` > `model-cards` > `advisory_max_duration_s_by_model`/`advisory_max_duration_s` > `families.yaml`), `prompt_compile.py`의 `max_duration_s` 누락 버그(Q3)·`positive_rewrite` 연기 가드 증발 버그(Q4)·`en_required` 영문 자동 전환(Q5) 수리, `kling.yaml` 4.x·`grok.yaml`(`<IMAGE_0>` 0-based 동기화)·`magi_muse.yaml` 보강 및 `qa/test_model_profile_sync.py` 추가(Q6).
- **DES-102 M3/M4 (자동 플래너 · 파이프라인 자동 배선 · 통합 린터 · 시네마틱 한 끗 4종):** `scripts/acting_planner.py` (`--all-scenes` 다중 씬 일괄 플래닝 + `02_bible/CHR-*.md` 외형·음색 자동 연동 + `word_triggers`·`shot_continuity_anchors`(`match_shot`/`closer_than_shot`)·`core_mandate` 수미상관 앵커·`spatial_identity_lock`(1m 거리 + 5축 외형 불변) → `06_prompt/acting-plan-v1.json`), `cp2/prompt_assemble.py`·`scene_prompt_compile.py` 자동 소비, `model_prompt_adapter.py`·`prompt_lint.py` `AD01`–`AD08` 자동 실행, `stage_bridge.py` `GEN`/`P6` 연동.

## 2026-12-25 — DES-101 고밀도 시네마틱 연기·FACS AU·서브비트·리스너 리액션·보컬 다이내믹스 컴파일

- **DES-101 (`scripts/cp2/cinematic_acting.py` 신규 + 컴파일러/사이드카 배선, 기존 무변경 100% 하위 호환):**
  - 4대 고밀도 연기 블록(`acting_sub_beats` 2~5초 서브비트 감정 궤적, `facs_acting` `emotion-facs-map.csv` 연동 자연어+AU 코드 이중 표기, `listener_reaction` 오프스크린 L-Cut 청자 침묵 3단계 리액션·오립싱크 금지, `vocal_dynamics`·`acting_restraints` 어절 강세·호흡·`tail_hold_s`·과장 억제 가드)을 `cp2/prompt_compile.py`(`compile_prompt`/`compile_for_model`), `scene_prompt_compile.py`, `scene_production_emit.py`에 자동 배선.
  - 모델별 방언·제약 자동 어댑테이션: Kling/Wan `separate_field` negative 분리, Veo/Flow/Omni `positive_rewrite`, Runway 1,000자 컴팩트 AU 표기, 8~10초 단클립 모델용 `acting_split_plan`(`prev_tail` 연속 분할 계획) 자동 산출, `INTERNAL_ID`(`L8`) 노출 차단.

## 2026-12-25 — DES-100 프레임 주도 러프 프리프로덕션 모드 (`preprod_mode: "frame_driven"`)

- **DES-100 (`preprod_mode: "frame_driven"` 신규 기본값 · 정밀 요청/프리 전용 경로·구 프로젝트 `"standard"` 유지):**
  - `scripts/cp2/stage_gate.py`: `resolve_default_preprod_mode()`(신규 AI 영상 기본 `"frame_driven"`, 정밀 키워드·`scope="pre"`·`R-ANIMATIC`/`R-STILLS`/`R-WEBTOON-SHORTS`·명시 지정 시 `"standard"`), `preprod_mode(project)` (`00_brief/index.json` > `direction-brief.json` > `index-header.json` > `project_home.json` > 구 프로젝트 `"standard"`), `frame_driven` 시 `DNT`/`P3`/`QA2`/`P5`/`QA3`/`ANIM`/`QA-A`/`P6`/`QA4` 스킵 및 `P0→P1→QA1→P2→P4(러프 보드)` 완결 시 `pre_complete=True` 허용, `P4` `STB*.md`·타임라인 선택화 및 `frame_driven` 일관성 스코프 연동.
  - `scripts/project_home.py`, `scripts/direction_brief.py`, `video-preproduction-skills/scripts/genre_dir.py`: 신규 프로젝트 생성·브리프 초기화·GDK `index.json` 빌드 시 `--preprod-mode auto`(기본 `frame_driven`, 정밀 요청 시 `standard`) 자동 결정·상속·보존.
  - `scripts/consistency_obligations.py`: `SCOPES`에 `"frame_driven"` 추가(`story` + 구조적 `board_coverage`/`refs_resolve` + `refs` 레이어 `ref_file`/`ref_matches`만 필수, 패널·시트·세부 보드 서술 검사 이연).
  - `scripts/index_lint.py`: `frame_driven` 10열 러프 보드 프로필(`cut`, `scene`, `beats`, `dialogue_text`, `characters_visible`, `location`, `props`, `panel_scale`, `start_source`, `end_state`) 지원(`DNT`/`LOOK` 선택, `IX08`–`IX22` 세부 규칙 열 면제, 대사 원문 `IX05`/`IX06`·바이블 핀 `IX02` 불변 검증 유지).
  - `scripts/project_pre_to_pro.py` & `video-production-skills/production-supervisor/SKILL.md`: 러프 보드 인계(선택 `t_start`/`t_end`·`panels`·`dialogue_text` 투영, `source_map.frame_driven_workflow` 기록) 및 프로덕션 컷별 3단계 루프(`Start/End 프레임 고정 → frame_refinement_note 프롬프트 보완 → 생성 → QA5`) 문서화.
  - `scripts/scene_prompt_compile.py`, `scripts/scene_production_emit.py`, `scripts/cp2/prompt_compile.py`: `frame_refinement_note` 및 `preprod_mode` 렌더링·사이드카·모델 컴파일(`_frame_refinement_clause`, `provider_params.frame_refinement_applied`) 반영.
  - `scripts/direction_brief.py`(`--preprod-mode`), `scripts/stage_bridge.py`(`preprod_mode` 노출 및 `P4→GEN`·`GEN` 3단계 루프 브리지), 루트 `SKILL.md`, `storyboard-artist/SKILL.md` 업데이트.

## 2026-12-25 — DES-97 · DES-98 · DES-99 프리프로덕션 서사·연출·스토리보드 시트 고도화

- **DES-97 (서사 필력·말투 지문·클리셰 가드·실전 린트 강화):** `SYN` `voice_profiles`·적대자 입체화(`self_justification`/`blind_spot`/`cost_if_loses`)·`tone_card`, `PLT` `breather`(≤15%)·`## subplot_weave`, `references/cliche-guard.yaml`, `story-writer/references/tone-cards/` 4종, `calibration-loop.md`, 절차 `4a`(대사 폴리싱), `story_lint.py` `SL13`–`SL18`, QA1 `R14`–`R16` 및 `inline` 레인 D 확정 제한(`stage_gate.py` 경고).
- **DES-98 (Newtake 미디어키트 역설계 제어 패턴):** 5×5 대인관계 감정 좌표(`emotion-distance-matrix.yaml`), FLF2V 전환 5종(`same_pose_relight`, `doorframe_wipe_warp`, `momentum_match_cut`, `axial_center_snap`, `pose_locked_outfit_snap` + `paradigm_router.py` 자동 추론/호환성), 3-블록 9그리드(`multicam-9grid-prompt.md`), 소품 연동·고보·실용광 림라이트(`lighting-prop-and-gobo-rules.yaml`), 3요소 팔레트 정본(`references/color-palette-cards.yaml`), `newtake_canvas.yaml` `set_architecture_lock`, `lock-vs-localize-schema.yaml`, 12초 SFX 광고 템플릿, QA 가드 `MKQ-01`–`MKQ-04`, 실행 CLI `scripts/des98_controls.py`, 그리고 `prompt_assemble.py`/`prompt_compile.py`(`emotion_coord`·`palette_id`·`gobo_id` 자동 주입)·`prompt_lint.py`(`MKQ-02` 자동 경고) 파이프라인 배선.
- **DES-99 (프리프로덕션 95%+ 고도화):** `SYN` `spatial_metaphor`·`protagonist.self_deception` 및 `PLT` `## ensemble_threads`(`story_lint.py` `SL19`·`SL20`), 2D 탑뷰 동선·카메라 배치도 SVG & 180° 축 린트(`scripts/floorplan_svg.py`, `FP00`–`FP02`), 비파괴 시트 시각 주석 오버레이(`scripts/panel_annotations.py`, `AN00`–`AN03`), 한국 상업 A4 가로 3/6컷 PDF·`Rev.NN` 배지·5칸 실무 메타 스트립(`storyboard_document_inputs.py`·`storyboard_document.py`·`render_storyboard_document.py`), `story-writer` 절차 `4b`(침묵·비언어 치환) 및 QA1 선택 루브릭 `R17`.
- `references/lint-code-registry.csv`에 `SL13`–`SL20`·`FP00`–`FP02`·`AN00`–`AN03` 15개 코드 정식 등록(`lint_code_registry.py check` 0 errors).

## 2026-12-19 — DES-70 스토리 코어·DES-69 QA-LOGIC 연동 (설계 DES-70–75 승인 묶음 중 1·2차 구현)

- 신규 `scripts/story_doc.py`(SYN `story_core`·PLT 비트 필드·SCR 씬 머리 파서), `scripts/story_lint.py`(`SL00`–`SL12`, 경고 모드, `--strict`는 SL01·SL03·SL09만 error), 루트 `references/story-beat-functions.yaml`(비트 기능 10종 단일 어휘)·`story-structure-profiles.yaml`(길이 계층·위치 레지스트리). SYN/PLT/SCR 양식은 `story_contract: 2`.
- `directing_compiler.py`가 PLT 비트 기능·`beats[].story`·실제 PLT 핀(`PLT@vN.Bnn`)을 읽는다(`--plt`/`--project`, 경고 `DC-11`). PLT 없는 입력의 `plan_sha256`은 바뀌지 않는다. `short_structure_check`는 `window`가 없으면 `function`에서 파생.
- QA1 레인 D(R10–R13, 판정 행 3c, 점검한 렌즈/점검하지 않은 렌즈, `verified: structural|semantic`), 단계 브릿지 P1·QA1에 `story_lint`·`target_emotion_check`(연재면 `series_bible.py check`)와 연재·`story-logic.json` 프로젝트의 `story_logic.py check --stage lite`(strict에서 `full`) 배선. `story_lint` SL06은 `story-logic.json` `threads`가 있으면 경고를 내지 않는다.
- DES-71 오케스트레이터: 신규 `scripts/story_pitch.py`(`validate`/`render`/`select`/`persist`/`summary`, 코드 `PC01`–`PC05`)로 S0b 피치 카드 선택을 `00_brief/story-pitches.json`과 direction-brief ④축에 기록하고 대본 확정 뒤 이야기 요약 카드를 만든다. `genre_dir.py build`가 `story_mode`(drama·argument·ad·mv·none)를 `index.json`에 핀하고, `stage_bridge.py`가 `story_choice`·`story_summary`를 내며 종료점 `script`(QA1까지, 브리프 ⑦ 또는 `--endpoint script`)를 지원한다. 루트 `SKILL.md`에 "각본·시놉·플롯만" 행, `prompt-guides/cards/story-first.md` 추가. `--plan`/`--resume`의 이야기 한 줄 표시는 후속으로 남겼다.
- DES-74: 신규 `video-preproduction-skills/scripts/brief_risk_check.py`(BRF `## risk` 원장, `RK01`–`RK05`, S0b 사전 채움 최대 질문 2개)와 루트 `scripts/flash_safety_check.py`(영상 점멸 측정 `FS01`–`FS03`·`FS05`, 설계 단계 신호 `FS04`). 점멸 기준값(`references/flash-safety-thresholds.yaml`)은 원문 확인 전이라 전부 `unverified`이며 그 동안은 `--strict`에서도 차단하지 않는다. P0·QA1·QA2·P4·QA4·QAF에 배선. 한계: 후보를 찾을 뿐 의학적 안전을 보장하지 않고, 적색·줄무늬 기준은 근사다.
- DES-73: 신규 전환 카탈로그 `film-editor/references/transition-catalog.yaml`(16종+광고 전용 7종, 레거시·광고 별칭)과 `scripts/transition_grammar_check.py`(`TR01`–`TR06`), DNT `## visual_progression` 시각 진행 지도와 `scripts/visual_progression_check.py`(`VP01`–`VP07`, `visual_contract: 1`일 때만), WLD `## look`, 루트 `scripts/look_frames.py`(스타일 프레임 선택 기록·`decide`)와 `scripts/directing_summary.py`(연출 미리보기, `approval_basis` 불변). 연출 컴파일러가 지도의 `key_beats` 목표를 `beats[].visual_targets`로 전달하고, 브리지가 DNT·P3·P4 검사, P2 `look_pick`, QA-A·QA4 `directing_preview`를 낸다. 한계: 모두 경고 모드이며 `VP01`·`TR01` 차단 승격은 아직 없고, VP07·측정 추세는 미적 판정이 아니다.
- 작법서 17권을 `knowledge-source-registry.csv`에 개념 수준 근거(`I`)로 등록. 한계: 새 검사는 구조·필드 존재를 볼 뿐 이야기의 질을 판정하지 않으며, 규칙·타임라인·상태 이월은 QA-LOGIC, 의미 판단은 QA1 레인 D 몫이다. 베이스라인 실패(타입 검사·longform E2E·lint 레지스트리 RP10/SD16·후반 패키지)는 이 변경과 무관하게 남아 있다.
- DES-72 §2.7: `story_card_evidence_review.py --apply`로 승인된 35건(실제 변경 31지시, 37근거 추가)에 작법서·위치 `evidence`를 추가하고 GDK를 재빌드(`kb_version`: `gdk-8279a4b`, 145 cards, 585 directives, 0 errors). DES-71 `--plan` 보충·`--resume` 한 줄 요약, DES-69 시즌 경계 `stage_gate.py` LG03/LG05 차단도 반영.

## 2026-12-16 — 패키지 버전 0.4.0 — DES-64 애니매틱(가편집본) 검수 게이트 ANIM / QA-A

- 패키지 버전을 `0.3.0`에서 `0.4.0`으로 올렸다(세 패키지 manifest·prod/post pyproject·README 배지 동기). 전체 노트는 `docs/release/notes-0.4.0.md` / GitHub Release `v0.4.0`.

- `PRE_STAGES`에 `ANIM`(가편집본 빌드 + 컷별 4축 검수)과 `QA-A`(`QAR-A`, `build_sha256`/`review_sha256` 교차 검증)를 `P5B_VOICE`와 `P6` 사이에 추가. `qa/pre_fixtures.py`·`stage_gate`·`stage_bridge`·`project_pre_to_pro` 자동 차단 연동.
- 신규 `scripts/animatic_review.py`(`build`/`pack`/`record`/`verify`), `scripts/cp2/animatic_gate.py`(공유 판정기). `06_animatic/vNN/` 불변 버전 디렉터리, 무음 가편집본, 렌더 프레임 검수 시트, `review.json` 승계 규칙, `qa/QAR-A-rN.md`.
- `cp2/ids.py` QAR 문법 `QAR-A`, lint 코드 `AM01`–`AM07` 등록, `build_animatic.make_motion_filter`에 fps 인자 추가(하위호환).

## 2026-12-15 — 패키지 버전 0.3.0

- `video-preproduction-skills`, `video-production-skills`, `video-postproduction-skills`의 manifest·pyproject·README 버전을 `0.2.0`에서 `0.3.0`으로 올렸다. 0.2.0 이후 40개 커밋: **DES-60**(previs 일급 클립·호스트 중립 어댑터·자동 플래너), **DES-61**(연출 실현 폐루프: 감정 가족·PAD, 인물/환경/음향 블록, 컴파일러·게이트, 측정기 6종, `dir_*` 비교, 결과 원장·검정력 보정·승격 제안, 증거 카드), **DES-62**(숏폼 공백 E-A~E-R 18개), **DES-63**(previs 약 캐릭터 드리프트, 다른 세션).
- 근거 데이터·실험: 드라마 숏폼 N=228, 감정 가족 137건, 참조 이미지 1/2/3장 15클립(구분 불가), 실제 생성 파일럿 2컷. 결함 수정: 표정 프로필 평탄화, 절 예산 25%, 환경 절 수치, `dir_contrast_band` info 하강, 덕킹 측정 가드, 다운로더 시간 초과, 후반 스키마 드리프트.
- 검증(2026-12-15): pre 1452 · prod 259(+1 skip) · post 622(4-shard, acceptance 52/52 `ok=true`) · caption-direction 293 · root 838 passed, basedpyright 0 errors. 후반 인수 스냅샷·JUnit 재기록.
- **한계: 연출 절이 영상을 좋아지게 하는지는 검증하지 못했다**(대조군·사람 평가자 없음). 새 수치는 전부 `I`, 새 검사는 경고·정보 등급. 전체 릴리스 노트는 GitHub Release `v0.3.0`.

## 2026-12-15 — DES-61 D6-5: 드라마 밖 감정 가족 코퍼스, `dir_contrast_band` 정보 등급 하강

- 코미디·공포·경이·향수 137건 수집·측정(`scripts/corpus/family_observed.py`+테스트). 해시태그 정밀도 20–60%, 가족별 genuine n=21/16/7/9(모두 <30, P 후보 없음). 보고서 `docs/research/2026-12-15-emotion-family-corpus.md`.
- **결함 발견:** 장면 대비 추정기(27–70:1)가 행렬의 얼굴 주광:보조광 비율과 비교 불가 → `dir_contrast_band`를 warning에서 info로 하강(보정하지 않음). 소리 활동 대리 지표는 가족을 구분하지 못함, 인기 공포 영상의 색 온도(중앙 6141K)는 행렬 기대(3200–4300K)와 어긋남(n=16, 가설로만 표시).
- `collect_youtube_shorts.default_runner`가 yt-dlp 시간 초과로 배치 전체가 죽던 결함 수정(rc 124 실패로 보고).

## 2026-12-15 — DES-62 E9-6 손 프로미넌스 측정, E11-6 스템 점검과 가드

- `scripts/observers/hands_mediapipe.py`(MediaPipe Hand Landmarker, 선택 도구): 코퍼스 228건에서 `hands_primary` 7.9%(임계 민감도 0.4~19%), 기본 임계는 눈으로 16프레임 확인 후 3%·3프레임. 검출 누락 있음(하한).
- E11-6: 디스크의 스템 보유 프로젝트(`signal-0017-ep01`)는 DX가 FX와 섞인 스템이라 덕킹 깊이가 −6.8 dB라는 무의미한 값으로 나왔다. `ducking_depth`에 가드 추가(DX가 85% 넘게 활성이면 unmeasured). n=1이라 프리셋 기본값은 보정하지 않았다.

## 2026-12-15 — DES-62 E5-6·E12-13: 단어 끝 시각 기반 발화 타이밍

- `scripts/corpus/word_alignment.py`(+테스트): Whisper 단어 타임스탬프에서 발화 묶기·발화 간격·`lead`(발화 끝 − 다음 컷) 계산. 60건 결과는 `docs/research/2026-12-14-dramatic-shorts-corpus.md` §2c.
- `cut-timing-profiles.yaml`: 프로필마다 기술 통계 `observed`(대리 변수·n·한계 명시) 추가. **`lead` 분포가 넓어 `standard`/`slow` 목표는 `null` 유지**, 침묵 제안 기본값도 라벨이 없어 불변.

## 2026-12-15 — DES-61 D4-6 표정 측정기 백엔드, D0-4/D0-5 출처 확인

- 사용자 승인으로 mediapipe(Apache-2.0)의 누락 의존성 matplotlib만 `~/.local/share/direction-tools`에 설치(깨진 `~/.local` pip은 건드리지 않고 `uv --target` 사용). 얼굴 랜드마크 모델은 저장소 밖(`~/Documents/research/models/`).
- `scripts/observers/mediapipe_backend.py`: 블렌드셰이프(smile·brow_down·mouth_frown·eye_wide) 백엔드, 도구가 없으면 아무것도 등록하지 않음. 검증: 중립 참조 얼굴 smile 0.007, 미소 요청 클립 끝 프레임 11/15 검출·평균 0.71, 옆얼굴 시작 프레임은 None(→ unmeasured). **한계: 극성 공식(smile − max(brow_down, mouth_frown))이 눈물 연기를 못 잡았다**(파일럿 컷2 극성 ≈ 0, 사람은 잡음). 2건 근거로 공식을 튜닝하지 않았다.
- 출처: OpenAlex로 서지 16건 `bibliographic_verified`(DOI·날짜 기록, 본문 미열람), 일치가 약한 6건은 `unverified` 유지, KNU 사전은 라이선스 미명시로 사용 금지, FSD50K는 클립별 혼합 라이선스. 오픈액세스 논문 2편(Cowen&Keltner 2017, Jack 2012)을 읽어 카드 `EV-AFFECT-0001/0002`, `EV-EXPRESSION-0001`. `evidence_card_check`가 "열지 않은 출처가 뒷받침하는 read 카드"를 거부.

## 2026-12-15 — 유료 생성 실행: 참조 이미지 실험(E8)과 D7 실제 생성 파일럿, 결함 3건 수정

- 사용자 승인(상한 160크레딧)으로 gflow `omni-1.2-flash`에서 15클립 실험(135크레딧)과 2컷 파일럿(18크레딧) 실행, 총 153. 결과: `docs/research/2026-12-15-reference-count-experiment-report.md`(참조 1/2/3장 모두 `form_break` 0/5, 구분 불가; 평가자 독립성 없음), `2026-12-14-d7-pilot-report.md` §7.
- F4 환경 절의 태양 고도 숫자를 daytime/twilight/night 단어로, F5 `direction_compare`에 `dir_contrast_band`(대비비 기대 비교, 곱셈 여유 1.5) 추가, F6 suppress/mask 프로필과 눈물 분장 잠금의 충돌을 `packet.resolution`에 `profile_vs_makeup`로 기록(절은 유지).
- DES-61 `active`(실제 생성 2컷 파일럿 완료, 라벨 데이터 전까지 모든 규칙 `I`).

## 2026-12-15 — DES-62 E1: 브라우저(agbrowse)로 읽은 공식 문서 카드 4장 추가

- 사용자가 agbrowse를 지정해 web-use 규칙(내 작업·내 탭만, 로그인 없음)으로 읽었다: TikTok 인피드 광고 문서(9:16·540x960 이상·최대 10분, **안전영역은 단일 수치가 아니라 방향·캡션 길이·형식별 다운로드 가이드**), Meta 광고 가이드 Instagram Reels(9:16·1440x2560·최대 15분, **상단 14%·하단 35%·양옆 6%에 텍스트·로고·핵심 요소를 두지 말 것**), BytePlus Seedance 2.5(영상 30초, 참조 이미지 30장, **실제 사람 얼굴 참조 직접 업로드 불가**), Kling 4.0 Omni(3~30초, 참조 영상 5개, Element 7개). 카드 `EV-PLATFORM-0004~0007`.
- `caption-safe-zones.yaml`: Instagram Reels `verified`(광고 지면 권장 사항임을 `scope`에 명시, 카드 연결, 좌우 `left_pct` 지원 추가), TikTok·YouTube Shorts는 계속 `unverified`. `validate_zones`가 verified 값의 카드가 citable인지 확인. 플랫폼 프로필에 Instagram 비율·길이, TikTok 비율(광고 지면) 반영.
- 한계: 광고 지면 문서이며 오가닉 UI 겹침과 같다는 보장이 없다. help.instagram.com 오가닉 릴스 도움말은 본문이 비어 읽지 못했다.

## 2026-12-14 — DES-62 E1 일부: 공식 문서 카드와 플랫폼 프로필의 `official_doc` 값

- 정적 HTTP로 열람 가능한 문서만 읽었다(브라우저 아님): YouTube 도움말(Shorts 길이 상한 3분, Shorts 썸네일 9:16·2160×3840·최소 높이 640px·데스크톱 50MB)과 Gemini Omni Flash 문서(참조 이미지 최대 6장·캐릭터당 3장·2캐릭터, 3~15초). 증거 카드 `EV-PLATFORM-0001~0003`(`read`)과 출처 3건을 등록하고 `platform-delivery-profiles.yaml`의 해당 값만 `official_doc`/`V`로 올렸다(카드가 citable이 아니면 검증기가 거부). **자막 안전영역의 공식 수치는 이 문서들에 없어 `unverified` 유지**, Instagram·TikTok은 JS 렌더링이라 브라우저 선택 대기.
- `scripts/corpus/caption_timing.py`: 자동 캡션 단어 시작 시각 기반 발화 쉼·컷 위치 통계(상한 추정, `lead` 계산 불가를 명시).

## 2026-12-14 — DES-62 E2: 드라마 숏폼 코퍼스(N=228)와 프로필 `observed`

- 수집·라벨·측정: 해시태그 6개 × 길이 3구간, 370건(480p, 저장소 밖), 에이전트 라벨(비드라마 38.4% 제외) → N=228, 720p 자막 레이아웃 40건. `scripts/corpus/aggregate_structure.py`(+테스트)가 구간별 분위수를 낸다. 보고서 `docs/research/2026-12-14-dramatic-shorts-corpus.md`.
- `short-structure-profiles.yaml`에 길이 구간별 `observed` 블록(`P`, `descriptive`)을 추가하고 `validate_profiles`가 n<30의 P·descriptive 아닌 scope를 거부. **가드 값은 변경하지 않았다.**
- 한계: 라벨러 1명(독립성 없음), 실사/AI 구분 불가, 해시태그는 경로의 대리 변수, 컷 검출 임계 기반.

## 2026-12-14 — DES-61 D7(생성 없는 구간) 파일럿 발견 반영

- `qa/test_direction_pilot_e2e.py`: 드라마 6컷·비드라마 3컷의 intent→컴파일→프롬프트→기대→측정→비교→원장→보정·승격 문 확인. 보고서 `docs/research/2026-12-14-d7-pilot-report.md`.
- F1 `expression_profile.apply`: `suppress`/`mask` 프로필이 서로 다른 감정을 같은 문장으로 만들던 문제를 감정 이름 유지로 수정. F2 `direction_compile.budget_for_profile`/`attach --max-prompt-chars`: 절 예산을 모델 프롬프트 한도의 25%로(한도를 모르면 기존 600자).
- 한계: 실제 생성·사람 라벨 없음. "절이 결과를 좋아지게 하는가"와 "측정기가 사람 판정과 맞는가"는 미검증.

## 2026-12-14 — DES-61 D6: 결과 원장·보정·승격(데이터 이전 단계)

- `scripts/outcome_ledger.py`(JSONL, `take_id+revision` 중복 방지, 개인정보·경로·URL·이메일은 **거부**, `from_review`), `stage_bridge.outcome_ledger`(건수만).
- `references/calibration-plan.yaml`(데이터 이전 사전 등록: 효과 크기·α·검정력·순열 횟수·승격 조건)과 `scripts/direction_calibrate.py`(`min_n_per_group` 검정력 계산 — 교과서 값 63/25/393 검증, 층별 ROC·Youden 임계, 순열 검정, 표본 하한 미달·분리 부족이면 `deferred`·`uncalibrated` 유지).
- `scripts/rule_promote.py`(같은 모델×장르 층 안, Westfall–Young max-T 순열 가족오류 보정, DES-21 `cliff`와 통계량 동일성 검증, `I→P`/`P→V` 제안만 — 귀무 합성 데이터에서 가족 단위 거짓 승격 ≤10%, 매트릭스 무변경).
- 한계: 합성 데이터로 알고리즘만 검증했다. 실제 라벨은 0건이라 임계 보정·승격은 아직 한 번도 실행되지 않았고(D6-6 대기) 모든 규칙은 `I`다.

## 2026-12-14 — DES-61 D4·D5: 측정기와 기대값 비교

- `scripts/direction_observe.py` + `scripts/observers/{light,color,sound,roomtone,expression,crowd}.py` + `references/schemas/take-observations-v1.md`: 읽기 전용 관측. 어떤 측정기든 예외·도구 부재·파일 없음은 `value: null, status: unmeasured, reason`으로 쓰고 값을 쓰지 않는다. 합성 영상·오디오(`qa/direction_synth.py`, 심은 정답)로 키 방향·상대 온도 부호·활동 순서·룸톤 거리·덕킹을 검증. **valence는 출력하지 않는다.** 표정·군중은 백엔드 플러그인 전용이며 승인된 도구가 없어 기본 `unmeasured`(D4-0 승인 대기, 이 환경의 mediapipe는 matplotlib 부재로 import 실패).
- `scripts/direction_compare.py`: `take-expectations-v1.json` 생성(구조화 필드만, 키 방향은 보드 `key_side`가 있을 때만), `dir_*` 비교(모든 등급 `warning`/`info`, 기계 reject 없음, 측정 불가는 `dir_unmeasured`이고 PASS가 아님), 인접 컷 `dir_light_flip`/`dir_temp_jump`, `promote_to_rlm`은 시청·확인·검수자 기록 없이는 거부. `stage_bridge.direction_comparison`에 건수만 노출(advisory). take-reviewer·continuity-reviewer SKILL과 `realism-defects.md` 매핑 표 갱신.
- 한계: 조명 방향은 얼굴이 아닌 장면 휘도 기울기, 색 온도는 회색세계 추정, 모든 임계는 미보정 출발값(D6 라벨 데이터 전까지).

## 2026-12-14 — DES-62 E11: 플랫폼 납품 프로필·첫 프레임·믹스 프리셋

- `references/platform-delivery-profiles.yaml`(값마다 `source/verified_at/confidence/status`, 전부 `unverified`), `scripts/cover_frame_check.py`(`FF01–FF04`, 얼굴 검출기 미등록이면 unmeasured), `genre_crosswalk`의 선택 `cover_frame`(GPR `delivery.cover_frame`가 있을 때만 키 생성, 없으면 출력 불변).
- `references/mix-presets.yaml`(`shorts_dialogue_forward`, "−12 dB" 모호성 메모, 전부 `I`)와 `scripts/loudness_balance_check.py --preset`: DX true peak·덕킹 깊이 측정(`ducking_depth`, 합성 스템에서 심은 깊이 복원 검증)과 `MX01–MX03`. `--preset`이 없으면 출력 불변, 스템 분해 코드 없음.
- 한계: 플랫폼 값은 E1(공식 문서 열람, 브라우저 선택 승인 대기)이 끝나기 전에는 검증값이 아니다. 프리셋 기본값(−12±3 dBFS, 6–9 dB)은 체크리스트 해석이며 E11-6(자체 스템 보정) 전까지 가설.

## 2026-12-14 — DES-62 E10: 소품 상징과 톤 레퍼런스

- `production-designer/references/prop-symbol-matrix.csv`(9행, 의미는 후보·`culture_notes` 필수), `scripts/prop_symbol_check.py`(`PS01–PS04`), PRP `## symbol` 섹션과 `index_lint` IX22. 소품 검출은 하지 않는다.
- `scripts/tone_refs_check.py`(`TN01–TN04`, `bor-draft`, `attach`로 BMK에 구조 수치 첨부), BRF `## tone_refs` 섹션, BMK 템플릿의 출처 줄 형식. 관측이 없는 레퍼런스는 `unknown`으로만 기록한다. `TR01`(ref_library 카드)과 혼동을 피해 접두어는 `TN`.

## 2026-12-14 — DES-62 E9: 손 연기와 조명 기법 사전

- `performance-director/references/hand-business-matrix.csv`(8행), `scripts/cp2/hand_business.py`(사이드카 `hand_business` 검증·절 생성, `primary`는 완화/`accepted_risk` 없으면 `ValueError`로 컴파일 거부 — B5 타임라인 렌더는 건드리지 않고 `curve`와 같이 B2 의도문에 덧붙임), `scripts/hand_business_check.py`(`HB01–HB04`).
- `lighting-director/references/lighting-technique-matrix.csv`(11행; 설계의 "로키/하이키"·"하드/소프트"는 반대 극이라 행을 나눔), `light-technique-map.csv`(감정 34개 전부의 후보), `scripts/lighting_technique_check.py`(`LT01–LT05`, 얼굴 내부 패턴은 unmeasured 고정). `direction_compile`은 보드 `technique_id`가 있는 컷에서만 `technique_ko`/`technique_en` 절을 만들고 렌더 시 프롬프트 언어 쪽만 쓴다(`light` 다음 우선순위). 기존 `light-color-matrix.csv`는 변경 없음.
- 한계: 근거는 레지스트리 출처 ID(`SRC-WESTON-ACTORS` 등)이며 문헌 카드는 아직 읽은 것이 없다(`I`). 측정 연동(E9-5)은 비교 함수만 있고 DES-61 D4 측정기 연결은 D4 이후.

## 2026-12-14 — DES-62 E12-C/D: 대사 끝 직전 컷, 관계 역학 추적

- `scripts/cut_timing_check.py` + `references/cut-timing-profiles.yaml`(`fast` 0.3초만 체크리스트 값 `I`, 나머지 `null`): `lead` 계산·`CT01–CT04`·`audio_lead_frames` 변환 헬퍼. 선언(`cut_timing`) 없으면 무점검.
- `performance-director/references/power-relation-map.csv`(매트릭스의 power_relation 21종 전부 매핑: 대인 9·비대인 7·unknown 5), `scripts/relationship_dynamics_check.py`(`RD01–RD04`, 지위 곡선·flip), CHR `## relations` 섹션 + IX19 검증, `stage_bridge`의 `relationship_dynamics`(추적 가능한 쌍이 없으면 null).

## 2026-12-14 — DES-62 E7: 컷 내부 감정 곡선

- `cp2/emotion_curve.py`: `segments[].emotion_curve`(2–4점) 스키마 검증, 클립당 전환 2개 상한(`DA03`, 컷 분할 제안), 인접 점 PAD 도약(`DA04`), 타임라인 문장 컴파일(점 시각을 세그먼트 길이로 환산, `emotion_id`는 매트릭스 표정·인물 프로필 필터). `prompt_compile`이 곡선이 있을 때만 B2에 덧붙임(없거나 `CP2_DIRECTION=off`면 불변).

## 2026-12-14 — DES-62 E6: 시간대 조명 표·팔레트 락·의상-배경 대비

- `lighting-director/references/time-of-day-light.csv`(8행, 외부 태양 고도 구간이 빈틈·겹침 없이 -90~90°를 덮음, 전부 `I`)와 `scripts/tod_select.py`(ENV 상태의 태양 고도·날씨·실내외로 선택, 좌표 없으면 추측 대신 명시 요구).
- `scripts/palette_check.py`: `palette_lock`(주색 1~2 + 포인트 1) 대비 생성 프레임의 지배 색상 검사(`PA01`, 포화 픽셀 없으면 unmeasured), 의상-배경 ΔL*·CIEDE2000(`CB01`, 공개 기준쌍으로 구현 검증).

## 2026-12-14 — DES-62 E5: 자막 안전영역과 침묵 비트

- `references/caption-safe-zones.yaml`(전부 `unverified`: 공식 문서 확인 전에는 위반을 판정하지 않음), `scripts/caption_zone_check.py`(`CZ01` 확인된 영역 침범·레이아웃 불일치, `CZ02` 선언 누락, `CZ03` 무음 시청 컷 대사 미커버), 후반 `caption_zones.py`와 `caption_master(platform_zones=)`(기본 동작 불변).
- 침묵 비트: 사이드카 `segments[].pause_before_s`·`pause_basis`, `cp2/silence.py`(검증·절 생성, native만, 내부 ID 미사용), `prompt_compile`이 절을 컴파일(없거나 `CP2_DIRECTION=off`면 불변), `pause_before_check.py`(`suggest_pause`, `SB01` 측정 비교 — 대사 라벨이 없으면 unmeasured).

## 2026-12-14 — DES-62 E4: 초 단위 구조 프로필과 루프 검증

- `references/short-structure-profiles.yaml`(길이별 `micro_15_25`/`std_25_45`/`long_45_60`, 비트 창은 총길이 대비 %+절대 상한, 출처 checklist·n 0·confidence I), `references/action-verb-lexicon.yaml`, `scripts/short_structure_check.py`: `ST01` 비트가 선언한 창 밖, `ST02` 훅 상한 초과, `ST03` 첫 컷 길이, `ST04` 첫 컷 무음, `ST05` 설명으로 시작하는 훅 의심(사람 확인 전제), `ST06`/`ST07` 루프(`visual`은 SSIM, `line`/`audio`는 사람 확인 항목). 런타임이 프로필 범위 밖이면 검사하지 않는다. `--reference`로 레퍼런스 영상의 실측 구조를 계획과 나란히 출력. PLT 템플릿에 `window:` 선언, `stage_bridge`의 `short_structure` 키.

## 2026-12-14 — DES-62 E3: 프로젝트 단위 타깃 감정

- SYN 템플릿 `## target_emotion`(선택, 단일 값), `references/audience-label-aliases.yaml`(관객 라벨→감정 가족, 가설), `scripts/target_emotion_check.py`: `TE01` 단일 값 위반, `TE02` 마지막 씬 감정과 타깃의 PAD 거리(PAD가 없으면 가족 비교), `TE03` 약속·보상 내용 부재, `TE04` DNT 씬 메모. 전부 경고/info이며 `stage_bridge`의 `target_emotion` 키로 노출. 댓글 기반 어휘 시드(E3-4)는 약관·라이선스 확인 대기.

## 2026-12-14 — DES-61 D3: 연출 컴파일러·주입·게이트·사운드 초안

- `scripts/direction_compile.py`: 보드의 감정·규칙 id(없으면 `emotion_tag` 제안, 승인 전 `approximated`)·CHR 프로필·ENV/LOC 상태에서 컷별 패킷(`direction-packet/1`, `inputs_sha256`로 낡음 탐지) 생성. 물리 상태(ENV) > 매트릭스 우선(밤 ENV면 자연광 조명 문구를 실용광으로 교체). 절은 카메라>표정>조명>환경>분장>배경 순으로 예산 안에서 줄이고, `prompt_language: en`이면 영어 절만 쓴다. 사운드는 프롬프트에 넣지 않는다(DES-07).
- `cp2/prompt_compile.py`: 사이드카 `direction_clauses`가 있을 때만 B2에 덧붙임(없거나 `CP2_DIRECTION=off`면 기존 출력과 byte-identical). `generation_manifest.verify_gmf`: 사이드카가 지목한 패킷 파일의 해시를 추가 대조(`GmfGen` 스키마는 변경하지 않음).
- `scripts/direction_gate.py`(`DG01` 대사 컷 감정 누락, `DG02` 패킷 낡음, 롤아웃 스위치 `CP2_DIRECTION`, waiver/`legacy_before`)와 `stage_bridge`의 `direction_gate` 키.
- `score_map.py draft-from-direction`: 의도 초안(`pre-music-score-draft/1`)만 생성, 검증·컴파일·감사가 읽지 않음.
- post: `EditBrief.grade_intent`(선택)와 `grade_intent.applicability` — 색 변경은 `allowed_changes`에 color가 있을 때만(없으면 무시·보고).

## 2026-12-14 — DES-61 D2: 인물 표현 프로필·ENV 상태·LOC 음향·태양 위치

- 기존 아티팩트의 선택 섹션으로 흡수(신규 접두사·독립 파일 없음): `CHR ## expression-profile`, `ENV ## state`, `LOC ## acoustic`. 템플릿 갱신, `index_lint --stage bible`이 블록이 있을 때만 검증(IX19–IX21).
- `scripts/expression_profile.py`(suppress/mask/amplify/reappraise 필터, 프로필 없으면 불변), `scripts/envstate.py`(`DE01` 시간 컷 없는 상태 변화, `DE02` 젖음·시간 모순), `scripts/acoustic_profile.py`(`DS01` 공간 음향 변화, `DS02` IR 라이선스 미확인, 샷 크기→마이크 거리 힌트), `scripts/sun_position.py`(NOAA 알고리즘, 하지·춘분 해석적 기준값으로 검증), `scripts/bible_blocks.py`.

## 2026-12-14 — DES-61 D1: 감정 스키마 v2 (가족·PAD 맵, 신규 감정 12행, 아크)

- `performance-director/references/emotion-family-map.csv`: 감정별 가족·PAD 좌표·허용 강도를 **별도 CSV**로 둠(기존 7개 매트릭스 헤더는 검증기가 완전 일치를 요구하므로 불변). `direction_matrix.validate`에 `family_map` 섹션(조인 1:1·고아·범위·근거 카드 인용성) 추가.
- 감정·사운드·조명 매트릭스에 신규 12행 append-only(EMO-23~34: 유머·경이·호러 공포·혐오·향수·자부심·질투·죄책감·감사 + 강도 1 변형 3). 기존 22행 바이트는 해시 테스트로 고정. 신규 값은 모두 `confidence: I`(관행 기반 가설, 근거 출처는 내부 설계 `SRC-DES61`+일반 크래프트 출처). `suggest-emotion`은 미세 신호를 묻지 않은 질의에서 강도 1 행을 뒤로 민다.
- `scripts/emotion_pad.py` + `references/pad-mappings.yaml`: PAD 최근접 행·가중치, 선형 파라미터 매핑(전부 가설). 결과는 항상 `approximated`.
- `scripts/emotion_arc.py`: `DA01`(2단계 이상 급변·극성 반전, 전환 규칙 없음), `DA02`(선언한 `arc_shape`와 곡선 불일치). 보드 템플릿에 선택 열 `emotion_blend`, `arc_shape`, `index_lint` IX18이 검증.

## 2026-12-14 — DES-61/62 W0·D0 구현: 측정·수집 도구와 증거 카드

- `scripts/corpus/`: `shorts_structure_measure.py`(승격, `--scene` 임계, SSIM 루프 v2, 얼굴 검출 플러그인 — 기본은 `unmeasured`), `collect_youtube_shorts.py`(시드 고정 층화 선택, 다운로드는 `--approved` 없이는 거부), `relevance_label.py`(관련성 라벨 스키마·시트·비율 보고). 보고서 템플릿 `docs/research/_TEMPLATE-corpus-report.md`.
- `scripts/evidence_card_check.py`와 `references/evidence-cards/`: 규칙 1개 단위 근거 카드, `unverified` 카드는 인용 불가(`is_citable`). 출처 후보 26행을 `knowledge-source-registry.csv`에 `access=unverified`로 추가(서지는 기억 기반이라 접근·라이선스 확인 전 근거로 쓰지 않음).
- 코퍼스 웨이브 계획서 `docs/research/2026-12-14-corpus-wave-comedy-horror-awe.md`.

## 2026-12-14 — DES-61/62 승인과 W0 기반 구현 (코드 레지스트리·문서 상태)

- 설계 DES-61(연출 실현 폐루프)·DES-62(숏폼 공백)를 완결성 QA 후 `approved`로 전이(승인 기록 포함). 통합 로드맵·진행률 도구(`scripts/plan_progress.py`) 추가.
- `scripts/lint_code_registry.py` + `references/lint-code-registry.csv`: 린트 코드 소유권·유일성·형식·네임스페이스 충돌(LR01–LR08) 검사, `add`로만 등록. 기존 180개 코드는 `legacy`로 초기 등록, 계획 접두사 20개를 예약.
- `scripts/design_doc_status_check.py`: 설계 문서 상태 수명주기·승인 기록 검사(DD01–DD07), 생성 인덱스 `docs/design/STATUS.md`. 기록 없는 기존 `active` 문서는 `legacy_unrecorded`로 보고만(실패 아님).
- 정정: 전환 매트릭스의 규칙 ID는 `TSM-…`이며 `TR01`은 `ref_library.py` 카드 ID(설계 문서 문구 정정, 톤 레퍼런스 린트 코드는 혼동 방지를 위해 `TN` 유지).

## 2026-12-14 — DES-60 실제 1컷 검증과 handoff→post 단일 테스트

- gflow 어댑터로 실제 1컷 생성·QA·handoff 검증(omni-1.2-flash 720p 3초, 9크레딧, plate+참조 1장). 푸시인 과장 22%는 `fix`로 보정. 결과와 한계는 `docs/superpowers/plans/p5-acceptance-report.md`.
- `qa/test_previs_e2e_handoff_to_post.py`: 컴파일된 PV 클립이 production take→selection→handoff→post intake를 일반 GEN 클립과 함께 통과.

## 2026-12-13 — DES-60 P5: 수직 슬라이스와 인수

- `qa/test_previs_e2e_vertical_slice.py`: previs를 지시하지 않은 프로젝트에서 플래너 판정→감독 적용→plate→번들(실제 lint)→freeze(PV GEN)→compile→GMF 가드 prepare→비-gflow 호스트 제출 봉투까지 통과, 부정 경로(번들 미비 freeze 거부·plate 변조 제출 전 차단·M3 미수용 미적용·unsupported 미적용) 포함.
- 플래너: CAM 명세가 있는 컷에도 `previs-intent` 위험·피사체 동작을 병합(상향만 가능, 스펙은 risk 태그를 담지 못함).
- DES-60 상태 `active`, 인수 보고 `docs/superpowers/plans/p5-acceptance-report.md`.

## 2026-12-13 — DES-60 P4: 자동 previs 플래너와 오케스트레이션 연결

- 신규 `previs_v2v/planner.py`(결정적 판정 `required|recommended|risk_review|not_needed|unsupported`, 가중치는 `cinematographer/references/previs-planner-weights.yaml`), `previs-intent/1`(+템플릿), `previs_v2v/spec_draft.py`(수치 앵커만으로 `specs/drafts/` CAM 초안, 확정 전 `previs_ref` 불가), 루트 `scripts/apply_previs_plan.py`(감독 단일 기록자, dry-run 기본, stale plan 거부, lint 실패 시 되돌림; M3·unsupported·not_needed는 절대 적용 안 함).
- `stage_bridge`: `previs_plan`(+`previs_required_unplanned` strict, `previs_unsupported`/`previs_risk_review` 경고). `previs_candidates`는 호환 유지.
- 문서: production-director/cinematographer SKILL, DES-35 §1(수동 지시 → 자동 판정·감독 기록), `references/prerequisites.md`(Blender 필수 항목 삭제, gflow를 기본 호스트 어댑터로 서술).

## 2026-12-13 — DES-60 P3: gflow를 호스트 어댑터 뒤로 격리

- 신규 `previs_v2v/motion_transfer.py`(요청·능력·PreparedCall 봉투·Protocol)와 `previs_v2v/hosts/`(`gflow`, `fake`, 레지스트리). 기존 `gflow_runner.py`는 `hosts/gflow.py`로 이동(명령 byte-identical), shim 없이 import 교체.
- `pipeline.py`는 호스트 중립: `--host`/보드 헤더 `previs_host`, 어댑터 `validate→resolve_model→prepare→submit`, 크레딧 게이트는 어댑터 앞. `v2v_result.json`에 `host`·`host_version`·`call_sha256`·`host_record`(gflow는 `gflow_version` 유지) 기록. 간격 기본값은 호스트 `min_gap_s`(`--gap-s` 미지정 시).
- `bundle.build_bundle(slot_cap=, slot_cap_source=)`: 이미지 슬롯 상한을 호스트 능력에서 받아 번들에 기록, `check_bundle`은 기록된 상한으로 검사(`SLOT_CAP=5`는 기본값).
- core 모듈에 `gflow` 문자열이 없음을 게이트 테스트로 강제. 테스트 이동: `test_previs_v2v_gflow_runner.py`→`test_previs_host_gflow.py`.

## 2026-12-13 — DES-60 P2: previs 클립의 후반 소비 검증

- previs 컷이 정식 production clip이 되면서 handoff→post intake가 스키마 변경 없이 일반 take로 처리함을 `video-postproduction-skills/tests/test_previs_intake.py`로 고정(sources·selections·handles·edit_order). 출처는 snapshot의 `Clip.provider_params`로 추적하며 post 스키마(`SourceCaps`)는 변경하지 않는다.

## 2026-12-13 — DES-60 P1: previs 컷을 정식 production 클립으로

- `project_pre_to_pro`: `previs_v2v` 컷도 일반 컷처럼 shot/panel/대사/cue를 projection한다(이전엔 `continue`로 빠져 coverage·대사가 사라졌다). previs 클립 인계 레코드는 `non_packet_cuts`가 아니라 `cuts[].previs_clip`으로 이동. `non_packet_cuts`는 still_motion 전용.
- `generation_manifest freeze`: previs 컷마다 QA4 통과 번들에서 단독 GEN `PV-<cut>`(`previs_v2v/gen_sidecar.py`가 sidecar/refplan 합성, 플레이트=`camera_motion` reference)을 GMF에 등재. 번들이 없거나 BN 실패면 freeze 거부(침묵 탈락 금지). `compile_state`는 PV GEN을 board 시간순으로 병합(PV 없으면 순서·산출물 불변).
- `production.bindings.prepare_request`: previs clip은 `generation_mode`와 `capability.mode`가 같아야 한다.
- `previs_v2v/previs_import.py`: 기존 클립 재사용은 카메라 QA PASS·해시 일치·사람 시각 QA 기록 3중 증거일 때만 ready.
- PBG02(다중 컷 GEN 패킷에 previs 컷 금지)는 변경 없음. 의도 변경 테스트: `qa/test_w16_pipeline_fixes.py`의 previs non_packet 단언 4곳.

## 2026-12-13 — 패키지 버전 0.2.0

- `video-preproduction-skills`, `video-production-skills`, `video-postproduction-skills`의 manifest와 Python 패키지 메타데이터를 `0.1.0`에서 `0.2.0`으로 올렸다. 이번 minor 갱신은 DES-58/59, DES-47 host/model 분리, BoneDry 0.2.0 벤더 업데이트와 현재 검증 근거 갱신을 포함한다.

## 2026-12-13 — BoneDry 0.2.0 벤더 업데이트(previs plateforge)

- 업데이트: vendored `wrong-nebula/bonedry`를 `a2cc208`(2026-12-08)에서 upstream `main` `be28c17cebe86d4c6d7d508c2ac3c9a39c2efabc`(2026-12-13, workspace 0.2.0)로 갱신했다. 커스텀 `plateforge` 래퍼와 Three.js 폴백 계약(DES-50)은 유지한다.
- upstream 변화: 스킨 품질 측정·`refine_skin`(smooth/PIS), Yoshikawa manipulability/position Jacobian, ISO 9283 로봇 pose 테스트 지원, `--version` 출력. 이들은 현재 previs 플레이트 경로에 새 실행 모드를 열지 않는다.
- 빌드: 이 머신에는 `cc`/`zig`가 없어 기존 스크립트가 실패했다. `build_plateforge.sh`에 glibc CRT가 있는 Linux x86_64용 direct-ld 폴백을 추가하고, 실제 스크립트로 `plateforge`를 다시 빌드했다.
- 검증: `build_plateforge.sh` 성공, previs pytest 255 passed, full preproduction pytest 1332 passed + 23 subtests, vendored cargo test(`plateforge`·`bonedry-bind`·`bonedry-solve`) 34 passed, upstream full-tree 신규 CLI 테스트 6 passed. 저장소의 vendored copy는 기존 정책대로 root `examples/`를 제외하므로 그 파일을 요구하는 upstream CLI 통합 테스트는 vendored tree에서 실행하지 않는다.

## 2026-12-13 — DES-47 host/model 분리 규칙과 캐스트 outfit pruning 보정

- 결정: HappyWan 같은 모델의 실행 호스트(Newtake 등) 차이를 새 provider/model ID로 고정하지 않는다. prompt length·duration·reference cap·pricing·native audio toggle처럼 endpoint에 종속된 값은 프로젝트 `model-facts`의 `endpoint`와 facts에 두고, `@mention` 칩·웹 UI 업로드 순서·`enableSound` 같은 실행 방식은 실행 어댑터/레시피에 둔다.
- 정합화: `max_prompt_chars_status=verified`를 실제 호스트/스키마 실측으로 명시하고, endpoint-scoped 호스트 상한을 canonical 모델 스펙으로 승격하지 않는다는 `model-facts` 규칙을 추가했다. registry 모델 ID는 canonical 모델만 쓰고 `@` host/version pin과 중복 등록을 테스트로 금지한다.
- 수정: Wan 컴파일러가 검증되지 않은 host-specific `sound` 토글을 만들지 않는다는 회귀 테스트를 추가했다. 공식/실측으로 확인된 파라미터 계약 없이 `audio_path`만으로 네이티브 음향 토글을 추론하지 않는다.
- 버그: B3 마지막 인물을 pruning할 때 `<Label> outfit:` 문장이 general notes로 새던 문제를 고쳤다. 인물의 대명사 문장 뒤에 있는 outfit 문장도 함께 제거되는 회귀를 추가했다.
- 검증: targeted DES-47/prompt suite 48 passed, quick gate 17/17(pre 1331 passed, root 493 passed, md-links 0). 실행 호스트의 실제 Newtake 웹 UI 조작은 `newtake-cpp` 레시피가 소유한다.

## 2026-12-13 — 음악 스코어 맵(DES-59): 씬/컷 타이밍 → native/post 컴파일·오케스트레이터 감사

- 공백: `MUS`/`MPR`과 DES-58 사운드 감정 매트릭스는 있었지만, 음악이 어떤 컷에서 들어오고 끊기며 어떤 사건에 동기하는지 기록하는 씬/타임라인 정본이 없었다.
- 추가: [DES-59](docs/design/59-music-score-map-and-score-audit.md), `sound-designer/assets/score-map-template.json`, `scripts/score_map.py`. `MSC-nn.map.json`은 모티프, 컷 범위, entry/exit, sync point, 강도·밀도·템포 의도, 침묵/덕킹, native/post 실행 모드를 소유한다. `validate`는 S0–S5 구조·ID·타임라인·실행 모드를 검사하고 `compile`은 `native_clauses`, `post_deferred_cues`, `mpr_briefs`를 결정적으로 산출한다.
- 경계: 비다이제틱 BGM/OST의 `post_only` 불변식은 유지한다. native로 컴파일되는 음악 지시는 `diegetic`뿐이며, `texture_experiment`는 명시적 `RUL` 승인이 있어도 v1 일반 경로가 아니다. `target_duration_s`는 계속 포스트 picture lock이 채운다.
- 연결: `storyboard-artist` 인덱스에 `score_ref`·`native_music_mode`·`post_music_mode` 선택 열을 추가하고, video-prompt-engineer는 `native_clauses`만 소비하며, sound-editor-mixer는 `post_deferred_cues`/`mpr_briefs`를 picture lock conform의 입력으로 읽는다. `stage_bridge`는 `inspection.score_audit`을 노출하고 MSC가 있는 프로젝트에 validate/compile/audit 명령을 조건부로 제시한다.
- 검증: targeted DES-59/MPR/stage_bridge suite 147 passed, invalid/non-object score compile·malformed edit_plan·loop edit strategy·non-string scalar/list 필드 회귀 추가. 실제 음악 품질·권리·Content ID·청취 판정은 이 변경이 자동 판정하지 않는다.

## 2026-12-13 — 통합 연출 매칭 레이어(DES-58): 감정→부서 규칙 CSV·보드 린트

- 공백: 기존 `shot-grammar-matrix`는 감정/비트를 카메라 문법으로 연결했지만 사운드·조명/색·분장·배경 인물·전환 우회·훅/엔딩 지식이 부서 문서에 흩어져 있었고, 보드 템플릿에는 DES-57의 `emotion_tag`/`sg_rule`조차 없었다.
- 추가: [DES-58](docs/design/58-direction-matching-layer.md). 감정 통합 축 `emotion-direction-matrix.csv` 22행(기존 SG-01~SG-22 전체 커버), 사운드 감정 22행, 조명/색 22행, 분장/헤어 연속성 19행, 환경/엑스트라 17행, 전환 우회 13행, 훅/엔딩 14행, 루트 `references/knowledge-source-registry.csv` 25행. 초기 시드는 현재 모두 `confidence: I`(관행/추론)로 표시한다.
- 연결: `storyboard-artist/assets/index-template.csv`에 `emotion_tag`·`emotion_id`·`sg_rule`·`sound_rule`·`light_color_rule`·`makeup_rule`·`extras_rule`·`transition_rule`·`hook_rule`·`evidence_refs`를 추가했다. storyboard-artist와 7개 부서 SKILL이 자기 CSV/컴파일 명령을 읽고 인계하도록 절차를 연결했다.
- 도구: `scripts/direction_matrix.py validate|suggest-emotion|match-emotion|compile-cut`. `index_lint.py`는 보드의 선택 방향 필드가 있을 때 알 수 없는 규칙 ID·evidence ref·`hook_type`/`hook_rule` h_type 불일치를 `IX18`로 반려한다.
- 검증: targeted 59 passed (`test_direction_matrix` 20, `test_index_lint`·`test_check_skills` 포함). 초기 시드는 모두 사람 검수와 DES-21/자체 retention 코퍼스 승격 전이며, 생성 품질·시청 성과는 아직 검증하지 않았다.

## 2026-12-11 — previs 플레이트: Blender 제거, Three.js 폴백·웹 뷰어(DES-50)

- Blender 경로 삭제: `workbench`/`adapter` 엔진, `workbench_plate.py`, `mannequin_rig.py`, `BLENDER_PREVIS_SCRIPT`, Blender 전용 테스트. preflight는 Blender 대신 `plate_engine`(BoneDry 또는 Three.js 하나)을 요구한다.
- 신규 `threejs` 플레이트 엔진: `frame_script.py`(Python이 카메라·동선·관절 계산) + `threejs/`(`scene.js`, 헤드리스 `render.mjs`, `viewer.html`). `--plate-engine auto`(기본)는 BoneDry 미설치 시에만 Three.js로 내려가며 `plate_meta.json`에 사유를 남기고, M4 복합 모션은 폴백 없이 BLOCKED.
- 신규 `viewer.py`: 샷 카메라 프러스텀·궤적과 자유 궤도, 프레임 스크럽, 카메라 키프레임 복사.
- 경계: Three.js 플레이트로 만든 V2V 품질은 유료 실험 전이다(DES-50 §5).

## 2026-12-06 — 자막 단독 라우팅 3단계 판정(DES-34 개정)

- 결함: SKILL.md가 예시로 든 "이 영상에 자막 넣어줘"·"자막만 입혀줘"가 `R-CAPTION-ONLY`가 아니라 `R-LIVE` 제작 경로로 판정됐다. 기존 `_finished_caption`은 요청에 영상 파일 확장자가 있어야만 발동했고, DES-34가 적은 "질문 1회"도 실제로는 없었다.
- 수정: `_caption_intent` 4단계(`file`/`strong`/`bare`/`none`). 완성 영상 참조("이 영상", "완성본" 등)나 "자막만"이 있고 영상 제작·편집 동사가 없으면 파일 경로 없이도 자막 단독 경로로 간다. 파일·참조 없이 자막 작업만 말하면(`bare`) 자막 단독으로 추정하되 `caption_scope` 질문 1회(`caption_only` 추천)를 낸다. 자막 자체를 만드는 표현("자막 만들어줘")은 영상 제작 의도로 세지 않는다.
- 검증: `tests/test_genre_profile.py` caption 회귀 10건(신규 9 + 기존 file 1) 포함 57 passed, `test_suggest_cards.py`·`test_genre_dir.py` 58 passed. 골든 정확도 불변.
- 경계: "완성된 영상에 자막 넣고 쇼츠로 재편집해줘"처럼 편집 동사가 있는 요청은 자막 단독이 아니며 이 작업에서 그 편집 경로를 새로 만들지 않았다.

## 2026-12-06 — 완성률 리매디에이션: GEN 증거·매체 경계·previs fallback·광고 잔여 결함

- `GEN-01` 충돌 해소: P6 생성 계획 증거는 유효한 루트 `batch.json` 또는 `GEN*.md`로 통일하고, 프롬프트 린트 입력인 고정블록 `GEN-01` JSON과 분리했다. 관련 테스트 106 passed. 커밋 `10d19fd`.
- 매체 계약 경계: `R-MOTION-COMIC`/`R-ANIM-2D`/`R-ANIM-3D`는 여전히 실행 도구가 없는 draft 계약이다. `stage_bridge`가 세 경로에서 DES-25~27을 mandatory read로 강제하고 `medium_gap=true`를 노출해 구현된 전용 파이프라인처럼 보이지 않게 했다. 커밋 `9a26ff4`, 경계 정정 `832053d`.
- previs fallback: `previs_v2v`에 `--stage i2v --fallback-reason` 실행 경로를 추가했다. fallback은 패널을 초기 프레임으로 사용하고 `--ref`를 쓰지 않으며 결과에 `fallback_from`과 `camera_lock: not_fixed`를 남긴다. 카메라 이동 목표 미달은 `camera_instability`로 표면화하고 회색 누수 지표는 조명/룩 의존성 때문에 manual-only로 확정했다. previs tests 215 passed. 커밋 `6543952`.
- 광고 잔여 결함: 원장 `bump` 추가, `SCR@v1#S01` 앵커 소비 지원, panels 필드 문서 정합화, AL09 말속도 검사의 `--script` 연결, A2/A3 아키타입 fixture 회귀를 추가했다. targeted tests 16+10 passed. 커밋 `06c8362`.
- 경계: 이 변경은 내부 계약·자동 검사를 정직하게 만든 것이며 실제 유료 생성, 외부 공급자 품질, 사람 시청/청취 검수를 완료로 주장하지 않는다.

## 2026-12-06 — 광고 청사진(DES-40): 아키타입·노출 타임라인·클로징·광고 리듬

- 근거: AI 광고 레퍼런스 48편(합계 33.9분) 역설계. 드라마 리듬 규칙(DES-31)을 광고에 적용하면 28편(58%)이 불합격했고, 제품 첫 노출(즉시 13·중반 18·지연 11·비노출 6)과 브랜드 노출(시작 오버레이 13·말미 공개 19)이 서사보다 광고의 골격이었다. 설계: `docs/superpowers/specs/2026-12-06-ad-blueprint-design.md`, 계약: `docs/design/40-ad-blueprint-contract.md`, 작업지시서: `docs/superpowers/plans/2026-12-06-ad-blueprint.md`.
- 추가: `ad-kb/`(스키마·아키타입 A1–A10·분포·코퍼스 대장·기법 카탈로그) · `scripts/ad_blueprint_check.py`(AB01–AB12) · `scripts/ad_lint.py`(AL01–AL08, 드라마 린트와 별개) · `scripts/ad_archetype.py`(결정적 추천) · `scripts/ad_card_map.py`(광고 카드 79장 → 아키타입, 카드 파일 불변).
- 연결: `genre_profile.py`가 `format=cf` 요청에 `O-AD` 오버레이와 `ad_archetypes`를 낸다(비광고 출력 불변) · `stage_gate.py` P1이 GPR `format cf`일 때 `ad_blueprint.json` error 0을 요구 · `stage_bridge.py`가 광고의 P4 명령을 `ad_lint.py`로 대체하고 드라마 계약을 붙이지 않는다 · `format.cf` 지침 D01 문구 교체(근거와 충돌) + D05–D13 추가(모두 `should`) · `keys.yaml`에 `ad` 영역.
- 부서 문서: 스토리(청사진 절차)·촬영(샷 사전)·편집(광고 리듬)·프롬프트(AI 약점 회피)·QA(`ADQ-1..5`)·모션 타이포·레퍼런스 분석 절차. SKILL.md는 각 절차 절에 한 문장 포인터만 추가했다.
- 한계: 규칙은 모두 `warn`(오류는 필수 필드·undeclared null·생성 텍스트 클로징·anti-ad 오버레이만). 수치는 스펙/공모전 중심 표본의 관측 분포이며 성과와 연결되지 않았다. 세로(9:16) 광고, 오디오 구조, 생성 도구는 미분석. 린트 교정 테스트(`test_reference_corpus_blueprints_have_no_errors`)는 같은 데이터에서 만든 청사진을 검사하므로 순환적이며 검증기·스키마 정합만 보인다.
- P4 말속도 게이트: `stage_gate`가 SCR `speech-timing`을 `timeline_check`에 넘겨 `TL04`를 P4 차단 사유로 올리고, 블록이 없으면 `SP01`로 막는다(무음·무대사 제외). `qa/test_speech_gate.py` 4건. `bible-inventory.json`은 루트 우선·`02_bible/` 폴백으로 통일. `ad_lint` AL09(`--script`) 추가. QA1 루브릭에 광고 `R9`(훅·브랜드 식별) 추가.
- 시험 제작 후속(`docs/research/2026-12-06-ad-pipeline-trial.md`): ① `local_business` 별칭에 도장·학원·체육관·헬스장·필라테스 추가, 아키타입 키워드 보강 ② 숏폼 드라마 지침 `micro_ep.D01`(사건 1개)·`D02`(클리프행어 `must`)에 `except_when: {format: [cf]}`를 추가하고 `gdk_query.applies`가 지원하게 했다(광고 DIR에서 제외, 드라마는 불변). 미수정 발견: P4 게이트가 `speech-timing`을 평가하지 않음, `bible-inventory.json` 위치 불일치, 대사 수정 시 consumes 전체 stale.
- 발견: `prompt-guides/cards/catalog/ad/`에는 파일 126개가 있으나 광고 카드(`ad.ad-*`)는 79장이고 나머지 47개는 드라마·롱폼 계열(`ad.drama-*`, `ad.long-*`)이다. 이번 작업은 건드리지 않았다.

## 2026-12-04 — 프롬프트 카드 라이브러리와 카드 추천(S0b), 기획 단계 시험 후속

- 추가: 새 분류 축 `content_kind`(36)·`device`(27) · `suggest_cards.py`(모호한 요청 → 카드 추천, 선택적 분류기, `--seed`) · `genre_dir.py build --card`(콜시트 카드 핀) · 프롬프트 카드 619장(`prompt-guides/`). 설계는 DES-18 §5.2·§8, DES-19 §2.2.
- 기획 단계(P0–P1) 시험에서 드러난 결함 3건을 고쳤다. ① `concept_check.py`가 병합 분류(v2)의 값을 unknown으로 보고하던 것 → `--v2` 플래그 추가(기본 동작·기존 테스트 불변), P0 절차 문서가 `--v2`를 쓰도록 수정. ② 카드 `pov_first_person`이 "카메라=주인공 눈"인지 "화자가 카메라에 말하는 1인칭 서술"인지 모호하던 것 → 노트에 구분과 `storytime` 카드 안내를 명시(87장 갱신). ③ `subgenre.revenge_betrayal`에 장르 지시 카드가 없어 DIR 커버리지 공백이 나던 것 → 카드 `subgenre.revenge_betrayal`(지시 4개, 모두 `should`·`confidence: I`) 추가.
- 한계: 새 카드 내용은 관행 기반이며 참고 관측은 동일 채널 2건(수요 limited)이라 일반화할 수 없다. 이 카드는 시험 각본을 쓴 뒤 만들었으므로 그 각본과의 일치는 독립 검증이 아니다.

## 2026-12-02 — 장르 지시 QA·커버리지 보강

- 결함: ① `lint`가 깨진 납품 양식·입력 파일에서 예외로 죽던 것을 `malformed_dlv`/종료 코드 2로 처리. ② 판정이 `platform`을 한 값만 받아 "쇼츠 + 틱톡" 동시 언급 시 틱톡 규칙이 조용히 사라지던 것을 두 값 모두 적용하고 가정 한 줄로 알리도록 수정. ③ `먹방`이 드라마로 분류되던 것을 비드라마 기록형(`vlog`)으로 보정(전용 값이 없어 가장 가까운 값).
- 커버리지: 18개 요청 × 9개 부서에서 지시 0개인 칸이 97 → 51. `video-prompt-engineer`는 전부 0이었다가 전부 도달. 카드 46 → 57장, 지시 212 → 265개(모두 `confidence: I`·`should`, 관행 기반). 남은 공백의 다수는 해당 없는 조합(예: 광고의 의상).
- 검수 큐: `genre-cards/review/hard-queue.md`(must/never 21건)와 `decisions.proposed.yaml`(추천안, reviewer 공란이라 apply 거부). 승인은 사람이 한다.
- 한계: 새 카드 내용은 검수 전 관행이며 효과를 측정하지 않았다.

## 2026-12-01 — 장르 인식 오케스트레이션(DES-18~21, 25~27)

- 관측된 공백: 오케스트레이터가 요청의 장르·매체·플랫폼·길이를 판정하지 않고 모든 영상을 같은 단계표로 처리했다. `concept_check`의 18축 분류·14개 규칙 팩은 BRF 검사기로만 쓰였고 어느 부서도 `direction_rules`를 읽지 않았다.
- 분류: `concept-taxonomy.yaml`·`concept-rules.yaml`을 정본 YAML로 분리(내장 기본값과 동치 테스트), 확장 계층 `*.ext.yaml`(새 축 9·값 146·호환 규칙 12)과 `taxonomy_v2.py`.
- 판정: `scripts/genre_profile.py`(별칭 사전 266값/792별칭, 패턴, 모호성 게이트: 경로가 갈릴 때만 질문 1개). 골든 65건·홀드아웃 20건(18/20).
- 연결: 루트 `SKILL.md` S0, 감독 P0 단계, 콜시트 `genre_profile`·`medium_gap`, 납품 `genre_pin`·`genre_conformance`, 18개 부서 `입력`·`자체 점검` 1문장, `production-qa` QA2 `lint`. `scripts/genre_dir.py build/lint`.
- 지시: `genre-cards/`(46장·212지시), `gdk_build/query/import_packs/review`. `must/never`는 관측(O)·플랫폼 사실·제작 필연·사람 검수 중 하나가 있어야 한다. 카드 내용은 대부분 관행 기반이며 사람 검수 전이다.
- 계약: `25-motion-comic`·`26-anim-2d`·`27-anim-3d`(모두 `draft`, 실행 도구 없음).
- 한계: 판정 정확도는 골든 기준이 아니라 홀드아웃 90%가 일반화 추정치다. 코퍼스 분석(`genre-kb/`, `docs/research/`)에서 확정된 새 연출 규칙은 없다. 기존 `test_leak_scan.py::test_real_tree_is_clean` 1건은 이 작업과 무관하게 실패한다(`scripts/validate_project.py` 검출).

## 2026-11-30 — 연재 서사 계약(DES-17)과 serial_lint

- 관측된 실패: 2026-11-30 제작한 연재 만화 5편·30화는 화풍·연속성·연출 검수를 통과했으나 "다음 화를 볼 이유"가 없었다. 원인은 제작 품질이 아니라 계약 공백이었다 — QA1 `R1`은 작품 첫 3초만 판정하고, `SYN`에 `stakes`/`antagonist` 필드가 없고, `PLT`에 질문·정보 공개 비트 타입이 없고, `DES-15`가 리듬·카메라 계약이라 정서 홀드로 수렴하며, `01 §6 직행 표`가 대본 없이 패널 생성으로 직행할 수 있었다.
- `docs/design/17-episodic-serial-contract.md`(DES-17)를 추가했다: `STK`·`antagonist`·`EPQ-nn`·`HK-nn`·`NIF` 정의, 4컷 회차 공식(C1 훅 / C4 새 정보+새 질문), 훅 5종(H1–H5) 아크 배치, 캡션 계약, QA-EP1–3.
- `04-qa1-audience-reaction.md`: R1을 R1a(작품 첫 화면)·R1b(회차 훅)·R1c(회차 클리프행어)·R1d(스테이시스)로 분해하고 판정 규칙 3b(연재 위반 시 REVISE)를 추가했다.
- `story-writer`: SYN 필수 필드와 PLT `Q`/`NIF` 비트, 자체 점검을 추가했다. `storyboard-artist`·`STB-template.md`·`index-template.csv`: `hook_type`·`new_info`·`open_question`·`state_in`·`state_out`·`stakes_ref` 열과 첫/마지막 컷 규칙을 추가했다.
- `DES-15`: §1b 서사 우선 조항(리듬 설계 전 HK/EPQ/NIF 확정, 마지막 홀드 컷은 NIF 필수). `DES-14`: 침묵을 정보 비대칭 생성 도구로 재정의. `01 §6`: 연재는 직행 불가, `SYN-lite` 통과 조건.
- `scripts/serial_lint.py`(EP01–EP05)와 `evals/serial/fixtures`(good·bad-hook·bad-cliff·bad-stasis), `tests/test_serial_lint.py`를 추가했다. RED: 세 실패 픽스처가 각각 EP01/EP02/EP03·EP05로 반려. GREEN: `pytest tests/test_serial_lint.py` 5 통과, 기존 `test_artifact_templates.py`·`test_check_skills.py` 11 통과. 실제 영상 품질·시청 반응 검증은 미수행이다.
## 2026-11-28 — contents-production-skills 1~3차 순증 이식 및 통합

- **1차 통합 (스토리보드 문서/분할 · 한국어 발화 후편집 · 외부 장비 연결):**
  - `storyboard-artist`에 `render_storyboard_document.py`, `storyboard_document.py`, `storyboard_document_inputs.py`, `storyboard_pdf.py`, `split_storyboard.py`와 [문서화·분할 도구 규약](storyboard-artist/references/storyboard-document-tools.md)을 공식 도구로 승격·연결했다(`STB.md`/`SHT-nn.png` → 검색 가능 A4 PDF·HTML, 144 dpi 래스터 공유 PDF, 패널·씬 분할 및 `split-manifest.json`; 파생 산출물 전용).
  - `story-writer`에 선택 게이트로 한국어 발화 후편집(`korean_script_postediting.py`, `korean_script_packet.py`, `story-writer/references/korean-script-postediting.md`, `korean-script-postediting-patterns.md`)을 통합했다(`Dnnn` ID·전달 메타 보존, diff 출력, 승인본 임의 덮어쓰기 금지).
  - 루트 [단계·인계 계약](../references/phase-contract.md)에 선택적 외부 장비(`camera-motion-reference-analysis`, `searching-social-media`) 연결을 복원했다(부서 아님).
- **2차 통합 (애니매틱·리듬 · 무성 서사 · 2D 평면 투영 · 축 검사·인물 렌즈):**
  - `film-editor`에 `film-editor/references/animatic-direction.md`, `cut-rhythm-measurement.md`와 `validate_sequence.py`, `validate_project.py`, `sequence_contract.py`, `sequence_media.py`, `render_sequence.py`, `measure_cut_rhythm.py`를 통합했다(생성 모델 없는 로컬 프리뷰 `quality: unverified`, 계획 대 실측 자기 대조 `aesthetics: not_judged`).
  - `story-writer`와 `performance-director`에 무대사(`no_dialogue`) 조건부 참조 `references/silent-visual-storytelling.md` 및 명시적 opt-in `notice → land` 비트 패턴을 추가했다.
  - `cinematographer`에 선택적 2D 평면·핀홀 투영 검증(`cinematographer/references/spatial-projection.md`, `spatial_spec.py`, `render_projection.py`)을 연결했다.
  - `concept-benchmark`에 P0 브리프 축 충돌 검사(`concept-benchmark/references/brief-axis-check.md`, `concept_check.py`)를, `character-designer`에 조건부 행동 렌즈(`character-designer/references/mbti-lens.md`, `enneagram-lens.md`)를 추가했다.
- **3차 통합 (스틸 전용 분기 · 웹툰 쇼츠 프로필 경계):**
  - 루트 [SKILL.md](../SKILL.md), [phase-contract.md](../references/phase-contract.md), [postproduction-slot.md](../references/postproduction-slot.md), [video-postproduction-skills/SKILL.md](../video-postproduction-skills/SKILL.md) 및 [still-only-assembly.md](../video-postproduction-skills/references/still-only-assembly.md)에 영상 생성 모델 없이 승인 스틸+오디오로 로컬 MP4를 조립하는 `still-only` 분기와 선택형 `webtoon-shorts` 프로필 경계를 연결했다.
- **검증·경계:** 이식된 13개 프리 신규 테스트 파일 228개 통과(+ 23 subtests), 포스트 `test_still_only_contract.py` 3개 통과, `check_skills.py` 20개 스킬 findings 0. 전체 검증 기록·제한 사항은 [t11-integration-summary.md](../qa/t11-integration-summary.md)에 기록했다.

## 2026-11-28 — Declan 자료의 조건부 편집·룩 비교 지침

- film-editor에 의미 전달 모션의 시작/변화/지속/종료를 기존 승인 설계와 한 번만 통합하고, 여러 정보 모션의 중심·보조 시선 위계와 도식의 연결 대상/방향/색·공개 순서를 보강했다. 일반 대화·단일 강조의 추가 양식은 요구하지 않으며 승인된 동시 강조·결과 선공개를 보존한다.
- concept-benchmark는 룩이 미정이고 내용 차이가 비교를 방해할 때만 통제된 기존 샘플 비교 또는 비교 한계를 기록한다. 확정 룩을 다시 선택하게 하지 않고, 새 생성은 감독/오케스트레이터의 기존 단계·승인 범위로 요청한다.
- 새 스킬·필수 양식·게이트·스키마·원장·실행기·설치는 추가하지 않았다. 프리 구조 검사 20개 스킬/findings 0, 기존 pytest 273 통과. 문안 자체 점검과 실제 에이전트 행동/영상 품질 검증을 구분하며 후자는 미수행이다. 근거·제한은 ../qa/declan-skill-integration.md에 기록했다.

## 2026-11-27 — 변신·봉인 세트피스 계약(DES-12 §8)

- 사용자가 준 변신 장면(39.5초)·봉인 장면(96초) 레퍼런스를 실제 프레임으로 분해한 결과를 근거로 세트피스 규칙을 추가했다: 컷 표 작성, 구조·문법만 이전하고 고유 소품 교체, 신체 노출 불가, 변신/봉인 구조, `setpiece` 세그먼트.
- `action_lint.py`에 `setpiece` 세그먼트와 AL11(속도)·AL12(움직임)·AL13(클로즈업/와이드 비율)을 추가하고 RED→GREEN 회귀 2개를 더했다(10 통과).

## 2026-11-27 — 액션 연출 계약(DES-12)과 action_lint

- 관측된 실패(교회 PLTC 드래곤 콘티: 액션 ASL 4.6초, 위협 노출 7/24, 정면 일렬 타블로, 인서트 0, 추상 공격 서술, 공간 지도 부재 — 인덱스/타임라인 검사는 모두 PASS)와 사용자 제공 레퍼런스 8편 실제 프레임 분해를 근거로 DES-12를 추가했다.
- 2템포·콜-리스폰스 라운드·고유 기술·인과 체인·위치 유지, 샷 팔레트 기본값, 존 기반 공간 지도, 패널 전 프리비즈와 구도 참조, 액션 B5 블록 압축, 레퍼런스 영상 실제 확인 규칙을 정했다.
- `scripts/action_lint.py`(AL00–AL10)와 액션 샷 표 양식을 추가하고 RED(7 실패)→GREEN(8 통과)로 회귀를 만들었다. 조연출·촬영·스토리보드·영상 프롬프트·제작 QA·벤치마크 SKILL에 포인터를 추가했다. 인덱스 CSV 열과 기존 게이트는 바꾸지 않았다. 수치는 운영 기본값이며 박진감 판정은 실제 패널/테이크 검수가 맡는다.

## 2026-11-27 — 사운드 소스의 프리프로덕션 전체 통합

- DES-11을 통합 정본으로 추가하고 감독·단계표·크루 명부·제작 QA·등록/인덱스·조연출·콘티/SND/QAR 양식을 연결했다. 단계별 설계와 확보 완료를 분리하고 generation_input 제출 차단과 post_only 후반 소스 납품 차단을 구별한다. 필수 근거 미확인을 2회 상한 뒤 잔여 위험으로 준비 완료 처리하지 않는다.
- 기존 AMB/SFX/MUS와 REF-* 및 consumes를 재사용해 권리 → 미디어 → 리뷰 → 소스 원장 → SND/소비자 등록 순서를 명시했다. 실제 source in/out·실측 여부·use_stage와 현재 cue/rights/review 핀을 소스 원장·콘티에 연결했다. 새 보드 필수 열·핀 문법·병렬 원장은 만들지 않았다.
- 설계 QA의 소유권 충돌을 수정했다: 조연출은 CNT/컷·발화 시간만 보정하고 감독이 APR/VPR을 각 소유 부서에 다시 배정한다. 실제 믹싱/최종 출력은 포스트 소유이며 이 작업에서 포스트 구현을 변경하지 않는다.
- 실제 등록 슬롯 누락을 RED 재현 후 CSV 양식에 반영했다. 파일 누락/해시 변화·권리/소스/리뷰 교체·현재 핀 갱신 순서 및 index_lint의 비재귀 한계를 실제 원장/임시 WAV로 검사하는 14개 회귀를 추가했고 전체 238개가 통과했다. 문서/일관성/패키지 검사와 등록 경로 read 결과는 통합 목표 evidence에 기록한다. 이 문서 변경에서 실제 사이트 순회·음원 다운로드·청취·개별 권리 승인·포스트 납품은 수행하지 않았다.

## 2026-11-27 — 프리프로덕션 스톡 사운드 탐색·확보

- 사용자 요청으로 sound-designer에 자료처 CSV 기반 실제 다중 사이트 검색·후보 청취/비교·개별 권리 확인·필요 파일 확보·큐별 포스트 인계 계약을 추가했다. 목록 추천만으로 소스 확보 완료로 처리하지 않는다.
- SND에 검색/선정·실제 파일 핀·권리 증빙/크레딧·Content ID·미해결 항목을 연결하고 검색 기록/소스 원장 CSV 양식을 추가했다. 실제 작품 데이터와 음원은 작품 프로젝트에 보관한다. 포스트의 배치·편집·믹싱 구현은 변경하지 않았다.
- 기존 CSV 50개 자료처(오디오 범주 35개)의 미검증 상태와 원본 해시를 보존했다. 등록 별칭의 상위 상대 경로가 read 도구에서 실패한 것을 재현하고 정본 절대 경로+coordinator 별칭 fallback으로 수정했다.
- 행동 사례 6개 검토와 경로 결함의 실제 read 도구 회귀(18개 정본 접근+6개 fallback), 기존 pytest 224 통과와 스킬 구조 findings 0을 확인했다. 실제 웹 탐색·청취·다운로드·개별 권리 승인·작품 인계는 이 문서 변경에서 수행하지 않았다. 검수/제한은 ../qa/sound-sourcing-validation.md에 기록한다.

## 2026-11-27 — 컷 간 연결 계약 보완

- 원인: CTY에 컷 시작·끝 상태는 있었지만, 편집상 선행 컷과 서사적 상태 기준·초기 출처를 나누는 필수 슬롯이 없어 교차편집·회상 설계에서 근거가 누락될 수 있었다. 기준선 에이전트는 손 변경 충돌 자체는 이미 발견했다.
- `docs/design/05-conti-collaboration.md` §4를 연결 계약 정본으로 확장했다. CTY·CNT·부서 레이어 양식과 7개 소비 스킬, QA2/QA3, 이미지 명세에 연결했다. 직전 이미지 첨부는 일괄 의무화하지 않으며 미생성 시 텍스트 설계를 허용한다.
- 기존 핀/CSV 문법을 유지한다. 실제 CTY 양식의 컷 앵커를 기존 원장·index_lint로 해결하고 누락/초안/무버전/구버전을 차단하는 회귀 5개를 추가했다. 자연어 문구 고정 검사는 최종 테스트에서 제외했다.
- 로컬 회귀 224 통과, 패키지 findings 0, 문서 errors 0, 일관성 inconsistencies 0. 행동 사례·최종 독립 검증은 `docs/qa/cut-continuity-contract-qa.md`에 실제 결과를 기록한다. 이미지 생성·시각 품질 검증·설치본 동기화·커밋/푸시는 수행하지 않는다.

## 프로젝트 이름 변경

- `contents-production-skills-v2` → `video-preproduction-skills`: 패키지 manifest·README·로컬 Git 저장소 디렉토리 이름 변경. 기존 커밋 이력과 개별 스킬 ID는 유지한다.
- 등록된 원격 저장소가 없으므로 GitHub 등 원격 저장소 이름 변경은 수행하지 않는다. 과거 증거의 이전 경로·이름은 당시 기록으로 보존한다.

## 설계 종료 스냅샷 — 미릴리스

- 사용자 지정 범위인 프리프로덕션·영상 프롬프트 설계에서 작업 종료. `docs/work-orders/DESIGN-CLOSEOUT.md`에 완료/미검증/재개 조건 기록. WO-15 실제 실행 및 릴리스 항목은 보존한다.
- v2 전용 로컬 Git 저장소와 최초 스냅샷을 마련한다. 아래 과거의 ‘Git 저장소 아님’ 기록은 당시 사실로 보존. v1 변경·설치·전환·원격 푸시 없음.
- 마감 검증: pytest 219 통과, 20스킬 구조 findings 0, 문서 errors 0, 일관성 inconsistencies 0. 원본 평가 기록의 Markdown 줄바꿈 공백과 CSV CRLF는 증거 바이트 보존을 위해 수정하지 않는다.

## 0.1.0 — 개발 중

- QA3 PNG·패널 순서·셀 매핑·검수 기록의 스냅샷 검사 추가. X-3의 실제 평가 인덱스로 사전 검사를 실행했고 시트 누락으로 차단됨. 합성 회귀는 실제 시각 검수를 대신하지 않는다.

- 에셋→콘티→보드/타임라인 기계적 인계와 소품 갱신에 따른 stale 전파를 합성 입력으로 검증했다. 콘티 공통 레이어 양식을 추가했다. Pillow 미설치 분기의 HTML 조립·캡션 이스케이프를 검증하고 같은 시트의 PNG/HTML 중복 출력을 막았다.

- WO-05–12 주요 산출물 양식과 개발·QA1 합성 평가 입력 추가. 파일 구조·마커 일치, 각본/정체성 헤딩 규약, 보드→시트→이미지 프롬프트 로컬 인계를 테스트했다. 인물 버전 변경 뒤 기존 시트와 프롬프트가 차단된다. 이 결과는 에이전트 행동이나 실제 생성 이미지 품질 증거가 아니다.

- **WO-04 구현 착수:** 감독 SKILL, 콜시트·납품·판정·연출 노트 양식, QA4 배치 제출 규약을 추가했다. 기존 단계표·판정 정본을 링크해 중복을 피했다. 자동 발동은 꺼져 있으며 감독 행동 평가와 공급자 실행은 미검증.

- **WO-01 로컬 골격:** 20개 SKILL.md, manifest, 구조 검사 SK01–SK07, 테스트 8건. 설치/행동 평가는 미실행.
- **WO-02 진행 중:** ID 파서에 이어 로컬 버전 원장과 `timeline_check` CLI를 구현했다. 결함판 30초는 말속도 차단 3건·경고 1건, 보정판 34초는 0건. `index_lint`와 제작 원장 스킬 안내까지 연결했다. 로컬 검사는 실행됐고, v1 이력 도구를 붙인 실제 운영은 미검증.
- **WO-03 착수:** 다국어 블록 마커, 인용문 추출, 공백 정규화 해시를 구현했다. `prompt_lint` CLI 1차 연결: 영상 구조·대사·말속도·고정 블록·금지/ID 검사 및 일부 오디오·모델 조건, 이미지 일부 검사. EX-02 시간표로 CLI 검증. 후속으로 자극 큐보다 앞선 반응(L9), 원장에 고정된 공통 기준 해시(L5), 이미지 인물·의상 정본(I1)을 연결했다. 컷별 카메라 축·조명과 시트별 인물 수·스타일도 원장 정본에 대조한다. 자유 서술 경고 규칙과 일부 명시적 글자 모순 차단, 두 GEN 공통 기준 회귀를 추가했다. 자유 서술의 의미 판정, 실제 이미지와의 일치, 큐 내부의 정확한 자극 시각은 남아 있다. EX-02 두 GEN(22초+12초) 프롬프트 및 배치 CLI를 테스트했다. 컷·대사·공통 핀 배정에서 차단 0건, 모델 사실 미검증으로 제출 불가.
- **운영 판정:** v2는 Git 저장소가 아니므로 요청 경로에만 저장했고 커밋하지 않았다. 골격은 자동 발동을 끄고 구현 전 설치 금지를 명시했다. 기존 말속도 계산 도구는 재사용하며 WO-02 타임라인 검사 통합 전에는 완료로 세지 않는다.

## Unreleased — set-piece ASL measured from references
- AL11 limit relaxed 1.6s -> 2.2s: measured reference ASL is 1.65s (transformation T1) and 2.09s (seal S1-B); the 1.6s value came from an eyeballed estimate. DES-12 §8 now says 1:1 reproduction follows the reference ASL.

## Unreleased — DES-13 execution safety
- Reuse the current brief, continuity and handoff notes. No global visual style default; reference comparison, timed previews and pilot generation are scoped to unresolved, applicable needs. Keep approval and final review gates.
- Separate visual style and voice direction; require per-stage reference inputs, source-shot mapping, native/post audio path, representative pilot, durable request keys and evidence-bound final review.
- Added execution-safety-template.json and pointers in seven departments. No provider calls or project media changed.
- Structural regression: 24 new checks (RED 24 failed before files/pointers; GREEN 24 passed); full suite 272 passed; check_skills findings empty. These are document/template checks, NOT independent agent-behavior or media-quality validation. Runtime enforcement remains unimplemented.
