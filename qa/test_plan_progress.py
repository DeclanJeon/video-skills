"""The progress number must come from the plans' checkboxes and never count blocked tasks as done."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import plan_progress as pp  # noqa: E402


def test_parse_counts_done_open_and_blocked(tmp_path):
    p = tmp_path / "plan.md"
    p.write_text("## D1 — a\n- [x] D1-1 done\n- [ ] D1-2 open\n- [ ] D1-3 ⚠ needs approval\n\n## E2 — b\n- [x] E2-1 x\n", encoding="utf-8")
    ph = pp.parse(("plan.md",), tmp_path)
    assert ph["D1"] == {"tasks": 3, "done": 1, "blocked": 1, "open": ["D1-2", "D1-3"]}
    s = pp.summary(ph)
    assert (s["tasks"], s["done"], s["blocked"], s["percent"]) == (4, 2, 1, 50.0)
    assert s["percent_of_unblocked"] == 66.7


def test_real_plans_parse_without_orphan_tasks():
    ph = pp.parse()
    assert sum(v["tasks"] for v in ph.values()) >= 140 and "E12" in ph and "ACC" in ph
