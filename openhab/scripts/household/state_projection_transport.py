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


def publish_committed_projection(store,*,guard,clock_now):
    """Use the existing OpenHAB identity and this owner's remaining deadline."""
    from openhab_runtime_io import ReadBudget
    from weather_learning.openhab import BASE,token
    from .state_projection_delivery import deliver_openhab_projection
    transport=ProjectionTransport(base=BASE,token_reader=token,
        budget=ReadBudget(10,max_requests=4,guard=guard))
    transport.preflight(before_request=guard)
    return deliver_openhab_projection(store,
        update_state=lambda item,raw:transport.put(item,raw,before_request=guard),
        read_state=lambda item:transport.read_state(item,before_request=guard),
        clock_now=clock_now,guard=guard)
