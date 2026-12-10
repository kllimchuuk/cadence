import ast
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
CODE = ("src", "tests", "migrations")
COMPOUND = (
    ast.With,
    ast.AsyncWith,
    ast.For,
    ast.AsyncFor,
    ast.If,
    ast.While,
    ast.Try,
    ast.Match,
)
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def python_files() -> list[Path]:
    return sorted(
        path
        for directory in CODE
        for path in (BACKEND / directory).rglob("*.py")
        if ".venv" not in path.parts and "__pycache__" not in path.parts
    )


def is_stub(statement: ast.stmt) -> bool:
    if isinstance(statement, ast.Pass):
        return True
    return (
        isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Constant)
        and statement.value.value is Ellipsis
    )


@pytest.mark.parametrize(
    "path", python_files(), ids=lambda p: str(p.relative_to(BACKEND))
)
def test_a_try_block_holds_one_simple_statement(path: Path) -> None:
    found = [
        f"line {node.lineno}"
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, (ast.Try, ast.TryStar))
        and (len(node.body) != 1 or isinstance(node.body[0], COMPOUND))
    ]

    assert found == []


@pytest.mark.parametrize(
    "path", python_files(), ids=lambda p: str(p.relative_to(BACKEND))
)
def test_no_function_body_is_a_bare_stub(path: Path) -> None:
    found = [
        f"line {node.lineno}: {node.name}"
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, FUNCTIONS) and len(node.body) == 1 and is_stub(node.body[0])
    ]

    assert found == []
