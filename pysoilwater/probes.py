"""Cleaning multi-depth soil moisture probe exports into daily observations.

Field probes do not deliver soil water content; they deliver a logger's
export, with outages, readings landed in the wrong columns, single-reading
spikes, sensors sitting at the surface, and depth labels that describe the
probe rather than the soil. This module turns one or more gateway exports
into two tidy daily tables, a sensor-by-day table of volumetric water
content in the column layout of TerraSim2's compiled observation file, and
a day table of rain and air temperature, and reports what it removed.

It was written for the Davis-style gateway exports of Sentek Drill & Drop
probes at the Kowen Forest biochar and basalt trial (``data/kowen``), and
reads any export in that layout: two title lines, then four header rows
(device, sensor, port, variable), then one row per logging interval with
``--`` for missing.

The rules, in order:

1. Per export file and probe, a timestamp is dropped across the whole probe
   when any moisture is above 100 or below 0, any electrical conductivity is
   below 500, or every moisture equals the soil temperature (within 0.6)
   while at least half the sensors depart by more than 2 points from their
   6-hour running median. These are channel shifts: values of the wrong
   variable written into the moisture columns.
2. Files are joined; a repeated timestamp keeps its first occurrence.
3. Rows before the first reading of any kept probe are dropped.
4. A single reading that departs by more than 3 points from both
   neighbours, while the neighbours agree within 1.5, is dropped.
5. Soil temperatures outside -5 to 60 C are dropped.
6. A daily value needs readings in at least 12 distinct hours of the day;
   days with fewer than 20 are kept and flagged ``partial_day``.

Nothing is interpolated. Depth is taken from the export's label: label
``L`` cm becomes the band ``L - 10`` to ``L`` cm, which assumes the probe top
is flush with the ground. Sentek centres each sensor 5 cm above its label,
so the band is centred on the sensor. Sensors labelled 10 cm are flagged
``near_surface``: at Kowen five of six swing in temperature as much as the
air, so they are read for timing, not level.

Requires pandas, installed with ``pip install -e ".[probes]"``.
"""

from __future__ import annotations

import csv
import math
import re
from pathlib import Path

import numpy as np

try:
    import pandas as pd
except ImportError as err:  # pragma: no cover
    raise ImportError("pysoilwater.probes needs pandas: pip install -e \".[probes]\"") from err

__all__ = [
    "read_gateway_export",
    "get_probe_variable",
    "mask_channel_shifts",
    "mask_isolated_spikes",
    "summarise_daily",
    "build_daily_observations",
]

TIME_FORMAT = "%d/%m/%y %H:%M"
VARIABLES = {"vwc": "Soil Moisture", "soiltemp": "Soil Temperature", "ec": "EC"}


def read_gateway_export(path):
    """Read one gateway export into its column descriptions and its readings.

    Parameters
    ----------
    path:
        The exported CSV: two title lines, four header rows (device, sensor,
        port, variable), then one row per logging interval.

    Returns
    -------
    columns:
        DataFrame with ``device``, ``sensor``, ``port`` and ``variable`` per
        data column, indexed by column position (the timestamp is 0).
    data:
        DataFrame of the readings as text, indexed by timestamp, sorted, a
        repeated timestamp keeping its first row.
    """
    with open(path, newline="", encoding="latin-1") as fh:
        reader = csv.reader(fh)
        head = [next(reader) for _ in range(6)]
    columns = pd.DataFrame({"device": [h.strip() for h in head[2]], "sensor": head[3], "port": head[4], "variable": head[5]})
    data = pd.read_csv(path, skiprows=6, header=None, encoding="latin-1", na_values=["--", ""], low_memory=False).iloc[:, : len(columns)]
    data.index = pd.to_datetime(data[0], format=TIME_FORMAT)
    data = data.drop(columns=0)
    data = data[~data.index.duplicated()].sort_index()
    data.index.name = "time"
    return columns, data


def get_probe_variable(columns, data, device, variable):
    """One probe's readings of one variable, one column per sensor.

    Parameters
    ----------
    columns, data:
        As returned by :func:`read_gateway_export`.
    device:
        The probe's device name as the export spells it.
    variable:
        ``"Soil Moisture"`` (percent by volume), ``"Soil Temperature"``
        (deg C) or ``"EC"``.

    Returns
    -------
    DataFrame indexed by time, columns the export's depth labels in cm.
    """
    pick = columns[(columns.device == device) & columns.variable.str.startswith(variable)]
    out = data[pick.index].apply(pd.to_numeric, errors="coerce")
    out.columns = [int(re.search(r"(\d+) cm", v).group(1)) for v in pick.variable]
    return out


