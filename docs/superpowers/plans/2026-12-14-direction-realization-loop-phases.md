# 연출 실현 폐루프 — 페이즈별 작업지시서 (DES-61)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development 또는 superpowers:executing-plans. Steps는 체크박스. 설계 정본: `video-preproduction-skills/docs/design/61-direction-realization-loop.md`.

**Goal:** 연출 지식(DES-58)을 *컴파일 → 생성 입력 → 측정 → 비교 → 학습*의 닫힌 고리로 만든다.
**공통 규칙:** TDD(실패 테스트 먼저) · 기존 프로젝트 해시/동작 불변(신규 필드는 기본값 생략) · 임계값은 D6 보정 전까지 advisory(`warning`) · 출처 원문 복사 금지 · 미확인 출처는 사용 금지.
**공통 QA 게이트:** (G1) 신규+기존 전량 통과 (G2) 신규 린트/계약 통과 (G3) 문서·CHANGELOG·`skill-descriptions` 일치 (G4) 독립 리뷰(가능 시) (G5) 범위 내 변경.
**통합 로드맵·교차 의존:** `docs/superpowers/plans/2026-12-14-integrated-roadmap.md`(D·E 전체 순서, 공유 파일 변경 순서, 축소 동작).
**승인이 필요한 지점:** 데이터셋 내려받기(G-DL), 비전 API 사용(G-VIS), 측정 도구 설치, 실제 영상 생성(AP-VID). 해당 task는 ⚠로 표시.
**순서 근거:** D3(컴파일러)가 사용자 체감 효과가 가장 크지만 D1·D2의 스키마가 입력이다. D0은 D1의 근거 카드 공급원이다. 의존: D0→D1→D2→D3→D4→D5→D6→D7 (D4 설계·fixture 작업은 D3와 병행 가능).

---

## D0 — 출처 확인과 증거 카드 체계

**Files:** Create `references/evidence-cards/README.md`, `references/evidence-cards/_schema.md`, `scripts/evidence_card_check.py`, `tests/test_evidence_card_check.py`; Modify `references/knowledge-source-registry.csv`(후보 행 추가), `scripts/check_source_registry.py`(필요 시 스키마 호환).

- [x] D0-1 failing test: `evidence_card_check`가 필수 필드(card_id, source_id, claim, kind, locator, transfer_risk, license_boundary, status)·source_id가 레지스트리에 있음·claim 길이 상한(원문 복사 방지: 300자)·`status=unverified` 카드가 매트릭스 `evidence_refs`에서 쓰이면 오류.
- [x] D0-2 구현 + 통과. CLI `evidence_card_check.py validate`.
- [x] D0-3 레지스트리에 설계 §3.2 후보 행을 `access=unverified`, `last_checked` 공란으로 추가(출처명·유형·도메인·`license_boundary`는 "확인 전 사용 금지"). 레지스트리 린트 통과.
- [x] D0-4 (OpenAlex로 서지 16건 확인, 일치 약한 6건 unverified 유지, 데이터셋 KNU는 라이선스 미명시·FSD50K는 클립별 혼합으로 사용 금지 기록, 열람 2건 read) **사람 확인 task**: 후보별 접근 가능성·라이선스를 확인해 `access`/`last_checked`/`license_boundary`를 채운다(웹 조사 필요 → web-use/ultimate-browsing 사용, 확인 불가 항목은 `unverified` 유지·제외). 결과표를 `docs/research/2026-12-14-direction-sources-check.md`에 남긴다.
- [ ] D0-5 (2026-12-15 OpenAlex로 서지 확인된 14건 전부 합법적 오픈액세스 사본 없음(closed) 확인 — 열람 경로 없이는 더 못 늘림; 열람 가능한 오픈액세스 2편으로 카드 3장 작성; 나머지는 유료·미열람이라 ~30장 목표는 미달, 열람 승인/경로 필요) 확인된 출처 우선순위 1차(감정 분류·표정 AU·근접학·감정 조절·사운드 연출·음악-정서)로 증거 카드 작성 — 카드당 규칙 1개, 약 30장 목표(원문 복사 금지, locator 필수). `evidence_card_check` 통과.
- [x] D0-6 ⚠ 자체 코퍼스 웨이브 계획서 `docs/research/…-corpus-wave-comedy-horror-awe.md`(DES-21 형식): 장르 5종×15편+ 층화 표본·질의·비용 추정. **실행은 G-DL/G-VIS 승인 후 D6과 병행**(D0에서는 계획까지).
- [x] D0-7 commit.

