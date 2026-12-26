"""Compact plain-JSON contracts with independent inputs for each phase."""
import json

def system_prompt(race,names,automation,interval):
    return f'''You plan {race} StarCraft II production to win the game: grow income and field a useful army.
You must request workers, supply, production buildings and combat units; they are NOT produced automatically.
Movement, scouting, combat micro, worker distribution and spells ARE automated. Output only production tasks as plain JSON.
The next decision replaces unstarted work after {interval:g} game seconds or when the queue drains. Started work remains committed.
Choose useful near-term spending from the observation and evidence; do not copy the evidence catalog as a shopping list.
Completed means ready; pending means not ready yet. A proposed task is neither completed nor pending.
unstarted_queue_feedback describes work that has NOT started; it is not committed production. Already satisfied prerequisites are not new tasks.
Use exact SC2 entity names. Missing knowledge stays unknown. Return the requested JSON object and a short public reason.
Legal production vocabulary (names only, NOT recommendations or claims of availability): {', '.join(names)}.'''

TASK_CONTRACT='''Return a JSON object with summary (a brief statement of the production goal) followed by tasks (an array).
Each task has name (exact entity name), count (integer), priority (integer), purpose (brief string), evidence_refs (array of real evidence references).
count is ADDITIONAL requested commands (not total owned); priority 5 is highest. Up to 8 distinct tasks, each count 1-12.
Subtract completed and committed quantities from desired totals before choosing the additional count.
Use evidence refs actually present in this input; use obs:field for direct observations. Empty tasks is allowed when this branch has no justified demand.
Do not output draft_order or another redundant expanded list. Do not invent identifiers.'''

FINAL_CONTRACT='''Merge both task branches into the next production queue. Counts mean additional commands.
Resolve overlapping branch counts. Use the supply_reminder and prerequisite facts to correct quantities and order.
The source provides a conditional_ordering_suggestion computed from its facts. Use it as a starting proposal, check its assumptions and unverified conditions, then choose your final queue.
If its suggested_tasks is nonempty and its assumptions fit this observation, preserve its prerequisite/supply prefix. Change it only for a stated observation or knowledge reason; do not replace it with an unsupported sequence.
Never output an already-present non-producible executor as a new task. A prerequisite being satisfied means you can use it, not that you should produce it again.
Put affordable workers/army and necessary supply/production first. Defer unfunded gas tasks, unnecessary buildings and distant upgrades.
Providers increase CAPACITY only after completion. Workers/army CONSUME capacity. Do not duplicate already committed providers.
Keep useful unfinished work. You may add a justified missing prerequisite or reduce/defer an infeasible task; do not blindly copy either input list.
Return a JSON object with reason (brief supply/order choice) followed by ordered_tasks (array of objects, each with name and count).
name is an exact canonical entity name. count is an integer 1-12, the number of ADDITIONAL commands at this position. Separate groups may repeat a name when a prerequisite/provider belongs between them.
The runtime expands counts in exactly your chosen order; it does not choose quantities for you. Keep the sum of counts at most 32, in at most 16 groups. Extra commands beyond 32 are truncated.
ordered_tasks is required and nonempty. Keep reason under 240 characters. This is not a whole-game build script.'''

RECALL_CONTRACT='''Act as a source of remembered SC2 knowledge for the requested topic. Do not produce a final build order.
Use only your internal knowledge and the supplied observation. No files, database, search or tools.
Return a JSON object with facts (array of objects with name, fact, confidence) and uncertainties (array of strings). confidence is high, medium, or low.
For ordering, include prerequisites, costs, producer/supply constraints and already satisfied or pending conditions.
At most 8 facts. Never pretend these are externally verified. Do not fabricate database refs.'''

RECALL_ORDERING_CONTRACT='''Act as a source of remembered SC2 knowledge for ordering AND population planning. No final order, files, database, search or tools.
For every distinct candidate command, recall its prerequisites and ADDITIONAL cost per command (not cumulative result-unit stats).
Also include feasible supply-provider options for this race and any committed provider in the observation, even if missing from candidate tasks.
Return a JSON object with facts (array) and uncertainties (array of strings).
Each fact contains: name; fact (brief statement); confidence (high/medium/low); population (object with consume_per_command, capacity_gain_on_completion, release_on_issue); minerals; gas; requires (array of prerequisite entity names).
Provide actual numerical values you remember. Use null only for an unknown number, not as a placeholder for known costs.
Numeric values must be nonnegative or null if unknown. Separate consumption from capacity gained after completion and supply released by consuming existing units.
Remember morphs retain already-owned capacity; a paired-unit command may produce more than one unit. Workers consume supply; they do not provide capacity.
List requires as prerequisite entity names; observation will mark satisfied/pending/missing. At most 18 facts, fact under 120 characters.
Use only internal memory and observation. Unknown is null, not zero. These facts remain unverified.'''
