# 92 — 액션 기법 카드와 프롬프트 조합 (`DES-92`)

- 문서 ID: `DES-92` · 상태: `draft`
- 연계: [DES-12](12-action-direction-contract.md) · [DES-45](45-action-prompt-compilation-and-slot-dialects.md) · [DES-90](90-action-frame-pack-and-microcut-choreography.md)

## 1. 문제
액션 관찰(관찰 카탈로그의 `X` 행)은 문장 기록일 뿐이라 프롬프트에 반영되지 않았다. 2026-12-23 시험 생성에서 동작 이름만 쓴 컷은 정지 자세가 나왔고, 클립 사이에 의상·날개 색이 바뀌었다.

## 2. 설계
| 층 | 내용 |
|---|---|
| 카드 | `video-prompt-engineer/references/action-technique-cards.yaml`. 역할, 샷별 `edit_s`(편집 길이)·`gen_s`(생성 길이), 몸 변화 단계 2개 이상, 카메라, 결과 확인 조건, 근거 카탈로그 ID |
| 조합 | `scripts/action_cards.py compile`. 비트 순서를 클립으로 묶고, 인물·상태·화면 방향을 모든 클립에 반복한다 |
| 검사 | `AC01` 없는 카드, `AC02` 치환값 누락, `AC03` 동작 이름만 있는 메모 |
| 검증 | `action_cards.py record`로 모델별 `works|partial|fails`와 근거를 남긴다. `fails` 카드는 조합에서 거부한다 |

`mode: cut_edit` 카드는 컷 위치가 핵심이라 단독 클립으로 생성하고 편집에서 `edit_s`로 자른다. `in_clip` 카드는 최대 길이까지 한 클립에 묶는다.

## 3. 범위와 한계
- 카드는 특정 작품의 장면이 아니라 동작·컷 구조만 담는다. 인물·소품·장소는 작품의 것을 넣는다.
- 상태가 `untested`인 카드는 생성 모델에서 재현이 확인되지 않은 후보다.
- 컷 길이는 모음 영상에서 관찰한 근사값이다.

- 자체 자료에 없는 기법은 외부 참고 영상의 프레임에서 구조만 추론해 `external:frameatlas:<id>`로 표시한다. 원문 프롬프트는 옮기지 않는다.

## 4. 수용 기준
`tests/test_action_cards.py` 통과. 생성 검증은 크레딧 승인 뒤 별도로 한다.
