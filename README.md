# pysoilwater

The soil water column for landscape rehydration modelling: how much room a
profile has for a storm, how fast water can get into it, and how both change
with organic carbon and with how wet the soil already was.

Surface routing lives in [pychannelform](https://github.com/jborevitz/pychannelform).
Earthworks design — contours, weirs, ponds, walking trails — lives in
[pylandstore](https://github.com/jborevitz/pylandstore). This package is the
other half of the coupling: what a contour line delivers is not downslope
discharge but infiltration into soil water, so the surface model needs a soil
model underneath it that can fill up, drain, and refuse to accept water.

## Why three bands

A soil profile holds water in three bands that behave differently:

| band | what it is | where the water goes |
|---|---|---|
| saturation → field capacity | drainable air space | drains in hours to days, to percolation and baseflow |
| field capacity → wilting point | the plant available sponge | leaves as transpiration |
| below wilting point | held against roots | nowhere |

Room for a rainfall event is **air space measured down from saturation**, not
the plant available band. The two differ by a factor of two or more. On the
Avonside title the top 0.3 m carries a drainable band of 269 mm per metre
against a plant band of 127 mm per metre, so sizing event storage from
available water capacity understates the room by about two thirds. The test
suite pins this case because it is the specific error the package exists to
prevent.

```python
from pysoilwater import Profile

p = Profile(theta_sat=0.469, theta_fc=0.216, theta_wp=0.087, depth_m=0.15)
p.room_mm("wilting")          # 57.3 mm — dry summer profile
p.room_mm("field_capacity")   # 38.0 mm — wet winter profile
p.plant_store_mm()            # 19.4 mm — what AWC alone would have told you
```

## Organic carbon cuts both ways

Carbon raises retention and *causes* water repellency, so it is represented by
two terms that are allowed to disagree. The model should be free to conclude
that building carbon under eucalypts raises storage slightly while cutting
effective infiltration rate substantially.

The retention term uses the meta-analytic slopes of Minasny & McBratney
(2018): per 1% carbon by mass, field capacity rises 0.0161 and wilting point
only 0.0017 in volumetric water content. The `multiplier` spans the published
disagreement, from 1.0 at the meta-analytic slope to 2.59 at the intact-core
slope of Bagnall et al. (2022).

**The saturation slope is off by default.** Carbon does raise total porosity,
mostly by lowering bulk density, and that is much of what the published 0.0295
coefficient measures across a cross-section of soils. But where saturation is
derived from a *measured* bulk density — as `from_slga` does from SLGA's `BDW`
layer — the carbon effect is already inside the measurement, and adding the
slope on top counts it twice. With porosity held at its measured value, carbon
does not add room; it **moves room from the draining band into the holding
band**, about 1.44 mm per 100 mm per 1% carbon.

That is the right behaviour for this objective, and the rainfall record says
why. Over twenty years at Avonside, 54% of wet days deliver under 2 mm and 88%
under 10 mm, the latter carrying 46% of annual rainfall. A sponge increment of
one or two millimetres is a large fraction of a typical event — comparable to
dew, or to what a canopy intercepts — even though it is negligible against a
design storm. Carbon is a lever on the many small events, not on the rare
large one.

```python
from pysoilwater import CarbonEffect
eff = CarbonEffect(multiplier=1.0)
wetter = eff.apply(p, soc_g_kg=20, soc_reference_g_kg=10, clay=0.25)
eff.store_gain_mm(p, soc_g_kg=20, soc_reference_g_kg=10, clay=0.25)
```

The repellency term replaces the usual fixed multiplier on conductivity under
tree cover with a state that depends on antecedent water content and carries
hysteresis, after the transition-zone measurements of Dekker et al. (2001):

```python
from pysoilwater import RepellencyModel
m = RepellencyModel(theta_lower=0.18, theta_upper=0.23, severity=0.55)
m.step(0.02); m.factor(0.20)   # 0.67 — dried out, still shedding
m.reset(); m.step(0.30); m.factor(0.20)   # 1.00 — same water content, wettable
```

## Litter: a store, a shield and a valve

`LitterLayer` holds the three things ground cover does to water, because they
do not point the same way. It **stores** rain and returns it to the air, which
subtracts from infiltration on exactly the small events that matter most. It
**shields** the surface from raindrop impact, suppressing the seal that forms
within minutes on bare dispersive ground. And it **gates** infiltration
through its own wetness, since dry litter is repellent and the repellency
belongs to the litter rather than to the soil beneath it.

```python
from pysoilwater import LitterLayer
lay = LitterLayer(mass_t_ha=5.0, cover_fraction=0.8)
throughfall, factor = lay.step(rainfall_mm=10.0, evaporation_mm=0.0,
                               sealing_susceptibility=1.0)
```

The shield and the valve work against each other on purpose. Whether more
litter helps or hurts in a given storm depends on how dry it was beforehand,
and that should be a model result rather than an assumption.

## Soil thickness without depth measurements

`thickness` separates *where* soil is thick, from terrain, from *how much*,
from field observation. The terrain index combines local convergence and local
gradient — deliberately not landscape position, because at Avonside thick soil
occurs in small valleys both on the ridge farm and down by the creek.
Anchoring maps the index's percentiles onto observed depths, so only its rank
order is trusted. Replace the anchors with probed depths when they exist.

## Status

Calibration is thin and the package says so in its docstrings. The repellency
`severity` is the least constrained parameter in the model and the most
consequential; water drop penetration time on field-moist samples under litter
and under adjacent grass, repeated through a drying cycle, is the measurement
that would fix it.

## Install

```bash
pip install -e ".[test]"
pytest
```

## References

- Minasny, B. & McBratney, A.B. (2018). Limited effect of organic matter on soil available water capacity. *European Journal of Soil Science*. doi:10.1111/ejss.12475
- Bagnall, D.K. et al. (2022). Carbon-sensitive pedotransfer functions for plant available water. *SSSAJ*. doi:10.1002/saj2.20395
- Li, X. et al. (2024). Critical soil organic carbon for improving available water content of silt loam soils. *Soil Use and Management*. doi:10.1111/sum.13144
- Dekker, L.W. et al. (2001). Water repellency and critical soil water content in a dune sand. *SSSAJ*. doi:10.2136/sssaj2001.1667
- Doerr, S.H., Shakesby, R.A. & Walsh, R.P.D. (2000). Soil water repellency: its causes, characteristics and hydro-geomorphological significance. *Earth-Science Reviews*. doi:10.1016/S0012-8252(00)00011-8
- Roper, M.M. et al. (2015). Management options for water-repellent soils in Australian dryland agriculture. *Soil Research*. doi:10.1071/SR14330
- Walden, L.L. et al. (2015). Eucalyptus reforestation induces soil water repellency. *Soil Research*. doi:10.1071/SR13339
- Fukumasu, J. et al. (2022). Relations between soil organic carbon content and the pore size distribution for an arable topsoil. *EJSS*. doi:10.1111/ejss.13212
- Blanchy, G. et al. (2023). Impacts of soil management and climate on saturated and near-saturated hydraulic conductivity (OTIM). *HESS*. doi:10.5194/hess-27-2703-2023
- Saxton, K.E. & Rawls, W.J. (2006). Soil water characteristic estimates by texture and organic matter. *SSSAJ*. doi:10.2136/sssaj2005.0117