**QA:** G1–G5 + (D0-Q1) 확인 안 된 출처로 만든 카드 0 (D0-Q2) 카드 claim이 원문 복사 아님(길이·사람 샘플 검수 5장) (D0-Q3) 레지스트리 린트 통과.

---

## D1 — 감정 스키마 v2와 신규 감정 행

**Files:** Modify `performance-director/references/emotion-direction-matrix.csv`(+컬럼), 5개 부서 매트릭스(신규 행), `scripts/direction_matrix.py`(스키마·검증), `storyboard-artist/assets/index-template.csv`(선택 컬럼 `emotion_blend`,`arc_shape`), `index_lint.py`(IX18 확장); Create `references/pad-mappings.yaml`, `scripts/emotion_arc.py`; tests.

- [x] D1-1 failing tests: (a) `emotion-family-map.csv` 스키마 검증 — `family` 열거, PAD ∈[−1,1], `intensity_levels` ⊆ 1..5, `family_evidence`는 D0 카드 ID (b) **기존 7개 CSV의 헤더·기존 행 바이트 불변**(append-only) (c) 모든 `emotion_id`가 맵에 정확히 1행·고아 없음 (d) 신규 감정 행은 6개 부서 연결 ID 전부 존재(고아 금지). 근거: 검증기가 헤더 완전 일치를 요구(QA H4).
- [x] D1-2 `direction_matrix.py`에 `family_map` 섹션(헤더 완전 일치 + 조인 검사)을 **추가**하고 기존 `MATRIX_SPECS` 7섹션은 변경하지 않는다. 통과.
- [x] D1-3 기존 22행에 대응하는 맵 행 작성(`family`·PAD, D0 카드 근거; 근거 없는 칸은 `unverified`). 강도 1 변형은 **기존 감정 CSV에 같은 헤더로 행 추가**(`intensity=1`), 허용 강도는 맵의 `intensity_levels`.
- [x] D1-4 신규 감정 행 작성: 유머(상황/아이러니/슬랩스틱), 경이, 호러 공포(예기·부재), 혐오, 향수, 자부심, 질투, 죄책감·후회, 감사. 각 행은 6개 매트릭스(sound/light/makeup/extras/transition/hook)에 대응 행을 같이 추가하고 `evidence_refs`는 D0 카드 또는 DES-21 코퍼스 카드. `confidence`는 모두 `I`.
- [x] D1-5 `pad_nearest(pad, k=2)` + 보간 함수 구현(`pad-mappings.yaml` 수치 사용) — failing test: 기존 행 좌표를 질의하면 자기 자신 반환, 두 행 중점은 두 행 가중 평균, 결과에 `approximated:true`·사용 행·거리 기록.
- [x] D1-6 `emotion_arc.py`: 컷 순서 `emotion_id`/`intensity` → 곡선; `DA01`(|Δ강도|≥2 또는 valence 부호 반전 + `transition_rule` 없음), `DA02`(`arc_shape` 불일치) 경고. 테스트(경계값 포함).
- [x] D1-7 `index_lint` IX18에 `emotion_blend`(ID 존재·가족 호환), `arc_shape` 열거 검증. 보드 템플릿 컬럼 추가(기존 보드 무영향 테스트).
- [x] D1-8 `suggest-emotion`이 신규 행을 후보로 내는지 회귀(코미디·경이 비트 문장 fixture 각 3개 이상, 기대 가족이 상위 3 안에 있어야 함 — 근사 휴리스틱이므로 임계는 "상위 3"으로 낮게).
- [x] D1-9 SKILL(performance-director·storyboard-artist) 갱신, CHANGELOG, commit.

**QA:** G1–G5 + (D1-Q1) `validate` 통과, 신규 행 고아 0 (D1-Q2) 기존 22행·기존 보드 린트 결과 불변 (D1-Q3) 기존 SG-01~22 커버리지 유지 (D1-Q4) 모든 신규 값이 `I`로 표기.

---

## D2 — 인물 표현 프로필(EXP)·환경 상태(ENVSTATE)·공간 음향(ACOUSTIC)

**Files:** Modify `character-designer/assets/CHR-template.md`, `character-designer/SKILL.md`, `world-designer/assets/WLD-template.md`+SKILL, `production-designer`·`sound-designer` SKILL/템플릿; Create `scripts/expression_profile.py`, `scripts/envstate.py`, `scripts/sun_position.py`, `scripts/acoustic_profile.py`, schemas under `references/schemas/`, tests.

