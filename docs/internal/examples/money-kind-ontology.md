# A Money Ontology with Kinds of Quantity

This example demonstrates how to author a kind lattice whose semantics the type
system then enforces — what may be added, what may be claimed, and what a dated
conversion is allowed to leave alone.

The governing idea:

> Licensing supplies provenance, the lattice supplies semantics.

A `ConversionContext` contributes exactly one fact — this edge carries a date.
Every semantic question is answered by the tree you wrote.

## Scenario: Amounts of Money

Money is the sharpest case for kinds, because two different things get called
"a dollar amount" and only one of them is the unit.

- **The unit denominates.** `USD` and `EUR` are the currency.
- **The kind qualifies.** A petrodollar, a reserve balance, gross income and
  adjusted gross income are all dollar amounts, and they are not
  interchangeable.

Putting the currency in the kind collapses the distinction: it leaves no way to
say that converting dollars to euros changes the denomination but not what the
money *is*.

## The Tree

```
money                              REFUSE
├── income                         REFUSE
│   ├── gross_income
│   ├── adjusted_gross_income
│   └── taxable_income
├── holding                        LCA
│   ├── petrodollar
│   └── reserve_balance
└── liability                      LCA
    ├── principal
    └── accrued_interest
```

Each `join_policy` is an assertion the author is making:

- `income` is **`REFUSE`** because gross, adjusted and taxable income are three
  reports of one flow. Adding them double-counts, so no sum of two of them may
  be reported as "income."
- `holding` is **`LCA`** because petrodollars and reserve balances are distinct
  balances that genuinely add up to total holdings.
- `liability` is **`LCA`** for the same reason: principal plus accrued interest
  is a meaningful total liability.
- `money` is **`REFUSE`** at the root, so nothing crosses between the three
  families. An income plus a holding has no name.

## Implementation

```python
from ucon import ContextEdge, ConversionContext, Dimension, Kind, KindLattice
from ucon import Number, Unit, active_system, use, using_context
from ucon.kinds import JoinPolicy
from ucon.maps import LinearMap

COUNT = Dimension.count

MONEY = Kind("money", dimension=COUNT, join_policy=JoinPolicy.REFUSE)

INCOME = Kind("income", dimension=COUNT, parent=MONEY, join_policy=JoinPolicy.REFUSE)
GROSS = Kind("gross_income", dimension=COUNT, parent=INCOME)
AGI = Kind("adjusted_gross_income", dimension=COUNT, parent=INCOME)
TAXABLE = Kind("taxable_income", dimension=COUNT, parent=INCOME)

HOLDING = Kind("holding", dimension=COUNT, parent=MONEY, join_policy=JoinPolicy.LCA)
PETRO = Kind("petrodollar", dimension=COUNT, parent=HOLDING)
RESERVE = Kind("reserve_balance", dimension=COUNT, parent=HOLDING)

LIABILITY = Kind("liability", dimension=COUNT, parent=MONEY, join_policy=JoinPolicy.LCA)
PRINCIPAL = Kind("principal", dimension=COUNT, parent=LIABILITY)
ACCRUED = Kind("accrued_interest", dimension=COUNT, parent=LIABILITY)

MONEY_KINDS = KindLattice([
    MONEY, INCOME, GROSS, AGI, TAXABLE,
    HOLDING, PETRO, RESERVE, LIABILITY, PRINCIPAL, ACCRUED,
])

# Units denominate; they declare no kind of their own.
USD = Unit(name="USD", dimension=COUNT)
EUR = Unit(name="EUR", dimension=COUNT)

# A dated table. `contingent=True` is the date, and nothing more.
FX = ConversionContext(
    name="ecb-2026-12-27",
    description="ECB reference rates, 27 December 2026",
    contingent=True,
    edges=(ContextEdge(src=USD, dst=EUR, map=LinearMap(0.9214)),),
)
```

### Families

`lca` reports the family two kinds share, and the policy that family declares.
This is the whole of what the lattice knows, and it is what every rule below
consults:

