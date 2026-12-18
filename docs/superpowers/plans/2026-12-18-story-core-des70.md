# Story Core (DES-70) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 대본(SYN·PLT·SCR)에 스토리 코어 필드를 도입하고, 그것을 검사(`story_lint`)·검수(QA1 레인 D)·연출 컴파일러(DPLAN)·단계 브릿지에 연결한다.

**Architecture:** 공용 파서 `story_doc.py` 하나가 SYN `story_core` JSON, PLT 비트 `key: value` 필드와 `## setups` 표, SCR 씬 머리를 읽는다. `story_lint.py`와 `directing_compiler.py`는 이 파서만 쓴다. 비트 이름과 길이 계층은 루트 `references/`의 YAML 두 개가 정본이다. 모든 새 검사는 경고 모드이고, `story_contract: 2`가 없는 기존 프로젝트는 동작이 바뀌지 않는다.

**Tech Stack:** Python 3.12+ 표준 라이브러리 + PyYAML(기존 의존), pytest.

**Spec:** `video-preproduction-skills/docs/design/70-story-core-and-script-to-directing-handoff.md` (DES-70). 데이터 값은 `72-story-structure-profiles-and-craft-references.md`(DES-72) §2.1·§2.2·§2.6에서 가져온다. 경계는 DES-70 §3.10(DES-69 QA-LOGIC)이 정한다.

**Plan series (DES-70 §9 order):** 이 문서는 1–3·5·6번과 2번의 데이터를 다룬다. 이후 계획은 별도 문서로 만든다. Plan 2: DES-69 QA-LOGIC 계약·`story_logic.py`(코드 `LG`). Plan 3: DES-71 오케스트레이터(`story_pitch.py`, `story_mode`, 종료점 `script`). Plan 4: DES-72 참조 문서·시리즈 엔진·카드 근거 재부착 + DES-75. Plan 5: DES-74. Plan 6: DES-73.

## Global Constraints

- 새 검사는 모두 `severity: warning`. `--strict`에서만 SL01·SL03·SL09가 `error`가 된다(DES-70 §3.6).
- 계약 표시는 SYN `story_core.story_contract: 2`. 없으면 `story_lint`는 info `SL00 legacy` 한 줄만 낸다. 코드는 SL01–SL12와 함께 등록한다.
- 경로: 레지스트리 YAML은 루트 `references/`(`short-structure-profiles.yaml`과 같은 위치). 스크립트는 `video-preproduction-skills/scripts/`, 테스트는 `video-preproduction-skills/tests/`.
- 대본 파일 탐색은 `cp2/stage_gate.py`의 `_first(project, ("story",), "SYN*.md")`를 재사용한다(`01_story` → `01_script`).
- PLT가 없는 기존 입력에서 `directing_compiler.py plan`의 출력 해시(`plan_sha256`)는 바뀌면 안 된다.
- 비트 기능 id 10종: `hook, setup, inciting, escalation, contact, reveal, turn, crisis, climax, button`.
- 길이 계층 경계(초, 작은 쪽 포함): `micro` ≤60, `short` ≤180, `mid` ≤480, `long` ≤1200. 그보다 길거나 연재면 `serial`/`long`. 길이를 모르면 `micro` 최소 요구 + info.
- 작법 출처를 인용한 값은 `confidence: I`.
- 유지보수 게이트: 작은 변경 `python3 qa/run_gates.py --quick`, 마지막 작업 `--full`.

## Review Focus

1. **PLT 값 표기 흔들림** — 전각 콜론 `：`, 화살표 `->`·`→`, 전하 앞뒤 공백, `±`를 `+-`로 쓰는 경우. 같은 의미로 읽혀야 한다 → Task 2 `test_parse_value_variants`.
2. **비트 번호 중복·순서 뒤섞임** — `## B03`이 두 번이거나 B05가 B02보다 먼저 나온다. 앞쪽 것을 유지하고 SL09 경고를 내며, 순서는 문서 순서다 → Task 3 `test_duplicate_beat_id_warns`.
3. **`story_core` JSON 깨짐** — 펜스 안 JSON 문법 오류. 크래시 없이 SL01(메시지에 파싱 오류)을 낸다 → Task 3 `test_malformed_story_core_is_sl01`.
4. **길이 정보 없음** — `00_brief/GPR.json`도 `length_tier`도 없다. `micro` 최소 필수 + info `SL00 tier_unknown` → Task 3 `test_unknown_length_uses_micro_minimum`.
5. **PLT `emotion`이 EMO id가 아니라 관객 라벨**(예: `카타르시스`). 컴파일러는 EMO로 오인하지 않고 기존 매칭 경로로 간다 → Task 5 `test_plt_emotion_label_falls_back`.

