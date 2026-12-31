# Scales & Prefixes

SI decimal and binary prefixes for unit scaling.

---

## SI Decimal Prefixes

All 25 conventional metric prefixes, from quetta (10^30) to quecto (10^-30).
Factors beyond the peta/femto range are given in scientific notation rather
than written out.

| Name | Prefix | Factor | Power |
|------|--------|--------|-------|
| quetta | Q | 1e30 | 10^30 |
| ronna | R | 1e27 | 10^27 |
| yotta | Y | 1e24 | 10^24 |
| zetta | Z | 1e21 | 10^21 |
| exa | E | 1e18 | 10^18 |
| peta | P | 1,000,000,000,000,000 | 10^15 |
| tera | T | 1,000,000,000,000 | 10^12 |
| giga | G | 1,000,000,000 | 10^9 |
| mega | M | 1,000,000 | 10^6 |
| kilo | k | 1,000 | 10^3 |
| hecto | h | 100 | 10^2 |
| deca | da | 10 | 10^1 |
| *(base)* | - | 1 | 10^0 |
| deci | d | 0.1 | 10^-1 |
| centi | c | 0.01 | 10^-2 |
| milli | m | 0.001 | 10^-3 |
| micro | u | 0.000001 | 10^-6 |
| nano | n | 0.000000001 | 10^-9 |
| pico | p | 0.000000000001 | 10^-12 |
| femto | f | 0.000000000000001 | 10^-15 |
| atto | a | 1e-18 | 10^-18 |
| zepto | z | 1e-21 | 10^-21 |
| yocto | y | 1e-24 | 10^-24 |
| ronto | r | 1e-27 | 10^-27 |
| quecto | q | 1e-30 | 10^-30 |

---

## Binary Prefixes (IEC)

For information units (bits, bytes). These use powers of 2.

| Name | Prefix | Factor | Power |
|------|--------|--------|-------|
| exbi | Ei | 1,152,921,504,606,846,976 | 2^60 |
| pebi | Pi | 1,125,899,906,842,624 | 2^50 |
| tebi | Ti | 1,099,511,627,776 | 2^40 |
| gibi | Gi | 1,073,741,824 | 2^30 |
| mebi | Mi | 1,048,576 | 2^20 |
| kibi | Ki | 1,024 | 2^10 |

---

## Usage

### Python API

```python
from ucon import units, Scale

# Apply scale prefix to unit
km = Scale.kilo * units.meter
mg = Scale.milli * units.gram
uA = Scale.micro * units.ampere

# Create scaled values
distance = km(5)        # <5 km>
dose = mg(250)          # <250 mg>

# Binary prefixes for information
GiB = Scale.gibi * units.byte
storage = GiB(16)       # <16 GiB>
```

### Parsing Scaled Units

ucon parses scaled unit strings automatically:

```python
from ucon.units import get_unit_by_name

# Returns UnitProduct with scale applied
km = get_unit_by_name("km")      # kilo * meter
mL = get_unit_by_name("mL")      # milli * liter
MHz = get_unit_by_name("MHz")    # mega * hertz
KiB = get_unit_by_name("KiB")    # kibi * byte
```

---

## Scalable Units

Not all units accept scale prefixes. These are the scalable base units:

**SI Base:**
- meter, gram, second, ampere, kelvin, mole, candela

**SI Derived:**
- hertz, newton, pascal, joule, watt, coulomb, volt
- farad, ohm, siemens, weber, tesla, henry, lumen
- lux, becquerel, gray, sievert, katal

**Other:**
- liter, byte

---

## Scale Arithmetic

Scales compose when multiplying/dividing units:

```python
from ucon import units, Scale

# Scale * Scale
Scale.kilo * Scale.milli  # → Scale.one (10^3 * 10^-3 = 10^0)

# Scale * Unit → UnitProduct
mg = Scale.milli * units.gram

# Scales in expressions
mg_per_kg = mg / (Scale.kilo * units.gram)  # mg/kg
```

---

## When a Symbol Is Also a Prefix

The parser prefers a prefix-plus-unit reading, which is what makes `kg` a
kilo-gram rather than the kilogram unit. A handful of catalog symbols would
otherwise be claimed by that reading, so the named unit wins instead:

| Input | Resolves to | Not |
|-------|-------------|-----|
| `ft` | foot | femto-tonne |
| `min` | minute | milli-inch |
| `Eh` | hartree | exa-hour |
| `ah` | ampere-hour | atto-hour |
| `asb` | apostilb | atto-stilb |
| `at` | technical atmosphere | atto-tonne |
| `au` | astronomical unit | atto-dalton |
| `qt` | quart | quecto-tonne |
| `rd` | rod | ronto-day |
| `yd` | yard | yocto-day |

The scaled reading is still available by naming the prefix in full, as in
`Scale.yocto * units.day`. Note that such a quantity renders with the same
shorthand as the unit that claimed it, so `Scale.yocto * units.day` prints as
`yd` and parsing that string back gives the yard. This is how `ft` has behaved
for femto-tonne since before these prefixes existed: a one or two character
shorthand cannot distinguish the two readings, and the parser resolves the
ambiguity in favour of the named unit.

---

## Unicode Support

Both ASCII and Unicode scale prefixes are accepted in parsing:

| Scale | ASCII | Unicode |
|-------|-------|---------|
| micro | u | (U+00B5) or (U+03BC) |

```python
# All equivalent
get_unit_by_name("ug")   # ASCII 'u'
get_unit_by_name("g")   # Unicode micro sign
get_unit_by_name("g")   # Unicode mu
```

---

## SI vs Binary: A Note on Bytes

The distinction matters for storage:

| Notation | Meaning | Bytes |
|----------|---------|-------|
| kB | kilobyte (SI) | 1,000 |
| KiB | kibibyte (IEC) | 1,024 |
| MB | megabyte (SI) | 1,000,000 |
| MiB | mebibyte (IEC) | 1,048,576 |
| GB | gigabyte (SI) | 1,000,000,000 |
| GiB | gibibyte (IEC) | 1,073,741,824 |

ucon supports both conventions:

```python
# SI (decimal)
kB = Scale.kilo * units.byte   # 1000 bytes

# IEC (binary)
KiB = Scale.kibi * units.byte  # 1024 bytes
```
