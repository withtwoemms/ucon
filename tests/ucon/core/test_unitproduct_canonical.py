# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
test_unitproduct_canonical
==========================

Canonical-form contract for :class:`UnitProduct`.

The empty product (``UnitProduct({})``) is the multiplicative identity for
the Units group. These tests pin the algebraic guarantees that downstream
code is now allowed to rely on:

1. **Identity** — multiplying by an empty product preserves factors.
2. **Self-cancellation** — ``u / u`` yields the empty product.
3. **Idempotence** — ``UnitProduct(u.factors, u.canonical_scale)`` is
   structurally equal to ``u``.
4. **Canonical-form invariants** (per-UnitFactor grain):
   a. no *unity* factor survives in ``factors`` — the anonymous unity and
      the catalog's ``one``. **Amended by #318:** this read "no
      dimensionless (NONE-dim) factor survives" until a dimension-one unit
      that *names* a quantity was made to survive, so ``USD/h`` keeps its
      ``USD``. Only the multiplicative identity is dropped.
   b. no zero-exponent factor survives in ``factors``;
   c. at most one entry per distinct ``UnitFactor`` — i.e. per
      ``(unit_name, dimension, aliases, scale)`` tuple. Cross-scale
      variants of the same base unit (e.g. ``mg`` and ``kg``) are
      distinct UnitFactors and both survive; their scale ratio is
      recoverable via ``fold_scale()``.
   d. ``canonical_scale == 1.0`` whenever ``factors`` is non-empty.
      **Not enforced for a seeded product** — ``UnitProduct({m: 1.0}, 100.0)``
      keeps the seed, which conflicts with invariant 7; see #387, which is a
      question about what such a product means rather than an enforcement gap.
5. **Unity absorption** — the scale of a dropped *unity* factor is folded
   into ``canonical_scale`` instead of being silently discarded. **Narrowed
   by #318:** a named dimension-one factor is not dropped, so it carries its
   own scale on the factor and ``canonical_scale`` stays ``1.0``.
6. **Cross-scale preservation** — ``mg/kg`` retains both factors
   (shorthand ``"mg/kg"``), ``fold_scale() == 1e-6``, and downstream
   composition works: ``(mg/kg) * kg == mg``.
7. **Constructor seed** — the ``canonical_scale`` parameter is composed
   into the final value (and defaults to ``1.0``).
