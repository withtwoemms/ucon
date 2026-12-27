#!/usr/bin/env python3
"""Regression benchmarks: ucon against ucon, one revision versus another.

Third of three harnesses. ``array_operations.py`` measures ucon's array paths
in isolation and ``comparative.py`` measures ucon against pint and astropy;
this one answers the question every performance issue actually asks — *is this
branch faster than ``main`` on this path, and by how much?*

Run it bare to measure the working tree, or with ``--ref`` to measure the
working tree against another revision:

    python benchmarks/regression.py
    python benchmarks/regression.py --ref main
    python benchmarks/regression.py --ref main --group resolution

Three measurement hazards are encoded here rather than left to be remembered.
Each produced a wrong figure that was published before being caught.

1.  **A ``git worktree`` arm measures the wrong code.** The editable install
    registers a meta-path finder that resolves ``ucon`` ahead of
    ``sys.path[0]``, so a worktree arm imports the *main repo's* modules and
    the A/B silently compares a branch against itself. ``PYTHONPATH`` loses to
    the finder for the same reason. ``--ref`` therefore swaps ``ucon/`` in
    place with ``git checkout <ref> -- ucon/`` and restores it afterwards,
    which is the only mechanism that actually changes what gets imported.
2.  **One process per case.** A case measured in a shared process carries the
    heap and allocation history of whatever ran before it: ucon#410's control
    row — a conversion that reaches no resolver code — appeared to regress by
    up to 4x when timed last in a process whose earlier cases differed wildly
    in allocation, and was identical on both arms when timed alone. Every case
    here gets its own subprocess.
3.  **Dunder changes must be real source edits.** Monkeypatching ``__eq__``,
    ``__hash__`` or ``__init__`` replaces the C-level slot and drops the
    interpreter off its specialized path, which manufactured a ~3x slowdown in
    ucon#411 that did not exist. ``--ref`` edits source, so it does not have
    this problem; do not "simplify" it into patching.

A fourth is handled by the ``control.sorted`` case, which contains no ucon at
all and is sampled three times per arm — the control is as noisy as what it
calibrates, so one sample of it cannot separate a result from a machine that
changed speed. What it measures becomes a noise band, and a row whose factor
falls inside that band is marked ``~`` instead of being reported as a result.

Not run in CI, and not a gate. These are wall-clock figures and will drift with
machine and interpreter — the same standing as ``comparative.py``.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import timeit
from statistics import median
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent

# Shared setup for every ucon case. Imported once per subprocess, so the cost
# of importing ucon never lands inside a timed statement.
_PREAMBLE = """
import ucon
from ucon.core import Scale
from ucon.core._types import Number, UnitFactor, UnitProduct
from ucon.resolver import parse_unit
from ucon.system import active_system
from ucon.units import foot, gram, hour, meter, mile, second

_system = active_system()
_km = parse_unit('km')
_mps = parse_unit('m/s')
_ftps = parse_unit('ft/s')
_force = parse_unit('kg*m/s^2')
_mps_twin = UnitProduct({UnitFactor(meter, Scale.one): 1.0,
                         UnitFactor(second, Scale.one): -1.0})
_n_m = Number(100.0, meter)
_n_mps = Number(1.0, _mps)
_n_j = Number(1.0, parse_unit('J'))
_ev = parse_unit('eV')


def _cold(spelling):
    # Drop the memoized answer so the parser itself is measured. On a revision
    # that predates ucon#410 there is no memo and the pop is skipped, so the
    # same statement is fair on both arms.
    try:
        _system._resolution_cache.plain.pop(spelling, None)
    except AttributeError:
        pass
    return parse_unit(spelling)
