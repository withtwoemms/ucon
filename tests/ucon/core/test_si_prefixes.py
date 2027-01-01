# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
test_si_prefixes
================

The ten conventional SI prefixes ``Scale`` was missing (#406).

``quetta``, ``ronna``, ``yotta``, ``zetta``, ``exa``, ``atto``, ``zepto``,
``yocto``, ``ronto`` and ``quecto`` were absent from an enum that already
named the other 21. Since #390 (v2.4.2) the conventional prefixes are a
*registry* over :class:`Exponent` rather than the set of representable
scales, so every one of these ten powers was already exact and already
reachable through :meth:`Scale.of`. What was missing was only the name:
``Scale.of(10, 30)`` returned an unnamed member rendering ``10^30``, and now
returns :attr:`Scale.quetta`.

That makes the change additive, and these tests pin the three places a name
is observable:

1. **The members** exist with their conventional symbols, and
   :meth:`Scale.of` returns them by identity at the matching power.
2. **The derived tables** account for them. :meth:`Scale.all` and
   :meth:`Scale.by_value` are built by iterating ``Scale``, and
   :meth:`Scale.nearest` answers from the same iteration, so extending the
   named range moves where it clamps.
3. **The parser** accepts the ten symbols, and the eight catalog symbols the
   new single-letter prefixes would otherwise have claimed still resolve to
   their units.

The third is the one with teeth. Introducing ``a``, ``y``, ``z``, ``r``,
``q``, ``E``, ``Y``, ``Z``, ``R`` and ``Q`` as prefixes put eight existing
symbols within reach of prefix decomposition: ``yd`` would have parsed as
yocto-day rather than yard. When decomposition ran before direct lookup
they were rescued one at a time via ``_PRIORITY_ALIASES``; since #467
declared names win outright, and the eight are protected by being what
they always were — declared aliases.
"""
import unittest

from ucon import Scale, parse_unit, units
from ucon.core._types import Number
from ucon.resolver import (
    _SCALE_PREFIXES,
    _UNIT_REGISTRY,
    _UNIT_REGISTRY_CASE_SENSITIVE,
    _lookup_factor,
    _resolve_base_for_prefix,
)

# (name, symbol, power) for the ten this issue named.
NEW_PREFIXES = (
    ("quetta", "Q", 30),
    ("ronna", "R", 27),
    ("yotta", "Y", 24),
    ("zetta", "Z", 21),
    ("exa", "E", 18),
    ("atto", "a", -18),
    ("zepto", "z", -21),
    ("yocto", "y", -24),
    ("ronto", "r", -27),
    ("quecto", "q", -30),
)

# Catalog symbols the new single-letter prefixes could otherwise decompose.
CLAIMED_SYMBOLS = (
    ("Eh", "hartree"),
    ("ah", "ampere_hour"),
    ("asb", "apostilb"),
    ("at", "technical_atmosphere"),
    ("au", "astronomical_unit"),
    ("qt", "quart"),
    ("rd", "rod"),
    ("yd", "yard"),
)


class TestTheMembers(unittest.TestCase):
    """Each prefix is a named member at its conventional power and symbol."""

    def test_every_prefix_is_named(self):
        for name, symbol, power in NEW_PREFIXES:
            with self.subTest(prefix=name):
                scale = Scale[name]
                self.assertEqual(scale.name, name)
                self.assertEqual(scale.shorthand, symbol)
                self.assertEqual(scale.alias, name)
                self.assertEqual(scale.value.parts(), (10, power))

    def test_of_returns_the_named_member(self):
        """The power was already exact; ``of`` now answers with the name."""
        for name, _symbol, power in NEW_PREFIXES:
            with self.subTest(prefix=name):
                self.assertIs(Scale.of(10, power), Scale[name])
                self.assertIsNotNone(Scale.of(10, power)._name_)

    def test_no_member_is_added_at_ten_to_the_minus_four(self):
        """``‱`` would be a symbol this project coined, not one it represents.

        ADR 013 §2's "one member is added" for ``basis_point`` was withdrawn
        by its 2026-11-22 amendment, because #390 made 10⁻⁴ exactly
        representable without a name.
        """
        self.assertIsNone(Scale.of(10, -4)._name_)
        self.assertEqual(Scale.of(10, -4).name, "10^-4")


class TestTheDerivedTables(unittest.TestCase):
    """``all()``, ``by_value()`` and ``nearest()`` iterate ``Scale``."""

    def test_all_accounts_for_every_prefix(self):
        table = Scale.all()
        for name, _symbol, power in NEW_PREFIXES:
            with self.subTest(prefix=name):
                self.assertEqual(table[(10, power)], name)

    def test_by_value_accounts_for_every_prefix(self):
        """Every member keeps its own key.

        ``by_value`` rounded to fifteen decimal places before #406, which is
        the identity down to ``femto`` and sends every power below it to
        ``0.0``, so the five sub-femto prefixes would have shared one key.
        """
        table = Scale.by_value()
        self.assertEqual(len(table), len(list(Scale)))
        for name, _symbol, _power in NEW_PREFIXES:
            with self.subTest(prefix=name):
                self.assertEqual(table[Scale[name].value.evaluated], name)

    def test_nearest_clamps_at_the_new_ends(self):
        """Extending the named range moves where ``nearest`` clamps.

        #390 recorded ``femto`` as the bottom of the table. It is ``quecto``
        now, and ``quetta`` is the top.
        """
        self.assertIs(Scale.nearest(1e-30), Scale.quecto)
        self.assertIs(Scale.nearest(1e-40), Scale.quecto)
        self.assertIs(Scale.nearest(1e30), Scale.quetta)
        self.assertIs(Scale.nearest(1e40), Scale.quetta)

    def test_nearest_answers_within_the_newly_named_range(self):
        """A value that used to clamp to ``femto`` now lands on a prefix."""
        self.assertIs(Scale.nearest(1e-18), Scale.atto)
        self.assertIs(Scale.nearest(1e-21), Scale.zepto)
        self.assertIs(Scale.nearest(1e-24), Scale.yocto)
        self.assertIs(Scale.nearest(1e18), Scale.exa)


class TestTheParser(unittest.TestCase):
    """The shorthand map is derived from the enum, so the symbols resolve."""

    def test_every_symbol_is_a_prefix(self):
        for name, symbol, _power in NEW_PREFIXES:
            with self.subTest(prefix=name):
                self.assertIs(_SCALE_PREFIXES[symbol], Scale[name])

    def test_every_symbol_decomposes_against_a_unit(self):
        for name, symbol, power in NEW_PREFIXES:
            with self.subTest(prefix=name):
                unit, scale = _lookup_factor(f"{symbol}m")
                self.assertEqual(unit.name, "meter")
                self.assertIs(scale, Scale[name])

    def test_a_scaled_quantity_reaches_base(self):
        self.assertAlmostEqual(
            Number(3.0, Scale.quetta * units.meter).to_base().quantity,
            3e30,
            delta=3e30 * 1e-12,
        )
        self.assertAlmostEqual(
            Number(3.0, Scale.quecto * units.meter).to_base().quantity,
            3e-30,
            delta=3e-30 * 1e-12,
        )


class TestTheClaimedSymbols(unittest.TestCase):
    """Eight symbols would read as a new prefix plus a scalable unit.

    The named unit wins, as ``ft`` already does against femto-tonne —
    since #467 because declared names resolve before decomposition.
    """

    def test_each_claimed_symbol_still_names_its_unit(self):
        for symbol, unit_name in CLAIMED_SYMBOLS:
            with self.subTest(symbol=symbol):
                unit, scale = _lookup_factor(symbol)
                self.assertEqual(unit.name, unit_name)
                self.assertIs(scale, Scale.one)

    def test_each_claimed_symbol_is_a_declared_alias(self):
        """Pinned so a later prefix addition cannot quietly reclaim one.

        Declared aliases win over decomposition (#467), so declaration
        in the case-sensitive registry is the whole of the protection.
        """
        for symbol, _unit_name in CLAIMED_SYMBOLS:
            with self.subTest(symbol=symbol):
                self.assertIn(symbol, _UNIT_REGISTRY_CASE_SENSITIVE)

    def test_parse_unit_agrees(self):
        """The guard holds through the public entry point, not just the lookup."""
        for symbol, unit_name in CLAIMED_SYMBOLS:
            with self.subTest(symbol=symbol):
                self.assertEqual(parse_unit(symbol).name, unit_name)

    def test_no_other_catalog_symbol_is_shadowed(self):
        """The eight are the whole of what the ten prefixes could claim.

        A later catalog addition whose symbol starts with one of the ten
        fails here rather than silently resolving to a scaled unit.
        """
        claimed = {symbol for symbol, _ in CLAIMED_SYMBOLS}
        symbols = {symbol for _name, symbol, _power in NEW_PREFIXES}
        shadowed = set()
        for candidate in set(_UNIT_REGISTRY) | set(_UNIT_REGISTRY_CASE_SENSITIVE):
            for symbol in symbols:
                if not candidate.startswith(symbol) or len(candidate) <= len(symbol):
                    continue
                base = _resolve_base_for_prefix(candidate[len(symbol):], graph=None)
                if base is not None and base.scalable:
                    shadowed.add(candidate)
        self.assertEqual(shadowed, claimed)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
