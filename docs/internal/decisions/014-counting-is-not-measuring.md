# 014 — Counting is not measuring

**Status:** Proposed (2026-12-22)
**Supersedes:** [`013-the-vector-is-the-only-carrier.md`](013-the-vector-is-the-only-carrier.md) **in part** —
its §2 disposition rule for `currency` and `count`, and the §3 *absorption* route in full. 013's §1
independence veto, §4 *kinds compose*, and §5 re-adopted context machinery are **retained unchanged**
and are load-bearing here.
**Context:** 013 named the mechanism behind the pseudo-dimension tags and replaced it with
*absorption or dissolution*. Absorption routed `currency` to a ninth basis component. Measured, that
route installs a dimension whose canonical units do not interconvert — a property no other dimension
has, and one 013 concedes in its own text. And the criterion it used to admit members — independence
plus a total algebra — does not close: every independent countable passes it, without bound.

## The decision

**A dimension is a pair, not a vector.**

```
Dimension = (metric vector ∈ ℚ⁸, count signature: label → exponent)
```

The **metric part** is fixed-width over a closed basis whose units are alternate conventions over one
invariant, related by constant factors. The **count part** is a sparse map over an *open* label set
whose distinct labels are related by no factor at all.

Both are free commutative groups. Both are therefore total under `×`, `÷` and `**`, and they compose
independently — cancellation is per-component within each part. Neither part is a tag: there is no
label riding alongside the algebra that the algebra does not read.

```python
usd·apple⁻¹ × apple   → usd            # count cancels count
usd·Wh⁻¹    × Wh      → usd            # metric cancels, count survives
usd         × usd     → usd²           # unnamed, not wrong
usd         ÷ eur     → usd·eur⁻¹      # no factor relates them — correct
```

**The open label set is what forces the second part to exist.** The countable cannot be enumerated.
A ninth basis column imposes a fixed width on an unbounded set, and that — not philosophy — is the
defect in the absorption route.

## 1. The conversion taxonomy

013's criterion failed because "conversion" names three mechanisms, and only one of them sorts
families. This section is the foundation the rest of the ADR dispatches on.

| | relation | factor | stratum |
|---|---|---|---|
| **Scaling** | same label, different scale | exact, a rational power of a radix | `Scale` |
| **Restandardization** | different label, same invariant | exact, conventional, *not* a radix power | the unit's `base_form` |
| **Contingent bridging** | different label, no shared invariant | empirical and dated | a context edge |

Scaling is present in **both** parts and therefore distinguishes nothing. `kilo·metre ↔ metre` and
`dozen·apple ↔ apple` are the same mechanism; so is `byte ↔ bit`. `dozen` is `Scale.of(12, 1)`,
`gross` is `Scale.of(12, 2)`, `score` is `Scale.of(20, 1)`, `ream` is `Scale.of(500, 1)`.

Restandardization is present in the metric part **only**. `foot = 0.3048 × metre` is not a scale in
any radix, which is what makes `foot` a second standard rather than a scaled `metre`.

Contingent bridging is present in **neither** part. `bushel → apples` belongs here, not in the
dimension stratum: a bushel is a volume, and "≈ 126 apples" depends on apple size. It is neither
exact nor conventional. `USD → EUR` belongs here for the same reason. The machinery exists —
013 §5's re-adopted contexts, and `contingent` with its TOML key, shipped at v2.3.0 (#320).

> **`bushel → apple` is to apples what `USD → EUR` is to currency.** Both are contingent bridges.
> That two unrelated families land in the same mechanism for the same reason is the consistency
> check this taxonomy had to pass.

## 2. The membership test

Two layers, in order. The first is 013's, retained.

1. **Independence (veto).** A family expressible as a product of powers of the metric components
   cannot join either part. `rad = m/m`, so promoting angle would assert `m·rad ≠ m`, which is
   false. Angle and solid angle are kinds on unity, per 013 §2. This is a veto, never a
   justification.

2. **Restandardization (the sort).** A family is **metric** iff it contains two units whose ratio is
   *not* expressible as a `Scale`. Otherwise it is one unit plus scalings, which is a count label.

Applied:

| family | ratios present | part |
|---|---|---|
| length | `0.3048`, `1609.344`, `0.0254` — no radix power | metric |
| mass, time, current, temperature, luminous intensity | conventional standards throughout | metric |
| **information, as the catalog ships it** | `byte/bit = 8 = Scale.of(2, 3)` | **count** |
| **information, with `nat` or `hartley`** | `log₂e`, `log₂10` — irrational | **metric** |
| amount of substance | decimal scalings only | count in principle; **grandfathered** (see §6) |
| currency | no ratio exists between denominations | count |
| `each`, `event`, `request`, `flop`, `op`, `cycle` | no second standard | count |
| angle, solid angle | — | neither; vetoed at layer 1 |
| ratio family (`percent`, `ppm`, …) | radix powers of unity | neither; dissolves to `Scale` |

The test closes the slippery slope structurally. "Number of lawsuits" is not excluded by taste: it
has no second standard, so it is a count label, and count labels require no basis column.

