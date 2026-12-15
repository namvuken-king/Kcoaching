"""AST scan for the input-injection denylist (SAFETY §5, S-02)."""

import ast
from collections.abc import Sequence
from pathlib import Path

_SKIP_PARTS = frozenset(
    {
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "site-packages",
        "htmlcov",
        ".git",
    }
)


def load_denylist(path: Path) -> tuple[str, ...]:
    patterns: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.split("#", 1)[0].strip()
        if text:
            patterns.append(text)
    return tuple(patterns)


def scan_python_tree(root: Path, patterns: Sequence[str]) -> tuple[str, ...]:
    """Return ``path: pattern`` hits. ``api/hotkey_listener.py`` is the only exception."""
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if _skipped(path):
            continue
        found.extend(_scan_file(path, patterns))
    return tuple(found)


def _skipped(path: Path) -> bool:
    if set(path.parts) & _SKIP_PARTS:
        return True
    return path.name == "hotkey_listener.py" and "api" in path.parts


def _scan_file(path: Path, patterns: Sequence[str]) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        return [f"{path}: syntax {exc.msg}"]
    hits: list[str] = []
    for token in _tokens(tree):
        for pattern in patterns:
            if _matches(token, pattern):
                hits.append(f"{path}: {pattern}")
    return hits


def _tokens(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                found.add(node.module)
            for alias in node.names:
                found.add(alias.name)
        elif isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
            dotted = _dotted(node)
            if dotted:
                found.add(dotted)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            found.add(node.name)
    return found


def _dotted(node: ast.Attribute) -> str | None:
    parts: list[str] = []
    current: ast.AST = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if not isinstance(current, ast.Name):
        return None
    parts.append(current.id)
    return ".".join(reversed(parts))


def _matches(token: str, pattern: str) -> bool:
    if token == pattern or token.startswith(pattern + "."):
        return True
    return pattern in token.split(".")
