import ast
from pathlib import Path

SRC = Path(__file__).parents[1] / "src" / "oracle"
EVAL_SIDE = (
    "oracle.synth",
    "oracle.calibrate",
    "oracle.calibration_grading",
    "oracle.cli",
    "oracle.diagnose",
    "oracle.evaluate",
    "oracle.extraction_quality",
    "oracle.web",
)


def module_name(path: Path) -> str:
    parts = path.relative_to(SRC.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found |= {node.module, *(f"{node.module}.{alias.name}" for alias in node.names)}
        elif isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
    return {name for name in found if name.startswith("oracle")}


def is_eval_side(name: str) -> bool:
    return any(name == side or name.startswith(f"{side}.") for side in EVAL_SIDE)


def test_the_auditor_never_imports_the_generator_or_the_grader():
    """What the auditor runs (rules, extraction, harness, prompts) must not reach answer keys or generator logic."""
    modules = {module_name(path): path for path in SRC.rglob("*.py")}
    leaks = {
        name: sorted(target for target in imports(path) if is_eval_side(target))
        for name, path in modules.items()
        if not is_eval_side(name)
    }
    assert {name: targets for name, targets in leaks.items() if targets} == {}
