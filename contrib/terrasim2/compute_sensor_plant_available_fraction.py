import numpy as np
import numpy.typing as npt

from terrasim2.f.compute_sensor_soil_limits import compute_sensor_soil_limits
from terrasim2.k.sensor import Sensor
from terrasim2.k.soil_layers import SoilLayers


def compute_sensor_plant_available_fraction(sensor: Sensor, readings: npt.ArrayLike, soil: SoilLayers) -> np.ndarray:
    """How full of plant-available water a sensor says its soil is, on the model's scale.

    Readings are corrected by the sensor's gain and offset, then placed
    between the wilting point and field capacity of the soil over the
    interval the sensor reads (``compute_sensor_soil_limits``)::

        fraction = (theta - theta_wp) / (theta_fc - theta_wp)

    0 is the wilting point and 1 field capacity, the scale of a run's
    ``moisture / capacity`` at the sensor's cell, so the two can be
    differenced directly. Values above 1 are water above field capacity,
    which the subsurface step holds and the closed bucket cannot; values
    below 0 are drier than the wilting point.

    Comparing with a run is only like for like when the sensor reads
    within the run's root depth (``sensor.fits_within(root_depth)``),
    since the run holds one store over that depth.

    Parameters
    ----------
    sensor : Sensor
        Located on the soil's grid.
    readings : array_like, m3 m-3
        Raw volumetric water content, any shape.
    soil : SoilLayers
        Carrying a Campbell curve.

    Returns
    -------
    ndarray, dimensionless
        The fraction, the readings' shape. NaN where a corrected reading is
        NaN or the soil over the interval is unknown.
    """
    _, theta_fc, theta_wp = compute_sensor_soil_limits(sensor, soil)
    theta = sensor.adjust_readings(readings)
    if not (np.isfinite(theta_fc) and np.isfinite(theta_wp)) or theta_fc <= theta_wp:
        return np.full(theta.shape, np.nan)
    return (theta - theta_wp) / (theta_fc - theta_wp)


def t1():
    """A reading at the wilting point gives 0, at field capacity 1, halfway 0.5; the correction is applied first."""
    from terrasim2.k.soil_layers import _fixture

    soil = _fixture(with_curve=True)
    s = Sensor("a", 0.0, 0.1, row=1, col=2)
    _, fc, wp = compute_sensor_soil_limits(s, soil)
    out = compute_sensor_plant_available_fraction(s, [wp, fc, 0.5 * (wp + fc), np.nan], soil)
    assert np.allclose(out[:3], [0.0, 1.0, 0.5]) and np.isnan(out[3])
    tuned = s.replace_calibration(1.0, fc - wp)
    assert np.isclose(compute_sensor_plant_available_fraction(tuned, [wp], soil)[0], 1.0), "an offset of one band moves the wilting point to field capacity"


def t2():
    """On a real site, a sensor over the root zone reading what the run would read gives the run's moisture over capacity."""
    from pathlib import Path

    from terrasim2.f.compute_water_content import compute_water_content
    from terrasim2.f.load_model_inputs import load_model_inputs

    inputs = load_model_inputs(Path(__file__).resolve().parents[2] / "data" / "dev_sites" / "mri" / "model_inputs")
    hydraulics = inputs.soil.compute_hydraulics(0.3)
    row, col = 450, 300
    moisture = np.array([0.0, 0.4, 1.0]) * hydraulics.capacity[row, col]
    field = np.broadcast_to(moisture[:, None, None], (3,) + hydraulics.shape)
    theta = compute_water_content(field, hydraulics)[:, row, col]
    out = compute_sensor_plant_available_fraction(Sensor("x", 0.0, 0.3, row=row, col=col), theta, inputs.soil)
    assert np.allclose(out, moisture / hydraulics.capacity[row, col], atol=0.02), out


def t():
    t1()
    t2()
