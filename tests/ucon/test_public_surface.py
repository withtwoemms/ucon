# Copyright 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0

"""Tests for the declared public surface.

CLAUDE.md states that public symbols ship through ``ucon/__init__.py``
only. These tests hold the top-level package to that: every name the
package advertises resolves, and the ontology-loading surface that the
guides instruct readers to use is reachable from ``ucon`` directly
rather than from a submodule.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import ucon
from ucon import (
    JoinPolicy,
    JoinRefused,
    Kind,
    KindLattice,
    load_aspects_file,
    load_kinds_file,
    parse_aspects_payload,
    parse_kinds_payload,
)
from ucon.aspects import AspectForest


KIND_FIXTURES = Path(__file__).parent / "kinds" / "fixtures"
ASPECT_FIXTURES = Path(__file__).parent / "aspects" / "fixtures"

ONTOLOGY_SURFACE = (
    "JoinPolicy",
    "JoinRefused",
    "load_aspects_file",
    "load_kinds_file",
    "parse_aspects_payload",
    "parse_kinds_payload",
)


# --------- the declared surface is coherent ---------

def test_every_advertised_name_resolves():
    unresolvable = [name for name in ucon.__all__ if not hasattr(ucon, name)]
    assert unresolvable == []


def test_all_has_no_duplicates():
    assert len(ucon.__all__) == len(set(ucon.__all__))


# --------- the ontology surface is reachable from the top level ---------

@pytest.mark.parametrize("name", ONTOLOGY_SURFACE)
def test_ontology_symbol_is_an_attribute(name):
    assert hasattr(ucon, name)


@pytest.mark.parametrize("name", ONTOLOGY_SURFACE)
def test_ontology_symbol_is_advertised(name):
    assert name in ucon.__all__


def test_top_level_symbols_are_the_submodule_symbols():
    # Re-export, not reimplementation: the old import paths keep working
    # and resolve to the same objects.
    import ucon.kinds
    import ucon.parsing.aspects
    import ucon.parsing.kinds

    assert JoinPolicy is ucon.kinds.JoinPolicy
    assert JoinRefused is ucon.kinds.JoinRefused
    assert load_kinds_file is ucon.parsing.kinds.load_kinds_file
    assert parse_kinds_payload is ucon.parsing.kinds.parse_kinds_payload
    assert load_aspects_file is ucon.parsing.aspects.load_aspects_file
    assert parse_aspects_payload is ucon.parsing.aspects.parse_aspects_payload


# --------- the surface does the work it advertises ---------

def test_load_kinds_file_from_top_level():
    lattice = load_kinds_file(KIND_FIXTURES / "simple_energy.ucon.toml")
    assert isinstance(lattice, KindLattice)
    assert "energy" in lattice


def test_load_aspects_file_from_top_level():
    forest = load_aspects_file(ASPECT_FIXTURES / "radsafe.ucon.toml")
    assert isinstance(forest, AspectForest)


def test_parse_kinds_payload_from_top_level():
    lattice = parse_kinds_payload({
        "kinds": [
            {"name": "money", "dimension": "count", "join_policy": "refuse"},
            {"name": "holding", "dimension": "count", "parent": "money"},
        ]
    })
    assert isinstance(lattice, KindLattice)
    assert lattice.get("holding").parent.name == "money"


def test_join_policy_and_refusal_are_usable_from_the_top_level():
    # The import line the currency guide now prints.
    money = Kind("money", dimension=ucon.Dimension.count,
                 join_policy=JoinPolicy.REFUSE)
    holding = Kind("holding", dimension=ucon.Dimension.count, parent=money)
    income = Kind("income", dimension=ucon.Dimension.count, parent=money)
    lattice = KindLattice([money, holding, income])

    ancestor, policy = lattice.lca(holding, income)
    assert ancestor.name == "money"
    assert policy is JoinPolicy.REFUSE
    assert issubclass(JoinRefused, Exception)
