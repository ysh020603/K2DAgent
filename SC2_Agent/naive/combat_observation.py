"""Read-only shared observation of the actual automated attack filter."""
from collections import Counter

def automated_attack_view(bot):
    try:
        values=bot.knowledge.unit_values
        eligible=bot.units.filter(values.should_attack)
        excluded=[u for u in bot.units if u.type_id not in values.worker_types and not values.should_attack(u)]
        return {'available':True,'eligible_unit_counts':dict(Counter(u.type_id.name for u in eligible)),
            'excluded_nonworker_unit_counts':dict(Counter(u.type_id.name for u in excluded)),
            'eligible_power_before_role_reservations':round(values.calc_total_power(eligible).power,2),
            'meaning':'The shared automatic attack script does not send excluded units to attack. Total army power may include them. Defensive/reserved roles may further reduce available attackers.'}
    except (AttributeError,TypeError,ValueError) as exc:
        return {'available':False,'meaning':'Automated attack eligibility unavailable; do not assume total army power is deployable attack power.','error_type':type(exc).__name__}
