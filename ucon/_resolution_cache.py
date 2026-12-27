# © 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
# See the LICENSE file for details.

"""
ucon._resolution_cache
======================

Per-instance memo for unit-string resolution and the accessor that
routes through the active UnitSystem.

This module imports only :mod:`ucon._active`, placing it at Layer 0/1
in the import DAG alongside :mod:`ucon._algebra_cache` — below
:mod:`ucon.resolver`, which owns the parsing it memoizes.

It lives at the package root for the same reason
:mod:`ucon._algebra_cache` does: so a low-level consumer can import it
without executing ``ucon.system/__init__.py`` and closing a cycle back
through ``resolver`` → ``core``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from ucon._active import _active


@dataclass
class ResolutionCache:
    """Per-instance memo for ``parse_unit`` results.

    Holds two sub-caches, both keyed by the raw input string — never a
    normalized form, because resolution is case-sensitive (``"fT"`` is
    femto-tesla and ``"ft"`` is foot):

    - ``plain``: results of ``parse_unit(name)``, which consults the
      module-level registries only.
    - ``scoped``: results of ``parse_unit(name, system=owner)``, which
      consults ``owner.units`` first and so may answer differently.

    The two are kept apart rather than merged under a compound key so
    that a hit stays a single string-keyed dict lookup.

    ``graph`` records the parsing graph the entries were resolved under.
    A graph-local registry shadows the globals, so entries resolved under
    one graph cannot answer for another; :meth:`retarget` discards them on
    the identity mismatch. Identity is the only usable test — ``Graph``
    defines ``__eq__`` and thereby nulls ``__hash__``, so a graph cannot
    key a dict.

    Owned by each :class:`~ucon.system.UnitSystem` instance.
    """

    plain: Dict[str, Any] = field(default_factory=dict)
    scoped: Dict[str, Any] = field(default_factory=dict)
    graph: Any = None

    def clear(self) -> None:
        """Empty both sub-caches, leaving the recorded graph in place."""
        self.plain.clear()
        self.scoped.clear()

    def retarget(self, graph: Any) -> None:
        """Point the cache at ``graph``, discarding entries from another.

        Callers test ``graph is not cache.graph`` inline and call this
        only on the mismatch, so the common case costs an identity
        comparison.
        """
        self.plain.clear()
        self.scoped.clear()
        self.graph = graph


def _get_active_resolution_cache() -> Optional[ResolutionCache]:
    """Return the resolution cache ``parse_unit`` should use now, if any.

    Routes through the active :class:`UnitSystem`'s per-instance cache
    via the :class:`~ucon.system.ActiveContext` pushed by :func:`use`.

    During bootstrap (before eager init completes) no active context
    exists and ``None`` is returned, so resolution runs uncached. This
    diverges from :func:`~ucon._algebra_cache._get_active_cache`, which
    hands back a throwaway cache instead: resolution is called often
    enough during graph construction that allocating a discarded cache
    per call would cost more than the bootstrap parses it cannot help.
    """
    ctx = _active.get()
    if ctx is None:
        return None
    return ctx.system._resolution_cache


__all__ = ['ResolutionCache', '_get_active_resolution_cache']
