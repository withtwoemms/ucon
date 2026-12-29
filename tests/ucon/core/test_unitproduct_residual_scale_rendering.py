# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""Rendering of numeric scales left behind by unity absorption (#407)."""

import pytest

from ucon import Number, Scale, UnitFactor, UnitProduct, units


@pytest.mark.parametrize("scale", list(Scale), ids=lambda scale: scale.name or "unnamed")
def test_named_scale_survives_as_the_only_unity_factor(scale):
    product = UnitProduct({UnitFactor(units.one, scale): 1.0})
    number = Number(50.0, product)
    expected = "<50.0>" if scale is Scale.one else f"<50.0 {scale.shorthand}>"

    assert str(number) == expected
    assert number.to_base().quantity == pytest.approx(50.0 * scale.value.evaluated, rel=1e-14, abs=0.0)


@pytest.mark.parametrize(
    ("scale", "shorthand"),
    [
        (Scale.of(10, -4), "10^-4"),
        (Scale.of(2, -7), "2^-7"),
        (Scale.of(2, 100), "2^100"),
        (Scale.of(10, 0.3), "10^0.3"),
        (Scale.of(2, 0.5), "2^0.5"),
        (Scale.of(10, 0.123456789012345), "10^0.123456789012345"),
    ],
)
def test_unnamed_scale_survives_as_the_only_unity_factor(scale, shorthand):
    product = UnitProduct({UnitFactor(units.one, scale): 1.0})
    number = Number(50.0, product)

    assert scale.shorthand == shorthand
    assert product.shorthand == shorthand
    assert str(number) == f"<50.0 {shorthand}>"
    assert number.to_base().quantity == pytest.approx(50.0 * scale.value.evaluated, rel=1e-14, abs=0.0)


def test_unity_scale_stays_unadorned():
    product = UnitProduct({UnitFactor(units.one, Scale.one): 1.0})
    number = Number(50.0, product)

    assert product.factors == {}
    assert product.canonical_scale == 1.0
    assert product.shorthand == "1"
    assert str(number) == "<50.0>"
    assert number.to_base().quantity == 50.0


@pytest.mark.parametrize("residual", [0.0, -1.0, 3.5, float("inf"), float("-inf"), float("nan")])
def test_unrecognized_residual_keeps_identity_rendering(residual):
    assert UnitProduct({}, residual).shorthand == "1"


def test_scalar_multiplication_preserves_rendered_scale():
    product = UnitProduct({UnitFactor(units.one, Scale.centi): 1.0})

    assert str(Number(50.0, product) * 2.0) == "<100.0 c>"
