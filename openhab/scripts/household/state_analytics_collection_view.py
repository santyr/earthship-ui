"""Read-only collector view acquired after excluding analytics acquisitions.

The database factory must create fresh connections: a separate server-commit
drain precedes the repeatable-read snapshot inside the existing archive owner's
exclusive lock. All participating writers must use the matching transaction
barrier in the same database; this primitive does not qualify that deployment.
Keep this
context open through any subsequent qualified collection transaction. A returned
census is only dated evidence once the context closes. No deletion is provided.
"""
from contextlib import contextmanager
from .state_archive_exclusion import archive_owner_exclusion
from .state_analytics_inventory import capture
from .state_analytics_database_barrier import drain_commits


@contextmanager
def analytics_collection_view(store, connection_factory, *, consume, owner_locks=(), guard=lambda: None):
    with archive_owner_exclusion(store, owner_locks=owner_locks, guard=guard) as verify:
        # File exclusion prevents new participating acquisitions. A dead client
        # can still have a server COMMIT in progress; drain it before the fresh
        # repeatable-read connection creates its snapshot.
        drain_commits(connection_factory,guard=verify)
        census = capture(connection_factory, consume=consume, guard=verify)
        verify()
        yield census
        verify()
