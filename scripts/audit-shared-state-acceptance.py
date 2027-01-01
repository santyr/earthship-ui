#!/usr/bin/env python3
"""Index normative v4 acceptance names without importing or running target code.

Presence is discovery evidence, never semantic coverage, collection or a pass.
"""
from pathlib import Path
from hashlib import sha256
from datetime import datetime,timezone
import argparse,ast,json,re,os


TREES = ('openhab/scripts', 'scripts', 'tests')
MAX_FILES = 1000
MAX_FILE_BYTES = 1024**2
MAX_BYTES = 16*MAX_FILE_BYTES


def paths_for(root, trees):
    paths = []
    for folder in trees:
        tree = root/folder
        if not tree.is_dir() or tree.resolve()!=tree:
            raise ValueError('literal test directory required')
        for p in tree.rglob('test*.py'):
            if p.is_file():
                if len(paths)>=MAX_FILES:
                    raise ValueError('test-source inventory bound exhausted')
                if p.resolve()!=p:
                    raise ValueError('literal test source required')
                paths.append(p)
    return sorted(paths)


def verify_inventory(root, trees, files):
    # Include additions and removals during capture, including an initially empty tree.
    paths = paths_for(root, trees)
    if [str(p.relative_to(root)) for p in paths]!=[r['path'] for r in files]:
        raise ValueError('test inventory changed during capture')
    for p, row in zip(paths, files, strict=True):
        with p.open('rb') as stream:
            data = stream.read(row['bytes']+1)
        if len(data)!=row['bytes'] or sha256(data).hexdigest()!=row['sha256']:
            raise ValueError('test source changed after capture')


def audit(root, *, tree=None, remaining=MAX_BYTES):
    root=Path(root).resolve();package=root/'docs/earthship-shared-state-plan-2026-10-26-v4';plan=package/'FULL_PLAN.md';raw=plan.read_bytes()
    if len(raw)>1024**2:raise ValueError('bounded normative plan required')
    pins={line.split(maxsplit=1)[1].strip().removeprefix('./'):line.split(maxsplit=1)[0] for line in (package/'MANIFEST.sha256').read_text().splitlines() if line.strip()}
    if pins.get('FULL_PLAN.md')!=sha256(raw).hexdigest():raise ValueError('original normative plan hash differs')
    text=raw.decode();headers=list(re.finditer(r'^## (.+)$',text,re.M));tasks=[]
    for n,header in enumerate(headers):
        match=re.match(r'(S\d{2})\s',header[1])
        if not match:continue
        body=text[header.end():headers[n+1].start() if n+1<len(headers) else len(text)]
        files=sorted(set(re.findall(r'\btest_[a-z0-9_]+\.py\b',body)))
        names=sorted({m[0] for m in re.finditer(r'\btest_[a-z0-9_]+\b',body) if not body[m.end():].startswith('.py') and not m[0].endswith('_')})
        tasks.append(dict(id=match[1],heading=header[1],line=text[:header.start()].count('\n')+1,named_python_tests=names,named_python_files=files,
            checklist=[s.strip() for s in body.splitlines() if s.startswith('- [ ]')]))
    if [t['id'] for t in tasks]!=['S'+str(i).zfill(2) for i in range(23)]:raise ValueError('complete original S00-S22 scope required')
    if (tree is not None and tree not in TREES) or not 0<=remaining<=MAX_BYTES:
        raise ValueError('unknown test scope or byte allowance')
    trees = (tree,) if tree is not None else TREES
    paths = paths_for(root, trees)
    wanted = {name for task in tasks for name in task['named_python_tests']}
    files=[];definitions={};issues=[];total=0
    for p in paths:
        if p.resolve()!=p:raise ValueError('literal test source required')
        before=p.stat()
        with p.open('rb') as stream:
            data=stream.read(min(MAX_FILE_BYTES,remaining-total)+1)
        total+=len(data)
        if len(data)>MAX_FILE_BYTES or total>remaining:raise ValueError('test-source byte budget exhausted')
        after=p.stat()
        if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError('test source changed during capture')
        relative=str(p.relative_to(root));pin=sha256(data).hexdigest();files.append(dict(path=relative,sha256=pin,bytes=len(data)))
        try:tree=ast.parse(data,filename=relative)
        except (SyntaxError,UnicodeError) as error:issues.append(dict(path=relative,error=type(error).__name__));continue
        for node in ast.walk(tree):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in wanted:
                definitions.setdefault(node.name,[]).append(dict(path=relative,line=node.lineno,source_sha256=pin,syntax_only=True,collection_qualified=False))
    by_name={}
    for row in files:by_name.setdefault(Path(row['path']).name,[]).append(row)
    for task in tasks:
        task['test_name_candidates']={name:definitions.get(name,[]) for name in task['named_python_tests']}
        task['file_name_candidates']={name:by_name.get(name,[]) for name in task['named_python_files']}
        task['names_not_found']=[name for name,rows in task['test_name_candidates'].items() if not rows]
        task['files_not_found']=[name for name,rows in task['file_name_candidates'].items() if not rows]
        task['acceptance_status']='unproven_requires_semantic_and_runtime_evidence'
    verify_inventory(root,trees,files)
    requirements=[line for line in text.splitlines() if re.match(r'\| Q\d{2} \|',line)]
    gates=[line for line in text.splitlines() if re.match(r'\| G[0-7] ',line)]
    return dict(schema='earthship-shared-state-acceptance-name-index/v1',audit_tool_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),captured_at=datetime.now(timezone.utc).isoformat(),plan_sha256=sha256(raw).hexdigest(),
        python_source_files=files,python_source_bytes=total,parse_issues=issues,tasks=tasks,requirements= requirements,release_gates=gates,
        target_source_executed=False,tests_executed=False,name_presence_is_acceptance=False,full_plan_complete=False,
        scope='Inspected Python syntax and S00-S22 names in '+', '.join(trees)+'. JS/UI, semantic equivalence, test collection, runtime and scientific qualification remain unverified.')


