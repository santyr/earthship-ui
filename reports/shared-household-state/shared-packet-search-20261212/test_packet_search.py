from datetime import datetime, timedelta, timezone
from hashlib import sha256
import pytest
from household.codec import canonical,identity
from packet_search import search, snapshot_pins, core


def test_score_pin_must_match_sealed_page_content_and_filename():
    key='0'*64
    row=dict(owner_relative_path='outcomes/'+key+core.SUFFIX,bytes_sha256=key)
    raw=canonical(dict(ordinal=0,objects=[row]))
    manifest=dict(schema='earthship-calibrated-owner-inventory-pages/v1',execution_authorized=False,
                  file_inventory_complete=True,pages=[sha256(raw).hexdigest()])
    manifest['inventory_id']=identity(manifest)
    def run(data):
        return snapshot_pins(manifest,manifest['inventory_id'],lambda pin:data,lambda:None)
    assert run(raw)==[key]
    with pytest.raises(ValueError):
        run(raw+b' ')
    row['bytes_sha256']='1'*64
    changed=canonical(dict(ordinal=0,objects=[row]))
    manifest['pages']=[sha256(changed).hexdigest()]
    del manifest['inventory_id']
    manifest['inventory_id']=identity(manifest)
    with pytest.raises(ValueError):
        run(changed)


@pytest.mark.parametrize('case',['ok','wrong-second','later','clock','invalid','received','repeat'])
def test_exact_clock_and_validation(case):
    issued=datetime(2026,12,7,1,0,15,tzinfo=timezone.utc)
    lead=core.HORIZONS[0]
    target=issued+timedelta(hours=lead)
    assessed=target+timedelta(minutes=20)
    field=str(lead)
    origin=dict(issued_at=issued.isoformat(),by_horizon={field:dict(target_at=target.isoformat())})
    packet=dict(received_at=(target+timedelta(minutes=1)).isoformat())
    inputs=dict(forecast_origin=dict(origin=origin),assessed_at=assessed.isoformat(),
                hour_sources={field:packet},endpoint_sources={field:packet})
    if case=='clock':
        origin['by_horizon'][field]['target_at']=issued.isoformat()
    if case=='received':
        packet['received_at']=(assessed+timedelta(seconds=1)).isoformat()
    if case=='wrong-second':
        target+=timedelta(seconds=1)
    if case=='later':
        assessed-=timedelta(seconds=1)
    def validate(score):
        if case=='invalid':
            raise ValueError('bad original')
    def run():
        return search(['p']*(2 if case=='repeat' else 1),{target:(None,'present')},
                      read=lambda pin:dict(inputs=inputs),validate=validate,assessed=assessed,guard=lambda:None)
    if case in ('invalid','received','repeat','clock'):
        with pytest.raises(ValueError):
            run()
    else:
        result=run()
        assert [r['field'] for r in result['hits']]==(['hour_sources'] if case=='ok' else [])
        assert not result['execution_authorized']
