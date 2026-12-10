"""AEMO's INT139a (Victoria's daily zonal heating values) into plans/AU/Gas/heating_values.json."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import fetch_heating_values as fhv  # noqa: E402

# The report's layout (checked 2026-12-11, int139a_v4_daily_zonal_heating_1.csv), a few hand-written rows
REPORT = """gas_date,hv_zone,hv_zone_desc,heating_value,current_date
09 Dec 2026,441,VIC Ballarat,38.88,10 Dec 2026 09:30:51
08 Dec 2026,441,VIC Ballarat,38.86,10 Dec 2026 09:30:51
09 Dec 2026,21,On Site Hv,38.09,10 Dec 2026 09:30:51
09 Dec 2026,523,VIC Wollert CS Fuel Gas,38.50,10 Dec 2026 09:30:51
"""


def test_parse():
    zones = fhv.parse(REPORT)
    assert zones["441"] == {"name": "Ballarat", "household": True,
                            "values": {"2026-12-09": 38.88, "2026-12-08": 38.86}}
    assert zones["21"]["household"] is False and zones["523"]["household"] is False  # plant, not homes


def test_a_changed_layout_or_odd_value_writes_nothing():
    with pytest.raises(fhv.ReportError):
        fhv.parse("date,zone,value\n09 Dec 2026,441,38.8\n")
    with pytest.raises(fhv.ReportError):
        fhv.parse(REPORT.replace("38.88", "3888"))  # not a believable MJ/m³


def test_merge_keeps_older_days_and_the_reports_win():
    old = {"441": {"name": "Ballarat", "household": True,
                   "values": {"2026-07-01": 38.0, "2026-11-01": 38.5, "2026-12-08": 1.0}}}
    merged = fhv.merge(old, fhv.parse(REPORT), date(2026, 12, 10))
    assert merged["441"]["values"] == {"2026-11-01": 38.5, "2026-12-08": 38.86, "2026-12-09": 38.88}  # July aged out


def test_report_name_in_the_listing():
    listing = '<a href="/Reports/Current/VicGas/INT139A_V4_DAILY_ZONAL_HEATING_1.CSV">x</a>'
    assert fhv.REPORT.findall(listing) == ["INT139A_V4_DAILY_ZONAL_HEATING_1.CSV"]