"""

# The calibration case: pure CPython, no ucon, so the two arms must agree.
_CONTROL_CASE = 'control.sorted'

# (case id, group, statement, iterations). Case ids are the stable part: keep
# them when a statement has to be rewritten, so figures stay comparable across
# releases, and add a new id rather than redefining an old one when the work
# being measured changes.
_CASES: Tuple[Tuple[str, str, str, int], ...] = (
    # --- resolution (ucon#410) ---
    ('resolve.plain', 'resolution', "parse_unit('ft')", 20000),
    ('resolve.scaled', 'resolution', "parse_unit('km')", 20000),
    ('resolve.compound', 'resolution', "parse_unit('m/s')", 20000),
    ('resolve.compound-deep', 'resolution', "parse_unit('kg*m/s^2')", 10000),
    ('resolve.scoped', 'resolution', "_system.resolve_unit('m/s')", 20000),
    ('resolve.cold-compound', 'resolution', "_cold('kg*m/s^2')", 2000),

    # --- conversion ---
    ('convert.scalar', 'conversion', "_n_m.to(foot)", 20000),
    ('convert.scale-only', 'conversion', "_n_m.to(_km)", 20000),
    ('convert.string', 'conversion', "_n_m.to('ft')", 10000),
    ('convert.compound', 'conversion', "_n_mps.to(_ftps)", 5000),
    ('convert.cross-dimension', 'conversion', "_n_j.to(_ev)", 5000),

    # --- primitives the conversion paths lean on (ucon#411, #423, #425) ---
    ('eq.unit-identical', 'primitives', "meter == meter", 200000),
    ('eq.unit-distinct', 'primitives', "meter == foot", 200000),
    ('eq.product-twin', 'primitives', "_mps == _mps_twin", 50000),
    ('hash.product', 'primitives', "hash(_mps)", 200000),
    ('shorthand.product', 'primitives', "_force.shorthand", 200000),
    ('construct.number', 'primitives', "Number(1.0, meter)", 50000),

    # --- calibration: no ucon, so both arms must agree ---
    (_CONTROL_CASE, 'control', "sorted(_control_data)", 50000),
)

_CONTROL_SETUP = """
import random
_rng = random.Random(1979)
_control_data = [_rng.random() for _ in range(64)]
"""

# How much control movement this harness calls normal. A developer machine
# frequency-scales under its own load: 7-8% within an arm is routine here, so a
# tighter figure would warn on every run and stop being read. The per-row noise
# band is computed from the measured movement regardless of this threshold;
# crossing it only adds the advice to close things and re-run.
_CONTROL_TOLERANCE = 0.10


def _noise_band(uncertainty: float) -> float:
    """Return the factor distance from 1.0 that the control cannot distinguish.

    Twice the measured uncertainty, because each arm carries it: a row whose
    factor sits inside the band is reported as noise rather than as a result.
    The floor keeps a control that happened to come out steady from certifying
    a 1.01x as real.
    """
    return max(2.0 * uncertainty, 0.03)


class Reading(NamedTuple):
    """One case's best time, with how much its own samples wobbled.

    ``mad`` is the median absolute deviation across the repeats, as a fraction
    of their median. It is what lets a row be judged against its own noise
    rather than against the control's alone: a case whose repeats disagree by
    6% cannot evidence a 6% difference, however steady the control was.
    """

    us: float
    mad: float


def _case_table() -> Dict[str, Tuple[str, str, int]]:
    return {cid: (group, stmt, number) for cid, group, stmt, number in _CASES}


# ---------------------------------------------------------------------------
# Child: measure exactly one case and print it as JSON
# ---------------------------------------------------------------------------

def _measure(case_id: str, number: int, repeat: int) -> Tuple['Reading', int]:
    """Return the case's reading, and the iteration count used.

    The minimum of ``repeat`` runs rather than the mean: the quantity of
    interest is the cost of the work, and every perturbation adds to it.

    The count comes from :meth:`timeit.Timer.autorange`, floored at the case's
    declared ``number``. A hand-picked count that leaves a sub-microsecond case
    running for only a few milliseconds per repeat measures CPU frequency as
    much as it measures the code: the same ``resolve.plain`` case read 0.38 and
    1.16 us in two runs of identical source before this was autoranged.
    """
    group, stmt, _ = _case_table()[case_id]
    namespace: Dict[str, object] = {}
    exec(_CONTROL_SETUP if group == 'control' else _PREAMBLE, namespace)
    timer = timeit.Timer(stmt, globals=namespace)
    autoranged, _elapsed = timer.autorange()
    count = max(autoranged, number)
    samples = timer.repeat(number=count, repeat=repeat)
    return Reading(min(samples) / count * 1e6, _dispersion(samples) or 0.0), count


# ---------------------------------------------------------------------------
# Parent: run each case in its own subprocess
# ---------------------------------------------------------------------------

def _run_case(case_id: str, number: int, repeat: int) -> Optional['Reading']:
    """Measure one case in a fresh interpreter, or ``None`` if it fails there.

    ``-I`` keeps the child out of the user site and off ``PYTHONPATH``;
    ``UCON_NO_CACHE`` keeps both arms building the conversion graph from the
    TOML, so one arm cannot start warm off a marshal cache written by the
    other.
    """
    env = dict(os.environ, UCON_NO_CACHE='1')
    proc = subprocess.run(
        [sys.executable, '-I', str(Path(__file__).resolve()),
         '--case', case_id, '--number', str(number), '--repeat', str(repeat)],
        cwd=str(REPO_ROOT), env=env, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        sys.stderr.write(f"  {case_id}: failed in child\n")
        sys.stderr.write(proc.stderr.strip()[-400:] + "\n")
        return None
    payload = json.loads(proc.stdout.strip().splitlines()[-1])
    return Reading(payload['us'], payload['mad'])


def _run_arm(cases: List[str], repeat: int,
             label: str) -> Tuple[Dict[str, Optional['Reading']], List[float]]:
    """Measure every case in ``cases``, bracketed by three control samples.

    The control runs first, midway and last. One sample cannot separate a real
    difference from a machine that changed speed, because the control is as
    noisy as anything else being measured — back-to-back runs of identical
    source have read 1.69 and 2.09 us on the same machine. Three samples give
    the arm a median to compare on and a spread to be honest about.
    """
    numbers = _case_table()
    control_n = numbers[_CONTROL_CASE][2]
    print(f"measuring {label} ({len(cases)} cases + 3 control samples, "
          "one process each)...", file=sys.stderr)

    controls: List[float] = []
    results: Dict[str, Optional[Reading]] = {}
    midpoint = len(cases) // 2

    def sample_control() -> None:
        reading = _run_case(_CONTROL_CASE, control_n, repeat)
        if reading is not None:
            controls.append(reading.us)

    sample_control()
    for index, cid in enumerate(cases):
        if index == midpoint and index:
            sample_control()
        results[cid] = _run_case(cid, numbers[cid][2], repeat)
    sample_control()

    results[_CONTROL_CASE] = (
        Reading(median(controls), _dispersion(controls) or 0.0)
        if controls else None)
    return results, controls


# ---------------------------------------------------------------------------
# Parent: the in-place source swap
# ---------------------------------------------------------------------------

def _git(*args: str) -> str:
    proc = subprocess.run(['git', *args], cwd=str(REPO_ROOT),
                          capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _ucon_tree_is_clean() -> bool:
    return _git('status', '--porcelain', '--', 'ucon') == ''


def _tracked_at(ref: str) -> set:
    listing = _git('ls-tree', '-r', '--name-only', ref, 'ucon/')
    return set(listing.splitlines()) if listing else set()


def _checkout_ucon(ref: str) -> List[Path]:
    """Replace ``ucon/`` with ``ref``'s copy; return the files it does not have.

    A file tracked at HEAD but absent from ``ref`` survives the checkout and
    would be importable in the reference arm — a module from the future. The
    caller is in a clean tree, so deleting it is recoverable: the restoring
    ``git checkout HEAD -- ucon/`` brings it back.
    """
    stale = sorted(_tracked_at('HEAD') - _tracked_at(ref))
    removed = []
    for rel in stale:
        path = REPO_ROOT / rel
        if path.exists():
            path.unlink()
            removed.append(path)
    _git('checkout', ref, '--', 'ucon/')
    return removed


def _restore_ucon() -> None:
    _git('checkout', 'HEAD', '--', 'ucon/')
    if not _ucon_tree_is_clean():
        sys.stderr.write(
            "\nWARNING: ucon/ did not come back clean. Recover with:\n"
            "    git checkout HEAD -- ucon/\n"
        )


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def _fmt(reading: Optional['Reading']) -> str:
    return f"{reading.us:11.4f}" if reading is not None else f"{'n/a':>11}"


def _spread(samples: List[float]) -> Optional[float]:
    """Return the control samples' peak-to-peak range, as a fraction."""
    if len(samples) < 2:
        return None
    return (max(samples) - min(samples)) / median(samples)


