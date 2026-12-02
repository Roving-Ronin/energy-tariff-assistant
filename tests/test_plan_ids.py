"""engine/plan_ids.py: plan IDs typed by people, their lookup file and family."""

from __future__ import annotations

from engine.plan_ids import (
    clean_plan_id,
    plan_family,
    plan_id_key,
    plan_ids_of,
    plan_version,
)


def test_clean_plan_id():
    assert clean_plan_id(" cov1117612mre3@EME ") == "COV1117612MRE3"
    assert clean_plan_id("COV 1117612 MRE3") == "COV1117612MRE3"
    assert clean_plan_id("   ") is None
    assert clean_plan_id(None) is None


def test_plan_id_key():
    assert plan_id_key("COV1117612MRE3") == "COV"
    assert plan_id_key("1st1234MRE1") == "1ST"
    assert plan_id_key("A2") == "A2"  # WA's tariff names
    assert plan_id_key("") is None


def test_family_and_version():
    assert plan_family("COV1117612MRE3") == "COV1117612MRE"
    assert plan_version("COV1117612MRE3") == 3
    assert plan_family("ORI1202124MRE12") == "ORI1202124MRE"
    assert plan_version("ORI1202124MRE12") == 12
    # No version: its own family
    assert plan_family("A2") == "A2"
    assert plan_version("A2") is None


def test_plan_ids_of():
    assert plan_ids_of({"plan_id": "COV1118747SRE1"}) == ["COV1118747SRE1"]
    assert plan_ids_of({"plan_id": "COV1118747SRE1", "plan_ids": ["COV1118747SRE1", "cov1118750sre1@EME"]}) == [
        "COV1118747SRE1", "COV1118750SRE1"]
    assert plan_ids_of({}) == [] and plan_ids_of(None) == []
