import subprocess
import sys
from pathlib import Path
import pytest
from narration_pipeline import trim, parse, meta, plan_gaps, cast_cmd, assemble, qa, silences, GAP

SCRIPT = """lang: ko
voice: tc_x
아버지는 새벽에 나서셨습니다.
/ 도시락은 전날 밤에 싸 두셨습니다.
// 나는 그게 당연한 줄 알았습니다.
**사랑은 말해지는 것이 아니라, 불을 켜지 않는 것입니다.**
/// 그날 나는 한참 바라보았습니다.
"""


def test_parse_levels_and_highlight():
    u = parse(SCRIPT)
    assert [x['level'] for x in u] == [0, 1, 2, 0, 3]
    assert [x['highlight'] for x in u] == [False, False, False, True, False]
    assert meta(SCRIPT) == {'lang': 'ko', 'voice': 'tc_x'}


def test_gap_plan_follows_p2_and_never_exceeds_cap():
    u = parse(SCRIPT)
    g = plan_gaps(u, 'ko')
    assert g == [0.12, 0.40, 0.40, 0.70]
    assert max(g) <= GAP['ko']['cap']
    assert plan_gaps(parse('A one.\n**B two.**\nC three.'), 'en') == [0.70, 0.40]


def test_cast_cmd_has_context_and_silence_flags():
    u = parse(SCRIPT)
    c = cast_cmd(u, 1, 'tc_x', 'o.wav')
    assert '--remove-silence-ms' in c and c[c.index('--remove-silence-ms') + 1] == '0'
    assert c[c.index('--prev-text') + 1] == u[0]['text'] and c[c.index('--next-text') + 1] == u[2]['text']
    assert '--prev-text' not in cast_cmd(u, 0, 'tc_x', 'o.wav')


def _tone(path, sec):
    subprocess.check_call(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', f'sine=frequency=220:duration={sec}',
                           '-ac', '1', '-ar', '44100', str(path)])


def test_assemble_and_qa_realize_planned_gaps(tmp_path):
    files = []
    for i, d in enumerate((1.0, 1.2, 0.9)):
        f = tmp_path / f's{i}.wav'; _tone(f, d); files.append(str(f))
    gaps = [0.25, 0.70]
    out = str(tmp_path / 'a.wav'); assemble(files, gaps, out)
    assert qa(files, gaps, out) == []
    runs = [round(l, 2) for _, l in silences(out)]
    assert any(abs(r - 0.70) <= 0.03 for r in runs)


def test_qa_flags_wrong_gap(tmp_path):
    files = []
    for i in range(2):
        f = tmp_path / f's{i}.wav'; _tone(f, 1.0); files.append(str(f))
    out = str(tmp_path / 'a.wav'); assemble(files, [0.25], out)
    assert qa(files, [0.60], out)


def test_render_requires_explicit_spend_approval(tmp_path):
    s = tmp_path / 's.txt'; s.write_text(SCRIPT)
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / 'scripts' / 'narration_pipeline.py'), 'render', str(s)], capture_output=True, text=True)
    assert r.returncode != 0 and 'approve-spend' in (r.stdout + r.stderr)


def test_trim_removes_edge_silence_so_gaps_are_exact(tmp_path):
    f = tmp_path / 'p.wav'
    subprocess.check_call(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                           'anullsrc=r=44100:cl=mono:d=0.08', '-f', 'lavfi', '-i', 'sine=frequency=220:duration=1.0',
                           '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=mono:d=0.08',
                           '-filter_complex', '[0][1][2]concat=n=3:v=0:a=1', '-ac', '1', '-ar', '44100', str(f)])
    assert qa([str(f)], [], str(f)) != []
    trim(str(f))
    assert qa([str(f)], [], str(f)) == []
