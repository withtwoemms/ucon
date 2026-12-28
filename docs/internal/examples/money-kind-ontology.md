# A Money Ontology Across the Strata

This example demonstrates how to author an ontology whose semantics the type
system then enforces, and — the harder half — how to decide **which stratum**
each distinction belongs to.

The governing idea:

> Licensing supplies provenance, the lattice supplies semantics.

A `ConversionContext` contributes exactly one fact: this edge carries a date.
Every semantic question is answered by the trees you wrote.

## Scenario: Amounts of Money

Money is the sharpest case for the kind stratum, because three different
distinctions all get called "a dollar amount" and only one of them is a kind.
Of a figure on a balance sheet you can ask:

- **What is it counted in?** Dollars, euros. The *denomination*.
- **What form is the money in?** Currency, a commodity, a bank deposit.
- **What is it doing in the account?** Income, a holding, a liability.

None of the three can be read off the others. A commodity holding denominated in
USD is a coherent, fully-specified thing, and it needs one coordinate on each.

## Which stratum carries what

ADR 009 §3 names four strata. Money uses three of them:

| Distinction | Stratum | Carrier | Refuses on |
|---|---|---|---|
| denomination | dimension | the count signature (ADR 014) | incompatible labels |
| form | aspect | an `Aspect` family (ADR 008) | family conflict |
| role | kind | the `Kind` lattice | different trees; LCA `refuse` |

The fourth stratum, **chart**, carries datums and offsets — gauge versus
absolute pressure, Celsius versus kelvin. Money has no chart distinction, which
is why it does not appear below.

Putting any two of these in one stratum forces the duplication that the final
section measures.

### The interposition that looks right

A reader meeting the role tree below asks where `currency` went, since currency
is plainly a category of money. Interposing it as the sole child of `money` —
`money → currency → {income, holding, liability}` — costs nothing behaviourally
and reads well: `money` and `currency` stop being the same node, and the two
refusals then separate, `currency` for a role mismatch against `money` for a
category mismatch.

It is declined because form is an aspect, not a kind. A `currency` node above
the roles asserts that every role beneath it is a currency amount, and
`AGI #commodity` — adjusted gross income received as compensation in kind — is a
counterexample the aspect stratum is there to express. Worse, nothing
cross-checks a kind against an aspect, so the contradiction is silent:

```
<5000.0 USD [adjusted_gross_income] #commodity>
   kind ancestry: ['adjusted_gross_income', 'income', 'currency', 'money']
   aspects:       ['commodity']
   no exception raised
```

The interposition is sound in a world with exactly one form of money. It becomes
a representable, meaningless state as soon as there are two.

## The role lattice

```
money                              REFUSE
├── income                         REFUSE
│   ├── gross_income
│   ├── adjusted_gross_income
│   └── taxable_income
├── holding                        LCA
│   ├── reserve_balance
│   └── restricted_balance
└── liability                      LCA
    ├── principal
    └── accrued_interest
```

Each `join_policy` is an assertion the author is making:

- `income` is **`REFUSE`** because gross, adjusted and taxable income are three
  reports of one flow. Adding two of them double-counts, so no such sum may be
  reported as "income."
- `holding` and `liability` are **`LCA`** because distinct balances genuinely
  total — principal plus accrued interest is a meaningful total liability.
- `money` is **`REFUSE`** at the root, so nothing crosses between the families.
  An income plus a holding has no name.

```python
from ucon import Aspect, ContextEdge, ConversionContext, Dimension
from ucon import Kind, KindLattice, Number, Unit
from ucon import active_system, use, using_context, units as U
from ucon.formulas import FormulaRegistry, KindFormula
from ucon.formulas.types import Operation
from ucon.kinds import JoinPolicy
from ucon.maps import LinearMap

COUNT = Dimension.count

MONEY = Kind("money", dimension=COUNT, join_policy=JoinPolicy.REFUSE)

INCOME = Kind("income", dimension=COUNT, parent=MONEY, join_policy=JoinPolicy.REFUSE)
GROSS = Kind("gross_income", dimension=COUNT, parent=INCOME)
AGI = Kind("adjusted_gross_income", dimension=COUNT, parent=INCOME)
TAXABLE = Kind("taxable_income", dimension=COUNT, parent=INCOME)

HOLDING = Kind("holding", dimension=COUNT, parent=MONEY, join_policy=JoinPolicy.LCA)
RESERVE = Kind("reserve_balance", dimension=COUNT, parent=HOLDING)
RESTRICTED = Kind("restricted_balance", dimension=COUNT, parent=HOLDING)

LIABILITY = Kind("liability", dimension=COUNT, parent=MONEY, join_policy=JoinPolicy.LCA)
PRINCIPAL = Kind("principal", dimension=COUNT, parent=LIABILITY)
ACCRUED = Kind("accrued_interest", dimension=COUNT, parent=LIABILITY)

# Rates, for the composition section below.
RATE_DIM = COUNT / U.year.dimension
DURATION = Kind("duration", dimension=U.year.dimension)
INCOME_RATE = Kind("income_rate", dimension=RATE_DIM, join_policy=JoinPolicy.REFUSE)
AGI_RATE = Kind("agi_rate", dimension=RATE_DIM, parent=INCOME_RATE)
GROSS_RATE = Kind("gross_rate", dimension=RATE_DIM, parent=INCOME_RATE)

MONEY_KINDS = KindLattice([
    MONEY, INCOME, GROSS, AGI, TAXABLE,
    HOLDING, RESERVE, RESTRICTED, LIABILITY, PRINCIPAL, ACCRUED,
    DURATION, INCOME_RATE, AGI_RATE, GROSS_RATE,
])

# Units denominate; they declare no kind of their own.
USD = Unit(name="USD", dimension=COUNT)
EUR = Unit(name="EUR", dimension=COUNT)
```

