# AI 1인칭 숙련 POV & 반-광고(Anti-Ad) 바이럴 스킬 고도화 설계 스펙

- 작성일: 2026-12-03
- 근거 분석: YouTube `이삭토스트 1인칭 알바생 시점` (`usDNtljdgMI`, 795만 뷰 / 7.61일 / 전체 댓글 9,287건 전수 분석)
- 정본 계약: [DES-32](../../../video-preproduction-skills/docs/design/32-ai-pov-mastery-and-anti-ad-contract.md)

## 목표
실사 1인칭 고인물 브이로그의 바이럴 구조(무서론 작업 몰입 + 타이쿤 리듬 + BGM 0% 현장 폴리 + 숨은 프로 디테일 + 내부자 진실 자막 + 반-광고/B급 밈 썸네일)를 **AI 영상 생성의 물리적 제약(4~6초 클립, 손·소품 붕괴, 거짓 UGC 사칭 리스크)**에 맞게 재설계하여 `video-skills` 전 단계(S0→P0→P1/QA1→P2/P3/P4→P6/QA5→P7)에 통합한다.

## 변경 모듈 (Modules 1–7)
1. **분류·라우팅 (`S0`)**: `competence_pov`, `anti_ad_pov` 하위장르 및 `O-POV-MASTERY`, `O-ANTI-AD` 오버레이 추가 (`genre_profile.py`, `concept-taxonomy.ext.yaml`, `genre-aliases.yaml`, `keys.yaml`).
2. **벤치마크·카드 (`P0`)**: `BMK-POV-01` 실측 레코드 및 `subgenre.competence_pov.yaml`, `subgenre.anti_ad_pov.yaml`, `format.cf.yaml` 확장.
3. **계약·리듬 (`P1–P4`)**: `DES-32` 계약 문서 + `drama_rhythm_lint.py --profile pov_mastery` 추가.
4. **결함·QA1 (`QA1/QA5`)**: `realism-defects.md` 신규 `RLM` 3종(`rlm_hand_tool_fusion`, `rlm_commercial_gloss`, `rlm_slop_generic`) + `DES-04` R6/R8 체크 보강.
5. **썸네일 (`DES-29`)**: `thumb.raw_pov_meme.yaml` (3슬롯, `seed` 등급).
6. **후반 (`P7`)**: `longform-ko-insider-dry.json`, `shorts-ko-insider-dry.json` + `sound-editor-mixer` `diegetic_asmr_only` 프리셋 + `stage_bridge.py` 자동 연결.
7. **회귀·단위 테스트**: 기존 전체 스위트 무손상 + 신규 단위 테스트 추가.
