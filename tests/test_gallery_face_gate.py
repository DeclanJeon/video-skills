"""gallery_check + face_gate v2 테스트 — warning 모드 기본, canon SHA는 항상 error."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import face_gate as fg  # noqa: E402
import gallery_check as gc  # noqa: E402

GALLERY_SCRIPT = ROOT / "scripts" / "gallery_check.py"
FACE_SCRIPT = ROOT / "scripts" / "face_gate.py"


def write_gallery(tmp: Path, chr_id: str = "CHR-01", recurring: bool = True,
                  canon_bytes: bytes = b"canon-image") -> Path:
    d = tmp / "02_assets" / "characters" / chr_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "canon.png").write_bytes(canon_bytes)
    anchors = []
    for state, emotion in (("calm", "EMO-21"), ("panic_fear", "EMO-05"), ("tearful_cry", "EMO-09"), ("fierce_resolve", "EMO-04")):
        anchor = d / f"anchor-{state}.png"
        anchor.write_bytes(f"anchor-{state}".encode())
        anchors.append({"path": anchor.name, "emotion_state": state, "emotion_id": emotion,
                        "sha256": gc.sha256_of(anchor), "approved_by": "user"})
    gallery = {
        "schema": "gallery@v1", "chr": chr_id, "recurring": recurring,
        "canon": {"path": "canon.png", "sha256": gc.sha256_of(d / "canon.png"),
                  "approved_at": "2026-12-17T10:00:00+09:00",
                  "approved_by": "user"},
        "golden_anchors": anchors, "rejected": [],
        "threshold_profile": {"pass": 0.363, "review": 0.30},
    }
    path = d / "gallery.json"
    path.write_text(json.dumps(gallery), encoding="utf-8")
    return path


def run(script: Path, *args: str) -> tuple[int, dict]:
    proc = subprocess.run([sys.executable, str(script), *args],
                          capture_output=True, text=True)
    return proc.returncode, json.loads(proc.stdout)


# ---------- gallery_check ----------

def test_gallery_ok(tmp_path):
    write_gallery(tmp_path)
    code, report = run(GALLERY_SCRIPT, "check", "--project", str(tmp_path), "--json")
    assert code == 0 and report["errors"] == [] and report["warnings"] == []


def test_canon_sha_mismatch_always_error(tmp_path):
    gp = write_gallery(tmp_path)
    (gp.parent / "canon.png").write_bytes(b"regenerated-different-face")
    # warning 모드에서도 canon 무결성은 차단한다
    code, report = run(GALLERY_SCRIPT, "check", "--project", str(tmp_path), "--json")
    assert code == 1
    assert any("SHA-256 mismatch" in e for e in report["errors"])


def test_missing_gallery_warning_then_strict(tmp_path):
    code, report = run(GALLERY_SCRIPT, "check", "--project", str(tmp_path), "--json")
    assert code == 0 and report["warnings"] and report["would_block"]
    code, _ = run(GALLERY_SCRIPT, "check", "--project", str(tmp_path),
                  "--json", "--strict")
    assert code == 1


def test_rejected_reentry_in_refplan_is_error(tmp_path):
    gp = write_gallery(tmp_path)
    rejected = tmp_path / "rejected.png"
    rejected.write_bytes(b"bad-face")
    gallery = json.loads(gp.read_text())
    gallery["rejected"] = [{"path": "rejected.png",
                             "sha256": gc.sha256_of(rejected), "drf": "DRF-07"}]
    gp.write_text(json.dumps(gallery))
    refplan = tmp_path / "VPR-01.refplan.json"
    refplan.write_text(json.dumps({"references": [
        {"asset": "rejected.png", "slot_index": 1}]}))
    code, report = run(GALLERY_SCRIPT, "check", "--project", str(tmp_path),
                       "--refplan", str(refplan), "--json")
    assert code == 1
    assert any("rejected anchor re-entered" in e for e in report["errors"])


def test_init_records_sha(tmp_path):
    canon = tmp_path / "canon.png"
    canon.write_bytes(b"face")
    out = tmp_path / "gallery.json"
    proc = subprocess.run([sys.executable, str(GALLERY_SCRIPT), "init",
                           "--chr", "CHR-01", "--canon", str(canon),
                           "--out", str(out), "--recurring"],
                          capture_output=True, text=True)
    assert proc.returncode == 0
    gallery = json.loads(out.read_text())
    assert gallery["canon"]["sha256"] == gc.sha256_of(canon)
    assert gallery["recurring"] is True


def test_recurring_emotion_anchor_coverage_warning_then_strict(tmp_path):
    gp = write_gallery(tmp_path)
    gallery = json.loads(gp.read_text())
    gallery["golden_anchors"] = []
    gp.write_text(json.dumps(gallery))
    code, report = run(GALLERY_SCRIPT, "check", "--project", str(tmp_path), "--json")
    assert code == 0 and any("emotion anchor coverage" in w for w in report["warnings"])
    code, _ = run(GALLERY_SCRIPT, "check", "--project", str(tmp_path), "--json", "--strict")
    assert code == 1


# ---------- 앵커 전달 영수증 ----------

def test_receipt_failed_recurring_without_override_blocks(tmp_path):
    gp = write_gallery(tmp_path)
    log = tmp_path / "gen.jsonl"
    log.write_text(json.dumps({"cut_id": "CUT-03", "expect": ["CHR-01"],
                                "anchor_failed": {"chr": "CHR-01",
                                                  "reason": "upload disconnected"}}))
    code, report = run(GALLERY_SCRIPT, "receipts", "--log", str(log),
                       "--gallery", str(gp), "--json")
    assert code == 1 and report["errors"]


def test_receipt_failed_with_override_passes(tmp_path):
    gp = write_gallery(tmp_path)
    log = tmp_path / "gen.jsonl"
    log.write_text(json.dumps({"cut_id": "CUT-03", "expect": ["CHR-01"],
                                "anchor_failed": {
                                    "chr": "CHR-01", "reason": "upload failed",
                                    "override": {"approved_by": "user",
                                                 "approval_text": "앵커 없이 진행해"}}}))
    code, report = run(GALLERY_SCRIPT, "receipts", "--log", str(log),
                       "--gallery", str(gp), "--json")
    assert code == 0 and report["errors"] == []


def test_receipt_delivered_ok():
    result = gc.validate_receipts(
        [{"anchor_delivered": {"chr": "CHR-01", "sha256": "ab", "slot": 1}}],
        {"CHR-01"})
    assert result == {"errors": [], "warnings": []}


# ---------- face_gate 판정 로직 ----------

def test_three_bands():
    assert fg.band_of(0.40) == "pass"
    assert fg.band_of(0.363) == "pass"
    assert fg.band_of(0.33) == "review"
    assert fg.band_of(0.30) == "review"
    assert fg.band_of(0.29) == "fail"


def test_assignment_prevents_multi_actor_bleed():
    # CHR-01은 얼굴0과만 맞고 CHR-02는 어느 얼굴과도 안 맞는다.
    # 구 로직(최고 유사도)이면 둘 다 얼굴0으로 통과했지만 1:1 배정은 막는다.
    matrix = [[0.55, 0.10], [0.50, 0.08]]
    assigned = dict((i, (j, s)) for i, j, s in fg.assign_faces(matrix))
    assert assigned[0][0] == 0
    assert assigned[1][0] == 1
    assert fg.band_of(assigned[1][1]) == "fail"


def test_face_visible_verdicts():
    assert fg.verdict_for("fail", "absent", 0) == "absent_expected"
    assert fg.verdict_for("fail", "optional", 0) == "unmeasured"
    assert fg.verdict_for("fail", "required", 0) == "fail"
    assert fg.verdict_for("review", "required", 1) == "review"


def test_sample_timestamps_include_ends_and_cuts():
    stamps = fg.sample_timestamps(10.0, 5, scene_cuts=[3.0])
    assert stamps[0] == 0.0 and 5.0 in stamps and 3.1 in stamps
    assert stamps == sorted(stamps)


def test_drift_slope_negative():
    assert fg.drift_slope([(0.0, 0.5), (5.0, 0.4), (10.0, 0.3)]) < 0
    assert fg.drift_slope([(0.0, 0.5)]) == 0.0


def test_non_live_style_detection():
    assert fg.is_non_live_style("서양 그림책풍 일러스트")
    assert fg.is_non_live_style("anime style")
    assert not fg.is_non_live_style("실사 시네마틱")


def test_gallery_mode_non_live_unmeasured(tmp_path):
    gp = write_gallery(tmp_path)
    target = tmp_path / "cut.png"
    target.write_bytes(b"not-a-real-image")
    code, report = run(FACE_SCRIPT, "--gallery", f"CHR-01={gp}",
                       "--expect", "CHR-01", "--style", "애니메이션",
                       "--json", str(target))
    assert code == 0
    assert report["results"][0]["verdict"] == "unmeasured"


def test_gallery_mode_canon_tamper_blocks_even_warning(tmp_path):
    gp = write_gallery(tmp_path)
    (gp.parent / "canon.png").write_bytes(b"tampered")
    target = tmp_path / "cut.png"
    target.write_bytes(b"x")
    code, report = run(FACE_SCRIPT, "--gallery", f"CHR-01={gp}",
                       "--expect", "CHR-01", "--json", str(target))
    assert code == 1 and report["integrity_errors"]
