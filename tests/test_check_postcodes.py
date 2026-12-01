"""check_postcodes.survey: counts postcode coverage in Energy Made Easy plan geography."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_postcodes  # noqa: E402


def plan(distributors, included=(), excluded=()):
    return {"geography": {"distributors": list(distributors), "includedPostcodes": list(included),
                          "excludedPostcodes": list(excluded)}}


def test_survey_counts_postcodes_and_boundaries():
    report = check_postcodes.survey({
        "https://x/one": [plan(["Ausgrid"], ["2000", "2148"]), plan(["Endeavour Energy"], ["2148", "2150"])],
        "https://x/two": [plan(["Essential Energy"]), plan(["Essential Energy"], excluded=["2580"]), {}],
    })
    assert report["totals"] == {"plans": 5, "no_geography": 1, "included": 2, "excluded": 1, "neither": 2}
    assert report["distributors"]["Ausgrid"] == {"plans": 1, "plans_with_postcodes": 1, "distinct_postcodes": 2}
    assert report["distributors"]["Essential Energy"]["plans_with_postcodes"] == 0
    assert report["postcodes_listed"] == 3 and report["shared_examples"] == {"2148": ["Ausgrid", "Endeavour Energy"]}
    assert "| Ausgrid | 1 | 1 | 2 |" in check_postcodes.markdown({**report, "checked": "2026-12-01", "detail": None})
