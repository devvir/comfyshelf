"""The module's walls: the domain imports only itself and the standard library, and nothing in the module imports
from the application around it."""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "reel"
STDLIB = set(sys.stdlib_module_names)


def imports(path: Path):
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            yield node.module


def test_the_domain_uses_only_itself_and_the_standard_library():
    for path in (ROOT / "domain").rglob("*.py"):
        for name in imports(path):
            top = name.split(".")[0]
            assert top in STDLIB or name.startswith("reel.domain"), f"{path.relative_to(ROOT)} imports {name}"


def test_nothing_in_the_module_imports_the_host():
    for path in ROOT.rglob("*.py"):
        for name in imports(path):
            assert name.split(".")[0] not in {"app", "tools", "engine", "tests"}, f"{path.relative_to(ROOT)} imports {name}"
