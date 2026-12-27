# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
test_unit_equality
==================

Short-circuit contract for `Unit.__eq__` and `UnitFactor.__eq__` (#423).

Both were reordered so the cheap, deciding comparison runs before the
expensive structural one. Reordering a conjunction of side-effect-free
comparisons cannot change a result, but two paths are easy to lose and are
pinned here:

1. A scaled `UnitFactor` is never equal to a plain `Unit`, because a `Unit`
   carries no scale. The scale check now decides this before the unit is
   compared at all.
2. `Unit.__eq__` short-circuits on raw alias bags being equal, falling back to
   `_norm` only when they differ. Bags that differ raw but normalize equal —
   blank and whitespace-only aliases are dropped — must still compare equal,
   which only the fallback can establish.
"""

from __future__ import annotations

import unittest

from ucon import Scale, Unit, UnitFactor, UnitProduct
from ucon.dimension import LENGTH, MASS


class TestUnitFactorAgainstPlainUnit(unittest.TestCase):
    """A `UnitFactor` equals a bare `Unit` only at `Scale.one`."""

    def setUp(self):
        self.meter = Unit(name="eq_m", dimension=LENGTH, aliases=("eqm",))
        self.gram = Unit(name="eq_g", dimension=MASS, aliases=("eqg",))

    def test_unity_scaled_factor_equals_its_unit(self):
        self.assertEqual(UnitFactor(self.meter, Scale.one), self.meter)

    def test_scaled_factor_does_not_equal_its_unit(self):
        """The deciding comparison: kilo is not one, whatever the unit is."""
        self.assertNotEqual(UnitFactor(self.meter, Scale.kilo), self.meter)

    def test_scaled_factor_does_not_equal_a_different_unit(self):
        self.assertNotEqual(UnitFactor(self.meter, Scale.kilo), self.gram)

    def test_unity_factor_does_not_equal_a_different_unit(self):
        self.assertNotEqual(UnitFactor(self.meter, Scale.one), self.gram)

    def test_factor_to_factor_equality_is_unaffected(self):
        self.assertEqual(UnitFactor(self.meter, Scale.kilo),
                         UnitFactor(self.meter, Scale.kilo))
        self.assertNotEqual(UnitFactor(self.meter, Scale.kilo),
                            UnitFactor(self.meter, Scale.one))


class TestAliasNormalizationFallback(unittest.TestCase):
    """
    Alias bags that differ raw but normalize equal must still compare equal.

    This is the path the raw-bag short-circuit skips over, so it is the one
    that would break silently if the fallback were dropped.
    """

    def _unit(self, aliases):
        return Unit(name="eq_alias", dimension=LENGTH, aliases=aliases)

    def test_blank_alias_is_ignored(self):
        self.assertEqual(self._unit(("q", "")), self._unit(("q",)))

    def test_whitespace_only_alias_is_ignored(self):
        self.assertEqual(self._unit(("q", "   ")), self._unit(("q",)))

    def test_blank_and_whitespace_normalize_alike(self):
        self.assertEqual(self._unit(("q", "")), self._unit(("q", "   ")))

    def test_identical_bags_are_equal(self):
        """The short-circuit itself."""
        self.assertEqual(self._unit(("q", "r")), self._unit(("q", "r")))

    def test_genuinely_different_aliases_are_not_equal(self):
        self.assertNotEqual(self._unit(("q",)), self._unit(("r",)))

    def test_a_dropped_alias_is_not_invented(self):
        """Normalizing must not make a unit with an extra real alias equal."""
        self.assertNotEqual(self._unit(("q", "r")), self._unit(("q",)))


class TestUnitEqualityFields(unittest.TestCase):
    """`name` is compared before `dimension`; neither may be skipped."""

    def test_differing_name_is_not_equal(self):
        a = Unit(name="eq_a", dimension=LENGTH, aliases=("x",))
        b = Unit(name="eq_b", dimension=LENGTH, aliases=("x",))
        self.assertNotEqual(a, b)

    def test_differing_dimension_is_not_equal(self):
        a = Unit(name="eq_same", dimension=LENGTH, aliases=("x",))
        b = Unit(name="eq_same", dimension=MASS, aliases=("x",))
        self.assertNotEqual(a, b)

    def test_equal_units_hash_equal(self):
        a = Unit(name="eq_h", dimension=LENGTH, aliases=("x",))
        b = Unit(name="eq_h", dimension=LENGTH, aliases=("x",))
        self.assertEqual(a, b)
        self.assertEqual(hash(a), hash(b))


class TestCrossTypeDelegation(unittest.TestCase):
    """`Unit.__eq__` delegates to `UnitProduct.__eq__`; that path still holds."""

    def setUp(self):
        self.meter = Unit(name="eq_xm", dimension=LENGTH, aliases=("eqxm",))

    def test_single_unity_factor_product_equals_the_bare_unit(self):
        product = UnitProduct({UnitFactor(self.meter, Scale.one): 1.0})
        self.assertEqual(product, self.meter)
        self.assertEqual(self.meter, product)

    def test_scaled_single_factor_product_does_not_equal_the_bare_unit(self):
        product = UnitProduct({UnitFactor(self.meter, Scale.kilo): 1.0})
        self.assertNotEqual(product, self.meter)
        self.assertNotEqual(self.meter, product)

    def test_product_carrying_a_residual_does_not_equal_the_bare_unit(self):
        product = UnitProduct({UnitFactor(self.meter, Scale.one): 1.0}, 100.0)
        self.assertNotEqual(product, self.meter)
        self.assertNotEqual(self.meter, product)


class TestIdentityShortCircuit(unittest.TestCase):
    """
    Every equality short-circuits on `self is other` (#425).

    All three are reflexive — each compared field (`name`, `dimension`, alias
    bags, `factors`, `canonical_scale`, `scale`) is reflexive itself, and none
    is NaN-like — so identity settles equality outright. On the conversion
    paths this is the common case rather than an edge case, because units come
    from the catalog and separate parses return the same instance.
    """

    def setUp(self):
        self.meter = Unit(name="eq_id_m", dimension=LENGTH, aliases=("eqidm",))
        self.factor = UnitFactor(self.meter, Scale.kilo)
        self.product = UnitProduct({UnitFactor(self.meter, Scale.one): 1.0})

    def test_a_unit_equals_itself(self):
        self.assertEqual(self.meter, self.meter)

    def test_a_unit_factor_equals_itself(self):
        self.assertEqual(self.factor, self.factor)

    def test_a_unit_product_equals_itself(self):
        self.assertEqual(self.product, self.product)

    def test_a_scaled_factor_equals_itself(self):
        """Identity wins even though this factor equals no plain Unit."""
        scaled = UnitFactor(self.meter, Scale.kilo)
        self.assertEqual(scaled, scaled)
        self.assertNotEqual(scaled, self.meter)

    def test_a_product_carrying_a_residual_equals_itself(self):
        """Identity must win over the residual-scale check, not bypass it."""
        seeded = UnitProduct({UnitFactor(self.meter, Scale.one): 1.0}, 100.0)
        self.assertEqual(seeded, seeded)
        self.assertNotEqual(seeded, self.meter)

    def test_an_empty_product_equals_itself(self):
        empty = UnitProduct({})
        self.assertEqual(empty, empty)

    def test_identity_agrees_with_structural_equality(self):
        """
        The short-circuit must not disagree with the comparison it skips: a
        distinct but structurally identical object stays equal.
        """
        twin = Unit(name="eq_id_m", dimension=LENGTH, aliases=("eqidm",))
        self.assertIsNot(twin, self.meter)
        self.assertEqual(twin, self.meter)
        self.assertEqual(hash(twin), hash(self.meter))
