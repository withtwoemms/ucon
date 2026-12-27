#!/usr/bin/env python3
"""Comparative benchmarks: ucon against pint and astropy on identical operations.

Companion to ``array_operations.py``, which measures ucon's array paths in
isolation, and to ``regression.py``, which measures ucon against another
revision of ucon. This harness exists to keep competitive performance claims
reproducible outside the session that made them, and to encode the measurement
hazards that produced three retracted figures while characterizing v2.4.6:

1.  **Allocate arrays last.** Creating the million-element arrays before the
    scalar timings inflated ucon's scalar conversion from 5.3 to 11.2 us. The
    array rows therefore run after every scalar row.
2.  **Compare resolved handles, not strings.** ``Number(1.0, meter)`` takes an
    already-resolved unit while ``Q(1.0, 'm')`` parses; comparing them measures
    ucon's parser against pint's constructor. Construction and conversion rows
    use ``ureg.meter`` / ``au.m``, and string resolution gets its own rows.
3.  **Label parse timings warm.** All three memoize to differing degrees since
    ucon#410, so repeating one string compares three cache hits — and before
    #410 it compared a pint cache hit against a cold ucon parse, which is how
    the deficit was found. Either way the figure means nothing unless it says
    which it is. ``regression.py``'s ``resolve.cold-compound`` case drops
    ucon's memo per call to keep the parser itself measurable.
4.  **Enable astropy's imperial namespace.** ``ft`` and ``mi`` are absent from
    the default parsing namespace, which otherwise reads as "astropy cannot do
    this" rather than "astropy keeps it elsewhere".

Not run in CI. It is a soft record, not a gate: these are wall-clock figures
and will drift with machine and interpreter.

Usage::

    python benchmarks/comparative.py
    python benchmarks/comparative.py --array-size 1000000 --repeat 7
"""

from __future__ import annotations

import argparse
import sys
import timeit
from typing import Callable

_MISSING = object()


def _time_us(stmt: Callable[[], object], number: int, repeat: int) -> float | None:
    """Best-of-`repeat` mean, in microseconds, or None if the call fails.

    The minimum is used rather than the mean because the quantity of interest
    is the cost of the work, and every perturbation in a timing run adds.
    """
    try:
        stmt()
    except Exception:
        return None
    timings = timeit.repeat(stmt, number=number, repeat=repeat)
    return min(timings) / number * 1e6


def _row(label: str, impls: dict[str, Callable[[], object] | None],
         number: int, repeat: int) -> None:
    cells, values = [], []
    for name in ("ucon", "pint", "astropy"):
        fn = impls.get(name)
        us = _time_us(fn, number, repeat) if fn is not None else None
        values.append(us)
        cells.append(f"{us:12.3f}" if us is not None else f"{'n/a':>12}")
    present = [v for v in values if v is not None]
    best = min(present) if present else None
    marks = "".join("  <" if v is not None and v == best else "   " for v in values)
    print(f"{label:<38}{''.join(cells)}{marks}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--array-size", type=int, default=1_000_000)
    ap.add_argument("--repeat", type=int, default=7)
    args = ap.parse_args()

    from ucon.core._types import Number, NumberArray, UnitProduct
    from ucon.resolver import parse_unit
    from ucon.units import foot, hour, meter, mile, second

    try:
        import pint
    except ImportError:
        pint = None
    try:
        from astropy import units as au
        au.imperial.enable()   # ft / mi are not in the default parsing namespace
    except ImportError:
        au = None
    try:
        import numpy as np
    except ImportError:
        np = None

    print("versions: ucon (local)", end="")
    if pint is not None:
        print(f", pint {pint.__version__}", end="")
    if au is not None:
        import astropy
        print(f", astropy {astropy.__version__}", end="")
    if np is not None:
        print(f", numpy {np.__version__}", end="")
    print("\n")

    # --- resolved handles, so construction is not a parse in disguise ---
    u_mps = UnitProduct({meter: 1.0, second: -1.0})
    u_mph = UnitProduct({mile: 1.0, hour: -1.0})
    un, unc = Number(1.0, meter), Number(1.0, u_mps)

    if pint is not None:
        ureg = pint.UnitRegistry()
        Q = ureg.Quantity
        p_m, p_ft = ureg.meter, ureg.foot
        p_mps, p_mph = ureg.meter / ureg.second, ureg.mile / ureg.hour
        pn, pnc = Q(1.0, p_m), Q(1.0, p_mps)

    if au is not None:
        a_m, a_ft = au.m, au.imperial.ft
        a_mps, a_mph = au.m / au.s, au.imperial.mi / au.h
        an, anc = 1.0 * a_m, 1.0 * a_mps

    def impls(u, p, a):
        return {
            "ucon": u,
            "pint": p if pint is not None else None,
            "astropy": a if au is not None else None,
        }

    print(f"{'operation (us)':<38}{'ucon':>12}{'pint':>12}{'astropy':>12}")
    print("-" * 92)
    _row("construct from resolved unit", impls(
        lambda: Number(1.0, meter),
        lambda: Q(1.0, p_m) if pint else None,
        lambda: 1.0 * a_m if au else None,
    ), 20000, args.repeat)
    _row("scalar convert (resolved units)", impls(
        lambda: un.to(foot),
        lambda: pn.to(p_ft) if pint else None,
        lambda: an.to(a_ft) if au else None,
    ), 20000, args.repeat)
    _row("compound convert (resolved units)", impls(
        lambda: unc.to(u_mph),
        lambda: pnc.to(p_mph) if pint else None,
        lambda: anc.to(a_mph) if au else None,
    ), 5000, args.repeat)

    print()
    print("resolution below is WARM REPEAT of one string: all three memoize")
    print("to differing degrees (ucon since #410), so these are cache hits.")
    for expr, u_s, p_s, a_s, n in (
        ("ft", "ft", "ft", "ft", 5000),
        ("m/s", "m/s", "m/s", "m/s", 2000),
        ("kg*m/s^2", "kg*m/s^2", "kg*m/s**2", "kg*m/s2", 1000),
    ):
        _row(f"resolve {expr!r:<18} (warm)", impls(
            lambda s=u_s: parse_unit(s),
            (lambda s=p_s: ureg.parse_units(s)) if pint else None,
            (lambda s=a_s: au.Unit(s)) if au else None,
        ), n, args.repeat)

    print()
    _row("scalar convert via string", impls(
        lambda: un.to("ft"),
        lambda: pn.to("ft") if pint else None,
        lambda: an.to(au.Unit("ft")) if au else None,
    ), 2000, args.repeat)

    # --- arrays LAST: their allocation perturbs the scalar rows above ---
    if np is None:
        print("\nNumPy not installed, skipping array benchmarks.")
        return 0

    n = args.array_size
    base = np.arange(n, dtype=float)
    u_arr = NumberArray(base.copy(), meter)
    p_arr = Q(base.copy(), p_m) if pint is not None else None
    a_arr = base.copy() * a_m if au is not None else None
    raw = base.copy()

    print()
    _row(f"array convert, N={n:,}", impls(
        lambda: u_arr.to(foot),
        (lambda: p_arr.to(p_ft)) if pint else None,
        (lambda: a_arr.to(a_ft)) if au else None,
    ), 20, args.repeat)
    floor = _time_us(lambda: raw * 3.28084, 20, args.repeat)
    print(f"{'  raw numpy floor (arr * 3.28084)':<38}{floor:12.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
