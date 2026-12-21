"""Helper resolusi root proyek Milestone 2 untuk notebook di folder notebooks/."""
from __future__ import annotations

import sys
from pathlib import Path


def resolve_project_root() -> Path:
    here = Path.cwd().resolve()
    for candidate in (here, *here.parents):
        if (candidate / "pyproject.toml").exists() and (candidate / "src").exists():
            src_str = str(candidate / "src")
            if src_str not in sys.path:
                sys.path.insert(0, src_str)
            return candidate
    raise RuntimeError(f"Root proyek Milestone 2 tidak ditemukan dari {here}")
