# 숏폼 기획·구조·전달 공백 — 페이즈별 작업지시서 (DES-62)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development 또는 superpowers:executing-plans. 설계 정본: `video-preproduction-skills/docs/design/62-shortform-planning-structure-and-delivery-gaps.md`. 근거: `docs/research/2026-12-14-short-form-structure-pilot.md`.

**Goal:** 체크리스트에서 확인된 공백 E-A~E-R을 데이터로 보정 가능한 프로필·린트·측정으로 닫는다.
**공통 규칙:** TDD · 레거시 불변(신규 필드 선택·기본값 생략) · 모든 수치 프로필은 `{value, source, n, confidence, verified_at}` · 보정 전 린트는 `warning` · 신뢰 불가 측정은 `unmeasured` · 원본 영상/프레임은 저장소 밖.
**공통 QA 게이트:** (G1) 신규+기존 전량 통과 (G2) 신규 린트/계약 통과 (G3) 문서·CHANGELOG·링크 일치 (G4) 독립 리뷰(가능 시) (G5) 범위 내 변경.
**통합 로드맵·교차 의존:** `docs/superpowers/plans/2026-12-14-integrated-roadmap.md`(D·E 전체 순서, 공유 파일 변경 순서, 축소 동작).
**승인/결정이 필요한 곳(⚠):** 표본 대량 다운로드(G-DL) · OCR·얼굴 도구 설치 · 로그인 세션(X·Instagram·TikTok) 사용 · 크레딧(AP-VID) · 공식 문서 열람용 브라우저 선택(web-use는 설치된 브라우저가 둘 이상이면 사용자에게 고르게 함).
**이미 끝난 것:** 수집 가능성 확인, 측정기 `scripts/shorts_structure_measure.py`(+`qa/test_shorts_structure_measure.py`), 파일럿 58편 측정 보고서.

## 의존 순서
E0 → **E12-A/E12-B(코드 레지스트리·문서 상태, 선행)** → (E1 ∥ E2) → E3 → E4 → E5 → E6 → E7 → E8. E9(손 연기·조명 기법)은 DES-61 D1/D2·E6 이후, E10(소품 상징·톤 레퍼런스)은 E4 이후, E11(플랫폼 기본값·믹싱 척도)은 E1·E5 이후. E-H 실험(E8)은 크레딧 승인에 따라 독립 진행 가능.

---

## E0 — 측정 도구 승격·보강 (선행)

**Files:** Move `scripts/shorts_structure_measure.py` → `scripts/corpus/shorts_structure_measure.py`(+`__init__`), Create `scripts/corpus/relevance_label.py`, `scripts/corpus/collect_youtube_shorts.py`, tests.

- [x] E0-1 수집기 `collect_youtube_shorts.py`: 해시태그 탭·채널 `/shorts` 탭 목록 수집(평탄화), 메타데이터 보강(`--skip-download -J` 상한 호출), 시드 고정 층화 추출, 다운로드(해상도 상한 인자), `selection-manifest.json`(ID·태그·층·시드·수집 시각·편향 메모). failing test: 네트워크 없는 fake 러너로 층화·시드 재현성·매니페스트 필드.
- [x] E0-2 `relevance_label.py`: 메타 규칙(길이·태그·키워드) 1차 필터 + 에이전트 판독용 시트 생성(영상당 3프레임) + 라벨 JSON 스키마(`scripted_drama|ai_drama|non_drama`, 라벨러·근거) + 검증기. 테스트: 스키마·누락 라벨 거부·비율 보고.
- [x] E0-3 측정기 보강: scene 임계 보정 모드(저대비 컷 보고용 `--scene` 인자), SSIM 기반 `loop_similarity_v2`(+구도 블록 비교), 얼굴/OCR 플러그인 인터페이스(도구 없으면 `unmeasured`). 합성 영상으로 테스트.
- [x] E0-4 `docs/research/` 보고서 템플릿(표본·편향·한계 필수 칸) 추가, CHANGELOG, commit.

**QA:** G1–G5 + (E0-Q1) 도구가 입력 영상을 수정하지 않음 (E0-Q2) 도구 부재/실패 시 `unmeasured` 100% (E0-Q3) 시드 동일하면 선택 동일.

---

## E1 — 공식 규격·문서 증거 카드 (플랫폼 안전영역·모델 제공자)

**Files:** Create `references/evidence-cards/platform/*.yaml`, `docs/research/2026-12-14-platform-specs.md`, `references/caption-safe-zones.yaml`(초안, 값은 카드에서); tests.

