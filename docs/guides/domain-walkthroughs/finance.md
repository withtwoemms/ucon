# Finance

This walkthrough covers the three things financial calculations ask of a unit
system: dimensionless ratios expressed at different scales, rates that carry a
time dimension, and money, which is none of the above.

Each example shows two approaches:

- **Python API**, direct use of ucon in your code
- **MCP Server**, via AI agents like Claude

## Why Dimensional Analysis Matters

Financial calculations routinely mix ratios expressed in different scales: a 50
basis point rate hike is 0.5%, which is 0.005 as a fraction. These are all the
same quantity at different scales. Meanwhile, rates have time dimensions (per
year, per month, per day) that must be tracked through every calculation step.
Confusing an annual rate with a monthly rate is a 12x error.

Money is the harder case, and it is not solved by dimensions at all. A dollar
amount and a euro amount have the same dimension and no timeless factor relates
them. What a dollar is worth in euros is a fact about a day, not about
arithmetic, and two dollar amounts can be structurally identical and still
refuse to add because one is a balance and the other is income. The denomination
goes in the unit, the role goes in the kind, and the rate goes in a dated
context. That is the subject of the second half of this page.

---

## Ratio Isolation

**Problem:** Convert 50 basis points to percent and to a fractional value.

ucon models basis points, percent, permille, ppm, and fractions as units of the
`RATIO` pseudo-dimension. They are mutually convertible but isolated from other
dimensionless quantities like angles.

!!! warning "These units are on the deprecation ladder"
    The six linear ratio units emit `DeprecationWarning` at construction since
    v2.5.0, having emitted `PendingDeprecationWarning` since v2.4.3, and are
    removed in 3.0.0. This rung is visible under Python's default filters where
    the first was not. A ratio is a scale on unity, not a unit of its own, and
    each has an exact `Scale` target:

    | Unit | Target |
    |------|--------|
    | `fraction` | `Scale.one` |
    | `percent` | `Scale.centi` |
    | `permille` | `Scale.milli` |
    | `basis_point` | `Scale.of(10, -4)` |
    | `ppm` | `Scale.micro` |
    | `ppb` | `Scale.nano` |

    The examples below still work and still warn.

### Python API

```python
from ucon import units

# 50 basis points
rate = units.basis_point(50)

# Convert to percent
rate_pct = rate.to(units.percent)
print(rate_pct)  # <0.5 %>

# Convert to fraction
rate_frac = rate.to(units.fraction)
print(rate_frac)  # <0.005 frac>
```

### MCP Server

```python
convert(value=50, from_unit="bp", to_unit="%")
# -> {"quantity": 0.5, "unit": "%", "dimension": "ratio"}

convert(value=50, from_unit="bp", to_unit="fraction")
# -> {"quantity": 0.005, "unit": "fraction", "dimension": "ratio"}
```

### The migration target

A scale on unity says the same thing without a unit that has to be remembered:

```python
from ucon import Number, Scale, UnitFactor, units

bp = Number(50.0, UnitFactor(units.one, Scale.of(10, -4)))
print(bp)       # <50.0 10^-4>

pct = Number(50.0, UnitFactor(units.one, Scale.centi))
print(pct)      # <50.0 10^-2>
```

Arithmetic yields a `UnitProduct` rather than a `UnitFactor`, and the scale
carries through that too:

```python
from ucon import UnitProduct

pct = Number(50.0, UnitProduct({UnitFactor(units.one, Scale.centi): 1.0}))
print(pct)                      # <50.0 10^-2>
print(pct * 2.0)                # <100.0 10^-2>
print(pct * units.meter(3.0))   # <150.0 cm>, to_base 1.5 m
```

