# 93 — 영상 모델 카드와 일일 동기화 (`DES-93`)

- 문서 ID: `DES-93` · 상태: `draft`
- 연계: [씬 프롬프트 공식](../../../references/scene-prompt-formula.md) · [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md)
- 결정: 2026-12-24 Declan, B안(모델 카드) · 대상은 Higgsfield의 영상 모델 전부

## 1. 문제
`scene_prompt_compile.py`는 모델을 구분하지 않았다. 길이·참조 수·태그·대사 문법이 모델마다 다르고, Higgsfield의 모델 목록은 수시로 바뀐다.

## 2. 구조
```text
model_sync.py (매일 09:00) ─ Higgsfield models_explore ─▶ references/model-cards/cards/<id>.json
                                                          references/model-cards/CHANGELOG.jsonl
대본·보드·scene-direction.json ─▶ 클립 나누기 ─▶ 참조 고르기 ─▶ 방식별 작성기 ─▶ 검사 ─▶ 06_prompt/VPR-*
                                   (카드 길이)     (카드 역할·장수)   (families.yaml)     (규격·규칙·싱크)
```
| 파일 | 내용 | 누가 고치나 |
|---|---|---|
| `references/model-cards/cards/<id>.json` | 제원(Higgsfield), 방식, 상태 | 동기화만 |
| `references/model-cards/families.yaml` | 방식별 문법, 규칙, 근거, 필요 기능 | 사람 |
| `references/model-cards/hosts.yaml` | 호스트 별칭·한도 덮어쓰기 | 사람 |

## 3. 검사 등급
- **차단(block)**: 카드 제원 위반(길이·해상도·비율·역할·장수), 벤더·Higgsfield가 명시한 한도(글자 수, 지원 언어, 음향 불가), 컷·대사 싱크 불일치.
- **경고(warn)**: 권장 사항과 제작자 경험. 코드가 `evidence: creator` 규칙의 `block`을 거부한다.

## 4. 컷·대사 싱크
모든 보드 컷이 정확히 1개 SHOT에, 모든 대사가 1회 원문 그대로, 클립 안에서 끝나야 한다. 클립은 대사가 이어지는 컷 사이에서 나누지 않는다.

## 5. 일일 동기화
- systemd user timer `video-model-sync.timer`, `OnCalendar=*-*-* 09:00`, `Persistent=true`(꺼져 있었으면 켜진 뒤 실행), linger 필요.
- 인증: `pi mcp list`가 토큰을 갱신한 뒤 `~/.pi/agent/mcp-auth.json`의 access token을 읽어 호출한다. Higgsfield CLI는 OAuth 클라이언트가 달라 모델 일부가 빠지므로 쓰지 않는다.
- LLM을 호출하지 않는다. 크레딧이 들지 않는다. 저장소를 커밋·푸시하지 않는다.

| 변경 | 처리 |
|---|---|
| 모델 추가 | 카드 생성. 방식이 안 맞으면 `generic` + 검토 표시 |
| 제원 변경(길이·장수·해상도·모드·역할) | 반영 |
| 모델 삭제 | 카드 `status: removed`, 컴파일 차단 |
| 방식이 필요로 하는 기능이 사라짐 | **보류**: 이전 카드 유지, 보고 |
| 길이·장수 정보를 더는 읽을 수 없음 | **보류** |
| 목록 급감(이전의 80% 미만, 또는 삭제 > max(5, 10%)) | **전체 차단** |

종료 코드: 0 정상, 2 차단·보류 있음(유닛 실패로 표시), 1 조회 실패.

## 6. 변경 로그 형식 (`CHANGELOG.jsonl`, `model-change-v1`)
```json
{"v":1,"ts":"2026-12-24T09:00:03+09:00","run":"20261224T090003","model":"seedance_2_6","change":"changed","status":"applied","fields":{"duration.max":[20,30]},"reason":""}
```
`change`: `added|changed|removed|restored|held|blocked_run` · `status`: `applied|blocked`. 변화가 없으면 줄을 쓰지 않는다. 같은 보류는 한 번만 기록한다. 마지막 실행 결과는 `~/.local/state/video-skills/model-sync/last-run.json`.

## 7. 한계
- 방식별 문법의 상당 부분은 Higgsfield 경로에서 실제 생성으로 검증하지 않았다(`families.yaml`의 `verified: false`).
- 편집 전용 모델과 도구(업스케일 등)는 카드만 있고 씬 프롬프트를 컴파일하지 않는다.
- `prompt_assemble.py`의 8블록 경로와 `prompt-profiles/`는 그대로다.
