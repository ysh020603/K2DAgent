# K2DAgent

K2DAgent is a StarCraft II agent that uses a large language model for macro-level decisions in complete two-player matches. Each decision is split into three roles: development planning, opponent response, and task ordering. The planner reads the current local observation, retrieves the relevant knowledge, and emits an ordered list of legal macro commands. The executor then carries those commands out in the game.

This repository contains the planner, the knowledge snapshot, the bundled StarCraft II client library, and the executor. Two Qwen3 checkpoints fine-tuned with SFT for this task are released on ModelScope.

## Problem formulation

We study macro-level decision-making by an LLM agent in two-player matches of StarCraft II (SC2). SC2 is a partially observable real-time strategy environment in which both players continually gather resources, develop technology, produce units, and engage in combat, while observing only their own state and information revealed about the opponent (Vinyals et al., 2019). For a fixed match configuration $\xi$, we model the game as a two-player partially observable stochastic game (POSG) (Hansen, Bernstein, and Zilberstein, 2004):

$$
\mathcal{G}_\xi = (\mathcal{I}, \mathcal{S}, \rho_0^\xi, \{\mathcal{A}^i\}_{i \in \mathcal{I}}, \{\mathcal{O}^i\}_{i \in \mathcal{I}}, \mathcal{T}, \{\Omega^i\}_{i \in \mathcal{I}}, g^A).
$$

Here, $\mathcal{I} = (A, B)$ is the player set, where $A$ is the controlled player and $B$ is its opponent; $\mathcal{S}$ is the complete state space, containing both players' economies, buildings, technology progress, and units; and $\rho_0^\xi$ is the initial-state distribution under configuration $\xi$. For each player $i \in \mathcal{I}$, $\mathcal{A}^i$ and $\mathcal{O}^i$ denote its action and local-observation spaces. These action spaces may differ because races have distinct units, production mechanisms, and technology dependencies. The transition kernel $\mathcal{T}$ describes how the players' actions change the environment state, $\Omega^i$ generates player $i$'s local observation from the complete state, and $g^A$ is the controlled player's terminal-payoff function.

The game begins with $s_0 \sim \rho_0^\xi$. Both players interact under partial observability, and we focus on the controlled player's decision process from local observations to macro-command sequences. At environment step $n$, player $i$ receives a local observation $o_n^i \sim \Omega^i(\cdot \mid s_n)$ containing only the environmental information currently visible to that player. Each player's submitted action commands are visible only to that player, while their observable effects appear in subsequent observations. For the controlled player, macro-decision points are indexed by $t$, with $n_t$ denoting the environment step of the $t$-th decision. The macro policy generates $Q_t \sim \pi(\cdot \mid o_{n_t}^A)$ from the current observation, where $Q_t = (c_{t,1}, \ldots, c_{t,\ell_t})$ is an ordered sequence of legal macro commands, $c_{t,j}$ denotes the $j$-th macro action in the $t$-th decision, and $\ell_t$ is the sequence length after action counts are expanded. The same action may occur more than once. The executor $\mu$ scans the queue in priority order and translates eligible commands into environment actions. Let $a_n^A$ and $a_n^B$ denote the environment actions executed by the controlled player and its opponent at step $n$, respectively. These actions jointly induce the state transition $s_{n+1} \sim \mathcal{T}(\cdot \mid s_n, a_n^A, a_n^B)$, and the updated state generates the players' subsequent local observations. The next decision step $n_{t+1}$ depends on the decision timer and the queue state. Given opponent policy $\pi^B$ and executor $\mu$, the macro policy $\pi$ and environment induce a game trajectory $\tau \sim P(\cdot \mid \mathcal{G}_\xi, \pi, \pi^B, \mu)$. The controlled player's expected terminal payoff is $J(\pi; \xi, \pi^B, \mu) = \mathbb{E}_\tau[g^A(\tau)]$, and the macro-level decision objective is $\max_\pi J(\pi; \xi, \pi^B, \mu)$, with the numerical definition of the terminal payoff specified in the experimental setup.

