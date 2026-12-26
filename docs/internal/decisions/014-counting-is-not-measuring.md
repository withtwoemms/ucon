# 014 — Counting is not measuring

**Status:** **Accepted (2026-12-24)** — proposed 2026-12-22; grounded in the literature and the
alternative routes measured 2026-12-23; the metric basis closed at seven and `information` demoted
2026-12-24, which is the revision acceptance covers.
**Supersedes:** [`013-the-vector-is-the-only-carrier.md`](013-the-vector-is-the-only-carrier.md) **in part** —
its §2 disposition rule for `currency` and `count`, and the §3 *absorption* route in full. 013's §1
independence veto, §4 *kinds compose*, and §5 re-adopted context machinery are **retained unchanged**
and are load-bearing here.
**Context:** 013 named the mechanism behind the pseudo-dimension tags and replaced it with
*absorption or dissolution*. Absorption routed `currency` to a ninth basis component. Measured, that
route installs a dimension whose canonical units do not interconvert — a property no other dimension
has, and one 013 concedes in its own text. And the criterion it used to admit members — independence
plus a total algebra — does not close: every independent countable passes it, without bound.

## 0. The questions

Four questions. The first is not ucon's — it is open in metrology, and the project inherited it
along with the SI's representation of a count.

**Q1 — What is the dimension of a counted quantity?** The SI's answer is the zero vector with
the unit one, and its own text concedes the difficulty: counted quantities "cannot be described
in terms of the seven base quantities of the SI, but have the nature of a count"
(SI Brochure, 9th ed., §2.3.3), and for them "the unit one may instead be regarded as a further
base unit" (§2.2.3). ucon inherited the zero-vector answer and hung a tag beside it.

**The zero vector is not the defect; the tag is.** A counted quantity genuinely has no metric
extent, and nothing in this ADR disputes the zero vector. What fails is that the algebra does not
read the tag: two labels cannot be multiplied at all, and a label inside a product is silently
discarded (§5).

**Q2 — What admits a family of units to the basis?** 013 answered *independence plus a total
algebra*. That does not close: every independent countable passes it, without bound. A criterion
that admits unboundedly many members is not a membership test.

