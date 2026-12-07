"""Soil water column for landscape rehydration.

Four pieces, kept separate because they are calibrated from different
evidence and fail in different ways:

:mod:`pysoilwater.retention`
    Three-band retention. Room for a storm is air space measured down from
    saturation, which is not the plant available band.
:mod:`pysoilwater.carbon`
    An adjustable organic-carbon shift on the three retention points.
:mod:`pysoilwater.litter`
    The litter layer as a store, a shield against surface sealing, and a
    repellency valve driven by its own wetness.
:mod:`pysoilwater.repellency`
    Water repellency as a moisture-dependent state with hysteresis, which is
    the rate-limiting mechanism carbon makes *worse*.
:mod:`pysoilwater.thickness`
    Soil thickness from a terrain index anchored to field classes.
:mod:`pysoilwater.probes`
    Cleaning multi-depth probe exports into daily observations. Needs pandas
    and is not imported here; ``from pysoilwater import probes``.

Surface routing lives in ``pychannelform``; earthworks design lives in
``pylandstore``.
"""

from .carbon import CarbonEffect, MINASNY_2018, BAGNALL_2022_MULTIPLIER
from .litter import LitterLayer
from .repellency import RepellencyModel, bounds_with_depth, DEKKER_2001_DUNE_SAND
from .retention import Profile, from_slga, saxton_rawls
from .thickness import anchor_to_classes, terrain_index

__version__ = "0.1.0"
__all__ = [
    "Profile", "from_slga", "saxton_rawls",
    "CarbonEffect", "MINASNY_2018", "BAGNALL_2022_MULTIPLIER",
    "LitterLayer", "RepellencyModel", "bounds_with_depth", "DEKKER_2001_DUNE_SAND",
    "terrain_index", "anchor_to_classes",
]
