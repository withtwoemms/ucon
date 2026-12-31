# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
test_rung_one_deprecation
=========================

Rung one for the three cohorts v2.4.3 held out (#405).

v2.4.3 excluded them on one principle: a warning that cannot name a path a
caller can take is noise. At the time every target landed at v3.2.0. [ADR 014]
moves the count units' target to v3.0.0 as a count label, and the other two
need rung one somewhere in 2.x or they cannot be removed at v3.0.0 without
skipping the ladder.

The cohorts and their targets, per [ADR 014] §10:

- the logarithmic ratios (``bel``, ``decibel``, ``neper``, ``nines``) take the
  logarithmic chart
- the count units (``each``, ``flop``, ``op``, ``instruction``, ``cycle``,
  ``request``, ``event``) take a count label
- the residual tag surface, which is the angle family, takes kinds on unity

The three are disjoint, and together with ``_DEPRECATED_RATIO_UNITS`` they
cover every unit in the catalog carrying a builtin pseudo-dimension tag.

What these tests pin:

1. Every unit in all three cohorts warns, with the category rung one requires.
2. Each message names its own cohort's replacement and the removal version.
3. A cohort unit is caught inside a product too, not just alone.
4. ``import ucon`` stays silent, and ordinary units stay silent.
5. Nothing changes behaviourally.
"""
import importlib
import subprocess
import sys
import unittest
import warnings

from ucon import Number, Scale, units
from ucon.core import UnitFactor, UnitProduct
from ucon.core._types import _DEPRECATED_RATIO_NAMES, _RUNG_ONE_COHORTS, _RUNG_ONE_NAMES

LOGARITHMIC, COUNT, ANGLE = (cohort for cohort, _ in _RUNG_ONE_COHORTS)


def _rung_one(fn):
    """Return the PendingDeprecationWarning records ``fn`` emits."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fn()
    return [r for r in caught
            if issubclass(r.category, PendingDeprecationWarning)]


class TestEveryCohortUnitWarns(unittest.TestCase):
    """Acceptance 1: all three cohorts emit at ``Number`` construction."""

    def test_every_listed_unit_warns_exactly_once(self):
        for name in sorted(_RUNG_ONE_NAMES):
            with self.subTest(unit=name):
                unit = getattr(units, name)
                records = _rung_one(lambda u=unit: Number(1.0, u))
                self.assertEqual(len(records), 1)
                self.assertIn(name, str(records[0].message))

    def test_the_cohorts_cover_the_issues_lists(self):
        """Guards against a unit being dropped from a row silently."""
        self.assertEqual(set(LOGARITHMIC), {"bel", "decibel", "neper", "nines"})
        self.assertEqual(
            set(COUNT),
            {"each", "flop", "op", "instruction", "cycle", "request", "event"},
        )
        self.assertEqual(
            set(ANGLE),
            {"radian", "degree", "gradian", "turn", "arcminute", "arcsecond",
             "steradian", "square_degree"},
        )

    def test_the_cohorts_are_disjoint_from_each_other_and_the_ratio_table(self):
        """One row per name, so no unit warns twice."""
        self.assertEqual(
            len(_RUNG_ONE_NAMES),
            len(LOGARITHMIC) + len(COUNT) + len(ANGLE),
        )
        self.assertEqual(_RUNG_ONE_NAMES & _DEPRECATED_RATIO_NAMES, frozenset())

    def test_the_cohorts_exhaust_the_tagged_catalog(self):
        """Every tagged unit now sits in some rung-one row.

        This is what makes the tags cohort the angle family and nothing
        else: the other rows already name the rest.
        """
        tagged = {
            name for name in dir(units)
            if not name.startswith("_")
            and getattr(getattr(units, name), "dimension", None) is not None
            and getattr(getattr(units, name).dimension, "tag", None) is not None
        }
        self.assertEqual(tagged - _RUNG_ONE_NAMES - _DEPRECATED_RATIO_NAMES, set())


class TestEachMessageNamesItsOwnTarget(unittest.TestCase):
    """Acceptance 2: the replacement is the cohort's, not a generic one."""

    def _message(self, unit_name):
        records = _rung_one(
            lambda: Number(1.0, getattr(units, unit_name))
        )
        return str(records[0].message)

    def test_every_message_cites_the_removal_version(self):
        for name in sorted(_RUNG_ONE_NAMES):
            with self.subTest(unit=name):
                self.assertIn("3.0.0", self._message(name))

    def test_the_logarithmic_ratios_name_the_chart(self):
        for name in LOGARITHMIC:
            with self.subTest(unit=name):
                self.assertIn("logarithmic chart", self._message(name))

    def test_the_count_units_name_the_count_label(self):
        for name in COUNT:
            with self.subTest(unit=name):
                message = self._message(name)
                self.assertIn("count label", message)
                self.assertIn("count signature", message)

    def test_the_tags_name_kinds_on_unity(self):
        for name in ANGLE:
            with self.subTest(unit=name):
                message = self._message(name)
                self.assertIn("Kind", message)
                self.assertIn("kinds on unity", message)

    def test_each_message_cites_its_governing_adr(self):
        self.assertIn("013-the-vector-is-the-only-carrier", self._message("decibel"))
        self.assertIn("014-counting-is-not-measuring", self._message("each"))
        self.assertIn("014-counting-is-not-measuring", self._message("radian"))

    def test_is_rung_one_not_rung_two(self):
        records = _rung_one(lambda: Number(1.0, units.decibel))
        self.assertIs(records[0].category, PendingDeprecationWarning)
        self.assertNotIsInstance(records[0].message, DeprecationWarning)


class TestProductsAreCaught(unittest.TestCase):
    """Acceptance 3: a cohort unit hides inside a product as readily as alone."""

    def test_a_count_unit_as_a_factor_warns(self):
        product = UnitProduct({
            UnitFactor(units.each, Scale.one): 1.0,
            UnitFactor(units.second, Scale.one): -1.0,
        })
        records = _rung_one(lambda: Number(1.0, product))
        self.assertEqual(len(records), 1)
        self.assertIn("each", str(records[0].message))

    def test_an_angle_unit_as_a_factor_warns(self):
        product = UnitProduct({
            UnitFactor(units.radian, Scale.one): 1.0,
            UnitFactor(units.second, Scale.one): -1.0,
        })
        records = _rung_one(lambda: Number(1.0, product))
        self.assertEqual(len(records), 1)
        self.assertIn("radian", str(records[0].message))

    def test_two_cohort_units_in_one_product_each_warn(self):
        """Both factors are count-tagged: mixing tags is its own TypeError,
        which predates this rung and is not what is under test here."""
        product = UnitProduct({
            UnitFactor(units.flop, Scale.one): 1.0,
            UnitFactor(units.request, Scale.one): -1.0,
        })
        records = _rung_one(lambda: Number(1.0, product))
        self.assertEqual(len(records), 2)
        self.assertEqual(
            {"flop", "request"},
            {name for name in ("flop", "request")
             if any(name in str(r.message) for r in records)},
        )


class TestSilenceWhereItBelongs(unittest.TestCase):
    """Acceptance 4: rung one must not fire on ordinary use or on import."""

    def test_an_ordinary_unit_is_silent(self):
        self.assertEqual(_rung_one(lambda: Number(1.0, units.meter)), [])

    def test_a_bare_number_is_silent(self):
        self.assertEqual(_rung_one(lambda: Number(1.0)), [])

    def test_the_unity_unit_is_silent(self):
        target = UnitProduct({UnitFactor(units.one, Scale.one): 1.0})
        self.assertEqual(_rung_one(lambda: Number(1.0, target)), [])

    def test_import_ucon_emits_nothing(self):
        """A fresh interpreter with the rung promoted to an error.

        Runs out of process because ``ucon`` is already imported here, so
        a reimport would not re-execute module bodies.
        """
        result = subprocess.run(
            [sys.executable, "-I", "-W", "error::PendingDeprecationWarning",
             "-c", "import ucon"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")

    def test_declaring_the_builtin_tags_stays_silent(self):
        """The builtin four retire with the TOML schema, not here."""
        dimension = importlib.import_module("ucon.dimension")
        with warnings.catch_warnings():
            warnings.simplefilter("error", PendingDeprecationWarning)
            attrs, _ = dimension._build_standard_dimensions()
        self.assertLessEqual({"angle", "solid_angle", "ratio", "count"}, set(attrs))


class TestNothingChangesBehaviourally(unittest.TestCase):
    """Acceptance 5: rung one is silent under default filters and inert."""

    def test_the_rung_is_silent_under_default_filters(self):
        """Out of process, because the only honest way to assert what
        Python's *default* filters do is to leave them alone.
        ``resetwarnings()`` clears the defaults rather than restoring them,
        and ``catch_warnings(record=True)`` installs an always-filter.
        """
        result = subprocess.run(
            [sys.executable, "-I", "-c",
             "from ucon import Number, units\n"
             "Number(1.0, units.decibel)\n"
             "Number(1.0, units.each)\n"
             "Number(1.0, units.radian)\n"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")

    def test_construction_still_yields_the_same_quantity(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", PendingDeprecationWarning)
            self.assertEqual(Number(6.0, units.each).quantity, 6.0)
            self.assertEqual(Number(6.0, units.each).unit, units.each)
            self.assertEqual(Number(2.0, units.radian).unit, units.radian)

    def test_arithmetic_on_a_cohort_unit_is_unchanged(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", PendingDeprecationWarning)
            total = Number(6.0, units.each) + Number(2.0, units.each)
            self.assertEqual(total.quantity, 8.0)

    def test_conversion_on_a_cohort_unit_is_unchanged(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", PendingDeprecationWarning)
            turns = Number(1.0, units.turn).to(units.degree)
            self.assertAlmostEqual(turns.quantity, 360.0)


if __name__ == "__main__":
    unittest.main()
