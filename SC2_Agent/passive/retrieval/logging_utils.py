"""Process-safe JSONL query logs."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_query_log(root: str | Path, packet: Dict[str, Any]) -> Path:
    now = datetime.now(timezone.utc)
    directory = Path(root) / now.strftime("%Y-%m-%d")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"pid_{os.getpid()}.jsonl"
    record = {"timestamp": now.isoformat(), "pid": os.getpid(), **packet}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return path

