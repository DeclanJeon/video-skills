# QA 보완 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 2026-12-02 전체 QA에서 찾은 결함 9건(웹툰 쇼츠 화면비, 숏폼·세로 납품 정보, stage_bridge 우회, 수락 증거 stale, 문서 경로·링크·배지, `__doc__` 가드)을 회귀 테스트와 함께 고친다.

**Architecture:** `genre_profile`에 `delivery` 블록(`delivery_aspect`, `vertical_mode`)을 GPR 최상위로 추가하고 기존 `aspect` 축은 생성 화면비로 유지한다. `stage_bridge`는 감지 단계와 지정 단계를 분리해 `stage_gap` 경고를 낸다. 문서·링크는 텍스트 전환한다.

**Tech Stack:** Python 3.14, pytest, 기존 YAML 별칭표(`concept-benchmark/references/genre-aliases.yaml`), Markdown.

**Spec:** `docs/superpowers/specs/2026-12-02-qa-remediation-design.md`

## Global Constraints

- 헤더의 `aspect`는 생성·촬영 화면비이며 의미·이름을 바꾸지 않는다. 신규 필드는 **모두 선택**이다(`delivery_aspect`, `vertical_mode`).
- 허용 값: `delivery_aspect ∈ {r9_16, r16_9}`(dual이면 리스트 허용), `vertical_mode ∈ {native_9x16, letterbox_16x9, dual}`.
- `stage_bridge` 종료 코드는 `stage_gap`이 있어도 0이다(경고 채택).
- 포스트 세로 납품은 크롭하지 않는다(`scale + pad`).
- `check_acceptance`는 추적 파일을 다시 쓴다. 포스트 스냅숏 재기록은 Task 7에서만 한다. 프로덕션 증거 2개(`acceptance-junit.xml`, `acceptance-pytest.txt`)는 실행 후 `git checkout --`으로 되돌린다.
- 삭제된 QA 기록은 복원하지 않는다.
- 작업은 격리 worktree에서 `--detach`로 만든다(메인 ref 보호).
- 포스트 pytest는 약 38분이다. 백그라운드 로그로 실행한다.

## Review Focus

- `"틱톡용 15초 로맨스 쇼츠"`처럼 플랫폼이 명시된 드라마 쇼츠: 기존 골든은 `aspect=r9_16`이다. 설계(D2 표 2행)에 따라 `r16_9` + `letterbox_16x9`로 바뀐다. **이 골든 1줄을 의도적으로 갱신한다**(Task 2 Step 5).
- `"세로 드라마"`/`"9:16 숏폼"`처럼 세로 명시 + 숏폼: `native_9x16`이어야 하며 레터박스 안내가 나오면 안 된다.
- `"웹툰 영상"`(쇼츠 단어 없음): `aspect=r9_16`이 파생되어도 기존 `R-WEBTOON-SHORTS` 판정은 유지된다.
- `"롱폼과 쇼츠 같이"`: `dual`이고 `O-FUNNEL-PAIR` 오버레이가 유지된다.
- `--project`가 없는 `--stage` 지정·`S0`: `stage_gap` 경고를 내면 안 된다.
- 필드가 없는 기존 프로젝트 헤더: `index_lint`가 `IX15`를 내면 안 된다.

---

### Task 0: 격리 worktree와 기준선

**Files:** 없음(환경 준비)

- [ ] **Step 1:** 저장소 루트에서 `git worktree add --detach ~/orca/workspaces/video-skills/qa-remediation HEAD`를 실행한다. 이후 모든 작업과 커밋은 이 경로에서 한다. 브랜치는 `git switch -c fix/qa-remediation-2026-12-02`로 만든다.
- [ ] **Step 2:** 기준선 확인. `cd video-preproduction-skills && python3 -m pytest tests/test_genre_profile.py tests/test_index_lint.py -q` → 모두 통과. `cd .. && python3 -m pytest qa/test_stage_bridge.py -q` → 통과.

---

### Task 1: 웹툰 쇼츠 화면비 (D1)