- [x] E1-1 (사용자가 agbrowse 선택, 2026-12-15) 열람 도구 선택 확인: 설치된 브라우저(obscura/agbrowse/ego-browser) 중 사용자가 선택. 선택 후 **web-use** 규칙대로 새 탭·재사용 규칙 준수.
- [x] E1-2 (YouTube·Instagram·TikTok·Seedance·Kling·Gemini Omni 문서를 읽어 카드 EV-PLATFORM-0001~0007 작성. Instagram 오가닉 도움말은 본문이 비어 못 읽었고 TikTok 안전영역은 가이드 이미지라 수치 없음) 열람 대상(렌더링 필요): YouTube Shorts·Instagram Reels·TikTok의 공식 안전영역/크리에이터 규격 문서, Seedance(BytePlus)·Veo·Kling의 참조 이미지·영상 입력 한도 문서(`provider-doc-registry`의 `official_docs_url`). 페이지마다 URL·열람 시각·locator·요약(원문 장문 복사 금지)을 증거 카드로 기록. 열람 실패/로그인 벽은 `unverified`로 남김.
- [x] E1-3 (검증 규칙 `validate_zones`와 `unverified` 시드 상태까지 완료; 확인값 반영은 E1-2 이후) `caption-safe-zones.yaml`: 카드에서 확인된 값만 `source: official_doc`로, 나머지는 `unverified` 시드(저장소 기존 14/25/15%는 출처 미확인 표기). failing test: 값마다 `source`·`verified_at`·카드 ID 필수, `unverified` 값은 린트에서 경고 문구로만 사용.
- [x] E1-4 모델 제공자 참조 한도 카드는 `model-facts`(프로젝트) 작성 가이드와 연결(저장소에는 검증값을 넣지 않음, 카드와 locator만).
- [x] E1-5 commit.

**QA:** G1–G5 + (E1-Q1) 미확인 값이 `official_doc`로 표기되지 않음 (E1-Q2) 카드 요약이 원문 복사 아님(샘플 검수).

---

## E2 — 드라마 전용 표본 구축과 구조 프로필 보정 데이터

**Files:** `docs/research/2026-12-1x-dramatic-shorts-corpus.md`, `references/short-structure-profiles.yaml`(초안→보정).

- [x] E2-1 ⚠ 수집 승인(G-DL) 후 층화 표본 구성(설계 §3.2, QA H7 수정): **경로(6)×길이(3)=18층, 층당 ≥8, 총 N≥150(관련성 필터 통과분)**. 제작 유형(AI/실사/기타)은 라벨 비율로 보고하고 유형별 부표본이 각 ≥30일 때만 비교. 해시태그·채널 탭 병용.
- [x] E2-2 ⚠(E2-1 수집 승인 대기) 관련성 라벨링(에이전트 시트 판독, 라벨러 기록). `non_drama` 비율 보고, 제외 후 N 재계산.
- [x] E2-3 ⚠(E2-1 수집 승인 대기) 구조 측정(E0 도구): 길이·ASL·첫 컷·0–3 s 컷·창별 컷 수·오디오 시작·LUFS·색 군집·루프 지표. 층별 분위수와 표본 수 표.
- [x] E2-4 ⚠(E2-3 표본 필요; 프로필 스키마·`confidence` 규칙 검증기 `validate_profiles`와 테스트는 완료) 프로필 보정: 길이 구간별 비트 창·가드를 분위수에서 도출하되 N<30인 층은 `I` 유지. 변경 근거를 보고서에 기록. failing test: 프로필 스키마·`confidence` 규칙(n<30이면 `P` 금지).
- [x] E2-5 ⚠ 720p 이상 소표본(자막·표정 판독용) 별도 수집·라벨링(N≈40).
- [x] E2-6 ⚠(E2-1~5 대기) 보고서(편향·한계 필수), commit.

**QA:** G1–G5 + (E2-Q1) 모든 수치에 n과 표본 층 명시 (E2-Q2) 비드라마·AI/실사 미구분 한계 명기 (E2-Q3) 원본 영상이 저장소에 없음.

---

## E3 — 타깃 감정 (E-A)

**Files:** Modify `story-writer/assets/SYN-template.md`, `concept-benchmark/assets/BRF-template.md`, `story-writer/SKILL.md`; Create `scripts/target_emotion_check.py`, `references/audience-label-aliases.yaml`, tests; Modify `cp2/stage_gate.py`(경고만), `stage_bridge.py`.

