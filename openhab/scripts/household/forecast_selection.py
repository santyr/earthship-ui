"""Pure central selection, including segment lineage. Never acquire or promote."""
from .codec import identity,canonical,loads
from .state_fields import clock

def select_forecast_inputs(*,originals,model_registry,policy,as_of,requested_coverage):
    at=clock(as_of);start,end=map(clock,(requested_coverage['start'],requested_coverage['end']));selected={};status={}
    if start>=end or not isinstance(originals,list) or len(originals)>128 or not isinstance(policy,dict) or 'products' not in policy:raise ValueError('bounded explicit selection policy required')
    for target,rule in policy['products'].items():
        eligible=[];invalid=False
        for source_id in rule['source_ids']:
            candidates=[s for s in originals if s['source_id']==source_id and s['target']==target and clock(s['available_at'])<=at<clock(s['valid_until']) and clock(s['origin'])<=at]
            if candidates:
                chosen=max(candidates,key=lambda s:(clock(s['origin']),s['source_ref']))
                if chosen.get('quality') not in ('qualified','conditional'):invalid=True;break
                eligible.append(chosen)
        model=model_registry.get(rule['model_id'])
        if invalid or not eligible or model is None or model.get('selected') is not True or model.get('valid_until') and clock(model['valid_until'])<=at:
            status[target]={'available':False,'reason':'selected_source_or_model_unavailable'};continue
        mode=rule.get('mode','single')
        if mode=='single':
            supported=[s for s in eligible if clock(s['coverage_start'])<=start and clock(s['coverage_end'])>=end]
            segments=[] if not supported else [{'start':requested_coverage['start'],'end':requested_coverage['end'],'source_ref':supported[0]['source_ref']}]
            used=supported[:1]
        elif mode=='composite':
            boundaries=sorted({start,end,*[max(start,min(end,clock(s[k]))) for s in eligible for k in ('coverage_start','coverage_end')]})
            segments=[];used=[]
            for left,right in zip(boundaries,boundaries[1:]):
                source=next((s for s in eligible if clock(s['coverage_start'])<=left and clock(s['coverage_end'])>=right),None)
                if source is None:segments=[];break
                segments.append({'start':left.isoformat(),'end':right.isoformat(),'source_ref':source['source_ref']})
                if source not in used:used.append(source)
        else:raise ValueError('unsupported selection mode')
        if not segments:
            status[target]={'available':False,'reason':'coverage_unsupported'};continue
        selected[target]={'sources':loads(canonical({'rows':used}))['rows'],'segments':segments,'model_id':rule['model_id'],
          'joint_probability_qualified':False}
        status[target]={'available':True,'reason':None}
    body=dict(schema='earthship-forecast-selection/v1',as_of=as_of,policy_id=identity(policy),selected=selected,component_status=status,coverage=requested_coverage)
    return {**body,'selection_id':identity(body)}
