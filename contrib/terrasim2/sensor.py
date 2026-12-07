from dataclasses import dataclass, replace

import numpy as np
import numpy.typing as npt

from terrasim2.f.compute_layer_thickness_in_depth import compute_layer_thickness_in_depth


@dataclass(frozen=True)
class Sensor:
    """One soil moisture sensor: where it sits, what depth it reads, and how its readings are corrected.

    A field sensor reports a volumetric water content over a depth
    interval measured from its own reference point, usually the top of the
    probe, and on its factory calibration. To meet the model it needs
    three things this class holds together: the interval it actually
    reads in the soil, the cell of the grid it stands in, and the
    correction that turns its readings into the soil's water content.

    The nominal interval is what the instrument reports. ``depth_offset``
    moves it to the ground: a probe whose top stands 0.05 m proud reads
    0.05 m shallower than labelled. The in-soil interval is what
    ``soil_top`` and ``soil_bottom`` give, cut at the surface; a sensor
    whose nominal interval starts above ground is ``is_exposed``.

    Readings are corrected linearly, ``vwc_gain * reading + vwc_offset``,
    by ``adjust_readings``. Gain 1 and offset 0, the defaults, leave the
    factory calibration as it is.

    The cell is set by whoever locates the sensor on the grid
    (``troi_ingest`` from ``lat`` and ``lon``, as for ``SiteObservations``);
    nothing here projects coordinates. ``place_on_cell`` and
    ``replace_calibration`` return a new sensor, since the object is frozen.

    Attributes
    ----------
    name : str
        The sensor's identifier, unique within a site, for example
        ``"Low_Control_030"`` or an OzNet station and depth.
    depth_top, depth_bottom : float, m
        The interval the sensor reads, measured down from its reference
        point, as the instrument reports it. ``0 <= depth_top < depth_bottom``.
    lat, lon : float or None, degrees
        Where the sensor stands, EPSG:4326. Both or neither.
    row, col : int or None, dimensionless
        The cell of the model grid the sensor stands in. Both or neither;
        non-negative.
    depth_offset : float, m
        Height of the reference point above the ground surface: positive
        when the probe stands proud, negative when it is sunk below the
        surface. Zero by default.
    vwc_gain : float, dimensionless
        Multiplier on each reading. Positive; 1 by default.
    vwc_offset : float, m3 m-3
        Added to each reading after the gain. 0 by default.
    site : str
        The site the sensor belongs to, for example a TerraSim2 stub.
    instrument : str
        Make and model, for example ``"Sentek Drill & Drop"`` or ``"CS616"``.
    """

    name: str
    depth_top: float
    depth_bottom: float
    lat: float | None = None
    lon: float | None = None
    row: int | None = None
    col: int | None = None
    depth_offset: float = 0.0
    vwc_gain: float = 1.0
    vwc_offset: float = 0.0
    site: str = ""
    instrument: str = ""

    def __post_init__(self):
        if not self.name:
            raise ValueError("name must be a non-empty string")
        for field_name in ("depth_top", "depth_bottom", "depth_offset", "vwc_gain", "vwc_offset"):
            if not np.isfinite(getattr(self, field_name)):
                raise ValueError(f"{field_name} must be finite, got {getattr(self, field_name)}")
        if not 0 <= self.depth_top < self.depth_bottom:
            raise ValueError(f"depths must satisfy 0 <= depth_top < depth_bottom, got {self.depth_top}, {self.depth_bottom}")
        if self.depth_bottom - self.depth_offset <= 0:
            raise ValueError(f"with depth_offset {self.depth_offset} m the whole interval lies above the ground")
        if self.vwc_gain <= 0:
            raise ValueError(f"vwc_gain must be positive, got {self.vwc_gain}")
        if (self.lat is None) != (self.lon is None):
            raise ValueError("lat and lon must be given together")
        if self.lat is not None and not (-90 <= self.lat <= 90 and -180 <= self.lon <= 180):
            raise ValueError(f"lat must be in [-90, 90] and lon in [-180, 180], got {self.lat}, {self.lon}")
        if (self.row is None) != (self.col is None):
            raise ValueError("row and col must be given together")
        if self.row is not None and (self.row < 0 or self.col < 0):
            raise ValueError(f"row and col must be non-negative, got {self.row}, {self.col}")

    @property
    def soil_top(self) -> float:
        """Top of the interval read in the soil, m below the ground surface."""
        return max(self.depth_top - self.depth_offset, 0.0)

    @property
    def soil_bottom(self) -> float:
        """Bottom of the interval read in the soil, m below the ground surface."""
        return self.depth_bottom - self.depth_offset

    @property
    def thickness(self) -> float:
        """Thickness of soil the sensor reads, m."""
        return self.soil_bottom - self.soil_top

    @property
    def mid_depth(self) -> float:
        """Middle of the interval read in the soil, m below the ground surface."""
        return 0.5 * (self.soil_top + self.soil_bottom)

    @property
    def is_exposed(self) -> bool:
        """Whether part of the nominal interval lies above the ground."""
        return self.depth_top - self.depth_offset < 0

    @property
    def is_located(self) -> bool:
        """Whether the sensor has a cell on the grid."""
        return self.row is not None

    def adjust_readings(self, readings: npt.ArrayLike) -> np.ndarray:
        """Correct raw readings to the soil's volumetric water content.

        Parameters
        ----------
        readings : array_like, m3 m-3
            Raw volumetric water content as the instrument reports it, any
            shape. Readings in percent must be divided by 100 first.

        Returns
        -------
        ndarray, m3 m-3
            ``vwc_gain * readings + vwc_offset``, the same shape. NaN where
            a reading is not finite or the corrected value falls outside
            [0, 1], so the result can go straight into ``SiteObservations``
            once the NaNs are dropped.
        """
        adjusted = self.vwc_gain * np.asarray(readings, dtype=np.float64) + self.vwc_offset
        return np.where(np.isfinite(adjusted) & (adjusted >= 0) & (adjusted <= 1), adjusted, np.nan)

    def compute_layer_overlap(self, layer_bounds: npt.ArrayLike) -> np.ndarray:
        """How much of each soil layer lies within the interval the sensor reads.

        Parameters
        ----------
        layer_bounds : array_like, m
            Shape (L + 1,), ascending from 0, as ``SoilLayers.layer_bounds``.

        Returns
        -------
        ndarray (L,), m
            Thickness of each layer between ``soil_top`` and
            ``soil_bottom``. Sums to ``thickness`` when the layers reach
            ``soil_bottom``, to less when the sensor reads below the last
            layer.
        """
        bounds = np.asarray(layer_bounds, dtype=np.float64)
        return compute_layer_thickness_in_depth(bounds, self.soil_bottom) - compute_layer_thickness_in_depth(bounds, self.soil_top)

    def fits_within(self, depth: float) -> bool:
        """Whether the whole interval read lies above a depth, such as the model's root depth, m."""
        return self.soil_bottom <= depth + 1e-12

    def place_on_cell(self, row: int, col: int) -> "Sensor":
        """The same sensor, standing in a cell of the grid, dimensionless indices."""
        return replace(self, row=int(row), col=int(col))

    def replace_calibration(self, vwc_gain: float, vwc_offset: float) -> "Sensor":
        """The same sensor with a new correction: gain dimensionless, offset m3 m-3."""
        return replace(self, vwc_gain=float(vwc_gain), vwc_offset=float(vwc_offset))