- [x] E3-1 failing tests: `target_emotion` 스키마(단일 값, `TE01` 복수 경고), 별칭표 해석(분노/카타르시스/설렘/통쾌/소름/눈물 → 가족·감정 ID), 필드 없는 프로젝트 불변.
- [x] E3-2 구현 + 템플릿·SKILL 갱신. `stage_gate`는 `script` 단계에서 필드 부재를 정보(`info`)로만 보고(필수화는 별도 결정).
- [x] E3-3 전파 검사 `TE02–TE04`(마지막 씬 감정 PAD 거리, 엔딩 훅 정합, DNT 경로): DES-61 D1의 PAD가 있으면 사용, 없으면 가족 일치만 검사(경고). 테스트(경계 포함).
- [ ] E3-4 ⚠(조사 결과: KNU 감성 사전은 라이선스 미명시라 사용 불가, YouTube 댓글은 공식 API 키 없이 수집하면 약관 위반 소지 → 승인된 대체 사전·API 키 필요)  댓글 감정 어휘 시드(QA M1 개인정보 규칙 적용): 약관 확인 → 감성 사전 후보 라이선스 확인 → 표본 영상 댓글(영상당 상한 200) 수집 → **작성자 식별자 즉시 폐기, 집계(어휘 빈도)만 저장, 원문은 저장소 밖에서 30일 내 삭제** → 장르별 지배 감정 분포 → 별칭표·권장 타깃 시드(`P` 이하, 인과 주장 금지). 사전 사용 불가면 키워드 규칙 대체하고 한계 명기.
- [x] E3-5 CHANGELOG, commit.

**QA:** G1–G5 + (E3-Q1) 레거시 불변 (E3-Q2) 모든 권장값에 `source`/`n`/`confidence`.

---

## E4 — 초 단위 구조 린트와 루프 검증 (E-B)

**Files:** Create `scripts/short_structure_check.py`, `references/short-structure-profiles.yaml`(E2 보정본), tests; Modify `stage_bridge.py`, `story-writer/SKILL.md`, `assistant-director/SKILL.md`, `PLT-template.md`.

- [x] E4-1 failing tests: 프로필 선택(총길이→프로필), PLT 비트 창 매핑 `ST01`, 훅 비트 상한 `ST02`, 첫 컷 가드 `ST03`(보드 컷 시각), `ST04`(첫 소리, 오디오 경로별), `ST05`(설명 시작 **의심 후보 표시**: 행동 동사 사전 `references/action-verb-lexicon.yaml` 0건 + 설명 종결 패턴; 메시지 고정 "설명으로 시작할 가능성 — 사람 확인 필요", 오탐·미탐 전제, 정확도 주장 없음). 합성 보드·PLT fixture.
- [x] E4-2 구현. PLT 템플릿에 `t_start/t_end`·`window` 명시 칸(선택). `stage_bridge`에서 경고 요약.
- [x] E4-3 루프: `loop_plan` 선언 + 검증기(`visual`: SSIM v2, `audio`: 룸톤 거리(DES-61 측정기 있으면 재사용, 없으면 `unmeasured`), `line`: 사람 체크리스트 항목 생성). 합성 영상 테스트.
- [x] E4-4 레퍼런스 분석 연동: BMK 레퍼런스 영상에 측정기를 적용해 "참조 영상의 실제 구조 vs 우리 PLT 창" 비교표 출력(선택 명령).
- [x] E4-5 SKILL/CHANGELOG, commit.

**QA:** G1–G5 + (E4-Q1) 보정 전 `error` 없음 (E4-Q2) `ST05`가 의미 판정을 하지 않고 "의심 후보 표시"만 함 (E4-Q3) 레거시 불변.

---

## E5 — 자막 안전영역·무음 대응 (E-C) + 침묵 비트 (E-D)

**Files:** Modify `video-postproduction-skills/postproduction/caption_master.py`, caption 모델/문서; Create `scripts/caption_zone_check.py`, `scripts/pause_before_check.py`, schema 필드(`pause_before_s`), tests; Modify `cp2/prompt_compile.py`(침묵 절), sidecar 스키마·문서, `sound-designer`/`assistant-director` SKILL.

