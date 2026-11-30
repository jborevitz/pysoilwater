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
    """

    multiplier: float = 1.0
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
        sat = np.clip(np.asarray(profile.theta_sat, float)
                      + d * MINASNY_2018["sat"], 0.0, 1.0)
        fc = np.clip(np.asarray(profile.theta_fc, float)
                     + d * MINASNY_2018["fc"], 0.0, 1.0)
        wp = np.clip(np.asarray(profile.theta_wp, float)
                     + d * MINASNY_2018["wp"], 0.0, 1.0)
        fc = np.minimum(fc, sat)
        wp = np.minimum(wp, fc)
        return Profile(theta_sat=sat, theta_fc=fc, theta_wp=wp,
                       depth_m=profile.depth_m)