**Files:**
- Modify: `video-preproduction-skills/scripts/genre_profile.py` (`build`, 파생·기본값 구간 `# 6) 파생·기본값` 근처, `aspect` 기본값 `put` 직전)
- Test: `video-preproduction-skills/tests/test_genre_profile.py`

**Interfaces:**
- Produces: `build(text)["axes"]["aspect"]["values"] == ["r9_16"]`(`source="derived"`) — 형식이 `webtoon_video`이고 화면비 명시가 없을 때. `"쇼츠"`가 형식 별칭 안에 있고 `platform` 축이 비어 있으면 `platform=youtube_shorts`(`source="inferred"`, 근거 `"웹툰 쇼츠 별칭"`)도 채운다.

- [ ] **Step 1: 실패 테스트 추가**

```python
@pytest.mark.parametrize("req", ["회귀물 웹툰 쇼츠", "웹툰 쇼츠", "웹툰 영상 사연"])
def test_webtoon_video_is_vertical_by_definition(req):
    g = gp.build(req)
    assert g["route"] == "R-WEBTOON-SHORTS"
    assert g["axes"]["aspect"]["values"] == ["r9_16"]

def test_webtoon_shorts_alias_implies_shorts_platform():
    g = gp.build("회귀물 웹툰 쇼츠")
    assert g["axes"]["platform"]["values"] == ["youtube_shorts"]
    assert gp.build("웹툰 영상 사연")["axes"]["platform"]["values"] == ["none"]
```

- [ ] **Step 2:** `cd video-preproduction-skills && python3 -m pytest tests/test_genre_profile.py -k "webtoon" -v` → 새 테스트 FAIL(`r16_9`).
- [ ] **Step 3:** `build` 안에서 `aspect` 기본값을 `put`하기 전에, `format`에 `webtoon_video`가 있고 `"aspect" not in axes`이면 `put("aspect", "r9_16", "derived", 0.9, "format=webtoon_video")`를 한다. 형식 히트 중 별칭에 `쇼츠`가 들어 있고 `"platform" not in axes`이면 `put("platform", "youtube_shorts", "inferred", 0.8, "웹툰 쇼츠 별칭")`를 한다. 마스킹 로직(`find_hits`)은 건드리지 않는다.
- [ ] **Step 4:** Step 2 명령 재실행 + 전체 `tests/test_genre_profile.py` → PASS. 기존 `"웹툰 영상 9:16 사연 쇼츠"` 골든 유지 확인.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "fix(preproduction): webtoon shorts resolve to vertical 9:16"`

---

### Task 2: 세로 납품 판정 — `delivery` 블록 (D2 판정부)

**Files:**
- Modify: `video-preproduction-skills/scripts/genre_profile.py` (`build` 끝, `gpr.update(decide(gpr))` 직후에 호출; 신규 함수 `apply_delivery`)
- Test: `video-preproduction-skills/tests/test_genre_profile.py`

**Interfaces:**
- Produces: `apply_delivery(g: dict) -> None` — GPR `g`를 제자리 수정. `g["delivery"] = {"delivery_aspect": "r9_16" | "r16_9" | ["r16_9","r9_16"] | None, "vertical_mode": "native_9x16" | "letterbox_16x9" | "dual" | None}`. `g["assumptions"]`에 레터박스 안내를 추가하고, 레터박스일 때만 `g["axes"]["aspect"]`를 `r16_9`(`source="derived"`)로 되돌린다(명시된 `aspect`는 덮어쓰지 않는다).
- `notes`에 `"vertical_hint"`를 추가한다(요청에 `숏폼|숏 폼|숏드라마|숏 드라마|short-form`이 있을 때, `build`의 패턴 구간 `# 3) 패턴`).