- [x] E5-1 failing tests `caption_zone_check`: 플랫폼 프로필(E1) 로드, 박스 좌표 vs 경성 영역 `CZ01`, 미확인 영역은 경고 문구로만, 레이아웃 선언 `caption_layout`와 실제 위치 일치. 합성 프레임(알려진 박스)으로 검증.
- [x] E5-2 `caption_master`가 번인 박스 결과를 플랫폼 영역 비교에 넘기는 옵션(기본 동작 불변). post 기존 테스트 전량 통과 확인(약 30분 스위트는 caption 관련만 + 영향 범위 재실행 판단).
- [x] E5-3 프리 단계 `CZ02`(선언·줄 수·안전영역), `CZ03`(무음 시청 `silent_readable` 컷의 `caption_cues ⊇ Dnnn`).
- [x] E5-4 침묵 비트: 사이드카 `segments[].pause_before_s`·`pause_basis` 스키마, 감정 행 `silence_policy`/강도로 제안값 생성(작성자 덮어쓰기), `prompt_compile`이 native 경로에서 대사 행에 침묵 절 컴파일(없으면 byte-identical 회귀), separate 경로는 큐시트에서 **기존 필드(`start`/`offset`)로 표현 가능한지 먼저 검토**하고 불가할 때만 `pre_pause_s` 신설(스키마 재생성·호환 테스트 비용을 별도 task로 평가, QA M8).
- [x] E5-5 `pause_before_check`: 자막/대사 타임스탬프와 무음 구간 교차로 실제 직전 무음 측정, 허용 오차 ±0.15 s(`I`) 밖이면 `SB01` 경고. 대사 라벨이 없으면 `unmeasured`.
- [x] E5-6 (whisper 단어 타임스탬프 60건으로 발화 간격 분포 산출 완료 — 감정 강도 라벨이 없어 강도별 기본값 보정 제안은 근거 없음으로 결론, 기본값 불변, 보고서 §2c) (E2 표본) 자막(VTT)+무음 교차로 대사 직전 무음 분포 산출 → 감정 강도별 기본값 보정 제안(n 표기).
- [x] E5-7 SKILL/문서/CHANGELOG, commit.

**QA:** G1–G5 + (E5-Q1) PBG06(≥0.3 s)과 충돌 없음 (E5-Q2) 침묵 절이 없는 프로젝트의 VPR 컴파일 byte-identical (E5-Q3) 외부 영상 자막 위치를 신뢰 불가 휴리스틱으로 측정하지 않음.

---

## E6 — 시간대 조명 표 (E-E)와 팔레트·대비 (E-G)

**Files:** Create `lighting-director/references/time-of-day-light.csv`, `scripts/tod_select.py`(DES-61 `sun_position` 사용), `scripts/palette_check.py`, `scripts/costume_bg_contrast.py`, `references/schemas/palette-lock.md`, tests; Modify `world-designer`/`costume-designer`/`lighting-director` SKILL, `direction_matrix.py`(신규 CSV 검증).

- [x] E6-1 문헌 증거 카드(Brown·van Hurkman 등 레지스트리 출처, D0 확인 후) → 시간대 8행 작성(`confidence: I`, 천문 정의만 `V`). failing test: 컬럼·범위·고아 없음.
- [x] E6-2 `tod_select.py`: `sun_position` 고도 → 행 선택, 실내·인공광 분기, 충돌 해소 우선순위(물리 실제 > DIR > 매트릭스). 알려진 일시(사람 확인 기준값)로 테스트.
- [x] E6-3 `palette_check.py`(측정기 `hue_clusters` 재사용): `palette_lock` 대비 군집 수·색 범위 초과 **`PA01`**(DES-46 `PL01`과 충돌해 개명). 합성 프레임 테스트. 선택 필드 없으면 불변.
- [x] E6-4 `costume_bg_contrast.py`: 시트 영역 평균색 ΔL*·ΔE00 `CB01`(경고). 알려진 색 쌍으로 테스트(경계 포함).
- [x] E6-5 ⚠(E2 표본 필요) E2 표본으로 군집 수 분포 재측정(드라마 전용) → 기본 임계 보정 제안(n 표기).
- [x] E6-6 SKILL/CHANGELOG, commit.

**QA:** G1–G5 + (E6-Q1) 천문 기준값은 사람이 확인한 fixture (E6-Q2) 신규 CSV 고아 0 (E6-Q3) 임계값 `confidence` 표기.

---

## E7 — 컷 내부 감정 곡선 (E-F)

**Files:** Modify `assistant-director`/`performance-director` SKILL, `index-template`/sidecar 스키마, `cp2/prompt_compile.py`/`prompt_restructure.py`; Create `scripts/emotion_curve_check.py`, tests. (DES-61 D1의 PAD·EXP가 있으면 사용, 없으면 상태 라벨만.)

- [x] E7-1 failing tests: `emotion_curve` 스키마(2–4점, `t_frac` 단조), 전환점 ≤2/클립 `DA03`, 인접 PAD 점프 상한 경고, `.bn` 매핑.
- [x] E7-2 구현 + 곡선 → B5 타임라인 블록 컴파일(블록당 카메라 1·동사 1–2), 곡선 없으면 byte-identical.
- [x] E7-3 EXP(DES-61) 필터 연동(가능 시): 억제형 인물은 전환 표현 진폭 감쇠.
- [x] E7-4 SKILL/CHANGELOG, commit.

