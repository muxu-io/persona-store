"""Filesystem-backed blob store keyed by persona_id/name. A shared volume owned
by the store service (the design's MinIO-or-shared-volume; volume chosen here)."""

from __future__ import annotations

import os
from pathlib import Path


class FilesystemMediaStore:
    def __init__(self, base_dir: Path) -> None:
        self._base = base_dir

    def _path(self, persona_id: str, name: str) -> Path:
        safe = name.replace("/", "_").replace("..", "_")
        return self._base / persona_id / safe

    def put(self, persona_id: str, name: str, data: bytes) -> None:
        target = self._path(persona_id, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, target)

    def get(self, persona_id: str, name: str) -> bytes | None:
        target = self._path(persona_id, name)
        return target.read_bytes() if target.exists() else None

    def exists(self, persona_id: str, name: str) -> bool:
        return self._path(persona_id, name).exists()
