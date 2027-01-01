"""Read-only per-window sensitivity experiment. No bridge, owner or motor transport.

The caller must supply an evaluation by the existing JS policy owner. Hypothetical
admissions affect only the search space. A comparison is never an executable action.
"""
from dataclasses import asdict, dataclass
from datetime import timedelta
from math import fsum

from .advice.policy import validate_policy
from .advice.shade_state import validate_event, target_observed
from .codec import identity
from .glazing import ZONES, Glass
from .solar_planes import number
from .shade_coverage import coverage
from .state_fields import clock, DIGEST

SCOPE = 'earthship-shade-study/v1'


@dataclass(frozen=True, slots=True)
class Optics:
    """Fractions refer to heat that clear glass would otherwise admit.

    Reflectance leaves this simplified system. The inward share of absorbed
    heat depends on the mounting and backing. No light is created by a shade.
    """
    transmitted: float
    reflected: float
    inward: float

    def __post_init__(self):
        for v in (self.transmitted, self.reflected, self.inward):
            number(v, 0, 1)
        if self.transmitted+self.reflected > 1.:
            raise ValueError('invalid optical balance')

    @property
    def retained(self):
        return self.transmitted + (1.-self.transmitted-self.reflected)*self.inward


@dataclass(frozen=True, slots=True)
class Fabric:
    mounting: str
    beam: Optics
    diffuse: Optics
    loss_reduction_w_m2k: float
    travel: tuple

    def __post_init__(self):
        if (self.mounting not in ('interior','exterior') or not isinstance(self.beam,Optics) or
                not isinstance(self.diffuse,Optics)):
            raise ValueError('mounting and direct and diffuse assumptions required')
        number(self.loss_reduction_w_m2k, 0, 10)
        if type(self.travel) is not tuple or not 2 <= len(self.travel) <= 12:
            raise ValueError('bounded travel to exposed area table required')
        last = -1
        area = 0.
        for t, a in self.travel:
            if number(t,0,100) <= last or number(a,0,1) < area:
                raise ValueError('ordered top-down travel required')
            last,area = t,a
        if self.travel[0] != (0,0) or self.travel[-1] != (100,1):
            raise ValueError('known exposure endpoints required')

    def fraction(self, pct_open):
        x = number(pct_open,0,100)
        for (t,a),(u,b) in zip(self.travel,self.travel[1:]):
            if x <= u:
                return a+(x-t)*(b-a)/(u-t)
        raise ValueError('outside travel range')


@dataclass(frozen=True, slots=True)
class Exposure:
    clear_m2: float
    direct_m2: float
    diffuse_m2: float
    reduced_kw_k: float


def exposure(glass, fabric, positions):
    """Heat-equivalent areas. Diffuse properties also apply to ground light."""
    if set(positions) != {a.shade_id for a in glass.apertures}:
        raise ValueError('one known or hypothetical position per window required')
    opened = fsum(a.area_m2*fabric.fraction(positions[a.shade_id]) for a in glass.apertures)
    covered = max(0.,glass.area_m2-opened)
    return Exposure(opened,opened+fabric.beam.retained*covered,opened+fabric.diffuse.retained*covered,
                    covered*fabric.loss_reduction_w_m2k/1000.)


@dataclass(frozen=True, slots=True)
class Limits:
    settings: tuple
    dwell_minutes: int
    settle_minutes: int
    max_travel: float
    minimum_change: float

    def __post_init__(self):
        if (type(self.settings) is not tuple or not 2 <= len(self.settings) <= 5 or
                tuple(sorted(set(self.settings))) != self.settings or
                self.settings[0] != 0 or self.settings[-1] != 100):
            raise ValueError('explicit supported targets including both endpoints required')
        for p in self.settings:
            number(p,0,100)
        for v in self.dwell_minutes, self.settle_minutes:
            if type(v) is not int or not 0 <= v <= 1440:
                raise ValueError('explicit dwell and settle time required')
        number(self.max_travel,0,400)
        number(self.minimum_change,.01,100)


def binding(glass, evidence, limits):
    """Bind the full forecast, owner generation, member epochs and evidence."""
    return identity(dict(schema=SCOPE, glass=glass.configuration_id, snapshot=evidence, limits=asdict(limits)))


def _eligible(zone, entry, owner):
    # Consume the owner verdict. Inconsistent private snapshots always fail closed.
    if (owner['connected'] is not True or entry['authoritative'] is not True or
            entry['saved'] != 'ON' or entry['status'] != 'eligible' or entry['eligible'] is not True or
            owner['commissioned'] is not True or owner['globalReleased'] is not True):
        return False
    override = owner['override']
    return (zone not in ('bathroom','bedroom') or
            override['authoritative'] is True and override['state'] == 'OFF')


