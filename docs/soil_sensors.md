# Field soil moisture sensors: issues found, and what they mean for validation

Notes from checking two sets of real sensor data in December 2026: the
Kowen Forest biochar and basalt trial (`data/kowen`), and the dense-site
loggers TerraSim2 validates against (Llara, MRI, SASMAS Stanley). The model
is only as verified as the data it is scored against, and both sets need
cleaning and adjusting before they can carry a score.

## 1. Kowen Forest probes

Eight Sentek Drill & Drop probes at 5-minute logging, 2023 to 2026, two
slope positions about 20 m apart. Cleaned daily data and the rules are in
[`data/kowen`](../data/kowen/README.md).

![Kowen 2023 to 2026: daily rain, then daily soil moisture for the six probes with data](kowen_soil_moisture_overview_2023_2026.png)

### Gaps

- Two of eight probes never produced usable data (High Control, High Biochar).
  It went unnoticed for years, so there is no control at the High position.
- All of winter 2025 is missing: the whole site stopped from 2025-04-28 to
  2025-10-24.
- Short outages are overnight. In 2025, 96% of 132 short outages started
  between 18:00 and 06:00 and all ended in the morning; in 2026, 85% of 258.
  That pattern points to gateway power.
- The weather station's first reading is on 2023-06-30, four months after
  the probes started, and rain that falls during an outage is lost.

### Bad readings

- **Channel shifts:** 554 timestamps where the moisture columns hold
  electrical conductivity or temperature values, 414 of them on the dead
  High Biochar probe. A test that only asks whether moisture equals
  temperature gives false positives in summer, when both sit near 20 to 27,
  so the rule also requires a break from the surrounding readings.
- **Single-reading spikes:** 51 readings.

### Are the shallow sensors in the ground?

The export labels sensors 10, 20, 30 ... cm. Sentek places the first sensor
centre 5 cm below the probe top, so on a flush probe each centre sits 5 cm
above its label.

Two tests on each probe's first sensor:

- **Temperature.** Fit the 24-hour cycle on each complete day and compare its
  amplitude with the air's. In January to April 2025, five of six first
  sensors swung 0.73 to 1.19 times the air; High Biochar+Basalt swung 0.29
  times, so it is seated deeper or covered. From the second sensor down every
  probe behaves as buried, with amplitude and timing agreeing on a damping
  depth of about 10 to 15 cm. Temperature alone cannot tell a sensor 5 cm
  under bare, sunlit soil from one partly exposed.
- **Moisture.** Divide the first sensor's reading by the second's when the
  second is in its wettest tenth. Low Control's ratio was 0.77 in 2023,
  0.65 in 2024, 0.40 in 2025 and 0.60 in 2026, against 0.65 to 1.18 for the
  other probes across years. In 2025 it rose by a median of only 1.6 points
  after rain of 8 mm or more. It may be partly out of the ground; check its
  seating on site.

![Left: first-sensor temperature swing relative to air. Right: first-sensor moisture relative to the second sensor when wet (2025)](kowen_first_sensor_burial_check.png)

### Slope position shows as range, not level

Water stored between 10 and 60 cm (sensors labelled 20 to 60), on days both
probes of a pair report:

| Pair | High range (5th to 95th percentile) | Low range | Days | Standard deviation ratio, High over Low |
|---|---|---|---|---|
| Basalt | 121 mm | 55 mm | 1,051 | 2.04 |
| Biochar+Basalt | 71 mm | 37 mm | 717 | 1.85 |

In the Basalt pair the order flips with wetness. Split the days into thirds
by how wet the Low probes are: High holds 16 mm less than Low in the driest
third and 11 mm more in the wettest. By season, Low holds 13 mm more in
summer (December to February) and 10 mm less in winter (June to August).
The High Biochar+Basalt probe reads wetter than its Low partner in all three
thirds.

![Water stored between 10 and 60 cm, High (near the road) against Low (20 m down the rip line)](kowen_slope_position_storage.png)

