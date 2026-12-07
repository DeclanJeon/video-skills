# genre-kb — 장르 코퍼스 도구 (DES-21 구현, 1차)

설계: `video-preproduction-skills/docs/design/21-genre-reference-corpus-pipeline.md`
근거: `docs/research/2026-12-01-genre-corpus-pilot*.md`

## 원칙 (파일럿 결과)
- 판독 스키마 **v3**에서 카메라 움직임·앵글을 뺐다. 신뢰도 문서 `reliability.json`에 κ≥0.70으로 기록된 필드만 집계에 쓴다.
- 영상 하나 = 표본 하나. 장르 비교는 순열 기준선과 **가족오류 보정(max-|δ|)** 으로 판정한다. 통과 못 하면 "후보 없음"을 그대로 출력한다.
- **외부 모델 호출은 `--approve-external` 없이는 하지 않는다.** 기본 동작은 계획·검증·추정뿐이다.

## 도구
| 파일 | 역할 | 네트워크 |
|---|---|---|
| `tools/ann_schema.py` | v3 판독 줄 파싱·검증 | 없음 |
| `tools/sample_sheets.py` | 영상 → 3구간 윈도우 → 3프레임 시트 이미지 (ffmpeg) | 없음 |
| `tools/annotate_batch.py` | `plan` 작업 파일 생성 · `dry-run` 규모 추정 · `run` 실행기(승인 필요) · `validate` 결과 검증·재시도 목록 | `run`만, 승인 시 |
| `tools/aggregate.py` | 영상 단위 특징 → 장르 비교 → 순열·FWER 판정 | 없음 |

## 테스트
`python3 -m pytest genre-kb/tests -q`

## 알려진 한계
- 컷 검출(scene>0.15)은 밝기 차이에 의존한다. 밝기가 같은 색·톤끼리의 컷, 디졸브·페이드는 놓친다(테스트 픽스처도 밝기를 다르게 한다). 판독의 `M` 플래그로 보완하며, 자동 보정은 파일럿에서 불충분했다.
- 판독은 아직 **한 모델의 1회 판독**이다. 독립 이중 판독 또는 사람 검사가 있기 전에는 필드별 κ를 `reliability.json`에 갱신하지 않는다.
- 카메라 움직임은 판독하지 않는다(v3). 사람이 단 정답 표본(30~40샷)이 생기면 재도입을 검토한다.


## awarded_ai_film 코퍼스

`tools/import_higgsfield_manifest.py`와 `tools/describe_awarded_corpus.py`는 수상작만 포함된 코퍼스를 기술(descriptive) 통계로 정리한다. 비수상 통제군이 없으므로 장르 판별 특징·수상 원인· causal claim을 출력하지 않는다. 이 결과는 reference pattern seed 카드의 근거로만 사용한다.