판정 규칙 (설계 D2 표 그대로):
1. `aspect`가 **명시**(`source="explicit"`) `r9_16` → `delivery_aspect="r9_16"`, `vertical_mode="native_9x16"`, 안내 없음.
2. `route ∈ {R-LIVE, R-HYBRID}`이고 (플랫폼이 `VERTICAL`에 있거나 `vertical_hint`)이며 위 1이 아님 → `aspect=r16_9`, `delivery_aspect="r9_16"`, `vertical_mode="letterbox_16x9"`, 안내 `"16:9로 생성하고 9:16 캔버스에 레터박스로 납품합니다(세로 네이티브가 필요하면 말씀해 주세요)"`.
3. `route ∈ {R-WEBTOON-SHORTS, R-MOTION-COMIC, R-ANIMATIC, R-STILLS}`이고 `aspect=r9_16` → 1과 같은 결과, 안내 없음.
4. `platform` 값에 `youtube_longform`과 `youtube_shorts`가 모두 있거나 `funnel_pair` 노트 → `vertical_mode="dual"`, `delivery_aspect=["r16_9","r9_16"]`, 안내 없음.
5. 그 밖 → 둘 다 `None`.
(`route`는 `decide`의 결과 `g["route"]`를 쓴다. 규칙 번호 순서대로 평가해 첫 일치를 적용한다. 4를 2보다 먼저 평가한다.)

- [ ] **Step 1: 실패 테스트 추가**

```python
DELIVERY = [
 ("로판 숏폼", "r16_9", "r9_16", "letterbox_16x9", True),
 ("숏폼 드라마", "r16_9", "r9_16", "letterbox_16x9", True),
 ("1분 숏폼 로맨스", "r16_9", "r9_16", "letterbox_16x9", True),
 ("회귀물 쇼츠", "r16_9", "r9_16", "letterbox_16x9", True),
 ("세로 드라마 숏폼", "r9_16", "r9_16", "native_9x16", False),
 ("9:16 숏폼 드라마", "r9_16", "r9_16", "native_9x16", False),
 ("웹툰 쇼츠", "r9_16", "r9_16", "native_9x16", False),
 ("유튜브 롱폼과 쇼츠 같이 올릴 시리즈", "r16_9", ["r16_9", "r9_16"], "dual", False),
 ("시네마틱 단편영화 15분 SF", "r16_9", None, None, False),
]

@pytest.mark.parametrize("req,aspect,delivery,mode,notice", DELIVERY)
def test_vertical_delivery(req, aspect, delivery, mode, notice):
    g = gp.build(req)
    assert g["axes"]["aspect"]["values"] == [aspect]
    assert g["delivery"] == {"delivery_aspect": delivery, "vertical_mode": mode}
    assert any("레터박스" in a for a in g["assumptions"]) is notice

def test_shorthand_platform_requests_do_not_mark_platform():
    assert gp.build("로판 숏폼")["axes"]["platform"]["values"] == ["none"]
```

- [ ] **Step 2:** `python3 -m pytest tests/test_genre_profile.py -k "delivery or shorthand" -v` → FAIL(`delivery` 키 없음).
- [ ] **Step 3:** 위 인터페이스대로 `apply_delivery` 구현 후 `build` 끝에서 호출. `vertical_hint` 노트 추가. `--json` 출력과 사람이 읽는 출력(`main`)에 `delivery`를 한 줄 표시한다.
- [ ] **Step 4:** Step 2 재실행 → PASS.
- [ ] **Step 5: 골든 갱신(의도적).** `GOLD`의 `"틱톡용 15초 로맨스 쇼츠"` 행에서 `"aspect": "r9_16"`을 `"aspect": "r16_9"`로 바꾸고, 같은 줄 위에 주석 `# DES-18 D2: 드라마 쇼츠는 16:9 생성 + 9:16 레터박스 납품(2026-12-02 설계)`를 남긴다. 다른 골든 행은 바꾸지 않는다.
- [ ] **Step 6:** `python3 -m pytest tests/test_genre_profile.py tests/test_taxonomy_v2.py tests/test_gdk.py -q` → 전부 통과. 실패하면 새 규칙이 기존 골든을 깬 것이므로 규칙을 고친다(골든은 Step 5의 1줄만 허용).
- [ ] **Step 7: Commit** — `git commit -am "feat(preproduction): delivery block for vertical shorts (letterbox/native/dual)"`

---

### Task 3: 헤더 검증과 계약 문서 (D2 연결부)

