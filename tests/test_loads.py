"""engine.loads: a plan's controlled loads matched to the household's two controlled-load meters."""

from __future__ import annotations

from engine.loads import default_slots, load_slots, slot_number


def test_the_number_in_the_name_picks_the_slot():
    assert slot_number("controlled_load_2") == 2
    assert slot_number("general_controlled_load_1_usage") == 1
    assert slot_number("x", "CL2 (Tariff 33)") == 2
    assert slot_number("super_economy_tariff_31", "Super Economy (Tariff 31)") is None


def test_unnumbered_loads_take_the_free_slots_in_order():
    assert default_slots([("controlled_load_2", "Controlled Load 2")]) == {"controlled_load_2": 2}
    assert default_slots([("single_rate_controlled_load", None), ("single_rate_controlled_load_2", None)]) == {
        "single_rate_controlled_load": 1, "single_rate_controlled_load_2": 2}
    assert default_slots([("a", None), ("b", None), ("c", None)]) == {"a": 1, "b": 2, "c": 0}
    # two loads claiming 1: the second takes the next free slot
    assert default_slots([("cl1_day", "CL1 day"), ("cl1_night", "CL1 night")]) == {"cl1_day": 1, "cl1_night": 2}


def test_the_entry_override_wins_for_loads_it_still_has():
    loads = [("controlled_load_2", "Controlled Load 2")]
    assert load_slots(loads) == {2: "controlled_load_2"}
    assert load_slots(loads, {"controlled_load_2": 1, "gone": 2}) == {1: "controlled_load_2"}
    assert load_slots(loads, {"controlled_load_2": 0}) == {}
