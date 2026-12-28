"""Path safety: every file named by config or CLI must stay inside an allowed root."""
from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def private_root() -> Path:
    """Unpublished stories, photos and renders live here: outside the public repository."""
    p = Path(os.environ.get("NP_PRIVATE_DIR", str(Path.home() / "naa-prayanam-private"))).expanduser().resolve()
    if p == REPO or REPO in p.parents:
        raise ValueError("NP_PRIVATE_DIR must be outside the public repository")
    return p


def inside(path, *roots) -> Path:
    p = Path(path).expanduser().resolve()
    if not any(p == Path(r).resolve() or Path(r).resolve() in p.parents for r in roots):
        raise ValueError(f"path outside the allowed folders: {path}")
    return p