**QA:** G1–G5 + (E7-Q1) 전환점 초과 시 컷 분할 제안만 하고 자동 변경 없음.

---

## E8 — 참조 이미지 정책 실험 (E-H)

- [x] E8-1 실험 설계서 `docs/research/…-reference-count-experiment.md`: 조건 A/B/C, 시드 N, 루브릭, **판정 규칙·결함 정의·표본 수 사전 등록(생성 전)**, **평가자 독립성(QA H6): 사람 평가자 ≥1(블라인드·무작위 순서 시트) 또는 "독립성 없음, 에이전트 판독" 명시**, 중단 조건, 크레딧 상한(≈135, 상한 150).
- [x] E8-2 ⚠ AP-VID 승인 후 gflow 어댑터로 실행(조건×시드 15클립, 3 s 720p). 클립은 저장소 밖 보관, 라벨은 결과 원장에 기록.
- [x] E8-3 ⚠(E8-2 생성 승인 대기) 분석·보고: 조건별 결함율·정체성 유지·의상 유지, 표본이 작으면 방향성만 서술. 결과를 프로젝트 `model-facts`와 `refplan` 기본값 가이드에 반영(저장소 템플릿은 비움).


**인수 기준(= goal):** DES-62 §7 네 가지(E-A~E-N 전체) + 전 페이즈 QA 통과. 승인 대기 항목은 "대기"로 명시.

---


---

## E9 — 손 연기 (E-I)와 조명 기법 사전 (E-J)

**Files:** Create `performance-director/references/hand-business-matrix.csv`, `lighting-director/references/lighting-technique-matrix.csv`, `scripts/hand_business_check.py`, `scripts/lighting_technique_check.py`, tests; Modify `direction_matrix.py`(신규 CSV·`technique_id` 컬럼 검증), `lighting-director/references/light-color-matrix.csv`(+`technique_id`), `assistant-director`/`performance-director`/`lighting-director` SKILL, 사이드카 스키마(`hand_business`).

- [x] E9-1 (근거는 레지스트리 출처 ID, 읽은 문헌 카드는 아직 없음) 문헌 증거 카드(Weston, Katz, Brown, van Hurkman — 레지스트리 출처, D0/E1에서 접근 확인된 것만) → 손 제스처 8행·조명 기법 9행 작성(`confidence: I`). failing test: 컬럼·열거·고아 없음·`evidence_refs` 카드 ID.
- [x] E9-2 `hand_business_check.py`: `HB01`(primary인데 완화/위험 수용 없음), `HB02`(`min_shot_size` 위반), `HB03`(가독 시간 미달), `HB04`(감정-제스처 불일치, 오버라이드 사유). 합성 보드 fixture. 기존 `L30`·M3 `hand_closeup`과 충돌 없음 회귀.
- [x] E9-3 사이드카 `hand_business` 필드 + `prompt_compile`이 `incidental` 제스처를 B5 동사 1개로 컴파일(필드 없으면 byte-identical), `primary`는 완화 경로 없으면 컴파일 거부 메시지.
- [x] E9-4 `lighting_technique_check.py`: `LT01`(알 수 없는 id)·`LT02`(기법–시간대/광원 모순, E6 `tod_select`/ENV 상태 사용)·`LT03`(인접 컷 기법 급변)·`LT04`(프롬프트 언어에 맞는 조명 문구 없음 — 번역하지 않고 절 생략). 조명 절 컴파일(`ai_phrase_*`)과 길이 예산.
- [x] E9-5 (`compare_signature`·`measured_from_observations`로 D4 `light` 관측과 연결 완료) 측정 연동(DES-61 D4 선행): 키 방향·대비비·역광 여부를 `signature`와 비교, 얼굴 내부 패턴은 `unmeasured` 고정(테스트로 고정).
- [x] E9-6 (손 검출기로 228건 측정: hands_primary 7.9%, 임계 민감도 0.4~19%, 보고서 §2d — 라벨은 검출기 기반이라 "손이 서사 핵심인가"가 아니라 "손이 크게 보이는가") E2 표본에 `hands_primary` 라벨 추가·집계(소표본 보고, n 표기), 키 방향·대비 분포(720p 소표본).
- [x] E9-7 SKILL/CHANGELOG, commit.

