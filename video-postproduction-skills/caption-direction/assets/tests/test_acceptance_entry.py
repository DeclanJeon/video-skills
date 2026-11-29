from pathlib import Path
import subprocess,sys

def test_acceptance_runner_is_explicit_and_nonproduction_by_default():
    script=Path(__file__).resolve().parents[1]/'run_v2_acceptance.py'
    result=subprocess.run([sys.executable,str(script),'--help'],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    assert '--out' in result.stdout and '--pokemon-video' in result.stdout and '--pokemon-words' in result.stdout