**Q3 — At which stratum does `100 USD + 50 EUR` refuse, and does the refusal survive
multiplication?** [#398](https://github.com/withtwoemms/ucon/issues/398) asks the first half,
[#321](https://github.com/withtwoemms/ucon/issues/321) the second. An answer that refuses the sum
but loses `usd` from `USD·kW/MW` has answered one of them.

**Q4 — Is `information` in the basis on the same grounds as `length`?** Asked because Q2's answer
binds the members already seated, not only the applicants.

## The decision

**A dimension is a pair, not a vector.**

```
Dimension = (metric vector ∈ ℚ⁷, count signature: label → exponent)
```

The **metric part** is fixed-width over a **closed** basis: the seven SI base quantities, and nothing
else, ever. The **count part** is a sparse map over an *open* label set whose distinct labels are
related by no factor at all.

Seven, not eight: `information` leaves the basis by §2 and §3. That is a width change from what ships
today, and it is the largest migration this ADR carries (§7.2).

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
A further basis column imposes a fixed width on an unbounded set, and that — not philosophy — is the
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

Restandardization is present in **both** parts, and therefore distinguishes nothing either.
`foot = 0.3048 × metre` is not a scale in any radix, which is what makes `foot` a second standard
rather than a scaled `metre` — and `nat = log₂e × bit`, `hartley = log₂10 × bit` are second standards
over a *count* label by exactly that construction. Both prefactors are exact closed forms. That a
constant is irrational says nothing about which part its family belongs to; `base_form` is a field on
`Unit` and never touches `Dimension`.

**So no conversion mechanism sorts families.** All three are present in the count part or in neither.
This is why §2's sort is not a property of conversion at all.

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

2. **Enumeration (the sort).** The metric part **is** the seven SI base quantities. Nothing joins it.
   Every family surviving layer 1 that is not one of the seven is a count label.

There is no admission procedure, because there are no applicants. Basis extension is the pathology
this ADR is about; a rule that *sorts* candidates into the basis still concedes that some belong
there. None do.

Applied:

| family | why | part |
|---|---|---|
| length, mass, time, current, temperature, luminous intensity | of the seven | metric |
| amount of substance | of the seven, **by convention** — retirement deferred (§7.8) | metric |
| **information** | not of the seven; `bit` is one unit, `nat`/`hartley` restandardize over it | **count** |
| currency | not of the seven | count |
| `each`, `event`, `request`, `flop`, `op`, `cycle` | not of the seven | count |
| angle, solid angle | — | neither; vetoed at layer 1 |
| ratio family (`percent`, `ppm`, …) | radix powers of unity | neither; dissolves to `Scale` |

The slippery slope closes by construction rather than by test. "Number of lawsuits" is not excluded
by taste and not excluded by a criterion either: it is not one of the seven, so it is a count label,
and count labels require no basis column and no agreement from anyone (§6.3).

**The seven are held by convention, not derivation.** The SI fixed them by treaty and ucon follows.
This ADR closes the `SI` basis; it does not close `Basis` as a type, and a future ADR arguing that
the seven should be six — the mole's base status is contested in metrology (§6.1, §7.8) — is a
change to the convention, not a violation of this rule.

## 3. Consequence for information

**`information` leaves the basis.** By §2 it is not one of the seven, so it is a count label. This is
the one seated member the rule unseats, and the demotion is the point rather than a casualty:
retiring currency on a rule that information also fails, while keeping information, would be an
inconsistency rather than a decision.

The shipped family corroborates it. Information as the catalog distributes it is `bit` plus one
power-of-two scaling, structurally indistinguishable from `apple` plus `dozen`. `Scale.of(2, 3)`
exists and renders `2^3`, so `byte` is a scaled `bit`, exactly as `kibibyte` is a scaled `byte`.

NIST TN 1943 reaches the same disposition independently: its Figure 3 places `Bit` under
`Count 1`, beside `Pixel` and `Molecule`, rather than under any measured dimension.

**`nat` and `hartley` still ship, as count-part units.** Entropy is real-valued — a biased coin
carries 0.81 bit — and IEC 80000-13 defines both as alternate standards over the bit. They are
restandardizations over a count label (§1), which costs nothing: `nat = log₂e × bit` and
`hartley = log₂10 × bit` are exact closed forms, carried on `Unit.base_form`, which never touches
`Dimension`. Neither is in the catalog today; both are owed (§9).

Nothing becomes unexpressible. `byte ↔ bit` is `Scale.of(2, 3)` — scaling, present in both parts.
`nat ↔ bit` is a `base_form` prefactor. The only thing the demotion removes is a basis column that
nothing needed.

Storage-bits and entropy-bits stay one family, related by an exact constant: a stored bit holds at
most one bit of entropy, by definition. `bit/s` continues to serve channel capacity and throughput
alike, and now carries `{bit: 1}` in its count part, which is what distinguishes it from `Hz` (§8).

## 4. What it delivers

| | |
|---|---|
| [#321](https://github.com/withtwoemms/ucon/issues/321) | `USD·kW/MW` — metric part cancels, count part keeps `usd¹`. Structural; needs neither composing kinds nor a basis column. |
| [#398](https://github.com/withtwoemms/ucon/issues/398) (currency instance) | `100 USD + 50 EUR` refuses because the count signatures differ — in stratum 1, unconditionally, with no `base_form` and no chart-stratum signature check. |
| `USD/yr → Hz` | refuses: `usd¹·time⁻¹` against an empty count part. |
| `count` tag | dissolves — `each` becomes a count label, not a kind on unity. |
| FX | stays a context edge; a non-constant factor was never dimensional. |
| migration | no basis-width change per new countable thing, ever; the count part is sparse. The one-time narrowing to seven (§7.2) is a separate, bounded cost. |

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
>>> UnitProduct({meter: 1.0, kW: 1.0, MW: -1.0}).dimension
Dimension(length)                                          # component survives
```

**The tag does not compose at all.** Q1's defect is not the zero vector it shares with `none`; it is
that the algebra cannot read it:

```python
>>> Dimension.pseudo('photon') * Dimension.pseudo('electron')
TypeError: Cannot multiply different pseudo-dimensions: photon and electron
>>> UnitProduct({photon: 1.0, second: -1.0}).dimension
Dimension(frequency)                                       # label gone; reads as Hz
```

Two counted labels cannot be multiplied, and a label that survives into a product is dropped — so
`photon/s` is indistinguishable from `Hz`, which is Blattner's example reproduced in the shipped
code.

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

## 6. Prior art and field impact

The two halves of this ADR's answer have different standing in the literature: the diagnosis is
established, the mechanism is not.

### 6.1 What the field already settled

**The SI concedes that counting is not measuring.** §2.3.3 separates quantities defined as "the
ratio of two quantities of the same kind" from those that "cannot be described in terms of the
seven base quantities of the SI, but have the nature of a count". §2.2.3 goes further: for counts
"the unit one may instead be regarded as a further base unit". Ian Mills states the split
directly — ratios "suggest we should think of 1 as a derived unit, whereas counting suggests the
concept of 1 as a base unit".

That is §2's layer 1 and the distinction it sorts on, in the SI's own words: ratios of same-kind
quantities are vetoed because `rad = m/m`, and what remains "has the nature of a count". What the SI
does *not* supply is layer 2 — §2.2.3's "further base unit" is the absorption route, which this ADR
declines (§8) and which §6.2 measures. This ADR does not discover the distinction. It mechanizes it,
and closes the basis the SI left open.

**The open label set is NIST's observation.** David Flater, *Architecture for Software-Assisted
Quantity Calculus* (NIST TN 1943, 2016), §6.2: a dimensionless-unit type system "must allow users
to add new types, since it is plainly impossible to catalog every possible counting unit." The
same section surveys what the field shipped instead — "adding an explicit base unit for 1,
treating radians as a special case, and allowing users to introduce arbitrary irreducible units"
— and notes the divergence creates "subtle problems for transfer of scientific data". ucon's
pseudo-dimension tags are the third workaround on that list.

**The defect is named by the CCU.** Peter Blattner (METAS, CCU delegate), *Quantities with the
unit one*: "For problems that includes quantities of unit one the concept of dimensional analysis
(as defined presently) gives little (or no) added value." His example is photon flux against
electron flux — both `s⁻¹`, so quantity calculus "allows" adding them, a sum with "no physical
meaning", while their ratio is a meaningful quantum efficiency. Three working groups are
currently chartered on the question (CCU-TG-ADQSIB, CCU-WG-CMT, JCGM-WG2:VIM). It is open, not
decided.

**Two of this ADR's more contentious dispositions are NIST's too.** TN 1943 Figure 3 places `Bit`
under `Count 1` rather than under a measured dimension, independently reaching §3's conclusion that
information is a count label and not a basis component. Figure 4 places the mole beside the SI
prefixes as a "unitized scaling factor": "when ¹²C is treated as a counting unit …, the mol in
mol ¹²C functions the same way as the k in km." §1's *scaling* row says the same, and §7.8's
deferral on the mole is a concession to compatibility against that reading rather than a defence of
it.

### 6.2 Why the alternative routes looked justified, measured

Three routes exist. Each was built in ucon and run against Blattner's example and the currency
case, on `main` at `d389ebb`.

| route | taken by | `3 photon/s + 5 electron/s` | `100 USD + 50 EUR` |
|---|---|---|---|
| counts on the zero vector | the SI; ucon's pseudo-tags | `<8.0 photon/s>` | — |
| one base column for counted entities | Dybkaer; mp-units' `dim_currency` | `<8.0 photon/s>` | `<150.0 USD>` |
| one column per counted label | Mohr & Phillips (2015), Table III | refuses | refuses |

**A single column does not fix the defect the CCU cites.** Collapsing every countable into one
component makes photons and electrons the same dimension, so the meaningless sum is still
admitted and the meaningful ratio still goes dimensionless:

```python
# one "entities" column, photon and electron both on it
>>> UnitProduct({photon: 1.0, electron: -1.0}).dimension
Dimension(derived(dimensionless))
>>> UnitProduct({USD: 1.0, EUR: -1.0}).dimension
Dimension(derived(dimensionless))
```

This is the measured answer to "why not simply add a ninth component". A ninth component is not a
smaller count signature; it is a different and insufficient thing.

**mp-units' route is sound in C++ and unsound here, structurally.** mp-units declares
`inline constexpr struct dim_currency final : base_dimension<"$"> {}` and makes each currency a
`named_unit<"EUR", kind_of<currency>>`, then relies on the *unit* types being distinct:
`static_assert(!std::equality_comparable_with<quantity<euro, int>, quantity<us_dollar, int>>)`.
Its documentation states the trade: most libraries either make all units of a quantity mutually
convertible by a fixed ratio, which is "impossible for FX", or give each currency its own
dimension, which "breaks dimensional equations" — and mp-units "threads this needle with
`kind_of<currency>`".

The needle does not thread here. `Number.__add__` gates on
`self.unit.dimension != other.unit.dimension`, then on `base_form` normalizability. There is no
unit-identity guard, and ADR 009's strata do not place one at stratum 1. The C++ answer's safety
comes from its host language carrying the unit in the type, not from the metrology, and does not
transfer. `<150.0 USD>` above is what that design yields in ucon.

**mp-units leaves the ratio unaddressed.** Its exchange helper returns
`quantity<euro / us_dollar>`, while its dimensionless-quantities page states that "dividing two
quantities of the same dimension always results in a quantity with the dimension being
dimension_one" and warns that units in terms of one "will be addable, subtractible, comparable,
and convertible with one". An FX rate convertible with a bare number is Blattner's defect one
stratum along.

**Haskell `dimensional` tried this ADR's shape and recorded why it hurt.** Its `Extensible` module
is a fixed seven-slot `Dim l m t i th n j` wrapped in an open chain of tagged extensions,
`data DExt a n d` — a closed metric core beside an open label part. Its own documentation states
the defect: "Exrended dimensions must adhere to a strict ordering in order to be compatible in
terms of e.g. multiplication… This makes it difficult to add extra dimensions without full
knowledge of all extra dimension one will be interacting with." Current `dimensional` ships a
fixed seven-slot `Dim` and no extensible module.

That defect is *ordering*, and it reproduces here: widening the basis yields
`BasisMismatch: Cannot unify vectors from different bases: 'SI+entities' and 'SI'`, and §5's
embedding transforms are exactly the "full knowledge" the Haskell note warns about. A sparse map
keyed by label has no ordering to agree on. That is the one respect in which the count part is
better-founded than `DExt` rather than merely different.

**Measured, the column route requires agreement on more than the label.** Two parties who have never
communicated each extend the basis with the label they need:

```python
>>> photon_on('SI+photon') * electron_on('SI+electron')
BasisMismatch: Cannot unify vectors from different bases: 'SI+photon' and 'SI+electron'
>>> photon_on('SI+photon') * photon_on('SI+photon+apple')
BasisMismatch: Cannot unify vectors from different bases: 'SI+photon' and 'SI+photon+apple'
>>> photon_on('SI+photon') == photon_on('SI+photon+apple')
False
```

The second case is the one that matters: the two parties **agree on the symbol** `photon` and still
cannot compose, because a basis column is positional and agreement must cover the entire column set.
That is why this route needs ratification, and §6.3 is where the consequence is drawn out.

**The `units` package shows the opposite extreme.** Its basis is fully open — any user type with
`instance Dimension` is a dimension — and it assumes a fixed ratio between units of one dimension
(`conversionRatio :: unit -> Rational`). An open basis with no membership criterion is §8's
declined *dynamically extended `Basis`*; the fixed-ratio assumption is what §1's third row denies.

### 6.3 The objection that stopped the field, answered

Quincey's comment on Mohr & Phillips is the only direct attack on this ADR's shape in the
literature, and it has not been answered:

> if every countable quantity is given a symbol, the SI system of units will become very messy,
> continually adding new symbols that require international agreement. If the symbol is supposed to
> give a complete description of what has been counted, we would soon need to employ new alphabets,
> and the approach would become unworkable.

**He is right, and the clause that makes him right is "require international agreement."** That
requirement is a property of representing a label as a *basis column*, not of per-label counting.
§6.2 measures it: two parties who agree on the symbol still cannot compose, because a column is
positional and agreement has to cover the entire column set. Ratification is exactly what that
needs, and Quincey — reading Table III as a proposal for SI symbols, which is what it was — read it
correctly.

A free commutative group over labels has no column set to agree on. Composition is pointwise
exponent addition over the union of keys:

```python
>>> # party X knows only 'photon'; party Y knows only 'electron'; no shared registry
>>> PH * EL
{electron^1, photon^1}
>>> PH / EL                        # Blattner's quantum efficiency, retained
{electron^-1, photon^1}
>>> (PH * EL) * {'lawsuit': 1}     # a label neither party ever declared
{electron^1, lawsuit^1, photon^1}
>>> _ / {'lawsuit': 1}
{electron^1, photon^1}
```

Associativity, commutativity and inverses hold over a label set nobody enumerated. And the label is
**data, not schema** — ucon already serializes it into the value:

```python
>>> _serialize_dimension(Dimension.pseudo('lawsuit'))
{'basis': 'SI', 'vector': [0, 0, 0, 0, 0, 0, 0, 0], 'tag': 'lawsuit'}
```

No column, no schema entry, no enumeration, nothing to ratify. (The vector is eight wide today and
becomes seven by §3; the label's status as a value is unaffected either way.)

**QUDT and Pint are the objection realized.** QUDT carries one fixed `qudt:dimensionlessExponent`
and new exponent properties are not user-definable without revising the ontology; Pint's
`photon = [photon]` mutates the registry to install a base dimension. Both make the label schema.
This ADR does not, and that is the whole of the answer.

What remains is ordinary identifier agreement. Two parties who *mean* the same count must still
spell it alike — `photon`, `ph` and `quantum` are three distinct generators and will not unify,
which is the gate working rather than failing. But the repair is a local relabel, a pure value map
needing no knowledge of the counterparty's other labels, where repairing a *basis* disagreement
needs a transform built with full prior knowledge of both column sets. The agreement a column name
in a CSV requires is not the agreement a base unit requires, and only the second one needs a treaty.

### 6.4 What this ADR adds

The pair is not new, and this ADR claims priority on nothing. The SI conceded the diagnosis (§6.1)
and Mohr & Phillips proposed per-label counting units in 2015 (§6.2). What is absent is not the
idea but the mechanism: **no system installable today holds the metric basis at seven and carries
counting in a second algebra.** Two properties are what make that possible.

1. **The count part is an algebra, not a taxonomy.** Every prior treatment of counts classifies:
   NIST's subtype lattice over unit 1, mp-units' `kind_of` and `strict_kind`, `dimensional`'s type
   tags. A classification does not cancel. NIST is explicit that generalizing `rad` up to `1`
   "discards the 'per what' information", and calls its model "not a complete solution; rather, it
   is a compromise". A free commutative group over the label set makes `usd·apple⁻¹ × apple → usd`
   fall out of composition with no generalization step and no registry — which is what #321 needs
   and what a lattice cannot supply.

   Measured, the two routes that ship each concede something structural. Pint offers both and
   nothing between: `count` and `bit` are *dimensionless named units*, which retain through
   composition — `1 count·kW/MW → 0.001 count`, the #321 behaviour — while gating nothing.

   ```python
   >>> Q(1,'count') + Q(1,'radian')
   2 count
   >>> Q(5,'mol*count/meter**2/second') + Q(1,'mol/meter**2/second')
   6 count * mole / meter ** 2 / second
   ```

   Its other route, `photon = [photon]`, gates correctly and installs `[photon]` beside `[length]`
   in the dimensionality. Astropy pays differently again: any labelled quantity reports
   `physical_type: unknown`, its own builtins `ct`, `photon` and `adu` included, and `.si` fails with
   `Unit usd_ can not be decomposed into the requested bases`. The count signature gates like Pint's
   `[photon]` and keeps the basis at seven like Pint's `count`.

2. **The metric basis is closed, and the extensible part is not the basis.** NIST says the set must
   be extensible and not what belongs in it. Dybkaer adds one base quantity and does not sort within
   it. Jonsson's quantity spaces require a finite basis, and his commensurability relation —
   `x ∼ y` iff `α·x = β·y` for some scalars — holds trivially for USD and EUR at any instant, so it
   does not sort currency out. §2 needs no such criterion at all: the metric part is the seven SI
   base quantities, held by convention and not derived, nothing joins it, and every family surviving
   layer 1 that is not one of the seven is a count label. Membership is settled by enumeration, and
   extensibility lives in the count part — where §6.3 measures that it costs no agreement from
   anyone.

The diagnosis belongs to Mills, Flater and Blattner, and this ADR is stronger for resting on it:
the question in §0 is one the CCU has chartered working groups on and has not closed.

**Sources.** SI Brochure 9th ed. §§2.2.3, 2.3.3; VIM3 (JCGM 200:2012) §1.8 notes 3–4;
P. Blattner, *Quantities with the unit one*, CCU/CCQM workshop; D. Flater, *Architecture for
Software-Assisted Quantity Calculus*, NIST TN 1943 (2016) §6; P. Mohr & W. Phillips,
*Dimensionless units in the SI*, Metrologia 52 (2015) 40–47 (arXiv:1409.2794), Table III and
eqs. (30)–(33); P. Quincey, *Comment on "Dimensionless units in the SI"*, arXiv:1505.07230;
J. Kogan, *An Alternative Path to a New SI (Part 1: On Quantities With Dimension One)*;
R. Dybkaer, *Units for quantities of dimension one*, Metrologia 41 (2004) 69; D. Jonsson,
*Magnitudes, Scalable Monoids and Quantity Spaces*, arXiv:2108.02106; mp-units currency and
dimensionless-quantities documentation; Haskell `dimensional`
`Numeric.Units.Dimensional.Extensible`; Haskell `units` `Data.Metrology`; QUDT `qkdv` dimension
vectors and `qudt:dimensionlessExponent`; Pint 0.26.2 and astropy 8.0.3, measured this session.

## 7. Consequences and costs

1. **`Dimension` equality, hash, resolution, rendering and the TOML schema all change.**
   `__post_init__` currently hashes `(vector, tag)`; that becomes `(vector, count_signature)` with
   the tag gone. This is 3.0.0-sized, comparable to or larger than the basis rename.
2. **The basis narrows from eight components to seven.** `information` leaves by §3. Every
   serialized dimension vector in existence has eight entries and becomes invalid; `Basis`, `Vector`,
   every `BasisTransform` matrix over the SI basis, the generated stubs and the TOML schema all move
   together. This is the largest migration in the ADR and it is strictly breaking — `FORMAT_VERSION`
   2.0 has to carry a reader for the eight-wide form or v2.x data does not load.
3. **`Scale` may admit arbitrary integer bases.** Today it is restricted to 2 and 10, so `dozen`,
   `gross`, `score`, `ream`, `case` and `pair` are inexpressible. #390 already made `Scale` a
   registry over `(base, power)`, so this is a validation change rather than a redesign. Note that
   §2's sort no longer depends on it: the earlier membership test asked whether a ratio was
   expressible as a `Scale`, and enumeration asks nothing of `Scale` at all. This is now wanted for
   the units themselves, not required by the rule — scope that no roadmap row covers, and the one
   consequence this ADR downgrades rather than adds.
4. **`nat` and `hartley` ship as count-part units**, per §3, with `base_form` prefactors `log₂e` and
   `log₂10`. They are owed because the catalog lacks them, not because any column depends on them.
5. **Rendering needs a convention for mixed parts** — what `derived(usd/length²·mass/time²)` reads
   as, and how a bare count signature prints.
6. **Do not model the count part as a `Basis`.** The fixed-width assumption and the
   `BasisTransform` matrices are precisely what an open label set breaks, and §6.2 now measures the
   consequence: two parties agreeing on the label still collide on the column set. Reaching for
   `[bases.X]` is how the absorption route began.
7. **Kinds are still required** for same-signature refinement — `revenue` vs `expense`, both `usd`.
   This ADR refines stratum 1 and does not touch ADR 009's four strata.
8. **`mole` keeps its base status, and this ADR defers the question rather than settling it.** The
   mole is one of the seven, so §2 seats it like the others — but §2 holds the seven by convention
   rather than by derivation, and the convention is contested here specifically. NIST reads `mol` as
   a unitized scaling factor (§6.1), Kogan argues amount of substance "should be excluded from the
   set of base quantities of the ISQ", and the 2019 redefinition fixed the mole as a count of a
   stated number of entities. Moving it now would break every chemistry calculation's dimension and
   take the basis to six, which is a second breaking change riding on this one. **Retiring the
   mole's base status is a successor ADR, sequenced after this one, and nothing here presumes its
   outcome.** The unit survives either way, as `foot` survives without `length` being renamed.
9. `usd/apple` and `usd/orange` will not add. That is correct, and will be filed as a bug.

## 8. Declined alternatives

- **Currency as a basis component** (013 §2–§3) — installs a dimension whose canonical units do not
  interconvert, which is the one property every other dimension has and the dimension stratum exists
  to supply. 013 concedes the non-convertibility directly: *"no conversion path between distinct
  canonical units; FX is a context edge and `+` never consults a graph."* Also imposes a fixed width
  on an open set. This is mp-units' route, and §6.2 measures what it yields here: `100 USD + 50 EUR`
  returns `<150.0 USD>`, because ucon guards addition on the dimension and mp-units guards it on the
  C++ unit type.
- **Currency as a kind on unity** (011, and 013 §7's route for `count`) — a registry, so it is wrong
  by omission every time a unit is added, and it needs composing kinds (§4, v3.2.0) before
  `kWh × USD/MWh` keeps its identity. The count part is total by construction and available sooner.
- **Tags that compose** (#321) — declined in 013 §7 and still declined: an algebra bolted onto a
  mechanism that should not exist.
- **A seven-component basis with kinds carrying everything** — this ADR *adopts* the seven-component
  basis (§3); what is declined is the second half. Kinds carrying the count need a complete default
  kind lattice that gates `.to()`, which does not exist — 013 §4 records that one formula ships. It
  also means accepting `bit/s → Hz` for two majors, and that cost does **not** transfer to the route
  taken here: `bit/s` carries `{bit: 1}` in its count part against `Hz`'s empty one, so the two never
  collapse. The count signature delivers the narrow basis without the lattice and without the
  collapse.
- **The label in the prose rather than in the quantity** (Quincey, §6.3) — "with countable quantities
  the number is left to stand by itself", accompanied by "a fit-for-purpose set of words describing
  the quantity". This is the field's working answer and it is what ucon ships today; §5 measures what
  it yields: `USD·kW/MW` returns `Dimension(none)`, and the words are then the only thing still
  holding `usd`, which no algebra reads. It answers the governance objection by conceding #321.
- **Modelling the count part as a dynamically extended `Basis`** — breaks fixed width and every
  `BasisTransform` matrix. See §7.6.
- **Splitting storage-bits from entropy-bits** — they are related by an exact constant (a stored bit
  holds at most one bit of entropy, by definition), and splitting breaks `bit/s` serving channel
  capacity and throughput alike.

## 9. Issues

| | disposition |
|---|---|
| [#321](https://github.com/withtwoemms/ucon/issues/321) | resolved by the count part, not by the basis; milestone moves from v3.0.0 to wherever the count signature lands |
| [#292](https://github.com/withtwoemms/ucon/issues/292) | re-scoped again: currency is a count label, not a basis component. The chart-stratum half — self-referential `base_form`s so cents work — survives; `[bases.SI-currency]` and its two `BasisTransform`s do not. |
| [#398](https://github.com/withtwoemms/ucon/issues/398) | its currency instance is resolved structurally; the general same-fiber axis is not, and wants splitting the way #399 was split out of #321 |
| [#323](https://github.com/withtwoemms/ucon/issues/323) | unchanged and still wanted — a loaded package's basis graph must reach dimension arithmetic — but demoted from prerequisite to ergonomics |
| new | `Scale` restricted to bases 2 and 10; `dozen`, `gross`, `score`, `ream` inexpressible. Wanted for the units; no longer required by §2 (§7.3) |
| new | `nat` and `hartley` absent from the catalog. They ship as count-part units with `base_form` prefactors `log₂e` and `log₂10` (§3) |
| new | the eight-to-seven basis narrowing and its `FORMAT_VERSION` 2.0 reader for eight-wide vectors (§7.2) |
| new | discarding a count label is reachable but not discoverable — `6 each / 2 each → 3.0` works while `Number(3, each).to(UnitProduct({}))` raises `DimensionMismatch`. A spelling question, not a missing operation (§8) |
| new | retirement of the mole's base status — successor ADR, sequenced after this one (§7.8) |

## 10. Roadmap

The count signature **is** the retirement content for `count` and `currency`, so it cannot be
sequenced apart from the tag retirement. `ratio` still dissolves to `Scale` and the angle family
still becomes kinds on unity, by routes 013 settled and this ADR leaves untouched.

| release | change |
|---|---|
| v2.6.0 | drops `[bases.SI-currency]` and the embedding transforms. Keeps #323 and the self-referential currency `base_form`s. The denomination signature check becomes redundant once count signatures land and should be built only if v2.6.0 ships first. |
| v3.0.0 | the count signature; the basis rename; **`information` demoted and the basis narrowed to seven**; `nat` and `hartley` as count-part units; `ratio` → `Scale`; angle family → kinds on unity; `FORMAT_VERSION` 2.0 carries the pair and reads eight-wide vectors. `Scale` over arbitrary integer bases is wanted here but no longer gates the rule (§7.3). |
| v3.2.0 | unchanged — composing kinds (013 §4) remains wanted for same-signature refinement; it is no longer on #321's path. |

The ROADMAP rows for v2.6.0 and v3.0.0 are rewritten by this ADR's acceptance (2026-12-24), and no
longer carry pointers.

**One consequence lands earlier than v2.6.0.** v2.4.3 held the count units — `each`, `flop`, `op`,
`instruction`, `cycle`, `request`, `event` — out of deprecation rung one because "their migration
targets are kinds on unity and the transform stratum, which land at v3.2.0, and a warning that
cannot name a path a caller can take is noise." §4 moves that target: `count` dissolves and `each`
becomes a count label rather than a kind on unity, landing at v3.0.0. The path those units lacked now
exists one major sooner, so they become eligible for rung two at **v2.5.0** under the rule as
written. That is this ADR's only effect on the next release.
