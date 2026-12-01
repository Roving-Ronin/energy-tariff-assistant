"""Which postcode a point is in, from a small offline table (a suggestion the user confirms).

The table (`data/postcodes.json`, from ABS Postal Areas by scripts/build_postcode_points.py) gives each postcode a
representative point inside its area and its bounding box. A point inside one or more boxes takes the postcode whose
point is nearest among those; outside every box (offshore, a Home zone that was never set) it takes the nearest
point overall, with `inside` False so the caller can treat it as a guess.

Postal Areas are the ABS's approximation of postcodes, so near an edge the answer can be the neighbour: setup
always shows it for the user to confirm or change. Pure: no Home Assistant imports.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

FORMAT = "eta_postcode_points"

# The first digit's state (with the ACT's ranges inside NSW's), for a sanity check against Home Assistant's
# time zone. Cross-border postcodes (4380 QLD/NSW...) and Jervis Bay (2540) can disagree: the user confirms anyway.
_ACT = ((200, 299), (2600, 2618), (2900, 2920))


@dataclass(frozen=True)
class Match:
    postcode: str
    inside: bool  # inside the postcode's bounding box (else the nearest anywhere: a guess)
    km: float  # from the postcode's representative point


def state_of(postcode: str) -> str | None:
    """'NSW' for 2580, 'ACT' for 2601; None when the postcode isn't 4 digits or is unknown."""
    if len(postcode) != 4 or not postcode.isdigit():
        return None
    number = int(postcode)
    if any(lo <= number <= hi for lo, hi in _ACT):
        return "ACT"
    first = postcode[0]
    if first == "0":
        return "NT" if number >= 800 else None
    return {"1": "NSW", "2": "NSW", "3": "VIC", "8": "VIC", "4": "QLD", "9": "QLD", "5": "SA", "6": "WA",
            "7": "TAS"}.get(first)


def _km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def find(table: dict[str, Any], lat: float, lon: float) -> Match | None:
    """The postcode for a point. `table` is the loaded data/postcodes.json."""
    if table.get("format") != FORMAT:
        raise ValueError("not a postcode points table")
    rows = table.get("postcodes") or {}
    best: tuple[float, str] | None = None
    nearest: tuple[float, str] | None = None
    for code, (plat, plon, south, west, north, east) in rows.items():
        km = _km(lat, lon, plat, plon)
        if nearest is None or km < nearest[0]:
            nearest = (km, code)
        if south <= lat <= north and west <= lon <= east and (best is None or km < best[0]):
            best = (km, code)
    if best is not None:
        return Match(best[1], True, round(best[0], 1))
    if nearest is not None:
        return Match(nearest[1], False, round(nearest[0], 1))
    return None
