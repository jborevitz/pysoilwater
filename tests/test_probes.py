"""Tests for cleaning gateway probe exports.

Each test plants one defect seen in the Kowen exports into a small synthetic
export and checks it is removed, or that a good reading is not.
"""

import numpy as np
import pytest

pd = pytest.importorskip("pandas")

from pysoilwater.probes import (build_daily_observations, mask_channel_shifts,  # noqa: E402
                                mask_isolated_spikes, read_gateway_export,
                                summarise_daily)

DEVICE = "Test probe"
PROBES = {DEVICE: {"station": "P1", "slope_position": "Low"}}


def _write_export(path, times, moisture, temperature, ec, rain):
    """A two-sensor export in the gateway layout: labels 10 and 20 cm."""
    head = [
        ['"Test site"'], ['"1/1/24 00:00 : 1 Year"'],
        ["", "Gateway", "Gateway"] + [DEVICE] * 6,
        ["", "GroWeather", "GroWeather"] + ["Drill & Drop"] * 6,
        ["", "", ""] + ["Port 1"] * 6,
        ["Date & Time", "Temp - \u00b0C", "Rain - mm",
         "Soil Moisture 10 cm - %", "Soil Moisture 20 cm - %",
         "EC 10 cm - VIC", "EC 20 cm - VIC",
         "Soil Temperature 10 cm - \u00b0C", "Soil Temperature 20 cm - \u00b0C"],
    ]
    with open(path, "w", encoding="latin-1") as fh:
        for row in head:
            fh.write(",".join(f'"{c}"' if not c.startswith('"') else c for c in row) + "\n")
        for i, t in enumerate(times):
            vals = [12.0, rain[i], moisture[i, 0], moisture[i, 1], ec[i, 0], ec[i, 1], temperature[i, 0], temperature[i, 1]]
            cells = ["--" if not np.isfinite(v) else f"{v:.2f}" for v in vals]
            fh.write(",".join(f'"{c}"' for c in [t.strftime("%-d/%-m/%y %H:%M")] + cells) + "\n")
    return path


def _series(n=2 * 288, start="2024-03-01"):
    times = pd.date_range(start, periods=n, freq="5min")
    moisture = np.column_stack([np.linspace(20, 18, n), np.linspace(25, 24, n)])
    temperature = np.column_stack([15 + 5 * np.sin(np.arange(n) / 288 * 2 * np.pi), np.full(n, 14.0)])
    ec = np.full((n, 2), 1300.0)
    rain = np.zeros(n)
    return times, moisture, temperature, ec, rain


def test_reads_layout_and_labels(tmp_path):
    times, m, t, e, r = _series()
    columns, data = read_gateway_export(_write_export(tmp_path / "a.csv", times, m, t, e, r))
    assert len(data) == len(times) and data.index[0] == times[0]
    assert set(columns.device) >= {"Gateway", DEVICE}


def test_spike_is_removed_and_smooth_change_is_kept():
    s = pd.DataFrame({10: [20.0, 20.1, 27.0, 20.2, 20.3, 23.0, 26.0, 29.0]})
    spikes = mask_isolated_spikes(s)
    assert spikes[10].tolist() == [False, False, True, False, False, False, False, False]


def test_channel_shift_rows_are_found():
    idx = pd.date_range("2024-03-01", periods=200, freq="5min")
    m = pd.DataFrame({10: np.full(200, 20.0), 20: np.full(200, 25.0)}, index=idx)
    t = pd.DataFrame({10: np.full(200, 15.0), 20: np.full(200, 14.0)}, index=idx)
    e = pd.DataFrame({10: np.full(200, 1300.0), 20: np.full(200, 1300.0)}, index=idx)
    m.iloc[50] = [1250.0, 1300.0]                      # EC values written into moisture
    e.iloc[60] = [19.0, 20.0]                          # temperature values written into EC
    m.iloc[70:76] = t.iloc[70:76].values               # temperature written into moisture
    bad = mask_channel_shifts(m, t, e)
    assert bad.iloc[50] and bad.iloc[60] and bad.iloc[70:76].all()
    assert int(bad.sum()) == 8


def test_daily_needs_enough_hours():
    idx = pd.date_range("2024-03-01", periods=288, freq="5min")
    s = pd.Series(20.0, index=idx)
    s[idx.hour >= 11] = np.nan                         # only 11 hours on the day
    assert summarise_daily(s).empty
    s[idx.hour == 11] = 21.0
    day = summarise_daily(s)
    assert len(day) == 1 and day.hours_covered.iloc[0] == 12


def test_build_daily_end_to_end(tmp_path):
    times, m, t, e, r = _series()
    m[100] = [40.0, 25.0]                              # a single-reading spike on the 10 cm sensor
    m[200] = [1250.0, 1250.0]                          # a channel shift
    r[150] = 2.0
    first = _write_export(tmp_path / "a.csv", times[:400], m[:400], t[:400], e[:400], r[:400])
    second = _write_export(tmp_path / "b.csv", times[350:], m[350:], t[350:], e[350:], r[350:])
    daily, weather, log = build_daily_observations([first, second], PROBES, "test", -35.0, 149.0, min_rows=10)
    assert log["isolated_single_reading_spikes_masked"] == 1 and log["channel_shift_rows_masked"] == 1
    assert set(daily.export_label_cm) == {10, 20} and len(daily) == 4
    shallow = daily[daily.export_label_cm == 10].iloc[0]
    assert shallow.quality == "near_surface" and shallow.depth_top_m == 0.0 and shallow.depth_bottom_m == 0.1
    assert daily.vwc.max() < 0.3, "the spike and the shifted row do not reach the daily means"
    assert (daily.slope_position == "Low").all() and (daily.station == "P1").all()
    assert weather.rain_mm.sum() == pytest.approx(2.0) and weather.rain_complete_day.all()


def test_unusable_probe_is_dropped(tmp_path):
    times, m, t, e, r = _series()
    path = _write_export(tmp_path / "a.csv", times, m, t, e, r)
    with pytest.raises(ValueError):
        build_daily_observations([path], PROBES, "test", -35.0, 149.0, min_rows=10_000)
