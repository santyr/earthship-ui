"""Bind the revision 4 name inventory to concrete pytest executions.

Run the discovery command with --by-tree first. This is a reviewed set of
assertion locations on this revision. It does not grade a requirement, prove
physical effects or replace end-to-end, release or measurement checks.
Run each group in a separate admitted, isolated process on a read-only tree.
"""
import argparse
from collections import defaultdict
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT/'docs/earthship-shared-state-plan-2026-10-26-v4/FULL_PLAN.md'
INDEXER = ROOT/'scripts/audit-shared-state-acceptance.py'
TREES = ['openhab/scripts','scripts','tests']

# Keep literal assertions auditable. Require both the numerical and publication
# tests for bank changes. One combined graph test covers two distinct claims.
GRAPH = ('state_graph', 'each_numeric_key_once_and_independent_replay_separate')
MAPPED = {
    'missing_thermal_is_partial': [('forecast_preparation',
        'missing_thermal_inputs_publish_capable_energy_with_explicit_thermal_unavailability')],
    'new_snapshot_does_not_recenter_forecast': [('source_handoff',
        'new_physical_snapshot_keeps_exact_old_forecast_not_recentered')],
    'bank_change_invalidates_storage_only': [
        ('state_native_graph','load_graph_matches_existing_kernels_and_bank_change_reuses_load'),
        ('state_publication','bank_change_withdraws_storage_without_erasing_independent_pv')],
    'each_numeric_key_once': [GRAPH],
    'verification_replay_separate': [GRAPH],
    'cycle_freezes_model_selection': [('forecast_preparation',
        'post_capture_model_change_preserves_confirmed_physical_publication')],
    'snapshot_update_not_new_provider_fetch': [('common_weather_thermal',
        'fresh_observation_reconsiders_comparison_without_reissuing_forecast')],
    'training_transform_not_fit_on_test': [('state_demand_learning','training_preprocessing_does_not_fit_test_labels')],
    'bright_interval_recovers_storage': [('state_horizons',
        'bright_interval_recovers_storage_without_erasing_prior_cutoff')],
}
GROUPS = ('facts','products','decisions','preparation','reconsider')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        body = stream.read(1024**2+1)
    require(len(body)<=1024**2, 'expected a bounded source file')
    return sha256(body).hexdigest()


def part(task, path):
    if path.endswith('common_weather_thermal.py'):
        return 'reconsider'
    if path.endswith('forecast_preparation.py'):
        return 'preparation'
    return 'facts' if task<'S06' else 'products' if task<'S12' else 'decisions'


def bind(index):
    """Small reviewed mapping. A new ambiguous definition requires new review."""
    require(index['schema']=='earthship-shared-state-acceptance-trees/v1' and
            not index['parse_issues'] and index['plan_sha256']==digest(PLAN) and
            index['audit_tool_sha256']==digest(INDEXER), 'wrong source or incomplete discovery')
    tasks = index['tasks']
    require([t['id'] for t in tasks]==['S%02d'%i for i in range(23)],'missing tasks')
    groups = {k:{} for k in GROUPS}
    missing = set()
    for t in tasks:
        for name in t['named_python_tests']:
            candidates = t['test_name_candidates'][name]
            key = name.removeprefix('test_')
            if key in MAPPED:
                require(not candidates, 'a mapped name now exists')
                missing.add(key)
                spec = [('openhab/scripts/test_household_'+stem+'.py','test_'+method,None)
                        for stem,method in MAPPED[key]]
            else:
                require(len(candidates)==1,'absent or ambiguous definition '+name)
                entry = candidates[0]
                spec = [(entry['path'],name,entry['source_sha256'])]
            for path,fn,expected in spec:
                require(re.fullmatch('openhab/scripts/test_[a-z0-9_]+[.]py',path) and
                        re.fullmatch('test_[a-z0-9_]+',fn), 'unexpected test location')
                actual = digest(ROOT/path)
                require(expected is None or expected==actual,'changed test file')
                group = groups[part(t['id'],path)]
                tag = path+'::'+fn
                binding = group.setdefault(tag,dict(sha256=actual,requested=[]))
                binding['requested'].append([t['id'],name])
    require(missing==set(MAPPED) and sum(len(t['named_python_tests']) for t in tasks)==107,
            'review a changed plan or selector set')
    return groups


