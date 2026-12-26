# Model pool

For one endpoint, set `K2D_BASE_URL`, `K2D_MODEL` and, if required, `K2D_API_KEY`. A named pool uses a separate configuration and key. Example from the project root for a local server without authentication:

```bash
cp API_config/k2d-17b.example.json API_config/config.json
export SC2_AGENT_POOL_CONFIG="$PWD/API_config/config.json"
export LLM_API_KEY=EMPTY
./play.sh --decision-model K2DAgent-Qwen3-1.7B --check-only
./play.sh --decision-model K2DAgent-Qwen3-1.7B
```

For an authenticated server, set `LLM_API_KEY` privately before launching. Keep private configurations in the ignored `API_config/config.json` or `API_config/.secrets/`. Do not commit keys. An explicit per-entry credential takes precedence. Empty and example values defer to the environment. The pool ignores `K2D_BASE_URL`. Do not pass `--base-url` with a pool. Unset `SC2_AGENT_POOL_CONFIG` to return to one endpoint.

- `--decision-model` selects a key under `llm_agents_pool`. The returned model must match `model_name`, even when the key is an alias.
- Set `api_url` or a list of equivalent `api_urls`. Requests rotate through the available endpoints. `per_endpoint_concurrency` can limit simultaneous calls across local processes with file locking.
- All match requests use JSON Schema output, temperature 0, and disabled thinking. The match runner sends its own per-phase output limits. The other SDK-specific generation fields in `config.example.json` support the optional API probe tools.
- When `context_limit` is present, the pool checks the budget via the server's `/tokenize` endpoint. If unavailable it uses a conservative byte bound. Omit this optional setting for a server that handles context limits itself.
- `--check-only` checks configuration locally. A live match verifies the actual server response.

The two checkpoint names are `K2DAgent-Qwen3-1.7B` and `K2DAgent-Qwen3-0.6B`. For dense and hybrid retrieval tools, configure the embedding endpoint separately.

```bash
export SC2_EMBED_BASE_URL=http://127.0.0.1:8001/v1
export SC2_EMBED_MODEL=Qwen3-Embedding-8B
```
