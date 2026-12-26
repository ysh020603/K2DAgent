#!/usr/bin/env python3
"""Probe configured ordinary-text chat and prove no reasoning channel is returned."""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from API_Tools.llm_caller import (
    call_openai_detailed_nonempty,
    load_agent_pool,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--calls", type=int, default=4)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    pool = load_agent_pool(force_reload=True).get("llm_agents_pool") or {}
    config = dict(pool.get(args.model) or {})
    if not config:
        raise SystemExit(f"unknown model key: {args.model}")
    expected_extra = config.get("non_reasoning_extra_body") or {}

    def invoke(index: int) -> dict[str, object]:
        result = call_openai_detailed_nonempty(
            messages=[
                {
                    "role": "user",
                    "content": (
                        "Return exactly this ordinary JSON and no explanation: "
                        '{"api_status":"ok","mode":"nonthinking"}'
                    ),
                }
            ],
            model_key=args.model,
            max_tokens=256,
            empty_retries=2,
        )
        raw_message = result.get("raw_message") or {}
        raw_content = str(result.get("raw_content") or "")
        content = str(result.get("content") or "")
        reasoning_value = str(
            result.get("reasoning")
            or raw_message.get("reasoning_content")
            or raw_message.get("reasoning")
            or ""
        )
        has_think_tag = "<think" in (raw_content + content).lower()
        return {
            "index": index,
            "error": str(result.get("error") or ""),
            "content_chars": len(content),
            "raw_message_keys": sorted(raw_message),
            "reasoning_chars": len(reasoning_value),
            "has_think_tag": has_think_tag,
            "empty_content_retries": int(result.get("empty_content_retries") or 0),
            "transport_attempt_count": len(result.get("transport_attempts") or []),
        }

    rows = []
    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool_executor:
        futures = [pool_executor.submit(invoke, index) for index in range(max(1, args.calls))]
        for future in as_completed(futures):
            rows.append(future.result())
    rows.sort(key=lambda item: int(item["index"]))
    failures = [
        row
        for row in rows
        if row["error"]
        or not row["content_chars"]
        or row["reasoning_chars"]
        or row["has_think_tag"]
    ]
    report = {
        "model_key": args.model,
        "configured_model_name": config.get("model_name"),
        "is_reasoning": config.get("is_reasoning"),
        "reasoning_extract_mode": config.get("reasoning_extract_mode"),
        "non_reasoning_extra_body": expected_extra,
        "calls": len(rows),
        "failures": len(failures),
        "results": rows,
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_name(args.output.name + ".tmp")
        temporary.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(args.output)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