**Files:**
- Modify: `video-preproduction-skills/scripts/index_lint.py` (`IX07` 필드 검사 직후)
- Modify: `video-preproduction-skills/docs/design/18-genre-profile-and-routing.md` (축 표 §화면비 행, §5 `R-WEBTOON-SHORTS` 행 아래에 `delivery` 규칙 절)
- Modify: `video-preproduction-skills/docs/design/03-artifact-index.md` (헤더 필드 설명에 `IX15` 추가)
- Modify: `references/phase-contract.md` (인계 항목 목록에 `delivery_aspect`, `vertical_mode` 추가)
- Modify: `references/postproduction-slot.md` (`letterbox_16x9` → `shorts_vertical` + `caption-direction` 리퍼포즈 경로, 크롭 금지)
- Modify: `SKILL.md` (S0 판정 설명에 `delivery` 블록 한 줄)
- Test: `video-preproduction-skills/tests/test_index_lint.py`, `qa/routing-contract.test.mjs`(영향 확인만)

**Interfaces:**
- Consumes: Task 2의 `delivery` 필드 이름·허용 값.
- Produces: `index_lint` 코드 `IX15` — 헤더의 `delivery_aspect`/`vertical_mode`가 있고 허용 집합 밖일 때 1건. 필드가 없으면 아무 것도 내지 않는다.

- [ ] **Step 1: 실패 테스트 추가**

```python
@pytest.mark.parametrize('field,value,bad', [
    ('delivery_aspect', 'r9_16', False), ('delivery_aspect', ['r16_9', 'r9_16'], False), ('delivery_aspect', '4:3', True),
    ('vertical_mode', 'letterbox_16x9', False), ('vertical_mode', 'crop', True),
])
def test_index_delivery_fields_IX15(board, field, value, bad):
    board[-2][field] = value
    assert ('IX15' in run(board)) is bad

def test_index_without_delivery_fields_still_passes(board):
    assert 'IX15' not in run(board)
```

- [ ] **Step 2:** `python3 -m pytest tests/test_index_lint.py -k IX15 -v` → bad 케이스 FAIL.
- [ ] **Step 3:** `index_lint.py`에 `IX15` 검사 추가: 허용 집합은 Global Constraints 값. 문자열이면 단일 값, 리스트면 각 원소를 검사. 기존 `IX07` 필수 목록은 그대로 둔다.
- [ ] **Step 4:** 문서 5곳 수정. 각 문서의 기존 서식·용어를 따르고 숫자는 설계 문서에서 복사한다. 레터박스 트레이드오프(그림이 캔버스의 약 32%, 1080×608)와 `native_9x16`일 때 DES-28 D3 세로 샷 설계를 따른다는 문장을 DES-18 절에 넣는다. `SKILL.md` 수정 후 `node --test qa/routing-contract.test.mjs`로 계약 테스트를 확인한다.
- [ ] **Step 5:** `python3 -m pytest tests/test_index_lint.py tests/test_check_skills.py -q` + `python3 scripts/check_skills.py --json` → 통과, findings 0. 루트에서 `node --test qa/routing-contract.test.mjs` 통과.
- [ ] **Step 6: Commit** — `git commit -am "feat(preproduction): IX15 delivery header validation and contract docs"`

---

### Task 4: stage_bridge 우회 경고 (D3)

**Files:**
- Modify: `scripts/stage_bridge.py` (`build_bridge_payload`, 경고 구간 603-616행 근처)
- Test: `qa/test_stage_bridge.py`

**Interfaces:**
- Produces: `payload["stage_gap"]: list[str]` — 항상 존재(없으면 `[]`). 항목 형식 `"requested=P7 detected=P0 missing=['brief', 'script', ...]"`. `bridge_warnings`에도 `"stage_gap: ..."`로 같은 문장을 추가한다.
- 규칙: `inspection`이 있고 `STAGES.index(resolved_stage) > STAGES.index(detected)`이면 gap. `missing`은 `inspection["artifacts"]`에서 값이 `False`인 키 목록. `goal` 경고는 항상 `detected_stage`로 비교한다(지정 단계가 아님). `S0` 및 `project is None`은 gap을 만들지 않는다.

