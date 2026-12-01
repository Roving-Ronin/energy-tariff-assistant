"""scripts/_common.py: where library plans live (plans/<country>/<region>/<Retailer>/<file>)."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _common import PLANS_DIR, filename_problems, load_json, plan_files, plan_relpath, slug  # noqa: E402

PLAN = {"country": "AU", "region": "NSW", "retailer": "Red Energy", "plan": "Saver", "dnsp": "Ausgrid",
        "effective_from": "2026-07-01"}


def test_relpath_has_a_retailer_folder():
    assert plan_relpath(PLAN).as_posix() == "AU/NSW/RedEnergy/RedEnergy-Saver-NSW-Ausgrid-20260701.json"


def test_filename_problems():
    assert filename_problems(PLANS_DIR / plan_relpath(PLAN), PLAN) == []
    flat = PLANS_DIR / "AU" / "NSW" / "RedEnergy-Saver-NSW-Ausgrid-20260701.json"
    assert "must sit at plans/<country>/<region>/<Retailer>/<file>" in filename_problems(flat, PLAN)[0]
    wrong = PLANS_DIR / "AU" / "NSW" / "Origin" / "RedEnergy-Saver-NSW-Ausgrid-20260701.json"
    assert filename_problems(wrong, PLAN) == ["folder retailer 'Origin' should be 'RedEnergy'"]


def test_every_library_plan_is_in_its_retailer_folder():
    files = plan_files()
    assert files
    for path in files:
        assert path.parent.name == slug(load_json(path)["retailer"]), path
    # nothing left at the old depth, and generated data (retailers.json, postcodes.json, index) isn't a plan
    assert not [p for p in PLANS_DIR.glob("*/*/*.json") if p.parent.parent.name.isupper()]
    assert not any(p.name in {"retailers.json", "postcodes.json"} or "index" in p.parts for p in files)
