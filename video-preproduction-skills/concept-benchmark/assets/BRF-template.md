# BRF — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## 범위

목적 / 대상 / 플랫폼 / 언어 / 종횡비 / 길이

## 고정 제약

권리·비용·금지·사용자 정지점

영상 제작이면 일관성 예산의 예시(주 로케이션·동시 등장 인물·반복 소품 수)를 함께 적을 수 있다. 상한이 아니라 기획 판단 기록이다.

## 미정

unknown 항목 및 확인 조건

## 제작 티어 (선택)

- `production_tier`: `studio_full` (기본) | `hybrid_still_i2v` | `silent_animatic`

## tone_refs

선택. 톤을 빌려 올 레퍼런스 2~3개(구조화 JSON). 작품을 통째로 따르지 않도록 가져오는 축과 가져오지 않는 축, 차용 한계를 적고, 각 레퍼런스는 BMK 관측(URL·게시일·수집일·비교 조건)에 연결한다. `scripts/tone_refs_check.py check`가 `TN01–TN04`를 낸다.

```json
{"tone_refs": [{"ref": "BMK-03", "role": "tone", "axes_taken": ["pacing", "color"], "axes_rejected": ["dialogue_density"],
                "borrow_limit": "원칙만, 장면·대사·구도 복제 금지"}]}
```
