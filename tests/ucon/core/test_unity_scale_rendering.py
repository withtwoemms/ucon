# Copyright 2026 The Radiativity Company
# Licensed under the Apache License, Version 2.0
"""A scale on the unity reaches the rendering (#407).

``UnitProduct`` absorbs a unity factor into ``canonical_scale``, which is a
``float``. The magnitude came out right and the symbol went with the
factor, so four quantities five orders of magnitude apart all printed
``<50.0>``.

The fix records the same absorption a second time, composed in ``Scale``
rather than in ``float``, on ``_absorbed_scale``. The value never leaves
``canonical_scale``, so no consumer of ``factors`` sees anything new.

**The obvious alternative regresses, and these tests are why it is not
taken.** Letting the scaled unity *survive as a factor* so the renderer can
see it was implemented first and reverted. ``canonical_scale`` is a float
precisely so that every dimensional consumer can multiply it through
without understanding it; a factor is structured, and each consumer has to
interpret it. Three did not:

* ``base_signature`` and ``to_base_form`` gained a ``one`` term, so
  ``k/s`` stopped normalizing against ``hertz`` and a working conversion
  became ``ConversionNotFound``.
* ``factors_by_dimension`` raised ``ValueError`` for two scaled unities,
  on a path ``Graph._convert_products`` takes.
* Exempting the unity from those fixed the refusal and then *lost the
  scale*: ``100 centi-unity x metre`` converted to ``<100.0 m>`` where it
  must be ``<1.0 m>``, wrong by a hundredfold and silent.

So the guards below are not about the rendering. They pin that an absorbed
scale is invisible to every dimensional surface, which is the property the
reverted design broke three times.

Reconstructing the scale *from* ``canonical_scale`` is the other
alternative, and is declined: the float is exact but its symbol is not
recoverable from it, #390's unnamed powers would need the logarithm
inverted with a rule for which base to prefer, and a residual left by
cancellation is indistinguishable from an absorbed prefix of the same
value. #395 declined resolving a unit by its rendered form for the same
reason.
"""

import ast
import pathlib

import pytest

import ucon.core._types as _types
from ucon import Number, Scale, UnitFactor, UnitProduct, units


#: Units spanning base, derived, pseudo-dimensional and dimension-one.
SAMPLE_UNITS = [units.meter, units.second, units.gram, units.hertz,
                units.joule, units.percent]

#: One named decimal prefix, one exact unnamed power, one binary prefix.
SAMPLE_SCALES = [Scale.centi, Scale.kilo, Scale.of(10, -4), Scale.kibi]


def _unity(scale, exponent=1.0):
    return UnitProduct({UnitFactor(units.one, scale): exponent})


def _with_unity(unit, scale, exponent=1.0):
    return UnitProduct({UnitFactor(units.one, scale): 1.0,
                        UnitFactor(unit, Scale.one): exponent})


def _bare(unit, exponent=1.0):
    return UnitProduct({UnitFactor(unit, Scale.one): exponent})


class TestTheScaleReachesTheRendering:
    """Acceptance 1-3: named, unnamed and identity scales each render."""

    def test_a_named_prefix_renders(self):
        assert str(Number(50.0, _unity(Scale.centi))) == '<50.0 c>'

    def test_an_unnamed_power_renders_as_itself(self):
        # #390 renders an unnamed member as ``10^-4``; nothing here coins a
        # symbol for it.
        assert str(Number(50.0, _unity(Scale.of(10, -4)))) == '<50.0 10^-4>'

    def test_a_binary_prefix_renders(self):
        assert str(Number(50.0, _unity(Scale.kibi))) == '<50.0 Ki>'

    def test_the_identity_renders_with_no_scale_noise(self):
        product = _unity(Scale.one)
        assert product.canonical_scale == 1.0
        assert product._absorbed_scale is None
        assert product.shorthand == '1'
        assert str(Number(50.0, product)) == '<50.0>'

    def test_the_four_the_issue_reported_no_longer_collide(self):
        rendered = {str(Number(50.0, _unity(s)))
                    for s in (Scale.centi, Scale.milli, Scale.micro, Scale.of(10, -4))}
        assert len(rendered) == 4, rendered

    @pytest.mark.parametrize('scale', list(Scale), ids=lambda s: s.name or s.shorthand)
    def test_every_member_renders_its_own_prefix(self, scale):
        # Acceptance 2 and 4 together, over the whole enum. ``yotta`` upward
        # needs the exactness check done on the float side, since
        # ``Exponent.evaluated`` is an exact ``int`` there and
        # ``10**24 != 1e24``.
        product = _unity(scale)
        assert product.shorthand == ('1' if scale is Scale.one else scale.shorthand)

    @pytest.mark.parametrize('scale', list(Scale), ids=lambda s: s.name or s.shorthand)
    def test_the_magnitude_matches_the_rendered_prefix(self, scale):
        # Acceptance 4: rendering agrees with ``to_base()`` for every member.
        assert Number(50.0, _unity(scale)).to_base().quantity == pytest.approx(
            50.0 * scale.value.evaluated, rel=1e-12)


