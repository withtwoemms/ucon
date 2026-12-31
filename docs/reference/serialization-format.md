# Serialization Format

TOML schema for persisting a `ConversionGraph` to disk.

Format version: **1.5**

---

## Overview

A `.ucon.toml` file encodes a complete `ConversionGraph` — bases, dimensions,
units, conversion edges, physical constants, and cross-dimensional contexts.
Files are produced by `graph.to_toml()` and loaded by
`ConversionGraph.from_toml()`.

```python
from ucon.graph import ConversionGraph, get_default_graph

# Export
graph = get_default_graph()
graph.to_toml("my-graph.ucon.toml")

# Import
restored = ConversionGraph.from_toml("my-graph.ucon.toml")
assert graph == restored
```

The reader resolves references in passes, so declarations need not follow
the order of this table.

| Section | TOML type | Required | Purpose |
|---------|-----------|----------|---------|
| `[package]` | table | no | The exporter includes the name and format version. Older files can omit this table. |
| `[bases.*]` | table per basis | yes | Dimensional bases (SI, CGS, ...) |
| `[dimensions.*]` | table per dimension | yes | Dimension vectors |
| `[transforms.*]` | table per transform | if cross-basis edges exist | Basis-to-basis matrix mappings |
| `[[units]]` | array of tables | yes | Unit definitions |
| `[[edges]]` | array of tables | no | Same-basis conversion edges |
| `[[product_edges]]` | array of tables | no | Composite-unit conversion edges |
| `[[cross_basis_edges]]` | array of tables | no | Cross-basis conversion edges |
| `[[kinds]]` | array of tables | no | Kind-of-quantity definitions |
| `[[aspects]]` | array of tables | no | Qualifiers for kinds of quantity |
| `[[formulas]]` | array of tables | no | Relationships between kinds |
| `[[constants]]` | array of tables | no | Physical constants |
| `[contexts.*]` | table per context | no | Cross-dimensional conversion contexts |

---

## `[package]`

File metadata.

```toml
[package]
name = "my-graph"
format_version = "1.5"
loaded_packages = ["si", "cgs"]   # optional
namespace = "my-graph"            # optional
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `name` | string | no | Package name, derived from the filename on export |
| `format_version` | string | no | The writer emits `"1.5"`. A different major version raises `GraphLoadError`, a newer minor version warns, and an absent version is accepted. |
| `loaded_packages` | array of strings | no | Names of packages baked into this graph |
| `namespace` | string | no | Qualifies every unprefixed kind and aspect name (and kind-reference) in the file as `namespace:name` at load (v2.2.0). `@name` escapes to root; explicit `pkg:name` spellings pass through. The key is consumed by the rewrite, so the transformation is idempotent |

---

## `[bases.*]`

Each key under `[bases]` defines a dimensional basis.

```toml
[bases.SI]
components = [
    { name = "time", symbol = "T" },
    { name = "length", symbol = "L" },
    { name = "mass", symbol = "M" },
    { name = "current", symbol = "I" },
    { name = "temperature", symbol = "Θ" },
    { name = "luminous_intensity", symbol = "J" },
    { name = "amount_of_substance", symbol = "N" },
    { name = "information", symbol = "B" },
]

[bases.CGS]
components = [
    { name = "length", symbol = "L" },
    { name = "mass", symbol = "M" },
    { name = "time", symbol = "T" },
]
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `components` | array | yes | Ordered component names or tables. A string is shorthand for a table containing just `name`. |

Component tables accept the following keys.

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `name` | string | yes | Component name (e.g. `"length"`) |
| `symbol` | string | no | Short symbol (e.g. `"L"`); defaults to `name` |

Component order matters — it defines the index positions used by dimension
vectors and transform matrices.

---

## `[dimensions.*]`

Each key under `[dimensions]` defines a dimension as a vector over a basis.

