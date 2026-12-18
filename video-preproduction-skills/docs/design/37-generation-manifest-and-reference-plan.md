# 37 — 생성 입력 동결: Reference Plan · Generation Manifest · 프로덕션 가드

- 문서 ID: `DES-37` · 상태: `active-r3` (2026-12-05, 구현됨, §8, 전체 체인 리허설 §10). r3: 리허설에서 찾은 결함 3건 수정. r2: DES-36 병합 뒤 후속 반영(RP7, `credit_gate` 직접 결속, 래치 조기 기록, `stage_bridge` 게이트)
- 근거: [프로덕션 점검 기록](../../../docs/superpowers/specs/2026-12-05-production-prompt-asset-closure-and-music-routing-review.md) G-01~G-07 · 연계: [DES-07](07-video-prompt-spec.md) · [DES-28 D2](28-generation-output-constraints.md) · 프로덕션 [02 §3](../../../video-production-skills/docs/design/02-reference-continuity.md)

## 1. 문제

- 프리가 닫은 재료가 프로덕션에서 **어떻게 모델에 전달되는지**(업로드 참조 / 프롬프트 문장 / 모델 자율)는 프리에서 정해지지 않았다. 슬롯이 모자라면 프로덕션이 임기응변으로 강등하거나, 빠진 에셋을 크레딧을 써서 새로 만들 수 있었다.
- QA4가 승인한 VPR 바이트와 프로덕션 `clip.prompt` 핀을 잇는 기계 연결이 없었다(`production/`은 VPR·사이드카를 모른다).
- 크레딧 승인은 VPR **개수**에만 묶여 있었다.

## 2. 원칙

1. 전달 방식은 **프리에서** 정한다. 프로덕션은 바꾸지 못한다.
2. 프로덕션은 프리 QA4를 통과한 **바이트**만 보낸다. 같은 ID라도 바이트가 다르면 다른 에셋이다.
3. 막히면 생성으로 메우지 않고 소유 부서로 돌려보낸다(`return_to_pre`). 예외는 §6.
4. "없으면 모델이 표현"은 허용이다. 단, 프리에서 이유와 함께 `model_native`로 승인된 요소에 한한다(승인 없는 우회는 프로덕션 [05 D07](../../../video-production-skills/docs/design/05-validation-decisions.md)이 계속 금지).

## 3. Reference Plan (`VPR-nn.refplan.json`)

`video-prompt-engineer`가 GEN마다 쓰고 [`refplan_check.py`](../../scripts/refplan_check.py)가 검사한다. 양식: [refplan-template.json](../../video-prompt-engineer/assets/refplan-template.json).

| `delivery` | 뜻 | 필수 필드 |
|---|---|---|
| `reference` | 자산을 네이티브 참조로 업로드 | `asset`, `role`, `imports`, `excludes` |
| `text_anchor` | 정본 섹션 문장을 프롬프트 블록에 **그대로** | `text_block`(B1–B6), `reason`, `design`에 `#섹션` |
| `model_native` | 자산 없이 모델이 서술로 표현 | `reason` |
| `not_applicable` | 이 컷에 없음 | `reason` |

역할 어휘는 `cp2/references.py`의 `ROLES`에 `costume_ref`·`set_ref`·`env_ref`·`audio_ambience_ref`를 더했다. 음성 역할(`voice_sample`·`speech_video`)은 사이드카 `voice_references`의 어휘라 `ROLES`가 아니라 refplan에서만 합쳐 허용한다(L28이 `references[]`에 음성 역할을 허용하지 않도록).