`lca` reports the family two kinds share and the policy that family declares.
This is the whole of what the lattice knows, and every rule below consults it:

```python
with use(active_system(), kinds=MONEY_KINDS):
    MONEY_KINDS.lca(GROSS, AGI)
    # (Kind('income', parent='money'), <JoinPolicy.REFUSE: 'refuse'>)

    MONEY_KINDS.lca(PRINCIPAL, ACCRUED)
    # (Kind('liability', parent='money'), <JoinPolicy.LCA: 'lca'>)

    MONEY_KINDS.lca(RESERVE, GROSS)
    # (Kind('money'), <JoinPolicy.REFUSE: 'refuse'>)
```

### Addition answers the lattice, not the unit

Every term below is a `USD` amount. The unit never decides the outcome:

```python
with use(active_system(), kinds=MONEY_KINDS):
    Number(3.0, USD, kind=RESERVE) + Number(2.0, USD, kind=RESTRICTED)
    # <5.0 USD [holding]>

    Number(1000.0, USD, kind=PRINCIPAL) + Number(42.0, USD, kind=ACCRUED)
    # <1042.0 USD [liability]>

    Number(1e6, USD, kind=GROSS) + Number(78e4, USD, kind=AGI)
    # JoinRefused: parent 'income' has JoinPolicy.REFUSE

    Number(3.0, USD, kind=RESERVE) + Number(2.0, USD, kind=GROSS)
    # JoinRefused: parent 'money' has JoinPolicy.REFUSE
```

### Claims answer the lattice too

A claim asks "does this value support being called that?" — a different question
from the join, and one the tree also answers. A claim may restate the current
kind, or weaken it to an ancestor whose policy permits standing for its
children. It may not strengthen a kind, nor exchange one for a sibling:

```python
with use(active_system(), kinds=MONEY_KINDS):
    Number(3.0, USD, kind=RESERVE).to(USD, kind=HOLDING)
    # <3.0 USD [holding]> — `holding` is LCA, so it may stand for its children

    Number(1e6, USD, kind=GROSS).to(USD, kind=INCOME)
    # KindClaimRefused — `income` is REFUSE; the author declined to let it stand
    # for gross, adjusted and taxable alike

    Number(3.0, USD, kind=RESERVE).to(USD, kind=RESTRICTED)
    # KindClaimRefused — a sibling swap is not implied by what is held
```

### A dated rate re-denominates without re-kinding

The FX table knows the price of a dollar in euros on one day. It knows nothing
about what the money is, so the kind rides through untouched:

```python
FX = ConversionContext(
    name="ecb-2026-12-27",
    description="ECB reference rates, 27 December 2026",
    contingent=True,
    edges=(ContextEdge(src=USD, dst=EUR, map=LinearMap(0.9214)),),
)

with use(active_system(), kinds=MONEY_KINDS):
    with using_context(FX):
        Number(1e6, USD, kind=RESERVE).to(EUR)
        # <921400.0 EUR [reserve_balance]>

        Number(1e6, USD, kind=GROSS).to(EUR)
        # <921400.0 EUR [gross_income]>
```

This is the division of labor in one line of output. The context supplied the
rate and its date; the lattice kept the meaning.

> Currency units here declare no `default_kind`. Under ADR 014 denomination is a
> **count label** at the dimension stratum, where `100 USD + 50 EUR` refuses
> without a `base_form` or a signature check; occupying the kind slot with the
> denomination would leave nowhere to say what the money is. The count signature
> ships at v3.0.0; see #292 and #444.

## The form family

Form lives at the aspect stratum. `LCA` at the root is the author declaring that
mixed-form totals are meaningful:

```
form                                    LCA
├── currency
├── commodity
└── deposit
```

