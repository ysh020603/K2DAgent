"""LLM Caller.

封装对 OpenAI 兼容协议的底层调用：

1. **配置加载**：从 ``API_config/config.json`` 的 ``llm_agents_pool`` 按 ``model_key`` 取参。
2. **推理开关**：每条模型配置的 ``is_reasoning`` 控制是否向厂商注入关闭 thinking 的
   ``extra_body``（``true`` 不干预；``false`` 按模型名分发；``null`` 不干预）。
3. **输出清洗**：剥离 ``<think>...</think>`` 等 think 段。

失败时返回空串，不抛异常打断游戏循环。
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

try:
    import fcntl
except ImportError:  # pragma: no cover - the production host is Linux.
    fcntl = None

from API_Tools.reasoning_extractor import (
    DEFAULT_REASONING_EXTRACT_MODE,
    REASONING_NONE,
    extract_reasoning,
)

logger = logging.getLogger("API_Tools.llm_caller")

_AGENT_POOL_REL_PATH = os.path.join("API_config", "config.json")

_THINK_BLOCK_RE = re.compile(r"<think\b[^>]*>.*?</think>", re.IGNORECASE | re.DOTALL)
_DANGLING_THINK_RE = re.compile(r"<think\b[^>]*>.*", re.IGNORECASE | re.DOTALL)
_THINK_PATTERN = re.compile(r"<think>.*?</think>", re.DOTALL)

_MISSING = object()

_agent_pool_cache: Dict[str, Dict[str, Any]] = {}
_agent_pool_cache_lock = threading.Lock()
_endpoint_rr_lock = threading.Lock()
_endpoint_rr_cursor = 0


def pool_api_key(pool_cfg):
    """Resolve a named model without sending a template placeholder as a secret."""
    key = str(pool_cfg.get("api_key") or "").strip()
    if key and key != "EMPTY" and not key.startswith("YOUR_"):
        return key
    return os.environ.get("LLM_API_KEY") or ("EMPTY" if key == "EMPTY" else None)


def configured_api_endpoints(
    pool_cfg: Dict[str, Any],
    fallback: Any = None,
) -> List[str]:
    """Return unique OpenAI-compatible base URLs, preserving config order."""
    urls: List[str] = []
    raw = pool_cfg.get("api_urls")
    if isinstance(raw, list):
        for item in raw:
            url = str(item or "").strip().rstrip("/")
            if url and url not in urls:
                urls.append(url)
    single = pool_cfg.get("api_url") or pool_cfg.get("base_url")
    if single is None:
        single = fallback
    single_url = str(single or "").strip().rstrip("/")
    if single_url and single_url not in urls:
        urls.append(single_url)
    return urls


def resolved_api_endpoints(
    pool_cfg: Dict[str, Any],
    *,
    explicit_base_url: Optional[str] = None,
    endpoint_override: Optional[str] = None,
    fallback: Optional[str] = None,
) -> List[str]:
    """Resolve one strict runner endpoint before considering pooled config URLs."""
    explicit = str(explicit_base_url or "").strip().rstrip("/")
    if explicit:
        return [explicit]
    override = str(endpoint_override or "").strip().rstrip("/")
    if override:
        return [override]
    return configured_api_endpoints(pool_cfg, fallback=fallback)


def _endpoint_namespace(model_key: str, endpoint: str) -> str:
    base = os.environ.get("LLM_REQUEST_SLOT_NAMESPACE") or model_key or "default"
    host = re.sub(r"[^A-Za-z0-9_.-]+", "_", endpoint or "default")[:48] or "default"
    combined = f"{base}__{host}"
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", combined)[:80] or "default"


@contextmanager
def _request_slot(
    model_key: str,
    endpoints: Optional[List[str]] = None,
    per_endpoint_limit: int = 0,
):
    """Bound concurrent requests, optionally one lock pool per API endpoint."""
    global _endpoint_rr_cursor
    try:
        env_limit = max(0, int(os.environ.get("LLM_MAX_CONCURRENT_REQUESTS", "0") or 0))
    except ValueError:
        env_limit = 0
    urls = [str(item).rstrip("/") for item in (endpoints or []) if item]
    if not urls:
        urls = [""]
    limit = per_endpoint_limit if per_endpoint_limit > 0 else env_limit
    default_meta = {
        "request_concurrency_limit": limit,
        "request_queue_wait_seconds": 0.0,
        "request_slot": None,
        "request_endpoint": urls[0] or None,
        "request_endpoint_count": len([item for item in urls if item]),
    }
    if limit <= 0 or fcntl is None:
        with _endpoint_rr_lock:
            default_meta["request_endpoint"] = urls[_endpoint_rr_cursor % len(urls)] or None
            _endpoint_rr_cursor += 1
        yield default_meta
        return

    uid = os.getuid() if hasattr(os, "getuid") else 0
    root = os.environ.get("LLM_REQUEST_SLOT_DIR") or f"/tmp/sc2_llm_slots_{uid}"
    os.makedirs(root, mode=0o700, exist_ok=True)
    with _endpoint_rr_lock:
        start = _endpoint_rr_cursor % len(urls)
        _endpoint_rr_cursor = start + 1
    started = time.monotonic()
    while True:
        for offset in range(len(urls)):
            endpoint = urls[(start + offset) % len(urls)]
            namespace = _endpoint_namespace(model_key, endpoint)
            for slot_index in range(limit):
                path = os.path.join(root, f"{namespace}.{slot_index}.lock")
                fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
                handle = os.fdopen(fd, "a+")
                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    handle.close()
                    continue
                try:
                    yield {
                        "request_concurrency_limit": limit,
                        "request_queue_wait_seconds": round(
                            time.monotonic() - started, 3
                        ),
                        "request_slot": slot_index,
                        "request_endpoint": endpoint or None,
                        "request_endpoint_count": len(
                            [item for item in urls if item]
                        ),
                    }
                finally:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                    handle.close()
                return
        time.sleep(0.05)


def _repo_root() -> str:
    return os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))


def _resolve_agent_pool_abs_path(config_path: Optional[str]) -> str:
    root = _repo_root()
    raw = (config_path or os.environ.get("SC2_AGENT_POOL_CONFIG") or "").strip()
    if not raw:
        rel = _AGENT_POOL_REL_PATH
    else:
        norm = raw.replace("\\", "/")
        if os.path.isabs(raw):
            return os.path.abspath(os.path.normpath(raw))
        if "/" not in norm:
            rel = os.path.join("API_config", norm)
        else:
            rel = norm
    return os.path.abspath(os.path.join(root, rel))


def load_agent_pool(
    config_path: Optional[str] = None,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """加载 ``API_config/config.json``（含 ``llm_agents_pool``）。"""
    abs_path = _resolve_agent_pool_abs_path(config_path)

    with _agent_pool_cache_lock:
        if not force_reload and abs_path in _agent_pool_cache:
            return _agent_pool_cache[abs_path]
        if force_reload and abs_path in _agent_pool_cache:
            del _agent_pool_cache[abs_path]

    try:
        with open(abs_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        logger.warning("Agent pool config not found at %s; using empty.", abs_path)
        data = {"llm_agents_pool": {}}
    except Exception as exc:
        logger.warning("Failed to parse agent pool %s (%s); using empty.", abs_path, type(exc).__name__)
        data = {"llm_agents_pool": {}}

    with _agent_pool_cache_lock:
        _agent_pool_cache[abs_path] = data
    return data


def _resolve_model_from_pool(
    model_key: str,
    config_path: Optional[str] = None,
) -> Dict[str, Any]:
    pool_data = load_agent_pool(config_path=config_path)
    pool = pool_data.get("llm_agents_pool") or {}
    cfg = pool.get(model_key)
    if cfg is None:
        logger.warning("model_key=%r not found in llm_agents_pool.", model_key)
        return {}
    return cfg


def strip_think_tags(text: str) -> str:
    """剥离 think 段，返回纯输出。"""
    if not text:
        return text or ""
    cleaned = _THINK_BLOCK_RE.sub("", text)
    cleaned = _DANGLING_THINK_RE.sub("", cleaned)
    cleaned = _THINK_PATTERN.sub("", cleaned)
    return cleaned.strip()


def _apply_reasoning_disable(model: str, request_kwargs: Dict[str, Any]) -> None:
    """``is_reasoning=False`` 时，按模型厂商注入关闭 thinking 的 extra_body。"""
    model_name_l = (model or "").lower()
    extra_body = dict(request_kwargs.get("extra_body") or {})

    if "kimi" in model_name_l:
        request_kwargs["temperature"] = 0.6
        extra_body.update({
            "thinking": {"type": "disabled"},
            "chat_template_kwargs": {"thinking": False},
        })
    elif "glm" in model_name_l or "deepseek" in model_name_l:
        extra_body["thinking"] = {"type": "disabled"}
    else:
        extra_body["chat_template_kwargs"] = {"enable_thinking": False}

    request_kwargs["extra_body"] = extra_body


def _deep_merge_dict(base: Dict[str, Any], overlay: Dict[str, Any]) -> Dict[str, Any]:
    result = dict(base)
    for key, value in overlay.items():
        if isinstance(result.get(key), dict) and isinstance(value, dict):
            result[key] = _deep_merge_dict(result[key], value)
        else:
            result[key] = value
    return result


def _merge_extra_body(request_kwargs: Dict[str, Any], extra_body: Optional[Dict[str, Any]]) -> None:
    if not extra_body:
        return
    current = dict(request_kwargs.get("extra_body") or {})
    request_kwargs["extra_body"] = _deep_merge_dict(current, extra_body)


def _apply_tool_choice_compatibility(
    passthrough: Dict[str, Any],
    pool_cfg: Dict[str, Any],
) -> tuple[Dict[str, Any], str, str]:
    """Map one named tool to ``required`` for models with broken named forcing.

    With exactly one exposed function these modes have identical semantics.
    Classic Qwen3 on vLLM otherwise emits malformed arguments on the named-tool
    path, while its required-tool path produces valid native ``tool_calls``.
    """
    request = dict(passthrough)
    requested = request.get("tool_choice")
    requested_mode = (
        "required"
        if requested == "required"
        else "forced_named"
        if isinstance(requested, dict)
        else str(requested or "")
    )
    effective_mode = requested_mode
    if not pool_cfg.get("single_named_tool_choice_as_required"):
        return request, requested_mode, effective_mode
    tools = request.get("tools")
    if not isinstance(requested, dict) or not isinstance(tools, list) or len(tools) != 1:
        return request, requested_mode, effective_mode
    requested_name = str(
        ((requested.get("function") or {}).get("name") or "")
    )
    only_name = str(
        ((((tools[0] or {}).get("function") or {}).get("name")) or "")
    )
    if requested_name and requested_name == only_name:
        request["tool_choice"] = "required"
        effective_mode = "required_single_tool_compat"
    return request, requested_mode, effective_mode


def _message_to_dict(message: Any) -> Dict[str, Any]:
    if message is None:
        return {}
    if isinstance(message, dict):
        return dict(message)
    for method_name in ("model_dump", "dict"):
        method = getattr(message, method_name, None)
        if callable(method):
            try:
                return dict(method())
            except Exception:
                pass
    result: Dict[str, Any] = {}
    for key in (
        "role",
        "content",
        "reasoning_content",
        "reasoning",
        "reasoning_details",
        "tool_calls",
        "function_call",
    ):
        if hasattr(message, key):
            result[key] = getattr(message, key)
    return result


def native_tool_calls(value: Any) -> List[Dict[str, Any]]:
    """Normalize current and legacy OpenAI tool-call shapes."""
    if not isinstance(value, dict):
        return []
    raw_message = value.get("raw_message")
    if isinstance(raw_message, dict):
        value = raw_message
    calls: List[Dict[str, Any]] = []
    raw_calls = list(value.get("tool_calls") or [])
    legacy_function_call = value.get("function_call")
    if not raw_calls and legacy_function_call:
        raw_calls = [
            {
                "id": "legacy_function_call_0",
                "type": "function",
                "function": legacy_function_call,
            }
        ]
    for index, raw_call in enumerate(raw_calls):
        call = _message_to_dict(raw_call)
        function = call.get("function")
        if not isinstance(function, dict):
            function = _message_to_dict(function)
        name = str(function.get("name") or "").strip()
        arguments = function.get("arguments")
        if not name or not isinstance(arguments, (str, dict)):
            continue
        if isinstance(arguments, dict):
            arguments = json.dumps(arguments, ensure_ascii=False, separators=(",", ":"))
        calls.append(
            {
                "id": str(call.get("id") or f"tool_call_{index}"),
                "type": "function",
                "function": {"name": name, "arguments": arguments},
            }
        )
    return calls


def _empty_call_result(
    *,
    model_key: Optional[str],
    model: Optional[str] = None,
    is_reasoning: Any = None,
    reasoning_extract_mode: str = DEFAULT_REASONING_EXTRACT_MODE,
    error: str = "",
) -> Dict[str, Any]:
    return {
        "content": "",
        "reasoning": "",
        "raw_content": "",
        "reasoning_source": REASONING_NONE,
        "reasoning_extract_mode": reasoning_extract_mode,
        "model_key": model_key or "",
        "model": model or "",
        "is_reasoning": None if is_reasoning is _MISSING else is_reasoning,
        "raw_message": {},
        "raw_message_keys": [],
        "tool_calls": [],
        "finish_reason": "",
        "error": error,
    }


def call_openai(
    messages: List[Dict[str, str]],
    *,
    model_key: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    is_reasoning: Any = _MISSING,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    timeout: Optional[float] = None,
    response_format: Optional[Dict[str, Any]] = None,
    extra_body: Optional[Dict[str, Any]] = None,
    config_path: Optional[str] = None,
    top_p: Optional[float] = None,
    reasoning_extract_mode: Optional[str] = None,
    **passthrough: Any,
) -> str:
    """同步调用 OpenAI 兼容 chat completion，返回清洗后的纯文本。

    参数优先级：调用方显式参数 > ``config.json`` 中 ``llm_agents_pool[model_key]``。

    ``is_reasoning``（可在 config.json 每条模型里配置）：
      - ``true``  : 不附加关闭 thinking 的 extra_body；
      - ``false`` : 按模型名注入厂商对应的关闭 thinking 参数；
      - ``null`` / 未配置：不干预，按服务端默认行为。
    """
    result = call_openai_detailed(
        messages=messages,
        model_key=model_key,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        is_reasoning=is_reasoning,
        api_key=api_key,
        base_url=base_url,
        timeout=timeout,
        response_format=response_format,
        extra_body=extra_body,
        config_path=config_path,
        top_p=top_p,
        reasoning_extract_mode=reasoning_extract_mode,
        **passthrough,
    )
    return result.get("content", "") or ""


def _call_openai_detailed_impl(
    messages: List[Dict[str, str]],
    *,
    model_key: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    is_reasoning: Any = _MISSING,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    timeout: Optional[float] = None,
    response_format: Optional[Dict[str, Any]] = None,
    extra_body: Optional[Dict[str, Any]] = None,
    config_path: Optional[str] = None,
    top_p: Optional[float] = None,
    reasoning_extract_mode: Optional[str] = None,
    **passthrough: Any,
) -> Dict[str, Any]:
    """同步调用 OpenAI 兼容 chat completion，返回正式内容和 reasoning 明细。"""
    if not model_key:
        logger.warning("call_openai: model_key is required (configure llm_agents_pool in config.json).")
        return _empty_call_result(model_key=model_key, error="missing_model_key")

    pool_cfg = _resolve_model_from_pool(model_key, config_path)
    if not pool_cfg:
        return _empty_call_result(model_key=model_key, error="missing_model_config")

    def _pick(explicit: Any, pool_key: str, default: Any = _MISSING) -> Any:
        if explicit is not _MISSING and explicit is not None:
            return explicit
        if pool_key in pool_cfg:
            return pool_cfg[pool_key]
        return default

    final_model = _pick(model, "model_name", _MISSING)
    if final_model is _MISSING:
        final_model = pool_cfg.get("model")
    final_temperature = _pick(temperature, "temperature", _MISSING)
    final_max_tokens = _pick(max_tokens, "max_tokens", _MISSING)
    final_is_reasoning = _pick(is_reasoning, "is_reasoning", _MISSING)
    final_api_key = api_key or pool_api_key(pool_cfg) or os.environ.get("OPENAI_API_KEY")
    endpoint_fallback = os.environ.get("LLM_BASE_URL") or os.environ.get("OPENAI_BASE_URL")
    endpoint_override = str(os.environ.get("LLM_BASE_URL_OVERRIDE") or "").strip()
    endpoints = resolved_api_endpoints(
        pool_cfg,
        explicit_base_url=base_url,
        endpoint_override=endpoint_override,
        fallback=endpoint_fallback,
    )
    final_base_url = endpoints[0] if endpoints else endpoint_fallback
    if not final_base_url:
        return _empty_call_result(model_key=model_key, error="missing_explicit_api_endpoint")
    try:
        per_endpoint_limit = int(pool_cfg.get("per_endpoint_concurrency") or 0)
    except (TypeError, ValueError):
        per_endpoint_limit = 0
    if endpoint_override and not base_url:
        # An independent endpoint runner owns its request budget through
        # LLM_MAX_CONCURRENT_REQUESTS; do not inherit a pooled multi-API limit.
        per_endpoint_limit = 0
    final_timeout = _pick(timeout, "timeout_seconds", pool_cfg.get("timeout", 120))
    final_response_format = _pick(response_format, "response_format", _MISSING)
    final_top_p = _pick(top_p, "top_p", _MISSING)
    final_reasoning_extract_mode = (
        reasoning_extract_mode
        or pool_cfg.get("reasoning_extract_mode")
        or DEFAULT_REASONING_EXTRACT_MODE
    )

    if not final_model or final_model is _MISSING:
        logger.warning("call_openai: no model configured for model_key=%s", model_key)
        return _empty_call_result(
            model_key=model_key,
            is_reasoning=final_is_reasoning,
            reasoning_extract_mode=final_reasoning_extract_mode,
            error="missing_model",
        )
    if not final_api_key or final_api_key is _MISSING:
        logger.warning("call_openai: no api_key configured for model_key=%s", model_key)
        return _empty_call_result(
            model_key=model_key,
            model=str(final_model),
            is_reasoning=final_is_reasoning,
            reasoning_extract_mode=final_reasoning_extract_mode,
            error="missing_api_key",
        )

    try:
        from openai import OpenAI
    except ImportError:
        logger.warning("openai SDK is not installed; please `pip install openai`.")
        return _empty_call_result(
            model_key=model_key,
            model=str(final_model),
            is_reasoning=final_is_reasoning,
            reasoning_extract_mode=final_reasoning_extract_mode,
            error="missing_openai_sdk",
        )

    client_kwargs: Dict[str, Any] = {"api_key": final_api_key, "max_retries": 0}
    if final_timeout is not _MISSING and final_timeout is not None:
        client_kwargs["timeout"] = final_timeout

    request_kwargs: Dict[str, Any] = {
        "model": final_model,
        "messages": messages,
    }
    if final_temperature is not _MISSING and final_temperature is not None:
        request_kwargs["temperature"] = final_temperature
    if final_max_tokens is not _MISSING and final_max_tokens is not None:
        request_kwargs["max_tokens"] = final_max_tokens
    if final_top_p is not _MISSING and final_top_p is not None:
        request_kwargs["top_p"] = final_top_p
    if final_response_format is not _MISSING and final_response_format is not None:
        request_kwargs["response_format"] = final_response_format

    if final_is_reasoning is True:
        _merge_extra_body(request_kwargs, pool_cfg.get("reasoning_extra_body"))
    elif final_is_reasoning is False:
        if pool_cfg.get("non_reasoning_extra_body"):
            _merge_extra_body(request_kwargs, pool_cfg.get("non_reasoning_extra_body"))
            if pool_cfg.get("non_reasoning_temperature") is not None:
                request_kwargs["temperature"] = pool_cfg["non_reasoning_temperature"]
        else:
            _apply_reasoning_disable(str(final_model), request_kwargs)
    if extra_body:
        _merge_extra_body(request_kwargs, extra_body)

    effective_passthrough, tool_choice_requested, tool_choice_effective = (
        _apply_tool_choice_compatibility(passthrough, pool_cfg)
    )
    request_kwargs.update(effective_passthrough)
    from API_Tools.json_protocol import ensure_plain_json
    ensure_plain_json(request_kwargs, pool_cfg)
    forbidden = {"tools", "tool_choice", "parallel_tool_calls", "functions", "function_call"}
    if forbidden.intersection(request_kwargs) or any(
        m.get("role") in {"tool", "function"} or "tool_calls" in m or "tool_call_id" in m
        for m in messages
    ):
        return _empty_call_result(model_key=model_key, error="tool_protocol_disabled")

    slot_meta = {
        "request_concurrency_limit": 0,
        "request_queue_wait_seconds": 0.0,
        "request_slot": None,
        "request_endpoint": final_base_url or None,
        "request_endpoint_count": len(endpoints),
    }
    try:
        with _request_slot(
            str(model_key or final_model or "default"),
            endpoints=endpoints or [final_base_url] if final_base_url else None,
            per_endpoint_limit=per_endpoint_limit,
        ) as slot_meta:
            selected_url = slot_meta.get("request_endpoint") or final_base_url
            selected_client_kwargs = dict(client_kwargs)
            if selected_url:
                selected_client_kwargs["base_url"] = selected_url
            client = OpenAI(**selected_client_kwargs)
            from API_Tools.token_budget import guard_request
            budget = guard_request(request_kwargs, base_url=selected_url, api_key=final_api_key,
                                   context_limit=int(pool_cfg.get("context_limit") or 32768))
            completion = client.chat.completions.create(**request_kwargs)
    except Exception as exc:
        logger.warning(
            "call_openai: chat.completions.create failed (model=%s, err=%s)",
            final_model,
            type(exc).__name__,
        )
        result = _empty_call_result(
            model_key=model_key,
            model=str(final_model),
            is_reasoning=final_is_reasoning,
            reasoning_extract_mode=final_reasoning_extract_mode,
            error=f"completion_failed: {type(exc).__name__} {getattr(exc, 'status_code', '')}".rstrip(),
        )
        result.update(slot_meta)
        result.update(
            {
                "tool_choice_requested": tool_choice_requested,
                "tool_choice_effective": tool_choice_effective,
                "tool_use_profile": str(
                    pool_cfg.get("tool_use_profile") or "openai_native"
                ),
            }
        )
        return result

    try:
        choice = completion.choices[0]
        message = choice.message
    except Exception as exc:
        logger.warning("call_openai: cannot parse completion (%s)", type(exc).__name__)
        result = _empty_call_result(
            model_key=model_key,
            model=str(final_model),
            is_reasoning=final_is_reasoning,
            reasoning_extract_mode=final_reasoning_extract_mode,
            error=f"parse_failed: {type(exc).__name__}",
        )
        result.update(slot_meta)
        result.update(
            {
                "tool_choice_requested": tool_choice_requested,
                "tool_choice_effective": tool_choice_effective,
                "tool_use_profile": str(
                    pool_cfg.get("tool_use_profile") or "openai_native"
                ),
            }
        )
        return result

    extraction = extract_reasoning(completion, mode=final_reasoning_extract_mode)
    raw_message = _message_to_dict(message)
    tool_calls = native_tool_calls(raw_message)
    content = extraction.get("final_content", "") or ""
    if not content and final_reasoning_extract_mode == REASONING_NONE:
        content = strip_think_tags(extraction.get("raw_content", "") or "")
    return {
        "content": content,
        "reasoning": extraction.get("reasoning", "") or "",
        "raw_content": extraction.get("raw_content", "") or "",
        "reasoning_source": extraction.get("source", REASONING_NONE) or REASONING_NONE,
        "reasoning_extract_mode": extraction.get("mode", final_reasoning_extract_mode),
        "model_key": model_key,
        "model": str(final_model),
        "is_reasoning": None if final_is_reasoning is _MISSING else final_is_reasoning,
        "raw_message": raw_message,
        "raw_message_keys": sorted(raw_message.keys()),
        "tool_calls": tool_calls,
        "finish_reason": str(getattr(choice, "finish_reason", "") or ""),
        "tool_choice_requested": tool_choice_requested,
        "tool_choice_effective": tool_choice_effective,
        "tool_use_profile": str(pool_cfg.get("tool_use_profile") or "openai_native"),
        "usage": completion.usage.model_dump() if getattr(completion, "usage", None) else {},
        "token_budget": budget,
        **slot_meta,
        "error": "",
    }


def call_openai_detailed(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Plain-text transport with a common audit trail for every agent, including naive."""
    started = time.monotonic()
    result = _call_openai_detailed_impl(*args, **kwargs)
    audit_path = os.environ.get("SC2_API_AUDIT_PATH")
    if audit_path:
        row = {k: result.get(k) for k in ["model_key", "model", "usage", "token_budget", "error", "finish_reason", "request_queue_wait_seconds"]}
        row.update(timestamp=time.time(), wall_seconds=round(time.monotonic()-started, 3),
                   native_tool_call_count=len(native_tool_calls(result)),
                   content_chars=len(result.get("content") or ""))
        with open(audit_path, "a", encoding="utf-8") as audit:
            audit.write(json.dumps(row, ensure_ascii=False)+"\n")
    return result


