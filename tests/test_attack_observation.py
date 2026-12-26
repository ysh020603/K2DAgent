from types import SimpleNamespace
from SC2_Agent.naive.combat_observation import automated_attack_view

class Units(list):
    def filter(self,predicate):return Units(u for u in self if predicate(u))

def test_reports_actual_engine_filter_without_modifying_units_or_policy():
    from sc2.ids.unit_typeid import UnitTypeId
    units=Units([SimpleNamespace(type_id=t) for t in [UnitTypeId.QUEEN,UnitTypeId.QUEEN,UnitTypeId.ZERGLING,UnitTypeId.DRONE]])
    class Values:
        worker_types={UnitTypeId.DRONE}
        def should_attack(self,u):return u.type_id==UnitTypeId.ZERGLING
        def calc_total_power(self,selected):return SimpleNamespace(power=len(selected)*.5)
    bot=SimpleNamespace(units=units,knowledge=SimpleNamespace(unit_values=Values()))
    v=automated_attack_view(bot)
    assert v['eligible_unit_counts']=={'ZERGLING':1}
    assert v['excluded_nonworker_unit_counts']=={'QUEEN':2}
    assert v['eligible_power_before_role_reservations']==.5
    assert len(bot.units)==4

def test_missing_attack_filter_stays_unknown_not_zero():
    v=automated_attack_view(SimpleNamespace())
    assert v['available'] is False and 'eligible_unit_counts' not in v
