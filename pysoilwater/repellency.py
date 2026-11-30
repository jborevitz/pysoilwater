"""Water repellency as a moisture-dependent state, not a soil constant.

Repellency is caused by waxy organic compounds from the breakdown of
plant-origin organic matter, and is worst on sandy surfaces because a low
particle surface-area-to-volume ratio lets a small quantity of wax coat a
large fraction of the available surface (Roper et al. 2015,
doi:10.1071/SR14330). It is therefore *caused by* organic carbon, and runs
opposite to the retention gain in :mod:`pysoilwater.carbon`: a management
change that builds surface carbon can raise storage slightly while cutting
effective infiltration rate substantially. Severity in southern Australian
cropping intensified under no-till for exactly this reason.

It is not simply a function of how much carbon is present. Across 31 paired
sites, repellency incidence and severity rose in the 5 to 8 years after
eucalypt reforestation with no difference in carbon content or composition
between the paired soils, implicating small quantities of tree-derived
hydrophobic compounds (Walden et al. 2015, doi:10.1071/SR13339). The
``vegetation_severity`` term carries that: it is a property of the litter
source, not of carbon stock.

The dynamic structure comes from Dekker et al. (2001,
doi:10.2136/sssaj2001.1667). Sampling a grass-covered dune sand at six depths
on ten occasions, they found at each depth an upper water content above which
soil is wettable and a lower content below which it is repellent, with a
*transition zone* between them in which both states occur. The zone was 18 to
23% by volume at 0 to 2.5 cm depth but only 2 to 5% at 16.5 to 19 cm, so the
bounds fall and narrow sharply with depth. Samples dried at 105 degrees C were
significantly more repellent than field-moist samples, and field-moist
repellency sometimes exceeded the potential repellency of samples dried at 25
and 65 degrees C, so laboratory potential repellency is not a safe substitute
for the field state.

This module implements the transition zone as a Schmitt trigger: outside the
zone the state is determined by water content alone, inside it the previous
state persists. That gives hysteresis, which is what makes a profile dried out
over summer shed the first storm that would have infiltrated in winter at the
same water content.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

__all__ = ["RepellencyModel", "DEKKER_2001_DUNE_SAND"]

#: Transition-zone bounds measured in a dune sand, as
#: ``depth_m -> (theta_lower, theta_upper)``. Below the lower bound the soil
#: is repellent; above the upper bound it is wettable.
DEKKER_2001_DUNE_SAND = {0.0125: (0.18, 0.23), 0.1775: (0.02, 0.05)}


def bounds_with_depth(depth_m, surface=(0.18, 0.23), deep=(0.02, 0.05),
                      depth_scale=0.1775):
    """Interpolate transition-zone bounds between a surface and a deep value.

    Decays exponentially with depth between the two measured horizons of
    Dekker et al. (2001). The shape of the decay is a modelling choice; only
    the two endpoints are measured.

    Returns
    -------
    ``(theta_lower, theta_upper)``
    """
    z = np.asarray(depth_m, dtype=float)
    w = np.exp(-z / float(depth_scale))
    lo = deep[0] + (surface[0] - deep[0]) * w
    hi = deep[1] + (surface[1] - deep[1]) * w
    return lo, hi


@dataclass
class RepellencyModel:
    """Schmitt-trigger repellency with optional hysteresis.

    Parameters
    ----------
    theta_lower, theta_upper:
        Transition-zone bounds (m3 m-3). At or below ``theta_lower`` the soil
        is repellent; at or above ``theta_upper`` it is wettable; between
        them the state persists if ``hysteresis`` is set, and is interpolated
        linearly otherwise.
    severity:
        Fraction by which infiltration capacity is reduced when fully
        repellent. 0 is no effect, 1 blocks infiltration entirely. This is the
        parameter that most needs field measurement; water drop penetration
        time on field-moist samples is the standard test.
    hysteresis:
        Whether state persists inside the transition zone.
    """

    theta_lower: float | np.ndarray = 0.18
    theta_upper: float | np.ndarray = 0.23
    severity: float | np.ndarray = 0.55
    hysteresis: bool = True
    _repellent: np.ndarray | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        lo = np.asarray(self.theta_lower, dtype=float)
        hi = np.asarray(self.theta_upper, dtype=float)
        if np.any(hi < lo):
            raise ValueError("theta_upper below theta_lower")
        if np.any((np.asarray(self.severity, float) < 0)
                  | (np.asarray(self.severity, float) > 1)):
            raise ValueError("severity must lie in [0, 1]")

    @classmethod
    def from_vegetation(cls, sand_fraction, tree_fraction,
                        vegetation_severity=0.8, grass_severity=0.15,
                        **kwargs) -> "RepellencyModel":
        """Severity from surface texture and litter source.

        Scales linearly between a grass value and a tree-litter value by tree
        cover, then by sand fraction, since repellency is markedly more
        prevalent on sandy surface textures (Roper et al. 2015). The
        functional form is a modelling choice; the direction of both terms is
        supported, the magnitudes are not calibrated.
        """
        s = np.clip(np.asarray(sand_fraction, dtype=float), 0.0, 1.0)
        t = np.clip(np.asarray(tree_fraction, dtype=float), 0.0, 1.0)
        sev = (grass_severity + t * (vegetation_severity - grass_severity)) * s
        return cls(severity=np.clip(sev, 0.0, 1.0), **kwargs)

    def is_repellent(self, theta):
        """Boolean state at water content ``theta``, honouring hysteresis."""
        th = np.asarray(theta, dtype=float)
        lo = np.asarray(self.theta_lower, dtype=float)
        hi = np.asarray(self.theta_upper, dtype=float)
        rep = np.where(th <= lo, True, np.where(th >= hi, False, None))
        if self._repellent is None:
            prev = np.zeros(np.broadcast(th, lo).shape, dtype=bool)
        else:
            prev = np.broadcast_to(self._repellent, np.broadcast(th, lo).shape)
        inside = (th > lo) & (th < hi)
        if self.hysteresis:
            return np.where(inside, prev, rep.astype(bool))
        return np.where(inside, th < 0.5 * (lo + hi), rep.astype(bool))

    def factor(self, theta):
        """Multiplier on infiltration capacity at water content ``theta``.

        A soil in the wettable state conducts at full capacity. A soil in the
        repellent state conducts at ``1 - severity`` at the lower bound and
        recovers linearly to full capacity at the upper bound, so a repellent
        profile being rewetted regains conductivity gradually as it crosses
        the transition zone rather than switching at a point.

        With hysteresis on, the two branches give different answers at the
        same water content inside the zone, which is the mechanism by which a
        profile dried out over summer sheds a burst that the same soil would
        have absorbed in winter.
        """
        th = np.asarray(theta, dtype=float)
        lo = np.asarray(self.theta_lower, dtype=float)
        hi = np.asarray(self.theta_upper, dtype=float)
        sev = np.asarray(self.severity, dtype=float)
        span = np.where(hi > lo, hi - lo, 1.0)
        ramp = np.clip((th - lo) / span, 0.0, 1.0)
        repellent_branch = 1.0 - sev * (1.0 - ramp)
        return np.where(self.is_repellent(th), repellent_branch, 1.0)

    def step(self, theta):
        """Advance the state to ``theta`` and return the infiltration factor.

        Call once per timestep in a running model so hysteresis accumulates.
        """
        rep = self.is_repellent(theta)
        f = self.factor(theta)
        self._repellent = np.asarray(rep, dtype=bool)
        return f

    def reset(self, repellent=False) -> None:
        """Clear the hysteresis state."""
        self._repellent = None if repellent is False else np.asarray(repellent, bool)
