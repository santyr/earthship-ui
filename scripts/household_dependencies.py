#!/usr/bin/env python3
"""Report sibling edges, including function-scoped imports, without executing them."""
import ast
from pathlib import Path
from collections import deque
import json

PACKAGE = Path(__file__).resolve().parents[1] / "openhab/scripts/household"


def imports(node, package):
    if isinstance(node, ast.ImportFrom):
        if node.level > 1:
            return
        module = node.module or ""
        if node.level == 1:
            module = package + ("." + module if module else "")
        for name in node.names:
            yield f"{module}.{name.name}"
    if isinstance(node, ast.Import):
        for name in node.names:
            yield name.name


def graphs(path=PACKAGE, *, include_import=True):
    files = sorted(path.glob("*.py"))
    full = {p.stem: set() for p in files}
    top = {name: set() for name in full}
    external = {name: set() for name in full}
    for source in files:
        tree = ast.parse(source.read_text(), filename=str(source))
        for stmt in ast.walk(tree):
            if not include_import and isinstance(stmt, ast.Import):
                continue
            for target in imports(stmt, path.name):
                parent, _, child = target.partition(".")
                sibling = child.split(".")[0]
                name = source.stem
                if parent != path.name:
                    external[name].add(parent)
                elif sibling in full and name != sibling:
                    full[name].add(sibling)
                    if stmt in tree.body:
                        top[name].add(sibling)
    return top, full, external


def paths(graph, start):
    """One shortest chain per reachable sibling, including a possible cycle."""
    routes = {}
    queue = deque([(start,)])
    while queue:
        route = queue.popleft()
        for name in sorted(graph[route[-1]]):
            if name not in routes:
                routes[name] = (*route, name)
                if name != start:
                    queue.append(routes[name])
    return routes


def summary(graph):
    closure = {n: paths(graph, n).keys() for n in graph}
    groups = {tuple(sorted(x for x in children if n in closure[x]))
              for n, children in closure.items() if n in children}
    return dict(modules=len(graph), edges=sum(map(len, graph.values())),
                cycles=sorted(groups, key=lambda g: (-len(g), g)))


if __name__ == "__main__":
    top, full, _ = graphs(include_import=False)
    print(json.dumps(dict(top=summary(top), nested=summary(full)), indent=2))