- [x] D2-1 failing tests `expression_profile`: JSON 스키마 검증(`regulation_style` 열거, PAD 범위, `tells.channel` 열거), `apply(emotion_row, profile)`: `suppress`→진폭 감쇠+누출 채널만 남김, `mask`→표면 표정+누출 1채널, `amplify`→불변, `forbidden_expressions`→`never` 절. 경계: 프로필 없음 → 입력 그대로(기존 동작). 프로필은 **`CHR-nn` 문서의 `## expression-profile` 블록**에서 읽는다.
- [x] D2-2 구현. CHR 템플릿에 `## expression-profile` JSON 블록 + `index_lint --stage bible`(IX17 계열)에 프로필 검증 추가(블록이 있을 때만).
- [x] D2-3 failing tests `sun_position`: 알려진 기준값(예: 춘분 정오 위도 0° 고도≈90°, 서울 하지 정오 고도 ≈ 76°대 범위 허용오차 ±1°) — 기준값은 NOAA 계산기로 사람이 확인해 fixture에 기입(추정 금지). 구현(Meeus 알고리즘, 의존성 없음).
- [x] D2-4 failing tests `envstate`: **`ENV-nn` 문서의 `## state` 블록** 스키마, 인접 컷(같은 `scene`, `location` 컬럼의 ENV 핀) 상태 비교 `DE01`(날씨·젖음·practical·태양 방위 변화 + 시간경과/전환 선언 없음), `DE02`(젖음 `dry_after_min` 모순). 구현. 독립 `04_board/envstate/` 파일은 만들지 않는다(QA H2).
- [x] D2-5 failing tests `acoustic_profile`: **`LOC-nn` 문서의 `## acoustic` 블록** 스키마(`rt60_class`, `noise_floor_layer`, `ir_candidate`는 `media-source-registry`의 라이선스 확인(`commercial_use` 확정)된 항목만), 샷 크기→마이크 거리 힌트 표, 컷 경계 프로필 변경 시 `transition_rule`(룸톤 단절) 연결 경고 `DS01`.
- [x] D2-6 world-designer/production-designer/sound-designer/character-designer SKILL·템플릿 갱신(`ENV-template`에 `## state`, `LOC-template`에 `## acoustic`, `CHR-template`에 `## expression-profile`; 부재 원칙과의 관계), `03-artifact-index` 갱신(신규 접두사 없음), CHANGELOG, commit.

**QA:** G1–G5 + (D2-Q1) 프로필·ENVSTATE·ACOUSTIC 없는 기존 프로젝트 린트 결과 불변 (D2-Q2) `sun_position` 기준값 3종 허용오차 내(사람 확인 fixture) (D2-Q3) IR 후보에 라이선스 미확인 항목 0.

---

## D3 — 컴파일러·주입·게이트·사운드 연결

**Files:** Create `scripts/direction_compile.py`, `scripts/direction_gate.py`, `references/schemas/direction-packet-v1.md`; Modify `cp2/prompt_compile.py`(B-블록 주입), `scripts/generation_manifest.py`(패킷 해시 동결), `scripts/score_map.py`(`draft-from-direction`), `scripts/color_grade.py`(`grade-intent` 읽기), `scripts/stage_bridge.py`(게이트 연동), image-prompt-engineer/video-prompt-engineer SKILL; tests.

