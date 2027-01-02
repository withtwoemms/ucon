"""Regression for withtwoemms/ucon#408: Number(UnitFactor).to_base()."""
import unittest

from ucon import Number, UnitFactor, Scale
from ucon.units import meter


class TestNumberUnitFactorToBase(unittest.TestCase):
    def test_to_base_accepts_bare_unitfactor(self):
        n = Number(50.0, UnitFactor(meter, Scale.centi))
        converted = n.to_base()
        self.assertAlmostEqual(converted.quantity, 0.5)
        self.assertEqual(str(converted), str(Number(50.0, UnitFactor(meter, Scale.centi)).to_base()))
        # Construction remains valid for str() and to_base()
        self.assertIn("cm", str(n))
        self.assertIsInstance(converted, Number)

    def test_canonical_magnitude_accepts_bare_unitfactor(self):
        n = Number(50.0, UnitFactor(meter, Scale.centi))
        self.assertAlmostEqual(n.canonical_magnitude, 0.5)
