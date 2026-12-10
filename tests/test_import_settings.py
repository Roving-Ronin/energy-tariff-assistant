"""scripts/import_settings.py: what a scheduled import runs (the staged rollout)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import import_settings as imp  # noqa: E402


def test_scheduled_runs_follow_the_schedule():
    stage1 = {"residential": {"pricing": "all", "per_retailer": 10}, "business": None}
    assert imp.settings(True, "Residential", "tou", "3", stage1) == {"run": "true", "pricing": "all", "per_retailer": "10"}
    assert imp.settings(True, "Business", "tou", "3", stage1)["run"] == "false"  # not imported on schedule yet
    stage3 = {"residential": {"pricing": "all", "per_retailer": 0}, "business": {"pricing": "all", "per_retailer": 0}}
    assert imp.settings(True, "Business", "tou", "3", stage3) == {"run": "true", "pricing": "all", "per_retailer": "0"}


def test_by_hand_runs_use_their_inputs():
    assert imp.settings(False, "Business", "single", "7", {"business": None}) == {
        "run": "true", "pricing": "single", "per_retailer": "7"}
    with pytest.raises(SystemExit):
        imp.settings(False, "Residential", "cheap", "3")


def test_the_committed_schedule_is_valid():
    schedule = json.loads(imp.SCHEDULE.read_text(encoding="utf-8"))
    for fuel in ("electricity", "gas"):
        for customer in ("residential", "business"):
            out = imp.settings(True, customer.title(), "tou", "3", schedule, fuel=fuel)
            assert out["run"] in ("true", "false")


def test_gas_has_its_own_schedule():
    schedule = {"residential": {"pricing": "tou", "per_retailer": 3},
                "gas": {"residential": {"pricing": "all", "per_retailer": 0}, "business": None}}
    assert imp.settings(True, "Residential", "tou", "3", schedule, fuel="gas") == {
        "run": "true", "pricing": "all", "per_retailer": "0"}
    assert imp.settings(True, "Business", "tou", "3", schedule, fuel="gas")["run"] == "false"
    assert imp.settings(True, "Residential", "all", "0", {"residential": None}, fuel="gas")["run"] == "false"  # none
    # Electricity is unchanged
    assert imp.settings(True, "Residential", "all", "0", schedule)["pricing"] == "tou"
