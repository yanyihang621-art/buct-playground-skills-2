"""Create a private staging directory on POSIX, inheriting workspace permissions on Windows."""

import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4


@contextmanager
def staging_dir(parent):
    parent_dir = Path(parent).resolve()
    parent_dir.mkdir(parents=True, exist_ok=True)
    stage_path = parent_dir / f".ppt-stage-{uuid4().hex}"
    stage_path.mkdir(mode=0o777 if os.name == "nt" else 0o700)
    try:
        yield stage_path
    finally:
        if stage_path.exists() and stage_path.resolve() == stage_path and stage_path.parent == parent_dir:
            shutil.rmtree(stage_path)
