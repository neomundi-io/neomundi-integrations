"""Tripwires for silent defaults in production readers. Semantic review is still required."""

import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = {"src", "dify_neomundi", "provider", "tools", "langflow_neomundi", "langflow_components"}


def _default(node):
    return isinstance(node, ast.Constant) and node.value == 0


def _python(source):
    tree = ast.parse(source)
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            if (
                isinstance(n.func, ast.Name)
                and n.func.id == "getattr"
                and len(n.args) == 3
                and _default(n.args[2])
            ):
                yield n.lineno
            if (
                isinstance(n.func, ast.Attribute)
                and n.func.attr == "get"
                and len(n.args) == 2
                and _default(n.args[1])
            ):
                # Local frequency counters start at zero. They are not input observations.
                if not (
                    isinstance(n.func.value, ast.Name) and n.func.value.id in {"counts", "refusals"}
                ):
                    yield n.lineno
        if isinstance(n, ast.BoolOp) and isinstance(n.op, ast.Or) and _default(n.values[-1]):
            yield n.lineno
        if (
            isinstance(n, ast.IfExp)
            and _default(n.orelse)
            and isinstance(n.test, ast.Compare)
            and any(isinstance(op, ast.IsNot) for op in n.test.ops)
            and any(isinstance(v, ast.Constant) and v.value is None for v in n.test.comparators)
        ):
            yield n.lineno


def _typescript(source):
    for line, text in enumerate(source.splitlines(), 1):
        if not text.lstrip().startswith(("//", "*")) and re.search(
            r"(?:\?\?|\|\|)\s*(?:false|0(?:\.0+)?)\b", text
        ):
            yield line


def test_all_registered_connectors_preserve_missing_inputs():
    registry = json.loads((ROOT / "registry.json").read_text(encoding="utf-8"))
    issues = []
    for item in registry["integrations"]:
        directory = ROOT / item["directory"]
        files = [
            p
            for name in FOLDERS
            for p in (directory / name).rglob("*")
            if p.suffix in {".ts", ".py"}
        ]
        if (directory / "main.py").exists():
            files.append(directory / "main.py")
        assert files, f"Add source coverage for {item['slug']}"
        for path in sorted(files):
            scan = _python if path.suffix == ".py" else _typescript
            for line in scan(path.read_text(encoding="utf-8-sig")):
                issues.append(f"{path.relative_to(ROOT)}:{line}")
    assert not issues, (
        "Check missing data handling. Preserve unknown or document a local default.\n"
        + "\n".join(issues)
    )


def test_examples_of_silent_defaults():
    assert list(_python("hit = getattr(obj, 'hit', False)")) == [1]
    assert list(_python("n = data.get('tokens', 0)")) == [1]
    assert list(_python("score = float(x) if x is not None else 0.0")) == [1]
    assert list(_python("score = data.get('score')")) == []
    assert list(_typescript("const a = data.hit ?? false;")) == [1]
    assert list(_typescript("const a = data.hit ?? null;")) == []
