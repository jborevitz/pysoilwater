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

## The water column at Avonside

![The top 300 mm in the four Avonside farm parts beside a reference sand, loam and clay](docs/avonside_water_column_by_part.png)

Each column is 300 mm of ground. Rock fragments take their share of every
level and store nothing; the rest is fine earth, split into soil solids and
four water bands. Ground cover sits on top and sets the intake rate;
percolation leaves below.

Soil thickness is SLGA depth of soil. It is at least 0.37 m everywhere on the
title (part medians 0.70, 0.43, 0.52 and 0.48 m), so the whole 300 mm column
is soil and rock fragments and no bedrock is counted.

The farm parts differ subtly, and mostly through bulk density. Where it is
lower, as in the Upper forest (1.295 against 1.415 on the Top farm), a smaller
share of the fine earth is solid and more is pore space — and the extra space
is in the band that drains away, not the band plants hold: the plant band is
34–35 mm in every part while the draining band runs from 65 to 79 mm.

Against reference soils predicted from texture, every farm-part water band
sits between a sand and a loam. The farm columns are mapped from SLGA (TERN and
CSIRO, CC BY) and are modelled layers, not measurements; the reference soils
use the Saxton & Rawls (2006) equations at 2% organic matter. The −8 MPa
fungal limit is a working assumption, and bare ground is not yet mapped.

![The water bands, solids, infiltration and percolation mapped across the Avonside title](docs/avonside_water_parts_maps.png)

The same column mapped across the title. The water bands and the percolation
rate come from 90 m SLGA cells, so they vary in blocks: the draining band from
59 to 82 mm, the plant band from 32 to 38 mm, and saturated conductivity from
26 to 75 mm/h. Panels a to d add to 300 mm in every pixel.

Infiltration is the percolation rate reduced under tree litter, by 1 − 0.55 ×
tree fraction on a 10 m tree-cover grid. That factor is a placeholder: the
0.45 under full canopy is a guess, to be replaced by ground cover type from
Sentinel-2 (see Status). Ground cover is mapped on 80% of the title.

## How soil carbon influences soil water properties

Carbon enters as litter on the surface and through living roots — exudates,
fine roots and fungal hyphae. It acts on water in three places.

![Carbon inputs, the three measured fractions, and what each does to water](docs/soil_carbon_fractions_water.png)

*Solid coloured arrows are measured directly; dashed arrows are proposed.*

**1. Litter regulates infiltration.** Litter sets how fast rain gets in: it
stores water, shields the surface from sealing, and sheds water when dry.
Eucalypt reforestation induced repellency within 5–8 years with no difference
in soil carbon content (Walden et al. 2015), so the effect belongs to the
ground cover — tree litter, grass or bare ground — and not to the carbon
stock. See `LitterLayer` and `RepellencyModel` below.

**2. Particulate organic matter is a sponge, most useful in sand.** Free
particles (POM) hold water in their own fine pores: buried residue fragments
reached 60–220% water content by drawing on the surrounding soil, more so
where large pores dominate (Kravchenko et al. 2017). POM decomposes, so the
sponge lasts only while it is resupplied. Biochar sits in the same size class
and does not decompose; across trials it raised plant-available water by 45%
in coarse soils against 14% in fine (Razzaghi et al. 2020).

**3. Aggregation improves structure and percolation, most important in clay.**
Carbon bound to clay and silt (MAOM) binds fine particles into silt-sized
aggregates, and the carbon locked inside them is physically protected.
Aggregated clay behaves like a coarser soil, with more mid-sized pores and
faster drainage, so the lever is largest where percolation is the constraint.
Structural quality has been tied to a carbon-to-clay ratio near 1:10 (Dexter
et al. 2008; Johannes et al. 2017). The working hypothesis mirrors timber
durability classes: protected carbon is as tough as wood and persists unless
disturbed — lost to tillage or overgrazing, kept under undisturbed perennials
— so it is a management setting in the model, not a fixed decay rate.

No study we found partitions water retention among these fractions, so the
third link is a hypothesis. `CarbonEffect` applies one undivided retention
term today. A percolation rate is not yet implemented; it will use Campbell's
conductivity law, K = Ks (θ/θs)^(2b+3), to match TerraSim2 (Bittelli et al.
2015).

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
derived from a *mapped* bulk density — as `from_slga` does from SLGA's modelled
`BDW` layer — the carbon effect is already inside that layer, and adding the
slope on top counts it twice. With porosity held at its mapped value, carbon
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

