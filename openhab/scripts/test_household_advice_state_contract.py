import json,unittest
from pathlib import Path
from household.codec import identity
from household.state_contracts import validate_household_state
NOW='2026-10-31T12:01:00Z'
class AdviceContract(unittest.TestCase):
 def state(self):return json.loads((Path(__file__).resolve().parents[2]/'tests/fixtures/shared-state-forecast.json').read_bytes())
 def reseal(self,state):
  advice=state['advisories'];advice['advisory_id']=identity({k:v for k,v in advice.items() if k!='advisory_id'})
  state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'});return state
 def test_original_fixture_remains_valid(self):
  state=self.state();self.assertEqual(validate_household_state(state,now=NOW),state)
 def test_invalid_but_reidentified_outlook_fields_are_refused(self):
  for key,value in [('minimum_soc_pct',True),('minimum_soc_pct',101),('minimum_soc_pct',-1),('minimum_at','invalid'),('reason',None),('improvement_issues',['a','b','c']),('last_valid_status','unknown'),('last_valid_issue_id','x'*129)]:
   with self.subTest(key=key,value=value):
    state=self.state();state['advisories']['outlook'][key]=value;self.reseal(state)
    with self.assertRaises(ValueError):validate_household_state(state,now=NOW)
 def test_shorter_original_advice_expiry_is_preserved(self):
  state=self.state();advice=state['advisories'];advice['valid_until']=advice['outlook']['valid_until']='2026-10-31T12:02:00Z'
  self.reseal(state);self.assertEqual(validate_household_state(state,now=NOW)['advisories']['valid_until'],advice['valid_until'])
if __name__=='__main__':unittest.main()