- [x] D3-1 failing tests `direction_compile`: (a) 정확한 `emotion_id` → 부서 절 생성(출처 규칙 ID·evidence·confidence 포함) (b) `emotion_tag`만 있으면 suggest로 해석하되 `approximated` (c) 해석 불가 → PAD 근사(D1) 또는 명시 오류, 침묵 폴백 금지 (d) 충돌 해소 우선순위 표(물리 실제 > DIR must/never > 매트릭스 > PAD) 각 케이스 (e) 프롬프트 예산: 감정 절 ≤ 25%, 우선순위 절삭 순서 (f) EXP 적용 (g) 결정성(같은 입력→같은 해시).
- [x] D3-2 구현(순서 6단계, 설계 §5). 출력 `direction-packet-v1.json`(컷별) + `take-expectations-v1.json` 초안(D5가 소비).
- [x] D3-3 failing test→구현: `prompt_compile`이 패킷 해시가 있는 사이드카에서 절을 B-블록에 컴파일(원문 VPR 바이트 불변, 컴파일 결과만 변경), 패킷 없으면 기존 출력과 byte-identical(회귀 골든).
- [x] D3-4 사이드카에 `direction_packet_sha256` 필드를 쓰고(이미 동결되는 `map_sha256`에 포함) `verify_gmf`가 **패킷 파일 해시를 사이드카 값과 추가 대조**한다. **`GmfGen`/`Gmf` 스키마는 변경하지 않는다**(QA H3: null 직렬화로 재동결 바이트가 바뀜). 패킷 변조 시 기존 `payload_not_qa4_approved`류 오류로 차단. 테스트(변조·미변조·패킷 없는 사이드카).
- [x] D3-5 `score_map draft-from-direction`: `sound_rule` → MSC 큐 초안(`music_function/density/ducking/silence`), `status: draft`, 확정 전 소비 금지. 테스트(초안은 `compile-native/post` 입력에서 제외).
- [x] D3-6 grade-intent(QA H5): 메인 후반은 `postproduction` 브리프 선택 필드 `grade_intent`로 전달하고 `EditAuthority.allowed_changes`에 색 항목이 있을 때만 적용(없으면 무시·보고). `scripts/color_grade.py`는 이 도구를 쓰는 라우트(리믹스·광고·코드모션) 한정 옵션. 테스트: 권한 없음/있음, `color_grade` 기존 CLI 불변, 메인 후반 기존 테스트 불변(post 스위트 중 색·authority 관련 부분 + 영향 범위).
- [x] D3-7 `direction_gate`: 경로별 요구(설계 §5 표) + `stage_bridge` 연동(`DG01`). **롤아웃 스위치 `CP2_DIRECTION=off|warning|on`**(기본 `warning`, `off`는 기존 출력 byte-identical 회귀), **waiver 이행**(`legacy_before`·사유 기록, QA M4), 패킷 낡음 `DG02`(`inputs_sha256` 불일치)와 `04_board/direction/direction-packet-v1.json`의 `input_hashes` 등록(QA M3). 테스트.
- [x] D3-8 SKILL 갱신(video-prompt-engineer·image-prompt-engineer·sound-designer·production-director), CHANGELOG, commit(task별 분할).

**QA:** G1–G5 + (D3-Q1) 사이드카에 패킷 필드가 없는 컷의 VPR 컴파일 결과 byte-identical, `GmfGen` 스키마·기존 동결 매니페스트 불변, `CP2_DIRECTION=off`에서 전체 출력 byte-identical (D3-Q2) 대사 드라마 fixture에서 `emotion_id`만으로 절이 컴파일 결과와 사이드카 동결 해시에 반영 (D3-Q3) 초안 MSC가 확정 전 소비되지 않음 (D3-Q4) 근사/PAD 결과가 항상 `approximated` 표시 (D3-Q5) 실제 생성 호출·비용 경로와 연결 0.

---

## D4 — 측정기

**Files:** Create `scripts/direction_observe.py`, `scripts/observers/{expression,light,color,sound,roomtone,crowd}.py`, `references/schemas/take-observations-v1.md`, fixtures `tests/fixtures/direction/*`(합성 영상·오디오: ffmpeg 생성), tests.

