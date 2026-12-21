# 42-HOME — 프로젝트 홈과 장르 버킷 계약 (`DES-42-HOME`)

- 문서 ID: `DES-42-HOME` (구 `DES-42`; 롱폼→쇼츠 경로 계약인 [DES-42](42-longform-to-shorts-route.md)와 구분) · 상태: `draft-r1` · 정본 스크립트: `scripts/project_home.py` · 정본 규칙표: `references/folder-taxonomy.json`

## 1. 문제

`DES-03 §3`은 프로젝트 폴더를 `<Media_Studio>/<project_id>/`로만 규정했다. 버킷이 없으니 프로젝트가 전부 한 층에 평평하게 쌓였고, 같은 작품의 버전이 `v1_20261201` 같은 이름으로 다섯 폴더가 됐다. 새 장르가 나와도 어디로 가야 하는지 규칙이 없어 매번 사람이 판단했다.

이 계약은 **경로 결정을 S0 판정의 출력으로 만든다.** 사람이 기억하거나 이름을 해석할 필요가 없게 하는 것이 목표다.

## 2. 구조

```
<Media_Studio>/
  00_Inbox/ 10_시리즈/ 20_단편/ 25_그림동화/ 30_광고-MV/ 40_모션-실험/
  50_기획-조사/ 80_소재/ 90_아카이브/
  _index/            정리 이력·경로 이전표
  _taxonomy/         이 루트의 분류표 사본(새 장르를 등록하면 생긴다)
```

프로젝트는 **버킷 안에만** 만든다. `Media_Studio` 바로 아래에 프로젝트 폴더를 만들지 않는다.

## 3. 번호 대역

| 대역 | 역할 | 이 대역에 새 버킷을 만드는 조건 |
|---|---|---|
| `00` | 분류 전 캡처 | 새로 만들지 않는다 |
| `10`–`49` | 제작 물량 | 새 장르가 계속 나올 때 |
| `50`–`59` | 기획·조사(영상 없음) | 문서 전용 범위가 새로 갈릴 때 |
| `80`–`89` | 소재·재료 | 재료 종류가 새로 갈릴 때 |
| `90`–`99` | 아카이브 | 새로 만들지 않는다 |

새 제작 버킷 번호는 `20`–`69`에서 **비어 있는 가장 작은 번호**를 쓴다(`next_free_number`). 번호는 한 번 쓰면 재사용하지 않는다. 이것이 "새 장르는 새 디렉터리로" 규칙의 유일한 구현이다 — 사람이 번호를 고르지 않는다.

## 4. 규칙 우선순위

`classify`는 `rules`를 `priority` 내림차순으로 훑어 처음 맞는 규칙을 쓴다. 각 규칙의 `match`는 key끼리 **AND**, 한 key 안의 값끼리 **OR**다.

| priority | 규칙 | 신호 | 버킷 |
|---|---|---|---|
| 95 | `ad-format` | `format` ∈ {cf, brand_film} | `30_광고-MV` |
| 94 | `mv-route` | `route` = R-MV | `30_광고-MV` |
| 80 | `fairy-tale` | `subgenre` ∈ {fairy_tale, folktale, mythology, historical_biography} | `25_그림동화` |
| 70 | `series-episode` | `episode_structure` ∈ {serial_episode, compilation} | `10_시리즈` |
| 69 | `series-format` | `format` = ai_drama_series | `10_시리즈` |
| 65 | 등록된 새 장르 | `add-bucket`이 만든 `match` | 그 버킷 |
| 60 | `anim-webtoon` | `route` ∈ {R-ANIM-2D, R-ANIM-3D, R-WEBTOON-SHORTS, R-MOTION-COMIC} | `45_애니-웹툰` (첫 사용 시 생성) |
| 50 | `code-motion` | `route` = R-CODE-MOTION | `40_모션-실험` |
| 10 | `single-piece` | (조건 없음) | `20_단편` |

우선순위 순서의 근거: **광고·MV > 옛이야기 > 시리즈 > 매체(애니·웹툰) > 기법 > 기본.** 광고가 그림동화보다 위인 이유는 광고가 반복 생산되는 클라이언트 물량이고, 그림동화는 채널 자산이라 시리즈 여부와 무관하게 한 곳에 모아야 하기 때문이다.

`scope: pre`(영상 없이 문서만 요청)는 규칙보다 먼저 판정해 `50_기획-조사`로 보낸다. `R-CAPTION-ONLY`(완성 영상 + 자막만)는 프로젝트를 만들지 않는다(`DES-34`).

