"""direction_brief.py 검증기 테스트 — warning 모드 기본, --strict에서만 차단."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import direction_brief as db  # noqa: E402

SCRIPT = ROOT / "scripts" / "direction_brief.py"


def run_check(project: Path, *extra: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "check", "--project", str(project),
         "--json", *extra],
        capture_output=True, text=True,
    )
    return proc.returncode, json.loads(proc.stdout)


def write_brief(project: Path, brief: dict) -> Path:
    path = project / "00_brief" / "direction-brief.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
    return path


def confirmed_brief() -> dict:
    brief = db.skeleton(request="짜장면 시트콤 릴스 만들어줘", route="R-LIVE",
                        project_id="seoyun-jajang-sitcom")
    for axis_id in ("purpose", "subject_message", "constraints_endpoint"):
        brief["axes"][axis_id].update(value="확정값", source="explicit", confidence=1.0)
    brief["axes"]["sound_subtitle"].update(value="자막 보통 80px", source="assumed")
    brief["approval"] = {"approved_by": "user", "approved_at": db.now_iso(),
                         "approval_text": "응 그렇게 해", "summary_shown": "7줄 요약표"}
    brief["open_axes"] = db.open_axes_of(brief)
    return brief


def test_missing_brief_is_legacy_warning_not_block(tmp_path: Path):
    code, out = run_check(tmp_path)
    assert code == 0 and out["ok"] is True and out["legacy"] is True
    assert out["warnings"] and not out["blocking"]


def test_missing_brief_blocks_only_in_strict(tmp_path: Path):
    code, out = run_check(tmp_path, "--strict")
    assert code == 1 and out["ok"] is False and out["blocking"]


def test_blocking_axes_assumed_warn_by_default_block_in_strict(tmp_path: Path):
    brief = confirmed_brief()
    brief["axes"]["purpose"].update(value="platform=none", source="assumed")
    brief["open_axes"] = db.open_axes_of(brief)
    write_brief(tmp_path, brief)

    code, out = run_check(tmp_path)
    assert code == 0 and out["ok"] is True
    assert any("purpose" in w for w in out["warnings"])
    assert any("purpose" in b for b in out["would_block"])

    code, out = run_check(tmp_path, "--strict")
    assert code == 1 and out["ok"] is False
    assert any("purpose" in b for b in out["blocking"])


def test_delegated_and_choice_pass_blocking_axes(tmp_path: Path):
    brief = confirmed_brief()
    brief["axes"]["purpose"].update(value="추천대로", source="delegated")
    brief["axes"]["subject_message"].update(value="카드 1번", source="choice")
    brief["open_axes"] = db.open_axes_of(brief)
    write_brief(tmp_path, brief)
    code, out = run_check(tmp_path, "--strict")
    assert code == 0 and out["ok"] is True
    # assumed인 warning 축은 통과하되 경고로 남는다
    assert any("sound_subtitle" in w for w in out["warnings"])


def test_missing_approval_blocks_in_strict_only(tmp_path: Path):
    brief = confirmed_brief()
    brief["approval"] = None
    write_brief(tmp_path, brief)
    assert run_check(tmp_path)[0] == 0
    code, out = run_check(tmp_path, "--strict")
    assert code == 1 and any("approval" in b for b in out["blocking"])


def test_schema_and_enum_errors_reported(tmp_path: Path):
    brief = confirmed_brief()
    brief["schema"] = "direction-brief@v99"
    brief["axes"]["purpose"]["source"] = "guessed"
    write_brief(tmp_path, brief)
    code, out = run_check(tmp_path, "--strict")
    assert code == 1
    assert any("schema" in b for b in out["blocking"])
    assert any("source 값 오류" in b for b in out["blocking"])


def test_broken_json_reports_position(tmp_path: Path):
    path = tmp_path / "00_brief" / "direction-brief.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"schema": ', encoding="utf-8")
    code, out = run_check(tmp_path)
    assert code == 0 and any("파싱 오류" in w for w in out["warnings"])
    assert run_check(tmp_path, "--strict")[0] == 1


def test_blocking_axes_override(tmp_path: Path):
    brief = confirmed_brief()
    brief["axes"]["format_style"].update(value="실사 기본", source="assumed")
    brief["open_axes"] = db.open_axes_of(brief)
    write_brief(tmp_path, brief)
    # 기본 차단 3축에서는 format_style assumed가 경고일 뿐
    assert run_check(tmp_path, "--strict")[0] == 0
    # 톤(format_style)을 차단으로 올리면 걸린다
    code, out = run_check(
        tmp_path, "--strict",
        "--blocking-axes", "purpose,subject_message,constraints_endpoint,format_style")
    assert code == 1 and any("format_style" in b for b in out["blocking"])


def test_init_copies_explicit_only_as_confirmed(tmp_path: Path):
    profile = {
        "route": "R-LIVE",
        "axes": {
            "platform": {"values": ["ig_reels"], "source": "explicit",
                         "confidence": 1.0, "evidence": ["릴스"]},
            "medium_family": {"values": ["live_action"], "source": "default",
                              "confidence": 0.6, "evidence": ["매체 표기 없음"]},
            "duration_s": {"value": 30.0, "source": "explicit",
                           "confidence": 1.0, "evidence": ["길이 표현"]},
        },
    }
    profile_path = tmp_path / "genre.json"
    profile_path.write_text(json.dumps(profile), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "init", "--project", str(tmp_path),
         "--request", "릴스 30초 만들어줘", "--genre-profile", str(profile_path)],
        capture_output=True, text=True, check=True)
    assert json.loads(proc.stdout)["ok"] is True
    brief = json.loads((tmp_path / "00_brief" / "direction-brief.json")
                       .read_text(encoding="utf-8"))
    assert brief["axes"]["purpose"]["source"] == "explicit"
    assert brief["axes"]["format_style"]["source"] == "assumed"  # 기본값은 확정 아님
    assert brief["axes"]["length_rhythm"]["source"] == "explicit"
    assert brief["approval"] is None
    assert (tmp_path / "00_brief" / "direction-brief.md").is_file()
    # 재실행은 덮어쓰지 않는다
    again = subprocess.run(
        [sys.executable, str(SCRIPT), "init", "--project", str(tmp_path),
         "--request", "x"], capture_output=True, text=True)
    assert again.returncode == 1


def test_template_and_diff(tmp_path: Path):
    out = tmp_path / "tpl.json"
    subprocess.run([sys.executable, str(SCRIPT), "template", "--out", str(out)],
                   check=True, capture_output=True, text=True)
    brief = json.loads(out.read_text(encoding="utf-8"))
    assert brief["schema"] == db.SCHEMA
    assert "_comment" in brief["axes"]["purpose"]

    old = confirmed_brief()
    new = confirmed_brief()
    new["axes"]["format_style"].update(value="그림책풍 수채", source="explicit")
    old_path = write_brief(tmp_path / "old", old)
    new_path = write_brief(tmp_path / "new", new)
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "diff", "--old", str(old_path),
         "--new", str(new_path), "--json"],
        capture_output=True, text=True, check=True)
    diff = json.loads(proc.stdout)
    assert diff["changed_axes"] == ["format_style"]
    assert diff["impact_stages"] == ["P2", "P3"]


def test_suggest_cards_requires_confirmation():
    suggest = ROOT / "video-preproduction-skills" / "scripts" / "suggest_cards.py"
    proc = subprocess.run([sys.executable, str(suggest), "영상 만들어줘", "--json"],
                          capture_output=True, text=True, check=True)
    out = json.loads(proc.stdout)
    assert out["mode"] == "suggest"
    assert out["requires_confirmation"] is True  # fallback은 제안이지 확정이 아님


def test_stage_bridge_s0_includes_direction_brief_check():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "stage_bridge.py"),
         "--stage", "S0", "--json"],
        capture_output=True, text=True, check=True)
    data = json.loads(proc.stdout)
    assert any("direction_brief.py check" in c for c in data["mandatory_commands"])
    assert any("direction-brief.json" in g for g in data["exit_gates"])
    assert any("fallback" in f for f in data["forbidden_shortcuts"])
