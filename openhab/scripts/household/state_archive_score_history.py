"""Literal historical calibrated score inventory and bounded parent custody.

Inventory membership is an optimistic original snapshot. Subset resolution does
not claim current-directory completeness, original inference or source closure.
"""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import gzip,stat
from .codec import canonical,loads,identity
from .control_contracts import instant
from .evidence import digest
from .state_archive_runtime import RuntimeFiles,_json
from .state_archive_lineage import CustodyReader
from .state_archive_scores import _document,SCORE_SUFFIX,SAMPLE_SUFFIX
from .state_archive_catalog import signature,MAX_TOTAL
from .state_storage import entries,MAX_OBJECTS
from household_observation import _private_file,_directory
from household_calibrated_outcomes import validate_sample,validate_score,summarize_score,MAX_BYTES


def capture_score_history(owner_store,*,guard=lambda:None):
    owner=Path(owner_store);_directory(owner);store=owner/'outcomes';_directory(store)
    if not owner.is_absolute() or owner.resolve()!=owner:raise ValueError('resolved calibrated owner required')
    before=signature(store);files=RuntimeFiles(guard);samples={};scores={};other=[]
    for path in sorted(entries(store)):
        guard()
        if path.name.endswith(SAMPLE_SUFFIX):
            pin=path.name.removesuffix(SAMPLE_SUFFIX);digest(pin)
            row=files.add(path,pin,role='retained_calibrated_sample',maximum=32768,private=True)
            sample=validate_sample(_json(files,path));forecast=sample['forecast_document_sha256']
            if identity(sample)!=pin:raise ValueError('retained sample filename differs')
            samples[pin]=dict(path=str(path),object_id=row['id'],score_file_sha256=sample['score_file_sha256'],forecast_document_sha256=forecast)
        elif path.name.endswith(SCORE_SUFFIX):
            pin=path.name.removesuffix(SCORE_SUFFIX);digest(pin)
            row=files.add(path,pin,role='retained_calibrated_score',maximum=MAX_BYTES+65536,private=True);scores[pin]=row['id']
        else:
            sig=signature(path)
            if not stat.S_ISREG(sig[2]) or path.resolve()!=path:raise ValueError('regular unresolved outcome evidence required')
            other.append(dict(path=str(path),signature=sig,retain_until=None))
    files.verify()
    for row in other:
        guard()
        if signature(Path(row['path']))!=row['signature']:raise ValueError('unclassified outcome evidence changed')
    if signature(store)!=before:raise ValueError('outcome history inventory changed')
    missing=sorted({s['score_file_sha256'] for s in samples.values()}-scores.keys())
    if missing:raise ValueError('retained sample has no complete score original')
    result=dict(schema='earthship-calibrated-score-history-catalog/v1',owner_store=str(owner),directory_signature=before,
        samples=samples,scores=scores,objects=sorted(files.rows.values(),key=lambda r:r['path']),unclassified_evidence=other,
        scores_without_sample=sorted(scores.keys()-{s['score_file_sha256'] for s in samples.values()}),
        global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['catalog_id']=identity(result);return loads(canonical(result))


def resolve_retained_samples(catalog,*,sample_ids,native_selections=(),guard=lambda:None):
    if catalog.get('catalog_id')!=identity({k:v for k,v in catalog.items() if k!='catalog_id'}):raise ValueError('original score catalog identity differs')
    if not isinstance(sample_ids,(list,tuple)) or not 1<=len(sample_ids)<=16 or len(set(sample_ids))!=len(sample_ids) or any(pin not in catalog['samples'] for pin in sample_ids):raise ValueError('one to sixteen known unique historical samples required')
    if not isinstance(native_selections,(list,tuple)) or len(native_selections)>64:raise ValueError('bounded explicit retained native selections required')
    owner=Path(catalog['owner_store']);_directory(owner);_directory(owner/'forecasts');_directory(owner/'outcomes')
    if not owner.is_absolute() or owner.resolve()!=owner:raise ValueError('resolved calibrated owner required')
    original_rows={row['id']:row for row in catalog['objects']};files=RuntimeFiles(guard);reader=CustodyReader(guard);resolved={};roots=[];frontier=[];expanded_total=0
    def original(object_id,role,maximum):
        row=original_rows[object_id];path=Path(row['path'])
        if path.parent!=owner/'outcomes' or signature(path)!=row['signature']:raise ValueError('catalogued historical score original changed')
        return files.add(path,row['bytes_sha256'],role=role,maximum=maximum,private=True)
    for pin in sample_ids:
        guard();descriptor=catalog['samples'][pin];sample_node=original(descriptor['object_id'],'retained_calibrated_sample',32768)
        sample=validate_sample(_json(files,sample_node['path']));score_pin=sample['score_file_sha256']
        if identity(sample)!=pin or score_pin!=descriptor['score_file_sha256'] or sample['forecast_document_sha256']!=descriptor['forecast_document_sha256']:raise ValueError('catalogued original sample binding differs')
        score_node=original(catalog['scores'][score_pin],'retained_calibrated_score',MAX_BYTES+65536)
        raw=_private_file(Path(score_node['path']),MAX_BYTES+65536)[0]
        if sha256(raw).hexdigest()!=score_pin:raise ValueError('historical compressed score changed')
        with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(MAX_BYTES+1)
        expanded_total+=len(expanded)
        if len(expanded)>MAX_BYTES or expanded_total>MAX_TOTAL:raise ValueError('historical expanded score budget exhausted')
        score=validate_score(loads(expanded));inputs=score['inputs']
        if canonical(summarize_score(score,verified_at=instant(sample['verified_at']),score_file_sha256=score_pin))!=canonical(sample):raise ValueError('historical sample differs from complete score')
        forecast_pin=sample['forecast_document_sha256'];candidates=[owner/'forecasts'/(forecast_pin+suffix) for suffix in ('.component-energy-v2.json','.calibrated-energy-v1.json')]
        found=[p for p in candidates if p.exists()]
        if len(found)!=1:raise ValueError('one retained exact forecast required')
        forecast_node=reader.read(found[0],pin=forecast_pin,document_pin=forecast_pin);forecast=_document(forecast_node)
        if forecast['receipt_sha256']!=inputs['forecast_receipt_sha256'] or instant(forecast['output']['issued_at'])!=instant(inputs['origin']['issued_at']):raise ValueError('historical original forecast issue differs')
        i=forecast['inputs'];producer=None;manifest_id=None
        if forecast['schema']=='earthship-household-calibrated-energy-receipt/v2':
            parent_pins={k:None if v is None else v['document_sha256'] for k,v in i['context']['original_references'].items()}
            if i['outcome_cohort_id']!=inputs['origin']['cohort_id']:raise ValueError('historical component outcome cohort differs')
        elif forecast['schema']=='earthship-household-calibrated-energy-receipt/v1':
            for ref in native_selections:
                guard()
                if not isinstance(ref,dict) or set(ref)!={'stage','deployment_sha256'}:raise ValueError('closed explicit native deployment reference required')
                stage=Path(ref['stage']);evidence=stage/'evidence';energy_path=evidence/(i['original_energy_document_sha256']+'.household-energy-forecast-v1.json')
                profile_pin=i['original_profiled_document_sha256'];profile_path=None if profile_pin is None else evidence/(profile_pin+'.household-profiled-energy-v1.json')
                if not energy_path.exists() or profile_path is not None and not profile_path.exists():continue
                manifest=files.add(stage/'deployment.json',ref['deployment_sha256'],role='explicit_retained_native_manifest',maximum=2*1024**2,private=True)
                record=_json(files,stage/'deployment.json')
                if record.get('stage')!=str(stage):raise ValueError('explicit retained native stage differs')
                energy_node=reader.read(energy_path,pin=i['original_energy_document_sha256'],document_pin=i['original_energy_document_sha256']);energy=_document(energy_node)
                if energy['receipt_sha256']!=i['original_energy_receipt_sha256'] or energy['inputs']['plan_receipt_sha256']!=i['plan_receipt_sha256']:raise ValueError('historical native receipt binding differs')
                parent_pins=dict(energy=i['original_energy_document_sha256'],profiled=profile_pin,plan=energy['inputs']['plan_document_sha256'])
                forecast_node['dependencies'].append(energy_node['id'])
                if profile_path is not None:forecast_node['dependencies'].append(reader.read(profile_path,pin=profile_pin,document_pin=profile_pin)['id'])
                producer=dict(stage=str(stage),deployment_sha256=ref['deployment_sha256']);manifest_id=manifest['id'];break
            else:raise ValueError('exact historical native parents unavailable in explicit retained stages')
        else:raise ValueError('supported historical calibrated forecast required')
        if any(inputs[k+'_document_sha256']!=parent_pins[k] for k in ('energy','plan','profiled')):raise ValueError('historical score original parent identity differs')
        forecast_node['dependencies']=sorted(set(forecast_node['dependencies']));score_node['dependencies']=[forecast_node['id']];sample_node['dependencies']=[score_node['id']]
        children=[sample_node['id']]
        if manifest_id is not None:
            children.append(manifest_id);frontier.append(dict(kind='retained_native_copy',reference=producer,original_producer_path_qualified=False))
        roots.append(files.group('score',pin,children));frontier.append(dict(kind='score_runtime',score_id=score_node['id'],runtime_manifest=score['runtime_manifest']))
        resolved[pin]=dict(score_id=score_node['id'],forecast_id=forecast_node['id'],issued_at=inputs['origin']['issued_at'],legacy_native_copy=producer,
            legacy_parent_path_qualified=False if producer is not None else None)
    files.verify();reader.verify();objects=[*files.rows.values(),*reader.rows.values()];groups=list(files.groups.values())
    if len({r['id'] for r in objects})!=len(objects) or len(objects)+len(groups)>MAX_OBJECTS or sum(r['bytes'] for r in objects)>MAX_TOTAL or sum(len(r['dependencies']) for r in [*objects,*groups])>65536:raise ValueError('bounded nonoverlapping historical score graph required')
    result=dict(schema='earthship-retained-calibrated-score-custody/v1',catalog_id=catalog['catalog_id'],resolved=resolved,roots={'score':sorted(set(roots))},objects=objects,groups=groups,
        expanded_bytes=expanded_total,source_frontier=[*reader.frontier,*frontier],snapshot_samples_complete=set(sample_ids)==set(catalog['samples']),current_inventory_revalidated=False,
        legacy_parent_resolution_scope='exact original bytes in an explicit retained stage; sample has no original scoring-stage path',
        global_consumer_roots_qualified=False,numerical_original_replay_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['custody_id']=identity(result);return loads(canonical(result))
