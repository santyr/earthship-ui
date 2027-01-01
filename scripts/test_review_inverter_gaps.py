from copy import deepcopy

import pytest
from household.codec import identity
from review_inverter_gaps import assess, interval


def test_gap_can_preserve_one_direction_and_leave_the_other_open():
    result = interval(.25, 3599.82, .21)
    assert result["direction"] == "under"
    assert result["conditional_kwh"] == pytest.approx([.25, .251])
    assert result["forecast_minus_conditional_kwh"] == pytest.approx([-.041, -.04])
    assert interval(.25, 3400, .30)["direction"] == "indeterminate"
    assert interval(.25, 3599, .30)["direction"] == "over"
    assert interval(.25, 3600, .25)["direction"] == "equal"


@pytest.mark.parametrize("args", [(0, 0, 0), (0, 3600.1, .2), (2, 1, 1), (None, 3600, .1),
                                  (.2, 3500, float("nan")), (.1, True, 0), (-1, 1200, .1)])
def test_invalid_gaps_do_not_yield_bounds(args):
    with pytest.raises(ValueError):
        interval(*args)


def seal(data):
    data["review_id"] = identity({k: v for k, v in data.items() if k != "review_id"})
    return data


def source():
    rows = []
    for h, status in zip((1, 6, 12, 24), ("partial", "measured", "no_qualified_score", "pending")):
        start = f"2026-12-30T{h-1:02}:00:00+00:00"
        end = f"2026-12-30T{h:02}:00:00+00:00" if h < 24 else "2026-12-31T00:00:00+00:00"
        known = dict(value=.25, unit="kWh", qualified=True, coverage_s=3599 if h == 1 else 3600,
                     start=start, end=end, available_at="2026-12-30T07:20:00+00:00",
                     source_id="a"*64, product_id="b"*64)
        ac = dict(status=status, actual=.25 if h == 6 else None, known=known if h <= 6 else None,
                  forecast=.125, forecast_minus_actual=-.125 if h == 6 else None)
        rows.append(dict(lead=h, start=start, end=end, values=dict(ac=ac)))
    return seal(dict(schema="household-baseline-outcomes/v1", issue="e"*64, rows=rows,
                     confirmed_at="2026-12-30T00:01:18+00:00",
                     as_of="2026-12-30T14:00:00+00:00", alternative_outcome=None,
                     training_allowed=False, automatic_actuation=False))


def test_gaps_do_not_create_scores_or_labels():
    data = source()
    copy = deepcopy(data)
    result = assess(data)
    assert data == copy
    assert [r["preconfirmation_seconds"] for r in result["rows"]] == [78, 0, 0, 0]
    assert [r["status"] for r in result["rows"]] == ["partial", "measured", "no_qualified_score", "pending"]
    assert result["rows"][0]["range"]["direction"] == "under"
    assert result["rows"][1]["range"]["conditional_kwh"] == [.25, .25]
    assert [r["range"] for r in result["rows"][2:]] == [None, None]
    assert result["intervention_outcome"] is None
    assert not any(result[k] for k in ("qualification_allowed", "training_allowed", "automatic_actuation"))
    data["rows"].reverse()
    with pytest.raises(ValueError, match="verified"):
        assess(data)
    with pytest.raises(ValueError, match="order"):
        assess(seal(data))


@pytest.mark.parametrize("field,value", [("coverage_s", 3600), ("qualified", False), ("unit", "Wh"),
                                         ("available_at", "2026-12-31T00:00:00+00:00")])
def test_resealed_observation_must_be_coherent(field, value):
    data = source()
    data["rows"][0]["values"]["ac"]["known"][field] = value
    with pytest.raises(ValueError):
        assess(seal(data))