"""

from __future__ import annotations

import unittest

from ucon import Scale, Unit, UnitFactor, UnitProduct
from ucon.dimension import LENGTH, MASS, NONE


class TestEmptyProductIsIdentity(unittest.TestCase):
    """The empty UnitProduct acts as the multiplicative identity."""

    def setUp(self):
        self.meter = Unit(name="meter", dimension=LENGTH, aliases=("m",))
        self.m = UnitFactor(self.meter, Scale.one)

    def test_empty_product_has_no_factors(self):
        identity = UnitProduct({})
        self.assertEqual(identity.factors, {})

    def test_empty_product_canonical_scale_is_one(self):
        identity = UnitProduct({})
        self.assertEqual(identity.canonical_scale, 1.0)

    def test_empty_product_dimension_is_none(self):
        identity = UnitProduct({})
        self.assertEqual(identity.dimension, NONE)

    def test_multiplying_by_empty_preserves_factors(self):
        u = UnitProduct({self.m: 1.0})
        identity = UnitProduct({})
        product = UnitProduct({u: 1.0, identity: 1.0})
        self.assertEqual(product.factors, u.factors)

    def test_two_empty_products_are_equal(self):
        self.assertEqual(UnitProduct({}), UnitProduct({}))


class TestSelfCancellation(unittest.TestCase):
    """A unit divided by itself collapses to the empty product."""

    def setUp(self):
        self.meter = Unit(name="meter", dimension=LENGTH, aliases=("m",))
        self.m = UnitFactor(self.meter, Scale.one)

    def test_meter_over_meter_is_empty(self):
        cancelled = UnitProduct({UnitProduct({self.m: 1.0}): 1.0,
                                 UnitProduct({self.m: -1.0}): 1.0})
        self.assertEqual(cancelled.factors, {})

    def test_self_cancellation_canonical_scale_is_one(self):
        cancelled = UnitProduct({UnitProduct({self.m: 1.0}): 1.0,
                                 UnitProduct({self.m: -1.0}): 1.0})
        self.assertEqual(cancelled.canonical_scale, 1.0)


class TestIdempotence(unittest.TestCase):
    """Rebuilding a UnitProduct from its own factors yields an equal product."""

    def setUp(self):
        self.meter = Unit(name="meter", dimension=LENGTH, aliases=("m",))
        self.gram = Unit(name="gram", dimension=MASS, aliases=("g",))
        self.dimensionless = Unit(name="", dimension=NONE, aliases=())

    def test_simple_product_is_idempotent(self):
        m = UnitFactor(self.meter, Scale.one)
        original = UnitProduct({m: 2.0})
        rebuilt = UnitProduct(original.factors, original.canonical_scale)
        self.assertEqual(rebuilt.factors, original.factors)
        self.assertEqual(rebuilt.canonical_scale, original.canonical_scale)

    def test_absorbed_product_is_idempotent(self):
        # A dim=NONE factor with a non-unit scale absorbs into
        # canonical_scale; the rebuilt product must preserve both
        # (the empty factors) and the absorbed canonical_scale value.
        r = UnitFactor(self.dimensionless, Scale.kilo)
        original = UnitProduct({r: 1.0})
        rebuilt = UnitProduct(original.factors, original.canonical_scale)
        self.assertEqual(rebuilt.factors, original.factors)
        self.assertAlmostEqual(rebuilt.canonical_scale, original.canonical_scale)

class TestCanonicalFormInvariants(unittest.TestCase):
    """The canonical-form invariants must hold for every UnitProduct."""

    def setUp(self):
        self.meter = Unit(name="meter", dimension=LENGTH, aliases=("m",))
        self.dimensionless = Unit(name="", dimension=NONE, aliases=())
        self.m = UnitFactor(self.meter, Scale.one)
        self.r = UnitFactor(self.dimensionless, Scale.one)  # the unity

    def test_no_unity_factor_survives(self):
        # Mix one LENGTH factor with the unity: only LENGTH remains.
        u = UnitProduct({self.m: 1.0, self.r: 1.0})
        self.assertEqual([fu.name for fu in u.factors], ["meter"])

    def test_a_named_dimension_one_factor_does_survive(self):
        """#318 -- a currency is dimension-one and is not the identity.

        Dropping it made ``USD/h`` inexpressible: the money vanished from
        ``factors`` at construction, before any arithmetic.
        """
        usd = UnitFactor(Unit(name="USD", dimension=NONE, aliases=()), Scale.one)
        u = UnitProduct({usd: 1.0, self.m: 1.0})
        self.assertIn("USD", [fu.name for fu in u.factors])

    def test_no_zero_exponent_factor_survives(self):
        # A factor with exponent ~0 must be filtered out.
        u = UnitProduct({self.m: 1.0, UnitFactor(self.meter, Scale.one): 0.0})
        for exp in u.factors.values():
            self.assertGreater(abs(exp), 1e-12)

    def test_canonical_scale_is_one_when_factors_nonempty(self):
        # A plain product carries no cancelled-scale residue.
        u = UnitProduct({self.m: 1.0})
        self.assertEqual(u.canonical_scale, 1.0)


class TestDimensionlessAbsorption(unittest.TestCase):
    """Only the *identity* is dropped, and it composes an exact 1.0.

    #318 keeps a dimension-one factor that names a quantity -- a currency,
    and after the 3.0.0 retirement every count and ratio unit -- so these
    cases use the anonymous unity, which is what they were always about.
    #407 narrowed the drop further: the unity at ``Scale.one`` is the
    identity and folds, and a unity carrying any other scale survives,
    because that scale is the whole of what it denotes.
    """

    def setUp(self):
        self.dimensionless = Unit(name="", dimension=NONE, aliases=())

    def test_scaled_dimensionless_survives_as_a_factor(self):
        # It was dropped with its scale folded into canonical_scale until
        # #407, which left the magnitude right and nothing to render it.
        r = UnitFactor(self.dimensionless, Scale.kilo)
        u = UnitProduct({r: 1.0})
        self.assertEqual(u.factors, {r: 1.0})
        self.assertEqual(u.canonical_scale, 1.0)
        self.assertEqual(u.shorthand, "k")
        self.assertAlmostEqual(u.fold_scale(), 1000.0)

    def test_the_exponent_rides_on_the_surviving_factor(self):
        r = UnitFactor(self.dimensionless, Scale.kilo)
        u = UnitProduct({r: 2.0})
        self.assertEqual(u.factors, {r: 2.0})
        self.assertEqual(u.canonical_scale, 1.0)
        self.assertEqual(u.shorthand, "k\u00b2")
        self.assertAlmostEqual(u.fold_scale(), 1_000_000.0)

    def test_unit_scale_dimensionless_absorbs_to_one(self):
        # A dim=NONE factor with Scale.one carries scale=1, so absorption
        # is a no-op and the empty product remains canonical_scale == 1.0.
        r = UnitFactor(self.dimensionless, Scale.one)
        u = UnitProduct({r: 1.0})
        self.assertEqual(u.factors, {})
        self.assertEqual(u.canonical_scale, 1.0)


class TestCancellation(unittest.TestCase):
    """
    Same-scale pairs collapse to the empty product. Cross-scale pairs
    survive as distinct UnitFactors (per-UnitFactor grain): the algebra
    preserves user-provided scales so that downstream composition works
    (``mg/kg * kg == mg``). The numeric ratio is recoverable via
    ``fold_scale()``.
    """

    def setUp(self):
        self.gram = Unit(name="gram", dimension=MASS, aliases=("g",))

    def test_kg_over_kg_cancels(self):
        kg = UnitFactor(self.gram, Scale.kilo)
        cancelled = UnitProduct({UnitProduct({kg: 1.0}): 1.0,
                                 UnitProduct({kg: -1.0}): 1.0})
        self.assertEqual(cancelled.factors, {})
        self.assertEqual(cancelled.canonical_scale, 1.0)

    def test_mg_per_kg_preserves_both_factors(self):
        # Cross-scale variants are distinct UnitFactors; both survive.
        mg = UnitFactor(self.gram, Scale.milli)
        kg = UnitFactor(self.gram, Scale.kilo)
        ratio = UnitProduct({UnitProduct({mg: 1.0}): 1.0,
                             UnitProduct({kg: -1.0}): 1.0})
        self.assertIn(mg, ratio.factors)
        self.assertIn(kg, ratio.factors)
        self.assertAlmostEqual(ratio.factors[mg], 1.0)
        self.assertAlmostEqual(ratio.factors[kg], -1.0)

    def test_mg_per_kg_fold_scale_recovers_ratio(self):
        # The numeric ratio 10^-3 / 10^3 = 10^-6 is recoverable.
        mg = UnitFactor(self.gram, Scale.milli)
        kg = UnitFactor(self.gram, Scale.kilo)
        ratio = UnitProduct({UnitProduct({mg: 1.0}): 1.0,
                             UnitProduct({kg: -1.0}): 1.0})
        self.assertAlmostEqual(ratio.fold_scale(), 1e-6)

    def test_mg_per_kg_shorthand(self):
        mg = UnitFactor(self.gram, Scale.milli)
        kg = UnitFactor(self.gram, Scale.kilo)
        ratio = UnitProduct({UnitProduct({mg: 1.0}): 1.0,
                             UnitProduct({kg: -1.0}): 1.0})
        self.assertEqual(ratio.shorthand, "mg/kg")

    def test_mg_per_kg_composes_with_kg(self):
        # The dosage composition path: (mg/kg) * kg == mg.
        mg = UnitFactor(self.gram, Scale.milli)
        kg = UnitFactor(self.gram, Scale.kilo)
        ratio = UnitProduct({UnitProduct({mg: 1.0}): 1.0,
                             UnitProduct({kg: -1.0}): 1.0})
        composed = ratio * UnitProduct({kg: 1.0})
        self.assertEqual(composed.factors, {mg: 1.0})

    def test_cross_scale_product_is_idempotent(self):
        mg = UnitFactor(self.gram, Scale.milli)
        kg = UnitFactor(self.gram, Scale.kilo)
        original = UnitProduct({UnitProduct({mg: 1.0}): 1.0,
                                UnitProduct({kg: -1.0}): 1.0})
        rebuilt = UnitProduct(original.factors, original.canonical_scale)
        self.assertEqual(rebuilt.factors, original.factors)
        self.assertAlmostEqual(rebuilt.canonical_scale, original.canonical_scale)


class TestCanonicalScaleSeed(unittest.TestCase):
    """The constructor's ``canonical_scale`` parameter is a seed value."""

    def setUp(self):
        self.meter = Unit(name="meter", dimension=LENGTH, aliases=("m",))
        self.m = UnitFactor(self.meter, Scale.one)

    def test_seed_default_is_one(self):
        u = UnitProduct({self.m: 1.0})
        self.assertEqual(u.canonical_scale, 1.0)

    def test_seed_propagates_on_empty_product(self):
        # With no factors and no cancellation, the seed survives intact.
        u = UnitProduct({}, canonical_scale=3.5)
        self.assertEqual(u.factors, {})
        self.assertAlmostEqual(u.canonical_scale, 3.5)

    def test_seed_composes_with_a_surviving_scaled_unity(self):
        # The seed stays in ``canonical_scale`` and the unity's own scale
        # stays on the factor; the magnitude is their product either way.
        dimensionless = Unit(name="", dimension=NONE, aliases=())  # the unity
        r = UnitFactor(dimensionless, Scale.kilo)
        u = UnitProduct({r: 1.0}, canonical_scale=2.0)
        self.assertEqual(u.factors, {r: 1.0})
        self.assertAlmostEqual(u.canonical_scale, 2.0)
        self.assertAlmostEqual(u.fold_scale(), 2000.0)

    def test_seed_propagates_on_cross_scale_product(self):
        # Cross-scale variants survive as distinct factors; the seed
        # composes into canonical_scale alongside them.
        gram = Unit(name="gram", dimension=MASS, aliases=("g",))
        mg = UnitFactor(gram, Scale.milli)
        kg = UnitFactor(gram, Scale.kilo)
        u = UnitProduct({UnitProduct({mg: 1.0}): 1.0,
                         UnitProduct({kg: -1.0}): 1.0},
                        canonical_scale=2.0)
        self.assertIn(mg, u.factors)
        self.assertIn(kg, u.factors)
        self.assertAlmostEqual(u.canonical_scale, 2.0)


