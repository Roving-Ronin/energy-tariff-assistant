"""Water requests: the issue's checked fields -> the reply, a confirmation, a Needs review flag or a draft."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import water_request  # noqa: E402


def run(tmp_path, **fields):
    path = tmp_path / "fields.json"
    path.write_text(json.dumps({"state": "NSW", "provider": "Someone", "price_list": "", "figures": None, **fields}))
    reply, result = tmp_path / "reply.md", tmp_path / "result.json"
    assert water_request.main(["--fields", str(path), "--issue", "7", "--login", "someone",
                               "--reply", str(reply), "--result", str(result)]) == 0
    return reply.read_text(), json.loads(result.read_text())


def test_area_in_the_library_without_figures(tmp_path):
    text, result = run(tmp_path, postcode="2620")
    assert result == {"action": "reply"}
    assert "Queanbeyan-Palerang (96%)" in text and "supply area: Queanbeyan-Palerang" in text


def test_matching_figures_confirm_the_plan(tmp_path):
    figures = {"access": {"rate": 694, "unit": "per_year", "billed_on": "rates_notice"}, "usage": {"rate": 4.58},
               "meter_mm": 25, "charges": [{"name": "Sewer", "kind": "sewerage", "rate": 1035, "unit": "per_year"}]}
    text, result = run(tmp_path, postcode="2620", figures=figures)
    assert result["action"] == "confirm"
    assert result["file"].startswith("plans/AU/Water/NSW/QueanbeyanPalerangRegionalCouncil/")
    assert (ROOT / result["file"]).exists()


def test_differing_figures_flag_the_plan(tmp_path):
    figures = {"access": {"rate": 460, "unit": "per_year"}, "usage": {"rate": 4.58}}
    text, result = run(tmp_path, postcode="2620", figures=figures)
    assert result["action"] == "problem" and "water access: 460" in result["differences"][0]
    # Melbourne: either the water-only or the sewered steps match
    yvw = {"usage": {"steps": [{"up_to_kl": 0.44, "rate": 3.8313}, {"up_to_kl": 0.88, "rate": 5.0268}, {"rate": 5.8403}]}}
    assert run(tmp_path, postcode="3084", figures=yvw)[1]["action"] == "confirm"


def test_new_council_is_drafted(tmp_path):
    figures = {"access": {"rate": 408, "unit": "per_year", "billed_on": "rates_notice"},
               "usage": {"steps": [{"up_to_kl": 0.5, "rate": 2.1}, {"rate": 3.2}], "reset": "day"},
               "charges": [{"name": "Sewer <b>access</b>", "kind": "sewerage", "rate": 700, "unit": "per_year"},
                           {"name": "Bad", "kind": "tax", "rate": 1, "unit": "per_year"}],
               "effective_from": "2026-07-01"}
    text, result = run(tmp_path, postcode="2821", provider="Narromine Shire Council", figures=figures)
    assert result["action"] == "draft"
    entry = result["entry"]
    assert entry["areas"] == [{"area": "Narromine", "lgas": ["Narromine"]}]
    assert entry["plans"][0]["charges"] == [{"id": "sewerage", "name": "Sewer baccess/b", "kind": "sewerage",
                                             "rate": 700.0, "unit": "per_year", "billed_on": "water_bill"}]
    assert "a fixed charge needs a name, kind, rate and unit" in text
    assert "Adding Narromine would cover" in text
    # The draft makes a valid plan
    import build_water_plans
    from engine import validate_plan

    table = {**water_request.load("utilities.json"), "utilities": [entry]}
    (plan,) = build_water_plans.build(table)
    assert validate_plan(plan).ok, validate_plan(plan).errors


def test_figures_are_checked():
    clean, problems = water_request.clean_figures({"usage": {"steps": [{"up_to_kl": 2, "rate": 3}, {"up_to_kl": 1, "rate": 4}]},
                                                   "meter_mm": "big", "access": {"rate": -1, "unit": "per_year"}})
    assert clean == {} and len(problems) == 3
    assert water_request.clean_figures("unreadable")[1] == ["the Home Assistant figures aren't readable"]