## 3. Consequence for information

Slot 8's membership claim is **not supported by the units the project distributes.** The shipped
information family is `bit` plus one power-of-two scaling, which is structurally indistinguishable
from `apple` plus `dozen`. `Scale.of(2, 3)` exists and renders `2^3`, so `byte` is a scaled `bit`,
exactly as `kibibyte` is a scaled `byte`.

Entropy is real-valued — a biased coin carries 0.81 bit — and IEC 80000-13 defines `nat` and
`hartley` as alternate standards over it, related to the bit by irrational constants. Those are the
units that make information metric.

**Therefore: slot 8 is retained conditional on `nat` and `hartley` shipping in the release that
retires the tags.** Retiring currency on a test that information currently fails, while keeping
information, would be an inconsistency rather than a decision.

The alternative is coherent and is not recommended: demote information to a count label, accept that
`bit/s` loses its metric reading and that `nat → bit` becomes unexpressible, and run a
seven-component basis.

This also settles a question the count part would otherwise open. Storage-bits are a count;
entropy-bits are measured. The catalog has already answered on the count side by shipping only the
storage reading. Adding `nat` and `hartley` is not decoration — it is adding the reading that
justifies the column.

## 4. What it delivers

| | |
|---|---|
| [#321](https://github.com/withtwoemms/ucon/issues/321) | `USD·kW/MW` — metric part cancels, count part keeps `usd¹`. Structural; needs neither composing kinds nor a basis column. |
| [#398](https://github.com/withtwoemms/ucon/issues/398) (currency instance) | `100 USD + 50 EUR` refuses because the count signatures differ — in stratum 1, unconditionally, with no `base_form` and no chart-stratum signature check. |
| `USD/yr → Hz` | refuses: `usd¹·time⁻¹` against an empty count part. |
| `count` tag | dissolves — `each` becomes a count label, not a kind on unity. |
| FX | stays a context edge; a non-constant factor was never dimensional. |
| migration | no basis-width change per new countable thing; the count part is sparse. |

`apple/bushel` needs no special case: count `apple¹`, metric `length⁻³`, a density.
`3 bushel × 126 apple/bushel → 378 apple` runs on the pair with no new rule. What is contingent is
the number 126, not the structure.

## 5. Evidence

All measured on `main` at `d389ebb` (v2.4.4), this session.

**The tag loses identity under cancellation; a real component does not.** Identical product shape:

```python
>>> UnitProduct({USD: 1.0}).dimension                      # USD on Dimension.count
Dimension(count)
>>> UnitProduct({USD: 1.0, kW: 1.0, MW: -1.0}).dimension
Dimension(none)                                            # tag lost
>>> UnitProduct({bit: 1.0, kW: 1.0, MW: -1.0}).dimension
Dimension(information)                                     # component survives
```

**A tag's algebra makes a false claim; a component's does not.**

```python
>>> UnitProduct({USD_tag: 2.0}).dimension
Dimension(count)                        # asserts squared money is money — false
>>> UnitProduct({USD_slot9: 2.0}).dimension
Dimension(derived(currency^2))          # unnamed, not wrong
```

**The absorption route works mechanically, and is still the wrong shape.** With a nine-component
basis and both embedding transforms installed through the sanctioned path
(`dataclasses.replace(system, basis_graph=g)` under `use()`):

```python
>>> UnitProduct({USD: 1.0, kW: 1.0, MW: -1.0}).dimension
Dimension(derived(currency))            # #321 resolved
>>> UnitProduct({USD: 1.0, EUR: -1.0, m: 1.0}).dimension
Dimension(length)                       # reverse projection clean; nothing stranded
>>> steel_cost.unit.dimension == power_cost.unit.dimension
True
>>> steel_cost + power_cost
UnitsNotNormalizable: ... have no base_form
```

The column fixes the dimension and not the addition. The addition is unblocked by the `base_form`,
and supplying the self-referential `base_form` the absorption design calls for is what *admits*
`USD/yr + EUR/yr` — measured at `<2.0 USD/yr>`, identically under `Dimension(none)` and
`Dimension(count)`. So absorption delivers its stated payoff only in company with a chart-stratum
guard that the count signature makes unnecessary.

Note also that `#323` is **not** a prerequisite of the absorption mechanism — the sanctioned
activation path works today. It gates the loadable package, not the arithmetic.

**Information's family is one unit and a scaling.**

```python
foot  base_form prefactor = 0.3048        mile = 1609.344     inch = 0.0254
byte  base_form prefactor = 8.0           bit  = 1.0
Scale.of(2, 3) -> 2^3
```

**`Scale` cannot yet express a dozen.**

```python
>>> Scale.of(12, 1)
ValueError: Only the following bases are supported: 2, 10
```

**The catalog already models bushels correctly.** `bushel`, `peck` and `gallon` are
`Dimension(volume)`; `each` is `Dimension(count)`.

## 6. Consequences and costs

1. **`Dimension` equality, hash, resolution, rendering and the TOML schema all change.**
   `__post_init__` currently hashes `(vector, tag)`; that becomes `(vector, count_signature)` with
   the tag gone. This is 3.0.0-sized, comparable to or larger than the basis rename.
2. **`Scale` must admit arbitrary integer bases.** Today it is restricted to 2 and 10, so `dozen`,
   `gross`, `score`, `ream`, `case` and `pair` are inexpressible. #390 already made `Scale` a
   registry over `(base, power)`, so this is a validation change rather than a redesign — but it is
   real scope that no current roadmap row covers.
3. **`nat` and `hartley` must ship** in the same release, per §3.
4. **Rendering needs a convention for mixed parts** — what `derived(usd/length²·mass/time²)` reads
   as, and how a bare count signature prints.
5. **Do not model the count part as a `Basis`.** The fixed-width assumption and the
   `BasisTransform` matrices are precisely what an open label set breaks. Reaching for `[bases.X]`
   is how the absorption route began.
6. **Kinds are still required** for same-signature refinement — `revenue` vs `expense`, both `usd`.
   This ADR refines stratum 1 and does not touch ADR 009's four strata.
7. **`mole` is grandfathered.** By §2 it is cardinality with decimal scalings only, and SI's
   decision to make amount of substance a base quantity is contested in metrology for that reason.
   Moving it would break every chemistry calculation's dimension for no correctness gain. It is
   retained by convention, and this ADR records that it is retained by convention rather than by
   the test.
8. `usd/apple` and `usd/orange` will not add. That is correct, and will be filed as a bug.

## 7. Declined alternatives

- **Currency as a basis component** (013 §2–§3) — installs a dimension whose canonical units do not
  interconvert, which is the one property every other dimension has and the dimension stratum exists
  to supply. 013 concedes the non-convertibility directly: *"no conversion path between distinct
  canonical units; FX is a context edge and `+` never consults a graph."* Also imposes a fixed width
  on an open set.
- **Currency as a kind on unity** (011, and 013 §7's route for `count`) — a registry, so it is wrong
  by omission every time a unit is added, and it needs composing kinds (§4, v3.2.0) before
  `kWh × USD/MWh` keeps its identity. The count part is total by construction and available sooner.
- **Tags that compose** (#321) — declined in 013 §7 and still declined: an algebra bolted onto a
  mechanism that should not exist.
- **A seven-component basis**, with kinds carrying everything — coherent, and it requires a complete
  default kind lattice that gates `.to()`. That does not exist; 013 §4 records that one formula
  ships. Choosing it means accepting `bit/s → Hz` for two majors.
- **Modelling the count part as a dynamically extended `Basis`** — breaks fixed width and every
  `BasisTransform` matrix. See §6.5.
- **Splitting storage-bits from entropy-bits** — they are related by an exact constant (a stored bit
  holds at most one bit of entropy, by definition), and splitting breaks `bit/s` serving channel
  capacity and throughput alike.

## 8. Issues

| | disposition |
|---|---|
| [#321](https://github.com/withtwoemms/ucon/issues/321) | resolved by the count part, not by the basis; milestone moves from v3.0.0 to wherever the count signature lands |
| [#292](https://github.com/withtwoemms/ucon/issues/292) | re-scoped again: currency is a count label, not a basis component. The chart-stratum half — self-referential `base_form`s so cents work — survives; `[bases.SI-currency]` and its two `BasisTransform`s do not. |
| [#398](https://github.com/withtwoemms/ucon/issues/398) | its currency instance is resolved structurally; the general same-fiber axis is not, and wants splitting the way #399 was split out of #321 |
| [#323](https://github.com/withtwoemms/ucon/issues/323) | unchanged and still wanted — a loaded package's basis graph must reach dimension arithmetic — but demoted from prerequisite to ergonomics |
| new | `Scale` restricted to bases 2 and 10; `dozen`, `gross`, `score`, `ream` inexpressible |
| new | `nat` and `hartley` absent from the catalog, leaving slot 8's membership claim unsupported |

## 9. Roadmap

The count signature **is** the retirement content for `count` and `currency`, so it cannot be
sequenced apart from the tag retirement. `ratio` still dissolves to `Scale` and the angle family
still becomes kinds on unity, by routes 013 settled and this ADR leaves untouched.

| release | change |
|---|---|
| v2.6.0 | drops `[bases.SI-currency]` and the embedding transforms. Keeps #323 and the self-referential currency `base_form`s. The denomination signature check becomes redundant once count signatures land and should be built only if v2.6.0 ships first. |
| v3.0.0 | the count signature; the basis rename; `nat` and `hartley`; `Scale` over arbitrary integer bases; `ratio` → `Scale`; angle family → kinds on unity; `FORMAT_VERSION` 2.0 carries the pair. |
| v3.2.0 | unchanged — composing kinds (013 §4) remains wanted for same-signature refinement; it is no longer on #321's path. |

The ROADMAP rows for v2.6.0 and v3.0.0 are **not** rewritten by this ADR's commit. They are rewritten
when this ADR is accepted.
