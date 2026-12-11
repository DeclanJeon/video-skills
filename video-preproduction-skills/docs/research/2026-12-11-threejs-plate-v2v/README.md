# Three.js 플레이트 V2V 전이 실험 (2026-12-11) — DES-50 §5

**상태: 완료 — PASS(시각 QA)**, 2회 생성, 30크레딧(1924→1894).

## 결과 요약

| 실행 | 결과 | 크레딧 | 시간 |
|---|---|---|---|
| t1 | rc=0, 1.74MB, 5.03s | 15 | 120.5s |
| t2 | rc=0, 1.67MB, 5.03s | 15 | 131.6s |

두 출력 모두 명세대로 **좌→우 보행, 피사체 정체성·의상 유지, 걸음 연속성**을 보였다.
판정 근거(시각 스트립, 6프레임 등간격):
- `t1_control_bonedry.png` — 대조군(BoneDry 플레이트, 2026-12-08)
- `t1_candidate_threejs.png` / `t2_candidate_threejs.png` — Three.js 플레이트 결과
- `plate_strip.png` — 입력 플레이트(기둥 사이를 걷는 스틱 마네킹)

## 핵심 발견

1. **t2는 플레이트의 기둥(pillar) 프롭까지 전이했다.** 출력에서 남자가 기둥들 사이를 지나가는
   공간 구조가 플레이트와 같은 배열로 나타난다. 스틱 마네킹·박스 프록시 수준의 플레이트도
   V2V가 동작뿐 아니라 공간 단서를 읽는다는 증거.
2. t1은 보행은 정확하나 기둥이 난간/벽 형태로 변형됐다(장면 전이 부분 성공). 생성 분산 범위.
3. 대조군(BoneDry)과 비교해 품질 차이를 식별할 수 없다. 같은 프롬프트·설정에서 같은 수준의
   보행 컷이 나왔다. **Three.js 폴백 플레이트는 V2V 입력으로 사용 가능**하다(DES-50 §5의 유료 검증 완료).
4. 카메라 이동량 재현이 낮은 기존 한계(2~22%)는 엔진과 무관하게 동일하게 적용된다. 이 실험의
   B4-WALK는 정적/완만 추적 카메라라 해당하지 않는다.

## 차단과 우회 기록 (재현 시 참고)

- gflow-cli 0.116.0/0.117.0은 Flow UI 변경(ffroliva/gflow-cli#1946)으로 로컬 파일 `video edit`이
  `UiSelectorDriftError`(exit 23, 미과금)로 실패했다 — 첨부 후 두 번째 설정 패스에서 모델 피커
  (`arrow_drop_down`)를 찾지 못하는 형태.
- **로컬 패치로 해결**: PR #1947(draft)을 설치본(`~/.local/share/uv/tools/gflow-cli/`)에 적용 —
  첨부 후 패스에서 피커가 완전히 없을 때만 경고 후 진행(사전 바인딩 + jIps6 와이어 검사·크레딧
  상한 fail-closed는 그대로). 패치 후 첫 실행에서 2/2 성공.
- 백업: `/tmp/mc_common.py.bak`, `/tmp/migrated_video_edit.py.bak`. 원복은
  `uv tool install --force --reinstall gflow-cli` 또는 다음 업그레이드 시 자동.
- upstream에 패치가 머지되면 로컬 패치는 필요 없어진다.
- PR 유효성 증거(실과금 2/2 성공)를 upstream 이슈에 보고함: https://github.com/ffroliva/gflow-cli/issues/1946#issuecomment-7623055875