## 5. 새 장르 처리 — 절차

1. `classify`가 기본 규칙까지 내려왔는데 `subgenre`·`format`에 규칙표에 한 번도 없는 값이 있으면 `action: new_bucket`과 `proposal`(번호·id·라벨·match)을 낸다. 종료 코드 `2`.
2. 에이전트는 `proposal`을 그대로 `add-bucket`에 넘긴다. 그러면 폴더가 생기고, 같은 신호를 잡는 규칙(priority 65)이 규칙표에 추가되며, `<루트>/_taxonomy/folder-taxonomy.json`에 사본이 남는다.
3. `create`를 다시 불러 프로젝트 폴더를 만든다.
4. 사용자에게 **"처음 나온 장르라 `<번호>_<이름>` 폴더를 새로 만들었다"**를 한 줄로 알린다. 조용히 만들지 않는다.

**S0가 장르 이름을 못 붙이는 경우.** `genre_profile.py`가 기본값(`web_drama`·`short_drama`)만 내면 규칙표에도 새 값이 없어 `new_bucket`이 나오지 않는다. 요청에는 장르가 분명한데 S0가 이름을 못 붙였으면 감독이 그 이름을 정해 `--genre <slug>`로 넘긴다(예: `--genre asmr_visual`). 이 값은 `format`·`subgenre` 양쪽 신호로 들어가 새 버킷 판정과 등록 후 라우팅이 모두 동작한다. `add-bucket`이 만드는 규칙은 `{"any": [값]}`이라 축과 무관하게 잡는다.

폴더를 손으로 `mkdir`하지 않는다. 손으로 만든 폴더는 규칙표에 없어 다음 요청이 다시 `new_bucket`을 낸다.

## 6. 프로젝트 생성

```bash
python3 scripts/project_home.py classify --request "<요청 문장>" --json   # 어디로 갈지
python3 scripts/project_home.py create --id 2026-12-07-xxx --request "<요청 문장>"
python3 scripts/project_home.py create --id myeonggyeong-12seal-s1-ep03 --request "<시리즈 3화 요청>"
# → <Media_Studio>/10_시리즈/myeonggyeong-12seal/s1/ep03 (자동 중첩; --series/--season/--episode 명시 또는 --flat opt-out)
python3 scripts/project_home.py check  --project <ROOT> --request "<요청 문장>"   # 제자리 확인
```

- `10_시리즈`는 작품·시즌·회차가 흩어지지 않도록 `<series_id>/s<N>/{00_season_bible, ep01, ep02, ...}` 계층으로 자동 분류한다(`-s<N>` → `s<N>/00_season_bible`, `-s<N>-ep<NN>` → `s<N>/ep<NN>`, `-ep<NN>` → `ep<NN>`).
- `create`는 `project_home.json`(버킷·규칙·route·생성시각, 중첩 시 `series_id`·`season`·`unit`·`rel_path` 포함)을 프로젝트 루트에 남긴다. 이 파일 하나로 "왜 이 폴더에 있는지"가 남는다.
- `create`는 같은 `--id`로 다시 불러도 폴더와 기록을 덮어쓰지 않는다(재개 요청이 안전하다).
- `..`, 선행/후행/중복 `/`, `\`, 선행 `.` 세그먼트는 허용하지 않는다(`RegistryError`). 비-시리즈 버킷은 단일 세그먼트만 허용하며, `10_시리즈`의 상대 하위 경로는 최대 3단계까지 허용한다.
- `check`가 `misplaced`를 내면 목적지를 보고하고, 사용자 승인 후 옮긴 뒤 **절대경로를 치환**한다(경로 치환은 컨테이너 이동 + 이름 변경이 겹치면 1패스로 끝나지 않는다 → 2패스).

## 7. 금지

- `<Media_Studio>` 바로 아래에 프로젝트 폴더 생성.
- 버킷 폴더명·번호를 손으로 바꾸기(규칙표와 어긋나면 `check`가 계속 `misplaced`를 낸다).
- 규칙표를 서비스 데이터처럼 고치기. 규칙 추가는 `add-bucket` 경유.
- `90_아카이브`로 내리지 않고 삭제하기.

## 8. 검증

`qa/test_project_home.py` — 라우팅→버킷 6종, 기획 범위, 자막 전용 예외, 시리즈 축 우선, 새 장르 제안·등록·재분류, 번호 유일성, 규칙표 무결성, 우선순위 결정성, 생성 멱등·경로 이탈 차단, `check` 불일치 검출.

```bash
python3 -m pytest qa/test_project_home.py -q
```
