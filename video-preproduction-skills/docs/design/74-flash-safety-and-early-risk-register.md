# DES-74 — 시청 안전(광과민 점멸)과 기획 단계 리스크 원장 (Flash Safety & Early Risk Register)

- **문서 ID:** `DES-74` · **버전:** `draft-r1` · **작성일:** 2026-12-18
- 상태: `active`
- **상위/연계 계약:** [DES-36](36-preproduction-completeness-contract.md) §9 M2·M4(누락으로 기록, 미구현) · [DES-01](01-pipeline-and-gates.md)(QA2·QA-F·차단 예외) · [DES-04](04-qa1-audience-reaction.md)(R8 리스크) · [DES-13](13-execution-safety-contract.md)(실행 안전) · [DES-32](32-ai-pov-mastery-and-anti-ad-contract.md)(사칭 금지) · [DES-33](33-historical-storybook-i2v-contract.md)(고증) · [DES-62](62-shortform-planning-structure-and-delivery-gaps.md) §4.13(`unverified` 값 원칙) · [DES-71](71-story-choices-and-orchestrator-bridge.md)(S0b·진단 카드) · [DES-73](73-visual-progression-transition-grammar-and-directing-preview.md)(전환 카탈로그)
- **적용 부서:** `concept-benchmark`(BRF 리스크 원장), `audience-reaction-qa`(QA1 R8), `production-qa`(QA2·QA4), `vfx-supervisor`·`lighting-director`·`film-editor`(점멸 설계), 후반 QA(QA-F), 루트 오케스트레이터

## 1. 문제

DES-36 §9가 스스로 누락으로 기록했지만 구현되지 않은 두 항목이다.

| ID | 항목 | 현재 (2026-12-18 확인) |
|---|---|---|
| M4 | 광과민성 발작 위험(빠른 점멸·적색 점멸·규칙적 줄무늬) | 검사 도구 0개. 문서 언급만 있음. 공포·아날로그 호러·글리치·휩 팬·번개·총구 화염·경광등·카메라 플래시 장면이 자주 나오는 장르 카드가 있다 |
| M2 | 기획 단계 리스크 점검 | `BRF` 양식에 리스크 절이 없다. 실존 인물·종교 인용·아동·의료·실제 사건·음악 권리를 QA2(프리 끝)에서야 처음 본다. 성경 쇼츠(`faith_bible_shorts`), 의학·법률 사례(`medical_legal_case`), 역사 인물(`historical_biography`) 카드가 이미 있다 |

늦게 발견할수록 비용이 크다: 점멸은 생성 후 발견하면 재생성, 권리·사실 문제는 대본 후 발견하면 P1 재작업 또는 RETHINK다.

## 2. 원칙

1. **설계 단계에서 먼저, 결과물에서 다시.** 점멸은 보드·프롬프트 단계에서 계획된 위험을 찾고, 최종본에서 실측한다. 리스크는 P0에서 기록하고 QA1·QA2·QA-F에서 닫는다.
2. **확인 전 기준값은 판정 근거로 쓰지 않는다.** 광과민 기준 수치는 공식 문서(§3.1 출처)를 직접 열람해 `status: verified`로 바꾸기 전까지 `unverified`이며 경고만 낸다(DES-62 §4.13 플랫폼 값과 같은 원칙).
3. **의학적 안전을 보장한다고 주장하지 않는다.** 도구는 알려진 위험 패턴의 후보를 찾을 뿐이다. 보고서에 이 한계를 항상 적는다.
4. **경고 모드 시작.** 단, 사용자가 방송·광고 납품(`delivery.broadcast: true`)을 선언하거나 `gate_strict=true`면 QA-F에서 FS01·FS02를 차단으로 올린다.

## 3. 결정

### 3.1 광과민 점멸 안전 (Flash Safety)

**기준 레지스트리 `references/flash-safety-thresholds.yaml`(신설):** 값마다 `{value, source, verified_at, confidence, status}`. 초기 후보(전부 `status: unverified`):

| 키 | 후보 값 | 출처 후보 |
|---|---|---|
| `max_flashes_per_s` | 3 | W3C WCAG 2.x SC 2.3.1, ITU-R BT.1702, Ofcom 방송 가이드 |
| `flash_definition` | 상대 휘도가 반대 방향으로 두 번 바뀌는 쌍, 변화량 ≥ 10%(최대 휘도 대비), 어두운 쪽 < 0.80 | WCAG "general flash" 정의 |
| `area_threshold` | 화면의 25% 동시 점멸(방송 기준) / 시야 10° 상당(웹 기준) 중 보수적 값 | ITU-R BT.1702·Ofcom / WCAG |
| `red_flash` | 포화 적색으로/에서의 전환 쌍 | WCAG "red flash" 정의 |
| `regular_pattern` | 고대비 규칙 줄무늬·격자가 화면 넓은 영역 | ITU-R BT.1702·Ofcom |

