"""Inventory possible MainUI consumers without retaining or evaluating expressions."""
from hashlib import sha256
import json
import re


def _digest(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _strings(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key
            yield from _strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _strings(child)
    elif isinstance(value, str):
        yield value


def inventory(groups, names):
    """Include transitive widget candidates even if the widget graph is cyclic."""
    known = set(names)
    indexed = {}
    for kind in ('page', 'widget'):
        for record in groups[kind]:
            identity = kind, record['uid']
            if not identity[1] or identity in indexed:
                raise ValueError('invalid component identity')
            refs, children = set(), set()
            expressions = 0
            # A registered UID may itself start with "widget:". Only the root
            # identity is metadata. Nested parameters can still name a widget.
            definition = {k: v for k, v in record.items() if k != 'uid'}
            for value in _strings(definition):
                refs.update(known.intersection(re.findall(r'[A-Za-z0-9_]+', value)))
                if value.startswith('widget:'):
                    children.add(value.removeprefix('widget:'))
                else:
                    children.update(re.findall(r'widget:([A-Za-z0-9_-]+)', value))
                expressions += value.lstrip().startswith('=')
            indexed[identity] = (refs, children, expressions, _digest(record))

    results = []
    for key, (direct, children, expressions, digest) in sorted(indexed.items()):
        pending, visited, missing, nested = set(children), set(), set(), set()
        while pending:
            uid = pending.pop()
            visited.add(uid)
            widget = indexed.get(('widget', uid))
            if widget is None:
                missing.add(uid)
            else:
                nested.update(widget[0])
                pending.update(widget[1] - visited)
        results.append(dict(kind=key[0], identity=_digest(key), content=digest,
                            direct=sorted(direct), via_widgets=sorted(nested),
                            expressions=expressions, widget_refs=len(children),
                            unresolved_widgets=len(missing)))
    return dict(components=results, complete_external_inventory=False, retire=False)