---

### Task 1: 비트 기능·길이 계층 레지스트리

**Files:**
- Create: `references/story-beat-functions.yaml`
- Create: `references/story-structure-profiles.yaml`
- Create: `video-preproduction-skills/scripts/story_doc.py` (이 작업에서는 로더 3개만)
- Test: `video-preproduction-skills/tests/test_story_registries.py`

**Interfaces:**
- Produces: `load_beat_registry(path: Path | None = None) -> dict[str, dict]` (id → 항목), `load_structure_profiles(path: Path | None = None) -> dict`, `length_tier(duration_s: float | None, serial: bool = False) -> str | None` (`None`이면 모름).

- [x] **Step 1: Write the failing tests**

```python
def test_beat_registry_ids_and_mappings():
    reg = sd.load_beat_registry()
    assert list(reg) == ["hook","setup","inciting","escalation","contact","reveal","turn","crisis","climax","button"]
    windows = {"hook","setup","escalate","turn","ending"}                       # short_structure_check WINDOW_ORDER
    dplan = {"hook","escalation","contact","reveal","turn","button"}            # directing_compiler KNOWN_FUNCTIONS 중 서사 6종
    for fid, item in reg.items():
        assert item["window"] in windows
        df = item["dplan_function"]
        assert (df if isinstance(df, str) else df["value"]) in dplan
    assert reg["setup"]["dplan_function"] == {"value": "escalation", "fallback": True}
    assert reg["crisis"]["window"] == "turn" and reg["climax"]["window"] == "ending"

def test_overlays_resolve_to_registry_ids():
    data = yaml.safe_load((ROOT/"references/story-beat-functions.yaml").read_text())
    for overlay in data["overlays"].values():
        assert set(overlay.values()) <= set(sd.load_beat_registry())
    assert data["overlays"]["DES-17"] == {"C1":"hook","C2":"escalation","C3":"turn","C4":"button"}

def test_argument_aliases_present():
    reg = sd.load_beat_registry()
    assert reg["hook"]["aliases"]["argument"] == ["question"]
    assert reg["escalation"]["aliases"]["argument"] == ["evidence"]
    assert reg["turn"]["aliases"]["argument"] == ["reframe"]
    assert reg["button"]["aliases"]["argument"] == ["takeaway"]

@pytest.mark.parametrize("dur,serial,tier", [(60,False,"micro"),(61,False,"short"),(180,False,"short"),(480,False,"mid"),(1200,False,"long"),(30,True,"serial"),(None,False,None)])
def test_length_tier(dur, serial, tier):
    assert sd.length_tier(dur, serial) == tier

def test_structure_profile_positions_have_source_and_confidence():
    prof = sd.load_structure_profiles()
    assert set(prof["tiers"]) == {"micro","short","mid","long","serial"}
    for pid, pos in prof["positions"].items():
        assert pid.startswith("POS-") and pos["source"] and pos["confidence"] == "I"
    assert prof["positions"]["POS-revenge-peak"]["pct"] == [60, 70]
    assert prof["precedence"] == ["route_contract","subgenre_device_card","genre_card","gdp","length_tier"]
```

- [x] **Step 2: Run to verify failure**

Run: `cd video-preproduction-skills && python3 -m pytest tests/test_story_registries.py -q`
Expected: FAIL (`ModuleNotFoundError: story_doc`)

- [x] **Step 3: Write the two YAML files and the loaders**

`story-beat-functions.yaml`: `schema: story-beat-functions-v1`, `functions:` 목록(DES-70 §3.4 골격 + 정의 한 줄씩 + `aliases.argument`(DES-72 §2.5d) + `aliases.bs2`), `overlays:`(DES-17, DES-32). `dplan_function`은 `hook→hook, setup→{escalation,fallback}, inciting→{escalation,fallback}, escalation→escalation, contact→contact, reveal→reveal, turn→turn, crisis→{turn,fallback}, climax→{reveal,fallback}, button→button`.

