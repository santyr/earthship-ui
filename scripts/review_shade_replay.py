"""Historical weather, original temperatures and load, strictly artificial shades.

One one-day resource per distinct realization. Never provide a live policy,
take a reading, qualify a response or write an outcome from this experiment.
"""
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from math import fsum, isclose
from pathlib import Path
from time import perf_counter
import argparse
import os

from household.codec import canonical, identity, loads
from household.dc_balance import Bank, simulate
from household.glazing import aperture_flux
from household.shade_coverage import SCHEMA
from household.shade_search import study
from household.shade_weather import study_weather
from household.solar_receivers import summarize_heat
from household.solar_resource import SolarResource
from household.state_fields import clock
from household.weather_originals import retained_input_reads
from household_pv_components import array_projection
from household_pv_model import STORAGE_ASSUMPTIONS
from thermal_model.heat_balance import State
from weather_learning.scenarios import stress_cases
from review_shade_cases import FABRICS, LIMITS, PLANT, brief, evidence, glass_config, snapshots
from review_solar_resource import inputs, require
from review_storage_sensitivity import summarize
from review_load_shift import supplies

HOUR = timedelta(hours=1)
CONFIG = Path(__file__).resolve().parents[1]/'docs/operations/weathernext3-capabilities/scenario-protocol.json'


def original_inputs(record, case):
    """Take the original model state, including its mass proxy mapping."""
    origin = case['issue']
    electrical = record['solar_context']['electrical']
    require(record['status'] == 'reproduced' and record['state'] == case['state']
            and record['bundle'] == case['bundle'] and record['published_points_matched'] == 24
            and clock(record['issue']) == origin and electrical['projection']['projection_sha256']
            == case['selected_projection'] and electrical['native']['forecast_sha256']
            == case['selected_raw']['forecast_sha256'] and electrical['status'] == 'matched',
            'selected review and original differ')
    for v in ('air', 'mass'):
        ref = record['original_receipts'][v]
        require(clock(ref['receivedAt']) <= clock(ref['storedAt']) <= origin < clock(ref['validUntil']),
                'missing or late starting temperature')
    init = record['initial']
    require(init['air_f'] == record['original_receipts']['air']['temperatureF'],
            'starting hallway observation changed')
    temp = State((init['air_f']-32)/1.8, (init['mass_f']-32)/1.8)
    load, gauge = (electrical['products'][key] for key in ('household_demand', 'reported_soc'))
    require((load['unit'], load['temporal_kind'], len(load['values'])) == ('kWh', 'interval_total', 24)
            and (gauge['unit'], gauge['temporal_kind']) == ('percent', 'point'), 'original load and gauge required')
    products = case['selected_products']
    require(products['reported_soc']['initial_value'] == gauge['initial_value'] and
            products['household_demand']['physical_scope'] == 'inverter_ac_output' and
            [[v['end'],v['value']] for v in products['household_demand']['intervals'][:24]]
            == load['values'], 'published demand or gauge differs')
    for i, (end, _) in enumerate(load['values'], 1):
        require(clock(end) == origin+i*HOUR, 'time-shifted demand')
    return temp, [x for _, x in load['values']], gauge['initial_value']


