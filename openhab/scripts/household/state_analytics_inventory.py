"""Bounded, SELECT-only census of continuing analytics publication references.

Pages are provisional until the final census is returned. A census describes one
database snapshot, not a lease against later inserts or collection authority.
The caller retains each page; no archive, model, or publication is changed here.
"""
from hashlib import sha256
from .codec import canonical, identity
from .state_fields import clock
from .state_analytics import read_analytics_projection
from .state_archive_analytics import SOURCE, METRIC

PAGE_ROWS = 16
MAX_ROWS = 16384


def capture(connection_factory, *, consume, guard=lambda: None):
    if not callable(connection_factory) or not callable(consume):
        raise ValueError('dedicated connection factory and page consumer required')
    connection = None
    try:
        guard(); connection = connection_factory()
        if connection.get_transaction_status() != 0:
            raise ValueError('dedicated idle connection required')
        connection.set_session(readonly=True, autocommit=False, isolation_level='REPEATABLE READ')
        pages = []; count = 0; after = None
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL statement_timeout='2000ms'")
            cursor.execute("SET LOCAL lock_timeout='1000ms'")
            cursor.execute("SET LOCAL idle_in_transaction_session_timeout='5000ms'")
            cursor.execute('SHOW transaction_read_only')
            if cursor.fetchone() != ('on',): raise ValueError('read-only transaction required')
            cursor.execute('SHOW transaction_isolation')
            if cursor.fetchone() != ('repeatable read',): raise ValueError('stable snapshot required')
            cursor.execute('SELECT transaction_timestamp()')
            at = cursor.fetchone()[0].isoformat(); clock(at)
            while True:
                guard()
                cursor.execute('''SELECT snapshot_id,issued_at,valid_for,captured_at,value,unit,
                    CASE WHEN octet_length(payload::text)<=16384 THEN payload ELSE NULL END
                    FROM energy_analytics.forecast_snapshots
                    WHERE source=%s AND metric=%s AND (%s::bigint IS NULL OR snapshot_id>%s)
                    ORDER BY snapshot_id LIMIT 16''', (SOURCE, METRIC, after, after))
                rows = cursor.fetchall()
                if not rows: break
                if len(rows) > PAGE_ROWS or count + len(rows) > MAX_ROWS:
                    raise ValueError('complete analytics census exceeds bounded inventory')
                captured = []
                for key, issued, target, acquired, value, unit, payload in rows:
                    guard()
                    if type(key) is not int or not (0 if after is None else after) < key < 2**63:
                        raise ValueError('strictly increasing database keys required')
                    if (value is not None or unit is not None or not isinstance(payload, dict)
                            or set(payload) != {'schema', 'projection'}
                            or payload['schema'] != 'earthship-shared-analytics-marker/v1'):
                        raise ValueError('original shared marker required')
                    wire = payload['projection']
                    if not isinstance(wire, str): raise ValueError('original projection wire required')
                    p = read_analytics_projection(wire, now=at)['projection']
                    published = clock(p['published_at'])
                    if not (clock(issued.isoformat()) == clock(target.isoformat()) == published
                            and published <= clock(acquired.isoformat()) <= clock(at)):
                        raise ValueError('original database publication clocks required')
                    captured.append(dict(database_locator=dict(table='energy_analytics.forecast_snapshots',
                        snapshot_id=key, source=SOURCE, metric=METRIC), published_at=issued.isoformat(),
                        marker_target_at=target.isoformat(), captured_at=acquired.isoformat(),
                        projection=wire, projection_wire_sha256=sha256(wire.encode()).hexdigest(),
                        state_id=p['state_id'], projection_id=p['projection_id']))
                    after = key
                page = dict(schema='earthship-analytics-database-census-page/v1', snapshot_at=at,
                            page=len(pages), rows=captured)
                pin = sha256(canonical(page)).hexdigest()
                consume(page)
                if sha256(canonical(page)).hexdigest() != pin:
                    raise ValueError('consumer mutated original database page')
                pages.append(pin); count += len(rows)
        guard()
        result = dict(schema='earthship-analytics-database-census/v1', snapshot_at=at,
            source=SOURCE, metric=METRIC, rows=count, page_sha256=pages,
            read_only_repeatable_read=True, complete_source_metric_at_snapshot=True,
            future_consumer_inventory_complete=False, collection_authorized=False)
        result['census_id'] = identity(result)
        return result
    finally:
        if connection is not None:
            connection.close()  # rollback on close; never commit
