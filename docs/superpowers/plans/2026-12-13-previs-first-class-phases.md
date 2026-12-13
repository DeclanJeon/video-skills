# previs 정식 클립화 · provider-neutral · 자동 플래너 — 페이즈별 작업지시서

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (권장) 또는 superpowers:executing-plans. Steps는 체크박스(`- [ ]`). 설계 정본: `video-preproduction-skills/docs/design/60-previs-first-class-clip-and-provider-neutral-motion-transfer.md` (DES-60).

**Goal:** previs 컷이 요청 없이 자동 판정되고(D1), 정식 production clip으로 최종 타임라인까지 도달하며(D2), 프로바이더 호출이 어댑터 뒤로 격리된다(D3).
**Tech:** Python 3.12, pydantic frozen models(production/post), pytest, YAML/JSON 계약. Repo: `video-skills/`.
**진행 규칙(사용자 지정):** 페이즈 작업 완료 → 페이즈 QA → 문제 없으면 다음 페이즈 배치. QA 후 수정사항은 수정 후 재QA. 전 페이즈 완료 = goal. 커밋은 페이즈 내 task 단위.
**공통 QA 게이트(모든 페이즈 종료 시):** (G1) 신규+기존 테스트 전량 통과 (G2) 해당 페이즈 신규 린트/계약 통과 (G3) 문서·CHANGELOG·`skill-descriptions.json` 일치 (G4) 독립 리뷰(서브에이전트 가능 시; 불가 시 불가 사실 보고) (G5) 변경 파일 목록이 페이즈 범위 내.
**주의:** 작업 시작 시 워킹트리에 이미 있는 비관련 수정(2026-12-13 착수 시점 `git status`: README.md, 세 패키지 `manifest.json`/`pyproject.toml`, `video-preproduction-skills/CHANGELOG.md`, post `current-test-scope.json` — 다른 작업의 수정일 수 있으므로 P0-1에서 `git diff --stat`로 출처 확인 후 분리, CHANGELOG는 hunk 단위로만 추가)은 건드리거나 커밋에 섞지 않는다.

---

## P0 — 계약 고정: 실패하는 테스트 + 사실 확인 spike

**목적:** 설계가 가정한 사실을 코드로 확인하고, D2 단절을 *재현하는 실패 테스트*로 고정한다. 구현 없음.

**Files:** Create `qa/test_previs_p0_contract.py`(루트 qa 위치는 기존 `qa/test_w16_pipeline_fixes.py` 규약 확인 후 동일 위치), `docs/superpowers/plans/p0-spike-notes.md`.

- [x] P0-1 기존 테스트 베이스라인 실행·기록(전량 pass/fail 수). 실패가 있으면 기존 결함으로 분리 기록.
- [x] P0-2 spike A: `production/bindings.py`가 `clip.assets` 바인딩에서 `modality="video"`, `role="camera_motion"`을 허용하는지 최소 재현 테스트로 확인. 결과를 spike-notes에 기록(허용/거부+거부 지점 라인).
- [x] P0-3 spike B: `Capability.mode == "video_edit"` + `mode_reference_caps.video_edit`가 `build_prepared` 전 구간에서 통과 가능한지(영상1+이미지N) 확인.
- [x] P0-4 spike C: 모델 facts 중 `mode_reference_caps.video_edit`가 `verified`인 모델 수/목록, `endpoint` 필드 존재 여부 조사·기록.
- [x] P0-5 spike D: PBG02는 GEN 패킷 단위 규칙(`cp2/prompt_batch.py`)이라 변경 불필요. `non_packet_cuts` 의존 단언은 `qa/test_w16_pipeline_fixes.py` 4곳(P1에서 교체).
- [x] P0-6 (②③ handoff/post 수준은 체인 fixture가 P1/P2에서 생기므로 해당 페이즈 첫 failing test로 이월; P0는 projection 수준 2개 pin) 실패 테스트 작성(현재 FAIL이어야 함, `xfail(strict=True)` 사용): ① ready previs 컷이 production state `batch.clips`에 존재 ② handoff selections에 포함 ③ post intake `sources`에 포함 ④ previs 컷 대사가 source map `cut_records.dialogue`에 유지. 실행해 *의도한 이유로* 실패함을 확인.
- [x] P0-7 gflow 결합 인벤토리 `rg -n "gflow" video-preproduction-skills/scripts scripts` 결과를 spike-notes에 모듈별 분류(이동 대상/문서/테스트).
- [x] P0-8 commit: `test(previs): pin handoff gap with strict xfail and record spike findings`

