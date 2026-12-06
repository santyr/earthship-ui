"""Reuse a confirmed weather original for legacy Item delivery."""


def prepare_forecast_compatibility(store, journal, *, intent_sha256, clock, guard):
    """Resolve the committed forecast and keep its lease check for the caller."""
    from household.codec import canonical
    from household.packed_archive_rollover import selected_packed_read
    from household.state_confirmation import read_confirmed_state
    from household.state_publication import read_current
    from household.weather_originals import read_weather_original
    from weather_learning.contracts import instant
    from weather_learning.production_forecast import ProductionForecast
    from weather_learning.provider import ProviderSnapshot

    def check_clock(bundle, weather):
        deadline = min(instant(bundle['valid_until']), instant(weather['valid_until']))
        now = clock()
        if not instant(weather['available_at']) <= now < deadline:
            raise ValueError('fresh confirmed weather projection required')
        return deadline

    def restore(cls, body):
        value = object.__new__(cls)
        object.__setattr__(value, '_raw', canonical(body))
        return value

    with selected_packed_read(store, journal, intent_sha256=intent_sha256, guard=guard):
        current = read_current(store)
        if current is None or not current.get('forecast') or not current['forecast'].get('weather'):
            raise ValueError('confirmed weather projection required')
        _, state = read_confirmed_state(store, current['state_id'], guard=guard)
        bundle = state['forecast']
        weather = bundle['weather']
        deadline = check_clock(bundle, weather)
        original = read_weather_original(store, weather)
        provider = restore(ProviderSnapshot, original['provider'])
        product = restore(ProductionForecast, original['production'])
        issue = instant(original['production']['decision_at'])
        source = dict(state_id=state['state_id'], bundle_id=bundle['bundle_id'],
            weather_id=weather['weather_id'], production_issue_id=original['production']['issue_sha256'],
            issued_at=issue.isoformat(), available_at=weather['available_at'], valid_until=deadline.isoformat())

    def verify():
        guard()
        latest = read_current(store)
        if latest is None or not latest.get('forecast') or latest['forecast']['bundle_id'] != bundle['bundle_id']:
            raise ValueError('shared forecast changed during compatibility delivery')
        check_clock(bundle, weather)

    return source, original['native_forecast']['site'], provider, product, verify
