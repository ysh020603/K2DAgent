"""Runtime for passive knowledge and plain JSON decisions."""

from __future__ import annotations

import json
import logging
import time as _wall_time
from collections import defaultdict
from typing import Any, Dict, List

from .memory import ObservationMemory
from .knowledge import make_provider
from SC2_Agent.naive.knowledge_tools import (
    canonical_race_entity_name,
    race_prompt_context,
    race_unit_names,
    race_upgrade_names,
)
from SC2_Agent.naive.runtime import DEFAULT_MODEL_KEY, UniversalLLMBot

from .runner import PassiveRunner, Outcome


logger = logging.getLogger("PassiveBot")


class PassiveBot(UniversalLLMBot):
    """Run the fixed passive knowledge decision protocol."""

    def __init__(
        self,
        race_name: str = "terran",
        record_dir: str = "",
        *,
        dataagent_variant: str,
        decision_model_key: str = DEFAULT_MODEL_KEY,
        **kwargs: Any,
    ) -> None:
        kwargs.pop("decision_agent_mode", None)
        super().__init__(
            race_name=race_name,
            record_dir=record_dir,
            decision_model_key=decision_model_key,
            decision_agent_mode="naive",
            **kwargs,
        )
        self.dataagent_variant = str(dataagent_variant)
        self._integrated_memory = ObservationMemory()
        self._integrated_backend = self._create_backend()
        self._previous_integrated_plan: Dict[str, Any] = {}
        self._integrated_cycle_status: List[str] = []
        self.name = (
            "Universal LLM Integrated KB Agent"
            if self.dataagent_variant == "knowledge_database"
            else "Universal LLM Integrated Recall Agent"
        )

    def _create_backend(self) -> Any:
        return make_provider(self.dataagent_variant)

    def _create_runner(self) -> PassiveRunner:
        """Factory hook used by peer protocols without changing this legacy runner."""
        return PassiveRunner(
            backend=self._integrated_backend,
            model_key=self.decision_model_key,
            variant=self.dataagent_variant,
        )

    def _visible_enemy_details(self) -> List[Dict[str, Any]]:
        grouped: Dict[str, List[float]] = defaultdict(list)
        for collection_name in ("enemy_structures", "enemy_units"):
            collection = getattr(self, collection_name, None)
            if collection is None:
                continue
            try:
                iterable = list(collection)
            except Exception:
                continue
            for unit in iterable:
                type_id = getattr(unit, "type_id", None)
                name = getattr(type_id, "name", None) or str(type_id or "")
                if not name:
                    continue
                try:
                    progress = float(getattr(unit, "build_progress", 1.0) or 0.0)
                except (TypeError, ValueError):
                    progress = 1.0
                grouped[str(name)].append(progress)
        return [
            {
                "name": name,
                "count": len(values),
                "min_build_progress": min(values),
                "max_build_progress": max(values),
            }
            for name, values in sorted(grouped.items())
        ][:24]

    def _record_integrated_calls(self, calls: List[Dict[str, Any]]) -> None:
        for call in calls:
            self._llm_call_seq += 1
            self._llm_call_records.append(
                {
                    "seq": self._llm_call_seq,
                    "game_time": round(float(getattr(self, "time", 0.0)), 2),
                    "decision_cycle": self._decision_cycle_count,
                    "agent": "integrated_dataagent",
                    "dataagent_variant": self.dataagent_variant,
                    "phase": call.get("phase"),
                    "model_key": call.get("model_key") or self.decision_model_key,
                    "model": call.get("model") or "",
                    "is_reasoning": call.get("is_reasoning"),
                    "prompt": call.get("messages") or [],
                    "output": call.get("output") or "",
                    "usage": call.get("usage") or {},
                    "token_budget": call.get("token_budget") or {},
                    "json_valid": call.get("json_valid"),
                    "validation_error": call.get("validation_error"),
                    "name_validation": call.get("name_validation"),
                    "quantity_expansion": call.get("quantity_expansion"),
                    "attempt": call.get("attempt", 1),
                    "native_tool_call_count": int(call.get("native_tool_call_count") or 0),
                    "finish_reason": call.get("finish_reason") or "",
                    "provider_reasoning": call.get("provider_reasoning") or "",
                    "transport_attempts": list(call.get("transport_attempts") or []),
                    "empty_content_retries": int(call.get("empty_content_retries") or 0),
                    "error": call.get("error") or "",
                    "wall_elapsed_seconds": call.get("wall_elapsed_seconds"),
                    "max_tokens": call.get("max_tokens", 8192),
                    "native_tools_used": False,
                    "tool_choice_mode": call.get("tool_choice_mode") or "",
                    "tool_choice_requested": call.get("tool_choice_requested") or "",
                    "tool_choice_effective": call.get("tool_choice_effective") or "",
                }
            )
        self._flush_llm_call_log()

    def _run_decision_pipeline_blocking(self, *, trigger_reason: str) -> None:
        assert self.scheduler is not None
        game_time = float(self.time)
        started = _wall_time.monotonic()
        self._decision_cycle_count += 1
        old_names = self.scheduler.uncommitted_canonical_names()
        outcome = Outcome(status="failed", errors=["not_started"])
        record: Dict[str, Any] = {
            "schema_version": 2,
            "trigger_reason": "integrated_dataagent_decision",
            "decision_event_trigger": trigger_reason,
            "cycle": self._decision_cycle_count,
            "game_time": round(game_time, 2),
            "decision_interval_seconds": self.decision_interval_seconds,
            "dataagent_variant": self.dataagent_variant,
            "decision_protocol": "passive_json_v1",
            "old_uncommitted_canonical_names": list(old_names),
        }
        self._llm_infer_emit(
            f">>> INTEGRATED DECISION START variant={self.dataagent_variant} "
            f"cycle={self._decision_cycle_count} trigger={trigger_reason} "
            f"game_time={game_time:.1f}s"
        )
        try:
            observation_text, snapshot = super()._capture_observation_bundle()
            memory_packet = self._integrated_memory.update(
                snapshot,
                visible_enemy=self._visible_enemy_details(),
            )
            memory_packet.update(
                {
                    "own_race": self.race_name,
                    "enemy_race": self.context_enemy_race,
                    "dataagent_variant": self.dataagent_variant,
                    "uncommitted_macro_queue": list(old_names)[:24],
                    "execution_feedback": [
                        {"name": action.canonical_name, "state": action.state, "note": action.note,
                         "wait_since": action.wait_start_time}
                        for action in self.scheduler.all_planned_actions()
                        if action.state in {"WAITING", "PENDING"}
                    ][:8],
                }
            )
            self._integrated_backend.bind(memory_packet)
            runner = self._create_runner()
            outcome = runner.run(
                memory_packet,
                observation_text=observation_text,
                old_uncommitted_names=list(old_names),
                race=self.race_name,
                enemy_race=self.context_enemy_race,
                race_context=race_prompt_context(self.race_name),
                race_automation_context=self.race_automation_context,
                canonical_unit_names=race_unit_names(self.race_name),
                canonical_upgrade_names=race_upgrade_names(self.race_name),
                decision_cycle=self._decision_cycle_count,
                trigger_reason=trigger_reason,
                decision_interval_seconds=self.decision_interval_seconds,
            )
            self._record_integrated_calls(outcome.api_calls)
            self._integrated_cycle_status.append(outcome.status)
            record.update(
                {
                    "observation_structured": memory_packet,
                    "dataagent_status": outcome.status,
                    "dataagent_rounds": outcome.rounds,
                    "dataagent_errors": outcome.errors,
                    "dataagent_pipeline_attempts": list(
                        getattr(outcome, "pipeline_attempts", [])
                    ),
                    "working_task_list": outcome.working_plan,
                    "final_validation": outcome.validation,
                    "knowledge_preparations": outcome.tool_results,
                }
            )
            if outcome.status == "failed" or not outcome.ordered_names:
                record["error"] = "integrated_decision_failed_keep_old_queue"
                self._llm_infer_emit(
                    "    INTEGRATED DECISION INVALID: old uncommitted queue remains active"
                )
                return

            valid_names: List[str] = []
            dropped_unknown: List[str] = []
            for raw_name in outcome.ordered_names:
                canonical = canonical_race_entity_name(self.race_name, raw_name)
                if canonical is None:
                    dropped_unknown.append(raw_name)
                else:
                    valid_names.append(canonical)
            if dropped_unknown or valid_names != outcome.ordered_names:
                record["error"] = "integrated_final_order_not_canonical_keep_old_queue"
                record["dropped_unknown_names"] = dropped_unknown
                return

            mapped = []
            dropped_unmapped: List[str] = []
            for name in valid_names:
                candidates = self._action_candidates_for_entity(name)
                if candidates:
                    mapped.append((name, candidates[0], tuple(candidates[1:])))
                else:
                    dropped_unmapped.append(name)
            if dropped_unmapped or not mapped:
                record["error"] = "integrated_final_order_unmapped_keep_old_queue"
                record["dropped_unmapped_names"] = dropped_unmapped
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
            self._previous_integrated_plan = {
                "working_plan_summary": outcome.working_plan.get("plan_summary"),
                "working_tasks": outcome.working_plan.get("tasks"),
                "validated_ref": outcome.validation.get("ref"),
                "ordered_names": new_names,
            }
            record["queue_id"] = queue_id
            record["decision"] = {
                "reason": outcome.reason,
                "ordered_names": outcome.ordered_names,
                "accepted_ordered_names": new_names,
                "mapped_actions": [
                    {
                        "canonical_name": name,
                        "action": action.ability_name,
                        "execution_mode": action.execution_mode,
                        "alternative_actions": [item.ability_name for item in alternatives],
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
            record["committed_work_untouched"] = True
            self._llm_infer_emit(f"    INTEGRATED REASON: {outcome.reason}")
            self._llm_infer_emit(
                "    NEW QUEUE: " + json.dumps(new_names, ensure_ascii=False)
            )
        except Exception as exc:
            record["error"] = repr(exc)
            logger.warning("[PassiveBot] decision failed: %s", exc)
            self._llm_infer_emit(
                f"    INTEGRATED EXCEPTION: {exc!r}; old queue remains active"
            )
        finally:
            record["wall_elapsed_seconds"] = round(_wall_time.monotonic() - started, 3)
            self._record_llm_interaction(record)
            self._llm_infer_emit(
                f"<<< INTEGRATED DECISION END status={outcome.status} "
                f"elapsed={record['wall_elapsed_seconds']:.2f}s"
            )


__all__ = ["PassiveBot"]


class BatchedKnowledgeBot(PassiveBot):
    def __init__(self, race_name="terran", record_dir="", *, dataagent_variant="kb", **kwargs):
        super().__init__(race_name=race_name,record_dir=record_dir,dataagent_variant=dataagent_variant,**kwargs)
class BatchedRecallBot(PassiveBot):
    def __init__(self, race_name="terran", record_dir="", **kwargs):
        super().__init__(race_name=race_name,record_dir=record_dir,dataagent_variant="recall",**kwargs)
class BatchedBM25Bot(PassiveBot):
    def __init__(self, race_name="terran", record_dir="", **kwargs):
        super().__init__(race_name=race_name,record_dir=record_dir,dataagent_variant="bm25",**kwargs)
class BatchedDenseBot(PassiveBot):
    def __init__(self, race_name="terran", record_dir="", **kwargs):
        super().__init__(race_name=race_name,record_dir=record_dir,dataagent_variant="dense",**kwargs)
class BatchedHybridBot(PassiveBot):
    def __init__(self, race_name="terran", record_dir="", **kwargs):
        super().__init__(race_name=race_name,record_dir=record_dir,dataagent_variant="hybrid",**kwargs)
class BatchedNodeOnlyBot(PassiveBot):
    def __init__(self, race_name="terran", record_dir="", **kwargs):
        super().__init__(race_name=race_name,record_dir=record_dir,dataagent_variant="node_only",**kwargs)