if __name__ == "__main__":
    unittest.main()


class TestCanonicalScaleParticipatesInIdentity(unittest.TestCase):
    """``canonical_scale`` is part of a product's identity.

    Invariant 4d permits a non-unit ``canonical_scale`` exactly when
    ``factors`` is empty — and that is the case identity used to miss.
    ``UnitProduct({}, 1.0)`` and ``UnitProduct({}, 100.0)`` compared equal and
    hashed equal while yielding magnitudes 100x apart, so equal objects were
    not interchangeable and were unsafe as dict or cache keys.
    """

    def test_differing_residual_scales_are_not_equal(self):
        self.assertNotEqual(UnitProduct({}, 1.0), UnitProduct({}, 100.0))

    def test_differing_residual_scales_do_not_collide(self):
        self.assertNotEqual(hash(UnitProduct({}, 1.0)), hash(UnitProduct({}, 100.0)))

    def test_the_magnitudes_they_yield_differ(self):
        """Why the above matters, rather than being a formality."""
        from ucon import Number
        self.assertEqual(Number(1, UnitProduct({}, 1.0)).canonical_magnitude, 1.0)
        self.assertEqual(Number(1, UnitProduct({}, 100.0)).canonical_magnitude, 100.0)

    def test_matching_residual_scales_are_still_equal(self):
        self.assertEqual(UnitProduct({}, 5.0), UnitProduct({}, 5.0))
        self.assertEqual(hash(UnitProduct({}, 5.0)), hash(UnitProduct({}, 5.0)))

    def test_a_plain_product_still_equals_its_unit(self):
        meter = Unit(name="meter", dimension=LENGTH, aliases=("m",))
        self.assertEqual(UnitProduct({UnitFactor(meter, Scale.one): 1.0}), meter)

    def test_a_product_carrying_a_residual_does_not_equal_a_bare_unit(self):
        """A plain ``Unit`` has no residual scale, so one that does differs."""
        meter = Unit(name="meter", dimension=LENGTH, aliases=("m",))
        seeded = UnitProduct({UnitFactor(meter, Scale.one): 1.0}, 100.0)
        self.assertNotEqual(seeded, meter)


