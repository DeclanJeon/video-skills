# 하네스 어댑터 (DES-36 B6)

단계 누락과 프리 미완결 진입의 **강제는 하네스가 아니라 스크립트에 있다**: 등록 잠금(`video-preproduction-skills/scripts/ledger.py register` → `cp2/stage_gate.py`)과 진입 잠금(`scripts/project_pre_to_pro.py`)은 Pi·Claude Code·Codex·OpenCode 어디서든 같은 Python 명령으로 동작한다. 훅은 위반을 더 일찍 알려 주는 선택 기능이다.

## 어댑터

`python3 scripts/stage_hook.py [--project <ROOT>]` — `stage_bridge.py --strict --json`만 호출해 한 줄 상태와 위반 목록을 출력한다. 판정 로직이 없고, `ledger.json`이 있는 프로젝트(현재 디렉터리의 상위 6단계 안)가 아니면 아무것도 출력하지 않으며, 항상 종료 코드 0이다(작업을 막지 않음). 막는 것은 위 두 잠금의 몫이다.

## 하네스별 연결 (근거 표기)

| 하네스 | 연결 지점 | 근거 상태 |
|---|---|---|
| Pi | extension 이벤트 `tool_result`(도구 실행 뒤) 또는 `agent_settled`(작업 정지 뒤)에서 위 명령 실행 | Pi 설치본의 `docs/extensions.md`에 이벤트가 문서화돼 있음(이 세션에서 확인). 이 저장소는 extension을 포함하지 않으며 전역 등록은 사용자 승인 후 별도 작업 |
| Claude Code | settings 훅(도구 실행 후·응답 종료 시) | 이 세션에서 확인하지 않음 |
| OpenCode | 플러그인 이벤트(도구 실행 후) | 이 세션에서 확인하지 않음 |
| Codex | 훅 지원 범위 미확인 | 이 세션에서 확인하지 않음. 없으면 생략해도 잠금은 유효 |

미확인 항목은 해당 하네스의 공식 문서로 확인한 뒤에만 연결한다. 어떤 하네스에서도 이 어댑터에 판정 로직을 복사하지 않는다(`qa/test_stage_hook.py`가 확인).

## 잠금 우회(테스트·마이그레이션 전용)

- `CP2_STAGE_LOCK=off`: 등록 잠금·진입 잠금을 끈다(경고 출력). `Ledger.register(..., enforce_stage=False)`도 같다.
- `CP2_CREDIT_GATE=off`: GEN 예약 전 예상 크레딧 승인 확인을 끈다(경고 출력).
- 실제 제작 세션에서는 설정하지 않는다.
