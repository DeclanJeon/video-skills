# Genre Directing Profile (GDP) — `genre-directing-profile-v1`

DES-66 §2.1에서 정의한 장르 연출 프로파일(GDP)의 데이터 계약이다. 정본 파일은
`genre-kb/profiles/<profile_id>.yaml`이며, 검증기는 `genre-kb/tools/profile_check.py`다.

GDP는 GDK 카드(`video-preproduction-skills/genre-cards/*.yaml`)의 규칙 문장을 복제하지 않는다.
대신 `cards`로 카드 ID를 참조하고, 한 장르를 만들 때 감독이 판단해야 하는 축·수치 밴드·비트 문법을
한 파일에 요약한다.

## 최상위 키

| 키 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `schema` | string | yes | 반드시 `genre-directing-profile-v1` |
| `profile_id` | string | yes | 프로파일 고유 ID(비어 있지 않음). `--all`에서 전체 프로파일 간 중복 금지 |
| `title` | string | yes | 사람용 제목 |
| `status` | enum | yes | `seed` \| `evidence_backed` \| `reviewed` \| `deprecated` (`draft` 금지) |
| `match` | mapping | yes | GPR 축 → 값 배열. 축 순서 = 후보 매칭 우선순위 |
| `emphasis` | string[] | yes | 강조 부서 목록 |
| `cards` | string[] | yes | 참조 GDK 카드 ID 목록(GDC-...). 중복·미해소 금지 |
| `caveat` | string | yes | 근거의 한계·인과 단정 금지 설명 |
| `evidence_refs` | string[] | yes | 카드 외 근거 ID 목록(비어 있지 않음, 전부 해소 가능해야 함) |
| `bands` | mapping | yes | 지표명 → 밴드 객체. 고정 15지표 중 `optional_metrics`가 아닌 것만 허용 |
| `color_light_notes` | object[] | yes | 색·조명 판단 규칙 |
| `camera_vocab` | object[] | yes | 카메라 어휘 |
| `sound_cues` | object[] | yes | 사운드 단서(악기·음색 단정 금지, 측정 가능 단서만) |
| `subtitle_notes` | object[] | yes | 자막/캡션 판단 메모(세부 규격은 `caption-direction` 위임 가능) |
| `structure` | mapping | yes | `hook`, `escalation`, `turn`, `button` 각각 규칙 객체 |
| `beats` | object[] | yes | 비트 기능별 기본 연출 결정. `function` 중복 금지 |
| `devices` | string[] | yes | 참조 GDK device 카드 ID 목록(전부 해소 가능). 빈 배열 허용 |
| `directives_extra` | array | yes | 카드 외 추가 지시(선택, 빈 배열 허용) |
| `optional_metrics` | string[] | yes | `bands`에 넣지 않는 선택 지표 목록. 고정 15지표 중에서만 선택 |
| `do_not` | object[] | yes | 금지 규칙. `strength: never` |
| `qa_questions` | object[] | yes | 감독·QA가 답할 판단 질문 |

### `match` 계약

- 축과 값은 `taxonomy_v2.py`(GPR/taxonomy 병합본)에 존재하는 값만 쓴다.
- 예: `romance_concept: [romance_fantasy]`, `genre: [romance, fantasy]`,
  `format: [micro_drama]`, `aspect: [r9_16]`.
- `rofan`·`court_romance` 같은 비존재 값, GPR에 없는 별칭은 쓰지 않는다.
- 각 값 배열은 비어 있지 않고 중복이 없어야 한다.

### `bands` 계약

```yaml
bands:
  asl_s:
    target: 2.88                       # p50 참고값(강제 목표 아님). band 안에 있어야 함
    band: [2.5175, 3.2]                # [lo, hi], lo <= target <= hi
    n: 20                              # 표본 영상 수, n >= 1
    source: CR-AWARDED-2026            # 해소 가능한 출처 ID(status: evidence_backed는 필수 검증)
    cohort: awarded_corpus_wide        # 코호트 이름
    constraint: "DES-31 상한 3.2 우선(p75 3.4075 절단)"   # 절단 시에만(비어 있지 않은 문자열)
    definition: "..."                  # 선택: 지표 파생식
```

- `bands` 키는 DES-65/67 고정 15지표(`asl_s`, `frac_lt_2_5s`, `cuts_per_min`,
  `hook_first_15s_shots`, `hook_first_15s_asl`, `cu_share`, `mean_luma`, `mean_sat`,
  `mean_warmth`, `mean_motion_diff`, `static_ratio`, `silence_ratio`,
  `dynamic_range_db`, `onset_rate_per_min`, `wpm_over_video`) 밖이면 오류다.
