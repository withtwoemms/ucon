# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
Tests for the per-system resolution memo (ucon#410).

``parse_unit`` memoizes resolved unit strings on the
:class:`~ucon.system.UnitSystem` that resolved them. These tests pin the
memo's three correctness conditions — scope separation, parsing-graph
discrimination, and registry invalidation — alongside the memoization
itself.
"""

import unittest

from ucon import parse_unit
from ucon._active import _active
from ucon._resolution_cache import ResolutionCache
from ucon.conversion import ConversionGraph, using_conversion_graph
from ucon.core import Scale, Unit, UnknownUnitError
from ucon.dimension import Dimension
from ucon.resolver import (
    _PRIORITY_SCALED_ALIASES,
    _UNIT_REGISTRY,
    _UNIT_REGISTRY_CASE_SENSITIVE,
    _VERBATIM_ALIASES,
    _resolve_uncached,
    register_priority_scaled_alias,
    register_unit,
)
from ucon.system import UnitSystem, active_system, use
from ucon.units import meter


class _ResolutionCacheTestCase(unittest.TestCase):
    """Base class that leaves the active system's memo as it found it."""

    def setUp(self):
        self.system = active_system()
        self.cache = self.system._resolution_cache
        self.addCleanup(self.cache.clear)
        self.cache.clear()


class TestMemoization(_ResolutionCacheTestCase):
    """A repeat resolution is a lookup, not a re-parse."""

    def test_first_resolution_populates_the_memo(self):
        self.assertNotIn('kg*m/s^2', self.cache.plain)
        parse_unit('kg*m/s^2')
        self.assertIn('kg*m/s^2', self.cache.plain)

    def test_repeat_resolution_returns_the_same_object(self):
        # The contract the docstring states: a result is shared, not
        # copied. Catalog units already behaved this way; compound
        # products now do too.
        self.assertIs(parse_unit('kg*m/s^2'), parse_unit('kg*m/s^2'))

    def test_memoized_result_matches_the_uncached_resolution(self):
        for name in ('ft', 'km', 'm/s', 'kg*m/s^2', 'm²'):
            with self.subTest(name=name):
                self.assertEqual(parse_unit(name), _resolve_uncached(name))

    def test_catalog_identity_is_preserved(self):
        self.assertIs(parse_unit('m'), meter)
        self.assertIs(parse_unit('m'), meter)

    def test_key_is_the_raw_string_so_case_does_not_collide(self):
        # Resolution is case-sensitive: 'fT' is femto-tesla and 'ft' is
        # foot. A normalized key would hand one the other's answer.
        self.assertEqual(parse_unit('ft').name, 'foot')
        self.assertEqual(parse_unit('fT').shorthand, 'fT')
        self.assertEqual(parse_unit('ft').name, 'foot')

    def test_surrounding_whitespace_still_resolves(self):
        # ' m ' is its own key (the memo does not normalize) but must
        # still answer with the stripped resolution, twice over.
        self.assertIs(parse_unit(' m '), meter)
        self.assertIs(parse_unit(' m '), meter)

    def test_whitespace_only_input_still_raises(self):
        with self.assertRaises(UnknownUnitError):
            parse_unit('   ')
        self.assertNotIn('   ', self.cache.plain)

    def test_empty_input_still_raises(self):
        with self.assertRaises(UnknownUnitError):
            parse_unit('')


class TestScopeSeparation(_ResolutionCacheTestCase):
    """``system=`` resolutions never answer for bare ones, or the reverse."""

    def _shadow_system(self):
        # A system whose registry rebinds a spelling the globals already
        # resolve: 'ft' is foot globally, meter here.
        return UnitSystem(
            basis=self.system.basis,
            units={'ft': meter},
            dimensions=dict(self.system.dimensions),
            base_units=self.system.base_units,
            conversion_graph=self.system.conversion_graph,
            basis_graph=self.system.basis_graph,
        )

    def test_scoped_and_bare_resolutions_do_not_cross(self):
        shadow = self._shadow_system()
        with use(shadow):
            self.assertEqual(parse_unit('ft').name, 'foot')
            self.assertIs(parse_unit('ft', system=shadow), meter)
            # ...and again, now that both are memoized.
            self.assertEqual(parse_unit('ft').name, 'foot')
            self.assertIs(parse_unit('ft', system=shadow), meter)

    def test_scoped_and_bare_resolutions_do_not_cross_in_reverse_order(self):
        shadow = self._shadow_system()
        with use(shadow):
            self.assertIs(parse_unit('ft', system=shadow), meter)
            self.assertEqual(parse_unit('ft').name, 'foot')

    def test_scoped_results_land_in_the_scoped_sub_cache(self):
        shadow = self._shadow_system()
        parse_unit('ft', system=shadow)
        self.assertIn('ft', shadow._resolution_cache.scoped)
        self.assertNotIn('ft', shadow._resolution_cache.plain)

    def test_bare_results_land_in_the_plain_sub_cache(self):
        parse_unit('ft')
        self.assertIn('ft', self.cache.plain)
        self.assertNotIn('ft', self.cache.scoped)

    def test_a_system_memoizes_on_itself_not_on_the_active_system(self):
        shadow = self._shadow_system()
        parse_unit('ft', system=shadow)
        self.assertEqual(self.cache.scoped, {})

    def test_duck_typed_system_resolves_uncached(self):
        # ``system=`` is duck-typed at this entry point; a stand-in with
        # no memo must resolve rather than raise AttributeError.
        class _Stub:
            units = {'widget': meter}

        self.assertIs(parse_unit('widget', system=_Stub()), meter)


class TestParsingGraphDiscrimination(_ResolutionCacheTestCase):
    """Entries resolved under one graph never answer under another."""

    def setUp(self):
        super().setUp()
        self.bigfoot = Unit(
            name='bigfoot', dimension=Dimension.none, aliases=('ft',)
        )
        self.graph = ConversionGraph()
        self.graph.register_unit(self.bigfoot)

    def test_graph_local_shadowing_is_not_served_the_global_answer(self):
        self.assertEqual(parse_unit('ft').name, 'foot')
        with using_conversion_graph(self.graph):
            self.assertEqual(parse_unit('ft').name, 'bigfoot')

    def test_leaving_the_graph_restores_the_global_answer(self):
        with using_conversion_graph(self.graph):
            self.assertEqual(parse_unit('ft').name, 'bigfoot')
        self.assertEqual(parse_unit('ft').name, 'foot')

    def test_graph_local_names_do_not_leak_out_of_the_context(self):
        other = ConversionGraph()
        other.register_unit(
            Unit(name='widget', dimension=Dimension.none, aliases=('wdg',))
        )
        with using_conversion_graph(other):
            self.assertEqual(parse_unit('wdg').name, 'widget')
        with self.assertRaises(UnknownUnitError):
            parse_unit('wdg')

    def test_two_graphs_binding_the_same_spelling_stay_apart(self):
        other = ConversionGraph()
        other.register_unit(
            Unit(name='smallfoot', dimension=Dimension.none, aliases=('ft',))
        )
        with using_conversion_graph(self.graph):
            self.assertEqual(parse_unit('ft').name, 'bigfoot')
        with using_conversion_graph(other):
            self.assertEqual(parse_unit('ft').name, 'smallfoot')

    def test_cache_records_the_graph_its_entries_came_from(self):
        with using_conversion_graph(self.graph):
            parse_unit('ft')
            self.assertIs(self.cache.graph, self.graph)
        parse_unit('ft')
        self.assertIsNone(self.cache.graph)


class TestRegistryInvalidation(_ResolutionCacheTestCase):
    """Registering a unit must not leave a superseded answer behind."""

    def setUp(self):
        super().setUp()
        # ``register_unit`` writes module-level registries; snapshot them
        # so a rebinding does not outlive the test.
        for registry in (
            _UNIT_REGISTRY,
            _UNIT_REGISTRY_CASE_SENSITIVE,
            _VERBATIM_ALIASES,
            _PRIORITY_SCALED_ALIASES,
        ):
            snapshot = dict(registry)
            self.addCleanup(registry.update, snapshot)
            self.addCleanup(registry.clear)

    def test_a_failed_resolution_is_not_memoized(self):
        with self.assertRaises(UnknownUnitError):
            parse_unit('zorkmid')
        self.assertNotIn('zorkmid', self.cache.plain)
        self.assertNotIn('zorkmid', self.cache.scoped)
        # Still unknown on the second ask — the failure was not cached as
        # a result either.
        with self.assertRaises(UnknownUnitError):
            parse_unit('zorkmid')

    def test_a_newly_registered_spelling_resolves_immediately(self):
        with self.assertRaises(UnknownUnitError):
            parse_unit('zorkmid')
        register_unit(Unit(name='zorkmid', dimension=Dimension.none))
        self.assertEqual(parse_unit('zorkmid').name, 'zorkmid')

    def test_rebinding_a_resolved_spelling_discards_the_memo(self):
        first = Unit(name='zorkmid', dimension=Dimension.none)
        register_unit(first)
        self.assertIs(parse_unit('zorkmid'), first)

        second = Unit(name='zorkmid', dimension=Dimension.none, aliases=('zm',))
        register_unit(second)
        self.assertIs(parse_unit('zorkmid'), second)

    def test_registering_a_priority_scaled_alias_discards_the_memo(self):
        base = Unit(name='zorkmid', dimension=Dimension.none, aliases=('zork',))
        register_unit(base)
        self.assertIs(parse_unit('zork'), base)

        register_priority_scaled_alias('zork', base, Scale.micro)
        self.assertEqual(parse_unit('zork').shorthand, 'µzork')

    def test_registration_during_bootstrap_does_not_require_a_memo(self):
        # No active system: ``register_unit`` has nothing to clear and
        # must not fail reaching for it.
        token = _active.set(None)
        try:
            register_unit(Unit(name='zorkmid', dimension=Dimension.none))
        finally:
            _active.reset(token)
        self.assertEqual(parse_unit('zorkmid').name, 'zorkmid')


class TestColdStart(_ResolutionCacheTestCase):
    """Nothing inherits a warm memo, and nothing requires one."""

    def test_a_derived_system_starts_cold(self):
        parse_unit('ft')
        derived = self.system.with_unit(
            Unit(name='zorkmid', dimension=Dimension.none)
        )
        self.assertEqual(derived._resolution_cache.plain, {})
        self.assertEqual(derived._resolution_cache.scoped, {})

    def test_resolution_works_with_no_active_system(self):
        # The bootstrap path: ``ucon.conversion`` resolves edge endpoints
        # before any system is active.
        token = _active.set(None)
        try:
            resolved = parse_unit('m/s')
        finally:
            _active.reset(token)
        self.assertEqual(resolved, _resolve_uncached('m/s'))

    def test_bootstrap_resolution_is_not_memoized_anywhere(self):
        token = _active.set(None)
        try:
            parse_unit('m/s')
        finally:
            _active.reset(token)
        self.assertNotIn('m/s', self.cache.plain)


class TestResolutionCacheUnit(unittest.TestCase):
    """The cache object's own behaviour, independent of the resolver."""

    def test_clear_empties_both_sub_caches(self):
        cache = ResolutionCache()
        cache.plain['m'] = meter
        cache.scoped['m'] = meter
        cache.clear()
        self.assertEqual(cache.plain, {})
        self.assertEqual(cache.scoped, {})

    def test_retarget_discards_entries_and_records_the_graph(self):
        cache = ResolutionCache()
        cache.plain['m'] = meter
        cache.scoped['m'] = meter
        graph = ConversionGraph()
        cache.retarget(graph)
        self.assertEqual(cache.plain, {})
        self.assertEqual(cache.scoped, {})
        self.assertIs(cache.graph, graph)

    def test_a_fresh_cache_is_empty_and_graphless(self):
        cache = ResolutionCache()
        self.assertEqual(cache.plain, {})
        self.assertEqual(cache.scoped, {})
        self.assertIsNone(cache.graph)

    def test_the_cache_is_excluded_from_system_equality_and_hash(self):
        system = active_system()
        warm = ResolutionCache()
        warm.plain['m'] = meter
        twin = UnitSystem(
            basis=system.basis,
            units=system.units,
            dimensions=system.dimensions,
            base_units=system.base_units,
            conversion_graph=system.conversion_graph,
            basis_graph=system.basis_graph,
            contexts=system.contexts,
            constants=system.constants,
            _resolution_cache=warm,
        )
        self.assertEqual(system, twin)
        self.assertEqual(hash(system), hash(twin))


if __name__ == '__main__':
    unittest.main()
