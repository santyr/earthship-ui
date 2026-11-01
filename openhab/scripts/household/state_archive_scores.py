"""Bounded literal custody for indexed calibrated scores and pending origins.

No forecast inference, source reacquisition, score mutation or collection. An
explicit index copy permits batches over one retained snapshot while its owner
continues ordinary publication. Other historical/domain score roots are separate.
"""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import gzip
from .codec import canonical,loads,identity
from .control_contracts import instant
from .evidence import digest
from .state_archive_runtime import RuntimeFiles,_json
from .state_archive_lineage import CustodyReader
from .state_archive_catalog import MAX_TOTAL
from household_observation import _private_file,_directory
from household_calibrated_outcomes import validate_score,summarize_score,MAX_BYTES

SCHEMA='earthship-indexed-calibrated-score-custody/v1'
SCORE_SUFFIX='.calibrated-score-v1.json.gz'
SAMPLE_SUFFIX='.calibrated-sample-v1.json'
FIELDS={'forecast_path','stage','issued_at','cohort_id','calibration_model_sha256','calibration_policy_sha256','procedure_sha256','score_file_sha256','sample_sha256','retry_after'}


def _document(row):
    raw,opened=_private_file(Path(row['path']),16*1024**2);s=row['signature']
    if opened!=(s[0],s[1],s[2],s[5],s[6],s[7]) or sha256(raw).hexdigest()!=row['bytes_sha256']:raise ValueError('opened indexed original differs')
    return loads(raw)