`story-structure-profiles.yaml`: `schema: story-structure-profiles-v1`, `tiers:` 5개(DES-72 §2.1 표의 `scene_count` 시드: micro [1,4], short [3,8], mid [6,15], long [12,30], serial [4,8] per episode), `function_windows`(퍼센트 `[start,end]`): micro·short는 DES-62 window를 그대로 기능에 매핑(hook [0,8], setup·inciting [0,25], escalation·contact [8,55], turn·reveal·crisis [25,80], climax·button [55,100]). mid·long: inciting [5,15], turn [40,60], crisis [65,80], climax [80,95], button [90,100], 나머지는 micro 값. `positions:` DES-72 §2.2 7행(`POS-delayed-title [80,90]`, `POS-rofan-reveal [70,85]`, `POS-revenge-peak [60,70]`, `POS-twist-end [85,100]`, `POS-short-turn [0,80]`, `POS-long-midpoint {midpoint:50, crisis:[70,75]}`, `POS-serial-arc {mid_turn_ep:[3,4], max_crisis_ep:5}`), 각 `source`(문서·카드 ID 목록)·`confidence: I`. `precedence:` 위 테스트 순서.

Loaders: `yaml.safe_load`, 기본 경로는 `Path(__file__).resolve().parents[2] / "references" / ...`.

- [x] **Step 4: Run to verify pass**

Run: `cd video-preproduction-skills && python3 -m pytest tests/test_story_registries.py -q`
Expected: PASS

- [x] **Step 5: Commit**

```bash
git add references/story-beat-functions.yaml references/story-structure-profiles.yaml video-preproduction-skills/scripts/story_doc.py video-preproduction-skills/tests/test_story_registries.py
git commit -m "feat(story): beat-function and length-tier registries (DES-70 §3.4, DES-72 §2.1-2.2)"
```

### Task 2: 대본 문서 파서와 SYN/PLT/SCR 양식

**Files:**
- Modify: `video-preproduction-skills/scripts/story_doc.py`
- Modify: `video-preproduction-skills/story-writer/assets/SYN-template.md`, `PLT-template.md`, `SCR-template.md`
- Test: `video-preproduction-skills/tests/test_story_doc.py`

**Interfaces:**
- Consumes: Task 1 loaders.
- Produces (dataclasses, `frozen=True`):
  - `ValueShift(axis: str, start: str, end: str)`; `parse_value(raw: str) -> ValueShift | None` (charges normalized to `"+"|"-"|"±"`).
  - `Beat(id: str, order: int, fields: dict[str, str], value: ValueShift | None, function: str | None, window: str | None, scene: str | None, t: tuple[float, float] | None, link: str | None, setup_refs: tuple[tuple[str, str], ...])` — `setup_refs` holds `("plants"|"pays", "SP-nn")`.
  - `SceneHead(id: str, goal: str | None, obstacle: str | None, turn_beat: str | None)`.
  - `StoryDocs(syn_path, plt_path, scr_path, story_core: dict | None, story_core_error: str | None, beats: list[Beat], duplicate_beats: list[str], setups: list[dict], scenes: dict[str, SceneHead], dialogue_intents: dict[str, str])`.
  - `parse_story_core(text: str) -> tuple[dict | None, str | None]`; `parse_plt(text: str) -> tuple[list[Beat], list[str]]`; `parse_setups(text: str) -> list[dict]` (keys `id, kind, plant, payoff, method, thr`); `parse_scr(text: str) -> tuple[dict[str, SceneHead], dict[str, str]]`; `load_story(project: Path) -> StoryDocs`.

- [x] **Step 1: Write the failing tests**

