import pytest

from review_worker_owners import attribute

UNIT = 'example.service'
KEY = 'b'*64
BOOT = 'a'*64


def fixture():
    samples = [dict(at=t, key=KEY, owner=[UNIT, '12'], cpu=t, peak=300)
               for t in (4, 6)]
    events = [dict(at=t, boot=BOOT, unit=u, invocation=i*64, event=e)
              for t, u, i, e in [(1, UNIT, 'c', 'start'), (3, KEY, 'd', 'done'),
                                 (7, KEY, 'd', 'account'), (8, UNIT, 'c', 'done')]]
    events[2].update(cpu_ns=8000, peak_bytes=310)
    return samples, events


def run(samples, events):
    return attribute(samples, events, boot=BOOT, begin=0, end=10)


def test_one_receipt_per_scope():
    samples, events = fixture()
    events.extend([dict(e, unit='other.service', invocation='e'*64)
                   for e in (events[0], events[-1])])
    report = run(samples, events)
    assert report['matched'] == [dict(key=KEY, unit=UNIT, invocation='c'*64,
                                     cpu_ns=8000, peak_bytes=310, result='done')]
    assert not report['excluded']


@pytest.mark.parametrize('index', range(4))
def test_missing_receipt(index):
    samples, events = fixture()
    events.pop(index)
    report = run(samples, events)
    assert not report['matched'] and KEY in report['excluded']


def test_no_ancestry_no_attribution():
    samples, events = fixture()
    for sample in samples:
        sample['owner'] = None
    assert not run(samples, events)['matched']
    assert not run([], events)['matched']


@pytest.mark.parametrize('damage', ['boot', 'owner', 'parent', 'reuse', 'counter', 'peak',
                                     'receipt', 'duplicate', 'late', 'extra', 'bad_metric'])
def test_conflict(damage):
    samples, events = fixture()
    if damage == 'boot':
        events[0]['boot'] = 'f'*64
    elif damage == 'owner':
        samples[0]['owner'][0] = 'other.service'
    elif damage == 'parent':
        samples[0]['owner'][1] = '13'
    elif damage == 'reuse':
        events[2]['invocation'] = 'a'*64
    elif damage == 'counter':
        samples[1]['cpu'] = 2
    elif damage == 'peak':
        events[2]['peak_bytes'] = 299
    elif damage == 'receipt':
        events[2]['cpu_ns'] = 1
    elif damage == 'duplicate':
        events.append(events[2])
    elif damage == 'late':
        events[2]['at'] = 5
    elif damage == 'extra':
        events.extend([dict(e, invocation='a'*64) for e in (events[0], events[-1])])
    else:
        events[2]['cpu_ns'] = float('nan')
    with pytest.raises(ValueError):
        run(samples, events)


def test_unknown_accounting_and_boundary():
    samples, events = fixture()
    del events[2]['peak_bytes']
    assert not run(samples, events)['matched']
    samples, events = fixture()
    events[1]['at'] = 0
    assert not attribute(samples, events, boot=BOOT, begin=2, end=10)['matched']


def test_multiple_workers_same_service_and_failure():
    samples, events = fixture()
    samples.extend([dict(s, key='e'*64) for s in list(samples)])
    events[-1]['event'] = 'failed'
    events.extend([dict(e, unit='e'*64, invocation='f'*64) for e in events[1:3]])
    report = run(samples, events)
    assert [r['result'] for r in report['matched']] == ['failed', 'failed']
