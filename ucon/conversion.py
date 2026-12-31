# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
ucon.conversion
===============

Implements the **Graph** (aliased as ``ConversionGraph`` for backward
compatibility) — the registry of unit conversion morphisms that enables
`Number.to()` conversions.

Classes
-------
- :class:`Graph` — Stores and composes conversion Maps between units.
- ``ConversionGraph`` — Backward-compatible alias for :class:`Graph`.

Default-graph lifecycle functions (``get_default_graph``,
``using_conversion_graph``) are defined in this module.
"""
from __future__ import annotations

import copy
import math
import warnings
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Union

from ucon.basis import BasisGraph, BasisTransform, NoTransformPath, Vector
from ucon.basis.graph import _build_standard_basis_graph
from ucon.basis.transforms import (
    ConstantBoundBasisTransform,
    CGS_TO_SI,
    SI_TO_CGS_ESU,
    SI_TO_CGS_EMU,
    CGS_ESU_TO_CGS_EMU,
    SI_TO_NATURAL,
    SI_TO_PLANCK,
    SI_TO_ATOMIC,
    NATURAL_TO_PLANCK,
    NATURAL_TO_ATOMIC,
    PLANCK_TO_ATOMIC,
)
from ucon.core import (
    Dimension,
    RebasedUnit,
    Unit,
    UnitFactor,
    UnitProduct,
    Scale,
    UnknownUnitError,
)
from ucon.aspects import AspectForest as _AspectForest
from ucon.core._parsing_graph import _parsing_graph
from ucon.core.exceptions import ContingentCompositionRefused
from ucon.kinds import KindLattice as _KindLattice
from ucon.maps import Map, LinearMap, AffineMap, ComposedMap, ExpMap, LogMap
from ucon.resolver import parse_unit as _parse_unit
from ucon._active import _active as _active_system

__all__ = [
    'Graph',
    'ConversionGraph',
    'DimensionMismatch',
    'ConversionNotFound',
    'CyclicInconsistency',
    'get_default_graph',
    'using_conversion_graph',
]


class DimensionMismatch(Exception):
    """Raised when attempting to convert between incompatible dimensions."""
    pass


class ConversionNotFound(Exception):
    """Raised when no conversion path exists between units."""
    pass


class CyclicInconsistency(Exception):
    """Raised when adding an edge creates an inconsistent cycle."""
    pass


@dataclass
class Graph:
    """Registry of conversion morphisms between units.

    Stores edges between Unit nodes (partitioned by Dimension) and between
    UnitProduct nodes (for composite unit conversions like joule → watt_hour).

    Supports:
    - Direct edge lookup
    - BFS path composition for multi-hop conversions
    - Factorwise decomposition for UnitProduct conversions
    - Graph-local unit name resolution (v0.7.3+)
    - Optional BasisGraph for cross-basis validation (v0.8.3+)
    """

    # Edges between Units, partitioned by Dimension
    _unit_edges: dict[Dimension, dict[Unit, dict[Unit, Map]]] = field(default_factory=dict)

    # Edges between UnitProducts (keyed by frozen factor representation)
    _product_edges: dict[tuple, dict[tuple, Map]] = field(default_factory=dict)

    # Rebased units: original unit → set of RebasedUnits (one per target basis)
    _rebased: dict[Unit, set[RebasedUnit]] = field(default_factory=dict)

    # Graph-local name resolution (case-insensitive keys)
    _name_registry: dict[str, Unit] = field(default_factory=dict)

    # Graph-local name resolution (case-sensitive keys for shorthands like 'm', 'L')
    _name_registry_cs: dict[str, Unit] = field(default_factory=dict)

    # Optional BasisGraph for cross-basis dimensional validation
    _basis_graph: BasisGraph | None = field(default=None)

    # Names of loaded packages (for dependency validation)
    _loaded_packages: frozenset[str] = field(default_factory=frozenset)

    # Constants materialized from loaded packages
    _package_constants: tuple = field(default_factory=tuple)

    # Named ConversionContext definitions (for serialization round-trip)
    _contexts: dict[str, 'ConversionContext'] = field(default_factory=dict)
    # (src, dst) -> name of the contingent context that licensed this edge.
    # Populated only for contingent contexts; a path may draw on at most one.
    _contingent_edges: dict = field(default_factory=dict)

    # Kind lattice loaded from TOML (for serialization round-trip)
    _kind_lattice: 'KindLattice | None' = field(default=None)

    # Aspect forest loaded from TOML (for serialization round-trip)
    _aspect_forest: 'AspectForest | None' = field(default=None)

    # Conversion path cache: (src_key, dst_key) -> Map
    # Cleared when edges are added
    _conversion_cache: dict[tuple, Map] = field(default_factory=dict)
    # Which contingent context, if any, licensed the cached path. Populated
    # alongside ``_conversion_cache`` for unit-level paths; read by
    # :meth:`convert_with_license` so ``Number.to`` can tell a dated-table
    # re-kind from an unlicensed one.
    _conversion_license_cache: dict[tuple, 'str | None'] = field(default_factory=dict)
    # Scale-structure verdicts: unit -> "ratio" / "gain" / "level" / "point".
    # Read on every scalar `Number * k`, so the multiplicative-closure walk
    # :meth:`scale_class` performs is paid once per unit. Cleared when edges
    # are added, alongside the conversion caches above.
    _scale_class_cache: dict[Unit, str] = field(default_factory=dict)
    # Conversion plans: (src, dst) -> _ConversionPlan. Which of
    # ``Number.to``'s three exit paths applies, its map or factor, its
    # licensing context and its residual-scale correction: the whole
    # dispatch, which costs more than the arithmetic it decides on (#409).
    # Hosted here so graph identity is the memo's *address* rather than
    # part of its key: :meth:`__eq__` below nulls ``__hash__``, and the
    # cheapest consistent structural digest of a graph measured 212 us,
    # about 35x a whole ``Number.to`` call.
    #
    # Deliberately holds no strict verdict, so its key and its
    # invalidation are exactly ``_conversion_cache``'s: cleared by
    # :meth:`add_edge`, nothing else. ``strict`` is an identity check and
    # this key is a value key, which cannot tell a ``dataclasses.replace``
    # clone from the catalog's unit, the one distinction strict mode
    # exists to make. ``Number.to`` runs that check per call.
    _conversion_plan_cache: dict[tuple, '_ConversionPlan'] = field(default_factory=dict)

    # ------------- Edge Management -------------------------------------------

    def add_edge(
        self,
        *,
        src: Union[Unit, UnitProduct],
        dst: Union[Unit, UnitProduct],
        map: Map,
        basis_transform: BasisTransform | ConstantBoundBasisTransform | None = None,
        overwrite: bool = False,
    ) -> None:
        """Register a conversion edge (and its inverse) on this graph.

        ``add_edge`` is the primary mechanism for extending a
        :class:`Graph` with domain-specific units. Call it on
        either the default package graph (``ucon.graph.default_graph``) or
        your own ``Graph`` instance to wire new units into the
        conversion system.

        For every forward edge ``src → dst`` registered with :class:`Map`
        ``m``, the inverse ``dst → src`` is automatically registered using
        ``m.inverse()``. Adding an inconsistent inverse (one whose
        round-trip is not the identity) raises
        :exc:`CyclicInconsistency`. Adding an edge between units of
        different dimensions without a ``basis_transform`` raises
        :exc:`DimensionMismatch`.

        Parameters
        ----------
        src : Unit or UnitProduct
            Source unit expression. Both plain :class:`Unit` instances and
            composite :class:`UnitProduct` expressions are accepted; the
            graph dispatches to the appropriate edge-type internally.
        dst : Unit or UnitProduct
            Destination unit expression.
        map : Map
            The conversion morphism ``src → dst``. Typically
            :class:`LinearMap` for pure scalings, :class:`AffineMap` for
            offset conversions (e.g., °C ↔ K), or :class:`LogMap` for
            logarithmic units (dB, nepers).
        basis_transform : BasisTransform or ConstantBoundBasisTransform, optional
            For cross-basis edges (e.g., CGS ↔ SI when dimensional
            exponents differ, as for electromagnetic units). The ``src``
            unit is rebased to the dst's dimension and the edge connects
            the rebased unit to ``dst``. Most edges do not need this.
        overwrite : bool, optional
            When ``True``, remove any existing forward and inverse edges
            for the ``(src, dst)`` pair before inserting the new ones.
            This bypasses the cyclic-consistency check by clearing the
            prior state first. Used by :func:`_merge_conversion_graphs`
            under :attr:`ConflictPolicy.PREFER_OTHER`. Default ``False``.

        Raises
        ------
        DimensionMismatch
            ``src`` and ``dst`` have different dimensions and no
            ``basis_transform`` was supplied.
        CyclicInconsistency
            A reverse edge exists already and composing it with the new
            ``map`` does not yield the identity (only when
            ``overwrite=False``). This protects against silently
            registering incompatible conversions.
        NoTransformPath
            The graph has a :class:`BasisGraph` attached and no path
            exists between the source and destination bases.

        Examples
        --------
        Register a simple linear conversion on the default graph::

            from ucon import units, LinearMap
            from ucon.graph import default_graph

            default_graph.add_edge(
                src=units.mile,
                dst=units.kilometer,
                map=LinearMap(1.609344),
            )

        Register an affine temperature conversion::

            from ucon import units, AffineMap
            from ucon.graph import default_graph

            default_graph.add_edge(
                src=units.celsius,
                dst=units.kelvin,
                map=AffineMap(a=1.0, b=273.15),
            )

        Register a composite-unit edge (``joule`` ↔ ``kWh``)::

            from ucon import units, LinearMap
            from ucon.graph import default_graph

            kwh = units.kilo * units.watt * units.hour
            default_graph.add_edge(
                src=units.joule,
                dst=kwh,
                map=LinearMap(1 / 3.6e6),
            )

        See Also
        --------
        Graph.convert : Path-find between registered units.
        Graph.connect_systems : Bulk-add cross-basis edges.
        Number.to : User-facing conversion that delegates to this graph.

        Notes
        -----
        **Stability:** ``add_edge`` is part of the public API of
        :mod:`ucon` as of v1.3.0. Its keyword-only signature
        (``src``, ``dst``, ``map``, ``basis_transform``) is considered
        stable and will not change in a backwards-incompatible way
        without a major-version bump.
        """
        # Clear conversion cache (new edge may create shorter paths)
        self._conversion_cache.clear()
        self._conversion_license_cache.clear()
        # A new edge can change a unit's scale structure (it may be the
        # offset or the log edge that makes it a point or a level).
        self._scale_class_cache.clear()
        # A new edge can change which path a conversion takes, not just
        # what that path computes.
        self._conversion_plan_cache.clear()

        # If basis_graph is set, validate cross-basis compatibility
        if self._basis_graph is not None and basis_transform is None:
            src_basis = getattr(getattr(src, 'dimension', None), 'vector', None)
            dst_basis = getattr(getattr(dst, 'dimension', None), 'vector', None)
            if src_basis is not None and dst_basis is not None:
                src_basis = src_basis.basis
                dst_basis = dst_basis.basis
                if src_basis != dst_basis:
                    if not self._basis_graph.are_connected(src_basis, dst_basis):
                        raise NoTransformPath(src_basis, dst_basis)

        # Cross-basis edge with BasisTransform
        if basis_transform is not None:
            if isinstance(src, Unit) and not isinstance(src, UnitProduct):
                if isinstance(dst, Unit) and not isinstance(dst, UnitProduct):
                    self._add_cross_basis_edge(
                        src=src,
                        dst=dst,
                        map=map,
                        basis_transform=basis_transform,
                    )
                    return

        # Handle Unit vs UnitProduct dispatch (normal case)
        if isinstance(src, Unit) and not isinstance(src, UnitProduct):
            if isinstance(dst, Unit) and not isinstance(dst, UnitProduct):
                self._add_unit_edge(src=src, dst=dst, map=map, overwrite=overwrite)
                return

        # At least one is a UnitProduct
        src_prod = src if isinstance(src, UnitProduct) else UnitProduct.from_unit(src)
        dst_prod = dst if isinstance(dst, UnitProduct) else UnitProduct.from_unit(dst)
        self._add_product_edge(src=src_prod, dst=dst_prod, map=map, overwrite=overwrite)

    def _add_unit_edge(self, *, src: Unit, dst: Unit, map: Map, overwrite: bool = False) -> None:
        """Add edge between plain Units."""
        if src.dimension != dst.dimension:
            raise DimensionMismatch(f"{src.dimension} != {dst.dimension}")

        dim = src.dimension
        self._ensure_dimension(dim)

        if overwrite:
            # Remove existing forward + inverse so cyclic check sees clean state
            self._unit_edges[dim].get(src, {}).pop(dst, None)
            self._unit_edges[dim].get(dst, {}).pop(src, None)

        # Check cyclic consistency if reverse exists
        if self._has_direct_unit_edge(src=dst, dst=src):
            existing = self._get_direct_unit_edge(src=dst, dst=src)
            roundtrip = existing @ map
            if not roundtrip.is_identity():
                raise CyclicInconsistency(f"Inconsistent: {src}→{dst}→{src}")

        # Store forward and inverse
        self._unit_edges[dim].setdefault(src, {})[dst] = map
        self._unit_edges[dim].setdefault(dst, {})[src] = map.inverse()

    def _add_product_edge(self, *, src: UnitProduct, dst: UnitProduct, map: Map, overwrite: bool = False) -> None:
        """Add edge between UnitProducts."""
        if src.dimension != dst.dimension:
            raise DimensionMismatch(f"{src.dimension} != {dst.dimension}")

        src_key = self._product_key(src)
        dst_key = self._product_key(dst)

        if overwrite:
            # Remove existing forward + inverse so cyclic check sees clean state
            self._product_edges.get(src_key, {}).pop(dst_key, None)
            self._product_edges.get(dst_key, {}).pop(src_key, None)

        # Check cyclic consistency
        if dst_key in self._product_edges and src_key in self._product_edges.get(dst_key, {}):
            existing = self._product_edges[dst_key][src_key]
            roundtrip = existing @ map
            if not roundtrip.is_identity():
                raise CyclicInconsistency(f"Inconsistent product edge cycle")

        # Store forward and inverse
        self._product_edges.setdefault(src_key, {})[dst_key] = map
        self._product_edges.setdefault(dst_key, {})[src_key] = map.inverse()

    def _add_cross_basis_edge(
        self,
        *,
        src: Unit,
        dst: Unit,
        map: Map,
        basis_transform: BasisTransform | ConstantBoundBasisTransform,
    ) -> None:
        """Add cross-basis edge between Units via BasisTransform.

        Creates a RebasedUnit for src in the destination's dimension partition,
        then stores the edge from the rebased unit to dst.
        """
        # Validate that the transform maps src to dst's dimension
        src_vector = src.dimension.vector
        transformed = basis_transform(src_vector)
        if transformed != dst.dimension.vector:
            raise DimensionMismatch(
                f"Transform {basis_transform.source.name} -> {basis_transform.target.name} "
                f"does not map {src.name} to {dst.name}'s dimension"
            )

        # Create RebasedUnit in destination's dimension partition
        rebased = RebasedUnit(
            original=src,
            rebased_dimension=dst.dimension,
            basis_transform=basis_transform,
        )
        self._rebased.setdefault(src, set()).add(rebased)

        # Store edge from rebased to dst (same dimension now)
        dim = dst.dimension
        self._ensure_dimension(dim)
        self._unit_edges[dim].setdefault(rebased, {})[dst] = map
        self._unit_edges[dim].setdefault(dst, {})[rebased] = map.inverse()

    def connect_systems(
        self,
        *,
        basis_transform: BasisTransform | ConstantBoundBasisTransform,
        edges: dict[tuple[Unit, Unit], Map],
    ) -> None:
        """Bulk-add edges between systems.

        Parameters
        ----------
        basis_transform : BasisTransform or ConstantBoundBasisTransform
            The transform bridging the two systems.
        edges : dict
            Mapping from (src_unit, dst_unit) to Map.
        """
        for (src, dst), edge_map in edges.items():
            self.add_edge(
                src=src,
                dst=dst,
                map=edge_map,
                basis_transform=basis_transform,
            )

    @property
    def package_constants(self) -> tuple:
        """Constants materialized from loaded packages.

        Returns
        -------
        tuple[Constant, ...]
            All constants from loaded packages, in load order.
        """
        return self._package_constants

    def list_rebased_units(self) -> dict[Unit, list[RebasedUnit]]:
        """Return all rebased units in the graph.

        Returns
        -------
        dict[Unit, list[RebasedUnit]]
            Mapping from original unit to its RebasedUnit(s).
        """
        return {k: list(v) for k, v in self._rebased.items()}

    def list_transforms(self) -> list[BasisTransform]:
        """Return all BasisTransforms active in the graph.

        Returns
        -------
        list[BasisTransform]
            Unique transforms used by rebased units.
        """
        seen = set()
        result = []
        for rebased_list in self._rebased.values():
            for rebased in rebased_list:
                bt = rebased.basis_transform
                if id(bt) not in seen:
                    seen.add(id(bt))
                    result.append(bt)
        return result

    def edges_for_transform(self, transform: BasisTransform) -> list[tuple[Unit, Unit]]:
        """Return all edges that use a specific BasisTransform.

        Parameters
        ----------
        transform : BasisTransform
            The transform to filter by.

        Returns
        -------
        list[tuple[Unit, Unit]]
            List of (original_unit, destination_unit) pairs.
        """
        result = []
        for original, rebased_list in self._rebased.items():
            for rebased in rebased_list:
                if rebased.basis_transform == transform:
                    # Find the destination unit (the one the rebased unit connects to)
                    dim = rebased.dimension
                    if dim in self._unit_edges and rebased in self._unit_edges[dim]:
                        for dst in self._unit_edges[dim][rebased]:
                            if not isinstance(dst, RebasedUnit):
                                result.append((original, dst))
        return result

    # ------------- Name Resolution --------------------------------------------

    def register_unit(self, unit: Unit) -> None:
        """Register a unit for name resolution within this graph.

        Populates both case-insensitive and case-sensitive registries
        with the unit's name, shorthand, and aliases.

        Parameters
        ----------
        unit : Unit
            The unit to register.
        """
        # Register canonical name (case-insensitive)
        self._name_registry[unit.name.lower()] = unit
        self._name_registry_cs[unit.name] = unit

        # Register shorthand (case-sensitive only — 'm' vs 'M' matters)
        if unit.shorthand:
            self._name_registry_cs[unit.shorthand] = unit

        # Register aliases
        for alias in (unit.aliases or ()):
            if alias:
                self._name_registry[alias.lower()] = unit
                self._name_registry_cs[alias] = unit

    def resolve_unit(self, name: str) -> tuple[Unit, Scale] | None:
        """Resolve a unit string in graph-local registry.

        Only performs case-sensitive matching. Case-insensitive resolution
        is handled by the global ``_lookup_factor()`` which applies the
        correct priority chain (priority aliases → scale-prefix decomposition
        → case-sensitive → case-insensitive).

        Returning a case-insensitive match here would short-circuit
        scale-prefix decomposition, causing e.g. ``GB`` (giga-byte) to
        resolve as ``Gb`` (gilbert) or ``nm`` (nano-meter) as nautical mile
        (alias ``NM``).

        Parameters
        ----------
        name : str
            The unit name or alias to resolve.

        Returns
        -------
        tuple[Unit, Scale] | None
            (unit, Scale.one) if found, None otherwise.
            Caller should fall back to global registry if None.
        """
        # Case-sensitive only (preserves shorthand like 'm' vs 'M',
        # 'Gb' vs 'GB', and avoids shadowing scale-prefix parsing)
        if name in self._name_registry_cs:
            return self._name_registry_cs[name], Scale.one

        return None

    def contains_unit_by_identity(self, unit: Union[Unit, UnitProduct]) -> bool:
        """Return ``True`` iff ``unit`` is registered in this graph by identity.

        For a plain :class:`Unit`, returns ``True`` iff the exact object
        (``is``-equal) appears as a node in any per-dimension edge map.
        For a :class:`UnitProduct`, returns ``True`` iff every factor's
        unit satisfies the same condition.

        Unlike value-based dict lookup (which uses ``__eq__`` / ``__hash__``),
        this method iterates with ``is``-comparison so that two
        structurally-equal :class:`Unit` instances with the same
        ``(name, dimension, aliases)`` are *not* considered the same node.

        This is the semantics required by ``strict=True`` source-unit
        resolution in :meth:`ucon.Number.to`: a :class:`Number` whose
        ``unit`` is value-equal but identity-distinct from any node in the
        active graph must surface a :exc:`UnitDefinitionMismatch` rather
        than silently re-resolve via name.

        Parameters
        ----------
        unit : Unit or UnitProduct
            The unit expression to check.

        Returns
        -------
        bool
            ``True`` iff every constituent :class:`Unit` is ``is``-equal
            to a node already registered in ``_unit_edges``.
        """
        if isinstance(unit, UnitProduct):
            return all(
                self.contains_unit_by_identity(factor.unit)
                for factor in unit.factors
            )
        # Units that participate in plain Unit→Unit edges live in
        # ``_unit_edges`` (as both src and dst nodes are stored there),
        # keyed by their own ``dimension``. Scanning only that bucket
        # avoids an O(dimensions × nodes) traversal on every conversion.
        per_dim = self._unit_edges.get(unit.dimension)
        if per_dim is not None:
            for node in per_dim:
                if node is unit:
                    return True
        # Units that participate only in product edges (e.g. ``pH`` with
        # ``mole/liter ↔ pH``) are still registered in
        # ``_name_registry_cs`` via ``register_unit`` under their
        # canonical ``name``. An identity hit there is just as
        # authoritative as a hit in ``_unit_edges``.
        return self._name_registry_cs.get(unit.name) is unit

    # ------------------------------------------------------------------
    # Scale-structure query (#340)
    # ------------------------------------------------------------------
    # Two edge shapes carry no ``(prefactor, factors)`` meaning, and
    # ``scripts/generate_base_forms.py`` refuses to propagate a base form
    # across either of them (#356): a log/exp edge, which has no slope to
    # read, and an affine edge bearing an offset, which no prefactor can
    # express. The predicates below are that same rule, read in reverse —
    # from a unit, outward — so the operators and the ``base_form``
    # mutation contract can ask the question the oracle answers offline.

    @staticmethod
    def _propagates_prefactor(edge_map: Map) -> bool:
        """Whether ``edge_map`` is a pure scaling, so a prefactor crosses it."""
        if isinstance(edge_map, LinearMap):
            return True
        if isinstance(edge_map, AffineMap):
            return not getattr(edge_map, 'b', 0.0)
        return False

    @staticmethod
    def _exponentiates(edge_map: Map) -> bool:
        """Whether *leaving* a node by ``edge_map`` exponentiates.

        Direction matters and is recoverable: :meth:`add_edge` stores the
        inverse alongside every edge, so the side that is the logarithmic
        coordinate is the side you leave by exponentiating. ``watt →
        decibel_watt`` is a :class:`~ucon.maps.LogMap`; ``decibel_watt →
        watt`` is the :class:`~ucon.maps.ExpMap`. Reading the map type
        rather than the offset is what keeps ``fraction`` — which has a
        ``LogMap`` to every one of ``bel``, ``decibel``, ``neper`` and
        ``nines`` — a ratio scale rather than a level.
        """
        if isinstance(edge_map, ExpMap):
            return True
        if isinstance(edge_map, ComposedMap):
            # ``ComposedMap`` applies ``inner`` first, so the first step
            # out of the node is the one that names the direction.
            return Graph._exponentiates(edge_map.inner)
        return False

    def _product_edge_maps(self, unit: Unit) -> list:
        """Maps leaving ``unit`` in the product-edge table.

        A unit can be wired entirely through product edges — ``pH`` has
        ``mole/liter ↔ pH`` and no plain unit edge at all — so a query
        that reads only ``_unit_edges`` would call it structureless.

        The key is spelled inline rather than built from
        ``_product_key(UnitProduct.from_unit(unit))``: for one factor at
        exponent 1 the sort is a no-op, and this query runs on the
        multiplicative-closure walk, once per node.
        """
        if not self._product_edges:
            return []
        key = ((unit.name, unit.dimension, Scale.one, 1),)
        return list(self._product_edges.get(key, {}).values())

    def scale_class(self, unit: Union[Unit, UnitProduct]) -> str:
        """Classify ``unit``'s coordinate from the edges this graph declares.

        Returns one of:

        ``"ratio"``
            A magnitude with a true zero, so scaling it by a scalar means
            something. Either the unit carries a :class:`~ucon.core.BaseForm`,
            or a chain of pure scalings reaches one that does, or this
            graph declares nothing to the contrary.
        ``"gain"``
            A logarithmic coordinate on a *dimensionless* ratio with a
            unit referent — ``dB``, ``bel``, ``neper``. Adding two of
            these composes the underlying ratios, so ``3 dB + 3 dB =
            6 dB`` is the cascade of two gains and ``2 × 3 dB`` with it.
        ``"level"``
            A logarithmic coordinate on a dimensionful quantity —
            ``dBW``, ``dBm``, ``dB SPL``, ``pH``. The coordinate names a
            point against a referent, so doubling the coordinate squares
            the quantity.
        ``"point"``
            An interval coordinate: every path out of its multiplicative
            neighbourhood crosses an offset, and nothing in that
            neighbourhood has a base form — ``celsius``, ``fahrenheit``,
            ``reaumur``.

        What this does **not** catch, by construction:

        * A unit this graph declares no edges for reads as ``"ratio"`` —
          absence of structure is not evidence of non-ratio structure.
          That is what keeps a user's freshly-constructed ``Unit`` usable
          and what makes the query safe to call during a load, before the
          edges exist.
        * Pseudo-dimensional units (``radian``, ``percent``) read as
          ``"ratio"``: they are ratio scales, but unanchored ones, so the
          query cannot tell them from the case above.
        * Non-multiplicative maps that are neither log/exp nor an
          offset-bearing affine (a :class:`~ucon.maps.PolynomialMap`, say)
          are ignored. The rule is #356's rule, not a general one.

        Locality alone would not do: ``reaumur``'s own edge to
        ``celsius`` carries no offset, yet it must not read as a ratio
        scale, because its only path to ``kelvin`` runs through
        ``celsius``'s. So the walk is over the whole multiplicative
        neighbourhood, and the evidence is collected from every node in it.

        The verdict for a plain :class:`Unit` is memoized in
        ``_scale_class_cache``, which :meth:`add_edge` clears. The
        base-form fast path below sits *before* the cache read, so a unit
        that acquires one through ``_set_base_form`` is not answered from
        a stale entry.
        """
        if isinstance(unit, UnitProduct):
            # A product is as unscalable as its least scalable factor.
            verdict = 'ratio'
            for factor in unit.factors:
                factor_class = self.scale_class(factor.unit)
                if factor_class in ('point', 'level'):
                    return factor_class
                if factor_class == 'gain':
                    verdict = 'gain'
            return verdict

        if getattr(unit, 'base_form', None) is not None:
            return 'ratio'

        cached = self._scale_class_cache.get(unit)
        if cached is not None:
            return cached
        verdict = self._compute_scale_class(unit)
        self._scale_class_cache[unit] = verdict
        return verdict

    def _compute_scale_class(self, unit: Unit) -> str:
        """The walk :meth:`scale_class` memoizes. See it for the contract."""
        dim_edges = self._unit_edges.get(unit.dimension, {})
        component = {unit}
        queue: deque = deque([unit])
        exp_blockers: list = []
        offset_blockers: list = []
        while queue:
            current = queue.popleft()
            if getattr(current, 'base_form', None) is not None:
                return 'ratio'
            neighbors = list(dim_edges.get(current, {}).items())
            neighbors += [(None, m) for m in self._product_edge_maps(current)]
            for neighbor, edge_map in neighbors:
                if self._propagates_prefactor(edge_map):
                    if neighbor is not None and neighbor not in component:
                        component.add(neighbor)
                        queue.append(neighbor)
                elif self._exponentiates(edge_map):
                    exp_blockers.append(edge_map)
                elif isinstance(edge_map, AffineMap):
                    offset_blockers.append(edge_map)

        if exp_blockers:
            # A gain is a bare logarithm of a dimensionless ratio against
            # a unit referent. The referent cannot be read off
            # ``reference`` alone: ``decibel_watt → watt`` carries
            # ``reference=1.0`` because 0 dBW *is* 1 W, numerically
            # indistinguishable from the bare ``decibel``. What separates
            # them is that the referent is a watt — so the unit's own
            # dimension is the half of the test that does the work.
            bare = all(
                isinstance(m, ExpMap) and m.reference == 1.0
                for m in exp_blockers
            )
            if bare and not self._has_base_dimension(unit):
                return 'gain'
            return 'level'
        if offset_blockers:
            return 'point'
        return 'ratio'

    @staticmethod
    def _has_base_dimension(unit: Unit) -> bool:
        """Whether ``unit``'s dimension expands to base dimensions.

        ``False`` for the pseudo-dimensions (angle, ratio, count, solid
        angle) and for ``Dimension(none)`` — the same test the base-form
        oracle uses to skip a partition as dimensionless.
        """
        expansion = getattr(unit.dimension, 'base_expansion', None)
        if expansion is None:
            return False
        try:
            return bool(expansion())
        except Exception:  # noqa: BLE001 — an unexpandable dimension is not a base one
            return False

    def copy(self) -> 'Graph':
        """Return a deep copy suitable for extension.

        Creates independent copies of edge dictionaries and name registries.
        The returned graph can be modified without affecting the original.

        Returns
        -------
        Graph
            A new graph with copied state.
        """
        new = Graph()
        new._unit_edges = copy.deepcopy(self._unit_edges)
        new._product_edges = copy.deepcopy(self._product_edges)
        new._rebased = {k: set(v) for k, v in self._rebased.items()}
        new._name_registry = dict(self._name_registry)
        new._name_registry_cs = dict(self._name_registry_cs)
        new._basis_graph = self._basis_graph  # BasisGraph is immutable, share reference
        new._loaded_packages = self._loaded_packages  # frozenset is immutable, share reference
        new._package_constants = self._package_constants  # tuple is immutable, share reference
        new._contexts = dict(self._contexts)  # ConversionContext is frozen, share refs
        new._contingent_edges = dict(self._contingent_edges)
        new._conversion_license_cache = dict(self._conversion_license_cache)
        new._scale_class_cache = dict(self._scale_class_cache)
        new._kind_lattice = self._kind_lattice.copy() if self._kind_lattice is not None else None
        new._aspect_forest = self._aspect_forest  # immutable after construction, share reference
        new._formula_registry = self._formula_registry if hasattr(self, '_formula_registry') else None
        return new

    def register_context(self, ctx: 'ConversionContext') -> None:
        """Register a named conversion context for serialization.

        Parameters
        ----------
        ctx : ConversionContext
            A frozen context to store by name.
        """
        self._contexts[ctx.name] = ctx

    def with_package(self, package: 'UnitPackage') -> 'Graph':
        """Return a new graph with this package's units and edges added.

        Creates a copy of this graph and applies the package contents.
        The original graph is not modified.

        Parameters
        ----------
        package : UnitPackage
            Package containing unit and edge definitions.

        Returns
        -------
        Graph
            New graph with package contents added.

        Example
        -------
        >>> from ucon.packages import load_package
        >>> aero = load_package("aerospace.ucon.toml")
        >>> graph = get_default_graph().with_package(aero)
        """
        from ucon.packages import PackageLoadError

        # Validate requires
        missing = [r for r in package.requires if r not in self._loaded_packages]
        if missing:
            raise PackageLoadError(
                f"Package '{package.name}' requires packages not yet loaded: "
                f"{', '.join(missing)}"
            )

        new = self.copy()

        # Merge kind lattice first, so that both units declaring a
        # ``default_kind`` and constants declaring a ``kind`` can resolve
        # references to kinds the package itself introduces.
        if package.kinds is not None and len(package.kinds) > 0:
            existing = self._kind_lattice
            if existing is not None and len(existing) > 0:
                # Merge: package kinds override existing kinds on name collision.
                pkg_names = set(package.kinds.names())
                base_kinds = [k for k in existing if k.name not in pkg_names]
                merged = _KindLattice(base_kinds + list(package.kinds))
                new._kind_lattice = merged
            else:
                new._kind_lattice = package.kinds

        # Materialize and register units next
        for unit_def in package.units:
            unit = unit_def.materialize(kind_lattice=new._kind_lattice)
            new.register_unit(unit)

        # Materialize and add edges (resolved within new graph context).
        # Skip edges whose endpoints are already convertible in the graph
        # (e.g., a package defines knot→m/s but the built-in graph already has it).
        for edge_def in package.edges:
            if self._package_edge_already_covered(edge_def, new):
                continue
            edge_def.materialize(new)

        # Merge aspect forest. No silent override: qualified names make
        # cross-package overlap structurally unlikely, so a same-named
        # distinct node is a declaration error and the forest's own
        # duplicate-name validation raises AspectError loudly.
        if package.aspects is not None and len(package.aspects) > 0:
            existing_forest = self._aspect_forest
            if existing_forest is not None and len(existing_forest) > 0:
                new._aspect_forest = _AspectForest(
                    list(existing_forest) + list(package.aspects)
                )
            else:
                new._aspect_forest = package.aspects

        # Materialize constants (resolved within new graph context).
        # Pass the merged kind lattice so novel kinds defined by the
        # package can be resolved without requiring ambient registration.
        materialized_constants = tuple(
            const_def.materialize(new, kind_lattice=new._kind_lattice)
            for const_def in package.constants
        )
        new._package_constants = getattr(self, '_package_constants', ()) + materialized_constants

        # Register contexts last: their endpoints may name units and their
        # factors may name constants the package itself introduced, so both
        # have to exist first. Registration only makes the context
        # available — its edges enter a graph when `using_context` activates
        # it, which is the whole point of a context being conditional.
        for context_def in package.contexts:
            new.register_context(context_def.materialize(new))

        # Track loaded package name
        new._loaded_packages = self._loaded_packages | {package.name}

        return new

    @staticmethod
    def _package_edge_already_covered(
        edge_def: 'EdgeDef',
        graph: 'Graph',
    ) -> bool:
        """Check if a package edge is redundant because the graph can already convert between its endpoints."""
        with using_conversion_graph(graph):
            try:
                src_unit = _parse_unit(edge_def.src)
                dst_unit = _parse_unit(edge_def.dst)
            except UnknownUnitError:
                return False  # Can't resolve — let materialize handle the error

        try:
            graph.convert(src=src_unit, dst=dst_unit)
            return True  # Path already exists
        except (ConversionNotFound, DimensionMismatch):
            return False

    # ------------- Internal Helpers ------------------------------------------

    def _ensure_dimension(self, dim: Dimension) -> None:
        if dim not in self._unit_edges:
            self._unit_edges[dim] = {}

    def _has_direct_unit_edge(self, *, src: Unit, dst: Unit) -> bool:
        dim = src.dimension
        return (
            dim in self._unit_edges
            and src in self._unit_edges[dim]
            and dst in self._unit_edges[dim][src]
        )

    def _get_direct_unit_edge(self, *, src: Unit, dst: Unit) -> Map:
        return self._unit_edges[src.dimension][src][dst]

    def _product_key(self, product: UnitProduct) -> tuple:
        """Create a hashable key for a UnitProduct."""
        # Sort by unit name for stable ordering
        items = sorted(
            ((f.unit.name, f.unit.dimension, f.scale, exp) for f, exp in product.factors.items()),
            key=lambda x: (x[0], str(x[1]))
        )
        return tuple(items)

    # ------------- Conversion ------------------------------------------------

    def convert(
        self,
        *,
        src: Union[Unit, UnitProduct],
        dst: Union[Unit, UnitProduct],
    ) -> Map:
        """Find or compose a conversion Map from src to dst.

        Parameters
        ----------
        src : Unit or UnitProduct
            Source unit expression.
        dst : Unit or UnitProduct
            Destination unit expression.

        Returns
        -------
        Map
            The conversion morphism.

        Raises
        ------
        DimensionMismatch
            If src and dst have different dimensions.
        ConversionNotFound
            If no conversion path exists.
        """
        # Check cache first (units are hashable)
        cache_key = (src, dst)
        if cache_key in self._conversion_cache:
            return self._conversion_cache[cache_key]

        # Both plain Units
        if isinstance(src, Unit) and not isinstance(src, UnitProduct):
            if isinstance(dst, Unit) and not isinstance(dst, UnitProduct):
                try:
                    result, license_ = self._convert_units_with_license(src=src, dst=dst)
                except ConversionNotFound as unit_miss:
                    # A package may bind a unit to a composite expression
                    # (edge dst = "meter^3"); such product edges are
                    # invisible to unit-level BFS. Retry in product space,
                    # where base-form sibling links unify composite nodes
                    # with named units. Only failed lookups take this path.
                    try:
                        result = self._bfs_product_path(
                            src=UnitProduct.from_unit(src),
                            dst=UnitProduct.from_unit(dst),
                        )
                        license_ = None
                    except ConversionNotFound:
                        raise unit_miss
                self._conversion_cache[cache_key] = result
                self._conversion_license_cache[cache_key] = license_
                return result

        # At least one is a UnitProduct
        src_prod = src if isinstance(src, UnitProduct) else UnitProduct.from_unit(src)
        dst_prod = dst if isinstance(dst, UnitProduct) else UnitProduct.from_unit(dst)
        result = self._convert_products(src=src_prod, dst=dst_prod)
        self._conversion_cache[cache_key] = result
        self._conversion_license_cache[cache_key] = None
        return result

    def convert_with_license(self, *, src, dst) -> 'tuple[Map, str | None]':
        """Like :meth:`convert`, also naming the contingent context the path took.

        The second element is the ``name`` of the contingent
        :class:`~ucon.contexts.ConversionContext` whose edge the chosen path
        used, or ``None`` when every edge on it was definitional. Only
        unit-level paths carry a license; product paths report ``None``.
        ``Number.to`` uses it to decide whether arrival at a unit declaring a
        sibling kind is a licensed re-kind (a dated rate table) or a label
        nothing earned.
        """
        conversion_map = self.convert(src=src, dst=dst)
        return conversion_map, self._conversion_license_cache.get((src, dst))

    def _convert_units(self, *, src: Unit, dst: Unit) -> Map:
        """Convert between plain Units via BFS; see :meth:`_convert_units_with_license`."""
        return self._convert_units_with_license(src=src, dst=dst)[0]

    def _convert_units_with_license(self, *, src: Unit, dst: Unit) -> 'tuple[Map, str | None]':
        """Convert between plain Units via BFS, naming the contingent license taken.

        Handles cross-basis conversions via rebased units.
        """
        if src == dst:
            return LinearMap.identity(), None

        # Check if src has a rebased version that can reach dst
        if src in self._rebased:
            for rebased in self._rebased[src]:
                if rebased.dimension == dst.dimension:
                    # Convert via the rebased unit
                    return self._bfs_convert(start=rebased, target=dst, dim=dst.dimension)

        # Check if dst has a rebased version (inverse conversion)
        if dst in self._rebased:
            for rebased_dst in self._rebased[dst]:
                if rebased_dst.dimension == src.dimension:
                    # Convert from src to the rebased dst
                    return self._bfs_convert(start=src, target=rebased_dst, dim=src.dimension)

        # Check for dimension mismatch
        if src.dimension != dst.dimension:
            # Try cross-dimensional BFS (context edges span dimensions)
            try:
                return self._bfs_convert_cross_dimensional(start=src, target=dst)
            except ConversionNotFound:
                pass

            # If BasisGraph is available, check if cross-basis conversion is possible
            if self._basis_graph is not None:
                src_basis = src.dimension.vector.basis
                dst_basis = dst.dimension.vector.basis
                if src_basis != dst_basis and self._basis_graph.are_connected(src_basis, dst_basis):
                    # Bases are connected but no rebased path found above
                    raise ConversionNotFound(
                        f"No conversion path from {src} to {dst}. "
                        f"Bases {src_basis.name} and {dst_basis.name} are connected, "
                        f"but no rebased unit edge has been registered."
                    )
            raise DimensionMismatch(f"{src.dimension} != {dst.dimension}")

        # Direct edge?
        if self._has_direct_unit_edge(src=src, dst=dst):
            return self._get_direct_unit_edge(src=src, dst=dst), self._contingent_license(src, dst)

        # BFS in same dimension
        return self._bfs_convert(start=src, target=dst, dim=src.dimension)

    def _contingent_license(self, src, dst) -> str | None:
        """The contingent context licensing ``src -> dst``, if any.

        ``None`` for ordinary edges and for edges from definitional
        contexts — both are unrestricted in pathfinding.
        """
        if not self._contingent_edges:
            return None
        return self._contingent_edges.get((src, dst))

    @staticmethod
    def _admits(carried: str | None, license_: str | None) -> bool:
        """Whether a path already carrying ``carried`` may take this edge.

        A path may draw on at most one contingent context. Definitional
        edges (``license_ is None``) are always admitted; a contingent edge
        is admitted only if the path carries no other dated table.
        """
        return license_ is None or carried is None or carried == license_

    def _bfs_convert(self, *, start, target, dim: Dimension) -> 'tuple[Map, str | None]':
        """BFS to find conversion path within a dimension.

        Visited state is keyed by ``(node, carried_license)`` so a node
        reachable both definitionally and through a dated table is explored
        under each, rather than the first arrival foreclosing the other.

        Exhausting the queue having declined at least one edge on
        :meth:`_admits` raises :class:`ContingentCompositionRefused` rather
        than :class:`ConversionNotFound`, mirroring
        :meth:`_bfs_convert_cross_dimensional`. The distinction is
        load-bearing: :meth:`convert` retries a *miss* in product space,
        where no contingent filtering applies, so a refusal reported as a
        miss would be composed anyway.
        """
        if dim not in self._unit_edges:
            raise ConversionNotFound(f"No edges for dimension {dim}")

        visited: dict = {(start, None): LinearMap.identity()}
        queue = deque([(start, None)])
        blocked: set = set()

        while queue:
            current, carried = queue.popleft()
            current_map = visited[(current, carried)]

            if current not in self._unit_edges[dim]:
                continue

            for neighbor, edge_map in self._unit_edges[dim][current].items():
                license_ = self._contingent_license(current, neighbor)
                if not self._admits(carried, license_):
                    # Two dated tables in one path would invent a rate
                    # neither published, with no well-defined date.
                    blocked.update((carried, license_))
                    continue
                next_carried = carried or license_
                if (neighbor, next_carried) in visited:
                    continue

                composed = edge_map @ current_map
                visited[(neighbor, next_carried)] = composed

                if neighbor == target:
                    return composed, next_carried

                queue.append((neighbor, next_carried))

        if blocked:
            # A path existed and was declined, which is a different fact
            # from no path existing. ``convert`` retries a miss in product
            # space, where no contingent filtering applies; a refusal must
            # not be retried there.
            raise ContingentCompositionRefused(
                src=start,
                dst=target,
                contexts=tuple(sorted(c for c in blocked if c)),
            )

        raise ConversionNotFound(f"No path from {start} to {target}")

    def _bfs_convert_cross_dimensional(self, *, start, target) -> 'tuple[Map, str | None]':
        """BFS across ALL dimension partitions.

        Used for context edges that span dimensions (e.g., meter -> hertz
        in a spectroscopy context). Searches every dimension partition
        for edges from the current node.
        """
        visited: dict = {(start, None): LinearMap.identity()}
        queue = deque([(start, None)])
        blocked: set = set()

        while queue:
            current, carried = queue.popleft()
            current_map = visited[(current, carried)]

            for dim, dim_edges in self._unit_edges.items():
                if current not in dim_edges:
                    continue
                for neighbor, edge_map in dim_edges[current].items():
                    license_ = self._contingent_license(current, neighbor)
                    if not self._admits(carried, license_):
                        # Two dated tables in one path would invent a rate
                        # neither published, with no well-defined date.
                        blocked.update((carried, license_))
                        continue
                    next_carried = carried or license_
                    if (neighbor, next_carried) in visited:
                        continue

                    composed = edge_map @ current_map
                    visited[(neighbor, next_carried)] = composed

                    if neighbor == target:
                        return composed, next_carried

                    queue.append((neighbor, next_carried))

        if blocked:
            # A path existed and was declined, which is a different fact
            # from no path existing.
            raise ContingentCompositionRefused(
                src=start,
                dst=target,
                contexts=tuple(sorted(c for c in blocked if c)),
            )

        raise ConversionNotFound(
            f"No cross-dimensional path from {start} to {target}"
        )

    def _product_from_key(self, key: tuple) -> UnitProduct | None:
        """Reconstruct a UnitProduct from a product-edge key.

        Product-edge neighbors are discovered by key alone; rebuilding the
        product lets the search continue expanding from them (unit edges,
        base-form siblings). Returns ``None`` when any unit name in the key
        does not resolve in this graph's registry.
        """
        factors = {}
        for name, _dim, scale, exp in key:
            unit = self._name_registry_cs.get(name) or self._name_registry.get(name.lower())
            if unit is None:
                return None
            factors[UnitFactor(unit, scale)] = exp
        return UnitProduct(factors)

    def _base_form_siblings(self, product: UnitProduct):
        """Yield ``(unit, map)`` for registered units sharing *product*'s base form.

        A product like ``meter³`` and a registered unit like ``liter``
        decompose to the same base-unit signature; they are the same
        physical node up to the ratio of prefactors. Yields each such unit
        with the ``LinearMap`` taking product-values to unit-values.
        """
        try:
            base, prefactor = product.to_base_form()
        except (AttributeError, TypeError):
            return
        sig = tuple(sorted((u.name, e) for u, e in base.items()))
        for unit in set(self._name_registry.values()):
            bf = unit.base_form
            if bf is None or not bf.prefactor:
                continue
            unit_sig = tuple(sorted((u.name, e) for u, e in bf.factors))
            if unit_sig == sig:
                yield unit, LinearMap(prefactor / bf.prefactor)

    def _bfs_product_path(self, *, src: UnitProduct, dst: UnitProduct) -> Map:
        """
        BFS to find conversion path through product AND unit edges.

        Used for cross-dimension conversions where vectors match but dimensions differ
        (e.g., gallon → liter → m³).

        Traverses product edges, unit edges (for single-unit products), and
        base-form sibling links (a product node and a registered unit with
        the same base-form signature are the same node up to a prefactor
        ratio — e.g. ``meter³`` ↔ ``liter``).
        """
        src_key = self._product_key(src)
        dst_key = self._product_key(dst)

        # Direct edge?
        if src_key in self._product_edges and dst_key in self._product_edges.get(src_key, {}):
            return self._product_edges[src_key][dst_key]

        # BFS over product edges AND unit edges
        # Store: key → (Map, UnitProduct)
        visited: dict[tuple, tuple[Map, UnitProduct]] = {src_key: (LinearMap.identity(), src)}
        queue = deque([src_key])

        while queue:
            current_key = queue.popleft()
            current_map, current_product = visited[current_key]

            # Try product edges
            if current_key in self._product_edges:
                for neighbor_key, edge_map in self._product_edges[current_key].items():
                    if neighbor_key in visited:
                        continue

                    composed = edge_map @ current_map
                    visited[neighbor_key] = (composed, self._product_from_key(neighbor_key))

                    if neighbor_key == dst_key:
                        return composed

                    queue.append(neighbor_key)

            # Try unit edges if current is a single-unit product
            if current_product is not None and len(current_product.factors) == 1:
                factor, exp = next(iter(current_product.factors.items()))
                if abs(exp - 1.0) < 1e-12:  # exponent is 1
                    unit = factor.unit
                    dim = unit.dimension
                    if dim in self._unit_edges and unit in self._unit_edges[dim]:
                        for neighbor_unit, edge_map in self._unit_edges[dim][unit].items():
                            # Wrap neighbor as UnitProduct
                            neighbor_prod = UnitProduct.from_unit(neighbor_unit)
                            neighbor_key = self._product_key(neighbor_prod)

                            if neighbor_key in visited:
                                continue

                            # Apply scale factor from original factor
                            scale_factor = factor.scale.value.evaluated
                            neighbor_factor = UnitFactor(neighbor_unit, Scale.one)
                            scale_map = LinearMap(scale_factor)
                            composed = edge_map @ scale_map @ current_map

                            visited[neighbor_key] = (composed, neighbor_prod)

                            if neighbor_key == dst_key:
                                return composed

                            queue.append(neighbor_key)

            # Base-form siblings: a product node and a registered unit with
            # the same base-form signature are the same physical node up to
            # a prefactor ratio (meter³ ↔ liter). This is what makes an edge
            # bound to a composite expression reachable from named units.
            if current_product is not None:
                for sibling, sibling_map in self._base_form_siblings(current_product):
                    neighbor_prod = UnitProduct.from_unit(sibling)
                    neighbor_key = self._product_key(neighbor_prod)

                    if neighbor_key in visited:
                        continue

                    composed = sibling_map @ current_map
                    visited[neighbor_key] = (composed, neighbor_prod)

                    if neighbor_key == dst_key:
                        return composed

                    queue.append(neighbor_key)

        raise ConversionNotFound(f"No product path from {src} to {dst}")

    def _as_atomic_unit(self, product: UnitProduct) -> "Unit | None":
        """Resolve a product to an atomic Unit, structurally or by registered name.

        A single-factor product already carries its base unit and its scale, so
        it converts structurally and is never re-resolved by name. Its rendered
        name is a scale prefix joined to a symbol, which may collide with an
        unrelated catalog unit: ``nmi`` renders nano-mile but names the nautical
        mile, and ``ft`` renders femto-metric_ton but names the foot. Resolving
        such a product by name substitutes a different unit -- often of a
        different dimension -- which is how a cross-dimension conversion came to
        be admitted instead of refused.

        Only multi-factor products take the name bridge. Those are the
        composites it exists for: ``Pa·s`` parses to two factors and names the
        registered ``pascal_second``.
        """
        unit = product.as_unit()
        if unit is not None:
            return unit
        if len(product.factors) < 2:
            return None
        resolved = self.resolve_unit(product.shorthand)
        return resolved[0] if resolved is not None else None

    def _convert_products(self, *, src: UnitProduct, dst: UnitProduct) -> Map:
        """Convert between UnitProducts.

        Tries in order:
        1. Direct product edge
        2. Product edge to base-scale version of dst (then apply scale)
        3. Factorwise decomposition
        4. (On dimension mismatch) Unit-level cross-basis conversion if both
           products are trivial single-unit wrappers
        """
        if src.dimension != dst.dimension:
            # Before raising, check if both products can be resolved to atomic
            # units with a cross-basis conversion path (e.g., poise → Pa·s
            # where cgs_dynamic_viscosity ≠ dynamic_viscosity but a rebased
            # edge exists at the Unit level).
            #
            # Resolution strategy (for each product): see _as_atomic_unit.
            # A single-factor product is not resolved by name, so a scaled
            # factor whose rendering collides with a catalog unit reaches the
            # raise below rather than converting as that unit.
            src_unit = self._as_atomic_unit(src)
            dst_unit = self._as_atomic_unit(dst)
            if src_unit is not None and dst_unit is not None:
                return self._convert_units(src=src_unit, dst=dst_unit)
            raise DimensionMismatch(f"{src.dimension} != {dst.dimension}")

        # Check for direct product edge first
        src_key = self._product_key(src)
        dst_key = self._product_key(dst)

        if src_key in self._product_edges and dst_key in self._product_edges.get(src_key, {}):
            return self._product_edges[src_key][dst_key]

        # Same product? Identity.
        if src_key == dst_key:
            return LinearMap.identity()

        # Try product edge to base-scale version of dst
        # This handles cases like BTU/h → kW where edge exists to watt but not kW
        dst_base_factors = {
            UnitFactor(f.unit, Scale.one): exp
            for f, exp in dst.factors.items()
        }
        dst_base = UnitProduct(dst_base_factors)
        dst_base_key = self._product_key(dst_base)
        if dst_base_key != dst_key and src_key in self._product_edges:
            if dst_base_key in self._product_edges.get(src_key, {}):
                # Found edge to base-scale version, compose with scale factor
                base_map = self._product_edges[src_key][dst_base_key]
                scale_ratio = dst_base.fold_scale() / dst.fold_scale()
                return LinearMap(scale_ratio) @ base_map

        # Before factorwise decomposition, try resolving products to atomic
        # units via the graph's name registry.  Composite strings like "Pa·s"
        # parse into multi-factor products but may correspond to registered
        # atomic units (pascal_second) that have direct conversion edges.
        src_unit = self._as_atomic_unit(src)
        dst_unit = self._as_atomic_unit(dst)
        if src_unit is not None and dst_unit is not None:
            try:
                return self._convert_units(src=src_unit, dst=dst_unit)
            except (ConversionNotFound, DimensionMismatch):
                pass  # Fall through to factorwise

        # Try factorwise decomposition
        try:
            return self._convert_factorwise(src=src, dst=dst)
        except ConversionNotFound:
            pass

        # Base-form fallback: decompose both products to SI base units and
        # compare signatures.  If they match, the conversion factor is the
        # ratio of prefactors.  This handles cases where factor structures
        # don't align (e.g. kg·m/s² → N, J/L → Pa, W/m² → BTU/(h·ft²))
        # without requiring explicit product edges — the definitional
        # identity is already encoded in each unit's BaseForm.
        return self._convert_via_base_form(src=src, dst=dst)

    def _convert_factorwise(self, *, src: UnitProduct, dst: UnitProduct) -> Map:
        """
        Factorwise conversion when factor structures align.

        Uses vector-based grouping instead of Dimension enum identity,
        so that named dimensions (volume) match their base expansions (length³).
        """
        try:
            src_by_dim = src.factors_by_dimension()
            dst_by_dim = dst.factors_by_dimension()
        except ValueError as e:
            raise ConversionNotFound(f"Ambiguous decomposition: {e}")

        # Group by EFFECTIVE dimensional vector (dimension × exponent).
        # This allows volume¹ (vec = L³) to match length³ (vec = L¹ × 3 = L³).
        src_by_vector: dict[Vector, tuple[UnitFactor, float, Dimension]] = {}
        dst_by_vector: dict[Vector, tuple[UnitFactor, float, Dimension]] = {}

        for dim, (factor, exp) in src_by_dim.items():
            # Effective vector = dimension's vector raised to exponent
            effective_vec = dim.vector ** exp
            if effective_vec in src_by_vector:
                raise ConversionNotFound(
                    f"Multiple source factors with same effective dimensional vector: {effective_vec}"
                )
            src_by_vector[effective_vec] = (factor, exp, dim)

        for dim, (factor, exp) in dst_by_dim.items():
            # Effective vector = dimension's vector raised to exponent
            effective_vec = dim.vector ** exp
            if effective_vec in dst_by_vector:
                raise ConversionNotFound(
                    f"Multiple destination factors with same effective dimensional vector: {effective_vec}"
                )
            dst_by_vector[effective_vec] = (factor, exp, dim)

        # Check that effective vectors match
        if set(src_by_vector.keys()) != set(dst_by_vector.keys()):
            raise ConversionNotFound(
                f"Factor structures don't align: {set(src_by_dim.keys())} vs {set(dst_by_dim.keys())}"
            )

        result = LinearMap.identity()

        for vec, (src_factor, src_exp, src_dim) in src_by_vector.items():
            dst_factor, dst_exp, dst_dim = dst_by_vector[vec]

            # Pseudo-dimensions (angle, solid_angle, ratio) are semantically isolated.
            # They share zero vectors but must NOT convert between each other.
            src_is_pseudo = getattr(src_dim, 'is_pseudo', False)
            dst_is_pseudo = getattr(dst_dim, 'is_pseudo', False)
            if src_is_pseudo or dst_is_pseudo:
                if src_dim != dst_dim:
                    raise ConversionNotFound(
                        f"Cannot convert between pseudo-dimensions: {src_dim.name} and {dst_dim.name}"
                    )

            # Same dimension case: exponents must match, convert units directly
            if src_dim == dst_dim or (src_dim.vector == dst_dim.vector and abs(src_exp - dst_exp) < 1e-12):
                if abs(src_exp - dst_exp) > 1e-12:
                    raise ConversionNotFound(
                        f"Exponent mismatch for {src_dim}: {src_exp} vs {dst_exp}"
                    )

                # Scale ratio
                src_scale_val = src_factor.scale.value.evaluated
                dst_scale_val = dst_factor.scale.value.evaluated
                scale_ratio = src_scale_val / dst_scale_val
                scale_map = LinearMap(scale_ratio)

                # Unit conversion (if different base units)
                if src_factor.unit == dst_factor.unit:
                    unit_map = LinearMap.identity()
                else:
                    unit_map = self._convert_units(
                        src=src_factor.unit,
                        dst=dst_factor.unit,
                    )

                # Combine scale and unit conversion, apply exponent
                factor_map = (scale_map @ unit_map) ** src_exp
                result = result @ factor_map

            else:
                # Cross-dimension case: e.g., volume¹ ↔ length³
                # Need to find a path through product edges (e.g., gallon → liter → m³)
                src_product = UnitProduct({src_factor: src_exp})
                dst_product = UnitProduct({dst_factor: dst_exp})

                # Try BFS over product edges to find a path
                try:
                    factor_map = self._bfs_product_path(src=src_product, dst=dst_product)
                except ConversionNotFound:
                    raise ConversionNotFound(
                        f"No conversion path from {src_product} ({src_dim}) to {dst_product} ({dst_dim})"
                    )

                result = result @ factor_map

        return result

    def _convert_via_base_form(self, *, src: UnitProduct, dst: UnitProduct) -> Map:
        """Convert by decomposing both products to SI base units.

        Every unit with a ``base_form`` can be expressed as a prefactor
        times a product of base units.  If src and dst decompose to the
        same base-unit signature, the conversion factor is simply
        ``src_prefactor / dst_prefactor``.

        This is the most general fallback — it handles any pair of
        unit expressions that are dimensionally equivalent, regardless
        of how their factor structures are arranged (e.g. ``J/L → Pa``,
        ``kg·m/s² → N``, ``W/m² → BTU/(h·ft²)``).
        """
        try:
            src_base, src_pre = src.to_base_form()
            dst_base, dst_pre = dst.to_base_form()
        except (AttributeError, TypeError):
            raise ConversionNotFound(
                f"Cannot decompose to base form: {src} or {dst}"
            )

        src_sig = tuple(sorted((u.name, e) for u, e in src_base.items()))
        dst_sig = tuple(sorted((u.name, e) for u, e in dst_base.items()))

        if src_sig != dst_sig:
            raise ConversionNotFound(
                f"Base-form signatures differ: {src_sig} vs {dst_sig}"
            )

        return LinearMap(src_pre / dst_pre)

    # ------------- Serialization ----------------------------------------------

    def to_toml(
        self,
        path: Union[str, 'Path'],
        *,
        kinds: 'KindLattice | None' = None,
        formulas: 'FormulaRegistry | None' = None,
        aspects: 'AspectForest | None' = None,
    ) -> None:
        """Export this graph to a TOML file.

        Parameters
        ----------
        path : str or Path
            Destination file path.
        kinds : KindLattice or None
            Optional kind lattice to serialize as ``[[kinds]]`` sections.
        formulas : FormulaRegistry or None
            Optional formula registry to serialize as ``[[formulas]]``
            sections.
        aspects : AspectForest or None
            Optional aspect forest to serialize as ``[[aspects]]``
            sections.

        Raises
        ------
        ImportError
            If ``tomli_w`` is not installed.
        """
        from ucon.serialization import to_toml
        to_toml(self, path, kinds=kinds, formulas=formulas, aspects=aspects)

    @classmethod
    def from_toml(cls, path: Union[str, 'Path'], *, strict: bool = True) -> 'Graph':
        """Import a graph from a TOML file.

        Parameters
        ----------
        path : str or Path
            Source file path.
        strict : bool
            When ``True`` (default), raise ``GraphLoadError`` if any edge
            references an unresolvable unit.  When ``False``, silently skip
            unresolvable edges.

        Returns
        -------
        Graph
            The reconstructed graph.
        """
        from ucon.serialization import from_toml
        return from_toml(path, strict=strict)

    # ------------- Equality ---------------------------------------------------

    @staticmethod
    def _maps_equal(m: Map, other_m: Map) -> bool:
        """Compare two maps by evaluating at test points.

        Tries (1.0, 0.0) first; falls back to (1.0, 2.0) if 0.0
        raises; falls back to (0.5, 2.0) if 1.0 also raises.
        Returns True when no evaluable test points can distinguish
        the maps (conservative: assumes equal).
        """
        try:
            if abs(m(1.0) - other_m(1.0)) > 1e-9:
                return False
            if abs(m(0.0) - other_m(0.0)) > 1e-9:
                return False
            return True
        except (ValueError, ZeroDivisionError):
            pass

        # Fallback: 0.0 (or 1.0) raised — try alternative points
        try:
            if abs(m(1.0) - other_m(1.0)) > 1e-9:
                return False
            if abs(m(2.0) - other_m(2.0)) > 1e-9:
                return False
            return True
        except (ValueError, ZeroDivisionError):
            pass

        # Last resort: both common points fail (e.g. nines inverse at 1.0)
        try:
            if abs(m(0.5) - other_m(0.5)) > 1e-9:
                return False
            if abs(m(2.0) - other_m(2.0)) > 1e-9:
                return False
            return True
        except (ValueError, ZeroDivisionError):
            # No evaluable test points — structurally compare types
            return type(m) is type(other_m)

    @staticmethod
    def _non_rebased_edges(dim_edges: dict) -> dict[Unit, dict[Unit, Map]]:
        """Filter a dimension's edge dict to exclude RebasedUnit nodes."""
        return {
            src: {
                dst: m
                for dst, m in neighbors.items()
                if not isinstance(dst, RebasedUnit)
            }
            for src, neighbors in dim_edges.items()
            if not isinstance(src, RebasedUnit)
        }

    def _cross_basis_edge_signature(
        self, rebased_list: list[RebasedUnit],
    ) -> dict[tuple[str, str, str], Map]:
        """Build a signature dict for cross-basis edges from a rebased list.

        Returns {(original_name, dst_name, transform_key): map} for each
        non-rebased destination reachable from the rebased units.
        """
        sig: dict[tuple[str, str, str], Map] = {}
        for rebased in rebased_list:
            dim = rebased.dimension
            if dim not in self._unit_edges:
                continue
            if rebased not in self._unit_edges[dim]:
                continue
            bt = rebased.basis_transform
            transform_key = f"{bt.source.name}_TO_{bt.target.name}"
            for dst, m in self._unit_edges[dim][rebased].items():
                if isinstance(dst, RebasedUnit):
                    continue
                key = (rebased.original.name, dst.name, transform_key)
                sig[key] = m
        return sig

    def __eq__(self, other: object) -> bool:
        """Compare graphs for structural equality.

        Two graphs are equal if they have the same registered unit names,
        the same edge conversions (within tolerance), the same loaded
        packages, the same constants, and the same contexts.
        """
        if not isinstance(other, Graph):
            return NotImplemented

        # Compare registered unit names
        if set(self._name_registry_cs.keys()) != set(other._name_registry_cs.keys()):
            return False

        # Compare loaded packages
        if self._loaded_packages != other._loaded_packages:
            return False

        # Compare package constants (all serialized fields)
        if len(self._package_constants) != len(other._package_constants):
            return False
        for c_self, c_other in zip(self._package_constants, other._package_constants):
            if (c_self.symbol, c_self.name, c_self.value,
                c_self.uncertainty, c_self.source, c_self.category) != \
               (c_other.symbol, c_other.name, c_other.value,
                c_other.uncertainty, c_other.source, c_other.category):
                return False
            # Compare unit by dimension (unit object form may differ across round-trip)
            if c_self.unit.dimension != c_other.unit.dimension:
                return False

        # Compare basis graph structure
        if (self._basis_graph is None) != (other._basis_graph is None):
            return False
        if self._basis_graph is not None and other._basis_graph is not None:
            self_edges = {
                (src.name, tgt.name)
                for src, targets in self._basis_graph._edges.items()
                for tgt in targets
            }
            other_edges = {
                (src.name, tgt.name)
                for src, targets in other._basis_graph._edges.items()
                for tgt in targets
            }
            if self_edges != other_edges:
                return False

        # Compare unit edges (symmetric: check both directions)
        self_dims = set(self._unit_edges.keys())
        other_dims = set(other._unit_edges.keys())
        if self_dims != other_dims:
            return False

        for dim in self_dims:
            self_filtered = self._non_rebased_edges(self._unit_edges[dim])
            other_filtered = self._non_rebased_edges(other._unit_edges[dim])

            # Symmetric src-node check
            if set(self_filtered.keys()) != set(other_filtered.keys()):
                return False

            for src, neighbors in self_filtered.items():
                other_neighbors = other_filtered.get(src, {})
                # Symmetric dst-node check
                if set(neighbors.keys()) != set(other_neighbors.keys()):
                    return False
                for dst, m in neighbors.items():
                    other_m = other_neighbors[dst]
                    if not self._maps_equal(m, other_m):
                        return False

        # Compare product edges (already symmetric)
        if set(self._product_edges.keys()) != set(other._product_edges.keys()):
            return False
        for src_key, neighbors in self._product_edges.items():
            other_neighbors = other._product_edges.get(src_key, {})
            if set(neighbors.keys()) != set(other_neighbors.keys()):
                return False
            for dst_key, m in neighbors.items():
                other_m = other_neighbors[dst_key]
                if not self._maps_equal(m, other_m):
                    return False

        # Compare cross-basis rebased units and their edge maps
        if set(self._rebased.keys()) != set(other._rebased.keys()):
            return False
        for original, rebased_list in self._rebased.items():
            other_rebased_list = other._rebased.get(original, [])
            # Build {(original_name, dst_name, transform_name): map} for each side
            self_xb = self._cross_basis_edge_signature(rebased_list)
            other_xb = other._cross_basis_edge_signature(other_rebased_list)
            if set(self_xb.keys()) != set(other_xb.keys()):
                return False
            for key, m in self_xb.items():
                other_m = other_xb[key]
                if not self._maps_equal(m, other_m):
                    return False

        # Compare registered contexts
        if set(self._contexts.keys()) != set(other._contexts.keys()):
            return False
        for name, ctx in self._contexts.items():
            other_ctx = other._contexts[name]
            if ctx.description != other_ctx.description:
                return False
            if len(ctx.edges) != len(other_ctx.edges):
                return False
            for edge, other_edge in zip(ctx.edges, other_ctx.edges):
                if edge.src.name != other_edge.src.name:
                    return False
                if edge.dst.name != other_edge.dst.name:
                    return False
                if not self._maps_equal(edge.map, other_edge.map):
                    return False

        # Compare kind lattice
        if (self._kind_lattice is None) != (other._kind_lattice is None):
            return False
        if self._kind_lattice is not None and other._kind_lattice is not None:
            if set(self._kind_lattice.names()) != set(other._kind_lattice.names()):
                return False

        # Compare aspect forest
        if (self._aspect_forest is None) != (other._aspect_forest is None):
            return False
        if self._aspect_forest is not None and other._aspect_forest is not None:
            if ({a.name for a in self._aspect_forest}
                    != {a.name for a in other._aspect_forest}):
                return False

        return True