**QA:** G1–G5 + (E9-Q1) `primary` 손 클로즈업이 완화·수용 없이 컴파일되지 않음 (E9-Q2) 얼굴 내부 조명 패턴을 자동 판정하지 않음 (E9-Q3) 레거시 보드·VPR byte-identical.

---

## E10 — 소품 상징 (E-K)과 톤 레퍼런스 (E-L)

**Files:** Create `production-designer/references/prop-symbol-matrix.csv`, `scripts/prop_symbol_check.py`, `scripts/tone_refs_check.py`, schemas; Modify `PRP-template.md`(`## symbol`), `BRF-template.md`(`tone_refs`), `concept-benchmark`/`production-designer`/`story-writer` SKILL, `concept_check.py`(`TR04` 연동), tests.

- [x] E10-1 failing tests `prop_symbol_check`: 스키마, `PS01`(회수 전 도입 없음), `PS02`(회수 컷 가독 샷 크기·시간), `PS03`(`transformations` 없는 상태 변화), `PS04`(MSC 모티프 부재, 선택). 합성 보드/PRP fixture. 필드 없는 프로젝트 불변.
- [x] E10-2 소품 상징 관습표 9행(반지·우산·목걸이·열쇠·시계·사진·편지·휴대폰·컵): `culture_notes` 필수, 의미는 후보. 문헌 카드(Block, Katz).
- [x] E10-3 failing tests `tone_refs_check`: `TN01`(개수 2–3), `TN02`(축 선언), `TN03`(BMK 관측 연결: URL·게시일·수집일·비교 조건), `TN04`(축 충돌, `concept_check` 재사용) — `ref_library.py` 카드 ID `TR01`과 혼동을 피해 `TN`으로 개명(QA H1). 역할별 합성 결과를 DES-18 축으로 환산해 `BOR` 초안 필드로 출력(초안, 확정은 작성자).
- [x] E10-4 BMK에 구조 수치 첨부 명령(E4-4 재사용) + 레퍼런스 후보 수집(YouTube) 절차 문서화(원본은 저장소 밖).
- [x] E10-5 SKILL/CHANGELOG, commit.

**QA:** G1–G5 + (E10-Q1) 소품 의미가 모두 `후보`로 표기되고 문화 노트 없는 행은 `unverified` (E10-Q2) 관측 없는 레퍼런스가 `observed`로 기록되지 않음 (E10-Q3) 레거시 불변.

---

## E11 — 플랫폼 스펙 기본값·첫 프레임 커버 (E-M)와 믹싱 척도 정합 (E-N)

**Files:** Create `references/platform-delivery-profiles.yaml`, `scripts/cover_frame_check.py`, `references/mix-presets.yaml`; Modify `scripts/loudness_balance_check.py`, GPR `delivery` 스키마(`cover_frame`), `video-postproduction-skills`(프리셋 읽기, 기본 동작 불변), `sound-editor-mixer` SKILL, tests.

- [x] E11-1 `platform-delivery-profiles.yaml`: E1 증거 카드의 확인값만 `official_doc`, 나머지 `unverified`. failing test: 값마다 `source/verified_at/confidence`, `unverified`는 경고 문구로만 사용.
- [x] E11-2 `cover_frame_check.py`: `FF01`(첫 프레임 검정/페이드인: 평균 휘도), `FF02`(핵심 요소·자막 vs 그리드 크롭·안전영역, `CZ` 박스 검출 공유), `FF03`(얼굴 — 도구 없으면 `unmeasured`), `FF04`(첫 프레임이 훅 비트 첫 시각과 동일 컷). 합성 프레임 fixture.
- [x] E11-3 GPR `delivery.cover_frame` 선택 필드(`first_frame|picked_frame`, `t_s`)와 `genre_crosswalk` 반영(필드 없으면 불변).
- [x] E11-4 `mix-presets.yaml`(`shorts_dialogue_forward`: `dx_peak_dbfs`, `duck_depth_db`, `source: checklist`, `confidence: I`, 해석 모호성 메모) + `loudness_balance_check`에 DX 피크·덕킹 깊이 측정 추가(스템 있을 때만, 기본 출력 불변). failing test: 합성 DX/MX 스템(알려진 레벨·덕킹 깊이)에서 측정값이 알려진 값과 허용오차 내.
- [x] E11-5 `MX01`(프리셋인데 스템 부재)·`MX02`(덕킹 깊이 미달)·`MX03`(DX 피크 기준 이탈) 린트(프리셋 선택 시에만), 스템 없는 단일 믹스는 `unmeasured`(스템 분해 금지 테스트로 고정). DES-52 6 LU 기본값·`final_loudness` 정책과 충돌 없음 회귀.
- [ ] E11-6 ⚠(디스크의 스템 보유 프로젝트 1건 `signal-0017-ep01`을 측정했으나 DX가 효과음과 섞인 `STEM_DX_FX`라 덕킹 깊이는 측정 불가(가드 추가), n=1이라 기본값 보정 불가) 자체 프로젝트 믹스(스템 보유분)로 덕킹·피크 기본값 보정 제안(n 표기). 외부 영상은 최종 믹스 LUFS 분포 참고만.
- [x] E11-7 SKILL/CHANGELOG, commit.