def dc_sensitivities(pv, load, *, charge, parent):
    """Fixed near-term array physics. No operating gain, measured action or implied bank curve."""
    cfg = STORAGE_ASSUMPTIONS
    bank = Bank('conditional-aes-nameplate', 20.48, 10., 1., cfg['inverter_efficiency'],
                cfg['charge_efficiency'], cfg['discharge_efficiency'],
                cfg['system_dc_overhead_w']/1000, 'conditional')
    origin = clock(pv['origin'])
    require(len(load) == 24 and clock(pv['steps'][-1]['end']) == origin+24*HOUR,
            'verified day required')
    steps = supplies(pv['steps'],load,origin=pv['origin'])

    def trial(start, sequence):
        detail = simulate(bank, start, sequence, origin=pv['origin'], parent_id=parent)
        summary = summarize(detail, pv['origin'])['hours']['24']
        require(isclose(summary['totals']['potential_kwh'], pv['potential_pv_kwh'], abs_tol=1e-9),
                'load or initial charge changed array production')
        return dict(summary, study_id=detail['study_id'])

    # This is an isolated 500 Wh midday demand sensitivity, never a proposal.
    added = [replace(x, load_ac_kwh=x.load_ac_kwh+.5*((clock(x.end)-clock(x.start))/HOUR))
             if 6 <= (clock(x.start)-origin)//HOUR < 7 else x for x in steps]
    return dict(starting_gauge=charge, nominal=trial(charge, steps), depleted=trial(20., steps),
                nearly_full=trial(99., steps), nearly_full_plus_500wh=trial(99., added))


def project(case, initial, glass, *, guard):
    temp, load, charge = initial
    native = case['near']
    raw = case['selected_raw']
    policy = loads(CONFIG.read_bytes())
    central, lower, higher = stress_cases(forcing=native['forecast'], policy=policy)
    require(central['recipe'] == dict(name='central', temperature_delta_c=0., solar_multiplier=1.),
            'the unchanged reference must reuse the native resource')
    owner = SolarResource()
    skies = []
    before = canonical(raw)
    products = []
    # The unchanged stress case is an alias for the original, never another solar solve.
    for name, forcing in [('as_issued', native['forecast']), (lower['recipe']['name'], lower),
                          (higher['recipe']['name'], higher)]:
        guard()
        w = owner.prepare(**dict(native, forecast=forcing), guard=guard)
        panel = array_projection(owner, w, array=raw['array'], assumptions=raw['assumptions'], guard=guard)
        if name == 'as_issued':
            require(canonical(panel) == before, 'raw PV mismatch at issue')
        light = aperture_flux(owner, w, glass, guard=guard, reconstruction=True)
        sky = study_weather(w, light, internal_kw=.15, guard=guard)
        skies.append(sky)
        heat = summarize_heat(w, light, glass, reconstruction=True)
        unshaded = fsum(row['totals']['unshaded_heat'] for row in heat['hours'])
        checked = fsum(row.light.unshaded_w_th_m2 for row in sky.periods)*glass.area_m2/12000
        require(isclose(unshaded, checked, abs_tol=1e-9, rel_tol=1e-12), 'energy lost to interval regridding')
        ref = w.reference()
        require(ref['parent_forecast'] == native['forecast']['forecast_sha256'], 'scenario changed forecast')
        parent = identity(dict(state=case['state'], selection=w.solar_resource_id, raw_pv=panel['projection_sha256']))
        products.append(dict(name=name, resource=w.solar_resource_id, segment_count=len(w.intervals),
                             evidence=ref['evidence'], forecast=ref['forecast_sha256'],
                             projection=panel['projection_sha256'], heat_kwh_th=unshaded,
                             raw_kwh_dc=panel['potential_pv_kwh'],
                             electrical=dc_sensitivities(panel, load, charge=charge, parent=parent)))
    guard()
    counts = owner.counts()
    require(counts['planes'] == 2 and counts['windows'] == 3 and
            counts['transpositions'] == sum(2*x['segment_count'] for x in products),
            'duplicate or missing surface projections')
    return owner, skies, products, temp


def shared_travel_example(glass, sample, source, linked):
    """Change only the local fixture. Never invent an additional position event."""
    require(sample['scope']=='local_simulation' and 'coverage' not in sample and source!=linked,
            'independent local positions required')
    members=sample['members']
    pin=members[source]['mapping_id']
    members[linked].update(observed=None,mapping_id=pin,epoch=members[source]['epoch'])
    drives=[dict(source=k,windows=[source,linked] if k==source else [k],mapping_id=m['mapping_id'])
            for k,m in members.items() if k!=linked]
    sample['coverage']=dict(schema=SCHEMA,glass_id=glass.configuration_id,
                            effective_at=sample['origin'],known_at=sample['known_at'],
                            supersedes=None,drives=drives)


def replay(case, record, policies, guard, *, linked=False):
    initial = original_inputs(record, case)
    glass = glass_config()
    started = perf_counter()
    owner, skies, products, temp = project(case, initial, glass, guard=guard)
    counts = owner.counts()
    pin = identity(products)
    cases = {}
    for label in ('all', 'private', 'current'):
        # The owner's average daylight estimate is an initial scenario only.
        # All positions and changes, including at night, remain hypothetical.
        e = evidence(glass, policies[label], skies, PLANT, temp, FABRICS,
                     pct=glass.daylight_open_pct_estimate)
        e['issue_id'] = case['state']
        if linked:
            # In this illustration one common drive straddles a privacy boundary.
            shared_travel_example(glass, e, 'shade-17', 'shade-18')
        result = study(glass, e, LIMITS, skies, FABRICS, PLANT, temp, now=e['origin'], guard=guard)
        require(not result['commands'] and result['automatic_actuation'] is False
                and result['training_allowed'] is False and result['manual_only'] is True,
                'simulation has no authority')
        if linked:
            require(result['hold_assumption']=='constant_shared_travel' and
                    all(('shade-17' in keys)==('shade-18' in keys) for a in result['alternatives']
                        for _,keys in a['groups']), 'split movement in shared travel illustration')
            if label=='private':
                require(result['excluded']['shade-17']=='shared_travel_inhibited', 'linked privacy refusal lost')
        if label == 'current':
            require(result['first'] is None and not result['alternatives'], 'no commissioning assumed')
        if label == 'private':
            excluded = {a.shade_id for a in glass.apertures if a.zone in ('bedroom', 'bathroom')}
            require(excluded <= set(result['excluded']) and
                    all(key not in excluded for row in result['alternatives'] for _, members in row['groups']
                        for key in members), 'privacy exclusion violated')
        require(owner.counts() == counts and identity(products) == pin, 'shade research changed solar or storage')
        cases[label] = brief(result)
    guard()
    return dict(schema='earthship-coupled-reconstruction/v1', state=case['state'], origin=case['issue'],
                bundle=case['bundle'], selected_projection=case['selected_projection'],
                response='hypothetical_two_node', actual_action=None, interpretation='illustration_only',
                qualification=False, training=False, automatic_actuation=False,
                resource_counts=counts, results=products, shades=cases, elapsed=perf_counter()-started,
                conditions=dict(position='artificial_constant_until_contrast', estimate_pct=glass.daylight_open_pct_estimate,
                                temperature_source='initial_air_and_model_mass_proxy', reference=identity(record),
                                glass=glass.configuration_id, exposure_ref=pin, internal_kw=.15,
                                storage='nominal_conditional_20.48kWh_ideal_controller_10pct_planning_endpoint',
                                presumed_no_other_supply=True))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('store', type=Path)
    p.add_argument('records', type=Path)
    p.add_argument('digest')
    p.add_argument('state')
    p.add_argument('--linked-fixture', action='store_true',
                   help='Simulate a single drive for Living Room 17 and Bathroom 18, with all original policy checks.')
    args = p.parse_args()
    end = perf_counter() + 26

    def guard(_path=None):
        if perf_counter() >= end:
            raise TimeoutError('coupled reconstruction budget')

    for f in (args.store, args.records):
        require(os.statvfs(f).f_flag & os.ST_RDONLY, 'read-only study inputs required')
    with args.records.open('rb') as f:
        raw = f.read((4 << 20)+1)
    require(len(raw) <= 4 << 20 and sha256(raw).hexdigest() == args.digest, 'the verified paired review is required')
    records = [loads(s) for s in raw.splitlines()]
    require(1 <= len(records) <= 2, 'one original paired review required')
    record, = (s for s in records if s.get('state') == args.state)
    with retained_input_reads():
        case = inputs(args.store, args.state, guard)
    result = canonical(replay(case, record, snapshots(), guard, linked=args.linked_fixture))
    require(len(result) < 192*1024, 'oversized study report')
    guard()
    print(result.decode())


if __name__ == '__main__':
    main()