```toml
[dimensions.force]
basis = "SI"
vector = [  -2, 1, 1, 0, 0, 0, 0, 0 ]
#           T   L  M  I  Θ  J  N  B

[dimensions.angle]
basis = "SI"
vector = [  0, 0, 0, 0, 0, 0, 0, 0 ]
tag = "angle"
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `basis` | string | yes | Name of the basis (must exist in `[bases.*]`) |
| `vector` | array | yes | Exponents in basis order. Use integers or fraction strings such as `"1/2"`. |
| `symbol` | string | no | Display symbol for the dimension |
| `tag` | string | no | Disambiguation tag for dimensionless quantities (e.g. `"angle"`, `"ratio"`, `"solid_angle"`) |

---

## `[transforms.*]`

Basis-to-basis linear transforms, used by cross-basis edges.

### Standard transform

```toml
[transforms.CGS_TO_SI]
source = "CGS"
target = "SI"
matrix = [
    [0, 1, 0, 0, 0, 0, 0, 0],    # CGS length  → SI components
    [0, 0, 1, 0, 0, 0, 0, 0],    # CGS mass    → SI components
    [1, 0, 0, 0, 0, 0, 0, 0],    # CGS time    → SI components
]
```

Matrix values may be integers or fraction strings for exact representation:

```toml
[transforms.SI_TO_CGS-ESU]
source = "SI"
target = "CGS-ESU"
matrix = [
    [0, 1, 0, 0],                   # SI time   → CGS-ESU
    [0, 0, 1, 0],                   # SI length → CGS-ESU
    [1, 0, 0, 0],                   # SI mass   → CGS-ESU
    ["3/2", "1/2", "-2", 0],        # SI current → CGS-ESU (fractional)
    [0, 0, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
]
```

### Constant-bound transform

When a transform involves physical constants (e.g. natural units),
`bindings` specifies how each source component maps via a constant.

```toml
[transforms.SI_TO_natural]
source = "SI"
target = "natural"
matrix = [
    [-1],    # SI time        → natural energy^-1
    [-1],    # SI length      → natural energy^-1
    [1],     # SI mass        → natural energy^1
    [0],     # SI current     → (unused)
    [1],     # SI temperature → natural energy^1
    [0],
    [0],
    [0],
]

[[transforms.SI_TO_natural.bindings]]
source_component = "length"
constant_symbol = "ℏc"
target_expression = [-1]

[[transforms.SI_TO_natural.bindings]]
source_component = "time"
constant_symbol = "ℏ"
target_expression = [-1]

[[transforms.SI_TO_natural.bindings]]
source_component = "mass"
constant_symbol = "c"
exponent = "-2"
target_expression = [1]

[[transforms.SI_TO_natural.bindings]]
source_component = "temperature"
constant_symbol = "k_B"
exponent = "-1"
target_expression = [1]
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `source` | string | yes | Source basis name |
| `target` | string | yes | Target basis name |
| `matrix` | array of arrays | yes | Rows = source components, columns = target components |
| `bindings` | array of tables | no | Present for constant-bound transforms |

Each binding entry:

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `source_component` | string | yes | Source basis component name |
| `constant_symbol` | string | yes | Physical constant symbol (e.g. `"c"`, `"ℏ"`, `"k_B"`) |
| `exponent` | string or int | no | Power of the constant; defaults to `1` |
| `target_expression` | array | yes | Vector in the target basis, with integer or fraction-string components |

---

## `[[units]]`

Flat array of unit definitions. Every unit referenced by an edge must appear here.

```toml
[[units]]
name = "meter"
dimension = "length"
aliases = ["m", "meters", "metre"]

[[units]]
name = "foot"
dimension = "length"
aliases = ["ft", "feet"]
scalable = false

[units.base_form]
prefactor = 0.3048
factors = [["meter", 1.0]]
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `name` | string | yes | Canonical unit name |
| `dimension` | string | yes | Dimension name (must exist in `[dimensions.*]`) |
| `aliases` | array of strings | no | Alternative names for parsing |
| `scalable` | boolean | no | Allow scale prefixes. Defaults to `true`. Set it to `false` to reject prefixed spellings of this unit. |
| `default_kind` | string | no | Kind name or alias. The loader checks the file's kind lattice first, then the active lattice, and stores the canonical name. An unknown kind raises `GraphLoadError`. |
| `base_form` | table | no | Decomposition of this unit into a numeric multiplier and a product of powers of other units |

For instance, the catalog sets `default_kind = "plane_angle"` on
`arcminute`. The `dimension` field still names the dimension, `"angle"`.

### `[units.base_form]`

The table belongs to the preceding `[[units]]` entry. In the example above,
one foot is `0.3048 × meter¹`. The loader registers all units and aliases
before resolving the factors, so a factor can refer to a later entry.

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `prefactor` | number | no | Multiplier for the product, default `1.0` |
| `factors` | array of pairs | no | Each pair is `[unit_name, exponent]`. An empty or omitted list gives the multiplicative identity. |

For an exact ratio, compose the prefactor in `Fraction` arithmetic and convert
to `float` once. For example, write `0.5555555555555556` for
`float(Fraction(5, 9))`. The loader calls `float()` on the prefactor and each
exponent, so the fraction string `"5/9"` used in a transform matrix would
fail here. Unknown factor units and malformed pairs raise `GraphLoadError`.

---

## `[[edges]]`

Same-basis conversion edges. Only the forward direction is stored; the inverse
is reconstructed on import.

### Linear edge (most common)

```toml
[[edges]]
src = "meter"
dst = "foot"
factor = 3.28084
```

`dst_value = src_value * factor`

### Affine edge (temperature scales)

```toml
[[edges]]
src = "celsius"
dst = "fahrenheit"
factor = 1.8
offset = 32.0
```

`dst_value = src_value * factor + offset`

### Edge with factor uncertainty

For factors derived from measured constants, `rel_uncertainty` records the
relative standard uncertainty:

```toml
[[edges]]
src = "joule"
dst = "hartree"
factor = 2.2937122783963248e+17
rel_uncertainty = 1.1e-12
```

This is used by `Number.to(target, propagate_factor_uncertainty=True)` to
include factor uncertainty in the converted result.

### Map edge (non-linear)

For conversions that aren't linear or affine, a `map` table replaces
`factor`/`offset`:

```toml
[[edges]]
src = "bel"
dst = "fraction"
map = { type = "exp", scale = 1.0, base = 10 }
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `src` | string | yes | Source unit name |
| `dst` | string | yes | Destination unit name |
| `factor` | number or string | no | Linear scale factor (shorthand for `LinearMap`) |
| `offset` | float | no | Additive offset (with `factor`, shorthand for `AffineMap`) |
| `rel_uncertainty` | float | no | Relative uncertainty of `factor` (default `0.0`, omitted when exact) |
| `map` | table | no | Explicit map specification (see [Map Types](#map-types)) |

The loader uses `map` when present. Otherwise it defaults `factor` to `1.0`
and uses an affine map if `offset` is present. A factor may also be an
expression string referring to a declared constant or one of its aliases.

`rel_uncertainty` is used for edges derived from measured physical constants
(e.g., Hartree energy, Planck mass). It is omitted on export when `0.0` for
backward compatibility with format version 1.2 readers.

---

## `[[product_edges]]`

Edges between composite (product) units and simple units.
Source and destination are expressed as `unit*unit^exp` strings.

```toml
[[product_edges]]
src = "hour*kwatt"
dst = "joule"
factor = 3600000.0
product = true

[[product_edges]]
src = "liter^-1*mole"
dst = "pH"
product = true
map = { type = "log", scale = -1, base = 10 }
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `src` | string | yes | Source unit expression (e.g. `"meter*second^-1"`) |
| `dst` | string | yes | Destination unit expression |
| `factor` | number or string | no | Linear scale factor or expression |
| `offset` | float | no | Additive offset for an affine conversion |
| `rel_uncertainty` | float | no | Relative uncertainty of the scale factor |
| `map` | table | no | Explicit map specification |
| `product` | boolean | no | The exporter writes `true`. The reader identifies product edges by the section name. |

Unit expressions use `*` for multiplication and `^` for exponents.
Scale prefixes are baked into names (e.g. `kwatt` for kilowatt).

---

## `[[cross_basis_edges]]`

Edges that bridge different dimensional bases (e.g. CGS to SI).

```toml
[[cross_basis_edges]]
src = "dyne"
dst = "newton"
factor = 1e-05
transform = "CGS_TO_SI"

[[cross_basis_edges]]
src = "joule"
dst = "electron_volt"
factor = 6.241509074460763e+18
transform = "SI_TO_natural"

[[cross_basis_edges]]
src = "joule"
dst = "hartree"
factor = 2.2937122783963248e+17
rel_uncertainty = 1.1e-12
transform = "SI_TO_atomic"
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `src` | string | yes | Source unit name (in source basis) |
| `dst` | string | yes | Destination unit name (in target basis) |
| `factor` | number or string | no | Linear scale factor or expression |
| `offset` | float | no | Additive offset for an affine conversion |
| `rel_uncertainty` | float | no | Relative uncertainty of `factor` (default `0.0`) |
| `map` | table | no | Explicit map specification |
| `transform` | string | yes | Transform name (must exist in `[transforms.*]`) |

---

## `[[kinds]]`

Kind-of-quantity definitions for the graph's kind lattice.

```toml
[[kinds]]
name = "energy"
dimension = "energy"
aliases = ["E"]
join_policy = "lca"

[[kinds]]
name = "kinetic_energy"
dimension = "energy"
parent = "energy"
aliases = ["KE"]
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `name` | string | yes | Canonical kind name |
| `dimension` | string | yes | Dimension name (must exist in `[dimensions.*]`) |
| `parent` | string | no | Name of a parent kind (forward references resolved) |
| `aliases` | array of strings | no | Alternative names for lookup |
| `join_policy` | string | no | `"lca"` (default) or `"refuse"` |

Kinds are loaded into `graph._kind_lattice` on import. Constants can reference
kinds by name via the `kind` key.

---

## `[[aspects]]`

Aspect declarations for the graph's aspect forest (v2.2.0).

```toml
[[aspects]]
name = "weighting_standard"
applies_to = ["dose_equivalent"]   # root-only
join_policy = "refuse"             # default for aspects

[[aspects]]
name = "icrp103"
parent = "weighting_standard"
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `name` | string | yes | Canonical aspect name |
| `parent` | string | no | Name of another entry (declaration order is free); absent marks a family root |
| `join_policy` | string | no | `"refuse"` (default) or `"lca"` |
| `applies_to` | array of strings | no | **Root-only.** Kind names the family attaches to; `["*"]` = wildcard |
| `multiplication_policy` | string | no | **Root-only.** `"carry"` (default) |

Aspects are loaded into `graph._aspect_forest` on import and re-emitted
(defaults omitted, parents before children) on export. Root-only keys on
a child entry are a load-time `AspectError`. The comprehensive catalog
declares no aspects: core ships mechanism, domains ship vocabulary.

---

## `[[formulas]]`

The graph loader reads formulas when the file defines a kind lattice. It
resolves each input and the output against that lattice. The expression
describes the relationship for display. The `operation` field selects which
arithmetic operation the formula matches.

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `name` | string | yes | Formula name |
| `expression` | string | yes | Human-readable expression |
| `output_kind` | string | yes | Kind of the result |
| `inputs` | table | no | Bindings keyed by variable name, each with a required `kind`, e.g. `distance = { kind = "length" }` |
| `operation` | string | no | `"*"` (default) or `"/"` |
| `commutative` | boolean | no | Allow swapped inputs. Defaults to `true`. Use `false` for division. |
| `generalizes` | boolean | no | Accept descendants of the input kinds. Defaults to `false`. |
| `notes` | string | no | Additional documentation, empty by default |

---

## `[[constants]]`

Physical constants associated with the graph.

```toml
[[constants]]
symbol = "c"
name = "speed of light"
value = 299792458.0
unit = "meter*second^-1"
category = "exact"
source = "CODATA 2018"
uncertainty = 0.0
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `symbol` | string | yes | Short symbol (e.g. `"c"`, `"h"`, `"k_B"`) |
| `name` | string | yes | Descriptive name |
| `value` | float | yes | Numeric value in the given units |
| `unit` | string | no | Unit expression, empty by default |
| `aliases` | array of strings | no | Additional symbols accepted in conversion factor expressions |
| `category` | string | no | Classification (e.g. `"exact"`, `"measured"`, `"derived"`) |
| `source` | string | no | Data source reference |
| `uncertainty` | float | no | Standard uncertainty |
| `kind` | string | no | Kind name (must exist in `[[kinds]]` or built-in lattice) |

---

## `[contexts.*]`

Named cross-dimensional conversion contexts. A context bundles edges that
connect dimensions which are normally incommensurable (e.g. wavelength to
frequency via the speed of light).

```toml
[contexts.spectroscopy]
description = "Spectroscopy: wavelength/frequency/energy via c and h."
edges = [
    { src = "meter", dst = "hertz", map = { type = "reciprocal", a = 299792458.0 } },
    { src = "hertz", dst = "joule", factor = 6.62607015e-34 },
    { src = "meter", dst = "joule", map = { type = "reciprocal", a = 1.9864458571489286e-25 } },
    { src = "joule", dst = "reciprocal_meter", factor = 5.03411656754271e+24 },
]
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `description` | string | no | Human-readable description |
| `edges` | array of tables | no | Context edges, empty by default. Use the `[[edges]]` keys with numeric factors or explicit maps. Contexts do not receive the graph's constant table. |
| `contingent` | boolean | no | Set to `true` for a dated relationship. Edges within one such context can compose, but a path cannot combine two different contingent contexts. Defaults to `false`. |

After import, activate a context with `using_context()`:

```python
graph = ConversionGraph.from_toml("my-graph.ucon.toml")
ctx = graph._contexts["spectroscopy"]

with using_conversion_graph(graph), using_context(ctx):
    wavelength = Number(500e-9, units.meter)   # 500 nm
    frequency = wavelength.to(units.hertz)     # ~5.996e14 Hz
```

---

## Map Types

The `map` field in edges specifies a conversion function. All map types
support lossless round-trip serialization.

### `linear`

`y = a * x`

```toml
map = { type = "linear", a = 0.3048 }
map = { type = "linear", a = 2.2937e17, rel_uncertainty = 1.1e-12 }
```

`rel_uncertainty` is omitted when `0.0` (exact).

!!! note
    Linear maps are normally written with the `factor` shorthand
    instead of an explicit `map` table.

### `affine`

`y = a * x + b`

```toml
map = { type = "affine", a = 1.8, b = 32.0 }
map = { type = "affine", a = 1.8, b = 32.0, rel_uncertainty = 1e-6 }
```

`rel_uncertainty` refers to the slope `a` only (offsets are exact).

!!! note
    Affine maps are normally written with `factor` + `offset` shorthand.

### `reciprocal`

`y = a / x`

```toml
map = { type = "reciprocal", a = 299792458.0 }
map = { type = "reciprocal", a = 1.5e-10, rel_uncertainty = 3e-5 }
```

`rel_uncertainty` is omitted when `0.0` (exact).

### `log`

`y = scale * log_base(x / reference) + offset`

```toml
map = { type = "log", scale = -1, base = 10 }
map = { type = "log", scale = 1.0, base = 10, reference = 1e-12, offset = 0.0 }
```

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `scale` | float | `1.0` | Multiplier on the log result |
| `base` | float | `10.0` | Logarithm base |
| `reference` | float | `1.0` | Reference value (divisor inside log) |
| `offset` | float | `0.0` | Additive offset on the result |

Fields at their default value are omitted on export.

### `exp`

`y = reference * base^((x - offset) / scale)`

Inverse of `log`.

```toml
map = { type = "exp", scale = 1.0, base = 10 }
```

Same fields as `log`.

### `composed`

Chain of two maps: `y = outer(inner(x))`.

```toml
map = { type = "composed", outer = { type = "log", scale = -1, base = 10 }, inner = { type = "affine", a = -1, b = 1 } }
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `outer` | map table | yes | Applied second |
| `inner` | map table | yes | Applied first |

---

## Strict Mode

By default, `from_toml()` raises `GraphLoadError` if any unit referenced by
an edge cannot be resolved. Pass `strict=False` to silently skip unresolvable
edges instead:

```python
# Raises on unknown units (default)
graph = ConversionGraph.from_toml("graph.ucon.toml")

# Skips edges with unknown units
graph = ConversionGraph.from_toml("graph.ucon.toml", strict=False)
```

---

## Minimal Example

A small self-contained graph with two units and one edge:

```toml
[package]
name = "minimal"
format_version = "1.5"

[bases.SI]
components = [
    { name = "length", symbol = "L" },
]

[dimensions.length]
basis = "SI"
vector = [1]

[[units]]
name = "meter"
dimension = "length"
aliases = ["m"]

[[units]]
name = "foot"
dimension = "length"
aliases = ["ft"]

[units.base_form]
prefactor = 0.3048
factors = [["meter", 1.0]]

[[edges]]
src = "foot"
dst = "meter"
factor = 0.3048
```

```python
from ucon.graph import ConversionGraph, using_conversion_graph
from ucon import Number

graph = ConversionGraph.from_toml("minimal.ucon.toml")
m = graph._name_registry_cs["meter"]
ft = graph._name_registry_cs["foot"]

with using_conversion_graph(graph):
    print(Number(1, m).to(ft))   # <3.28084 foot>
```
