"""Read-only collector view acquired after excluding analytics acquisitions.

The database factory must create a fresh connection: the repeatable-read
snapshot begins inside the existing archive owner's exclusive lock. Keep this
context open through any subsequent qualified collection transaction. A returned
census is only dated evidence once the context closes. No deletion is provided.
"""
from contextlib import contextmanager
from .state_reader_lease import publication_exclusive
from .state_analytics_inventory import capture


@contextmanager
def analytics_collection_view(store, connection_factory, *, consume, guard=lambda: None):
    with publication_exclusive(store, guard=guard) as verify:
        census = capture(connection_factory, consume=consume, guard=verify)
        verify()
        yield census
        verify()
