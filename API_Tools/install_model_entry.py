#!/usr/bin/env python3
"""Atomically install one non-secret model entry into API_config/config.json."""

from __future__ import annotations

import argparse
import json
import os
import stat
import tempfile
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("entry", type=Path)
    parser.add_argument(
        "--config",
        type=Path,
        default=PROJECT_ROOT / "API_config" / "config.json",
    )
    args = parser.parse_args()
    entry = json.loads(args.entry.read_text(encoding="utf-8"))
    model_key = str(entry.get("model_key") or "").strip()
    model_config = entry.get("config")
    if not model_key or not isinstance(model_config, dict):
        raise SystemExit("entry requires model_key and config object")
    if "api_key" in model_config:
        raise SystemExit("repository model entries must not contain api_key")
    payload = json.loads(args.config.read_text(encoding="utf-8"))
    pool = payload.setdefault("llm_agents_pool", {})
    if not isinstance(pool, dict):
        raise SystemExit("llm_agents_pool must be an object")
    pool[model_key] = model_config
    original_mode = stat.S_IMODE(args.config.stat().st_mode)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=args.config.name + ".",
        dir=args.config.parent,
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        temporary.chmod(original_mode)
        temporary.replace(args.config)
    finally:
        temporary.unlink(missing_ok=True)
    print(
        json.dumps(
            {"installed_model_key": model_key, "config": model_config},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
