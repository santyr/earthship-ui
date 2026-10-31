#!/usr/bin/env python3
"""Bounded read-only source inspection and isolated shadow rehearsal. No live writes."""
import argparse,json,os
from pathlib import Path
from datetime import datetime,timezone
from household.codec import canonical,loads,identity
from household.state_cycle import assemble_cycle_state
from household.state_publication import publish_household_state,read_current
from household_observation import _private_file

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path);p.add_argument('--energy',type=Path);p.add_argument('--component',type=Path)
    p.add_argument('--producer-revision',required=True);p.add_argument('--current-selected',action='store_true');p.add_argument('--shadow-store',type=Path,required=True)
    a=p.parse_args(argv);os.umask(0o077)
    target=a.shadow_store.absolute()
    # Shadow rehearsal cannot overwrite the operational household-intel namespace.
    live=Path.home()/'.local/state/household-intel'
    if target==live or live in target.parents:raise ValueError('isolated shadow namespace required')
    originals=[]
    def read(path,limit):
        original=_private_file(path,limit);originals.append((path,original));return loads(original[0])
    def guard():
        for path,original in originals:
            if _private_file(path,len(original[0])+1)!=original:raise ValueError('retained audit source changed')
    if a.current_selected:
        if a.plan or a.energy:raise ValueError('one source selection mode required')
        from household_native_training import effective_selection
        from component_household_files import read_current_originals,unchanged_current
        before=effective_selection();current=read_current_originals(before['stage'],live/'observation.json',guard=guard)
        if current is None:raise ValueError('current completed cycle unavailable')
        plan=current['plan'];energy=current['energy']
        originals.extend([(current['originals'][0],current['originals'][1]),(current['originals'][2],current['originals'][3])])
        def selected_guard():
            guard();unchanged_current(current)
            if effective_selection()!=before:raise ValueError('selected owner changed')
    else:
        if not a.plan or not a.energy:raise ValueError('explicit immutable plan and energy originals required')
        plan=read(a.plan,2097152);energy=read(a.energy,262144);selected_guard=guard
    component=None if a.component is None else read(a.component,2097152)
    previous=read_current(target)
    state=assemble_cycle_state(record=plan,energy=energy,component=component,previous_state=previous,producer_revision=a.producer_revision,now=datetime.now(timezone.utc).isoformat())
    publish_household_state(state,store=target,expected_current_id=None if previous is None else previous['state_id'],guard=selected_guard)
    print(json.dumps({'status':'shadow_assembled','state_id':state['state_id'],'bundle_id':state['forecast']['bundle_id'],
      'origin':state['forecast']['origin'],'product_count':len(state['forecast']['products']),
      'custody_checked':True,'numerical_replay_performed':False,'production_changed':False,'automatic_actuation':False}))
    return 0
if __name__=='__main__':raise SystemExit(main())
