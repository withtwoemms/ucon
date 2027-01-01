# Copyright 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
"""A scale on the unity survives into the rendered product (#407).

``UnitProduct`` absorbed every unity factor into ``canonical_scale``, which
is a float. The magnitude came out right and the symbol went with the
factor, so three quantities five orders of magnitude apart all printed
``<50.0>``.

The fix is not a rendering table. ``UnitFactor`` already renders a scaled
unity correctly -- ``UnitFactor(one, centi)`` is ``'c'``, because the
unity's own shorthand is empty and only the prefix remains -- so the scale
had a symbol the whole time and absorption is what threw it away.
``Scale.one`` on unity really is the multiplicative identity and keeps
folding; anything else denotes its scale and survives as a factor.

Reconstructing the scale from ``canonical_scale`` was the alternative, and
it is the wrong direction: the float is exact and the symbol is not
recoverable from it. Named prefixes would come back by table lookup, but
#390's exact unnamed powers need the logarithm inverted and a rule for
which base to prefer, and a residual left by *cancellation* is
indistinguishable from an absorbed prefix of the same value. This project
declined inverting a float into a symbol once before, in #395.
"""

import pytest

from ucon import Number, Scale, UnitFactor, UnitProduct, units


def _unity_product(scale, exponent=1.0):
    return UnitProduct({UnitFactor(units.one, scale): exponent})


class TestTheScaleReachesTheRendering:
    """Acceptance 1-3: named, unnamed and identity scales each render."""

    def test_a_named_prefix_renders(self):
        assert str(Number(50.0, _unity_product(Scale.centi))) == '<50.0 c>'

    def test_an_unnamed_power_renders_as_itself(self):
        # #390 renders an unnamed member as ``10^-4``; nothing here coins a
        # symbol for it.
        assert str(Number(50.0, _unity_product(Scale.of(10, -4)))) == '<50.0 10^-4>'

    def test_a_binary_prefix_renders(self):
        assert str(Number(50.0, _unity_product(Scale.kibi))) == '<50.0 Ki>'

    def test_the_identity_renders_with_no_scale_noise(self):
        product = _unity_product(Scale.one)
        assert product.factors == {}
        assert product.canonical_scale == 1.0
        assert product.shorthand == '1'
        assert str(Number(50.0, product)) == '<50.0>'

    def test_the_three_the_issue_reported_no_longer_collide(self):
        rendered = {str(Number(50.0, _unity_product(s)))
                    for s in (Scale.centi, Scale.milli, Scale.micro, Scale.of(10, -4))}
        assert len(rendered) == 4, rendered


class TestTheRenderingAgreesWithTheMagnitude:
    """Acceptance 4: every member, against its own exact power."""

    @pytest.mark.parametrize('scale', list(Scale), ids=lambda s: s.name or s.shorthand)
    def test_to_base_matches_the_declared_power(self, scale):
        product = _unity_product(scale)
        assert Number(50.0, product).to_base().quantity == pytest.approx(
            50.0 * scale.value.evaluated, rel=1e-12)

    @pytest.mark.parametrize('scale', list(Scale), ids=lambda s: s.name or s.shorthand)
    def test_the_rendered_prefix_is_the_scales_own(self, scale):
        product = _unity_product(scale)
        expected = '1' if scale is Scale.one else scale.shorthand
        assert product.shorthand == expected

    @pytest.mark.parametrize('exponent', [2.0, -1.0, -2.0])
    def test_an_exponent_rides_on_the_factor_rather_than_the_residual(self, exponent):
        product = _unity_product(Scale.kilo, exponent)
        assert product.canonical_scale == 1.0
        assert product.fold_scale() == pytest.approx(1000.0 ** exponent)
        assert Number(1.0, product).to_base().quantity == pytest.approx(1000.0 ** exponent)


class TestTheCompoundCaseTheIssueDoesNotName:
    """Wider than reported: a scaled unity was dropped beside real factors too.

    The issue describes a product whose *only* factor is a scaled unity.
    Absorption never checked that, so a scaled unity alongside a genuine
    unit was absorbed as well, and the rendering then disagreed with the
    magnitude by the absorbed factor rather than merely omitting it.
    """

    def test_a_scaled_unity_beside_a_unit_kept_its_place(self):
        product = UnitProduct({UnitFactor(units.one, Scale.centi): 1.0,
                               UnitFactor(units.meter, Scale.one): 1.0})
        # Was ``<100.0 m>`` for a quantity whose base value is 1.0 metre.
        assert str(Number(100.0, product)) == '<100.0 c·m>'
        assert Number(100.0, product).to_base().quantity == pytest.approx(1.0)

    def test_a_scaled_unity_over_a_unit_kept_its_place(self):
        product = UnitProduct({UnitFactor(units.one, Scale.kilo): 1.0,
                               UnitFactor(units.second, Scale.one): -1.0})
        # Was ``<5.0 1/s>`` for a quantity whose base value is 5000 per second.
        assert str(Number(5.0, product)) == '<5.0 k/s>'
        assert Number(5.0, product).to_base().quantity == pytest.approx(5000.0)

    def test_arithmetic_reaches_it(self):
        # The path the issue says callers take: arithmetic yields products.
        ratio = Number(50.0, _unity_product(Scale.centi))
        assert str(ratio * Number(2.0, units.meter)) == '<100.0 c·m>'
        assert str(ratio * 2.0) == '<100.0 c>'
        assert str(ratio + ratio) == '<100.0 c>'


class TestTheCanonicalFormStillHolds:
    """The invariants #388 and #318 pinned, under the narrowed absorption."""

    @pytest.mark.parametrize('scale', [Scale.centi, Scale.of(10, -4), Scale.kibi, Scale.one])
    @pytest.mark.parametrize('exponent', [1.0, 2.0, -1.0])
    def test_rebuilding_from_the_canonical_pair_is_idempotent(self, scale, exponent):
        original = _unity_product(scale, exponent)
        rebuilt = UnitProduct(original.factors, original.canonical_scale)
        assert rebuilt.factors == original.factors
        assert rebuilt.canonical_scale == original.canonical_scale
        assert rebuilt == original
        assert hash(rebuilt) == hash(original)

    @pytest.mark.parametrize('scale', [Scale.centi, Scale.of(10, -4), Scale.kibi])
    def test_a_surviving_unity_leaves_the_residual_at_one(self, scale):
        # #388's invariant 4d: a non-unity residual is permitted only where
        # ``factors`` is empty. A surviving factor must not also carry one.
        product = _unity_product(scale)
        assert product.factors
        assert product.canonical_scale == 1.0

    def test_the_unity_is_still_the_identity_of_multiplication(self):
        product = UnitProduct({UnitFactor(units.one, Scale.one): 1.0,
                               UnitFactor(units.kilogram, Scale.one): 1.0})
        assert [factor.name for factor in product.factors] == ['kilogram']

    def test_the_dimension_is_unchanged_by_the_surviving_factor(self):
        product = UnitProduct({UnitFactor(units.one, Scale.centi): 1.0,
                               UnitFactor(units.meter, Scale.one): 1.0})
        assert product.dimension == units.meter.dimension
