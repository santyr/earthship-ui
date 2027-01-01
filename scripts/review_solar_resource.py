"""Offline comparison of original PV, shared PV and conditional glazing.

Run under the immutable issuer first with --incumbent. No source downloads,
score writes, actuation, parameter updates or model selection.
"""
import argparse
import os
from pathlib import Path
from time import perf_counter
from datetime import timedelta

from household.codec import canonical, identity, loads
from household.state_fields import clock
from household.state_confirmation import read_confirmed_state
from household.forecast_originals import read_original_with_inputs
from household.weather_originals import read_weather_inputs, original_read_guard, retained_input_reads
from household_solar_horizon import horizon_configuration, prepare_horizon_source
from household_pv_components import project_window_components

CONFIG = Path(__file__).resolve().parents[1] / "openhab"


def require(test, message):
    if not test:
        raise ValueError(message)


def inputs(store, key, guard):
    marker, state = read_confirmed_state(store, key, guard=guard)
    bundle = state["forecast"]
    require(bundle is not None and marker["issued"] and marker["bundle_id"] == bundle["bundle_id"],
            "confirmed original forecast required")
    original, frozen = read_original_with_inputs(store, bundle)
    data = frozen.to_dict()
    with original_read_guard(guard):
        weather = read_weather_inputs(store, data["weather_retention"])
    frozen.validate_weather(weather)
    energy = original["energy"]
    near = energy["native_forecast"]
    issued = energy["component"]["component_window"]["raw_projection"]
    start, end = clock(issued["origin"]), clock(issued["through"])
    require(start == clock(bundle["origin"]) == clock(near["origin"])
            and end == start+timedelta(hours=24), "original 24-hour near issue required")
    raw = data["component_selection"]["sources"]["horizon_path"]["raw"].encode()
    source = prepare_horizon_source(raw, available_at=clock(data["captured_at"]))
    terrain, reason = horizon_configuration(source, origin=start, site=near["site"],
                                            timezone_name=near["site"]["timezone"])
    require(reason is None and identity(terrain["profile"]) == issued["horizon_sha256"],
            "matching original site horizon required")
    def path(forecast, positions, left, right):
        return dict(forecast=forecast, positions=positions, start=left, end=right,
                    timezone_name=issued["timezone"], horizon_profile=terrain["profile"])
    short = path(near, frozen.positions(weather), start, end)
    longer = None
    extension = original.get("extended_pv")
    if extension is not None:
        from household.independent_extended_pv import context
        ext = context(frozen, weather, assessed_at=extension["inputs"]["assessed_at"])
        require(end == ext["start"] and ext["origin"] == start, "mismatched extension boundary")
        longer = path(ext["forecast"], ext["positions"], end, ext["end"])
    return dict(state=key, issue=start, bundle=bundle["bundle_id"], confirmation=marker["confirmation_id"],
                preparation=original["preparation_id"], forecast_inputs=bundle["input_snapshot_id"],
                selected_raw=issued, near=short, extended=longer,
                selected_projection=energy["component"]["component_window"]["projection"]["projection_sha256"],
                selected_products={p["target"]:p for p in bundle["products"]
                                   if p["target"] in ("reported_soc", "household_demand")})


def compare(case, *, guard, incumbent=False):
    issued = case["selected_raw"]
    args = dict(array=issued["array"], assumptions=issued["assumptions"])
    result = {k: case[k] for k in ("state", "issue", "bundle", "confirmation", "preparation", "forecast_inputs")}
    result.update(incumbent=incumbent, solar=None, measurement=False, automatic_actuation=False)
    guard()
    if not incumbent:
        from household.solar_resource import SolarResource
        from household.solar_receivers import glazing_response, join_resources
        from household_pv_components import array_projection
        from household.glazing import specification
        glass = specification(loads((CONFIG/"household-glazing.json").read_bytes()),
                              loads((CONFIG/"shade-observation-inventory.json").read_bytes()))
        solar = SolarResource()
    windows = {}
    began = perf_counter()
    for name in ("near", "extended"):
        info = case[name]
        if info is None:
            continue
        if incumbent:
            pv = project_window_components(**info, **args)
        else:
            window = solar.prepare(**info, guard=guard)
            windows[name] = window
            pv = array_projection(solar, window, **args, guard=guard)
        if name == "near":
            require(canonical(pv) == canonical(issued), "raw PV replay differs from retained projection")
        result[name] = dict(origin=info["start"], through=info["end"], raw_id=pv["projection_sha256"],
                            segments=len(pv["segments"]), support=pv["source_support"],
                            potential_kwh=pv["potential_pv_kwh"])
        if not incumbent:
            result[name]["resource"] = window.reference()
            result[name]["glass"] = glazing_response(solar, window, glass, guard=guard, reconstruction=True)
        guard()
    result["elapsed"] = perf_counter()-began
    if not incumbent:
        result["solar"] = join_resources(windows["near"], windows.get("extended"), boundary=case["near"]["end"])
        result["counts"] = solar.counts()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("store", type=Path)
    p.add_argument("state")
    p.add_argument("--incumbent", action="store_true")
    args = p.parse_args()
    deadline = perf_counter()+70
    def guard(_path=None):
        if perf_counter() >= deadline:
            raise TimeoutError("review budget")
    require(os.statvfs(args.store).f_flag & os.ST_RDONLY, "mount original store read-only")
    with retained_input_reads():
        case = inputs(args.store, args.state, guard)
    result = compare(case, guard=guard, incumbent=args.incumbent)
    raw = canonical(result)
    require(len(raw) <= 1024**2, "oversize solar comparison")
    print(raw.decode())


if __name__ == "__main__":
    main()