class TestDerivedValueMemoization(unittest.TestCase):
    """
    ``shorthand`` and ``__hash__`` are memoized on the instance (#411).

    Both are pure functions of ``factors`` and ``canonical_scale``, which are
    written only by ``__init__``. These tests pin the two properties a cache
    must not disturb: the value has to match what the uncached computation
    would have produced, and cache warmth must not perturb equality or
    hashing between two products that compare equal.
    """

    def setUp(self):
        self.meter = Unit(name="meter", dimension=LENGTH, aliases=("m",))
        self.gram = Unit(name="gram", dimension=MASS, aliases=("g",))
        self.m = UnitFactor(self.meter, Scale.one)
        self.g = UnitFactor(self.gram, Scale.one)

    def _product(self):
        return UnitProduct({self.g: 1.0, self.m: -1.0})

    def test_shorthand_is_not_computed_until_asked(self):
        product = self._product()
        self.assertNotIn('_shorthand_cache', product.__dict__)

    def test_shorthand_is_memoized_after_first_access(self):
        product = self._product()
        first = product.shorthand
        self.assertIn('_shorthand_cache', product.__dict__)
        self.assertEqual(product.__dict__['_shorthand_cache'], first)

    def test_shorthand_is_stable_across_accesses(self):
        product = self._product()
        self.assertEqual(product.shorthand, product.shorthand)

    def test_shorthand_matches_the_uncached_computation(self):
        """Drop the cache and recompute; the second pass must agree."""
        product = self._product()
        cached = product.shorthand
        del product.__dict__['_shorthand_cache']
        self.assertEqual(product.shorthand, cached)

    def test_empty_product_shorthand_is_memoized(self):
        """The ``"1"`` early return is cached too, not re-derived."""
        identity = UnitProduct({})
        self.assertEqual(identity.shorthand, "1")
        self.assertEqual(identity.__dict__['_shorthand_cache'], "1")

    def test_hash_is_not_computed_until_asked(self):
        product = self._product()
        self.assertNotIn('_hash_cache', product.__dict__)

    def test_hash_is_memoized_after_first_call(self):
        product = self._product()
        first = hash(product)
        self.assertIn('_hash_cache', product.__dict__)
        self.assertEqual(product.__dict__['_hash_cache'], first)

    def test_hash_is_stable_across_calls(self):
        product = self._product()
        self.assertEqual(hash(product), hash(product))

    def test_hash_matches_the_uncached_formula(self):
        product = self._product()
        expected = hash((
            tuple(sorted(product.factors.items(), key=lambda x: x[0].name)),
            product.canonical_scale,
        ))
        self.assertEqual(hash(product), expected)

    def test_cache_warmth_does_not_perturb_equality(self):
        """
        One product's caches filled, the other's cold. They must still
        compare equal and hash equal -- a cache is not part of identity.
        """
        warm, cold = self._product(), self._product()
        warm.shorthand
        hash(warm)
        self.assertEqual(warm, cold)
        self.assertEqual(hash(warm), hash(cold))

    def test_memoization_preserves_the_residual_scale_distinction(self):
        """
        Invariant 4d survives caching: two empty products with differing
        residuals must not collide once both caches are warm.
        """
        one, hundred = UnitProduct({}, 1.0), UnitProduct({}, 100.0)
        self.assertNotEqual(hash(one), hash(hundred))   # cold: computed
        self.assertNotEqual(hash(one), hash(hundred))   # warm: served
