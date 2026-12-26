#!/usr/bin/env python3
"""Probe OpenAI-compatible native ``tool_calls`` without exposing credentials.

The probe deliberately avoids ``tool_choice=auto``.  It checks required tool
selection, named-function forcing, parallel calls, and a real assistant/tool
round trip ending in a structured submission tool call.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List

from API_Tools.llm_caller import (
    call_openai_detailed,
    load_agent_pool,
    native_tool_calls,
)


RAW_TOOL_MARKERS = (
    "<tool_call",
    "<function=",
    "<parameter=",
    "</parameter",
    "<｜DSML｜",
    "<|tool_call_",
    "<|tool_calls_",
)


LOOKUP_TOOL: Dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "lookup_entity",
        "description": "Return one exact StarCraft II entity fact.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Canonical entity name, for example Marine.",
                }
            },
            "required": ["name"],
            "additionalProperties": False,
        },
    },
}

IRRELEVANT_TOOL: Dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Return weather for a city. Not useful for SC2 questions.",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
            "additionalProperties": False,
        },
    },
}

SUBMIT_TOOL: Dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "submit_probe",
        "description": "Submit the final answer after using returned tool evidence.",
        "parameters": {
            "type": "object",
            "properties": {
                "answer": {"type": "string"},
                "used_tool_result": {"type": "boolean"},
            },
            "required": ["answer", "used_tool_result"],
            "additionalProperties": False,
        },
    },
}


def _tool_calls(raw_message: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw_message, dict):
        return []
    return native_tool_calls(raw_message)


def _arguments_are_valid_object(call: Dict[str, Any]) -> bool:
    try:
        value = json.loads(call["function"]["arguments"])
    except Exception:
        return False
    return isinstance(value, dict)


def _contains_raw_tool_markers(text: Any) -> bool:
    value = str(text or "")
    return any(marker in value for marker in RAW_TOOL_MARKERS)


def _summary(result: Dict[str, Any]) -> Dict[str, Any]:
    calls = _tool_calls(result.get("raw_message"))
    arguments_valid = [_arguments_are_valid_object(call) for call in calls]
    marker_leakage = _contains_raw_tool_markers(result.get("content")) or any(
        _contains_raw_tool_markers(call["function"]["arguments"]) for call in calls
    )
    return {
        "ok": (
            not bool(result.get("error"))
            and bool(calls)
            and all(arguments_valid)
            and not marker_leakage
        ),
        "error": str(result.get("error") or ""),
        "content_chars": len(str(result.get("content") or "")),
        "reasoning_chars": len(str(result.get("reasoning") or "")),
        "raw_message_keys": list(result.get("raw_message_keys") or []),
        "tool_call_count": len(calls),
        "tool_names": [call["function"]["name"] for call in calls],
        "arguments_valid_json_object": arguments_valid,
        "raw_tool_marker_leakage": marker_leakage,
        "wall_seconds": result.get("probe_wall_seconds"),
    }


def _invoke(
    model_key: str,
    messages: List[Dict[str, Any]],
    *,
    tools: List[Dict[str, Any]],
    tool_choice: Any,
    parallel_tool_calls: bool | None = None,
) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {
        "messages": messages,
        "model_key": model_key,
        "max_tokens": 512,
        "tools": tools,
        "tool_choice": tool_choice,
    }
    if parallel_tool_calls is not None:
        kwargs["parallel_tool_calls"] = parallel_tool_calls
    started = time.monotonic()
    result = call_openai_detailed(**kwargs)
    result = dict(result)
    result["probe_wall_seconds"] = round(time.monotonic() - started, 3)
    return result


def _assistant_tool_message(raw_message: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "role": "assistant",
        "content": raw_message.get("content"),
        "tool_calls": _tool_calls(raw_message),
    }


def probe(model_key: str) -> Dict[str, Any]:
    model_config = (
        (load_agent_pool(force_reload=True).get("llm_agents_pool") or {}).get(model_key)
        or {}
    )
    system = (
        "You are testing an OpenAI-compatible native function-calling API. "
        "Never answer with a JSON imitation or prose when a tool is required; "
        "return native tool_calls only. Thinking/reasoning is disabled."
    )

    required = _invoke(
        model_key,
        [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": "Use the appropriate tool to look up the SC2 entity Marine.",
            },
        ],
        tools=[LOOKUP_TOOL, IRRELEVANT_TOOL],
        tool_choice="required",
        parallel_tool_calls=False,
    )

    named = _invoke(
        model_key,
        [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": "Call lookup_entity for the SC2 entity Marine.",
            },
        ],
        tools=[LOOKUP_TOOL],
        tool_choice={"type": "function", "function": {"name": "lookup_entity"}},
        parallel_tool_calls=False,
    )

    parallel = _invoke(
        model_key,
        [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": (
                    "In this single response, call lookup_entity once for Marine and once "
                    "for Marauder. Return two native tool calls."
                ),
            },
        ],
        tools=[LOOKUP_TOOL],
        tool_choice="required",
        parallel_tool_calls=True,
    )

    seed_calls = _tool_calls(named.get("raw_message"))
    if seed_calls:
        roundtrip_messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": (
                    "Look up Marine, then submit a concise answer using submit_probe."
                ),
            },
            _assistant_tool_message(named.get("raw_message") or {}),
        ]
        for call in seed_calls:
            roundtrip_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "name": call["function"]["name"],
                    "content": json.dumps(
                        {"entity": "Marine", "minerals": 50, "gas": 0},
                        separators=(",", ":"),
                    ),
                }
            )
        roundtrip = _invoke(
            model_key,
            roundtrip_messages,
            tools=[SUBMIT_TOOL],
            tool_choice={"type": "function", "function": {"name": "submit_probe"}},
            parallel_tool_calls=False,
        )
    else:
        roundtrip = {
            "error": "named_seed_produced_no_tool_calls",
            "content": "",
            "reasoning": "",
            "raw_message": {},
            "raw_message_keys": [],
            "probe_wall_seconds": 0.0,
        }

    checks = {
        "required_selection": _summary(required),
        "forced_named": _summary(named),
        "parallel_required": _summary(parallel),
        "tool_result_roundtrip": _summary(roundtrip),
    }
    required_ok = checks["required_selection"]["ok"]
    named_ok = checks["forced_named"]["ok"]
    roundtrip_ok = checks["tool_result_roundtrip"]["ok"]
    parallel_ok = (
        checks["parallel_required"]["ok"]
        and checks["parallel_required"]["tool_call_count"] >= 2
    )
    if required_ok and named_ok and roundtrip_ok:
        support = "native_tool_calls_full"
    elif named_ok and roundtrip_ok:
        support = "native_tool_calls_named_only"
    elif required_ok:
        support = "native_tool_calls_required_without_roundtrip"
    else:
        support = "native_tool_calls_unsupported"
    return {
        "schema_version": 1,
        "model_key": model_key,
        "tool_use_profile": model_config.get("tool_use_profile") or "openai_native",
        "expected_response_format": model_config.get("tool_call_response_format")
        or "openai_tool_calls",
        "expected_server_tool_call_parser": model_config.get(
            "server_tool_call_parser"
        ),
        "expected_server_reasoning_parser": model_config.get(
            "server_reasoning_parser"
        ),
        "tool_choice_auto_tested": False,
        "support": support,
        "recommended_selection_mode": (
            "required" if required_ok else "forced_named" if named_ok else "unsupported"
        ),
        "parallel_tool_calls_supported": parallel_ok,
        "checks": checks,
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="model_key in API_config/config.json")
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    payload = probe(args.model)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if payload["support"] != "native_tool_calls_unsupported" else 1


if __name__ == "__main__":
    raise SystemExit(main())
