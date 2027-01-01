# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
Tests for conversions involving a scaled product whose rendering collides
with a catalog unit's name (#395).

A single-factor ``UnitProduct`` carrying a non-unity scale renders as a scale
prefix joined to a symbol, and that string may name an unrelated catalog unit:
nano-mile renders ``nmi`` but ``nmi`` names the nautical mile; femto-metric_ton
renders ``ft`` but ``ft`` names the foot.  Such a product must convert from its
own structure and must never be re-resolved to the unit its rendering names.

Verifies that:
- A collision across dimensions raises DimensionMismatch rather than returning
  the source value wearing the target's name
- A collision within one dimension converts by magnitude, not by identity
- Spellings whose two readings denote the same quantity still convert
- Multi-factor products still resolve by registered name (Pa·s -> pascal_second)
- ``mole`` does not claim the single letter ``n``
"""
import unittest

from ucon import Number, UnitFactor, parse_unit
from ucon.core._types import Scale, UnitProduct
from ucon.graph import DimensionMismatch
from ucon.units import (
    byte,
    day,
    gram,
    henry,
    hour,
    inch,
    metric_ton,
    mile,
    nautical_mile,
    pascal,
    phot,
    poise,
    second,
    technical_atmosphere,
)


def _scaled(unit, scale):
    """A single-factor product at ``scale`` — what a prefix parse produces."""
    return UnitProduct({UnitFactor(unit, scale): 1.0})


class TestCrossDimensionCollisionRefused(unittest.TestCase):
    """A rendering collision must not carry a value across dimensions."""

    CASES = (
        ('ft', metric_ton, Scale.femto, 'foot'),
        ('min', inch, Scale.milli, 'minute'),
        ('kat', technical_atmosphere, Scale.kilo, 'katal'),
        ('cd', day, Scale.centi, 'candela'),
        ('mph', phot, Scale.milli, 'mile_per_hour'),
        ('pH', henry, Scale.pico, 'pH'),
        ('ph', hour, Scale.pico, 'phot'),
        ('dB', byte, Scale.deci, 'decibel'),
    )

    def test_cross_dimension_conversion_refuses(self):
        for rendering, base, scale, target in self.CASES:
            with self.subTest(rendering=rendering):
                source = _scaled(base, scale)
                self.assertEqual(source.shorthand, rendering)
                with self.assertRaises(DimensionMismatch):
                    Number(quantity=1.0, unit=source).to(target)


class TestSameDimensionCollisionConverts(unittest.TestCase):
    """Within one dimension no gate applies, so the magnitude must be right."""

    def test_nano_mile_is_not_the_nautical_mile(self):
        source = _scaled(mile, Scale.nano)
        self.assertEqual(source.shorthand, 'nmi')

        result = Number(quantity=1.0, unit=source).to(nautical_mile)

        # 1e-9 mile is 1.609344e-06 m, which is 8.689...e-10 nautical miles.
        # Asserted on `quantity`: `value` is rounded for display.
        self.assertAlmostEqual(result.quantity, 8.689762419006481e-10, places=20)

    def test_parsed_nmi_names_the_nautical_mile(self):
        """The spelling belongs to the catalog (#467); nano-mile is reached
        by structure (above), never by parsing the colliding rendering."""
        result = Number(quantity=1.0, unit=parse_unit('nmi')).to('m')

        self.assertAlmostEqual(result.quantity, 1852.0, places=9)


class TestAgreeingReadingsStillConvert(unittest.TestCase):
    """``kg`` renders kilo-gram and names the kilogram: the same quantity."""

    def test_kilogram_converts_to_itself(self):
        result = Number(quantity=1.0, unit=_scaled(gram, Scale.kilo)).to('kilogram')

        self.assertAlmostEqual(result.value, 1.0, places=12)


class TestMultiFactorNameBridgeRetained(unittest.TestCase):
    """The case the name resolution exists for must keep working."""

    def test_poise_and_pascal_second_interconvert(self):
        pascal_second = UnitProduct({
            UnitFactor(pascal, Scale.one): 1.0,
            UnitFactor(second, Scale.one): 1.0,
        })
        self.assertIsNone(pascal_second.as_unit())

        self.assertAlmostEqual(
            Number(quantity=1.0, unit=poise).to(pascal_second).value, 0.1, places=12
        )
        self.assertAlmostEqual(
            Number(quantity=1.0, unit=pascal_second).to(poise).value, 10.0, places=12
        )


class TestMoleDoesNotClaimN(unittest.TestCase):
    """``n`` is the quantity symbol for amount of substance, not a unit."""

    def test_fn_is_the_fortnight(self):
        self.assertEqual(parse_unit('fn').dimension, parse_unit('fortnight').dimension)

    def test_kn_is_the_knot(self):
        self.assertEqual(parse_unit('kn').dimension, parse_unit('knot').dimension)

    def test_mol_still_resolves(self):
        self.assertEqual(parse_unit('mol').dimension, parse_unit('mole').dimension)


if __name__ == '__main__':
    unittest.main()