def call_openai_detailed_nonempty(
    *args: Any,
    empty_retries: int = 1,
    empty_retry_backoff_seconds: float = 2.0,
    empty_retry_backoff_max_seconds: float = 60.0,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Retry successful provider replies whose final ``content`` is empty.

    Some OpenAI-compatible relays return HTTP-successful messages containing
    provider reasoning but no final content under load.  Reasoning is never
    promoted into the Agent reply.  Retry only that transport condition and
    expose compact attempt metadata for experiment auditing.
    """
    attempts: List[Dict[str, Any]] = []
    result: Dict[str, Any] = {}
    for attempt in range(max(0, int(empty_retries)) + 1):
        backoff = 0.0
        if attempt:
            backoff = min(
                max(0.0, float(empty_retry_backoff_seconds)) * (2 ** (attempt - 1)),
                max(0.0, float(empty_retry_backoff_max_seconds)),
            )
            if backoff:
                time.sleep(backoff)
        result = call_openai_detailed(*args, **kwargs)
        content = str(result.get("content") or "")
        tool_call_count = len(native_tool_calls(result))
        error = str(result.get("error") or "")
        attempts.append(
            {
                "attempt": attempt + 1,
                "backoff_seconds_before_attempt": backoff,
                "content_chars": len(content),
                "tool_call_count": tool_call_count,
                "error": error,
                "raw_message_keys": list(result.get("raw_message_keys") or []),
                "request_concurrency_limit": int(
                    result.get("request_concurrency_limit") or 0
                ),
                "request_queue_wait_seconds": float(
                    result.get("request_queue_wait_seconds") or 0.0
                ),
                "request_slot": result.get("request_slot"),
            }
        )
        if content.strip() or tool_call_count or error:
            break
    result = dict(result)
    result["transport_attempts"] = attempts
    result["empty_content_retries"] = max(0, len(attempts) - 1)
    if (
        not str(result.get("content") or "").strip()
        and not native_tool_calls(result)
        and not result.get("error")
    ):
        result["error"] = "empty_content_after_retries"
    return result


__all__ = [
    "call_openai",
    "call_openai_detailed",
    "call_openai_detailed_nonempty",
    "configured_api_endpoints",
    "load_agent_pool",
    "native_tool_calls",
    "resolved_api_endpoints",
    "strip_think_tags",
]