**QA 게이트:** 공통 G1,G5 + (P0-Q1) 모든 spike 항목에 확정 사실이 기록됨 (P0-Q2) xfail이 설계 결함 이유로만 실패. spike 결과가 DES-60 §4.1/§10 가정과 다르면 **DES-60 수정 후 사용자에게 보고**하고 P1 진행.

---

## P1 — previs 정식 클립화 (projection·GMF·production 쪽)

**해결:** D2(전반). P0 정정(DES-60 §4.2) 반영: Clip은 GMF→`compile_state`에서 나오므로 previs를 **단일 컷 독립 GEN(`PV-<cut>`)** 으로 GMF에 등재한다. PBG02는 변경하지 않는다.
**Files:**
- Modify `scripts/project_pre_to_pro.py`(previs 컷 projection, `non_packet_cuts` 정리)
- Modify `scripts/generation_manifest.py`(`freeze_gmf`에 PV GEN 등재, `compile_state` edit_order 병합·joins)
- Create `video-preproduction-skills/scripts/previs_v2v/gen_sidecar.py`(번들→합성 sidecar/refplan), `previs_import.py`(마이그레이션)
- Modify `video-production-skills/production/bindings.py`(`generation_mode`↔`Capability.mode` 검사만)
- Tests: `qa/test_w16_pipeline_fixes.py`(previs non_packet 단언 교체), `qa/test_generation_manifest.py`(PV GEN 케이스), 신규 `qa/test_previs_pv_gen.py`
- Docs: 루트 `references/phase-contract.md`(114-116), DES-39 §8(구현 상태 반영), CHANGELOG

- [ ] P1-1 failing test: `gen_sidecar.build(bundle)`가 `compile_state`가 읽는 형식(side["shots"], refplan["elements"])을 만든다(plate=camera_motion/reference, 슬롯 이미지=reference, cut 1개, 길이=plate 길이).
- [ ] P1-2 구현 `gen_sidecar`(순수 함수 + 파일 쓰기 분리). 통과.
- [ ] P1-3 failing test: previs 컷의 shot/panel/dialogue/cue가 production-input·coverage에 포함되고 `cut_records`에 previs 해시 메타가 있다.
- [ ] P1-4 `project_pre_to_pro`: `continue` 분기 제거, previs 컷 일반 projection. `non_packet_cuts`에는 still_motion만. 기존 `previs_clip` 레코드(`_previs_clip_record`)는 `cut_records[].previs`로 이동·호환 유지.
- [ ] P1-5 failing test → 구현: `freeze_gmf`가 BN 통과 번들마다 `PV-<cut>` GmfGen 등재(해시 동결), 번들 없음/BN 실패는 `pending_previs_bundle`/`blocked`로 보고하고 PV GEN을 만들지 않음.
- [ ] P1-6 failing test → 구현: `compile_state`가 PV→Clip, edit_order를 board t_start 순으로 병합, joins 인접 쌍. **GEN만 있는 배치의 state가 변경 전과 byte-identical**인 회귀 테스트 포함.
- [ ] P1-7 `bindings.prepare_request`에 `provider_params.generation_mode` ↔ `capability.mode` 불일치 `ContractError("mode")` + 테스트(기존 clip은 generation_mode 없음 → 검사 생략).
- [ ] P1-8 production 체인 테스트: PV clip prepare(GMF enforce 포함)→fake attempt/take→selection→`build_handoff` 통과. P0 xfail ①② 해제.
- [ ] P1-9 `previs_import`(마이그레이션): 매니페스트 → `Take(origin="approved_reuse")`. QA PASS·해시 일치·시각 QA 증거 3중 충족 시만, 부정 3종 각각 테스트.
- [ ] P1-10 기존 테스트 교체(`test_w16_02` 등: previs 컷이 `cuts`에 포함됨), CHANGELOG/phase-contract/DES-39 갱신.
- [ ] P1-11 commit(task 단위 분할).

**QA 게이트:** G1–G5 + (P1-Q1) GEN-only 프로젝트의 GMF/state/source-map 해시 불변 (P1-Q2) previs 샘플에서 dialogue 누락 0 (P1-Q3) import 부정 3종 차단 (P1-Q4) `rg non_packet_cuts` previs 소비 잔존 0 (P1-Q5) PBG02 테스트 무변경 통과.

---

## P2 — 후반 소비 연결 (post 쪽)

**해결:** D2(후반). **Files:** Modify `scripts/project_pro_to_post.py`, `video-postproduction-skills/postproduction/intake_models.py`(`SourceCaps.provenance` 선택 필드), intake 구성부, postproduction 테스트; docs 갱신.

