"""The 10:00 issue, an estimate, a late receipt and two independent corrections.

Exercise real journal validation, history, serving, training reconstruction,
fold selection and scoring together. All records are private test fixtures.
"""
from household.action_history import (import_operator_feedback, reference_shade_observation,
                                      shade_position_key)
from household.advice.shade_state import normalize_event, target_observed
from household.codec import canonical, identity
from household.features import build_features, build_training_dataset
from household.learning import chronological_folds, score_candidate
from household.state_fields import clock
from household.state_history import HistoryStore
from test_shade_position_observations import mapping, packet


def time(hm):
    return '2026-10-31T'+hm+':00+00:00'


def sensor(key, at, known, value, supersedes=None):
    fact = dict(schema='earthship-household-history-fact/v1', key=key, kind='measurement', epoch='fixture',
                event_at=time(at), available_at=time(known), valid_until=time('12:45'),
                unit='degF', source_ref=identity([key,at,known,value]), value=value, reason=None)
    if supersedes:
        fact['supersedes_id'] = supersedes
    return dict(fact, fact_id=identity(fact))


def test_historical_feedback_join_serving_and_label_availability(tmp_path,record_property):
    store = HistoryStore(tmp_path/'facts')
    origin = time('10:00')
    shade = shade_position_key('shade-9')
    outside = 'weather/front/air_temperature/sensor_location'
    inside = 'thermal/hall/air_temperature/sensor_location'
    specs = [dict(feature_id=name,version='v2',key=key,unit=unit,window_seconds=7200,
                  transform_id='latest/v2',permitted_use='predictive',epoch_policy='single',
                  minimum_samples=1,maximum_gap_seconds=7200)
             for name,key,unit in [('weather',outside,'degF'), ('shade',shade,'percent')]]
    snapshot = dict(snapshot_id='b'*64, fields={})
    first = sensor(outside,'09:45','09:48',38)
    store.append_fact(first)
    ack = dict(event_id='accepted', episode_id='a'*64, recommendation_id='c'*64, kind='acknowledge',
               at=time('09:53'), origin='operator')
    import_operator_feedback(ack, source_ref=identity(ack), store=store, guard=lambda:None)
    def features(t):
        return build_features(snapshot=snapshot,history_reader=store.read_as_known,feature_specs=specs,
                              origin=t,known_at=t)
    issued = features(origin)
    assert issued['values']['shade']['value'] is None
    assert issued['values']['weather']['value']==38
    assert issued['source_ids']==[first['fact_id']]

    # The independent acquisition was reported too late to support the decision.
    m = dict(mapping(), valid_from=time('08:00'))
    def reading(seq, at, known):
        return normalize_event(m,packet(seq,position=70.,observed_at=time(at),
                                        received_at=time(known),available_at=time(known)))
    late = reading(1,'09:50','11:00')
    revised = sensor(outside,'09:45','10:15',34,first['fact_id'])
    store.append_fact(revised)
    reference_shade_observation(late,store=store,guard=lambda:None)
    assert not target_observed([late],{'shade-9':30.},now=clock(time('11:00')))
    assert features(time('10:16'))['values']['weather']['value']==34
    assert features(time('11:00'))['values']['shade']['value'] is None
    assert features(origin)==issued
    # A subsequent acquisition has its own time and mapping. The old
    # unknown has also left the declared two-hour feature window.
    fresh = reading(2,'11:55','11:55')
    reference_shade_observation(fresh,store=store,guard=lambda:None)
    # Two receipts for one device belong in history. A simultaneous
    # position check requires exactly one report per mapped member.
    assert not target_observed([late,fresh],{'shade-9':30.},now=clock(time('11:56')))
    assert target_observed([fresh],{'shade-9':30.},now=clock(time('11:56')))
    assert features(time('11:56'))['values']['shade']['value']==30.
    assert features(time('11:57'))['values']['shade']['value'] is None

    target = sensor(inside,'12:00','12:04',72)
    store.append_fact(target)

    def as_served(cutoff):
        def episode(t):
            assert t==origin
            # Replay the one registered observation, including its true receipt
            # clock. The dataset owner must exclude it at an earlier cutoff.
            label, = store.read_as_known(keys=[inside],as_of=target['event_at'],known_at=target['available_at'])
            assert label['fact_id']==target['fact_id']
            return dict(episode_id='morning',target_end=label['event_at'],target=label['value'],
                        label_available_at=label['available_at'],label_kind=label['kind'],
                        snapshot=snapshot,history_reader=store.read_as_known,serving_features=issued)
        return build_training_dataset(feature_specs=specs,episode_index=episode,origins=[origin],
                    cutoff=cutoff,policy={'classification':'as_served'})

    assert as_served(time('12:03'))['excluded'][0]['reason']=='label_not_mature'
    data = as_served(time('12:04'))
    row, = data['rows']
    assert row['features']==issued and row['target']==72
    def score(dataset):
        key = row['row_id']
        return score_candidate(baseline={key:73},candidate={key:74},dataset_manifest=dataset,evaluation_policy={})
    report = score(data)
    assert report['baseline_mae']==1 and report['candidate_mae']==2 and not report['promotion_allowed']
    # The embargo is applied after the outcome label actually becomes available.
    def split(t):
        second = dict(row,episode_id='later',origin=t,target_end=time('12:40'),label_available_at=time('12:41'))
        return chronological_folds([row,second],train_episode_count=1,test_episode_count=1,embargo_seconds=600)
    assert split(time('12:13'))==[]
    assert split(time('12:14'))[0]['train']==['morning']
    original = canonical(dict(data=data,score=report))
    store.append_fact(sensor(inside,'12:00','12:15',74,target['fact_id']))
    store.append_fact(sensor(outside,'09:45','12:17',32,revised['fact_id']))
    # Read after a cold restart, without replacing the registered outcome.
    store = HistoryStore(tmp_path/'facts',read_only=True)
    again = as_served(time('12:04'))
    assert features(origin)==issued and canonical(dict(data=again,score=score(again)))==original
    assert len(store.read_as_known(keys=[inside],as_of=time('12:00'),known_at=time('12:04')))==1
    assert len(store.read_as_known(keys=[inside],as_of=time('12:00'),known_at=time('12:15')))==2
    record_property('story_E',canonical(dict(ack=ack,issue=issued,late=late,independent=fresh,
                    before=features(time('11:00')),after=features(time('11:56')),
                    expired=features(time('11:57')),action_effect=None)).decode())
    record_property('story_G',canonical(dict(issue=issued,weather=first,correction=revised,
                    old_target=target,training=again,replayed=score(again),embargo=split(time('12:14')))).decode())