The Avonside water column above does not use it. The anchors there were a few
field impressions, too weak a link to carry the result, so the column takes
SLGA depth of soil instead. The module is for sites with probed depths.

## Soil moisture sensors: what to buy and where to put them at Avonside

Everything above is mapped or modelled; nothing on the property measures soil
water yet. The checks on two real sensor networks in
[`docs/soil_sensors.md`](docs/soil_sensors.md) set the rules below: probes
that never reported for years, a whole winter lost to an outage, a shallow
sensor that may be out of the ground, and rain lost during outages.

### What to measure

1. **Water content in the top 30 cm.** That is where the soil is and where
   the models hold water. SLGA puts the median soil depth at 0.43 to 0.70 m
   across the four farm parts, and field observation puts ridges under 10 cm,
   so a 60 or 90 cm probe will not seat in much of the property.
2. **Water potential at one depth.** It says whether the water is available
   to plants without a soil-specific calibration. The usual field sensor
   (METER TEROS 21) is specified to ±(10% + 2 kPa) only between about −9 and
   −100 kPa and is not well calibrated beyond, so it cannot test the −1.5
   against −8 MPa question. Predawn leaf water potential in late summer can.
3. **Rain at the sensors**, on the same logger, with power that lasts through
   winter nights.

### Which sensors

| Where | Sensor | Why | Watch for |
|---|---|---|---|
| Thick soil: Top farm small valleys, the flats near Eva's pond | Multi-depth capacitance probe, such as the Sentek Drill & Drop used at Kowen | One hole, several depths, wireless | It needs a clean auger hole to its full length. Air gaps and stones beside the probe are the largest error source for any dielectric sensor. |
| Shallow or stony soil: ridges, Upper forest, Northerly woodland | Single TDR sensors pushed horizontally into the face of a small pit at about 5 and 15 cm, or to refusal; for example Acclima TDR-315N | Undisturbed soil, no backfill; ±2% of full scale, and within ±1% up to a bulk conductivity of 3000 µS/cm, per its datasheet | A pit per station; record the depth of refusal |
| Every station, for model comparison | Optionally one vertical 30 cm rod reflectometer (Campbell CS616-type, as OzNet uses for its 0–30 cm layer) | Reads the 0–30 cm average directly, the same layer as TerraSim2's store and OzNet's | Needs a site calibration |
| One depth per station | TEROS 21 water potential at about 15 cm | Plant availability without calibration | Accurate only on the wet side; see above |

Good installation matters more than the brand: in the field, good-quality
probes perform alike and all of them gain from a site calibration.

### Installation, learned from Kowen

- **Seat probes flush and measure the top.** Record the probe top's height
  above ground, the GPS position, the depth to refusal and to the colour
  change, and a photo of the pit face with a scale. These fill `depth_offset`,
  `lat` and `lon` in the `Sensor` class.
- **Take cores for a calibration.** Gravimetric water content and bulk density
  at installation, and again on a wet and a dry visit, give each sensor its
  gain and offset.
- **Size the power for winter nights.** At Kowen 85 to 96% of short outages
  started overnight, and the whole site was silent from April to October 2025.
- **Check monthly.** Two of Kowen's eight probes returned nothing for years
  before anyone noticed. `pysoilwater.probes` and the checklist in
  [`docs/soil_sensors.md`](docs/soil_sensors.md) do the checks.

### Where to put them

Place sensors in pairs that test a prediction, not one per paddock.

1. **Above and below one contour line**, about 5 to 10 m on each side,
   installed before the line is dug and kept through at least one summer of
   storms afterwards. This is the direct test of the works. The Jacob's Creek
   headwaters, where the logs on contour shed no runoff in the 60 mm/h burst,
   is the obvious first line.
2. **Upper against lower slope** in the same farm part and cover. At Kowen,
   two probes 20 m apart on one slope differ by a factor of about two in
   seasonal range, so any comparison between treatments or farm parts has to
   hold slope position fixed.
3. **Tree litter against grass** on the same slope, for water repellency.
   After the 10 mm storm the soil under ribbon gum bark was dry while the
   grass took the rain.
4. **One station in each farm part** to span the soils: a Top farm valley
   (thick black topsoil), the Upper forest (rock near the surface; shallow
   single sensors only), the Northerly woodland (auger first: the post-hole
   digger stops on an older layer), and the flats by Eva's pond, the dieback
   reference, beside a piezometer.

Six stations cover the three pairs; adding the farm-part stations, some of
which can double as pair members, makes eight to ten. Keep each sensor in its
own 10 m model cell and away from tracks, the house pad, fill and the swale
itself, unless the swale is what is being measured.

