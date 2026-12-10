"""scripts/check_cdr_conversion.py with canned responses (no network)."""

from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_cdr_conversion as chk  # noqa: E402
from test_importer_cdr import SOLARMAX  # noqa: E402

from engine.importers.cdr import convert  # noqa: E402

LIBRARY_FILE = Path(__file__).resolve().parent / "fixtures" / "solarmax.json"  # as checked on a bill


def library_solarmax():
    return json.loads(LIBRARY_FILE.read_text(encoding="utf-8"))


def test_pick_plans_mixes_customer_types():
    plans = [
        {"planId": "r1", "fuelType": "ELECTRICITY", "customerType": "RESIDENTIAL", "lastUpdated": "2026-01-01"},
        {"planId": "r2", "fuelType": "DUAL", "customerType": "RESIDENTIAL", "lastUpdated": "2026-03-01"},
        {"planId": "g", "fuelType": "GAS", "customerType": "RESIDENTIAL", "lastUpdated": "2026-09-01"},
        {"planId": "b1", "fuelType": "ELECTRICITY", "customerType": "BUSINESS", "lastUpdated": "2026-02-01"},
    ]
    assert [p["planId"] for p in chk.pick_plans(plans, 3)] == ["r2", "b1", "r1"]


def test_reason_key_groups_reasons():
    assert chk.reason_key("CovaU X (ID@EME): unknown distributor 'Foo'") == "unknown distributor …"


def test_check(tmp_path, monkeypatch):
    monkeypatch.setattr(chk.eme, "fallback_brands", lambda: [
        {"name": "CovaU", "uri": "https://cdr.energymadeeasy.gov.au/covau", "brand": "covau"},
    ])
    flexible = copy.deepcopy(SOLARMAX)
    flexible["data"]["planId"] = "FLEX@EME"
    flexible["data"]["electricityContract"]["pricingModel"] = "FLEXIBLE"
    details = {"COV1117612MRE3@EME": SOLARMAX, "FLEX@EME": flexible}

    def fetch(url, headers):
        if url.endswith("page=1"):
            assert headers == {"x-v": "1"}
            return {"data": {"plans": [
                {"planId": pid, "fuelType": "ELECTRICITY", "customerType": "RESIDENTIAL", "displayName": pid}
                for pid in details
            ]}}
        assert headers == {"x-v": "3"}
        return details[url.rsplit("/", 1)[1]]

    report = chk.check(fetch, tmp_path, per_path=3, today=date(2026, 11, 20), pause=0, log=lambda *_: None,
                       library={})
    assert report["plans_tried"] == 2
    assert report["outcomes"] == {"converted": 1, "skipped": 1}
    assert report["reasons"] == {"skipped: FLEXIBLE pricing can't be expressed as fixed rates": 1}
    assert report["time_zones"] == {"LOCAL": 2}
    saved = json.loads((tmp_path / "samples" / "covau" / "COV1117612MRE3@EME.json").read_text())
    assert saved == SOLARMAX
    assert (tmp_path / "report.json").exists()


def test_base_id():
    assert chk.base_id("COV1117612MRE3@EME") == "COV1117612MRE3"
    assert chk.base_id("PLAIN") == "PLAIN"


def test_converted_solarmax_agrees_with_the_library():
    converted = convert(SOLARMAX, date(2026, 11, 20)).plans[0]
    assert chk.compare_plans(library_solarmax(), converted, date(2026, 11, 20)) == []


def test_differences_are_reported():
    detail = copy.deepcopy(SOLARMAX)
    peak = detail["data"]["electricityContract"]["tariffPeriod"][0]["timeOfUseRates"][3]
    peak["rates"] = [{"unitPrice": "0.5"}]  # 0.55 with GST, library has 0.45331
    converted = convert(detail, date(2026, 11, 20)).plans[0]
    diffs = chk.compare_plans(library_solarmax(), converted, date(2026, 11, 20))
    assert diffs and all("import" in d and "15:00-21:00" in d and "library 0.45331 vs converted 0.55" in d
                         for d in diffs)
    # One line per day (4) x (nothing used, caps used): the 12 half hours of peak are merged
    assert len(diffs) == 4 * 2
    assert diffs[0] == "import Wed 06 Jan 15:00-21:00: library 0.45331 vs converted 0.55"


def test_covau_stated_aest_now_agrees_with_the_library():
    detail = copy.deepcopy(SOLARMAX)
    detail["data"]["electricityContract"]["timeZone"] = "AEST"  # as in its Energy Made Easy data
    converted = convert(detail, date(2026, 11, 20)).plans[0]
    assert chk.compare_plans(library_solarmax(), converted, date(2026, 11, 20)) == []


