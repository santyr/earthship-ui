"""Drain server-side commits after acquiring the existing file exclusion.

Participating publishers hold a shared transaction lock before INSERT through
COMMIT/rollback. Client death can release a file lock before that transaction
ends. Collectors probe the exclusive transaction lock in a separate autocommit
connection BEFORE starting their repeatable-read census. The file exclusion
must remain held throughout; this module grants no collection authority.
"""

# One source/metric namespace in the shared analytics database: ASCII ESHARCH1.
KEY=0x4553484152434831


def acquire_writer(connection):
    status=connection.get_transaction_status()
    if connection.autocommit is not False or type(status) is not int or status not in (0,2):
        raise ValueError('explicit synchronous analytics transaction required')
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_try_advisory_xact_lock_shared(%s)',(KEY,))
        if cursor.fetchone()!=(True,):raise ValueError('analytics database transaction in flight')


def drain_commits(connection_factory,*,guard=lambda:None):
    if not callable(connection_factory) or not callable(guard):
        raise ValueError('dedicated analytics connection factory and guard required')
    connection=None
    try:
        guard();connection=connection_factory()
        if connection.get_transaction_status()!=0:raise ValueError('dedicated idle analytics drain required')
        connection.set_session(readonly=True,autocommit=True)
        if connection.autocommit is not True:raise ValueError('separate autocommit analytics drain required')
        with connection.cursor() as cursor:
            cursor.execute("SET statement_timeout='2000ms'")
            cursor.execute('SHOW transaction_read_only')
            if cursor.fetchone()!=('on',):raise ValueError('read-only analytics drain required')
            guard()
            cursor.execute('SELECT pg_try_advisory_xact_lock(%s)',(KEY,))
            if cursor.fetchone()!=(True,):raise ValueError('analytics database transaction in flight')
        guard()
        if connection.get_transaction_status()!=0:raise ValueError('completed analytics drain transaction required')
    finally:
        if connection is not None:connection.close()