# Backward-compatible alias
ConversionGraph = Graph


# ---------------------------------------------------------------------------
# Default-graph lifecycle (inlined from former ``ucon.graph_registry``)
# ---------------------------------------------------------------------------

_graph_context: ContextVar[Graph | None] = ContextVar("graph", default=None)


def get_default_graph() -> Graph:
    """Get the current conversion graph.

    Priority:
    1. Context-local graph (from ``using_conversion_graph``)
    2. Active :class:`~ucon.system.UnitSystem`'s ``conversion_graph``
    """
    # Check context first
    graph = _graph_context.get()
    if graph is not None:
        return graph

    # Check active system (payload is an ucon.system.ActiveContext bundle)
    ctx = _active_system.get()
    if ctx is not None:
        return ctx.system.conversion_graph

    raise RuntimeError(
        "No conversion graph available. This usually means "
        "get_default_graph() was called before 'import ucon' completed."
    )


@contextmanager
def using_conversion_graph(graph: Graph):
    """Context manager for scoped :class:`Graph` override.

    Sets both the conversion graph and parsing graph contexts, so that
    name resolution and conversions both use the same graph.

    Usage::

        with using_conversion_graph(custom_graph):
            result = value.to(target)        # uses custom_graph
            unit = parse_unit("custom_unit") # resolves in custom_graph

    Parameters
    ----------
    graph : Graph
        The graph to use within this context.

    Yields
    ------
    Graph
        The same graph passed in.
    """
    token_graph = _graph_context.set(graph)
    token_parsing = _parsing_graph.set(graph)
    try:
        yield graph
    finally:
        _graph_context.reset(token_graph)
        _parsing_graph.reset(token_parsing)


