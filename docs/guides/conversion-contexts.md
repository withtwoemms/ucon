# Conversion Contexts

Normally, ucon converts between units of the **same dimension** — meters
to feet (length), kilograms to pounds (mass). But physics often relates
quantities of *different* dimensions through fundamental constants:

- Wavelength (length) and frequency (time⁻¹) via the speed of light *c*
- Energy and temperature via the Boltzmann constant *k_B*
- Energy and frequency via Planck's constant *h*

A `ConversionContext` bundles these cross-dimensional relationships and
makes them available within a scoped block.

## Built-in Contexts

ucon ships with two contexts:

| Context | Constant(s) | Conversions enabled |
|---------|-------------|---------------------|
| `spectroscopy` | *c*, *h*, *hc* | wavelength ↔ frequency ↔ energy ↔ wavenumber |
| `boltzmann` | *k_B* | temperature ↔ energy |

## Basic Usage

```python
from ucon import units, spectroscopy, boltzmann, using_context
```

### Spectroscopy: wavelength to frequency

```python
with using_context(spectroscopy):
    green_light = units.meter(500e-9)       # 500 nm
    freq = green_light.to(units.hertz)
    print(freq)  # <5.996e+14 Hz>
```

### Spectroscopy: frequency to energy

```python
with using_context(spectroscopy):
    freq = units.hertz(5.996e14)
    energy = freq.to(units.joule)
    print(energy)  # <3.974e-19 J>
```

### Spectroscopy: wavelength to wavenumber

```python
with using_context(spectroscopy):
    wl = units.meter(500e-9)
    k = wl.to(units.reciprocal_meter)
    print(f"{k.quantity:.0f} m⁻¹")  # 2000000 m⁻¹
```

### Boltzmann: temperature to energy

```python
with using_context(boltzmann):
    room_temp = units.kelvin(300)
    thermal_energy = room_temp.to(units.joule)
    print(thermal_energy)  # <4.141e-21 J>
```

### Combining contexts

Multiple contexts can be activated together:

```python
with using_context(spectroscopy, boltzmann):
    # Temperature → energy → frequency (chain through both contexts)
    temp = units.kelvin(5000)
    energy = temp.to(units.joule)
    freq = energy.to(units.hertz)
    print(f"{freq.quantity:.3e} Hz")  # 1.041e+14 Hz
```

## How It Works

`using_context()` copies the current conversion graph, injects the
context's cross-dimensional edges, and scopes the extended graph for the
duration of the `with` block. The original graph is untouched:

```python
# Outside the context — cross-dimensional conversion fails
units.meter(500e-9).to(units.hertz)  # raises ConversionNotFound
```

## Defining Custom Contexts

You can define your own contexts for domain-specific cross-dimensional
relationships.

```python
from ucon import units, using_context
from ucon.contexts import ConversionContext, ContextEdge
from ucon.maps import LinearMap

# Stefan-Boltzmann: radiant exitance from temperature
# M = σ * T⁴ — but for a linear context edge, we fix T and express
# as a proportionality at a reference temperature.
#
# For a simple constant-of-proportionality relationship:
sigma = 5.670374419e-8  # W/(m²·K⁴)

my_context = ConversionContext(
    name="custom",
    edges=(
        ContextEdge(
            src=units.meter,
            dst=units.foot,
            map=LinearMap(3.28084),  # any Map works
        ),
    ),
    description="Example custom context.",
)

with using_context(my_context):
    # Context edges are active here
    pass
```

A `ContextEdge` requires:

- `src` — source unit (`Unit` or `UnitProduct`)
- `dst` — destination unit (`Unit` or `UnitProduct`)
- `map` — a `Map` instance (`LinearMap`, `ReciprocalMap`, etc.)

The inverse edge is registered automatically.

## Currency: a Dated Table Is Not a Constant

Spectroscopy and Boltzmann are licensed by *c*, *h* and *k_B* — exact by SI
definition. An exchange rate is not like that. It could have been
otherwise, it carries a date, and two tables published a week apart
disagree. ucon marks that difference with `contingent=True`.

A **definitional** context (the default) chains freely: composing
definitional edges derives a fact, which is why `meter → reciprocal_meter`
resolves through `joule` without either hop being declared. A
**contingent** context carries a license — the name of the one dated table
a path is allowed to draw on.