- 수치는 구현 착수 시 원문을 열람해 확정한다. 확인 전에는 판정이 아니라 "후보"로만 보고한다.

**설계 단계 검사(FS04, P3–P4·QA4):** 생성 전에 점멸을 **계획한** 컷을 찾는다.

- 신호: DES-73 전환 카탈로그의 `flash_risk: true` 항목(`whip_pan` 고속, 글리치·컬러바 등 광고 전환), 보드 `vfx`·`lighting`·`scene_note`·VPR 프롬프트의 점멸 어휘(`strobe`·`flicker`·`lightning`·`muzzle flash`·`camera flash`·`police lights`·`glitch`·번개·섬광·점멸·경광등·플래시) — 어휘 사전은 `references/flash-risk-lexicon.yaml`.
- 결과: 해당 컷에 `flash_plan`(선택 열: `none|reduced|accepted`)이 없으면 FS04 경고. 완화 선택지를 `fix_hint`로 낸다: 빈도 낮추기(초당 3회 미만), 명암 차 줄이기, 점멸 면적 줄이기(전체 화면 대신 광원 주변), 적색 대신 다른 색, 지속 시간 단축. 사용자 경고 카드는 마지막 수단.

**결과물 실측(FS01–FS03, ANIM·QA-F):** `scripts/flash_safety_check.py --video <mp4> [--json] [--grid 8x8]`(신설, 루트 공용 — 프리 애니매틱과 후반 최종본이 같이 쓴다).

- `ffprobe`/`ffmpeg`로 원래 프레임레이트를 유지한 채 축소 프레임을 디코드하고, 격자 셀별 상대 휘도·적색 비율을 계산한다. 셀별 반대 방향 전환 쌍을 세고, 1초 슬라이딩 창에서 동시 점멸 면적(셀 비율)과 횟수를 본다.

| 코드 | 내용 |
|---|---|
| FS01 | 일반 점멸이 `max_flashes_per_s` 초과 + `area_threshold` 이상 |
| FS02 | 적색 점멸이 같은 조건 |
| FS03 | 규칙 줄무늬 후보(공간 주파수·대비) — 측정 정확도가 낮아 `info`, 사람 확인 |
| FS04 | (설계) 점멸 계획 컷에 `flash_plan` 없음 |
| FS05 | 측정 불가(디코드 실패·VFR 추정 실패) — 통과로 처리하지 않고 `unmeasured` |

- 보고서는 구간(시작–끝 초)·최대 초당 횟수·최대 면적·기준 상태(`unverified|verified`)·"의학적 안전 보장 아님" 문구를 항상 포함한다.
- 애니매틱(ANIM)은 실제 점멸이 거의 없으므로 FS01–03은 `info`이고, 설계 신호(FS04)가 주 검사다. 최종본(QA-F)이 실측의 정본이다.
- 후반 연결: `references/postproduction-slot.md`의 최종 QA 목록에 이 명령을 추가하고, `video-postproduction-skills` QA-F 체크리스트에서 참조한다(후반 저장소 쪽 변경은 같은 작업 묶음에서 진행).

### 3.2 기획 리스크 원장 (`BRF#risk`)

`BRF` 양식에 `## risk` 절을 추가한다(JSON, 새 산출물 ID 없음).

```json
{"risk_contract": 1,
 "items": [
   {"category": "religion", "present": "yes", "detail": "창세기 22장 인용", "mitigation": "개역개정 원문 대조·장절 표기, 해석은 추정 어미", "check_at": ["QA1", "QA2"], "refs": []},
   {"category": "real_person", "present": "no"},
   {"category": "minor", "present": "unknown", "detail": "이삭 연령 묘사", "mitigation": "아동 배우·실존 아동 이미지 사용 안 함"}
 ]}
```

**범주(통제 어휘):**