```python
FORM = Aspect("form", join_policy=JoinPolicy.LCA, applies_to=frozenset({"*"}))
CURRENCY_F = Aspect("currency", parent=FORM)
COMMODITY_F = Aspect("commodity", parent=FORM)
DEPOSIT_F = Aspect("deposit", parent=FORM)
```

Adjusted gross income is constituted by several forms at once — wages in
currency, compensation in kind, interest credited to a deposit. Aggregating them
moves exactly one coordinate:

```python
with use(active_system(), kinds=MONEY_KINDS):
    Number(60000.0, USD, kind=AGI, aspects=[CURRENCY_F]) \
        + Number(5000.0, USD, kind=AGI, aspects=[COMMODITY_F])
    # <65000.0 USD [adjusted_gross_income] #form>

    Number(60000.0, USD, kind=AGI, aspects=[CURRENCY_F]) \
        + Number(1000.0, USD, kind=AGI, aspects=[CURRENCY_F])
    # <61000.0 USD [adjusted_gross_income] #currency>

    Number(60000.0, USD, kind=AGI, aspects=[CURRENCY_F]) \
        + Number(80000.0, USD, kind=GROSS, aspects=[CURRENCY_F])
    # JoinRefused — the role mismatch still refuses
```

The kind survives, and the form degrades to `#form` — "mixed, unspecified" —
rather than claiming a specificity the total does not have. Same-form sums keep
the specific form.

## Why form does not belong in the role tree

Folding the aspect axis into the kind lattice duplicates every role under every
form (`currency_agi`, `commodity_agi`, `deposit_agi`), and AGI's own
constituents then meet *above* the roles. Measured both ways:

```
root REFUSE:  currency part + commodity part   JoinRefused
root LCA:     currency part + commodity part   <65000.0 USD [money]>
                   + deposit part              <66200.0 USD [money]>
```

With `REFUSE`, AGI cannot be assembled from its own parts — it is
unrepresentable. With `LCA`, the parts sum but arrive as `[money]`: the role is
destroyed by the very aggregation that constitutes it. Neither setting survives,
which is the argument for the split.

## Composition

Rates are not a separate problem. A kind whose dimension matches a composed unit
attaches and behaves normally, and a declared `KindFormula` derives the composed
kind under `÷`:

```python
RATES = FormulaRegistry([
    KindFormula(
        name="agi_per_year",
        expression="AGI / t",
        input_kinds={"AGI": AGI, "t": DURATION},
        output_kind=AGI_RATE,
        operation=Operation.DIVIDE,
        commutative=False,
    ),
    KindFormula(
        name="gross_per_year",
        expression="G / t",
        input_kinds={"G": GROSS, "t": DURATION},
        output_kind=GROSS_RATE,
        operation=Operation.DIVIDE,
        commutative=False,
    ),
])

with use(active_system(), kinds=MONEY_KINDS, formulas=RATES):
    year = Number(1.0, U.year, kind=DURATION)

    Number(60000.0, USD, kind=AGI) / year
    # <60000.0 USD/yr [agi_rate]>

    Number(80000.0, USD, kind=GROSS) / year
    # <80000.0 USD/yr [gross_rate]>

    (Number(60000.0, USD, kind=AGI) / year) + (Number(1000.0, USD, kind=AGI) / year)
    # <61000.0 USD/yr [agi_rate]>

    (Number(60000.0, USD, kind=AGI) / year) + (Number(80000.0, USD, kind=GROSS) / year)
    # JoinRefused — the role distinction survives composition
```

Note what this costs: `agi_rate` and `gross_rate` are hand-declared kinds in a
parallel tree that mirrors `income`, wired to it by two hand-declared formulas,
one per direction. Nothing structural says `income_rate` *is* `income / duration`,
so the policies have to be restated. ADR 013 §4 (*Kinds compose*, retained
unchanged by ADR 014) specifies the replacement — a normal-form `DerivedKind`
over a factor multiset, with formulas demoted from mandatory declarations to
cosmetic names — scheduled for v3.2.0. Until then, composed kinds are declared
rather than derived.

## Authoring Notes

- The families are only as tight as the tree. Hanging `gross_income` and
  `reserve_balance` directly off `money` would place both in one family and admit
  comparisons the author did not intend. Cutting families finely is how intent
  gets expressed, and keeping them consistent is the author's responsibility —
  the type system enforces the ontology, it does not supply one.
- `join_policy` is declared on the **parent**, because it answers a question
  about that parent's children standing in for one another.
- One policy serves both the join and the claim. Setting a family to `LCA` to
  permit weakening a claim onto it also permits summing its children; there is
  no way to have one without the other.
- Beware a name that collapses strata. "Petrodollar" encodes a role (a holding),
  a form (currency), a denomination (USD) and a purpose (oil settlement) in one
  word; as a `Kind` it would silently assert a denomination that an FX conversion
  had just changed. Decomposed, it is `reserve_balance` with `#currency` in
  `USD`, and the purpose is a second aspect family or out of scope.
