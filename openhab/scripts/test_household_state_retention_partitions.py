from copy import deepcopy
import pytest
from household.codec import identity,canonical
from household.state_retention import plan_retention
from household.state_retention_partitions import compose_custody_partitions,plan_partitioned_retention
from test_household_state_retention import node,NOW


def proof(authority,nodes,roots=None):
    artifact=dict(schema='synthetic-custody/v1',objects=nodes,roots={} if roots is None else roots)
    return dict(authority=authority,artifact=artifact,artifact_sha256=identity(artifact))


def test_cross_partition_cycle_preserves_expired_sources_with_monolithic_parity():
    a=[node(1,[2]),node(4)];b=[node(2,[3]),node(3,[1])];roots={'score':[a[0]['id']]}
    proofs=[proof('scores',a,roots),proof('sources',b)];before=canonical(proofs)
    c=compose_custody_partitions(proofs);r=plan_partitioned_retention(c,now=NOW)
    flat=plan_retention([*a,*b],roots=roots,now=NOW)
    assert r['retained']==flat['retained'] and r['collection_candidates']==flat['collection_candidates']
    assert r['retained_bytes']==flat['retained_bytes'] and r['candidate_bytes']==10
    assert canonical(proofs)==before and not r['execution_authorized'] and not r['filesystem_ownership_qualified']
    assert all(p['local_plan_nodes']<=16384 for p in r['plans'])


def test_unreferenced_imports_do_not_protect_expired_targets_or_change_real_lifecycle():
    proofs=[proof('a',[node(1,[2])]),proof('b',[node(2)])];c=compose_custody_partitions(proofs);before=canonical(c)
    r=plan_partitioned_retention(c,now=NOW)
    assert set(r['collection_candidates'])=={node(1)['id'],node(2)['id']}
    assert r['candidate_bytes']==20 and canonical(c)==before


@pytest.mark.parametrize('until',[None,'2026-11-02T00:00:00Z'])
def test_unknown_or_unexpired_parent_protects_imported_expired_original(until):
    c=compose_custody_partitions([proof('a',[node(1,[2],until=until)]),proof('b',[node(2)])])
    r=plan_partitioned_retention(c,now=NOW);assert not r['collection_candidates'] and r['retained_bytes']==20


def test_shared_physical_identity_keeps_both_custody_provenances_and_dependencies():
    shared=dict(node(1),path='/literal/original',bytes_sha256='a'*64,roles=['first'])
    other=dict(shared,dependencies=[node(2)['id']],roles=['second'])
    c=compose_custody_partitions([proof('a',[shared]),proof('b',[other,node(2)])])
    rows=[r for p in c['partitions'] for r in p['nodes']];v=next(r for r in rows if r['id']==shared['id'])
    assert len(rows)==2 and set(v['custody_provenance'])=={'a','b'} and v['roles']==['first','second'] and v['dependencies']==[node(2)['id']]


@pytest.mark.parametrize('damage',['pin','missing','duplicate','expiry_conflict','metadata_conflict','virtual_identity_conflict','bool_size'])
def test_incomplete_or_conflicting_proofs_refuse_composition(damage):
    a=node(1);proofs=[proof('a',[a])]
    if damage=='pin':proofs[0]['artifact_sha256']='f'*64
    elif damage=='missing':proofs=[proof('a',[node(1,[2])])]
    elif damage=='duplicate':proofs=[proof('a',[a,a])]
    elif damage=='expiry_conflict':proofs.append(proof('b',[dict(a,retain_until=None)]))
    elif damage=='metadata_conflict':proofs=[proof('a',[dict(a,path='/first')]),proof('b',[dict(a,path='/second')])]
    elif damage=='virtual_identity_conflict':proofs.append(proof('b',[dict(a,dependencies=[node(2)['id']]),node(2)]))
    else:proofs=[proof('a',[dict(a,bytes=True)])]
    with pytest.raises(ValueError):compose_custody_partitions(proofs)


def test_modified_import_mapping_cannot_establish_closed_plan():
    c=compose_custody_partitions([proof('a',[node(1,[2])]),proof('b',[node(2)])]);c['partitions'][0]['imports']={};c['composition_id']=identity({k:v for k,v in c.items() if k!='composition_id'})
    with pytest.raises(ValueError,match='imports'):plan_partitioned_retention(c,now=NOW)


def test_eighteen_thousand_nodes_keep_original_local_planner_bound():
    a=[node(i,[i+1 if i<9000 else 10001]) for i in range(1,9001)]
    b=[node(i,[i+1 if i<19000 else 1]) for i in range(10001,19001)]
    roots={'score':[a[0]['id']]}
    with pytest.raises(ValueError):plan_retention([*a,*b],roots=roots,now=NOW)
    c=compose_custody_partitions([proof('a',a,roots),proof('b',b)]);r=plan_partitioned_retention(c,now=NOW)
    assert r['object_count']==18000 and len(r['retained'])==18000 and not r['collection_candidates']
    assert c['max_local_plan_nodes']==9001 and len(r['plans'])==2


def test_imports_count_against_the_existing_local_bound():
    a=[node(i,[i+10000]) for i in range(1,9001)];b=[node(i) for i in range(10001,19001)]
    with pytest.raises(ValueError,match='imports exceed'):compose_custody_partitions([proof('a',a),proof('b',b)])


def test_proof_order_does_not_change_owner_or_original_provenance():
    shared=dict(node(1),path='/original')
    proofs=[proof('z',[shared]),proof('a',[shared,node(2)])]
    assert canonical(compose_custody_partitions(proofs))==canonical(compose_custody_partitions(list(reversed(proofs))))


def test_planning_uses_detached_original_composition_during_guard_callback():
    c=compose_custody_partitions([proof('a',[node(1,[2])],{'score':[node(1)['id']]}),proof('b',[node(2)])]);pin=c['composition_id'];checks=[]
    def guard():
        if not checks:c['partitions'][0]['nodes'][0]['dependencies']=['f'*64]
        checks.append(1)
    r=plan_partitioned_retention(c,now=NOW,guard=guard)
    assert r['composition_id']==pin and not r['collection_candidates']
