"""Original common-state adapter to the existing prospective multiday owner."""
from .codec import canonical


def retain_from_independent(*,state,preparation,frozen,shared_store,owner_store,clock,reserve,guard,read_retained_receipt=None):
    from .forecast_originals import read_original
    from .state_publication import read_current
    from .weather_originals import read_forecast_inputs
    from .multiday_receipt import prepare,retain
    guard()
    if read_current(shared_store)!=state or state['forecast'] is None:
        raise ValueError('actual committed original common state required for candidate')
    original=read_original(shared_store,state['forecast'])
    if (canonical(original)!=canonical(preparation) or
            read_forecast_inputs(shared_store,original['input_retention']).content!=frozen.content):
        raise ValueError('same original common multiday parents required')
    sources=frozen.to_dict()['handoff']['sources'];source=sources['ac_load_source']
    load=None if source is None else dict(profile=source['artifact']['profile'],
        forecast=original['energy']['load_forecast'],configuration=sources['energy_configuration'])
    receipt=prepare(state=state,load_source=load,clock=clock,guard=guard,forecast_snapshot=frozen.to_dict()['input_snapshot'])
    guard()
    if read_current(shared_store)!=state:raise ValueError('original common state changed during candidate preparation')
    return retain(receipt,store=owner_store,clock=clock,reserve=reserve,guard=guard,read_retained_receipt=read_retained_receipt)