class TestTheCompoundCaseTheIssueDoesNotName:
    """Wider than reported: a scaled unity beside a real unit was dropped too.

    The issue describes a product whose *only* factor is a scaled unity.
    Absorption never checked that, so there the rendering did not merely
    omit the scale, it contradicted the magnitude by it.
    """

    def test_a_scaled_unity_beside_a_unit_renders(self):
        product = _with_unity(units.meter, Scale.centi)
        # Was ``<100.0 m>`` for a quantity whose base value is 1.0 metre.
        assert str(Number(100.0, product)) == '<100.0 c·m>'
        assert Number(100.0, product).to_base().quantity == pytest.approx(1.0)

    def test_a_scaled_unity_over_a_unit_renders(self):
        product = UnitProduct({UnitFactor(units.one, Scale.kilo): 1.0,
                               UnitFactor(units.second, Scale.one): -1.0})
        # Was ``<5.0 1/s>`` for a quantity whose base value is 5000 per second.
        assert str(Number(5.0, product)) == '<5.0 k/s>'
        assert Number(5.0, product).to_base().quantity == pytest.approx(5000.0)

    def test_arithmetic_carries_the_symbol(self):
        # The operators multiply ``canonical_scale`` onto an already-built
        # product, after ``__init__`` has decided about the symbol, so each
        # such site re-runs that decision. Without it this printed ``<150.0>``.
        ratio = Number(50.0, _unity(Scale.centi))
        assert str(ratio * 2.0) == '<100.0 c>'
        assert str(ratio + ratio) == '<100.0 c>'
        assert str(ratio * units.meter(2.0)) == '<100.0 c·m>'

    def test_two_absorbed_scales_compose_exactly(self):
        # ``Scale`` arithmetic is exact within one base since v2.4.2, so
        # centi times milli is ``10^-5`` and not a ``c·m`` that reads like
        # centi-metre.
        product = Number(50.0, _unity(Scale.centi)) * Number(3.0, _unity(Scale.milli))
        assert str(product) == '<150.0 10^-5>'
        assert product.to_base().quantity == pytest.approx(0.0015)


class TestTheSymbolNeverSpeaksForSomethingElse:
    """It renders only where it accounts for the whole residual."""

    def test_a_caller_seed_beside_it_leaves_the_symbol_off(self):
        # The seed is a bare float with no symbol. Rendering the absorbed
        # half alone would show ``c`` for a residual of ``0.02``.
        product = UnitProduct({UnitFactor(units.one, Scale.centi): 1.0}, 2.0)
        assert product.canonical_scale == pytest.approx(0.02)
        assert product._absorbed_scale is None
        assert product.shorthand == '1'

    def test_an_inexact_composition_leaves_the_symbol_off(self):
        # ``0.01 / 0.001`` is ``10.000000000000002`` in float while
        # ``centi / milli`` is exactly ``deca``. The symbol must not claim a
        # residual it does not equal.
        product = Number(50.0, _unity(Scale.centi)) / Number(4.0, _unity(Scale.milli))
        assert product.to_base().quantity == pytest.approx(125.0)
        assert product.unit._absorbed_scale is None

    def test_a_cancellation_residual_is_not_read_as_a_prefix(self):
        # The case that makes reconstructing from the float unsound: a
        # residual of 0.01 that was never a prefix on unity.
        product = UnitProduct({}, 0.01)
        assert product._absorbed_scale is None
        assert product.shorthand == '1'


