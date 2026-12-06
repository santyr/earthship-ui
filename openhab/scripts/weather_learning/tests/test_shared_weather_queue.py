from datetime import datetime, timedelta
import pytest
from test_cycle_weather_custody import custody,selected,serving,NOW
from learning_fixtures import receipt as temperature_receipt,EPOCH
from household.state_publication import publish_household_state
from household.weather_originals import confirm_weather_publication
from household.shared_weather_queue import SharedWeatherQueue,monitor_shared_weather,shared_weather_scope
from weather_learning.shadow import ShadowStore
from weather_learning.marginal_outcomes import observation_key, temperature_observation


def setup(tmp_path,custody):
 state,evidence=custody;root=tmp_path/'shared'
 publish_household_state(state,store=root,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
 emission=confirm_weather_publication(state,store=root,now=state['published_at'],guard=lambda:None,maximum_store_bytes=16*1024**2)
 queue=SharedWeatherQueue(ShadowStore(tmp_path/'outcomes'),root);return queue,emission,state


def test_shared_queue_reuses_existing_database_and_deduplicates_confirmations(tmp_path,custody):
 queue,emission,state=setup(tmp_path,custody)
 assert queue.db.name=='production-scores.sqlite3'
 queue.register_shared(emission['emission_id'])
 other=confirm_weather_publication(state,store=queue.shared_store,now=(NOW+timedelta(seconds=4)).isoformat(),guard=lambda:None,maximum_store_bytes=16*1024**2)
 queue.register_shared(other['emission_id'])
 with queue.connect() as db:
  assert db.execute('SELECT COUNT(*) FROM shared_weather_targets').fetchone()[0]==len(emission['score_rows'])
  assert db.execute('PRAGMA max_page_count').fetchone()[0]*db.execute('PRAGMA page_size').fetchone()[0]==512*1024**2


def test_shared_monitor_scores_original_once_within_allowance(tmp_path,custody,monkeypatch):
 queue,emission,state=setup(tmp_path,custody);now=NOW.replace(minute=0)+timedelta(hours=1,minutes=3);calls=[]
 def read(work,assessed):
  calls.append(work)
  assert work['kind']=='temperature'
  at=__import__('datetime').datetime.fromisoformat(work['end'])
  return temperature_observation(temperature_receipt(at,celsius=12),target=at,acquired_at=now,sensor_epoch=EPOCH,observation_policy_sha256='c'*64)
 args=dict(now=now,observation_policy_sha256='c'*64,read_observation=read,limit=1,clock_now=lambda:now,guard=lambda:None)
 paused=monitor_shared_weather(queue,**args,can_start_target=lambda:False)
 assert paused['observations_attempted']==0 and paused['pending']>0 and not calls
 r=monitor_shared_weather(queue,**args)
 assert r['completed_scores']==r['new_scores']==r['observations_attempted']==1 and len(calls)==1
 r=monitor_shared_weather(queue,**args);assert r['completed_scores']==1 and r['new_scores']==0 and r['observations_attempted']==0
 # Retain the captured observation but replay against the same as-issued row.
 with queue.connect() as db:
  original=db.execute('SELECT body FROM shared_weather_scores').fetchone()[0]
  db.execute('DELETE FROM shared_weather_scores')
 monkeypatch.setattr('household.shared_weather_queue.read_shared_weather_emission',
                     lambda *a:pytest.fail('retained observation performed a second membership check'))
 replay=monitor_shared_weather(queue,**args)
 assert replay['new_scores']==replay['observations_attempted']==1 and len(calls)==1
 with queue.connect() as db:
  assert db.execute('SELECT body FROM shared_weather_scores').fetchone()[0]==original


def test_zero_shared_allowance_never_reads_observations(tmp_path,custody):
 queue,_,_=setup(tmp_path,custody)
 r=monitor_shared_weather(queue,now=NOW+timedelta(days=1),observation_policy_sha256='c'*64,
     read_observation=lambda *a:pytest.fail('zero allowance acquired labels'),limit=0,clock_now=lambda:NOW+timedelta(days=1),guard=lambda:None)
 assert r['observations_attempted']==0 and r['pending']>0


def test_missing_label_is_queried_once_per_window_in_each_pass(tmp_path, monkeypatch):
    queue = SharedWeatherQueue(ShadowStore(tmp_path/'outcomes'), tmp_path/'shared')
    now = NOW.replace(minute=0) + timedelta(hours=3, minutes=3)
    first = now.replace(minute=0) - timedelta(hours=2)
    second = first + timedelta(hours=1)
    targets = [('a', first), ('b', first), ('c', second)]
    with queue.connect() as db:
        db.executemany('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)', [
            (key, key, key, end.isoformat(), (end-timedelta(hours=1)).isoformat(), 'wind')
            for key, end in targets
        ])
    validated, reads = [], []

    def emission(store, pin):
        assert store == queue.shared_store
        validated.append(pin)
        return {'score_rows': [{'row_sha256': pin}]}, None, None

    def read(work, assessment):
        reads.append((work['end'], assessment))
        return None

    monkeypatch.setattr('household.shared_weather_queue.read_shared_weather_emission', emission)
    for assessment in (now, now + timedelta(hours=1)):
        result = monitor_shared_weather(queue, now=assessment, observation_policy_sha256='c'*64,
            read_observation=read, limit=3, clock_now=lambda: assessment, guard=lambda: None,
            prepared_recovery={})
        assert result['observations_attempted'] == 3
        assert result['raw_observation_callbacks'] == 2
        assert result['qualification_failures_by_stage'] == {}
        assert result['withheld'] == {'missing_outcome': 3}
        assert result['new_scores'] == 0
        with queue.connect() as db:
            assert db.execute('SELECT id,retry,reason FROM shared_weather_attempts ORDER BY id').fetchall() == [
                (key, (assessment+timedelta(hours=1)).isoformat(), 'missing_outcome') for key, _ in targets
            ]
    assert validated == ['a', 'b', 'c'] * 2
    assert reads == [(target.isoformat(), assessment)
                     for assessment in (now, now+timedelta(hours=1)) for target in (first, second)]


def test_recovery_skips_known_and_fills_allowance_across_wrap(tmp_path,custody,monkeypatch):
 queue,_,_=setup(tmp_path,custody)
 root=queue.shared_store/'weather-emissions'
 # Use synthetic filenames only for selection; validation is separately tested.
 for path in root.glob('*.json'):path.unlink()
 pins=[format(i,'064x') for i in range(40)]
 for pin in pins:(root/(pin+'.json')).write_text('{}')
 with queue.connect() as db:
  for pin in pins[:10]:db.execute('INSERT INTO shared_weather_emissions VALUES(?,?)',(pin,'known'))
  db.execute('INSERT INTO shared_weather_recovery VALUES(1,?)',(pins[37]+'.json',))
 seen=[]
 def register(pin):
  seen.append(pin)
  with queue.connect() as db:db.execute('INSERT INTO shared_weather_emissions VALUES(?,?)',(pin,'new'))
  return True
 monkeypatch.setattr(queue,'register_shared',register)
 report=queue.recover_shared(guard=lambda:None,limit=32)
 assert report['archive_receipts_at_scan']==40 and report['unindexed_at_scan']==30
 assert report['inspected']==report['recovered']==30
 assert seen==pins[38:]+pins[10:38]
 following=queue.recover_shared(guard=lambda:None)
 assert following['archive_receipts_at_scan']==40
 assert following['unindexed_at_scan']==following['inspected']==0


def test_validated_legacy_receipt_is_remembered_without_targets(tmp_path,custody,monkeypatch):
 import household.shared_weather_queue as module
 queue,_,_=setup(tmp_path,custody)
 monkeypatch.setattr(module,'read_shared_weather_emission',lambda *a:({'schema':'earthship-confirmed-shared-weather-emission/v1','production_issue_id':'a'*64},None,None))
 assert queue.register_shared('b'*64) is False
 with queue.connect() as db:
  assert db.execute('SELECT issue FROM shared_weather_emissions WHERE id=?',('b'*64,)).fetchone()==('a'*64,)
  assert db.execute('SELECT COUNT(*) FROM shared_weather_targets').fetchone()[0]==0


def test_invalid_recovery_remains_retryable(tmp_path,custody,monkeypatch):
 queue,_,_=setup(tmp_path,custody)
 def reject(pin):raise ValueError('invalid original')
 monkeypatch.setattr(queue,'register_shared',reject)
 first=queue.recover_shared(guard=lambda:None)
 second=queue.recover_shared(guard=lambda:None)
 assert first['unindexed_at_scan']==second['unindexed_at_scan']==1
 assert first['invalid']==second['invalid']==1
 assert first['recovered']==second['recovered']==0

def test_timed_discovery_resumes_after_last_attempt(tmp_path,custody,monkeypatch):
 import household.shared_weather_queue as module
 from types import SimpleNamespace
 queue,_,_=setup(tmp_path,custody)
 root=queue.shared_store/'weather-emissions'
 for path in root.glob('*.json'):path.unlink()
 pins=[format(i,'064x') for i in range(3)]
 for pin in pins:(root/(pin+'.json')).write_text('{}')
 seen=[]
 def register(pin):
  seen.append(pin)
  raise ValueError('retryable receipt')
 monkeypatch.setattr(queue,'register_shared',register)
 for ticks,expected in [([0,0,24],[pins[0]]),([30,54],[]),([60,60,84],[pins[1]])]:
  monkeypatch.setattr(module,'time',SimpleNamespace(monotonic=iter(ticks).__next__))
  seen.clear()
  report=queue.recover_shared(guard=lambda:None,seconds=24)
  assert report['time_limited'] and report['unindexed_at_scan']==3
  assert report['inspected']==report['invalid']==len(expected)
  assert seen==expected


@pytest.mark.parametrize('expired,expected_expired,expected_reads',[(1,1,1),(49,47,1)])
def test_expired_targets_allow_bounded_lookahead(tmp_path,custody,expired,expected_expired,expected_reads):
 queue,emission,_=setup(tmp_path,custody)
 queue.register_shared(emission['emission_id'])
 now=NOW.replace(minute=0)+timedelta(hours=1,minutes=3)
 old=(now-timedelta(days=8)).isoformat()
 with queue.connect() as db:
  db.executemany('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)',[
   (f'expired-{i}',emission['emission_id'],'unread',old,old,'temperature') for i in range(expired)])
 calls=[]
 def read(work,assessed):
  calls.append(work)
  assert work['end']!=old
 result=monitor_shared_weather(queue,now=now,observation_policy_sha256='c'*64,
  read_observation=read,limit=1,clock_now=lambda:now,guard=lambda:None,prepared_recovery={})
 assert result['expired']==result['withheld']['expired']==expected_expired
 assert result['observations_attempted']==len(calls)==expected_reads
 assert result['withheld'].get('missing_outcome',0)==expected_reads


def test_invalid_original_consumes_validation_slot(tmp_path,custody):
 queue,emission,_=setup(tmp_path,custody)
 queue.register_shared(emission['emission_id'])
 now=NOW.replace(minute=0)+timedelta(hours=1,minutes=3)
 recent=(now-timedelta(minutes=4)).isoformat()
 with queue.connect() as db:
  db.execute('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)',
             ('unqualified','0'*64,'unread',recent,recent,'temperature'))
 result=monitor_shared_weather(queue,now=now,observation_policy_sha256='c'*64,
  read_observation=lambda *a:pytest.fail('invalid original spent a label read'),limit=1,
  clock_now=lambda:now,guard=lambda:None,prepared_recovery={})
 assert result['withheld']=={'original_or_outcome_unqualified':1}
 assert result['qualification_failures_by_stage']=={'forecast_confirmation':1}
 assert result['observations_attempted']==result['raw_observation_callbacks']==0


def test_known_receipt_lookup_uses_bounded_pages_and_checks_cancellation():
    import sqlite3
    from pathlib import Path
    paths = [Path(f'{i:064x}.json') for i in range(259)]
    known = {p.stem for p in paths[::3]}
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE shared_weather_emissions (id TEXT PRIMARY KEY)')
        db.executemany('INSERT INTO shared_weather_emissions VALUES (?)', [(pin,) for pin in known])
        statements = []
        db.set_trace_callback(statements.append)
        lookup = SharedWeatherQueue._known_emission_ids
        assert lookup(db, [], lambda: None) == set()
        assert statements == []
        assert lookup(db, paths, lambda: None) == known
        assert len(statements) == 3
        statements.clear()
        def cancel_after_page():
            if statements:
                raise TimeoutError('cancelled')
        with pytest.raises(TimeoutError, match='cancelled'):
            lookup(db, paths, cancel_after_page)
        assert len(statements) == 1


def test_retry_gets_its_turn_without_repeatedly_displacing_waiting_targets(tmp_path):
    queue = SharedWeatherQueue(ShadowStore(tmp_path/'outcomes'), tmp_path/'shared')
    scope = 'observation-policy'
    with queue.connect() as db:
        for key, hours in [('old', -2), ('waiting', -1), ('later', 2)]:
            target = (NOW + timedelta(hours=hours)).isoformat()
            db.execute('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)',
                       (key, 'issue', key, target, target, 'temperature'))

    def first(hours):
        return queue.due_shared(scope, NOW + timedelta(hours=hours), 1)[0][0]

    assert first(0) == 'old'
    queue.defer_shared(scope, 'old', NOW, 'missing_outcome')
    assert first(1) == 'waiting'
    with queue.connect() as db:
        db.execute('INSERT INTO shared_weather_scores VALUES(?,?,?)', (scope, 'waiting', '{}'))
    assert first(3) == 'old'
    queue.defer_shared(scope, 'old', NOW + timedelta(hours=3), 'missing_outcome')
    assert first(4) == 'later'


def test_recent_declared_receipts_share_discovery_without_skipping_archive(tmp_path):
    import json
    import os
    paths = []
    for i in range(44):
        pin = f'{i:064x}'
        path = tmp_path / (pin + '.json')
        path.write_text(json.dumps({'emission_id': pin, 'score_rows': [i] if i % 2 else []}))
        path.chmod(0o600)
        os.utime(path, ns=(1000+i,1000+i))
        paths.append(path)
    paths[43].write_text('invalid')
    order = SharedWeatherQueue._discovery_order(paths, 8, lambda: None)
    assert order == [(paths[0],True)] + [(paths[i],False) for i in (41,39,37,35)] + [
        (paths[i],True) for i in (1,2,3)]
    assert SharedWeatherQueue._discovery_order(paths, 1, lambda: None) == [(paths[0],True)]


def test_priority_attempt_does_not_move_resume_cursor(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from household import shared_weather_queue as module
    queue = SharedWeatherQueue(ShadowStore(tmp_path/'outcomes'), tmp_path/'shared')
    root = queue.shared_store/'weather-emissions'
    root.mkdir(parents=True)
    pins = [f'{i:064x}' for i in range(4)]
    for pin in pins:
        path = root/(pin+'.json')
        path.write_text('{"emission_id":"'+pin+'","score_rows":[1]}')
        path.chmod(0o600)
    seen = []
    monkeypatch.setattr(queue,'register_shared',lambda pin: seen.append(pin) or False)
    monkeypatch.setattr(module,'time',SimpleNamespace(monotonic=iter([0,0,0,24]).__next__))
    report = queue.recover_shared(guard=lambda:None,limit=3,seconds=24)
    assert report['time_limited'] and seen==[pins[0],pins[3]]
    with queue.connect() as db:
        assert db.execute('SELECT after_name FROM shared_weather_recovery').fetchone()==(pins[0]+'.json',)


def test_pending_maturity_respects_source_deadlines_and_policy_scope(tmp_path):
    queue = SharedWeatherQueue(ShadowStore(tmp_path/'outcomes'), tmp_path/'shared')
    tick = timedelta(microseconds=1)
    ages = (timedelta(minutes=2)-tick,timedelta(minutes=2),timedelta(days=6)-tick,
            timedelta(days=6),timedelta(days=7),timedelta(days=7)+tick)
    with queue.connect() as db:
        for i,age in enumerate(ages):
            end = (NOW-age).isoformat()
            db.execute('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)',
                       (str(i),'issue',str(i),end,end,'temperature'))
        db.execute("INSERT INTO shared_weather_scores VALUES('other','5','{}')")
        db.execute("INSERT INTO shared_weather_attempts VALUES('other','3',?,'expired')",(NOW.isoformat(),))
        expected = dict(immature=1,open=2,deadline_within_24h=2,past_deadline=1)
        assert queue.pending_maturity(db,'active',NOW)==expected
        db.execute("INSERT INTO shared_weather_scores VALUES('active','2','{}')")
        db.execute("INSERT INTO shared_weather_attempts VALUES('active','5',?,'expired')",(NOW.isoformat(),))
        assert queue.pending_maturity(db,'active',NOW)==dict(expected,open=1,past_deadline=0)


def test_overdue_wind_shares_slots_with_older_temperature_and_open_work(tmp_path):
    queue = SharedWeatherQueue(ShadowStore(tmp_path/'outcomes'), tmp_path/'shared')
    with queue.connect() as db:
        for kind, days, count in [('temperature', 10, 70), ('wind', 9, 4), ('temperature', 1, 12)]:
            for i in range(count):
                target = (NOW - timedelta(days=days, minutes=i)).isoformat()
                key = f'{days}-{i}'
                db.execute('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)',
                           (key, 'issue', key, target, target, kind))
    queue.defer_shared('scope', '9-3', NOW, 'missing_outcome')
    selected = queue.due_shared('scope', NOW, 12)
    overdue = [row for row in selected if row[0].split('-')[0] != '1']
    assert [row[0] for row in overdue] == ['10-69','9-2','10-68','9-1','10-67','9-0']
    assert len({row[0] for row in selected}) == 12


def test_open_wind_gets_a_turn_and_respects_retry(tmp_path):
    queue = SharedWeatherQueue(ShadowStore(tmp_path/'outcomes'), tmp_path/'shared')
    with queue.connect() as db:
        for i in range(80):
            kind = 'temperature' if i < 76 else 'wind'
            key = str(i)
            target = (NOW - timedelta(hours=90-i)).isoformat()
            db.execute('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)',
                       (key, 'issue', key, target, target, kind))
    queue.defer_shared('scope', '76', NOW, 'missing_outcome')
    assert [row[0] for row in queue.due_shared('scope', NOW, 5)] == ['0','77','1','78','2']


def test_imminent_observation_gets_one_shared_slot_before_original_deadline(tmp_path):
    queue = SharedWeatherQueue(ShadowStore(tmp_path/'outcomes'), tmp_path/'shared')
    cutoff = NOW - timedelta(days=7)
    recent = NOW - timedelta(days=3)
    imminent = cutoff + timedelta(minutes=8)
    with queue.connect() as db:
        targets = [
            ('past', cutoff - timedelta(seconds=1), 'wind'),
            ('at-deadline', cutoff, 'wind'),
            ('retry-not-due', cutoff + timedelta(minutes=2), 'wind'),
            ('routine-temperature', recent, 'temperature'),
            *((f'imminent-{i}', imminent, 'wind') for i in range(7)),
            *((f'routine-wind-{i:02d}', recent + timedelta(minutes=i), 'wind') for i in range(64)),
        ]
        db.executemany('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)', [
            (key, 'issue', 'row', end.isoformat(),
             (end - timedelta(hours=1) if kind == 'wind' else end).isoformat(), kind)
            for key, end, kind in targets
        ])
        db.executemany('INSERT INTO shared_weather_attempts VALUES(?,?,?,?)', [
            ('scope', key, retry.isoformat(), 'missing_outcome')
            for key, retry in [
                ('retry-not-due', NOW + timedelta(seconds=1)),
                *((f'imminent-{i}', NOW - timedelta(hours=15)) for i in range(7)),
            ]
        ])

    assert [row[0] for row in queue.due_shared('scope', NOW, 1)] == ['imminent-0']
    selected = [row[0] for row in queue.due_shared('scope', NOW, 48)]
    assert len(set(selected)) == len(selected) == 48
    assert [key for key in selected if key.startswith('imminent-')] == ['imminent-0']
    assert 'routine-temperature' in selected and 'past' in selected
    assert 'retry-not-due' not in selected


def test_old_declaration_can_fill_unused_recent_priority_slot(tmp_path):
    import json
    import os
    paths = []
    for index in range(64):
        path = tmp_path / (f'{index:064x}' + '.json')
        path.write_text(json.dumps({'emission_id': path.stem, 'score_rows': [1] if index in (2, 63) else []}))
        path.chmod(0o600)
        os.utime(path, ns=(1000 + index, 1000 + index))
        paths.append(path)
    order = SharedWeatherQueue._discovery_order(paths, 32, lambda: None)
    assert order[:3] == [(paths[0], True), (paths[63], False), (paths[2], False)]
    assert len(dict(order)) == len(order) == 32


@pytest.mark.parametrize('blocked', [None, 'retry', 'missing', 'other_policy', 'future', 'already_scored'])
def test_retained_label_rotates_into_one_slot_without_displacing_imminent_acquisition(tmp_path, blocked):
    state = ShadowStore(tmp_path/'outcomes')
    queue = SharedWeatherQueue(state, tmp_path/'shared')
    now = datetime.fromisoformat('2026-11-29T08:52:29+00:00')
    target = datetime.fromisoformat('2026-11-28T16:00:00+00:00')
    ordinary = datetime.fromisoformat('2026-11-26T16:00:00+00:00')
    imminent = now-timedelta(days=7)+timedelta(minutes=5)
    policy = 'c'*64
    targets = [('near-deadline',imminent),('ready',target)]
    targets.extend((f'old-{index:02}',ordinary) for index in range(64))
    with queue.connect() as db:
        db.executemany('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)',[
            (key,'issue','row',at.isoformat(),at.isoformat(),'temperature') for key,at in targets])
        if blocked=='retry':
            db.execute("INSERT INTO shared_weather_attempts VALUES('scope','ready',?,'missing_outcome')",
                       ((now+timedelta(seconds=1)).isoformat(),))
        if blocked=='already_scored':
            db.execute("INSERT INTO shared_weather_scores VALUES('scope','ready','{}')")
    if blocked!='missing':
        selected_policy='d'*64 if blocked=='other_policy' else policy
        acquired=now+timedelta(seconds=1) if blocked=='future' else target+timedelta(seconds=30)
        label=temperature_observation(temperature_receipt(target),target=target,
            acquired_at=acquired,sensor_epoch=EPOCH,observation_policy_sha256=selected_policy)
        work=dict(kind='temperature',start=target.isoformat(),end=target.isoformat())
        key=observation_key(work,selected_policy)
        state._write(state.root/'weather-outcomes'/(key+'.marginal.json'),label.to_dict(),immutable=True)
    baseline=queue.due_shared('scope',now,48)
    assert baseline[0][0]=='near-deadline' and all(row[0]!='ready' for row in baseline)
    selected=queue.due_shared('scope',now,48,observation_policy_sha256=policy)
    if blocked is None:
        assert selected[1][0]=='ready'
        assert [selected[0],*selected[2:]]==baseline[:-1]
        assert queue.due_shared('scope',now,1,observation_policy_sha256=policy)==baseline[:1]
    else:
        assert selected==baseline

@pytest.mark.parametrize('stage', ['retained_observation', 'observation_acquisition',
                                  'observation_admission', 'original_score_replay'])
def test_unqualified_outcome_reports_fixed_failure_stage_without_changing_retry(
        tmp_path, custody, monkeypatch, stage):
    queue, emission, _ = setup(tmp_path, custody)
    queue.register_shared(emission['emission_id'])
    now = NOW.replace(minute=0) + timedelta(hours=1, minutes=3)
    policy = 'c' * 64
    [(key, _, _, end, start, kind)] = queue.due_shared(shared_weather_scope(policy), now, 1)
    if stage == 'retained_observation':
        path = queue.state.root / 'weather-outcomes' / (observation_key(dict(kind=kind, start=start, end=end), policy) + '.marginal.json')
        path.touch(mode=0o600)
        path.write_text('{}')
    if stage == 'original_score_replay':
        def refuse_score(*args, **kwargs):
            raise ValueError('private input must not enter report')
        monkeypatch.setattr('household.shared_weather_queue.score_shared_weather', refuse_score)

    def read(work, assessed):
        if stage == 'retained_observation':
            pytest.fail('invalid retained observation triggered reacquisition')
        if stage == 'observation_acquisition':
            raise ValueError('private source must not enter report')
        if stage == 'observation_admission':
            return {'not_an_original_observation': True}
        at = datetime.fromisoformat(work['end'])
        return temperature_observation(temperature_receipt(at, celsius=12), target=at, acquired_at=now,
                                       sensor_epoch=EPOCH, observation_policy_sha256=policy)

    report = monitor_shared_weather(queue, now=now, observation_policy_sha256=policy, read_observation=read,
                                    limit=1, clock_now=lambda: now, guard=lambda: None, prepared_recovery={})
    assert report['withheld'] == {'original_or_outcome_unqualified': 1}
    assert report['qualification_failures_by_stage'] == {stage: 1}
    assert report['raw_observation_callbacks'] == (0 if stage == 'retained_observation' else 1)
    assert report['new_scores'] == 0
    with queue.connect() as db:
        assert db.execute('SELECT id,retry,reason FROM shared_weather_attempts').fetchall() == [
            (key, (now+timedelta(hours=1)).isoformat(), 'original_or_outcome_unqualified')
        ]


def test_recent_wind_gets_one_slot_without_displacing_acquisition_deadline(tmp_path):
    state = ShadowStore(tmp_path/'outcomes')
    queue = SharedWeatherQueue(state, tmp_path/'shared')
    now = datetime.fromisoformat('2026-12-06T02:22:29+00:00')
    recent = now.replace(minute=0, second=0, microsecond=0)
    mature = [recent - timedelta(hours=offset) for offset in (1, 2, 3)]
    imminent = now - timedelta(days=7) + timedelta(minutes=5)
    old = recent - timedelta(days=2)
    rows = [('imminent', imminent, 'temperature')]
    rows.extend((f'old-{i:02}', old, 'wind' if i % 2 else 'temperature') for i in range(96))
    rows.extend((f'wind-{i}', hour, 'wind') for i, hour in enumerate(mature))
    rows.append(('immature', recent+timedelta(hours=1), 'wind'))
    with queue.connect() as db:
        db.executemany('INSERT INTO shared_weather_targets VALUES(?,?,?,?,?,?)',
            [(key,'issue','row',end.isoformat(),(end-timedelta(hours=1)).isoformat(),kind)
             for key,end,kind in rows])
        db.execute("INSERT INTO shared_weather_attempts VALUES ('scope','wind-0',?,'missing_outcome')",
                   ((now+timedelta(hours=1)).isoformat(),))
        db.execute("INSERT INTO shared_weather_scores VALUES ('scope','wind-1','{}')")
    baseline = queue.due_shared('scope', now, 48)
    assert baseline[0][0] == 'imminent'
    assert not any(row[0].startswith('wind-') for row in baseline)
    with_recent = queue.due_shared('scope', now, 48, observation_policy_sha256='a'*64)
    assert with_recent[0][0] == 'imminent' and with_recent[1][0] == 'wind-2'
    assert [with_recent[0], *with_recent[2:]] == baseline[:-1]
