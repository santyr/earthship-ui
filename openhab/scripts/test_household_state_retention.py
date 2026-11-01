from copy import deepcopy
import pytest
from household.state_retention import plan_retention
NOW='2026-11-01T00:00:00Z'
def node(n,deps=(),until='2026-10-31T00:00:00Z'):
 return dict(id=f'{n:064x}',bytes=10,dependencies=[f'{x:064x}' for x in deps],retain_until=until)
def test_retained_score_fit_and_explanation_protect_original_transitive_inputs():
 rows=[node(1),node(2,[1]),node(3,[2]),node(4)]
 before=deepcopy(rows);v=plan_retention(rows,roots={'score':[rows[2]['id']]},now=NOW)
 assert v['collection_candidates']==[rows[3]['id']] and v['retained_bytes']==30 and rows==before
 assert v['execution_authorized'] is False and v['live_root_inventory_qualified'] is False
@pytest.mark.parametrize('kind',['current_state','rollback','score','experiment','fit','explanation','pending_outcome','feature_store','cross_store_dependency','analytics_publication'])
def test_each_named_consumer_root_preserves_expired_parents(kind):
 rows=[node(1),node(2,[1])];assert plan_retention(rows,roots={kind:[rows[1]['id']]},now=NOW)['collection_candidates']==[]
def test_unexpired_or_unknown_lifecycle_protects_expired_inputs():
 for until in (None,'2026-11-02T00:00:00Z'):
  assert plan_retention([node(1),node(2,[1],until)],roots={},now=NOW)['collection_candidates']==[]
def test_exact_expiry_allows_only_unreferenced_closed_objects():
 rows=[node(1,until=NOW)];assert plan_retention(rows,roots={},now=NOW)['candidate_bytes']==10
@pytest.mark.parametrize('damage',['missing','unknown_root','duplicate','bool_size'])
def test_incomplete_or_invalid_inventory_cannot_produce_collection_plan(damage):
 rows=[node(1)];roots={}
 if damage=='missing':rows[0]['dependencies']=[node(2)['id']]
 if damage=='unknown_root':roots={'score':[node(2)['id']]}
 if damage=='duplicate':rows.append(node(1))
 if damage=='bool_size':rows[0]['bytes']=True
 with pytest.raises(ValueError):plan_retention(rows,roots=roots,now=NOW)
