from pathlib import Path
import json
import pytest
import maintain_multiday_schedule as job


def test_threshold_and_interruption():
    assert not job.eligible(447,False)
    assert job.eligible(448,False) and job.eligible(512,False)
    for count,pending in [(449,True),(385,True),(513,False)]:
        with pytest.raises(ValueError):
            job.eligible(count,pending)


def test_learner_and_host_take_priority():
    ok=dict(available_kib=7*1024**2,pressure={'some':0,'full':0},until_fit=7200,
            since_fit=7200,active=False)
    assert job.healthy(**ok)
    for change in [dict(available_kib=5*1024**2),dict(pressure={'some':0}),
                   dict(pressure={'some':1,'full':0}),dict(active=True),
                   dict(since_fit=6600),dict(until_fit=1200)]:
        assert not job.healthy(**{**ok,**change})


def test_plan_must_preserve_installed_owner_and_mature_batch():
    plan=dict(active_origins=449,origins=list(range(64)))
    doc=dict(binding={'selector':'a'},plan=plan)
    job.check_plan(doc,doc['binding'])
    with pytest.raises(ValueError):
        job.check_plan(doc,{'selector':'b'})
    plan['origins'].pop()
    with pytest.raises(ValueError):
        job.check_plan(doc,doc['binding'])


@pytest.mark.parametrize('mode', [
    'preview', 'busy', 'ok', 'interrupted', 'bad_readback', 'duplicate',
    'reversed', 'wrong_report', 'wrong_origin', 'malformed', 'wrong_owner',
    'missing_proof', 'query', 'write', 'wrong_count',
])
def test_only_verified_commit_can_clear_pending(tmp_path,monkeypatch,mode):
    owner=tmp_path/'owner'
    state=tmp_path/'work'
    state.mkdir()
    (owner/'outcomes').mkdir(parents=True)
    (owner/'outcomes/multiday-index.json').write_text(json.dumps({'origins':list(range(449))}))
    expected={'owner_store':str(owner)}
    for name in ('SELECTION.path','rollover-multiday-schedule.py'):
        (tmp_path/name).touch()
    monkeypatch.setattr(job,'verify_package',lambda p:(p,'python',expected))
    monkeypatch.setattr(job,'headroom',lambda:True)
    monkeypatch.setattr(job,'quiet',lambda:mode!='busy')
    monkeypatch.setattr(job.time,'sleep',lambda n:None)
    ticks=iter([0,370])
    monkeypatch.setattr(job.time,'monotonic',lambda:next(ticks))
    monkeypatch.setattr(job.shutil,'disk_usage',lambda p:type('Disk',(),{'free':2**31}))
    writes=[]
    def run(cmd,*,cwd,**kwargs):
        if cmd[0]=='bash':
            assert (state/'pending').read_text()==str(cwd)
            writes.append(cmd)
            # A new issue arrived while waiting. The committed plan supersedes
            # the earlier rehearsal, including its active count.
            entries = [dict(origin=f'origin-{i}', report_id=f'{i:064x}') for i in range(64)]
            intent = dict(direction='forward', binding=expected,
                          plan=dict(active_origins=450, origins=entries))
            if mode == 'wrong_owner':
                intent['binding'] = {}
            (cwd/'plan-attempt-1/forward-intent.json').write_text(json.dumps(intent))
            if mode=='interrupted':
                raise RuntimeError()
        else:
            assert cmd[:4]==['bwrap','--ro-bind','/','/']
            if 'plan' in cmd:
                (cwd/'plan-attempt-1/plan.json').write_text(json.dumps(
                    dict(binding=expected,plan=dict(active_origins=449,origins=list(range(64))))))
            if Path(cmd[-2]).name=='verify-forward.py':
                intent = json.loads((cwd/'plan-attempt-1/forward-intent.json').read_bytes())
                entries = intent['plan']['origins']
                replay = [dict(entries[0], packed=True), dict(entries[-1], packed=False)]
                if mode == 'duplicate':
                    replay[1] = replay[0]
                if mode == 'reversed':
                    replay.reverse()
                if mode == 'wrong_report':
                    replay[0]['report_id'] = entries[1]['report_id']
                if mode == 'wrong_origin':
                    replay[-1]['origin'] = entries[1]['origin']
                if mode == 'malformed':
                    replay = [1, 2]
                count = 449 if mode == 'wrong_count' else 450
                proof = dict(before_active=count, after_active=count-64,
                             before_archived=320, after_archived=384,
                             unchanged_existing_membership=mode != 'bad_readback',
                             observation_queries=int(mode == 'query'),
                             production_writes=mode == 'write', report_replay=replay)
                if mode == 'missing_proof':
                    del proof['production_writes']
                (cwd/'VERIFIED-FORWARD.private.json').write_text(json.dumps(proof))
    monkeypatch.setattr(job.subprocess,'run',run)
    if mode not in ('preview', 'busy', 'ok'):
        with pytest.raises((RuntimeError,ValueError)):
            job.maintain(tmp_path,state,True)
        assert (state/'pending').exists()
        with pytest.raises(ValueError,match='unverified'):
            job.maintain(tmp_path,state,True)
    else:
        job.maintain(tmp_path,state,mode!='preview')
        assert not (state/'pending').exists()
    assert len(writes)==int(mode not in ('preview','busy'))


def test_retained_attempts_do_not_block_or_move(tmp_path, monkeypatch):
    for number in range(512):
        (tmp_path / f'batch-{number}').mkdir()
    old = tmp_path / 'batch-0' / 'verified'
    old.write_text('original evidence')
    monkeypatch.setattr(job.shutil, 'disk_usage', lambda p: type('Disk', (), {'free': 2**30}))
    gmtime = job.time.gmtime
    monkeypatch.setattr(job.time, 'gmtime', lambda: gmtime(1797811199))
    first = job.new_attempt(tmp_path)
    second = job.new_attempt(tmp_path)
    assert first != second and first.parent == second.parent
    assert first.parent == tmp_path / 'attempts-2026-12-20'
    monkeypatch.setattr(job.time, 'gmtime', lambda: gmtime(1797811200))
    third = job.new_attempt(tmp_path)
    assert third.parent == tmp_path / 'attempts-2026-12-21'
    assert first.is_dir() and second.is_dir() and third.is_dir()
    assert old.read_text() == 'original evidence'


def test_evidence_reserve_and_local_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(job.shutil, 'disk_usage', lambda p: type('Disk', (), {'free': 2**30-1}))
    with pytest.raises(ValueError, match='disk reserve'):
        job.new_attempt(tmp_path)
    assert not list(tmp_path.iterdir())
    monkeypatch.setattr(job.shutil, 'disk_usage', lambda p: type('Disk', (), {'free': 2**30}))
    fixed = job.time.gmtime(1797811200)
    monkeypatch.setattr(job.time, 'gmtime', lambda: fixed)
    day = tmp_path / 'attempts-2026-12-21'
    day.symlink_to(tmp_path)
    with pytest.raises(ValueError, match='local evidence'):
        job.new_attempt(tmp_path)
