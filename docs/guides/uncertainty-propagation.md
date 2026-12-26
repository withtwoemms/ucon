# Uncertainty Propagation

`Number` carries an optional `uncertainty`, and ucon propagates it through
arithmetic and conversions following the GUM / NIST Technical Note 1297
first-order rules.

```python
from ucon import Number, parse_unit

s = Number(2.0, parse_unit("m"), uncertainty=0.01)
t = Number(3.0, parse_unit("m"), uncertainty=0.02)

s + t     # <5.0 ± 0.022360679774997897 m>
s * t     # <6.0 ± 0.05000000000000001 m²>
s / t     # <0.6666666666666666 ± 0.005555555555555557>
```

A `Number` without an uncertainty propagates none, and the result carries
none:

```python
Number(2.0, parse_unit("m")) * Number(3.0, parse_unit("m"))   # <6.0 m²>
```

## Operands are assumed independent

**This is the model's central assumption, and it is worth stating plainly: every
binary operation treats its two operands as independent measurements.**

A `Number` records a magnitude, a unit and an uncertainty. It does **not**
record *which measurement the magnitude came from*. Two values of `2.0 ± 0.01 m`
are indistinguishable whether they are one quantity used twice or two
independent readings, so the arithmetic takes the only interpretation available
to it.

The visible consequence is that using one measurement twice does not give the
single-variable answer:

```python
s = Number(2.0, parse_unit("m"), uncertainty=0.01)

s * s     # <4.0 ± 0.0282842712474619 m²>   independence assumed
s ** 2    # <4.0 ± 0.04 m²>                 single variable, exact
```

`s ** 2` is correct for one measured quantity: the law of propagation gives
`u(s²) = 2·s·u(s) = 0.04 m²` (NIST TN 1297, Appendix A, eq. A-3). `s * s`
returns `u = √2·s·u(s)`, the value for two independent measurements that happen
to share a magnitude.

**Neither result is a defect.** `s * t` for two genuinely independent
`2.0 ± 0.01 m` readings really is `4.0 ± 0.0283 m²`, and that is what ucon
returns. Exponentiation can be exact because it is unary — it knows there is
one variable. Multiplication cannot know.

The same assumption applies to every binary operator, which is most visible
where a quantity meets itself:

| expression | ucon returns | single-variable answer |
|---|---|---|
| `s * s` | `4.0 ± 0.0283 m²` | `4.0 ± 0.04 m²` |
| `s / s` | `1.0 ± 0.00707` | `1.0 ± 0` |
| `s - s` | `0.0 ± 0.0141 m` | `0.0 ± 0 m` |
| `s + s` | `4.0 ± 0.0141 m` | `4.0 ± 0.02 m` |

### Working with a single measurement

Express repeated use of one measurement as an operation ucon can see is unary:

```python
s ** 2            # instead of s * s
s * 2             # instead of s + s   -> <4.0 ± 0.02 m>
```

Scaling by an exact number is also unary, so `s * 2` gives `0.02` — twice the
uncertainty — rather than the quadrature `0.0141` that `s + s` produces.

For anything a unary operation cannot express, compute the combined
uncertainty yourself and construct the result directly.

Tracking which measurement a value derives from is a prospective feature,
not a current one. See issue #418.

## Conversions

Converting scales the uncertainty by the same factor as the magnitude:

```python
from ucon.units import foot

s.to(foot)    # <6.561679790026246 ± 0.03280839895013123 ft>
```

Most conversion factors are exact by definition — the international foot is
exactly 0.3048 m — so the conversion adds no uncertainty of its own.

### Factors that are themselves measured

Some conversions rest on measured physical constants rather than definitions,
and those factors carry their own relative uncertainty. Thirty edges in the
default graph do. Pass `propagate_factor_uncertainty=True` to include that
contribution in quadrature:

```python
a = Number(1.0, parse_unit("bohr_radius"))

a.to(parse_unit("meter"))
# <5.29177210544e-11 m>                    factor treated as exact

a.to(parse_unit("meter"), propagate_factor_uncertainty=True)
# <5.29177210544e-11 ± 8.2e-21 m>          CODATA uncertainty included
```

The default is `False`, which preserves the behaviour of every call that does
not pass it. Where the factor is exact the flag changes nothing, so it is safe
to enable generally; it only has an effect where the underlying constant is
measured.

## Summary

- Uncertainty propagates by first-order GUM rules through arithmetic and
  conversions.
- **Binary operations assume independent operands.** Using one measurement
  twice gives the independent-measurement answer, not the single-variable one.
- Unary operations (`** n`, scaling by an exact number) are exact for a single
  measurement — prefer them where they express what you mean.
- Conversion factors are treated as exact unless
  `propagate_factor_uncertainty=True` is passed.