def prepare(glass, evidence, limits, *, now):
    """Expand the real catalog before rollout. Keep excluded members in hold."""
    if not isinstance(glass,Glass) or not isinstance(limits,Limits):
        raise ValueError('glass and limits required')
    e = evidence
    if e['scope'] != 'local_simulation' or not DIGEST.fullmatch(e['issue_id']):
        raise ValueError('one bound local simulation only')
    policy = validate_policy(e['policy'])
    owner = e['owner']
    ids = [x.shade_id for x in glass.apertures]
    if (owner['schemaVersion'] != 1 or not isinstance(owner['sessionId'],str) or not owner['sessionId']
            or type(owner['generation']) is not int or owner['generation'] < 0
            or set(owner['zones']) != set(ZONES) or set(e['members']) != set(ids)):
        raise ValueError('exact owner membership, session and generation required')
    for zone in ZONES:
        if owner['zones'][zone]['members'] != [i for i,a in enumerate(glass.apertures,1) if a.zone==zone]:
            raise ValueError('catalog and policy membership differ')
    at = clock(now)
    start, known = map(clock,(e['origin'],e['known_at']))
    seconds = lambda n: timedelta(seconds=n)
    expiry = min(clock(policy['valid_until']),clock(e['valid_until']),known+seconds(policy['validity_seconds']))
    if not start <= known <= at < expiry:
        raise ValueError('expired or unavailable comparison')
    scope = policy['shades']
    held, excluded, events, provenance = {}, {}, [], {}
    layout = coverage(glass,e)
    zones = {a.shade_id:a.zone for a in glass.apertures}
    targets = {}
    for a in glass.apertures:
        k = a.shade_id
        m = e['members'][k]
        source = layout.by_window[k]
        observed = e['members'][source]['observed']
        if observed is None:
            return None
        event = validate_event(observed)
        if (event['shade_id'] != source or event['zone'] != zones[source] or event['epoch'] != m['epoch']
                or event['mapping_sha256'] != m['mapping_id'] or clock(event['available_at']) > known):
            return None
        if source==k:
            events.append(event)
            targets[k] = event['position_open_pct']
        held[k] = event['position_open_pct']
        if held[k] is None:
            return None
        expiry = min(expiry,clock(event['valid_until']))
        provenance[k] = dict(event_id=event['event_sha256'], mapping=event['mapping_sha256'],
                             measured_open_pct=held[k], observed_at=event['observed_at'],
                             available_at=event['available_at'], actor=event['origin'],
                             confidence=event['feedback_basis'], movement=event['movement'])
        if source!=k:
            provenance[k].update(measured_open_pct=None, assumed_open_pct=held[k], source_slot=source,
                                 confidence='assumed_common_travel')
        if not scope or k not in scope['shade_ids'] or not _eligible(a.zone,owner['zones'][a.zone],owner):
            excluded[k] = 'policy'
        elif m['healthy'] is not True or m['feedback_reconciled'] is not True:
            excluded[k] = 'health'
        elif scope['privacy_required'] and m['privacy_clear'] is not True:
            excluded[k] = 'privacy'
        elif (m['manual_clear'] is not True or event['origin']=='manual' or
              m['last_movement'] is None or clock(m['last_movement']) > clock(event['observed_at'])):
            excluded[k] = 'manual_or_unknown_movement'
        elif at-clock(m['last_movement']) < max(timedelta(minutes=max(limits.dwell_minutes,limits.settle_minutes)),
                                               seconds(policy['manual_hold_seconds'])):
            excluded[k] = 'settling_or_dwell'
    if not target_observed(events,targets,now=at):
        return None
    layout.exclude_linked(excluded)
    return dict(layout=layout,held=held,excluded=excluded,provenance=provenance,expires=expiry,policy=policy,
                review=min(expiry,known+seconds(policy['review_seconds'])),binding=binding(glass,e,limits))


def check_preview(report, glass, evidence, limits, *, now):
    """Revalidate a *display* only. Any change discards the entire search."""
    try:
        if (report['schema'] != SCOPE or report['automatic_actuation'] is not False or
                report['review_id'] != identity({k:v for k,v in report.items() if k!='review_id'}) or
                not clock(report['as_of']) <= clock(now) < clock(report['review_at'])):
            return False
        frame = prepare(glass,evidence,limits,now=now)
        return bool(frame and report['binding']==frame['binding'])
    except (ValueError,TypeError,KeyError):
        return False