The cleaned Kowen record is in [`data/kowen`](data/kowen/README.md), built by
`scripts/build_kowen_daily.py`. A `Sensor` class for TerraSim2, for
calibrating the model against probe networks such as OzNet, is in
[`contrib/terrasim2`](contrib/terrasim2/README.md).

## Pasture growth and harvest: DAESim2 coupling

[`contrib/daesim_pasture`](contrib/daesim_pasture/README.md) runs the
DAESim2-Plant model (Norton et al., commit `4aa6858`) as a perennial Monaro
pasture over a two-layer soil water bucket, with SILO weather for 2010–2024 at
Nimmitabel, Cooma and Bombala. Harvest rules cut at bolting, on cumulative
VPD stress, at a height ("3 beer cans down to 1"), on fixed dates, or take
only the cured dry matter late in summer. It answers two questions for this
package: how much biomass can come off each year for biochar before soil
carbon inputs fall too far, and whether defoliation in spring leaves more
water in the profile for summer or drains more summer rain below the grass
root zone to trees. Its first answers, in
[its report](contrib/daesim_pasture/REPORT.md): about 35–40% of above-ground
growth can be taken while keeping 70% of the uncut soil carbon input, and
on the intensive site, holding the sward at LAI 1 from October to January
leaves about 32 mm more plant available water on 1 February on average, and
drains 47 mm more below the root zone from December to March in years over
800 mm, but gains only about 3 mm in dry years. The model is uncalibrated for pasture and overpredicts yield, so the
results compare rules rather than predict tonnes.

## Status

Calibration is thin and the package says so in its docstrings. The repellency
`severity` is the least constrained parameter in the model and the most
consequential; water drop penetration time on field-moist samples under litter
and under adjacent grass, repeated through a drying cycle, is the measurement
that would fix it.

Ground cover type — tree litter, grass or bare ground — and its change through
time are not yet mapped; bare ground currently sits inside the non-tree share.
Sentinel-2 time series through PaddockTS (Burley et al. 2026) are the intended
source.

## Install

```bash
pip install -e ".[test]"          # the soil column
pip install -e ".[probes,test]"   # plus probe-export cleaning (needs pandas)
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
- Kravchenko, A.N. et al. (2017). Hotspots of soil N2O emission enhanced through water absorption by plant residue. *Nature Geoscience*. doi:10.1038/ngeo2963
- Razzaghi, F., Obour, P.B. & Arthur, E. (2020). Does biochar improve soil water retention? A systematic review and meta-analysis. *Geoderma*. doi:10.1016/j.geoderma.2019.114055
- Dexter, A.R. et al. (2008). Complexed organic matter controls soil physical properties. *Geoderma*. doi:10.1016/j.geoderma.2008.01.022
- Johannes, A. et al. (2017). Optimal organic carbon values for soil structure quality of arable soils. Does clay content matter? *Geoderma*. doi:10.1016/j.geoderma.2017.04.021
- Norton, A. et al. DAESim2-Plant: a daily ecosystem and crop simulation model. https://github.com/NortonAlex/DAESIM (commit 4aa6858)
- Lin, Y.-S. et al. (2015). Optimal stomatal behaviour around the world. *Nature Climate Change*. doi:10.1038/nclimate2550
- Bittelli, M., Campbell, G.S. & Tomei, F. (2015). *Soil Physics with Python*. Oxford University Press.
- Burley, J.T. et al. (2026). PaddockTS: paddock-level satellite time series analysis of agroecosystem dynamics. *EarthArXiv* preprint. https://eartharxiv.org/repository/view/14760/
- METER Group. *The researcher's complete guide to soil moisture* (air gaps from poor installation as the largest threat to accuracy). https://metergroup.com/education-guides/the-researchers-complete-guide-to-soil-moisture/
- METER Group. TEROS 21 soil water potential sensor, specifications. https://metergroup.com/products/teros-21/
- Acclima. True TDR-315N data sheet. https://acclima.com/tdr-315n-sdi-12-soil-moisture-sensor-data-sheet/
- Environmental Biophysics. *Capacitance vs. TDR: why it may be missing the point*, part 2 (field accuracy and installation in rocky soils). https://environmentalbiophysics.org/tdr-capacitance-missing-point-part-two/
- OzNet. *Soil moisture and meteorological observations from the Murrumbidgee catchment* (sensor layout 0–5, 0–30, 30–60 and 60–90 cm). https://www.oznet.org.au/documentation/Soil_Moisture_Meteorological_Observation_of_Murrumbidgee_Catchment.pdf
