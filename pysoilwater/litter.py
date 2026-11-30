"""The litter layer: a store, a shield, and a valve.

Litter does three things to water and they do not all point the same way.

It **stores** water. A forest floor intercepts rain before it reaches mineral
soil and returns most of that store to the atmosphere, so a litter layer
subtracts from infiltration at the scale of a small event while adding nothing
to soil water. For the frequent small rain days that make up most of the
record this is not a rounding error: it can be the whole event.

It **shields** the surface. Raindrop impact disperses aggregates and forms a
seal within minutes on bare ground, and crust formation, runoff and interrill
erosion depend jointly on soil properties and antecedent moisture
(Le Bissonnais et al. 1995, doi:10.1016/0341-8162(94)00040-L). Litter absorbs
that impact. The bare cut surface that rilled in minutes and the grassed
ground beside it that absorbed the same rain differ in this term more than in
any soil property.

It **gates** infiltration through its own wetness. Dry litter is water
repellent, and the repellency is a property of the litter rather than of the
mineral soil beneath it -- soil under eucalypt litter can be bone dry after a
storm that wetted open ground a metre away. The repellency state therefore
belongs to this layer and is driven by *litter* water content, not by soil
water content.

The shield and the valve work against each other, which is the point of
keeping them as separate terms. Adding litter protects the surface from
sealing and simultaneously introduces a layer that can refuse water when dry.
Whether more litter helps or hurts in a given storm depends on how dry it was
beforehand, which is exactly the question the model should be able to answer
rather than assume.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .repellency import RepellencyModel

__all__ = ["LitterLayer"]


@dataclass
class LitterLayer:
    """A forest-floor or ground-cover layer with its own water balance.

    Parameters
    ----------
    mass_t_ha:
        Dry mass of litter and standing ground cover, tonnes per hectare.
    capacity_mm_per_t_ha:
        Water the layer holds at saturation, per tonne per hectare of dry
        mass. Reported forest-floor storage capacities mostly fall between
        1 and 5 mm in total, so with litter loads of a few tonnes per hectare
        a coefficient near 0.4 is the right order. It is *not* calibrated
        here and is the second parameter after ``severity`` that field
        measurement should fix.
    cover_fraction:
        Fraction of ground the layer actually covers, 0 to 1. Litter is
        patchy and the patchiness matters: terms are weighted by this, so a
        half-covered surface gets half the shield and half the valve.
    shield:
        Fraction by which full litter cover suppresses surface sealing.
        Enters as a multiplier that *raises* effective infiltration on soils
        prone to crusting.
    repellency:
        The state model gating infiltration through the layer. Its water
        contents are interpreted as *relative litter wetness* (0 to 1), not
        as soil volumetric contents, so the default bounds are set
        accordingly.
    water_mm:
        Current water held in the layer; the layer's state variable.
    """

    mass_t_ha: float | np.ndarray = 5.0
    capacity_mm_per_t_ha: float = 0.4
    cover_fraction: float | np.ndarray = 1.0
    shield: float = 0.6
    repellency: RepellencyModel | None = None
    water_mm: float | np.ndarray = 0.0

    def __post_init__(self) -> None:
        if np.any(np.asarray(self.mass_t_ha, dtype=float) < 0):
            raise ValueError("negative mass_t_ha")
        cf = np.asarray(self.cover_fraction, dtype=float)
        if np.any((cf < 0) | (cf > 1)):
            raise ValueError("cover_fraction must lie in [0, 1]")
        if not 0.0 <= float(self.shield) <= 1.0:
            raise ValueError("shield must lie in [0, 1]")
        if self.repellency is None:
            # Bounds on relative litter wetness rather than volumetric water:
            # litter below a fifth of capacity is repellent, above half of it
            # wettable. Both are modelling choices awaiting measurement.
            self.repellency = RepellencyModel(theta_lower=0.2, theta_upper=0.5,
                                              severity=0.55)

    @property
    def capacity_mm(self):
        """Water the layer holds when saturated (mm)."""
        return (np.asarray(self.mass_t_ha, dtype=float)
                * float(self.capacity_mm_per_t_ha))

    @property
    def wetness(self):
        """Relative wetness, 0 to 1, the variable repellency responds to."""
        cap = self.capacity_mm
        return np.where(cap > 0,
                        np.clip(np.asarray(self.water_mm, float)
                                / np.where(cap > 0, cap, 1.0), 0.0, 1.0),
                        1.0)

    def infiltration_factor(self, sealing_susceptibility=1.0):
        """Net multiplier on the mineral soil's infiltration capacity.

        Combines the two opposing terms, each weighted by cover fraction:
        the shield, which raises infiltration on sealing-prone soil, and the
        repellency valve, which lowers it when the layer is dry.

        Parameters
        ----------
        sealing_susceptibility:
            0 for soil that does not crust, 1 for a dispersive bare surface.
            The shield can only give back what sealing would have taken.

        Returns
        -------
        Multiplier to apply to infiltration capacity. Greater than 1 where
        litter is protecting a crust-prone surface and wet enough to conduct;
        less than 1 where the layer is dry and repellent.
        """
        c = np.clip(np.asarray(self.cover_fraction, dtype=float), 0.0, 1.0)
        s = np.clip(np.asarray(sealing_susceptibility, dtype=float), 0.0, 1.0)
        shield_gain = 1.0 + c * float(self.shield) * s
        valve = self.repellency.factor(self.wetness)
        return shield_gain * (1.0 - c + c * valve)

    def step(self, rainfall_mm, evaporation_mm=0.0, sealing_susceptibility=1.0):
        """Advance the layer one timestep.

        Fills the store first, passes the excess on as throughfall, then dries
        the store by the supplied evaporation. The repellency state is
        advanced on the wetness *before* this step's rain, because a storm
        meets the layer in the condition the previous days left it in.

        Parameters
        ----------
        rainfall_mm:
            Rain reaching the layer this step (already below any canopy).
        evaporation_mm:
            Evaporative demand on the layer this step.
        sealing_susceptibility:
            Passed to :meth:`infiltration_factor`.

        Returns
        -------
        ``(throughfall_mm, infiltration_factor)`` -- water delivered to the
        mineral surface, and the multiplier its infiltration capacity takes.
        """
        factor = self.infiltration_factor(sealing_susceptibility)
        self.repellency.step(self.wetness)

        cap = self.capacity_mm
        c = np.clip(np.asarray(self.cover_fraction, dtype=float), 0.0, 1.0)
        rain = np.asarray(rainfall_mm, dtype=float)

        # Only the covered fraction can intercept.
        to_store = np.minimum(rain * c, np.maximum(cap - np.asarray(
            self.water_mm, dtype=float), 0.0))
        self.water_mm = np.asarray(self.water_mm, dtype=float) + to_store
        throughfall = rain - to_store

        dry = np.minimum(np.asarray(evaporation_mm, dtype=float),
                         np.asarray(self.water_mm, dtype=float))
        self.water_mm = np.asarray(self.water_mm, dtype=float) - dry
        return throughfall, factor

    def reset(self, water_mm=0.0) -> None:
        """Reset the store and the repellency state."""
        self.water_mm = water_mm
        self.repellency.reset()