def mask_channel_shifts(moisture, temperature, ec, window="6h", depart=2.0, match=0.6):
    """Timestamps at which a probe wrote the wrong variable into its moisture columns.

    Parameters
    ----------
    moisture, temperature, ec:
        One probe's readings, as from :func:`get_probe_variable`, same index
        and depth labels.
    window:
        Running window for the median a shifted row must depart from.
    depart:
        Points a sensor must move from that median to count as departing.
    match:
        Largest gap, deg C against percent, for moisture to read as a copy
        of the temperature.

    Returns
    -------
    Boolean Series on the index, True where the row should be dropped.
    """
    impossible = moisture.gt(100).any(axis=1) | moisture.lt(0).any(axis=1)
    ec_low = ec.lt(500).any(axis=1)
    base = moisture.where(~(impossible | ec_low)).rolling(window, center=True, min_periods=12).median()
    departs = ((moisture - base).abs() > depart).sum(axis=1) >= int(math.ceil(moisture.shape[1] / 2))
    copied = ((moisture - temperature).abs() < match).all(axis=1) & moisture.notna().all(axis=1) & departs
    return impossible | ec_low | copied


def mask_isolated_spikes(readings, jump=3.0, agree=1.5):
    """Single readings that leave a smooth series and return to it.

    A reading is a spike when it differs by more than ``jump`` from both
    neighbours while the neighbours agree within ``agree``. A missing
    neighbour is replaced by the one beyond it.

    Parameters
    ----------
    readings:
        DataFrame or Series in percentage points, one column per sensor.

    Returns
    -------
    Boolean frame of the input's shape, True at spikes.
    """
    before = readings.shift(1).fillna(readings.shift(2))
    after = readings.shift(-1).fillna(readings.shift(-2))
    return ((readings - before).abs() > jump) & ((readings - after).abs() > jump) & ((before - after).abs() < agree)


def summarise_daily(series, min_hours=12):
    """Daily mean of a series, with how many readings and hours stand behind it.

    Parameters
    ----------
    series:
        One sensor's readings indexed by time.
    min_hours:
        Distinct clock hours with a reading a day needs to be kept.

    Returns
    -------
    DataFrame indexed by day with ``mean``, ``n`` (readings) and
    ``hours_covered``.
    """
    day = series.index.normalize()
    ok = series.notna()
    hours = ok.groupby([day, series.index.hour]).any().groupby(level=0).sum()
    out = pd.DataFrame({"mean": series.groupby(day).mean(), "n": ok.groupby(day).sum()})
    out["hours_covered"] = hours.reindex(out.index).values
    return out[out.hours_covered >= min_hours]