class TestNoDimensionalSurfaceSeesTheAbsorbedScale:
    """The guard the reverted design broke three times.

    An absorbed scale must be invisible to everything that reads
    ``factors``. Each surface here is compared against the same product
    built without the unity; only ``shorthand`` may differ.
    """

    @pytest.mark.parametrize('unit', SAMPLE_UNITS, ids=lambda u: u.name)
    @pytest.mark.parametrize('scale', SAMPLE_SCALES, ids=lambda s: s.name or s.shorthand)
    def test_the_factors_are_the_units_own(self, unit, scale):
        assert _with_unity(unit, scale).factors == _bare(unit).factors

    @pytest.mark.parametrize('unit', SAMPLE_UNITS, ids=lambda u: u.name)
    @pytest.mark.parametrize('scale', SAMPLE_SCALES, ids=lambda s: s.name or s.shorthand)
    def test_the_base_signature_is_the_units_own(self, unit, scale):
        # A ``one`` term here is what stopped ``k/s`` normalizing against
        # ``hertz``.
        assert _with_unity(unit, scale).base_signature == _bare(unit).base_signature

    @pytest.mark.parametrize('unit', SAMPLE_UNITS, ids=lambda u: u.name)
    @pytest.mark.parametrize('scale', SAMPLE_SCALES, ids=lambda s: s.name or s.shorthand)
    def test_the_base_form_decomposition_is_the_units_own(self, unit, scale):
        with_unity, _ = _with_unity(unit, scale).to_base_form()
        bare, _ = _bare(unit).to_base_form()
        assert {u.name: e for u, e in with_unity.items()} \
            == {u.name: e for u, e in bare.items()}

    @pytest.mark.parametrize('unit', SAMPLE_UNITS, ids=lambda u: u.name)
    @pytest.mark.parametrize('scale', SAMPLE_SCALES, ids=lambda s: s.name or s.shorthand)
    def test_the_dimension_is_the_units_own(self, unit, scale):
        assert _with_unity(unit, scale).dimension == _bare(unit).dimension

    @pytest.mark.parametrize('unit', SAMPLE_UNITS, ids=lambda u: u.name)
    @pytest.mark.parametrize('scale', SAMPLE_SCALES, ids=lambda s: s.name or s.shorthand)
    def test_grouping_by_dimension_is_the_units_own(self, unit, scale):
        # Two dimension-one factors made this raise ``ValueError`` on a path
        # ``Graph._convert_products`` takes.
        assert _with_unity(unit, scale).factors_by_dimension() \
            == _bare(unit).factors_by_dimension()

    @pytest.mark.parametrize('scale', SAMPLE_SCALES, ids=lambda s: s.name or s.shorthand)
    def test_conversion_scales_the_answer_and_nothing_else(self, scale):
        # The regression that was silent: the rendering was fixed and the
        # converted magnitude came back a hundredfold wrong.
        with_unity = Number(100.0, _with_unity(units.meter, scale)).to(units.meter)
        bare = Number(100.0, _bare(units.meter)).to(units.meter)
        assert with_unity.quantity == pytest.approx(
            bare.quantity * scale.value.evaluated, rel=1e-12)

    @pytest.mark.parametrize('scale', SAMPLE_SCALES, ids=lambda s: s.name or s.shorthand)
    def test_normalizing_against_a_declared_unit_still_resolves(self, scale):
        product = UnitProduct({UnitFactor(units.one, scale): 1.0,
                               UnitFactor(units.second, Scale.one): -1.0})
        converted = Number(5.0, product).to(units.hertz)
        assert converted.quantity == pytest.approx(5.0 * scale.value.evaluated, rel=1e-12)

    @pytest.mark.parametrize('unit', SAMPLE_UNITS, ids=lambda u: u.name)
    @pytest.mark.parametrize('scale', SAMPLE_SCALES, ids=lambda s: s.name or s.shorthand)
    def test_only_the_shorthand_differs(self, unit, scale):
        assert _with_unity(unit, scale).shorthand != _bare(unit).shorthand


class TestTheSymbolHasExactlyOneConsumer:
    """``_absorbed_scale`` must never be read by a value path.

    Structural, in the spirit of ``test_no_cross_module_injection.py``: the
    reverted design failed because a rendering concern reached code that
    computes magnitudes. This keeps the new field out of that code by
    construction rather than by review.
    """

    #: ``__init__`` writes it, ``_carry_absorbed`` composes it, ``shorthand``
    #: renders it. Nothing else may name it.
    PERMITTED = frozenset({'__init__', '_carry_absorbed', 'shorthand'})

    def test_no_function_outside_the_permitted_set_names_it(self):
        source = pathlib.Path(_types.__file__).read_text(encoding='utf-8')
        tree = ast.parse(source)
        offenders = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            names = {child.attr for child in ast.walk(node)
                     if isinstance(child, ast.Attribute)}
            names |= {child.value for child in ast.walk(node)
                      if isinstance(child, ast.Constant) and isinstance(child.value, str)}
            if '_absorbed_scale' in names and node.name not in self.PERMITTED:
                offenders.append(node.name)
        assert offenders == [], (
            f"{offenders} read the rendering-only field. If a value path "
            f"needs the scale, it already has canonical_scale.")

    def test_the_permitted_set_is_not_stale(self):
        source = pathlib.Path(_types.__file__).read_text(encoding='utf-8')
        tree = ast.parse(source)
        naming = set()
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if any(isinstance(child, ast.Attribute) and child.attr == '_absorbed_scale'
                   for child in ast.walk(node)):
                naming.add(node.name)
        assert naming == self.PERMITTED, (
            "the permitted set no longer matches the source; update it "
            "deliberately rather than widening it to pass")