| 규칙 | 검사 | 차단 |
|---|---|---|
| RP0 | 구조·어휘·`slot_budget` 정수 | ● |
| RP1 | GEN 컷의 인덱스 재료(`characters_visible`·`wardrobe`·`location`·`props`·`lighting`·`voice`·`voice_ref`·`ambience`·`sfx`)가 모두 한 행에 매핑. `MUS`는 `not_applicable`로만 | ● |
| RP2 | `text_anchor` 문장이 정본 섹션(`#anchor`/`#prompt` 등)과 문자 단위 동일(공백 정규화) | ● (프로젝트·프롬프트 없으면 미검증) |
| RP8 | 보드 패널마다 `panel_plan` 결정(DES-49) | ● |
| RP9 | `uploads` 제출 순서 동결·슬롯 일치(DES-49) | ● |
| RP3 | 모달리티별 `reference` 수(+사이드카 `attach: prev_*` 슬롯) ≤ `slot_budget` ≤ 검증된 `mode_reference_caps` | ● (캡 미검증이면 미검증) |
| RP4 | `CHR`·`LOC`·`SET`, `hero: true` PRP, **보드의 2개 이상 컷에 나오는 반복 PRP**는 `reference`여야 함. 반복 소품은 `hero` 표시가 없어도 자동으로 잠긴다(상품권처럼 여러 컷·여러 GEN에 나오는 소품을 모델이 매번 새로 상상해 클립마다 모양이 달라진 사고의 재발 방지). 예외는 현재 `RUL`(`rul_exception`) | ● |
| RP5 | `reference` 자산이 원장에 현재 등록·해시 일치 | ● |
| RP6 | 사이드카 `references`/`voice_references`와 plan의 `reference` 집합·role·imports·excludes 일치 | ● |
| RP7 | CHR·WRD 요소는 정본 섹션(`#anchor`/`#prompt`)을 핀하고, **참조 이미지를 붙였더라도** 그 문장이 프롬프트 B3(또는 `text_block`)에 그대로 있어야 함 | ● (프로젝트·프롬프트 없으면 미검증) |

RP4가 DES-28 D2의 `ref_unlocked`의 기계 검사다(문서에만 있던 규칙). 슬롯이 부족하면 강등하지 않고 **GEN을 컷 경계에서 나누거나 모델·모드를 바꾼다**.

## 4. Generation Manifest (`generation-manifest-v1.json`)

`scripts/generation_manifest.py freeze`가 QA4 직후 쓴다. **`prompt_batch_check`(VPR lint + 배치)와 모든 `refplan_check`가 error·unverified 0건일 때만** 쓴다(QA4의 "비제로면 제출 경로를 닫는다"와 같은 규칙).

- GEN별: VPR·사이드카·refplan의 경로와 sha256, 길이, `audio_path`, 계획된 참조 에셋 `(id, sha256)`.
- 전체: `approved_asset_sha256`, `scope_revision`(= `gmf-` + 내용 해시 12자), 실행한 검사 요약.
- 소스맵 `production-source-map-v1.json`에 `gmf_required: true`를 남겨(래치) GMF를 지워도 풀리지 않게 한다.
- **크레딧 결속**: 동결 뒤 `credit_estimate.py report`를 만들면 `credit_gate.build_report`가 `gmf_sha256`을 기록하고(AP-VID 한정), `credit_gate.check`가 현재 GMF와의 일치를 요구한다. GMF를 다시 동결하면 승인이 무효이고 보고서를 다시 만들어 고지·승인한다. 보고서가 동결보다 먼저 만들어졌다면 `stamp-credit`로 묶을 수도 있다(어느 쪽이든 기존 승인은 무효, DES-36 §14.2-7).
- `check`: 동결 뒤 VPR·사이드카·refplan이 바뀌었는지 보고한다.
- `compile-state`: GMF → 검증된 프로덕션 `State`(`production init` 입력). `Clip.id` = GEN id. `assets` = `reference` 행, `dependencies` = 투영 `asset_uses`에서 `assets`를 뺀 것, `references` = 사이드카 `attach: prev_*`, 접합 = 다음 GEN 첫 보드 행의 `join_relation`·`start_source`·`join_exception`(한 컷을 둘로 나눈 이음은 `continuous_action` + `prev_tail`). `validate_state`와 `verify_scope`를 통과해야 쓴다.

## 5. 프로덕션 가드 (`production/gmf.py`, `prepare_request`)

