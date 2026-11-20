#!/usr/bin/env python3
"""Index normative v4 acceptance names without importing or running target code.

Presence is discovery evidence, never semantic coverage, collection or a pass.
"""
from pathlib import Path
from hashlib import sha256
from datetime import datetime,timezone
import argparse,ast,json,re,os


def audit(root):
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
    paths=[]
    for folder in ('openhab/scripts','scripts','tests'):
        for path in (root/folder).rglob('test*.py'):
            if path.is_file():
                if len(paths)>=1280:raise ValueError('test-source inventory bound exhausted')
                paths.append(path)
    paths.sort()
    files=[];definitions={};issues=[];total=0
    for p in paths:
        if p.resolve()!=p:raise ValueError('literal test source required')
        before=p.stat();data=p.read_bytes();total+=len(data)
        if len(data)>1024**2 or total>16*1024**2:raise ValueError('test-source byte budget exhausted')
        after=p.stat()
        if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError('test source changed during capture')
        relative=str(p.relative_to(root));pin=sha256(data).hexdigest();files.append(dict(path=relative,sha256=pin,bytes=len(data)))
        try:tree=ast.parse(data,filename=relative)
        except (SyntaxError,UnicodeError) as error:issues.append(dict(path=relative,error=type(error).__name__));continue
        for node in ast.walk(tree):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name.startswith('test_'):
                definitions.setdefault(node.name,[]).append(dict(path=relative,line=node.lineno,source_sha256=pin,syntax_only=True,collection_qualified=False))
    by_name={}
    for row in files:by_name.setdefault(Path(row['path']).name,[]).append(row)
    for task in tasks:
        task['test_name_candidates']={name:definitions.get(name,[]) for name in task['named_python_tests']}
        task['file_name_candidates']={name:by_name.get(name,[]) for name in task['named_python_files']}
        task['names_not_found']=[name for name,rows in task['test_name_candidates'].items() if not rows]
        task['files_not_found']=[name for name,rows in task['file_name_candidates'].items() if not rows]
        task['acceptance_status']='unproven_requires_semantic_and_runtime_evidence'
    for row in files:
        if sha256((root/row['path']).read_bytes()).hexdigest()!=row['sha256']:raise ValueError('test source changed after capture')
    requirements=[line for line in text.splitlines() if re.match(r'\| Q\d{2} \|',line)]
    gates=[line for line in text.splitlines() if re.match(r'\| G[0-7] ',line)]
    return dict(schema='earthship-shared-state-acceptance-name-index/v1',audit_tool_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),captured_at=datetime.now(timezone.utc).isoformat(),plan_sha256=sha256(raw).hexdigest(),
        python_source_files=files,python_source_bytes=total,parse_issues=issues,tasks=tasks,requirements= requirements,release_gates=gates,
        target_source_executed=False,tests_executed=False,name_presence_is_acceptance=False,full_plan_complete=False,
        scope='normative S00-S22 names and Python syntax in openhab/scripts, scripts and tests; JS/UI, semantic equivalence, test collection, runtime and scientific qualification not established')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    value=audit(a.root);a.output.parent.mkdir(parents=True,exist_ok=True,mode=0o700);raw=json.dumps(value,indent=2).encode()+b'\n'
    if len(raw)>16*1024**2:raise ValueError('bounded acceptance-name report required')
    fd=os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw)
    print(json.dumps(dict(tasks=len(value['tasks']),requirements=len(value['requirements']),gates=len(value['release_gates']),python_source_files=len(value['python_source_files']),parse_issues=len(value['parse_issues']),test_names=sum(len(t['named_python_tests']) for t in value['tasks']),names_not_found=sum(len(t['names_not_found']) for t in value['tasks']),full_plan_complete=False)))

if __name__=='__main__':main()