```python
with use(active_system(), kinds=MONEY_KINDS):
    MONEY_KINDS.lca(GROSS, AGI)
    # (Kind('income', parent='money'), <JoinPolicy.REFUSE: 'refuse'>)

    MONEY_KINDS.lca(PETRO, RESERVE)
    # (Kind('holding', parent='money'), <JoinPolicy.LCA: 'lca'>)

    MONEY_KINDS.lca(PRINCIPAL, ACCRUED)
    # (Kind('liability', parent='money'), <JoinPolicy.LCA: 'lca'>)

    MONEY_KINDS.lca(PETRO, GROSS)
    # (Kind('money'), <JoinPolicy.REFUSE: 'refuse'>)
```

### Addition answers the lattice, not the unit

Every term below is a `USD` amount. The unit never decides the outcome:

```python
with use(active_system(), kinds=MONEY_KINDS):
    Number(3.0, USD, kind=PETRO) + Number(2.0, USD, kind=RESERVE)
    # <5.0 USD [holding]>

    Number(1000.0, USD, kind=PRINCIPAL) + Number(42.0, USD, kind=ACCRUED)
    # <1042.0 USD [liability]>

    Number(1e6, USD, kind=GROSS) + Number(78e4, USD, kind=AGI)
    # JoinRefused: parent 'income' has JoinPolicy.REFUSE

    Number(3.0, USD, kind=PETRO) + Number(2.0, USD, kind=GROSS)
    # JoinRefused: parent 'money' has JoinPolicy.REFUSE
```

### Claims answer the lattice too

A claim asks "does this value support being called that?" — a different
question from the join, and one the tree also answers. A claim may restate the
current kind, or weaken it to an ancestor whose policy permits standing for its
children. It may not strengthen a kind, and it may not exchange one for a
sibling:

```python
with use(active_system(), kinds=MONEY_KINDS):
    Number(3.0, USD, kind=PETRO).to(USD, kind=HOLDING)
    # <3.0 USD [holding]> — `holding` is LCA, so it may stand for its children

    Number(1e6, USD, kind=GROSS).to(USD, kind=INCOME)
    # KindClaimRefused — `income` is REFUSE; the author declined to let it
    # stand for gross, adjusted and taxable alike

    Number(3.0, USD, kind=PETRO).to(USD, kind=RESERVE)
    # KindClaimRefused — a sibling swap is not implied by what is held
```

### A dated rate re-denominates without re-kinding

The FX table knows the price of a dollar in euros on one day. It knows nothing
about whether the money is a petrodollar or a line of reported income, so the
kind rides through untouched:

```python
with use(active_system(), kinds=MONEY_KINDS):
    with using_context(FX):
        Number(1e6, USD, kind=PETRO).to(EUR)
        # <921400.0 EUR [petrodollar]>

        Number(1e6, USD, kind=GROSS).to(EUR)
        # <921400.0 EUR [gross_income]>
```

This is the division of labor in one line of output. The context supplied the
rate and its date; the lattice kept the meaning.

## Use Cases

This pattern enables:
- **Financial reporting**: Keep gross, adjusted and taxable income from summing,
  while letting distinct balances aggregate
- **Regulatory provenance**: Separate what a dated table establishes from what
  the domain model asserts
- **Multi-currency books**: Re-denominate amounts without losing what they are
- **Any domain with non-interchangeable members of one dimension**: pressures,
  doses, and energies have the same shape as income and holdings

## Authoring Notes

- The families are only as tight as the tree. Hanging `gross_income` and
  `petrodollar` directly off `money` would place both in one family and admit
  comparisons the author did not intend. Cutting families finely is how
  intent gets expressed.
- `join_policy` is declared on the **parent**, because it answers a question
  about that parent's children standing in for one another.
- A kind's `dimension` must match the unit's. A kind at `Dimension.count`
  cannot ride a `UnitProduct` of a different dimension, so per-period amounts
  need their own kinds rather than a composition of these.