By default, a match still in progress at 1,200 game seconds (20 minutes) is recorded as a draw (`Tie`). The agent requests a decision at the start of the match and whenever 60 game seconds have elapsed since the last request. It can request a decision sooner when the queue and its waiting slot have both drained. A queue that drains before the 5-second cooldown expires triggers one request on the first eligible frame. A failed refresh on an empty queue waits for the regular timer.

**Reproduction note.** Earlier builds could miss a queue that drained during the cooldown and wait for the full interval. This release fixes that timing edge case. Record the code version and decision times when comparing runs.

## Executor

The executor comes from Sharpy, a StarCraft II bot framework built on python-sc2:

- Sharpy: [https://github.com/DrInfy/sharpy-sc2](https://github.com/DrInfy/sharpy-sc2)
- Pathfinding interface: [sc2-pathlib](https://github.com/DrInfy/sc2-pathlib)
- python-sc2: [https://github.com/BurnySc2/python-sc2](https://github.com/BurnySc2/python-sc2)

This repository includes the Python components of these libraries. Load `sc2` from the bundled `python-sc2` directory. The planner writes macro commands into the executor queue. A blocked command can wait while the executor reserves resources for it. Later affordable commands may proceed with the remaining resources. An accepted plan replaces uncommitted work. If a plan fails validation or cannot be mapped to the supported engine, the previous queue stays active. The executor can continue gathering and fighting between decisions.

## Models

Two student checkpoints were fine-tuned with SFT for K2DAgent:

- K2DAgent-Qwen3-0.6B: [https://modelscope.cn/models/yshialn/K2DAgent-Qwen3-0.6B](https://modelscope.cn/models/yshialn/K2DAgent-Qwen3-0.6B)
- K2DAgent-Qwen3-1.7B: [https://modelscope.cn/models/yshialn/K2DAgent-Qwen3-1.7B](https://modelscope.cn/models/yshialn/K2DAgent-Qwen3-1.7B)

Download either checkpoint from ModelScope and serve it with an OpenAI-compatible server. The default match launcher uses `K2DAgent-Qwen3-1.7B`. See [Setup](#setup). The checkpoint cards list Apache-2.0.

## StarCraft II and maps

K2DAgent needs a local StarCraft II installation and the maps used by the match.

### Install StarCraft II

The validated setup is **Linux x86-64, Python 3.11, StarCraft II 4.10.0 (Base75689)**. Download version **4.10** from Blizzard's [Linux packages](https://github.com/Blizzard/s2client-proto#downloads). The Linux client, maps, and replays are covered by the StarCraft II AI and Machine Learning License.

Point `SC2PATH` to the installation root. The launcher selects build 75689 explicitly, even with newer builds installed. The game must provide the corresponding data files. Other client versions have different ability mappings and fail the runtime check. Windows and macOS have not been validated for full matches.

```bash
export SC2PATH=/path/to/StarCraftII
test -x "$SC2PATH/Versions/Base75689/SC2_x64"
```

If unset, `play.sh` uses `$HOME/StarCraftII`. Use an absolute path.

### Set up game maps

1. Download the map packs from the [s2client-proto map packs](https://github.com/Blizzard/s2client-proto#downloads).
2. Create a `Maps` folder inside the StarCraft II installation directory if it does not already exist.
3. Unzip each pack into `$SC2PATH/Maps`. Official packs extract into subdirectories such as `$SC2PATH/Maps/Ladder2019Season1/` and `$SC2PATH/Maps/Melee/`. A single `.SC2Map` file may also be placed directly in `$SC2PATH/Maps`.

`--map-name` is the map file name without the `.SC2Map` suffix. The launcher searches `$SC2PATH/Maps` and one level of subdirectories. `AutomatonLE` and `KairosJunctionLE` are ladder maps from the official packs. This repository does not redistribute StarCraft II maps.

## Setup

Use Python 3.11. Install the runtime packages used by the bundled client and the agent:

```bash
conda create -n k2dagent python=3.11 -y
conda activate k2dagent
python -m pip install -r requirements.txt
python -m pip check
```

The regular match and offline tests use `requirements.txt`. For the optional retrieval and corpus tools, run `python -m pip install -r requirements-retrieval.txt`. Keep the inference server in its own environment.

The bundled `native/libexact_path.so` accelerates pathfinding on Linux x86-64. The default `K2D_NATIVE=auto` selects Python on other platforms or when the library is absent. The loader checks both source and binary hashes and rejects mismatches. To use the reference pathfinder explicitly, set `K2D_NATIVE=0`.

To rebuild after a C++ change, run the following commands on Linux x86-64 with a C++17 compiler. The build runs 512 exact comparisons before placing the library and checksums in the ignored `native/local/` directory. It leaves the release binary and release manifest untouched.

```bash
./native/build.sh
export K2D_NATIVE=local
python -B validation/check_native.py
```

Copy the example environment file and set the model endpoint:

```bash
cp .env.example .env
# edit .env, then:
set -a
source .env
set +a
# Only if authentication is required, read the key without echoing it.
# read -rs K2D_API_KEY && export K2D_API_KEY
```

`K2D_BASE_URL` is an OpenAI-compatible base URL. The default decision model is `K2DAgent-Qwen3-1.7B`. Serve that checkpoint, or `K2DAgent-Qwen3-0.6B`, so the server returns the same model name. The key is read from `K2D_API_KEY` and is omitted from match records. The endpoint must support JSON Schema responses, temperature 0, and non-thinking generation with `chat_template_kwargs.enable_thinking=false`. The launcher verifies the returned model name. For an unauthenticated local endpoint, the default key is `EMPTY`.

Example server command:

```bash
vllm serve /path/to/K2DAgent-Qwen3-1.7B --served-model-name K2DAgent-Qwen3-1.7B --port 8000
```

For 0.6B, set `K2D_MODEL=K2DAgent-Qwen3-0.6B` or pass `--decision-model K2DAgent-Qwen3-0.6B`. To select an endpoint by name, use [the model pool](API_config/README.md). Both modes write the same request receipts.

## Play a match

Run one match per process. The output directory must be new. If `--out` is omitted, the launcher creates a directory under `game_records/`.

Check the selected executor, pinned game executable, knowledge database, planner catalogs, and map without starting the game or calling the model. The check validates the file layout. Actual game build and ability IDs are checked at match start.

```bash
./play.sh --race zerg --enemy terran --map-name AutomatonLE --check-only
```

Play against the built-in AI:

```bash
./play.sh \
  --race zerg \
  --enemy terran \
  --map-name AutomatonLE \
  --difficulty Medium \
  --seed 1
```

Useful options:

| Option | Meaning |
| --- | --- |
| `--race` | `protoss`, `terran`, or `zerg` |
| `--enemy` | opponent race |
| `--map-name` | map stem under `$SC2PATH/Maps` |
| `--difficulty` | `VeryEasy` through `VeryHard` |
| `--seed` | game seed |
| `--limit` | game-time limit in seconds before a draw (default 1,200) |
| `--decision-interval` | regular decision timer in game seconds (default 60), with earlier queue-drain triggers |
| `--decision-model` | model key |
| `--variant` | `kb` (default), `graphrag` or `hipporag2` (see [optional graph retrieval](#optional-graph-retrieval)) |
| `--base-url` | OpenAI-compatible endpoint |
| `--out` | fresh output directory |
| `--check-only` | check installation and release files offline |

A finished match writes `result.json`, `identity.json`, `game.SC2Replay`, and `FINISHED.json` in the output directory. `identity.json` records the executor, both races, and the engine version.

The same entry point is available as:

```bash
python3 -B run_vs_ai.py --race protoss --enemy terran --map-name KairosJunctionLE --difficulty Easy
```

### Verify a completed match

Pass a completed output directory to both commands. The audit checks the replay, match identity, engine receipts, orders and model requests. The planner replay reconstructs prompts and accepted queues from the bundled snapshot, recorded responses and any external graph evidence. Neither command needs an inference server.

```bash
python -B validation/audit.py /path/to/match
python -B validation/replay_planner.py /path/to/match
```

Match outputs contain observations, prompts, replies and replays. Keep them outside published archives. The default `game_records/` directory is ignored by Git.

## Optional graph retrieval

Use `--variant kb` (default), `--variant graphrag`, or `--variant hipporag2` with the same match launcher. All three variants use the same three decision calls, queue validation, matchup-specific executor and game settings. Only the knowledge provider changes.

| Variant | Evidence supplied to the planner |
| --- | --- |
| `graphrag` | [GraphRAG 2.7.0](https://github.com/microsoft/graphrag) local search over a supplied graph. Leiden communities, generated reports, entity matching and directed relationships share the context with cited text. Observed enemies and proposed tasks can seed their respective queries. |
| `hipporag2` | [HippoRAG 2](https://github.com/OSU-NLP-Group/HippoRAG/tree/d5c8329422e0a0b834a15874545cb6a74b4f9b26) over supplied triples and passages. The decision model also filters candidate triples. Upstream Personalized PageRank ranks passages, with dense retrieval when filtering yields no facts. |

Each worker uses the existing SC2 database and BM25 text corpus. Only entity properties included in retrieved evidence can contribute to cost, supply and prerequisite calculations. The graph workers have no access to the action queue. Their embedding calls, report generation and HippoRAG filtering are separate from the three decision calls counted in match receipts.

### Export once in the game environment

Run from the repository root. Use a fresh directory outside the repository for generated files. The graph extensions ship as source only. They require no changes to the KB environment.

```bash
export GRAPH_HOME="$HOME/.cache/k2d/graphs"
python -B -m SC2_Agent.passive.retrieval.graph_rag.export --out "$GRAPH_HOME/source.json"
```

### Build and serve one backend

Use a separate Python environment per retrieval library. The example assumes Python 3.11, a locally available decision model tokenizer, and OpenAI-compatible endpoints. Set `VARIANT=hipporag2` to use the other backend. Keep the embedding URL stable between building and serving.

```bash
export VARIANT=graphrag
export TOKENIZER=/path/to/decision-model/tokenizer.json
export K2D_EMBED_BASE_URL=http://127.0.0.1:8100/v1
python3.11 -m venv "$GRAPH_HOME/venv-$VARIANT"
WORKER="$GRAPH_HOME/venv-$VARIANT/bin/python"
"$WORKER" -m pip install -r "requirements-$VARIANT.txt"

# GraphRAG uses a report model during indexing.
export K2D_REPORT_BASE_URL=http://127.0.0.1:8200/v1
export K2D_REPORT_MODEL=Qwen3-14B

# HippoRAG 2 uses the same served model as the game for online filtering.
export K2D_FILTER_BASE_URL="$K2D_BASE_URL"
export K2D_FILTER_MODEL="${K2D_MODEL:-K2DAgent-Qwen3-1.7B}"

"$WORKER" -B tools/graph_retrieval.py build --variant "$VARIANT" \
  --tokenizer "$TOKENIZER" --source "$GRAPH_HOME/source.json" --index "$GRAPH_HOME/$VARIANT"
"$WORKER" -B tools/graph_retrieval.py serve --variant "$VARIANT" \
  --tokenizer "$TOKENIZER" --index "$GRAPH_HOME/$VARIANT"
```

The embedding endpoint must serve `Qwen3-Embedding-8B` with 4096 dimensions. The report model must support JSON objects. Set `K2D_EMBED_API_KEY`, `K2D_REPORT_API_KEY` and `K2D_FILTER_API_KEY` in the worker environment when needed. For a named model pool, specify the filter endpoint and its served model name directly.

The build command creates a new index directory. Repeat `--tokenizer` at build time for a shared index whose source spans fit all supplied tokenizers. GraphRAG uses the first tokenizer for report input budgeting. At serve time, use one decision tokenizer. Defaults for development, enemy and ordering context budgets are 1144/850/836 tokens for GraphRAG and 1419/429/800 for HippoRAG 2. Override them with `--budgets DEV ENEMY ORDER`. Workers bind to loopback on ports 8320 and 8321 respectively. For a custom port, pair the worker's `--port` with `K2D_RETRIEVAL_PORT` in the game environment.

### Run in the original game environment

Keep the selected worker running and launch a match from a second terminal with the regular SC2 and decision endpoint settings.

```bash
./play.sh --variant graphrag --race zerg --enemy terran --map-name AutomatonLE
# With the HippoRAG 2 worker running instead
./play.sh --variant hipporag2 --race zerg --enemy terran --map-name AutomatonLE
```

`--check-only` stays offline. A real launch verifies the local worker, source snapshot and variant before starting the game. A changed worker identity or failed retrieval stops the run. Offline planner replay uses recorded graph evidence and verifies the queries, ordering calculations, decision prompts and accepted queues without rerunning external retrieval.

## Layout

| Path | Contents |
| --- | --- |
| `play.sh`, `run_vs_ai.py` | match launcher |
| `SC2_Agent/passive/` | three-stage planner and knowledge lookup |
| `data_sc2_260901/` | knowledge snapshot derived from Liquipedia text |
| `rag_store/` | retrieval indexes |
| `SC2_Agent/passive/retrieval/graph_rag/`, `tools/graph_retrieval.py` | optional graph providers, export, indexing and local search |
| `sharpy/`, `python-sc2/` | bundled executor libraries |
| `executors/` | executor modules |
| `k2d_agent.py`, `k2d_support.py`, `k2d_transport.py` | match bridge, executor binding, and model transport |
| `LICENSE`, `NOTICE` | project license and third-party notices |
| `provenance/manifest.json` | file hashes for the bundled executor and planner snapshot |
| `game_records/` | match output |

## Tests

The offline tests do not start StarCraft II or call a model:

```bash
python3 -B -m pytest -q tests
python3 -B validation/check_native.py
```

### Release maintenance

The planner snapshot uses tracked source files from an allowlist and excludes game records, private configuration, build products and owner metadata. Run `python -B tools/package_planner.py` from a reviewed Git checkout after staging any new planner files. Use `python -B tools/package_planner.py --check` to verify a Git checkout without writing files. Review and commit the updated snapshot and manifest together. Repacking leaves the separate executor and knowledge checksums unchanged. Run the offline tests again before publishing.

## References

- Eric A. Hansen, Daniel S. Bernstein, and Shlomo Zilberstein. 2004. Dynamic Programming for Partially Observable Stochastic Games. In *Proceedings of the Nineteenth National Conference on Artificial Intelligence*, pages 709-715. [https://cdn.aaai.org/AAAI/2004/AAAI04-112.pdf](https://cdn.aaai.org/AAAI/2004/AAAI04-112.pdf)
- Oriol Vinyals et al. 2019. Grandmaster level in StarCraft II using multi-agent reinforcement learning. *Nature* 575, 350-354. [https://doi.org/10.1038/s41586-019-1724-z](https://doi.org/10.1038/s41586-019-1724-z)
- Sharpy: [https://github.com/DrInfy/sharpy-sc2](https://github.com/DrInfy/sharpy-sc2)
- K2DAgent-Qwen3-0.6B: [https://modelscope.cn/models/yshialn/K2DAgent-Qwen3-0.6B](https://modelscope.cn/models/yshialn/K2DAgent-Qwen3-0.6B)
- K2DAgent-Qwen3-1.7B: [https://modelscope.cn/models/yshialn/K2DAgent-Qwen3-1.7B](https://modelscope.cn/models/yshialn/K2DAgent-Qwen3-1.7B)
- Liquipedia StarCraft II. Unit, building, and upgrade notes in `data_sc2_260901/` are derived from Liquipedia and remain under CC BY-SA 3.0. [https://liquipedia.net/starcraft2/](https://liquipedia.net/starcraft2/) [https://creativecommons.org/licenses/by-sa/3.0/](https://creativecommons.org/licenses/by-sa/3.0/)

See [LICENSE](LICENSE) and [NOTICE](NOTICE) for the project license and third-party terms.

StarCraft II is a trademark of Blizzard Entertainment, Inc. This project is not affiliated with or endorsed by Blizzard Entertainment.
