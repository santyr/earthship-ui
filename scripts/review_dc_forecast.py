"""Offline sensitivity on verified original receipts. No outcome or store access."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from household.codec import identity
from household.state_fields import clock
from household_profiled_storage import _profiled_storage_grid, simulate_profiled_storage, storage_steps
from household_pv_model import STORAGE_ASSUMPTIONS, simulate_storage

DC_W = 21.383275373198686
FIRST = datetime(2026, 12, 24, 8, 0, 15, tzinfo=ZoneInfo('America/Denver')).astimezone(timezone.utc)


def issues():
    return tuple(FIRST + timedelta(days=i) for i in range(30))


def select(rows):
    """Keep every scheduled slot, including absent issues."""
    panel = dict.fromkeys(issues())
    for row in rows:
        origin = clock(row['origin'])
        if origin in panel:
            if panel[origin] is not None:
                raise ValueError('ambiguous issue')
            panel[origin] = row
    return panel


def replay(receipt):
    """Caller verifies receipt custody. Reproduce storage before varying DC draw."""
    c = receipt['candidate']
    if (c['status'] != 'conditional' or c['promotion_allowed'] is not False
            or c['automatic_actuation'] is not False
            or c['candidate_id'] != identity({k: v for k, v in c.items() if k != 'candidate_id'})):
        raise ValueError('conditional candidate identity required')
    bundle = receipt['inputs']['state']['forecast']
    if bundle['bundle_id'] != c['bundle_id'] or bundle['origin'] != c['origin']:
        raise ValueError('original bundle differs')
    pv, = [p for p in bundle['products']
           if p['product_id'] == c['pv_product_id'] and p['target'] == 'potential_pv']
    steps = storage_steps(pv['intervals'], origin=c['origin'], hours=72)
    st = c['storage']
    capacity = st['nominal_bank_kwh']
    soc = st['initial_soc_pct']
    if (capacity != 20.48 or STORAGE_ASSUMPTIONS['system_dc_overhead_w'] != 0
            or STORAGE_ASSUMPTIONS['inverter_efficiency'] != .95
            or st['assumptions'] != dict(STORAGE_ASSUMPTIONS)
            or simulate_profiled_storage(steps=steps, load_forecast=c['load'],
                                         initial_soc_pct=soc, nominal_bank_kwh=capacity) != st):
        raise ValueError('original storage or bank assumptions differ')
    groups, watts = _profiled_storage_grid(steps, c['load'])
    adjusted = []
    if len(groups) != 72:
        raise ValueError('72 elapsed hours required')
    for group, load in zip(groups, watts, strict=True):
        part = simulate_storage(steps=group, initial_soc_pct=soc, nominal_bank_kwh=capacity,
                                load_ac_w=load + DC_W * STORAGE_ASSUMPTIONS['inverter_efficiency'])
        point, = part['trajectory']
        soc = point['nominal_soc_pct']
        adjusted.append(soc)
    return dict(candidate_id=c['candidate_id'], origin=c['origin'], adjusted=adjusted,
                dc_w=DC_W, promotion_allowed=False, automatic_actuation=False)
