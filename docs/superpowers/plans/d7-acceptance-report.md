# DES-61 인수 보고서 — 연출 실현 루프 (감정·조명·사운드·인물·환경 → 컴파일 → 측정 → 비교 → 학습)

작성 2026-12-14. 근거: 계획 `2026-12-14-direction-realization-loop-phases.md`, 파일럿 `docs/research/2026-12-14-d7-pilot-report.md`.

## 1. 요약
- L0–L5(자료 출처 → 스키마 → 컴파일러 → 측정기 → 비교 → 결과 원장·보정·승격)가 **코드와 테스트로 닫힌 고리**로 연결돼 있다.
- **DES-61은 2026-12-15에 `active`로 올렸다.** D7-1b(실제 생성 2컷, 사용자 승인 크레딧 18)를 마쳤고 파일럿이 결함 3건(F4–F6)을 드러내 수정했다. **그러나 "절이 실제 결과를 좋아지게 하는가"는 여전히 검증되지 않았다**(대조군 없음, n=2, 사람 리뷰어 없음). D6-5/6(라벨 데이터)이 없어 모든 규칙은 `I`, 임계 보정과 승격은 닫혀 있다.
- 독립 검토(G4)를 주장하지 않는다. 구현·QA는 같은 에이전트가 수행했다(하위 에이전트 미사용).

## 2. 완료 기준(설계 §11) 판정
| # | 기준 | 판정 | 근거 |
|---|---|---|---|
| 1 | 대사 드라마에서 `emotion_id`만 적으면 조명·분장·환경 절이 VPR 컴파일 결과와 사이드카 동결 해시에 들어간다 | ✅ | `qa/test_direction_compile.py`, 파일럿 e2e(9컷 모두 절 > 0, 패킷 해시 기록, `verify_gmf`가 변경 감지) |
| 2 | 비드라마 감정 9종 이상이 6개 매트릭스 연결까지 `validate` 통과, 강도 1·혼합·아크 검사 동작 | ✅ | 신규 `EMO-23..34`(12행), 가족·PAD 맵, `emotion_arc`(DA01/02), `emotion_curve`(DA03/04) |
| 3 | 최소 5종 측정기가 fixture에서 기대/관측 비교 JSON을 만들고 측정 불가는 `unmeasured` | △ | 실측 4종(키 방향·색 온도·사운드 활동·룸톤)과 표정(가짜 백엔드 계약 테스트). **표정·군중은 승인된 도구가 없어 실제 측정기가 아니다.** 측정 불가는 전부 `unmeasured`+사유 |
| 4 | `sound_rule` → MSC 초안이 생성되고 sound-designer 확정 전에는 소비되지 않는다 | ✅ | `score_map.py draft-from-direction`(소비 불가 초안), 패킷 `sound.inject: false` |
| 5 | EXP·ENVSTATE·ACOUSTIC이 컴파일에 반영되고 컷 간 상태 모순 검사가 동작 | ✅ | `expression_profile`, `envstate`(DE01/02, 태양 위치 검증), `acoustic_profile`(DS01/02); 음향은 패킷에만(프롬프트 미주입) |
| 6 | 결과 원장·승격 규칙 구현, 실제 데이터 전에는 모든 규칙 `I` | ✅ | `outcome_ledger`, `direction_calibrate`, `rule_promote`; 데이터 문이 닫혀 있음(표본 미달 → `deferred`/`hold`) |

## 3. 단계별 상태
| 단계 | 상태 | 비고 |
|---|---|---|
| D0 출처·증거 카드 | 부분 | 출처 서지 16건 OpenAlex로 확인(본문 미열람), 6건은 일치가 약해 unverified, KNU 사전은 라이선스 미명시로 사용 금지. **본문을 읽은 카드는 오픈액세스 2편에서 3장뿐**(목표 ~30장 미달: 나머지는 유료·미열람) |
| D1 스키마 v2 | ✅ | 가족·PAD 맵(원본 CSV 헤더·행 동결), 신규 감정 12행, 아크 |
| D2 인물·환경·음향 | ✅ | CHR/ENV/LOC 구조화 섹션, `bible_blocks`, IX19–IX21 |
| D3 컴파일러·게이트 | ✅ | `direction_compile`, `direction_gate`(DG01/02, `CP2_DIRECTION=off|warning|on`) |
| D4 측정기 | ✅(제한적) | 4종 실측 + 표정(MediaPipe 백엔드, 승인·설치 완료). 군중은 도구 없음. **표정 극성 공식은 눈물 연기를 놓쳤다**(파일럿 컷2), 미소 채널은 검증(끝 프레임 평균 0.71, 중립 0.007) |
| D5 비교·리뷰 연결 | ✅ | `dir_*` 전부 `warning/info`, 기계 reject 없음, 승격은 시청·확인·검수자 기록 필요 |
| D6 원장·보정·승격 | △ | 코드·사전 등록 완료. D6-5 드라마 밖 코퍼스 수행(n<30이라 P 후보 없음, 대비비 비교기 결함 발견·정정). **라벨된 제작 컷 실데이터 2건뿐**(D6-6 대기) |
| D7 파일럿 | ✅(제한적) | 생성 없는 구간 + 실제 생성 2컷(보고서 §7). 대조군·사람 리뷰어 없음 |

## 4. 대기 항목
- D0-5(유료 문헌 열람 경로), D6-6(라벨된 실제 제작 컷 30건 이상). 자세한 목록은 `e-acceptance-report.md` §4.

## 5. 검증 (2026-12-14)
| 스위트·게이트 | 결과 |
|---|---|
| `video-preproduction-skills/tests` | 1448 passed |
| `qa/` | 815 passed |
| `video-production-skills/tests` | 259 passed, 1 skipped |
| `video-postproduction-skills/tests` | 전 파일 통과(3회 분할 실행: 474 + 18 + 139). 첫 실행에서 `test_package`가 `runtime schema drift`(post-state·intake-revision)로 실패 → D3의 `EditBrief.grade_intent` 추가로 생긴 스키마 미반영이었고 `schemas/*.json`을 모델에서 재생성해 해결(추가 63줄뿐, 이전 단계에서 포스트 스위트를 돌리지 않아 놓친 회귀) |
| `basedpyright postproduction` | 0 errors |
| `lint_code_registry.py check` · `design_doc_status_check.py check` · `check_md_links.py` · `check_skills.py` | OK / 오류 0 / 깨진 링크 0 / 지적 0 |
| 진행률(`plan_progress.py`) | TOTAL 118/143 = 82.5%  / blocked(⚠)=25  / excl. blocked: 100.0% |

## 6. 정직한 한계
- 측정은 대리 지표다: 키 방향은 얼굴이 아닌 **장면 휘도 기울기**, 색 온도는 **회색세계 추정**, 표정·군중은 **도구 없음**. 소리는 활동 대리 지표이며 **valence(극성)는 출력하지 않는다.**
- 모든 임계는 출발값이고 `tolerance_basis: uncalibrated`다. 사전 등록 계획(`references/calibration-plan.yaml`)의 검정력 계산으로 그룹당 최소 25(d=0.8) 라벨이 있어야 보정이 시작된다.
- 파일럿이 찾은 결함 3건(F1 suppress 프로필의 감정 평탄화, F2 고정 절 예산, F3 야간 치환의 용어 사전 의존)은 F1·F2를 고쳤고 F3은 한계로 기록했다.
