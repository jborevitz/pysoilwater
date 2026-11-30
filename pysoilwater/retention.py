"""Three-band soil water retention.

A soil profile holds water in three bands that behave differently and must not
be collapsed into one number:

``saturation -> field capacity``
    The *drainable* band. Air space under field conditions. Water entering it
    is transient: it drains downward within hours to days and leaves the root
    zone as percolation and, eventually, baseflow.

``field capacity -> wilting point``
    The *plant available* band, conventionally AWC. Water here stays until
    plants use it, and leaves as transpiration rather than as streamflow.

``below wilting point``
    Held against roots. Never available, and never room for a storm.

The distinction matters because the two questions "how much room does this
profile have for a burst of rain?" and "how much water can it supply to trees?"
have different answers, usually differing by a factor of two or more. Room for
an event is *air space*, measured down from saturation. Using AWC as event
storage understates the room available by the whole drainable band.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

__all__ = ["Profile", "from_slga", "saxton_rawls"]


@dataclass(frozen=True)
class Profile:
    """Volumetric water contents and a thickness.

    Fields may be scalars or equal-shaped arrays, so a whole raster mosaic can
    be carried in one ``Profile``.

    Parameters
    ----------
    theta_sat, theta_fc, theta_wp:
        Volumetric water content (m3 m-3) at saturation, field capacity and
        permanent wilting point.
    depth_m:
        Thickness of the profile the contents apply to, in metres.
    """

    theta_sat: np.ndarray | float
    theta_fc: np.ndarray | float
    theta_wp: np.ndarray | float
    depth_m: np.ndarray | float

    def __post_init__(self) -> None:
        sat = np.asarray(self.theta_sat, dtype=float)
        fc = np.asarray(self.theta_fc, dtype=float)
        wp = np.asarray(self.theta_wp, dtype=float)
        if np.any(np.isfinite(sat) & np.isfinite(fc) & (sat < fc)):
            raise ValueError("theta_sat below theta_fc")
        if np.any(np.isfinite(fc) & np.isfinite(wp) & (fc < wp)):
            raise ValueError("theta_fc below theta_wp")
        if np.any(np.asarray(self.depth_m, dtype=float) < 0):
            raise ValueError("negative depth_m")

    # -- bands, as volumetric fractions -----------------------------------
    @property
    def drainable(self):
        """Air space between saturation and field capacity (m3 m-3)."""
        return self.theta_sat - self.theta_fc

    @property
    def plant_available(self):
        """Plant available band, field capacity to wilting point (m3 m-3)."""
        return self.theta_fc - self.theta_wp

    @property
    def total_porosity(self):
        """Taken as water content at saturation (m3 m-3)."""
        return self.theta_sat

    # -- depths, in millimetres -------------------------------------------
    def _mm(self, fraction):
        return np.asarray(fraction) * np.asarray(self.depth_m) * 1000.0

    def drainable_mm(self):
        """Drainable band expressed as a depth of water (mm)."""
        return self._mm(self.drainable)

    def plant_store_mm(self):
        """Plant available store expressed as a depth of water (mm)."""
        return self._mm(self.plant_available)

    def room_mm(self, antecedent="wilting"):
        """Room for an event: air space above the antecedent water content.

        Parameters
        ----------
        antecedent:
            ``"wilting"`` for a dry summer profile sitting at the wilting
            point, ``"field_capacity"`` for a wet winter profile, or an
            explicit volumetric water content (scalar or array).

        Returns
        -------
        Depth of water the profile can accept before saturating (mm).
        """
        if isinstance(antecedent, str):
            try:
                theta0 = {"wilting": self.theta_wp,
                          "field_capacity": self.theta_fc,
                          "saturation": self.theta_sat}[antecedent]
            except KeyError:
                raise ValueError(
                    "antecedent must be 'wilting', 'field_capacity', "
                    "'saturation', or a water content"
                ) from None
        else:
            theta0 = np.asarray(antecedent, dtype=float)
        return self._mm(np.clip(self.theta_sat - theta0, 0.0, None))

    def with_depth(self, depth_m) -> "Profile":
        """Same water contents applied to a different thickness."""
        return replace(self, depth_m=depth_m)


def from_slga(dul, l15, bdw, particle_density=2.65) -> Profile:
    """Build a profile from the Soil and Landscape Grid of Australia layers.

    SLGA supplies drained upper limit (``DUL``) and the 15-bar lower limit
    (``L15``) as volumetric contents, and bulk density (``BDW``) in Mg m-3.
    Saturation is not supplied and is taken as total porosity from bulk
    density, which is the standard substitution and slightly overestimates
    field saturation because some air stays trapped.

    Parameters
    ----------
    dul, l15:
        Volumetric water content (m3 m-3) at field capacity and wilting point.
    bdw:
        Oven-dry bulk density (Mg m-3, equivalently g cm-3).
    particle_density:
        Mineral particle density (Mg m-3); 2.65 for quartz-dominated soils.

    Returns
    -------
    A ``Profile`` with ``depth_m`` of 1.0; call :meth:`Profile.with_depth`.
    """
    bdw = np.asarray(bdw, dtype=float)
    theta_sat = 1.0 - bdw / float(particle_density)
    fc = np.asarray(dul, dtype=float)
    theta_sat = np.maximum(theta_sat, fc)
    return Profile(theta_sat=theta_sat, theta_fc=fc,
                   theta_wp=np.asarray(l15, dtype=float), depth_m=1.0)


def saxton_rawls(sand, clay, om_pct=0.0):
    """Texture route to retention and conductivity (Saxton & Rawls 2006).

    Used where SLGA retention layers are absent, and as an independent check
    on them. Returns a ``Profile`` of unit depth plus saturated hydraulic
    conductivity in mm h-1.

    Parameters
    ----------
    sand, clay:
        Mass fractions (0-1) of the mineral fraction.
    om_pct:
        Organic matter as percent by mass. Note this enters the Saxton-Rawls
        regressions directly; it is a *different* and generally stronger
        organic-matter effect than the meta-analytic adjustment in
        :mod:`pysoilwater.carbon`, so do not apply both to the same profile.

    Returns
    -------
    ``(profile, ksat_mm_h)``
    """
    S = np.asarray(sand, dtype=float)
    C = np.asarray(clay, dtype=float)
    OM = np.asarray(om_pct, dtype=float)

    t33 = (-0.251 * S + 0.195 * C + 0.011 * OM
           + 0.006 * S * OM - 0.027 * C * OM + 0.452 * S * C + 0.299)
    theta_33 = t33 + 1.283 * t33 ** 2 - 0.374 * t33 - 0.015

    t1500 = (-0.024 * S + 0.487 * C + 0.006 * OM
             + 0.005 * S * OM - 0.013 * C * OM + 0.068 * S * C + 0.031)
    theta_1500 = t1500 + 0.14 * t1500 - 0.02

    ts33 = (0.278 * S + 0.034 * C + 0.022 * OM
            - 0.018 * S * OM - 0.027 * C * OM - 0.584 * S * C + 0.078)
    theta_s33 = ts33 + 0.636 * ts33 - 0.107
    theta_sat = theta_33 + theta_s33 - 0.097 * S + 0.043

    lam_num = np.log(theta_33) - np.log(theta_1500)
    lam_den = np.log(1500.0) - np.log(33.0)
    lam = lam_num / lam_den
    ksat = 1930.0 * np.clip(theta_sat - theta_33, 0.0, None) ** (3.0 - lam)

    theta_sat = np.maximum(theta_sat, theta_33)
    prof = Profile(theta_sat=theta_sat, theta_fc=theta_33,
                   theta_wp=theta_1500, depth_m=1.0)
    return prof, ksat