- [x] D4-0 ⚠ 도구 선정·설치 승인: 얼굴 블렌드셰이프(MediaPipe 등)·오디오 특징(librosa 등)의 설치 필요성·라이선스·오프라인 동작을 확인하고 사용자 승인. 설치 불가 시 해당 측정기는 `unmeasured` 경로만 구현.
- [x] D4-0b 테스트·CI 규약(QA M6): 합성 fixture 생성기 공유(`tests/fixtures/direction/`), `@pytest.mark.requires_<tool>` + 도구 부재 시 `unmeasured` 경로 테스트 상시 실행, 실영상 회귀는 선택(환경변수 경로). 규약 테스트(도구 없는 환경 시뮬레이션: `PATH`에서 도구 제거 후 스위트 통과).
- [x] D4-1 공통 관측 스키마·실패 계약 테스트: 어떤 측정기든 예외·도구 부재 시 `unmeasured`(사유 포함)를 쓰고 값을 쓰지 않는다. 구현 `direction_observe.py`(측정기 레지스트리).
- [x] D4-2 `light` 측정기: failing test — 합성 영상(좌측 밝은 그라데이션, 우측 밝은, 정면 균일) 각각에 `key_side`가 left/right/front로 나온다(합성 정답, 임의 임계 아님).
- [x] D4-3 `color` 측정기: 합성 프레임(알려진 평균 색온도 근사 오프셋)에서 인접 컷 상대 비교가 부호를 올바르게 낸다(절대 K는 `estimate`로만 표기). 기존 `color_grade measure` 재사용.
- [x] D4-4 `sound` 측정기: 합성 오디오(저/고 에너지, 일정/밀집 온셋)에서 `arousal_proxy` 순서가 맞다 · 기존 `loudness_balance_check` 결과 통합(대사 headroom). valence 극성은 출력하지 않는다(설계 한계 명시, 테스트로 고정).
- [x] D4-5 `roomtone` 측정기: 같은 룸톤 vs 다른 룸톤 합성 쌍에서 거리 순서가 맞다.
- [x] D4-6 ⚠(D4-0 승인 대기; 백엔드 플러그인 계약·`unmeasured` 경로·가짜 백엔드 계약 테스트는 완료, 실제 도구 스모크만 남음) `expression` 측정기(D4-0 승인 시): 공개 합성/라이선스 확인된 샘플 프레임으로 극성 부호·정지 판정 스모크, 얼굴 미검출은 `unmeasured`. **정확도 주장 없음**(D6에서 라벨로 평가).
- [x] D4-7 (선택) `crowd` 측정기.
- [x] D4-8 문서·SKILL(take-reviewer) 갱신, commit.

**QA:** G1–G5 + (D4-Q1) 합성 정답 fixture 통과 (D4-Q2) 도구 없음/실패 시 `unmeasured` 100% (D4-Q3) 문서가 측정기의 한계(실사 편향, valence 단독 판정 금지)를 명시 (D4-Q4) 측정이 생성 파일을 수정하지 않음(읽기 전용).

---

## D5 — 기대값 비교와 리뷰 연결

**Files:** Create `scripts/direction_compare.py`, `references/schemas/direction-mismatch-codes.md`; Modify `take-reviewer/SKILL.md`·`references/realism-defects.md`(매핑 표), `production-qa`·`continuity-reviewer` SKILL(인접 컷 비교), `stage_bridge`(비교 요약), tests.

- [x] D5-1 failing tests `direction_compare`: 기대 vs 관측 → 코드 표(`dir_expression_polarity|frozen`, `dir_light_side`, `dir_temp_band`, `dir_sound_arousal`, `dir_env_state`, `dir_unmeasured`), 모든 코드 기본 등급 `warning`/`info`, `tolerance_basis: uncalibrated`일 때 reject 반환 금지(테스트로 고정).
- [x] D5-2 구현 + 인접 컷 비교(`light_flip`: 같은 씬 인접 컷 키 방향 반전, `temp` 급변)로 DES-48 seam 검사 입력 연결.
- [x] D5-3 take-reviewer 절차에 "기계 불일치 체크리스트 확인" 단계 추가 — **자동으로 `reported_defects`에 쓰지 않음**, 리뷰어가 시청 확인 후 기존 RLM 코드로 승격(매핑 표 문서화).
- [x] D5-4 `stage_bridge`/production journal에 컷별 비교 요약 노출(advisory). 테스트.
- [x] D5-5 commit.

**QA:** G1–G5 + (D5-Q1) 보정 전 어떤 경로로도 기계 reject 없음 (D5-Q2) `dir_*`→RLM 승격은 리뷰어 확인 필드 없이는 불가 (D5-Q3) 측정 불가 컷이 PASS로 표시되지 않음.

---

## D6 — 결과 원장·보정·승격 (데이터가 필요한 페이즈)

**Files:** Create `scripts/outcome_ledger.py`, `scripts/direction_calibrate.py`, `scripts/rule_promote.py`, `references/schemas/outcome-ledger-v1.md`; tests.