활성: GMF 파일이 있거나 소스맵에 `gmf_required: true`. `CP2_GMF_LOCK=off`는 경고와 함께 해제. 레거시 프로젝트(둘 다 없음)는 영향이 없다.

| 코드 | 조건 |
|---|---|
| `gmf_missing` | 래치가 있는데 GMF가 없음 |
| `gmf_scope_mismatch` | 배치 `scope_revision` ≠ GMF |
| `undesigned_generation` | GEN이 GMF에 없음 / 바인딩 참조의 바이트가 GMF 승인 해시 밖(동결 뒤에 만든 에셋) |
| `prompt_not_qa4_approved` | `clip.prompt` 해시 ≠ 동결된 VPR |
| `refplan_mismatch` | 승인된 바이트지만 이 GEN의 계획이 아님 |
| `delivery_downgrade_unapproved` | 계획된 참조를 바인딩하지 않음(임기응변 강등) |
| `gmf_credit_unbound` | `credit-estimate-v1.json`이 있는데 이 GMF에 묶이지 않음 |

G-03(프롬프트 재린트)은 GMF가 **바이트를 고정**하는 것으로 닫는다: 동결 때 린트를 통과한 바이트와 같은 바이트만 제출되므로 `prepare`에서 다시 돌리지 않는다.

## 6. 예외와 재개

`return_to_pre` 후 해소는 `RUL` → GMF 재동결 → 새 크레딧 고지·승인이다. 예외 셋: ① 같은 GEN의 같은 입력 핀 재시도, ② `prev_tail` 프레임의 로컬 추출(생성 아님), ③ 안전필터 거절 시 P5 패널 수정(GMF 재동결로 추적).

## 7. 한계 (정직하게)

- `AP-IMG`·`AP-AUD`는 여전히 강제 지점이 없다(이미지·음성 생성은 이 저장소 밖 도구가 한다, DES-36 D11). GMF는 그 결과물이 **프리에서 승인된 바이트인지**만 막는다.
- 가드 활성은 파일 기반이라 GMF와 소스맵을 **둘 다** 지우면 풀린다. 이는 도구가 막는 범위 밖의 의도적 훼손이다.
- RP2·RP7은 CHR·WRD(정본 섹션이 정해진 재료)만 문장 일치를 검사한다. LOC·PRP·LGT 등은 정본 섹션 관례가 없어 `text_anchor`로 선언한 것만 RP2가 본다.

## 8. 구현 기록

| 항목 | 위치 |
|---|---|
| refplan 검사 | `scripts/refplan_check.py`, 테스트 `tests/test_refplan_check.py`(26건) |
| GMF 모델·가드 | `video-production-skills/production/gmf.py`, `bindings.py`(1줄 훅), 테스트 `tests/test_gmf_guard.py`(11건) |
| freeze·compile·check | 루트 `scripts/generation_manifest.py`, 테스트 `qa/test_generation_manifest.py`(실제 투영 위 통합 14건) |
| `NAR` 화자 허용(G-05) | `index_lint.py` `IX11`, `project_pre_to_pro.py` |
| 크레딧 결속 | `cp2/credit_gate.py`(`gmf_sha256`), 테스트 `qa/test_credit_gate.py` |
| 래치 조기 기록 | `project_pre_to_pro.py`(`06_prompt/VPR*.md`가 있으면 `gmf_required`), 테스트 `qa/test_project_pre_to_pro.py` |
| 단계 게이트 | `stage_bridge.py`의 P6·QA4·GEN, `cp2/stage_gate.py`의 `MPR`→P6, 테스트 `qa/test_stage_bridge.py`·`qa/test_stage_gate.py` |

## 9. 후속 (이 변경 밖)

1. 이미지·음성·음악 단가 항목 배열(G-07): 공급자별 단가 조회 도구가 연결돼 있지 않아 `unknown` 고지로 남는다(DES-36 §11).
2. LOC·PRP·LGT 문장 일치(정본 섹션 관례를 먼저 정해야 한다).

## 10. 전체 체인 리허설 (2026-12-05, 영상 생성 없음)