- [ ] P2-1 failing test: previs 출처 take가 포함된 handoff fixture → `PostIntake.sources`에 포함, 순서=`edit_order`, 핸들·오디오 경로 일반 컷과 동일.
- [ ] P2-2 `project_pro_to_post`: `cut_records` 대사/cue/audio_path를 previs 컷에도 적용. 테스트.
- [ ] P2-3 `SourceCaps.provenance` 선택 필드(기본 None, 직렬화 시 생략, 기존 해시 불변 테스트).
- [ ] P2-4 post QA 리포트에 출처 표기(previs_v2v) — 표시만, 판정 규칙 변경 없음. 테스트.
- [ ] P2-5 P0 xfail ③④ 해제, 전체 post 회귀 실행.
- [ ] P2-6 commit: `feat(post): consume previs clips through the normal handoff`

**QA 게이트:** G1–G5 + (P2-Q1) previs 포함/미포함 두 handoff 모두 intake 성공 (P2-Q2) 기존 post fixture의 `IntakeRequest` 직렬화 바이트 불변 (P2-Q3) 최종 편집 타임라인에 previs 클립 존재(테스트로 증명).

---

## P3 — gflow 격리: MotionTransferAdapter

**해결:** D3. **Files:** Create `previs_v2v/motion_transfer.py`(요청/영수증/Protocol/compat/`scrub`), `previs_v2v/hosts/{__init__,gflow,fake}.py`, `previs_v2v/adapter_contract_tests.py`; Modify `pipeline.py`(얇은 래퍼화), `bundle.py`(SLOT_CAP→caps, 프롬프트 직렬화 분리), 이동 `gflow_runner.py`→`hosts/gflow.py`(shim 한 릴리스 유지 후 제거), model-facts `endpoint` 데이터(gflow 호스트값: ref 상한 5, aspects, gap 600, single_line), 문서 DES-35/39/47 갱신.

**순서(동작 변경과 코드 이동 분리):**
- [ ] P3-1 골든 스냅샷 테스트: 현행 `build_edit_command`/`build_i2v_command`/`classify`/`resolve_model`/`spacing_wait`/`submit` 출력(고정 입력) 저장. 현 코드에서 PASS.
- [ ] P3-2 `motion_transfer.py` 데이터 클래스 + Protocol + `get_adapter` + 계약 테스트 스위트 작성(fake 대상으로 FAIL→구현→PASS).
- [ ] P3-3 `hosts/gflow.py`로 코드 이동(내용 변경 금지), `gflow_runner.py`는 re-export shim. P3-1 골든 PASS 유지. commit(이동만).
- [ ] P3-4 gflow 호스트 제약을 데이터화: `HostCapabilities`를 model-facts `endpoint`에서 로드. 값 부재 시 gflow 기본값 대신 `unsupported`가 아니라 *명시적 기본(문서화된 현행값)+WARN* — 기존 프로젝트 동작 유지. 테스트.
- [ ] P3-5 `bundle`: `SLOT_CAP` 제거 → `mode_reference_caps.video_edit` 사용(미검증 시 5 + `slot_cap_source="default_unverified"` 기록). 프롬프트 직렬화 `render_prompt`를 어댑터로 이동, BN-P 줄바꿈 린트를 호스트 플래그 분기. 테스트.
- [ ] P3-6 `pipeline._stage_v2v/_stage_i2v`를 어댑터 호출 래퍼로 교체(`preflight`도 어댑터 `preflight()`), `credit` 게이트는 어댑터 앞 core에 유지. 골든 + 기존 `test_w16` 통과.
- [ ] P3-7 `fake` 어댑터로 plate→bundle→v2v(성공/BLOCKED/FAIL/recover 4경로)→qa→handoff 파이프라인 테스트. 어댑터 NativeCall→`audit_native` 대조 테스트(변조 시 차단).
- [ ] P3-8 `rg -n "gflow" previs_v2v scripts` 게이트 테스트: 허용 목록(`hosts/gflow.py`, 문서, 테스트, endpoint 데이터) 밖 출현 시 FAIL. shim 제거.
- [ ] P3-9 commit들(이동 / 데이터화 / 파이프라인 교체 분리).

**QA 게이트:** G1–G5 + (P3-Q1) 골든 byte-identical (P3-Q2) 계약 스위트가 fake·gflow 모두 통과 (P3-Q3) `rg gflow` 게이트 PASS (P3-Q4) 미등록 호스트 지정 시 `unsupported` 명시 실패(침묵 폴백 없음) (P3-Q5) 어댑터를 우회한 크레딧/동의 자동 통과 경로 0 (P3-Q6) 실제 gflow 실행은 사용자 승인 하 *드라이런(--stage v2v 명령 생성까지)* 확인.