def build_daily_observations(paths, probes, site, lat, lon, min_rows=5000, min_hours=12, partial_hours=20):
    """Daily sensor and weather tables from one or more gateway exports.

    Parameters
    ----------
    paths:
        Export files, any order; later files do not overwrite a timestamp an
        earlier one already holds.
    probes:
        Mapping from the export's device name to a dict with at least
        ``station``; any other keys (``slope_position``, ``treatment``) are
        copied into every row of that probe. The mapping's order is the
        output's order.
    site, lat, lon:
        Written into every row; lat and lon in decimal degrees, EPSG:4326.
    min_rows:
        A probe with fewer kept readings than this is dropped as unusable.
    min_hours, partial_hours:
        Hours a day needs to be kept, and below which it is flagged partial.

    Returns
    -------
    daily:
        One row per probe, sensor and day: ``site, station, lon, lat, time,
        depth_top_m, depth_bottom_m, vwc`` (m3 m-3), ``n, hours_covered,
        soil_temp_c``, the probe's extra keys, ``export_label_cm,
        partial_day, quality``.
    weather:
        One row per calendar day: ``record_hours, rain_hours_recorded,
        rain_complete_day, rain_mm, air_temp_mean_c, air_temp_min_c,
        air_temp_max_c``.
    log:
        Dict of counts of what was removed.
    """
    log = {"source_rows_read": 0, "channel_shift_rows_masked": 0}
    pieces = {name: [] for name in ("vwc", "soiltemp", "rain", "air")}
    for path in paths:
        columns, data = read_gateway_export(path)
        log["source_rows_read"] += len(data)
        gateway = columns[columns.device == "Gateway"]
        weather = data[gateway.index]
        weather.columns = gateway.variable.values
        pieces["rain"].append(pd.to_numeric(weather["Rain - mm"], errors="coerce"))
        pieces["air"].append(pd.to_numeric(weather[[c for c in weather.columns if c.startswith("Temp -")][0]], errors="coerce"))
        per_file = {}
        for device in probes:
            vwc, temp, ec = (get_probe_variable(columns, data, device, VARIABLES[k]) for k in ("vwc", "soiltemp", "ec"))
            if vwc.notna().any().any():
                bad = mask_channel_shifts(vwc, temp, ec)
                log["channel_shift_rows_masked"] += int(bad.sum())
                vwc, temp = vwc.mask(bad, axis=0), temp.mask(bad, axis=0)
            per_file[device] = (vwc, temp)
        pieces["vwc"].append({d: v for d, (v, _) in per_file.items()})
        pieces["soiltemp"].append({d: t for d, (_, t) in per_file.items()})

    def join(frames):
        out = pd.concat(frames)
        return out[~out.index.duplicated(keep="first")].sort_index()

    rain, air = join(pieces["rain"]), join(pieces["air"])
    vwc = {d: join([p[d] for p in pieces["vwc"]]).astype("float32") for d in probes}
    temp = {d: join([p[d] for p in pieces["soiltemp"]]).astype("float32") for d in probes}
    kept = [d for d in probes if int(vwc[d].notna().any(axis=1).sum()) > min_rows]
    if not kept:
        raise ValueError(f"no probe has more than {min_rows} readings")
    log["probes_dropped_never_usable"] = len(probes) - len(kept)
    start = min(vwc[d].dropna(how="all").index.min() for d in kept)
    log["rows_before_first_probe_reading_dropped"] = int((rain.index < start).sum())
    index = rain.index[rain.index >= start]
    log["isolated_single_reading_spikes_masked"] = 0
    log["soil_temperature_out_of_range_masked"] = 0
    wide = {"rain_mm": rain.reindex(index).astype("float32"), "air_temp_c": air.reindex(index).astype("float32")}
    for d in kept:
        v, t = vwc[d][vwc[d].index >= start], temp[d][temp[d].index >= start]
        spikes = mask_isolated_spikes(v)
        log["isolated_single_reading_spikes_masked"] += int(spikes.sum().sum())
        hot = (t < -5) | (t > 60)
        log["soil_temperature_out_of_range_masked"] += int(hot.sum().sum())
        v, t = v.mask(spikes), t.mask(hot)
        for label in v.columns:
            wide[(d, "vwc", label)] = v[label].reindex(index).astype("float32")
            wide[(d, "soiltemp", label)] = t[label].reindex(index).astype("float32")
    wide = pd.DataFrame(wide, index=index)
    sensor_cols = [c for c in wide.columns if isinstance(c, tuple)]
    wide = wide[wide[sensor_cols].notna().any(axis=1) | wide[["rain_mm", "air_temp_c"]].notna().any(axis=1)]
    log["weather_station_first_reading"] = str(air.dropna().index.min())

    rows = []
    for d in kept:
        meta = {k: v for k, v in probes[d].items() if k != "station"}
        labels = sorted({c[2] for c in sensor_cols if c[0] == d})
        for label in labels:
            day = summarise_daily(wide[(d, "vwc", label)], min_hours)
            soil_t = wide[(d, "soiltemp", label)].groupby(wide.index.normalize()).mean().reindex(day.index)
            frame = pd.DataFrame({
                "site": site, "station": probes[d]["station"], "lon": lon, "lat": lat,
                "time": day.index.strftime("%Y-%m-%d"),
                "depth_top_m": (label - 10) / 100, "depth_bottom_m": label / 100,
                "vwc": (day["mean"] / 100).astype("float64").round(4).values,
                "n": day["n"].astype(int).values, "hours_covered": day["hours_covered"].astype(int).values,
                "soil_temp_c": soil_t.astype("float64").round(2).values,
            })
            for k, v in meta.items():
                frame[k] = v
            frame["export_label_cm"] = label
            frame["partial_day"] = frame.hours_covered < partial_hours
            frame["quality"] = "near_surface" if label == 10 else "ok"
            rows.append(frame)
    daily = pd.concat(rows, ignore_index=True)

    day = wide.index.normalize()
    record_hours = pd.Series(1, index=wide.index).groupby([day, wide.index.hour]).any().groupby(level=0).sum()
    rain_hours = wide.rain_mm.notna().groupby([day, wide.index.hour]).any().groupby(level=0).sum()
    weather = pd.DataFrame({
        "record_hours": record_hours,
        "rain_hours_recorded": rain_hours,
        "rain_mm": wide.rain_mm.groupby(day).sum(min_count=1),
        "air_temp_mean_c": wide.air_temp_c.groupby(day).mean(),
        "air_temp_min_c": wide.air_temp_c.groupby(day).min(),
        "air_temp_max_c": wide.air_temp_c.groupby(day).max(),
    })
    weather.loc[weather.record_hours < min_hours, "air_temp_mean_c"] = np.nan
    weather["rain_complete_day"] = weather.rain_hours_recorded >= 24
    weather = weather.reindex(pd.date_range(weather.index.min(), weather.index.max(), freq="D"))
    for c in ("record_hours", "rain_hours_recorded"):
        weather[c] = weather[c].fillna(0).astype(int)
    weather["rain_complete_day"] = weather.rain_complete_day.eq(True)
    for c, digits in (("air_temp_mean_c", 2), ("air_temp_min_c", 1), ("air_temp_max_c", 1), ("rain_mm", 1)):
        weather[c] = weather[c].astype("float64").round(digits)
    weather.index.name = "date"
    weather = weather[["record_hours", "rain_hours_recorded", "rain_complete_day", "rain_mm", "air_temp_mean_c", "air_temp_min_c", "air_temp_max_c"]]
    return daily, weather, log
