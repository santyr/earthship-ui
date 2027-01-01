"""Condition-rich weather from the numerical cycle's exact original selection.

The short profile cannot reselect from an archive. Only the extended profile
queries the existing archive, at the numerical acquisition cutoff rather than
the later publication clock. No provider request, fitting or publication lives
here; callers retain these original inputs with their common cycle evidence.
"""
from datetime import timedelta

from .config import Site
from .contracts import canonical, instant
from .evidence import utc
from .features import prospective_snapshot
from .native_forecast import validated_native_source
from .provider import _load_profile, combine_publication_forecasts


def _covered(source, decision, end, variables):
    """Require every condition on the original publication grid."""
    step = timedelta(hours=1)
    first = decision.replace(minute=0, second=0, microsecond=0) + step
    last = end.replace(minute=0, second=0, microsecond=0)
    if last < end:
        last += step
    available = {(p['variable'], instant(p['valid_at'])) for p in source['points']
                 if p['variable'] in variables and p['statistic'] == 'mean' and p['value'] is not None}
    at = first
    while at <= last:
        if any((variable, at) not in available for variable in variables):
            return None
        at += step
    return source


class _FrozenArchive:
    """Retained PV replay supplies an independent original at its own cutoff."""
    def __init__(self, snapshot, known_at):
        self.snapshot = snapshot
        self.known_at = known_at

    def eligible_snapshot(self, decision_at, target_end, *, required_variables):
        source = prospective_snapshot(self.snapshot, issued_at=self.known_at)
        return _covered(source, decision_at, target_end, required_variables)


def load_selected_publication_forecast(archive,*,native_forecast,astro_source=None):
    """Prepare full existing UI data while retaining the numerical near parent.

    Malformed numerical custody is a caller error, never an excuse to select a
    different short profile. An unavailable long outlook remains independent of
    a valid near profile. The returned provider has the original origin clock;
    its source clocks and optional native Astro availability are never renewed.
    """
    source = validated_native_source(native_forecast)
    origin=instant(native_forecast['origin']);known=instant(native_forecast['available_by'])
    site=Site(**native_forecast['site'])
    # An Astro observation arriving after acquisition must not enter the cycle,
    # even if it predates the later issue/publication clock.
    if astro_source is not None:
        try:
            if utc(astro_source['available_at'])>known:astro_source=None
        except (ValueError,KeyError,TypeError,AttributeError):astro_source=None

    def resolve_near(decision, last, variables):
        return _covered(source, decision, last, variables)

    def resolve_extended(decision, last, variables):
        candidate = archive.eligible_snapshot(known, last, required_variables=variables)
        if candidate is None:
            return None
        # A claimed digest alone cannot attest to normalized rows supplied
        # by an archive. Reuse only an exact copy of this reconstructed
        # parent. Any other source must pass original validation on its own.
        if candidate == source and canonical(candidate) == canonical(source):
            return resolve_near(decision, last, variables)
        other = prospective_snapshot(candidate, issued_at=known)
        return _covered(other, decision, last, variables)

    args = dict(decision_at=origin, site=site, astro_source=astro_source)
    near = _load_profile(resolve_near, required_horizon=timedelta(hours=24), **args)
    extended = _load_profile(resolve_extended, required_horizon=timedelta(hours=336), **args)
    return combine_publication_forecasts(extended=extended, near=near)
