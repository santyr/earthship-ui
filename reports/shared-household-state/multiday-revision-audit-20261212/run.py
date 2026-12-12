from pathlib import Path
from time import monotonic
import os,json
from datetime import datetime,timezone
from multiday_revisions import census
from household_cycle_pressure import PublicationHeadroom
owner=Path.home()/'.local/state/household-intel/calibrated-energy'
assert os.statvfs(owner).f_flag & os.ST_RDONLY
start=monotonic()
result=census(owner, PublicationHeadroom().check)
now=datetime.now(timezone.utc)
result.update(checked=now.isoformat(),elapsed=monotonic()-start)
with (Path(__file__).parent/('report-'+now.strftime('%H%M%S')+'.private.json')).open('x') as f:json.dump(result,f)
print(result)
