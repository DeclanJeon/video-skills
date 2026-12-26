# DES-104 작업지시서 및 마스터 할 일 목록 — 입체 캐릭터 · 공용 보이스 · 에피소드 에셋 감사 · 범용 연재 서사 엔진

- **작성일:** 2026-12-26
- **설계 정본:** [DES-104](../../video-preproduction-skills/docs/design/104-character-persona-portable-voice-episode-assets-and-serial-narrative-engine.md)
- **연계 활성 계약:** [DES-100](../../video-preproduction-skills/docs/design/100-frame-driven-rough-preprod-mode.md) (`active`, r3) · [DES-101](../../video-preproduction-skills/docs/design/101-cinematic-acting-subbeats-facs-and-vocal-dynamics.md) (`active`) · [DES-102](../../video-preproduction-skills/docs/design/102-acting-knowledge-dbs-auto-planner-and-model-fit-qa.md) (`active`, r2) · [DES-103](../../video-preproduction-skills/docs/design/103-three-checkpoint-autonomy-and-end-to-end-wiring.md) (`active`)

---

## 0. 선행 설계 반영 현황 (완료 완료분 — 재작업 불필요)

| 설계 | 상태 | 핵심 반영 내용 |
|---|---|---|
| `DES-100` (r3) | `active` | 러프 프리 모드(`frame_driven` 기본), 10열 러프 보드, `rough_board_anchors.py` (`build`/`fill`), 프로덕션 `frame_lock.py` (`FD01`–`FD04` SHA 잠금) |
| `DES-101` | `active` | 2–5초 `acting_sub_beats`, FACS AU 이중 표기, 무발화 리스너 L-Cut, 보컬 강세·절제 가드 |
| `DES-102` (r2 + 실전 5결함 수정) | `active` | 5대 이중언어 DB(34감정·3단계 강도, 12아크, 8리스너, 보컬 사전, 6절제 프리셋), `acting_planner.py`, `model_fit.py`, `AD01`–`AD08`, 시간순 대사 인터리빙·Seedance SFX/언어 정합·네거티브 중복 제거 |
| `DES-103` | `active` | 3대 체크포인트 자율 제작(`autonomy_mode: "checkpoint_3"`), `checkpoint_report.py`(`pre`/`pro`/`post` + 국소 롤백 `impact`), `accept_take → extract_clean_tail_frame → frame_lock` 자동 체이닝, 통합 크레딧 승인(`approve-bundle`), 예산 `1.3x`·연속 2컷 재시도 서킷 브레이커 |

---

## 1. DES-104 작업지시서 (W1 – W7)

