"""Fixed observational Item delivery from the existing committed state owner.

Transport callbacks are supplied by that owner. This module selects no model,
opens no device connection and provides no arbitrary Item/command interface.
"""
from .state_publication import read_current
from .state_views import openhab_projection
from .codec import canonical
from .state_fields import clock

ITEM='Household_State_Projection_JSON'


def deliver_openhab_projection(store,*,update_state,read_state,clock_now,guard):
    guard()
    state=read_current(store)
    if state is None:raise ValueError('committed household state required')
    projection=openhab_projection(state,now=clock_now(),version=2)
    raw=canonical(projection).decode()
    guard()
    current = read_current(store)
    if current is None or current['state_id'] != state['state_id']:
        raise ValueError('selected household state changed before projection delivery')
    # State update, never an Item command. A partial/uncertain transport failure
    # propagates; it cannot become a confirmed publication receipt.
    update_state(ITEM,raw)
    guard()
    observed=read_state(ITEM)
    checked=clock_now()
    if observed!=raw:raise ValueError('OpenHAB projection readback differs')
    current=read_current(store)
    superseded=current is None or current['state_id']!=state['state_id']
    expired=projection['valid_until'] is not None and clock(checked)>=clock(projection['valid_until'])
    advice_expired=projection['advice_available'] and clock(checked)>=clock(projection['advice_valid_until'])
    guard()
    return dict(status='superseded' if superseded else 'expired_after_delivery' if expired or advice_expired else 'confirmed',
        item=ITEM,state_id=state['state_id'],projection_id=projection['projection_id'],
        checked_at=checked,readback_verified=True,automatic_actuation=False)
