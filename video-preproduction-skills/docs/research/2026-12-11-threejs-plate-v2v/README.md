# Three.js 플레이트 V2V 전이 실험 (2026-12-11) — DES-50 §5

**상태: BLOCKED(외부)** — Flow UI가 2026-12-08 이후 바뀌어 gflow-cli(0.116.0·0.117.0)가 로컬 파일 `video edit`을 제출하지 못한다. 크레딧 차감 없음(1924 유지). upstream 이슈 ffroliva/gflow-cli#1946과 같은 부류의 셀렉터 드리프트(`UiSelectorDriftError`, exit 23).

## 시도 기록
- t1/t2 (0.116.0): exit 23, `charged: no`. 인시던트 스크린샷(`incident_flow_ui.png`)은 업로드 메뉴만 열린 채 클립이 붙지 않은 상태.
- gflow-cli를 0.117.0으로 업그레이드 후 t1/t2 재시도: 동일. 2026-12-11 세 번째 재시도(같은 날 추가)도 동일하게 exit 23, 크레딧 1924 유지. #1893에서 말한 일시적 보너스 대화상자 형태가 아니라 구조적 UI 변경으로 판단(2회 연속 동일 지점 실패).

## 준비된 것(무료, 완료)
- `plate_threejs_B4-WALK.mp4` — B4-WALK 명세+extras를 Three.js 엔진으로 렌더(120프레임 720p24). `plate_strip.png` 검증: 좌→우 보행·방향 표지 정상.
- `frame-script_B4-WALK.json` — 렌더 입력.
- `submit_t3.py` — 대조 실험 스크립트. gflow-cli가 고쳐지면 `python3 submit_t3.py` 한 줄로 재실행(같은 프롬프트·모델·설정, `--max-credits 30`, 2회+120초 간격).
- 대조군: `../2026-12-08-b4-motion-transfer/results/v2v_B4-WALK.mp4`(BoneDry 플레이트, PASS, 15cr).

## 재개 조건
1. gflow-cli 업데이트로 #1946 계열이 해결되거나(`uv tool upgrade gflow-cli` 후 `gflow video edit` 스모크),
2. 실패 지점이 달라지면 인시던트 번들을 근거로 판단을 갱신한다.
