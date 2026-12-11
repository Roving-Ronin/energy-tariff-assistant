"""engine/gas.py: meter readings to MJ and block tariffs priced over a bill."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from engine import gas
from engine.gas import Block, Part
from engine.model import load_plan

PLANS = Path(__file__).resolve().parent.parent / "plans"


def test_the_maintainers_bill_converts():
    # CovaU, 11 Sep - 11 Nov 2026: 8539 -> 8717 m³, multiplier 1.0000, correction 0.9708, heat value 38.66
    assert gas.to_mj(8717 - 8539, "m³", 38.66, 0.9708) == pytest.approx(6680.54, abs=0.01)
    assert gas.to_mj(1000, "L", 38.66, 1.0) == pytest.approx(38.66)
    assert gas.to_mj(2, "GJ") == 2000 and gas.to_mj(1, "kWh") == 3.6  # energy: no heat value needed
    with pytest.raises(ValueError):
        gas.to_mj(1, "therm")
    with pytest.raises(ValueError):
        gas.to_mj(1, "m³", 0, 1)
    assert gas.is_volume("m³") and not gas.is_volume("MJ")
    assert gas.price_per_m3(0.04, 38.66, 0.9708) == pytest.approx(0.04 * 38.66 * 0.9708)


def test_per_day_blocks_are_priced_over_the_bill():
    # 30 MJ a day at 5c, then 3c: over 90 days the first 2,700 MJ at 5c, however the use fell (maintainer 2026-12-10)
    blocks = [Block(30, 0.05), Block(None, 0.03)]
    priced = gas.price_part(Part(mj=4000, days=90, blocks=blocks))
    assert priced.by_block == (pytest.approx((2700, 135.0)), pytest.approx((1300, 39.0)))
    assert priced.cost == pytest.approx(174.0)
    # Less than the first block over the bill: all at its rate, even if one day used more than 30 MJ
    assert gas.price_part(Part(mj=2000, days=90, blocks=blocks)).cost == pytest.approx(100.0)
    # A month's blocks: the limit x the bill's months; a bill's: as published
    assert gas.price_part(Part(mj=4000, days=365 / 12 * 2, blocks=[Block(1000, 0.05), Block(None, 0.03)],
                               reset="month")).by_block[0][0] == pytest.approx(2000)
    assert gas.price_part(Part(mj=4000, days=61, blocks=[Block(2745, 0.05), Block(None, 0.03)],
                               reset="bill")).by_block[0][0] == pytest.approx(2745)


def test_middle_blocks_and_seasons():
    blocks = [Block(20.712, 0.05137), Block(41.096, 0.035024), Block(90.411, 0.033759), Block(None, 0.032109)]
    priced = gas.price_part(Part(mj=6680.54, days=62, blocks=blocks))
    sizes = [mj for mj, _ in priced.by_block]
    assert sizes[0] == pytest.approx(20.712 * 62) and sizes[1] == pytest.approx((41.096 - 20.712) * 62)
    assert sum(sizes) == pytest.approx(6680.54)
    # Two seasons: each priced on its own blocks over its own days
    winter, summer = [Block(50, 0.0847), Block(None, 0.0517)], [Block(50, 0.0836), Block(None, 0.0517)]
    both = gas.price_bill([Part(3000, 30, winter), Part(1000, 31, summer)])
    assert both == pytest.approx(1500 * 0.0847 + 1500 * 0.0517 + 1000 * 0.0836)


def test_blocks_from_a_library_gas_plan():
    path = next(p for p in sorted((PLANS / "AU" / "Gas").rglob("*.json"))
                if len(json.loads(p.read_text())["import"]["periods"][0].get("tiers") or []) >= 3)
    plan = load_plan(json.loads(path.read_text()))
    period = plan.stream("import").periods[0]
    blocks = gas.blocks_from_tiers(period.tiers)
    assert blocks[-1].up_to is None and all(b.up_to for b in blocks[:-1])
    assert [b.rate for b in blocks] == [t["rate"] for t in json.loads(path.read_text())["import"]["periods"][0]["tiers"]]


def test_a_bill_from_daily_usage():
    from datetime import date, timedelta

    first = date(2026, 5, 20)
    winter, summer = [Block(50, 0.0847), Block(None, 0.0517)], [Block(50, 0.0836), Block(None, 0.0517)]

    def blocks_on(day):
        return ("winter", winter, "day") if 6 <= day.month <= 9 else ("summer", summer, "day")

    daily = {first + timedelta(days=n): 100.0 for n in range(20)}  # 20 days at 100 MJ, 12 in May, 8 in June
    parts = gas.bill_parts(daily, first, first + timedelta(days=19), blocks_on)
    assert [(p.mj, p.days) for p in parts] == [(1200.0, 12), (800.0, 8)]
    assert parts[0].blocks is summer and parts[1].blocks is winter
    # Days with no use still count towards the limits
    assert gas.bill_parts({}, first, first + timedelta(days=2), blocks_on)[0].days == 3
    # The next MJ's price: the block the bill so far has reached
    assert gas.marginal_rate(Part(100, 3, winter)) == 0.0847  # under 150
    assert gas.marginal_rate(Part(200, 3, winter)) == 0.0517  # past 150
    # A bill's reads scale the counted days, keeping their shape
    days = {first: 1.0, first + timedelta(days=1): 3.0}
    scaled = gas.scale_to_reads(days, first, first + timedelta(days=1), 8.0)
    assert scaled == {first: 2.0, first + timedelta(days=1): 6.0}
    assert gas.scale_to_reads({}, first, first + timedelta(days=1), 8.0) == {first: 4.0, first + timedelta(days=1): 4.0}



def test_water_access_charge_is_daily_when_loaded():
    """Water plans keep the access charge as published; the engine works per day."""
    from conftest import minimal_plan

    plan = {**minimal_plan(), "version": 3, "fuel": "water", "unit": "kL",
            "supply_charge": {"rate": 26.65, "unit": "per_quarter"}}
    plan.pop("export")
    plan["import"] = {"periods": [{"id": "usage", "name": "Usage", "default": True, "rate": 3.41}]}
    assert load_plan(plan).supply_charge == pytest.approx(26.65 * 4 / 365)
    plan["supply_charge"] = {"rate": 365.0, "unit": "per_year"}
    assert load_plan(plan).supply_charge == pytest.approx(1.0)
    stepped = {**plan, "import": {"periods": [{"id": "usage", "name": "Usage", "default": True,
                                                "tiers": [{"up_to_kl": 0.548, "rate": 2.94}, {"rate": 5.91}]}]}}
    assert gas.blocks_from_tiers(load_plan(stepped).import_.periods[0].tiers)[0].up_to == 0.548


def test_yearly_steps_count_what_the_year_used():
    """Perth (Water Corporation): 150 kL at the first price, to 500 kL at the second, over the bill year."""
    steps = [Block(150, 2.108), Block(500, 2.809), Block(None, 5.256)]
    assert gas.price_part(Part(100, 60, steps, "year")).cost == pytest.approx(210.8)
    rows = gas.price_part(Part(100, 60, steps, "year", already=120)).by_block
    assert [kl for kl, _ in rows] == pytest.approx([30, 70, 0])
    assert gas.price_part(Part(100, 60, steps, "year", already=480)).cost == pytest.approx(20 * 2.809 + 80 * 5.256)
    assert gas.marginal_rate(Part(40, 60, steps, "year", already=120)) == 2.809
    # Per-day steps ignore it: Icon Water, 0.548 kL a day on average over the bill
    icon = [Block(0.548, 2.94), Block(None, 5.91)]
    assert gas.price_part(Part(60, 91, icon, "day", already=999)).by_block[0][0] == pytest.approx(0.548 * 91)
