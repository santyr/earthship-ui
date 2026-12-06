#!/usr/bin/env python3
"""Read local original inputs and replay a snapshot; output JSON only to stdout."""
import argparse
import ast
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import stat
import subprocess
import sys
from household.codec import loads, canonical
from household.replay import compile_inputs, verify_replay, _instant, MAX_BYTES

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT/'openhab/scripts'
VALIDATORS = ('pv_day_evidence.py','weather_temperature_sources.py','weather_temperature_reader.py',
              'weather_temperature_evidence.py','weather_temperature_config.py','weather_temperature_history.py',
              'thermal_model/temperature_history.py',
              'thermal_model/schema.py')
SOURCE_ROOTS=(*VALIDATORS,'household/__init__.py','household/power_capture.py','household/sensor_observations.py',
    'household_snapshot.py','household_capture.py','household_plan.py',
    'household_pipeline.py','household_outcomes.py','hourly_temperature_runtime.py')


def _read(path,maximum,*,private=False):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size>maximum or (private and (info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o600)):
            raise ValueError('bounded owned original file required')
        with os.fdopen(fd,'rb',closefd=False) as stream:raw=stream.read(maximum+1)
        if len(raw)>maximum: raise ValueError('original file byte budget exceeded')
        return raw
    finally:os.close(fd)


@lru_cache(maxsize=64)
def _literal_imports(raw, filename, package):
    # Cache the parse of exact bytes only. The caller still reads every source
    # and resolves every dependency against the current filesystem.
    imports = []
    for node in ast.walk(ast.parse(raw, filename=filename)):
        if isinstance(node, ast.Import):
            imports.extend((alias.name, True) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            prefix = package[:len(package)-node.level+1] if node.level else ()
            name = '.'.join(prefix + ((node.module,) if node.module else ()))
            imports.append((name, True))
            imports.extend((name+'.'+alias.name, False) for alias in node.names)
    return tuple(imports)


def _household_source_paths(roots,*,scripts,max_sources=128):
    """Literal package-import closure, without executing any inspected source.

    Entry points and external/native sources retain their explicit validators.
    Unrelated archive/scenario modules are not dependencies of a base snapshot.
    """
    if type(max_sources) is not int or not 1<=max_sources<=176:
        raise ValueError('bounded household source limit required')
    scripts=Path(scripts);pending=[scripts/name for name in roots];found=set()
    def module_path(name):
        base=scripts.joinpath(*name.split('.'))
        if (base/'__init__.py').is_file():return base/'__init__.py'
        if base.with_suffix('.py').is_file():return base.with_suffix('.py')
        return None
    def add(name,*,required=False):
        if name!='household' and not name.startswith('household.'):return
        path=module_path(name)
        if path is None:
            if required:raise ValueError('literal household source dependency missing: '+name)
            return
        pending.append(path)
        # Python executes parent package initializers before a child module.
        for i in range(1,len(name.split('.'))):
            parent=module_path('.'.join(name.split('.')[:i]))
            if parent is not None:pending.append(parent)
    while pending:
        path=pending.pop()
        if path in found:continue
        if len(found)>=max_sources:raise ValueError('bounded snapshot source closure exhausted')
        if not path.is_relative_to(scripts):raise ValueError('fixed source namespace required')
        imports=_literal_imports(_read(path,262144),str(path),path.relative_to(scripts).with_suffix('').parts[:-1])
        found.add(path)
        for name,required in imports:
            add(name,required=required)
    return sorted(found)


def runtime_manifest():
    import earthship_energy.bms_evidence as bms
    paths={('openhab/scripts/'+name):SCRIPTS/name for name in VALIDATORS}
    paths.update({str(path.relative_to(ROOT)):path for path in _household_source_paths(SOURCE_ROOTS,scripts=SCRIPTS)})
    paths['openhab/scripts/household_snapshot.py']=Path(__file__).resolve()
    paths['openhab/scripts/household_capture.py']=SCRIPTS/'household_capture.py'
    paths['openhab/scripts/hourly_temperature_runtime.py']=SCRIPTS/'hourly_temperature_runtime.py'
    import earthship_energy.db as db
    paths['companion/earthship_energy/db.py']=Path(db.__file__)
    paths['companion/earthship_energy/bms_evidence.py']=Path(bms.__file__)
    paths.update({name:ROOT/name for name in ('openhab/managed-resources.json','openhab/file-config/ownership.json')})
    return {name:sha256(_read(path,262144)).hexdigest() for name,path in paths.items()}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True);parser.add_argument('--expect',type=Path)
    args=parser.parse_args(argv)
    try:
        inputs_raw=_read(args.input,MAX_BYTES,private=True);bundle=loads(inputs_raw)
        if _instant(bundle['as_of'])>datetime.now(timezone.utc): raise ValueError('future source bundle refused')
        managed_raw=_read(ROOT/'openhab/managed-resources.json',262144)
        ownership_raw=_read(ROOT/'openhab/file-config/ownership.json',262144)
        managed,ownership=map(loads,(managed_raw,ownership_raw))
        runtime=runtime_manifest()
        if runtime['openhab/managed-resources.json']!=sha256(managed_raw).hexdigest() or runtime['openhab/file-config/ownership.json']!=sha256(ownership_raw).hexdigest():
            raise ValueError('original manifests changed during collection')
        revision=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],timeout=3,text=True).strip()
        result=compile_inputs(bundle,managed=managed,ownership=ownership,code_revision=revision,runtime_manifest=runtime)
        if args.expect:verify_replay(loads(_read(args.expect,262144,private=True)),result)
        if _read(args.input,MAX_BYTES,private=True)!=inputs_raw or runtime_manifest()!=runtime or subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],timeout=3,text=True).strip()!=revision:
            raise ValueError('original input or runtime changed during replay')
        sys.stdout.buffer.write(canonical(result)+b'\n');return 0
    except Exception:
        print('Household snapshot refused: invalid or changed original inputs.',file=sys.stderr)
        return 1


if __name__=='__main__':raise SystemExit(main())
