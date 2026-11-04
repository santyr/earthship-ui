"""Bind one bounded census page to exact current archive custody.

The manifest identifies a database snapshot; this page binding never claims that
other pages were resolved or that later inserts are covered by a reader lease.
"""
from pathlib import Path
from hashlib import sha256
from .codec import canonical, identity
from .state_fields import clock, DIGEST
from .state_analytics import analytics_projection, read_analytics_projection
from .state_analytics_inventory import PAGE_ROWS, MAX_ROWS
from .state_archive_analytics import SOURCE, METRIC
from .state_archive_runtime import RuntimeFiles, _json
from .state_archive_catalog import revalidate, protected_plan
from household_observation import _directory


def bind_page(catalog, *, census_path, census_sha256, page_index, guard=lambda: None):
    revalidate(catalog, guard=guard)
    path = Path(census_path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('literal census manifest required')
    _directory(path.parent); files = RuntimeFiles(guard)
    files.add(path, census_sha256, role='analytics_database_census', maximum=128*1024, private=True)
    manifest = _json(files, path)
    fields = set('schema snapshot_at source metric rows page_sha256 read_only_repeatable_read complete_source_metric_at_snapshot future_consumer_inventory_complete collection_authorized census_id'.split())
    if (set(manifest) != fields or manifest['schema'] != 'earthship-analytics-database-census/v1'
            or manifest['census_id'] != identity({k:v for k,v in manifest.items() if k != 'census_id'})
            or manifest['source'] != SOURCE or manifest['metric'] != METRIC
            or manifest['read_only_repeatable_read'] is not True
            or manifest['complete_source_metric_at_snapshot'] is not True
            or manifest['future_consumer_inventory_complete'] is not False
            or manifest['collection_authorized'] is not False
            or type(manifest['rows']) is not int or not 0 <= manifest['rows'] <= MAX_ROWS):
        raise ValueError('closed identified database census required')
    at = clock(manifest['snapshot_at']); pins = manifest['page_sha256']
    if (not isinstance(pins, list) or len(pins) != (manifest['rows'] + PAGE_ROWS-1)//PAGE_ROWS
            or any(not isinstance(p, str) or not DIGEST.fullmatch(p) for p in pins)
            or type(page_index) is not int or not 0 <= page_index < len(pins)):
        raise ValueError('bounded explicit census page required')
    page_path = path.parent / ('page-%04d.json' % page_index)
    files.add(page_path, pins[page_index], role='analytics_database_census_page', maximum=256*1024, private=True)
    page = _json(files, page_path)
    if (set(page) != {'schema', 'snapshot_at', 'page', 'rows'}
            or page['schema'] != 'earthship-analytics-database-census-page/v1'
            or type(page['page']) is not int or page['page'] != page_index
            or page['snapshot_at'] != manifest['snapshot_at'] or not isinstance(page['rows'], list)
            or len(page['rows']) != min(PAGE_ROWS, manifest['rows'] - page_index*PAGE_ROWS)):
        raise ValueError('complete original census page required')
    by_path = {r['path']:r for r in catalog['objects']}; resolved = []; previous = 0
    for row in page['rows']:
        guard()
        if not isinstance(row, dict) or set(row) != set('database_locator published_at marker_target_at captured_at projection projection_wire_sha256 state_id projection_id'.split()):
            raise ValueError('closed census database row required')
        locator = row['database_locator']
        if (not isinstance(locator, dict) or set(locator) != {'table', 'snapshot_id', 'source', 'metric'}
                or locator['table'] != 'energy_analytics.forecast_snapshots'
                or locator['source'] != SOURCE or locator['metric'] != METRIC
                or type(locator['snapshot_id']) is not int or not previous < locator['snapshot_id'] < 2**63):
            raise ValueError('ordered original database keys required')
        previous = locator['snapshot_id']; wire = row['projection']
        p = read_analytics_projection(wire, now=manifest['snapshot_at'])['projection']
        if (not isinstance(wire, str) or sha256(wire.encode()).hexdigest() != row['projection_wire_sha256']
                or any(row[k] != p[k] for k in ('state_id', 'projection_id'))
                or not clock(row['published_at']) == clock(row['marker_target_at']) == clock(p['published_at'])
                or not clock(row['published_at']) <= clock(row['captured_at']) <= at):
            raise ValueError('original census identities and clocks required')
        relative = 'objects/' + p['state_id'] + '.json'
        if relative not in by_path: raise ValueError('census state absent from catalog')
        indexed = by_path[relative]; original = Path(catalog['store']) / relative
        if indexed['schema'] != 'earthship-household-state/v1' or indexed['id'] != identity(dict(path=relative, bytes_sha256=indexed['bytes_sha256'])):
            raise ValueError('original catalog state identity required')
        node = files.add(original, indexed['bytes_sha256'], role='analytics_publication_state_parent', maximum=512*1024, private=True)
        if node['signature'] != indexed['signature'] or analytics_projection(_json(files, original)) != p:
            raise ValueError('census projection differs from original state')
        resolved.append(dict(database_locator=locator, state_id=p['state_id'], state_node=indexed['id']))
    files.verify(); revalidate(catalog, guard=guard)
    result = dict(schema='earthship-analytics-census-page-binding/v1', catalog_id=catalog['catalog_id'],
        census_path=str(path), census_sha256=census_sha256, census_id=manifest['census_id'],
        census_rows=manifest['rows'], page_index=page_index, page_sha256=pins[page_index], resolved=resolved,
        roots={'analytics_publication':sorted({r['state_node'] for r in resolved})}, files=list(files.rows.values()),
        census_pages_complete=len(pins)==1, live_database_inventory_qualified=False, collection_authorized=False)
    result['binding_id'] = identity(result)
    return result


def protected_page_plan(catalog, binding, *, now, guard=lambda: None):
    expected = bind_page(catalog, census_path=binding['census_path'], census_sha256=binding['census_sha256'],
                         page_index=binding['page_index'], guard=guard)
    if canonical(expected) != canonical(binding): raise ValueError('detached census page binding refused')
    return protected_plan(catalog, now=now, consumer_roots=expected['roots'], guard=guard)
