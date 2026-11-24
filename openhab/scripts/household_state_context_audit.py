#!/usr/bin/env python3
"""Explicit read-only evidence inventory for shared-state learning gates.

Uses existing app-owned journals and fixed OpenHAB history Items. It neither
creates journals nor qualifies persistence time as native observation time.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,base64,json,shlex,sqlite3,time,urllib.request,urllib.parse

ITEMS=('ChargerStatus','MPPT60_Native_ChargerStatusCode','BMS_SOC')
def inspect_context(*,directory,environment,start,end):
    from household.state_fields import clock
    if clock(start)>=clock(end) or (clock(end)-clock(start)).total_seconds()>86400:raise ValueError('one completed bounded UTC day required')
    if clock(end)>datetime.now(timezone.utc):raise ValueError('completed history required')
    auth=None
    for line in Path(environment).read_text().splitlines():
        if line.startswith('OPENHAB_TOKEN='):
            values=shlex.split(line.split('=',1)[1]);auth='Basic '+base64.b64encode((values[0]+':').encode()).decode()
    if auth is None:raise ValueError('private OpenHAB credential unavailable')
    history=[]
    for item in ITEMS:
        query=urllib.parse.urlencode({'starttime':start,'endtime':end,'serviceId':'jdbc'})
        req=urllib.request.Request('http://127.0.0.1:8080/rest/persistence/items/'+item+'?'+query,headers={'Authorization':auth,'Accept':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=8) as response:raw=response.read(512*1024+1)
            if len(raw)>512*1024:raise ValueError('bounded history response required')
            value=json.loads(raw);rows=value.get('data',[])
            history.append({'item':item,'status':'read','rows':len(rows),'availability_class':'retrospective_persistence_event_times','as_served_native_freshness_qualified':False})
        except Exception:history.append({'item':item,'status':'unavailable','as_served_native_freshness_qualified':False})
    stores=[];root=Path(directory)
    for filename in ('advice.sqlite','shade-observations.sqlite'):
        path=root/filename
        if not path.exists():stores.append({'owner':filename,'status':'not_configured'});continue
        if path.is_symlink() or path.resolve()!=path or path.stat().st_mode&0o077:raise ValueError('private canonical history required')
        stop=time.monotonic()+2;db=sqlite3.connect('file:'+urllib.parse.quote(str(path))+'?mode=ro',uri=True,timeout=1)
        try:
            db.set_progress_handler(lambda:1 if time.monotonic()>stop else 0,1000);db.execute('BEGIN')
            names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")};counts={}
            for table in ('events','physical_feedback','reports','shade_predictions','shade_scores','shade_episodes'):
                if table in names:counts[table]=db.execute('SELECT count(*) FROM '+table).fetchone()[0]
            stores.append({'owner':filename,'status':'read_only','counts':counts})
        finally:db.close()
    human=[]
    for filename,key in (('advice-feedback.json','events'),('advice-operator-state.json','declarations')):
        path=root/filename
        if not path.exists():human.append({'owner':filename,'status':'not_configured'});continue
        from household_observation import _private_file
        value=json.loads(_private_file(path,262144)[0]);human.append({'owner':filename,'status':'read_only','records':len(value[key]),'physical_confirmation_implied':False})
    return dict(schema='earthship-shared-state-learning-evidence-inventory/v1',checked_at=datetime.now(timezone.utc).isoformat(),start=start,end=end,
      histories=history,existing_journals=stores,human_records=human,production_changed=False,
      limitations=['Persistence timestamps do not by themselves establish native acquisition freshness or historical information availability.',
       'Existing native thermal predictions remain the baseline; missing action labels do not erase useful temperature history.',
       'Behavior-conditioned demand needs qualified device/behavior labels, not cloud cover inferred as curtailment.'])

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--start',required=True);p.add_argument('--end',required=True);p.add_argument('--output',required=True,type=Path);a=p.parse_args(argv)
    report=inspect_context(directory=Path.home()/'.local/state/household-intel',environment=Path.home()/'.config/hex/openhab.env',start=a.start,end=a.end)
    import os
    fd=os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(report,stream,indent=2);stream.write('\n')
    print(json.dumps({'status':'read_only_context_audited','histories':report['histories'],'existing_journals':report['existing_journals']}))
    return 0
if __name__=='__main__':raise SystemExit(main())
