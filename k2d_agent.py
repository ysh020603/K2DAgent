"""Execution bridge. Leaves the passive planner and its queue acceptance rules intact."""
import json
from pathlib import Path
from SC2_Agent.passive.runtime import BatchedKnowledgeBot
from SC2_Agent.passive.retrieval.graph_rag import GRAPH_VARIANTS, SOURCES
from SC2_Agent.naive.data_tools.engine_compat import validate_engine
from SC2_Agent.naive.data_tools import action_candidates_for_entity
from SC2_Agent.naive import knowledge_tools as kb
from SC2_Agent.naive import data_tools as live
from SC2_Agent.naive.execution.mapping import ability_for
from k2d_support import PHASES, atomic, mode, verify_knowledge
from k2d_transport import ChatTransport
import k2d_mechanics


class ArenaKnowledgeBot(BatchedKnowledgeBot):
    def __init__(self, job, folder, base_url, identity):
        self.job = job
        self.folder = Path(folder)
        self.folder.mkdir(exist_ok=True, parents=True)
        if any(self.folder.iterdir()):
            raise FileExistsError('Provide a fresh directory for each game')
        self.identity = identity
        if mode(job['race'], job['enemy_race']) != identity['version']:
            raise ValueError('Executor is not configured for this game')
        self.changed = {}
        self.issued = set()
        self.done = set()
        self.cycles = []
        self.finish_mechanics = None
        self.submitted = 0
        variant = job.get('variant', 'kb')
        if variant not in SOURCES:
            raise ValueError('Unknown knowledge variant')
        super().__init__(race_name=job['race'], record_dir=str(folder), dataagent_variant=variant,
                         decision_model_key=job['model'], decision_interval_seconds=job['interval'])
        self.name = 'K2DAgent ' + {'kb':'KB', 'graphrag':'GraphRAG', 'hipporag2':'HippoRAG 2'}[variant]
        self.transport = ChatTransport.from_settings(base_url, self.log, self.decision_model_key)
        self.snapshot = verify_knowledge(self._integrated_backend.store)

    def _llm_call_log_path(self):
        # Retain a single cumulative file rather than a full copy for every tick.
        return str(self.folder / 'k2d.llm_calls.json')

    def _create_runner(self):
        runner = super()._create_runner()
        runner.caller = self.transport
        return runner

    def prepare_retrieval(self):
        if self.dataagent_variant in GRAPH_VARIANTS:
            self._integrated_backend.connect(self.transport.model)

    def binding(self):
        variant = self.job.get('variant', 'kb')
        if self.dataagent_variant != variant or self._integrated_backend.source_name != SOURCES[variant]:
            raise RuntimeError('Wrong K2D planner')
        race = self.race_name
        existing = set(kb.race_unit_names(race)+kb.race_upgrade_names(race))
        usable = set(live.race_unit_names(race)+live.race_upgrade_names(race))
        for n in usable:
            options = action_candidates_for_entity(race, n)
            if not options or any(ability_for(o.ability_name) is None for o in options):
                raise RuntimeError('No ability for '+n)
        if not usable <= existing or not (existing-usable) <= live.engine_compat.UNSUPPORTED_UPGRADES:
            raise RuntimeError('Unexpected KB and executor catalog differences')
        return dict(job=self.job, executor=self.identity, knowledge=self._integrated_backend.source_name,
                    served_model=self.transport.model, knowledge_snapshot=self.snapshot,
                    planner='BatchedKnowledgeBot', kb_names=len(existing), executable_names=len(usable),
                    **({'retrieval':self._integrated_backend.identity} if variant in GRAPH_VARIANTS else {}),
                    unsupported_upgrades=sorted(existing-usable))

    def log(self,name,data):
        with (self.folder/name).open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(data,ensure_ascii=False,default=str)+'\n')

    async def on_start(self):
        actual = self.race.name.lower(), self.enemy_race.name.lower()
        if actual != (self.job['race'], self.job['enemy_race']) or mode(*actual) != self.identity['version']:
            raise RuntimeError('Actual matchup differs from selected executor')
        self.prepare_retrieval()
        atomic(self.folder/'identity.json',dict(**self.binding(),engine=validate_engine(self)))
        self.finish_mechanics = k2d_mechanics.install_client(self, self.folder)
        await super().on_start()

    def _record_llm_interaction(self, row):
        if self.dataagent_variant in GRAPH_VARIANTS and 'cycle' in row:
            row['retrieval_queries'] = dict(self._integrated_backend.queries)
        super()._record_llm_interaction(row)
        if 'cycle' not in row:
            return
        events = [x for x in self._llm_call_records if x['decision_cycle']==row['cycle']]
        accepted = (row.get('decision') or {}).get('accepted_ordered_names',[])
        self.submitted += len(accepted)
        record = dict(cycle=row['cycle'], time=row['game_time'], event=row['decision_event_trigger'],
                      status=row.get('dataagent_status'),error=row.get('error'), orders=accepted,
                      preparations=len(row.get('knowledge_preparations') or []),
                      phases=[x['phase'] for x in events if x['json_valid']],
                      attempted=[x['phase'] for x in events],
                      degraded=(row.get('final_validation') or {}).get('degraded_branches', []),
                      failures=[x.get('error') or x.get('validation_error') for x in events if not x['json_valid']])
        self.log('cycles.jsonl',record)
        self.cycles.append(record)

    def audit_actions(self):
        if self.scheduler is None:
            return
        for item in self.scheduler.all_planned_actions():
            key = (item.queue_id, item.queue_position)
            signature = item.state, item.issued_count, item.note, item.action_name
            if signature != self.changed.get(key):
                self.log('execution.jsonl',dict(game_time=self.time, **item.to_dict()))
                self.changed[key] = signature
            if item.issued_count:
                self.issued.add(key)
            if item.state=='DONE':
                self.done.add(key)

    async def pre_step_execute(self):
        self.audit_actions()
        await super().pre_step_execute()
        self.audit_actions()
        if getattr(self._integrated_backend, 'failure', None) is not None:
            raise RuntimeError('Graph retrieval failed') from self._integrated_backend.failure
        if self.transport.errors:
            raise RuntimeError('Model endpoint could not provide a verified completion')
        if self.cycles and self.cycles[-1]['error'] not in (
            None, '', 'integrated_decision_failed_keep_old_queue',
            'integrated_final_order_not_canonical_keep_old_queue',
            'integrated_final_order_unmapped_keep_old_queue',
        ):
            raise RuntimeError('Internal K2D failure, see cycles.jsonl')

    async def on_end(self, result):
        try:
            self.audit_actions()
            await super().on_end(result)
        finally:
            if self.finish_mechanics:
                self.finish_mechanics()
                self.finish_mechanics = None

    def summary(self):
        accepted = [x for x in self.cycles if x['orders']]
        valid = all(x['preparations']==3 and tuple(dict.fromkeys(x['attempted']))==PHASES
                    and 'final_order' in x['phases'] and
                    (set(x['phases'])==set(PHASES) or x['degraded']) for x in accepted)
        return dict(cycles=len(self.cycles), accepted=len(accepted), calls=len(self._llm_call_records),
                    invalid_calls=sum(not x.get('json_valid') for x in self._llm_call_records),
                    complete_phases=valid, degraded=sum(bool(x['degraded']) for x in accepted), submitted=self.submitted, issued=len(self.issued),done=len(self.done),
                    tactics=getattr(self,'_exec_stats',{}))
