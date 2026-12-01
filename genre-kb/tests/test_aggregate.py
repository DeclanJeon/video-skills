import json
import numpy as np
import pytest
import aggregate as ag


def write_video(tmp, vid, p_low, rng, n=30, p_cu=0.3):
    lines = []
    for i in range(1, n + 1):
        light = "L" if rng.random() < p_low else "H"
        size = "C" if rng.random() < p_cu else "W"
        lines.append(f"{i:02d} {size} e {light} n 1 n 0")
    f = tmp / f"{vid}.txt"; f.write_text("\n".join(lines)); return str(f)


def make_manifest(tmp, rng, n_per=10, p_a=0.6, p_b=0.2):
    vids = []
    for g, p in (("A", p_a), ("B", p_b)):
        for i in range(n_per):
            vids.append({"vid": f"{g}{i}", "genre": g, "group": "ai" if i % 2 == 0 else "human",
                         "files": [write_video(tmp, f"{g}{i}", float(np.clip(p + rng.normal(0, 0.08), 0, 1)), rng)]})
    return {"videos": vids}


def test_detects_planted_effect(tmp_path):
    rng = np.random.default_rng(1)
    rep = ag.compare(make_manifest(tmp_path, rng), "A", "B", n_perm=500, n_boot=200)
    assert "저조도" in rep["candidates"]
    assert "하이키" in rep["candidates"]            # 저조도의 거울상
    top = rep["table"][0]
    assert top["p_fwer"] < 0.05 and top["delta"] > 0.8


def test_null_has_few_false_positives(tmp_path):
    fp = 0
    for seed in range(12):
        rng = np.random.default_rng(100 + seed)
        sub = tmp_path / f"s{seed}"; sub.mkdir()
        rep = ag.compare(make_manifest(sub, rng, p_a=0.4, p_b=0.4), "A", "B", n_perm=300, n_boot=50, seed=seed)
        fp += bool(rep["candidates"])
    assert fp <= 2, f"가족오류 보정 후에도 거짓 양성이 {fp}/12 회"


def test_refuses_small_sample(tmp_path):
    rng = np.random.default_rng(3)
    with pytest.raises(ValueError, match="영상 수 부족"):
        ag.compare(make_manifest(tmp_path, rng, n_per=4), "A", "B")


def test_reliability_gate_rejects_unreliable_fields():
    rel = {"fields": {"size": {"kappa": 0.88}, "light": {"kappa": 0.55}, "temp": {"kappa": None},
                      "faces": {"kappa": 0.93}, "expr": {"kappa": 0.94}, "text": {"kappa": 0.96}}}
    ok, rejected = ag.usable_features(rel)
    assert "저조도" not in ok and rejected["저조도"] == ["light"]
    assert "차가운 톤" not in ok and "와이드" in ok


def test_default_reliability_excludes_motion_and_angle():
    ok, rejected = ag.usable_features()
    # 판독 스키마 v3에는 카메라 움직임 특징 자체가 없고, 기본 신뢰도 파일은 motion/angle을 불허한다
    rel = json.loads(ag.RELIABILITY.read_text(encoding="utf-8"))["fields"]
    assert (rel["motion"]["kappa"] or 0) < ag.KAPPA_MIN and rel["angle"]["kappa"] is None
    assert not rejected and len(ok) == len(ag.FEATURES)


def test_flagged_shots_are_excluded(tmp_path):
    f = tmp_path / "v.txt"
    f.write_text("01 C e L w 1 n 0\n02 C e L w 1 n 0 F\n03 W e H n 1 n 0 O\n04 W e H n 1 n 0")
    vids, X = ag.video_matrix({"videos": [{"vid": "v", "genre": "A", "group": "ai", "files": [str(f)]}]},
                              {"저조도": ag.FEATURES["저조도"][1]})
    assert vids[0]["n_shots"] == 2 and X[0, 0] == 0.5


def test_relative_paths_resolve_against_manifest_dir(tmp_path):
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "v.txt").write_text("01 C e L w 1 n 0\n02 W e H n 1 n 0")
    man = {"videos": [{"vid": "v", "genre": "A", "group": "ai", "files": ["d/v.txt"]}]}
    vids, X = ag.video_matrix(man, {"저조도": ag.FEATURES["저조도"][1]}, base=tmp_path)
    assert X[0, 0] == 0.5


def test_one_vs_rest(tmp_path):
    rng = np.random.default_rng(5)
    man = make_manifest(tmp_path, rng)
    for i in range(10):                       # 제3 장르 C: B와 같은 분포 → A만 구별되어야 한다
        man["videos"].append({"vid": f"C{i}", "genre": "C", "group": "ai", "files": [write_video(tmp_path, f"C{i}", 0.2, rng)]})
    rep = ag.compare(man, "A", "*", n_perm=500, n_boot=100)
    assert rep["n_videos"]["*"] == 20 and "저조도" in rep["candidates"]
