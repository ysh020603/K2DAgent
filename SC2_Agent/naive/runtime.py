"""Race-service-guided, periodically replanned StarCraft II macro bot.

One LLM call produces a public reason and a complete ordered list of canonical
names.  Each accepted response atomically replaces local work that has not yet
been committed to the SC2 simulation.  Producer/worker selection is entirely
deterministic and owned by the execution layer.
"""

from __future__ import annotations

import json
import logging
import os
import time as _wall_time
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from sc2.data import Race

from sharpy.interfaces import IZoneManager
from sharpy.knowledges import KnowledgeBot
from sharpy.managers.core import ManagerBase
from sharpy.managers.extensions.build_detector import BuildDetector
from sharpy.plans import BuildOrder
from API_Tools.llm_caller import call_openai_detailed_nonempty
from SC2_Agent.naive.data_tools import (
    ActionCandidate,
    action_candidates_for_entity,
    canonical_race_entity_name,
    normalize_race,
    race_prompt_context,
    race_unit_names,
    race_upgrade_names,
)
from SC2_Agent.naive.decision_agent import (
    MacroDecision,
    build_decision_messages,
    parse_decision_response,
)
from SC2_Agent.naive.execution.scheduler import ExecutionScheduler
from SC2_Agent.naive.model_settings import timeout_for_model
from SC2_Agent.naive.race_scripts import (
    automation_context_for_race,
    create_race_plan,
    race_script_module_name,
)

logger = logging.getLogger("UniversalLLMBot")

NAIVE_DECISION_AGENT_MODE = "naive"
SUPPORTED_DECISION_AGENT_MODES = {NAIVE_DECISION_AGENT_MODE}
DEFAULT_MODEL_KEY = "DeepSeek-V4-flash"
DECISION_MAX_TOKENS = 8192