- [ ] **Step 1: 실패 테스트 추가**

```python
import pytest

@pytest.mark.parametrize("stage,goal", [("P7", "post"), ("QAF", "final"), ("GEN", "pro")])
def test_forced_stage_ahead_of_detected_reports_stage_gap(tmp_path, stage, goal):
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal=goal, genre=None)
    assert payload["stage_gap"] and payload["stage_gap"][0].startswith(f"requested={stage} detected=P0")
    assert any(w.startswith("stage_gap:") for w in payload["bridge_warnings"])

def test_goal_warning_uses_detected_stage_when_stage_forced(tmp_path):
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P7", goal="post", genre=None)
    assert any("detected_stage='P0'" in w for w in payload["bridge_warnings"])

def test_no_gap_when_stage_matches_or_is_s0(tmp_path):
    assert stage_bridge.build_bridge_payload(project=tmp_path, stage="auto", goal="final", genre=None)["stage_gap"] == []
    assert stage_bridge.build_bridge_payload(project=None, stage="S0", goal="final", genre=None)["stage_gap"] == []

def test_stage_gap_keeps_exit_code_zero(tmp_path):
    assert stage_bridge.main(["--project", str(tmp_path), "--stage", "P7", "--goal", "post", "--json"]) == 0
```

- [ ] **Step 2:** `python3 -m pytest qa/test_stage_bridge.py -k "gap or detected" -v` → FAIL.
- [ ] **Step 3:** 구현. `STAGES.index(resolved_stage)` 대신 `STAGES.index(inspection["detected_stage"])`로 goal 경고를 비교하도록 바꾸고 위 규칙대로 `stage_gap`을 만든다. 사람이 읽는 출력의 `WARNING:` 줄에는 이미 `bridge_warnings`가 나오므로 추가 작업 없음.
- [ ] **Step 4:** `python3 -m pytest qa/test_stage_bridge.py -q` → 기존 포함 전부 PASS(`test_all_stage_mandatory_command_flags_exist_in_help` 포함).
- [ ] **Step 5: Commit** — `git commit -am "fix(orchestrator): report stage_gap when a forced stage is ahead of detected stage"`

---

### Task 5: 경로·링크·배지·가드 정정 (D5, D7)

**Files:**
- Modify: `SKILL.md` (신앙 플레이북 경로)
- Modify: `references/code-motion-pipeline.md`, `references/youtube-thumbnail-spec.md` (DES 링크 상대경로)
- Modify: `README.md` (포스트 배지·검증 표)
- Modify: `scripts/motion_kit/forced_captions.py:171`, `scripts/motion_kit/rhythm_linter.py:131`, `scripts/motion_kit/sfx_engine.py:208`, `scripts/thumb_benchmark.py:389`
- Test: `qa/routing-contract.test.mjs`, `tests/test_motion_kit.py`, `tests/test_thumb_benchmark.py`

- [ ] **Step 1:** `SKILL.md`의 `.../SNS/faith-story-shorts-playbook/SKILL.md`를 `.../SNS/01_youtube/skills/faith-story-shorts-playbook/SKILL.md`로 바꾼다. `ls`로 실제 파일 존재를 확인한다.
- [ ] **Step 2:** 두 reference 문서의 `(video-preproduction-skills/docs/design/...)` 링크 앞에 `../`를 붙인다.
- [ ] **Step 3:** `README.md` 배지 `Post-455_Tests_Passed` → `Post-538_Tests_Passed`, 전체 회귀 행과 기준 문구를 538·2026-12-02로 갱신한다. 이번에 재측정한 값만 "재측정"으로 표기하고 나머지(보호 입력 216, 독립 검수)는 기존의 "재검증 안 함" 표기를 유지한다. 최종 숫자는 Task 7 Step 3의 실측치로 확정하므로 이 단계에서는 538로 쓰고 Task 7에서 어긋나면 고친다.
- [ ] **Step 4:** 네 곳의 `__doc__.splitlines()[0]`을 `(__doc__ or "").splitlines()[0]`로 바꾼다(빈 문서 문자열이면 `""`이 되도록 `[0]` 접근 전에 `or " "` 처리 — 최종 형태: `((__doc__ or " ").splitlines() or [""])[0]`).
- [ ] **Step 5:** `python3 -m pytest tests/ qa/test_stage_bridge.py -q` (루트) + `node --test qa/routing-contract.test.mjs` → 통과.
- [ ] **Step 6: Commit** — `git commit -am "docs: fix stale paths, DES links, README badge; guard __doc__ None"`