Until v2.5.0 a product dropped the scale: the first two printed `<50.0>` and
`<100.0>`, and the third `<150.0 m>` for a quantity whose base value is 1.5
metres ([#407](https://github.com/withtwoemms/ucon/issues/407)). A prefix
is rendered attached to a unit symbol or not at all: `cm` reads back as a
centimetre, where a standalone `c` reads as coulomb. With no unit to attach
to, the scale renders as its power. Scales absorbed from several unity
factors compose, so `50 × 10^-2` times `3 m` reads `<150.0 10^-5>` rather
than stacking two prefixes.

### Pseudo-Dimension Safety

Basis points are *ratios*, not *angles*. ucon prevents the conversion:

```python
from ucon import DimensionMismatch, units

rate = units.basis_point(50)
try:
    rate.to(units.radian)
except DimensionMismatch as e:
    print(e)  # Dimension(ratio) != Dimension(angle)
```

```python
# MCP
convert(value=50, from_unit="bp", to_unit="rad")
# -> {
#     "error": "Dimension mismatch: ratio != angle",
#     "error_type": "dimension_mismatch"
# }
```

!!! note "Pseudo-Dimensions"
    Both `RATIO` and `ANGLE` are dimensionless in the SI sense (both have a zero
    exponent vector). ucon's pseudo-dimension mechanism gives them distinct
    identities so that basis points cannot accidentally become radians. The
    mechanism itself is scheduled for retirement at 3.0.0, where angle becomes a
    kind on unity and the ratio units become scales; the isolation survives the
    change, enforced by kinds rather than by a dimension tag.

---

## Wage Rate Chain

**Problem:** An employee earns $85,000 per year. What is the hourly rate,
assuming 52 weeks/year and 40 hours/week?

A denomination is a unit of dimension `count` that takes no SI prefixes. It is
registered into a system and has no conversions to anything else, which is why
the chain below has to divide by a time, not by a count of weeks.

### Python API

```python
from ucon import Dimension, Number, Unit, units
from ucon.system import active, use

USD = Unit(name="us_dollar", dimension=Dimension.count,
           aliases=("USD",), scalable=False)
ledger = active().system.with_unit(USD)

with use(ledger):
    annual = Number(85_000, USD)
    hourly = annual / Number(52 * 40, units.hour)
    print(hourly)  # <40.86538461538461 USD/h>
```

The dimension travels with the value: `count / time`, reported as `USD/h`.

!!! warning "Do not divide by `each`"
    Dividing by `units.each(52)` and `units.each(40)` returns
    `<40.86538461538461 USD/ea²>`. The number is right and the unit is
    nonsense, so the only way to use it is to read `.quantity` and discard what
    ucon just told you. Weeks and hours are times. `each` is a count of
    discrete items, and
    [ADR 014](https://github.com/withtwoemms/ucon/blob/main/docs/internal/decisions/014-counting-is-not-measuring.md)
    makes it a count label at 3.0.0.

### MCP Server

```python
define_unit(name="us_dollar", dimension="count", aliases=["USD"])

compute(
    initial_value=85_000,
    initial_unit="us_dollar",
    factors=[
        {"value": 1, "numerator": "yr", "denominator": "52 wk"},
        {"value": 1, "numerator": "wk", "denominator": "40 hr"},
    ],
    custom_units=[
        {"name": "us_dollar", "dimension": "count", "aliases": ["USD"]},
    ]
)
```

**Step trace:**

| Step | Factor | Dimension | Result |
|------|--------|-----------|--------|
| 0 | 85,000 USD | count | 85,000 USD |
| 1 | x (1 yr / 52 wk) | count/time | 1,634.6 USD/wk |
| 2 | x (1 wk / 40 hr) | count/time | **40.87 USD/hr** |

---

## Interest Rate Conversion

**Problem:** Convert a 5.25% annual percentage rate (APR) to a monthly rate and
a daily rate.

### Python API

```python
from ucon import units

# APR as a ratio
apr = units.percent(5.25)
apr_frac = apr.to(units.fraction)
print(f"APR: {apr_frac.quantity}")  # 0.0525

# Simple division for nominal rates
monthly_rate = apr_frac.quantity / 12
daily_rate = apr_frac.quantity / 365

print(f"Monthly: {monthly_rate:.6f}")  # 0.004375
print(f"Daily:   {daily_rate:.6f}")    # 0.000144
```

### MCP Server

```python
# Convert APR to fraction, then divide
convert(value=5.25, from_unit="%", to_unit="fraction")
# -> {"quantity": 0.0525, "unit": "fraction", "dimension": "ratio"}

# Nominal monthly: 0.0525 / 12 = 0.004375
compute(
    initial_value=5.25,
    initial_unit="%",
    factors=[
        {"value": 1, "numerator": "fraction", "denominator": "100 %"},
        {"value": 1, "numerator": "yr", "denominator": "12 mo"},
    ]
)
```

!!! note "Nominal vs Effective Rates"
    Dividing an annual rate by 12 gives the *nominal* monthly rate. The
    *effective* monthly rate accounts for compounding: `(1 + r)^(1/12) - 1`. The
    compounding calculation is nonlinear and requires application-level logic
    beyond unit conversion.

---

## Dimensional Safety

### Rate Dimensions Are Not Interchangeable

```python
from ucon import DimensionMismatch, units

# A percentage is a ratio, not a time
rate = units.percent(5.25)
try:
    rate.to(units.second)
except DimensionMismatch as e:
    print(e)  # Dimension(ratio) != Dimension(time)
```

### MCP Server

```python
convert(value=5.25, from_unit="%", to_unit="s")
# -> {
#     "error": "Dimension mismatch: ratio != time",
#     "error_type": "dimension_mismatch"
# }
```

---

## Money Is Not a Count of Items

The wage chain above models `USD` as `Dimension.count`, which is the accepted
model rather than a shortcut. A denomination is a label on a count, not a
measurement: there is no SI quantity of which the dollar is a unit, and nothing
is being measured when an amount is denominated.

What keeps a dollar from behaving like a tally of items is that denominations
carry no base form and are not scalable, so nothing normalizes them against the
count units or against each other:

```python
from ucon import (
    ConversionNotFound,
    Dimension,
    Number,
    Unit,
    UnitsNotNormalizable,
    units,
)
from ucon.system import active, use

USD = Unit(name="us_dollar", dimension=Dimension.count,
           aliases=("USD",), scalable=False)
EUR = Unit(name="euro", dimension=Dimension.count,
           aliases=("EUR",), scalable=False)
ledger = active().system.with_unit(USD).with_unit(EUR)

with use(ledger):
    try:
        Number(100, USD).to(units.each)
    except ConversionNotFound as e:
        print(e)  # No edges for dimension Dimension(count)

    try:
        Number(50, USD) + Number(3, units.each)
    except UnitsNotNormalizable as e:
        print(e)  # ... 'us_dollar' and 'each' have no base_form

    try:
        Number(100, USD) + Number(50, EUR)
    except UnitsNotNormalizable as e:
        print(e)  # ... 'us_dollar' and 'euro' have no base_form

    print(Number(100, USD) + Number(50, USD))  # <150 USD>
```

Two dollar amounts add. A dollar amount and a count do not, a dollar amount and
a euro amount do not, and no conversion exists in either direction.

!!! note "Where the refusal comes from today"
    The absence of a `base_form` is doing the work, not a structural guard on
    denominations. Supply one and `USD/yr + EUR/yr` admits, which is the
    measured finding recorded on the v2.6.0 roadmap row. The count signature
    that makes the refusal structural lands at 3.0.0 with
    [ADR 014](https://github.com/withtwoemms/ucon/blob/main/docs/internal/decisions/014-counting-is-not-measuring.md).

### A currency basis component was considered and declined

An earlier version of this page proposed extending the basis with a `currency`
component, giving dollars their own exponent alongside time and count. ADR 014
declines it. A basis component buys structural separation and then has to answer
for conversion, and the only thing that converts one denomination into another
is a rate that changed this morning. A non-constant factor was never
dimensional. FX stays a context edge, and the denomination stays a label on a
count.

### What the unit cannot say

The unit records which denomination. It does not record what the money *is*, and
a reserve balance, a loan principal and adjusted gross income are all dollar
amounts of which almost nothing true of one is true of another. That is the
**kind**, and roles are what the lattice should declare. A kind named `usd`
would only repeat the unit and leave nowhere to put the role.

```python
from ucon import JoinPolicy, JoinRefused, Kind, KindLattice

money = Kind("money", dimension=Dimension.count,
             join_policy=JoinPolicy.REFUSE)

holding = Kind("holding", dimension=Dimension.count, parent=money,
               join_policy=JoinPolicy.LCA)
reserve = Kind("reserve_balance", dimension=Dimension.count, parent=holding)
restricted = Kind("restricted_balance", dimension=Dimension.count,
                  parent=holding)

income = Kind("income", dimension=Dimension.count, parent=money,
              join_policy=JoinPolicy.REFUSE)
gross = Kind("gross_income", dimension=Dimension.count, parent=income)

roles = KindLattice([money, holding, reserve, restricted, income, gross])

with use(ledger, kinds=roles):
    reserves = Number(3.0, USD, kind=reserve)
    print(reserves + Number(2.0, USD, kind=restricted))
    # <5.0 USD [holding]>

    try:
        reserves + Number(2.0, USD, kind=gross)
    except JoinRefused as e:
        print(e)
    # Cannot join kinds 'reserve_balance' and 'gross_income':
    # parent 'money' has join_policy=refuse
```

Two balances total and the sum reports as a `holding`, the honest
generalization rather than either child. A balance plus an income has no name,
so ucon refuses rather than inventing one. Neither outcome came from the unit.

### The rate is a dated table

Rates belong in a contingent context named for its table and its date, and a
re-denomination leaves the role alone:

```python
from ucon import using_context
from ucon.contexts import ConversionContext, ContextEdge
from ucon.maps import LinearMap

# Illustrative figures, not a real quotation.
ecb_2026_12_27 = ConversionContext(
    name="ecb_2026_12_27",
    edges=(ContextEdge(src=USD, dst=EUR, map=LinearMap(0.9214)),),
    description="ECB reference rates, 2026-12-27.",
    contingent=True,
)

with use(ledger, kinds=roles):
    with using_context(ecb_2026_12_27):
        print(Number(100, USD).to(EUR))
        # <92.14 EUR>
        print(Number(1e6, USD, kind=reserve).to(EUR))
        # <921400.0 EUR [reserve_balance]>
```

A reserve balance is still a reserve balance in euros. The table knows the price
of a dollar on one day and nothing about what the money is: the context supplied
the rate and its date, the lattice kept the meaning. Outside the block the rate
is gone and the two denominations are mutually unconvertible again, which is the
honest default.

The [conversion contexts guide](../conversion-contexts.md) covers the star
topology, why quoting every pair directly would encode triangular arbitrage, and
the rules for composing a path through a dated table.

### What refuses, and what it is called

| Expression | Outcome | Exception |
|------------|---------|-----------|
| `Number(100, USD).to(units.each)` | no path | `ConversionNotFound` |
| `Number(50, USD) + Number(3, units.each)` | no base form | `UnitsNotNormalizable` |
| `Number(100, USD) + Number(50, EUR)` | no base form | `UnitsNotNormalizable` |
| `reserve + restricted` | lifts to the parent | admits, `<5.0 USD [holding]>` |
| `reserve + gross_income` | `money` refuses the join | `JoinRefused` |
| `Number(100, USD).to(EUR)`, no context | no rate in force | `ConversionNotFound` |
| `Number(100, USD).to(EUR)`, in context | dated rate applies | admits, `<92.14 EUR>` |

---

## Key Takeaways

1. **Basis points, percent, and fractions are one quantity at different
   scales**, which is why they convert freely and why they are becoming `Scale`
   members rather than units
2. **Pseudo-dimensions isolate ratios from angles today**, and kinds on unity
   take over that job at 3.0.0
3. **Rate chains divide by a time, not by a count**, or the unit that comes back
   is one you have to throw away
4. **A denomination is a label on a count**, with no base form and no scaling,
   so dollars neither convert to items nor add to euros
5. **The role is the kind**, and a lattice of roles is what decides whether two
   dollar amounts may be added at all
6. **A rate is a dated fact**, so it lives in a contingent context rather than
   in the dimension system