def encoded(value):
    return json.dumps(value, indent=2).encode()+b'\n'


def write_new(path, raw):
    fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)


def partitioned(root, output):
    """Keep the existing per-inventory bound. Never build an unlimited file list."""
    import copy
    root = Path(root).resolve()
    # The top-level reference is written last. Partial output has no completion marker.
    output = Path(output)
    parts = output.with_name(output.name+'.trees')
    if output.exists():
        raise FileExistsError(output)
    parts.mkdir(mode=0o700)
    summary = None
    written = size = count = 0
    for tree in TREES:
        page = audit(root, tree=tree, remaining=MAX_BYTES-size)
        raw = encoded(page)
        written += len(raw)
        if written>MAX_BYTES:
            raise ValueError('bounded acceptance-name report required')
        path = parts/(tree.replace('/','-')+'.json')
        write_new(path, raw)
        if summary is None:
            summary = {k:copy.deepcopy(page[k]) for k in
                       ('plan_sha256','audit_tool_sha256','tasks','requirements','release_gates',
                        'target_source_executed','tests_executed','name_presence_is_acceptance','full_plan_complete')}
            summary.update(schema='earthship-shared-state-acceptance-trees/v1', inventories=[], parse_issues=[])
        else:
            if any(summary[k]!=page[k] for k in ('plan_sha256','audit_tool_sha256','requirements','release_gates')):
                raise ValueError('plan or audit changed across inventories')
            for item, extra in zip(summary['tasks'], page['tasks'], strict=True):
                if any(item[k]!=extra[k] for k in ('id','named_python_files','named_python_tests','checklist')):
                    raise ValueError('different normative scope')
                for field in ('test_name_candidates','file_name_candidates'):
                    for name, rows in extra[field].items():
                        item[field][name].extend(rows)
        size += page['python_source_bytes']
        count += len(page['python_source_files'])
        summary['parse_issues'].extend(page['parse_issues'])
        summary['inventories'].append(dict(tree=tree,path=str(path.relative_to(output.parent)),
            bytes=len(raw),file_count=len(page['python_source_files']),sha256=sha256(raw).hexdigest()))
        del raw, page
    for part in summary['inventories']:
        path = output.parent/part['path']
        with path.open('rb') as stream:
            raw = stream.read(part['bytes']+1)
        if sha256(raw).hexdigest()!=part['sha256']:
            raise ValueError('test inventory changed after capture')
        verify_inventory(root,(part['tree'],),json.loads(raw)['python_source_files'])
    for item in summary['tasks']:
        for field, missing in [('test_name_candidates','names_not_found'),('file_name_candidates','files_not_found')]:
            item[missing] = [k for k, rows in item[field].items() if not rows]
    summary.update(captured_at=datetime.now(timezone.utc).isoformat(),python_source_bytes=size,
                   python_source_count=count,scope='Three independent syntax inventories. No test results or qualification.')
    raw = encoded(summary)
    if written+len(raw)>MAX_BYTES:
        raise ValueError('bounded acceptance-name report required')
    write_new(output,raw)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--by-tree',action='store_true',help='Write one bounded inventory per directory and link the results')
    a=p.parse_args()
    a.output.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if a.by_tree:
        value=partitioned(a.root,a.output)
        count=value['python_source_count']
    else:
        value=audit(a.root)
        count=len(value['python_source_files'])
        raw=encoded(value)
        if len(raw)>MAX_BYTES:
            raise ValueError('bounded acceptance-name report required')
        write_new(a.output,raw)
    print(json.dumps(dict(tasks=len(value['tasks']),requirements=len(value['requirements']),
        gates=len(value['release_gates']),python_source_files=count,parse_issues=len(value['parse_issues']),
        test_names=sum(len(t['named_python_tests']) for t in value['tasks']),
        names_not_found=sum(len(t['names_not_found']) for t in value['tasks']),full_plan_complete=False)))


if __name__=='__main__':
    main()
