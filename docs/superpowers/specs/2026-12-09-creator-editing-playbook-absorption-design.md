# Creator Editing Playbook 흡수 설계 (W13)

- 상태: implemented
- 날짜: 2026-12-09
- 입력: Pi 세션 `01a256df-72b6-7253-ae0c-1b66ccd3b3f9` 및 `/home/declan/work/flucto-refs/`의 `MASTER_PLAYBOOK.md`, 2개 GUIDE, 분석 노트
- 실행 계약: `references/creator-editing-playbook.md`
- 대상 경로: `R-BRANDED-SHORTS-EDIT`

## 결정

원본 `Wbrye-4mEuE` 가이드의 상당 부분은 W11에서 이미 구현됐다. 따라서 마스터 플레이북 전체를 복사하지 않고, 추가 5개 영상에서 아직 없던 4개 실행 게이트만 흡수한다.

1. 러프컷 계획 승인: 단어 전사 + 생성된 오디오 파형 이미지(`pipeline/roughcut-waveform.png`)를 함께 사용하고, verbal marker/clap sync는 캡처·컷 준비 지침으로 기록한다.
2. 스토리보드 승인: 비트마다 `you_say/on_screen/working`을 강제하고 proxy render 전 사람 승인을 요구한다.
3. 사운드 큐레이션: 사람 청강 기반 Yes/Maybe/No를 마스터 전 승인한다. 수치 예산은 참고값이며 기존 DES-30을 완화하지 않는다.
4. 하드웨어 보고: 마스터 전 실제 CPU/OS/ffmpeg/encoder/GPU probe를 남기고, 특정 GPU를 전제하지 않는다.

## 비목표

- HyperFrames 특정 제품 의존, 레이어 단위 영상 역설계, 비트별 독립 렌더 캐시, Trial Reels/리컬러 변형, 월간 아웃라이어 분석 자동화는 이번 범위가 아니다.
- 크리에이터 주장 수치는 검증된 사실로 기록하지 않는다.

## 구현

- `scripts/branded_shorts_kit/edit_pipeline.py`: `init_pipeline`, `approve_pipeline`, `hardware_report`, `validate_pipeline`, `check_pipeline`
- `scripts/branded_shorts.py`: `init-pipeline`, `approve-pipeline`, `check-pipeline`, `hardware-report` 서브커맨드
- `scripts/branded_shorts_kit/render.py`: proxy/master render 전 파이프라인 게이트 차단
- `scripts/stage_bridge.py`: 필수 읽기와 다음 명령 안내에 W13 게이트 연결
- `qa/test_branded_shorts_e2e.py`, `qa/test_stage_bridge.py`: 게이트 및 브리지 회귀 테스트

## 검증

- `python3 qa/run_gates.py --quick` — 17/17 gates passed
- `python3 -m pytest qa/test_branded_shorts_e2e.py qa/test_stage_bridge.py::test_stage_bridge_detects_branded_shorts_edit_project qa/test_check_md_links.py -q` — 7 passed
