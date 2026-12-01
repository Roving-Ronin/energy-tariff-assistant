#!/usr/bin/env python3
"""Build the plan browser (GitHub Pages) into a folder.

Copies the static page in site/, the library plans, and writes
data/library.json: every plan's index entry with its validation result,
so the page shows what the validator found without re-checking. Coverage
comes from plans/retailers.json (derived facts only).

    python scripts/build_site.py            # into _site/
    python scripts/build_site.py --out /tmp/site
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

from plan_feedback import CONFIRMATIONS_NEEDED, current_confirmations
from _common import INTEGRATION_DIR, PLANS_DIR, REPO_ROOT, dump_json, load_json, plan_files
from validate_plans import check_files

SITE_DIR = REPO_ROOT / "site"
INDEX_FIELDS = (
    "country", "region", "dnsp", "retailer", "plan", "plan_id", "customer_type",
    "effective_from", "effective_to",
)


def plan_types(plan: dict) -> list[str]:
    """What kind of plan, for the plan browser's Plan type filter (a plan can be several: TOU with demand)."""
    periods = (plan.get("import") or {}).get("periods") or []
    types = ["Time of use" if len(periods) > 1 else "Single rate"]
    if plan.get("demand"):
        types.append("Demand")
    if plan.get("controlled_load"):
        types.append("Controlled load")
    return types


def library(results) -> dict:
    plans = []
    for result in results:
        plan = result.plan or {}
        entry = {key: plan.get(key) for key in INDEX_FIELDS}
        entry.update(
            file=result.rel,
            source_checked=(plan.get("source") or {}).get("checked"),
            needs_review=bool(plan.get("needs_review")),
            plan_types=plan_types(plan) if plan else [],
            confirmations=len(current_confirmations(plan)),
            errors=result.errors,
            warnings=result.warnings,
        )
        plans.append(entry)
    return {
        "format": "ha_tariff_site",
        "version": 1,
        "built_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "confirmations_needed": CONFIRMATIONS_NEEDED,
        "plans": plans,
    }


def build(out: Path) -> dict:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SITE_DIR, out)
    shutil.copyfile(INTEGRATION_DIR / "brand" / "icon.png", out / "icon.png")
    results = check_files(plan_files())
    for result in results:
        target = out / result.rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(result.path, target)
    data = out / "data"
    data.mkdir(exist_ok=True)
    lib = library(results)
    (data / "library.json").write_text(dump_json(lib), encoding="utf-8")
    retailers = PLANS_DIR / "retailers.json"
    if retailers.exists():
        coverage = load_json(retailers)
        slim = {k: coverage.get(k) for k in ("updated_at", "source", "retailers", "distributors")}
        (data / "coverage.json").write_text(json.dumps(slim, ensure_ascii=False), encoding="utf-8")
    postcodes = PLANS_DIR / "postcodes.json"
    if postcodes.exists():  # postcode -> distributor -> plan count: facts only, for the Postcode box
        table = load_json(postcodes)
        slim = {k: table.get(k) for k in ("updated_at", "source", "postcodes")}
        (data / "postcodes.json").write_text(json.dumps(slim, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return lib


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "_site")
    args = parser.parse_args()
    lib = build(args.out.resolve())
    errors = sum(len(p["errors"]) for p in lib["plans"])
    print(f"Site built in {args.out}: {len(lib['plans'])} plan(s), {errors} validation error(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
