#!/usr/bin/env python3
"""Rebuild the library index from the plan files.

plans/index/<CC>-<REGION>-<customer>.json: one per country, state and customer type (plans that don't say which
customer type are in both), so Home Assistant and the plan browser load only the part picked; and
plans/index/manifest.json listing the parts (with each part's distributors and whether it has current plans).
plans/index.json (everything) stays for releases before the split.

    python scripts/build_index.py          # write the index
    python scripts/build_index.py --check  # exit 1 if the index is out of date
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime

from _common import INDEX_DIR, INDEX_PATH, PLANS_DIR, dump_json, load_json, plan_files

INDEX_FIELDS = (
    "country", "region", "dnsp", "retailer", "plan", "plan_id", "customer_type",
    "effective_from", "effective_to",
)


def build_entries() -> list[dict]:
    entries = []
    for path in plan_files():
        plan = load_json(path)
        entry = {"file": f"plans/{path.relative_to(PLANS_DIR).as_posix()}"}
        entry.update({key: plan.get(key) for key in INDEX_FIELDS})
        if plan.get("feed_in_option"):  # only plans offered with a choice of feed-in have one
            entry["feed_in_option"] = plan["feed_in_option"]
        entry["source_checked"] = (plan.get("source") or {}).get("checked")
        entries.append(entry)
    entries.sort(key=lambda e: (e["country"], e["region"], e["retailer"], e["plan"], e["dnsp"] or "", e["effective_from"]))
    return entries


CUSTOMER_TYPES = ("residential", "business")
MANIFEST = INDEX_DIR / "manifest.json"


def part_name(country: str, region: str, customer: str) -> str:
    return f"{country}-{region}-{customer}.json"


def split(entries: list[dict]) -> tuple[list[dict], dict[str, list[dict]]]:
    """(manifest parts, file name -> entries). A plan without a customer type is in both of its state's parts.
    Each part lists its distributors, how many plans have no end date (`ongoing`) and the latest end date, so a
    client can tell whether a part has current plans without loading it."""
    files: dict[str, list[dict]] = {}
    keys: dict[str, tuple[str, str, str]] = {}
    for entry in entries:
        types = [entry["customer_type"]] if entry.get("customer_type") in CUSTOMER_TYPES else list(CUSTOMER_TYPES)
        for customer in types:
            name = part_name(entry["country"], entry["region"], customer)
            files.setdefault(name, []).append(entry)
            keys[name] = (entry["country"], entry["region"], customer)
    parts = []
    for name in sorted(files):
        country, region, customer = keys[name]
        part = files[name]
        ends = [e["effective_to"] for e in part if e.get("effective_to")]
        parts.append({
            "country": country, "region": region, "customer_type": customer,
            "file": f"plans/index/{name}", "plans": len(part),
            "ongoing": sum(1 for e in part if not e.get("effective_to")),
            "last_end": max(ends) if ends else None,
            "dnsps": sorted({e["dnsp"] for e in part if e.get("dnsp")}),
        })
    return parts, files


def _stamp() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _part_doc(entries: list[dict]) -> dict:
    return {"format": "ha_tariff_index", "version": 1, "plans": entries}


def check(entries: list[dict]) -> list[str]:
    """What's out of date (empty when everything is current)."""
    stale = []
    current = load_json(INDEX_PATH) if INDEX_PATH.exists() else {}
    if current.get("plans") != entries:
        stale.append("plans/index.json")
    parts, files = split(entries)
    manifest = load_json(MANIFEST) if MANIFEST.exists() else {}
    if manifest.get("parts") != parts:
        stale.append("plans/index/manifest.json")
    for name, part in files.items():
        path = INDEX_DIR / name
        if not path.exists() or load_json(path).get("plans") != part:
            stale.append(f"plans/index/{name}")
    present = {p.name for p in INDEX_DIR.glob("*.json")} - {"manifest.json"} if INDEX_DIR.exists() else set()
    stale += [f"plans/index/{name} (no longer needed)" for name in sorted(present - set(files))]
    return stale


def write(entries: list[dict]) -> int:
    INDEX_PATH.write_text(dump_json({"format": "ha_tariff_index", "version": 1, "updated_at": _stamp(),
                                     "plans": entries}), encoding="utf-8")
    parts, files = split(entries)
    INDEX_DIR.mkdir(exist_ok=True)
    for old in INDEX_DIR.glob("*.json"):
        if old.name != "manifest.json" and old.name not in files:
            old.unlink()
    for name, part in files.items():
        (INDEX_DIR / name).write_text(dump_json(_part_doc(part)), encoding="utf-8")
    MANIFEST.write_text(dump_json({"format": "ha_tariff_index_manifest", "version": 1, "updated_at": _stamp(),
                                   "parts": parts}), encoding="utf-8")
    return len(files)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="only check the index is current")
    args = parser.parse_args()

    entries = build_entries()
    if args.check:
        stale = check(entries)
        if stale:
            print("The index is out of date (run scripts/build_index.py): " + ", ".join(stale), file=sys.stderr)
            return 1
        print(f"The index is current ({len(entries)} plans)")
        return 0
    parts = write(entries)
    print(f"wrote plans/index.json and plans/index/ ({len(entries)} plans, {parts} parts)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
