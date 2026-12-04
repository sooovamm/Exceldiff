"""In-memory registry for uploaded workbooks (local dev / single process).

Files are written to the configured temp dir under a random UUID (never the
user-supplied name -> no path traversal) and tracked here by id. Suitable for
local single-process use; swap for Redis/DB + object storage to scale out.
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass

from app.config import get_settings


@dataclass
class StoredFile:
    file_id: str
    original_name: str
    path: str
    size: int


_STORE: dict[str, StoredFile] = {}


def _temp_dir() -> str:
    d = get_settings().temp_dir
    os.makedirs(d, exist_ok=True)
    return d


def save_bytes(original_name: str, data: bytes, suffix: str) -> StoredFile:
    file_id = uuid.uuid4().hex
    # suffix comes from a validated allow-list, not raw user input.
    path = os.path.join(_temp_dir(), f"{file_id}{suffix}")
    with open(path, "wb") as fh:
        fh.write(data)
    sf = StoredFile(file_id=file_id, original_name=original_name, path=path,
                    size=len(data))
    _STORE[file_id] = sf
    return sf


def get(file_id: str) -> StoredFile | None:
    return _STORE.get(file_id)


def remove(file_id: str) -> bool:
    sf = _STORE.pop(file_id, None)
    if sf and os.path.exists(sf.path):
        try:
            os.remove(sf.path)
        except OSError:
            return False
    return sf is not None