def test_covau_feed_in_as_published_agrees_with_the_library():
    # Energy Made Easy splits SolarMax's feed-in over three entries; combined they price like the library plan
    from test_importer_cdr import fit_entry

    detail = copy.deepcopy(SOLARMAX)
    detail["data"]["electricityContract"]["timeZone"] = "AEST"  # as published; CovaU bills on local time
    detail["data"]["electricityContract"]["solarFeedInTariff"] = [
        fit_entry("0.05", times=[("21:00", "17:59")], kind="OFF_PEAK"),
        fit_entry("0.05", times=[("18:00", "20:59")]),
        fit_entry("0.15", volume=30, times=[("18:00", "20:59")]),
    ]
    converted = convert(detail, date(2026, 11, 20)).plans[0]
    assert chk.compare_plans(library_solarmax(), converted, date(2026, 11, 20)) == []


def test_daylight_saving_shift_shows_as_ranges():
    detail = copy.deepcopy(SOLARMAX)
    detail["data"]["electricityContract"]["timeZone"] = "AEST"
    detail["data"]["brand"], detail["data"]["brandName"] = "example", "Example Energy"  # no known clock rule
    converted = convert(detail, date(2026, 11, 20)).plans[0]
    diffs = chk.compare_plans(library_solarmax(), converted, date(2026, 11, 20))
    assert diffs and all(" Jan " in d for d in diffs)  # July is AEST in Sydney too: no differences
    assert "import Wed 06 Jan 15:00-16:00: library 0.45331 vs converted 0.27478" in diffs
    assert "import Wed 06 Jan 21:00-22:00: library 0.27478 vs converted 0.45331" in diffs


def test_check_compares_library_plans(tmp_path, monkeypatch):
    monkeypatch.setattr(chk.eme, "fallback_brands", lambda: [
        {"name": "CovaU", "uri": "https://cdr.energymadeeasy.gov.au/covau", "brand": "covau"},
    ])
    others = [{"planId": f"X{i}@EME", "fuelType": "ELECTRICITY", "customerType": "RESIDENTIAL",
               "lastUpdated": "2026-09-01"} for i in range(3)]
    listed = [*others, {"planId": "COV1117612MRE3@EME", "fuelType": "ELECTRICITY", "customerType": "RESIDENTIAL",
                        "lastUpdated": "2026-01-01"}]

    def fetch(url, headers):
        if url.endswith("page=1"):
            return {"data": {"plans": listed}}
        plan_id = url.rsplit("/", 1)[1]
        detail = copy.deepcopy(SOLARMAX)
        detail["data"]["planId"] = plan_id
        return detail

    logged = []
    report = chk.check(fetch, tmp_path, per_path=1, today=date(2026, 11, 20), pause=0, log=logged.append,
                       library={"COV1117612MRE3": [library_solarmax()]})
    # The library plan is checked even though only one plan per path was picked
    assert report["plans_tried"] == 2
    assert report["library_checks"] == [{"plan_id": "COV1117612MRE3@EME", "library": "SolarMax Residential TOU",
                                         "time_zone": "LOCAL", "agrees": True, "differences": []}]
    assert any(line.startswith("LIBRARY CHECK COV1117612MRE3@EME: agrees (plan time zone: LOCAL") for line in logged)
    assert report["notes"] == {}  # nothing left out of SolarMax


def test_compare_finds_a_missing_demand_charge():
    """A library copy without the demand charge Energy Made Easy lists under-prices the bill: it differs."""
    library = library_solarmax()
    converted = json.loads(json.dumps(library))
    converted["demand"] = [{"id": "peak_demand", "name": "Peak Demand", "rate": 0.18777, "unit": "per_kw_per_day",
                            "windows": [{"days": "weekdays", "start": "17:00", "end": "20:00"}],
                            "measure": {"interval_minutes": 30, "method": "max", "over": "bill"}}]
    diffs = chk.compare_plans(library, converted, date(2026, 12, 2))
    assert diffs == [f"demand charges: library none vs converted {chk._demand_summary(converted)[0]}"]
    assert chk.compare_plans(converted, json.loads(json.dumps(converted)), date(2026, 12, 2)) == []


def test_gas_plans_compare_every_block():
    # A real library gas plan (four blocks) against copies: the same, a middle block changed, an export added
    from _common import PLANS_DIR, every_plan_file, plan_files

    gas = next(p for p in plan_files(fuel="Gas") if len(json.loads(p.read_text())["import"]["periods"][0].get("tiers") or []) >= 3)
    plan = json.loads(gas.read_text())
    assert chk.compare_plans(plan, copy.deepcopy(plan), date(2026, 12, 11)) == []
    middle = copy.deepcopy(plan)
    middle["import"]["periods"][0]["tiers"][1]["rate"] += 0.01
    diffs = chk.compare_plans(plan, middle, date(2026, 12, 11))
    assert diffs and all("past" in d for d in diffs)  # only the second block's rate: past the first limit
    with_export = copy.deepcopy(plan)
    with_export["export"] = {"periods": [{"id": "feed_in", "name": "Feed-in", "rate": 0.05, "default": True}]}
    assert any(d.startswith("export:") for d in chk.compare_plans(plan, with_export, date(2026, 12, 11)))
    # The weekly check, pruning and renaming see every fuel
    every = every_plan_file()
    assert gas in every and set(plan_files()) <= set(every)
    assert all(p.is_relative_to(PLANS_DIR) for p in every)
