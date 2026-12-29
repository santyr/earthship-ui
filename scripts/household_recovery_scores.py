"""The two idle score timers reserved during a normal HOME writer dispatch."""

SCORE_TIMERS = ('household-calibrated-score.timer', 'thermal-provisional-score.timer')
OTHER_TRIGGERS = ('daily-pv-score.timer', 'household-calibrated-energy.path',
                  'thermal-native-six-hourly.timer', 'thermal-provisional-forecast.timer',
                  'weathernext-evaluate.timer', 'weathernext-publish.timer')


def score_binding(triggers):
    """Use the original managed TriggerSet for both stop and partial restore."""
    if set(triggers) != set(SCORE_TIMERS + OTHER_TRIGGERS):
        raise ValueError('unexpected managed trigger inventory')
    for timer in SCORE_TIMERS:
        if triggers[timer]['route']['Unit'] != timer.removesuffix('.timer') + '.service':
            raise ValueError('unexpected score service')
    return {timer: triggers[timer] for timer in SCORE_TIMERS}


def verify_held(states):
    expected = {timer: 'inactive' for timer in SCORE_TIMERS}
    expected.update(dict.fromkeys(OTHER_TRIGGERS, 'active'))
    if states != expected:
        raise ValueError('unexpected trigger state during score hold')
