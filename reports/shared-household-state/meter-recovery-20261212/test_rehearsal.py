import pytest
from rehearsal import canonical, schedule, projected, isolated

KEY = 'a'*64
REF = {'marker_path':'example','marker_sha256':'b'*64,'report_path':'report','report_sha256':'c'*64}


def sample(n=0):
    return canonical(dict(schema=schedule.ARCHIVED_SCHEMA,cursor='d'*64+'.multiday-retention-v2.json',
                          archive={'e1':'e'*64},origins={format(i,'064x'):REF for i in range(n)}))


def test_exact_return_preserves_other_origins_archive_and_cursor():
    before = sample(3)
    after = projected(before, {KEY:REF})
    assert len(schedule._parse_index(after)['origins']) == 4
    assert projected(after,{KEY:REF},True) == before


def test_never_overwrites_active_or_reverts_a_newer_report():
    after = projected(sample(),{KEY:REF})
    with pytest.raises(ValueError,match='conflict'):
        projected(after,{KEY:REF})
    with pytest.raises(ValueError,match='changed'):
        projected(after,{KEY:dict(REF,report_sha256='d'*64)},True)


def test_preserve_unrelated_future_membership():
    second = {'e'*64:dict(REF,marker_path='other')}
    after = projected(projected(sample(),{KEY:REF}),second)
    assert projected(after,{KEY:REF},True) == projected(sample(),second)


def test_schedule_limits():
    with pytest.raises(ValueError):
        projected(sample(schedule.MAX_ORIGINS),{KEY:REF})
    with pytest.raises(ValueError):
        projected(sample(),{format(i,'064x'):REF for i in range(7)})
    with pytest.raises(ValueError):
        projected(sample(),{})


def test_refuse_actual_owner_and_writable_sources(tmp_path):
    for name in ('live/outcomes','mock/outcomes','mock/forecasts','mock/packages'):
        (tmp_path/name).mkdir(parents=True)
    with pytest.raises(ValueError,match='isolated'):
        isolated(tmp_path/'live',tmp_path)
    with pytest.raises(ValueError,match='read-only'):
        isolated(tmp_path/'mock',tmp_path)
