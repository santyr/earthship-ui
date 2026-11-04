"""Server transaction completion complements, rather than replaces, file leases."""
import pytest
from household.state_analytics_database_barrier import acquire_writer,drain_commits,KEY


class Connection:
    def __init__(self):
        self.autocommit=False;self.status=0;self.available=True
        self.readonly='on';self.closed=False;self.queries=[]
    def get_transaction_status(self):return self.status
    def set_session(self,**kwargs):self.session=kwargs;self.autocommit=kwargs['autocommit']
    def cursor(self):return self
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def execute(self,sql,params=None):self.queries.append((sql,params));self.sql=sql
    def fetchone(self):return (self.readonly,) if self.sql=='SHOW transaction_read_only' else (self.available,)
    def close(self):self.closed=True


@pytest.mark.parametrize('status',[0,2])
def test_writer_holds_shared_transaction_lock_without_commit_or_session_change(status):
    connection=Connection();connection.status=status
    acquire_writer(connection)
    assert connection.queries==[('SELECT pg_try_advisory_xact_lock_shared(%s)',(KEY,))]
    assert not connection.autocommit and not connection.closed and not hasattr(connection,'session')


@pytest.mark.parametrize('damage',['autocommit','active','failed','unknown'])
def test_writer_refuses_an_unprotected_transaction_before_sql(damage):
    connection=Connection()
    if damage=='autocommit':connection.autocommit=True
    else:connection.status={'active':1,'failed':3,'unknown':4}[damage]
    with pytest.raises(ValueError):acquire_writer(connection)
    assert not connection.queries


def test_writer_refuses_exclusive_database_owner_without_waiting():
    connection=Connection();connection.available=False
    with pytest.raises(ValueError,match='in flight'):acquire_writer(connection)


def test_collector_drains_in_a_separate_readonly_autocommit_connection():
    connection=Connection();calls=[]
    drain_commits(lambda:connection,guard=lambda:calls.append('guard'))
    assert connection.session==dict(readonly=True,autocommit=True)
    assert connection.queries==[("SET statement_timeout='2000ms'",None),
        ('SHOW transaction_read_only',None),('SELECT pg_try_advisory_xact_lock(%s)',(KEY,))]
    assert connection.closed and len(calls)>=2


@pytest.mark.parametrize('damage',['busy','readonly','pending','factory','guard'])
def test_failed_drain_cannot_qualify_a_snapshot_and_closes_its_connection(damage):
    connection=Connection()
    if damage=='busy':connection.available=False
    if damage=='readonly':connection.readonly='off'
    if damage=='pending':connection.status=2
    def factory():
        if damage=='factory':raise RuntimeError('factory')
        return connection
    def guard():
        if damage=='guard' and connection.queries:raise RuntimeError('deadline')
    with pytest.raises((ValueError,RuntimeError)):drain_commits(factory,guard=guard)
    assert damage=='factory' or connection.closed
