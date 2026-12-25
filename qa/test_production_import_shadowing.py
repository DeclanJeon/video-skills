"""DES-94 hardening: the production CLI shim must not shadow the production package."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def test_production_package_import_survives_scripts_dir_on_pythonpath():
    scripts = ROOT / "video-production-skills" / "scripts"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(scripts) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, "-c", "import production; import production.cli; print(production.__file__)"],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    module_path = Path(result.stdout.strip())
    assert module_path.name == "__init__.py"
    assert module_path.parent == ROOT / "video-production-skills" / "production"