| `category` | 무엇을 보는가 | 연결 |
|---|---|---|
| `real_person` | 실존 인물의 이름·얼굴·목소리·사칭 | `REF-*-rights`, DES-32 §2 |
| `minor` | 아동 출연·아동 대상·아동 묘사 | 플랫폼 아동 정책 |
| `religion` | 경전 인용 정확성·교리 단정·타 종교 비하 | `faith_bible_shorts` 카드 |
| `medical_health` | 의학 정보·치료 효과 주장 | `medical_legal_case` 카드, 근거 없는 단정 금지 |
| `legal_real_case` | 실제 사건·피해자·재판 중 사건 | 명예훼손·2차 피해 |
| `brand_trademark` | 실제 브랜드·로고·상표 노출 | DES-40 |
| `music_audio` | 기존 음원·성우·목소리 복제 | DES-11·38, `AP-AUD` |
| `political` | 정치인·선거·정책 주장 | 플랫폼 정책 |
| `violence_self_harm` | 자해·자살·학대·잔혹 묘사 | 플랫폼 정책, 연령 제한 |
| `culture_history` | 고증·역사 왜곡·문화 비하 | DES-33 고증 가드 |
| `ai_disclosure` | AI 생성 표시 필요·실재 사칭 위험 | DES-32 R8, 플랫폼 표시 규정 |
| `privacy_location` | 실존 매장·주소·일반인 | DES-04 R8 |
| `flash_safety` | 점멸 연출 계획 | §3.1 |

`present`: `yes|no|unknown`. `unknown`은 허용하되 목록에 남는다.

**채우는 시점과 주체:**
1. **S0b(오케스트레이터):** 7축 답변(특히 ④ 주체·메시지, ⑦ 제약)과 GPR·장르 카드 신호로 `present` 후보를 미리 채운다. 사용자에게 묻는 것은 **결정이 필요한 항목만**(예: 실존 인물 동의가 있는가, 경전 번역본은 무엇인가). 묻는 방식은 DES-71 선택지 형식(일상어·최대 2문항)을 따른다.
2. **P0(concept-benchmark):** BRF에 확정 기록, 완화책 작성.
3. **QA1(R8):** 리스크 원장을 먼저 읽고 대본이 완화책을 지키는지 본다(DES-04 R8 절차에 "BRF#risk 대조" 추가).
4. **QA2(2.10):** 권리·동의 핀 최종 확인(기존). **QA-F:** `flash_safety` 실측.

**검사기 `video-preproduction-skills/scripts/brief_risk_check.py --project <ROOT> [--json]`(신설, 경고 모드):**

| 코드 | 내용 |
|---|---|
| RK01 | `risk_contract: 1`인데 `## risk` 없음 또는 범주 누락 |
| RK02 | 알 수 없는 범주·`present` 값 |
| RK03 | `present: yes`인데 `mitigation` 없음 |
| RK04 | 장르·GPR 신호가 범주를 시사하는데(`references/risk-signals.yaml`: 예 `faith_bible_shorts`→religion, `historical_biography`→culture_history+real_person, `medical_legal_case`→medical_health+legal_real_case, `anti_ad_pov`→ai_disclosure+privacy_location, 공포·글리치 장치→flash_safety) `present: no` |
| RK05 | `real_person`·`music_audio`가 `yes`인데 QA2 시점에 `REF-*-rights`/동의 핀 없음 (기존 권리 원장 대조) |

RK05는 기존 QA2 권리 확인과 같은 대상을 보므로 새 차단을 만들지 않고 QA2 증거로만 쓴다.

## 4. 브릿지 배선

| 단계 | 변경 |
|---|---|
| S0b | `risk_prefill` 블록(신호에서 채운 범주·질문 필요 항목) |
| P0 | `brief_risk_check.py` |
| QA1 | R8 입력에 `BRF#risk` |
| P3·P4·QA4 | `flash_safety_check.py --design --project <ROOT>`(FS04) |
| ANIM | `flash_safety_check.py --video <animatic>`(info) |
| QA-F(후반) | `flash_safety_check.py --video <master>`, `delivery.broadcast` 또는 `gate_strict`면 FS01·FS02 차단 |

## 5. 비목표·반목표

- **비목표:** 법률 자문, 플랫폼 정책 전문 복제, 의학적 안전 인증, 자동 경고 카드 삽입.
- **반목표:** 리스크 원장이 모든 작품에 장황한 서류가 되는 것 — 기본은 범주별 `no` 한 줄이고 `yes`만 설명한다. 미확인 기준으로 작품을 막는 것.

## 5b. 구현 상태 (2026-12-19)

