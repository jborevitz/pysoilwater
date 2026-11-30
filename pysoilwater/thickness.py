"""Soil thickness from terrain, anchored to field classes.

Where no depth measurements exist, thickness can still be mapped if two things
are available: a terrain predictor that captures *where* soil accumulates, and
a handful of field observations that fix *how much*. This module separates
those two steps so the second can be replaced by real measurements later
without touching the first.

The predictor combines local convergence with local gradient. Soil collects
where water and sediment converge and where the surface is gentle enough to
retain it, and both terms are local: this is deliberately not a
landscape-position model. At Avonside the field classes put thick soil in
small valleys both high on the ridge farm and low near the creek, 200 m apart
in elevation, which rules out position and leaves local form.

Anchoring maps the predictor's *percentiles* onto observed depths, so only the
rank order of the terrain index is trusted, not its magnitude. That is the
weakest defensible claim to make of a terrain index, and it is the right one
until depth probing is done.
"""

from __future__ import annotations

import numpy as np

__all__ = ["terrain_index", "anchor_to_classes"]


def _norm(a, mask=None, lo=2.0, hi=98.0):
    a = np.asarray(a, dtype=float)
    sel = np.isfinite(a) if mask is None else (np.isfinite(a) & mask)
    if not sel.any():
        raise ValueError("no finite values to normalise")
    p_lo, p_hi = np.percentile(a[sel], [lo, hi])
    if p_hi <= p_lo:
        return np.zeros_like(a)
    return np.clip((a - p_lo) / (p_hi - p_lo), 0.0, 1.0)


def terrain_index(curvature, slope, mask=None, w_curvature=0.5):
    """Dimensionless 0-1 index of where soil should be thick.

    Parameters
    ----------
    curvature:
        Laplacian curvature of the elevation surface, positive in concavities.
    slope:
        Gradient as rise over run (not degrees, not percent).
    mask:
        Optional boolean array limiting the percentile stretch to a region of
        interest, so cells outside it cannot distort the normalisation.
    w_curvature:
        Weight on convergence; the gentleness term takes the remainder.

    Returns
    -------
    Array in 0-1, high where the surface is concave and gentle.
    """
    if not 0.0 <= w_curvature <= 1.0:
        raise ValueError("w_curvature must lie in [0, 1]")
    c = _norm(curvature, mask)
    s = _norm(slope, mask)
    return w_curvature * c + (1.0 - w_curvature) * (1.0 - s)


def anchor_to_classes(index, anchors, mask=None):
    """Map index percentiles onto observed depths by monotone interpolation.

    Parameters
    ----------
    index:
        Output of :func:`terrain_index`.
    anchors:
        Sequence of ``(percentile, depth_m)`` pairs from field observation,
        for example ``[(5, 0.07), (50, 0.15), (95, 0.40)]``. Percentiles are
        on 0-100 and must increase; depths must increase with them.
    mask:
        Optional region over which the percentiles are evaluated.

    Returns
    -------
    Thickness in metres, same shape as ``index``.
    """
    pts = sorted((float(p), float(d)) for p, d in anchors)
    ps = [p for p, _ in pts]
    ds = [d for _, d in pts]
    if len(ps) < 2:
        raise ValueError("need at least two anchors")
    if any(b <= a for a, b in zip(ds, ds[1:])):
        raise ValueError("anchor depths must increase with percentile")
    idx = np.asarray(index, dtype=float)
    sel = np.isfinite(idx) if mask is None else (np.isfinite(idx) & mask)
    cuts = np.percentile(idx[sel], ps)
    return np.interp(idx, cuts, ds)
