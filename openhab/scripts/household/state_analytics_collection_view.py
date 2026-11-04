"""Read-only collector view acquired after excluding analytics acquisitions.

The database factory must create fresh connections: a separate server-commit
drain precedes the repeatable-read snapshot inside the existing archive owner's
exclusive lock. All participating writers must use the matching transaction
barrier in the same database; this primitive does not qualify that deployment.
The legacy view returns a census only. A live session also exposes its acquired
owner exclusion and can invoke the separately admitted filesystem engine after
binding that exact census. Returned census data is dated evidence after scope
exit; complete consumers, lifecycle and collection authority remain separate.
"""
from contextlib import contextmanager
from .state_archive_exclusion import archive_owner_exclusion
from .state_analytics_inventory import capture
from .state_analytics_database_barrier import drain_commits
from .codec import canonical,loads

_SESSION_AUTHORITY=object()


class AnalyticsCollectionSession:
    """A live scope, never serialized authority or complete consumer discovery."""
    def __init__(self,census,exclusion,*,authority=None):
        if authority is not _SESSION_AUTHORITY:raise ValueError('analytics session must be acquired')
        self._census=canonical(census)
        if len(self._census)>128*1024:raise ValueError('bounded analytics census required')
        self._exclusion=exclusion;self._active=True

    def verify(self):
        if not self._active:raise ValueError('analytics collection session has ended')
        self._exclusion.verify()

    @property
    def census(self):
        self.verify();return loads(self._census)

    @property
    def owner_exclusion(self):
        self.verify();return self._exclusion

    def bind_census(self,catalog,*,census_path,census_sha256):
        from hashlib import sha256
        from pathlib import Path
        from household_observation import _private_file
        from .state_archive_analytics_census import bind_census_roots
        self.verify();raw,_=_private_file(Path(census_path),128*1024)
        if raw!=self._census or sha256(raw).hexdigest()!=census_sha256:
            raise ValueError('same live session census required')
        binding=bind_census_roots(catalog,census_path=census_path,census_sha256=census_sha256,guard=self.verify)
        self.verify();return binding

    def collect(self,*,catalog,binding,plan,object_ids,authorization_path,journal_root,
                verify_selection,**options):
        """Use the exact held census and owner scope; preserve other engine gates."""
        from .state_archive_collection import collect,_copy,MAX_BATCH
        self.verify()
        if not isinstance(object_ids,list) or len(object_ids)>MAX_BATCH:raise ValueError('bounded collection object list required')
        if set(options)-{'clock_now','hook'}:raise ValueError('session owns the collection exclusion and guard')
        binding=_copy(binding);plan=_copy(plan);object_ids=list(object_ids)
        expected=self.bind_census(catalog,census_path=binding['census_path'],census_sha256=binding['census_sha256'])
        if (canonical(expected)!=canonical(binding) or plan.get('analytics_census_binding_id')!=binding['binding_id']
                or not set(binding['roots']['analytics_publication'])<=set(plan['retained'])
                or set(binding['roots']['analytics_publication'])&set(object_ids)):
            raise ValueError('complete live analytics roots must remain retained')
        def verify():
            self.verify();result=verify_selection();self.verify();return result
        return collect(catalog=catalog,plan=plan,object_ids=object_ids,authorization_path=authorization_path,
            journal_root=journal_root,owner_exclusion=self.owner_exclusion,verify_selection=verify,
            guard=self.verify,**options)


@contextmanager
def analytics_collection_session(store,connection_factory,*,consume,owner_locks=(),guard=lambda:None):
    """Keep the exact live owner lease and detached census available together."""
    with archive_owner_exclusion(store,owner_locks=owner_locks,guard=guard) as exclusion:
        drain_commits(connection_factory,guard=exclusion)
        census=capture(connection_factory,consume=consume,guard=exclusion)
        session=AnalyticsCollectionSession(census,exclusion,authority=_SESSION_AUTHORITY)
        session.verify()
        try:yield session
        finally:session._active=False


@contextmanager
def analytics_collection_view(store, connection_factory, *, consume, owner_locks=(), guard=lambda: None):
    with analytics_collection_session(store,connection_factory,consume=consume,
            owner_locks=owner_locks,guard=guard) as session:
        yield session.census
        session.verify()
