import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from is_imagen_limit_error import is_limit


def test_confirmed_limit():
    assert is_limit(1, "Error: HTTP 429 usage_limit_reached: You've hit your usage limit")
    assert is_limit(1, "Error: insufficient_quota")


def test_not_limit():
    assert not is_limit(124, "usage limit")          # timeout
    assert not is_limit(1, "Error: stream error: closed")
    assert not is_limit(1, "Error: HTTP 503 unavailable")
    assert not is_limit(1, "Error: policy violation")
    assert not is_limit(2, "usage_limit_reached")