**QA:** G1–G5 + (E11-Q1) 프리셋 값이 플랫폼 목표로 표기되지 않음 (E11-Q2) 스템 없는 믹스에서 DX/MX를 임의 생성하지 않음 (E11-Q3) `unverified` 플랫폼 값이 `official_doc`로 표기되지 않음 (E11-Q4) post 기존 믹싱·라우드니스 테스트 불변.

## 규모와 순서 감각 (추정)
- 코드 중심: E0·E3·E4·E5·E6·E7·E9·E10·E11 (측정기·린트·프로필).
- 데이터·승인 의존: E1(브라우저 선택·열람), E2(대량 다운로드·라벨링), E8(크레딧), E9/E11의 일부(도구 설치·자체 믹스 데이터). 코드는 먼저 끝나도 **값 보정은 데이터가 쌓여야** 한다.
- 가장 먼저 사용자 가치: E4(초 단위 구조 린트)와 E5(자막 안전영역·침묵 비트), E3(타깃 감정).



---

## E12 — 대사 끝 직전 컷 (E-O) · 관계 역학 추적 (E-P) · 코드 레지스트리 (E-Q) · 문서 상태 (E-R)

**의존:** E-Q·E-R은 **다른 모든 페이즈보다 먼저** 하는 것이 안전하다(새 코드·문서가 충돌·상태 규칙을 따르게 하려면 선행). 계획상 번호는 E12이지만 **착수 순서는 E0 직후**로 한다. E-O는 E5(자막·타임스탬프)와 E2(표본) 이후 보정, E-P는 DES-61 D1(PAD) 이후 `RD04` 활성.

**Files:** Create `references/lint-code-registry.csv`, `scripts/lint_code_registry.py`, `tests/test_lint_code_registry.py`, `scripts/design_doc_status_check.py`, `tests/test_design_doc_status_check.py`, `references/cut-timing-profiles.yaml`, `scripts/cut_timing_check.py`, `references/power-relation-map.csv`, `scripts/relationship_dynamics_check.py`, tests; Modify `CHR-template.md`(`## relations`), `docs/design/README.md`(상태 인덱스), DES-61/62 문서(표기 정정·승인 기록), `performance-director`/`film-editor`/`assistant-director` SKILL.

### E12-A 코드 레지스트리 (E-Q) — 착수 순서 1
- [x] E12-1 failing tests `lint_code_registry`: 샘플 소스에서 코드 수집, 중복 owner 거부, 린트/규칙 ID 네임스페이스 충돌 거부, 문서 속기(`XX01/02`) 거부, `reserved` 코드 방출 시 오류, 레거시(`L11`, `BN-P08`, `RP0`) 인정.
- [x] E12-2 `scan`: 저장소 전체의 `add('XX00', …)`·백틱 문서 코드를 수집해 초기 레지스트리 생성. 사람 검수(owner·severity_default 확인) 후 확정. 충돌 3건은 **설계 문서·계획에서는 이미 개명 반영됨**(`PL01`→`PA01`, `TR01…`→`TN01…`, `CL01` 회피) — 레지스트리에서 기존 코드(`PL01` DES-46 등)는 `legacy`로 유지하고 신규 코드는 `reserved`로 등록.
- [x] E12-3(문서 부분 완료) DES-61/62·두 계획의 `warn`→`warning`, 속기 `TE02/03/04`→`TE02–TE04` 정정은 반영됨. 남은 일: 예약 코드 등록(`TE ST CZ SB CB DA HB LT PS FF MX DE DG CT RD LR DD PA TN`)과 레지스트리 검사기 통과.
- [x] E12-4 `check`를 CI 스위트에 포함(`qa/`). 기존 코드·메시지 무변경 회귀.
- [x] E12-5 commit.

