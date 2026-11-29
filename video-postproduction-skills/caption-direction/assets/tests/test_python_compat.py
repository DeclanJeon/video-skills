"""Syntax/import surface promised for Python3.10; not a3.10 runtime test."""
import ast
from pathlib import Path
def test_package_has_python310_syntax_and_no_typing_self_import():
    package=Path(__file__).resolve().parents[1]/'caption_design'
    for path in package.rglob('*.py'):
        tree=ast.parse(path.read_text(),feature_version=(3,10))
        assert not any(isinstance(node,ast.ImportFrom) and node.module=='typing' and any(name.name=='Self' for name in node.names) for node in ast.walk(tree)),str(path)
