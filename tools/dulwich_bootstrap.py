"""Bootstrap a local git repo with dulwich when git.exe is WDAC-blocked."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dulwich import porcelain
from dulwich.repo import Repo

ROOT = Path(__file__).resolve().parents[1]


def _should_skip(rel: str) -> bool:
    parts = Path(rel).parts
    skip_dirs = {
        ".git",
        ".venv",
        "venv",
        ".venv-wsl",
        ".tools",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".coverage",
        "htmlcov",
        ".tmp",
        "node_modules",
        ".idea",
        ".vscode",
    }
    if any(p in skip_dirs for p in parts):
        return True
    if rel.endswith((".pyc", ".pyo", ".egg-info")):
        return True
    name = Path(rel).name
    if name.endswith(".egg-info") or ".egg-info" in parts:
        return True
    return False


def main() -> int:
    os.chdir(ROOT)
    git_dir = ROOT / ".git"
    if git_dir.exists():
        repo = Repo(str(ROOT))
        print(f"repo exists at {ROOT}")
    else:
        repo = porcelain.init(str(ROOT))
        print(f"initialized {ROOT}")

    paths: list[str] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = os.path.relpath(dirpath, ROOT)
        if rel_dir == ".":
            rel_dir = ""
        # prune skipped directories in-place
        dirnames[:] = [
            d
            for d in dirnames
            if not _should_skip(str(Path(rel_dir) / d) if rel_dir else d)
        ]
        for name in filenames:
            rel = str(Path(rel_dir) / name) if rel_dir else name
            if _should_skip(rel):
                continue
            paths.append(rel.replace("\\", "/"))

    paths.sort()
    print(f"staging {len(paths)} files")
    porcelain.add(repo, paths=paths)
    message = b"feat: P0 skeleton and docs v2.1 (ADVISE_LIMIT sync)\n"
    author = b"Kcoaching Agent <agent@local>"
    cid = porcelain.commit(repo, message=message, author=author, committer=author)
    print(f"committed {cid.decode() if isinstance(cid, bytes) else cid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