def _dispersion(samples: List[float]) -> Optional[float]:
    """Return the control samples' median absolute deviation, as a fraction.

    The band is built from this rather than from :func:`_spread`, which one
    outlying sample dominates: a single hiccup among three samples read 32.3%
    peak-to-peak and widened the band to 0.35x-1.65x, swallowing a real 1.61x.
    The deviation from the median survives that, and the peak-to-peak figure is
    still printed so a hiccup is visible rather than silently discarded.
    """
    if len(samples) < 2:
        return None
    mid = median(samples)
    return median([abs(x - mid) for x in samples]) / mid


def _report(cases: List[str], working: Dict[str, Optional['Reading']],
            working_controls: List[float],
            reference: Optional[Dict[str, Optional['Reading']]],
            reference_controls: Optional[List[float]],
            ref_label: Optional[str]) -> None:
    groups = _case_table()
    if reference is None:
        print(f"\n{'case':<26}{'us':>11}")
        print('-' * 37)
        last = None
        for cid in cases:
            group = groups[cid][0]
            if group != last:
                print(f"{group}:")
                last = group
            print(f"  {cid:<24}{_fmt(working[cid])}")
        print(f"\ncontrol {_fmt(working[_CONTROL_CASE]).strip()} us over "
              f"{len(working_controls)} samples"
              + (f", spread {_spread(working_controls) * 100:.1f}%"
                 if _spread(working_controls) is not None else ""))
        return

    ctl_was = reference[_CONTROL_CASE].us if reference[_CONTROL_CASE] else None
    ctl_now = working[_CONTROL_CASE].us if working[_CONTROL_CASE] else None
    drift = (abs(ctl_now - ctl_was) / ctl_was if ctl_was and ctl_now else None)
    arms = ((ref_label, reference_controls or []), ('working', working_controls))
    dispersions = [v for v in (_dispersion(samples) for _, samples in arms)
                   if v is not None]
    # The band answers to whichever is worse: the gap between the arms' medians
    # or the wobble within one of them.
    uncertainty = (max([drift] + dispersions) if drift is not None else None)

    print(f"\n{'case':<26}{ref_label:>11}{'working':>11}{'factor':>11}"
          f"{'delta us':>11}")
    print('-' * 70)
    last = None
    for cid in cases:
        group = groups[cid][0]
        if group != last:
            print(f"{group}:")
            last = group
        was, now = reference[cid], working[cid]
        if was is None or now is None or now.us == 0:
            factor = delta = f"{'n/a':>11}"
            mark = ''
        else:
            ratio = was.us / now.us
            factor = f"{ratio:10.2f}x"
            delta = f"{now.us - was.us:+11.4f}"
            # Each row answers to its own repeats as well as to the control.
            row_band = _noise_band(max(
                [was.mad, now.mad] + ([uncertainty] if uncertainty else [])))
            mark = '  ~' if abs(ratio - 1.0) <= row_band else ''
        print(f"  {cid:<24}{_fmt(was)}{_fmt(now)}{factor}{delta}{mark}")

    print()
    if uncertainty is None:
        print("the control did not run; nothing calibrates the factors above.")
        return
    band = _noise_band(uncertainty)
    print(f"control: {ref_label} {ctl_was:.4f} us, working {ctl_now:.4f} us "
          f"-- {drift * 100:.1f}% between arms")
    for label, samples in arms:
        if _spread(samples) is not None:
            print(f"  {label:<12}{len(samples)} samples, "
                  f"{_dispersion(samples) * 100:4.1f}% median deviation, "
                  f"{_spread(samples) * 100:5.1f}% peak to peak")
    print(f"a factor inside {1 - band:.2f}x-{1 + band:.2f}x is within that "
          "uncertainty and is marked ~, as is one inside its own row's "
          "repeat noise.")
    if uncertainty > _CONTROL_TOLERANCE:
        print(f"WARNING: {uncertainty * 100:.1f}% is more than this harness "
              f"considers stable ({_CONTROL_TOLERANCE * 100:.0f}%). Close what "
              "else is running and re-run before quoting a small factor.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(
        description='Measure ucon against ucon, one revision versus another.')
    ap.add_argument('--ref', metavar='GIT_REF',
                    help='revision to measure the working tree against '
                         '(e.g. main, HEAD~1, a tag). Omit to measure the '
                         'working tree alone.')
    ap.add_argument('--group', action='append', metavar='NAME',
                    choices=sorted({group for _, group, _, _ in _CASES}),
                    help='limit to one group; repeatable.')
    ap.add_argument('--repeat', type=int, default=5,
                    help='timing repeats per case; the best is reported '
                         '(default: 5).')
    ap.add_argument('--list', action='store_true',
                    help='print the case ids and exit.')
    # Child-mode arguments: not for direct use.
    ap.add_argument('--case', help=argparse.SUPPRESS)
    ap.add_argument('--number', type=int, help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.case:
        reading, count = _measure(args.case, args.number, args.repeat)
        print(json.dumps({'case': args.case, 'us': reading.us,
                          'mad': reading.mad, 'number': count}))
        return 0

    if args.list:
        for cid, group, stmt, number in _CASES:
            print(f"{cid:<26}{group:<12}n={number:<8}{stmt}")
        return 0

    # The control is never one of the measured cases: it is the calibration,
    # and ``_run_arm`` samples it three times around whatever is selected.
    selected = [cid for cid, group, _, _ in _CASES
                if cid != _CONTROL_CASE
                and (args.group is None or group in args.group)]

    if not args.ref:
        results, controls = _run_arm(selected, args.repeat, 'working tree')
        _report(selected, results, controls, None, None, None)
        return 0

    if not _ucon_tree_is_clean():
        sys.stderr.write(
            "refusing to run: ucon/ has uncommitted changes.\n"
            "--ref replaces ucon/ in place and restores it from HEAD, which "
            "would discard them. Commit or stash first.\n")
        return 1

    ref_sha = _git('rev-parse', '--short', args.ref)
    if _git('rev-parse', args.ref) == _git('rev-parse', 'HEAD'):
        sys.stderr.write(f"note: {args.ref} is HEAD; both arms are the same "
                         "code, which is a useful noise check and nothing "
                         "else.\n")

    working, working_controls = _run_arm(selected, args.repeat, 'working tree')

    removed = _checkout_ucon(args.ref)
    try:
        if removed:
            print(f"  (removed {len(removed)} file(s) absent from {args.ref})",
                  file=sys.stderr)
        reference, reference_controls = _run_arm(
            selected, args.repeat, f'{args.ref} ({ref_sha})')
    finally:
        _restore_ucon()

    _report(selected, working, working_controls, reference,
            reference_controls, args.ref[:9])
    return 0


if __name__ == '__main__':
    sys.exit(main())