class UniversalLLMBot(KnowledgeBot):
    """Single-decision-agent macro runtime."""

    DEFAULT_DECISION_INTERVAL_SECONDS: float = 60.0
    MIN_RETRIGGER_SECONDS: float = 5.0
    WAIT_ABANDON_SECONDS: float = 60.0

    zone_manager: IZoneManager

    def __init__(
        self,
        race_name: str = "terran",
        record_dir: str = "",
        *,
        decision_model_key: str = DEFAULT_MODEL_KEY,
        decision_agent_mode: str = NAIVE_DECISION_AGENT_MODE,
        decision_interval_seconds: float = DEFAULT_DECISION_INTERVAL_SECONDS,
    ):
        super().__init__("Universal LLM Bot")
        self.race_name = normalize_race(race_name)
        self.record_dir = record_dir.strip()
        self.decision_model_key = decision_model_key.strip()
        self.decision_agent_mode = str(decision_agent_mode).strip().lower()
        self.decision_interval_seconds = max(1.0, float(decision_interval_seconds))
        self.race_automation_context: str = ""
        self.context_enemy_race: str = ""

        self.scheduler: Optional[ExecutionScheduler] = None
        self._last_decision_time = -self.decision_interval_seconds
        self._decision_cycle_count = 0
        self._accepted_queue_count = 0
        self._queue_had_work_since_decision = False
        self._llm_call_records: List[Dict[str, Any]] = []
        self._llm_call_seq = 0
        if self.record_dir:
            self.llm_observation_recorder.output_folder = self.record_dir

    def configure_managers(self) -> Optional[List[ManagerBase]]:
        return [BuildDetector()]

    async def on_start(self):
        if self.decision_agent_mode not in SUPPORTED_DECISION_AGENT_MODES:
            raise ValueError(
                f"Unsupported decision agent mode {self.decision_agent_mode!r}; "
                f"expected one of {sorted(SUPPORTED_DECISION_AGENT_MODES)}."
            )
        self.decision_interval_seconds = max(1.0, float(self.decision_interval_seconds))
        self._last_decision_time = -self.decision_interval_seconds
        self._load_race_runtime_context()
        await super().on_start()
        self.zone_manager = self.knowledge.get_required_manager(IZoneManager)
        self.llm_observation_recorder.interval_seconds = self.decision_interval_seconds
        if self.record_dir:
            self.llm_observation_recorder.output_folder = self.record_dir

    async def on_end(self, game_result):
        try:
            await super().on_end(game_result)
        finally:
            self._flush_llm_call_log()

    async def pre_step_execute(self):
        if self.scheduler is None:
            return

        now = float(self.time)
        drained = self.scheduler.is_drained()
        trigger_reason = self._decision_trigger(now=now, drained=drained)

        if trigger_reason is None:
            return

        # Consume a drained queue once. If a refresh fails while work is
        # still pending, the old queue remains eligible when it drains.
        if drained:
            self._queue_had_work_since_decision = False
        self._last_decision_time = now
        self._run_decision_pipeline_blocking(trigger_reason=trigger_reason)

    def _decision_trigger(self, *, now: float, drained: bool) -> Optional[str]:
        since = now - self._last_decision_time
        if self._decision_cycle_count == 0:
            return "initial_decision"
        if since >= self.decision_interval_seconds:
            return "interval_elapsed"
        if (
            self._queue_had_work_since_decision
            and drained
            and since >= self.MIN_RETRIGGER_SECONDS
        ):
            return "queue_drained"
        return None

    def _enemy_race_name(self) -> str:
        race = getattr(self, "enemy_race", None)
        if race is None:
            race = getattr(getattr(self, "ai", None), "enemy_race", None)
        if isinstance(race, Race):
            if race in (Race.Terran, Race.Protoss, Race.Zerg):
                return race.name.lower()
            raise ValueError(f"Unsupported enemy race: {race.name}")
        race_name = str(race or "").split(".")[-1].strip().lower()
        if race_name not in {"terran", "protoss", "zerg"}:
            raise ValueError(f"Unsupported enemy race: {race!r}")
        return race_name

    def _load_race_runtime_context(self) -> None:
        module_name = race_script_module_name(self.race_name)
        self.race_automation_context = automation_context_for_race(self.race_name)
        self.context_enemy_race = self._enemy_race_name()
        self._llm_infer_emit(
            f">>> RACE RUNTIME: {self.race_name} loaded from {module_name} "
            f"vs {self.context_enemy_race}"
        )

    def _postprocess_decision_names(
        self, valid_names: List[str]
    ) -> Tuple[List[str], Dict[str, Any]]:
        """Optional queue preflight hook; the public naive bot is an identity."""
        return list(valid_names), {}

    def _run_decision_pipeline_blocking(self, *, trigger_reason: str) -> None:
        assert self.scheduler is not None
        game_time = float(self.time)
        started = _wall_time.monotonic()
        self._decision_cycle_count += 1
        old_names = self.scheduler.uncommitted_canonical_names()
        raw_response = ""
        api_result: Dict[str, Any] = {}
        messages: List[Dict[str, str]] = []
        parsed: Optional[MacroDecision] = None
        call_attempts: List[
            Tuple[
                List[Dict[str, str]],
                str,
                Dict[str, Any],
                Optional[MacroDecision],
            ]
        ] = []

        record: Dict[str, Any] = {
            "schema_version": 2,
            "decision_agent_mode": self.decision_agent_mode,
            "cycle": self._decision_cycle_count,
            "game_time": round(game_time, 2),
            "trigger_reason": trigger_reason,
            "decision_interval_seconds": self.decision_interval_seconds,
            "race_runtime": {
                "race": self.race_name,
                "module": race_script_module_name(self.race_name),
            },
            "old_uncommitted_canonical_names": list(old_names),
        }
        self._llm_infer_emit(
            f">>> DECISION START cycle={self._decision_cycle_count} "
            f"trigger={trigger_reason} game_time={game_time:.1f}s"
        )
        self._llm_infer_emit(
            "    OLD UNCOMMITTED CANONICAL NAMES: "
            + json.dumps(old_names, ensure_ascii=False)
        )

        try:
            obs_text, obs_snapshot = self._capture_observation_bundle()
            record["observation_at_this_moment"] = obs_text
            record["observation_structured"] = obs_snapshot
            messages = build_decision_messages(
                race=self.race_name,
                obs_text=obs_text,
                unfinished_canonical_names=old_names,
                canonical_unit_names=race_unit_names(self.race_name),
                canonical_upgrade_names=race_upgrade_names(self.race_name),
                race_context=race_prompt_context(self.race_name),
                race_automation_context=self.race_automation_context,
                decision_cycle=self._decision_cycle_count,
                trigger_reason=trigger_reason,
                game_time_seconds=game_time,
                decision_interval_seconds=self.decision_interval_seconds,
                enemy_race=self.context_enemy_race,
            )
            for contract_attempt in range(2):
                request_messages = list(messages)
                api_result = call_openai_detailed_nonempty(
                    messages=request_messages,
                    model_key=self.decision_model_key,
                    max_tokens=DECISION_MAX_TOKENS,
                    timeout=timeout_for_model(self.decision_model_key),
                )
                raw_response = str(api_result.get("content") or "")
                parsed = parse_decision_response(raw_response)
                call_attempts.append(
                    (request_messages, raw_response, dict(api_result), parsed)
                )
                if parsed is not None:
                    break
                if contract_attempt < 1:
                    if raw_response:
                        messages.append(
                            {"role": "assistant", "content": raw_response}
                        )
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "ORDER_CONTRACT_ERROR: return one corrected JSON object now. "
                                "ordered_names must contain at least one non-empty exact "
                                "canonical name. Repeat trainable units to express quantity; do not "
                                "explain the correction outside JSON."
                            ),
                        }
                    )
            if parsed is None:
                record["error"] = "invalid_decision_response_keep_old_queue"
                record["decision"] = {
                    "raw_response": raw_response,
                    "transport_attempts": api_result.get("transport_attempts", []),
                }
                self._llm_infer_emit(
                    "    DECISION INVALID: old uncommitted queue remains active"
                )
                return
            if parsed.response_repaired:
                record["decision_response_repaired"] = True
            if parsed.names_truncated:
                record["decision_ordered_names_truncated_to"] = len(
                    parsed.ordered_names
                )

            valid_names: List[str] = []
            dropped_unknown: List[str] = []
            for name in parsed.ordered_names:
                canonical_name = canonical_race_entity_name(self.race_name, name)
                if canonical_name is None:
                    dropped_unknown.append(name)
                else:
                    valid_names.append(canonical_name)

            valid_names, decision_preflight = self._postprocess_decision_names(
                valid_names
            )
            if decision_preflight:
                record["decision_preflight"] = decision_preflight

            mapped: List[Tuple[str, ActionCandidate, Tuple[ActionCandidate, ...]]] = []
            dropped_unmapped: List[str] = []
            for name in valid_names:
                candidates = self._action_candidates_for_entity(name)
                if candidates:
                    mapped.append((name, candidates[0], tuple(candidates[1:])))
                else:
                    dropped_unmapped.append(name)

            if parsed.ordered_names and not mapped:
                record["error"] = "no_valid_mapped_tasks_keep_old_queue"
                record["decision"] = {
                    "reason": parsed.reason,
                    "raw_response": raw_response,
                    "ordered_names": parsed.ordered_names,
                    "dropped_unknown_names": dropped_unknown,
                    "dropped_unmapped_names": dropped_unmapped,
                }
                self._llm_infer_emit(
                    "    DECISION MAPPING EMPTY: old uncommitted queue remains active"
                )
                return
            self._accepted_queue_count += 1
            queue_id = self._accepted_queue_count
            replaced_names = self.scheduler.replace_uncommitted_queue(
                mapped,
                queue_id=queue_id,
            )
            new_names = [name for name, _action, _alternatives in mapped]
            carried, discarded, introduced = self._queue_transition(
                replaced_names,
                new_names,
            )
            self._queue_had_work_since_decision = bool(new_names)
            record["queue_id"] = queue_id
            record["decision"] = {
                "reason": parsed.reason,
                "raw_response": raw_response,
                "ordered_names": parsed.ordered_names,
                "accepted_ordered_names": new_names,
                "dropped_unknown_names": dropped_unknown,
                "dropped_unmapped_names": dropped_unmapped,
                "mapped_actions": [
                    {
                        "canonical_name": name,
                        "action": action.ability_name,
                        "execution_mode": action.execution_mode,
                        "alternative_actions": [
                            alternative.ability_name for alternative in alternatives
                        ],
                    }
                    for name, action, alternatives in mapped
                ],
            }
            record["queue_transition"] = {
                "new_queue_id": queue_id,
                "carried_forward_names": carried,
                "discarded_old_names": discarded,
                "newly_introduced_names": introduced,
            }
            record["new_queue"] = {
                "queue_id": queue_id,
                "canonical_names": new_names,
            }
            record["all_uncommitted_canonical_names_after"] = (
                self.scheduler.uncommitted_canonical_names()
            )
            record["committed_work_untouched"] = True
            self._llm_infer_emit(f"    DECISION REASON: {parsed.reason}")
            self._llm_infer_emit(
                "    NEW QUEUE: " + json.dumps(new_names, ensure_ascii=False)
            )
            self._llm_infer_emit(
                "    DISCARDED OLD: " + json.dumps(discarded, ensure_ascii=False)
            )
        except Exception as exc:
            record["error"] = repr(exc)
            logger.warning("[UniversalLLMBot] decision pipeline failed: %s", exc)
            self._llm_infer_emit(
                f"    DECISION EXCEPTION: {exc!r}; old uncommitted queue remains active"
            )
        finally:
            for attempt_messages, attempt_output, attempt_result, attempt_decision in call_attempts:
                self._record_llm_call(
                    messages=attempt_messages,
                    output=attempt_output,
                    llm_result=attempt_result,
                    decision=attempt_decision,
                )
            record["wall_elapsed_seconds"] = round(
                _wall_time.monotonic() - started,
                3,
            )
            self._record_llm_interaction(record)
            self._llm_infer_emit(
                f"<<< DECISION END elapsed={record['wall_elapsed_seconds']:.2f}s"
            )

    @staticmethod
    def _queue_transition(
        old_names: List[str],
        new_names: List[str],
    ) -> Tuple[List[str], List[str], List[str]]:
        new_remaining = Counter(new_names)
        carried: List[str] = []
        discarded: List[str] = []
        for name in old_names:
            if new_remaining[name] > 0:
                carried.append(name)
                new_remaining[name] -= 1
            else:
                discarded.append(name)

        old_remaining = Counter(old_names)
        introduced: List[str] = []
        for name in new_names:
            if old_remaining[name] > 0:
                old_remaining[name] -= 1
            else:
                introduced.append(name)
        return carried, discarded, introduced

    def _action_candidates_for_entity(self, entity_name: str) -> List[ActionCandidate]:
        try:
            return action_candidates_for_entity(self.race_name, entity_name)
        except Exception as exc:
            logger.debug("action candidate lookup failed for %s: %s", entity_name, exc)
            return []

    def _capture_observation_bundle(self) -> Tuple[str, Optional[Dict[str, Any]]]:
        recorder = getattr(self, "llm_observation_recorder", None)
        if recorder is None:
            return "(LLMObservationRecorder unavailable)", None
        try:
            snapshot = recorder._build_snapshot()
            from SC2_Agent.naive.combat_observation import automated_attack_view
            attack_view = automated_attack_view(self)
            snapshot.setdefault("combat", {})["automated_attack_selection"] = attack_view
            text = recorder._generate_english_text_obs(snapshot)
            text += "\n[Automated attack eligibility]\n" + json.dumps(attack_view, ensure_ascii=False)
            return text, snapshot
        except Exception as exc:
            logger.warning("[UniversalLLMBot] failed to build observation: %s", exc)
            return "(observation unavailable)", None

    def _record_llm_call(
        self,
        *,
        messages: List[Dict[str, str]],
        output: str,
        llm_result: Dict[str, Any],
        decision: Optional[MacroDecision],
    ) -> None:
        self._llm_call_seq += 1
        self._llm_call_records.append(
            {
                "seq": self._llm_call_seq,
                "game_time": round(float(getattr(self, "time", 0.0)), 2),
                "decision_cycle": self._decision_cycle_count,
                "agent": "macro_decision",
                "decision_agent_mode": self.decision_agent_mode,
                "model_key": llm_result.get("model_key") or self.decision_model_key,
                "configured_model_key": self.decision_model_key,
                "model": llm_result.get("model", ""),
                "is_reasoning": llm_result.get("is_reasoning"),
                "prompt": list(messages),
                "output": output,
                "decision_reason": decision.reason if decision else "",
                "ordered_names": decision.ordered_names if decision else [],
                "provider_reasoning": llm_result.get("reasoning", "") or "",
                "reasoning_source": llm_result.get("reasoning_source", "none") or "none",
                "reasoning_extract_mode": llm_result.get(
                    "reasoning_extract_mode",
                    "none",
                ),
                "raw_content": llm_result.get("raw_content", "") or "",
                "transport_attempts": llm_result.get("transport_attempts", []),
                "empty_content_retries": int(
                    llm_result.get("empty_content_retries") or 0
                ),
                "error": llm_result.get("error", "") or "",
            }
        )
        self._flush_llm_call_log()

    def _llm_call_log_path(self) -> Optional[str]:
        recorder = getattr(self, "llm_observation_recorder", None)
        if recorder is None:
            return None
        try:
            base = recorder._resolve_output_path()
        except Exception:
            return None
        root, _ext = os.path.splitext(base)
        return root + ".llm_calls.json"

    def _flush_llm_call_log(self) -> None:
        path = self._llm_call_log_path()
        if not path:
            return
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(
                    {
                        "match": os.path.basename(path)[: -len(".llm_calls.json")],
                        "llm_call_count": len(self._llm_call_records),
                        "calls": self._llm_call_records,
                    },
                    handle,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception as exc:
            logger.debug("failed to flush llm_calls log: %s", exc)

    def _record_llm_interaction(self, record: Dict[str, Any]) -> None:
        recorder = getattr(self, "llm_observation_recorder", None)
        append = getattr(recorder, "record_llm_interaction", None)
        if append is None:
            return
        try:
            append(record)
        except Exception as exc:
            logger.warning("failed to record LLM interaction: %s", exc)

    def _llm_infer_emit(self, message: str) -> None:
        line = f"[UniversalLLMBot][LLM-INFER] {message}"
        try:
            self.knowledge.print(line, stats=False)
            return
        except Exception:
            pass
        try:
            from sc2.main import logger as loguru_logger

            loguru_logger.patch(
                lambda record: record.update(name="sharpy.universal_llm_bot")
            ).opt(depth=1).info(line)
        except Exception:
            logger.info("%s", line)

    async def create_plan(self) -> BuildOrder:
        self.scheduler = ExecutionScheduler(
            wait_abandon_sec=self.WAIT_ABANDON_SECONDS,
        )
        race_plan = create_race_plan(self.race_name)
        self._llm_infer_emit(
            f"    [RaceServices] loaded from {race_script_module_name(self.race_name)}"
        )
        return BuildOrder([self.scheduler, race_plan])


class LadderBot(UniversalLLMBot):
    def my_race(self):
        return {
            "terran": Race.Terran,
            "zerg": Race.Zerg,
            "protoss": Race.Protoss,
            "random": Race.Random,
        }.get(self.race_name, Race.Terran)
