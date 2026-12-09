"""In-memory cache for the JSON files written by the BAFU updater."""

import json
import os
import threading
from dataclasses import dataclass, field
from typing import Any

from .config import settings


@dataclass(frozen=True)
class Entry:
    raw: bytes  # file content, served as-is without re-encoding
    data: Any  # parsed JSON
    by_name: dict[str, Any] = field(default_factory=dict)  # station name -> station data


class JSONCache:
    """Reload a file only when it changed.

    The updater replaces files atomically (os.replace), so every update gets a new inode;
    together with mtime and size that reliably detects changes with a single stat() call.
    """

    def __init__(self) -> None:
        self._entries: dict[str, tuple[tuple[int, int, int], Entry]] = {}
        self._lock = threading.Lock()

    def get(self, filename: str) -> Entry:
        path = settings.data_dir / filename
        st = os.stat(path)
        key = (st.st_ino, st.st_mtime_ns, st.st_size)
        cached = self._entries.get(str(path))
        if cached and cached[0] == key:
            return cached[1]
        with self._lock:
            # another thread may have reloaded it while we waited for the lock
            cached = self._entries.get(str(path))
            if cached and cached[0] == key:
                return cached[1]
            with open(path, "rb") as f:
                st = os.fstat(f.fileno())
                raw = f.read()
            data = json.loads(raw)
            by_name: dict[str, Any] = {}
            if isinstance(data, dict):
                for v in data.values():
                    by_name.setdefault(v["name"], v)  # first match wins, like a linear search
            entry = Entry(raw, data, by_name)
            self._entries[str(path)] = ((st.st_ino, st.st_mtime_ns, st.st_size), entry)
            return entry


cache = JSONCache()
