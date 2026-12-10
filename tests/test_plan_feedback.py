"""scripts/plan_feedback.py: confirmations and reported problems on library plans."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import plan_feedback as fb  # noqa: E402
from _common import plan_files  # noqa: E402

from engine import validate_plan  # noqa: E402

TODAY = date(2026, 11, 21)
REL = "plans/AU/Electricity/NSW/CovaU/CovaU-SolarMaxTOU-NSW-EssentialEnergy-20260701.json"


@pytest.fixture
def root(tmp_path):
    """A copy of one library plan in a repo-shaped folder."""
    source = next(p for p in plan_files() if p.name == Path(REL).name)
    target = tmp_path / REL
    target.parent.mkdir(parents=True)
    plan = json.loads(source.read_text(encoding="utf-8"))
    for key in ("confirmations", "problems"):  # start clean, whatever the library plan has had
        plan.pop(key, None)
    plan["needs_review"] = True  # not yet reviewed, whatever the library plan is now
    target.write_text(json.dumps(plan), encoding="utf-8")
    return tmp_path


def load(root):
    return json.loads((root / REL).read_text(encoding="utf-8"))


def test_confirm_records_the_person_and_clears_needs_review(root):
    path = fb.plan_file(REL, root)
    assert fb.confirm(path, "octocat", 42, TODAY) == f"{path.name}: confirmed by octocat (1 of 2, 1 more needed)"
    assert load(root)["needs_review"] is True  # one isn't enough
    assert fb.confirm(path, "hubot", 43, TODAY) == f"{path.name}: confirmed by hubot (2 of 2, Confirmed)"
    plan = load(root)
    assert plan["needs_review"] is False
    assert plan["confirmations"] == [{"date": "2026-11-21", "by": "octocat", "issue": 42},
                                     {"date": "2026-11-21", "by": "hubot", "issue": 43}]
    assert validate_plan(plan, today=TODAY).ok  # the plan format accepts confirmations
    keys = list(plan)
    assert keys.index("confirmations") == keys.index("needs_review") + 1


def test_one_confirmation_per_account(root):
    path = fb.plan_file(REL, root)
    fb.confirm(path, "octocat", 42, TODAY)
    assert "already confirmed" in fb.confirm(path, "OctoCat", 43, TODAY)
    fb.confirm(path, "hubot", 44, TODAY)
    assert [c["by"] for c in load(root)["confirmations"]] == ["octocat", "hubot"]


def test_a_reported_problem_puts_it_back_to_needs_review(root):
    path = fb.plan_file(REL, root)
    fb.confirm(path, "octocat", 42, TODAY)
    fb.confirm(path, "hubot", 43, TODAY)
    fb.problem(path, 50, date(2026, 12, 1))
    plan = load(root)
    assert plan["needs_review"] is True
    assert len(plan["confirmations"]) == 2  # history kept
    assert plan["problems"] == [{"date": "2026-12-01", "issue": 50}]
    assert "Problem reported in #50 (2026-12-01)." in plan["notes"]
    assert validate_plan(plan, today=TODAY).ok
    fb.problem(path, 50, date(2026, 12, 1))
    assert load(root)["notes"].count("#50") == 1 and len(load(root)["problems"]) == 1
    # Only confirmations after the problem count; earlier confirmers may confirm the fixed plan again
    assert fb.current_confirmations(load(root)) == []
    fb.confirm(path, "octocat", 51, TODAY)
    assert load(root)["needs_review"] is True
    fb.confirm(path, "mona", 52, TODAY)
    assert load(root)["needs_review"] is False


@pytest.mark.parametrize("relative", [
    "plans/AU/Electricity/NSW/../../../etc/passwd.json", "plans/index.json", "plans/AU/Electricity/NSW/Missing.json",
    "/plans/AU/Electricity/NSW/X.json", "plans/AU/Electricity/NSW/X.json; rm -rf /",
])
def test_only_existing_library_plan_files(root, relative):
    with pytest.raises(fb.FeedbackError):
        fb.plan_file(relative, root)


@pytest.mark.parametrize("login", ["", "-x", "a b", "x" * 40, "$(whoami)"])
def test_only_github_user_names(root, login):
    with pytest.raises(fb.FeedbackError):
        fb.confirm(fb.plan_file(REL, root), login, 1, TODAY)


def test_a_renamed_file_is_followed(root):
    """A Confirm link made before scripts/rename_plans.py moved the file still reaches it."""
    moved = "plans/AU/Electricity/NSW/CovaU/CovaU-SolarMaxResidentialTOU-NSW-EssentialEnergy-20260701.json"
    (root / REL).rename(root / moved)
    (root / "plans" / "retired.json").write_text(json.dumps(
        {"plans": {REL: {"renamed": "2026-12-02", "replaced_by": moved}}}), encoding="utf-8")
    assert fb.plan_file(REL, root) == (root / moved).resolve()
    # A deleted (not renamed) plan is still refused
    (root / "plans" / "retired.json").write_text(json.dumps(
        {"plans": {REL: {"ended": "2025-06-30", "replaced_by": moved}}}), encoding="utf-8")
    with pytest.raises(fb.FeedbackError):
        fb.plan_file(REL, root)


# ----- "No longer available on Energy Made Easy" ---------------------------------------------------------------

def _vic(tmp_path, plan_id, **extra):
    path = tmp_path / f"{plan_id}.json"
    plan = {"retailer": "CovaU", "plan": "SolarMax Residential TOU", "region": "VIC", "dnsp": "Jemena",
            "plan_id": plan_id, "effective_from": "2026-08-12", "source": {"type": "EME"}, **extra}
    path.write_text(json.dumps(plan), encoding="utf-8")
    return path, plan


def _feed(*listed, fail=False):
    calls = []

    def fetch(url, headers):
        calls.append(url)
        if fail:
            raise OSError("down")
        return {"data": {"plans": [{"planId": i} for i in listed]}}
    fetch.calls = calls
    return fetch


def test_withdrawn_ends_plans_the_feed_no_longer_lists(tmp_path):
    gone, gone_plan = _vic(tmp_path, "COV803339MR")
    kept, kept_plan = _vic(tmp_path, "COV803340MR")
    library = {gone: gone_plan, kept: kept_plan}
    fetch = _feed("COV803340MR@VEC", "COV999999MR@VEC")
    result = fb.withdrawn([], ["COV803339MR", "cov803340mr", "COV000001MR"], 44, date(2026, 12, 4), fetch, library)
    assert [r.split("(")[1] for r in result["ended"]] == ["Jemena, COV803339MR)"]
    assert len(result["listed"]) == 1 and result["unknown"] == ["COV000001MR"] and not result["failed"]
    plan = json.loads(gone.read_text())
    assert plan["effective_to"] == "2026-12-04" and "issue #44" in plan["notes"]
    assert "effective_to" not in json.loads(kept.read_text())
    assert len(fetch.calls) == 1  # CovaU's list, read once


def test_withdrawn_keeps_a_plan_listed_in_a_newer_version(tmp_path):
    path, plan = _vic(tmp_path, "COV1117612MRE3", region="NSW", dnsp="Essential Energy")
    result = fb.withdrawn([path], [], 45, date(2026, 12, 4), _feed("COV1117612MRE4@EME"), {path: plan})
    assert result["listed"] and not result["ended"]


def test_withdrawn_ends_nothing_when_the_list_cant_be_read(tmp_path):
    path, plan = _vic(tmp_path, "COV803337MR")
    result = fb.withdrawn([path], [], 46, date(2026, 12, 4), _feed(fail=True), {path: plan})
    assert result["failed"] and not result["ended"]
    assert "effective_to" not in json.loads(path.read_text())


def test_withdrawn_only_checks_importer_made_plans(tmp_path):
    path, plan = _vic(tmp_path, "SYN1", source={"type": "retailer_page"})
    result = fb.withdrawn([path], [], 47, date(2026, 12, 4), _feed(), {path: plan})
    assert result["unchecked"] and not result["ended"]


def test_withdrawn_looks_in_every_feed_a_renamed_retailer_has(tmp_path):
    """1st Energy's ACT plans are on the energy-locals path ('Energy Locals Retail' in the AER's list): still listed
    there, so not ended."""
    path, plan = _vic(tmp_path, "LCL1116709MRE4", retailer="1st Energy", region="ACT", dnsp="Evoenergy")
    calls = []

    def fetch(url, headers):
        calls.append(url)
        return {"data": {"plans": [{"planId": "LCL1116709MRE4"}] if "/energy-locals/" in url else []}}
    result = fb.withdrawn([path], [], 47, date(2026, 12, 10), fetch, {path: plan})
    assert result["listed"] and not result["ended"]
    assert any("/energy-locals/" in u for u in calls) and any("/1st-energy/" in u for u in calls)
