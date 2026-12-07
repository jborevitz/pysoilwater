"""Rebuild data/kowen from the Kowen Forest gateway exports.

Usage, from the repo root:

    python scripts/build_kowen_daily.py path/to/exports/*.csv

The exports are the yearly downloads named
``Biochar__Basalt_Site_at_Kowen_Forest_ACT_1-1-YY_00-00_1_Year_*_v2.csv``.
Writes ``data/kowen/kowen_daily_observations.csv``,
``data/kowen/kowen_daily_weather.csv`` and
``data/kowen/kowen_cleaning_log.csv``.
"""

import sys
from pathlib import Path

import pandas as pd

from pysoilwater.probes import build_daily_observations

# Device names as the export spells them. High is near the road; Low is about
# 20 m down the rip line, a few metres lower. Probe length in cm.
KOWEN_PROBES = {
    "Kowen Low 90 cm Control": {"station": "Low_Control", "slope_position": "Low", "treatment": "Control", "probe_length_cm": 90},
    "Kowen Low 60 cm Biochar": {"station": "Low_Biochar", "slope_position": "Low", "treatment": "Biochar", "probe_length_cm": 60},
    "Kowen Low 90 cm Basalt": {"station": "Low_Basalt", "slope_position": "Low", "treatment": "Basalt", "probe_length_cm": 90},
    "Kowen 60 cm Low Biochar Basalt": {"station": "Low_BiocharBasalt", "slope_position": "Low", "treatment": "Biochar+Basalt", "probe_length_cm": 60},
    "Kowen High 90 cm Basalt": {"station": "High_Basalt", "slope_position": "High", "treatment": "Basalt", "probe_length_cm": 90},
    "Kowen High 60 cm Biochar Basalt": {"station": "High_BiocharBasalt", "slope_position": "High", "treatment": "Biochar+Basalt", "probe_length_cm": 60},
    "Kowen High 60 cm Control": {"station": "High_Control", "slope_position": "High", "treatment": "Control", "probe_length_cm": 60},
    "Kowen 90cm High Biochar": {"station": "High_Biochar", "slope_position": "High", "treatment": "Biochar", "probe_length_cm": 90},
}
SITE_LAT, SITE_LON = -35.290569, 149.288820


def main(paths: list[str]) -> None:
    out = Path(__file__).resolve().parents[1] / "data" / "kowen"
    out.mkdir(parents=True, exist_ok=True)
    daily, weather, log = build_daily_observations(sorted(paths), KOWEN_PROBES, "kowen", SITE_LAT, SITE_LON)
    daily.to_csv(out / "kowen_daily_observations.csv", index=False)
    weather.to_csv(out / "kowen_daily_weather.csv")
    pd.Series(log, name="value").to_csv(out / "kowen_cleaning_log.csv", index_label="item")
    print(f"{len(daily)} sensor-days from {daily.station.nunique()} probes, {daily.time.min()} to {daily.time.max()}")


if __name__ == "__main__":
    main(sys.argv[1:])
