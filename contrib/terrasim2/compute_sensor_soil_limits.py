import numpy as np

from terrasim2.f.compute_campbell_water_content import compute_campbell_water_content
from terrasim2.k.campbell_params import CampbellParams
from terrasim2.k.sensor import Sensor
from terrasim2.k.soil_layers import SoilLayers


def compute_sensor_soil_limits(sensor: Sensor, soil: SoilLayers) -> tuple[float, float, float]:
    """The soil's saturation, field capacity and wilting point over the interval a sensor reads.

    The Campbell curves of the layers the sensor's interval overlaps, at
    the soil tile of the sensor's cell, are averaged with weights equal to
    how much of each layer the interval holds, as
    ``SoilLayers.compute_hydraulics`` does over a root depth. Field
    capacity and wilting point are read off that one curve at the soil's
    ``conventions``. For an interval from the surface to the root depth
    this gives exactly the run's ``theta_fc`` and ``theta_wp`` at that cell.

    Parameters
    ----------
    sensor : Sensor
        Located on the soil's grid (``is_located``).
    soil : SoilLayers
        Carrying a Campbell curve.

    Returns
    -------
    theta_s, theta_fc, theta_wp : float, m3 m-3
        NaN when a layer the interval overlaps is unknown, or the interval
        lies wholly below the last layer.
    """
    if not sensor.is_located:
        raise ValueError(f"sensor {sensor.name} has no cell; place it on the grid first")
    rows, cols = soil.shape
    if not (sensor.row < rows and sensor.col < cols):
        raise ValueError(f"sensor {sensor.name} at ({sensor.row}, {sensor.col}) lies outside the soil's grid {soil.shape}")
    if soil.campbell is None:
        raise ValueError("the soil layers carry no Campbell curve")
    overlap = sensor.compute_layer_overlap(soil.layer_bounds)
    if overlap.sum() <= 0:
        return (np.nan, np.nan, np.nan)
    weights = overlap / overlap.sum()
    tile = soil.cell_map.tile_index[sensor.row, sensor.col]
    curves = soil.campbell[:, :, tile]
    reached = weights > 0
    if not np.isfinite(curves[:, reached]).all():
        return (np.nan, np.nan, np.nan)
    theta_s, psi_e, b = curves[:, reached] @ weights[reached]
    params = CampbellParams(float(theta_s), float(psi_e), float(b))
    theta_fc = float(compute_campbell_water_content(soil.conventions.field_capacity_suction, params))
    theta_wp = float(compute_campbell_water_content(soil.conventions.wilting_point_suction, params))
    return (float(theta_s), theta_fc, theta_wp)


def t1():
    """On the sand-over-clay tile, a sensor in the top layer reads the sand's limits, one in the deep layer the clay's,
    and one straddling them lies between; the order theta_s > theta_fc > theta_wp holds."""
    from terrasim2.k.soil_layers import _fixture

    soil = _fixture(with_curve=True)
    sand = compute_sensor_soil_limits(Sensor("s", 0.0, 0.1, row=0, col=0), soil)
    clay = compute_sensor_soil_limits(Sensor("c", 0.4, 0.6, row=0, col=0), soil)
    mixed = compute_sensor_soil_limits(Sensor("m", 0.2, 0.4, row=0, col=0), soil)
    assert np.isclose(sand[0], 0.37) and np.isclose(clay[0], 0.50)
    for limits in (sand, clay, mixed):
        assert limits[0] > limits[1] > limits[2] > 0
    assert sand[1] < mixed[1] < clay[1], "field capacity rises from the sand to the clay"


def t2():
    """From the surface to the root depth the limits equal the run's SoilHydraulics at that cell, on a real site."""
    from pathlib import Path

    from terrasim2.f.load_model_inputs import load_model_inputs

    inputs = load_model_inputs(Path(__file__).resolve().parents[2] / "data" / "dev_sites" / "mri" / "model_inputs")
    hydraulics = inputs.soil.compute_hydraulics(0.3)
    for row, col in ((100, 50), (450, 300), (800, 20)):
        _, fc, wp = compute_sensor_soil_limits(Sensor("x", 0.0, 0.3, row=row, col=col), inputs.soil)
        assert np.isclose(fc, hydraulics.theta_fc[row, col]) and np.isclose(wp, hydraulics.theta_wp[row, col]), (row, col)


def t3():
    """An unplaced sensor, a cell off the grid, soil without a curve, and an interval below the layers are handled."""
    from terrasim2.k.soil_layers import _fixture

    for sensor, soil in ((Sensor("a", 0.0, 0.3), _fixture(True)), (Sensor("b", 0.0, 0.3, row=5, col=0), _fixture(True)), (Sensor("c", 0.0, 0.3, row=0, col=0), _fixture(False))):
        try:
            compute_sensor_soil_limits(sensor, soil)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {sensor.name}")
    assert np.isnan(compute_sensor_soil_limits(Sensor("d", 1.2, 1.5, row=0, col=0), _fixture(True))).all()


def t():
    t1()
    t2()
    t3()
