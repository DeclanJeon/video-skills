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
| `tools/profile_check.py` | GDP(장르 연출 프로파일) YAML 검증 (`--all`/`--profile`) | 없음 |

## profiles (GDP — 장르 연출 프로파일)

DES-66 §2.1의 `genre-directing-profile-v1` 데이터 계약이다. 카드(`genre-cards/*.yaml`)가 부서별 규칙 문장이라면, 프로파일은 장르별 연출 축·수치 밴드·비트 문법을 한 파일로 요약하고 `cards`/`devices`로 카드 ID를 참조한다.

- 스키마 문서: `genre-kb/profiles/_schema.md`
- 프로파일 목록: `genre-kb/profiles/romance_fantasy.yaml`(로판), `genre-kb/profiles/micro_drama_hidden_heiress.yaml`(숨은 상속녀 복수 로맨스 9:16); 새 프로파일은 `genre-kb/profiles/<id>.yaml` 작성 후 `profile_check.py --all`로 검증한다.
- 밴드 수치는 DES-65 수상작 코퍼스 `docs/research/evidence/2026-12-16-awarded-corpus/corpus-profile.json`의 p25/p75 원값(제약 절단은 `constraint` 필드로 명시)이며, `wpm_over_video`처럼 미측정 지표는 `bands`가 아니라 `optional_metrics`에 둔다.
- 검증 명령:
  ```bash
  python3 genre-kb/tools/profile_check.py --all
  python3 genre-kb/tools/profile_check.py --profile genre-kb/profiles/romance_fantasy.yaml --json
  ```
  검증 항목: 스키마·타입, `match` 허용 축/값, 밴드 순서(`lo <= target <= hi`), `n>=1`/`source`/`cohort`, `evidence_backed`의 `n>=6`·해소 가능 `source`, 고정 15지표 밖 `bands` 키, 규칙별 `confidence`/`evidence` 및 근거 없는 `O`/`seed:` confidence 규칙, `evidence_refs`·`cards`·`devices` 해소, 비제약 밴드의 corpus-profile 원값 대조. 종료 코드는 0/2다.
- 픽스처 테스트용 옵션: `--corpus-profile`, `--evidence-dir`, `--reviews-dir`, `--cards-dir`, `--profiles-dir`.

## 테스트
`python3 -m pytest genre-kb/tests -q`

## 알려진 한계
- 컷 검출(scene>0.15)은 밝기 차이에 의존한다. 밝기가 같은 색·톤끼리의 컷, 디졸브·페이드는 놓친다(테스트 픽스처도 밝기를 다르게 한다). 판독의 `M` 플래그로 보완하며, 자동 보정은 파일럿에서 불충분했다.
- 판독은 아직 **한 모델의 1회 판독**이다. 독립 이중 판독 또는 사람 검사가 있기 전에는 필드별 κ를 `reliability.json`에 갱신하지 않는다.
- 카메라 움직임은 판독하지 않는다(v3). 사람이 단 정답 표본(30~40샷)이 생기면 재도입을 검토한다.


## awarded_ai_film 코퍼스

`tools/import_higgsfield_manifest.py`와 `tools/describe_awarded_corpus.py`는 수상작만 포함된 코퍼스를 기술(descriptive) 통계로 정리한다. 비수상 통제군이 없으므로 장르 판별 특징·수상 원인· causal claim을 출력하지 않는다. 이 결과는 reference pattern seed 카드의 근거로만 사용한다.
