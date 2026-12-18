# 45 — 액션 타임라인 컴파일·슬롯 방언·프로덕션 배선 (`DES-45`)

- 문서 ID: `DES-45` · 상태: `active` (2026-12-07)
- 진행률: **100%** (Batch 1–5 전체 완료 및 회귀 테스트 통과)
- 근거: `THE FOREST GUARDIAN — CapCut SEEDANCE 2.5 4K` (30s, 1080p/60fps) Flucto CLI 10컷 분석 및 `video-skills` 프롬프트 로직 대조 리뷰

## 1. 배경 및 진단 요약

1. **`compiled.txt` 프로덕션 미연결 (`P0-1`)**: `generation_manifest.py freeze`가 `multishot_compact`용 `VPR-nn.compiled.txt`를 생성하지만, `verify_gmf()`·`compile_state()`·`production/gmf.py`가 여전히 원본 `vpr_path`/`vpr_sha256`만 참조해 컴파일된 프롬프트가 프로덕션 `Clip.prompt`에 연결되지 않았다.
2. **`prompt_compile.py` 블록 손실·배치 오류 (`P0-2`)**: `B2`(연출 의도 `PP-13`)와 `B4`(공간·축)를 삭제하고 `Props:`/`Hands:` 줄까지 제거해 `pattern-ledger.md §3.7`과 충돌했으며, `B7`(네거티브)을 샷 앞 상단에 배치했다.
3. **참조 슬롯·프로바이더 방언 부재 (`P0-3`)**: `refplan`에 `slot_index`가 없고 `generation_manifest.py`가 자산을 알파벳순 정렬하며, `@image1..N` 등 프로바이더별 참조 슬롯 직렬화기(`prompt_dialects.py`)가 없었다.
4. **액션 타임라인 프로필 & 다인원·속도 린트 공백 (`P1-1`~`P1-3`)**: 15~30초 액션용 `action_timeline` 프로필(`MM:SS–MM:SS | BEAT`), 단일 슬롯 다인원(`>2명`) 과밀 경고(`L29`), 선택적 슬로우모션(`tempo: slow_motion | speed_ramp`)과 `B7` 전역 슬로우모션 금지 간의 모순 검사(`L20`)가 없었다.

## 2. 배치 진행률 체크리스트

| 배치 | 범위 | 목표 % | 상태 |
|---|---|---|---|
| Batch 1 | `DES-45` 작성 + `generation_manifest.py`/`production/gmf.py` `compiled.txt` 배선 + 테스트 | 20% | `done` |
| Batch 2 | `cp2/prompt_compile.py` `B2`/`B4`/`Props` 보존 및 `B7` 하단 이동 + 테스트 | 40% | `done` |
| Batch 3 | `refplan_check.py` `slot_index` + `cp2/prompt_dialects.py`(`@imageN`) + 테스트 | 60% | `done` |
| Batch 4 | `action_timeline` 프로필 + `prompt_lint.py`(`L29` 과밀·`L20` 슬로우모션 모순) + 문서 | 85% | `done` |
| Batch 5 | 전체 테스트 스위트(`preprod`, `prod`, `qa`) + 링크 검사 + `100%` 마감 | 100% | `done` |

## 3. 실전 파일럿 검증 및 범용 보강 (2026-12-07)

`Dreamina Seedance 2.0 Mini` (`16:9`, `720P`, `15s`) 실생성 파일럿 및 `Google Flow` (`omni-1.2-flash`) 사전 검증에서 확인된 범용 교훈을 반영했다.

1. **양손 소품 대칭 복제 방지 (`L30`, `prompt_lint.py`)**: 한 손(`left hand`/`right hand`/`왼손`/`오른손`)에 소품을 쥐고 있다고 적으면서 반대쪽 손의 상태(`right hand empty`·`other hand empty`·`빈손` 등)를 빠뜨리면, 영상 생성 모델이 빈손에 같은 소품을 대칭으로 복제하는 결함이 실측됐다. 모든 프로필(`full_8block`·`multishot_compact`·`action_timeline`)에서 `L30` 경고로 사전 검출하고, `B7`에 `no duplicated props/objects` 병기를 권장한다.
2. **공급자별 사전 제약 (범용 라우팅 가드)**:
   - **외부 실사 얼굴 업로드 제한**: 일부 플랫폼(예: Dreamina/CapCut)은 외부에서 업로드한 실사 인물 얼굴 이미지를 초상권 검수(`승인되지 않음`)로 차단하는 반면 환경·장소 플레이트는 통과시킨다. 실사 인물 참조가 필요할 때는 **대상 플랫폼 내장 이미지 생성기로 `CHR`을 생성**하거나 스타일화(`3D`/애니) 에셋 또는 `LOC` 참조 + `CAST LOCK` 텍스트 앵커 조합을 선택한다.
   - **무기·타격 안전 필터 분기**: Google Flow(`omni-1.2-flash`) 등은 직접적 무기·신체 타격 표현(스턴트 표현 포함)을 `UNSAFE_GENERATION`으로 차단하므로, 물리 전투·무기 연출이 필요한 컷은 사전 검증된 허용 모델로 라우팅하거나 P2/P6 단계에서 비폭력·비접촉 동선으로 설계한다.
   - **기계화 반영 (`model-facts` + `L10`)**: `model-facts/_schema.md`에 `external_face_ref_allowed`와 `combat_weapon_policy` 필드를 추가하고 `prompt_lint.py` `L10`에서 검증된 사실 기반 사전 경고를 자동 발행한다.
3. **2-GEN `LOC + prev_tail` 체이닝 & 와이드 엔딩 잔존 재명시**: `video-production-skills/docs/design/02-reference-continuity.md`에 2슬롯 체이닝 레시피(`@image1 LOC` + `@image2 prev_tail`)를 표준화하고, `DES-07`/`DES-12`에 마지막 와이드/풀백 컷에서 잔존 인물·소품 위치를 1줄 재명시하는 규칙을 추가했다.
4. **포스트 VFR 오디오 테일 정규화 & 미세 크로스페이드**: `video-postproduction-skills/postproduction/audio.py`의 `picture_sample_count()`가 Dreamina/CapCut VFR 컨테이너(`r_frame_rate != avg_frame_rate`)에서 `nb_frames / r_frame_rate`로 오디오를 과도 절단하던 버그를 `video.duration` 폴백으로 수정하고, 다중 GEN 네이티브 오디오 접합용 `native_seam_crossfade_filter()`를 추가했다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-07 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 60a6359 | DES-75 §2.4 소급 기록 |
| 2026-12-07 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-07 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 60a6359 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
