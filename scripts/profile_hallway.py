"""Offline CPU profile and paired morning replay. Never installs a fit."""
import argparse
from contextlib import contextmanager
from datetime import timedelta
import json
from math import isfinite
from pathlib import Path
import resource
from statistics import mean
from time import monotonic, process_time

import hallway_curves as curves
import native_hallway_training as native
from household.state_confirmation import read_confirmed_state
from native_thermal_artifact import digest, LIMITS
from thermal_model.graduation_policy import _utc, _sha


def read(path, limit=1 << 20):
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('oversized evidence')
    return json.loads(raw)


class Profile:
    def __init__(self):
        self.deadline = monotonic() + 170
        self.stages = {}

    def check(self):
        if monotonic() >= self.deadline:
            raise TimeoutError('offline profiling deadline')

    @contextmanager
    def stage(self, name):
        self.check()
        wall, cpu = monotonic(), process_time()
        yield
        row = self.stages.setdefault(name, dict(calls=0, wall=0., cpu=0.))
        row['calls'] += 1
        row['wall'] += monotonic() - wall
        row['cpu'] += process_time() - cpu
        self.check()


def rebuild(history, root, guard):
    """Time production acquisition from frozen inputs without polling openHAB."""
    sources = history['sources']
    if not isinstance(sources, list) or not 1 <= len(sources) <= native.MAX_PARTS:
        raise ValueError('invalid source count')
    root = root.resolve(strict=True)

    def source(name):
        guard()
        path = Path(name)
        if (not path.is_absolute() or not path.is_relative_to(root)
                or path.resolve(strict=True) != path or not path.is_file()):
            raise ValueError('expected original native source')
        return path

    parts = [(source(s['snapshot']), source(s['geometry'])) for s in sources]
    rebuilt, rows = native.collect(parts, assessed_at=history['assessed_at'], guard=guard)
    if native._hash(rebuilt) != native._hash(history):
        raise ValueError('rebuilt history differs')
    return rows


def training_rows(history, fit, issue, *, root=None, profile=None):
    if native._hash(history) != fit['dataset_sha256'] or fit['model_rule'] != curves.RULE:
        raise ValueError('hallway training data differ')
    end = _utc(fit['training_end'])
    table = {_utc(t): values for t, *values in history['grid']}
    if len(table) != len(history['grid']) or max(table) > end or end > issue:
        raise ValueError('duplicate or future training sample')
    if root is None:
        rows = curves.windows(table)
    else:
        with profile.stage('collect_sources'):
            rows = rebuild(history, root, profile.check)
    if len(rows) != fit['endpoint_count']:
        raise ValueError('training support differs')
    return rows


def morning_targets(issue, intervals, observed):
    times = [issue + timedelta(hours=h) for h in range(2, 11)]
    if [_utc(x['end']) for x in intervals[1:10]] != times:
        raise ValueError('forecast target clocks differ')
    return [observed.get(t.isoformat()) for t in times]


def paired(actual, original, candidate):
    if len(actual) != 9 or any(type(x) not in (int, float) or not isfinite(x)
                              for seq in (actual, original, candidate) for x in seq):
        raise ValueError('nine complete morning observations required')
    return [dict(errors=[p-y for p, y in zip(values, actual, strict=True)],
                 peak=max(values)-max(actual)) for values in (original, candidate)]


def reproduce(history, rows, fit, profile):
    with profile.stage('fit_original'):
        coefficients = curves.fit(rows, deadline=profile.deadline, guard=profile.check)
    with profile.stage('verify_original'):
        if native.describe(history, rows, coefficients, check=profile.check) != fit:
            raise ValueError('original fit did not reproduce')
    return coefficients