| # | 작업명 | 대상 파일 (신규 / 수정) | 구현 상세 | 완료 기준 |
|---|---|---|---|---|
| **W1** | **입체 캐릭터 페르소나 스키마 & 린터 (`CP01`–`CP04`)** | `video-preproduction-skills/character-designer/assets/CHR-template.md` (수정)<br>`video-preproduction-skills/character-designer/SKILL.md` (수정)<br>`video-preproduction-skills/scripts/character_persona_lint.py` (신규) | `CHR-nn.md`에 `## persona-architecture` JSON 섹션(`surface_mask`, `true_core`, `internal_paradox`, `lineage_secrets`, `state_variants`, `chemistry_tracks`) 추가. `character_persona_lint.py check --project <ROOT> --json`으로 `CP01`–`CP04` 검증 및 구 `CHR` 하위 호환 유지 | 평면 주연·변장 이미지 누락·미연결 혈통 비밀·관계 정체를 `CP01`–`CP04`로 정확히 검출, 기존 `CHR` 0 regression |
| **W2** | **프로바이더 공용 보이스 디자인 스키마 & 4대 프로바이더 컴파일러 (`VD01`–`VD04`)** | `video-preproduction-skills/sound-designer/references/voice-design.md` (수정)<br>`video-preproduction-skills/sound-designer/assets/VOC-voice-design-template.json` (신규)<br>`video-preproduction-skills/scripts/voice_design_compiler.py` (신규)<br>`video-preproduction-skills/scripts/acting_planner.py` (수정) | `02_bible/voices/VOC-nn.voice-design.json` (`voice-design/1`) 스키마 및 린트(`VD01`–`VD04`) 구현. `compile --provider elevenlabs\|fish_audio\|typecast\|native_video\|all`로 ElevenLabs `creative_design_voice`(영문 description + 100자+ sample_text), Fish Audio 시드, Typecast 프리셋, Seedance/Veo/Kling Native 보컬 앵커 자동 생성. `acting_planner.py`가 `VOC-nn.voice-design.json` 음색을 최우선 로드하도록 연결 | 단일 `VOC-01.voice-design.json`에서 4대 프로바이더 출력 정상 컴파일 + 화자 F0 충돌(`VD03`) 및 실존 인물 모방(`VD04`) 차단 |
| **W3** | **에피소드 전수 에셋 추출 · 시즌 바이블 상속 · 검수 게이트 (`EA01`–`EA05`)** | `video-preproduction-skills/scripts/episode_asset_audit.py` (신규)<br>`video-preproduction-skills/scripts/cp2/stage_gate.py` (수정) | `scan`/`reconcile`/`audit` CLI 구현: `epNN/01_story/SCR.md` + `CHR#state_variants`에서 등장 인물·외형 변형·장소·소품·보이스 전수 추출 → `00_season_bible` 상속분 vs `epNN` 신규분 분리 → `bible-inventory.json` 누락·기준 이미지 부재·SHA 드리프트·시각 QA 미통과(`EA01`–`EA05`) 감사 | 대본에 등장한 신규 소품/장소/변장 변형 누락 시 `EA01`–`EA03` 검출, `00_season_bible` 드리프트 `EA04` 검출 |
| **W4** | **범용 연재 떡밥 · 점진 회수 · 도미노 꼬리물기 서사 엔진 (`NA01`–`NA10`)** | `video-preproduction-skills/scripts/narrative_arc_engine.py` (신규)<br>`video-preproduction-skills/story-writer/references/serial-narrative-blueprint.md` (신규)<br>`video-preproduction-skills/story-writer/SKILL.md` (수정)<br>`scripts/series_bible.py` (수정) | `series-narrative-graph.json` (`series-narrative-graph/1`) 스캐폴더(`scaffold`), 검증기(`check`), 정주행 채점기(`score`, 0–100 `binge_score`) 구현: 3계층 떡밥(`short`/`mid`/`long`) + `clue_beats` 방치 탐지(`NA02`), 미회수/무근거 회수(`NA03`), 사건→음모 수렴 DAG(`NA04`), 도미노 훅(`payoff → unintended_fallout → next_ep_trigger`, `NA05`), 호기심 밀도 2–4 밴드(`NA06`/`NA07`), 4자 지식 비대칭(`NA08`), 관계 온도 진화(`NA09`). `series_bible.py check`와 연동 | *약사의 혼잣말*형 다층 연재 그래프 및 현대 스릴러/판타지 샘플 모두에서 `NA01`–`NA10` 정확 작동, 취약 회차 자동 지적 |
| **W5** | **`CP-PRE` 체크포인트 · `stage_bridge` · 린트 레지스트리 · 오케스트레이터 통합** | `scripts/checkpoint_report.py` (수정)<br>`scripts/stage_bridge.py` (수정)<br>`references/lint-code-registry.csv` (수정)<br>`SKILL.md` (수정) | `CP-PRE` 체크포인트 카드에 `CP`/`VD`/`EA`/`NA` 실측 점수·에셋 누락 0건 여부·`binge_score`·보이스 디자인 커버리지 자동 포함. `stage_bridge.py`의 `P1`/`P2`/`P4` 필수 명령에 연결. `lint-code-registry.csv`에 `CP01`–`CP04`, `VD01`–`VD04`, `EA01`–`EA05`, `NA01`–`NA10` 23개 코드 정식 등록 | `lint_code_registry.py check` 0 error, `checkpoint_report.py --phase pre`에 4대 축 실측 블록 출력 |
| **W6** | **단위·통합 테스트 & 2장르 실전 시뮬레이션 검증** | `video-preproduction-skills/tests/test_des104_persona_voice_assets_narrative.py` (신규) | ① 입체 캐릭터 `CP01`–`CP04` ② 공용 보이스 4대 프로바이더 컴파일 + `VD01`–`VD04` ③ 시즌 상속 + 에피소드 전수 에셋 감사 `EA01`–`EA05` ④ 2개 이질 장르(궁중 미스터리 6화 + 현대 SF 스릴러 6화) `series-narrative-graph.json` 기반 `NA01`–`NA10` 및 `binge_score` 실전 검증 ⑤ `CP-PRE` 체크포인트 통합 검증 | 신규 테스트 전량 통과 + 기존 `DES-100..103`·`story_lint`·`serial_lint`·`stage_bridge` 회귀 0건 |
| **W7** | **거버넌스 검증 · 승격 · 커밋/푸시 · Second Brain 기록** | `video-preproduction-skills/docs/design/104-*.md` (상태 `active`)<br>`docs/qa/2026-12-26-des104-acceptance-report.md` (신규)<br>`video-preproduction-skills/docs/design/STATUS.md` (자동 갱신) | `design_doc_status_check.py index && check`, `lint_code_registry.py check`, `check_md_links.py` 0 error 확인 → 커밋·`origin/main` 푸시 → `second-brain` 세션 로그 기록 | 거버넌스 0 error, `HEAD == origin/main` |

---

## 2. 실행 전 점검 체크리스트 (사용자 확인 항목)

- [ ] **우선순위 순서 확인:** `W1(캐릭터 페르소나)` → `W2(공용 보이스)` → `W3(에피소드 에셋 감사)` → `W4(연재 떡밥/꼬리물기 엔진)` → `W5(CP-PRE·브릿지 통합)` → `W6(테스트)` → `W7(승격·푸시)` 순서로 일괄 진행할지 여부
- [ ] **엄격도 기본 정책:** 신규 `CP`/`VD`/`EA`/`NA` 중 `VD01`·`VD04`·`EA01`·`EA02`·`NA01`은 `error`(차단), 서사 창작성 판단 영역(`CP01`–`CP04`, `NA02`–`NA10`)은 `warning` + `binge_score` 리포트로 유지해 창작 자유도와 구조적 완성도를 동시에 확보
- [ ] **단편(1화 완결) vs 연재(2화 이상) 분기:** 단편은 `W1`(페르소나)·`W2`(보이스)·`W3`(에셋 감사)만 적용하고, `W4`(연재 서사 그래프 `NA01`–`NA10`)는 `serial == True`(2화 이상 시리즈)일 때만 자동 활성화
