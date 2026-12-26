"""OpenAI-compatible adapter for the original K2D phase schemas."""
import hashlib
import math
from contextlib import nullcontext
import json
import os
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

MODEL = os.environ.get('K2D_MODEL', 'K2DAgent-Qwen3-1.7B')


def validate_url(url):
    try:
        parsed = urlparse(url)
        if (parsed.scheme in ('http', 'https') and parsed.hostname and
                parsed.username is None and parsed.password is None and
                not parsed.query and not parsed.fragment and
                (parsed.port is None or parsed.port > 0) and
                not any(c.isspace() for c in url)):
            return
    except ValueError:
        pass
    raise ValueError('Invalid OpenAI-compatible base URL')


def payload_bytes(model, messages, max_tokens, response_format):
    payload = dict(model=model, messages=messages, max_tokens=max_tokens, temperature=0.,
                   response_format=response_format, stream=False,
                   chat_template_kwargs={'enable_thinking': False})
    return json.dumps(payload, ensure_ascii=False).encode()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Credentials belong to the configured endpoint only."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ChatTransport:
    """Use one fixed decision protocol for direct and named endpoints."""

    @classmethod
    def from_settings(cls, base_url, log, key):
        if not os.environ.get('SC2_AGENT_POOL_CONFIG'):
            return cls(base_url, log, key)
        from API_Tools.llm_caller import _resolve_model_from_pool, configured_api_endpoints, pool_api_key
        cfg = _resolve_model_from_pool(key)
        urls = configured_api_endpoints(cfg)
        model = cfg.get('model_name') or cfg.get('model')
        if not urls or not isinstance(model, str) or not model.strip():
            raise ValueError('Missing model name or endpoint in SC2_AGENT_POOL_CONFIG')
        if not pool_api_key(cfg):
            raise ValueError('Set LLM_API_KEY for the model pool (EMPTY for a local server)')
        if cfg.get('is_reasoning') or cfg.get('temperature', 0) != 0 or cfg.get('top_p', 1) not in (None, 1):
            raise ValueError('K2D requires temperature 0, top_p 1 and non-thinking mode')
        if cfg.get('structured_output_mode', 'json_schema') != 'json_schema':
            raise ValueError('K2D requires structured_output_mode=json_schema')
        return cls(urls[0], log, model, key=key, urls=urls, pool=cfg)

    def __init__(self, base_url, log, model=None, *, key=None, urls=None, pool=None):
        self.base_url = base_url.rstrip('/')
        self.model = model or MODEL
        self.key = key or self.model
        self.urls = urls or [self.base_url]
        for url in self.urls:
            validate_url(url)
        self.pool = pool
        cfg = pool or {}
        self.timeout = float(cfg.get('timeout_seconds', cfg.get('timeout', 120)))
        self.limit = int(cfg.get('per_endpoint_concurrency') or 0)
        if not math.isfinite(self.timeout) or self.timeout <= 0 or self.limit < 0:
            raise ValueError('Invalid pool timeout or concurrency setting')
        if 'context_limit' in cfg and int(cfg['context_limit']) <= 0:
            raise ValueError('Invalid pool context_limit')
        self.log = log
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
        self.calls = 0
        self.errors = 0
        self.success = 0

    def _slot(self):
        if self.pool is None:
            return nullcontext({'request_endpoint': self.base_url})
        from API_Tools.llm_caller import _request_slot
        return _request_slot(self.key, self.urls, self.limit)

    def _open(self, data, url):
        if self.pool is None:
            key = os.environ.get('K2D_API_KEY', 'EMPTY')
        else:
            from API_Tools.llm_caller import pool_api_key
            key = pool_api_key(self.pool)
            if not key:
                raise ValueError('Missing pool credential')
            if 'context_limit' in self.pool:
                from API_Tools.token_budget import guard_request
                guard_request(json.loads(data), base_url=url, api_key=key,
                              context_limit=int(self.pool['context_limit']), opener=self.opener)
        req = urllib.request.Request(url + '/chat/completions', data=data, headers={
            'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
        with self.opener.open(req, timeout=self.timeout) as response:
            return json.load(response)

    def __call__(self, *, model_key, messages, response_format, max_tokens):
        if model_key != self.key:
            raise ValueError('Unexpected model key')
        phase = response_format['json_schema']['name']
        data = payload_bytes(self.model, messages, max_tokens, response_format)
        self.calls += 1
        for attempt in range(3):
            start = time.monotonic()
            meta = dict(phase=phase, call=self.calls, attempt=attempt+1,
                        payload_sha256=hashlib.sha256(data).hexdigest())
            try:
                with self._slot() as slot:
                    item = self._open(data, slot['request_endpoint'])
                choice = item['choices'][0]
                msg = choice['message']
                usage = item.get('usage') or {}
                thinking = (usage.get('completion_tokens_details') or {}).get('reasoning_tokens',0)
                if not isinstance(msg.get('content'), str) or not isinstance(usage, dict) or not choice.get('finish_reason'):
                    raise ValueError('invalid_chat_completion')
                if item.get('model') != self.model or thinking or msg.get('reasoning_content') or msg.get('reasoning') or msg.get('tool_calls'):
                    raise ValueError('model_or_protocol_mismatch')
                self.log('requests.jsonl', dict(**meta, ok=True, seconds=round(time.monotonic()-start,3),
                      model=item['model'], finish=choice['finish_reason'], usage=usage, id=item.get('id')))
                self.success += 1
                return dict(content=msg.get('content') or '', model=item['model'],
                            finish_reason=choice['finish_reason'], usage=usage)
            except (urllib.error.URLError, OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
                code = getattr(exc,'code',0)
                err = type(exc).__name__ + '_' + str(code)
                if isinstance(exc, ValueError) and str(exc).startswith('input_budget_exceeded:'):
                    err = 'input_budget_exceeded'
                self.log('requests.jsonl',dict(**meta,ok=False,seconds=round(time.monotonic()-start,3),error=err))
                if isinstance(exc,urllib.error.HTTPError):
                    exc.close()
                if (code and code < 500 and code not in (408,429)) or isinstance(exc,ValueError) or attempt==2:
                    break
                time.sleep(2**attempt)
        self.errors += 1
        return dict(content='', model=self.model, error='transport_failed_' + err)


# Backwards-compatible import for existing launch scripts.
DeepSeek = ChatTransport
