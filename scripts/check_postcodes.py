"""How many Energy Made Easy plans list the postcodes they're sold in (a diagnostic, nothing committed).

The location → postcode → distributor idea (CLAUDE-TODO) needs a postcode → distributor table. This checks whether
Energy Made Easy plans can give it: for every retailer path, the current electricity plans' `geography`
(`includedPostcodes`, `excludedPostcodes`, `distributors`), counted per path and per distributor:

- plans with included postcodes, with excluded postcodes, with neither (distributors only)
- for each distributor, how many distinct postcodes its plans list, and how many postcodes appear under
  more than one distributor (boundary postcodes)

Writes `report.json` and `report.md` to --out (a workflow artifact). Only counts and postcode numbers go in the
report, never plan text or prices. With --detail N, the first N plans of each path are also fetched in full
(x-v 3) to check the list's geography matches the plan's own.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime
import json
from pathlib import Path
import sys
import time
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_eme_retailers import (  # noqa: E402
    PAUSE_SECONDS,
    brand_plans,
    fallback_brands,
    http_json,
    map_distributor,
    unique_paths,
)


def _codes(values: Any) -> list[str]:
    return [str(v).strip() for v in values or [] if str(v).strip()]


def survey(plans_by_path: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Counts from each path's plan list (pure: tested without the network)."""
    totals = Counter()
    per_path: dict[str, dict[str, int]] = {}
    postcodes: dict[str, set[str]] = defaultdict(set)  # distributor -> postcodes its plans include
    plans_per_dnsp: Counter = Counter()
    with_codes_per_dnsp: Counter = Counter()
    unmapped: Counter = Counter()
    for path, plans in plans_by_path.items():
        counts = Counter()
        for plan in plans:
            geo = plan.get("geography") or {}
            included, excluded = _codes(geo.get("includedPostcodes")), _codes(geo.get("excludedPostcodes"))
            counts["plans"] += 1
            counts["no_geography"] += not geo
            counts["included"] += bool(included)
            counts["excluded"] += bool(excluded)
            counts["neither"] += not included and not excluded
            dnsps = set()
            for raw in geo.get("distributors") or []:
                mapped = map_distributor(raw)
                if mapped is None:
                    unmapped[str(raw)] += 1
                else:
                    dnsps.add(mapped[0])
            for dnsp in dnsps:
                plans_per_dnsp[dnsp] += 1
                if included:
                    with_codes_per_dnsp[dnsp] += 1
                    postcodes[dnsp].update(included)
        per_path[path.rsplit("/", 1)[-1]] = dict(counts)
        totals.update(counts)
    owners: dict[str, set[str]] = defaultdict(set)
    for dnsp, codes in postcodes.items():
        for code in codes:
            owners[code].add(dnsp)
    shared = {code: sorted(d) for code, d in owners.items() if len(d) > 1}
    return {
        "totals": dict(totals),
        "per_path": per_path,
        "distributors": {
            dnsp: {"plans": plans_per_dnsp[dnsp], "plans_with_postcodes": with_codes_per_dnsp[dnsp],
                   "distinct_postcodes": len(postcodes.get(dnsp, ()))}
            for dnsp in sorted(plans_per_dnsp)
        },
        "postcodes_listed": len(owners),
        "postcodes_under_several_distributors": len(shared),
        "shared_examples": dict(sorted(shared.items())[:40]),
        "unmapped_distributors": dict(unmapped.most_common(20)),
    }


def markdown(report: dict[str, Any]) -> str:
    t = report["totals"]
    n = t.get("plans", 0) or 1
    lines = [
        "# Energy Made Easy: postcodes in plan geography", "",
        f"Checked {report['checked']}: {t.get('plans', 0)} current electricity plans across "
        f"{len(report['per_path'])} retailer paths.", "",
        f"- With included postcodes: {t.get('included', 0)} ({100 * t.get('included', 0) / n:.1f}%)",
        f"- With excluded postcodes: {t.get('excluded', 0)} ({100 * t.get('excluded', 0) / n:.1f}%)",
        f"- Distributors only (no postcodes): {t.get('neither', 0)} ({100 * t.get('neither', 0) / n:.1f}%)",
        f"- No geography at all: {t.get('no_geography', 0)}",
        f"- Distinct postcodes listed: {report['postcodes_listed']}; under more than one distributor: "
        f"{report['postcodes_under_several_distributors']}", "",
        "| Distributor | Plans | With postcodes | Distinct postcodes |", "|---|---:|---:|---:|",
    ]
    lines += [f"| {d} | {v['plans']} | {v['plans_with_postcodes']} | {v['distinct_postcodes']} |"
              for d, v in report["distributors"].items()]
    lines += ["", "| Retailer path | Plans | Included | Excluded | Neither |", "|---|---:|---:|---:|---:|"]
    lines += [f"| {p} | {c.get('plans', 0)} | {c.get('included', 0)} | {c.get('excluded', 0)} | {c.get('neither', 0)} |"
              for p, c in sorted(report["per_path"].items())]
    if report.get("detail"):
        d = report["detail"]
        lines += ["", f"Plan detail check: {d['checked']} plans fetched in full; geography differs from the list in "
                      f"{d['differs']}."]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--detail", type=int, default=2, help="plans per path to fetch in full (0: none)")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    plans_by_path: dict[str, list[dict[str, Any]]] = {}
    failed: dict[str, str] = {}
    detail = {"checked": 0, "differs": 0}
    for uri in unique_paths(fallback_brands()):
        try:
            plans = [p for p in brand_plans(http_json, uri) if (p.get("effective") or "CURRENT") != "FUTURE"]
        except Exception as err:  # noqa: BLE001 - report it and go on
            failed[uri] = str(err)
            continue
        plans_by_path[uri] = plans
        print(f"{uri}: {len(plans)} plans")
        for plan in plans[: args.detail]:
            try:
                body = http_json(f"{uri}/cds-au/v1/energy/plans/{plan['planId']}", {"x-v": "3"})
            except Exception as err:  # noqa: BLE001
                failed[f"{uri} {plan.get('planId')}"] = str(err)
                continue
            full = (body.get("data") or {}).get("geography") or {}
            listed = plan.get("geography") or {}
            detail["checked"] += 1
            detail["differs"] += any(sorted(_codes(full.get(k))) != sorted(_codes(listed.get(k)))
                                     for k in ("includedPostcodes", "excludedPostcodes"))
            time.sleep(PAUSE_SECONDS)
        time.sleep(PAUSE_SECONDS)

    report = {"checked": datetime.now(UTC).date().isoformat(), **survey(plans_by_path),
              "detail": detail if args.detail else None, "failed": failed}
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    text = markdown(report)
    (args.out / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
