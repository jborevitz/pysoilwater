# A `Sensor` class for TerraSim2

Three files written in TerraSim2's own conventions (one class or function per
file, units in every docstring, `t()` tests at the bottom), for Yasar to add
to [TerraSim2](https://github.com/thestochasticman/TerraSim2) on a branch.
They import `terrasim2` and do not run inside pysoilwater.

| File | Goes in | What it does |
|---|---|---|
| `sensor.py` | `terrasim2/k/` | `Sensor`, a frozen dataclass: name, nominal depth interval, probe-top height above ground (`depth_offset`), lat/lon, grid cell, and a linear correction (`vwc_gain`, `vwc_offset`). Gives the interval actually read in the soil, corrects readings, and reports how much of each SLGA layer the interval covers. |
| `compute_sensor_soil_limits.py` | `terrasim2/f/` | Saturation, field capacity and wilting point over a sensor's own interval at its cell, averaging the Campbell curves exactly as `SoilLayers.compute_hydraulics` does over a root depth. |
| `compute_sensor_plant_available_fraction.py` | `terrasim2/f/` | Corrected readings as `(theta - theta_wp) / (theta_fc - theta_wp)`: 0 at wilting point, 1 at field capacity, the scale of a run's `moisture / capacity`. |

Written against `soil-physics-with-python` at commit 6c18477. All `t()` tests
pass there with Python 3.11, including one on MRI's committed inputs. That
test shows a 0 to 0.3 m sensor reproduces the run's field capacity and wilting
point at its cell exactly.

## Intended use

For calibration against OzNet or any other probe network: correct each
sensor, express it on the plant-available scale over its own depth, and
difference it against the run at the same cell and day. Only sensors with
`sensor.fits_within(root_depth)` compare like for like, because the run
holds one store over its root depth.

Fix each sensor's correction from independent evidence before fitting model
parameters. A free gain and offset per sensor, fitted with the model, can
absorb model error.

A sensor is placed on the grid by whatever locates `SiteObservations`
(`troi_ingest`), because `terrasim2` never calls `troi_ingest`.
