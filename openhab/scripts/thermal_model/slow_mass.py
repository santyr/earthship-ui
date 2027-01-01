"""One additional passive reservoir for offline thermal sensitivity studies.

Keep total heat capacity fixed. The new node trades heat only with the
accessible mass. No new solar input, loss path or measured state is implied.
"""
from dataclasses import dataclass, replace
from datetime import datetime
from math import fsum

from .heat_balance import Balance, State, advance, instant, quantity


@dataclass(frozen=True, slots=True)
class CoupledState(State):
    slow: float
    through: datetime

    def __post_init__(self):
        State.__post_init__(self)
        if quantity(self.slow) < -273.15:
            raise ValueError('nonphysical reservoir')
        instant(self.through)


@dataclass(frozen=True, slots=True)
class CoupledBalance(Balance):
    slow_change: float
    mass_to_slow: float


@dataclass(frozen=True, slots=True)
class Reservoir:
    fraction: float
    relaxation_hours: float

    def __post_init__(self):
        if not 0 < quantity(self.fraction) < 1 or quantity(self.relaxation_hours) <= 0:
            raise ValueError('mass fraction and relaxation time required')

    def advance(self, plant, initial, forcing):
        """Eliminate the slow temperature, then use the ordinary implicit solve.

        With the accessible node held fixed, the slow time constant is Cs/Hs.
        For a step h, Ts' = Ts + h (Tm' - Ts) / (tau + h). Substitution into
        the mass equation adds Cs/(tau+h) to its conductance toward Ts. Undo
        this substitution for the loss ledger since the exchange is internal.
        """
        if isinstance(initial, CoupledState):
            if instant(initial.through) != instant(forcing.start):
                raise ValueError('reservoir requires consecutive forcing')
            slow = initial.slow
        elif type(initial) is State:
            slow = initial.mass
        else:
            raise ValueError('mass initialization required')
        h = forcing.hours
        capacity = plant.cm * self.fraction
        effective = capacity / (self.relaxation_hours + h)
        combined = plant.hmb + effective
        if effective <= 0 or combined <= 0:
            raise ValueError('unsupported reservoir time scale')
        boundary = slow + (forcing.boundary - slow) * (plant.hmb / combined)
        wall_capacity = plant.cm - capacity
        step = advance(replace(plant, cm=wall_capacity, hmb=combined), initial,
                       replace(forcing, boundary=boundary))
        mass = step.state.mass
        slow_end = slow + (mass - slow) * (h / (self.relaxation_hours + h))
        end = CoupledState(step.state.air, mass, slow_end, instant(forcing.end))
        loss = h * plant.hmb * (mass - forcing.boundary)
        exchange = h * effective * (mass - slow)
        stored = capacity * (slow_end - slow)
        # The existing solver has already checked the air and reduced mass
        # equations. Check the physical split and all three nodes separately.
        slow_error = fsum((exchange, -stored))
        wall_error = fsum(((1 - plant.air_share) * step.solar, -step.mass_to_air,
                           -loss, -exchange, -step.mass_change))
        residual = fsum((step.solar, step.internal, -step.outside_loss, -loss,
                         -step.air_change, -step.mass_change, -stored))
        scale = max(1., step.solar + step.internal + abs(step.outside_loss) + abs(loss))
        if max(abs(quantity(r)) for r in (slow_error, wall_error, residual)) > 1e-9 * scale:
            raise ArithmeticError('unclosed reservoir balance')
        return CoupledBalance(end, step.solar, step.internal, step.mass_to_air, step.outside_loss,
                              loss, step.air_change, step.mass_change, residual, stored, exchange)
