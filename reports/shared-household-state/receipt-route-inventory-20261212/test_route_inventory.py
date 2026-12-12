from hashlib import sha256
from types import SimpleNamespace
import pytest

from household.state_archive_owner_pages import capture_owner_pages, NAMESPACE_RECOVERY_POLICY
from route_inventory import survey


@pytest.fixture
def example(tmp_path):
    directory=tmp_path/'forecasts'
    directory.mkdir(mode=0o700)
    receipt=sha256(b'original').hexdigest()+'.multiday-energy-v2.json'
    marker='0'*64+'.multiday-retention-v2.json'
    for name, data in [(marker,b'marker'),(receipt,b'original')]:
        path=directory/name
        path.write_bytes(data)
        path.chmod(0o600)
    m,pages=capture_owner_pages(tmp_path,archive_policy=NAMESPACE_RECOVERY_POLICY,guard=lambda:None)
    route=dict(marker_sha256=sha256(b'marker').hexdigest(),receipt=receipt)
    selection=SimpleNamespace(owner=tmp_path,_routes={marker:route},_packs=[1],verify=lambda:None)
    return dict(manifest=m,expected=m['inventory_id'],owner=tmp_path,selection=selection,
                read=lambda pin,limit:pages[0],guard=lambda:None),route


def test_overlap_and_absent_receipt(example):
    args,route=example
    result=survey(**args)
    assert result['selected_by_version_and_loose']=={'v2-True':1}
    assert not result['execution_authorized']
    route['receipt']='a'*64+'.multiday-energy-v2.json'
    assert survey(**args)['selected_by_version_and_loose']=={'v2-False':1}


@pytest.mark.parametrize('fault',['marker','manifest','page','changed'])
def test_refuse_bad_evidence(example,fault):
    args,route=example
    if fault=='marker':
        route['marker_sha256']='1'*64
    if fault=='manifest':
        args['manifest']['total_bytes']+=1
    if fault=='page':
        args['read']=lambda pin,limit:b'{}'
    if fault=='changed':
        visits=iter([True,False])
        def verify():
            if not next(visits):
                raise ValueError('selection changed')
        args['selection'].verify=verify
    with pytest.raises(ValueError):
        survey(**args)


@pytest.mark.parametrize('fault',['none','packed','missing','replaced','package','wrong_route','older'])
def test_claimed(tmp_path,fault):
    from route_inventory import links
    from household.codec import canonical,identity
    receipt='a'*64+'.multiday-energy-v2.json'
    if fault=='older':
        receipt=receipt.replace('v2','v1')
    marker='b'*64+'.multiday-retention-v2.json'
    source='packages/'+'c'*64+'.multiday-source-v1.json'
    body=dict(schema='earthship-retained-multiday-candidate/v2',receipt_id='b'*64,
              receipt_path=str(tmp_path/'forecasts'/receipt),receipt_bytes_sha256='a'*64,
              runtime_source_bytes_sha256='c'*64,runtime_source_path=str(tmp_path/source))
    body['retention_id']=identity(body)
    raw=canonical(body)
    pin=sha256(raw).hexdigest()
    files={'forecasts/'+marker:pin, source:'c'*64,
           'forecasts/'+'d'*64+'.multiday-energy-v2.json':'d'*64}
    routes={}
    if fault in ('packed','wrong_route'):
        routes[marker]=dict(receipt=receipt if fault=='packed' else 'wrong',marker_sha256=pin)
    elif fault!='missing':
        files['forecasts/'+receipt]='a'*64
    if fault=='package':
        del files[source]
    if fault=='replaced':
        raw+=b' '
    def run():
        return links(tmp_path,files,routes,lambda path,limit:raw,lambda:None)
    if fault in ('packed','none','older'):
        result=run()
        assert result['loose_without_marker']==1 and result['claimed']==1
        assert result['packed']==int(fault=='packed')
    else:
        with pytest.raises(ValueError):
            run()


@pytest.mark.parametrize('fault',['none','claim','changed','issued','availability','actuation'])
def test_unclaimed_excludes_availability(tmp_path, fault):
    from route_inventory import unclaimed_files
    from household.codec import canonical, identity
    from household.multiday_receipt import SCHEMA_V2
    doc=dict(schema=SCHEMA_V2,issued=(fault=='issued'),promotion_allowed=False,
             prospective_available_at='2026-12-12T11:00:15Z' if fault=='availability' else None,
             automatic_actuation=(fault=='actuation'),inputs={'completed_at':'2026-12-12T11:00:00+00:00'})
    doc['receipt_id']=identity(doc)
    raw=canonical(doc)
    pin=sha256(raw).hexdigest()
    name='forecasts/'+pin+'.multiday-energy-v2.json'
    files={name:pin}
    if fault=='claim':
        files['forecasts/'+doc['receipt_id']+'.multiday-retention-v2.json']='1'*64
    if fault=='changed':
        raw+=b' '
    def inspect():
        return unclaimed_files(tmp_path,files,{name},lambda path,limit:raw,lambda:None)
    if fault=='none':
        result=inspect()
        assert not result['execution_authorized'] and result['receipts']==1
    else:
        with pytest.raises(ValueError):
            inspect()
