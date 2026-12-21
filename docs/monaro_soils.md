# Monaro soils, rocks and acidity

Maps of soil acidity, parent rock and regolith depth for the Monaro, built
from SLGA soil grids and NSW geological mapping, with a closer look at the
north-western edge of the Monaro basalt near Berridale. The box mapped is
148.55–149.75 °E, 35.75–37.10 °S (about 15,900 km² of land), on SLGA's
90 m grid.

**Acid** here means pH (CaCl₂) below **5.5**, our bicarbonate threshold,
averaged over 0–30 cm with each SLGA layer (0–5, 5–15, 15–30 cm) weighted by
its thickness.

## Geology

![Monaro geology](monaro/monaro_geology.png)

Basement rock from the NSW Seamless Geology (Lachlan Orogen layer, compiled
from 1:100k–1:250k sheets), grouped by each unit's dominant lithology. The
Cenozoic basalt, Cenozoic and Quaternary sediments, and the I-, I/S- and
S-type label of each granite come from the NSW 1:1.5M surface geology map,
laid over the basement.

- Granite underlies **44 %** of the box (7,031 km²), Ordovician–Silurian
  sandstone, shale and chert **37 %**, and Cenozoic basalt **11 %**.
- The large I-type granite in the east is the Bega Batholith. The I/S
  transitional granites around Berridale, Jindabyne, Dalgety and Avonside are
  the Berridale and Kosciuszko batholiths (Bullenbalong, Dalgety and
  Jindabyne suites), dated to about 436–412 million years ago.
- The basalt is the Monaro Volcanic Province, erupted from about 58 to 30
  million years ago. It is the dark-grey core from Cooma to Nimmitabel and
  Bombala.

## Acid granitic soils

![Acid granitic soils of the Monaro](monaro/monaro_acid_granitic_soils.png)

Granite in dark colours where the 0–30 cm pH is below 5.5 and pale where it is
5.5 or above; other rocks in greys without the pH split.

| Rock group | Area (km²) | Share of box | Area with pH < 5.5 | Median pH 0–30 cm |
|---|---|---|---|---|
| Granite, I-type | 3,990 | 25 % | 99 % | 4.66 |
| Granite, I/S transitional | 2,751 | 17 % | 89 % | 5.30 |
| Ordovician–Silurian sediments | 5,851 | 37 % | 98 % | 4.99 |
| Cenozoic basalt | 1,688 | 11 % | 55 % | 5.47 |

Acid granitic soils cover **6,700 km², 42 % of the box**. Almost all granite
soil is below pH 5.5; the I-type granites of the eastern fall are the most
acid. Only the basalt plains carry much soil at or above 5.5.

`monaro/monaro_acid_granitic_summary.csv` has every rock group with its area,
share below pH 5.5, and median pH, sand, radiometric potassium and regolith
depth.

## The north-western basalt edge near Berridale

![Berridale basalt edge](monaro/berridale_basalt_edge_zoom.png)

Window 148.68–149.15 °E, 36.15–36.52 °S, with 50 m contours, the basalt edge
outlined (a, c, d) and our quarry marked. Medians in bands of distance from
the mapped basalt edge:

| Distance from edge | Elevation (m) | pH 0–30 cm | Radiometric K (%) |
|---|---|---|---|
| 3–6 km inside basalt | 1,061 | 5.41 | 0.87 |
| 0–0.5 km inside | 922 | 5.52 | 1.13 |
| 0–0.5 km outside | 919 | 5.42 | 1.52 |
| 3–6 km outside | 1,004 | 5.30 | 2.24 |

The basalt edge sits low, at about 920 m, and the basalt rises to about
1,060 m inland, which fits flows that filled older valleys. Potassium climbs
from basalt to granite over a couple of kilometres either side of the edge,
which suggests mixed basalt–granite material near the margin.

**The quarry** (148.8472 °E, 36.3424 °S, 906 m) sits on mapped Ordovician
Abercrombie Formation sandstone, about 2 km from the nearest mapped basalt.
The material quarried from more than 10 m down is road-base quality and has
roughly 10 % calcium and 10 % magnesium, which is a basalt composition. Its
radiometric potassium (1.39 %) is between the basalt and the granite, so the
quarry looks like basalt, or basalt mixed with older rock, beyond the mapped
basalt edge.

## Regolith depth

![Monaro regolith depth](monaro/monaro_regolith_depth.png)

SLGA depth of regolith, the modelled depth from the surface to fresh rock, on
a log scale. The median is 1.86 m across the box, and 90 % of cells are
between 1.0 and 8.1 m. The quarry cell has 1.56 m, thinner than 82 % of the
Berridale window, which fits fresh rock close to the surface.

## Sites

`monaro/monaro_site_geology.csv` lists the mapped unit and SLGA values at each
site, with coordinates:

| Site | Mapped unit | Rock | pH 0–30 cm | Regolith (m) |
|---|---|---|---|---|
| Quarry | Abercrombie Formation (Ordovician) | sandstone | 5.38 | 1.56 |
| Avonside (approx.) | Bullenbalong Granodiorite | granodiorite | 5.21 | 5.80 |
| Berridale | Dalgety Granodiorite | granite | 5.71 | 15.53 |
| Jindabyne | Jindabyne Tonalite | tonalite | 5.96 | 2.50 |
| Dalgety | Dalgety Granodiorite | granite | 5.51 | 7.68 |
| Cooma | Cooma Granodiorite | granite | 5.97 | 6.76 |

The Avonside point is the centre of the four 2018 LiDAR tiles, not a surveyed
location.

## Files

- `monaro/monaro_acid_granitic_classes.tif`: 90 m GeoTIFF (EPSG:4326). Value =
  10 × rock group + 1 if pH < 5.5, or + 2 if not. Rock groups: 1 I-type
  granite, 2 I/S transitional granite, 3 S-type granite, 4 granite of no given
  type, 5 Ordovician–Silurian sediments, 6 metamorphic rocks, 7 Palaeozoic
  volcanics, 8 Cenozoic basalt, 9 Cenozoic and Quaternary sediments, 10 dykes,
  gabbro and other.

## Caveats

- SLGA values are 90 m model predictions, not measurements. Check a few
  field pH tests before relying on them for one paddock.
- The NSW geology is compiled at 1:100k–1:250k scale, and the basalt and
  granite types at 1:1.5M, so small basalt remnants (like the one at the
  quarry) and contacts within about 100 m are not resolved.
- SLGA's own lithology covariate (`PM_Lithol_Raster_from_Geol_SoilAtlas`) has
  no published legend. An earlier version of these maps read its classes as
  rock types, which mislabelled Ordovician sediments as granite. These maps
  use the NSW geology instead.

## Sources

- Soil and Landscape Grid of Australia (TERN and CSIRO, CC BY 4.0): pH
  (CaCl₂) v2, sand, clay, depth of regolith, depth of soil, and the 90 m
  covariates (3-second DEM, Geoscience Australia radiometric map 2019).
- Geological Survey of NSW: NSW Seamless Geology (Lachlan Orogen) and the NSW
  1:1.5M surface geology map, through the NSW Government map services.