BOUNDS = np.array([0.0, 0.05, 0.15, 0.30, 0.60, 1.0, 2.0])


def t1():
    """A flush sensor reads its nominal interval; a proud one reads shallower, cut at the surface, and says so."""
    flush = Sensor("a", 0.2, 0.3)
    assert (flush.soil_top, flush.soil_bottom, flush.thickness) == (0.2, 0.3, 0.3 - 0.2)
    assert np.isclose(flush.mid_depth, 0.25) and not flush.is_exposed and not flush.is_located
    proud = Sensor("b", 0.0, 0.1, depth_offset=0.04)
    assert proud.soil_top == 0.0 and np.isclose(proud.soil_bottom, 0.06) and np.isclose(proud.thickness, 0.06) and proud.is_exposed
    sunk = Sensor("c", 0.0, 0.1, depth_offset=-0.05)
    assert np.isclose(sunk.soil_top, 0.05) and np.isclose(sunk.soil_bottom, 0.15) and not sunk.is_exposed
    assert Sensor("d", 0.25, 0.35).fits_within(0.35) and not Sensor("d", 0.25, 0.35).fits_within(0.3)


def t2():
    """Readings are corrected by gain then offset; non-finite or impossible results become NaN; shapes are kept."""
    s = Sensor("a", 0.0, 0.3, vwc_gain=0.8, vwc_offset=0.02)
    out = s.adjust_readings([0.25, np.nan, 1.4, -0.1])
    assert np.isclose(out[0], 0.8 * 0.25 + 0.02) and np.isnan(out[1:]).all()
    assert s.adjust_readings(np.full((2, 3), 0.3)).shape == (2, 3)
    assert np.array_equal(Sensor("b", 0.0, 0.3).adjust_readings([0.1, 0.4]), [0.1, 0.4])


def t3():
    """The layer overlap matches the in-soil interval, layer by layer, and sums to its thickness within the layers."""
    s = Sensor("a", 0.25, 0.35)
    overlap = s.compute_layer_overlap(BOUNDS)
    assert np.allclose(overlap, [0, 0, 0.05, 0.05, 0, 0]) and np.isclose(overlap.sum(), s.thickness)
    proud = Sensor("b", 0.0, 0.1, depth_offset=0.04)
    assert np.allclose(proud.compute_layer_overlap(BOUNDS), [0.05, 0.01, 0, 0, 0, 0])
    below = Sensor("c", 1.8, 2.4)
    assert np.isclose(below.compute_layer_overlap(BOUNDS).sum(), 0.2), "only the part inside the layers counts"


def t4():
    """Placing and recalibrating return new sensors and leave the original unchanged; the object is frozen."""
    s = Sensor("a", 0.0, 0.3, lat=-35.29, lon=149.29, site="kowen")
    placed = s.place_on_cell(4, 7)
    assert placed.is_located and (placed.row, placed.col) == (4, 7) and s.row is None and placed.lat == -35.29
    tuned = placed.replace_calibration(1.1, -0.03)
    assert (tuned.vwc_gain, tuned.vwc_offset) == (1.1, -0.03) and placed.vwc_gain == 1.0 and tuned.row == 4
    try:
        s.depth_offset = 0.1  # type: ignore[misc]
    except AttributeError:
        pass
    else:
        raise AssertionError("expected the sensor to be frozen")


def t5():
    """Each rule is enforced: a name, a valid interval, some of it in the ground, a positive gain, paired coordinates and cells."""
    for bad in (
        dict(name=""),
        dict(depth_top=0.3, depth_bottom=0.3),
        dict(depth_top=-0.1),
        dict(depth_offset=0.5),
        dict(vwc_gain=0.0),
        dict(vwc_offset=np.nan),
        dict(lat=-35.0),
        dict(lat=-95.0, lon=149.0),
        dict(row=3),
        dict(row=-1, col=2),
    ):
        try:
            Sensor(**{"name": "a", "depth_top": 0.0, "depth_bottom": 0.3, **bad})
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def t():
    t1()
    t2()
    t3()
    t4()
    t5()
