"""scripts/prune_plans.py: deleting plans that ended long ago."""

from __future__ import annotations

from datetime import date
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import prune_plans  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def test_months_before():
    assert prune_plans.months_before(date(2026, 12, 1), 13) == date(2025, 11, 1)
    assert prune_plans.months_before(date(2027, 3, 31), 13) == date(2026, 2, 28)
    assert prune_plans.months_before(date(2026, 1, 15), 1) == date(2025, 12, 15)


def test_to_prune(monkeypatch, tmp_path):
    plans = {
        "plans/AU/Electricity/NSW/old.json": {"effective_to": "2025-10-31"},  # over 13 months: goes
        "plans/AU/Electricity/NSW/recent.json": {"effective_to": "2025-11-01"},  # exactly 13 months: stays
        "plans/AU/Electricity/NSW/current.json": {},
        "plans/AU/Electricity/NSW/kept.json": {"effective_to": "2020-01-01", "needs_review": False},
        "plans/AU/Electricity/NSW/reviewed.json": {"effective_to": "2020-01-01", "needs_review": False},  # reviewed: goes too
    }
    monkeypatch.setattr(prune_plans, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(prune_plans, "every_plan_file", lambda: [tmp_path / rel for rel in plans])
    monkeypatch.setattr(prune_plans, "load_json", lambda path: plans[path.relative_to(tmp_path).as_posix()])
    pruned = prune_plans.to_prune(date(2026, 12, 1), {"plans/AU/Electricity/NSW/kept.json"})
    assert sorted(pruned) == ["plans/AU/Electricity/NSW/old.json", "plans/AU/Electricity/NSW/reviewed.json"]


def test_retire_follows_replacements():
    previous = {"plans": {"plans/a.json": {"ended": "2024-06-30", "replaced_by": "plans/b.json"}}}
    pruned = {
        "plans/b.json": {"effective_to": "2025-06-30", "replaced_by": "plans/c.json"},  # c is still there
        "plans/x.json": {"effective_to": "2025-06-30"},
    }
    assert prune_plans.retire(pruned, previous) == {
        "plans/a.json": {"ended": "2024-06-30", "replaced_by": "plans/c.json"},  # b retired: on to c
        "plans/b.json": {"ended": "2025-06-30", "replaced_by": "plans/c.json"},
        "plans/x.json": {"ended": "2025-06-30"},
    }
    # A chain that ends in a retired plan with no replacement: no replacement
    dead = prune_plans.retire({"plans/y.json": {"effective_to": "2025-01-01", "replaced_by": "plans/x.json"}},
                              {"plans": {"plans/x.json": {"ended": "2025-06-30"}}})
    assert dead["plans/y.json"] == {"ended": "2025-01-01"}


def test_the_tests_reference_plans_are_kept():
    """Every real library file a test reads is on the keep list, so pruning never breaks CI."""
    keep = prune_plans.load_keep()
    used = set()
    for path in [*ROOT.glob("tests/*.py"), *ROOT.glob("tests_ha/*.py")]:
        text = path.read_text(encoding="utf-8")
        used |= set(re.findall(r"plans/AU/Electricity/[A-Z]+/\w+/[\w.-]+\.json", text))
        used |= {f"plans/AU/Electricity/{s}/{r}/{n}"
                 for s, r, n in re.findall(r'PLANS / "AU" / "Electricity" / "([A-Z]+)" / "(\w+)" / "([\w.-]+\.json)"', text)}
    real = {rel for rel in used if (ROOT / rel).exists()}
    assert real and real <= keep
