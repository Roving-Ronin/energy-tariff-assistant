"""scripts/check_eme_plans.py with canned responses (no network)."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_eme_plans as chk  # noqa: E402
from test_importer_cdr import SOLARMAX  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIBRARY_FILE = "plans/AU/Electricity/NSW/CovaU/CovaU-SolarMaxTOU-NSW-EssentialEnergy-20260701.json"
TODAY = date(2026, 11, 20)


def library_solarmax():
    return json.loads((ROOT / "tests" / "fixtures" / "solarmax.json").read_text(encoding="utf-8"))


def fake(monkeypatch, plans, listed, fail_list=False):
    monkeypatch.setattr(chk, "to_check", lambda today, region=None: plans)
    monkeypatch.setattr(chk.eme, "fallback_brands", lambda: [
        {"name": "CovaU", "uri": "https://cdr.energymadeeasy.gov.au/covau", "brand": "covau"}])
    calls = []

    def fetch(url, headers):
        calls.append(url)
        if url.endswith("page=1"):
            if fail_list:
                raise OSError("HTTP 503")
            return {"data": {"plans": [{"planId": pid} for pid in listed]}}
        assert headers == {"x-v": "3"}
        if not url.endswith("/COV1117612MRE3@EME"):  # Energy Made Easy wants the ID as listed, suffix and all
            raise OSError(f"HTTP Error 404: Not Found ({url})")
        return SOLARMAX
    return fetch, calls


def test_statuses(monkeypatch):
    dearer = library_solarmax()
    dearer["import"]["periods"][0]["rate"] += 0.1  # the library copy has drifted
    other_network = library_solarmax()
    other_network["dnsp"] = "Ausgrid"
    gone = library_solarmax()
    gone["plan_id"] = "GONE1234567MRE1"
    plans = {"a.json": library_solarmax(), "b.json": dearer, "c.json": other_network, "d.json": gone}
    fetch, calls = fake(monkeypatch, plans, ["COV1117612MRE3@EME"])
    results, failed = chk.run(fetch, TODAY, pause=0, log=lambda *_: None)
    assert failed == []
    assert results["a.json"] == {"status": "matches", "checked": "2026-11-20"}
    assert results["b.json"]["status"] == "differs" and results["b.json"]["differences"] > 0
    assert results["c.json"]["status"] == "not_converted"  # Energy Made Easy has it on Essential Energy only
    assert results["d.json"]["status"] == "not_listed"
    assert sum("x-v" not in u and not u.endswith("page=1") for u in calls) == 1  # one detail per plan ID
    # Facts only: no prices or plan text
    assert all(set(r) <= {"status", "checked", "differences"} for r in results.values())


def test_not_listed_only_when_every_list_was_read(monkeypatch):
    fetch, _ = fake(monkeypatch, {"a.json": library_solarmax()}, [], fail_list=True)
    results, failed = chk.run(fetch, TODAY, pause=0, log=lambda *_: None)
    assert results == {} and failed and "plan list" in failed[0]


def test_merge_keeps_other_results_and_drops_gone_files():
    previous = {"plans": {LIBRARY_FILE: {"status": "differs", "checked": "2026-11-01", "differences": 2},
                          "plans/AU/Electricity/NSW/Gone.json": {"status": "matches", "checked": "2026-11-01"}}}
    assert chk.merge(previous, {}) == {LIBRARY_FILE: {"status": "differs", "checked": "2026-11-01", "differences": 2}}
    assert chk.merge(previous, {LIBRARY_FILE: {"status": "matches", "checked": "2026-11-20"}})[LIBRARY_FILE] == {
        "status": "matches", "checked": "2026-11-20"}


def test_to_check_skips_wa_and_ended_plans():
    plans = chk.to_check(date(2026, 12, 1))
    # The real library: SolarMax is in it under whichever file is current (the importer replaces files)
    assert plans and any(p.get("plan_id") == "COV1117612MRE3" for p in plans.values())
    assert not any(p["region"] == "WA" for p in plans.values())
    assert all(not p.get("effective_to") or p["effective_to"] >= "2026-12-01" for p in plans.values())
    assert set(chk.to_check(date(2026, 12, 1), "QLD")) <= {k for k, p in plans.items() if p["region"] == "QLD"}


def test_a_state_without_plans_looks_nothing_up(monkeypatch):
    fetch, calls = fake(monkeypatch, {}, [])
    assert chk.run(fetch, TODAY, region="TAS", pause=0) == ({}, [])
    assert calls == []


def test_results_then_merge(monkeypatch, tmp_path):
    """Each state's job writes --results; one job merges them into plans/checks.json."""
    checks = tmp_path / "checks.json"
    monkeypatch.setattr(chk, "CHECKS_PATH", checks)
    monkeypatch.setattr(chk, "run", lambda fetch, today, region=None: (
        {LIBRARY_FILE: {"status": "matches", "checked": "2026-11-20"}}, []))
    monkeypatch.setattr(sys, "argv", ["check_eme_plans.py", "--region", "NSW", "--results", str(tmp_path / "nsw.json")])
    assert chk.main() == 0
    assert not checks.exists()  # --results leaves plans/checks.json alone
    monkeypatch.setattr(sys, "argv", ["check_eme_plans.py", "--merge", str(tmp_path / "nsw.json")])
    assert chk.main() == 0
    assert json.loads(checks.read_text())["plans"] == {LIBRARY_FILE: {"status": "matches", "checked": "2026-11-20"}}