Currency support is not in the catalog yet ([#292]). The units below are
ordinary user-defined ones, which is all a rate context needs.

### Declaring the denominations

Currencies are dimensionless amounts, so they ride on `Dimension.count`,
and they take no SI prefixes:

```python
from ucon import ConversionNotFound, Number, using_context
from ucon.contexts import ConversionContext, ContextEdge
from ucon.core import Unit
from ucon.dimension import Dimension
from ucon.maps import LinearMap
from ucon.system import active, use

USD = Unit(name="us_dollar", dimension=Dimension.count,
           aliases=("USD",), scalable=False)
EUR = Unit(name="euro", dimension=Dimension.count,
           aliases=("EUR",), scalable=False)
GBP = Unit(name="pound_sterling", dimension=Dimension.count,
           aliases=("GBP",), scalable=False)

ledger = active().system.with_unit(USD).with_unit(EUR).with_unit(GBP)
```

Note what is *absent*: no edges between them. The units are registered and
mutually unconvertible, which is the honest default — there is no
timeless fact about what a dollar is worth in euros.

### The rate table

Rates go in a contingent context, named for the table and its date. Quote
every currency against one base — the **star topology** — and BFS derives
the cross-rates:

```python
# Illustrative figures, not a real quotation.
ecb_2026_12_27 = ConversionContext(
    name="ecb_2026_12_27",
    edges=(
        ContextEdge(src=USD, dst=EUR, map=LinearMap(0.9214)),
        ContextEdge(src=USD, dst=GBP, map=LinearMap(0.7891)),
    ),
    description="ECB reference rates, 2026-12-27. Star topology on USD.",
    contingent=True,
)
```

### Converting

```python
with use(ledger):
    # No rate in force — correct, since only a dated table's truth exists.
    try:
        Number(100, USD).to(EUR)
    except ConversionNotFound as e:
        print(e)  # No edges for dimension Dimension(count)

    with using_context(ecb_2026_12_27):
        print(Number(100, USD).to(EUR))   # <92.14 EUR>
        print(Number(100, USD).to(GBP))   # <78.91 GBP>
        # Derived through the base: 100 / 0.9214 * 0.7891
        print(Number(100, EUR).to(GBP))   # <85.6414152376818 GBP>

    # Outside the block the rate is gone again.
```

The star topology is deliberate. Quoting every pair directly would create
cycles that do not close — triangular arbitrage is a real property of real
rate tables, and a graph that encodes it would have to answer for it. One
base means no cycles, so there is nothing to reconcile.

### Kinds: arrival re-labels the money

A converted dollar must not stay labelled `usd`. Declare a kind per
denomination under a `refuse` root and let the units name their own:

```python
from ucon import Kind, KindLattice
from ucon.kinds import JoinPolicy

money = Kind(name="money", dimension=Dimension.count,
             join_policy=JoinPolicy.REFUSE)
usd = Kind(name="usd", dimension=Dimension.count, parent=money)
eur = Kind(name="eur", dimension=Dimension.count, parent=money)
lattice = KindLattice([money, usd, eur])

USD_k = Unit(name="us_dollar", dimension=Dimension.count, aliases=("USD",),
             scalable=False, default_kind="usd")
EUR_k = Unit(name="euro", dimension=Dimension.count, aliases=("EUR",),
             scalable=False, default_kind="eur")
```

`default_kind` attaches on construction, and arrival at a unit declaring a
sibling kind re-kinds the result — but only if a contingent context
licensed the edge:

```python
rate = ConversionContext(
    name="ecb_2026_12_27",
    edges=(ContextEdge(src=USD_k, dst=EUR_k, map=LinearMap(0.9214)),),
    contingent=True,
)

with use(active().system.with_unit(USD_k).with_unit(EUR_k), kinds=lattice):
    pocket = Number(100, USD_k)
    print(pocket)                        # <100 USD [usd]>

    with using_context(rate):
        exchanged = pocket.to(EUR_k)
        print(exchanged)                 # <92.14 EUR [eur]>
        print(exchanged + Number(50, EUR_k))  # <142.14 EUR [eur]>
```

Drop `contingent=True` from that context and the same conversion raises
`KindArrivalRefused` — the edge exists, but nothing licensed relabelling
dollars as euros. A rate without a date earns no new label.

[#292]: https://github.com/withtwoemms/ucon/issues/292

## API Summary

| Symbol | Type | Description |
|--------|------|-------------|
| `spectroscopy` | `ConversionContext` | Wavelength/frequency/energy via *c* and *h* |
| `boltzmann` | `ConversionContext` | Temperature/energy via *k_B* |
| `using_context(*contexts)` | context manager | Activate contexts for a block |
| `ConversionContext(name, edges, description, contingent)` | class | Bundle of cross-dimensional edges |
| `contingent` | `bool` | `False` for definitional contexts (chain freely); `True` for a dated table, which a path may draw on only once |
| `ContextEdge(src, dst, map)` | class | Single cross-dimensional edge |
