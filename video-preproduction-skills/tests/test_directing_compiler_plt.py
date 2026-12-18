"""DES-70 §3.5: the directing compiler reads PLT beat functions, story fields and pinned beat refs."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "directing_compiler.py"
LEGACY_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "directing_romance_90s.md"
# plan_sha256 of the legacy script plan, captured before DES-70 changed the compiler (must never move)
LEGACY_PLAN_SHA256 = "182bf6db91bb92019d57f97e33f9f033e1ed7a9f8dc0114cec57e2aecf38cc13"

PLT = """# PLT
## B01
function: hook
scene: S01
t: 0-3
summary: 연회장 촛불 아래 시선이 스친다
## B02
function: escalation
scene: S02
t: 3-30
summary: 정체를 폭로하겠다는 압박이 커진다
value: 신뢰 + -> -
conflict: CHR-01 >< CHR-02 (정체)
link: but
emotion: 카타르시스
## B03
function: crisis
scene: S02
t: 30-50
value: 정의 - → ±
conflict: CHR-01 >< CHR-02 (선택)
choice: 인장을 내보인다
link: therefore
## B04
function: reveal
scene: S03
t: 50-80
summary: 인장이 드러난다
value: 정체 ± → +
conflict: CHR-01 >< CHR-02 (인장)
turn: revelation — 인장
link: therefore
emotion: EMO-01
knowledge: audience_only — 동생이 사본을 가졌다
setup_payoff: pays SP-01
status_shift: CHR-02 높음→낮음
## B05
function: button
scene: S04
t: 80-90
summary: 반응 클로즈업
"""

SCR = """# SCR
## S01
목표: 눈길을 피하지 않는다
장애: 연회장의 시선
전환: B01
## S02
목표: 정체를 지킨다
장애: 팀장의 추궁
전환: B02
- D001: 감히 내 앞에서 그런 말을 하다니.
의도: 표면=분노, 속뜻=두려움 / 전술: 몰아붙이다
- D002: 증명해 보이세요.
## S03
목표: 인장을 보인다
장애: 침묵
전환: B04
## S04
목표: 여운
장애: 없음
전환: B05
"""

LEDGER = {"schema_version": 1, "artifacts": {"PLT": [{"version": 3, "status": "current", "path": "01_story/PLT.md", "sha256": "x", "consumes": []}]}}


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=str(ROOT))


def make_project(tmp: Path, ledger: dict | None = None, plt: str = PLT) -> Path:
    proj = tmp / "proj"
    (proj / "01_story").mkdir(parents=True)
    (proj / "01_story/PLT.md").write_text(plt, encoding="utf-8")
    (proj / "01_story/SCR.md").write_text(SCR, encoding="utf-8")
    if ledger is not None:
        (proj / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    return proj


def make_plan_plt(tmp: Path, ledger: dict | None = None, plt: str = PLT) -> tuple[dict, Path, Path]:
    proj = make_project(tmp, ledger, plt)
    out = tmp / "plan.json"
    proc = run("plan", "--request", "로맨스 판타지 90초 세로 드라마", "--profile", "romance_fantasy", "--format", "micro_drama",
               "--aspect", "r9_16", "--duration", "90", "--project", str(proj), "--out", str(out))
    assert proc.returncode == 0, proc.stderr + proc.stdout
    return json.loads(out.read_text(encoding="utf-8")), out, proj


def by_macro(plan: dict, macro: str) -> list[dict]:
    return [b for b in plan["beats"] if b["macro_beat_id"] == macro]


def test_plt_function_overrides_keywords(tmp_path):
    plan, _, _ = make_plan_plt(tmp_path, LEDGER)
    assert {b["function"] for b in by_macro(plan, "B02")} == {"escalation"}   # "폭로" keyword would classify as reveal
    assert all(b["classification"]["source"] == "plt" for b in plan["beats"])


def test_registry_fallback_function_is_recorded(tmp_path):
    plan, _, _ = make_plan_plt(tmp_path, LEDGER)
    crisis = by_macro(plan, "B03")
    assert {b["function"] for b in crisis} == {"turn"}
    assert all(b["field_sources"]["function"] == "registry_fallback" for b in crisis)
    assert all(b["classification"]["plt_function"] == "crisis" for b in crisis)


def test_beat_ref_uses_plt_id_and_pinned_version(tmp_path):
    plan, _, _ = make_plan_plt(tmp_path, LEDGER)
    for b in plan["beats"]:
        assert b["beat_ref"] == f"PLT@v3.{b['macro_beat_id']}"
    assert {b["macro_beat_id"] for b in plan["beats"]} == {"B01", "B02", "B03", "B04", "B05"}


def test_beat_ref_unpinned_without_ledger(tmp_path):
    plan, _, _ = make_plan_plt(tmp_path)
    assert all(b["beat_ref"].startswith("PLT@unpinned.B0") for b in plan["beats"])


def test_beat_ref_version_from_plt_header(tmp_path):
    plan, _, _ = make_plan_plt(tmp_path, plt="version: v7\n" + PLT)
    assert all(b["beat_ref"].startswith("PLT@v7.B0") for b in plan["beats"])


def test_plt_emotion_id_wins(tmp_path):
    plan, _, _ = make_plan_plt(tmp_path, LEDGER)
    for b in by_macro(plan, "B04"):
        assert b["emotion_id"] == "EMO-01" and b["field_sources"]["emotion_id"] == "plt"


def test_plt_emotion_label_falls_back(tmp_path):
    plan, _, _ = make_plan_plt(tmp_path, LEDGER)
    for b in by_macro(plan, "B02"):
        assert b["field_sources"]["emotion_id"].startswith(("matrix:", "fallback"))


def test_story_object_carried_per_beat(tmp_path):
    plan, _, _ = make_plan_plt(tmp_path, LEDGER)
    for b in by_macro(plan, "B02"):
        assert b["story"]["link"] == "but"
        assert b["story"]["value"] == {"axis": "신뢰", "from": "+", "to": "-"}
        assert b["story"]["scene_head"] == {"goal": "정체를 지킨다", "obstacle": "팀장의 추궁"}
        assert b["story"]["intent_refs"] == ["D001"]
    for b in by_macro(plan, "B04"):
        s = b["story"]
        assert s["knowledge"].startswith("audience_only") and s["setup_payoff"] == "pays SP-01" and s["status_shift"].startswith("CHR-02")
        assert "choice" not in s


def test_dialogue_from_scr_scene_marks_has_dialogue(tmp_path):
    plan, _, _ = make_plan_plt(tmp_path, LEDGER)
    assert all(b["has_dialogue"] for b in by_macro(plan, "B02"))
    assert not any(b["has_dialogue"] for b in by_macro(plan, "B05"))


def test_legacy_script_plan_has_no_story_object_and_hash_unchanged(tmp_path):
    out = tmp_path / "legacy.json"
    proc = run("plan", "--request", "로맨스 판타지 90초 세로 드라마", "--profile", "romance_fantasy", "--script", str(LEGACY_FIXTURE),
               "--format", "micro_drama", "--aspect", "r9_16", "--duration", "90", "--out", str(out))
    assert proc.returncode == 0, proc.stderr
    plan = json.loads(out.read_text(encoding="utf-8"))
    assert plan["plan_sha256"] == LEGACY_PLAN_SHA256
    assert all("story" not in b for b in plan["beats"]) and plan["beats"][0]["beat_ref"] == "PLT@v1.B01"


def test_check_passes_cleanly_and_dept_packets_shape_unchanged(tmp_path):
    plan, out, proj = make_plan_plt(tmp_path, LEDGER)
    proc = run("check", "--plan", str(out), "--plt", str(proj / "01_story/PLT.md"))
    result = json.loads(proc.stdout)
    assert result["ok"], result["codes"]
    assert not [c for c in result["codes"] if c["code"] in ("DC-06", "DC-11")]
    for items in plan["dept_packets"].values():
        for item in items:
            assert set(item) == {"rule", "ref", "beats"}


def test_check_dc11_when_beat_ref_unresolved(tmp_path):
    plan, out, proj = make_plan_plt(tmp_path, LEDGER)
    plan["beats"][0]["beat_ref"] = "PLT@v3.B99"
    out.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    result = json.loads(run("check", "--plan", str(out), "--plt", str(proj / "01_story/PLT.md")).stdout)
    got = [c for c in result["codes"] if c["code"] == "DC-11"]
    assert got and got[0]["severity"] == "warning" and got[0]["beat_id"] == plan["beats"][0]["beat_id"]


def test_check_dc11_flags_legacy_refs_against_a_real_plt(tmp_path):
    out = tmp_path / "legacy.json"
    run("plan", "--request", "로맨스 판타지 90초 세로 드라마", "--profile", "romance_fantasy", "--script", str(LEGACY_FIXTURE),
        "--format", "micro_drama", "--aspect", "r9_16", "--duration", "90", "--out", str(out))
    proj = make_project(tmp_path)
    result = json.loads(run("check", "--plan", str(out), "--plt", str(proj / "01_story/PLT.md")).stdout)
    assert any(c["code"] == "DC-11" for c in result["codes"])


def test_check_without_plt_never_emits_dc11(tmp_path):
    _, out, _ = make_plan_plt(tmp_path, LEDGER)
    assert not [c for c in json.loads(run("check", "--plan", str(out)).stdout)["codes"] if c["code"] == "DC-11"]


def test_plt_given_directly_without_project(tmp_path):
    proj = make_project(tmp_path, LEDGER)
    out = tmp_path / "p.json"
    proc = run("plan", "--request", "로맨스 판타지 90초 세로 드라마", "--profile", "romance_fantasy", "--format", "micro_drama",
               "--aspect", "r9_16", "--duration", "90", "--plt", str(proj / "01_story/PLT.md"), "--out", str(out))
    assert proc.returncode == 0, proc.stderr + proc.stdout
    plan = json.loads(out.read_text(encoding="utf-8"))
    assert plan["beats"][0]["beat_ref"].startswith("PLT@v3.")   # project root inferred from 01_story/..
    assert "story" in plan["beats"][0] and plan["plt_ref"] == "PLT@v3"


def test_plt_without_beats_is_dc02(tmp_path):
    proj = make_project(tmp_path, plt="# PLT\nnothing here\n")
    proc = run("plan", "--request", "로맨스 판타지 90초 세로 드라마", "--profile", "romance_fantasy", "--format", "micro_drama",
               "--aspect", "r9_16", "--duration", "90", "--project", str(proj))
    assert proc.returncode == 2 and "DC-02" in proc.stdout


# ---- DES-73 §3.1: the DNT visual progression map travels into the plan
VISUAL = {"visual_contract": 1, "spine": "방이 좁아진다",
          "axes": [{"axis": "shot_scale", "follows": "story.intensity", "curve": "rise", "start": "MS", "end": "ECU", "reason": "압박"}],
          "key_beats": [{"beat": "B04", "intent": "가장 좁은 지점", "targets": {"shot_scale": "ECU", "contrast": "high"}}],
          "contrast_affinity": [], "color_script": []}


def plan_with_dnt(tmp: Path, dnt: str | None) -> dict:
    proj = make_project(tmp, LEDGER)
    if dnt is not None:
        (proj / "03_conti").mkdir()
        (proj / "03_conti/DNT.md").write_text(dnt, encoding="utf-8")
    out = tmp / "plan.json"
    proc = run("plan", "--request", "로맨스 판타지 90초 세로 드라마", "--profile", "romance_fantasy", "--format", "micro_drama",
               "--aspect", "r9_16", "--duration", "90", "--project", str(proj), "--out", str(out))
    assert proc.returncode == 0, proc.stderr + proc.stdout
    return json.loads(out.read_text(encoding="utf-8"))


def dnt_with(block: dict | str) -> str:
    raw = block if isinstance(block, str) else json.dumps(block, ensure_ascii=False)
    return f"# DNT\n\n## visual_progression\n\n```json\n{raw}\n```\n"


def test_plan_carries_visual_progression_and_targets(tmp_path):
    plan = plan_with_dnt(tmp_path, dnt_with(VISUAL))
    assert plan["visual_progression"]["spine"] == "방이 좁아진다" and plan["visual_progression"]["visual_contract"] == 1
    for b in plan["beats"]:
        if b["macro_beat_id"] == "B04":
            assert b["visual_targets"] == {"shot_scale": "ECU", "contrast": "high"}
        else:
            assert "visual_targets" not in b


def test_plan_without_visual_progression_keeps_hash(tmp_path):
    base = plan_with_dnt(tmp_path / "a", None)
    plain = plan_with_dnt(tmp_path / "b", "# DNT\n\n## S01\n1. 장면 목표: x\n")
    assert "visual_progression" not in base and base["plan_sha256"] == plain["plan_sha256"]
    assert all("visual_targets" not in b for b in base["beats"])


def test_unreadable_or_uncontracted_block_is_ignored(tmp_path):
    for i, dnt in enumerate((dnt_with("{bad"), dnt_with({"axes": []}))):
        plan = plan_with_dnt(tmp_path / str(i), dnt)
        assert "visual_progression" not in plan


def test_visual_progression_changes_the_plan_hash(tmp_path):
    a = plan_with_dnt(tmp_path / "a", None)
    b = plan_with_dnt(tmp_path / "b", dnt_with(VISUAL))
    assert a["plan_sha256"] != b["plan_sha256"]
