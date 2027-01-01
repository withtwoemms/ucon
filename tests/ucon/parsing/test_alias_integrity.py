# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
The declared-alias invariant (#467).

Every alias the catalog declares must resolve, and must resolve to its
own unit: ``1 <alias>`` equals ``1 <unit>``. Before this invariant,
prefix decomposition ran ahead of direct lookup and 17 declared aliases
silently resolved to a different quantity ('cd' — the SI symbol for
candela — read as centi-day; 'nmi' read as nano-mile, same dimension,
off by nine orders of magnitude) while three operator-bearing aliases
('J/m2', 'm/s2', 'm2/s') never parsed at all.
"""

import unittest

from ucon import active_system, parse
from ucon.resolver import parse_unit


class TestDeclaredAliasIntegrity(unittest.TestCase):
    """Every declared alias resolves to its own unit."""

    def test_every_declared_alias_round_trips(self):
        failures = []
        for name, unit in sorted(active_system().units.items()):
            for alias in unit.aliases:
                if not alias:
                    continue
                try:
                    back = parse(f"1 {alias}").to(name)
                except Exception as exc:
                    failures.append(f"{alias!r} on {name!r}: {type(exc).__name__}")
                    continue
                if abs(float(back.quantity) - 1.0) > 1e-9:
                    failures.append(
                        f"{alias!r} on {name!r}: off by ×{float(back.quantity):.3g}"
                    )
        self.assertEqual(
            failures, [],
            f"{len(failures)} declared aliases do not resolve to their unit",
        )

    def test_shadowed_spellings_reach_their_units(self):
        # The headline casualties of prefix-first resolution, by name.
        from ucon import units
        self.assertEqual(parse_unit("cd"), units.candela)    # not centi-day
        self.assertEqual(parse_unit("pt").name, "pint")      # not pico-tonne
        self.assertEqual(parse_unit("kt").name, "knot")      # not kilo-tonne
        self.assertEqual(
            parse_unit("nmi").name, "nautical_mile"          # not nano-mile
        )

    def test_operator_bearing_aliases_parse_whole(self):
        self.assertEqual(parse_unit("J/m2").name, "joule_per_square_meter")
        self.assertEqual(parse_unit("m/s2").name, "meter_per_second_squared")
        self.assertEqual(parse_unit("m2/s").name, "square_meter_per_second")

    def test_undeclared_spellings_still_decompose(self):
        # Prefix decomposition remains the fallback for spellings the
        # catalog does not claim.
        self.assertAlmostEqual(float(parse("1 km").to("meter").quantity), 1000.0)
        self.assertAlmostEqual(float(parse("1 mL").to("liter").quantity), 1e-3)
        self.assertAlmostEqual(float(parse("1 GB").to("byte").quantity), 1e9)

    def test_case_variants_do_not_hijack_prefixed_readings(self):
        # 'fT' is femto-tesla although 'ft' names the foot: the
        # case-insensitive fallback stays behind decomposition.
        self.assertAlmostEqual(float(parse("1 fT").to("tesla").quantity), 1e-15)
