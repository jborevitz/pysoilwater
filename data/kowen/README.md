# Kowen Forest biochar and basalt trial: cleaned daily soil moisture, 2023 to 2026

**Licence: not covered by the repository's MIT licence.** These are field
measurements from the Kowen Forest trial. Ask before reusing them outside
this project; the terms are set by the trial's owners.

Site: within about 300 m of -35.290569, 149.288820 (Kowen Forest, ACT).
Record: 2023-03-08 to 2026-12-03, rebuilt from the five yearly gateway
exports by `python scripts/build_kowen_daily.py <exports>` using
`pysoilwater.probes`. The 5-minute cleaned series is not committed (9 MB);
rebuild it from the exports if needed.

## Files

| File | What it holds |
|---|---|
| `kowen_daily_observations.csv` | 47,541 rows, one per probe, sensor and day. The first nine columns follow TerraSim2's compiled observation file (`site, station, lon, lat, time, depth_top_m, depth_bottom_m, vwc, n`), so it can go through TerraSim2's observation ingest; then `hours_covered, soil_temp_c, slope_position, treatment, probe_length_cm, export_label_cm, partial_day, quality`. `vwc` is m3/m3, `n` the 5-minute readings averaged. |
| `kowen_daily_weather.csv` | One row per calendar day, 1,368 days: hours of record, hours of rain record, daily rain, air temperature mean, min and max. |
| `kowen_cleaning_log.csv` | Counts of everything removed. |

## Probes

Sentek Drill & Drop TriSCAN probes, 60 cm (six sensors) or 90 cm (nine).
High is near the road; Low is about 20 m down the rip line, a few metres lower.

| Station | Slope position | Treatment | Probe | Days with data, of 1,367 |
|---|---|---|---|---|
| Low_Control | Low | Control | 90 cm | 82% |
| Low_Biochar | Low | Biochar | 60 cm | 82% |
| Low_Basalt | Low | Basalt | 90 cm | 77% |
| Low_BiocharBasalt | Low | Biochar+Basalt | 60 cm | 83% |
| High_Basalt | High | Basalt | 90 cm | 82% |
| High_BiocharBasalt | High | Biochar+Basalt | 60 cm | 52% |

Two probes never produced usable data and are dropped: High Control (60 cm)
and High Biochar (90 cm). There is therefore no High control, and each High
probe has a single Low partner.

## What was removed

| Step | Count |
|---|---|
| Rows before the first probe reading (2023-03-07 14:00) | 1,797 rows |
| Channel-shift rows (other variables written into the moisture columns) | 554 rows, 140 on kept probes and 414 on the dropped High Biochar |
| Isolated single-reading spikes | 51 readings |
| Soil temperatures outside -5 to 60 C | 7 readings |

The rules are in the docstring of `pysoilwater/probes.py`. Nothing is
interpolated. A daily value needs readings in 12 distinct hours; 10.9% of rows
have 12 to 19 and are flagged `partial_day`.

## Read before use

- **Depth assumes flush probes.** Label `L` cm becomes the band `L - 10` to
  `L` cm. No probe's top height has been measured in the field.
- **First sensors are `near_surface`.** Use them for the timing of wetting,
  not for levels. Low_Control's first sensor reads far below the sensor
  beneath it when wet and may be partly out of the ground.
- **Factory calibration only.** Read swings and timing with more confidence
  than absolute levels.
- **Rain is a lower bound.** The weather station first reported on
  2023-06-30 12:05; before that `rain_mm` is empty. Rain during outages is
  missing: 1,542 mm is recorded in total, but only 681 days have a full
  24 hours of rain record (`rain_complete_day`).
- **The longest outage** runs from 2025-04-28 to 2025-10-24, all of winter 2025.

See [`docs/soil_sensors.md`](../../docs/soil_sensors.md) for the sensor checks behind these flags.
