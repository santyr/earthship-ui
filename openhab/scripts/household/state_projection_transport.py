"""One observational state Item over the existing bounded loopback transport."""
import json
from weather_learning.production_runtime import ProductionTransport
from .state_projection_delivery import ITEM


class ProjectionTransport(ProductionTransport):
    def preflight(self,*,before_request):
        self.checked.clear()
        item=json.loads(self._request('/items/'+ITEM,before_request=before_request))
        if (not isinstance(item,dict) or item.get('name')!=ITEM or item.get('type')!='String' or
                item.get('editable') is not False or 'household-state' not in item.get('tags',[])):
            raise ValueError('file-owned observational projection Item required')
        links=json.loads(self._request('/links',before_request=before_request))
        if not isinstance(links,list) or len(links)>10000 or any(not isinstance(row,dict) or not isinstance(row.get('itemName'),str) or not isinstance(row.get('channelUID'),str) for row in links):
            raise ValueError('bounded complete channel-link inventory required')
        if any(row['itemName']==ITEM for row in links):raise ValueError('projection Item channel link refused')
        self.checked={ITEM}

    def put(self,item,raw,*,before_request):
        if item!=ITEM or item not in self.checked or not isinstance(raw,str) or len(raw.encode())>16384:
            raise ValueError('fixed preflighted bounded projection required')
        self._request('/items/'+ITEM+'/state',method='PUT',raw=raw,before_request=before_request)

    def read_state(self,item,*,before_request):
        if item!=ITEM or item not in self.checked:raise ValueError('fixed preflighted projection required')
        return self._request('/items/'+ITEM+'/state',before_request=before_request).decode()


def publish_committed_projection(store,*,guard,clock_now,progress=lambda phase:None):
    """Use the existing OpenHAB identity and this owner's remaining deadline."""
    from openhab_runtime_io import ReadBudget
    from weather_learning.openhab import BASE,token
    from .state_projection_delivery import deliver_openhab_projection
    transport=ProjectionTransport(base=BASE,token_reader=token,
        budget=ReadBudget(10,max_requests=4,guard=guard))
    transport.preflight(before_request=guard)

    def update(item,raw):
        progress('update')
        transport.put(item,raw,before_request=guard)
        progress('after_update')

    def read(item):
        progress('readback')
        value=transport.read_state(item,before_request=guard)
        progress('verify')
        return value

    progress('projection')
    return deliver_openhab_projection(store,update_state=update,read_state=read,
        clock_now=clock_now,guard=guard)


_FAILURE_CODES={
    'selected source-only owner changed':'selection_changed',
    'selected household state changed before projection delivery':'state_changed',
    'OpenHAB projection readback differs':'readback_mismatch',
    'capture read deadline exceeded':'timeout',
    'capture request pacing exceeds deadline':'timeout',
    'publication host OOM or worker memory-limit counters changed':'oom_or_worker_limit',
    'verified publication resources required':'resource_admission',
}


def attempt_committed_projection(store,*,guard,clock_now):
    """Report the last step entered. A failed PUT may have reached the Item."""
    phase='preflight'
    def progress(step):
        nonlocal phase
        phase=step

    try:
        return publish_committed_projection(store,guard=guard,clock_now=clock_now,progress=progress)
    except (OSError,ValueError) as error:
        # Keep diagnostics finite even for transport errors containing private data.
        if isinstance(error,TimeoutError):
            code='timeout'
        elif isinstance(error,OSError):
            code='io_error'
        else:
            message=error.args[0] if len(error.args)==1 else None
            code=_FAILURE_CODES.get(message if type(message) is str else None,'validation_refused')
        return dict(status='FAILED_AFTER_STATE_PUBLICATION',automatic_actuation=False,
                    failure=dict(phase=phase,code=code))
