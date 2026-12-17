"""Observed position persistence, never an inferred action onset or effect."""
from datetime import timedelta
from .codec import identity
from .episodes import _facts,_usable
from .state_fields import clock


def observed_position_duration(*,samples,key,origin,known_at,lookback_seconds,maximum_gap_seconds):
    if (type(lookback_seconds) is not int or not 1<=lookback_seconds<=7*86400
            or type(maximum_gap_seconds) is not int or not 1<=maximum_gap_seconds<=3600):
        raise ValueError('bounded explicit position duration policy required')
    at,known=clock(origin),clock(known_at)
    if known>at:raise ValueError('duration cannot use knowledge after origin')
    start=at-timedelta(seconds=lookback_seconds)
    rows=[r for r in _facts(samples,key=key,unit='percent',known_at=known_at) if start<=clock(r['event_at'])<=at]
    # Normalize equivalent UTC spellings before duplicate detection.
    counts={}
    for row in rows:
        event=clock(row['event_at']);counts[event]=counts.get(event,0)+1
    value=None;duration=None;epoch=None;refs=[];reason='position_unavailable';boundary=None
    def usable(row):
        return _usable(row) and row['epoch']!='' and 0<=row['value']<=100 and clock(row['valid_until'])>clock(row['event_at'])
    if rows:
        latest=rows[-1];event=clock(latest['event_at']);refs.append(latest['fact_id'])
        if counts[event]!=1:reason='ambiguous_observation_clock'
        elif not usable(latest):reason='unqualified_position'
        elif clock(latest['valid_until'])<=at or (at-event).total_seconds()>maximum_gap_seconds:reason='position_stale'
        else:
            value=latest['value'];epoch=latest['epoch'];earliest=event;reason=None;boundary='lookback_or_history_boundary'
            for prior in reversed(rows[:-1]):
                when=clock(prior['event_at']);refs.append(prior['fact_id'])
                if counts[when]!=1:boundary='ambiguous_observation_clock';break
                if not usable(prior):boundary='unqualified_observation';break
                if prior['epoch']!=epoch:boundary='source_epoch_change';break
                if prior['value']!=value:boundary='different_observed_position';break
                if clock(prior['valid_until'])<earliest or (earliest-when).total_seconds()>maximum_gap_seconds:
                    boundary='observation_gap';break
                earliest=when
            duration=(at-earliest).total_seconds()
    body=dict(schema='earthship-observed-position-duration/v1',key=key,origin=origin,known_at=known_at,
        lookback_seconds=lookback_seconds,maximum_gap_seconds=maximum_gap_seconds,
        position_open_pct=value,observed_duration_seconds=duration,source_epoch=epoch,source_ids=sorted(set(refs)),
        reason=reason,boundary_reason=boundary,duration_is_lower_bound=duration is not None,
        physical_action_onset_known=False,action_effect_qualified=False,automatic_actuation=False)
    return {**body,'duration_id':identity(body)}
