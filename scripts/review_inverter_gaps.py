"""How much can incomplete inverter-output coverage change the direction of a miss?"""
import math
import re
from datetime import timedelta

from earthship_energy.ac_evidence import BOUNDS, FIELD
from household.codec import identity
from household.state_fields import clock


def _number(value):
    if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
        raise ValueError("nonnegative finite energy or duration required")
    return value


def interval(known_kwh, covered_s, predicted_kwh):
    """Sensitivity to gaps within the evidence contract, with no coverage scaling."""
    known = _number(known_kwh)
    seconds = _number(covered_s)
    predicted = _number(predicted_kwh)
    low, high = BOUNDS[FIELD]
    if not 0 < seconds <= 3600 or not 0 <= low < high:
        raise ValueError("invalid observation interval or range")
    if known > high * seconds / 3_600_000 + 1e-9:
        raise ValueError("power implied by known energy exceeds evidence range")
    missing = 3600 - seconds
    minimum, maximum = (known + missing * w / 3_600_000 for w in (low, high))
    if predicted < minimum:
        direction = "under"
    elif predicted > maximum:
        direction = "over"
    else:
        direction = "indeterminate" if missing else "equal"
    return dict(missing_seconds=missing, known_kwh=known, forecast_kwh=predicted,
                conditional_kwh=[minimum, maximum], direction=direction,
                forecast_minus_conditional_kwh=[predicted - maximum, predicted - minimum])


def assess(report):
    """Use the frozen, original one-hour targets. Never change their status or score."""
    if (report.get("schema") != "household-baseline-outcomes/v1"
            or report["review_id"] != identity({k: v for k, v in report.items() if k != "review_id"})
            or report["alternative_outcome"] is not None or report["training_allowed"] is not False
            or report["automatic_actuation"] is not False):
        raise ValueError("verified baseline outcome review required")
    from review_issue_leads import HOURS
    if any(type(r["lead"]) is not int for r in report["rows"]) or tuple(r["lead"] for r in report["rows"]) != HOURS:
        raise ValueError("original leads in order required")
    origin = clock(report["rows"][0]["start"])
    confirmation, cutoff = clock(report["confirmed_at"]), clock(report["as_of"])
    if not origin <= confirmation < origin + timedelta(hours=1) or confirmation > cutoff:
        raise ValueError("confirmation outside first target hour")
    records = []
    for row in report["rows"]:
        item = row["values"]["ac"]
        status = item["status"]
        start, end = clock(row["start"]), clock(row["end"])
        if start != end - timedelta(hours=1) or end != origin + timedelta(hours=row["lead"]):
            raise ValueError("original target grid required")
        result = dict(lead=row["lead"], end=row["end"], status=status, range=None,
                      preconfirmation_seconds=max(0., (confirmation - start).total_seconds()))
        records.append(result)
        if status in ("pending", "no_qualified_score", "unsupported"):
            if item["actual"] is not None or item["forecast_minus_actual"] is not None:
                raise ValueError("unavailable observation contains a score")
            continue
        observed = item["known"]
        if (not observed or observed["qualified"] is not True or observed["unit"] != "kWh"
                or observed["start"] != row["start"] or observed["end"] != row["end"]
                or any(not re.fullmatch("[0-9a-f]{64}", observed[k]) for k in ("source_id", "product_id"))
                or not end <= clock(observed["available_at"]) <= cutoff):
            raise ValueError("original supported inverter hour required")
        data = interval(observed["value"], observed["coverage_s"], item["forecast"])
        expected = "partial" if data["missing_seconds"] else "measured"
        actual = observed["value"] if expected == "measured" else None
        error = None if actual is None else item["forecast"] - actual
        if status != expected or item["actual"] != actual or item["forecast_minus_actual"] != error:
            raise ValueError("observation conflicts with its coverage")
        result.update(range=data, source_id=observed["source_id"], product_id=observed["product_id"])
    return dict(schema="inverter-gap-sensitivity/v1", review=report["review_id"], issue=report["issue"],
                as_of=report["as_of"], field=FIELD, assumed_missing_power_w=list(BOUNDS[FIELD]),
                rows=records, training_allowed=False, automatic_actuation=False,
                qualification_allowed=False, intervention_outcome=None)