Two probes 20 m apart on one slope differ by a factor of about two in
seasonal range. Any treatment comparison has to hold slope position fixed,
and at Kowen it cannot, because each High probe has one Low partner.

The High Basalt sensor at the 20 cm label sat at or above 40% in six
episodes (68 days). Three began with little or no rain recorded, but each
fell where the rain record is incomplete (gauge not yet running in May 2023;
2 to 16 hours of record a day on 5 to 8 June 2024; 7 to 8 hours on 2 to
3 October 2026). Whether the High position takes water off the road cannot
be decided from these data.

## 2. The dense-site loggers TerraSim2 scores against

Daily values per logger and depth, as committed under TerraSim2's
`data/dev_sites/{site}/observations/`. The compiled file is already daily;
the loggers behind it recorded every 30 minutes at MRI and every 20 minutes
at SASMAS (inferred from the readings averaged per day). Llara's interval is
not recorded.

| Measure (daily data) | Llara 30 / 90 cm | MRI 30 / 80 cm | Kowen 30 / 90 cm labels |
|---|---|---|---|
| Loggers | 32 / 32 | 18 / 14 | 6 / 3 |
| Spread between loggers on one day, after scaling each to its own 5th to 95th percentile (points) | 9.9 / 7.0 | 5.0 / 3.3 | 1.3 / 0.7 |
| Median correlation between loggers' daily series | 0.50 / 0.31 | 0.77 / 0.63 | 0.85 / 0.91 |
| Day-to-day jumps over 8 points | 440 / 116 | 226 / 22 | 8 / 0 |

Kowen's six probes sit within a few tens of metres, so part of their
agreement is the site, not the sensors. Even so, Llara's loggers need a
per-logger offset removed before their levels mean anything. TerraSim2's own
site notes (`data/dense_sites.md`) record 14 of 32 reading above SLGA's
porosity at their wet end and 20 below 0.10 at their dry end.

### Depth

- **TerraSim2 compares every observation with its 0 to 0.3 m store.**
  `pair_run_with_observations` reads the run at an observation's cell and
  date and ignores `depth_top` and `depth_bottom`. Only 23% of Llara's and
  37% of MRI's observations come from sensors ending at or above 0.35 m, so
  most of what is scored is deeper sensors against the shallow value.
- **Some deep sensors sit below SLGA's soil.** At MRI, SLGA's depth of soil
  is under 0.85 m at 9 of the 14 loggers with an 80 cm sensor. Those sensors
  are in weathered material, not in the soil the model holds.

## 3. What this means for scoring the model

1. Score against sensors inside the model's root depth only. Keep deeper
   sensors as a check on whether and when water reaches depth, not as a
   number in the score.
2. Remove each sensor's own offset before comparing levels, or score on
   quantities that ignore it: correlation, and RMSE after removing the bias.
   Raw bias and RMSE mostly measure calibration error.
3. Put both sides on one scale. `contrib/terrasim2` holds a `Sensor` class
   for TerraSim2 that carries each sensor's depth, probe-top height,
   position and correction, and expresses its readings as a fraction of the
   plant-available band over its own depth: 0 at wilting point, 1 at field
   capacity, the same scale as a run's `moisture / capacity`.
4. Fix sensor corrections from independent evidence (gravimetric cores,
   each sensor's dry end) before fitting model parameters. Fitted together,
   a free gain and offset per sensor can absorb model error.

## 4. Checklist for any new probe data

- Does every probe report? Count rows per probe per month.
- Do outages cluster at night (power) or at random (radio)?
- Is the first sensor in the ground? Compare its daily temperature swing with
  the air's, and its wet reading with the sensor below.
- Are there readings above porosity or below zero, values of another variable
  in the moisture columns, or single-reading spikes?
- Did the rain gauge run from the start, and how many days have a full
  24 hours of rain record?
- Where does each sensor sit relative to the soil's depth?