---

### Task 6: 깨진 링크 77건과 링크 검사기 (D6)

**Files:**
- Create: `qa/check_md_links.py`
- Create: `qa/test_check_md_links.py`
- Modify: `video-preproduction-skills/docs/work-orders/WO-15-closeout.md`, `WO-13-e2e-evaluation.md`, `WO-04-production-director.md`, `QUEUE.md`, `video-preproduction-skills/qa/wo-13/scratch-followup.md`, `video-postproduction-skills/docs/research/local-discovery-01.md`, `docs/superpowers/specs/2026-11-28-declan-skill-integration-design.md`

**Interfaces:**
- Produces: `qa/check_md_links.py` — `def find_broken_links(root: Path) -> list[tuple[str, str]]`: `git ls-files -z`로 추적된 `*.md`를 읽고, 코드 펜스를 제외한 `](대상)` 링크 중 http/mailto/앵커 외의 상대 경로가 (a) 존재하지 않거나 (b) 파일인데 추적되지 않으면 `(원본 파일, 링크 문자열)`로 돌려준다. CLI는 깨짐이 있으면 종료 코드 1. 퍼센트 인코딩은 `unquote`로 풀고 `<...>` 감싼 링크를 허용한다(한글 경로 때문에 `-z` 필수).

- [ ] **Step 1: 실패 테스트** (`qa/test_check_md_links.py`)

```python
def test_reports_missing_and_untracked_and_skips_fences(tmp_path):
    git_init(tmp_path)  # git init + user 설정 + 아래 파일 add
    # a.md: [ok](b.md) [gone](nope.md) [untracked](u.md) / 코드 펜스 안의 [x](zzz.md) / [web](https://x.y) [anchor](#a)
    assert find_broken_links(tmp_path) == [("a.md", "nope.md"), ("a.md", "u.md")]

def test_repo_has_no_broken_links():
    assert find_broken_links(ROOT) == []
```

- [ ] **Step 2:** `python3 -m pytest qa/test_check_md_links.py -v` → 첫 테스트 FAIL(모듈 없음).
- [ ] **Step 3:** `qa/check_md_links.py` 구현(위 인터페이스).
- [ ] **Step 4:** 첫 테스트 PASS 확인. `test_repo_has_no_broken_links`는 아직 FAIL이어야 한다(77건).
- [ ] **Step 5:** 깨진 링크 정리. `python3 qa/check_md_links.py`가 나열한 각 항목에서 `[텍스트](대상)`를 `텍스트 (경로글자, 삭제됨 — dced116에서 정리)`로 바꾼다. 표 셀·번호 목록 구조를 깨지 않도록 한 건씩 `sed`가 아니라 스크립트로 치환하고 `git diff --stat`로 대상 파일 7개 이외가 바뀌지 않았는지 확인한다.
- [ ] **Step 6:** `python3 -m pytest qa/test_check_md_links.py -v` → 모두 PASS(깨짐 0).
- [ ] **Step 7: Commit** — `git add -A && git commit -m "docs: convert dangling links to text; add markdown link checker"`

---

### Task 7: 전체 게이트, 수락 증거 재기록, 기록, 병합

**Files:**
- Modify: `video-postproduction-skills/` 수락 스냅숏 파일(`check_acceptance`가 갱신하는 것만)
- Create: `qa/full-qa-2026-12-02.md`
- Modify: `README.md` (실측 숫자 확정)

