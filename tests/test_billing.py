"""engine/billing.py: when bill periods start."""

from __future__ import annotations

from datetime import date

import pytest

from engine.billing import BillingCycle


def test_monthly_on_a_day():
    cycle = BillingCycle(day=21)
    assert cycle.start_for(date(2025, 5, 19)) == date(2025, 4, 21)
    assert cycle.start_for(date(2025, 5, 21)) == date(2025, 5, 21)
    assert cycle.next_start(date(2025, 12, 21)) == date(2026, 1, 21)


def test_every_28_days():
    # GloBird: 4 Jun - 1 Jul, 2 Jul - 29 Jul, 30 Jul - 26 Aug 2026
    cycle = BillingCycle(mode="days", every=28, anchor=date(2026, 6, 4))
    assert cycle.start_for(date(2026, 7, 1)) == date(2026, 6, 4)
    assert cycle.start_for(date(2026, 7, 2)) == date(2026, 7, 2)
    assert cycle.start_for(date(2026, 8, 26)) == date(2026, 7, 30)
    assert cycle.start_for(date(2026, 6, 3)) == date(2026, 5, 7)  # before the anchor too
    assert cycle.next_start(date(2026, 7, 2)) == date(2026, 7, 30)


def test_meter_reads_start_by_hand():
    # CovaU: 15 Sep - 13 Oct, 14 Oct - 10 Nov 2026
    cycle = BillingCycle(mode="reads")
    assert cycle.start_for(date(2026, 9, 20)) == date(2026, 9, 1)  # nothing started: calendar months
    cycle = cycle.with_start(date(2026, 9, 15)).with_start(date(2026, 10, 14))
    assert cycle.start_for(date(2026, 10, 13)) == date(2026, 9, 15)
    assert cycle.next_start(date(2026, 9, 15)) == date(2026, 10, 14)
    assert cycle.start_for(date(2026, 11, 30)) == date(2026, 10, 14)
    assert cycle.next_start(date(2026, 10, 14)) is None  # the next read isn't known yet


def test_a_hand_start_wins_over_the_schedule():
    # Red Energy, monthly about the 21st: read on the 20th
    cycle = BillingCycle(day=21).with_start(date(2025, 5, 20))
    assert cycle.start_for(date(2025, 5, 20)) == date(2025, 5, 20)
    assert cycle.next_start(date(2025, 4, 21)) == date(2025, 5, 20)
    assert cycle.start_for(date(2025, 6, 21)) == date(2025, 6, 21)  # the schedule takes over again


def test_options_round_trip_and_old_entries():
    assert BillingCycle.from_options({"billing_day": 15}) == BillingCycle(day=15)  # before modes existed
    cycle = BillingCycle.from_options({"billing_mode": "days", "billing_every": 28, "billing_anchor": "2026-06-04",
                                       "billing_starts": ["2026-07-03"]})
    assert cycle.anchor == date(2026, 6, 4) and cycle.starts == (date(2026, 7, 3),)
    many = cycle
    for d in range(1, 10):
        many = many.with_start(date(2026, 8, d))
    assert len(many.starts) == 6 and many.starts[-1] == date(2026, 8, 9)


@pytest.mark.parametrize("bad", [{"mode": "weekly"}, {"day": 29}, {"mode": "days", "every": 28},
                                 {"mode": "days", "every": 3, "anchor": date(2026, 1, 1)}])
def test_bad_cycles(bad):
    with pytest.raises(ValueError):
        BillingCycle(**bad)


def test_next_scheduled_meter_read():
    # CovaU's "Next Scheduled Meter Read Date: 12 Feb 2027" (maintainer 2026-12-11): the next bill starts the day after
    from datetime import date as d

    cycle = BillingCycle.from_options({"billing_mode": "reads", "billing_starts": ["2026-11-12"],
                                       "billing_next_read": "2027-02-12"})
    assert cycle.start_for(d(2027, 2, 12)) == d(2026, 11, 12)  # the read day still belongs to this bill
    assert cycle.start_for(d(2027, 2, 13)) == d(2027, 2, 13)  # it rolls by itself
    assert cycle.next_start(d(2026, 11, 12)) == d(2027, 2, 13)  # so this bill is known to end
    assert BillingCycle.from_options({"billing_mode": "reads"}).starts == ()  # none given: as before