---

## P4 — 자동 previs 플래너 + 오케스트레이션

**해결:** D1. **Files:** Create `previs_v2v/planner.py`, `previs_v2v/spec_draft.py`, `references/previs-planner-weights.yaml`, `scripts/apply_previs_plan.py`, schema `previs-plan/1`; Modify `scripts/stage_bridge.py`(`previs_plan`, strict findings 2종), `production-director/SKILL.md`, `cinematographer/SKILL.md`, `action-director` 및 오케스트레이터 SKILL, `skill-descriptions.json`, DES-35 §1(“옵트인” 문구를 “구조화 판정 → 기록”으로 갱신), 루트 `references/prerequisites.md`(Blender 잔재 제거).

- [ ] P4-1 failing tests: 판정 표(M0–M4 × tier × 모델 능력 유무) 전 조합(≥20 케이스) — `required/recommended/risk_review/not_needed/unsupported` 기대값 표로 정의.
- [ ] P4-2 `planner.plan_cut` 구현(§5.2). `classify_motion` 변경 금지(재사용). 근거·입력·능력 스냅샷 기록. 결정성 테스트(동일 입력→동일 `plan_sha256`).
- [ ] P4-3 `unsupported` 시 `route_project_models` 재사용해 대안 제안(`compat` 공용 함수). 테스트.
- [ ] P4-4 `spec_draft`: 렉시콘 수치+공간 앵커 → `CAM-nn@v1` draft / 불가 시 `requires`. draft는 `previs_ref` 기록 불가(확정은 cinematographer) 테스트.
- [ ] P4-5 `apply_previs_plan.py`: `board_patch` 적용기(감독 전용 단일 기록자, dry-run 기본, 변경 diff 출력, 원장/lint 통과 확인). 테스트.
- [ ] P4-6 `stage_bridge` 연동: `previs_plan`, `previs_required_unplanned`, `previs_unsupported`. 기존 `previs_candidates` 호환 유지 후 deprecate 주석. 테스트.
- [ ] P4-7 SKILL/문서 갱신(자동·비자동 경계 표, 승인 경계 AP-VID, M3 위험 수용). `skill-descriptions.json` 동기화 + 해당 린트.
- [ ] P4-8 `prerequisites.md` Blender 잔재 정리(DES-35와 일치) + 린트.
- [ ] P4-9 commit들.

**QA 게이트:** G1–G5 + (P4-Q1) 판정 표 전 케이스 PASS (P4-Q2) previs를 말하지 않은 fixture 프로젝트에서 플래너가 required/recommended 컷을 제안하고 `apply`(dry-run→apply)로 보드·린트 PASS (P4-Q3) M3은 어떤 경로로도 자동 적용되지 않음 (P4-Q4) 유료 실행 경로에 플래너 호출 직접 연결 0 (P4-Q5) 가중치/θ 파일 외 하드코딩 상수 0.

---

## P5 — 수직 슬라이스 E2E + 최종 인수

**Files:** Create `qa/test_previs_e2e_vertical_slice.py`, `docs/superpowers/plans/p5-acceptance-report.md`.

- [ ] P5-1 E2E(fake 어댑터): fixture 프로젝트(액션 컷 포함, previs 미지시) → `stage_bridge` 플래너 판정 → apply → plate(Three.js 또는 BoneDry 가용 시) → bundle+QA4 → project_pre_to_pro → production prepare → fake 제출 → take/selection → handoff → project_pro_to_post → intake → 타임라인에 컷 존재·대사 유지.
- [ ] P5-2 부정 경로: 능력 없음→`unsupported`; 번들 해시 변조→차단; 크레딧 미승인→제출 안 됨; M3 위험 미수용→차단.
- [ ] P5-3 DES-60 상태를 `active`로, DES-35/39 교차 참조·CHANGELOG·README 목차 갱신, `docs/design` 인덱스 정합 린트.
- [ ] P5-4 전체 테스트 스위트 + 모든 린트 실행, 결과를 acceptance-report에 첨부.
- [ ] P5-5 사용자 승인 하 **실제 1컷 유료 검증**(별도 승인 항목): 어댑터 gflow로 1컷 제출→qa→handoff→post 타임라인 확인. 승인 없으면 보류로 기록(goal은 fake E2E까지로 충족, 실작품 효과 검증은 후속).
- [ ] P5-6 second-brain 세션 로그·lesson 기록.

**QA/인수 게이트(= goal):** DES-60 §12의 4개 기준 전부 + 전 페이즈 QA 통과 보고. 미충족 항목이 있으면 수정→재QA.
