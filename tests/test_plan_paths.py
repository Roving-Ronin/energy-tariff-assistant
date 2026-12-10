"""scripts/_common.py: where library plans live (plans/<country>/<Fuel>/<region>/<Retailer>/<file>)."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _common import PLANS_DIR, filename_problems, load_json, plan_files, plan_relpath, slug  # noqa: E402

PLAN = {"country": "AU", "region": "NSW", "retailer": "Red Energy", "plan": "Saver", "dnsp": "Ausgrid",
        "effective_from": "2026-07-01"}


def test_relpath_has_a_retailer_folder():
    assert plan_relpath(PLAN).as_posix() == "AU/Electricity/NSW/RedEnergy/RedEnergy-Saver-NSW-Ausgrid-20260701.json"
    # A folder per fuel (2026-12-10): gas and water get their own; a plan without `fuel` is electricity
    assert plan_relpath({**PLAN, "fuel": "gas"}).as_posix().startswith("AU/Gas/NSW/RedEnergy/")


def test_filename_problems():
    assert filename_problems(PLANS_DIR / plan_relpath(PLAN), PLAN) == []
    flat = PLANS_DIR / "AU" / "Electricity" / "NSW" / "RedEnergy-Saver-NSW-Ausgrid-20260701.json"
    assert "must sit at plans/<country>/<Fuel>/<region>/<Retailer>/<file>" in filename_problems(flat, PLAN)[0]
    wrong = PLANS_DIR / "AU" / "Electricity" / "NSW" / "Origin" / "RedEnergy-Saver-NSW-Ausgrid-20260701.json"
    assert filename_problems(wrong, PLAN) == ["folder retailer 'Origin' should be 'RedEnergy'"]


def test_every_library_plan_is_in_its_retailer_folder():
    files = plan_files() + plan_files(fuel="Gas")
    assert files
    for path in files:
        assert path.parent.name == slug(load_json(path)["retailer"]), path
    # nothing left at the old depth (plans/AU/NSW/<file>), and generated data (retailers.json, postcodes.json, the
    # gas ones in plans/AU/Gas/, the index) isn't a plan
    assert not [p for p in PLANS_DIR.glob("*/*/*.json") if p.parent.name.isupper() and p.parent.parent.name.isupper()]
    assert not [p for p in PLANS_DIR.glob("*/*/*/*.json") if p.parents[1].name.isupper() and p.parents[2].name.isupper()], \
        "a plan left in the layout before the fuel folders"
    assert not any(p.name in {"retailers.json", "postcodes.json"} or "index" in p.parts for p in files)


def test_paths_from_before_the_fuel_folders_are_mapped():
    """Entries pinned, Confirm links and records from before 2026-12-10 name plans/AU/<state>/<Retailer>/..."""
    from engine.library_paths import PLAN_PATH, current_path
    old = "plans/AU/NSW/CovaU/CovaU-SolarMaxTOU-NSW-EssentialEnergy-20260701.json"
    new = "plans/AU/Electricity/NSW/CovaU/CovaU-SolarMaxTOU-NSW-EssentialEnergy-20260701.json"
    assert current_path(old) == new
    assert current_path(new) == new  # already current
    assert current_path("plans/AU/postcodes.json") == "plans/AU/postcodes.json"  # not a plan
    assert PLAN_PATH.match(new) and not PLAN_PATH.match(old)