def resolve_indexed_scores(*,owner_store,index_path,index_sha256,origin_ids,guard=lambda:None):
    owner=Path(owner_store);_directory(owner);_directory(owner/'forecasts');_directory(owner/'outcomes')
    if not owner.is_absolute() or owner.resolve()!=owner:raise ValueError('resolved calibrated owner required')
    if not isinstance(origin_ids,(list,tuple)) or not 1<=len(origin_ids)<=16 or len(set(origin_ids))!=len(origin_ids):raise ValueError('one to sixteen unique indexed origins required')
    files=RuntimeFiles(guard);reader=CustodyReader(guard)
    index_node=files.add(index_path,index_sha256,role='original_outcome_index_snapshot',maximum=1048576,private=True)
    index=_json(files,index_path)
    if (not isinstance(index,dict) or set(index)!={'schema','origins'} or index['schema']!='earthship-calibrated-outcome-index/v1'
            or not isinstance(index['origins'],dict) or len(index['origins'])>512 or any(pin not in index['origins'] for pin in origin_ids)):
        raise ValueError('bounded original calibrated index and known origins required')
    roots={'score':[],'pending_outcome':[]};resolved={};expanded_bytes=0;frontier=[]
    for pin in origin_ids:
        guard();digest(pin);ref=index['origins'][pin]
        if not isinstance(ref,dict) or set(ref)!=FIELDS:raise ValueError('closed original indexed origin required')
        for key in ('cohort_id','calibration_model_sha256'):digest(ref[key])
        for key in ('calibration_policy_sha256','procedure_sha256','score_file_sha256','sample_sha256'):
            if ref[key] is not None:digest(ref[key])
        path=Path(ref['forecast_path'])
        if path.parent!=owner/'forecasts':raise ValueError('indexed forecast must belong to supplied owner')
        forecast_row=reader.read(path,document_pin=pin);forecast=_document(forecast_row);reader.verify()
        if path.name!=forecast_row['bytes_sha256']+('.component-energy-v2.json' if forecast['schema']=='earthship-household-calibrated-energy-receipt/v2' else '.calibrated-energy-v1.json'):
            raise ValueError('original indexed forecast filename differs')
        out=forecast['output'];issue=instant(ref['issued_at'])
        if instant(out['issued_at'])!=issue:raise ValueError('indexed original issue differs')
        if ref['retry_after'] is not None and instant(ref['retry_after'])<issue:raise ValueError('pending retry precedes original issue')
        inputs=forecast['inputs'];children=[index_node['id'],forecast_row['id']]
        calibration=out.get('calibration_model_sha256') if forecast['schema']=='earthship-household-calibrated-energy-receipt/v2' else loads(inputs['calibration_raw'])['final_model']['model_sha256']
        if calibration!=ref['calibration_model_sha256'] or any(out.get(k)!=ref[k] for k in ('calibration_policy_sha256','procedure_sha256')):raise ValueError('indexed original calibration/procedure differs')
        if forecast['schema']=='earthship-household-calibrated-energy-receipt/v2':
            if inputs['outcome_cohort_id']!=ref['cohort_id']:raise ValueError('pending indexed original cohort differs')
            refs=inputs['context']['original_references']
            parent_pins={k:(None if v is None else v['document_sha256']) for k,v in refs.items()}
        elif forecast['schema']=='earthship-household-calibrated-energy-receipt/v1':
            stage=Path(ref['stage']);evidence=stage/'evidence';parent_pins={}
            for role,key,suffix in [('energy','original_energy_document_sha256','.household-energy-forecast-v1.json'),('profiled','original_profiled_document_sha256','.household-profiled-energy-v1.json')]:
                value=inputs[key];parent_pins[role]=value
                if value is not None:
                    child=reader.read(evidence/(value+suffix),pin=value,document_pin=value)
                    children.append(child['id']);forecast_row['dependencies'].append(child['id'])
            forecast_row['dependencies']=sorted(set(forecast_row['dependencies']))
            energy=_document(reader.rows[str(evidence/(parent_pins['energy']+'.household-energy-forecast-v1.json'))])
            parent_pins['plan']=energy['inputs']['plan_document_sha256']
        else:raise ValueError('supported original indexed forecast required')
        scored=ref['score_file_sha256'] is not None
        if scored!=(ref['sample_sha256'] is not None):raise ValueError('complete original score/sample pair required')
        if not scored and ref['retry_after'] is None:raise ValueError('finished indexed origin requires original score')
        score=None
        if scored:
            score_path=owner/'outcomes'/(ref['score_file_sha256']+SCORE_SUFFIX)
            score_node=files.add(score_path,ref['score_file_sha256'],role='original_calibrated_score',maximum=MAX_BYTES+65536,private=True)
            raw=_private_file(score_path,MAX_BYTES+65536)[0]
            if sha256(raw).hexdigest()!=score_node['bytes_sha256']:raise ValueError('original compressed score changed')
            with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(MAX_BYTES+1)
            expanded_bytes+=len(expanded)
            if len(expanded)>MAX_BYTES or expanded_bytes>MAX_TOTAL:raise ValueError('bounded expanded original scores required')
            score=validate_score(loads(expanded));i=score['inputs'];origin=i['origin']
            if (i['forecast_document_sha256']!=pin or i['forecast_receipt_sha256']!=forecast['receipt_sha256']
                    or any(i[k+'_document_sha256']!=parent_pins[k] for k in ('energy','plan','profiled'))
                    or instant(origin['issued_at'])!=issue or origin['cohort_id']!=ref['cohort_id']
                    or origin['calibration_model_sha256']!=ref['calibration_model_sha256']
                    or any(origin['cohort'].get(k)!=ref[k] for k in ('calibration_policy_sha256','procedure_sha256'))):
                raise ValueError('score original forecast/parents/cohort differ')
            sample_path=owner/'outcomes'/(ref['sample_sha256']+SAMPLE_SUFFIX)
            sample_node=files.add(sample_path,ref['sample_sha256'],role='original_calibrated_sample',maximum=32768,private=True)
            sample=_json(files,sample_path)
            expected=summarize_score(score,verified_at=instant(sample['verified_at']),score_file_sha256=ref['score_file_sha256'])
            if canonical(sample)!=canonical(expected):raise ValueError('sample differs from complete original score')
            score_node['dependencies']=[forecast_row['id']];sample_node['dependencies']=[score_node['id']]
            children.append(sample_node['id']);frontier.append(dict(kind='score_runtime',score_id=score_node['id'],runtime_manifest=score['runtime_manifest']))
        kind='pending_outcome' if ref['retry_after'] is not None else 'score'
        root=files.group(kind,pin,children);roots[kind].append(root)
        resolved[pin]=dict(root=root,kind=kind,issued_at=ref['issued_at'],score_present=scored,
            by_horizon=None if score is None else {h:{k:v[k]['status'] for k in ('soc','load')} for h,v in score['output']['by_horizon'].items()})
    files.verify();reader.verify()
    objects=[*files.rows.values(),*reader.rows.values()]
    if len({r['id'] for r in objects})!=len(objects):raise ValueError('overlapping physical custody requires explicit merge')
    if len(objects)+len(files.groups)>16384 or sum(r['bytes'] for r in objects)>MAX_TOTAL or sum(len(r['dependencies']) for r in [*objects,*files.groups.values()])>65536:raise ValueError('combined score custody graph budget exhausted')
    result=dict(schema=SCHEMA,index_sha256=index_sha256,index_origins=len(index['origins']),selected_origins=sorted(origin_ids),
        snapshot_claims_complete=set(origin_ids)==set(index['origins']),roots=roots,resolved=resolved,objects=objects,groups=list(files.groups.values()),
        expanded_bytes=expanded_bytes,source_frontier=[*reader.frontier,*frontier],global_consumer_roots_qualified=False,
        numerical_original_replay_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['score_custody_id']=identity(result);return loads(canonical(result))
