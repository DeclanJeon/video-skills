# 포스트프로덕션 테스트 소요 시간 분석 — 2026-12-03

- 대상: `video-postproduction-skills` 전체 pytest (545개)
- 측정: `python3 -m pytest -q --no-header -p no:cacheprovider --durations=60` (`main` `8bab986` 기반 worktree, Python 3.14.4, 12코어)
- 성격: **조사만.** 구현은 하지 않았고, 줄이는 방법은 후보와 위험만 적는다.

## 1. 측정값

| 실행 | 총 시간 | 조건 |
|---|---|---|
| 2026-12-02 게이트 | 26분(1559초) | 다른 pytest 3개를 동시에 실행 |
| 2026-12-03 JUnit 재기록 | 24분(1441초) | 동시 실행 있음 |
| **이번 `--durations`** | **41분 47초(2507초)** | 동시에 caption-direction pytest·`run_gates --quick`을 실행해 CPU 경쟁이 가장 컸음 |

같은 545개인데 동시 부하에 따라 24~42분으로 달라진다. 이 시간은 **부하에 민감**하며, 아래 비율은 이번 실행 기준이다.

## 2. 어디에 시간이 쓰이나

상위 60개 항목의 합이 **2003초로 전체의 80%** 다. 즉 545개 중 소수가 시간을 거의 다 쓴다. 10초 이상인 항목만 46개다.

| 구분 | 합계(상위 60개 중) | 항목 수 |
|---|---|---|
| 테스트 본문(`call`) | 1177초 | 51 |
| **fixture 준비(`setup`)** | **826초** | 9 |

파일별 합계 상위(상위 60개 항목 기준, 초):

| 파일 | 합계 |
|---|---|
| `test_delivery.py` | 268 |
| `test_conditional_native.py` | 212 |
| `test_cli.py` | 173 |
| `test_review_attribution.py` | 148 |
| `test_filmcraft.py` | 132 |
| `test_loudness_master.py` | 120 |
| `test_dependency_lineage.py` | 114 |
| `test_variant_delivery.py` | 110 |
| `test_effectcraft.py` | 103 |
| `test_review_finishing_packet.py` | 103 |

## 3. 원인 (코드로 확인한 것)

1. **실제 네이티브 도구 렌더링을 fixture로 쓴다.** `tests/finishing_support.py::build()`는 임시 프로젝트를 만들고 FilmCraft·EffectCraft·SoundCraft 어댑터로 `prepare → execute`를 실제로 수행한다(33~34행 근처). 이것이 `test_conditional_native.py`(setup 212초 한 번), `test_delivery.py`(139초), `test_variant_delivery.py`(81초) 등 가장 큰 `setup` 항목의 정체다.
2. **fixture가 module 범위다.** `scope="module"` fixture를 쓰는 테스트 파일이 14개(`test_delivery`, `test_conditional_native`, `test_finishing`, `test_loudness_master`, `test_quality`, `test_review_attribution`, `test_review_finishing_binding`, `test_variant_delivery` 등)다. 그 모듈의 **첫 테스트가 준비 비용을 전부 떠안고**, 뒤 테스트는 빠르다. 같은 `build()`를 파일마다 따로 호출하므로 파일 수만큼 반복된다(`finishing_support`를 쓰는 파일 7개).
3. **테스트가 순차 실행된다.** `pytest-xdist`가 설치돼 있지 않고(`ModuleNotFoundError`), 이 머신은 12코어다. 모듈은 서로 독립된 `tmp_path_factory` 디렉터리를 쓰므로 원리상 병렬화 여지가 있다.
4. **ffmpeg 서브프로세스가 많다.** 17개 파일이 `ffmpeg`를 직접 언급한다. 개별 인코딩은 짧지만(2~5초) 개수가 많다.

## 4. 줄일 수 있는 후보 (구현하지 않음)

| 후보 | 예상 효과 | 위험·조건 |
|---|---|---|
| **A. 파일 단위 병렬 실행** (`pytest-xdist --dist loadfile`) | 12코어에서 모듈 fixture를 유지한 채 병렬화. 가장 큰 효과가 예상되나 실측 전에는 숫자를 단정할 수 없다 | **새 패키지 설치는 소유자 동의가 필요**하다(저장소 규칙: 점검 → 재사용 → 질문 → 동의 → 설치). 네이티브 Craft 도구가 동시 실행에서 전역 상태·잠금을 공유하는지 먼저 확인해야 한다 |
| **B. 설치 없는 병렬화** | `qa/run_gates.py`가 포스트 테스트 파일을 몇 개 그룹으로 나눠 프로세스를 동시에 실행 | 설치는 불필요하나 파일 목록 관리·JUnit 합치기 필요. A와 같은 동시 실행 위험 |
| **C. `build()` 결과를 세션 범위로 공유** | 같은 파라미터의 `build()` 반복 제거 | 파일마다 `conditional`·`loudness`·`variants` 인자가 달라 공유 가능한 조합이 적을 수 있다. 테스트 간 상태 오염 위험 → **검증 강도를 약화시킬 수 있음** |
| **D. 느린 테스트를 `full` 전용으로 표시** | `--quick` 게이트에 포스트를 일부 포함 가능 | 수락 증거는 전체 실행이 필요하므로 정본 게이트는 줄지 않는다 |

효과가 큰 순서는 A·B(병렬) > C(공유) > D(분류)로 보이나, **병렬 실행의 안전성은 아직 실측하지 않았다.**

## 5. 다음 단계 제안

1. 파일 두세 개를 동시에 실행해 Craft 도구 충돌 여부를 확인하는 작은 실험(소요 5분 이내).
2. 충돌이 없으면 B를 먼저 설계한다(설치 불필요). A는 설치 동의를 받은 뒤 선택.
3. 어떤 경우에도 **수락 증거 재기록과 정본 게이트는 전체 pytest 통과를 요구**하며, 검증 강도를 낮추는 변경(C의 상태 공유 등)은 별도 설계와 승인이 필요하다.
