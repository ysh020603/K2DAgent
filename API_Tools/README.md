# API tools

This directory provides pool configuration, JSON protocol helpers, and optional probe scripts. The match launcher uses the same audited chat transport for a named pool and a single URL. The probes use the OpenAI SDK. Probe output belongs in `probe_results/`, `/tmp`, or `game_records/`. Do not commit prompts, model replies, credentials, or probe JSON.

- `llm_caller.py`: chat completions and native tool calls.
- `json_protocol.py`: plain JSON macro schemas.
- `probe_native_tool_calls.py`: checks required tools, named tools, and tool-result round trips.
- `probe_nonthinking_model.py`: checks empty replies, reasoning fields, and `<think>` markers.
- `install_model_entry.py`: writes a key-free model entry into a local `config.json`.

Set the endpoint with the model-pool file or with `LLM_BASE_URL_OVERRIDE` during a probe.
