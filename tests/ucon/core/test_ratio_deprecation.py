# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
test_ratio_deprecation
======================

Rung two of the linear-ratio retirement (#404), which raises the class rung
one set at v2.4.3 (#393).

[ADR 013] routes "a power of a small radix on unity" to ``Scale``, which makes
``fraction``, ``percent``, ``permille``, ``basis_point``, ``ppm`` and ``ppb``
units that were filed as units but are really scales. Per the deprecation
policy they got ``PendingDeprecationWarning`` first, ``DeprecationWarning``
next, and removal at 3.0.0. This cohort is on the second of those now, which
is the first rung a caller sees: Python's default filters show
``DeprecationWarning`` in ``__main__`` and keep ``PendingDeprecationWarning``
silent everywhere.

Nothing else about the rung changed. The scope, the messages and the firing
point are #393's, so these are that release's tests with the class advanced
rather than a second set beside them.

The warning fires at :class:`Number` construction rather than on attribute
access: ``ucon.units`` injects its units into the module dict at import, so a
module ``__getattr__`` never fires for them. Construction also catches the
unit however it was obtained.

What these tests pin:

1. Each of the six warns, with the category rung two requires, and no
   longer with rung one's.
2. A retiring unit is caught inside a product too, not just alone.
3. Ordinary units stay silent, and ``import ucon`` stays silent even with
   rung two promoted to an error.
4. The message carries what the policy demands: the removal version and a
   migration path.
5. Python's default filters show it, which is the whole of what this rung
   changes, and a cohort still on rung one stays silent beside it.
"""
import subprocess
import sys
import unittest
import warnings

from ucon import Number, Scale, units
from ucon.core import UnitFactor, UnitProduct
from ucon.core._types import _DEPRECATED_RATIO_UNITS


def _rung_two(fn):
    """Return the DeprecationWarning records ``fn`` emits.

    ``DeprecationWarning`` and ``PendingDeprecationWarning`` are siblings
    under ``Warning``, not parent and child, so this filter excludes the
    cohorts still on rung one rather than collecting them too.
    """
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fn()
    return [r for r in caught
            if issubclass(r.category, DeprecationWarning)]


class TestEachRetiringUnitWarns(unittest.TestCase):
    """All six units ADR 013 routes to ``Scale`` are covered."""

    def test_every_listed_unit_warns(self):
        for name, replacement in _DEPRECATED_RATIO_UNITS:
            with self.subTest(unit=name):
                unit = getattr(units, name)
                records = _rung_two(lambda u=unit: Number(1.0, u))
                self.assertEqual(len(records), 1)
                self.assertIn(name, str(records[0].message))

    def test_the_table_covers_adr_013s_list(self):
        """Guards against a unit being dropped from the table silently."""
        self.assertEqual(
            {name for name, _ in _DEPRECATED_RATIO_UNITS},
            {"fraction", "percent", "permille", "basis_point", "ppm", "ppb"},
        )


class TestTheWarningSaysWhatThePolicyRequires(unittest.TestCase):
    """CLAUDE.md: cite the migration path and the removal version."""

    def setUp(self):
        records = _rung_two(lambda: Number(50.0, units.percent))
        self.message = str(records[0].message)

    def test_cites_the_removal_version(self):
        self.assertIn("3.0.0", self.message)

    def test_cites_the_migration_path(self):
        self.assertIn("Scale", self.message)
        self.assertIn("units.one", self.message)

    def test_names_the_replacement_scale(self):
        self.assertIn("Scale.centi", self.message)

    def test_basis_point_points_at_the_exact_power(self):
        """Expressible only since #390; before that 10**-4 had no form."""
        records = _rung_two(lambda: Number(1.0, units.basis_point))
        self.assertIn("Scale.of(10, -4)", str(records[0].message))

    def test_is_rung_two_not_rung_two(self):
        records = _rung_two(lambda: Number(50.0, units.percent))
        self.assertIs(records[0].category, DeprecationWarning)
        self.assertNotIsInstance(records[0].message, PendingDeprecationWarning)


class TestProductsAreCaught(unittest.TestCase):
    """A retiring unit hides inside a product as readily as alone."""

    def test_a_factor_of_a_product_warns(self):
        product = UnitProduct({
            UnitFactor(units.gram, Scale.kilo): 1.0,
            UnitFactor(units.percent, Scale.one): 1.0,
        })
        records = _rung_two(lambda: Number(1.0, product))
        self.assertEqual(len(records), 1)
        self.assertIn("percent", str(records[0].message))


class TestSilenceWhereItBelongs(unittest.TestCase):
    """Rung two must not fire on ordinary use."""

    def test_an_ordinary_unit_is_silent(self):
        self.assertEqual(_rung_two(lambda: Number(1.0, units.meter)), [])

    def test_a_bare_number_is_silent(self):
        """The default empty product must not be inspected as a unit."""
        self.assertEqual(_rung_two(lambda: Number(1.0)), [])

    def test_a_scale_on_unity_is_silent(self):
        """The migration target itself must not warn."""
        target = UnitProduct({UnitFactor(units.one, Scale.centi): 1.0})
        self.assertEqual(_rung_two(lambda: Number(50.0, target)), [])


class TestTheDefaultFiltersShowIt(unittest.TestCase):
    """What rung two is for, measured where it is observable.

    These run out of process because the only honest way to assert what
    Python's default filters do is to leave them alone: ``resetwarnings()``
    clears the defaults rather than restoring them, and
    ``catch_warnings(record=True)`` installs an always-filter.
    """

    @staticmethod
    def _run(code, *flags):
        return subprocess.run(
            [sys.executable, "-I", *flags, "-c", code],
            capture_output=True,
            text=True,
        )

    def test_constructing_percent_is_visible_in_main(self):
        """Rung one was silent here; this is the rung callers see."""
        result = self._run(
            "from ucon import Number, units; Number(50.0, units.percent)"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("DeprecationWarning", result.stderr)
        self.assertIn("percent", result.stderr)
        self.assertIn("3.0.0", result.stderr)

    def test_a_cohort_still_on_rung_one_stays_silent(self):
        """The contrast that makes the previous test mean something."""
        result = self._run(
            "from ucon import Number, units; Number(1.0, units.decibel)"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")

    def test_import_ucon_emits_nothing(self):
        """Promoting rung two to an error must not break the import."""
        result = self._run("import ucon", "-W", "error::DeprecationWarning")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")


class TestTheMigrationTargetComputes(unittest.TestCase):
    """The warning points somewhere that gives the right number."""

    def test_percent_as_a_scale_on_unity(self):
        target = UnitProduct({UnitFactor(units.one, Scale.centi): 1.0})
        self.assertAlmostEqual(Number(50.0, target)._canonical_magnitude, 0.5)

    def test_basis_point_as_a_scale_on_unity(self):
        target = UnitProduct({UnitFactor(units.one, Scale.of(10, -4)): 1.0})
        self.assertAlmostEqual(Number(50.0, target)._canonical_magnitude, 0.005)


if __name__ == "__main__":
    unittest.main()
