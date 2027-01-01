"""Explicit travel links in local shade simulations. The hardware inventory stays unchanged.

A linked opening inherits only the simulated travel of its position source.
The original feedback event exists exactly once. No link can grant a member
permission it did not have under the current per-window policy.
"""
from collections import Counter
from dataclasses import dataclass

from .codec import identity
from .state_fields import DIGEST, clock

SCHEMA = 'earthship-shade-coverage/v1'


@dataclass(frozen=True)
class Coverage:
    by_window: dict
    revision: str | None

    def units(self, keys):
        """Distinct movements in stable order, even on the shared boundaries."""
        return tuple(dict.fromkeys(self.by_window[k] for k in keys))

    def complete(self, groups):
        """Every coupled set must move together in the same contrast."""
        required = Counter(self.by_window.values())
        selected = set()
        for _, keys in groups:
            if len(set(keys)) != len(keys):
                return False
            counts = Counter(self.by_window[k] for k in keys)
            if selected.intersection(counts) or any(required[k] != n for k, n in counts.items()):
                return False
            selected.update(counts)
        return True

    def exclude_linked(self, excluded):
        blocked = set(self.units(excluded))
        for window, source in self.by_window.items():
            if source in blocked:
                excluded.setdefault(window, 'shared_travel_inhibited')


def coverage(glass, evidence):
    """Resolve the one original sensor for each aperture, or refuse the mapping.

    The original independent-window fixture has no coverage field. A supplied
    but incomplete revision never falls back to independence.
    """
    members = evidence['members']
    if 'coverage' not in evidence:
        return Coverage({k:k for k in members}, None)
    doc = evidence['coverage']
    fields = {'schema','glass_id','effective_at','known_at','supersedes','drives'}
    if (not isinstance(doc,dict) or set(doc)!=fields or doc['schema']!=SCHEMA or
            doc['glass_id']!=glass.configuration_id or evidence['scope']!='local_simulation'):
        raise ValueError('explicit simulation coverage revision required')
    prior = doc['supersedes']
    if prior is not None and (not isinstance(prior,str) or not DIGEST.fullmatch(prior)):
        raise ValueError('invalid preceding shade coverage reference')
    start = clock(doc['effective_at'])
    if not start <= clock(doc['known_at']) <= clock(evidence['known_at']):
        raise ValueError('unavailable shade coverage revision')
    drives = doc['drives']
    if type(drives) is not list or not 1 <= len(drives) <= len(members):
        raise ValueError('explicit bounded coverage required')
    links = {}
    for item in drives:
        if not isinstance(item,dict) or set(item)!={'source','mapping_id','windows'}:
            raise ValueError('invalid coverage row')
        source, keys = item['source'], item['windows']
        if (not isinstance(source,str) or source not in members or
                type(keys) is not list or not 1 <= len(keys) <= len(members) or source not in keys):
            raise ValueError('coverage must include its position source')
        owner = members[source]
        pin = item['mapping_id']
        if not isinstance(pin,str) or not DIGEST.fullmatch(pin) or owner['mapping_id']!=pin:
            raise ValueError('coverage position mapping changed')
        for key in keys:
            if not isinstance(key,str) or key not in members or key in links:
                raise ValueError('foreign or duplicate aperture')
            row = members[key]
            if key != source and (row['observed'] is not None or row['mapping_id']!=pin or row['epoch']!=owner['epoch']):
                raise ValueError('ambiguous shared travel or installation epoch')
            links[key] = source
        event = owner['observed']
        if event is not None and clock(event['observed_at']) < start:
            raise ValueError('feedback predates coverage revision')
    if links.keys()!=members.keys():
        raise ValueError('incomplete aperture coverage')
    return Coverage(links, identity(doc))
