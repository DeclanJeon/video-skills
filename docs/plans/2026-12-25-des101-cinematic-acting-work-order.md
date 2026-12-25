# DES-101 작업지시서 — 고밀도 시네마틱 연기·FACS AU·서브비트·리스너 리액션·보컬 다이내믹스 컴파일

- **작성일:** 2026-12-25
- **설계 정본:** [DES-101](../../video-preproduction-skills/docs/design/101-cinematic-acting-subbeats-facs-and-vocal-dynamics.md)
- **목표:** 긴 컷 내부 서브비트 감정 궤적, `emotion-facs-map.csv` 기반 자연어+FACS AU 이중 표기, 오프스크린 L-Cut 리스너 침묵 3단계 연기, 보컬 다이내믹스·과장 억제 가드, 모델 길이별 자동 분할 어댑테이션을 `cp2/cinematic_acting.py`로 구현하고 전체 프롬프트 컴파일러에 배선한다.

## 작업 목록

| # | 대상 파일 | 변경 내용 | 완료 기준 |
|---|---|---|---|
| W1 | `video-preproduction-skills/scripts/cp2/cinematic_acting.py` (신규) | `load_facs_map()`, `AU_GLOSS`, `plan_model_splits()`, `validate()`, `compile_acting_blocks()` 구현 (IX17/L8 안전 보장) | 4대 연기 축 컴파일 + 단클립 자동 분할 계획 산출 |
| W2 | `video-preproduction-skills/scripts/cp2/prompt_compile.py` | `compile_prompt()` 및 `compile_for_model()`에 `cinematic_acting.compile_acting_blocks()` 연동(`B2`/`B5`/`B6`/`B7`·`provider_params`·모델별 `separate_field`/`positive_rewrite`/Runway 컴팩트 어댑테이션) | 신규 키 없을 때 100% 불변, 있을 때 모델 방언별 정확 컴파일 |
| W3 | `video-preproduction-skills/scripts/scene_prompt_compile.py`, `scene_production_emit.py` | `scene-direction.json`의 DES-101 5개 연기 키(`acting_sub_beats`, `facs_acting`, `listener_reaction`, `vocal_dynamics`, `acting_restraints`)를 프롬프트 렌더링 및 사이드카로 전달·보존 | `build_sidecar()` 및 `render()`에서 데이터 유실 0건 |
| W4 | `video-preproduction-skills/performance-director/SKILL.md`, `video-production-skills/production-supervisor/SKILL.md`, `video-preproduction-skills/CHANGELOG.md` | DES-101 연기 밀도 작성 규칙·프로덕션 프레임 보완 연동·변경 기록 추가 | `check_md_links.py` 0 broken links |
| W5 | `video-preproduction-skills/tests/test_des101_cinematic_acting.py` (신규) | 6대 시나리오 단위·통합 테스트 작성 및 전체 영향 pytest·거버넌스 검증, 커밋·`DES-101` `active` 승격·`STATUS.md` 갱신·푸시·세컨드브레인 로그 | 신규·기존 테스트 전부 통과, 거버넌스 0 오류 |