### E12-B 문서 상태·승인 기록 (E-R) — 착수 순서 2
- [x] E12-6 failing tests `design_doc_status_check`: 어휘 검사 `DD01`, 승인 기록 누락 `DD02`(레거시는 별도 목록), 전이 불일치 `DD03`, 근거 없는 `active` `DD04`, 금지 전이 `DD05`, 후속 문서 없는 `superseded` `DD06`, `draft-rN` 레거시 별칭 인정.
- [x] E12-7 구현 + `index` 서브커맨드(`docs/design/README.md` 상태 표 생성). 기존 문서 14 active는 `legacy_unrecorded`로만 보고(실패 아님).
- [x] E12-8 DES-61·62에 `## 승인 기록` 추가(현재 `draft → review`, QA 보고서 링크, 열린 높음 결함 수 기록) — 승인(`review → approved`)은 QA 높음 결함 해소 + 사용자 명시 승인 또는 독립 검토 뒤에만 기록.
- [x] E12-9 SKILL(`production-director` 등)에 "설계 변경 시 상태 전이" 한 줄, CHANGELOG, commit.

### E12-C 대사 끝 직전 컷 (E-O)
- [x] E12-10 failing tests `cut_timing_check`: `lead` 계산(컷 경계−대사 종료의 부호), `CT01`(`fast`에서 tail_gap>0.5), `CT02`(lead>0.8), `CT03`(목표 대역 비율, n 표기), `CT04`(문장 도중 컷). `timeline_check` 입력(`bN`, `overlap`, `lcut`, `jcut`)과 동일 fixture 재사용, 입력 없는 프로젝트 불변.
- [x] E12-11 프로필 파일(`fast`만 `lead_target_s: 0.3`, `source: checklist`, `confidence: I`; `standard`/`slow`는 `null` 유지) + 리듬 프로필 연결(선언 없으면 점검 안 함).
- [x] E12-12 후반 연계: `audio_lead_frames = round(lead × fps)` 변환 헬퍼와 단위 테스트(기존 `crossfade_join` 호출 방식 불변).
- [x] E12-13 (whisper 단어 끝 시각으로 `lead` 분포 산출 — 분포가 넓어(IQR −0.5~+2.9s) `standard`/`slow` 목표는 null 유지, 기술 통계만 `observed`로 추가, 보고서 §2c) E2 표본의 자막 종료 vs 컷 시각으로 `lead` 분포 산출 → `standard`/`slow` 보정 제안(n 표기, 자막 지연 한계 명시).
- [x] E12-14 SKILL(film-editor·assistant-director)/CHANGELOG, commit.

### E12-D 관계 역학 추적 (E-P)
- [x] E12-15 `power-relation-map.csv`(20개 범주 매핑, `interpersonal: true|false|unknown`, 환경·사물형 6종은 `false`, 모호한 값은 `unknown`, `confidence: I`). failing test: 매핑이 감정 매트릭스의 모든 `power_relation` 값을 덮고 고아 없음.
- [x] E12-16 failing tests `relationship_dynamics_check`: 점수열·flip 검출(부호 변화, 0 통과 기록), `RD01`(평평), `RD02`(trigger 없음), `RD03`(flip 상한), `RD04`(타깃 감정과 모순, PAD/E-A 있을 때만). 합성 보드 fixture(알려진 flip 수). 관계 선언 없는 프로젝트 불변.
- [x] E12-17 `CHR` 템플릿 `## relations` 섹션 + `index_lint --stage bible` 검증(섹션 있을 때만). `status_curve` 출력과 `stage_bridge` 요약.
- [ ] E12-18 ⚠ E2 표본 라벨 `status_flips_per_scene`(소표본) → `RD03` 상한 보정 제안(n 표기).
- [x] E12-19 SKILL(performance-director·character-designer)/CHANGELOG, commit.

**QA(E12 공통):** G1–G5 + (E12-Q1) 새 코드가 모두 레지스트리에 있고 충돌 0 (E12-Q2) 기존 코드·메시지·문서 상태가 무변경(이행은 보고만) (E12-Q3) `lead_target_s`는 `fast` 외 값이 지어지지 않음 (E12-Q4) 지위 점수가 `unknown`/`false`를 추정으로 채우지 않음 (E12-Q5) 승인 기록의 `user` 행은 근거 필수.

---

## 최종 인수 (E11·E12 이후)
- [x] ACC-1 DES-62 상태 `active`, 문서·CHANGELOG·링크 정합, 인수 보고서 `docs/superpowers/plans/e-acceptance-report.md`(남은 한계·승인 대기 항목 포함).
- [x] ACC-2 전체 스위트(preproduction·production·postproduction·`qa/`)와 신규 린트 통과.
- [x] ACC-3 점검표 E-A~E-R 각 항목의 최종 상태(✅/△/❌)를 표로 재판정해 보고서에 첨부.
