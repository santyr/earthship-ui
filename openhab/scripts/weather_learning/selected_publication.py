"""Condition-rich weather from the numerical cycle's exact original selection.

The short profile cannot reselect from an archive. Only the extended profile
queries the existing archive, at the numerical acquisition cutoff rather than
the later publication clock. No provider request, fitting or publication lives
here; callers retain these original inputs with their common cycle evidence.
"""
from datetime import timedelta

from .archive import has_hourly_mean_coverage
from .config import Site
from .contracts import identity,instant
from .evidence import utc
from .features import prospective_snapshot
from .native_forecast import _decode,_snapshot,validate_native_forecast
from .provider import load_production_forecast,combine_publication_forecasts


class _FrozenArchive:
    def __init__(self,snapshot,known_at):
        self.snapshot=snapshot
        self.known_at=known_at

    def eligible_snapshot(self,decision_at,target_end,*,required_variables,coverage_from=None):
        # Independent original rederivation, not trust in the native packet's
        # asserted hash. Missing condition fields withhold this profile rather
        # than silently replacing its source with an independently newer run.
        source=prospective_snapshot(self.snapshot,issued_at=self.known_at)
        if not has_hourly_mean_coverage(source['points'], required_variables,
                decision_at=decision_at if coverage_from is None else coverage_from, target_end=target_end):
            return None
        return source


class _AsKnownArchive:
    def __init__(self,archive,known_at):
        self.archive=archive
        self.known_at=known_at

    def eligible_snapshot(self,decision_at,target_end,*,required_variables):
        source=self.archive.eligible_snapshot(self.known_at, target_end,
            required_variables=required_variables, coverage_from=decision_at)
        if source is not None:
            # A custom archive implementation must obey the same custody clock.
            source=_FrozenArchive(source,self.known_at).eligible_snapshot(decision_at,target_end,required_variables=required_variables)
        return source


def load_selected_publication_forecast(archive,*,native_forecast,astro_source=None):
    """Prepare full existing UI data while retaining the numerical near parent.

    Malformed numerical custody is a caller error, never an excuse to select a
    different short profile. An unavailable long outlook remains independent of
    a valid near profile. The returned provider has the original origin clock;
    its source clocks and optional native Astro availability are never renewed.
    """
    validate_native_forecast(native_forecast)
    source=_snapshot(_decode(native_forecast['source_original']))
    if identity(source)!=native_forecast['snapshot_sha256']:
        raise ValueError('selected numerical weather parent differs')
    origin=instant(native_forecast['origin']);known=instant(native_forecast['available_by'])
    site=Site(**native_forecast['site'])
    # An Astro observation arriving after acquisition must not enter the cycle,
    # even if it predates the later issue/publication clock.
    if astro_source is not None:
        try:
            if utc(astro_source['available_at'])>known:astro_source=None
        except (ValueError,KeyError,TypeError,AttributeError):astro_source=None
    args=dict(decision_at=origin,site=site,astro_source=astro_source)
    near=load_production_forecast(_FrozenArchive(source,known),required_horizon=timedelta(hours=24),**args)
    extended=load_production_forecast(_AsKnownArchive(archive,known),required_horizon=timedelta(hours=336),**args)
    return combine_publication_forecasts(extended=extended,near=near)
