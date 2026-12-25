# 보컬·대사 분리 — 선택 경로 계약

> 상태: **인터페이스·게이트 문서**(op 미구현). E2 1차(2026-12-25): **불합격** — 배경 스템 기준 미달, 모델 라이선스 미확인. [E2 결과](../../docs/research/e2-2026-12-25/results.md). 근거등급 E1(2026-12-25 GitHub API/LICENSE 파일 확인). E2 재현 전에는 "지원"으로 표기하지 않는다. 불변 경계: 분리는 **기존 오디오의 분석·편집**이며 새 소리를 생성하지 않는다(DES-76/77). 후보 원장: [ledger](../../docs/research/candidates/ledger.md).

## 1. 후보와 E1 검증
| ID | 후보 | 라이선스(1차 확인) | 활동성 | 제약 |
|---|---|---|---|---|
| M8 | Ultimate Vocal Remover (`Anjok07/ultimatevocalremovergui`) | 저장소 LICENSE는 **UVR 코드만** 포괄. 라이브러리·모델은 각자 라이선스(THIRD_PARTY_NOTICES, 다운로드 센터에 모델별 표시) | 별 2.8만, 2026-12-18 푸시 | **모델별 라이선스를 사용 시점에 개별 확인**해야 한다. 코드 라이선스를 모델에 확장 적용 금지 |
| M9 | MMAudio (`hkchengrex/MMAudio`) | MIT | 2026-02 푸시 | **생성형(무음 영상→효과음)** — 포스트 금지. 프로덕션 Wave 2 요청 후보로만 기록(기각 유지) |
이 호스트: `audio-separator`는 격리 환경 `~/.venvs/pp-e2`에만 설치(2026-12-25, 사용자 동의). `demucs` 없음.

## 2. 사용 조건 (이 경로를 여는 경우만)
`native` 클립 오디오에서 대사와 배경음(음악·소음)이 섞여 있고, 프로덕션이 분리된 스템을 주지 않았으며 `dialogue_chain`(`clean_dialogue`)만으로 불충분할 때.
- 우선순위: 프로덕션 스템 재요청 → 기존 `dialogue_chain`/`room_tone_fill` → 분리 모델(마지막 수단).
- 분리 결과는 **제안 스템**이다. 원본 오디오는 그대로 보존한다.

## 3. 계약
```
request:  { op:"separate_stems", input:{path,sha256}, model_id, model_license_ok:bool, consent_ref }
response: { status:"ok"|"needs_user_action"|"blocked",
            outputs:[{role:"dialogue"|"residual", path, sha256}],
            evidence:{ backend, version, model_id, model_license, elapsed_s },
            qa:{ listening_required:true, null_test_db, seam_check } }
```
- `model_license_ok=false`면 `blocked`.
- `null_test_db`: (원본 − (대사+잔여)) 잔차의 dBFS. 합이 원본을 재구성하지 못하면(임계는 E2에서 샘플로 정한다) 불합격.
- `listening_required=true`는 고정이다. 대사 훼손(음절 끝 잘림·물결 아티팩트)은 청취로만 확인한다.

## 4. 도입 게이트
1. E1 완료(위). 2. 설치 계획+명시 동의. 3. E2: 승인 샘플에서 null test·청취 기록(합격 기준은 사전에 확정). 4. 통과 시 CRL 승격 또는 op 구현.

## 5. 하지 말 것
- 모델 라이선스 미확인 상태로 사용 금지. 분리 실패/불합격 시 원본 오디오 유지.
- 분리된 보컬을 다른 소스에 재사용(보이스 클론 등) 금지 — 권리와 DES-76/77 경계 밖이다.