구현됨: `references/{risk-signals,flash-safety-thresholds,flash-risk-lexicon}.yaml`, `brief_risk_check.py`(RK01–RK05, `--prefill`), BRF `## risk` 양식, DES-04 R8 대조 문구, `flash_safety_check.py`(영상 측정 FS01–FS03·FS05, 설계 신호 FS04, `--thresholds`·`--strict`), 브리지 배선(P0·QA1·QA2·P4·QA4·QAF, S0·P0 `risk_prefill`), `references/postproduction-slot.md` 안내.
기준값 확인(2026-12-19): 핵심 4개 기준(`max_flashes_per_s`, `luminance_delta`, `dark_limit`, `area_threshold`)을 W3C WCAG 2.2 SC 2.3.1 원문(`https://www.w3.org/TR/WCAG22/#dfn-general-flash-and-red-flash-thresholds`)과 ITU-R BT.1702 / Ofcom 가이드와 대조해 `status: verified`(`verified_at: 2026-12-19`)로 전환했다. 따라서 `--strict`에서 FS01·FS02 차단이 활성화된다.
여전히 근사(`unverified`)인 것: `red_delta`와 줄무늬(`stripe_*`) 판정은 출처 없는 휴리스틱 근사값이므로 `status: unverified`를 유지한다. 후반 저장소의 `docs/operations.md` QA·납품 절에도 `scripts/flash_safety_check.py --video <master>` 참조를 추가했다.

## 6. 호환

- `risk_contract`가 없는 기존 BRF는 RK 검사를 하지 않는다. FS01–03은 계약과 무관하게 측정 가능하지만 기존 프로젝트에서는 `info`로만 낸다.

## 7. 완료 기준

1. `flash-safety-thresholds.yaml`(출처 열람 후 `verified` 전환 기록), `flash-risk-lexicon.yaml`, `risk-signals.yaml` 스키마 테스트.
2. `flash_safety_check.py`: 합성 영상 픽스처 — 초당 5회 전체 화면 흑백 점멸(FS01 양성), 초당 2회(음성), 작은 영역 고빈도(음성), 적색 점멸(FS02), 디코드 실패(FS05). 실제 ffmpeg 렌더로 생성.
3. `brief_risk_check.py` RK01–RK05 픽스처(성경 쇼츠 BRF에서 RK04 양성 포함).
4. BRF 양식 `## risk`, DES-04 R8 절차 문구, 후반 QA-F 목록·`postproduction-slot.md` 참조.
5. 코드 등록(`FS`·`RK` 접두사 미사용 확인 2026-12-18), `design_doc_status_check`·링크·`qa/run_gates.py --full`.

## 8. 위험과 완화

| 위험 | 완화 |
|---|---|
| 기준 수치를 잘못 옮김 | 원문 열람 전 `unverified`, 열람 기록(`verified_at`, URL) 필수 |
| 측정 오탐(카메라 이동·컷 전환을 점멸로 오인) | 컷 경계(±1프레임)에서의 단일 전환은 점멸 쌍으로 세지 않음, 결과는 구간 제시 후 사람 확인 |
| 리스크 사전 채움이 과잉 질문을 만듦 | 결정 필요 항목만 질문, 최대 2문항 |

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-18 | (신규) → `draft` | agent(pi) | 사용자 요청: 프리프로덕션 보완 추천 2순위(DES-36 M2·M4 미구현분) 설계 | |
| 2026-12-18 | `draft` → `review` | agent(pi) | 자체 QA: `design_doc_status_check` 0 error, 상대 링크 0 broken, DES-69 QA-LOGIC 설계안과 정합(§13 통합 메모), 구현자 관점 재독(빌더 체크) 반영 | |
| 2026-12-18 | `review` → `approved` | user | 사용자 지시 "응 승인할게 진행해"(DES-70–75 일괄 승인) | 구현은 DES-70 §9 순서로 작업계획서 작성 후 진행 |
| 2026-12-19 | `approved` → `active` | user | 사용자 지시 "응 진행해"(2026-12-19)에 따라 5차 구현 완료 전환. 구현 커밋 d5a7528·e0cc6ea·3aee98d·985b52c(위험 원장·점멸 측정·설계 신호·브리지 배선), 검증: `video-preproduction-skills` pytest 1805 passed, `qa tests` 베이스라인 실패 5건 외 신규 0 | 점멸 기준값은 원문 미열람이라 `unverified`, 독립 검증은 위임 미승인으로 미실시(자체 검증) |
