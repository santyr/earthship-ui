"""Protected physical roots for one explicitly selected calibrated receipt pack."""
from pathlib import Path

from .calibrated_multiday_pack import MANIFEST, _digest, _receipt_manifest
from .calibrated_receipt_selection import MAX_SELECTION_BYTES
from .codec import canonical, identity, loads
from .state_archive_runtime import RuntimeFiles
from .state_retention import plan_retention
from .state_storage import read_private_file
from .weather_blob_pack import DATA, MANIFEST as DATA_MANIFEST, MAX_PACK_BYTES, WeatherBlobPack


def bind_receipt_pack_roots(*, selection, pack_ordinal, guard=lambda: None, include_resolved=False, marker_ref=None):
    """Validate the transport and its dependencies without requiring loose receipts."""
    selection.verify()
    if type(pack_ordinal) is not int or not 0 <= pack_ordinal < len(selection._packs):
        raise ValueError('explicit bounded receipt pack required')
    spec = selection._packs[pack_ordinal]
    directory = Path(spec['directory'])
    contents, original_manifest = _receipt_manifest(**spec)
    if contents['owner_store'] != str(selection.owner):
        raise ValueError('packed custody owner differs')
    data_dir = directory/'data'
    WeatherBlobPack(data_dir, manifest_sha256=contents['pack_manifest_sha256']).verify(guard=guard)

    files = RuntimeFiles(guard)
    control, _ = read_private_file(selection.path, MAX_SELECTION_BYTES)
    data_manifest, _ = read_private_file(data_dir/DATA_MANIFEST, 262144)
    references = [
        files.add(selection.path,_digest(control),role='packed_receipt_selection',maximum=MAX_SELECTION_BYTES,private=True),
        files.add(directory/MANIFEST,_digest(original_manifest),role='packed_receipt_manifest',maximum=262144,private=True),
        files.add(data_dir/DATA_MANIFEST,contents['pack_manifest_sha256'],
                  role='packed_archive_data_manifest',maximum=262144,private=True),
        files.add(data_dir/DATA,loads(data_manifest)['bytes_sha256'],
                  role='packed_archive_original_bytes',maximum=MAX_PACK_BYTES,private=True),
    ]
    shared_ids = [row['id'] for row in references]
    logical = []
    companions = {}
    resolved = {}
    objects = contents['objects']
    if marker_ref is not None:
        route = selection._routes.get(Path(marker_ref['path']).name)
        if route is None or route['pack'] != pack_ordinal or route['receipt'] not in objects:
            raise ValueError('original selected pack member required')
        name = route['receipt']
        objects = {name: objects[name]}
    for name, row in objects.items():
        guard()
        original = selection.owner/'forecasts'/name
        binding = row['original_binding']
        marker, = binding['markers']
        if marker_ref is not None and marker != marker_ref:
            raise ValueError('original packed marker reference differs')
        candidate = selection.read_candidate(selection.owner,Path(marker['path']),marker['bytes_sha256'],guard)
        if candidate is None or candidate[0]['receipt_path'] != str(original):
            raise ValueError('selected packed custody marker differs')
        if include_resolved:
            if marker['path'] in resolved:
                raise ValueError('unique packed custody marker required')
            resolved[marker['path']] = binding['resolved'][marker['path']]
        inputs = list(shared_ids)
        for source in binding['objects']:
            if source['path']==str(original):
                continue
            current = files.add(source['path'],source['bytes_sha256'],role=source['roles'][0],
                                maximum=source['bytes'],private=True)
            if current['signature']!=source['signature']:
                raise ValueError('original packed receipt companion changed')
            inputs.append(current['id'])
            companions[current['id']] = current
        member = dict(kind='packed_calibrated_receipt',logical_path=str(original),
                      original_bytes=row['bytes'],original_bytes_sha256=row['bytes_sha256'],
                      original_binding_id=binding['binding_id'],receipt_selection_id=selection.id,
                      dependencies=sorted(set(inputs)),retain_until=None,bytes=0)
        member['id'] = identity(member)
        logical.append(member)
    files.verify()
    selection.verify()
    result = dict(schema='earthship-calibrated-receipt-pack-roots/v1',pack_ordinal=pack_ordinal,
                  selection_id=selection.id,objects=[*references,*companions.values(),*logical],
                  roots={'pending_outcome':[row['id'] for row in logical]},
                  total_physical_bytes=files.total,execution_authorized=False)
    if include_resolved:
        result['resolved'] = resolved
    result['binding_id'] = identity(result)
    return loads(canonical(result))


def bind_selected_candidate_root(*, selection, marker, guard=lambda: None):
    """Bind one routed candidate and its physical dependencies."""
    selection.verify()
    route = selection._routes.get(Path(marker['path']).name)
    if route is None:
        return None
    return bind_receipt_pack_roots(selection=selection,pack_ordinal=route['pack'],
                                   guard=guard,include_resolved=True,marker_ref=marker)


def protected_receipt_pack_plan(*, selection, pack_ordinal, now, guard=lambda: None):
    binding = bind_receipt_pack_roots(selection=selection, pack_ordinal=pack_ordinal, guard=guard)
    rows = [dict(id=row['id'],bytes=row['bytes'],dependencies=row['dependencies'],retain_until=None)
            for row in binding['objects']]
    return plan_retention(rows,roots=binding['roots'],now=now)
