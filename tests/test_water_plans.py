"""Water plans: plans/AU/Water/utilities.json (hand-kept), the plans written from it and the postcode table."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_water_plans  # noqa: E402
import build_water_postcodes  # noqa: E402

from engine import validate_plan  # noqa: E402
from engine.gas import Part, blocks_from_tiers, price_part  # noqa: E402
from engine.model import load_plan  # noqa: E402

WATER = ROOT / "plans" / "AU" / "Water"
TABLE = json.loads((WATER / "utilities.json").read_text())


def test_every_plan_is_written_and_valid():
    assert build_water_plans.main(["--check"]) == 0  # the library matches utilities.json
    plans = build_water_plans.build(TABLE)
    assert len(plans) == sum(len(u["plans"]) for u in TABLE["utilities"])
    for plan in plans:
        result = validate_plan(plan)
        assert result.ok, (plan["retailer"], result.errors)
        assert not result.warnings, (plan["retailer"], result.warnings)
        assert plan["source"]["url"].startswith("https://")
    # Every plan's area is one the utility lists, and every area has a plan
    for utility in TABLE["utilities"]:
        assert {a["area"] for a in utility["areas"]} == {p["area"] for p in utility["plans"]}, utility["utility"]


def test_postcode_table_names_library_areas():
    table = json.loads((WATER / "postcodes.json").read_text())
    assert table["fuel"] == "water" and "CC BY 4.0" in table["source"]
    areas = {p["dnsp"] for p in build_water_plans.build(TABLE)}
    named = {a for found in table["postcodes"].values() for a in found}
    assert named == areas
    postcodes = table["postcodes"]
    assert postcodes["2580"] == {"Goulburn": 1}
    # 2579 is split between two councils (Marulan; Penrose and Wingello): both areas are offered
    assert postcodes["2579"] == {"Marulan": 1, "Wingecarribee": 1}
    assert postcodes["2577"] == {"Wingecarribee": 1} and postcodes["2582"] == {"Yass Valley": 1}
    assert postcodes["2000"] == {"Sydney Water": 1} and postcodes["2600"] == {"Icon Water": 1}
    assert postcodes["2620"] == {"Queanbeyan-Palerang": 1}  # Queanbeyan: its council's water, not Icon's
    assert postcodes["2720"] == {"Snowy Valleys": 1}
    councils = json.loads((WATER / "councils.json").read_text())
    assert "CC BY 4.0" in councils["source"]
    assert councils["postcodes"]["2579"] == {"Goulburn Mulwaree": 0.54, "Wingecarribee": 0.46}
    assert postcodes["6000"] == {"Perth": 1} and postcodes["7000"] == {"TasWater": 1}


def test_postcode_shares():
    utilities = [{"utility": "U", "areas": [{"area": "A", "lgas": ["One"]}, {"area": "B", "postcodes": ["2002"]}],
                  "plans": [{"area": "A"}, {"area": "B"}, {"area": "B"}]}]
    blocks = {}
    for n in range(20):  # 2001: 18 in council One, 2 in another council (10%: still the boundary)
        blocks[f"m{n}"] = {"poa": "2001", "lga": "One" if n < 18 else "Two", "category": "Residential"}
    blocks["p"] = {"poa": "2001", "lga": "Two", "category": "Parkland"}  # not residential: not counted
    for n in range(20):  # 2002: one block in One (5%) is a sliver
        blocks[f"q{n}"] = {"poa": "2002", "lga": "One" if n == 0 else "Two", "category": "Residential"}
    blocks["r"] = {"poa": "2003", "lga": "Two", "category": "Residential"}
    table = build_water_postcodes.postcode_table(blocks, utilities)
    assert table == {"2001": {"A": 1}, "2002": {"B": 2}}
    assert build_water_postcodes.unknown_names(blocks, [{"areas": [{"lgas": ["Three"]}]}]) == ["Three"]


@pytest.mark.parametrize(("utility", "area", "kl", "days", "usage"), [
    # Icon Water: 60 kL over 91 days, 0.548 kL a day at $2.94, the rest $5.91
    ("Icon Water", "Icon Water", 60, 91, 0.548 * 91 * 2.94 + (60 - 0.548 * 91) * 5.91),
    # Goulburn: 50 kL over 91 days stays under 0.80 kL a day
    ("Goulburn Mulwaree Council", "Goulburn", 50, 91, 50 * 3.61),
    # Sydney Water: one price
    ("Sydney Water", "Sydney Water", 40, 91, 40 * 3.41),
])
def test_bills(utility, area, kl, days, usage):
    plan = next(p for p in build_water_plans.build(TABLE) if p["retailer"] == utility and p["dnsp"] == area)
    period = load_plan(plan).import_.periods[0]
    blocks = blocks_from_tiers(period.tiers) if period.tiers else blocks_from_tiers([period])
    assert price_part(Part(kl, days, blocks, period.tier_reset)).cost == pytest.approx(usage, rel=1e-6)


def plan_for(utility, area=None):
    return next(p for p in build_water_plans.build(TABLE) if p["retailer"] == utility and (area is None or p["dnsp"] == area))


def test_fixed_charges_per_day():
    from engine import water

    sydney = plan_for("Sydney Water")
    fixed = {f.id: f for f in water.fixed_charges(sydney)}
    assert fixed["water_access"].per_day == pytest.approx(26.65 / 92)  # Sydney Water's 92-day quarter
    assert fixed["sewerage"].per_day == pytest.approx(189.88 / 92) and fixed["sewerage"].kind == "sewerage"
    # Not on sewer: no sewerage charge; not in a stormwater area: skipped
    assert {f.id for f in water.fixed_charges(sydney, sewered=False, skip={"stormwater"})} == {"water_access"}
    # Meter size (Goulburn): the larger meter's access charge, the sewer charge the same
    goulburn = plan_for("Goulburn Mulwaree Council", "Goulburn")
    assert water.meter_sizes(goulburn)[:3] == [20, 25, 32]
    fixed = {f.id: f for f in water.fixed_charges(goulburn, meter_mm=25)}
    assert fixed["water_access"].per_day == pytest.approx(347 / 365) and fixed["water_access"].billed_on == "water_bill"
    assert fixed["sewerage"].per_day == pytest.approx(864 / 365)
    with pytest.raises(ValueError):
        water.fixed_charges(goulburn, meter_mm=27)
    # On the rates notice (Queanbeyan-Palerang, Yass Valley): left out, so no access charge in the plan
    assert {f.id: f.per_day for f in water.fixed_charges(plan_for("Queanbeyan-Palerang Regional Council"))} == {
        "water_access": 0.0}
    assert {f.id for f in water.fixed_charges(plan_for("Yass Valley Council"))} == {"water_access", "sewerage"}
    # Set by property value (SA Water): the user's own figure, in the charge's unit
    sa = plan_for("SA Water")
    sewer = next(f for f in water.fixed_charges(sa, figures={"sewerage": 150.0}) if f.id == "sewerage")
    assert sewer.property_value and sewer.per_day == pytest.approx(150 * 4 / 365)


def test_usage_split_into_water_and_sewerage():
    from engine import water

    # Yarra Valley Water: on sewer the combined steps, the extra is sewerage; off sewer the water-only steps
    yvw = plan_for("Yarra Valley Water")
    on = water.usage_cost(yvw, 30, 91)  # 0.33 kL a day: step 1
    assert on.total == pytest.approx(30 * 3.8313) and on.water == pytest.approx(30 * 2.8594)
    assert water.usage_cost(yvw, 30, 91, sewered=False).sewerage == 0
    # Unitywater: sewerage on 90% of the water, capped at 0.74 kL a day
    mb = plan_for("Unitywater", "Moreton Bay")
    low = water.usage_cost(mb, 45, 90)
    assert low.sewerage == pytest.approx(45 * 0.9 * 0.802)
    high = water.usage_cost(mb, 120, 90)  # 1.2 kL a day discharged past the cap
    assert high.sewerage == pytest.approx(0.74 * 90 * 0.802)
    # Cootamundra-Gundagai: the first 39 kL a quarter
    cgrc = plan_for("Cootamundra-Gundagai Regional Council")
    assert water.usage_cost(cgrc, 50, 365 / 4).water == pytest.approx(39 * 2.59 + 11 * 3.89)


def test_goulburn_against_a_water_notice():
    """A 2026-27 Goulburn water notice (figures only): 87 kL over 91 days, $332.20 of usage; sewer $864 and 20mm
    water access $221 a year, a quarter of each billed in advance ($216.00, $55.25)."""
    from engine import water

    goulburn = plan_for("Goulburn Mulwaree Council", "Goulburn")
    usage = water.usage_cost(goulburn, 87, 91)
    assert usage.water == pytest.approx(332.20, abs=0.06)  # 72.8 kL at $3.61, 14.2 at $4.89: the notice rounds
    fixed = {f.id: f for f in water.fixed_charges(goulburn)}
    assert fixed["sewerage"].per_day * 365 / 4 == pytest.approx(216.00)
    assert fixed["water_access"].per_day * 365 / 4 == pytest.approx(55.25) and fixed["water_access"].billed_on == "water_bill"
    # A 25mm meter's allowance is 1.30 kL a day: all 87 kL at Tariff 1; access $347 a year, sewer the same
    assert water.usage_cost(goulburn, 87, 91, meter_mm=25).water == pytest.approx(87 * 3.61)
    fixed = {f.id: f for f in water.fixed_charges(goulburn, meter_mm=25)}
    assert fixed["water_access"].per_day * 365 == pytest.approx(347) and not fixed["water_access"].estimated
    assert fixed["sewerage"].per_day * 365 == pytest.approx(864)
    marulan = plan_for("Goulburn Mulwaree Council", "Marulan")
    assert {f.id: round(f.per_day * 365, 2) for f in water.fixed_charges(marulan)} == {"water_access": 315, "sewerage": 1043}
