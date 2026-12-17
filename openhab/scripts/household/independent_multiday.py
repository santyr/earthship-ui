"""Original common-state adapter to the existing prospective multiday owner."""
from .codec import canonical


def retain_from_independent(*,state,preparation,frozen,shared_store,owner_store,clock,reserve,guard,read_retained_receipt=None):
    from .forecast_originals import read_original_with_inputs
    from .state_publication import read_current
    from .multiday_receipt import prepare,retain
    guard()
    if read_current(shared_store)!=state or state['forecast'] is None:
        raise ValueError('actual committed original common state required for candidate')
    original, original_inputs = read_original_with_inputs(shared_store,state['forecast'])
    if canonical(original)!=canonical(preparation) or original_inputs.content!=frozen.content:
        raise ValueError('same original common multiday parents required')
    inputs=original_inputs.to_dict()
    sources=inputs['handoff']['sources'];source=sources['ac_load_source']
    load=None if source is None else dict(profile=source['artifact']['profile'],
        forecast=original['energy']['load_forecast'],configuration=sources['energy_configuration'])
    receipt=prepare(state=state,load_source=load,clock=clock,guard=guard,forecast_snapshot=inputs['input_snapshot'])
    guard()
    if read_current(shared_store)!=state:raise ValueError('original common state changed during candidate preparation')
    return retain(receipt,store=owner_store,clock=clock,reserve=reserve,guard=guard,read_retained_receipt=read_retained_receipt)