def scheduled(native_root, run, profile):
    """Reconstruct one retained scheduled fit without requiring a forecast issue."""
    base = native_root.resolve(strict=True)
    if run.parent != base or run.resolve(strict=True) != run:
        raise ValueError('expected original native run')
    with profile.stage('read_fit'):
        evidence = read(run/'fit-evidence.json', LIMITS['fit_evidence'])
        if evidence['schema'] != 'earthship-hallway-curve-evidence/v1':
            raise ValueError('unsupported fit evidence')
        fit = evidence['fit']
        dataset = _sha(fit['dataset_sha256'])
        history = read(run/(dataset+'.hallway-history-v1.json'), LIMITS['dataset'])
    rows = training_rows(history, fit, _utc(evidence['created_at']), root=base, profile=profile)
    reproduce(history, rows, fit, profile)
    return dict(schema='hallway-scheduled-replay/v1', release_authorized=False,
                dataset_sha256=dataset, endpoints=len(rows), sources=len(history['sources']),
                seconds=profile.stages, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def replay(case, observed, args, profile):
    with profile.stage('read_issue'):
        _, state = read_confirmed_state(args.shared, _sha(case['state']), guard=profile.check)
        bundle = state['forecast']
        issue = _utc(bundle['origin'])
        products = {p['target']: p for p in bundle['products']}
        air, mass = [products[k+'_temperature'] for k in ('air', 'mass')]
        model = _sha(air['model_id'])
        if (model != mass['model_id'] or bundle['bundle_id'] != case['bundle']
                or bundle['origin'] != case['issue'] or len(air['intervals']) != 24):
            raise ValueError('different forecast issue')
        name = issue.strftime('%Y%m%dT%H%M%SZ-') + model + '.native-forecast-geometry-v1.json'
        path, = args.native.glob('????????-*/geometry-live/' + name)
        root = path.parent.parent
        g = read(path, LIMITS['geometry'])['geometry']
        geom = native.replay_series(json.dumps(g).encode(), request=g['request'],
                                    expected_series_sha256=g['series_sha256'],
                                    expected_native_runtime=g['native_runtime'])
        artifact = read(root/'candidate'/(model+'.native-hallway-candidate-v1.json'))
        if (digest(artifact, 'artifact_sha256') != model or artifact['artifact_sha256'] != model
                or _utc(artifact['created_at']) > issue):
            raise ValueError('different or later model')
        fit = artifact['fit']
        history = read(root/(_sha(fit['dataset_sha256'])+'.hallway-history-v1.json'), LIMITS['dataset'])
    if args.rebuild_sources:
        rows = training_rows(history, fit, issue, root=args.native, profile=profile)
    else:
        with profile.stage('prepare'):
            rows = training_rows(history, fit, issue)
    with profile.stage('select_recent'):
        cutoff = _utc(fit['training_end']) - timedelta(days=28)
        recent = [row for row in rows if row[0] >= cutoff]
    coefficients = reproduce(history, rows, fit, profile)
    with profile.stage('fit_recent'):
        params = curves.fit(recent, deadline=profile.deadline, guard=profile.check)
    with profile.stage('forecast'):
        weather = []
        for x, y in zip(products['outdoor_temperature']['intervals'],
                        products['solar_radiation']['intervals'], strict=True):
            if x['end'] != y['end']:
                raise ValueError('weather clocks differ')
            weather.append(curves.WeatherStep(_utc(x['end']), x['value'], y['value']))
        paths = []
        for p in (fit['coefficients'], params):
            model = curves.NativeHallway(tuple(p), geom, g['series_sha256'])
            result = model.rollout(origin_at=issue, air_f=air['initial_value'],
                                   mass_f=mass['initial_value'], forcings=tuple(weather), guard=profile.check)
            paths.append([a for a, _ in result.states[11::12]])
        if paths[0] != [x['value'] for x in air['intervals']]:
            raise ValueError('could not reproduce original hourly predictions')
        actual = morning_targets(issue, air['intervals'], observed)
        return paired(actual, paths[0][1:10], paths[1][1:10])



def summarize(rows):
    def metrics(errors):
        return dict(n=len(errors), mae=mean(map(abs, errors)), bias=mean(errors))
    return dict(hourly=metrics([e for row in rows for e in row['errors']]),
                peak=metrics([row['peak'] for row in rows]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--shared', type=Path)
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--scheduled-run', type=Path, help='rebuild one original native fit')
    parser.add_argument('--rebuild-sources', action='store_true',
                        help='reassemble each history from its original native snapshots and geometry')
    args = parser.parse_args()
    profile = Profile()
    if args.scheduled_run:
        if args.shared or args.evidence or args.rebuild_sources:
            parser.error('--scheduled-run requires only --native and always rebuilds sources')
        print(json.dumps(scheduled(args.native, args.scheduled_run, profile), allow_nan=False))
        return
    if not args.shared or not args.evidence:
        parser.error('morning replay requires --shared and --evidence')
    issues = read(args.evidence/'issues.json')
    days = read(args.evidence/'comparison.json')
    if not 1 <= len(days) <= 31 or len({row['day'] for row in days}) != len(days):
        raise ValueError('one distinct morning per day required')
    results = [replay(issues[str(row['day'])], row['actual'], args, profile) for row in days]
    print(json.dumps(dict(schema='hallway-morning-replay/v1', release_authorized=False,
                          original=summarize([r[0] for r in results]),
                          recent_28_days=summarize([r[1] for r in results]),
                          seconds=profile.stages, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
                     allow_nan=False))


if __name__ == '__main__':
    main()
