"""Read-only exact-clock packet search. A match does not authorize scoring."""
from collections import Counter
from datetime import timedelta
from hashlib import sha256

from household import shared_energy_schedule as core
from household.codec import identity, loads
from household.state_fields import clock, DIGEST


def require(ok):
    if not ok:
        raise ValueError('historical packet binding differs')


def snapshot_pins(manifest, expected, read, guard):
    require(expected == manifest['inventory_id'] == identity({k:v for k,v in manifest.items() if k!='inventory_id'}))
    require(manifest['execution_authorized'] is False and manifest['file_inventory_complete'] is True
            and manifest['schema']=='earthship-calibrated-owner-inventory-pages/v1'
            and len(manifest['pages'])<=128)
    pins = set()
    for ordinal,pin in enumerate(manifest['pages']):
        guard()
        require(DIGEST.fullmatch(pin))
        raw=read(pin)
        require(len(raw)<=1<<20 and sha256(raw).hexdigest()==pin)
        page=loads(raw)
        require(page['ordinal']==ordinal and 0<len(page['objects'])<=256)
        for row in page['objects']:
            name=row['owner_relative_path']
            if not name.startswith('outcomes/') or not name.endswith(core.SUFFIX):
                continue
            key=row['bytes_sha256']
            require(DIGEST.fullmatch(key) and name=='outcomes/'+key+core.SUFFIX and key not in pins)
            pins.add(key)
    require(0<len(pins)<=10000)
    return sorted(pins)


def search(pins, missing, *, read, validate, assessed, guard):
    require(0<len(missing)<=256 and len(pins)<=10000 and len(set(pins))==len(pins))
    possible={target-timedelta(hours=h) for target in missing for h in core.HORIZONS}
    hits=[]
    counts=Counter()
    for pin in pins:
        guard()
        score=read(pin)
        inputs=score['inputs']
        origin=inputs['forecast_origin']['origin']
        issued=clock(origin['issued_at'])
        counts['inspected']+=1
        if issued not in possible:
            continue
        validate(score)
        counts['validated']+=1
        if clock(inputs['assessed_at'])>assessed:
            counts['later']+=1
            continue
        for h in core.HORIZONS:
            target=issued+timedelta(hours=h)
            key=str(h)
            if target not in missing:
                continue
            require(clock(origin['by_horizon'][key]['target_at'])==target)
            for index,field in enumerate(('hour_sources','endpoint_sources')):
                if missing[target][index] is not None:
                    continue
                packet=inputs[field].get(key)
                if packet is None:
                    continue
                require(clock(packet['received_at'])<=clock(inputs['assessed_at']))
                hits.append(dict(score=pin,target=target.isoformat(),lead=h,field=field,
                                 received=packet['received_at'],packet=identity(packet)))
    guard()
    return dict(counts=dict(counts),hits=hits,execution_authorized=False)