- [ ] **Step 1:** 게이트 전체를 로그 파일로 실행한다(포스트는 백그라운드). 명령은 각각 `cd <패키지> && python3 -m pytest -q --no-header -p no:cacheprovider > /tmp/vqa2/<이름>.log`: 프리, 프로, 포스트, 루트(`qa tests`). 추가로 `node --test qa/routing-contract.test.mjs`, 프리 `scripts/check_skills.py --json`, 프로·포스트 `scripts/check_package.py --json`, `basedpyright`(포스트·프로).
- [ ] **Step 2:** 기대값: 프리 `575 + 신규`, 프로 202, 포스트 538, 루트 `33 + 신규`, 모두 0 failed. `check_skills` findings 0, `check_package` 문제 0, basedpyright 0/0. 하나라도 다르면 원인을 고치고 해당 게이트부터 재실행한다.
- [ ] **Step 3:** 포스트 pytest 통과 후 `cd video-postproduction-skills && python3 scripts/check_acceptance.py --json`을 실행해 `ok=true`, 52 시나리오를 확인한다. 이어서 `cd ../video-production-skills && python3 scripts/check_acceptance.py --json`을 실행하고 `valid=true`를 확인한 뒤 `git checkout -- qa/implementation/acceptance-junit.xml qa/implementation/acceptance-pytest.txt`로 되돌린다. `git status`로 의도한 포스트 스냅숏 파일만 바뀌었는지 확인한다.
- [ ] **Step 4:** `python3 qa/check_md_links.py` → 종료 코드 0.
- [ ] **Step 5:** 실측 결과로 `README.md` 숫자를 확정하고, `qa/full-qa-2026-12-02.md`에 결함 표(원인·수정·테스트), 게이트 결과 표(수정 전/후), 범위 외 잔여(포스트 38분, 루트 `scripts/` strict 27 오류)를 기록한다. 서식은 `qa/full-qa-2026-12-01.md`를 따른다.
- [ ] **Step 6: Commit** — `git add -A && git commit -m "docs(qa): 2026-12-02 remediation record and refreshed acceptance evidence"`
- [ ] **Step 7:** 병합. `docs/superpowers/plans/2026-12-02-safe-merge.md`의 절차를 따른다: 메인 worktree 상태 확인 → 브랜치를 `main`에 `--no-ff`로 병합(메시지 `merge: QA remediation 2026-12-02`) → 병합 후 루트·프리의 빠른 게이트 재실행 → 정리. 메인에 미커밋 변경(예: 이 설계·계획 문서)이 있으면 먼저 별도 커밋으로 정리한다. 병합 전에 사용자 확인을 받는다.

---

## Self-Review

- **Spec coverage:** D1→Task 1, D2→Task 2·3, D3→Task 4, D4→Task 7 Step 3, D5→Task 5, D6→Task 6, D7→Task 5, 작업 순서·게이트→Task 0·7. 비목표(포스트 38분, strict 전체)는 Task 7 기록에서 잔여로 남긴다.
- **Spec과의 차이(명시):** 설계 D2는 "하류 연결 범위를 구현 중 확정"이라 했다. 이 계획은 **판정·헤더 검증·인계 계약 문서**까지 구현하고 포스트·썸네일 **코드**가 `delivery_aspect`를 읽는 연결은 만들지 않는다(포스트는 계약 문서에 선택 규칙만 기록). 코드 연결은 호출 지점 조사 후 후속 작업이다. 설계 8절의 축소 조건을 적용한 것이다.
- **Spec과의 차이 2:** 설계는 `숏폼` 외에 `숏드라마`를 언급하지 않았다. `vertical_hint`에 `숏드라마`·`short-form`을 포함한 것은 이 계획의 판단이다.
- **Spec과의 차이 3:** 레터박스 대상 경로를 `R-LIVE`·`R-HYBRID`로 한정한 것은 이 계획의 판단이다(애니·MV는 세로 명시가 있을 때만 `native_9x16`).
- **타입 일관성:** `delivery`, `delivery_aspect`, `vertical_mode`, `stage_gap`, `IX15` 이름이 Task 2·3·4와 Global Constraints에서 일치한다.
- **골든 변경:** `"틱톡용 15초 로맨스 쇼츠"` 1줄만 의도적으로 바꾸며 Review Focus·Task 2 Step 5에 명시했다.