```python
PLT = """# PLT
## B01
function: hook
scene: S01
t: 0-3
## B02
function：reveal
scene: S02
value: 신뢰 + -> -
conflict: CHR-01 >< CHR-02 (장부)
turn: revelation — 서랍 속 장부
link: but
setup_payoff: pays SP-01
## setups
| SP | 종류 | 심는 비트 | 회수 비트 | 회수 방식 | thr |
|---|---|---|---|---|---|
| SP-01 | prop | B01 | B02 | 장부 공개 | |
"""

@pytest.mark.parametrize("raw,expected", [
    ("신뢰 + → -", ("신뢰","+","-")), ("신뢰 +->-", ("신뢰","+","-")),
    ("정의 ± → +", ("정의","±","+")), ("정의 +- → +", ("정의","±","+")), ("정의 높음", None)])
def test_parse_value_variants(raw, expected):
    v = sd.parse_value(raw)
    assert (v and (v.axis, v.start, v.end)) == expected or (v is None and expected is None)

def test_parse_plt_fields_and_setups():
    beats, dups = sd.parse_plt(PLT)
    assert [b.id for b in beats] == ["B01","B02"] and dups == []
    assert beats[1].function == "reveal" and beats[1].link == "but"
    assert beats[1].value == sd.ValueShift("신뢰","+","-")
    assert beats[0].t == (0.0, 3.0) and beats[1].setup_refs == (("pays","SP-01"),)
    assert sd.parse_setups(PLT)[0] == {"id":"SP-01","kind":"prop","plant":"B01","payoff":"B02","method":"장부 공개","thr":""}

def test_story_core_parse_ok_and_error():
    ok = "## story_core\n```json\n{\"story_contract\": 2, \"logline\": \"x\"}\n```\n"
    assert sd.parse_story_core(ok) == ({"story_contract": 2, "logline": "x"}, None)
    data, err = sd.parse_story_core("## story_core\n```json\n{bad\n```\n")
    assert data is None and "JSON" in err

def test_scr_scene_heads_and_intents():
    scr = "## S03 — 실내\n목표: 장부를 가져간다\n장애: 팀장이 남아 있다\n전환: B04 (신뢰 + → -)\n- D012: 아직 안 갔어?\n의도: 표면=안부, 속뜻=빨리 나가라 / 전술: 떠보다\n"
    scenes, intents = sd.parse_scr(scr)
    assert scenes["S03"] == sd.SceneHead("S03","장부를 가져간다","팀장이 남아 있다","B04")
    assert intents["D012"].startswith("표면=안부")

def test_templates_parse_as_contract_2(tmp_path):
    for name in ("SYN","PLT","SCR"):
        shutil.copy(PRE/"story-writer/assets"/f"{name}-template.md", (tmp_path/"01_story").mkdir(exist_ok=True) or tmp_path/"01_story"/f"{name}.md")
    docs = sd.load_story(tmp_path)
    assert docs.story_core["story_contract"] == 2 and docs.story_core_error is None
    assert docs.beats and docs.beats[0].function in sd.load_beat_registry()
```

- [x] **Step 2: Run to verify failure** — `cd video-preproduction-skills && python3 -m pytest tests/test_story_doc.py -q` → FAIL.

- [x] **Step 3: Implement the parser; update the three templates**
  - Keys match `^\s*([a-z_]+)\s*[:：]\s*(.*)$` inside each `## Bnn` section (reuse `stage_gate.BEAT_HEAD`/`_sections`). Unknown keys stay in `fields`. A duplicate `## Bnn` keeps the first and adds the id to `duplicate_beats`.
  - `story_core`: the first ```` ```json ```` fence after the `## story_core` heading. `json.JSONDecodeError` → `(None, "story_core JSON: <msg>")`.
  - SCR: sections by `stage_gate.SCENE_HEAD`. `전환:` takes the first `B\d{2}`. An `의도:` line binds to the closest preceding `- Dnnn:` line.
  - Templates: SYN gets a `## story_core` block with DES-70 §3.1 keys (`story_contract: 2`, example values marked `<…>`) and keeps the existing sections. PLT shows one `## B01` with every §3.2 field, `## setups` with the header row only, and `## 씬 리스트 (mid·long만)`. SCR adds the 3-line scene head and an `의도:` example. Keep the literal ```` ```speech-timing\n[]\n``` ```` block (asserted by `test_artifact_templates.py`). Template placeholders must still parse; values like `<가치 축> + → -` are acceptable.

- [x] **Step 4: Run** `python3 -m pytest tests/test_story_doc.py tests/test_artifact_templates.py -q` → PASS.

- [x] **Step 5: Commit** — `feat(story): story_doc parser and contract-2 SYN/PLT/SCR templates (DES-70 §3.1-3.3)`.

### Task 3: `story_lint.py` (SL00–SL12)

**Files:**
- Create: `video-preproduction-skills/scripts/story_lint.py`
- Modify: `references/lint-code-registry.csv` (via CLI)
- Test: `video-preproduction-skills/tests/test_story_lint.py`, fixtures under `video-preproduction-skills/tests/fixtures/story_lint/`

**Interfaces:**
- Consumes: `story_doc.load_story`, `length_tier`, `load_beat_registry`, `load_structure_profiles`.
- Produces: `lint(project: Path, strict: bool = False) -> dict`, which returns the `story-lint-v1` object `{schema, contract, story_mode, length_tier, findings:[{code, severity, target, message, fix_hint}], lenses_checked, lenses_not_checked, summary_line}`. CLI: `story_lint.py --project ROOT [--json] [--strict]`. Exit 0 unless `--strict` and an error finding exists (then 1). Unreadable project dir gives exit 2.
- Constant: `REQUIRED_BY_TIER = {"micro": ["logline","protagonist.want","opposition.on_screen","stakes.STK","stakes.visible_as","ending.type"], "short": [...micro, "controlling_idea","bookends"], "mid": [...short, "protagonist.need","protagonist.flaw","protagonist.decision_rule","opposition.wants_same"], "long": <mid>, "serial": <mid>}`; `story_mode=argument` uses `["logline","controlling_idea"]`, `story_mode=ad` uses `["logline","ending.type"]`.
- `lenses_not_checked` always includes `"rules/timeline/state carryover (DES-69 QA-LOGIC)"` and `"semantic judgement (QA1 lane D)"`.

- [x] **Step 1: Write failing tests** (fixture builder `make_project(tmp_path, syn, plt, scr, gpr_duration=None, index=None)`):

```python
def test_clean_micro_has_no_warnings(tmp_path): assert codes(lint(clean_micro(tmp_path))) == []
def test_legacy_without_contract_is_info_only(tmp_path):
    r = lint(make_project(tmp_path, syn="## 로그라인\nx\n", plt="## B01\nscene: S01\n", scr="## S01\n- D001: a\n"))
    assert [(f["code"], f["severity"]) for f in r["findings"]] == [("SL00","info")]
def test_malformed_story_core_is_sl01(tmp_path): ...            # message contains "story_core JSON"
def test_visible_as_abstract_word_is_sl01(tmp_path): ...         # visible_as="명예" → SL01; "CHR-02의 가게" → none
def test_value_unchanged_is_sl03(tmp_path): ...                  # B03 value "신뢰 + → +" → SL03 target "B03"; hook beat exempt
def test_two_and_then_links_is_sl05(tmp_path): ...
def test_setup_without_payoff_is_sl06_unless_thr(tmp_path): ...  # same doc + 02_bible/THR.md present → no SL06, info "THR 미등록" only for rows with empty thr
def test_climax_without_choice_is_sl07_except_ad(tmp_path): ...
def test_opening_equals_ending_charge_is_sl08(tmp_path): ...      # ending.type=open + reason → severity info
def test_duplicate_beat_id_warns(tmp_path): ...                  # SL09 target "B03"
def test_function_window_mismatch_is_sl09(tmp_path): ...         # function: reveal + window: setup
def test_scene_without_head_is_sl10(tmp_path): ...
def test_bookends_missing_is_sl11_info(tmp_path): ...
def test_beat_outside_tier_window_is_sl12_info(tmp_path): ...    # micro 58s, hook t: 10-14 → SL12
def test_unknown_length_uses_micro_minimum(tmp_path): ...        # no GPR → SL00 tier_unknown info, SL01 judged against micro list
def test_argument_mode_skips_conflict_and_choice(tmp_path): ...  # index.json story_mode=argument → no SL04/SL07
def test_strict_promotes_only_sl01_sl03_sl09(tmp_path): ...      # exit 1 via CLI; SL05 stays warning
def test_json_reports_lenses(tmp_path):
    r = lint(clean_micro(tmp_path))
    assert "semantic judgement (QA1 lane D)" in r["lenses_not_checked"] and r["schema"] == "story-lint-v1"
```

- [x] **Step 2: Run** `python3 -m pytest tests/test_story_lint.py -q` → FAIL.
- [x] **Step 3: Register codes**, one per code: `python3 scripts/lint_code_registry.py add --code SL01 --owner DES-70 --tool video-preproduction-skills/scripts/story_lint.py --severity warning --summary "<DES-70 §3.6 내용 칸>"`, for SL00–SL12 (SL00 severity `info`). Run from the repo root.
- [x] **Step 4: Implement `lint`.** Rules from DES-70 §3.6, plus:
  - `story_mode` comes from `00_brief/index.json` (`story_mode`, default `drama` with info). `serial` comes from the same index.
  - Duration: `story_core.length_tier` (must have `length_tier_reason`, else SL01) → `00_brief/GPR.json` `axes.duration_s.value`.
  - SL01 dotted paths resolve inside `story_core`. A `visible_as` with no `CHR-`/`PRP-`/`LOC-` ref is SL01 when it is one of `ABSTRACT_STAKES = {"명예","행복","자존심","사랑","인생","미래","꿈","희망","자유"}` or is ≤2 Hangul syllables with no noun particle. Keep the heuristic list in the module.
  - SL06 is skipped when `02_bible/THR*.md` or `series-bible.json` has `threads` (DES-69). This location is provisional: Plan 2 (DES-69 contract) fixes the THR path and updates `thr_present(project) -> bool` in `story_lint.py`, so keep that check in that one function.
  - SL12 uses the beat's `t` midpoint as % of `story_core`/GPR duration against `function_windows[tier]`.
- [x] **Step 5: Run** the tests plus `python3 ../scripts/lint_code_registry.py check`. Expected: SL codes are not reported as unregistered. The pre-existing `SD16` LR04 errors are baseline; leave them alone.
- [x] **Step 6: Commit** — `feat(story): story_lint SL00-SL12 warning-mode checks (DES-70 §3.6)`.

### Task 4: `short_structure_check`가 `function`에서 window를 파생

**Files:**
- Modify: `video-preproduction-skills/scripts/short_structure_check.py` (the `## Bnn` reader at ~L89)
- Test: `qa/test_short_structure_check.py` (append)

**Interfaces:** Consumes `story_doc.load_beat_registry`.

- [x] **Step 1: Failing test:** `test_window_derived_from_function` puts `function: climax` and no `window:` in the PLT beat. The check treats it as window `ending`. Also `test_explicit_window_wins` takes `window: setup` plus `function: reveal` and uses `setup`.
- [x] **Step 2: Run** `python3 -m pytest qa/test_short_structure_check.py -q` → FAIL.
- [x] **Step 3: Implement.** If `window` is absent and `function` maps in the registry, use the registry `window`. Record `"window_source": "function"` in the beat info.
- [x] **Step 4: Run** → PASS (existing tests unchanged).
- [x] **Step 5: Commit** — `feat(story): derive short-structure window from PLT function (DES-70 §3.4)`.

### Task 5: 연출 컴파일러 PLT 연동

**Files:**
- Modify: `video-preproduction-skills/scripts/directing_compiler.py` (`build_parser` ~L1200, `cmd_plan` ~L1126, `compile_plan` beat dict ~L763, `check_plan` ~L844, `emotion_for` ~L417)
- Test: `video-preproduction-skills/tests/test_directing_compiler_plt.py`

**Interfaces:**
- Consumes: `story_doc.parse_plt`, `parse_scr`, `load_beat_registry`; `direction_matrix.match_emotion(emotion_id)`.
- Produces:
  - `parse_plt_beats(plt_text: str, scr_text: str | None, plt_version: str) -> list[dict]` returns macro beats with the existing keys (`id, function, function_source="plt", summary, dialogue, has_dialogue, text, duration_s, t_start`) plus `plt_id`, `plt_ref` (`"PLT@<ver>.<Bnn>"`), `emotion_hint`, `story`.
  - `story` = `{value, conflict, turn, link, choice, knowledge, status_shift, setup_payoff, scene_head:{goal, obstacle}, intent_refs:[Dnnn]}`, with absent keys omitted. `value` is serialized as `{"axis": ValueShift.axis, "from": ValueShift.start, "to": ValueShift.end}`; other fields are the raw PLT strings.
  - `resolve_plt_version(project: Path | None, plt_path: Path) -> str` reads `ledger.json` → `"PLT@vN"`, else a file header `version: vN`, else `"unpinned"`.
  - CLI: `plan --plt PATH` and `plan --project ROOT` (auto-finds `01_story/PLT*.md`, then `01_script/`, and the SCR beside it). `check --plt PATH` turns on DC-11.

- [x] **Step 1: Failing tests**

```python
def test_plt_function_overrides_keywords(tmp_path):   # PLT says B02 function: escalation while summary contains "정체" (keyword→reveal)
    plan = make_plan_plt(tmp_path)
    assert {b["function"] for b in plan["beats"] if b["macro_beat_id"] == "B02"} == {"escalation"}
    assert all(b["classification"]["source"] == "plt" for b in plan["beats"])
def test_beat_ref_uses_plt_id_and_version(tmp_path):  # ledger pins PLT@v3 → every beat_ref startswith "PLT@v3.B0"; equals plt_ref of its macro beat
def test_beat_ref_unpinned_without_ledger(tmp_path):  # → "PLT@unpinned.B01"
def test_plt_emotion_id_wins(tmp_path):               # PLT emotion: EMO-01 → emotion_id "EMO-01", emotion_source "plt"
def test_plt_emotion_label_falls_back(tmp_path):      # PLT emotion: 카타르시스 → emotion_source startswith "matrix:" or "fallback"
def test_story_object_carried_per_beat(tmp_path):     # beats[] of macro B02 have story.link == "but", story.value == {"axis":"신뢰","from":"+","to":"-"}
def test_legacy_script_hash_unchanged():              # existing fixture directing_romance_90s.md: plan_sha256 equals the value recorded before this task (capture in Step 2)
def test_check_dc11_when_beat_ref_unresolved(tmp_path):  # mutate a beat_ref to PLT@v3.B99; check --plt → code DC-11 severity warning
def test_dept_packets_shape_unchanged(tmp_path):     # DC-06 still passes; packet items keep keys {rule, ref, beats}
```

- [x] **Step 2: Capture the legacy hash.** Run the current `plan` on `tests/fixtures/directing_romance_90s.md` with the args in `make_plan` (tests/test_directing_compiler.py) and put its `plan_sha256` in `test_legacy_script_hash_unchanged` as a literal. Then run the new tests → FAIL.
- [x] **Step 3: Implement.**
  - In the PLT path, `beat_ref = macro["plt_ref"]`. The legacy path keeps the existing `f"PLT@v1.B{i+1:02d}"` byte-for-byte (spec §3.5.3 tension, settled here: hash invariance wins and DC-11 flags it when checked against a real PLT).
  - Emotion: if `emotion_hint` matches `^EMO-\d+$` and `match_emotion(...)["ok"]`, build the same dict shape as `emotion_for` with `emotion_source: "plt"`, `emotion_confidence: "P"`, `rules` from the linked rows. Otherwise call `emotion_for` unchanged.
  - `beat["story"] = macro["story"]` only when present (legacy dict unchanged).
  - A PLT function with a registry `dplan_function` object maps to its `value` and sets `field_sources["function"] = "registry_fallback"`.
  - DC-11 is a `warning`: a `beat_ref` whose `Bnn` is not in the given PLT.
- [x] **Step 4: Run** `python3 -m pytest tests/test_directing_compiler.py tests/test_directing_compiler_plt.py tests/test_plan_check.py -q` → PASS.
- [x] **Step 5: Commit** — `feat(story): directing compiler reads PLT functions, story fields and pinned beat refs (DES-70 §3.5)`.

### Task 6: QA1 레인 D와 부서 지침

**Files:**
- Modify: `video-preproduction-skills/docs/design/04-qa1-audience-reaction.md` (§3 add lane D; §4 add R10–R13; §5 add row `3c`; §7 template adds `## D. 구조 검수`)
- Modify: `video-preproduction-skills/audience-reaction-qa/assets/QAR-1-template.md`, `video-preproduction-skills/audience-reaction-qa/SKILL.md`
- Modify: `video-preproduction-skills/story-writer/SKILL.md` (DES-70 §3.9 order; self-check items; registry reference replaces the "hook/escalation/turn/reveal/button" wording; boundary note for `의도:`)
- Modify: `video-preproduction-skills/performance-director/SKILL.md` (one sentence: read SCR `의도:` as input to surface/true intent; `override_reason` when differing)
- Modify: `video-preproduction-skills/production-director/SKILL.md` + `assets/DNT-template.md` (DNT `장면 목표`·`서브텍스트` are drafted from SCR scene heads and `의도:` lines, then confirmed by the director — DES-70 §3.5 table)
- Modify: `video-preproduction-skills/character-designer/SKILL.md` (persona `결정 규칙` copies SYN `protagonist.decision_rule`; changing it needs `RUL` — DES-70 §3.1 boundary)
- Test: `video-preproduction-skills/tests/test_qa1_lane_d.py`

- [ ] **Step 1: Failing tests:** `test_qar1_template_has_lane_d` checks the template contains `## D. 구조 검수`, `R10`, `R13`, `점검한 렌즈`, `점검하지 않은 렌즈`, `verified: structural`. `test_des04_has_row_3c` checks DES-04 contains `3c` and `R10·R11`. `test_story_writer_skill_mentions_story_lint_and_registry` checks the SKILL contains `story_lint.py` and `story-beat-functions.yaml`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Edit the docs** with DES-70 §3.7 text verbatim for the rubric rows and judgement rule. Keep each SKILL.md's required headings (`check_skills.py` CREW_HEADINGS).
- [ ] **Step 4: Run** `python3 -m pytest tests/test_qa1_lane_d.py tests/test_check_skills.py -q` and `python3 scripts/check_skills.py` → PASS / no new SK errors.
- [ ] **Step 5: Commit** — `docs(story): QA1 lane D rubric R10-R13 and story-writer contract-2 procedure (DES-70 §3.7, §3.9)`.

### Task 7: 단계 브릿지 배선

**Files:**
- Modify: `scripts/stage_bridge.py` (P1 dict ~L696, QA1 dict ~L717)
- Test: `qa/test_stage_bridge.py` (append)

**Interfaces:** P1 `mandatory_commands` gains:
- `python3 {pre}/scripts/story_lint.py --project {project_str} --json`
- `python3 {pre}/scripts/target_emotion_check.py --project {project_str}`
- `python3 scripts/series_bible.py check {project_str}` only when the project index says `serial`

QA1 gains `story_lint.py --json`. P1 `strict_gate_commands` gains `story_lint.py --project {project_str} --strict`. P1 `mandatory_read_skills` gains `references/story-beat-functions.yaml` and the DES-70 doc. `forbidden_shortcuts` gains `"Writing SCR before SYN story_core (contract 2)"`.

- [ ] **Step 1: Failing tests:** `test_p1_runs_story_lint_and_target_emotion` and `test_qa1_runs_story_lint` use `fx.build(tmp_path, "P0")` + `build_bridge_payload(stage="P1"/"QA1")`. `test_serial_project_adds_series_bible_check` covers the serial case. `test_story_lint_strict_only_when_gate_strict` checks that the default bridge result lists the strict command as `skipped(gate_strict=false)`.
- [ ] **Step 2: Run** `python3 -m pytest qa/test_stage_bridge.py -q` → FAIL.
- [ ] **Step 3: Implement.** Read the serial flag via `serial_continuity.derive_serial_project(project)` (the same call `stage_gate.check_script` uses).
- [ ] **Step 4: Run** `python3 -m pytest qa/test_stage_bridge.py -q` → PASS, including `test_all_stage_mandatory_skill_paths_exist`.
- [ ] **Step 5: Commit** — `feat(story): wire story_lint and target_emotion into P1/QA1 bridge (DES-70 §3.8)`.

### Task 8: 작법서 근거 등록

**Files:**
- Modify: `references/knowledge-source-registry.csv` (17 rows, DES-72 §2.6 table, column order of the existing header)
- Test: `qa/test_knowledge_source_registry.py` (create if absent)

- [ ] **Step 1: Failing test:** `test_story_craft_sources_registered` asserts these 17 ids exist: SRC-MCKEE-STORY, SRC-TRUBY-ANATOMY, SRC-VOGLER-JOURNEY, SRC-NASH-STC-TV, SRC-SNYDER-STC, SRC-FIELD-SCREENPLAY, SRC-YORK-WOODS, SRC-CAMPBELL-HERO, SRC-MOVSHOVITZ-PIXAR, SRC-BLAZER-ANIM, SRC-CULHANE-ANIM, SRC-HOGAN-MIND, SRC-HOOKS-ACTING, SRC-BALDIE-24, SRC-MINTO-PYRAMID, SRC-KALIA-TED, SRC-DUCA-DATASTORY. It also asserts `test_registry_ids_unique_and_column_count` and that every new row has `license_boundary == "원문 복사 금지. 개념과 위치 메모만. 로컬 사본 재배포 금지"`.
- [ ] **Step 2: Run** → FAIL. **Step 3:** Add the rows: `type=book`, `access=print_or_library`, `trust_tier` per DES-72, `last_checked=2026-12-18`, `notes` = ARCH relative path. Each path must be checked to exist on the archive (`/run/media/declan/Data/아카이브/45_책-강의/04_주제별-라이브러리/`) before adding; a missing path is written as `notes: "사본 미확인"`. **Step 4:** Run → PASS. **Step 5:** Commit — `docs(story): register story-craft sources (DES-72 §2.6)`.

**Deferred to Plan 2:** DES-70 §7 item 8 (lens-separation test on the 〈어의님〉 fixture) needs the DES-69 fixture `qa/fixtures/story_logic/gwiui_case/`, which Plan 2 creates. Plan 2 must add `test_story_lint_no_double_report_on_gwiui_case`.

### Task 9: 전체 게이트와 상태 전이

- [ ] **Step 1:** `python3 qa/run_gates.py --full` → all gates pass, except the pre-existing `lint_code_registry check` SD16 errors. If those still fail, record them as baseline in the commit message. Do not fix them in this plan.
- [ ] **Step 2:** `python3 scripts/design_doc_status_check.py check` → 0 error.
- [ ] ⚠ **Step 3 (사용자 승인 필요):** In DES-70, change `상태:` from `approved` to `active` and append the approval-record row `| <date> | \`approved\` → \`active\` | user | 구현 커밋 <hashes>: story_doc·story_lint·컴파일러 PLT·QA1 레인 D·브릿지 | |`. Do this only after the user confirms the implementation report (the record needs user approval). Then run `python3 scripts/design_doc_status_check.py index`.
- [ ] ⚠ **Step 4 (Step 3 승인 후): Commit** — `docs(story): DES-70 active`.
