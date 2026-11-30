import json
import build_manifest as bm

BODY = "01 C e L w 1 n 0\n02 W e H n 2 x c\n"


def job(tmp, vid, w, text, need_meta=False):
    r = tmp / f"{vid}_w{w}.txt"
    if text is not None:
        r.write_text(text)
    return {"job_id": f"{vid}_w{w}", "vid": vid, "w": w, "n_shots": 2, "need_meta": need_meta, "genre": "horror", "result": str(r)}


def test_manifest_uses_meta_and_excludes(tmp_path):
    jobs = [
        job(tmp_path, "ok", 0, "#META ai yes\n" + BODY, True), job(tmp_path, "ok", 1, BODY),
        job(tmp_path, "mis", 0, "#META human yes 실사 촬영\n" + BODY, True), job(tmp_path, "mis", 1, BODY),
        job(tmp_path, "nofit", 0, "#META ai no 이탈리아 해변\n" + BODY, True),
        job(tmp_path, "uns", 0, "#META unsure yes\n" + BODY, True),
        job(tmp_path, "part", 0, "#META ai partial 앞 구간만\n" + BODY, True), job(tmp_path, "part", 1, BODY),
        job(tmp_path, "miss", 0, None, True),
        job(tmp_path, "bad", 0, BODY, True),                               # META 누락
    ]
    prior = {"mis": {"genre": "horror", "group": "ai", "stratum": "ai_top"}, "ok": {"genre": "horror", "group": "ai"}}
    m = bm.build(jobs, prior)
    got = {v["vid"]: v for v in m["videos"]}
    assert set(got) == {"ok", "mis", "part"}
    assert got["mis"]["group"] == "human"                                  # 사전 분류(ai)를 META가 뒤집음
    assert m["reclassified"] == [{"vid": "mis", "prior": "ai", "sheet": "human", "note": "실사 촬영"}]
    assert got["part"]["partial"] and not got["ok"]["partial"]
    reasons = {e["vid"]: e["reason"] for e in m["excluded"]}
    assert "장르 부적합" in reasons["nofit"] and reasons["uns"] == "origin=unsure"
    assert "결과 없음" in reasons["miss"] and "META" in reasons["bad"]