- `optional_metrics`에 있는 지표(예: `wpm_over_video`, corpus ASR n=0)는 `bands`에 넣지 않는다.
- `constraint`가 없는 밴드는 `docs/research/evidence/2026-12-16-awarded-corpus/corpus-profile.json`의
  원값 `p25`/`p75`와 정확히 일치해야 한다(반올림 규칙 없음). `constraint`가 있으면 절단을 허용한다.
- `status: evidence_backed`는 모든 밴드에 `n >= 6`과 해소 가능한 `source`가 있을 때만 허용한다.
  초기 프로파일은 `status: seed`다.

## 규칙 객체 계약

`color_light_notes`·`camera_vocab`·`sound_cues`·`subtitle_notes`·`structure.*`·`beats`·
`do_not`·`qa_questions`의 모든 항목은 객체이며 다음을 필수로 가진다.

| 키 | 타입 | 설명 |
|---|---|---|
| `confidence` | enum | `O` \| `P` \| `I` |
| `evidence` | string[] | 비어 있지 않은 해소 가능 근거 ID 목록 |
| `text` (또는 `camera_vocab`의 `name`) | string | 규칙/어휘 텍스트 |
| `strength` (`do_not`) | string | `never` |
| `origin` (선택) | string | 예: `creative_hypothesis` |
| `delegated_to` (선택) | string | 위임 부서 |

- `delegated_to` 예: `subtitle_notes`의 자막 세부 규격은 `caption-direction`에 위임.
- `seed:<slug>` 근거는 `confidence`가 `I` 또는 `P`일 때만 허용한다(`O` 불가).
- 근거 없는 `O`는 금지한다. `O`에는 `CR-AWARDED-2026[:metric]`, `GAP-REPORT.md#gaps`,
  `reviews/<id>.md` 같은 관측/측정 근거가 최소 하나 있어야 한다.
- `beats` 항목은 추가로 `function`(비어 있지 않고 중복 없음)을 필수로 가지며,
  `shot_size`·`duration_s`·`camera`·`light`·`sound`·`performance`·`transition`·
  `prompt_hint`·`seed` 같은 필드는 있을 때 타입을 검증한다.

## evidence 해소 규칙

| 패턴 | 해소 경로/규칙 | 오버라이드 옵션 |
|---|---|---|
| `GDC-<card>[.Dnn]` | `video-preproduction-skills/genre-cards/<card>.yaml` 존재. `.Dnn` 있으면 해당 directive `id` 존재 | `--cards-dir DIR` |
| `CR-AWARDED-2026[:metric]` | `docs/research/evidence/2026-12-16-awarded-corpus/corpus-profile.json` 존재. `:metric`은 metrics 키 또는 family(`rhythm`/`scale`/`color`/`motion`/`audio`/`speech`) | `--corpus-profile PATH` |
| `GAP-REPORT.md#gaps` | evidence 디렉터리의 `GAP-REPORT.md` 또는 `gap-report-v1.json` 존재 | `--evidence-dir DIR` |
| `PILOT2-ROFAN-VS-OFFICE` | `docs/research/2026-12-01-genre-corpus-pilot2-rofan-vs-office.md` 존재 | `--evidence-dir DIR` 내 동일 파일명 |
| `REF-CORPUS-ROFAN-01..11` | `REF-CORPUS-ROFAN-\d{2}` 중 01..11(범위 표기 `01..11` 허용), `docs/research/2026-12-01-genre-corpus-wave1.md` 존재 | `--evidence-dir DIR` |
| `DES-<nn>[:section]` | `video-preproduction-skills/docs/design/<nn>-*.md` 존재 | 저장소 고정 |
| `reviews/<id>.md` | `--reviews-dir`의 `<id>.md` 존재 또는 evidence 디렉터리 `reviews-summary.md`에 id 등재 | `--reviews-dir DIR` |
| `seed:<slug>` | slug 비어 있지 않고 규칙 항목이 `confidence: I` 또는 `P` | 픽스처 동일 |

경로는 호출 cwd가 아니라 저장소 루트(`Path(__file__).resolve().parents[2]`) 기준으로 해석한다.
`--all`은 `genre-kb/profiles/*.yaml`을 검사하고, `--profile PATH`는 단일 파일을 검사한다.
종료 코드는 0(통과) / 2(검증 실패 또는 입력 오류)다.
