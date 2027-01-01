# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
test_conversion_plan_memo
=========================

Tests for the conversion-plan memo ``Number.to`` consults (#409).

The memo stores the *dispatch* a conversion arrives at (which of the
three exit paths applies, its map or factor, its licensing context and
its residual-scale correction), keyed on ``(src, dst)`` and hosted on the
``Graph``. Hosting it there makes graph identity the memo's address
rather than part of its key, which matters because ``Graph.__eq__``
(``ucon/conversion.py``) nulls ``__hash__`` and no cheap consistent
digest of a graph exists.

Every test here except the structural three describes behaviour that
held before the memo existed. They are the statement of what the memo
must not change, not a description of it.

**The strict verdict is not in the memo, and this file is where that is
pinned.** The design recorded on the issue put ``strict`` in the key and
had the plan carry the verdict, on the reasoning that
``contains_unit_by_identity`` is a pure function of ``(graph, src)``. It
is, but the key is a *value* key, and ``dataclasses.replace`` on a
frozen ``Unit`` yields an instance that is ``==`` to the catalog's and
therefore shares its key, while being exactly the case ``strict=True``
exists to refuse. A plan carrying a refusal derived for a foreign clone
would be served to the genuine unit, and vice versa. So the plan records
only *whether* its path consults the guard, and ``Number.to`` runs the
check per call against its own source object.

That also keeps the memo's invalidation identical to
``_conversion_cache``'s: ``add_edge`` and nothing else. Had it held the
verdict it would have needed clearing in ``register_unit`` too, which
writes the ``_name_registry_cs`` that ``contains_unit_by_identity``
consults for units participating only in product edges.
"""

from __future__ import annotations

import dataclasses
import unittest
import warnings

import ucon
from ucon import (
    Number,
    Unit,
    UnitDefinitionMismatch,
    use,
)
from ucon.conversion import Graph, LinearMap


def _foreign_unit_for(name: str) -> Unit:
    """Return a structurally-equal but identity-distinct clone of a unit.

    The same helper ``tests/ucon/system/test_strict_resolution.py`` uses:
    ``dataclasses.replace`` on a frozen dataclass gives a fresh instance
    that is ``==`` but not ``is`` the catalog's, which is the precondition
    for the strict-mode guard to fire.
    """
    existing = ucon.active_system().units[name]
    return dataclasses.replace(existing)


class TestTheStrictScopeIsNotServedAPermissivePlan(unittest.TestCase):
    """The guard runs per call, so neither scope answers for the other."""

    def test_a_permissive_plan_does_not_license_a_strict_call(self):
        s = ucon.active_system()
        foot = s.units["foot"]
        foreign = _foreign_unit_for("meter")
        n = Number(1.0, foreign)

        with use(s, strict=False):
            out = n.to(foot)
        self.assertAlmostEqual(out.quantity, 3.28084, places=4)

        # Same source, same target, same graph. Only the scope differs,
        # and the scope is what decides.
        with self.assertRaises(UnitDefinitionMismatch):
            n.to(foot)

    def test_a_strict_plan_does_not_refuse_a_permissive_call(self):
        s = ucon.active_system()
        foot = s.units["foot"]
        foreign = _foreign_unit_for("meter")
        n = Number(1.0, foreign)

        with self.assertRaises(UnitDefinitionMismatch):
            n.to(foot)

        with use(s, strict=False):
            out = n.to(foot)
        self.assertAlmostEqual(out.quantity, 3.28084, places=4)

    def test_an_identity_good_source_converts_in_both_scopes(self):
        s = ucon.active_system()
        n = Number(1.0, s.units["meter"])
        foot = s.units["foot"]

        strict_out = n.to(foot)
        with use(s, strict=False):
            permissive_out = n.to(foot)
        self.assertEqual(strict_out.quantity, permissive_out.quantity)

    def test_a_foreign_clone_does_not_poison_the_genuine_unit(self):
        """The load-bearing one: a clone and the catalog share a plan key.

        ``dataclasses.replace`` gives a ``Unit`` that is ``==`` to the
        catalog's, so both land on the same ``(src, dst)`` entry. If the
        plan carried the clone's strict refusal, the genuine unit would
        inherit it.
        """
        s = ucon.active_system()
        graph = s.conversion_graph.copy()
        foot = s.units["foot"]
        foreign = _foreign_unit_for("meter")

        self.assertEqual(foreign, s.units["meter"])
        self.assertIsNot(foreign, s.units["meter"])

        with self.assertRaises(UnitDefinitionMismatch):
            Number(1.0, foreign).to(foot, graph=graph)

        out = Number(1.0, s.units["meter"]).to(foot, graph=graph)
        self.assertAlmostEqual(out.quantity, 3.28084, places=4)

    def test_the_genuine_unit_does_not_license_a_foreign_clone(self):
        """And the reverse order, since a dict serves whichever came first."""
        s = ucon.active_system()
        graph = s.conversion_graph.copy()
        foot = s.units["foot"]

        Number(1.0, s.units["meter"]).to(foot, graph=graph)

        with self.assertRaises(UnitDefinitionMismatch):
            Number(1.0, _foreign_unit_for("meter")).to(foot, graph=graph)

    def test_the_refusal_names_the_callers_own_object(self):
        """``UnitDefinitionMismatch.unit`` is asserted by identity.

        ``tests/ucon/system/test_strict_resolution.py`` pins
        ``assertIs(cm.exception.unit, foreign_meter)``, so the refusal has
        to report this call's source rather than whichever value-equal
        object happened to derive the plan.
        """
        s = ucon.active_system()
        graph = s.conversion_graph.copy()
        foot = s.units["foot"]

        first = _foreign_unit_for("meter")
        second = _foreign_unit_for("meter")
        with self.assertRaises(UnitDefinitionMismatch) as cm:
            Number(1.0, first).to(foot, graph=graph)
        self.assertIs(cm.exception.unit, first)

        with self.assertRaises(UnitDefinitionMismatch) as cm:
            Number(1.0, second).to(foot, graph=graph)
        self.assertIs(cm.exception.unit, second)


class TestRegisteringAUnitFlipsTheVerdict(unittest.TestCase):
    """``register_unit`` writes a registry the strict guard reads.

    No cache clearing is involved, because the guard is live, but the
    scenario is the one that ruled the recorded design out, so it stays
    measured.
    """

    def test_a_refused_source_converts_once_registered(self):
        s = ucon.active_system()
        graph = s.conversion_graph.copy()
        foot = s.units["foot"]
        foreign = _foreign_unit_for("meter")
        n = Number(1.0, foreign)

        with self.assertRaises(UnitDefinitionMismatch):
            n.to(foot, graph=graph)

        # `register_unit` puts `foreign` in `_name_registry_cs` under its
        # own name, which is the second lookup
        # `contains_unit_by_identity` performs. The verdict flips.
        graph.register_unit(foreign)

        out = n.to(foot, graph=graph)
        self.assertAlmostEqual(out.quantity, 3.28084, places=4)


class TestAddingAnEdgeClearsThePlan(unittest.TestCase):
    """``add_edge`` already clears the three caches; the memo joins them."""

    @staticmethod
    def _two_unit_graph():
        meter = ucon.active_system().units["meter"]
        alpha = Unit(name="alpha", dimension=meter.dimension)
        beta = Unit(name="beta", dimension=meter.dimension)
        graph = Graph()
        graph.register_unit(alpha)
        graph.register_unit(beta)
        graph.add_edge(src=alpha, dst=beta, map=LinearMap(2.0))
        return graph, alpha, beta

    def test_an_overwritten_edge_changes_the_result(self):
        graph, alpha, beta = self._two_unit_graph()
        n = Number(1.0, alpha)

        self.assertEqual(n.to(beta, graph=graph).quantity, 2.0)

        graph.add_edge(src=alpha, dst=beta, map=LinearMap(3.0), overwrite=True)

        self.assertEqual(n.to(beta, graph=graph).quantity, 3.0)

    def test_every_cache_field_on_the_graph_is_cleared(self):
        """The guard that keeps a fifth cache from being forgotten.

        ``add_edge`` clears four dicts by name. Nothing makes that list
        grow when a field is added, so this test derives the list from
        the dataclass instead: a new ``*_cache`` field that ``add_edge``
        does not clear fails here rather than going stale in service.
        """
        graph, alpha, beta = self._two_unit_graph()
        Number(1.0, alpha).to(beta, graph=graph)
        graph.scale_class(alpha)

        names = [f.name for f in dataclasses.fields(graph)
                 if f.name.endswith("_cache")]
        self.assertEqual(len(names), 4, names)

        populated = [n for n in names if len(getattr(graph, n)) > 0]
        self.assertEqual(sorted(populated), sorted(names), "a cache went unexercised")

        graph.add_edge(src=alpha, dst=beta, map=LinearMap(3.0), overwrite=True)

        still_held = {n: dict(getattr(graph, n)) for n in names
                      if len(getattr(graph, n)) > 0}
        self.assertEqual(still_held, {})


class TestThePlanIsPerGraph(unittest.TestCase):
    """Graph identity is the memo's address, so nothing is shared."""

    def test_the_memo_is_a_graph_field(self):
        graph = Graph()
        self.assertIsInstance(graph._conversion_plan_cache, dict)
        self.assertEqual(graph._conversion_plan_cache, {})

    def test_two_graphs_do_not_share_plans(self):
        s = ucon.active_system()
        first = s.conversion_graph.copy()
        second = s.conversion_graph.copy()
        n = Number(1.0, s.units["meter"])
        foot = s.units["foot"]

        n.to(foot, graph=first)

        self.assertGreater(len(first._conversion_plan_cache), 0)
        self.assertEqual(second._conversion_plan_cache, {})

    def test_a_copy_starts_with_no_plans(self):
        s = ucon.active_system()
        source = s.conversion_graph.copy()
        n = Number(1.0, s.units["meter"])
        n.to(s.units["foot"], graph=source)
        self.assertGreater(len(source._conversion_plan_cache), 0)

        # A copy is made to be extended, and an extension clears the memo
        # anyway. Starting empty is what `_conversion_cache` already does.
        self.assertEqual(source.copy()._conversion_plan_cache, {})


class TestThePerCallArgumentsStayOutOfThePlan(unittest.TestCase):
    """The plan holds the license; the tail stays per call."""

    def test_a_repeated_conversion_is_bit_identical(self):
        s = ucon.active_system()
        graph = s.conversion_graph.copy()
        n = Number(1.0, s.units["meter"])
        foot = s.units["foot"]

        first = n.to(foot, graph=graph).quantity
        second = n.to(foot, graph=graph).quantity
        self.assertEqual(first, second)

    def test_uncertainty_is_not_memoized(self):
        s = ucon.active_system()
        graph = s.conversion_graph.copy()
        meter = s.units["meter"]
        foot = s.units["foot"]

        # Warm the plan with a Number carrying no uncertainty, then
        # convert one that does: the plan is the same, the result is not.
        bare = Number(1.0, meter).to(foot, graph=graph)
        self.assertIsNone(bare.uncertainty)

        measured = Number(1.0, meter, uncertainty=0.1).to(foot, graph=graph)
        self.assertIsNotNone(measured.uncertainty)
        self.assertAlmostEqual(measured.uncertainty, 0.328084, places=5)

    def test_the_scale_only_path_still_ignores_factor_uncertainty(self):
        """The one corner the unified apply could have changed silently.

        ``Number.to`` used to build its result three times over, once per
        exit path, and the scale-only copy ignored
        ``propagate_factor_uncertainty`` while the other two honoured it.
        A ``fold_scale`` ratio is exact and carries no factor uncertainty
        to propagate, so that was right, but nothing pinned it and the
        rewrite merged the three tails into one.
        """
        s = ucon.active_system()
        graph = s.conversion_graph.copy()
        meter = s.units["meter"]
        km = s.resolve_unit("km")

        bare = Number(100.0, meter).to(km, graph=graph,
                                       propagate_factor_uncertainty=True)
        self.assertIsNone(bare.uncertainty)

        for propagate in (False, True):
            with self.subTest(propagate_factor_uncertainty=propagate):
                out = Number(100.0, meter, uncertainty=0.5).to(
                    km, graph=graph, propagate_factor_uncertainty=propagate)
                self.assertEqual(out.quantity, 0.1)
                self.assertEqual(out.uncertainty, 0.0005)

    def test_a_scale_only_conversion_repeats(self):
        s = ucon.active_system()
        graph = s.conversion_graph.copy()
        n = Number(100.0, s.units["meter"])
        km = s.resolve_unit("km")

        self.assertAlmostEqual(n.to(km, graph=graph).quantity, 0.1)
        self.assertAlmostEqual(n.to(km, graph=graph).quantity, 0.1)

    def test_the_deprecation_warning_fires_on_every_call(self):
        """Warnings live in ``Number.__post_init__``, not in ``to``.

        A memo hit still constructs the result ``Number``, so the
        deprecation ladder is unaffected by it. Pinned because an earlier
        design for this issue would have skipped the warning, and the
        correction to that design is only load-bearing if measured.
        """
        s = ucon.active_system()
        graph = s.conversion_graph.copy()
        percent = s.units["percent"]
        fraction = s.resolve_unit("ppm")

        counts = []
        for _ in range(2):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                Number(50.0, percent).to(fraction, graph=graph)
            counts.append(len([r for r in caught
                               if issubclass(r.category, DeprecationWarning)]))

        self.assertEqual(counts[0], counts[1])
        self.assertGreater(counts[0], 0)


if __name__ == "__main__":
    unittest.main()
