#!/usr/bin/env python3
"""The import workflow's settings, as GitHub step outputs (run, pricing, per_retailer).

A scheduled run takes pricing and the per-retailer limit for its customer type from scripts/import_schedule.json
(the staged rollout to the full import; gas from its "gas" part; null: that customer type isn't imported on
schedule, run=false). A run by hand uses its own inputs. Inputs come in through the environment: SCHEDULED, CUSTOMER,
PRICING, PER_RETAILER, FUEL.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys

SCHEDULE = Path(__file__).resolve().parent / "import_schedule.json"
PRICING = ("tou", "single", "all")


def settings(scheduled: bool, customer: str, pricing: str, per_retailer: str,
             schedule: dict | None = None, fuel: str = "electricity") -> dict[str, str]:
    if scheduled:
        schedule = schedule if schedule is not None else json.loads(SCHEDULE.read_text(encoding="utf-8"))
        if fuel == "gas":
            schedule = schedule.get("gas") or {}
        chosen = schedule.get(customer.lower())
        if chosen is None:
            return {"run": "false", "pricing": "", "per_retailer": ""}
        pricing, per_retailer = chosen.get("pricing", "tou"), str(chosen.get("per_retailer", 3))
    if pricing not in PRICING or not per_retailer.isdigit():
        raise SystemExit(f"bad settings: pricing {pricing!r}, per_retailer {per_retailer!r}")
    return {"run": "true", "pricing": pricing, "per_retailer": per_retailer}


def main() -> int:
    out = settings(os.environ.get("SCHEDULED") == "true", os.environ.get("CUSTOMER", "Residential"),
                   os.environ.get("PRICING", "tou"), os.environ.get("PER_RETAILER", "3") or "3",
                   fuel=os.environ.get("FUEL") or "electricity")
    for key, value in out.items():
        print(f"{key}={value}")
    print(f"Import settings: {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
