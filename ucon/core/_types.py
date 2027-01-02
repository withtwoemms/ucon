# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
ucon.core._types
================

Colocated core types for the ucon unit system.

This module contains all core types that previously lived in separate
submodules (``scale``, ``unit``, ``product``, ``quantity``). Colocation
eliminates 11 deferred (function-body) imports that existed solely to
break circular import cycles between these tightly coupled classes.

Class definition order follows the dependency DAG::

    Exponent → _ScaleDescriptor → Scale
      → BaseForm → Unit → RebasedUnit → UnitFactor
        → UnitProduct
          → DimensionConstraint → Number → Ratio
            → NumberArray

External consumers should import from :mod:`ucon.core` (the re-export
facade) rather than from this private module directly.
"""
from __future__ import annotations

import math
import sys
import warnings
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache, reduce, total_ordering
from types import DynamicClassAttribute
from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    FrozenSet,
    Iterator,
    NamedTuple,
    Tuple,
    Union,
)

if sys.version_info >= (3, 9):
    from typing import Annotated
else:
    from typing_extensions import Annotated  # type: ignore[assignment]

from ucon._active import _active as _sys_active_var
from ucon.aspects.exceptions import (
    AspectClaimRefused,
    AspectNotApplicable,
    AspectRefused,
)
from ucon.aspects.resolution import resolve_add_aspects, resolve_mul_aspects
from ucon.aspects.types import Aspect
from ucon.basis import Basis, BasisGraph
from ucon.core._parsing_graph import _parsing_graph
from ucon.core.exceptions import (
    KindArrivalRefused,
    KindClaimRefused,
    KindDimensionMismatch,
    KindMismatch,
    ScalarArithmeticRefused,
    UnitDefinitionMismatch,
    UnitsNotNormalizable,
)
from ucon.formulas.exceptions import FormulaNotFound
from ucon.formulas.types import Operation
from ucon.kinds.exceptions import DisjointKinds, JoinRefused, KindNotFound
from ucon.dimension import Dimension, NONE
from ucon.kinds.types import JoinPolicy, Kind

#: Names that denote the multiplicative identity rather than a quantity.
#: ``""`` is the anonymous unity constructed in code (``units.none``); ``one``
#: is the catalog's canonical unity (#307). Both fold into ``canonical_scale``
#: in a product; any *other* dimension-one unit is a distinguishable symbol
#: and survives as a factor (#318). See :func:`_absorbs_into_scale`.
_UNITY_NAMES = frozenset({"", "one"})


def _absorbs_into_scale(factor) -> bool:
    """Whether a factor folds into ``canonical_scale`` rather than surviving.

    Keyed on identity, not on anonymity: #307 named the canonical unity
    ``one``, so "unnamed" stopped being a usable proxy for "is the
    identity". A dimension-one unit that *names* a quantity -- a currency,
    and after the 3.0.0 retirement every count and ratio unit -- is a
    distinguishable symbol, so it survives as a factor (#318).

    The unity folds **whatever scale it carries**, which is what keeps
    every dimensional consumer of ``factors`` ignorant of it. That was
    measured the hard way: letting a scaled unity survive instead, so the
    renderer could see it, silently broke two of those consumers. See
    :attr:`UnitProduct._absorbed_scale`, which is how #407 gets the symbol
    to the renderer without moving the value.
    """
    return factor.dimension == NONE and factor.name in _UNITY_NAMES


def _carry_absorbed(result, *operands, divisor=None) -> None:
    """Compose operands' absorbed-scale symbols onto ``result``.

    The arithmetic operators multiply ``canonical_scale`` onto an
    already-constructed product, after ``__init__`` has decided whether a
    symbol accounts for the whole residual. Each such site re-runs that
    decision here rather than letting the symbol silently drop, which is
    what made ``<50 c> * <3 m>`` render ``<150.0>``.

    Same rule as the constructor's: keep the composition only where it
    accounts for the whole of ``canonical_scale``, and only where ``Scale``
    arithmetic represented it exactly. Cross-base compositions -- ``kibi``
    against ``centi`` -- do not, and fall back to rendering no symbol.
    """
    composed = Scale.one
    for operand, inverted in [(o, False) for o in operands] + \
            ([(divisor, True)] if divisor is not None else []):
        symbol = getattr(operand, '_absorbed_scale', None)
        if symbol is None:
            if getattr(operand, 'canonical_scale', 1.0) != 1.0:
                return  # a residual with no symbol; nothing honest to render
            continue
        try:
            composed = composed / symbol if inverted else composed * symbol
        except Exception:  # noqa: BLE001 -- unrenderable, not unrepresentable
            return
    if (composed is not Scale.one
            and float(composed.value.evaluated) == result.canonical_scale):
        result._absorbed_scale = composed


#: Linear ratio units that [ADR 013] retires in favour of a ``Scale`` on the
#: unity unit, paired with the scale that replaces each. Rung one warned here
#: from v2.4.3 (#393); rung two raised the class to ``DeprecationWarning`` at
#: v2.5.0 (#404), which is the first rung a caller sees under Python's default
#: filters. Removal is 3.0.0.
#:
#: ``basis_point``'s replacement became expressible only in 2.4.2 (#390) --
#: before exact ``Scale`` powers, 10**-4 had no representation at all.
#:
#: A tuple of pairs rather than a dict: the module holds no mutable state,
#: and six entries make the cold-path lookup free.
_DEPRECATED_RATIO_UNITS = (
    ("fraction", "Scale.one"),
    ("percent", "Scale.centi"),
    ("permille", "Scale.milli"),
    ("basis_point", "Scale.of(10, -4)"),
    ("ppm", "Scale.micro"),
    ("ppb", "Scale.nano"),
)

#: Membership test for the hot path, so an ordinary ``Number`` pays one
#: frozenset lookup rather than a scan.
_DEPRECATED_RATIO_NAMES = frozenset(name for name, _ in _DEPRECATED_RATIO_UNITS)


#: The three cohorts v2.4.3's rung one deliberately excluded, entering the
#: ladder at v2.5.0 (#405). Rung two is v2.7.0; removal is 3.0.0. Each row
#: pairs the unit names with the sentence the warning uses for them, because
#: these targets differ per cohort where the ratio units' differ per unit.
#:
#: The tags cohort is the angle family alone. Once ``_DEPRECATED_RATIO_UNITS``
#: and the other two rows are counted, those eight are the only units in the
#: catalog still carrying a builtin pseudo-dimension tag, so they are the
#: whole of what the tag retirement leaves unwarned. [ADR 014] §10 routes them
#: to kinds on unity while routing ``count`` to the count signature and
#: ``ratio`` to ``Scale``, which is why the count units carry their own row
#: rather than sharing this one.
#:
#: Tuples rather than a dict, as with the ratio table: the module holds no
#: mutable state, and three rows make the cold-path scan free.
_RUNG_ONE_COHORTS = (
    (
        ("bel", "decibel", "neper", "nines"),
        "Use the logarithmic chart instead: these carry a ratio scale rather "
        "than a level, so the transform belongs to the chart stratum. "
        "See docs/internal/decisions/013-the-vector-is-the-only-carrier.md.",
    ),
    (
        ("each", "flop", "op", "instruction", "cycle", "request", "event"),
        "Use a count label instead: the count part of the dimension pair "
        "carries the countable, so the count signature replaces the tag. "
        "See docs/internal/decisions/014-counting-is-not-measuring.md.",
    ),
    (
        (
            "radian",
            "degree",
            "gradian",
            "turn",
            "arcminute",
            "arcsecond",
            "steradian",
            "square_degree",
        ),
        "Declare a Kind over the dimensionless dimension instead: the angle "
        "family becomes kinds on unity when the pseudo-dimension tags retire. "
        "See docs/internal/decisions/014-counting-is-not-measuring.md.",
    ),
)

#: Membership test for the hot path, mirroring ``_DEPRECATED_RATIO_NAMES``.
_RUNG_ONE_NAMES = frozenset(
    name for names, _ in _RUNG_ONE_COHORTS for name in names
)


def _units_in(unit, names: frozenset) -> tuple:
    """Names drawn from ``names`` that ``unit`` carries.

    Covers both a bare :class:`Unit` and a :class:`UnitProduct`, so a
    retiring unit is caught whether it arrives alone or as a factor of a
    product. Attribute access is duck-typed because this runs before
    ``UnitProduct`` is defined.
    """
    if getattr(unit, "name", None) in names:
        return (unit.name,)
    factors = getattr(unit, "factors", None)
    if not factors:
        return ()
    found = []
    for factor in factors:
        name = getattr(getattr(factor, "unit", factor), "name", None)
        if name in names:
            found.append(name)
    return tuple(found)


def _warn_rung_one_units(unit) -> None:
    """Emit rung one for every cohort unit ``unit`` carries (#405).

    Fires at :class:`Number` construction for the same reason the ratio
    rung does: ``ucon.units`` injects its units into the module dict at
    import, so a module ``__getattr__`` would never fire for them. The
    builtin tagged dimensions stay silent at declaration so ``import
    ucon`` emits nothing, which leaves construction as the only place a
    caller reaching for one can be told.
    """
    names = _units_in(unit, _RUNG_ONE_NAMES)
    if not names:
        return
    for name in names:
        guidance = next(
            sentence
            for cohort, sentence in _RUNG_ONE_COHORTS
            if name in cohort
        )
        warnings.warn(
            f"{name!r} as a unit is deprecated and will be removed in ucon "
            f"3.0.0. {guidance}",
            PendingDeprecationWarning,
            stacklevel=4,
        )


def _deprecated_ratio_units_in(unit) -> tuple:
    """Names of retiring ratio units carried by ``unit``.

    Covers both a bare :class:`Unit` and a :class:`UnitProduct`, so
    ``percent`` is caught whether it arrives alone or as a factor of
    ``kg*%``. Attribute access is duck-typed because this runs before
    ``UnitProduct`` is defined.
    """
    return _units_in(unit, _DEPRECATED_RATIO_NAMES)


def _warn_deprecated_ratio_units(unit) -> None:
    """Emit rung two for every retiring ratio unit ``unit`` carries (#404).

    Warns at :class:`Number` construction rather than on attribute access:
    ``ucon.units`` injects its units into the module dict at import, so a
    module ``__getattr__`` would never fire for them. Construction also
    catches a unit however it was obtained -- attribute, alias or parsed
    string.

    ``DeprecationWarning`` rather than ``PendingDeprecationWarning`` since
    v2.5.0. This cohort entered the ladder at v2.4.3, so the warning window
    the policy asks for is open, and this is the rung callers actually see:
    Python's default filters show ``DeprecationWarning`` in ``__main__``
    while keeping ``PendingDeprecationWarning`` silent everywhere.
    """
    names = _deprecated_ratio_units_in(unit)
    if not names:
        return
    replacements = dict(_DEPRECATED_RATIO_UNITS)
    for name in names:
        warnings.warn(
            f"{name!r} as a unit is deprecated and will be removed in ucon "
            f"3.0.0. Use a Scale on the unity unit instead: "
            f"UnitFactor(units.one, {replacements[name]}). "
            f"See docs/internal/decisions/013-the-vector-is-the-only-carrier.md.",
            DeprecationWarning,
            stacklevel=4,
        )

if TYPE_CHECKING:
    from ucon.graph import ConversionGraph
    from ucon.maps import Map
    from ucon.system import UnitSystem

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import ArrayLike, NDArray

# --- lazy numpy accessor ---
_np = None
_np_checked = False


def _get_numpy():
    """Return the numpy module if available, else None. Cached after first call."""
    global _np, _np_checked
    if not _np_checked:
        try:
            import numpy
            _np = numpy
        except ImportError:
            pass
        _np_checked = True
    return _np


# =====================================================================
# Exponent
# =====================================================================

@total_ordering
class Exponent:
    """
    Represents a **base–exponent pair** (e.g., 10³ or 2¹⁰).

    Provides comparison and division semantics used internally to represent
    magnitude prefixes (e.g., kilo, mega, micro).
    """
    bases = {2: math.log2, 10: math.log10}

    __slots__ = ("base", "power")

    def __init__(self, base: int, power: Union[int, float]):
        if base not in self.bases.keys():
            raise ValueError(f'Only the following bases are supported: {reduce(lambda a,b: f"{a}, {b}", self.bases.keys())}')
        self.base = base
        self.power = power

    @property
    def evaluated(self) -> float:
        """Return the numeric value of base ** power."""
        return self.base ** self.power

    def parts(self) -> Tuple[int, Union[int, float]]:
        """Return (base, power) tuple, used for Scale lookups."""
        return self.base, self.power

    def __eq__(self, other: 'Exponent'):
        if not isinstance(other, Exponent):
            raise TypeError(f'Cannot compare Exponent to non-Exponent type: {type(other)}')
        return self.evaluated == other.evaluated

    def __lt__(self, other: 'Exponent'):
        if not isinstance(other, Exponent):
            return NotImplemented
        return self.evaluated < other.evaluated

    def __hash__(self):
        # Hash by rounded numeric equivalence to maintain cross-base consistency
        return hash(round(self.evaluated, 15))

    # ---------- Arithmetic Semantics ----------

    def __truediv__(self, other: 'Exponent'):
        """
        Divide two Exponents.
        - If bases match, returns a relative Exponent.
        - If bases differ, returns a numeric ratio (float).
        """
        if not isinstance(other, Exponent):
            return NotImplemented
        if self.base == other.base:
            return Exponent(self.base, self.power - other.power)
        return self.evaluated / other.evaluated

    def __mul__(self, other: 'Exponent'):
        if not isinstance(other, Exponent):
            return NotImplemented
        if self.base == other.base:
            return Exponent(self.base, self.power + other.power)
        return float(self.evaluated * other.evaluated)

    def __pow__(self, exponent: Union[int, float]) -> "Exponent":
        """
        Raise this Exponent to a numeric power.

        Example:
            Exponent(10, 3) ** 2
            # → Exponent(base=10, power=6)
        """
        return Exponent(self.base, self.power * exponent)

    # ---------- Conversion Utilities ----------

    def to_base(self, new_base: int) -> "Exponent":
        """
        Convert this Exponent to another base representation.

        Example:
            Exponent(2, 10).to_base(10)
            # → Exponent(base=10, power=3.010299956639812)
        """
        if new_base not in self.bases:
            supported = ", ".join(map(str, self.bases))
            raise ValueError(f"Unsupported base {new_base!r}. Supported bases: {supported}")
        new_power = self.bases[new_base](self.evaluated)
        return Exponent(new_base, new_power)

    # ---------- Numeric Interop ----------

    def __float__(self) -> float:
        return float(self.evaluated)

    def __int__(self) -> int:
        return int(self.evaluated)

    # ---------- Representation ----------

    def __repr__(self) -> str:
        return f"Exponent(base={self.base}, power={self.power})"

    def __str__(self) -> str:
        return f"{self.base}^{self.power}"


# =====================================================================
# Scale (with descriptor)
# =====================================================================

@dataclass(frozen=True)
class _ScaleDescriptor:
    exponent: Exponent
    shorthand: str
    alias: str

    @property
    def evaluated(self) -> float:
        return self.exponent.evaluated

    @property
    def base(self) -> int:
        return self.exponent.base

    @property
    def power(self) -> Union[int, float]:
        return self.exponent.power

    def parts(self) -> Tuple[int, Union[int, float]]:
        return (self.base, self.power)

    def __repr__(self):
        tag = self.alias or self.shorthand or "1"
        return f"<_ScaleDescriptor {tag}: {self.base}^{self.power}>"


@total_ordering
class Scale(Enum):
    # Binary
    exbi  = _ScaleDescriptor(Exponent(2, 60), "Ei", "exbi")
    pebi  = _ScaleDescriptor(Exponent(2, 50), "Pi", "pebi")
    tebi  = _ScaleDescriptor(Exponent(2, 40), "Ti", "tebi")
    gibi  = _ScaleDescriptor(Exponent(2, 30), "Gi", "gibi")
    mebi  = _ScaleDescriptor(Exponent(2, 20), "Mi", "mebi")
    kibi  = _ScaleDescriptor(Exponent(2, 10), "Ki", "kibi")

    # Decimal
    quetta = _ScaleDescriptor(Exponent(10,  30), "Q",  "quetta")
    ronna  = _ScaleDescriptor(Exponent(10,  27), "R",  "ronna")
    yotta  = _ScaleDescriptor(Exponent(10,  24), "Y",  "yotta")
    zetta  = _ScaleDescriptor(Exponent(10,  21), "Z",  "zetta")
    exa    = _ScaleDescriptor(Exponent(10,  18), "E",  "exa")
    peta   = _ScaleDescriptor(Exponent(10,  15), "P",  "peta")
    tera   = _ScaleDescriptor(Exponent(10,  12), "T",  "tera")
    giga   = _ScaleDescriptor(Exponent(10,   9), "G",  "giga")
    mega   = _ScaleDescriptor(Exponent(10,   6), "M",  "mega")
    kilo   = _ScaleDescriptor(Exponent(10,   3), "k",  "kilo")
    hecto  = _ScaleDescriptor(Exponent(10,   2), "h",  "hecto")
    deca   = _ScaleDescriptor(Exponent(10,   1), "da", "deca")
    one    = _ScaleDescriptor(Exponent(10,   0), "",   "")
    deci   = _ScaleDescriptor(Exponent(10,  -1), "d",  "deci")
    centi  = _ScaleDescriptor(Exponent(10,  -2), "c",  "centi")
    milli  = _ScaleDescriptor(Exponent(10,  -3), "m",  "milli")
    micro  = _ScaleDescriptor(Exponent(10,  -6), "µ",  "micro")
    nano   = _ScaleDescriptor(Exponent(10,  -9), "n",  "nano")
    pico   = _ScaleDescriptor(Exponent(10, -12), "p",  "pico")
    femto  = _ScaleDescriptor(Exponent(10, -15), "f",  "femto")
    atto   = _ScaleDescriptor(Exponent(10, -18), "a",  "atto")
    zepto  = _ScaleDescriptor(Exponent(10, -21), "z",  "zepto")
    yocto  = _ScaleDescriptor(Exponent(10, -24), "y",  "yocto")
    ronto  = _ScaleDescriptor(Exponent(10, -27), "r",  "ronto")
    quecto = _ScaleDescriptor(Exponent(10, -30), "q",  "quecto")

    # ---------- Exact construction (#390) ----------
    #
    # The conventional prefixes declared above are a *registry* over
    # ``Exponent``, not the set of representable scales. A product of two
    # scales has an exact power whether or not a prefix happens to name it,
    # so ``of()`` returns the named member when one exists and an unnamed
    # member otherwise. Unnamed members are built the way ``enum.Flag``
    # builds composite members: ``isinstance(x, Scale)`` holds, iteration
    # over ``Scale`` still yields only the conventional prefixes (so
    # ``nearest()``, ``all()`` and the parser's shorthand map are
    # unaffected), and ``Scale.kilo`` keeps its identity.

    @classmethod
    @lru_cache(maxsize=None)
    def _unnamed(cls, base: int, power: Union[int, float]) -> "Scale":
        """An interned ``Scale`` for an exact power no prefix names.

        ``lru_cache`` is the interning table — the same ``(base, power)``
        returns the same object, so ``is`` comparison stays meaningful
        without a module-level registry.

        The descriptor's ``shorthand`` is the rendered exponent rather than
        the empty string. An empty prefix would make
        :attr:`UnitFactor.shorthand` drop the scale and render ``10^-4 m``
        as ``m`` — a silent magnitude error, which is the class of defect
        this fix exists to remove.
        """
        rendered = str(Exponent(base, power))
        unnamed = object.__new__(cls)
        unnamed._value_ = _ScaleDescriptor(Exponent(base, power), rendered, "")
        unnamed._name_ = None
        return unnamed

    @classmethod
    def of(cls, base: int, power: Union[int, float]) -> "Scale":
        """The ``Scale`` for an exact ``base ** power``, named or not.

        ``power == 0`` is the multiplicative identity in every base, so it
        resolves to :attr:`Scale.one` rather than minting ``2^0`` as a
        second unity.
        """
        if power == 0:
            return cls.one
        named = cls.all().get((base, power))
        if named is not None:
            return cls[named]
        return cls._unnamed(base, power)

    @property
    def descriptor(self) -> _ScaleDescriptor:
        return self.value

    @property
    def shorthand(self) -> str:
        return self.value.shorthand

    @property
    def alias(self) -> str:
        return self.value.alias

    @DynamicClassAttribute
    def name(self) -> str:
        """The prefix name, or the rendered exponent when none names it.

        ``Dimension`` already renders an unnamed dimension as
        ``derived(mass/time^3)``; an unnamed scale renders as ``10^-4`` on
        the same principle — the value is exact, only the name is absent.
        ``DynamicClassAttribute`` rather than ``property`` so that ``Scale``
        keeps the lookup behaviour ``Enum`` defines for this attribute.
        """
        if self._name_ is not None:
            return self._name_
        return str(self.value.exponent)

    def __repr__(self) -> str:
        if self._name_ is not None:
            return f"<Scale.{self._name_}: {self.value!r}>"
        return f"<Scale {self.value.exponent}>"

    @staticmethod
    @lru_cache(maxsize=1)
    def all() -> Dict[Tuple[int, int], str]:
        return {(s.value.base, s.value.power): s.name for s in Scale}

    @classmethod
    @lru_cache(maxsize=1)
    def _decimal_scales(cls):
        return [s for s in cls if s.value.base == 10]

    @classmethod
    @lru_cache(maxsize=1)
    def _binary_scales(cls):
        return [s for s in cls if s.value.base == 2]

    @staticmethod
    @lru_cache(maxsize=1)
    def by_value() -> Dict[float, str]:
        """
        Return a map from evaluated numeric value → Scale name.
        Cached after first access.

        The key is the evaluated value itself. ``round(value, 15)`` rounds to
        fifteen *decimal places*, not fifteen significant figures, so it is
        the identity on every prefix down to ``femto`` and collapses
        ``atto`` through ``quecto`` onto ``0.0``: five members sharing one
        key, of which the dict would keep one. Exact powers of ten are
        already exact floats, so there is no float noise for a rounding step
        to absorb.
        """
        return {s.value.exponent.evaluated: s.name for s in Scale}

    @classmethod
    def nearest(cls, value: float, include_binary: bool = False, undershoot_bias: float = 0.75) -> "Scale":
        if value == 0:
            return Scale.one
        abs_val = abs(value)
        candidates = list(cls) if include_binary else cls._decimal_scales()

        def distance(scale: "Scale") -> float:
            ratio = abs_val / scale.value.evaluated
            diff = math.log10(ratio)
            if ratio < 1:
                diff /= undershoot_bias
            return abs(diff)

        return min(candidates, key=distance)

    def __eq__(self, other: 'Scale'):
        return self.value.exponent == other.value.exponent

    def __gt__(self, other: 'Scale'):
        return self.value.exponent > other.value.exponent

    def __hash__(self):
        e = self.value.exponent
        return hash((e.base, round(e.power, 12)))

    def __mul__(self, other):
        # --- Case 1: applying Scale to simple Unit --------------------
        if isinstance(other, Unit):
            return UnitProduct({UnitFactor(unit=other, scale=self): 1})

        # --- Case 2: other cases are NOT handled here -----------------
        # UnitProduct scaling is handled solely by UnitProduct.__rmul__
        if isinstance(other, UnitProduct):
            return NotImplemented

        # --- Case 3: Scale * Scale algebra ----------------------------
        if isinstance(other, Scale):
            if self is Scale.one:
                return other
            if other is Scale.one:
                return self

            result = self.value.exponent * other.value.exponent

            # Same base: the product has an exact power, so return it
            # whether or not a prefix names it. Mixed base: no exact power
            # exists in either base, so approximation is correct here.
            if isinstance(result, Exponent):
                return Scale.of(*result.parts())

            include_binary = 2 in {self.value.base, other.value.base}
            return Scale.nearest(float(result), include_binary=include_binary)

        return NotImplemented

    def __truediv__(self, other):
        if not isinstance(other, Scale):
            return NotImplemented
        if self == other:
            return Scale.one
        result = self.value.exponent / other.value.exponent
        if isinstance(result, Exponent):
            return Scale.of(*result.parts())
        include_binary = 2 in {self.value.base, other.value.base}
        return Scale.nearest(float(result), include_binary=include_binary)

    def __pow__(self, power):
        result = self.value.exponent ** power
        if isinstance(result, Exponent):
            return Scale.of(*result.parts())
        include_binary = self.value.base == 2
        return Scale.nearest(float(result), include_binary=include_binary)


# =====================================================================
# Scale-structure lookup (#340)
# =====================================================================

def _ambient_graph():
    """The conversion graph the ContextVars point at, or ``None``.

    Resolved the same way :meth:`Number.to` resolves it — context-local
    graph first, then the active :class:`~ucon.system.UnitSystem` — and
    with the same no-deferred-imports discipline: both ContextVars are
    Layer-0/Layer-1 leaves imported at the top of this module, and the
    graph is used by duck-typed call only, so ``ucon.core`` never imports
    ``ucon.conversion``.

    Returns ``None`` rather than raising when no graph is reachable. Every
    caller here is a *guard*, and a guard that cannot see the structure
    must not invent it.
    """
    graph = _parsing_graph.get()
    if graph is not None:
        return graph
    ctx = _sys_active_var.get()
    if ctx is None:
        return None
    return ctx.system.conversion_graph


def _scale_class(unit) -> str:
    """``Graph.scale_class(unit)``, or ``"ratio"`` when no graph is reachable.

    See :meth:`ucon.conversion.Graph.scale_class` for what the four
    verdicts mean and what the query does not catch.
    """
    graph = _ambient_graph()
    if graph is None:
        return 'ratio'
    try:
        return graph.scale_class(unit)
    except AttributeError:
        # A graph-shaped object that predates this query (a test double,
        # a pickled graph from an older release) answers nothing; stay
        # permissive rather than failing an arithmetic operation.
        return 'ratio'


# =====================================================================
# BaseForm
# =====================================================================

@dataclass(frozen=True)
class BaseForm:
    """Definitional decomposition of a unit into canonical base units of its basis.

    A unit's ``base_form`` answers: "in terms of the basis's canonical base units,
    what does 1 of this unit equal?" Mathematically:

        1 U  ≡  prefactor × b₁^e₁ × b₂^e₂ × ... × bₙ^eₙ

    Examples (SI basis):
        kilogram: BaseForm(prefactor=1.0, factors=((kilogram, 1.0),))
        gram:     BaseForm(prefactor=0.001, factors=((kilogram, 1.0),))
        newton:   BaseForm(prefactor=1.0,
                           factors=((kilogram, 1.0), (meter, 1.0), (second, -2.0)))
        bar:      BaseForm(prefactor=100000.0,
                           factors=((kilogram, 1.0), (meter, -1.0), (second, -2.0)))
        foot:     BaseForm(prefactor=0.3048, factors=((meter, 1.0),))

    Invariants:
        - ``prefactor`` is positive and finite
        - ``factors`` references only canonical (SI) base units
        - for SI-basis units, dimensionally consistent with the parent
          Unit's ``dimension``; purely multiplicative CGS-mechanical
          units (dyne, erg, poise, stokes, barye, galileo, kayser,
          langley) carry their exact SI-equivalent factorization even
          though their own ``dimension`` lives in the CGS basis
        - immutable; set at Unit construction; never mutated

    ``base_form = None`` means no single (prefactor, factors)
    representation exists, for one of two reasons:

    - **chart structure** — affine units (celsius, fahrenheit) have an
      offset no pure scaling can express, and logarithmic units (dB, Np,
      pH) are levels, not scalings;
    - **cross-basis dimensional scoping** — electromagnetic CGS units
      (gauss, maxwell, statvolt, abohm, …) have dimensional exponents
      that genuinely differ from their SI counterparts', so an
      SI factorization would be dimensionally ill-typed; conversion
      routes through ``RebasedUnit`` edges instead.

    Never infer a unit's chart/scale structure from ``base_form is
    None`` alone — the two causes above are unrelated.

    The invariants above are enforced in :meth:`__post_init__`, so a
    ``BaseForm`` that exists is a ``BaseForm`` that means something. Two
    of them are deliberately *not* enforced: dimensional consistency
    with the parent Unit (the parent is not reachable from here, and the
    CGS-mechanical carve-out above would have to be spelled out as an
    exception), and "canonical base units only" (which base units are
    canonical is a property of the basis, not of this tuple).

    ``factors`` must be non-empty. A unit whose decomposition is the
    *empty* product — "1 U ≡ prefactor" — is not spelled that way here:
    dimensionless units carry ``base_form = None``, and the route ADR 013
    §5 sets out for making them normalizable is a **self-referential**
    factorization (``1 USD ≡ 1 × USD``, the kilogram pattern), which is
    non-empty. Admitting the empty tuple would also give every
    dimensionless unit the same empty :attr:`Unit.base_signature`, so
    ``1 percent`` and ``1 radian`` would read as mutually normalizable
    and combine — the v2.2.2 refusal this class underwrites.
    """
    factors: tuple  # tuple[tuple[Unit, float], ...]
    prefactor: float = 1.0

    def __post_init__(self) -> None:
        """Enforce the invariants the class docstring states.

        Raises
        ------
        TypeError
            ``prefactor`` is not a real number, or ``factors`` holds
            something other than ``(unit, exponent)`` pairs.
        ValueError
            ``prefactor`` is not positive and finite, or ``factors`` is
            empty.
        """
        # ``float()`` would parse a string, so ask for ``__float__``
        # instead: that admits int, float, Fraction, Decimal and numpy
        # scalars, and refuses ``"1.0"``.
        if not hasattr(type(self.prefactor), '__float__'):
            raise TypeError(
                f"BaseForm prefactor must be a real number, got "
                f"{self.prefactor!r}"
            )
        try:
            prefactor = float(self.prefactor)
        except (TypeError, ValueError):
            raise TypeError(
                f"BaseForm prefactor must be a real number, got "
                f"{self.prefactor!r}"
            ) from None
        if not math.isfinite(prefactor) or prefactor <= 0.0:
            raise ValueError(
                f"BaseForm prefactor must be positive and finite, got "
                f"{self.prefactor!r}; a non-positive or non-finite "
                f"prefactor denotes no decomposition. A unit with no "
                f"(prefactor, factors) representation carries "
                f"base_form=None instead."
            )
        if not self.factors:
            raise ValueError(
                "BaseForm requires at least one factor: 1 U ≡ prefactor × "
                "b₁^e₁ × … × bₙ^eₙ is vacuous with n = 0. A dimensionless "
                "unit carries base_form=None, or — per ADR 013 §5 — a "
                "self-referential factorization ((U, 1.0),)."
            )
        for entry in self.factors:
            if not isinstance(entry, tuple) or len(entry) != 2:
                raise TypeError(
                    f"BaseForm factors must be (unit, exponent) pairs, got "
                    f"{entry!r}"
                )
            factor_unit, exponent = entry
            if not isinstance(factor_unit, Unit):
                raise TypeError(
                    f"BaseForm factor {entry!r} does not name a Unit"
                )
            if not isinstance(exponent, (int, float)) or isinstance(
                exponent, bool
            ):
                raise TypeError(
                    f"BaseForm factor exponent must be a real number, got "
                    f"{exponent!r}"
                )


# =====================================================================
# Unit
# =====================================================================

@dataclass(frozen=True)
class Unit:
    """
    Represents a **unit of measure** associated with a :class:`Dimension`.

    A Unit is an atomic symbol with no scale information. Scale is handled
    separately by UnitFactor, which pairs a Unit with a Scale.

    Parameters
    ----------
    name : str
        Canonical name of the unit (e.g., "meter").
    dimension : Dimension
        The physical dimension this unit represents.
    aliases : tuple[str, ...]
        Optional shorthand symbols (e.g., ("m", "M")).
    scalable : bool
        Whether SI scale prefixes (k, M, G, …) may be applied to this unit
        at parse time. Defaults to ``True``. Set to ``False`` for units that
        do not compose with prefixes (e.g. affine temperature scales like
        ``celsius``, or domain conventions like ``radian`` where prefixed
        forms are not idiomatic). When ``False``, parsing ``"Pflop"`` for a
        non-scalable ``"flop"`` raises :class:`NonScalableError` rather than
        a generic :class:`UnknownUnitError`, giving callers a precise signal
        that the base is registered but does not accept prefix decomposition.

        Like :attr:`base_form`, ``scalable`` is metadata about parsing
        behavior, not an identity attribute — two Units that differ only in
        ``scalable`` compare equal and hash identically. This keeps the
        registry consistent if the flag is flipped on an existing unit.
    default_kind : str | None
        Name of the :class:`~ucon.kinds.Kind` this unit declares itself to
        measure when nothing says otherwise (e.g. ``"usd"`` for ``USD``).
        Defaults to ``None``, which is the state of every unit in the
        built-in catalog: ucon asserts no unit→kind association unless a
        package declares one.

        When a :class:`Number` is constructed with no explicit ``kind`` and
        its unit declares a ``default_kind``, the name is resolved against
        the active :class:`~ucon.kinds.KindLattice` and attached. An
        explicit ``kind=`` always wins. Resolution is best-effort: with no
        active context, or with a lattice that does not know the name, the
        Number stays unkinded rather than raising — a declared default is a
        default, not a constraint.

        A :class:`UnitProduct` standing for this one unit at exponent 1
        carries the declaration too (see :attr:`UnitProduct.default_kind`),
        so ``Number(5, unit)`` and ``unit(5)`` agree.

        Stored as a *name* rather than a resolved ``Kind`` so that a Unit
        remains independent of whichever lattice happens to be active.
        Like :attr:`scalable`, it is metadata rather than an identity
        attribute — two Units that differ only in ``default_kind`` compare
        equal and hash identically.
    """
    name: str = ""
    dimension: Dimension = field(default=NONE)
    aliases: tuple[str, ...] = ()
    base_form: 'BaseForm | None' = field(default=None, repr=False, compare=False, hash=False)
    scalable: bool = field(default=True, compare=False, hash=False)
    default_kind: 'str | None' = field(default=None, compare=False, hash=False)

    def __post_init__(self):
        object.__setattr__(
            self, '_hash_cache',
            hash((self.name, self._norm(self.aliases), self.dimension)),
        )

    # ----------------- base_form mutation contract -----------------

    def _set_base_form(self, bf: 'BaseForm') -> None:
        """Install ``base_form`` on a Unit whose constructor could not supply it.

        This is the **single sanctioned mutation** of ``base_form`` after
        construction. Two legitimate callers exist:

        1. ``ucon.units`` SI bootstrap, where a coherent base unit's
           ``base_form`` is self-referential (1 kg ≡ 1 × kg) and cannot be
           expressed as a constructor literal because the Unit being
           constructed is itself the factor.
        2. ``ucon.serialization`` TOML loader, where forward references to
           other units in ``factors`` require a two-pass resolve.

        ``base_form`` is declared on a frozen dataclass with
        ``compare=False, hash=False`` so this late set does not violate the
        dataclass's equality or hashing guarantees. The idempotency guard
        below ensures no unit ever has its ``base_form`` overwritten after
        its first assignment.

        Beyond idempotency, the set is refused on any unit whose declared
        structure says no ``(prefactor, factors)`` representation exists
        — a logarithmic coordinate (level or gain) or an interval one.
        Without that check the v2.2.2 normalizability refusal is sound
        only by coincidence: one call installing a plausible-looking
        ``BaseForm`` on ``decibel_watt`` makes ``10 dBW + 1 W`` answer
        ``<11.0 dBW>``, with ``make base-forms-check`` still green. The
        question is put to the ambient graph's
        :meth:`~ucon.conversion.Graph.scale_class`, which reads the same
        two blocking edge shapes the base-form oracle refuses to
        propagate across (#356).

        The guard is silent in two situations, both by construction:

        * **No graph is reachable, or the unit has no declared edges.**
          Both sanctioned callers above run before their graph's edges
          exist (``base_form`` is resolved in load pass 6b; edges are
          materialized in pass 9), so neither is affected — which is the
          point. A foreign unit being anchored against a bridged system
          (``metre._set_base_form(meter.base_form)``) is likewise
          admitted, there or not.
        * **Unanchored ratio scales** — pseudo-dimensional units such as
          ``radian`` and ``percent`` have no base form to be reached
          from, so the query cannot distinguish them from the case above
          and reads them as ratio scales. Dimensional consistency between
          ``bf`` and ``self.dimension`` is a separate invariant and is
          not checked here either.

        Raises
        ------
        ValueError
            If the Unit already has a non-None ``base_form``, or its
            declared edges give it no ``(prefactor, factors)``
            representation.
        TypeError
            If ``bf`` is not a BaseForm instance.
        """
        if not isinstance(bf, BaseForm):
            raise TypeError(
                f"_set_base_form expects a BaseForm, got {type(bf).__name__}"
            )
        if self.base_form is not None:
            raise ValueError(
                f"base_form already set on {self!r}; refusing to overwrite"
            )
        scale_class = _scale_class(self)
        if scale_class != 'ratio':
            raise ValueError(
                f"{self.name!r} is a {scale_class} coordinate, so it has no "
                f"(prefactor, factors) representation: every path from it to "
                f"base units crosses an edge that carries none (a log/exp "
                f"edge, or an affine edge bearing an offset). Refusing to set "
                f"base_form; a unit like this keeps base_form=None, which is "
                f"what makes the normalizability refusal sound."
            )
        object.__setattr__(self, 'base_form', bf)

    # ----------------- symbolic helpers -----------------

    @staticmethod
    def _norm(aliases: tuple[str, ...]) -> tuple[str, ...]:
        """Normalize alias bag: drop empty/whitespace-only aliases."""
        return tuple(a for a in aliases if a.strip())

    @property
    def shorthand(self) -> str:
        """
        Symbol used in expressions (e.g., 'm', 's').
        For the unity, returns ''.

        A dimension-one unit that *names* a quantity -- a currency, and after
        the 3.0.0 retirement every count and ratio unit -- has a symbol and
        renders it. Blanking every ``Dimension(none)`` unit made ``USD``
        invisible on a bare ``Number`` while a one-factor ``UnitProduct`` of
        the same unit rendered it, which is the same "dimensionless means
        unity" assumption #318 unwinds in the reduction path.

        Note: Scale prefixes are handled by UnitFactor.shorthand, not here.
        """
        if self.dimension == NONE and self.name in _UNITY_NAMES:
            return ""
        base = (self.aliases[0] if self.aliases else self.name) or ""
        return base.strip()

    @property
    def basis(self) -> Basis:
        """The dimensional basis this unit belongs to."""
        return self.dimension.vector.basis

    @property
    def base_signature(self) -> tuple:
        """Hashable, sorted projection of this unit's ``base_form`` to base-unit names.

        Returns a tuple of ``(base_unit_name, exponent)`` pairs, sorted by
        name. The prefactor from :attr:`base_form` is intentionally dropped —
        ``base_signature`` identifies the *shape* of the decomposition (which
        base units participate and with what exponents), not its scale.

        Units without a ``base_form`` (e.g., affine temperature, logarithmic,
        or graph-only units) report themselves as a self-leaf, so
        ``base_signature`` is always defined and the identity
        ``n.to_base().unit.base_signature == n.unit.base_signature`` holds
        for every ``Number n``.

        Intended uses
        -------------
        * Formula pre-validation: group inputs by ``base_signature`` to
          check they are all the same kind of thing before a calculation.
        * Dispatch keys: a hashable, basis-locked fingerprint suitable for
          ``dict`` / ``set`` lookups (e.g., memoizing formulas by input kind).
        * Round-trip equivalence checks in serialization / drift detection.

        ``base_signature`` is basis-locked (compares CGS and SI forms on
        their own base-unit vocabularies) and does **not** disambiguate
        kinds of quantity that share dimensions (e.g., energy vs torque).

        Examples
        --------
        >>> from ucon import units
        >>> units.meter.base_signature
        (('meter', 1.0),)
        >>> units.joule.base_signature
        (('kilogram', 1.0), ('meter', 2.0), ('second', -2.0))
        """
        if self.base_form is None:
            return ((self.name, 1.0),)
        return tuple(sorted(
            (u.name, exp) for u, exp in self.base_form.factors
        ))

    def is_compatible(
        self,
        other: 'Unit',
        basis_graph: 'BasisGraph | None' = None,
    ) -> bool:
        """Check if this unit is compatible with another for conversion.

        Two units are compatible if:
        1. They have the same dimension, OR
        2. Their bases are connected via the BasisGraph (cross-basis conversion)

        Parameters
        ----------
        other : Unit
            The other unit to check compatibility with.
        basis_graph : BasisGraph, optional
            The basis graph to use for cross-basis compatibility checks.
            If None, only same-dimension compatibility is checked.

        Returns
        -------
        bool
            True if the units can be converted between each other.

        Examples
        --------
        >>> from ucon import units, BasisGraph
        >>> units.meter.is_compatible(units.foot)
        True
        >>> units.meter.is_compatible(units.second)
        False
        """
        # Same dimension is always compatible
        if self.dimension == other.dimension:
            return True

        # Without a BasisGraph, different dimensions are incompatible
        if basis_graph is None:
            return False

        # Check if bases are connected via BasisGraph
        src_basis = self.basis
        dst_basis = other.basis

        if src_basis == dst_basis:
            # Same basis but different dimensions - incompatible
            return False

        # Cross-basis: check if bases are connected
        return basis_graph.are_connected(src_basis, dst_basis)

    # ----------------- algebra -----------------

    def __mul__(self, other):
        """
        Unit * Unit -> UnitProduct
        Unit * UnitProduct -> UnitProduct
        """
        if isinstance(other, UnitProduct):
            # let UnitProduct handle merging
            return other.__rmul__(self)

        if isinstance(other, Unit):
            if self == other:
                return UnitProduct({self: 2})
            return UnitProduct({self: 1, other: 1})

        return NotImplemented

    def __truediv__(self, other):
        """
        Unit / Unit or Unit / UnitProduct => UnitProduct
        """
        if isinstance(other, UnitProduct):
            combined = {self: 1.0}
            for u, exp in other.factors.items():
                combined[u] = combined.get(u, 0.0) - exp
            return UnitProduct(combined)

        if not isinstance(other, Unit):
            return NotImplemented

        # same physical unit → cancel to dimensionless
        if (
            self.dimension == other.dimension
            and self.name == other.name
            and self._norm(self.aliases) == self._norm(other.aliases)
        ):
            return Unit()  # dimensionless (matches units.none)

        # dividing by dimensionless → no change
        if other.dimension == NONE:
            return self

        # general case: form composite (self^1 * other^-1)
        return UnitProduct({self: 1, other: -1})

    def __pow__(self, power):
        """
        Unit ** n => UnitProduct with that exponent.
        """
        return UnitProduct({self: power})

    # ----------------- equality & hashing -----------------

    def __eq__(self, other):
        if self is other:
            return True
        if isinstance(other, UnitProduct):
            return other.__eq__(self)
        if not isinstance(other, Unit):
            return NotImplemented
        return (
            # ``name`` first: it is the most discriminating field and the
            # cheapest to compare.
            self.name == other.name
            and self.dimension == other.dimension
            # ``_norm`` drops blank aliases and allocates a tuple per call,
            # 0.820 us each. Equal raw bags normalize to equal bags, so the
            # raw comparison is a sound short-circuit; normalization runs
            # only when the raw bags differ.
            and (
                self.aliases == other.aliases
                or self._norm(self.aliases) == self._norm(other.aliases)
            )
        )

    def __hash__(self):
        return self._hash_cache

    # ----------------- representation -----------------

    def __repr__(self):
        """
        <Unit m>, <Unit kg>, <Unit>, <Unit | velocity>, etc.
        """
        if self.shorthand:
            return f"<Unit {self.shorthand}>"
        if self.dimension == NONE:
            return "<Unit>"
        return f"<Unit | {self.dimension.name}>"

    # ----------------- callable (creates Number) -----------------

    def __call__(self, quantity, uncertainty=None):
        """Create a Number or NumberArray with this unit.

        Parameters
        ----------
        quantity : int, float, list, tuple, or numpy.ndarray
            The numeric value(s). If array-like, returns NumberArray.
        uncertainty : float, array-like, or None
            The measurement uncertainty.

        Returns
        -------
        Number or NumberArray
            Number for scalar inputs, NumberArray for array inputs.

        Example
        -------
        >>> meter(5)
        <5 m>
        >>> meter(1.234, uncertainty=0.005)
        <1.234 ± 0.005 m>
        >>> meter([1, 2, 3])  # requires numpy
        <NumberArray [1. 2. 3.] m>
        """
        # Check for array-like inputs
        _np = _get_numpy()
        if _np is not None and (
            isinstance(quantity, _np.ndarray)
            or (isinstance(quantity, (list, tuple)) and len(quantity) > 0)
        ):
            return NumberArray(quantities=quantity, unit=self, uncertainty=uncertainty)

        return Number(quantity=quantity, unit=UnitProduct.from_unit(self), uncertainty=uncertainty)


# =====================================================================
# RebasedUnit
# =====================================================================

@dataclass(frozen=True)
class RebasedUnit:
    """
    A unit whose dimension was transformed by a BasisTransform.

    Lives in the destination partition but preserves provenance to the
    original unit and the transform that created it.

    Parameters
    ----------
    original : Unit
        The original unit before transformation.
    rebased_dimension : Dimension
        The dimension in the destination system.
    basis_transform : ucon.basis.BasisTransform or ucon.basis.transforms.ConstantBoundBasisTransform
        The transform that rebased this unit (from ucon.basis module).

    Examples
    --------
    >>> rebased = RebasedUnit(
    ...     original=statcoulomb,
    ...     rebased_dimension=Dimension.charge,
    ...     basis_transform=esu_to_si,
    ... )
    >>> rebased.dimension
    <Dimension.charge>
    >>> rebased.name
    'statcoulomb'
    """
    original: 'Unit'
    rebased_dimension: Dimension
    basis_transform: 'ucon.basis.BasisTransform | ucon.basis.transforms.ConstantBoundBasisTransform'

    @property
    def dimension(self) -> Dimension:
        """Return the rebased dimension (in the destination system)."""
        return self.rebased_dimension

    @property
    def name(self) -> str:
        """Return the name of the original unit."""
        return self.original.name


# =====================================================================
# UnitFactor
# =====================================================================

@dataclass(frozen=True)
class UnitFactor:
    """
    A structural pair (unit, scale) used as the *key* inside UnitProduct.

    - `unit` is a plain Unit (no extra meaning beyond dimension + aliases + name).
    - `scale` is the *expression-level* Scale attached by the user (e.g. milli in mL).

    Two UnitFactors are equal iff both `unit` and `scale` are equal, so components
    with the same base unit and same scale truly merge.

    NOTE: We also implement equality / hashing in a way that allows lookups
    by the underlying Unit to keep working:

        m in product.factors
        product.factors[m]

    still work even though the actual keys are UnitFactor instances.
    """

    unit: "Unit"
    scale: "Scale"

    def __post_init__(self):
        object.__setattr__(self, '_hash_cache', hash(self.unit))

    # ------------- Projections (Unit-like surface) -------------------------

    @property
    def dimension(self):
        return self.unit.dimension

    @property
    def aliases(self):
        return getattr(self.unit, "aliases", ())

    @property
    def name(self):
        return getattr(self.unit, "name", "")

    @property
    def shorthand(self) -> str:
        """
        Render something like 'mg' for UnitFactor(gram, milli),
        or 'L' for UnitFactor(liter, one).
        """
        base = ""
        if self.aliases:
            base = self.aliases[0]
        elif self.name:
            base = self.name

        prefix = "" if self.scale is Scale.one else self.scale.shorthand
        if prefix and not base:
            # The unity renders as nothing, so the prefix would stand alone,
            # and a standalone prefix is not a unit symbol: ``c`` parses as
            # coulomb, ``T`` as tesla. The explicit power cannot collide
            # with a unit, and is already how an unnamed scale renders
            # (#407).
            return str(self.scale.value.exponent)
        return f"{prefix}{base}".strip()

    # ------------- Identity & hashing -------------------------------------

    def __repr__(self) -> str:
        return f"UnitFactor(unit={self.unit!r}, scale={self.scale!r})"

    def __hash__(self) -> int:
        # Important: share hash space with the underlying Unit so that
        # lookups by Unit (e.g., factors[unit]) work against UnitFactor keys.
        return self._hash_cache

    def __eq__(self, other):
        if self is other:
            return True
        # UnitFactor vs UnitFactor → structural equality
        if isinstance(other, UnitFactor):
            return (self.unit == other.unit) and (self.scale == other.scale)

        # UnitFactor vs Unit → equal iff underlying unit matches AND
        # this UnitFactor has Scale.one (since Unit has no scale).
        # This lets `unit in factors` work when `factors` is keyed by UnitFactor.
        if isinstance(other, Unit):
            # ``scale is Scale.one`` first: a plain ``Unit`` carries no scale,
            # so any scaled factor is unequal regardless of its unit. The
            # identity check costs 0.053 us against 2.349 us for the
            # structural comparison it short-circuits, and every scaled
            # factor (km, mg, ...) previously paid the latter only to
            # discard it.
            return self.scale is Scale.one and self.unit == other

        return NotImplemented


# =====================================================================
# UnitProduct
# =====================================================================

class UnitProduct:
    """
    Represents a product or quotient of Units.

    Key properties:
    - factors is a dict[UnitFactor, float] mapping (unit, scale) pairs to exponents.
    - Nested UnitProduct instances are flattened.
    - Identical UnitFactors (same underlying unit and same scale) merge exponents.
    - Units with net exponent ~0 are dropped.
    - Dimensionless units (NONE) are dropped.
    - Scaled variants of the same base unit (e.g. L and mL) are grouped by
      (name, dimension, aliases) and their exponents combined; if the net exponent
      is ~0, the whole group is cancelled.
    """

    _SUPERSCRIPTS = str.maketrans("0123456789-.", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻·")

    #: The declared default kind of a single-unit product, else ``None``.
    #:
    #: A product standing for exactly one unit at exponent 1 — what
    #: ``meter(5)`` and every ``Number.to()`` result look like — measures
    #: whatever that unit declares it measures, at any scale (``km`` is
    #: still a length). Genuine compounds declare nothing: a kind for
    #: ``m/s`` follows from a :class:`~ucon.formulas.KindFormula`, not
    #: from either factor's declaration. The class-level ``None`` is the
    #: answer for every such product; ``__init__`` shadows it with an
    #: instance attribute only when a lone declaring factor survives
    #: canonicalization. See :attr:`Unit.default_kind`.
    default_kind: 'str | None' = None

    #: The ``Scale`` of an absorbed unity, for rendering only (#407).
    #:
    #: A scaled unity folds into :attr:`canonical_scale`, which is a
    #: ``float``: the magnitude survives and the symbol does not, so three
    #: quantities orders of magnitude apart all rendered ``<50.0>``. This
    #: field is the same absorption composed in ``Scale`` rather than in
    #: ``float``, recorded at construction from what the constructor
    #: already holds. It is **not** reconstructed from
    #: ``canonical_scale``: that float is exact but its symbol is not
    #: recoverable from it, and a cancellation residual of the same value
    #: would be indistinguishable from an absorbed prefix.
    #:
    #: Read by :attr:`shorthand` and by nothing else. Letting the scaled
    #: unity *survive as a factor* instead was tried and reverted: every
    #: dimensional consumer of ``factors`` then has to fold a scale it
    #: previously never saw, and two of them silently did not.
    #:
    #: ``None`` wherever the symbol would not account for the whole of
    #: ``canonical_scale`` -- a cancellation residual, an inherited one or
    #: a caller seed beside it, or a cross-base composition ``Scale``
    #: cannot represent exactly. Those render as they did before.
    _absorbed_scale: 'Scale | None' = None

    def __init__(self, factors: dict[Unit, float], canonical_scale: float = 1.0):
        """
        Build a canonical UnitProduct with UnitFactor keys, preserving
        user-provided scales.

        Parameters
        ----------
        factors
            Mapping of Unit / UnitFactor / nested UnitProduct keys to
            exponents. Canonicalized in place: the unity at
            :attr:`Scale.one` is absorbed into ``canonical_scale``,
            zero-exponent factors are dropped, same-scale variants collapse
            per the Step 4 rules below. Cross-scale variants (e.g. ``mg``
            and ``kg``) are distinct UnitFactors and both survive.
        canonical_scale
            Seed value composed into the final canonical_scale. Defaults
            to ``1.0`` so existing single-argument call sites are
            unaffected. Passing the canonical_scale of an already-built
            product (``UnitProduct(u.factors, u.canonical_scale)``)
            yields a structurally equal product (idempotence).

        Canonical form (per-UnitFactor grain)
        --------------------------------------
        On return, ``factors`` contains at most one entry per distinct
        ``UnitFactor`` — i.e. per ``(unit_name, dimension, aliases,
        scale)`` tuple. No unity factor at :attr:`Scale.one` survives
        (absorbed into ``canonical_scale``), no zero-exponent factor
        survives. The ``canonical_scale`` field is ``1.0`` whenever
        ``factors`` is non-empty; a non-1.0 value is permitted only on
        fully-cancelled dimensionless products.

        A unity carrying any *other* scale survives as a factor, because
        that scale is the whole of what it denotes and absorption would
        leave only a float with nothing to render it (#407).

        Cross-scale variants of the same base unit (e.g. ``mg`` and
        ``kg``) are distinct UnitFactors and both survive. This
        preserves downstream composition (``mg/kg * kg == mg``) and
        display fidelity (shorthand renders ``"mg/kg"``). The numeric
        ratio is recoverable via ``fold_scale()``.

        Key principles:
        - Never canonicalize scale (no implicit preference for Scale.one).
        - Same-scale duplicates collapse; cross-scale variants survive.
        - Scale is part of the identity of a UnitFactor, not metadata,
          which is why absorbing a scaled unity lost information the
          product had no other place to keep.
        """

        self.name = ""
        self.aliases = ()

        # --- Fast path: single factor, no nesting ---
        if len(factors) == 1:
            key, exp = next(iter(factors.items()))
            if not isinstance(key, UnitProduct):
                if isinstance(key, Unit) and not isinstance(key, UnitFactor):
                    key = UnitFactor(key, Scale.one)
                if isinstance(key, UnitFactor) \
                        and not _absorbs_into_scale(key) \
                        and abs(exp) > 1e-12:
                    self.factors = {key: exp}
                    # canonical_scale must be 1.0 when factors is non-empty
                    # (canonical-form invariant); seed values are not absorbed
                    # into surviving factors.
                    self.canonical_scale = canonical_scale
                    self.dimension = key.dimension ** exp
                    if exp == 1 and key.unit.default_kind is not None:
                        self.default_kind = key.unit.default_kind
                    return

        # --- Fast path: two factors, no nesting, no cancellation ---
        if len(factors) == 2:
            items = list(factors.items())
            k0, e0 = items[0]
            k1, e1 = items[1]
            if not isinstance(k0, UnitProduct) and not isinstance(k1, UnitProduct):
                if isinstance(k0, Unit) and not isinstance(k0, UnitFactor):
                    k0 = UnitFactor(k0, Scale.one)
                if isinstance(k1, Unit) and not isinstance(k1, UnitFactor):
                    k1 = UnitFactor(k1, Scale.one)
                if (isinstance(k0, UnitFactor) and isinstance(k1, UnitFactor)
                        and not _absorbs_into_scale(k0)
                        and not _absorbs_into_scale(k1)
                        and abs(e0) > 1e-12 and abs(e1) > 1e-12
                        and k0 != k1):
                    self.factors = {k0: e0, k1: e1}
                    self.canonical_scale = canonical_scale
                    self.dimension = (k0.dimension ** e0) * (k1.dimension ** e1)
                    return

        merged: dict[UnitFactor, float] = {}

        # -----------------------------------------------------
        # Helper: normalize Units or UnitFactors to UnitFactor
        # -----------------------------------------------------
        def to_factored(unit_or_fu):
            if isinstance(unit_or_fu, UnitFactor):
                return unit_or_fu
            # Plain Unit has no scale - wrap with Scale.one
            return UnitFactor(unit_or_fu, Scale.one)

        # -----------------------------------------------------
        # Helper: merge UnitFactors by full (unit, scale) identity
        # -----------------------------------------------------
        def merge_fu(fu: UnitFactor, exponent: float):
            for existing in merged:
                if existing == fu:     # UnitFactor.__eq__ handles scale & unit compare
                    merged[existing] += exponent
                    return
            merged[fu] = merged.get(fu, 0.0) + exponent

        # Track residual scale from nested UnitProducts that get flattened.
        # This captures scale from previously-cancelled units.
        inherited_residual: float = 1.0

        # -----------------------------------------------------
        # Step 1 — Flatten sources into UnitFactors
        # -----------------------------------------------------
        for key, exp in factors.items():
            if isinstance(key, UnitProduct):
                # Flatten nested UnitProducts
                for inner_fu, inner_exp in key.factors.items():
                    merge_fu(inner_fu, inner_exp * exp)
                # Capture residual scale from the nested product
                # (e.g., from mg/kg cancellation). The nested product
                # has already passed through __init__ so canonical_scale
                # is always present; direct attribute access suffices.
                inner_residual = key.canonical_scale
                if inner_residual != 1.0:
                    inherited_residual *= inner_residual ** exp
            else:
                merge_fu(to_factored(key), exp)

        # -----------------------------------------------------
        # Step 2 — Drop exponent-zero factors; absorb dimensionless ones
        # -----------------------------------------------------
        # Dimensionless factors carry no dimensional content but may carry
        # a non-unit scale (e.g., a scaled ``Scale.one`` placeholder). The
        # canonical contract treats them as composing into
        # ``canonical_scale`` rather than being silently discarded.
        #
        # ``absorbed_symbol`` is the same composition done in ``Scale``
        # rather than in ``float``, so the renderer keeps a symbol for what
        # the value side folds away (#407). It is not a second source of
        # magnitude: ``canonical_scale`` remains the only one.
        absorbed_dimensionless_scale: float = 1.0
        absorbed_symbol: 'Scale | None' = Scale.one
        simplified: dict[UnitFactor, float] = {}
        for fu, exp in merged.items():
            if abs(exp) < 1e-12:
                continue
            if _absorbs_into_scale(fu):
                # Only the *unity* folds into ``canonical_scale``. A
                # dimension-one unit that names a quantity -- a currency, and
                # after the 3.0.0 retirement every count and ratio unit -- is a
                # distinguishable symbol, so it survives as a factor (#318).
                absorbed_dimensionless_scale *= fu.scale.value.evaluated ** exp
                if absorbed_symbol is not None:
                    try:
                        absorbed_symbol = absorbed_symbol * (fu.scale ** exp)
                    except Exception:  # noqa: BLE001 -- unrenderable, not unrepresentable
                        absorbed_symbol = None
                continue
            simplified[fu] = exp

        # -----------------------------------------------------
        # Step 3 — Group by full unit identity (including scale)
        # -----------------------------------------------------
        # NOTE: We include scale in the group key so that differently-scaled
        # variants of the same base unit (e.g., mg and kg) remain separate.
        # This preserves user intent in expressions like mg/kg, allowing
        # the mg to survive when later multiplied by kg (e.g., mg/kg * kg = mg).
        groups: dict[tuple, dict[UnitFactor, float]] = {}

        for fu, exp in simplified.items():
            alias_key = tuple(sorted(a for a in fu.aliases if a))
            group_key = (fu.name, fu.dimension, alias_key, fu.scale)
            groups.setdefault(group_key, {})
            groups[group_key][fu] = groups[group_key].get(fu, 0.0) + exp

        # -----------------------------------------------------
        # Step 4 — Resolve groups while preserving user scale
        # -----------------------------------------------------
        final: dict[UnitFactor, float] = {}

        # Track residual scale NUMERICALLY from cancelled units.
        # This accumulates scale factors when units cancel dimensionally
        # but have different scales (e.g., gram / decagram = factor of 0.1).
        # We use a numeric value rather than Scale to preserve precision
        # for arbitrary combinations (especially binary scales like kibi).
        residual_scale_factor: float = 1.0

        for group_key, bucket in groups.items():
            total_exp = sum(bucket.values())

            # 4A — Full cancellation (dimensionally)
            # BUT: we must preserve the NET SCALE from the cancelled units!
            if abs(total_exp) < 1e-12:
                # Compute the scale contribution from this cancelled group
                # Each factor contributes: factor.scale.value.evaluated ** exponent
                for fu, exp in bucket.items():
                    residual_scale_factor *= fu.scale.value.evaluated ** exp
                continue

            # 4B — Only one scale variant → preserve exactly
            if len(bucket) == 1:
                fu, exp = next(iter(bucket.items()))
                final[fu] = exp
                continue

            # 4C — Multiple scale variants, exponent != 0:
            #      preserve FIRST encountered UnitFactor.
            #      This ensures user scale is preserved.
            #      BUT: also accumulate scale from the OTHER variants
            first_fu = next(iter(bucket.keys()))
            final[first_fu] = total_exp

            # The first_fu will be kept with total_exp, so its scale^total_exp
            # will be folded normally. We need to account for the OTHER factors'
            # scale contributions that are being "absorbed" into this representative.
            for fu, exp in bucket.items():
                if fu is not first_fu:
                    # This factor is being absorbed; its scale contribution
                    # relative to first_fu needs to be captured
                    residual_scale_factor *= fu.scale.value.evaluated ** exp

        self.factors = final

        # Compose the canonical_scale from four sources:
        #   - ``residual_scale_factor`` — scale carried out of Step-4
        #     cancellations within this construction
        #   - ``inherited_residual``    — scale carried in from already-
        #     canonical nested UnitProducts flattened in Step 1
        #   - ``absorbed_dimensionless_scale`` — scale of dim=NONE
        #     factors absorbed in Step 2 (rather than silently dropped)
        #   - ``canonical_scale``       — caller-supplied seed; defaults
        #     to ``1.0`` so single-arg call sites are unaffected, and
        #     enables idempotence (``UnitProduct(u.factors,
        #     u.canonical_scale) == u``).
        self.canonical_scale = (
            residual_scale_factor
            * inherited_residual
            * absorbed_dimensionless_scale
            * canonical_scale
        )

        # Keep the absorbed scale's *symbol* only where it accounts for the
        # whole residual, so what the shorthand shows times what the factors
        # show is always the magnitude. Compared on the float side because
        # ``Exponent.evaluated`` is an exact ``int`` for large powers and
        # ``10**24 != 1e24``, which silently dropped the symbol from
        # ``yotta`` upward. A cancellation residual, an
        # inherited one or a caller seed beside it leaves the symbol off,
        # which is what every such product rendered before #407 anyway.
        if (absorbed_symbol is not None
                and absorbed_symbol is not Scale.one
                and float(absorbed_symbol.value.evaluated) == self.canonical_scale):
            self._absorbed_scale = absorbed_symbol

        # -----------------------------------------------------
        # Step 5 — Derive dimension via exponent algebra
        # -----------------------------------------------------
        self.dimension = reduce(
            lambda acc, item: acc * (item[0].dimension ** item[1]),
            self.factors.items(),
            NONE,
        )

        # A lone surviving factor at exponent 1 carries its declaration
        # through; anything else leaves the class-level ``None`` standing.
        if len(final) == 1:
            fu, exp = next(iter(final.items()))
            if exp == 1 and fu.unit.default_kind is not None:
                self.default_kind = fu.unit.default_kind

    # ------------- Rendering -------------------------------------------------

    @classmethod
    def _append(cls, unit: Unit, power: float, num: list[str], den: list[str]) -> None:
        """
        Append a unit^power into numerator or denominator list. Works with
        both Unit and UnitFactor, since UnitFactor exposes dimension,
        shorthand, name, and aliases.
        """
        part = getattr(unit, "shorthand", "") or getattr(unit, "name", "") or ""
        if not part:
            # An anonymous unity has nothing to render; a *named* dimension-one
            # unit does, and must show -- otherwise ``USD/h`` prints as
            # ``1/h`` and the money-ness is invisible (#318).
            return

        def fmt_exp(p: float) -> str:
            """Format exponent, using int when possible to avoid '2.0' → '²·⁰'."""
            return str(int(p) if p == int(p) else p).translate(cls._SUPERSCRIPTS)

        if power > 0:
            if power == 1:
                num.append(part)
            else:
                num.append(part + fmt_exp(power))
        elif power < 0:
            if power == -1:
                den.append(part)
            else:
                den.append(part + fmt_exp(-power))

    @staticmethod
    def _compose_exactly(scale: "Scale", factor: "UnitFactor") -> "Scale | None":
        """``scale`` folded onto ``factor``'s own prefix, or ``None``.

        ``None`` where ``Scale`` arithmetic cannot represent the composition
        exactly. A cross-base pairing is the case that matters: ``__mul__``
        returns the nearest single prefix rather than the product, so
        ``kibi * centi`` is ``deca`` and not 10.24. Attaching that prefix to
        a unit symbol would put a wrong magnitude on the symbol, which is the
        class of defect this rendering exists to remove, so it renders as an
        explicit power instead.
        """
        try:
            composed = scale * factor.scale
        except Exception:  # noqa: BLE001 -- unrenderable, not unrepresentable
            return None
        want = float(scale.value.evaluated) * float(factor.scale.value.evaluated)
        if float(composed.value.evaluated) != want:
            return None
        return composed

    @property
    def shorthand(self) -> str:
        """
        Human-readable composite unit string, e.g. 'kg·m/s²'.

        Memoized on the instance. ``factors`` and ``canonical_scale`` are
        written only by ``__init__``, so the rendered string is a pure
        function of state that is already fixed by the time any caller can
        reach it.

        The fill is lazy rather than eager -- unlike the ``_hash_cache`` of
        ``UnitFactor``, ``Dimension`` and ``Vector``, which are frozen types
        whose constructors precompute. ``UnitProduct.__init__`` canonicalizes,
        and most products never have their name rendered, so paying at
        construction would move cost onto the common path to spare the rare
        one.
        """
        cached = self.__dict__.get('_shorthand_cache')
        if cached is not None:
            return cached

        absorbed = self._absorbed_scale

        if not self.factors:
            result = str(absorbed.value.exponent) if absorbed is not None else "1"
        else:
            host: 'UnitFactor | None' = None
            composed: 'Scale | None' = None
            if absorbed is not None:
                for fu, power in self.factors.items():
                    if power != 1.0:
                        continue
                    composed = self._compose_exactly(absorbed, fu)
                    if composed is not None:
                        host = fu
                        break

            num: list[str] = []
            den: list[str] = []

            for u, power in self.factors.items():
                if u is host:
                    self._append(UnitFactor(u.unit, composed), power, num, den)
                else:
                    self._append(u, power, num, den)

            if absorbed is not None and host is None:
                num.insert(0, str(absorbed.value.exponent))
            numerator = "·".join(num) or "1"
            denominator = "·".join(den)
            if not denominator:
                result = numerator
            elif len(den) > 1:
                result = f"{numerator}/({denominator})"
            else:
                result = f"{numerator}/{denominator}"

        self.__dict__['_shorthand_cache'] = result
        return result

    def fold_scale(self) -> float:
        """
        Compute the overall numeric scale factor of this UnitProduct by folding
        together the scales of each UnitFactor raised to its exponent,
        plus any residual scale factor from cancelled units.

        Returns
        -------
        float
            The combined numeric scale factor.
        """
        # Cache the result since UnitProduct is effectively immutable
        cached = getattr(self, '_fold_scale_cache', None)
        if cached is not None:
            return cached

        result = getattr(self, 'canonical_scale', 1.0)
        for factor, power in self.factors.items():
            result *= factor.scale.value.evaluated ** power

        self._fold_scale_cache = result
        return result

    def to_base_form(self) -> tuple:
        """Expand all factors to SI base units algebraically.

        Returns
        -------
        (base_factors, prefactor)
            base_factors: dict mapping base Unit → net exponent
            prefactor: cumulative scalar (product of all scale, decomposition prefactors)
        """
        cached = getattr(self, '_to_base_form_cache', None)
        if cached is not None:
            return cached

        base_factors: dict = {}
        prefactor = getattr(self, 'canonical_scale', 1.0)

        for uf, exp in self.factors.items():
            prefactor *= uf.scale.value.evaluated ** exp

            bf = uf.unit.base_form
            if bf is None:
                # No base_form — treat unit as its own base
                base_factors[uf.unit] = base_factors.get(uf.unit, 0.0) + exp
            else:
                prefactor *= bf.prefactor ** exp
                for base_unit, base_exp in bf.factors:
                    base_factors[base_unit] = base_factors.get(base_unit, 0.0) + base_exp * exp

        # Drop zero-exponent entries
        result = ({u: e for u, e in base_factors.items() if abs(e) > 1e-12}, prefactor)
        self._to_base_form_cache = result
        return result

    @property
    def base_signature(self) -> tuple:
        """Hashable, sorted projection of this product's base-unit decomposition.

        Returns a tuple of ``(base_unit_name, exponent)`` pairs, sorted by
        name. Composes each factor's ``Unit.base_signature`` contribution
        with the product's exponents, collapsing duplicates and dropping
        zero-exponent terms. The prefactor accumulated during base-form
        expansion is intentionally dropped.

        Leverages the same walk as :meth:`to_base_form` but discards the
        cumulative scalar, returning only the basis-identity fingerprint.

        Examples
        --------
        >>> from ucon.units import meter, second
        >>> (meter / second).base_signature
        (('meter', 1.0), ('second', -1.0))
        >>> (meter * meter / (second * second)).base_signature
        (('meter', 2.0), ('second', -2.0))
        """
        accumulated: dict = {}
        for uf, exp in self.factors.items():
            bf = uf.unit.base_form
            if bf is None:
                accumulated[uf.unit.name] = accumulated.get(uf.unit.name, 0.0) + exp
            else:
                for base_u, base_exp in bf.factors:
                    accumulated[base_u.name] = accumulated.get(base_u.name, 0.0) + base_exp * exp
        return tuple(sorted(
            (name, exp) for name, exp in accumulated.items() if abs(exp) > 1e-12
        ))

    # ------------- Helpers ---------------------------------------------------

    _from_unit_cache: dict[int, 'UnitProduct'] = {}

    @classmethod
    def from_unit(cls, unit: Unit) -> 'UnitProduct':
        """Wrap a plain Unit as a UnitProduct with Scale.one (cached)."""
        uid = id(unit)
        cached = cls._from_unit_cache.get(uid)
        if cached is not None:
            return cached
        result = cls({UnitFactor(unit, Scale.one): 1})
        cls._from_unit_cache[uid] = result
        return result

    def as_unit(self) -> Union[Unit, None]:
        """Extract the underlying Unit if this is a trivial single-factor product.

        Returns the Unit when this UnitProduct wraps exactly one factor with
        exponent 1 and Scale.one, otherwise None.
        """
        if len(self.factors) != 1:
            return None
        factor, exp = next(iter(self.factors.items()))
        if exp != 1 or factor.scale != Scale.one:
            return None
        return factor.unit

    def factors_by_dimension(self) -> dict[Dimension, tuple[UnitFactor, float]]:
        """Group factors by dimension.

        Returns a dict mapping each Dimension to (UnitFactor, exponent).
        Raises ValueError if multiple factors share the same Dimension.
        """
        result: dict[Dimension, tuple[UnitFactor, float]] = {}
        for factor, exp in self.factors.items():
            dim = factor.unit.dimension
            if dim in result:
                raise ValueError(f"Multiple factors for dimension {dim}")
            result[dim] = (factor, exp)
        return result

    def _norm(self, aliases: tuple[str, ...]) -> tuple[str, ...]:
        """Normalize alias bag: drop empty/whitespace-only aliases."""
        return tuple(a for a in aliases if a.strip())

    def __pow__(self, power):
        """UnitProduct ** n => new UnitProduct with scaled exponents."""
        return UnitProduct({u: exp * power for u, exp in self.factors.items()})

    # ------------- Algebra ---------------------------------------------------

    def __mul__(self, other):
        if isinstance(other, Unit):
            combined = self.factors.copy()
            combined[other] = combined.get(other, 0.0) + 1.0
            result = UnitProduct(combined)
            # Propagate residual scale factor from self
            result.canonical_scale *= self.canonical_scale
            _carry_absorbed(result, self)
            return result

        if isinstance(other, UnitProduct):
            combined = self.factors.copy()
            for u, exp in other.factors.items():
                combined[u] = combined.get(u, 0.0) + exp
            result = UnitProduct(combined)
            # Propagate residual scale factors from both operands
            result.canonical_scale *= self.canonical_scale
            result.canonical_scale *= other.canonical_scale
            _carry_absorbed(result, self, other)
            return result

        if isinstance(other, Scale):
            # respect the convention: Scale * Unit, not Unit * Scale
            return NotImplemented

        return NotImplemented

    def __rmul__(self, other):
        # Scale * UnitProduct → apply scale to a canonical sink unit
        if isinstance(other, Scale):
            if not self.factors:
                return self

            # heuristic: choose unit with positive exponent first, else first unit
            items = list(self.factors.items())
            positives = [(u, e) for (u, e) in items if e > 0]
            sink, _ = (positives or items)[0]

            # Normalize sink into a UnitFactor
            if isinstance(sink, UnitFactor):
                sink_fu = sink
            else:
                # Plain Unit has no scale
                sink_fu = UnitFactor(unit=sink, scale=Scale.one)

            # Combine scales (expression-level)
            if sink_fu.scale is not Scale.one:
                new_scale = other * sink_fu.scale
            else:
                new_scale = other

            scaled_sink = UnitFactor(
                unit=sink_fu.unit,
                scale=new_scale,
            )

            combined: dict[UnitFactor, float] = {}
            for u, exp in self.factors.items():
                # Normalize each key into UnitFactor as we go
                if isinstance(u, UnitFactor):
                    fu = u
                else:
                    # Plain Unit has no scale
                    fu = UnitFactor(unit=u, scale=Scale.one)

                if fu is sink_fu:
                    combined[scaled_sink] = combined.get(scaled_sink, 0.0) + exp
                else:
                    combined[fu] = combined.get(fu, 0.0) + exp

            result = UnitProduct(combined)
            # Propagate residual scale factor from self
            result.canonical_scale *= self.canonical_scale
            _carry_absorbed(result, self)
            return result

        if isinstance(other, Unit):
            combined: dict[Unit, float] = {other: 1.0}
            for u, e in self.factors.items():
                combined[u] = combined.get(u, 0.0) + e
            result = UnitProduct(combined)
            # Propagate residual scale factor from self
            result.canonical_scale *= self.canonical_scale
            _carry_absorbed(result, self)
            return result

        return NotImplemented

    def __truediv__(self, other):
        if isinstance(other, Unit):
            combined = self.factors.copy()
            combined[other] = combined.get(other, 0.0) - 1.0
            result = UnitProduct(combined)
            # Propagate residual scale factor from self
            result.canonical_scale *= self.canonical_scale
            _carry_absorbed(result, self)
            return result

        if isinstance(other, UnitProduct):
            combined = self.factors.copy()
            for u, exp in other.factors.items():
                combined[u] = combined.get(u, 0.0) - exp
            result = UnitProduct(combined)
            # Propagate residual: self's residual divided by other's residual
            result.canonical_scale *= self.canonical_scale
            result.canonical_scale /= other.canonical_scale
            _carry_absorbed(result, self, divisor=other)
            return result

        return NotImplemented

    # ------------- Identity & hashing ---------------------------------------

    def __repr__(self):
        return f"<{self.__class__.__name__} {self.shorthand}>"

    def __eq__(self, other):
        if self is other:
            return True
        if isinstance(other, Unit):
            # Only equal to a plain Unit if we have exactly that unit^1 and
            # carry no residual scale -- a plain Unit has none, so a product
            # that does is a different quantity.
            # Here, the tuple comparison will invoke UnitFactor.__eq__(Unit)
            # on the key when factors are keyed by UnitFactor.
            return (
                self.canonical_scale == 1.0
                and len(self.factors) == 1
                and list(self.factors.items()) == [(other, 1.0)]
            )
        return (
            isinstance(other, UnitProduct)
            and self.factors == other.factors
            and self.canonical_scale == other.canonical_scale
        )

    def __hash__(self):
        # Sort by name; UnitFactor exposes .name, so this is stable.
        #
        # ``canonical_scale`` participates: the canonical form permits a
        # non-unit residual exactly when ``factors`` is empty (invariant 4d),
        # and that is the case identity used to miss -- ``UnitProduct({}, 1.0)``
        # and ``UnitProduct({}, 100.0)`` compared equal and hashed equal while
        # yielding magnitudes 100x apart, so equal objects were not
        # interchangeable and were unsafe as dict or cache keys.
        #
        # Memoized on the instance for the same reason ``shorthand`` is: the
        # sorted factor tuple is rebuilt on every call otherwise, and a
        # ``UnitProduct`` is a dict key on the conversion path. Lazy, not
        # precomputed in ``__init__`` -- see ``shorthand``.
        cached = self.__dict__.get('_hash_cache')
        if cached is not None:
            return cached

        h = hash((
            tuple(sorted(self.factors.items(), key=lambda x: x[0].name)),
            self.canonical_scale,
        ))
        self.__dict__['_hash_cache'] = h
        return h

    def __call__(self, quantity, uncertainty=None):
        """Create a Number or NumberArray with this unit product.

        Parameters
        ----------
        quantity : int, float, list, tuple, or numpy.ndarray
            The numeric value(s). If array-like, returns NumberArray.
        uncertainty : float, array-like, or None
            The measurement uncertainty.

        Returns
        -------
        Number or NumberArray
            Number for scalar inputs, NumberArray for array inputs.

        Example
        -------
        >>> (meter / second)(10)
        <10 m/s>
        >>> (meter / second)(10, uncertainty=0.5)
        <10 ± 0.5 m/s>
        >>> (meter / second)([10, 20, 30])  # requires numpy
        <NumberArray [10. 20. 30.] m/s>
        """
        # Check for array-like inputs
        _np = _get_numpy()
        if _np is not None and (
            isinstance(quantity, _np.ndarray)
            or (isinstance(quantity, (list, tuple)) and len(quantity) > 0)
        ):
            return NumberArray(quantities=quantity, unit=self, uncertainty=uncertainty)

        return Number(quantity=quantity, unit=self, uncertainty=uncertainty)


# =====================================================================
# Quantity types: Number, Ratio, DimensionConstraint
# =====================================================================


_Quantifiable = Union['Number', 'Ratio']


class DimensionConstraint:
    """Annotation marker: constrains a Number to a specific Dimension.

    Used with typing.Annotated to enable Number[TIME] syntax.
    The decorator @enforce_dimensions introspects this marker at runtime.
    """

    __slots__ = ("dimension",)

    def __init__(self, dim: Dimension):
        self.dimension = dim

    def __repr__(self) -> str:
        return f"DimensionConstraint({self.dimension.name})"

    def __eq__(self, other) -> bool:
        return isinstance(other, DimensionConstraint) and self.dimension == other.dimension

    def __hash__(self) -> int:
        return hash(("DimensionConstraint", self.dimension))


class KindConstraint:
    """Annotation marker: constrains a Number to a specific Kind.

    Used with typing.Annotated to enable ``Number[kind]`` and
    ``Number[Dimension.X, kind]`` syntax. The decorator
    ``@enforce_dimensions`` introspects this marker at runtime.
    """

    __slots__ = ("kind",)

    def __init__(self, kind: Kind):
        self.kind = kind

    def __repr__(self) -> str:
        return f"KindConstraint({self.kind.name!r})"

    def __eq__(self, other) -> bool:
        return isinstance(other, KindConstraint) and self.kind == other.kind

    def __hash__(self) -> int:
        return hash(("KindConstraint", self.kind))


def _resolve_default_kind(name: str) -> 'Kind | None':
    """Resolve a unit's declared ``default_kind`` name to a :class:`Kind`.

    Parameters
    ----------
    name : str
        The kind name declared by :attr:`Unit.default_kind`.

    Returns
    -------
    Kind or None
        The kind registered under *name* in the active
        :class:`~ucon.kinds.KindLattice`, or ``None`` when no context is
        active or the lattice does not know the name.

    Notes
    -----
    Resolution is best-effort by design. A ``default_kind`` is a default,
    not a constraint: a Unit declared by one package may well be used in a
    context whose lattice never heard of that kind, and refusing to
    construct the Number there would be hostile. Declaration errors are
    caught at package/graph load time instead, where the lattice that
    ought to contain the name is known.
    """
    ctx = _sys_active_var.get()
    if ctx is None:
        return None
    try:
        return ctx.kinds.get(name)
    except KindNotFound:
        return None


class _ConversionPlan(NamedTuple):
    """The decision a conversion arrives at, independent of the value (#409).

    ``Number.to`` has three exit paths (plain unit, scale-only, and
    general) and choosing between them costs more than the arithmetic it
    chooses. Nothing in that choice reads ``self.quantity``, so the whole
    dispatch is a pure function of ``(src, dst, graph)`` and can be
    recorded once per pair on the graph that answered it.

    **The strict verdict is deliberately not in here.** The plan is keyed
    by *value*, and the strict guard is an *identity* check: a unit
    produced by ``dataclasses.replace`` is ``==`` to the catalog's and so
    shares its key, while being exactly the case ``strict=True`` exists to
    refuse. A value-keyed memo therefore cannot carry an identity verdict,
    and a design that put ``strict`` in the key would hand a refusal
    derived for a foreign clone to the genuine unit. What the plan carries
    instead is ``checks_identity``: *whether* this dispatch consults the
    guard at all, which is structural. ``Number.to`` runs the check
    itself, per call, against its own source object.

    Attributes
    ----------
    cmap : Map or None
        The conversion map for the plain and general paths. ``None``
        marks the scale-only path, which has a bare ratio instead.
    factor : float or None
        ``src.fold_scale() / dst.fold_scale()`` on the scale-only path,
        ``None`` elsewhere.
    license : str or None
        The contingent context that licensed the path, if any, which
        :meth:`Number._arrival_kind` needs to tell a dated-table re-kind
        from an unlicensed one. The arrival *kind* is not stored: it
        depends on the per-call ``kind=`` argument.
    residual : float or None
        The ``src_residual / dst_residual`` correction for scale factors
        left behind by cancelled dimensions, or ``None`` when both are
        unity.
    checks_identity : bool
        Whether this dispatch consults the strict guard. ``False`` on the
        scale-only path, which resolves no name and never has.
    unwraps_source : bool
        Whether the dispatch reached into a single-factor, unity-scale
        ``UnitProduct`` source for the unit it names. The guard's
        *verdict* is unaffected, since ``contains_unit_by_identity``
        descends into a product's factors, but the unit it *reports* is,
        and that object is asserted by identity.
    """

    cmap: 'Map | None'
    factor: 'float | None'
    license: 'str | None'
    residual: 'float | None'
    checks_identity: bool
    unwraps_source: bool


@dataclass
class Number:
    """
    Represents a **numeric quantity** with an associated :class:`Unit` and :class:`Scale`.

    Combines magnitude, unit, and scale into a single, composable object that
    supports dimensional arithmetic and conversion:

        >>> from ucon.units import meter, second
        >>> length = meter(5)
        >>> time = second(2)
        >>> speed = length / time
        >>> speed
        <2.5 m/s>

    Optionally includes measurement uncertainty for error propagation:

        >>> length = meter(1.234, uncertainty=0.005)
        >>> length
        <1.234 ± 0.005 m>
    """
    quantity: Union[float, int] = 1.0
    unit: Union[Unit, UnitProduct] = None
    uncertainty: Union[float, None] = None
    kind: Union[Kind, None] = None
    aspects: FrozenSet[Aspect] = frozenset()

    def __post_init__(self):
        if self.unit is None:
            object.__setattr__(self, 'unit', UnitProduct({}))
        # Rung one of the linear-ratio retirement (#393). Placed after the
        # unit is settled so the default empty product is not inspected.
        _warn_deprecated_ratio_units(self.unit)
        # Rung one for the cohorts v2.4.3 held out (#405).
        _warn_rung_one_units(self.unit)
        if self.kind is None:
            # A unit may declare the kind it measures by default; an
            # explicit kind= (handled by the guard above) always wins.
            _declared = getattr(self.unit, 'default_kind', None)
            if _declared is not None:
                object.__setattr__(self, 'kind', _resolve_default_kind(_declared))
        if self.kind is not None and self.kind.dimension != self.unit.dimension:
            raise KindDimensionMismatch(kind=self.kind, unit=self.unit)
        if not isinstance(self.aspects, frozenset):
            object.__setattr__(self, 'aspects', frozenset(self.aspects))
        # applies_to is an attachment invariant (ADR 008 §5): the one
        # sanctioned construction-time kind-read. A family restricted to
        # specific kinds refuses attachment to any other kind — and to
        # unkinded Numbers; only wildcard ("*") or unrestricted families
        # attach kind-independently.
        for _aspect in self.aspects:
            _family = _aspect.root
            _allowed = _family.applies_to
            if _allowed and "*" not in _allowed:
                if self.kind is None or self.kind.name not in _allowed:
                    raise AspectNotApplicable(family=_family, kind=self.kind)

    def __class_getitem__(cls, key):
        """Enable ``Number[Dimension]``, ``Number[Kind]``, and
        ``Number[Dimension, Kind]`` syntax for type annotations.

        Returns ``Annotated[Number, ...]`` with the appropriate
        constraint markers for runtime introspection by
        ``@enforce_dimensions``.  Tuple subscripts are
        order-insensitive: ``Number[dim, kind]`` and
        ``Number[kind, dim]`` produce the same annotation.
        """
        if isinstance(key, Dimension):
            return Annotated[cls, DimensionConstraint(key)]
        if isinstance(key, Kind):
            return Annotated[cls, KindConstraint(key)]
        if isinstance(key, tuple) and len(key) == 2:
            dim, kind = None, None
            for item in key:
                if isinstance(item, Dimension):
                    dim = item
                elif isinstance(item, Kind):
                    kind = item
            if dim is not None and kind is not None:
                return Annotated[cls, DimensionConstraint(dim), KindConstraint(kind)]
            if dim is not None:
                return Annotated[cls, DimensionConstraint(dim)]
            if kind is not None:
                return Annotated[cls, KindConstraint(kind)]
        return cls

    @property
    def value(self) -> float:
        """Return the numeric magnitude as-expressed (no scale folding).

        Scale lives in the unit expression (e.g. kJ, mL) and is NOT
        folded into the returned value.  Use ``unit.fold_scale()`` on a
        UnitProduct when you need the base-unit-equivalent magnitude.
        """
        return round(self.quantity, 15)

    @property
    def _canonical_magnitude(self) -> float:
        """Quantity in coherent base-unit scale.

        Pure function of (self.quantity, self.unit). Does NOT consult any graph.
        """
        if isinstance(self.unit, UnitProduct):
            result = self.quantity * getattr(self.unit, 'canonical_scale', 1.0)
            for uf, exp in self.unit.factors.items():
                result *= uf.scale.value.evaluated ** exp
                bf = uf.unit.base_form
                if bf is not None:
                    result *= bf.prefactor ** exp
            return result
        bf = self.unit.base_form
        if bf is not None:
            return self.quantity * bf.prefactor
        return self.quantity

    @property
    def canonical_magnitude(self) -> float:
        """Quantity expressed in coherent base-unit scale, as a plain float.

        This is the magnitude you would get from :meth:`to_base` and then
        reading ``.quantity``. It is a pure function of ``(self.quantity,
        self.unit)`` and does NOT consult any conversion graph.

        Use :attr:`canonical_magnitude` at interop boundaries where you need
        a raw float in SI-coherent units (e.g., for a dimensionless formula
        constant, a JSON payload, or a plotting library). For unit-safe
        composition, prefer :meth:`to_base`, which returns a new ``Number``.

        Examples
        --------
        >>> from ucon.units import kilometer, hour
        >>> kilometer(5).canonical_magnitude
        5000.0
        >>> (kilometer(90) / hour(1)).canonical_magnitude
        25.0
        """
        return self._canonical_magnitude

    @property
    def base_signature(self) -> tuple:
        """Hashable, sorted base-unit-name projection of this Number's unit.

        Delegates to ``self.unit.base_signature``. See
        :attr:`Unit.base_signature` for semantics and intended uses.

        The signature is invariant under :meth:`to_base` — that is,
        ``n.base_signature == n.to_base().base_signature`` for every
        ``Number n``. This makes it a useful dispatch / grouping key for
        formula inputs expressed in arbitrary scales.

        Examples
        --------
        >>> from ucon.units import kilometer, hour
        >>> kilometer(5).base_signature
        (('meter', 1.0),)
        >>> (kilometer(90) / hour(1)).base_signature
        (('meter', 1.0), ('second', -1.0))
        """
        return self.unit.base_signature

    @property
    def in_base_form(self) -> bool:
        """True if this Number is already expressed in coherent base units.

        A Number is *in base form* when :meth:`to_base` would produce an
        output equivalent to ``self`` (up to structural identity of the
        unit expression). Concretely, this holds when:

        * every factor's scale is :attr:`Scale.one`,
        * every factor's underlying :class:`Unit` is a *leaf* — either
          ``base_form is None`` or a self-referential coherent base
          (e.g., ``kilogram``, ``meter``), and
        * any residual scale factor from cancelled factors is ``1.0``.

        Use ``in_base_form`` as a fast pre-check to avoid a redundant
        :meth:`to_base` call in hot paths, or as an invariant assertion at
        formula boundaries.

        Examples
        --------
        >>> from ucon.units import kilometer, meter, hour, joule
        >>> meter(5).in_base_form
        True
        >>> kilometer(5).in_base_form
        False
        >>> kilometer(5).to_base().in_base_form
        True
        >>> joule(1).in_base_form  # joule has a non-trivial base_form
        False
        """
        def _is_leaf(u: 'Unit') -> bool:
            bf = u.base_form
            if bf is None:
                return True
            return (len(bf.factors) == 1
                    and bf.factors[0][0] is u
                    and abs(bf.factors[0][1] - 1.0) < 1e-12)

        if isinstance(self.unit, UnitProduct):
            if getattr(self.unit, 'canonical_scale', 1.0) != 1.0:
                return False
            for uf in self.unit.factors:
                if uf.scale is not Scale.one:
                    return False
                if not _is_leaf(uf.unit):
                    return False
            return True
        return _is_leaf(self.unit)

    def to_base(self) -> 'Number':
        """Return a new Number expressed in coherent base-unit scale.

        Walks ``self.unit`` and decomposes each factor through its
        :attr:`~Unit.base_form` (when available) to produce a quantity in the
        basis's canonical base units (e.g., SI: ``kg, m, s, A, K, cd, mol``).

        This is a pure algebraic operation; no :class:`~ucon.graph.ConversionGraph`
        is consulted. Units that lack a ``base_form`` (affine temperature
        units, logarithmic units, or units whose definition is graph-only)
        are preserved as-is at ``Scale.one``.

        Returns
        -------
        Number
            A new ``Number`` whose unit is either a plain base ``Unit`` (when
            the decomposition collapses to a single factor at exponent 1) or
            a :class:`UnitProduct` of base units. Uncertainty is scaled by the
            same multiplier as the quantity.

        Examples
        --------
        >>> from ucon.units import kilometer, hour, joule
        >>> kilometer(5).to_base()
        <5000 m>
        >>> (kilometer(90) / hour(1)).to_base()
        <25 m/s>
        >>> joule(1).to_base()
        <1 kg·m²/s²>

        Notes
        -----
        ``to_base()`` is the unit-safe counterpart to
        :attr:`canonical_magnitude`. The identity
        ``n.to_base().quantity == n.canonical_magnitude`` holds for every
        ``Number n``.
        """
        # Total multiplier from self.unit to base-unit scale.
        # Compute on a unit Number so quantity=0 is handled correctly.
        multiplier = Number(1.0, self.unit)._canonical_magnitude
        canonical_q = self.quantity * multiplier

        new_uncertainty = None
        if self.uncertainty is not None:
            new_uncertainty = self.uncertainty * abs(multiplier)

        def _decompose(unit) -> dict:
            """Return a dict[UnitFactor, float] of base-unit factors for `unit`.

            If `unit` has no useful base_form (None or self-referential),
            it is preserved as-is at Scale.one.
            """
            bf = unit.base_form
            if bf is None:
                return {UnitFactor(unit, Scale.one): 1.0}
            # Self-referential coherent base (e.g., kilogram -> kilogram^1)
            if (len(bf.factors) == 1
                    and bf.factors[0][0] is unit
                    and abs(bf.factors[0][1] - 1.0) < 1e-12):
                return {UnitFactor(unit, Scale.one): 1.0}
            out: dict = {}
            for base_unit, base_exp in bf.factors:
                key = UnitFactor(base_unit, Scale.one)
                out[key] = out.get(key, 0.0) + base_exp
            return out

        # Accumulate base-unit factors with combined exponents
        base_dict: dict = {}
        if isinstance(self.unit, UnitProduct):
            for uf, exp in self.unit.factors.items():
                for key, base_exp in _decompose(uf.unit).items():
                    base_dict[key] = base_dict.get(key, 0.0) + base_exp * exp
        else:
            for key, base_exp in _decompose(self.unit).items():
                base_dict[key] = base_dict.get(key, 0.0) + base_exp

        # Drop zero exponents
        base_dict = {k: e for k, e in base_dict.items() if abs(e) > 1e-12}

        # Degenerate case: everything cancelled. Preserve structural unit.
        if not base_dict:
            return Number(
                quantity=canonical_q,
                unit=self.unit,
                uncertainty=new_uncertainty,
            )._carry(self.aspects)

        # Single factor at exp 1.0: return as plain Unit for ergonomic output
        if len(base_dict) == 1:
            key, exp = next(iter(base_dict.items()))
            if abs(exp - 1.0) < 1e-12:
                return Number(
                    quantity=canonical_q,
                    unit=key.unit,
                    uncertainty=new_uncertainty,
                )._carry(self.aspects)

        return Number(
            quantity=canonical_q,
            unit=UnitProduct(base_dict),
            uncertainty=new_uncertainty,
        )._carry(self.aspects)

    def same_dimension_as(self, other) -> bool:
        """Return True if ``self`` and ``other`` share a dimension.

        Accepts another :class:`Number`, :class:`Unit`, or
        :class:`UnitProduct`. Compares on :attr:`Dimension` equality — the
        fundamental invariant of unit compatibility — which is basis-aware
        and scale-agnostic.

        This is a lightweight compatibility check for the common case
        "can I add / compare / feed these into the same formula slot?"
        without the overhead of constructing a conversion or walking the
        graph.

        Parameters
        ----------
        other : Number, Unit, or UnitProduct
            The quantity or unit expression to compare dimensions with.

        Returns
        -------
        bool
            True if the dimensions match, False otherwise.

        Raises
        ------
        TypeError
            If ``other`` is not a Number, Unit, or UnitProduct.

        Examples
        --------
        >>> from ucon.units import kilometer, mile, hour, second, joule
        >>> kilometer(5).same_dimension_as(mile(3))
        True
        >>> kilometer(5).same_dimension_as(hour(2))
        False
        >>> (kilometer(90) / hour(1)).same_dimension_as(
        ...     kilometer(1) / second(1)
        ... )
        True
        """
        if isinstance(other, Number):
            return self.unit.dimension == other.unit.dimension
        if isinstance(other, (Unit, UnitProduct)):
            return self.unit.dimension == other.dimension
        raise TypeError(
            f"same_dimension_as expects Number, Unit, or UnitProduct; "
            f"got {type(other).__name__}"
        )

    def simplify(self) -> 'Number':
        """Return a new Number expressed in base scale (Scale.one).

        This normalizes the unit expression by removing all scale prefixes
        and adjusting the quantity accordingly. No conversion graph is needed
        since this is purely a scale transformation.

        Examples
        --------
        >>> from ucon import Scale, units
        >>> km = Scale.kilo * units.meter
        >>> km(5).simplify()
        <5000 m>
        >>> mg = Scale.milli * units.gram
        >>> mg(500).simplify()
        <0.5 g>
        """
        if not isinstance(self.unit, UnitProduct):
            # Plain Unit already has no scale
            return Number(quantity=self.quantity, unit=self.unit,
                          uncertainty=self.uncertainty)._carry(self.aspects)

        # Compute the combined scale factor
        scale_factor = self.unit.fold_scale()

        # Create new unit with all factors at Scale.one. Two factors of the
        # same unit at different scales normalize to the same key, so their
        # exponents must accumulate -- assigning would let the last one visited
        # stand in for the sum and leave a cancelling pair uncancelled.
        base_factors: dict[UnitFactor, float] = {}
        for factor, exp in self.unit.factors.items():
            base_factor = UnitFactor(unit=factor.unit, scale=Scale.one)
            base_factors[base_factor] = base_factors.get(base_factor, 0.0) + exp

        base_unit = UnitProduct(base_factors)

        # Adjust quantity and uncertainty by the scale factor
        new_uncertainty = None
        if self.uncertainty is not None:
            new_uncertainty = self.uncertainty * abs(scale_factor)

        return Number(
            quantity=self.quantity * scale_factor,
            unit=base_unit,
            uncertainty=new_uncertainty,
        )._carry(self.aspects)

    def to(
        self,
        target,
        graph: "ConversionGraph | None" = None,
        propagate_factor_uncertainty: bool = False,
        *,
        system: "UnitSystem | None" = None,
        kind: "Kind | str | None" = None,
        aspect=None,
    ):
        """Convert this Number to a different unit expression.

        Parameters
        ----------
        target : Unit, UnitProduct, or str
            The target unit to convert to. Strings are resolved via
            :func:`~ucon.resolver.parse_unit`, which supports bare names
            (``"foot"``), aliases (``"ft"``), scale prefixes (``"km"``),
            and composite expressions (``"m/s²"``).
        graph : ConversionGraph, optional
            The conversion graph to use. If not provided, uses the default graph.
        propagate_factor_uncertainty : bool, optional
            When ``True``, include the relative uncertainty of the conversion
            factor (from measured physical constants) in the result uncertainty
            via GUM quadrature.  Default ``False`` preserves backward
            compatibility — only measurement uncertainty is propagated.
        system : UnitSystem, optional
            When provided, routes through ``system.conversion_graph`` for graph
            lookups and ``system.units`` for string-target parsing. Takes
            precedence over ``graph=`` when both are given.
        kind : Kind or str, optional
            The kind the caller *claims* the result is. Default ``None`` leaves
            the arrival rule to resolve the kind, which is the behaviour of
            every call that does not pass it.

            When given, the claim is admitted only if it is *implied* by the
            kind already carried: it restates that kind, or weakens it to an
            ancestor whose ``join_policy`` permits generalizing across that
            ancestor's children. Strengthening a kind, or exchanging it for a
            sibling, raises ``KindClaimRefused``. An admitted claim stands as
            the result's kind.

            This is deliberately **not** the join ``+`` applies. Join answers
            what two kinds yield together and lifts to their ancestor; a claim
            asks whether the value supports an assertion, which the lift does
            not answer. A family can be freely summable and still have members
            that are not interchangeable — static and dynamic pressure sum to a
            total pressure, and neither may be reported as the other.

            The point is that some errors live in the claim rather than in the
            units. ``100 MPa`` of tensile stress reported as a hydrostatic
            pressure converts a unit to itself, so nothing about the units can
            refuse it; ``0.5 MJ/m³ → kPa`` is a legitimate modulus of
            resilience while ``500 kJ/m³ → kPa`` *as a stress* is not, and the
            two are the same conversion. Only the claim separates them.

            A claim whose dimension differs from the current kind's is taken as
            given rather than joined: the conversion moved the quantity across
            fibers, so there is no relabel within one fiber to police. An
            unresolvable name raises ``KindNotFound``.
        aspect : Aspect, str, or iterable of either, optional
            The aspect(s) the caller claims the result carries. Default
            ``None`` carries the current aspects through unchanged.

            Admitted by the same rule as ``kind=``, resolved **family-wise**: a
            claim must restate the aspect carried in its family, or weaken it
            to an ancestor whose ``join_policy`` permits generalizing.
            Strengthening or swapping siblings raises ``AspectClaimRefused``; a
            claim in one family leaves the others untouched.

            Aspects are where combining and asserting come apart most visibly.
            ``pressure_role`` carries ``JoinPolicy.LCA`` so that
            ``static + dynamic`` sums to the family root — a total pressure,
            role unspecified, which is what Bernoulli's ``P0 = P + ½ρV²``
            produces. The join therefore *admits* that pair, while reporting
            one as the other must refuse. One family declaration serves both,
            because addition consults the policy and a claim consults
            implication.

        Returns
        -------
        Number
            A new Number with the converted quantity and target unit.

        Examples
        --------
        >>> from ucon.units import meter, foot
        >>> length = meter(100)
        >>> length.to(foot)
        <328.084 ft>
        >>> length.to("ft")
        <328.084 ft>
        >>> length.to("km")
        <0.1 km>
        """
        # Resolve system and graph from ContextVars (no deferred imports).
        # _sys_active_var and _parsing_graph are Layer-1 leaf modules,
        # imported at top of this file. _sys_active_var holds an
        # ucon.system.ActiveContext; ``.system`` is the UnitSystem.
        #
        # One read serves both the system and `strict`, which the three
        # exit paths below used to fetch separately.
        ctx = _sys_active_var.get()
        if system is None:
            if ctx is None:
                raise RuntimeError(
                    "No active UnitSystem. This usually means Number.to() "
                    "was called before 'import ucon' completed."
                )
            system = ctx.system

        # Respect the 3-tier priority: context-local → active system → module default.
        if graph is None:
            graph = _parsing_graph.get() or system.conversion_graph

        # Resolve string targets via the system's resolver
        if isinstance(target, str):
            target = system.resolve_unit(target)

        # The plan is the whole dispatch decision, and deriving it costs
        # more than the arithmetic it selects. Nothing in `_conversion_plan`
        # reads the magnitude, so one derivation per (src, dst) serves
        # every value (#409). The graph is the memo's address.
        plan_key = (self.unit, target)
        plan = graph._conversion_plan_cache.get(plan_key)
        if plan is None:
            plan = self._conversion_plan(self.unit, target, graph)
            graph._conversion_plan_cache[plan_key] = plan

        # Strict source-unit resolution: under strict=True (the default),
        # require this call's own source to be in `graph` by object
        # identity. Strict is a scope property, not a system property, so
        # the flag is read from the active context regardless of whether
        # `system=` / `graph=` was passed explicitly.
        #
        # The check runs per call rather than out of the plan, because the
        # plan is keyed by value and identity is precisely what a value key
        # cannot distinguish. `contains_unit_by_identity` descends into a
        # UnitProduct's factors, so asking it about `self.unit` gives the
        # same verdict the dispatch's unwrapped source would.
        if plan.checks_identity and ctx is not None and ctx.strict \
                and not graph.contains_unit_by_identity(self.unit):
            offender = self.unit
            if plan.unwraps_source:
                offender = next(iter(offender.factors)).unit
            raise UnitDefinitionMismatch(offender, graph=graph)

        # --- Apply: the only part that reads the value ---
        conversion_map = plan.cmap
        if conversion_map is None:
            # Scale-only. A `fold_scale` ratio has no derivative to take
            # and no factor uncertainty to propagate, so
            # `propagate_factor_uncertainty` has never applied here.
            factor = plan.factor
            converted = self.quantity * factor
            new_unc = None if self.uncertainty is None \
                else self.uncertainty * abs(factor)
        else:
            converted = conversion_map(self.quantity)
            # Account for residual scale factors from cancelled dimensions.
            # When units cancel (e.g. mcg/kg), the scale ratio goes into
            # canonical_scale. The graph conversion only sees the remaining
            # dimensions, so the residual ratio is applied here.
            residual = plan.residual
            if residual is not None:
                converted *= residual
            new_unc = None
            if self.uncertainty is not None or (
                propagate_factor_uncertainty and conversion_map.rel_uncertainty > 0
            ):
                derivative = abs(conversion_map.derivative(self.quantity))
                if residual is not None:
                    derivative *= abs(residual)
                dy_meas = derivative * self.uncertainty \
                    if self.uncertainty is not None else 0.0
                dy_factor = abs(converted) * conversion_map.rel_uncertainty \
                    if propagate_factor_uncertainty else 0.0
                new_unc = math.sqrt(dy_meas**2 + dy_factor**2)
                if new_unc == 0.0:
                    new_unc = None

        return Number(quantity=converted, unit=target, uncertainty=new_unc,
                      kind=self._arrival_kind(target, license=plan.license, claim=kind))._carry(self._claimed_aspects(aspect, target, graph))

    def _conversion_plan(self, src_unit, dst_unit, graph) -> '_ConversionPlan':
        """Derive the conversion decision for ``(src_unit, dst_unit)``.

        The three exit paths ``Number.to`` used to inline. Every one of
        them is a pure function of this method's arguments: nothing here
        reads ``self.quantity``, ``self.uncertainty``, or the per-call
        ``kind=`` / ``aspect=`` arguments, which is what makes the result
        memoizable on ``graph``. ``self`` is reached only for
        :meth:`_is_scale_only_conversion`, which is itself stateless.

        The strict guard is not consulted here. See
        :class:`_ConversionPlan` for why an identity check cannot live
        under a value key. What is recorded is only whether the chosen
        path consults it.
        """
        # --- Fast path: plain Unit → plain Unit (no UnitProduct wrapping) ---
        plain_src = src_unit
        plain_dst = dst_unit

        src_is_plain = isinstance(src_unit, Unit) and not isinstance(src_unit, UnitProduct)
        dst_is_plain = isinstance(dst_unit, Unit) and not isinstance(dst_unit, UnitProduct)

        if not src_is_plain and isinstance(src_unit, UnitProduct) and len(src_unit.factors) == 1:
            uf, exp = next(iter(src_unit.factors.items()))
            if exp == 1.0 and uf.scale == Scale.one:
                src_is_plain = True
                plain_src = uf.unit

        if not dst_is_plain and isinstance(dst_unit, UnitProduct) and len(dst_unit.factors) == 1:
            uf, exp = next(iter(dst_unit.factors.items()))
            if exp == 1.0 and uf.scale == Scale.one:
                dst_is_plain = True
                plain_dst = uf.unit

        if src_is_plain and dst_is_plain and plain_src != plain_dst:
            conversion_map, license_ = graph.convert_with_license(src=plain_src, dst=plain_dst)
            return _ConversionPlan(conversion_map, None, license_, None,
                                   True, plain_src is not src_unit)

        # --- General path: wrap into UnitProducts ---
        src = src_unit if isinstance(src_unit, UnitProduct) else UnitProduct.from_unit(src_unit)
        dst = dst_unit if isinstance(dst_unit, UnitProduct) else UnitProduct.from_unit(dst_unit)

        # Scale-only conversion (same base unit, different scale). This
        # path has never consulted the strict guard, and does not start
        # now: a scale change resolves no name.
        if self._is_scale_only_conversion(src, dst):
            # A scale change is never a re-kind, so there is no license.
            return _ConversionPlan(None, src.fold_scale() / dst.fold_scale(),
                                   None, None, False, False)

        # Pass raw Units to graph.convert() when possible, so the graph
        # can use _convert_units() which handles cross-basis via rebased units.
        # UnitProducts only go through _convert_products() which lacks cross-basis support.
        graph_src: Union[Unit, UnitProduct] = src
        graph_dst: Union[Unit, UnitProduct] = dst
        if len(src.factors) == 1:
            uf, exp = next(iter(src.factors.items()))
            if exp == 1.0 and uf.scale == Scale.one:
                graph_src = uf.unit
        if len(dst.factors) == 1:
            uf, exp = next(iter(dst.factors.items()))
            if exp == 1.0 and uf.scale == Scale.one:
                graph_dst = uf.unit

        conversion_map, license_ = graph.convert_with_license(src=graph_src, dst=graph_dst)

        src_residual = getattr(src, 'canonical_scale', 1.0)
        dst_residual = getattr(dst, 'canonical_scale', 1.0)
        residual = None
        if src_residual != 1.0 or dst_residual != 1.0:
            residual = src_residual / dst_residual

        # The general path guards identity too, the mirror of the fast
        # path's check, for UnitProduct sources.
        return _ConversionPlan(conversion_map, None, license_, residual,
                               True, graph_src is not src_unit)

    def _arrival_kind(
        self,
        target_unit,
        *,
        license: "str | None" = None,
        claim: "Kind | str | None" = None,
    ) -> "Kind | None":
        """The kind a conversion onto ``target_unit`` should produce.

        ADR 011's rule: arrival at a unit declaring a ``default_kind``
        re-kinds the result. A rate edge genuinely transforms the stuff, so
        euros converted from dollars must not stay kinded ``usd`` — the
        defect the rule exists to close.

        Refined so one rule serves both declarers the ADR names. ``bit`` and
        ``byte`` both declare ``information``, and converting between them is
        a change of *scale*, not of *stuff*: a Number carrying something more
        specific — ``payload_size`` under ``information`` — must not be
        demoted to the ancestor on arrival.

        So the declared kind wins **unless it is already an ancestor of the
        current one**, in which case the finer kind survives:

        =================  ===================  =================
        current kind       target default_kind  result
        =================  ===================  =================
        ``usd``            ``eur``              ``eur``  (licensed)
        ``absorbed_dose``  ``dose_equivalent``  **refuses** (siblings)
        ``dose``           ``dose_equivalent``  **refuses** (narrowing)
        ``payload_size``   ``information``      ``payload_size``
        ``information``    ``information``      ``information``
        *(none)*           ``eur``              ``eur``
        anything           *(none declared)*    unchanged
        =================  ===================  =================

        And when the declaration does not **widen** the current kind — the
        two are siblings, or the declaration *narrows* the current kind — it
        may win only if the conversion path used an
        edge licensed by a contingent context (``license``, the context's
        name, surfaced by :meth:`Graph.convert_with_license`). A dated rate
        table transformed the stuff; a static factor did not, and relabelling
        across it would manufacture provenance. That case raises
        :class:`~ucon.core.exceptions.KindArrivalRefused`.

        Resolution is best-effort, matching attachment at construction: a
        declared name the active lattice does not know leaves the kind
        untouched rather than raising. With no active lattice the ancestry
        test cannot run and the declaration wins — which is the currency
        case, the one the rule was written for.
        """
        if claim is not None:
            claimed = claim if isinstance(claim, Kind) else _resolve_default_kind(claim)
            if claimed is None:
                raise KindNotFound(str(claim))
            # Nothing to cross: no current kind, or the claim restates it.
            if self.kind is None or self.kind == claimed:
                return claimed
            # Different fibers means the conversion itself moved the stuff
            # across dimensions (E = h·f); the claim is not a relabel *within*
            # one fiber, so the join gate does not apply.
            if self.kind.dimension != claimed.dimension:
                return claimed
            ctx = _sys_active_var.get()
            lattice = getattr(ctx, "kinds", None) if ctx is not None else None
            if lattice is None:
                # Cannot classify the claim; stay best-effort, matching
                # attachment at construction.
                return claimed
            # A claim is admitted when it is *implied* by what is held: the
            # claim restates the current kind, or weakens it to an ancestor
            # whose policy permits generalizing across that ancestor's
            # children.
            #
            # This is deliberately **not** the join ``+`` applies. Join answers
            # "what do these two yield together" and lifts to their ancestor
            # under its policy; a claim asks "does the value support this
            # assertion", which the lift does not answer. A family can be
            # freely summable and still have members that are not
            # interchangeable -- static and dynamic pressure sum to a total
            # pressure, and neither may be reported as the other. Gating on
            # join admitted both a sibling swap and a strengthening claim
            # wherever a root carried ``JoinPolicy.LCA``.
            if not lattice.is_descendant(self.kind, claimed):
                # Not an ancestor: a sibling, a strengthening, or a disjoint
                # root. None is implied by the current kind.
                raise KindClaimRefused(
                    current=self.kind, claimed=claimed, unit=target_unit
                )
            if claimed.join_policy is not JoinPolicy.LCA:
                # Weakening, but the ancestor declines to stand for its
                # children -- ``energy`` refusing to absorb ``torque`` is the
                # catalog saying the generalization is not sound.
                raise KindClaimRefused(
                    current=self.kind, claimed=claimed, unit=target_unit
                )
            return claimed

        declared = getattr(target_unit, "default_kind", None)
        target_dim = getattr(target_unit, "dimension", None)

        if declared is None:
            # The target declares no kind. Keep the current kind only if it
            # still fits the result's dimension: a cross-dimensional
            # conversion (E = h·f) leaves the old fiber's kind behind rather
            # than carrying `periodic_frequency` onto a joule.
            if (self.kind is not None and target_dim is not None
                    and self.kind.dimension != target_dim):
                return None
            return self.kind

        arrival = _resolve_default_kind(declared)
        if arrival is None or arrival == self.kind:
            return self.kind
        if self.kind is None:
            return arrival

        # Both kinds are set and differ. If they live in different fibers,
        # the conversion itself transformed the stuff across dimensions
        # (frequency → energy); adopt the arrival kind, no license needed —
        # nothing is being relabelled *within* a fiber.
        if self.kind.dimension != arrival.dimension:
            return arrival

        # Same fiber: a re-label within one dimension. The declaration may
        # win only by *widening* (an ancestor the finer current kind already
        # implies); siblings and narrowing relabel onto a claim the value
        # does not imply, and need a license — a static edge performed no
        # specialization (generic power is not real power until something
        # measured which).
        # ``arrival`` is non-None, so the active lattice resolved its name
        # (``_resolve_default_kind`` reads only the active lattice); the
        # lattice is therefore present to classify the re-label.
        ctx = _sys_active_var.get()
        lattice = getattr(ctx, "kinds", None) if ctx is not None else None
        needs_license = True
        try:
            if lattice.is_descendant(self.kind, arrival):
                return self.kind  # widening; the finer kind survives
        except Exception:
            # The current kind is not in the lattice (an explicit kind the
            # active lattice does not know), so ancestry cannot be decided.
            # Stay best-effort, matching attachment: adopt rather than raise.
            needs_license = False
        if needs_license and license is None:
            raise KindArrivalRefused(current=self.kind, arrival=arrival, unit=target_unit)
        return arrival

    def _claimed_aspects(self, claim, target_unit, graph) -> 'FrozenSet[Aspect]':
        """The aspects a conversion should carry, given an optional claim.

        ``claim`` is ``None`` for every call that does not pass ``aspect=``,
        and the aspects ride through unchanged — the behaviour since the
        stratum shipped.

        A claim is admitted by the same rule as a claimed kind: it must be
        *implied* by what is carried in that aspect's family, meaning it
        restates it or weakens it to an ancestor whose ``join_policy`` permits
        generalizing. Resolution is family-wise, so a claim in one family
        leaves the others alone.

        The gate is deliberately not the family join. ``pressure_role``
        carries ``JoinPolicy.LCA`` so that ``static + dynamic`` resolves to the
        root, which is what a total pressure is; the join therefore *admits*
        that pair, while reporting one as the other must refuse. Combining and
        asserting are different questions.
        """
        if claim is None:
            return self.aspects

        forest = getattr(graph, '_aspect_forest', None)
        claims = [claim] if isinstance(claim, (str, Aspect)) else list(claim)

        resolved = []
        for c in claims:
            if isinstance(c, Aspect):
                resolved.append(c)
                continue
            if forest is None:
                raise AspectNotApplicable(
                    f"Cannot resolve aspect name {c!r}: no aspect forest is "
                    f"loaded on the conversion graph."
                )
            # ``AspectForest.get`` raises ``AspectError`` for an unknown
            # name, carrying the name it could not resolve; propagated rather
            # than rewrapped.
            resolved.append(forest.get(c))

        def root_of(a):
            while a.parent is not None:
                a = a.parent
            return a

        def ancestors_of(a):
            out, cur = [], a.parent
            while cur is not None:
                out.append(cur)
                cur = cur.parent
            return out

        held_by_family = {root_of(a).name: a for a in self.aspects}
        result = set(self.aspects)
        for claimed in resolved:
            family = root_of(claimed).name
            held = held_by_family.get(family)
            if held is None:
                # Nothing carried in this family; the caller is supplying what
                # they know rather than contradicting anything.
                result.add(claimed)
                continue
            if held == claimed:
                continue
            if claimed not in ancestors_of(held) or \
                    claimed.join_policy is not JoinPolicy.LCA:
                raise AspectClaimRefused(
                    current=held, claimed=claimed, unit=target_unit
                )
            result.discard(held)
            result.add(claimed)
        return frozenset(result)

    def _is_scale_only_conversion(self, src: UnitProduct, dst: UnitProduct) -> bool:
        """Check if conversion is just a scale change (same base units)."""
        if len(src.factors) != len(dst.factors):
            return False

        # Single-factor fast path: avoid building two dicts
        if len(src.factors) == 1:
            sf, se = next(iter(src.factors.items()))
            df, de = next(iter(dst.factors.items()))
            return sf.unit == df.unit and abs(se - de) < 1e-12

        src_by_dim = {}
        dst_by_dim = {}
        for f, exp in src.factors.items():
            src_by_dim[f.unit.dimension] = (f.unit, exp)
        for f, exp in dst.factors.items():
            dst_by_dim[f.unit.dimension] = (f.unit, exp)

        if src_by_dim.keys() != dst_by_dim.keys():
            return False

        for dim in src_by_dim:
            src_unit, src_exp = src_by_dim[dim]
            dst_unit, dst_exp = dst_by_dim[dim]
            if src_unit != dst_unit or abs(src_exp - dst_exp) > 1e-12:
                return False

        return True

    def as_ratio(self):
        return Ratio(self)

    # --- Aspect dispatch helpers ---

    def _carry(self, aspects: 'FrozenSet[Aspect]') -> 'Number':
        """Attach resolved aspects to an arithmetic/threading result.

        This is the carriage channel (ADR 008): it bypasses the
        attachment ``applies_to`` check, because carriage may
        legitimately land an aspect out of its family's scope — e.g. a
        weighting standard riding a product whose kind degraded. The
        attachment check governs user *claims*; carriage records
        provenance the arithmetic already vetted.
        """
        if aspects:
            object.__setattr__(self, 'aspects', aspects)
        return self

    def _resolve_add_aspects(self, other: 'Number', *, op: str = "Adding") -> 'FrozenSet[Aspect]':
        """Family-wise aspect resolution for addition/subtraction.

        The strict bit is the only ambient input (mirroring the kind
        stratum): strict refuses partial presence, permissive inherits
        with a warning. With no active context, inherit silently —
        the same fallback ``_resolve_add_kind`` uses.
        """
        if not self.aspects and not other.aspects:
            return frozenset()
        ctx = _sys_active_var.get()
        return resolve_add_aspects(
            self.aspects, other.aspects,
            strict=(ctx is not None and ctx.strict),
            warn=(ctx is not None),
            op=op,
        )

    def _resolve_mul_aspects(self, other: 'Number', *, op: str = "Multiplying") -> 'FrozenSet[Aspect]':
        """Family-wise aspect resolution for multiplication/division.

        Partial presence follows the family's multiplication policy
        (``carry``): a factor's provenance survives multiplication by
        an unqualified operand. No ambient input at all.
        """
        if not self.aspects and not other.aspects:
            return frozenset()
        return resolve_mul_aspects(self.aspects, other.aspects, op=op)

    # --- Kind dispatch helpers ---

    def _resolve_mul_kind(
        self,
        other: 'Number',
        *,
        op: str = "Multiplying",
        operation: Operation = Operation.MULTIPLY,
    ) -> 'Kind | None':
        """Resolve the result kind for multiplication or division.

        Consults the active ``FormulaRegistry`` when both operands
        carry a ``kind``.  Under ``strict=True``, kinded × unkinded
        raises ``KindMismatch`` and kinded × kinded without a matching
        formula raises ``FormulaNotFound``.  Under permissive mode,
        mixed operations warn and return ``None``; missing formulas
        silently return ``None``.
        """
        # Both unkinded — nothing to resolve
        if self.kind is None and other.kind is None:
            return None
        # Mixed: one kinded, one unkinded
        if self.kind is None or other.kind is None:
            kinded = self if self.kind is not None else other
            if kinded._kind_is_unit_default():
                # A unit default meeting an unkinded operand under `×`: the
                # product is a compound, and compounds declare nothing
                # (ADR 013 §4). Drop the default silently. The anonymous
                # factor rule (013 §4.5) supersedes this later.
                return None
            ctx = _sys_active_var.get()
            if ctx is not None and ctx.strict:
                present = self.kind if self.kind is not None else other.kind
                side = "right" if self.kind is not None else "left"
                raise KindMismatch(kinded=present, unkinded_side=side)
            # permissive: warn, return None (no kind to inherit for mul)
            if _sys_active_var.get() is not None:
                import warnings
                present = self.kind or other.kind
                warnings.warn(
                    f"{op} kinded ({present.name!r}) and unkinded "
                    f"Numbers; kind=None assumed",
                    stacklevel=3,
                )
            return None
        # Both kinded — consult the formula registry
        ctx = _sys_active_var.get()
        if ctx is None:
            return None
        try:
            _, result_kind, _ = ctx.formulas.apply(
                {"left": self.kind, "right": other.kind},
                operation=operation,
                lattice=ctx.kinds,
            )
            return result_kind
        except FormulaNotFound:
            if ctx.strict:
                raise
            return None

    def _kind_is_unit_default(self) -> bool:
        """Whether this Number's kind is the one its unit declares by default.

        A kind attached by ``Unit.default_kind`` is a *default*, not an
        assertion; a kind the caller attached explicitly is an assertion.
        Provenance is derived, not stored: the kind is a default iff it
        equals what the unit's declaration resolves to. A caller who passes
        the unit's own default has asserted nothing beyond it.
        """
        if self.kind is None:
            return False
        declared = getattr(self.unit, 'default_kind', None)
        return declared is not None and _resolve_default_kind(declared) == self.kind

    def _resolve_add_kind(self, other: 'Number') -> 'Kind | None':
        """Resolve the result kind for addition or subtraction.

        Consults the active ``KindLattice``. Same-kind preserves;
        different-kind joins at LCA or raises ``JoinRefused``. Under
        ``strict=True``, kinded + unkinded raises ``KindMismatch``;
        under permissive mode, warns and inherits the present kind.
        """
        if self.kind is not None and other.kind is not None:
            if self.kind == other.kind:
                return self.kind
            ctx = _sys_active_var.get()
            if ctx is not None:
                return ctx.kinds.join(self.kind, other.kind)
            raise TypeError(
                f"Cannot add Numbers with different kinds "
                f"({self.kind.name!r} vs {other.kind.name!r}) "
                f"without an active context"
            )
        if self.kind is not None or other.kind is not None:
            kinded = self if self.kind is not None else other
            if kinded._kind_is_unit_default():
                # A unit default meeting an unkinded operand: the same
                # quantity written two ways (`1 Hz + 1 (1/s)`). Inherit
                # the default silently; there is no assertion to defend.
                return kinded.kind
            ctx = _sys_active_var.get()
            if ctx is not None and ctx.strict:
                present = self.kind if self.kind is not None else other.kind
                side = "right" if self.kind is not None else "left"
                raise KindMismatch(kinded=present, unkinded_side=side)
            # permissive: inherit present kind, warn
            result_kind = self.kind or other.kind
            if _sys_active_var.get() is not None:
                import warnings
                warnings.warn(
                    f"Adding kinded ({result_kind.name!r}) and unkinded "
                    f"Numbers; kind={result_kind.name!r} assumed",
                    stacklevel=3,
                )
            return result_kind
        return None

    def _resolve_truediv_kind(self, other: 'Number') -> 'Kind | None':
        """Resolve the result kind for a *dimensionless* quotient.

        The dimensionful quotient routes through
        :meth:`_resolve_mul_kind`; this is the branch where the units
        cancel and the stratum would otherwise be discarded. The
        magnitude is defensible (both operands reduce to the same base
        unit) but the operation need not be: dividing an absorbed dose
        by a dose equivalent cancels to ``1.0`` while claiming the two
        are commensurable, which is exactly what ``+`` and ``.to()``
        refuse.

        Same-kind and kinded/unkinded quotients stay anonymous ratios
        (``kind=None``). For two differing kinds the
        :class:`~ucon.formulas.registry.FormulaRegistry` is consulted
        first — a formula may legitimately name the quotient's kind.
        Absent a formula the lattice decides: joinable kinds yield an
        anonymous ratio, kinds the lattice refuses to join raise
        :class:`~ucon.formulas.exceptions.FormulaNotFound`, the same
        refusal ``__mul__`` already raises for the pair.
        """
        if self.kind is None or other.kind is None:
            return None
        if self.kind == other.kind:
            return None
        ctx = _sys_active_var.get()
        if ctx is None:
            return None
        try:
            _, result_kind, _ = ctx.formulas.apply(
                {"left": self.kind, "right": other.kind},
                operation=Operation.DIVIDE,
                lattice=ctx.kinds,
            )
            return result_kind
        except FormulaNotFound as missing:
            try:
                ctx.kinds.join(self.kind, other.kind)
            except (JoinRefused, DisjointKinds):
                raise missing from None
            except KindNotFound:
                # Kinds the active lattice does not know: no verdict to
                # give, so keep the pre-stratum behaviour.
                return None
            return None

    def _resolve_eq_kind(self, other: 'Number') -> bool:
        """Whether the kind stratum admits comparing these two operands.

        ``__eq__`` has to stay total and non-throwing, so a refusal here
        is reported as "unequal" rather than raised — the treatment the
        cross-dimension case already gets (``meter(1) == second(1)`` is
        ``False``). Two kinds the lattice refuses to join are
        incommensurable, so no magnitude comparison can make them equal.
        """
        if self.kind is None or other.kind is None:
            return True
        if self.kind == other.kind:
            return True
        ctx = _sys_active_var.get()
        if ctx is None:
            return True
        try:
            ctx.kinds.join(self.kind, other.kind)
        except (JoinRefused, DisjointKinds):
            return False
        except KindNotFound:
            return True
        return True

    def _resolve_eq_aspects(self, other: 'Number') -> bool:
        """Whether the aspect stratum admits comparing these two operands.

        The peer of :meth:`_resolve_eq_kind`, and refused the same way:
        ``__eq__`` stays total, so an aspect conflict is reported as
        "unequal" rather than raised. Two sibling positions in one
        family — a dry-basis and a wet-basis dose — are not the same
        quantity however their magnitudes compare, which is exactly
        what ``+``, ``*`` and ``/`` already refuse.

        Resolution runs on the multiplicative rule, which reads nothing
        ambient and never warns: it refuses only a genuine in-family
        join the LCA's policy rejects, and lets partial presence (one
        operand aspect-silent) carry. Comparison therefore refuses
        exactly on conflict, never on silence.
        """
        if not self.aspects or not other.aspects:
            return True
        try:
            resolve_mul_aspects(self.aspects, other.aspects, op="Comparing")
        except AspectRefused:
            return False
        return True

    def _require_orderable_kind(self, other: 'Number') -> None:
        """Refuse an ordering whose operands' kinds cannot be joined.

        The raising counterpart of :meth:`_resolve_eq_kind`. Ordering
        has no total-function obligation — there is no third answer a
        bool can carry — so a refused join propagates as
        :class:`~ucon.kinds.exceptions.JoinRefused`, the refusal ``+``
        already gives the same pair.
        """
        if self.kind is None or other.kind is None:
            return
        if self.kind == other.kind:
            return
        ctx = _sys_active_var.get()
        if ctx is None:
            return
        try:
            ctx.kinds.join(self.kind, other.kind)
        except KindNotFound:
            # A kind the active lattice does not know: no verdict to give.
            return

    def _compare(self, other: 'Number') -> int:
        """Three-way comparison over the normalized magnitudes.

        The single gate every ordering operator routes through, so all
        four agree with each other and with :meth:`__eq__`: the "equal"
        verdict uses the same ``1e-12`` window, which keeps ``a <= b``
        true wherever ``a == b`` is.

        Every stratum is consulted before any magnitude is read.
        Dimension and kind mismatches and aspect conflicts refuse, as
        they do for ``+``; the **chart** stratum does not, because
        ordering survives any monotone change of coordinate and all
        three chart classes are monotone — ``3 dB < 10 dB`` and
        ``20 °C < 25 °C`` are well posed where ``3 dB + 10 dB`` is not.
        A pair whose units no algebraic factor relates still refuses,
        the way :meth:`__eq__` refuses it: ``celsius(20) < kelvin(300)``
        needs :meth:`to` first.

        Returns
        -------
        int
            ``-1``, ``0`` or ``1`` as ``self`` sorts below, with, or
            above ``other``.

        Raises
        ------
        TypeError
            The operands' dimensions differ.
        JoinRefused
            The operands' kinds are incommensurable.
        AspectRefused
            The operands occupy conflicting positions in one aspect
            family.
        UnitsNotNormalizable
            The units differ and no algebraic factor relates them.
        """
        if self.unit.dimension != other.unit.dimension:
            raise TypeError(
                f"Cannot compare Numbers with different dimensions: "
                f"{self.unit.dimension} vs {other.unit.dimension}"
            )

        self._require_orderable_kind(other)
        if self.aspects and other.aspects:
            resolve_mul_aspects(self.aspects, other.aspects, op="Comparing")
        self._require_normalizable(other, "compare")

        difference = self._canonical_magnitude - other._canonical_magnitude
        if abs(difference) < 1e-12:
            return 0
        return -1 if difference < 0 else 1

    def _ordering_operand(self, other: _Quantifiable) -> 'Number | None':
        """``other`` as a ``Number``, or ``None`` when it is not one.

        Ordering accepts what :meth:`__eq__` accepts — a ``Number`` or a
        ``Ratio``, which evaluates to one. Anything else yields
        ``NotImplemented`` at the call site rather than a raise, so
        Python can report the unsupported pair itself.
        """
        if isinstance(other, Ratio):
            other = other.evaluate()
        return other if isinstance(other, Number) else None

    def __mul__(self, other: _Quantifiable) -> 'Number':
        if isinstance(other, Ratio):
            other = other.evaluate()

        # Scalar multiplication
        if isinstance(other, (int, float)):
            self._require_scalar_scaling("scale")
            new_uncertainty = None
            if self.uncertainty is not None:
                new_uncertainty = abs(other) * self.uncertainty
            return Number(
                quantity=self.quantity * other,
                unit=self.unit,
                uncertainty=new_uncertainty,
                kind=self.kind,  # scalar preserves kind
            )._carry(self.aspects)

        if not isinstance(other, Number):
            return NotImplemented

        # Uncertainty propagation for multiplication
        # δc = |c| * sqrt((δa/a)² + (δb/b)²)
        new_uncertainty = None
        result_quantity = self.quantity * other.quantity
        if self.uncertainty is not None or other.uncertainty is not None:
            rel_a = (self.uncertainty / abs(self.quantity)) if (self.uncertainty and self.quantity != 0) else 0
            rel_b = (other.uncertainty / abs(other.quantity)) if (other.uncertainty and other.quantity != 0) else 0
            rel_c = math.sqrt(rel_a**2 + rel_b**2)
            new_uncertainty = abs(result_quantity) * rel_c if rel_c > 0 else None

        result_aspects = self._resolve_mul_aspects(other)
        return Number(
            quantity=result_quantity,
            unit=self.unit * other.unit,
            uncertainty=new_uncertainty,
            kind=self._resolve_mul_kind(other),
        )._carry(result_aspects)

    @staticmethod
    def _is_algebraically_normalizable(unit) -> bool:
        """Whether ``unit``'s magnitude can be rescaled without a graph.

        True when every unit involved carries a ``base_form``, which is
        what :attr:`_canonical_magnitude` needs to produce a meaningful
        factor. False for affine units (an offset no prefactor can
        express), logarithmic units (levels, not scalings), and
        pseudo-dimensional units whose canonical unit sits outside the
        SI basis — angle, ratio, count, solid angle.

        A :class:`UnitProduct` is normalizable only if every one of its
        factors is; one unnormalizable factor taints the product.
        """
        if isinstance(unit, UnitProduct):
            return all(
                uf.unit.base_form is not None for uf in unit.factors
            )
        return unit.base_form is not None

    def _require_normalizable(self, other: 'Number', operation: str) -> None:
        """Refuse ``operation`` when no algebraic factor relates the units.

        Same-unit operands are always fine — no rescaling is needed. For
        differing units, both sides must be normalizable, otherwise
        :attr:`_canonical_magnitude` would silently fall back to the raw
        quantity and combine magnitudes that do not denote the same
        thing.
        """
        if self.unit == other.unit:
            return
        if self._is_algebraically_normalizable(
            self.unit
        ) and self._is_algebraically_normalizable(other.unit):
            return
        raise UnitsNotNormalizable(
            left=self.unit, right=other.unit, operation=operation
        )

    def _require_scalar_scaling(self, operation: str) -> None:
        """Refuse a scalar ``*`` / ``/`` on a level or a point (#340).

        Scalar multiplication is repeated addition: ``a * n`` is
        ``a + a + …``, identical on every unit in the catalog, the broken
        cases included. So it answers to the **additive** rules, not the
        multiplicative ones, and the question is whether the unit's
        coordinate has a magnitude to repeat:

        =========================  =========================  ==========
        operand                    expands to                 verdict
        =========================  =========================  ==========
        ``2 × (20 °C)``            point + point              refuse
        ``2 × (10 dBW)``           level + level              refuse
        ``2 × (3 dB)``             gain + gain = ``6 dB``     admit
        ``(10 dB) / 2``            the geometric half         admit
        ``2 × (1 Gy)``             same kind, same unit       admit
        =========================  =========================  ==========

        ``3 dB + 3 dB = 6 dB`` is not a concession: the ratios cascade
        (1.995² = 3.981), which is what a gain is for. Only a coordinate
        with a *referent* — a level, or an interval point — fails, and
        :meth:`ucon.conversion.Graph.scale_class` is what tells them
        apart.

        Note the asymmetry this leaves: ``20 °C + 20 °C`` still answers
        ``<40 °C>``, because :meth:`_require_normalizable` exempts
        same-unit operands. Closing that is the additive half of the same
        hole and is not in #340's scope; the scalar forms are gated here
        because they have no second operand to exempt.

        Exponentiation is untouched: ``a ** 2`` is repeated
        *multiplication*, a different rule.
        """
        scale_class = _scale_class(self.unit)
        if scale_class in ('point', 'level'):
            raise ScalarArithmeticRefused(
                unit=self.unit,
                operation=operation,
                scale_class=scale_class,
            )

    def _additive_operand(self, other: 'Number') -> tuple:
        """``other``'s quantity and uncertainty expressed in ``self.unit``.

        Additive operations combine magnitudes, so an operand stated in a
        different unit of the same dimension has to be rescaled before the
        two can be added — otherwise ``1 volt - 1000 millivolt`` returns
        ``-999 V``.

        The rescaling is pure algebra over :attr:`~Unit.base_form`
        prefactors, routed through :attr:`_canonical_magnitude`; no
        :class:`~ucon.graph.ConversionGraph` is consulted, so additive
        arithmetic needs no active graph. It is the same normalization
        :meth:`__eq__` performs, which is what makes ``a == b`` and
        ``a - b == 0`` agree about the same pair.

        Returns
        -------
        tuple
            ``(quantity, uncertainty)`` in ``self.unit``. Uncertainty is
            scaled by the same factor as the quantity, and stays ``None``
            when ``other`` carries none.

        Notes
        -----
        Operands already in ``self.unit`` are returned unchanged, so the
        common same-unit case is bit-identical to plain magnitude
        arithmetic.

        Units with no ``base_form`` — affine temperature scales,
        logarithmic units, units defined only by a graph edge — normalize
        to themselves, so their magnitudes still combine unscaled. That
        matches :meth:`__eq__`, which reports ``1 K == 1 °C``; the two
        remain consistent, and neither is yet correct for affine scales.
        """
        if self.unit == other.unit:
            return other.quantity, other.uncertainty

        target = Number(1.0, self.unit)._canonical_magnitude
        source = Number(1.0, other.unit)._canonical_magnitude
        if not target or not source:
            # A zero normalization factor means a malformed unit definition;
            # refusing beats dividing by zero or combining unscaled.
            raise UnitsNotNormalizable(
                left=self.unit, right=other.unit, operation="combine"
            )

        factor = source / target
        uncertainty = (
            other.uncertainty * abs(factor)
            if other.uncertainty is not None
            else None
        )
        return other.quantity * factor, uncertainty

    def __add__(self, other: 'Number') -> 'Number':
        """Sum two ``Number``s, rescaling ``other`` into ``self.unit`` first.

        Operands must share a dimension; they need not share a unit. The
        result is stated in ``self.unit``. See :meth:`_additive_operand`
        for the normalization and its limits.

        Raises
        ------
        TypeError
            The operands' dimensions differ.
        """
        if not isinstance(other, Number):
            return NotImplemented

        # Dimensions must match for addition
        if self.unit.dimension != other.unit.dimension:
            raise TypeError(
                f"Cannot add Numbers with different dimensions: "
                f"{self.unit.dimension} vs {other.unit.dimension}"
            )

        # Refuse before kind/aspect dispatch: those can warn or mutate
        # ambient state, and a refused operation should do neither.
        self._require_normalizable(other, "add")

        # Kind lattice dispatch, then family-wise aspect resolution
        result_kind = self._resolve_add_kind(other)
        result_aspects = self._resolve_add_aspects(other)

        # Same dimension, possibly different unit: combine magnitudes only
        # after restating `other` in this Number's unit.
        other_quantity, other_uncertainty = self._additive_operand(other)

        # Uncertainty propagation for addition: δc = sqrt(δa² + δb²)
        new_uncertainty = None
        if self.uncertainty is not None or other_uncertainty is not None:
            ua = self.uncertainty if self.uncertainty is not None else 0
            ub = other_uncertainty if other_uncertainty is not None else 0
            new_uncertainty = math.sqrt(ua**2 + ub**2)

        return Number(
            quantity=self.quantity + other_quantity,
            unit=self.unit,
            uncertainty=new_uncertainty,
            kind=result_kind,
        )._carry(result_aspects)

    def __sub__(self, other: 'Number') -> 'Number':
        """Subtract ``other``, rescaling it into ``self.unit`` first.

        Operands must share a dimension; they need not share a unit. The
        result is stated in ``self.unit``. See :meth:`_additive_operand`
        for the normalization and its limits.

        Raises
        ------
        TypeError
            The operands' dimensions differ.
        """
        if not isinstance(other, Number):
            return NotImplemented

        # Dimensions must match for subtraction
        if self.unit.dimension != other.unit.dimension:
            raise TypeError(
                f"Cannot subtract Numbers with different dimensions: "
                f"{self.unit.dimension} vs {other.unit.dimension}"
            )

        # Refuse before kind/aspect dispatch, as in __add__.
        self._require_normalizable(other, "subtract")

        # Kind lattice dispatch — same rules as addition
        result_kind = self._resolve_add_kind(other)
        result_aspects = self._resolve_add_aspects(other, op="Subtracting")

        # Same dimension, possibly different unit: combine magnitudes only
        # after restating `other` in this Number's unit.
        other_quantity, other_uncertainty = self._additive_operand(other)

        # Uncertainty propagation for subtraction: δc = sqrt(δa² + δb²)
        new_uncertainty = None
        if self.uncertainty is not None or other_uncertainty is not None:
            ua = self.uncertainty if self.uncertainty is not None else 0
            ub = other_uncertainty if other_uncertainty is not None else 0
            new_uncertainty = math.sqrt(ua**2 + ub**2)

        return Number(
            quantity=self.quantity - other_quantity,
            unit=self.unit,
            uncertainty=new_uncertainty,
            kind=result_kind,
        )._carry(result_aspects)

    def __truediv__(self, other: _Quantifiable) -> "Number":
        # Allow dividing by a Ratio (interpret as its evaluated Number)
        if isinstance(other, Ratio):
            other = other.evaluate()

        # Scalar division — preserves kind
        if isinstance(other, (int, float)):
            self._require_scalar_scaling("scale")
            new_uncertainty = None
            if self.uncertainty is not None:
                new_uncertainty = self.uncertainty / abs(other)
            return Number(
                quantity=self.quantity / other,
                unit=self.unit,
                uncertainty=new_uncertainty,
                kind=self.kind,  # scalar preserves kind
            )._carry(self.aspects)

        if not isinstance(other, Number):
            raise TypeError(f"Cannot divide Number by non-Number/Ratio type: {type(other)}")

        # Symbolic quotient in the unit algebra
        unit_quot = self.unit / other.unit

        # Uncertainty propagation for division
        # δc = |c| * sqrt((δa/a)² + (δb/b)²)
        def compute_uncertainty(result_quantity):
            if self.uncertainty is None and other.uncertainty is None:
                return None
            rel_a = (self.uncertainty / abs(self.quantity)) if (self.uncertainty and self.quantity != 0) else 0
            rel_b = (other.uncertainty / abs(other.quantity)) if (other.uncertainty and other.quantity != 0) else 0
            rel_c = math.sqrt(rel_a**2 + rel_b**2)
            return abs(result_quantity) * rel_c if rel_c > 0 else None

        # --- Case 1: Dimensionless result ----------------------------------
        # Same-kind division yields kind=None (dimensionless ratio);
        # differing kinds are dispatched through the stratum.
        if not unit_quot.dimension:
            num = self._canonical_magnitude
            den = other._canonical_magnitude
            result = num / den
            result_kind = self._resolve_truediv_kind(other)
            return Number(quantity=result, unit=UnitProduct({}),
                          uncertainty=compute_uncertainty(result),
                          kind=result_kind,
                          )._carry(self._resolve_mul_aspects(other, op="Dividing"))

        # --- Case 2: Dimensionful result -----------------------------------
        # For "real" physical results like g/mL, m/s², etc., preserve the
        # user's chosen unit scales symbolically. Only divide the raw quantities.
        new_quantity = self.quantity / other.quantity
        result_aspects = self._resolve_mul_aspects(other, op="Dividing")
        return Number(quantity=new_quantity, unit=unit_quot,
                      uncertainty=compute_uncertainty(new_quantity),
                      kind=self._resolve_mul_kind(
                          other, op="Dividing", operation=Operation.DIVIDE,
                      ),
                      )._carry(result_aspects)

    def __eq__(self, other: _Quantifiable) -> bool:
        """Compare two quantities, normalizing for scale.

        Operands of differing dimension are unequal, and so are operands
        whose kinds the lattice refuses to join — an absorbed dose is
        never equal to a dose equivalent, whatever the magnitudes — and
        so are operands holding conflicting positions in one aspect
        family: a dry-basis dose is not a wet-basis dose.
        Otherwise the operands are compared after both are normalized to
        base-unit scale, so ``1 volt`` equals ``1000 millivolt``.

        Raises
        ------
        TypeError
            ``other`` is neither a ``Number`` nor a ``Ratio``.
        UnitsNotNormalizable
            The units differ and no algebraic factor relates them — an
            affine, logarithmic, or pseudo-dimensional pair. Convert with
            :meth:`to` first. Returning a bool here would mean asserting
            equality or inequality that cannot be determined.
        """
        if not isinstance(other, (Number, Ratio)):
            raise TypeError(
                f"Cannot compare Number to non-Number/Ratio type: {type(other)}"
            )

        # If comparing with a Ratio, evaluate it to a Number
        if isinstance(other, Ratio):
            other = other.evaluate()

        # Dimensions must match
        if self.unit.dimension != other.unit.dimension:
            return False

        # Kinds the lattice refuses to join are incommensurable: no
        # magnitude comparison can make them equal.
        if not self._resolve_eq_kind(other):
            return False

        # Conflicting positions in one aspect family are likewise
        # incommensurable: the magnitudes describe different things.
        if not self._resolve_eq_aspects(other):
            return False

        # Same dimension, differing units: refuse rather than compare
        # magnitudes that do not denote the same thing.
        self._require_normalizable(other, "compare")

        # Compare magnitudes, scale-adjusted
        if abs(self._canonical_magnitude - other._canonical_magnitude) >= 1e-12:
            return False

        return True

    def __ne__(self, other: _Quantifiable) -> bool:
        """The negation of :meth:`__eq__`, defined rather than inherited.

        Python's default ``__ne__`` already delegates to ``__eq__``, so
        this changes no behavior; it is spelled out because every
        stratum check ``__eq__`` grew had to be re-verified against the
        inherited path to know that. A refusal ``__eq__`` raises is
        raised here too — ``!=`` can no more assert inequality it cannot
        determine than ``==`` can assert equality.
        """
        equal = self.__eq__(other)
        if equal is NotImplemented:
            return NotImplemented
        return not equal

    def __lt__(self, other: _Quantifiable) -> bool:
        """Whether this quantity sorts below ``other``.

        Operands are compared on their normalized magnitudes after every
        stratum is consulted; see :meth:`_compare` for what refuses and
        why the chart stratum does not.

        Examples
        --------
        >>> from ucon import units
        >>> units.foot(1) < units.meter(1)
        True
        """
        operand = self._ordering_operand(other)
        if operand is None:
            return NotImplemented
        return self._compare(operand) < 0

    def __le__(self, other: _Quantifiable) -> bool:
        """Whether this quantity sorts below ``other`` or equals it."""
        operand = self._ordering_operand(other)
        if operand is None:
            return NotImplemented
        return self._compare(operand) <= 0

    def __gt__(self, other: _Quantifiable) -> bool:
        """Whether this quantity sorts above ``other``."""
        operand = self._ordering_operand(other)
        if operand is None:
            return NotImplemented
        return self._compare(operand) > 0

    def __ge__(self, other: _Quantifiable) -> bool:
        """Whether this quantity sorts above ``other`` or equals it."""
        operand = self._ordering_operand(other)
        if operand is None:
            return NotImplemented
        return self._compare(operand) >= 0

    # --- Reflected forms ---------------------------------------------------
    #
    # Each reflected operator admits exactly what its forward form
    # admits; they exist to remove a dispatch asymmetry, not to widen the
    # protocol. So `2 * a` works because `a * 2` does, and `2 + a` stays
    # a TypeError because `a + 2` is one. Where the operands do not
    # commute the order is restored before delegating.

    def __rmul__(self, other: _Quantifiable) -> 'Number':
        """``other * self``. Multiplication commutes, so delegate."""
        return self.__mul__(other)

    def __radd__(self, other: 'Number') -> 'Number':
        """``other + self``. Addition commutes, so delegate."""
        return self.__add__(other)

    def __rsub__(self, other: 'Number') -> 'Number':
        """``other - self``, with the operand order restored.

        Subtraction does not commute, so this cannot delegate to
        :meth:`__sub__`; the left operand runs the subtraction instead.
        Only operands :meth:`__sub__` itself accepts are admitted — a
        bare scalar minus a ``Number`` is as unsupported as the forward
        form, and reports the same way.
        """
        if isinstance(other, Ratio):
            other = other.evaluate()
        if not isinstance(other, Number):
            return NotImplemented
        return other.__sub__(self)

    def __rtruediv__(self, other: _Quantifiable) -> 'Number':
        """``other / self``, with the operand order restored.

        Division does not commute either, so the left operand runs it.
        A scalar numerator is admitted — the forward form takes a scalar
        denominator — by reading it as the dimensionless quantity it is,
        which is what makes ``2 / units.meter(3)`` a reciprocal length.

        The level-vs-gain gate applies here too: a reciprocal reads the
        operand's magnitude, and a level or a point has none to read.
        """
        if isinstance(other, (int, float)):
            self._require_scalar_scaling("invert")
            other = Number(other)
        elif isinstance(other, Ratio):
            other = other.evaluate()
        if not isinstance(other, Number):
            return NotImplemented
        return other.__truediv__(self)

    def __pow__(self, power: Union[int, float]) -> 'Number':
        """Raise Number to a power.

        Examples
        --------
        >>> from ucon import units
        >>> v = units.meter(3) / units.second(1)
        >>> v ** 2
        <9 m²/s²>
        """
        new_quantity = self.quantity ** power
        new_unit = self.unit ** power

        # Uncertainty propagation: δ(x^n) = |n| * x^(n-1) * δx = |n| * (x^n / x) * δx
        new_uncertainty = None
        if self.uncertainty is not None and self.quantity != 0:
            new_uncertainty = abs(power) * abs(new_quantity / self.quantity) * self.uncertainty

        return Number(
            quantity=new_quantity,
            unit=new_unit,
            uncertainty=new_uncertainty,
        )._carry(self.aspects)

    def __repr__(self):
        # Build the repr from optional parts so each metadata channel
        # (uncertainty, kind, and — forthcoming — aspects) can be added
        # or removed without restructuring the others. Channel layout:
        #
        #     <{q} [± {u}] [{shorthand}] [[kind_name]] [#aspect ...]>
        #
        # Aspects will append `#name` tokens once they become a Number
        # field; the current scaffold already accommodates that shape.
        parts: list[str] = [str(self.quantity)]
        if self.uncertainty is not None:
            parts += ["±", str(self.uncertainty)]
        sh = self.unit.shorthand
        if sh and sh != "1":
            parts.append(sh)
        if self.kind is not None:
            parts.append(f"[{self.kind.name}]")
        for _name in sorted(a.name for a in self.aspects):
            parts.append(f"#{_name}")
        return f"<{' '.join(parts)}>"


class Ratio:
    """
    Represents a **ratio of two Numbers**, preserving their unit semantics.

    Useful for expressing physical relationships like efficiency, density,
    or dimensionless comparisons:

        >>> ratio = Ratio(length, time)
        >>> ratio.evaluate()
        <2.5 m/s>
    """
    def __init__(self, numerator: Number = None, denominator: Number = None):
        self.numerator = numerator if numerator is not None else Number()
        self.denominator = denominator if denominator is not None else Number()

    def reciprocal(self) -> 'Ratio':
        return Ratio(numerator=self.denominator, denominator=self.numerator)

    def evaluate(self) -> "Number":
        """Evaluate the ratio to a Number.

        Uses Exponent-derived arithmetic for scale handling:
        - If the result is dimensionless (units cancel), scales are folded
          into the magnitude using _canonical_magnitude.
        - If the result is dimensionful, raw quantities are divided and
          unit scales are preserved symbolically.

        This matches the behavior of Number.__truediv__ for consistency.
        """
        # Symbolic quotient in the unit algebra
        unit = self.numerator.unit / self.denominator.unit

        # Dimensionless result: fold all scale factors into magnitude
        result_aspects = self.numerator._resolve_mul_aspects(
            self.denominator, op="Dividing")
        if not unit.dimension:
            num = self.numerator._canonical_magnitude
            den = self.denominator._canonical_magnitude
            return Number(quantity=num / den,
                          unit=UnitProduct({}))._carry(result_aspects)

        # Dimensionful result: preserve user's chosen scales symbolically
        numeric = self.numerator.quantity / self.denominator.quantity
        return Number(quantity=numeric, unit=unit)._carry(result_aspects)

    def __mul__(self, another_ratio: 'Ratio') -> 'Ratio':
        if self.numerator.unit == another_ratio.denominator.unit:
            factor = self.numerator / another_ratio.denominator
            numerator, denominator = factor * another_ratio.numerator, self.denominator
        elif self.denominator.unit == another_ratio.numerator.unit:
            factor = another_ratio.numerator / self.denominator
            numerator, denominator = factor * self.numerator, another_ratio.denominator
        else:
            factor = Number()
            another_number = another_ratio.evaluate()
            numerator, denominator = self.numerator * another_number, self.denominator
        return Ratio(numerator=numerator, denominator=denominator)

    def __truediv__(self, another_ratio: 'Ratio') -> 'Ratio':
        return Ratio(
            numerator=self.numerator * another_ratio.denominator,
            denominator=self.denominator * another_ratio.numerator,
        )

    def __eq__(self, another_ratio: 'Ratio') -> bool:
        if isinstance(another_ratio, Ratio):
            return self.evaluate() == another_ratio.evaluate()
        elif isinstance(another_ratio, Number):
            return self.evaluate() == another_ratio
        else:
            raise ValueError(f'"{another_ratio}" is not a Ratio or Number. Comparison not possible.')

    def __repr__(self):
        return f'{self.evaluate()}' if self.numerator == self.denominator else f'{self.numerator} / {self.denominator}'


# =====================================================================
# NumberArray (soft numpy dependency)
# =====================================================================

# Module-level cache for scale factors: (src_unit, dst_unit) -> factor
_scale_factor_cache: dict[tuple, float] = {}

# Module-level cache for unit multiplication: (unit_a, unit_b) -> result_unit
_unit_mul_cache: dict[tuple, 'UnitProduct'] = {}

# Module-level cache for unit division: (unit_a, unit_b) -> result_unit
_unit_div_cache: dict[tuple, 'UnitProduct'] = {}


def _require_numpy() -> None:
    """Raise ImportError if numpy is not available."""
    if _get_numpy() is None:
        raise ImportError(
            "NumPy is required for NumberArray. "
            "Install with: pip install ucon[numpy]"
        )


class NumberArray:
    """
    A collection of quantities with a shared unit.

    Combines a numpy array of magnitudes with a unit, enabling vectorized
    arithmetic and conversion.

    Parameters
    ----------
    quantities : array-like
        The numeric values (will be converted to numpy array).
    unit : Unit or UnitProduct, optional
        The unit for all quantities. Defaults to dimensionless.
    uncertainty : float or array-like, optional
        Uncertainty value(s). If scalar, applies uniformly to all elements.
        If array-like, must match the shape of quantities.

    Examples
    --------
    >>> from ucon import units
    >>> from ucon.numpy import NumberArray

    Create from list:

    >>> heights = NumberArray([1.7, 1.8, 1.9], unit=units.meter)
    >>> len(heights)
    3

    Vectorized conversion:

    >>> heights_ft = heights.to(units.foot)
    >>> heights_ft[0].quantity  # doctest: +ELLIPSIS
    5.577...

    With uniform uncertainty:

    >>> temps = NumberArray([20, 21, 22], unit=units.celsius, uncertainty=0.5)

    With per-element uncertainty:

    >>> measurements = NumberArray([1.0, 2.0, 3.0], unit=units.meter,
    ...                            uncertainty=[0.01, 0.02, 0.015])
    """

    __slots__ = ('_quantities', '_unit', '_uncertainty')

    def __init__(
        self,
        quantities: 'ArrayLike',
        unit: Union[Unit, UnitProduct, None] = None,
        uncertainty: Union[float, 'ArrayLike', None] = None,
    ):
        _require_numpy()

        self._quantities: NDArray[np.floating] = _np.asarray(quantities, dtype=float)
        self._unit = unit if unit is not None else UnitProduct({})

        if uncertainty is not None:
            if isinstance(uncertainty, (int, float)):
                self._uncertainty: Union[float, NDArray[np.floating], None] = float(uncertainty)
            else:
                self._uncertainty = _np.asarray(uncertainty, dtype=float)
                if self._uncertainty.shape != self._quantities.shape:
                    raise ValueError(
                        f"Uncertainty shape {self._uncertainty.shape} does not match "
                        f"quantities shape {self._quantities.shape}"
                    )
        else:
            self._uncertainty = None

    @property
    def quantities(self) -> 'NDArray[np.floating]':
        """The array of numeric values."""
        return self._quantities

    @property
    def unit(self) -> Union[Unit, UnitProduct]:
        """The unit shared by all quantities."""
        return self._unit

    @property
    def uncertainty(self) -> Union[float, 'NDArray[np.floating]', None]:
        """The uncertainty (scalar or per-element array)."""
        return self._uncertainty

    def __len__(self) -> int:
        """Return the number of elements."""
        return len(self._quantities)

    @property
    def shape(self) -> tuple:
        """Shape of the quantities array."""
        return self._quantities.shape

    @property
    def ndim(self) -> int:
        """Number of dimensions."""
        return self._quantities.ndim

    @property
    def dtype(self) -> 'np.dtype':
        """Data type of the quantities array."""
        return self._quantities.dtype

    @property
    def dimension(self):
        """The physical dimension of the quantities."""
        if hasattr(self._unit, 'dimension'):
            return self._unit.dimension
        return None

    def __getitem__(self, key) -> Union[Number, 'NumberArray']:
        """Index or slice the array.

        Returns Number for scalar index, NumberArray for slice.
        """
        q = self._quantities[key]

        # Determine uncertainty for the slice
        if self._uncertainty is None:
            unc = None
        elif isinstance(self._uncertainty, float):
            unc = self._uncertainty
        else:
            unc = self._uncertainty[key]

        # Return Number for scalar index, NumberArray for slice
        if _np.ndim(q) == 0:
            unc_val = float(unc) if unc is not None and not isinstance(unc, float) else unc
            return Number(quantity=float(q), unit=self._unit, uncertainty=unc_val)
        else:
            return NumberArray(quantities=q, unit=self._unit, uncertainty=unc)

    def __iter__(self) -> Iterator[Number]:
        """Iterate as Number instances."""
        for i in range(len(self)):
            yield self[i]  # type: ignore

    def __repr__(self) -> str:
        """String representation with truncation for large arrays."""
        # Format quantities with truncation for large arrays
        if len(self._quantities) <= 6:
            q_str = _np.array2string(
                self._quantities,
                separator=', ',
                precision=4,
                suppress_small=True,
            )
        else:
            # Show first 3 and last 3
            head = ', '.join(f'{x:.4g}' for x in self._quantities[:3])
            tail = ', '.join(f'{x:.4g}' for x in self._quantities[-3:])
            q_str = f'[{head}, ..., {tail}]'

        # Format unit
        unit_str = self._format_unit()

        # Format uncertainty
        if self._uncertainty is None:
            return f'<{q_str} {unit_str}>'
        elif isinstance(self._uncertainty, float):
            return f'<{q_str} \u00b1 {self._uncertainty:.4g} {unit_str}>'
        else:
            # Per-element uncertainty - show shape indicator
            return f'<{q_str} \u00b1 [...] {unit_str}>'

    def _format_unit(self) -> str:
        """Format the unit for display."""
        if hasattr(self._unit, 'shorthand') and self._unit.shorthand:
            return self._unit.shorthand
        elif hasattr(self._unit, 'name'):
            return self._unit.name
        else:
            return str(self._unit)

    # -------------------------------------------------------------------------
    # Arithmetic Operations
    # -------------------------------------------------------------------------

    def __mul__(self, other) -> 'NumberArray':
        """Multiply by scalar, Number, or NumberArray."""
        if isinstance(other, (int, float)):
            new_unc = None
            if self._uncertainty is not None:
                new_unc = self._uncertainty * abs(other)
            return NumberArray(
                quantities=self._quantities * other,
                unit=self._unit,
                uncertainty=new_unc,
            )

        if isinstance(other, Number):
            result_q = self._quantities * other.quantity
            result_unit = self._unit * other.unit

            new_unc = self._propagate_mul_uncertainty(
                self._quantities, self._uncertainty,
                other.quantity, other.uncertainty
            )
            return NumberArray(quantities=result_q, unit=result_unit, uncertainty=new_unc)

        if isinstance(other, NumberArray):
            # Allow numpy broadcasting - shapes must be broadcast-compatible
            try:
                result_q = self._quantities * other._quantities
            except ValueError as e:
                raise ValueError(
                    f"Shapes {self.shape} and {other.shape} are not broadcast-compatible"
                ) from e

            # Cache unit multiplication (expensive due to UnitProduct.__init__)
            unit_key = (self._unit, other._unit)
            if unit_key in _unit_mul_cache:
                result_unit = _unit_mul_cache[unit_key]
            else:
                result_unit = self._unit * other._unit
                _unit_mul_cache[unit_key] = result_unit

            new_unc = self._propagate_mul_uncertainty(
                self._quantities, self._uncertainty,
                other._quantities, other._uncertainty
            )
            return NumberArray(quantities=result_q, unit=result_unit, uncertainty=new_unc)

        return NotImplemented

    def __rmul__(self, other) -> 'NumberArray':
        """Right multiplication."""
        return self.__mul__(other)

    def __truediv__(self, other) -> 'NumberArray':
        """Divide by scalar, Number, or NumberArray."""
        if isinstance(other, (int, float)):
            new_unc = None
            if self._uncertainty is not None:
                new_unc = self._uncertainty / abs(other)
            return NumberArray(
                quantities=self._quantities / other,
                unit=self._unit,
                uncertainty=new_unc,
            )

        if isinstance(other, Number):
            result_q = self._quantities / other.quantity
            result_unit = self._unit / other.unit

            new_unc = self._propagate_div_uncertainty(
                self._quantities, self._uncertainty,
                other.quantity, other.uncertainty
            )
            return NumberArray(quantities=result_q, unit=result_unit, uncertainty=new_unc)

        if isinstance(other, NumberArray):
            # Allow numpy broadcasting - shapes must be broadcast-compatible
            try:
                result_q = self._quantities / other._quantities
            except ValueError as e:
                raise ValueError(
                    f"Shapes {self.shape} and {other.shape} are not broadcast-compatible"
                ) from e

            # Cache unit division (expensive due to UnitProduct.__init__)
            unit_key = (self._unit, other._unit)
            if unit_key in _unit_div_cache:
                result_unit = _unit_div_cache[unit_key]
            else:
                result_unit = self._unit / other._unit
                _unit_div_cache[unit_key] = result_unit

            new_unc = self._propagate_div_uncertainty(
                self._quantities, self._uncertainty,
                other._quantities, other._uncertainty
            )
            return NumberArray(quantities=result_q, unit=result_unit, uncertainty=new_unc)

        return NotImplemented

    def __rtruediv__(self, other) -> 'NumberArray':
        """Right division (other / self)."""
        if isinstance(other, (int, float)):
            result_q = other / self._quantities

            new_unc = None
            if self._uncertainty is not None:
                # For c = a/x, δc = |c| * |δx/x|
                rel_unc = _np.where(
                    self._quantities != 0,
                    _np.abs(self._uncertainty / self._quantities),
                    0
                )
                new_unc = _np.abs(result_q) * rel_unc

            # Unit is 1/self.unit
            inv_unit = UnitProduct({}) / self._unit
            return NumberArray(quantities=result_q, unit=inv_unit, uncertainty=new_unc)

        return NotImplemented

    def __add__(self, other) -> 'NumberArray':
        """Add NumberArray or Number (same unit required)."""
        if isinstance(other, Number):
            self._check_same_unit(other.unit)
            result_q = self._quantities + other.quantity
            new_unc = self._propagate_add_uncertainty(
                self._uncertainty, other.uncertainty
            )
            return NumberArray(quantities=result_q, unit=self._unit, uncertainty=new_unc)

        if isinstance(other, NumberArray):
            self._check_same_unit(other._unit)
            # Allow numpy broadcasting - shapes must be broadcast-compatible
            try:
                result_q = self._quantities + other._quantities
            except ValueError as e:
                raise ValueError(
                    f"Shapes {self.shape} and {other.shape} are not broadcast-compatible"
                ) from e

            new_unc = self._propagate_add_uncertainty(
                self._uncertainty, other._uncertainty
            )
            return NumberArray(quantities=result_q, unit=self._unit, uncertainty=new_unc)

        return NotImplemented

    def __radd__(self, other) -> 'NumberArray':
        """Right addition."""
        return self.__add__(other)

    def __sub__(self, other) -> 'NumberArray':
        """Subtract NumberArray or Number (same unit required)."""
        if isinstance(other, Number):
            self._check_same_unit(other.unit)
            result_q = self._quantities - other.quantity
            new_unc = self._propagate_add_uncertainty(
                self._uncertainty, other.uncertainty
            )
            return NumberArray(quantities=result_q, unit=self._unit, uncertainty=new_unc)

        if isinstance(other, NumberArray):
            self._check_same_unit(other._unit)
            # Allow numpy broadcasting - shapes must be broadcast-compatible
            try:
                result_q = self._quantities - other._quantities
            except ValueError as e:
                raise ValueError(
                    f"Shapes {self.shape} and {other.shape} are not broadcast-compatible"
                ) from e

            new_unc = self._propagate_add_uncertainty(
                self._uncertainty, other._uncertainty
            )
            return NumberArray(quantities=result_q, unit=self._unit, uncertainty=new_unc)

        return NotImplemented

    def __rsub__(self, other) -> 'NumberArray':
        """Right subtraction (other - self)."""
        if isinstance(other, Number):
            self._check_same_unit(other.unit)
            result_q = other.quantity - self._quantities
            new_unc = self._propagate_add_uncertainty(
                other.uncertainty, self._uncertainty
            )
            return NumberArray(quantities=result_q, unit=self._unit, uncertainty=new_unc)

        return NotImplemented

    def __neg__(self) -> 'NumberArray':
        """Negation."""
        return NumberArray(
            quantities=-self._quantities,
            unit=self._unit,
            uncertainty=self._uncertainty,
        )

    def __pos__(self) -> 'NumberArray':
        """Unary positive (returns copy)."""
        return NumberArray(
            quantities=self._quantities.copy(),
            unit=self._unit,
            uncertainty=self._uncertainty if isinstance(self._uncertainty, float)
                        else self._uncertainty.copy() if self._uncertainty is not None
                        else None,
        )

    def __abs__(self) -> 'NumberArray':
        """Absolute value."""
        return NumberArray(
            quantities=_np.abs(self._quantities),
            unit=self._unit,
            uncertainty=self._uncertainty,
        )

    # -------------------------------------------------------------------------
    # Comparison Operators
    # -------------------------------------------------------------------------

    def __eq__(self, other) -> 'NDArray[np.bool_]':
        """Element-wise equality comparison. Returns boolean array."""
        if isinstance(other, NumberArray):
            self._check_same_unit(other._unit)
            return self._quantities == other._quantities
        if isinstance(other, Number):
            self._check_same_unit(other.unit)
            return self._quantities == other.quantity
        if isinstance(other, (int, float)):
            return self._quantities == other
        return NotImplemented

    def __ne__(self, other) -> 'NDArray[np.bool_]':
        """Element-wise inequality comparison. Returns boolean array."""
        if isinstance(other, NumberArray):
            self._check_same_unit(other._unit)
            return self._quantities != other._quantities
        if isinstance(other, Number):
            self._check_same_unit(other.unit)
            return self._quantities != other.quantity
        if isinstance(other, (int, float)):
            return self._quantities != other
        return NotImplemented

    def __lt__(self, other) -> 'NDArray[np.bool_]':
        """Element-wise less-than comparison. Returns boolean array."""
        if isinstance(other, NumberArray):
            self._check_same_unit(other._unit)
            return self._quantities < other._quantities
        if isinstance(other, Number):
            self._check_same_unit(other.unit)
            return self._quantities < other.quantity
        if isinstance(other, (int, float)):
            return self._quantities < other
        return NotImplemented

    def __le__(self, other) -> 'NDArray[np.bool_]':
        """Element-wise less-than-or-equal comparison. Returns boolean array."""
        if isinstance(other, NumberArray):
            self._check_same_unit(other._unit)
            return self._quantities <= other._quantities
        if isinstance(other, Number):
            self._check_same_unit(other.unit)
            return self._quantities <= other.quantity
        if isinstance(other, (int, float)):
            return self._quantities <= other
        return NotImplemented

    def __gt__(self, other) -> 'NDArray[np.bool_]':
        """Element-wise greater-than comparison. Returns boolean array."""
        if isinstance(other, NumberArray):
            self._check_same_unit(other._unit)
            return self._quantities > other._quantities
        if isinstance(other, Number):
            self._check_same_unit(other.unit)
            return self._quantities > other.quantity
        if isinstance(other, (int, float)):
            return self._quantities > other
        return NotImplemented

    def __ge__(self, other) -> 'NDArray[np.bool_]':
        """Element-wise greater-than-or-equal comparison. Returns boolean array."""
        if isinstance(other, NumberArray):
            self._check_same_unit(other._unit)
            return self._quantities >= other._quantities
        if isinstance(other, Number):
            self._check_same_unit(other.unit)
            return self._quantities >= other.quantity
        if isinstance(other, (int, float)):
            return self._quantities >= other
        return NotImplemented

    def _check_same_unit(self, other_unit) -> None:
        """Raise ValueError if units don't match for addition/subtraction."""
        if self._unit != other_unit:
            raise ValueError(
                f"Cannot add/subtract quantities with different units: "
                f"{self._format_unit()} vs {other_unit}"
            )

    def _propagate_mul_uncertainty(
        self,
        a: 'NDArray',
        ua: Union[float, 'NDArray', None],
        b: Union[float, 'NDArray'],
        ub: Union[float, None],
    ) -> Union[float, 'NDArray', None]:
        """Propagate uncertainty through multiplication."""
        if ua is None and ub is None:
            return None

        # Convert to arrays for uniform handling
        a_arr = _np.asarray(a)
        b_arr = _np.asarray(b)

        # Relative uncertainties
        if ua is not None:
            rel_a = _np.where(a_arr != 0, _np.abs(ua) / _np.abs(a_arr), 0.0)
        else:
            rel_a = _np.zeros_like(a_arr)

        if ub is not None:
            rel_b = _np.where(b_arr != 0, _np.abs(ub) / _np.abs(b_arr), 0.0)
        else:
            rel_b = _np.zeros_like(b_arr)

        rel_c = _np.sqrt(rel_a**2 + rel_b**2)
        result = _np.abs(a_arr * b_arr) * rel_c

        # Return scalar if result is uniform and both inputs were scalar uncertainty
        if isinstance(ua, (float, type(None))) and isinstance(ub, (float, type(None))):
            if result.size == 1:
                return float(result.flat[0])
            if _np.allclose(result, result.flat[0]):
                return float(result.flat[0])

        return result

    def _propagate_div_uncertainty(
        self,
        a: 'NDArray',
        ua: Union[float, 'NDArray', None],
        b: Union[float, 'NDArray'],
        ub: Union[float, None],
    ) -> Union[float, 'NDArray', None]:
        """Propagate uncertainty through division (same as multiplication)."""
        return self._propagate_mul_uncertainty(a, ua, b, ub)

    def _propagate_add_uncertainty(
        self,
        ua: Union[float, 'NDArray', None],
        ub: Union[float, 'NDArray', None],
    ) -> Union[float, 'NDArray', None]:
        """Propagate uncertainty through addition/subtraction."""
        if ua is None and ub is None:
            return None

        if ua is None:
            return ub
        if ub is None:
            return ua

        # Quadrature addition
        result = _np.sqrt(_np.asarray(ua)**2 + _np.asarray(ub)**2)

        # Return scalar if both inputs were scalar
        if isinstance(ua, float) and isinstance(ub, float):
            return float(result)

        return result

    # -------------------------------------------------------------------------
    # Conversion
    # -------------------------------------------------------------------------

    def to(self, target: Union[Unit, UnitProduct], graph=None) -> 'NumberArray':
        """Convert all quantities to a different unit.

        Parameters
        ----------
        target : Unit or UnitProduct
            The target unit to convert to.
        graph : ConversionGraph, optional
            The conversion graph to use. Defaults to the global default graph.

        Returns
        -------
        NumberArray
            A new NumberArray with converted quantities.

        Examples
        --------
        >>> from ucon import units
        >>> heights = NumberArray([1, 2, 3], unit=units.meter)
        >>> heights_ft = heights.to(units.foot)
        """
        # Check scale factor cache first
        cache_key = (self._unit, target)
        if cache_key in _scale_factor_cache:
            factor = _scale_factor_cache[cache_key]
            new_unc = None
            if self._uncertainty is not None:
                new_unc = self._uncertainty * abs(factor)
            return NumberArray(
                quantities=self._quantities * factor,
                unit=target,
                uncertainty=new_unc,
            )

        # Normalize to UnitProduct
        src = self._unit if isinstance(self._unit, UnitProduct) else UnitProduct.from_unit(self._unit)
        dst = target if isinstance(target, UnitProduct) else UnitProduct.from_unit(target)

        # Scale-only conversion (no graph needed)
        if self._is_scale_only_conversion(src, dst):
            factor = src.fold_scale() / dst.fold_scale()
            _scale_factor_cache[cache_key] = factor  # Cache it
            new_unc = None
            if self._uncertainty is not None:
                new_unc = self._uncertainty * abs(factor)
            return NumberArray(
                quantities=self._quantities * factor,
                unit=target,
                uncertainty=new_unc,
            )

        # Graph-based conversion
        if graph is None:
            graph = _parsing_graph.get()
            if graph is None:
                ctx = _sys_active_var.get()
                if ctx is None:
                    raise RuntimeError(
                        "No active UnitSystem. This usually means NumberArray.to() "
                        "was called before 'import ucon' completed."
                    )
                graph = ctx.system.conversion_graph

        # Strict source-unit resolution: mirror of Number.to.
        _ctx = _sys_active_var.get()
        if _ctx is not None and _ctx.strict and not graph.contains_unit_by_identity(src):
            raise UnitDefinitionMismatch(src, graph=graph)

        conversion_map = graph.convert(src=src, dst=dst)

        # Apply map to array
        converted = conversion_map(self._quantities)

        # Propagate uncertainty through conversion
        new_unc = None
        if self._uncertainty is not None:
            derivative = _np.abs(conversion_map.derivative(self._quantities))
            new_unc = derivative * self._uncertainty

        return NumberArray(quantities=converted, unit=target, uncertainty=new_unc)

    def _is_scale_only_conversion(self, src: UnitProduct, dst: UnitProduct) -> bool:
        """Check if conversion is just a scale change (same base units)."""
        if len(src.factors) != len(dst.factors):
            return False

        src_by_dim = {}
        dst_by_dim = {}
        for f, exp in src.factors.items():
            src_by_dim[f.unit.dimension] = (f.unit, exp)
        for f, exp in dst.factors.items():
            dst_by_dim[f.unit.dimension] = (f.unit, exp)

        if src_by_dim.keys() != dst_by_dim.keys():
            return False

        for dim in src_by_dim:
            src_unit, src_exp = src_by_dim[dim]
            dst_unit, dst_exp = dst_by_dim[dim]
            if src_unit != dst_unit or abs(src_exp - dst_exp) > 1e-12:
                return False

        return True

    # -------------------------------------------------------------------------
    # NumPy Integration
    # -------------------------------------------------------------------------

    def __array__(self, dtype=None) -> 'NDArray':
        """Support np.asarray(number_array)."""
        if dtype is None:
            return self._quantities
        return self._quantities.astype(dtype)

    def sum(self) -> Number:
        """Sum all quantities."""
        total = float(_np.sum(self._quantities))

        # Uncertainty propagation for sum
        unc = None
        if self._uncertainty is not None:
            if isinstance(self._uncertainty, float):
                # Uniform uncertainty: σ_sum = σ * sqrt(n)
                unc = self._uncertainty * math.sqrt(len(self))
            else:
                # Per-element: σ_sum = sqrt(Σσᵢ²)
                unc = float(_np.sqrt(_np.sum(self._uncertainty**2)))

        return Number(quantity=total, unit=self._unit, uncertainty=unc)

    def mean(self) -> Number:
        """Compute the mean."""
        avg = float(_np.mean(self._quantities))

        # Uncertainty propagation for mean
        unc = None
        if self._uncertainty is not None:
            if isinstance(self._uncertainty, float):
                # Uniform uncertainty: σ_mean = σ / sqrt(n)
                unc = self._uncertainty / math.sqrt(len(self))
            else:
                # Per-element: σ_mean = sqrt(Σσᵢ²) / n
                unc = float(_np.sqrt(_np.sum(self._uncertainty**2)) / len(self))

        return Number(quantity=avg, unit=self._unit, uncertainty=unc)

    def std(self, ddof: int = 0) -> Number:
        """Compute the standard deviation."""
        s = float(_np.std(self._quantities, ddof=ddof))
        return Number(quantity=s, unit=self._unit, uncertainty=None)

    def min(self) -> Number:
        """Return the minimum value."""
        idx = _np.argmin(self._quantities)
        return self[idx]  # type: ignore

    def max(self) -> Number:
        """Return the maximum value."""
        idx = _np.argmax(self._quantities)
        return self[idx]  # type: ignore