def read_index(path):
    with path.open('rb') as stream:
        data=stream.read(16*1024**2+1)
    require(len(data)<=16*1024**2,'oversized index')
    value=json.loads(data)
    expected=bind(value)
    require([s['tree'] for s in value['inventories']]==TREES,'wrong test trees')
    seen=set()
    total=len(data)
    wanted={tag.split('::')[0]:v['sha256'] for group in expected.values() for tag,v in group.items()}
    for s in value['inventories']:
        f=path.parent/s['path']
        require(f==path.with_name(path.name+'.trees')/(s['tree'].replace('/','-')+'.json') and
                f.resolve()==f and 0<s['bytes']<=16*1024**2-total,'wrong source inventory')
        with f.open('rb') as stream:
            raw=stream.read(s['bytes']+1)
        require(len(raw)==s['bytes'] and sha256(raw).hexdigest()==s['sha256'],'changed discovery receipt')
        total+=len(raw)
        files=json.loads(raw)['python_source_files']
        require(len(files)==s['file_count']<=1000,'wrong inventory size')
        for r in files:
            key=r['path']
            if key in wanted:
                require(key not in seen and r['sha256']==wanted[key],'unrelated test inventory')
                seen.add(key)
    require(seen==set(wanted),'missing assertion source')
    return expected,sha256(data).hexdigest()


class Record:
    def __init__(self, expected):
        self.expected = expected
        self.chosen = defaultdict(list)
        self.results = defaultdict(list)
        self.children = defaultdict(list)

    def pytest_collection_modifyitems(self, config, items):
        selected, other = [], []
        for item in items:
            name = getattr(item,'originalname',None) or item.name
            selector = item.path.relative_to(ROOT).as_posix()+'::'+name
            if selector in self.expected:
                self.chosen[selector].append(item.nodeid)
                selected.append(item)
            else:
                other.append(item)
        config.hook.pytest_deselected(items=other)
        items[:] = selected

    def pytest_runtest_logreport(self, report):
        # Pytest 9 emits an extra report for each unittest.subTest under
        # its parent's node id. Keep that evidence separate. A subtest
        # cannot stand in for a missing call or earn another selector.
        import pytest
        target = self.children if isinstance(report, getattr(pytest, 'SubtestReport', ())) else self.results
        target[report.nodeid].append((report.when,report.outcome))

    def report(self):
        require(self.chosen.keys()==self.expected.keys(),'missing collected case')
        nodes=[n for ids in self.chosen.values() for n in ids]
        require(len(nodes)==len(set(nodes)) and set(nodes)==self.results.keys(),'case inventory changed')
        for item in self.results.values():
            require(item==[(stage,'passed') for stage in ('setup','call','teardown')], 'incomplete pytest result')
        require(self.children.keys() <= self.results.keys() and
                all(result==('call','passed') for cases in self.children.values() for result in cases),
                'unknown or incomplete subtest')
        return {selector:dict(binding, passed=self.chosen[selector],
                              subtests={key:len(self.children[key]) for key in self.chosen[selector]
                                        if key in self.children})
                for selector,binding in self.expected.items()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('index',type=Path)
    parser.add_argument('group',choices=GROUPS)
    args=parser.parse_args()
    require(Path.cwd()==ROOT,'run from the source root')
    groups,pin=read_index(args.index.resolve(strict=True))
    expected=groups[args.group]
    files=sorted({key.split('::')[0] for key in expected})
    record=Record(expected)
    import pytest
    with redirect_stdout(sys.stderr):
        rc=pytest.main(['-q','--tb=short','-p','no:cacheprovider',*files],plugins=[record])
    if rc:
        raise SystemExit(rc)
    require((groups,pin)==read_index(args.index.resolve(strict=True)), 'test inputs changed during execution')
    result=dict(group=args.group,index=pin,executor=digest(Path(__file__)),bindings=record.report(),
                passed=len(record.results),subtests=sum(map(len,record.children.values())),
                full_plan_complete=False)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