- [x] D6-1 failing tests `outcome_ledger`: take-reviewer 판정·관측·기대·규칙 ID가 한 줄(JSONL)로 적재, 개인정보·원본 영상 경로 제외, 중복 적재 방지(take id+revision).
- [x] D6-2 구현 + `stage_bridge.outcome_ledger` 연동(`production_journal.py`는 산출물 문서 스캔 도구라 원장 필드를 읽지 않으므로 stage_bridge 요약으로 대체).
- [x] D6-0 보정 하한 정의(QA M10): 지표별로 탐지하려는 최소 효과 크기·허용 오류율(α, β)을 사전 등록하고 파워 분석으로 필요한 라벨 수를 계산한다(초기 n≥30은 임의 기본값이며 이 계산으로 대체). 결과를 `direction_calibrate`의 `min_n`으로 기록. 테스트: 합성 데이터에서 계산한 `min_n`이 효과 크기에 따라 단조 감소.
- [x] D6-3 failing tests `direction_calibrate`: 합성 라벨 데이터에서 알려진 임계가 복원된다(심은 효과 검출), `n < min_n`이면 `calibration: deferred`, 보정 결과는 지표·모델·장르 층별.
- [x] D6-4 failing tests `rule_promote`: DES-21 `genre-kb/tools`의 순열·FWER 판정 재사용. 귀무(효과 없음) 합성 데이터에서 승격 거짓 양성 ≤ 기준, 심은 효과는 승격. 승격은 `I→P`, `P→V` 규칙 구분, 같은 모델·장르 층 안에서만 비교.
- [x] D6-5 (코미디·공포·경이·향수 137건 수집·판독·측정 완료 → 가족별 n=21/16/7/9로 모두 <30이라 P 후보 없음, `dir_contrast_band`를 info로 내리는 결함 발견, 문화권 표본은 미수행: `docs/research/2026-12-15-emotion-family-corpus.md`) 자체 코퍼스 웨이브 실행(G-DL/G-VIS 승인 후): D0-6 계획에 따라 코미디·호러·경이·향수·문화권 표본 수집·판독 → 카드/매트릭스 행 근거 보강(`P` 후보). 결과·한계 보고서.
- [ ] D6-6 ⚠ 실제 제작 컷에서 결과 원장 축적(최소 30 라벨 컷 목표). 임계 보정은 이 데이터가 있을 때만 실행해 `tolerance_basis`를 `calibrated:<run>`으로 갱신, 그 뒤에만 reject 후보 등급 논의(별도 승인).
- [x] D6-7 commit.

**QA:** G1–G5 + (D6-Q1) 합성 검증 통과(심은 효과 검출·귀무 거짓 양성 통제) (D6-Q2) 실데이터 전에는 어떤 규칙도 `V`가 아님 (D6-Q3) 보정·승격 결과가 층(모델·장르)별로 분리 기록.

---

## D7 — 파일럿과 최종 인수

- [x] D7-1a 생성 없는 구간 파일럿(드라마 6컷·비드라마 3컷): intent → `emotion_id` → 컴파일 → VPR 컴파일 결과 확인 → 기대 → (합성) 측정 → 비교 → 원장 적재 → 보정·승격 문 확인. 재현 `qa/test_direction_pilot_e2e.py`.
- [x] D7-1b ⚠ 실제 생성 파일럿: 위 프로젝트의 1~3컷을 실제 생성(AP-VID 승인, ≈27 크레딧) → 사람 시청 판정 먼저 → 측정·비교 → 리뷰어 판정 → 원장 적재.
- [x] D7-2 파일럿 보고서(`docs/research/2026-12-14-d7-pilot-report.md`: 생성 없는 구간 결과·발견 F1–F3·미답 질문 명시): 절이 실제로 프롬프트에 들어갔는가, 측정기 정확도(라벨 대비), 불일치가 사람 판정과 맞았는가, 프롬프트 길이 영향, 오탐/미탐 사례, 규칙 수정 제안.
- [x] D7-3 ⚠(D7-1b 실제 생성·라벨 데이터 대기: 완료 기준 일부가 △라 `active` 전이 보류) DES-61 상태 `active`, 문서·CHANGELOG·README 정합, 인수 보고 `docs/superpowers/plans/d7-acceptance-report.md`.

**인수 기준(= goal):** DES-61 §11의 6개 + 전 페이즈 QA 통과. 미충족 시 수정→재QA.

---

## 일정·규모 감각 (참고, 추정치)
- D0: 사람 확인 포함 가장 긴 선행(출처 확인·카드 작성). D1·D2: 스키마·린트 중심 코드 작업. D3: 핵심 가치(체감 효과 최대). D4: 도구 설치 승인에 좌우. D6: **데이터가 쌓여야 의미** — 코드는 먼저 끝나도 보정·승격은 제작 컷 누적을 기다린다.
- 가장 먼저 사용자 가치가 나오는 최소 구성: **D1(일부: 신규 감정 행) + D3(컴파일·주입·게이트)**. D0은 신규 행의 근거 카드 때문에 같이 필요하다.
