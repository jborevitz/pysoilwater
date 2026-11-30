"""Organic carbon adjustment to soil water retention.

Organic carbon shifts all three retention points, and it shifts them by
different amounts, so it changes the *shape* of the profile and not just its
capacity. The meta-analytic slopes used here come from Minasny & McBratney
(2018, doi:10.1111/ejss.12475), who pooled 60 studies and global databases of
more than 50 000 measurements. Per 1% increase in soil organic carbon by mass
(10 g C per kg of mineral soil), water content rises by, in mm of water per
100 mm of soil:

===================  ======
saturation            2.95
field capacity        1.61
wilting point         0.17
available water       1.16
===================  ======

Those authors read their own result as deflationary: 1.16 mm per 100 mm is
small against realistic carbon accrual, so carbon sequestration is a weak
lever on *plant available* water. For a profile being asked to absorb a storm
the arithmetic is more favourable, because event storage is air space measured
down from saturation rather than the plant band. Saturation rises nearly twice
as fast as field capacity, so the drainable band gains about 1.34 mm per
100 mm and total room above the wilting point gains 2.78 mm per 100 mm -- more
than twice the headline figure. The four coefficients were fitted as separate
regressions, so differencing them approximates a drainable-band slope rather
than reproducing a fitted one; ``1.61 - 0.17 = 1.44`` does not equal the
fitted available-water slope of 1.16.

**The saturation slope is off by default, and the reason is double counting.**
Carbon does physically raise total porosity, mostly by lowering bulk density,
and that is a large part of what the 2.95 mm coefficient measures across a
cross-section of soils. But where saturation is derived from a *measured*
bulk density -- as it is from SLGA's ``BDW`` layer, and as
:func:`pysoilwater.retention.from_slga` does -- the carbon effect on porosity
is already inside the measurement. Adding the slope on top counts it twice.
Set ``adjust_saturation=True`` only when saturation came from somewhere that
does not already know the carbon content.

With the saturation slope off, what carbon moves is the sponge: field
capacity up 1.61 mm per 100 mm per 1% carbon, wilting point up only 0.17, so
the plant available band gains about 1.44 mm per 100 mm and the drainable
band loses the same amount to it. That is the right behaviour for a soil
whose total pore space is fixed by its measured density: carbon does not add
room, it moves room from the draining band into the holding band. For the
frequent small rain days that carry most of a temperate record, that shift is
worth more than extra air space would be, because those events never come
close to filling the profile anyway.

The slope is contested, and the contest is represented here by the
``multiplier``. Bagnall et al. (2022, doi:10.1002/saj2.20395) measured intact
cores across 124 long-term sites where carbon differed because management
differed, and obtained 3.0 mm per 100 mm per 1% carbon in non-calcareous soils
-- about 2.6 times the meta-analytic slope -- falling to 1.2 in calcareous
soils. The difference is most plausibly pore structure built by management,
which database regressions across disturbed samples cannot see. Default to
1.0; raise toward 2.6 only for soils under a sustained management change.

The response is also not linear. Li et al. (2024, doi:10.1111/sum.13144) found
no significant gain in available water below 10 g C per kg, the largest
increments between 14 and 18, and diminishing returns above 18. The optional
``threshold_g_kg`` suppresses the effect below a floor.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .retention import Profile

__all__ = ["CarbonEffect", "MINASNY_2018", "BAGNALL_2022_MULTIPLIER"]

#: Minasny & McBratney (2018) slopes, as change in volumetric water content
#: (m3 m-3) per 1% increase in soil organic carbon by mass.
MINASNY_2018 = {"sat": 0.0295, "fc": 0.0161, "wp": 0.0017, "awc": 0.0116}

#: Bagnall et al. (2022) non-calcareous available-water slope expressed as a
#: multiple of the Minasny & McBratney slope: 3.0 / 1.16.
BAGNALL_2022_MULTIPLIER = 3.0 / 1.16


@dataclass(frozen=True)
class CarbonEffect:
    """Adjustable organic-carbon effect on the three retention points.

    Parameters
    ----------
    multiplier:
        Scales all three slopes together. 1.0 is the Minasny & McBratney
        meta-analytic slope; ``BAGNALL_2022_MULTIPLIER`` (~2.59) is the
        intact-core slope from long-term management contrasts. Values outside
        0 to 3 are outside anything the literature supports.
    threshold_g_kg:
        Carbon content below which no retention gain is credited, after Li et
        al. (2024). Set to 0.0 to disable.
    texture_scaling:
        If true, scale the effect by clay content. Minasny & McBratney report
        the effect as largest in sands, intermediate in loams and least in
        clays, but publish no per-texture slopes in a form reusable here, so
        the ramp from ``sand_factor`` to ``clay_factor`` is a modelling choice
        that reproduces the reported *ordering*, not a fitted relationship.
    sand_factor, clay_factor:
        Endpoints of that ramp, applied at zero and unit clay fraction. The
        defaults are symmetric about 1.0 so a loam is unscaled.
    adjust_saturation:
        Whether to shift water content at saturation as well. Off by default
        because saturation is normally derived from a measured bulk density
        that already carries the carbon signal; turning it on in that case
        double counts.
    """

    multiplier: float = 1.0
    adjust_saturation: bool = False
    threshold_g_kg: float = 10.0
    texture_scaling: bool = True
    sand_factor: float = 1.3
    clay_factor: float = 0.7

    def scale(self, soc_g_kg, soc_reference_g_kg=0.0, clay=None):
        """Effective carbon increment, in percent by mass, after thresholds.

        Returns the increment that will be multiplied by the retention
        slopes: the carbon above the reference, zeroed where total carbon is
        below ``threshold_g_kg``, scaled by ``multiplier`` and by texture.
        """
        soc = np.asarray(soc_g_kg, dtype=float)
        ref = np.asarray(soc_reference_g_kg, dtype=float)
        delta_pct = (soc - ref) / 10.0  # g/kg -> percent by mass
        if self.threshold_g_kg > 0:
            delta_pct = np.where(soc < self.threshold_g_kg, 0.0, delta_pct)
        f = float(self.multiplier)
        out = delta_pct * f
        if self.texture_scaling:
            if clay is None:
                raise ValueError("texture_scaling needs a clay fraction")
            c = np.clip(np.asarray(clay, dtype=float), 0.0, 1.0)
            out = out * (self.sand_factor + c * (self.clay_factor - self.sand_factor))
        return out

    def apply(self, profile: Profile, soc_g_kg, soc_reference_g_kg=0.0,
              clay=None) -> Profile:
        """Return a new ``Profile`` with the three retention points shifted.

        Shifts are clipped so saturation cannot exceed 1.0 and the band
        ordering ``sat >= fc >= wp`` is preserved.
        """
        d = self.scale(soc_g_kg, soc_reference_g_kg, clay)
        sat_slope = MINASNY_2018["sat"] if self.adjust_saturation else 0.0
        sat = np.clip(np.asarray(profile.theta_sat, float)
                      + d * sat_slope, 0.0, 1.0)
        fc = np.clip(np.asarray(profile.theta_fc, float)
                     + d * MINASNY_2018["fc"], 0.0, 1.0)
        wp = np.clip(np.asarray(profile.theta_wp, float)
                     + d * MINASNY_2018["wp"], 0.0, 1.0)
        fc = np.minimum(fc, sat)
        wp = np.minimum(wp, fc)
        return Profile(theta_sat=sat, theta_fc=fc, theta_wp=wp,
                       depth_m=profile.depth_m)

    def store_gain_mm(self, profile: Profile, soc_g_kg,
                      soc_reference_g_kg=0.0, clay=None):
        """Gain in the plant available store (mm) from the carbon increment.

        The quantity that matters for frequent small rain. Over the Avonside
        record 54% of wet days deliver under 2 mm and 88% under 10 mm, the
        latter carrying 46% of annual rainfall, so a sponge increment of a
        millimetre or two is a large fraction of a typical event even though
        it is negligible against a design storm.
        """
        after = self.apply(profile, soc_g_kg, soc_reference_g_kg, clay)
        return after.plant_store_mm() - profile.plant_store_mm()