합성 장면(새벽 빵집 뒷방에서 동업자 둘이 매각을 두고 다투는 30초 4컷, 이 저장소용으로 새로 쓴 장면)으로 **실제 CLI만** 처음부터 끝까지 돌렸다. 생성기: `qa/chain_fixture.py`, 회귀 테스트: `qa/test_chain_rehearsal.py`(14건, 약 8초).

`index_lint --stage prompt` → `prompt_lint` → `prompt_batch_check` → `refplan_check` → `project_pre_to_pro` → `generation_manifest freeze`(스텁이 아니라 **실제 QA4 검사**) → `credit_estimate report·check·approve` → `generation_manifest check·compile-state` → `production init·validate·ready·prepare·reserve`. 전부 통과했다(`reserve`는 예약만 하고 제출하지 않는다).

**리허설이 찾은 결함 (모두 수정, 각각 단위 테스트 + 이 체인 테스트로 고정)**
1. **L8 ↔ L25 충돌**: L25는 B2 참조 문장에 참조 이름(`REF-CHR-01-front`)을 그대로 넣으라 하고 L8은 프롬프트에 ID가 있으면 막는다. ID 형식 이름을 쓰는 한 전체 린트를 통과할 수 없었다(기존 "참조가 깨끗하다" 테스트는 L25~L28만 교집합으로 봐서 가려졌고, 이 문서의 예시 문장도 같은 ID를 썼다). → 참조에 `label`(사람이 읽는 이름)을 두고 문장은 label을 쓴다. 07 §6.
2. **L21 오탐**: `No background music, no score`에서 앞은 부정으로 지워지고 `no score`는 남아 B6의 `score` 검사에 걸렸다. → 맨 `score`도 부정 대상.
3. **비용 고지의 모델명**: 헤더에 `model`이 없으면 보고서가 facts **파일 이름**(`model-facts`)을 모델로 적었다. → facts 파일의 `model` 필드를 쓰고, 없으면 `null`.

**리허설에서 확인된 동작**: 승인 전 크레딧 거부 / 승인 후 통과 / 동결 내용이 바뀌면 승인 무효 / 이전 State로 `prepare`하면 `gmf_scope_mismatch` / 계획된 참조를 빼면 `delivery_downgrade_unapproved` / 동결 뒤 프롬프트 수정은 `check`와 `prepare`가 잡음 / 매니페스트를 지워도 `gmf_missing` / 재생성한 참조(새 원장 버전)는 `compile-state`가 거부 / `CP2_GMF_LOCK=off`는 경고를 내고 기존 바인딩 검사는 그대로 막음 / `reserve`는 최신 승인이 없으면 거부.

**이 리허설이 확인하지 않은 것 (과신 금지)**
- **DES-36 `pre_complete`**: 단계 잠금을 껐다(QA 보고서·바이블 검사가 필요). 등록 순서와 단계 판정은 이 리허설의 범위 밖이다.
- **공급자 호출·`observe`·`review`·`handoff`**: 하지 않았다. 참조 파일 바이트와 모델 사실은 **합성값**(`rehearsal-fixture`로 표시)이다.
- **GEN이 둘 이상인 체인, 컷 분할, 하이브리드·`separate` 오디오**: 단일 GEN·`native`만. 연쇄 접합은 `qa/test_generation_manifest.py`의 2-GEN 테스트가 따로 본다.
- **프롬프트 품질**: 린트가 통과한다는 것은 형식과 정본 일치이지 영상이 잘 나온다는 뜻이 아니다.
- 한 컷 안의 4컷 접합은 `join_exception`("한 GEN 안의 컷이라 이어받을 이전 테이크가 없음") 문구를 컷마다 적어야 `IX13`이 통과한다. 동작은 맞지만 단일 GEN 설계에서는 매번 같은 문구를 쓰는 마찰이 있다(미개선).

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-05 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 c15cc01 | DES-75 §2.4 소급 기록 |
| 2026-12-14 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-14 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 1cfc61c 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
