"""A single paced read ledger for the evaluator's two wind phases."""
from time import monotonic, sleep
from openhab_runtime_io import ReadBudget

ORDINARY_LIMIT = 32
RECEIVER_PAGES = 6


class MonitorWindBudget(ReadBudget):
    """The receiver can only spend one hour's pages after ordinary work ends.

    Keep the counter, guard, next eligible request and deadline intact. The
    numeric reader never has access to the receiver allowance. The ordinary
    ReadBudget contract for independent readers stays unchanged.
    """
    def __init__(self, *, guard=None, clock=monotonic, sleeper=sleep):
        super().__init__(90, max_requests=ORDINARY_LIMIT, guard=guard, clock=clock, sleeper=sleeper)
        self._start = None

    def require_ordinary(self):
        if self._start is not None or self.max_requests != ORDINARY_LIMIT:
            raise ValueError('ordinary wind read phase has ended')

    def for_receiver(self):
        self.require_ordinary()
        if not 0 <= self.requests <= ORDINARY_LIMIT:
            raise ValueError('invalid ordinary wind read count')
        self._start = self.requests
        self.max_requests = self._start + RECEIVER_PAGES
        return self

    def can_capture(self):
        return (self._start is not None and self.requests == self._start and
                self.max_requests == self._start + RECEIVER_PAGES)
