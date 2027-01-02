# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **The ten SI prefixes `Scale` was missing** (#406, `ucon/core/_types.py`,
  `ucon/resolver.py`). `quetta`, `ronna`, `yotta`, `zetta` and `exa` above
  `peta`, and `atto`, `zepto`, `yocto`, `ronto` and `quecto` below `femto`.
  Iteration over `Scale` now yields 31 members rather than 21, and
  `Scale.of(10, 30)` returns `Scale.quetta` where it returned an unnamed
  member rendering `10^30`.

  This is naming, not new capability. Since #390 (v2.4.2) the conventional
  prefixes are a registry over `Exponent` rather than the set of
  representable scales, so every one of these ten powers was already exact
  and already reachable. **No member is added at 10⁻⁴**: `Scale.of(10, -4)`
  is exact and renders `10^-4`, and `‱` is a symbol this project would be
  coining rather than representing, which is why
  [ADR 013](docs/internal/decisions/013-the-vector-is-the-only-carrier.md) §2's
  "one member is added" for `basis_point` was withdrawn by its 2026-11-22
  amendment.

  Three consequences, each pinned by a test.

  **`nearest()` clamps further out.** It answers from the same iteration, so
  the bottom of the table moved from `femto` to `quecto` and the top from
  `peta` to `quetta`. A value near 10⁻²⁰ lands on `zepto` where it used to
  clamp to `femto`. #390's own record of `femto × femto` returning `femto`
  was a symptom of that clamping; that product is `Scale.quecto` now, where
  it rendered `10^-30` at v2.4.2.

  **Eight catalog symbols needed priority.** `_lookup_factor` attempts
  prefix decomposition *before* an exact name lookup, which is what makes
  `kg` a kilo-gram rather than the kilogram unit. Introducing `a`, `y`, `z`,
  `r`, `q`, `E`, `Y`, `Z`, `R` and `Q` put eight existing symbols within
  reach of it: `yd` would have read as yocto-day rather than yard, `au` as
  atto-dalton rather than astronomical unit, and likewise `Eh`, `ah`, `asb`,
  `at`, `qt` and `rd`. They joined `_PRIORITY_ALIASES`, where `ft` had stood
  against femto-tonne since before this release — a set #467 (Fixed, below)
  retires within this same release window: the eight stand protected as what
  they always were, declared aliases, which now win outright. A test derives
  the shadowed set from the catalog and asserts it is exactly those eight, so
  a later unit whose symbol starts with one of the ten cannot slip past.

  **`Scale.by_value()` stopped collapsing its keys.** It rounded to fifteen
  *decimal places*, which is the identity on every prefix down to `femto`
  and sends every power below it to `0.0`, so `atto` through `quecto` would
  have shared one key of which the dict keeps one. Exact powers of ten are
  already exact floats, so the rounding absorbed no noise and is gone. The
  21 keys this release inherited are unchanged.


### Changed

- **`Number.to` memoizes its dispatch decision on the graph** (#409,
  `ucon/core/_types.py`, `ucon/conversion.py`). Choosing between the method's
  three exit paths cost more than the arithmetic it chose, and nothing in that
  choice reads the magnitude, so it is now derived once per `(src, dst)` pair
  and recorded in `Graph._conversion_plan_cache`. The prelude moved into
  `Number._conversion_plan`, which returns the path, its map or `fold_scale`
  ratio, its licensing context and its residual-scale correction; what remains
  in `to` is the part that reads the value.

  Measured against `fc92c21` with `make benchmark-regression --ref main`,
  best-of-9, one process per case, control settled at 0.4% between arms:
  `convert.scalar` 1.33x, `convert.scale-only` 1.75x, `convert.string` 1.30x,
  `convert.compound` 1.80x, `convert.cross-dimension` 1.36x. Every other case
  in the harness is inside the noise band. The compound figure was not
  predicted: v2.4.6 projected roughly 1.4x on the scale-only path alone and
  nothing for the others.

  **The strict guard stays outside the memo**, against the design #409 recorded
  when v2.4.6 declined it. That design keyed on `(src, dst, strict)` and had
  the plan carry the verdict of `contains_unit_by_identity`, on the reasoning
  that the verdict is a pure function of `(graph, src)`. It is, but the key is
  a *value* key and the guard is an *identity* check: `dataclasses.replace` on
  a frozen `Unit` yields an instance that is `==` to the catalog's and shares
  its entry, while being the one case `strict=True` exists to refuse. The plan
  therefore records only whether its path consults the guard, `to` runs the
  check per call against its own source, and the memo's invalidation is exactly
  `_conversion_cache`'s: `add_edge`, nothing else. Had it held the verdict it
  would also have needed clearing in `register_unit`, which writes the
  `_name_registry_cs` the guard falls back to.
### Deprecated

- **Rung two for the six linear ratio units** (#404, `ucon/core/_types.py`).
  `fraction`, `percent`, `permille`, `basis_point`, `ppm` and `ppb` emit
  `DeprecationWarning` at `Number` construction, where they have emitted
  `PendingDeprecationWarning` since v2.4.3 (#393). Removal is 3.0.0.

  This is the rung callers actually see. Python's default filters show
  `DeprecationWarning` in `__main__` and keep `PendingDeprecationWarning`
  silent everywhere, so v2.4.3 opened a window nobody was shown and this
  release is what shows it. Landing it here keeps the whole ladder inside 2.x
  with removal at the major boundary, which is what CLAUDE.md's policy asks
  for.

  Nothing else about the rung changed. The scope, the per-unit replacement
  scales, the message text and the firing point are all #393's, so #393's
  tests carry the new class rather than a second set sitting beside them.
  Three tests were added, each running out of process because the only honest
  way to assert what the default filters do is to leave them alone:
  constructing a `percent` is visible in `__main__`, a cohort still on rung
  one stays silent beside it, and `import ucon` emits nothing even with rung
  two promoted to an error.

  The cohorts that entered at rung one in this same release are unaffected and
  reach `DeprecationWarning` at v2.7.0, since the ladder does not let a rung be
  skipped.

- **Rung one for the three cohorts v2.4.3 held out** (#405). The logarithmic
  ratios, the residual pseudo-dimension tag surface and the count units now
  emit `PendingDeprecationWarning` at `Number` construction. Rung two is
  v2.7.0; removal is 3.0.0.

  | cohort | units | migration target |
  |---|---|---|
  | logarithmic ratios | `bel`, `decibel`, `neper`, `nines` | the logarithmic chart |
  | count units | `each`, `flop`, `op`, `instruction`, `cycle`, `request`, `event` | a count label |
  | the tags | `radian`, `degree`, `gradian`, `turn`, `arcminute`, `arcsecond`, `steradian`, `square_degree` | kinds on unity |

  v2.4.3 excluded all three on one principle: a warning that cannot name a path
  a caller can take is noise. At the time every target landed at v3.2.0.
  [ADR 014] moves the count units' target to v3.0.0 as a count label, a full
  major sooner, so the warning can now name it. The other two need rung one
  somewhere in 2.x or they cannot be removed at v3.0.0 without skipping the
  ladder, and v2.5.0 is the last release that leaves room for rung two at
  v2.7.0.

  The tags cohort is the angle family because that is all the tag retirement
  leaves unwarned: `count`'s entire unit surface is the count units, `ratio`'s
  is the four logarithmic ratios plus the six linear ones already warning since
  2.4.3, and those eight are the remainder. [ADR 014] §10 routes them to kinds
  on unity while routing `count` to the count signature and `ratio` to `Scale`,
  so each cohort names its own target rather than a shared one. Declaring a
  pseudo-dimension has warned since the tag was introduced; what was missing was
  any warning for a caller reaching for a unit that carries one, since the
  builtin four are declared silently so `import ucon` emits nothing.

  `Dimension.pseudo()`'s message now names all three routes. It previously said
  only "declare a Kind over the dimensionless dimension", which [ADR 014]
  superseded for two of the four tags.

  The warning fires at construction for the reason #393 recorded: `ucon.units`
  injects its units into the module dict at import, so a module `__getattr__`
  never fires for them. Construction also catches a unit however it was
  obtained, and catches one hiding as a factor of a product, so `flop/s` warns
  too.

  Nothing changes behaviourally, and `PendingDeprecationWarning` is silent under
  Python's default filters. `import ucon` emits nothing.

### Fixed

- **A scale on the unity reaches the rendered product** (#407,
  `ucon/core/_types.py`). `UnitProduct` absorbs a unity factor into
  `canonical_scale`, which is a `float`. The magnitude came out right and the
  symbol went with the factor, so four quantities five orders of magnitude
  apart all printed `<50.0>`:

  | product | printed | `to_base()` |
  |---|---|---|
  | `centi` on unity | `<50.0>` | `0.5` |
  | `milli` on unity | `<50.0>` | `0.05` |
  | `micro` on unity | `<50.0>` | `5e-05` |
  | `10^-4` on unity | `<50.0>` | `0.005` |

  **Wider than reported.** Absorption never checked whether the unity stood
  alone, so a scaled unity beside a genuine unit was dropped too, and there
  the rendering did not merely omit the scale but contradicted the magnitude
  by it: `<100.0 m>` for a quantity whose base value is 1.0 metre, and
  `<5.0 1/s>` for one whose base value is 5000 per second. Those now print
  `<100.0 cm>` and `<5.0 10^3/s>`.

  **The prefix attaches to a unit symbol; it is never rendered alone.**
  Emitting it as its own token was implemented first and reverted. SI does
  not permit a standalone prefix symbol, and ucon's unit namespace does:
  `c·m` parses as coulomb-metre, `T·m` as tesla-metre, `Mi·m` as
  mile-metre. Over all 7140 products of a scaled unity with a catalog unit,
  re-reading each rendering and comparing in base form:

  | rendering | reads back as the same quantity | wrong number | wrong quantity | unparseable |
  |---|---|---|---|---|
  | before (scale dropped) | 87 | 6933 | 120 | 0 |
  | as its own token (`c·m`) | 0 | 0 | 3995 | 3145 |
  | attached (`cm`) | 6725 | 119 | 86 | 210 |

  A wrong number in a sound dimension is the error class dimensional
  analysis still catches; a sound dimension on the wrong quantity is the one
  it cannot. The attached form coins no notation: it emits exactly the
  string a bare scaled factor has always rendered, identically in all 7140
  cases with an identical re-read verdict, so every collision it can reach
  is one the catalog already had. Its residual failures are those
  pre-existing collisions (`cd` for centi-day against candela), parser
  precedence on a prefixed compound symbol, and #390's explicit-power
  notation, which has no parser support in either direction.

  Where there is no factor of unit power to attach to, the scale renders as
  that explicit power. `centi` on `m²` is not `(cm)²`, and `kilo` on
  `s^-1` is not `k/s`, which inverts the scale and reads as kelvin; both
  render `10^-2·m²` and `10^3/s`. A cross-base attachment is refused for
  the same reason: `kibi * centi` returns `deca`, 10.0, for a true 10.24.

  **The remedy is not a rendering table.** A bare `UnitFactor` rendered the
  scale correctly all along, because `UnitFactor.shorthand` prepends the
  prefix to the unit's own shorthand and the unity's is empty, leaving just
  the prefix. Named and unnamed prefixes were affected identically, which
  rules out a missing symbol as the cause. `UnitProduct` now records the same
  absorption a second time, composed in `Scale` rather than in `float`, on a
  rendering-only `_absorbed_scale` field. **The value never leaves
  `canonical_scale`**, so nothing that reads `factors` sees anything new; a
  sweep of 31 products over eight surfaces (`factors`, `dimension`,
  `base_signature`, `to_base_form`, `factors_by_dimension`, `as_unit`,
  `simplify`, `to_base()`) finds `shorthand` the only one that differs.

  **The obvious alternative regresses, and the tests record why it is not
  taken.** Letting the scaled unity *survive as a factor* so the renderer
  could see it was implemented first and reverted. `canonical_scale` is a
  `float` precisely so every dimensional consumer can multiply it through
  without interpreting it; a factor is structured, and each consumer has to.
  Three did not: `base_signature` and `to_base_form` gained a `one` term, so
  `5 k/s` stopped normalizing against `hertz` and a working conversion became
  `ConversionNotFound`; `factors_by_dimension` raised `ValueError` for two
  scaled unities, on a path `Graph._convert_products` takes; and exempting
  the unity from those fixed the refusal and then lost the scale, converting
  `100 centi-unity × metre` to `<100.0 m>` where it must be `<1.0 m>`, wrong
  a hundredfold and silent.

  Reconstructing the scale *from* `canonical_scale` is the other alternative,
  and is declined. The float is exact but the symbol is not recoverable from
  it: named prefixes would return by table lookup, #390's exact unnamed
  powers need the logarithm inverted plus a rule for which base to prefer,
  and a residual left by *cancellation* is indistinguishable from an absorbed
  prefix of the same value. #395 declined resolving a unit by its rendered
  form for the same reason.

  Three consequences.

  **The symbol renders only where it accounts for the whole residual.** A
  caller-supplied seed, an inherited residual or a cancellation residual
  beside it leaves the symbol off, which is what every such product rendered
  before. So what the shorthand shows, times what the factors show, is always
  the magnitude.

  **Absorbed scales compose exactly where `Scale` can.** `centi` times
  `milli` on unity renders `10^-5`, because v2.4.2 made same-base `Scale`
  arithmetic exact. Cross-base
  compositions cannot be represented exactly and render no symbol, as before.
  The exactness test compares on the float side, since `Exponent.evaluated`
  is an exact `int` for large powers and `10**24 != 1e24`.

  **The arithmetic operators carry it.** They multiply `canonical_scale` onto
  an already-constructed product, after `__init__` has decided about the
  symbol, so each of those six sites re-runs that decision. Without it
  `<50 c> * 2.0` printed `<100.0>`.

  No existing test changed. `tests/ucon/core/test_unity_scale_rendering.py`
  adds 273, including a structural guard asserting that `_absorbed_scale` is
  named by exactly `__init__`, `_carry_absorbed` and `shorthand`, so a later
  change cannot quietly route a rendering-only field into a value path.

  This is the construct [ADR 013] names as the migration target for the six
  linear ratio units now on rung two, so the rendering had to be right before
  the v3.0.0 retirement asks callers to adopt it.

- **Declared names resolve ahead of prefix decomposition** (#467,
  `ucon/resolver.py`, `ucon/comprehensive.ucon.toml`). `_lookup_factor`
  attempted decomposition before direct lookup, so any declared alias that
  also read as prefix-plus-unit was unreachable by parsing: the catalog
  claimed the spelling and the resolver gave it to code anyway. Twenty
  defects, every one invisible until looked for. Seventeen aliases resolved
  to the wrong quantity — `cd` reached centi-day rather than the candela,
  `pt` pico-tonne rather than the pint, `kt` kilo-tonne rather than the
  knot, and `nmi` nano-mile rather than the nautical mile, the cruelest of
  the set: same dimension, so nothing refused, and every value off by a
  factor of 8.7×10⁻¹⁰. Three operator-bearing aliases (`J/m2`, `m/s2`,
  `m2/s`) could not parse at all, dying in tokenisation before lookup was
  attempted.

  The rule is now: a spelling the catalog declares belongs to the catalog,
  and decomposition serves the spellings nobody claims. `km`, `mL`, `GB`,
  `mcg` and `fT` decompose exactly as before. Three placements carry it.

  **Case-sensitive direct lookup moved ahead of the prefix loop; the
  case-insensitive fallback did not.** It stays behind decomposition, so a
  case variant of a declared alias (`fT`, femto-tesla) cannot hijack a
  prefixed reading by matching `ft`.

  **The grammar keeps precedence where it succeeds, with a whole-string
  fallback where it fails.** A compositional reading built from declared
  factors is equivalent, so composites still parse structurally; a grammar
  failure now falls back to a whole-string case-sensitive lookup, which is
  what makes the operator-bearing aliases reachable. One exception is
  dimensional rather than cosmetic: a declared exponent-bearing symbol
  (`deg²`, the square degree) wins over its split reading, because degree²
  is angle² and not solid angle under the tag-isolated pseudo-dimensions.

  **`_PRIORITY_ALIASES` is retired.** It was the hand-maintained shadow of
  exactly this rule, rescuing `min`, `ft` and `yd` one noticed collision at
  a time while the seventeen unnoticed ones resolved wrong. The one member
  whose only protection it was, `ah`, is now declared as an alias of
  `ampere_hour` in the catalog, where claims live.

  Two observable consequences. `parse_unit("kg")` returns the kilogram unit
  rather than kilo-gram — the same quantity in its declared shape, which
  moves the fold-scale bookkeeping of chained dosages (`1 mg/kg` still
  equals 1×10⁻⁶, pinned at the value level). And the spelling `nmi` now
  names the nautical mile; the nano-mile remains reachable by structure,
  never by parsing its colliding rendering, per #395's discipline.

  `tests/ucon/parsing/test_alias_integrity.py` pins the invariant that
  would have caught all twenty: every declared alias resolves, and
  `1 <alias>` equals `1 <unit>`.

### Documentation

- **The binary prefix tables list all six members** (#406,
  `docs/reference/scales-and-prefixes.md`, `docs/reference/api.md`). `exbi`,
  `pebi` and `tebi` have been in `Scale` since the binary prefixes landed, but
  both reference tables stopped at `gibi`. The same omission the decimal table
  carried, so it is corrected in the same place.

- **The prefix-collision section states the rule #467 installed** (#469,
  `docs/reference/scales-and-prefixes.md`). The section described the
  precedence #467 inverted: it opened by saying the parser prefers a
  prefix-plus-unit reading and offered `kg` as kilo-gram, where `kg` now
  resolves to the kilogram unit, and it presented its table as the handful of
  symbols rescued from decomposition, which is what the retired
  `_PRIORITY_ALIASES` was. Rewritten to the rule as shipped: a declared
  spelling resolves to the unit declaring it, decomposition is the fallback for
  spellings the catalog does not claim, and `kg` against `km` is the contrast
  that shows it. The table gains `cd`, `pt`, `kt` and `nmi`, the four
  documented here that the hand-maintained set never covered, and is marked
  illustrative rather than a register.


## [2.4.9] - 2026-12-30

### Added

- **`ActiveContext` carries an aspect forest** (#457, `ucon/system/__init__.py`,
  `ucon/_bootstrap.py`, `ucon/__init__.py`). The context bundled a
  `KindLattice` and no forest, so a caller composing a calculation context
  could scope one of the two peer strata and had to thread the other by hand.
  ADR 008 makes `Aspect` a peer of `Kind`; the context did not reflect that
  peerage, because `ActiveContext` arrived at v2.0 and the aspect stratum at
  v2.2.0, and the field for the sibling was never added alongside. The forest
  itself was never missing: `ConversionGraph._aspect_forest` has carried it
  since v2.4.0 and the cache round-trips it, which is why `Number` arithmetic
  already consults aspects. What was missing was the scoping surface. Now
  `active().aspects` returns the active `AspectForest`, `active_aspects()`
  joins the accessor set beside `active_kinds()`, and `use(system,
  aspects=forest)` scopes a forest for a with-block, inheriting from the
  enclosing context when unsupplied and restoring on exit, exactly as
  `formulas`, `kinds` and `strict` already do. Eager initialization defaults the
  field from the graph the way it already defaults `kinds`, so after
  `import ucon` the shipped catalog's thirteen aspects are reachable from the
  context rather than only through the graph.

  `AspectForest` is exported from the top level alongside `Aspect`, since a
  caller cannot pass `aspects=` without naming the type.

  **The field is declared after `strict` rather than beside `kinds`.** Grouping
  it with its peer would shift `strict` and break positional construction of
  `ActiveContext`, which is not an additive change. The ordering is a
  compatibility constraint and the docstring carries the peerage instead; a
  test pins it, so a later tidy-up cannot silently reorder the fields.

- **The TOML ontology loaders and the join-policy symbols ship from the top
  level** (#458, `ucon/__init__.py`). `load_kinds_file`,
  `parse_kinds_payload`, `load_aspects_file`, `parse_aspects_payload`,
  `JoinPolicy` and `JoinRefused` are now exported from `ucon` and listed in
  `ucon.__all__`. All six were reachable only at `ucon.kinds` and
  `ucon.parsing`, which CLAUDE.md does not treat as the public surface, and the
  published currency guide instructed readers to import two of them that way.
  A caller composing a calculation context from loadable ontologies was
  therefore reaching past the declared API to do the thing the guides describe.

  Nothing moved and nothing was renamed; the submodule paths keep working and
  resolve to the same objects, which a test pins. Inside `ucon.parsing` the
  four loaders stay lazy, since their deferral exists to keep `ucon.kinds` and
  `ucon.aspects` off the `ucon.units` to `ucon.resolver` bootstrap path, and
  the top-level re-export happens after both are loaded.

  Two guides now print the supported import. `docs/guides/conversion-contexts.md`
  folds its second import line into the first, and
  `docs/architecture/kind-of-quantity.md` takes `JoinPolicy` from `ucon`.

  `tests/ucon/test_public_surface.py` is new, and holds the package to its own
  declaration: every name in `ucon.__all__` resolves, the list has no
  duplicates, and each of the six loads a fixture or builds a lattice through
  the top-level name.

### Documentation

- **The finance walkthrough stops teaching a declined architecture and a defect
  the library refuses** (#461, `docs/guides/domain-walkthroughs/finance.md`).
  The page had not been revised since v1.x and two of its sections were not
  stale but wrong. Its central claim was that modelling a denomination as
  `Dimension.count` silently conflates money with counts, printed as
  `dollar(100).to(units.each)` returning `<100 ea>` and
  `dollar(50) + units.each(3)` returning `<53 USD>`. Neither happens in any
  setup: with the unit adopted and its system active the first raises
  `ConversionNotFound` and the second `UnitsNotNormalizable`, and without
  adoption the first raises `UnitDefinitionMismatch` on graph identity. Two rows
  of the page's comparison table asserted the same two outcomes. The remedy it
  proposed, a `currency` basis component with `wage_rate` and `price_per_unit`
  dimensions over it, is the alternative
  [ADR 014](docs/internal/decisions/014-counting-is-not-measuring.md) declines,
  so the page also contradicted the currency guide corrected at v2.4.8 (#450,
  #451).

  The page now teaches the accepted model: a denomination is a label on a count
  with no base form and no scaling, roles are kinds with join policies, and a
  rate is an edge in a dated contingent context. It states where the refusal
  actually comes from today, which is the absent `base_form` rather than a
  structural denomination guard, and names the v3.0.0 count signature that makes
  it structural. It records that the basis component was considered and declined
  along with the reason, rather than dropping the section silently.

  Three further corrections. The six linear ratio units carry a deprecation
  admonition naming each one's `Scale` target, since every example in two
  sections has emitted `PendingDeprecationWarning` since v2.4.3 (#393) and the
  page said nothing; the warning also carries the rendering caveat that a scale
  on unity is dropped by `UnitProduct` until #407. The wage chain divides by
  hours rather than by `units.each`, which returned `<40.86538461538461
  USD/ea²>` and was only correct because the page read `.quantity` off it and
  discarded the unit. And `Unit(name=..., shorthand=...)` is gone, since `Unit`
  has no `shorthand` field, along with the `ucon.core` imports and a block that
  used `Unit` and `Dimension` without importing them.

  All nine Python blocks on the page run as written and print what they claim.


## [2.4.8] - 2026-12-29

### Documentation

- **The currency guide declares roles, not denominations** (#450,
  `docs/guides/conversion-contexts.md`). The published section taught a kind per
  denomination (`usd` and `eur` under a `money` root, with
  `default_kind="usd"` on the unit) and presented the re-label on arrival as
  the feature. That is the degenerate case: the kind of a dollar amount is a
  role, and filling the slot with the denomination leaves nowhere to say what
  the money is. The section now declares `holding` and `income` families with
  the join policies that make them mean something, shows a dated rate
  re-denominating a reserve balance without touching its role
  (`<921400.0 EUR [reserve_balance]>`), and shows two balances totalling to
  their `holding` parent while a balance plus an income refuses. Units declare
  no `default_kind`. Every block runs as written.

- **Two `[[kinds]]` examples stop making `equivalent_dose` a child of
  `absorbed_dose`** (#452, `docs/architecture/kind-of-quantity.md`,
  `docs/guides/migrating-to-v2.md`). The shipped catalog makes both children of
  `specific_energy`, whose `join_policy` is `refuse`; the published TOML made one
  the parent of the other, so a reader who copied it got a lattice where
  `lca(absorbed_dose, equivalent_dose)` returned `(absorbed_dose, LCA)`: an
  equivalent dose summable with an absorbed dose and reported as one, which is
  the `Gy`/`Sv` conflation #352 made `==` and `/` refuse. An equivalent dose is
  not a refinement of an absorbed dose but a second quantity of the same
  dimension, which is why `radiation_weighting` is a formula and not a cast.
  Both examples now carry the refusing `specific_energy` parent, and both load
  from the page as printed.


## [2.4.7] - 2026-12-28

### Fixed

- **A contingent-context refusal is no longer laundered into an
  unlicensed path** (#440, `ucon/conversion.py`). `_admits` declines an
  edge that would make a path draw on a second dated table, and
  `_bfs_convert` applied it — but reported the exhausted search as a plain
  `ConversionNotFound`. `convert()` treats a miss as grounds to retry in
  product space, where no contingent filtering applies, so the refused
  path was composed anyway and recorded `license_ = None`: a caller asking
  `convert_with_license` was told every edge on it was definitional. Two
  rate tables quoting different currencies against one hub therefore
  produced a cross-rate neither published, with no date of its own.
  `_bfs_convert` now raises `ContingentCompositionRefused` on a declined
  exhaustion, exactly as `_bfs_convert_cross_dimensional` already did; a
  genuine miss still raises `ConversionNotFound`, so the product-space
  retry for package-bound composite edges is untouched. Every prior test
  of the rule crossed dimensions, which is why the same-dimension arm went
  uncovered; six tests now pin it.

### Documentation

- **A currency worked example on the conversion-contexts guide**
  (`docs/guides/conversion-contexts.md`). Exchange rates are the case the
  `contingent` flag was built for, and the guide documented neither. The
  new section declares denominations on `Dimension.count` with no edges
  between them, puts the rates in a dated `contingent=True` context with
  star topology on one base, and shows `default_kind` re-kinding on
  arrival only where a dated table licensed the edge. `contingent` is now
  in the API summary table. Native currency units remain tracked by #292;
  the example uses ordinary user-defined units.

- **A worked money ontology across the strata** (#442,
  `docs/internal/examples/money-kind-ontology.md`). The KOQ machinery exists so
  a user can author an ontology whose semantics the type system then enforces,
  and the tracked examples had no instance of one being authored. Money is the
  sharpest case, because three distinctions all get called "a dollar amount" and
  only one of them is a kind: the denomination belongs to the dimension stratum
  (a count label, ADR 014), the form — currency, commodity, deposit — to the
  aspect stratum (ADR 008), and the role — income, holding, liability — to the
  kind lattice. The example authors the role tree with its join policies, the
  form family beside it, and shows addition, claims, a dated FX conversion and
  formula-derived rates each deferring to those trees: a `reserve_balance`
  arrives in euros still kinded `reserve_balance`, because the rate table knows
  the price of a dollar and nothing about what the money is. Licensing supplies
  provenance; the lattice supplies semantics. It also measures why form cannot
  live in the kind tree — folding it in either makes adjusted gross income
  unrepresentable or destroys its identity on aggregation — and records that
  composed kinds are declared rather than derived until ADR 013 §4 lands at
  v3.2.0. Asserts shipped behavior only; no change to `ucon/`.

- **The published MCP pages catch up to ucon-tools** (#446,
  `docs/external/ucon-tools`). The submodule those pages are rendered from was
  pinned 17 commits back, at `f213a34`, two ucon-tools minors behind: the
  published guide documented a server singleton that upstream has since
  replaced, where `build_server` is now the supported embedding entry point and
  `create_server` gives each server its own runtime. That is the new
  `embedding.md` page, which joins the `MCP Server` nav block, since a page
  absent from the nav is built but unreachable. The tool reference gains 114
  lines it was missing: `kind` and `aspects` on the `compute` and
  `validate_result` wire surfaces, the kind-folding rules with their
  `join_refused` and `disjoint_kinds` errors, aspect-only validation judging
  each axis independently, and namespaced aspect vocabularies. No change to
  `ucon/`.


## [2.4.6] - 2026-12-27

### Added

- **`make benchmark-regression` — a ucon-against-ucon harness** (#428,
  `benchmarks/regression.py`). The third of three: `array_operations.py`
  measures the array paths in isolation and `comparative.py` measures ucon
  against pint and astropy, while this one answers the question every
  performance issue in this release actually asked — *is this branch faster
  than `main` on this path, and by how much?* `BENCH_REF=main make
  benchmark-regression` prints both arms, the factor and the delta per case.

  Every figure in #409, #410, #411, #423 and #425 came from a script written
  for that one comparison and deleted afterwards, which is why #409's ceiling
  was quoted three times (3.94x, 2.98x, 3.04x) before measuring 1.45x and why
  figures across those issues are not comparable to each other. The case ids
  are now the stable part, so they are.

  It encodes four measurement hazards rather than leaving them to be
  remembered, each of which produced a published figure that had to be
  retracted:

  - **A `git worktree` arm measures the wrong code.** The editable install's
    meta-path finder resolves `ucon` ahead of `sys.path[0]`, so a worktree arm
    imports the main repo's modules and the A/B compares a branch against
    itself. `--ref` swaps `ucon/` in place via git and restores it, which is
    the only mechanism that changes what gets imported.
  - **One process per case.** A case timed in a shared process carries the
    allocation history of whatever ran before it: #410's control appeared to
    regress 4x when timed last, and was identical on both arms when timed
    alone.
  - **Dunder changes must be real source edits**, never monkeypatches —
    replacing the C-level slot drops the interpreter off its specialized path
    and manufactured a ~3x slowdown in #411 that did not exist.
  - **A control case calibrates the table.** `control.sorted` contains no ucon
    and is sampled three times per arm, because the control is as noisy as what
    it calibrates (1.69 to 2.09 us across back-to-back runs of identical
    source). The measured movement sets a noise band, and any row whose factor
    falls inside it is marked `~` rather than reported as a result.

  Not wired into CI and not a gate — wall-clock figures drift with machine and
  interpreter, the same standing `comparative.py` already has.

- **`make benchmark-compare` — a comparative benchmark harness** against pint
  and astropy on identical operations (`benchmarks/comparative.py`). Keeps
  competitive performance claims reproducible outside the session that made
  them, and encodes the measurement hazards that produced three retracted
  figures while characterizing v2.4.6: arrays must be allocated after the
  scalar timings (allocating 24 MB first inflated ucon's scalar conversion from
  5.3 to 11.2 us), construction must be compared against resolved unit handles
  rather than strings, parse timings must be labelled warm because pint
  memoizes and ucon does not, and astropy needs `au.imperial.enable()` before
  `ft` resolves. Not wired into CI — a soft record, not a gate. (The parse-timing
  hazard was rewritten when #410 landed: all three memoize now, so the warm rows
  compare three cache hits.)

- **Uncertainty propagation guide** (`docs/guides/uncertainty-propagation.md`),
  documenting that **every binary operation assumes its operands are
  independent measurements** (#396). A `Number` records a magnitude, a unit and
  an uncertainty, but not *which measurement* the magnitude came from, so
  `s * s` returns the two-independent-readings answer (`4.0 ± 0.0283 m²`) while
  `s ** 2` returns the exact single-variable one (`4.0 ± 0.04 m²`, NIST TN 1297
  Appendix A eq. A-3). Neither is wrong — exponentiation is unary and can see
  there is one variable; multiplication cannot. The guide states the
  assumption, tabulates where it shows (`s / s`, `s - s`, `s + s`), gives the
  unary workarounds, and documents `propagate_factor_uncertainty=True` for the
  thirty graph edges whose factors rest on measured constants rather than
  definitions. Recording which measurement a value derives from is tracked
  separately as #418 for v3.0.0.

### Changed

- **ROADMAP's v2.4.6 row and performance section rewritten against the
  release's measurements** (#417, #430). The row was written before the work was
  done and corrected twice while it was being measured. This entry replaces all
  three, because the section should record where the row landed rather than
  narrate its drafts.

  | projected | measured |
  |---|---|
  | #410's memo hit at 0.038 us, ~119x ahead of pint | **0.46-0.52 us**, ~**11-12x** ahead |
  | #411 at 1.53x on a compound conversion | **1.806x** |
  | #409's ceiling at 3.94x, then 2.98x, then 3.04x | **1.45x**, declined and moved to v2.5.0 |

  #409's chain is the instructive one. The 3.94x assumed a 1.39 us target that
  was `NumberArray`'s cached-factor path, which pays no per-element tail, while
  the scalar tail is 1.775 us and is not memoizable; every later projection was
  built by subtracting component timings and every one of them overshot, until
  the thing was built and measured at 1.45x — from the comparison fixes alone,
  with no memo and no new state. #410's 0.038 us was the same mistake in
  miniature: it priced the dict lookup without `parse_unit`'s call frame and the
  two ContextVar reads around it.

  The three-way table (ucon / pint 0.26.2 / astropy 8.0.3) arrived with the
  earlier correction and was **re-run 2026-12-27 rather than spliced**:
  `benchmark-compare` times every operation in one process, which is what makes
  a row's three cells comparable to each other and any cell incomparable to the
  same cell in another run. A second table records the release against the
  `2.4.5` tag through `make benchmark-regression`, which isolates each case and
  calibrates with a control. What the earlier correction established is kept —
  pint already ships the cache #409 proposed and is **4.50x** behind on the same
  scalar conversion, so ucon's lead there is `_convert_via_base_form`'s
  build-time prefactors rather than caching. Two claims #410 made false are
  gone: that ucon "does not memoize parsing", and that it "is not fast at being
  handed strings repeatedly".

  Two unbolded rows are kept on purpose. `resolve.cold-compound` at **1.01x**
  says the release stopped ucon parsing twice rather than making it parse
  faster. `convert.scalar` at **0.98x** and `convert.cross-dimension` at
  **0.99x** say a conversion between two already-resolved units costs what it
  cost at 2.4.5 — that path was #409's, and #409 was declined.

  **One pre-existing error, corrected:** the array path's margin over bare numpy
  was stated as 1.02x / "within 2%" in both the row and the section. No
  measurement in either table supports it — the array table's own figures divide
  to **1.10x** (1382.9 us against 1252.5), the earlier three-way table's to
  1.08x, and the 2026-12-27 run to 1.12x. The overhead is a constant rather than
  a proportion, so it reads as a trend: 9.36x at N=10^3, 1.24x at N=10^5, 1.10x
  at N=10^6. The conclusion the row drew is unchanged — the array path needed no
  work.

- **Unit resolution is memoized per `UnitSystem`** (#410). `parse_unit` re-parsed
  the same string on every call; it now consults a `ResolutionCache` held on the
  system that resolved it (`UnitSystem._resolution_cache`, beside
  `_algebra_cache`, both exported from `ucon.system`). This was the one place a
  comparable library was meaningfully ahead — pint memoizes `parse_units` and
  ucon did not — and closing it reverses the comparison rather than narrowing it.

  Measured per case in its own process, best of five, toggling the source in
  place: `parse_unit('kg*m/s^2')` **320.74x** (117.8396 -> 0.3674 us),
  `parse_unit('m/s')` **100.90x** (36.2647 -> 0.3594 us), `parse_unit('ft')`
  **6.83x** (2.6170 -> 0.3830 us), and through the system's own entry point
  `UnitSystem.resolve_unit` **356.32x**, **97.73x** and **8.15x** on the same
  three. End to end that is **1.58x** on `Number.to('ft')` (13.3435 -> 8.4329 us)
  and **7.54x** on a compound string conversion (129.3432 -> 17.1529 us). Against
  pint's own memo the warm figures are **12.11x** ahead on `m/s` and **15.09x**
  on `kg*m/s^2`, because a ucon hit returns a built `UnitProduct` while pint's
  returns a `UnitsContainer` it must still compose.

  The memo is correct under three conditions, each pinned by test:

  - **Scope.** A call with `system=` consults `system.units` before the globals
    and may answer differently from a bare call, so the two keep separate
    sub-caches (`scoped` and `plain`) on the same object. Both stay
    string-keyed, so a hit is one dict lookup.
  - **Parsing graph.** A graph-local registry shadows the globals, so the cache
    records the graph its entries were resolved under and discards them when
    that graph changes. Identity is the only usable test: `Graph` defines
    `__eq__` and thereby nulls `__hash__`, so a graph cannot key a dict.
  - **Registration.** `register_unit` and `register_priority_scaled_alias`
    discard the active system's memo, because a registration can re-bind a
    spelling that already resolved. A spelling that *failed* needs no
    invalidation: only successes are memoized, so a newly registered name is
    picked up with no clearing at all.

  The key is the raw string, never a normalized form, because resolution is
  case-sensitive in both registries — `fT` is femto-tesla and `ft` is foot.
  Results are now **shared**: resolving the same string twice returns the same
  object, as catalog units already did (`parse_unit('m') is units.meter`). A
  returned `UnitProduct` must be treated as read-only; enforcement of that is
  #421. Derived systems (`with_unit`, `extend`) start cold, and resolution
  during bootstrap — before any system is active — runs uncached.

- **`UnitProduct` memoizes `shorthand` and `__hash__` on the instance** (#411).
  Both were recomputed on every access: `shorthand` rebuilt a list of factor
  spellings and joined it, and `__hash__` rebuilt a sorted factor tuple. Both
  are pure functions of `factors` and `canonical_scale`, which are written
  only by `__init__`.

  Measured over three interleaved trials, toggling the source in place —
  `hash(UnitProduct)` **7.57x** (1.5297 -> 0.2021 us), `shorthand` **25.02x**
  (2.9996 -> 0.1199 us), and compound conversion **1.806x** end to end
  (`m/s -> ft/s`, 26.134 -> 14.468 us; `kg*m/s^2 -> lb*ft/s^2`, 1.687x). The
  scalar path is unchanged at 6.4 us, which is correct rather than
  disappointing: a conversion between plain units reaches neither accessor.

  The conversion win is the hash cache, not `shorthand`. A third arm carrying
  only the hash cache captures **99.95%** of the `m/s` win and **95.8%** of the
  `kg*m/s^2` win, because `UnitProduct.__hash__` is called 8 times per compound
  conversion over 2 long-lived objects, while `shorthand` is read twice per
  object *lifetime* — `Graph._conversion_cache` serves every conversion after
  the first, so the accessor is never reached again. `shorthand` is cached for
  the display, comparison and serialization paths, and for #395's history of a
  rendered name substituting an unrelated catalog unit, not for throughput.

  The fill is lazy, diverging from the eagerly-precomputed `_hash_cache` of
  `UnitFactor`, `Dimension` and `Vector`. Those are frozen types with trivial
  constructors; `UnitProduct.__init__` canonicalizes, and most products are
  never hashed or rendered, so an eager fill would move cost onto the common
  path to spare the rare one.

  Memoizing makes "a `UnitProduct` is not mutated after construction" load
  bearing where it had been merely conventional, so the one place in-tree that
  reached into `prod.factors` after construction — a coercion test — now builds
  its product through the constructor instead. Its workaround was unnecessary:
  the comment justifying it claimed a cross-basis dimension multiply would
  fail, but both dimensions are components of a single basis and the
  constructor accepts them. Nothing in `ucon/` writes `factors` or
  `canonical_scale` outside `__init__`.

- **`UnitFactor.__eq__` and `Unit.__eq__` decide with the cheap comparison
  first** (#423). `UnitFactor.__eq__` tested `self.unit == other` before
  `self.scale is Scale.one`, so a scaled factor compared against a plain
  `Unit` ran the full structural comparison (2.349 us) and then discarded it
  on the scale check (0.053 us) — a plain `Unit` carries no scale, so the
  scale decides the answer by itself. `Unit.__eq__` rebuilt both alias bags
  through `_norm` on every call, 0.820 us each; equal raw bags necessarily
  normalize to equal bags, so the raw comparison now short-circuits and
  `_norm` runs only when the raw bags differ. `name` is also compared before
  `dimension`, being the more discriminating and cheaper field.

  Measured over three interleaved trials, toggling the source in place —
  `Unit != UnitProduct` **3.50x** (3.303 -> 0.943 us), same-unit
  `Unit == Unit` **4.83x** (2.262 -> 0.468 us), `Unit != Unit` **1.58x**
  (0.449 -> 0.284 us), and scalar `m -> km` conversion **1.33x** (10.918 ->
  8.199 us). Compound conversion is unchanged, and the plain `m -> ft` path
  showed no reproducible difference across trials.

  The reorderings are over side-effect-free comparisons, so no result
  changes. The `_norm` fallback stays reachable and is pinned by test:
  alias bags that differ raw but normalize equal — `('q', '')`, `('q',)`,
  `('q', '   ')` — still compare equal.

- **`Unit`, `UnitFactor` and `UnitProduct` equality short-circuits on
  identity** (#425). All three ran a structural comparison even when both
  operands were the same object, which on the conversion paths is the common
  case rather than an edge case: units come from the catalog, and separate
  parses return the same instance (`parse_unit('m') is units.meter`). Measured
  **4.49x** on same-object equality (0.458 -> 0.102 us) over three interleaved
  trials. The conversion effect is small (~1.07x on `m -> km`) and is not the
  point — `Unit.__eq__` is on every dict lookup keyed by a unit and every
  membership test against a factor bag, including `Graph._conversion_cache`'s
  own key comparisons.

  Sound because all three equalities are reflexive: every compared field is
  itself reflexive and none is NaN-like. Reflexivity is pinned by test,
  including a `UnitProduct` carrying a residual `canonical_scale`, where
  identity must win over the residual check without bypassing it for
  non-identical operands.


## [2.4.5] - 2026-12-26

### Changed

- **ADR 014 accepted: counting is not measuring.** [ADR 013](docs/internal/decisions/013-the-vector-is-the-only-carrier.md)
  routed `currency` to a ninth basis component. Measured, that installs a
  dimension whose canonical units do not interconvert — the one property every
  other dimension has — and 013 concedes the non-convertibility in its own text.
  Its admission criterion also does not close: every independent countable
  passes independence-plus-a-total-algebra, without bound.

  [ADR 014](docs/internal/decisions/014-counting-is-not-measuring.md)
  (*Counting is not measuring*, Proposed) makes a dimension a **pair** — a
  fixed-width metric vector beside a sparse count signature over an open label
  set. Both are free commutative groups, so both are total under `×`, `÷` and
  `**` and compose independently; neither is a tag. The open label set is what
  forces a second part: a basis column imposes a fixed width on an unbounded
  set. Currency becomes a count label, which refuses `100 USD + 50 EUR` in
  stratum 1 with no `base_form` and no chart-stratum signature check, and keeps
  `usd` through `kWh × USD/MWh` without composing kinds. 013's §1 independence
  veto, §4 and §5 are retained unchanged, and 013 is superseded only in part.

  A **conversion taxonomy** separates scaling (same label, a radix power),
  restandardization (a second standard at a non-radix constant) and contingent
  bridging (empirical and dated — a context edge). `bushel → apple` and
  `USD → EUR` land in the same mechanism for the same reason. None of the three
  sorts families: scaling and restandardization are both present in the count
  part — `nat = log₂e × bit` is a second standard over a count label, carried on
  `Unit.base_form`, which never touches `Dimension`.

  **The metric part is therefore closed by enumeration, not by a test.** It is
  the seven SI base quantities, held by convention rather than derived; nothing
  joins it; every family surviving 013's independence veto that is not one of the
  seven is a count label. `information` is not one of the seven, so it leaves the
  basis: the shipped family is `bit` plus `byte = Scale.of(2, 3)`, a scaling, and
  NIST TN 1943 Figure 3 independently places `Bit` under `Count 1`. `nat` and
  `hartley` still ship, as count-part units with `base_form` prefactors `log₂e`
  and `log₂10`, so nothing becomes unexpressible. The basis narrows from eight
  components to seven, which is the ADR's largest migration — every serialized
  dimension vector has eight entries and `FORMAT_VERSION` 2.0 must read the old
  form. The mole keeps its base status; retiring it is deferred to a successor
  ADR. `Scale` over arbitrary integer bases is downgraded from required to
  wanted, since enumeration asks nothing of `Scale`.

  The ADR states the four questions it answers and grounds them in the
  literature. The diagnosis is established prior art — the SI Brochure §2.2.3
  concedes that a counting unit "cannot be described as a derived unit expressed
  in terms of the base units of the SI"; NIST TN 1943 §6.2 observes it is
  "plainly impossible to catalog every possible counting unit"; and a CCU
  delegate's workshop paper holds that for quantities of unit one, dimensional
  analysis "gives little (or no) added value". Per-label counting units are prior
  art too: Mohr & Phillips, *Dimensionless units in the SI* (Metrologia 52, 2015)
  Table III proposes exactly that, and its eq. (30) keeps two labels in one ratio.
  The three alternative routes the field has taken were built in ucon and
  measured: a single base column for counted entities — mp-units' `dim_currency`
  — still admits `100 USD + 50 EUR` as `<150.0 USD>` here, because ucon guards
  addition on the dimension while mp-units guards it on the C++ unit type.

  What the ADR adds is that the count part is an *algebra* rather than a
  taxonomy, and that the metric basis is closed while the extensible part is not
  the basis. It also answers the objection that stopped the field. Quincey's
  comment on Mohr & Phillips holds that per-label symbols would "require
  international agreement" and become "unworkable" — correct, and measured here
  to be a property of representing a label as a *basis column*: two parties who
  agree on the symbol `photon` still raise `BasisMismatch` when their column sets
  differ, because a column is positional. A free commutative group over labels
  has no column set to agree on, composes over the union of keys, and serializes
  the label into the value rather than the schema. QUDT and Pint are that
  objection realized; this ADR is not in their category. Measured across the
  installable field, each shipped route concedes something structural: Pint's
  dimensionless `count` retains through composition but gates nothing
  (`1 count + 1 radian → 2 count`), its `[photon]` gates correctly but joins the
  basis, and astropy reports `physical_type: unknown` for any labelled quantity
  including its own `ct` and `photon`. No system installable today holds the
  metric basis at seven and carries counting in a second algebra.

  **Accepted 2026-12-24.** The ROADMAP rows for v2.6.0 and v3.0.0 are rewritten
  rather than carrying pointers: v2.6.0 keeps only the chart-stratum half —
  self-referential `base_form`s so cents work — plus #323 and a loadable `fx`
  package, and stops being a 3.0.0 prerequisite; v3.0.0 narrows the metric basis
  to seven instead of renaming it, since a basis without `information` is
  genuinely SI. **One consequence reaches the next release:** v2.4.3 held the
  count units (`each`, `flop`, `op`, `instruction`, `cycle`, `request`, `event`)
  out of deprecation rung one because their migration target was kinds on unity
  at v3.2.0 and "a warning that cannot name a path a caller can take is noise".
  Those units are count labels landing at v3.0.0, so the path exists a major
  sooner and they enter the ladder at v2.5.0 — at rung one (#405), not rung
  two, since v2.4.3 held them out of rung one entirely and a rung cannot be
  skipped; they reach `DeprecationWarning` at v2.7.0. [ADR 013](docs/internal/decisions/013-the-vector-is-the-only-carrier.md)
  is superseded in part, and its §3 premise that the basis is already
  SI-plus-one no longer holds.

- **v2.5.0 characterized and its issues filed.** The release had no milestone and
  no issues attached; its contents existed only as ROADMAP prose. Six issues now
  carry it: rung two for the six linear-ratio units (#404), rung one for the three
  cohorts v2.4.3 held out (#405), the ten absent SI prefixes as named `Scale`
  members (#406), scales on unity dropped in rendering (#407), and the two
  `angular_velocity` issues carried from v2.4.0 (#344, #348). Nothing in the
  release changes behaviour.

  Measuring the ROADMAP row's three candidates corrected two of them. **The row
  claimed "this row carries rung two only";** v2.4.3's rung one covered only six
  units, so the logarithmic ratios, the pseudo-dimension tags and the count units
  must enter at rung one here — which is what the v2.7.0 row ("`DeprecationWarning`
  for anything that entered the ladder at v2.5.0") already assumed. **The row also
  located the unity-scale rendering defect in the unnamed-scale case;** it is not
  there. `Number(50.0, UnitFactor(one, Scale.of(10, -4)))` renders `<50.0 10^-4>`
  correctly, and the scale is lost one layer up in `UnitProduct`, identically for
  named prefixes: centi, milli, micro and `10^-4` on unity all render `<50.0>`
  while `to_base()` returns `0.5`, `0.05`, `5e-05` and `0.005`. The ten absent
  prefixes were confirmed as stated — `Scale` has 21 named members and all ten of
  `quetta` through `quecto` are missing.

- `Number.to_base()` raises `AttributeError: 'UnitFactor' object has no attribute
  'base_form'` for any `Number` whose unit is a bare `UnitFactor`, including
  `Number(50.0, UnitFactor(meter, Scale.centi))`, while `str()` on the same object
  returns `<50.0 cm>`. Reachable only by hand-constructing the factor, since
  `parse_unit` yields a `UnitProduct`, but `UnitFactor` is public. Filed as #408,
  unmilestoned.

- **ROADMAP gains a v2.4.6 performance row and a *Where the performance line
  lands* section**, recording the 2026-12-25 assay against pint 0.26.2 that
  scopes #409, #410 and #411. The finding that shapes the release: ucon's
  array path is already within 2% of a bare numpy multiply at a million
  elements, so the gap is three caching omissions on the scalar and
  resolution paths, not the vectorized one.

### Fixed


- **A conversion between two different units could be admitted by the string a
  scaled unit renders as, defeating the dimension gate** (#395).
  `ConversionGraph._convert_products` resolved a `UnitProduct` to an atomic
  `Unit` by its rendered name (`product.shorthand`) whenever `as_unit()`
  returned `None`, which it does for every single-factor product carrying a
  non-unity scale. That rendering is a scale prefix joined to a symbol, so it
  can name an unrelated catalog unit: nano·mile renders `nmi` but `nmi` names
  the nautical mile, and femto·metric_ton renders `ft` but `ft` names the foot.
  The graph substituted the named unit and converted as that instead.

  Two call sites sat inside the `src.dimension != dst.dimension` branch, as the
  escape taken *before* raising, so the substitution bypassed `DimensionMismatch`
  itself: converting 1 femto·metric_ton (mass) to foot (length) returned
  `<1.0 ft>` — the value unchanged, wearing the target's name. Measured across
  the 22 spellings where a scaled product collides with a catalog unit, 17
  admitted a cross-dimension conversion and none refused. Two sites sat on the
  same-dimension path, where no gate applies at all: nano·mile and nautical_mile
  are both lengths, so `1 nmi → m` returned `1852.0` — the nautical mile's
  factor, in error by a factor of roughly 1.15 billion.

  Resolution by rendered name is now restricted to multi-factor products, which
  is the case it was added for: `Pa·s` parses to two factors and names the
  registered `pascal_second`. A single-factor product already carries its base
  unit and its scale, so it converts structurally and needs no name. After the
  fix the 17 cross-dimension conversions refuse, `1 nmi → m` yields
  `1.609344e-06`, and nano·mile → nautical_mile converts to
  `8.689762419006481e-10` rather than passing through unchanged. The three
  spellings whose two readings denote the same quantity — `kg`, `kgf`, `klbf` —
  are unaffected and still convert to themselves.

  This corrects the conversion only. `nmi` still *parses* as nano·mile; the
  parser's preference for prefix decomposition over an exact catalog match is
  tracked separately.

- **`mole` no longer carries the alias `n`.** A single-letter alias on an
  SI base unit put `n` in the prefix grammar's path, so `fn` resolved to
  femto·mole rather than the fortnight and `kn` to kilo·mole rather than the
  knot. `n` is the quantity symbol for amount of substance, not a unit symbol;
  `mol` is unaffected.

- **`horsepower` and `troy_ounce` shipped rounded prefactors while the units
  defining them shipped exact ones (#397).** Both corrected values are
  derivable from seeds already in the catalog, so the catalog contradicted
  itself:

  - **`horsepower`** is 550 ft·lbf/s. With `foot` at `0.3048` and
    `pound_force` at `4.4482216152605`, both exact, that is
    `745.6998715822702` W (exactly `37284993579113511/50000000000000`). The
    catalog stored `745.7`, high by a factor of `1.0000001722`. Corrected in
    the `base_form` prefactor **and** in the `horsepower → watt` edge, which
    is the path `Number.to` actually takes.
  - **`troy_ounce`** is 480 grain. With `grain` at `6.479891e-05`, exact by
    definition, that is `0.0311034768` kg (exactly `19439673/625000000`). The
    catalog stored `0.031103500000000003`, high by `1.0000007459`. The
    `gram → troy_ounce` edge carried the same error and is corrected to
    `0.03215074656862798` (exactly `625000/19439673`).

  `grain`, `pennyweight`, `foot` and `pound_force` were already exact, so
  these two entries were outliers rather than a rounding policy.
  `tests/ucon/test_customary_prefactors.py` now derives both from the existing
  statutory seeds, and its edge audit gains `gram` and `watt` as anchors —
  which surfaced no further drift.


- **The marshal cache's documented speedup was overstated.** `ucon/_cache.py`
  claimed "~15-25x speedup over TOML parsing", and the v2.0.0 ROADMAP row
  carried the same figure. Measured on the repository's own
  `make benchmark-pint` harness, the cache is 3.5x median on graph load
  (17.9 ms against 62.5 ms) and 1.4x on total `import ucon` (153.7 ms against
  212.0 ms). Both places are corrected; no behaviour changes.


## [2.4.4] - 2026-12-13

### Fixed

- **`simplify()` accumulates exponents instead of overwriting them.** Two
  factors of the same unit at different scales normalize to the same
  `UnitFactor` key when every factor is rebased to `Scale.one`, and the write
  assigned rather than accumulated — so a cancelling pair did not cancel and
  whichever factor was visited last stood in for the sum (#399). `1 kWh/MWh`
  simplified to `<0.001 1/Wh>` instead of `<0.001>`, and `1 kWh·J/MWh` to
  `<0.001 J/Wh>` instead of `<0.001 J>`.

  The defect is dimension-agnostic — `km/ms` was never affected, because those
  two factors carry different units and so never share a key. It was silent
  because `fold_scale()` is computed over the original factors before the
  rebasing loop runs, so the quantity was always right and only the unit was
  wrong; `<0.001 USD/Wh>` reads as a plausible answer. The spurious factor
  nevertheless changed the quantity the `Number` denoted, so `simplify()`
  returned a `Number` unequal to the one it simplified, and the dimension
  changed with it: `Dimension(none)` became
  `Dimension(derived(time^2/length^2*mass))`, which then refused addition
  against the value it came from, blaming a mismatch it had manufactured.
  Whether the canonical magnitude was visibly wrong depended on the surviving
  factor's base-form prefactor — a surviving `W^-1` (prefactor 1) hid the
  corruption where a surviving `Wh^-1` (3600) exposed it.

  `to_base()` already accumulated over the same normalization, so the correct
  idiom was present in the same method's neighbourhood; `simplify()` was the
  outlier. `UnitProduct` prunes zero exponents on construction, so a fully
  cancelling pair now yields a factorless product with no separate pruning
  step.


## [2.4.3] - 2026-12-13

### Deprecated

- **Rung one of the linear-ratio retirement.** `fraction`, `percent`,
  `permille`, `basis_point`, `ppm` and `ppb` as *units* now emit
  `PendingDeprecationWarning` at `Number` construction, citing the removal
  version and a migration path (#393). [ADR 013] routes "a power of a small
  radix on unity" to `Scale`, which makes these six scales that were filed as
  units:

  | unit | 1 unit in `fraction` | replacement |
  |---|---|---|
  | `fraction` | 1.0 | `Scale.one` |
  | `percent` | 0.01 | `Scale.centi` |
  | `permille` | 0.001 | `Scale.milli` |
  | `basis_point` | 0.0001 | `Scale.of(10, -4)` |
  | `ppm` | 1e-06 | `Scale.micro` |
  | `ppb` | 1e-09 | `Scale.nano` |

  `basis_point`'s replacement became expressible only in 2.4.2 (#390) — before
  exact `Scale` powers, 10⁻⁴ had no representation, which is why ADR 013 called
  for adding a member and why its amendment withdraws that.

  The warning fires at construction rather than on attribute access: `ucon.units`
  injects its units into the module dict at import, so a module `__getattr__`
  never fires for them. Construction also catches a unit however it was
  obtained — attribute, alias or parsed string — and catches one hiding as a
  factor of a product, so `kg·%` warns too.

  Nothing changes behaviourally, and `PendingDeprecationWarning` is silent under
  Python's default filters. `import ucon` emits nothing.

  **Not in this rung:** the count units (`each`, `flop`, `op`, `instruction`,
  `cycle`, `request`, `event`) and the logarithmic ratios (`bel`, `decibel`,
  `neper`, `nines`). Their migration targets — kinds on unity and the transform
  stratum — land at v3.2.0, and ADR 013's own disposition table marks the latter
  unbuilt. A warning that cannot name a path a caller can take is noise, so they
  get their rung when that machinery is in sight. The pseudo-dimension tags
  already have rung one: `Dimension.pseudo()` has warned since the tag was
  introduced.



## [2.4.2] - 2026-11-22

### Fixed

- **`Scale` arithmetic computes the exact power.** `Scale.__mul__`,
  `__truediv__` and `__pow__` computed the exact `Exponent`, looked for a
  *named* member at that power, and discarded the exact result when none
  matched — falling through to `Scale.nearest()`, which answers with the
  closest named prefix. **244 of 522 single-base operations returned a wrong
  scale** (#390):

  ```python
  >>> Scale.kilo * Scale.deca
  <Scale.kilo>        # 1000; exact answer is 10000
  >>> Scale.centi * Scale.centi
  <Scale.milli>       # 0.001; exact answer is 0.0001
  >>> Scale.femto * Scale.femto
  <Scale.femto>       # 1e-15; exact answer is 1e-30, nearest clamps at the end
  ```

  Naming cannot close this: a finite set of powers is never closed under
  multiplication, and adding the full SI prefix set *raises* the unnamed count
  from 208 to 528. So the conventional prefixes are now a **registry over
  `Exponent`** rather than the set of representable scales. An exact
  `(base, power)` with no prefix interns to an unnamed `Scale` whose `.name`
  renders `10^-4`, the way `Dimension` already renders
  `derived(mass/time^3)`.

  ```python
  >>> (Scale.centi * Scale.centi).name
  '10^-4'
  >>> Scale.milli * Scale.kilo is Scale.one
  True
  ```

  Unnamed members are built the way `enum.Flag` builds composite members, so
  `isinstance(x, Scale)` holds, iteration over `Scale` still yields only the
  21 conventional prefixes — leaving `nearest()`, `all()` and the parser's
  shorthand map untouched — and `Scale.kilo` keeps its identity. Verified
  identical on 3.7 through 3.14.

  **Cross-base operands keep `nearest()`.** `kibi * kilo` has no exact power
  in either base, so approximating there is correct rather than a defect.

  **Wire format.** The graph cache stored a scale by `.name` and read it back
  with `Scale[name]`, which cannot round-trip a scale no prefix names — and
  two of the three decode sites fell back to `Scale.one` on `KeyError`,
  reading a stored scale back as a silent 1.0. The scale wire form is now the
  exact `(base, power)`, unreadable scale data makes a key unreconstructable
  instead of defaulting, and `_CACHE_SCHEMA` is bumped to 5 so stale caches
  are discarded rather than misread. The cache is generated, gitignored and
  rebuilt on first import, so no action is required.

  Not included, and independent of this fix: the ten absent SI prefixes
  (`quetta`, `ronna`, `yotta`, `zetta`, `exa`, `atto`, `zepto`, `yocto`,
  `ronto`, `quecto`). That is additive vocabulary; the arithmetic has to be
  exact whether or not those names exist.


## [2.4.1] - 2026-11-22

### Fixed

- **`UnitProduct.canonical_scale` participates in identity.** `__eq__` compared
  only `factors`, so two products differing solely in their residual scale were
  equal and hashed equal while yielding different magnitudes:

  ```python
  >>> UnitProduct({}, 1.0) == UnitProduct({}, 100.0)
  True                        # magnitudes 1.0 and 100.0
  ```

  Equal objects that are not interchangeable, and unsafe as dict or cache keys.
  Canonical-form invariant 4d permits a non-unit `canonical_scale` exactly when
  `factors` is empty — which is the case identity missed. A product carrying a
  residual also no longer equals a bare `Unit`, since a `Unit` has none.

  The canonical-form invariant list is also corrected. #318 made a named
  dimension-one factor survive a product but left 4a asserting "no
  dimensionless (NONE-dim) factor survives", and narrowed 5 to the unity
  without saying so — both stated the pre-#318 contract. Amended in place.

  Not fixed, and filed as #387: invariant 4d (`canonical_scale == 1.0` whenever
  `factors` is non-empty) and invariant 7 (the constructor seed composes) cannot
  both hold for a seeded non-empty product. That is a question about what such a
  product means, not about where to put a number.


## [2.4.0] - 2026-11-21

### Added

- **The angle kinds, `plane_angle` and `solid_angle` (#348, #344).** `radian`,
  `degree`, `gradian`, `turn`, `arcminute` and `arcsecond` declare
  `default_kind = "plane_angle"`; `steradian` and `square_degree` declare
  `solid_angle`. They are **two independent roots**, not siblings: the kinds
  carry different dimensions and `KindLattice` rejects a cross-dimension parent
  edge (`CrossDimensionParent`), so `lca` reports `DisjointKinds`. This
  forecloses SI's `sr = rad²`, a *power* relation no parent edge expresses; it
  waits on composing kinds and survives meanwhile only as the hand-squared
  `square_degree → steradian` factor. Nothing new refuses — `rad → sr`,
  `rad/s → Hz` and `W/m² → W/sr` raise what they raised before — the kinds are
  insurance for ADR 013, which dissolves the `angle` pseudo-dimension at 3.0.0.
  Of the cross-domain cases this insures `xdom-018` alone: `rad/s` is a
  `UnitProduct` carrying no kind (needs #342, #343), and `W/m² → W/sr` refuses
  on genuine SI signatures (`M·T⁻³` vs `M·L²·T⁻³`) with no tag involved.


- **`Number.to(..., kind=)` — the kind the caller claims the result is (#373,
  #342, #343).** Default `None` leaves the arrival rule in charge, so every
  existing call is unchanged. A claim is admitted only if *implied* by the kind
  already carried — it restates that kind, or weakens it to an ancestor whose
  `join_policy` permits generalizing. Strengthening a kind or exchanging it for
  a sibling raises the new `KindClaimRefused`; a cross-fiber claim is taken as
  given; `KindNotFound` for an unresolvable name.

  This reaches errors no property of a unit can. *"Report 100 MPa of tensile
  stress as a hydrostatic pressure"* converts `MPa → MPa`; `0.5 MJ/m³ → kPa` is
  a legitimate modulus of resilience while `500 kJ/m³ → kPa` *as a stress* is
  not, and unclaimed the two are one conversion returning `<500.0 kPa>`. Only
  the claim separates them — which is why the product-signature `default_kind`
  plan on #342/#343 could not.

- **An `energy_density` kind**, declared and attached to nothing. A second root
  on `Dimension(pressure)` rather than a child of `pressure`: same dimension and
  same derivation — `(N·m)/m³` reduces to `N/m²` — but a different quantity, so
  `lca` reports `DisjointKinds` against the pressure family. `J/m³` carries no
  `default_kind` deliberately, for the reason above.

- **`Number.to(..., aspect=)`, and the first aspect families in the catalog
  (#343).** Closes the last two must-fails of UnitSafe's pressure cluster —
  *"report dynamic pressure as static pressure"* and *"equate atmospheric with
  lithostatic pressure"* — taking it to 6 of 6. Both convert a unit to itself
  **and** carry the same kind on both sides, so neither a unit nor a kind could
  reach them: what differs is an adjective.

  `pressure_role` (`static_pressure`, `dynamic_pressure`) and `pressure_origin`
  (`atmospheric_pressure`, `lithostatic_pressure`, `hydrostatic_pressure`) are
  declared on `join_policy = "lca"` with `applies_to` naming the pressure kinds,
  so a quantity with no kind cannot carry them. They are **not** kinds, and the
  reason is a must-pass row: `P0 = P + ½ρV²` is static plus dynamic, kinds refuse
  addition across disjoint members, so kind-ifying these would make Bernoulli's
  equation refuse. As aspects the sum lifts to the family root — a total
  pressure, role unspecified — while the relabel still refuses, because a claim
  is gated on implication rather than on the join (#376). One declaration serves
  both operations.

  Claims resolve family-wise, so a value may carry a role and an origin at once
  and a claim about one leaves the other alone. Unknown names propagate the
  forest's own `AspectError`.

- **The graph cache now carries the aspect forest.** `ucon/_cache.py` serialized
  the kind lattice and silently dropped aspects, so a declared forest existed
  only under `UCON_NO_CACHE=1` — latent until this release, since no aspects were
  declared. Encode, decode and a parent-first builder now mirror the kinds pass.

- **The surface power density kinds: `irradiance`, `radiative_forcing` and
  `heat_flux` (#344).** Three ISO 80000-7 / IPCC quantities share `W/m²`, and
  UnitSafe names the confusion directly — *"equate radiative forcing with heat
  flux as physically identical quantities"* and *"report solar irradiance as
  radiative forcing"*. Disjoint siblings under a refusing
  `surface_power_density` root, the idiom the power, pressure and frequency
  clusters already use, so a crossing refuses while every same-kind conversion
  in the cluster still admits. Nothing attaches them: `W/m²` is a `UnitProduct`
  and the unit genuinely does not say which quantity it carries, so the caller
  states it with `Number.to(..., kind=)`.

  This is the first kind in the catalog whose dimension is declared as an
  **expression** (`"mass/time^3"`) rather than a registered name, since `W/m²`
  reduces to M·T⁻³ and SI does not name it.

- **Clearance vs blood flow, and hydraulic head vs distance (#344).** Two more
  of UnitSafe's unclustered `koq_mismatch` must-fails. `volumetric_flow_rate`
  roots `clearance` and `blood_flow` (L³/T); `length_quantity` roots `distance`
  and `hydraulic_head`. Both pairs fail the add-test — a total clearance is the
  sum of *clearances*, never of a clearance and a flow, and a head and a
  distance do not sum at all — so they are kinds rather than aspects.

  Nothing attaches them. `meter` carries no `default_kind` and must not: most
  lengths are plain distances, and tagging the unit would force a claim onto
  every one of them. Every clearance must-pass in the benchmark is a same-kind
  unit conversion and still admits.

  `gfr` is **deliberately not** declared as a sibling of `clearance`: the
  benchmark keys its GFR must-passes as `clearance`, so splitting them would
  refuse a claim the dataset makes. Recorded as a test so the omission reads as
  a decision rather than an oversight.

- **Weight basis and administration route as aspects (#344).** Two more
  unclustered `koq_mismatch` must-fails: *"treat ideal body weight and actual
  body weight as identical for dosing"* and *"equate oral morphine equivalent
  dose with IV morphine equivalent dose"*. `body_weight_basis`
  (`ideal_body_weight`, `actual_body_weight`) and `administration_route`
  (`oral_route`, `intravenous_route`), both on `join_policy = "lca"`, with
  `body_mass` and `drug_dose` declared as the kinds they attach to since `mass`
  had none.

  Aspects rather than kinds because the pair **sums**: a total opioid burden is
  the sum across routes, which is the entire purpose of a morphine-equivalent
  dose. `30 mg` oral plus `10 mg` IV now answers `<40 mg [drug_dose]
  #administration_route>` — total dose, route unspecified — while relabelling
  one route as the other refuses. Kind-ifying them would have broken the sum.

  Nothing attaches them: a bare `kg` is neither a dose nor a body weight, and
  still carries no kind or aspect.

- **Canonical `one`: the unity unit is named, and `"1"` resolves to it (#307).**
  The catalog already declared a `Dimension(none)` unity unit, but with
  `name = ""` — undiscoverable, so `"1"`, `"dimensionless"` and `"unitless"` had
  been given to `fraction`, which carries `Dimension(ratio)`. The obvious
  dimensionless literal therefore landed on the one fiber where a
  `Dimension(none)` kind cannot attach, and
  `Number(20, parse_unit('1'), kind=radiation_weighting_factor)` raised
  `KindDimensionMismatch`. The unit is now `units.one` and those three aliases
  resolve to it, so `Gy * w_R` answers `<40 Gy [dose_equivalent]>` with the
  literal a caller would write.

  `""` is kept as an alias deliberately: dimensionless *constants* are carried
  by the empty-string unit name. `fraction` keeps `frac` and keeps
  `Dimension(ratio)` — emptying the ratio fiber into `Scale` is 3.0.0's work.

- **Division dispatches kinds through its own table (#381).** `/` consulted the
  formula registry with the same key `*` uses, so a formula declared for a
  *product* answered the *quotient* — `Gy * w_R` is a dose equivalent and
  `Gy / w_R` claimed to be one too. v2.3.0's #352 shipped the refusal half of
  this (`Gy / Sv` stopped cancelling to `1.0`); this is the dispatch half.

  **Operation is now part of a formula's identity.** `KindFormula` gains an
  `operation` field — `Operation.MULTIPLY` (default) or `Operation.DIVIDE` — and
  every registry index is keyed on it, so all four lookup tiers and the
  collision guard became operation-aware together. `commutative` is unchanged
  and remains a different axis: operand *order within* one operation.

  This widens #347's guard, which read a product and a quotient over one input
  tuple as a single signature — so the inverse declaration ADR 013 §4 names as
  the route to a quotient kind was unregisterable. Both now register, each
  answers only its own operation, and a collision *within* an operation still
  refuses. Additive: formulas declared before this default to `MULTIPLY`.

- **A dimension-one unit that names a quantity survives a product (#318).**
  `UnitProduct` dropped every `Dimension(none)` factor at construction, keeping
  its *scale* and discarding the unit — so the scale survived without the thing
  it scaled, and a money-rate unit could not be constructed, kinded, or carry a
  declaration. `USD/kWh` rendered as `1/(kW·h)` and `100 kWh × 0.12 USD/kWh`
  answered `<12.0>`; they are now `<UnitProduct USD/(kW·h)>` and `<12.0 USD>`.

  The discriminator is **identity, not name**: #307 named the canonical unity
  `one` in this same release, so "anonymous" stopped being a usable proxy for
  "is the identity" — a first cut rendered `one * kg` as `one·kg`. Folding keys
  on the unity itself, so `one * kg` is `kg` while `USD/h` keeps its symbol.

  Four sites carried the same "dimensionless means unity" assumption: the
  reduction path, both construction fast paths, and `Unit.shorthand`, which
  blanked every `Dimension(none)` unit — making `USD` invisible on a bare
  `Number` while a one-factor `UnitProduct` of the same unit rendered it.

  This reverses a stated canonical-form invariant: "no dimensionless factor
  survives" becomes "no *unity* factor survives". Six tests encoding the old
  form are updated, each gaining a companion for the new rule. Magnitudes are
  unchanged — a scaled symbol carries its scale on the surviving factor, a
  scaled unity still folds into `canonical_scale`. Unblocks the money-rate
  pattern ADR 011 reserves for fee schedules: `500 MWh × 48 USD/MWh` now
  answers `<24000.0 USD [usd]>` in both operand orders, pinned as a test.

- **A kind on an unnamed derived dimension no longer breaks the TOML
  round-trip.** `Dimension` renders a vector with no registered name as
  `derived(mass/time^3)`, which is a *rendering*, not an identifier —
  `parse_dimension` rejects it with *"Unknown dimension identifier 'derived'"*.
  Both `_serialize_kind` and `_dimension_to_expression` treated it as a name and
  emitted it verbatim, so any such kind failed to reload. The expression is now
  rebuilt from the vector (`M/T^3`) whenever the name is a `derived(...)`
  rendering. Latent until now, because no kind was declared on an unnamed
  dimension.

### Documentation

- **Three roadmap corrections, all scheduling rather than scope.**

  *`**` moves from v2.3.1 to v3.2.0.* The deferred-behaviour suite named the
  contradiction: the bullet's own "Blocked by" line cites `DerivedKind` and a `**`
  dispatch row as **v3.2.0** work, while "Fixed in" claimed v2.3.1 — three minor
  releases ahead of its prerequisite. v3.2.0 already lists the dispatch row, so the
  bullet now sits beside it.

  The test docstring also records *why* it matters, since `kind is None` reads as
  harmless: `**` launders the kind stratum.
  `Gy[absorbed_dose] + Sv[dose_equivalent]` raises `JoinRefused`, while
  `(Gy)**2 + (Sv)**2` answers `<13.0 Gy²>` — squaring two incommensurable
  quantities makes them addable. And `None` is a false claim, not a missing one:
  `Gy²` has a kind and lacks a *name*, as `m × m` is `derived(length^2)`.

  *v2.6.0 and v3.0.0 decouple from the currency basis component (#292).* The
  basis-component design rested on currency needing a guard that holds with no kind
  lattice installed; #383 made that guard structural, since base-form signatures
  carry the currency symbol. The v3.0.0 row now states the basis rename and shim
  retirement on their own footing — `information` has held slot 8 since before
  currency was proposed — with the slot-9 fold contingent on #292's review, and
  v2.6.0 no longer asserts 3.0.0-prerequisite status.



- **A regression suite pinning the deferred behaviours**
  (`tests/ucon/test_deferred_behaviours.py`). Eleven assertions record what
  ucon does *today* where what it does is known-wrong, filed, and blocked
  behind a release that has not happened: the `nines` scalar/additive
  contradiction (#341), same-unit addition on points and levels (#340's
  explicitly out-of-scope half, ADR 009 §3), `lm → cd` (#346), the
  dimensionless kinds that cannot attach to `percent`/`fraction` (#344),
  `rad² ↔ sr` and the idempotent tag algebra (#348), `Number` being
  unhashable (#353, blocked on #362), `**` dropping the kind, and the
  torque/energy and pressure/energy-density clusters converting freely
  (#342, #343). Each test's docstring names the issue, the blocker and the
  release that closes it, so changing one of these behaviours fails CI and
  points the reader at the filed cause instead of inviting a re-diagnosis.
  The file is not a specification of intent; it is the companion to
  `tests/ucon/core/test_operator_stratum_grid.py` for behaviours that are
  not cells of that grid.


- **The v2.4.0 roadmap row records that #342 and #343 moved to #373.** Both issues
  prescribed `default_kind` on product signatures. Measurement against UnitSafe says
  otherwise: four of cluster 7's six must-fails convert a unit to itself
  (`MPa → MPa`), which no unit-keyed tag can reach, and tagging `J/m³` with
  `energy_density` would fail the must-pass `0.5 MJ/m³ → kPa` — the same operation as
  the must-fail `500 kJ/m³ → kPa`, differing only in the claim. A `kind=` argument on
  `Number.to()` (#373) clears 12 of the 14 must-fails against the lattice as it
  stands, since `join(torque, energy)` already refuses while `join(torque, torque)`
  admits. Both issues keep their diagnoses and carry a comment pointing at #373.

## [2.3.0] - 2026-10-20

### Added

- **Ordering and the reflected operators on `Number` (#353).** `__lt__`,
  `__le__`, `__gt__` and `__ge__` route through one three-way `_compare` and
  agree with `__eq__` (same `1e-12` window), so `sorted`, `min` and `max` now
  work and `units.meter(1) < units.foot(1)` is no longer a `TypeError`. A
  dimension mismatch, a kind join the lattice refuses, and an aspect conflict
  all refuse ordering exactly as `+` refuses them; the chart stratum does not,
  since all three chart classes are monotone, so `3 dB < 10 dB` and
  `20 °C < 25 °C` are well posed. A pair no algebraic factor relates still
  needs `.to()` first — `celsius(20) < kelvin(300)` raises
  `UnitsNotNormalizable`. `__ne__` is now defined rather than inherited. The
  reflected `__rmul__`, `__radd__`, `__rsub__` and `__rtruediv__` each admit
  exactly what their forward form admits, so `2 * units.meter(3)` answers
  `<6 m>` and `2 / units.meter(4)` a reciprocal length, while `2 + a` and
  `2 - a` stay `TypeError`. `__hash__` and `__floordiv__` stay absent — the
  hash waits on `Number` being frozen (#362, sequenced at 3.0.0 by ADR 009).

- **`var`, the volt-ampere reactive (#345).** Completes the W/VA/var
  degeneracy cluster: `reactive_power` was declared but unreachable, no unit
  carrying it. `var` declares `default_kind = "reactive_power"`, resolves as
  `var` / `VAr` / `volt_ampere_reactive`, takes SI prefixes (`kvar`), and
  shares the coherent power `base_form` (`m²·kg·s⁻³`) with `watt` and
  `volt_ampere`. All four cross-kind conversions in the cluster now refuse —
  `W → var`, `var → W`, `var → VA`, `VA → var` — while same-kind arithmetic
  and prefix scaling work. No conversion edge is declared: the refusal belongs
  to the kind stratum, as `watt ↔ volt_ampere` already does. `var` is
  unreachable by the `base_form` BFS oracle, so `make base-forms-check` does
  not cover it.

- **`PolynomialMap`: calibration curves become expressible, with a
  single-valued inverse (#331).** Real calibrations — Callendar–Van Dusen for
  a platinum RTD, the NIST ITS-90 thermocouple references, a fitted load-cell
  quadratic — are not compositions of the five existing maps.
  `PolynomialMap(coefficients, domain, rel_uncertainty=0.0)` takes
  coefficients in **ascending** order (`coefficients[i]` multiplies `x**i`),
  matching the TOML `coefficients` key; composition with another polynomial or
  with a linear/affine map folds into one `PolynomialMap`. `inverse()` returns
  a `PolynomialInverseMap` — the single branch monotone on the declared
  `domain`, so uncertainty transports as across any other edge. A polynomial
  that turns inside its domain raises the new `NonMonotoneOnDomain` naming the
  turning points rather than choosing a root; narrowing the domain to one side
  restores the branch, and a critical point *on* a boundary is fine (`x²` over
  `[0, 1]` inverts to the square root). Degree 1 inverts to an `AffineMap`;
  degree 0 is not invertible. Both types round-trip through package TOML
  (`type = "polynomial"`, `type = "polynomial_inverse"`) and the binary cache,
  and `_CACHE_SCHEMA` is bumped to 4 — an older cache carries no tag for
  either type. `Unit.chart` is untouched.

- **The KOQ floor: degeneracy-cluster units declare their kind (#327).** Where
  the SI gives two units the same dimension to mark a kind distinction, those
  units now carry a `default_kind`: `gray → absorbed_dose`,
  `sievert → dose_equivalent`, `hertz → periodic_frequency`,
  `becquerel → radioactive_activity`, `watt → real_power`,
  `volt_ampere → apparent_power`. One kind is added, `periodic_frequency`.
  With #322's refusing clause, `1 Gy → Sv`, `1 Bq → Hz` and `1 W → VA` refuse
  across a static edge while a dated/contingent table still licenses a
  re-kind. `joule` and `pascal` are left generic — no sibling SI unit
  distinguishes work from heat or pressure from stress, so a Number stays free
  to carry `kinetic_energy` or `mechanical_stress`; the torque/energy and
  pressure/stress must-fails are the model's declared-kind responsibility
  (ucon-tools#62).

- **The arrival rule — `.to()` re-kinds at a `default_kind` unit**
  (#305, #322, #327). The second half of `Unit.default_kind`, whose
  declaration shipped in #306; ADR 011 states the rule:

  > the target's declared kind wins, **unless it is already an ancestor of the
  > current kind**, in which case the finer kind survives — and when the two
  > kinds are **siblings**, only an edge licensed by a contingent context may
  > re-kind; a static edge **refuses**.

  Narrowing is unlicensed on the same grounds as siblings: both relabel onto a
  claim the value does not imply, so both refuse across a static edge with the
  new `KindArrivalRefused` (exported from `ucon`). So
  `Number(1, gray, kind=absorbed_dose).to(sievert)` refuses, a dated FX table
  still re-kinds `usd → eur`, and conversion *within* a kind keeps the finer
  label — 8 bits of `payload_size` are 1 byte of it. Across *different*
  dimensions the conversion transformed the stuff (`E = h·f`), so the arrival
  kind is adopted with no license, and converting to a unit that declares no
  kind drops a kind that no longer fits the result's dimension. The new
  `Graph.convert_with_license` returns the licensing context's name alongside
  the map; `convert` is unchanged. Resolution is best-effort — an unknown
  declared name leaves the kind untouched. Aspects are unaffected, and
  `NumberArray` has no kind stratum (#297).

- **`ConversionContext.contingent` — dated tables no longer chain (#317).** A
  context edge is either *definitional*, licensed by an exact constant, or
  *contingent* — a dated table that could have been otherwise. The rule: a
  path may draw on **at most one** contingent context. Composing a tariff
  (`joule → USD`) with a rate table (`USD → EUR`) previously returned a euro
  energy price nobody quoted; it now raises the new
  `ContingentCompositionRefused`, which names both tables and is distinct from
  `ConversionNotFound` because a declined path and an absent one are different
  facts. `contingent` defaults to `False`, so nothing shipped changes —
  `spectroscopy` and `boltzmann` are exact by SI and keep chaining.
  Composition *within* one contingent context is permitted, which is what
  ADR 011's star topology relies on: `EUR → GBP` resolves through USD from a
  single table at a single date.

- **`[[contexts]]` in package TOML — conversion contexts ship as data
  (#282).** `UnitPackage` had no `contexts` field, so a domain package could
  not distribute a context even though graph-level TOML round-tripped one. A
  package now declares `[[contexts]]` with nested `[[contexts.edges]]`, parsed
  into the new `ContextDef` and exposed as `UnitPackage.contexts` —
  array-of-tables with a `name`, matching every other package section rather
  than graph TOML's keyed `[contexts.<name>]`. Context edges reuse `EdgeDef`,
  so the `factor`/`offset` shorthand, explicit `map` specs, and
  constant-licensed factor expressions (`factor = "k_d"`) all work.
  `Graph.with_package` **registers** each context rather than inserting its
  edges — loading the package makes the conversion available, and it applies
  only while `using_context` has it active. Pre-existing limit, unchanged:
  context edges resolve between plain units, not scaled or composite
  endpoints, so `meter → hertz` resolves under a context, `nm → THz` does not.

- **`default_kind` on `Unit` — the first unit→kind association (#305).** A
  unit may declare the `Kind` it measures when nothing says otherwise, via
  `Unit(default_kind="...")` or a `default_kind` key on a `[[units]]` entry. A
  `Number` built with no explicit `kind=` takes the declaration; an explicit
  `kind=` always wins. Names resolve against a lattice at load time (local
  before ambient, as `Constant.kind` already does) and are qualified by the
  `namespace` rewriter, so a package may declare both a kind and the units
  that name it; resolution is best-effort, leaving the Number unkinded rather
  than raising on a name the active lattice does not know. Like `scalable`,
  the field is metadata — excluded from `Unit` equality and hashing.

### Changed

- **Unit-declared kinds join unkinded operands permissively; explicit kinds
  stay strict (#325).** A kind attached by `Unit.default_kind` is a default,
  not an assertion. Under strict mode a default-kinded operand meeting an
  unkinded one now inherits the default under `+`/`−` and drops it under
  `×`/`÷`, silently — `1 Hz + 1 (1/s)` is one quantity written two ways, and
  `1 Hz × 3 s` is a compound that declares nothing. A kind the caller attached
  explicitly still raises `KindMismatch`. Provenance is derived, not stored: a
  kind is a default iff it equals what the unit's own declaration resolves to.
  Prerequisite for the KOQ floor's declarations — without it, every mixed
  expression `hertz` appears in would have regressed.

### Fixed

- **Scalar `*` and `/` are gated on level-vs-gain, and the `base_form`
  invariants are enforced (#340).** `Number.__mul__` and `__truediv__`
  consulted no chart notion when the other operand was a scalar, so every
  logarithmic and interval unit returned a wrong magnitude in silence —
  `Number(10, units.decibel_watt) * 2` answered `<20 dBW>`, which is 100 W
  where twice 10 W is 13.010 dBW. Scalar multiplication is repeated addition,
  so it now answers to the **additive** rules: point + point and level + level
  refuse with the new `ScalarArithmeticRefused`, while gain + gain admits, so
  `2 × (3 dB)` is still the 6 dB cascade and `10 dB / 2` the geometric half.
  The gate covers `a * 2`, `a / 2`, `2 * a` and `2 / a`; `a ** 2` is untouched
  — repeated *multiplication* is a different rule. Nine shipped units refuse:
  `celsius`, `fahrenheit`, `reaumur`, `decibel_watt`, `decibel_milliwatt`,
  `decibel_volt`, `decibel_spl`, `pH` and `nines`, while `decibel`, `bel`,
  `neper` and `rankine` (#339) keep scaling.

  Two invariants stop being allowlists. `BaseForm.__post_init__` now enforces
  a positive, finite prefactor and a non-empty tuple of `(Unit, exponent)`
  pairs, where `prefactor=-1`, `nan`, `inf`, `0.0` and `factors=()` were all
  accepted before. And `Unit._set_base_form` guarded only "already set", so
  one call could turn `10 dBW + 1 W` into `<11.0 dBW>` with
  `make base-forms-check` green; it is now refused on any unit whose declared
  edges give it no `(prefactor, factors)` representation.

  Both guards ask one new read-only query, `Graph.scale_class(unit)`,
  returning `"ratio"`, `"gain"`, `"level"` or `"point"` — #356's rule read in
  reverse, over a unit's whole multiplicative neighbourhood (product-edge
  table included) rather than its own edges. A unit the graph declares no
  edges for reads as a ratio scale, as do unanchored ratio scales such as
  `radian` and `percent`. Verdicts are memoized per graph, cleared by
  `add_edge`. Not closed here: `20 °C + 20 °C` still answers `<40 °C>`, since
  `_require_normalizable` exempts same-unit operands.

- **Formula-signature collisions are refused at registration (#347).**
  `FormulaRegistry.register` wrote its kind-identity indexes with
  `setdefault`, so two formulas claiming one input signature with *different*
  output kinds were both admitted and the kind the stratum read came down to
  registration order — invisible to lookup, since the loser was erased before
  any tier ran and the ancestor walk's `AmbiguousFormula` never saw it.
  `register` now refuses the pair up front with the new `CollidingFormula`,
  naming both formulas, the contested signature and the two output kinds, and
  leaves the registry unmodified. One rule at the one ingestion site covers
  the EXACT, COMMUTATIVE and GENERALIZED tiers, and so both `*` and `/`. Two
  formulas that *agree* on `output_kind` remain admissible, first writer wins.
  The DIMENSIONAL tier stays unguarded: it discards kind identity by
  construction and is opt-in per call (`dimension_fallback=True`).

- **`==` and `!=` consult the aspect stratum (#353).** The aspect peer of the
  kind hole #352 closed: two `Number(1, units.gray)` values carrying *sibling*
  positions under one `Aspect` root compared `True` while `+`, `*` and `/` all
  raised `AspectRefused`. `_resolve_eq_aspects` resolves on the multiplicative
  rule and reports a refusal as *unequal* rather than raising, so `__eq__`
  stays total. Comparison therefore refuses on conflict only, never on silence
  — `gray(1)#dry == gray(1)` is still `True`. Ordering, which carries no
  total-function obligation, raises `AspectRefused` for the pair instead.

- **`/` and `==` consult the kind stratum (#352).** `gray(1) / sievert(1)`
  cancelled both kinds and answered a bare `<1.0>`, and
  `gray(1) == sievert(1)` answered `True` — the claim `must-fail-011` exists
  to block, reachable without ever calling `.to()`. `_resolve_truediv_kind`
  consults the `FormulaRegistry` first, so a formula may name the quotient's
  kind, and refuses with `FormulaNotFound` when the lattice refuses the join;
  `_resolve_eq_kind` reports a refusal as *unequal* rather than raising,
  keeping `__eq__` total and `!=` following by inheritance. So `W == VA`,
  `Hz == Bq` and `Gy == Sv` are now `False` and `Gy / Sv` refuses, while
  same-kind quotients, kinded-over-unkinded quotients, and kinds the lattice
  *can* join stay anonymous ratios (`kind=None`). The operator × stratum
  cross-product is now asserted cell-by-cell in
  `tests/ucon/core/test_operator_stratum_grid.py`, so the next ungated
  operator fails CI; the chart column's admissions are recorded as
  expected-for-now, since chart dispatch lands in v3.2.0.

- **The `base_form` oracle no longer propagates across an offset, retiring the
  hand-written allowlist.** `scripts/generate_base_forms.py` walked affine
  edges by slope and ignored the offset, so it would mint `base_form = 1·K`
  for `celsius`; a four-name list (`_NULL_BASE_FORM_NAMES`) suppressed that
  after the fact, which is how `rankine` came to be suppressed in error. The
  BFS now refuses to cross an offset-bearing affine edge exactly as it already
  refuses a log/exp edge, so `celsius`/`fahrenheit`/`reaumur` are absent from
  the expected map on their own and the list is empty. It survives as an empty
  name because its *positive* assertion has no replacement: the oracle reaches
  144 of 234 units, so inferring the null set from absence would reject
  `tesla`, `weber`, `siemens`, `molar` and ~90 others.

- **`rankine` carries a `base_form` (#339).** It is a pure scaling of kelvin —
  `0 °R = 0 K`, factor `5/9` — but was named in
  `generate_base_forms._NULL_BASE_FORM_NAMES` beside the three
  conventional-zero scales. Rankine is the absolute Fahrenheit-degree scale;
  only the degree *size* is Fahrenheit's. Removing the name makes
  `make base-forms-check` demand the value the generator's own BFS oracle
  already derives, and the stored prefactor follows the v2.1.6/2.1.7
  convention — compose exactly in `Fraction`, convert to float once — so the
  regression test asserts equality with `float(Fraction(5, 9))` rather than a
  tolerance. Two consequences: `units.rankine(20) + units.kelvin(5)` no longer
  raises `UnitsNotNormalizable`, and `canonical_magnitude` / `to_base()` now
  convert (`100/9 K`) instead of returning the raw quantity.

- **`contingent` now has a TOML key, so a packaged dated table arrives dated
  (#329).** `ConversionContext.contingent` (#320) had no serialized
  representation, so a context shipped in a package always loaded as
  **definitional** and the composition guard never fired on it: a package
  declaring a hub tariff (`joule → USD`) and euro reference rates
  (`USD → EUR`), both `contingent = true`, resolved `1 GJ → EUR` silently. The
  flag now survives `ContextDef` and `[[contexts]]` parsing,
  `ContextDef.materialize`, `from_toml`, `to_toml` and the binary cache, and
  `_CACHE_SCHEMA` is bumped to 3 — a stale cache missing the key would restore
  `False` and reintroduce the defect. The default is unchanged: a context is
  definitional unless it says otherwise.

### Documentation

- **`[Unreleased]` consolidated; the v2.3.0 roadmap row reads `Complete`.**
  Nine interleaved section headers reduce to one each; #352 (#360) and #347
  (#363) are marked shipped, and `__hash__` is stated as not in this release.

- **`ROADMAP.md` recast around the UnitSafe gate and re-scoped; ADR 013
  proposed.** The roadmap is now ordered by what the UnitSafe benchmark
  exercises rather than by principle, with a *The UnitSafe gate* section
  recording what the benchmark does and does not reach here, and a *Where the
  chart defects land* table replacing "angle becomes a real dimension" — angle
  stays a quantity of dimension one, with `plane_angle` and `solid_angle` as
  kinds. Thirteen issues surfaced working the chart stratum and the KOQ floor
  (#339–#348, #352–#354) reduce to four root causes, the largest being the
  pseudo-dimension tags; eight open issues are its consequences (#307, #318,
  #321, #336, #341, #344, #346, #348).
  [ADR 013](docs/internal/decisions/013-the-vector-is-the-only-carrier.md)
  (*The vector is the only carrier*, Proposed) supplies the retirement v3.0.0
  had named without content — dimensional identity in the basis vector, tags
  absorbed or dissolved rather than deleted to `none`, currency a basis
  component, `count` and the angle family as kinds on unity, linear ratios as
  `Scale`, kinds composing through a normal form. It supersedes ADRs 005, 011
  and 012, each cross-referenced, and the intended `%` API is specified by
  example in
  [proposals/percent-on-unity](docs/internal/proposals/percent-on-unity.md).

  Where the releases now sit. **v2.3.0** is *stratum wiring and invariant
  enforcement* — the three routes by which the kind stratum could be bypassed
  (#340, #352, #353) and the invariants that were allowlists (#340, #347) —
  with `rankine` (#339) and `var` (#345) landed against it. **v2.3.1** is
  *Unity and the dimensionless fold* (#307, #318). The deprecation ladder,
  3.0.0's only true prerequisite, moves forward to v2.4.0/v2.5.0. The KOQ
  catalog floor **splits**: the angle clusters and the product-signature
  `default_kind` mechanism become v2.4.0 (#342, #343, #344's angle half,
  #348's kind half), and the half that needs the merged fiber becomes v3.1.0
  (#341, #346, the remaining dimensionless kinds, `sr = rad²`). The Turnstile
  moves to v3.2.0. Array parity (#297, #298) is the one row found *not* to be
  a prerequisite and is left unsequenced; **#292 currency is** one — no
  `currency` dimension or unit exists today and the SI basis still carries
  `information` in slot 8 — as is part of the KOQ floor, since `xdom-018`,
  `xdom-020` and `pr-028` refuse today *only* because the tags differ.

- **`Unit.chart` withdrawn: the catalog already declares the chart class**
  (#336, with #339, #340 and #341 filed alongside). The proposal under
  [`proposals/declared-unit-chart`](docs/internal/proposals/declared-unit-chart.md)
  is withdrawn and **no field ships** — no TOML key, no `to_toml` emission, no
  `_CACHE_SCHEMA` bump, no dataclass field, no hand-written declarations. The
  class is derivable from the declared edge vocabulary: a unit's numerals are
  a logarithm iff it is the source of an `exp` edge or the target of a `log`
  edge, and origin classes are the components under pure-scaling edges; add
  one physical fact — thermodynamic temperature has an absolute zero, realised
  by `kelvin` — and the census of all 234 units falls out as **222 ratio / 3
  interval / 9 logarithmic** with zero disagreements. The proposed fourth
  `transformed` class is **declined**: addition on the `nines` chart has
  exactly one meaning, the parallel-redundancy law, so `nines` is
  `logarithmic`, and `PolynomialMap` is a cross-dimensional edge rather than a
  numeral scheme. `logarithmic` needs no parameters either — `reference` is
  already a populated field on `LogMap`/`ExpMap`, and the field-vs-power
  distinction is already carried by `scale`.

  [ADR 010](docs/internal/decisions/010-chart-nomenclature.md) and
  [ADR 009](docs/internal/decisions/009-turnstile.md) §4 are **amended in
  place** per the house convention: ADR 010's naming Decision stands, but the
  one Consequences bullet forbidding the class to be read from a `Map`'s
  algebraic form is withdrawn (both original bans — never from `base_form`,
  never from an arbitrary sibling edge — stand), its Context claim that v2.2.0
  shipped a declared field is marked counterfactual, and 009 §4's two `[live]`
  cases are withdrawn as failing on re-test. **The 2.2.2 re-key reverses**:
  the 62 same-fiber pairs over 34 units it would have unblocked are *correct*
  refusals with a misleading message, since `base_form` is load-bearing for
  the arithmetic and not only for the meaningfulness check — admitting
  `50 % + 1 fraction` would yield `51 %` where the answer is `150 %`. Those
  pairs are unblocked by #283, ADR 013's retirement and #339, not by relaxing
  the gate. `ROADMAP.md` is brought into line.

- **ADR 012 — what "dimensionless" means.** The v3.0.0 pseudo-dimension
  retirement is named in the roadmap as "degree et al. become first-class", a
  phrase that admits two readings with opposite consequences. ADR 012 records
  the decision required — *does a named dimensionless unit remain a
  distinguishable symbol in the unit algebra, or is it unity?* — with both
  options costed, plus a third that resolves per family, since `radian²` has a
  correct target (steradian) while `count²` has none. Proposed, not accepted.
  Three open issues are symptoms of the same gap: `Dimension(none)` factors
  are dropped from `UnitProduct` at construction while pseudo-dimensions
  survive (#318), `parse_unit("1")` yields `ratio` where a formula wants
  `none` (#307), and pseudo-dimensional units cannot normalize so comparison
  refuses across them (#313). The ADR separates three families that
  "dimensionless" bundles — exact-factor (`percent`, `degree`, `steradian`),
  no-relation (owned by `⊤_d` at the kind stratum) and non-multiplicative
  (`decibel`, owned by the chart stratum) — of which today's
  `Dimension(ratio)` holds the first and third at once. It also records a
  sequencing hazard: `Dimension(count)` ships seven units and no count kinds,
  so giving them a canonical scale before populating that lattice would turn
  today's refusal of `flop/s + Hz` into a silent admission. Money is assessed
  as `Dimension(count)`, which currency will ship on **without a compatibility
  claim across v3.0.0**; ADR 011 gains a pointer, since it chose
  "dimensionless" for currency before the factor-dropping behaviour was known
  — the first thing #292 must settle.

## [2.2.2] - 2026-09-18

### Fixed

- **Comparison and additive arithmetic refuse units they cannot normalize
  instead of ignoring them.** (#313) `_canonical_magnitude` falls back to
  the raw quantity when a unit has no `base_form`, so `__eq__`, `__add__`
  and `__sub__` treated `1` of such a unit as `1` of every other unit in
  its dimension. Three families were affected, wrong in both directions:

  | expression | before | now |
  |---|---|---|
  | `Number(1, kelvin) == Number(1, celsius)` | `True` | refuses |
  | `Number(0, celsius) == Number(273.15, kelvin)` | `False` | refuses |
  | `Number(180, degree) - Number(pi, radian)` | `176.86 deg` | refuses |
  | `Number(20, decibel) == Number(1, neper)` | `False` | refuses |

  A new `UnitsNotNormalizable` names both units, the operation, and the
  conversion that resolves it. The relationships exist in the
  `ConversionGraph` — `Number(0, celsius).to(kelvin)` has always returned
  `273.15 K` — but these paths are pure functions of `(quantity, unit)`
  and deliberately consult no graph, so the honest answer is a refusal
  rather than a number. Converting first succeeds as before.

  Same-unit operands are untouched: `0 °C == 0 °C` and
  `90 deg - 90 deg` behave exactly as they did. Cross-dimension
  comparison still returns `False` rather than raising. A `UnitProduct`
  is refused when any single factor is unnormalizable.

  This supersedes the behavior 2.2.1 documented, where affine operands
  combined unscaled on the grounds that arithmetic then agreed with
  `__eq__`. They did agree, and both were wrong.

  Angle units are *not* given a `base_form` to fix their third of this:
  `BaseForm.factors` is contracted to reference only canonical SI base
  units, and angle is a pseudo-dimension with no SI base expansion, so a
  radian-based factorization would violate the type's invariant. Making
  angle, ratio, and count comparable on their own terms needs a separate
  within-dimension canonical scale, which is design work rather than a
  point release.

### Documentation

- **Roadmap recast around the chart defects.** `ROADMAP.md` marked v2.2.0
  planned after it had shipped, and had no home for the correctness work
  that followed. It now records a **v2.2.x scale correctness train**
  (symmetrical with v2.1.x), moves currency to its own v2.4.0 ahead of
  array parity at v2.5.0, and adds a *Where the chart defects land*
  section.

  That section exists because #309 and #313 are not standalone bugs: ADR
  009 predicted both, and the Turnstile evidence record (internal) documents
  `1 rad + 180 deg → <181 rad>` as a shipped defect before it was
  reported from outside. The v2.2.x refusals are a waypoint — 3.1.0's
  chart stratum is meant to *compute* some of what 2.2.2 refuses — and
  the table says which release does which so the interim is not mistaken
  for the destination.

  Also notes that #282 is the last open Turnstile prerequisite, putting
  v2.3.0 on the critical path for v3.1.0, and that
  the internal release-plan trajectory table is superseded from
  2.2.0 onward.

## [2.2.1] - 2026-09-18

### Changed

- **The publish workflow refuses to release a tag whose changelog section
  is missing.** (#311) Release notes are generated by scanning
  `CHANGELOG.md` for `## [<tag>]` at tag-push time. When the content was
  still under `## [Unreleased]`, the scan matched nothing, wrote an empty
  file, and the GitHub release was created with a blank body — silently,
  with every step reporting success. Seven releases shipped that way:
  `2.1.2` through `2.1.7`, plus `2.1.2a1`.

  A preflight now runs before the build and before any upload, so a
  missing section fails the run while it is still cheap to fix — promote
  the section, move the tag, push again. Guarding after the upload would
  instead leave the package public and the run red, with a re-run
  skipping PyPI and failing the same check. Alpha and beta tags are
  exempt, matching the mainline-ancestry check's existing exemption,
  since those may come from feature branches. A second check rejects a
  section header that matches but has no body.

  No effect on the published package. The seven blank release bodies have
  been backfilled from the changelog.

### Fixed

- **`Number` addition and subtraction now convert operands stated in
  different units.** Both operators guarded the dimension and then combined
  raw magnitudes, so `parse("1 volt") - parse("1000 millivolt")` returned
  `-999.0 V` while `==` reported the two equal. Any same-dimension pair with
  a differing scale was affected — `1 meter - 100 centimeter`,
  `1 hour - 30 minute`, `1 kilogram - 500 gram` — and the wrong value came
  back silently, with no exception at any boundary.

  `other` is now restated in the left operand's unit before the magnitudes
  combine, using the same `_canonical_magnitude` normalization `__eq__`
  already performed. That makes comparison and arithmetic agree: whenever
  `a == b`, `(a - b).quantity` is zero. The rescaling is pure algebra over
  `base_form` prefactors and consults no `ConversionGraph`, so additive
  arithmetic still needs no active graph, and matched-unit operands take a
  fast path that leaves their magnitudes bit-identical.

  Uncertainty is rescaled by the same factor before quadrature. Previously
  `1 V ± 0.03 V` combined with `100 mV ± 10 mV` propagated
  `sqrt(0.03² + 10²)`, mixing volts with millivolts.

  Units with no `base_form` — affine temperature scales, logarithmic units,
  units defined only by a graph edge — normalize to themselves and so still
  combine unscaled. That matches `__eq__`, which reports `1 K == 1 °C`, and
  leaves the two consistent; correcting affine arithmetic is separate work.
  `NumberArray` is unchanged: it refuses mismatched units uniformly across
  comparison and arithmetic, which is internally coherent.

### Documentation

- **ucon-tools docs submodule advanced to v0.9.0.** The
  `docs/external/ucon-tools` pin had been frozen at 0.4.5rc1 while the
  MCP-server guide and tool reference it serves into the docs site were
  rewritten upstream; the published pages now describe the consolidated
  discover/define/system tool surface.

## [2.2.0] - 2026-09-12

### Removed

- **The flat aspect model, outright.** `AspectSet`, `AspectJoinPolicy`,
  `join_aspects`, `AspectRule`, and the formula aspect-projection
  machinery (`KindFormula.aspect_rules`, `project_aspects`, the
  aspect-carrying `FormulaRegistry.apply` signature) are deleted — no
  deprecation shim. None of these names was ever exported through
  `ucon/__init__.py`, and an unkeyed set cannot distinguish conflict
  from absence (the defect the aspect stratum exists to fix).
  `FormulaRegistry.apply` now takes kinds only and returns
  `(formula, output_kind, match_kind)`: formulas do kind work; aspect
  propagation belongs to the stratum's carry rule.

### Added

- **Family-wise aspect resolution in Number arithmetic.** Addition and
  subtraction resolve per family: equal positions carry, differing
  positions join at their LCA under the ancestor's policy (`refuse`
  raises `AspectRefused`), and partial presence consults the ambient
  strict bit — strict refuses, permissive inherits with a warning.
  Multiplication and division follow the carry rule: a factor's
  provenance rides the product even past kind degradation, and partial
  presence carries per the family's `multiplication_policy`. No path
  drops a position silently. Single-operand operations (`.to()`,
  scalar `*`/`/`, `**`, `simplify()`, `to_base()`, `Ratio.evaluate()`,
  `UnitSystem.adopt()`, `Bridge.apply()`) thread aspects unchanged.
  `resolve_add_aspects` / `resolve_mul_aspects` ship via
  `ucon.aspects`.
- **D3 namespacing: full qualification + the `namespace` rewriter.**
  (#285) Package-declared kinds and aspects carry `pkg:name` — aliases
  included, since an unqualified alias collides across packages exactly
  the way a name does. The ergonomics are recovered by
  `rewrite_namespace` (via `ucon.parsing`): `namespace = "pkg"` in
  `[package]` qualifies every unprefixed declared name and
  kind-reference (kinds, aspects, formula inputs/outputs, constant
  kinds); `@name` escapes to root; `pkg:name` spellings pass through
  as explicit cross-package references. The rewrite is a pure
  dict→dict transformation that consults nothing loaded (it cannot
  shadow) and consumes the `namespace` key (it is idempotent, and its
  output equals the hand-qualified file). Applied automatically by
  `load_package` and `from_toml`.
- **Packages can declare aspects.** `[[aspects]]` sections in a
  package TOML parse into `UnitPackage.aspects`;
  `ConversionGraph.with_package` merges them into the graph's forest.
  No silent override: a same-named distinct aspect raises
  `AspectError` at composition — under qualification, collisions
  indicate a missing namespace, not a tie to break.
- **Cross-fiber `NameCollision` now diagnoses itself.** (#285) The
  flat kind-name index stays in 2.x — coexistence of same-named kinds
  in different fibers under name-only `Kind.__eq__` would silently
  conflate them in lattice walks, and extending equality is a breaking
  change reserved for a major. When a collision spans fibers, the
  error now names both dimensions and points at `pkg:name`
  qualification as the supported resolution.
- **`[[aspects]]` TOML and serialization round-trip.**
  `parse_aspects_payload` / `load_aspects_file` (via `ucon.parsing`)
  build an `AspectForest` from declarations — order-independent parent
  resolution, typed errors (schema faults raise `ValueError`;
  duplicates, orphan or cyclic parents, and root-only fields on child
  entries raise `AspectError` — never a Kind-named exception).
  `to_toml(..., aspects=...)` emits `[[aspects]]` sections
  (defaults omitted, parents before children) with fallback to the
  graph's loaded forest; `from_toml` restores it. No builtin aspects:
  core ships mechanism, domains ship vocabulary.
- **`Number.aspects`** — additive `frozenset[Aspect]` field, default
  empty; `Number.kind` and every existing idiom untouched. `applies_to`
  is enforced at construction (the one sanctioned kind-read in the
  aspect layer): a restricted family refuses attachment to the wrong
  kind — or to an unkinded Number — at the moment the claim is made;
  wildcard (`"*"`) and unrestricted families attach kind-independently.
  `repr` gains sorted `#aspect` tokens.
- **`AspectForest`** — family-grouped aspect trees, each family running
  on a private, mirrored kind-lattice engine (the engine untouched;
  the vetted isomorphism preserved by construction). Root-as-⊤ turns
  would-be disjoint-subtree crashes into typed `AspectRefused`
  verdicts; the rewrap boundary guarantees no Kind-named exception
  ever surfaces from an aspect declaration.
- **The aspect data model.** `Aspect` — one node type, peer of `Kind`:
  trees whose root *is* the family and its ⊤; `join_policy` defaults to
  refuse; root-only `applies_to` and `multiplication_policy` (`carry`).
  Exception surface mirroring the kind layer: `AspectError`,
  `AspectRefused` (family conflict and partial-under-strict, one type,
  warrant-shaped payload), `AspectNotApplicable`. First public aspect
  exports: `Aspect`, `AspectError`, `AspectRefused`,
  `AspectNotApplicable` via `ucon/__init__.py`. (#296, ADR 008 —
  resolution, `Number.aspects`, and TOML arrive in the same release.)

### Deprecated

- **Pseudo-dimensions.** `Dimension.pseudo(...)` now emits
  `PendingDeprecationWarning` citing the migration path (declare a
  `Kind` over the dimensionless dimension — kinds carry the semantic
  isolation pseudo-dimensions approximate) and the removal version
  (3.0.0, together with the TOML `tag` schema). The builtin four
  (`angle`, `solid_angle`, `ratio`, `count`) stay silent at import
  and retire with the schema.

### Changed

- **Test suite: function-local imports hoisted to module top.** ~1,250
  local import lines across 40 test files move to module scope per the
  no-local-imports rule; `integrations/` keeps its module-level
  try/except optional-dependency guards; two genuinely distinct private
  helpers (`_get_numpy` in `core._types` vs `maps`) hoist under aliases.
  No behavior change (suite results identical before/after).
- **v2.2.0 delivers the aspect stratum; package infrastructure moves
  to v2.3.0.** Release reassignment per
  [decisions/008](docs/internal/decisions/008-aspect-stratum.md) and
  [ROADMAP.md](ROADMAP.md). The never-exported flat `AspectSet` model
  is removed outright with the stratum's arrival in this release (it
  was never
  public: no aspect symbol has ever shipped through
  `ucon/__init__.py`).

### Documentation

- **Internal design records landed in-repo.** ADRs 008 (aspect
  stratum), 009 (Turnstile), 010 (chart nomenclature), and 011
  (currency via kinds and rate contexts) join the
  [`docs/internal/decisions/`](docs/internal/decisions/) series; the operator-flow decision-tables
  design and the Turnstile implementation brief land under
  [`docs/internal/proposals/`](docs/internal/proposals/) with supersession notes. The
  how-ucon-achieves-type-safety explainer is rewritten against v2.1.x
  reality: the kind lattice joins the enforcement-layer story,
  fictional pre-v2 API is corrected to the conversion-graph surface,
  and the not-yet-caught boundary (numeral-scheme safety, scheduled
  per ADR 009) is stated honestly.

## [2.1.7] - 2026-09-09

### Fixed

- **Mechanical CGS units now carry exact SI-factored `base_form`s.**
  (#283) `base_form is None` conflated three unrelated causes: chart
  structure (celsius, dB — no factorization exists), basis scoping
  (dyne — an exact factorization exists but was never recorded), and
  pseudo-dimensions (degree). Eight purely multiplicative CGS-mechanical
  units — dyne, erg, poise, stokes, barye, galileo, kayser, langley —
  are now populated with their exact SI equivalents, so `None` recovers
  meaning: either no factorization exists, or (electromagnetic CGS:
  gauss, maxwell, statvolt, …) the factorization is dimensionally
  ill-typed across bases and conversion routes through `RebasedUnit`
  edges. The `BaseForm` contract docstring now states all of this
  explicitly, including: never infer chart/scale structure from
  `base_form is None`. `enforce_dimensions` cross-basis coercion still
  lands on named SI units (joule, pascal·second) — the graph route is
  preferred and the algebraic decomposition is a fallback — and every
  `base_form` consumer (base-form conversion shortcut, composite-path
  sibling links from #280) now covers these CGS units.

## [2.1.6] - 2026-09-09

### Fixed

- **Re-adding an identical `Kind` object is now an idempotent no-op.**
  (#284) `KindLattice._add` distinguished name collisions from alias
  collisions with a guard that skipped the identical-object case, so the
  same `Kind` appearing twice (e.g. once in a constructor list and once
  via an overlapping collection) fell through to a self-referential
  `AliasCollision` ("Alias 'foo' collides with existing entry 'foo'") —
  no alias involved, and the "collision" was the object with itself.
  Re-registering the identical object now returns quietly; a *distinct*
  object with the same name still raises `NameCollision`, and
  `AliasCollision` is reachable only when an alias is actually involved.
  Relatedly, the kinds parser now rejects duplicate `[[kinds]]` names
  itself (`NameCollision`) — that rejection previously happened only by
  accident, via the self-referential lattice collision this release
  fixes. *(Entry added retroactively with the 2.1.7 re-sectioning.)*

## [2.1.5] - 2026-09-09

### Fixed

- **Disjoint kind roots now raise a typed refusal.** (#281)
  `KindLattice.lca` on kinds from disjoint trees raised a bare
  `ValueError` — the one kind-layer refusal outside the typed
  `KindError` taxonomy, with no payload and indistinguishable from a
  programming error. It now raises `DisjointKinds`, which carries
  `left`/`right` attributes and subclasses **both** `KindError` and
  `ValueError`, so `except KindError` handlers start working while every
  existing `except ValueError` handler keeps working. Exported via
  `ucon.kinds` beside the other kind exceptions.

## [2.1.4] - 2026-09-09

### Fixed

- **Paths through composite edge endpoints now resolve.** (#280) A package
  binding a unit to a composite SI expression (edge `dst = "meter^3"`)
  created a node invisible to unit-level path search: `us_gallon →
  meter^3` converted, `meter^3 → liter` converted, but `us_gallon → liter`
  raised `ConversionNotFound`. Path search now unifies a product node with
  any registered unit sharing its base-form signature (same factors; the
  prefactor ratio becomes the map, e.g. `meter³ ↔ liter` at ×1000), and
  unit-level lookups fall back into product space on failure. Only
  previously-failing lookups change; `__eq__` across the
  `Unit`/`UnitProduct` boundary is deliberately untouched (full identity
  unification is scheduled for the next major).

## [2.1.3] - 2026-09-09

### Fixed

- **Edge factors may now reference declared constants.** (#279)
  `_parse_factor` resolves symbols in factor/offset expressions against the
  package's own `[[constants]]` section (symbols and aliases, including
  NFKC-normalized spellings — Python's tokenizer folds `gₙ` to `gn`), so
  `factor = "gₙ"` and `factor = "1 / gₙ"` evaluate instead of raising
  `PackageLoadError`. This unblocks every constant-bearing package —
  including ucon's own bundled `comprehensive.ucon.toml`, which previously
  failed to `load_package` on its first constant-licensed edge. A symbol
  that is not a valid Python identifier (e.g. `μ₀`) may be used as the
  entire factor string; unresolvable symbols still refuse, now naming the
  available symbols.

## [2.1.2] - 2026-09-09

### Fixed

- **Customary-unit prefactors corrected — conversion results change at the
  ppm level.** (#278) 33 US-customary/imperial catalog values were corrupted
  in families: the entire inch chain (inch, foot, yard, mile, mil, hand,
  fathom, league, point, pica) shared a 3.2e−8 relative error, the pound
  chain (pound, ounce, dram, grain, pennyweight, stone, short_ton, long_ton)
  shared 1.19e−6, the US gallon chain (gallon, quart, pint, cup, gill,
  fluid_ounce, tablespoon, teaspoon, minim, barrel) shared 2.0e−7, and
  slug/poundal/psi/ksi/foot_pound carried truncation errors — the seed
  constants were corrupt, not the individual literals, so every derived
  value inherited the drift. All values are now derived from four exact
  statutory seeds (inch 0.0254 m, pound 0.45359237 kg — the 1959
  international yard-and-pound agreement — US gallon 231 in³, imperial
  gallon 4.54609e−3 m³) composed in `Fraction` and converted to float once.
  Six conversion edges carrying the same corrupted or truncated constants
  (`foot→meter`, `gallon→liter`, `kilogram→pound`, `kilogram→slug`,
  `newton→poundal`, `pascal→psi`, plus `foot_pound→joule` at 1 ULP) were
  corrected identically. **Any downstream result computed through these
  units shifts by up to ~1.8e−6 relative (psi/ksi worst).** A regression
  test (`tests/ucon/test_customary_prefactors.py`) re-derives every
  customary prefactor and seed-derivable edge factor from the exact seeds,
  so future drift fails CI naming the unit.

## [2.1.1] - 2026-06-16

### Fixed

- Permissive-mode warning for kinded/unkinded arithmetic now uses the
  correct verb: "Dividing" for `__truediv__`, "Multiplying" for
  `__mul__`. Previously both paths emitted "Multiplying".

## [2.1.0] - 2026-06-16

### Changed

- **Strict multiplication now guards kinded/unkinded mixing.** Under
  `strict=True`, multiplying or dividing a kinded `Number` by an unkinded
  `Number` raises `KindMismatch`, matching addition/subtraction behavior
  since v2.0.0. Under `strict=False`, a warning is emitted and `kind=None`
  is returned.
- **Strict multiplication now requires formulas for kinded operands.**
  Under `strict=True`, multiplying two kinded `Number`s without a
  matching formula raises `FormulaNotFound`. Under `strict=False`,
  `kind=None` is returned (unchanged).
- Updated README and ROADMAP to reflect v2.0.0 release status.

### Fixed

- `UnitSystem.adopt()` and `Bridge.apply()` now preserve `Number.kind`
  through cross-system value movement.

### Added

- Built-in `radiation_weighting` formula and `radiation_weighting_factor`
  kind (dimensionless) in `comprehensive.ucon.toml`. The default
  `FormulaRegistry` ships pre-populated at boot.
- `KindLattice.kinds_for_dimension(dimension)` reverse-lookup method.
- Formula TOML round-trip in serialization (`to_toml` / `from_toml`).
- Formula support in binary cache codec (`_cache.py`, schema version 2).

## [2.0.1] - 2026-06-15

### Fixed

- Gray, sievert, rad_dose, and rem now carry `specific_energy` dimension
  instead of `energy`. These units are J/kg (m²·s⁻²), not J (kg·m²·s⁻²).
  The prior assignment prevented constructing kinded `Number` values for
  `absorbed_dose` and `dose_equivalent` quantity kinds.

## [2.0.0] - 2026-06-07

### Added

- **`UnitSystem` composition API.** `extend`, `extend_many`, `restrict`,
  `merge`, `with_unit` / `with_conversion` / `with_basis` /
  `with_basis_graph` incremental constructors. `extend_many(*others)`
  merges multiple systems in a single graph copy.
- **`UnitSystem` relation methods.** `subsystem_of`, `compatible_with`,
  `diff`, `shared_units`, `shared_dimensions`.
- **`ConflictPolicy`** enum (`RAISE`, `PREFER_SELF`, `PREFER_OTHER`)
  and `ExtendConflict` exception for controlling merge behavior.
- **Cross-system value movement.** `UnitSystem.adopt(n)` for rebinding
  and `Bridge` dataclass with `apply`, `inverse`, `__matmul__` for
  explicit cross-system transfers with optional renames and basis
  transforms.
- **`ActiveContext`** — frozen dataclass bundling the active `UnitSystem`
  with `FormulaRegistry`, `KindLattice`, and `strict` flag. Typed
  accessors: `active_system`, `active_formulas`, `active_kinds`,
  `active_strict`.
- **`Number.kind` field** — optional `Kind` slot validated against the
  unit's dimension at construction. Preserved through all `.to()`
  conversion paths. Does not participate in `__eq__`.
- **Kind-of-Quantity exceptions.** `KindDimensionMismatch` (kind/unit
  dimension conflict), `KindMismatch` (kinded ± unkinded under strict
  mode), `UnitDefinitionMismatch` (unit not in graph by identity).
- **`KindConstraint`** — annotation marker enabling `Number[kind]` and
  `Number[Dimension.X, kind]` subscript syntax.
- **Named dimensions** `MOLAR_ENERGY`, `MOLAR_ENTROPY`,
  `SPECIFIC_ENERGY` for KOQ degeneracy clusters.
- **Built-in `KindLattice` (25 kinds, 8 clusters)** loaded from
  `comprehensive.ucon.toml`. Covers energy/torque, frequency/activity,
  absorbed dose/dose equivalent, voltage/EMF, molar thermodynamic
  potentials, power variants, and pressure/stress.
- **`[[kinds]]` in TOML.** `load_package()` / `with_package()` parse
  and merge `[[kinds]]` sections. `to_toml()` emits them.
- **`KindLattice.copy()`** — independent copy with shared frozen `Kind`
  objects.
- **Marshal-based graph cache (`ucon._cache`).** ~15-25x import speedup.
  Invalidation via mtime + header checks; silent TOML fallback. Disable
  with `UCON_NO_CACHE=1`. New `make cache` / `make cache-check` targets.
- `ConversionGraph.contains_unit_by_identity(unit)` for strict
  source-unit resolution.

### Fixed

- **`Graph.copy()` no longer shares `_kind_lattice` by reference.**
  Mutations via `define_quantity_kind` in one session no longer
  propagate to other sessions sharing the parent graph.
- **`UnitSystem.extend` with `PREFER_OTHER` now correctly installs the
  RHS conversion edge.** `Graph.add_edge` accepts `overwrite=True` to
  clear prior edges before insertion.
- **`Graph.with_package()` resolves constant `kind=` references against
  the package's merged lattice**, not just the ambient context.
- **Strict-mode conversion overhead reduced.** `contains_unit_by_identity`
  scoped to the relevant dimension rather than scanning all edges.
- **`Dimension.__eq__` performance regression addressed.** Identity
  short-circuit and `__hash__` fast-path restore algebra throughput.

### Changed

- **BREAKING: `active()` returns `ActiveContext`** instead of
  `UnitSystem`. Migration: use `active_system()` or `active().system`.
- **BREAKING: `Number.to` enforces identity-based source-unit resolution
  under `strict=True` (the default).** Units not in the active graph by
  identity raise `UnitDefinitionMismatch`. Remediation: `system.adopt(n)`
  or `Bridge`. Opt-out: `use(system, strict=False)`.
- **`use()` expanded.** Accepts `formulas`, `kinds`, `strict` overrides
  with enclosing-context inheritance. Sets both `_parsing_graph` and
  `_graph_context`, providing full name resolution and conversion
  context without additional context managers.
- **`UnitProduct.canonical_scale`** (renamed from
  `_residual_scale_factor`). Now a public contract-bearing field.
  Constructor absorbs dimensionless-factor scales and accepts an
  optional `canonical_scale` positional argument for idempotent
  reconstruction.
- **Kind-aware arithmetic dispatch.** `__mul__`/`__truediv__` consult
  `FormulaRegistry`; `__add__`/`__sub__` consult `KindLattice` (LCA
  join or `JoinRefused`). Scalar ops preserve kind; same-kind division
  yields `kind=None`. Strict mode refuses kinded ± unkinded.
- **`@enforce_dimensions` extended with kind validation.** `Number[kind]`
  and `Number[Dimension.X, kind]` annotations checked via lattice
  descendancy.
- **Pydantic adapter supports `Kind` constraints.** Kind survives JSON
  round-trip; schema generation includes kind metadata.
- **`Constant` gains optional `kind` field.** Serialized to/from TOML;
  `as_number()` passes kind through.
- **TOML authoritative for Dimensions.** Definitions loaded from
  `comprehensive.ucon.toml`; `dimension.pyi` generated from TOML.
- **All resolution centralized on `ActiveContext`.** `get_default_graph()`,
  `get_basis_graph()`, and all conversion paths delegate to the active
  `UnitSystem`. Module-level mutable state eliminated.
- **Cache-first graph loading.** `ucon.units` loads from `.ucon.cache`
  when fresh, falling back to TOML transparently.
- **Lazy numpy import.** Deferred to first use in `core._types` and
  `maps`, eliminating numpy from the cold-start path.
- **`Number.__repr__` shows kind.** `<500 J [kinetic_energy]>`.
- **Test suite restructured to mirror source package layout.**
  `tests/ucon/basis/`, `conversion/`, `parsing/`, `integrations/`.
- **`use()` now sets `_graph_context`** — in addition to `_parsing_graph`,
  `use(system)` explicitly sets the `_graph_context` ContextVar so that
  `get_default_graph()` resolves on the first check rather than falling
  through to `_active.system.conversion_graph`.

### Removed

- **`_none` sentinel.** Use `UnitProduct({})` instead.
- **All v1.x deprecated symbols:**
  - `get_unit_by_name()` → `parse_unit()`
  - `using_graph()` → `using_conversion_graph()`
  - `set_default_graph()` / `reset_default_graph()` → `use(system)`
  - `set_default_basis_graph()` / `reset_default_basis_graph()` → `use(system)`
  - `UnitSystem.conversions` → `conversion_graph`
  - `UnitSystem(conversions=...)` → `conversion_graph=`
  - `UnitSystem.from_globals()` → `active_system()`
  - `units.have(name)` → `parse_unit(name)` with try/except
  - `_DIM_MUL_CACHE` / `_DIM_DIV_CACHE` / `_DIM_POW_CACHE` PEP-562 shims
  - Module-level `_default_graph` / `_default_basis_graph` globals
  - `get_default_basis()` / `get_basis_graph()` / `using_basis()` /
    `using_basis_graph()`

## [1.12.0] - 2026-05-23

Finishes the cycle-break work begun on the
`refactor-avoiding-most-cycles` branch **structurally** rather than at
runtime. The transitional `_resolve_unit_impl` module-level
dependency-injection scaffold and the `constants._constants_cache`
cross-module attribute assignment are both retired. A static AST audit
guards against future regressions.

No public API is added, removed, renamed, or repositioned. No
deprecated APIs are removed (those land in v2.0 per
[`docs/internal/ucon-roadmap-after-v04x.md`]).

### Changed

- **`_active` ContextVar relocated to `ucon._active`** — the canonical
  location of the active-system ContextVar moves from
  `ucon.system._active` to the package root `ucon._active`. This is a
  true Layer-0 leaf with zero intra-ucon imports, allowing
  `ucon.core._types` to consult the active system without forcing
  `ucon.system/__init__.py` to execute mid-init of `ucon.core`. The
  earlier shim at `ucon.system._active` was deleted (it had no
  out-of-tree callers).

- **`UnitSystem.resolve_unit()` restored as an orthodox method** —
  previously implemented via a module-level `_resolve_unit_impl = None`
  sentinel that `ucon/__init__.py` populated by attribute assignment
  after all modules loaded. With the `_active` relocation removing the
  underlying cycle, `ucon.system/__init__.py` now imports
  `parse_unit` at the top of the file and the method body calls it
  directly. The sentinel, its `RuntimeError` guard, and the injection
  block in `ucon/__init__.py` are all deleted.

- **`AlgebraCache` relocated to `ucon._algebra_cache`** — for the same
  parent-package-init reason as `_active`. Public access via
  `from ucon.system import AlgebraCache` is unchanged; the
  `ucon.system` re-export is preserved.

- **`constants` cache population is now orthodox** — the previous
  `ucon/__init__.py` block that did
  `constants._constants_cache = _descriptive_constants` (cross-module
  attribute assignment) is replaced by two helpers exposed by
  `ucon.constants`: `_build_symbol_lookup(package_constants)` produces
  the dict consumed by `UnitSystem(constants=...)`, and
  `_populate_cache(package_constants)` populates the module-internal
  cache used by `ucon.constants` PEP-562 attribute access.
  `ucon/__init__.py` now calls those helpers and never reaches into a
  sibling module's namespace.

### Added

- **`tests/ucon/test_no_cross_module_injection.py`** — static AST audit
  that scans every file under `ucon/` and fails if any top-level
  attribute assignment targets a `ucon.*` module imported by the
  current file. Complements the existing
  `tests/ucon/test_import_dag.py` deferred-import audit by closing the
  loophole where a cycle break manifests as cross-module mutation
  rather than as a function-body deferred import.

- **`KNOWN_DEFERRED` annotations** — each of the three remaining
  deferred imports (`from_toml`, `to_toml`, `with_package` in
  `ucon.conversion`) now carries an inline comment confirming "v2.0
  removal — deprecated method". The audit count stays at 3.

### Notes for downstream integrators

v1.12.0 makes no change to the public API surface, but the cumulative
internals churn since v1.10.x retires several private symbols that
some downstream packages (notably `ucon-tools`) had reached into. If
you import from a module path beginning with an underscore, expect to
migrate. Known impacts:

- **`ucon._loader` is gone** (removed during the TOML-takeover work
  that landed in earlier 1.x releases; surfaced now as ucon-tools'
  test suite goes red against v1.12.0). The previous
  `from ucon._loader import get_units, get_constants` entry points
  no longer exist.

  Recommended replacements use the active :class:`UnitSystem`:

  ```python
  from ucon import active
  sys = active()
  units = sys.units            # Mapping[str, Unit]
  constants = sys.constants    # Mapping[str, Constant]
  ```

  Or, for the raw module-level dicts (private, but stable through
  v1.x): ``ucon.units._units`` and ``ucon.constants.all_constants()``.

- **`ucon.system._active` is gone** — the active-system ContextVar
  moved to the package root at `ucon._active`. Direct importers of
  the old path must update to `from ucon._active import _active`, or
  preferably use the public `ucon.system.active()` / `ucon.use()`.

- **`UnitSystem._resolve_unit_impl` is gone** — the v1.10/1.11
  module-level injection sentinel is deleted. Callers should use
  `UnitSystem.resolve_unit()` directly; the underscore-prefixed
  sentinel was never public.

A `v1.12.0a1` alpha is published ahead of the final tag so downstream
packages can land their patches against a real artifact before
`v1.12.0` is promoted.

[`docs/internal/ucon-roadmap-after-v04x.md`]: docs/internal/ucon-roadmap-after-v04x.md

## [1.11.0] - 2026-05-23

Eagerly initializes the active [`UnitSystem`] at import time, completing
the globals-retirement effort begun in v1.10.0. The module-level
`_default_graph` singleton is now dead code — all graph resolution flows
through the active system. [`set_default_graph()`],
[`reset_default_graph()`], and [`UnitSystem.from_globals()`] are
deprecated.

### Added

- **Eager system initialization** — `ucon.__init__` now calls
  `_active.set(UnitSystem.from_globals())` at import time, ensuring the
  active-system tier in [`get_default_graph()`] is always hit. Code that
  relied on the lazy module-level `_default_graph` singleton continues to
  work; the active system's `conversion_graph` is functionally identical.

- **Deprecation tests for [`set_default_graph()`] / [`reset_default_graph()`]**
  — added `TestConversionGraphGlobalsDeprecated` to
  `tests/ucon/test_deprecation.py`.

### Changed

- **[`Number.to()`] uses [`get_default_graph()`] for graph resolution** —
  when no explicit `graph=` is provided, `Number.to()` now calls
  `get_default_graph()` (which respects the 3-tier priority:
  context-local → active system → module default) instead of reading
  `system.conversion_graph` directly. This ensures [`using_context()`]
  and [`using_conversion_graph()`] overrides remain effective under eager
  initialization.

- **[`set_default_graph()`] emits `DeprecationWarning`** — the
  module-level default graph is masked by the active system; mutations
  via this function are invisible to [`get_default_graph()`]. Use
  [`using_conversion_graph()`] for scoped overrides or [`use()`] to
  switch the active system. Scheduled for removal in v2.0.

- **[`reset_default_graph()`] emits `DeprecationWarning`** — same
  rationale as `set_default_graph()`. Leave the `use(system)` block
  instead of resetting a global. Scheduled for removal in v2.0.

- **[`UnitSystem.from_globals()`] emits `DeprecationWarning`** — with
  eager initialization, the active system is always available via
  [`active()`]. Call `active()` instead of snapshotting module-level
  registries. Scheduled for removal in v2.0.

- **Test suite modernized** — removed 11 `reset_default_graph()` setUp
  calls from `test_default_graph_conversions.py`; rewrote
  `TestDefaultGraphManagement` in `conversion/test_graph.py` to verify
  active-system-takes-precedence behavior; updated dimension cache
  routing tests to use `active()._algebra_cache` instead of
  `_DEFAULT_ALGEBRA_CACHE`; suppressed deprecation warnings in remaining
  call sites.

[`Number.to()`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/core.py
[`UnitSystem`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/system/__init__.py
[`get_default_graph()`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/graph.py
[`set_default_graph()`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/graph.py
[`reset_default_graph()`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/graph.py
[`using_context()`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/contexts.py
[`using_conversion_graph()`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/graph.py
[`UnitSystem.from_globals()`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/system/__init__.py
[`active()`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/system/__init__.py
[`use()`]: https://github.com/withtwoemms/ucon/blob/1.11.0/ucon/system/__init__.py

## [1.10.0] - 2026-05-22

Routes [`Number.to()`] through the active [`UnitSystem`], establishing
`UnitSystem` as the authority for unit resolution and graph lookup. This
is the first step toward retiring module-level global state; all existing
call sites continue to work without changes.

### Added

- **[`UnitSystem.resolve_unit(name)`]** — resolves a unit name, alias,
  scale-prefixed name, or composite expression string to a `Unit` or
  `UnitProduct`, drawing from the system's unit registry. Delegates to
  [`parse_unit()`] with `system=self`.

- **Top-level exports: [`active()`], [`use()`]** — the active-system
  accessor and context-manager scoping function are now importable
  directly from `ucon`. `active()` returns the currently active
  `UnitSystem`, falling back to `UnitSystem.from_globals()` when none
  has been set.

- **[`get_default_graph()`] checks active system** — resolution priority
  is now: context-local graph (from `using_conversion_graph`) →
  active `UnitSystem`'s `conversion_graph` → module-level default
  (legacy fallback).

- **`tests/ucon/test_deprecation.py`** — parametrized test coverage for
  all deprecated symbols emitting `DeprecationWarning`.

### Changed

- **[`Number.to()`] routes through `active()`** — when neither `system=`
  nor `graph=` is provided, `Number.to()` obtains both the conversion
  graph and unit resolver from the active `UnitSystem` instead of
  importing `get_default_graph` and `parse_unit` directly. Callers see
  no behavioral change; the method signature is unchanged.

- **Deprecation warnings upgraded to `DeprecationWarning`** — the
  following symbols previously emitted `PendingDeprecationWarning`
  (introduced in v1.8) and now emit `DeprecationWarning`, the standard
  signal that removal is forthcoming in v2.0:
  - [`UnitSystem.conversions`] property (use `conversion_graph`)
  - `UnitSystem(conversions=...)` constructor kwarg (use `conversion_graph=`)
  - [`using_graph()`] (use [`using_conversion_graph()`])
  - [`set_default_basis_graph()`] (use `with use(system): ...`)
  - [`reset_default_basis_graph()`] (use `with use(system): ...`)

### Notes

- **`UnitSystem` is not yet exported as the real class from `ucon`.** The
  PEP-562 alias `ucon.UnitSystem → BaseUnits` remains active with a
  `DeprecationWarning`. The alias will be retired and `UnitSystem`
  exported directly in v2.0.

- **Module-level globals are still functional.** This release wires
  `UnitSystem` as the routing authority but does not deprecate
  `set_default_graph()`, `reset_default_graph()`, or `from_globals()`.
  Those deprecations land in a subsequent v1.x release once test
  infrastructure has migrated to `use()` scoping.

[`UnitSystem.resolve_unit(name)`]: https://github.com/withtwoemms/ucon/blob/1.10.0/ucon/system/__init__.py
[`UnitSystem.conversions`]: https://github.com/withtwoemms/ucon/blob/1.10.0/ucon/system/__init__.py
[`parse_unit()`]: https://github.com/withtwoemms/ucon/blob/1.10.0/ucon/resolver.py
[`active()`]: https://github.com/withtwoemms/ucon/blob/1.10.0/ucon/system/__init__.py
[`using_graph()`]: https://github.com/withtwoemms/ucon/blob/1.10.0/ucon/graph.py
[`set_default_basis_graph()`]: https://github.com/withtwoemms/ucon/blob/1.10.0/ucon/basis/graph.py
[`reset_default_basis_graph()`]: https://github.com/withtwoemms/ucon/blob/1.10.0/ucon/basis/graph.py

## [1.9.2] - 2026-05-22

Lookup completeness for `FormulaRegistry`. The `resolve()` method
implements tiered formula resolution — commutative matching at any arity,
ancestor-walk generalization via the kind lattice, and opt-in
dimension-only fallback — completing the lookup surface deferred from
v1.9.0.

### Added

- **`FormulaRegistry.resolve(*kinds, lattice=, dimension_fallback=)`** —
  tiered formula resolution returning `LookupResult` with `MatchKind`
  discriminator. Tiers checked in priority order:
  1. **EXACT** — exact input-kind tuple match.
  2. **COMMUTATIVE** — canonical sorted-key match for any arity
     (replaces the arity-2 special case).
  3. **GENERALIZED** — ancestor-walk via `KindLattice` at increasing L1
     distance; requires `lattice=` and `generalizes=True` on the formula.
  4. **DIMENSIONAL** — dimension-tuple match ignoring kind identity;
     requires `dimension_fallback=True`.

- **`MatchKind`** enum (`EXACT`, `COMMUTATIVE`, `GENERALIZED`,
  `DIMENSIONAL`) — discriminator indicating which resolution tier matched.

- **`LookupResult`** frozen dataclass — wraps the matched `KindFormula`,
  the `MatchKind` tier, and the L1 `distance` (meaningful only for
  `GENERALIZED`).

- **`AmbiguousFormula`** exception — raised when two or more formulas
  match at the same L1 distance during ancestor-walk. Carries
  `candidates` and `distance`.

### Changed

- **`FormulaRegistry.apply()`** — now accepts keyword arguments
  `lattice: KindLattice | None = None` and
  `dimension_fallback: bool = False`, and returns a 4-tuple
  `(formula, output_kind, output_aspects, match_kind)`. The fourth
  element is the `MatchKind` tier that resolved the formula. Callers
  destructuring three values will get a clear unpacking error.

## [1.9.1] - 2026-05-22

Activates the `aspect_rules` field on `KindFormula` that shipped as opaque
data in v1.9.0. Aspects are covariant tags (strings) that travel with
quantities through formula application and lattice join, describing
provenance or processing state rather than physical identity. The new
machinery is still preview surface — not wired to `Number`; callers
interact with aspects through `FormulaRegistry.apply` and `join_aspects`.

### Added

- **`ucon.aspects` subpackage** — new sibling to `ucon.kinds` and
  `ucon.formulas`, housing aspect data types and the pure join operation.

  - **`AspectSet`** — `frozenset` subclass with a variadic constructor
    (`AspectSet("calibrated", "ICRP103")`). Fully interchangeable with
    plain `frozenset[str]` at every internal surface. Single string
    arguments are treated as one aspect (not iterated as characters).

  - **`AspectJoinPolicy`** enum (`INTERSECT`, `UNION`) — controls how
    aspect sets combine when kinds join at the lattice. `INTERSECT`
    (the default) keeps only aspects present on both sides; `UNION`
    keeps every aspect from either side.

  - **`join_aspects(a, b, policy=INTERSECT)`** — pure function combining
    two aspect sets under the given policy. Does not consult a lattice;
    callers compose with `KindLattice.join` explicitly.

- **`KindFormula.project_aspects(inputs)`** — pure method projecting
  input aspect sets through the formula's `aspect_rules`. For each
  binding: `CARRY` (or absent — the default) unions the binding's
  aspects into the output; `CONSUME` drops them.

- **`FormulaRegistry.apply(inputs)`** — single entry point that resolves
  a formula by input kinds *and* projects aspects through it. Returns
  `(formula, output_kind, output_aspects)`. Raises `FormulaNotFound` if
  no formula matches.

### Changed

- **`AspectRule` canonical location.** `AspectRule` now lives in
  `ucon.aspects.types`; the canonical import is
  `from ucon.aspects import AspectRule`. The v1.9.0 import path
  (`from ucon.formulas import AspectRule`) continues to work via
  re-export and is not deprecated.

### Notes

- **`aspect_rules` keys are binding names.** Keys in `aspect_rules` are
  operand binding names drawn from `[formulas.inputs]`, not aspect
  strings. A `CONSUME` rule drops every aspect on its binding's
  operand; a `CARRY` rule unions them into the output. Bindings
  omitted from `aspect_rules` default to `CARRY`. Per-facet rule
  semantics (selective propagation by aspect string) are a v2.0
  question; the schema may be extended at that time to accept a richer
  entry shape. v1.9.1 binding-keyed rules will continue to be honored
  as a syntactic subset of any future schema.

## [1.9.0] - 2026-05-20

Introduces *kinds* as a first-class concept: dimensional refinements that
let callers distinguish kinetic energy from potential energy, active power
from reactive power, or apples from tablets, even though each pair shares
a dimension. v1.9.0 lands the storage and structural-reasoning surface —
the `Kind` dataclass, `KindLattice` with lowest-common-ancestor (LCA)
computation, the `KindFormula` dataclass, the `FormulaRegistry`, and the
TOML loaders that build both from declarative files. None of it is wired
to `Number` yet; the lattice is opt-in, queried explicitly, and lives
alongside the existing arithmetic without changing its semantics.

Until now, two quantities with the same dimension were interchangeable
under arithmetic, full stop. That is correct for raw dimensional algebra
but wrong for physics: `5 J` of kinetic energy plus `5 J` of potential
energy yields `10 J` of *mechanical energy* — a different sortal — and
`5 m` of "elastic deformation" plus `5 m` of "wavelength" yields
nonsense. v1.9.0 publishes the vocabulary for that distinction (`Kind`,
parent edges, `join_policy`) and the lookup machinery (`KindLattice.lca`,
`KindLattice.join`) without yet enforcing it on `Number`. Users can build
lattices, query them, validate them at load time, and prepare formula
declarations against them in isolation.

The roadmap from there forward: v1.9.1 wires aspect machinery (the
opaque `aspect_rules` field gains semantics); v1.9.2 wires
formula-lookup generalization (`generalizes` and `commutative` become
load-bearing); v2.0.0 folds the lattice and registry into `UnitSystem`
and wires them into `Number`.

### Added

- **`ucon.kinds` subpackage** — new public surface for the sortal lattice.

  - **`Kind(name, dimension, parent=None, join_policy=JoinPolicy.LCA,
    aliases=())`** — frozen dataclass representing a kind node. A kind
    refines a `Dimension`: every kind in a lattice partition has the same
    dimension as its parent, and parent edges form rooted trees within
    each dimension. Equality and hashing key off `name` only, so two
    references to the same name compare equal even when one is a
    placeholder constructed during parsing.

  - **`JoinPolicy`** enum (`LCA`, `REFUSE`) — declared per kind, consulted
    at the lowest common ancestor. `LCA` lifts the result to the ancestor
    (the default); `REFUSE` raises `JoinRefused`, signalling that the two
    kinds must be combined via a named formula rather than via addition.

  - **`KindLattice([kinds...])`** — owns the canonical `Kind` instances,
    indexes them by name and alias, and runs load-time validation in a
    fixed order: name/alias collisions, then orphan parents, then
    cross-dimension parent edges, then cycles. The public surface:
    `get(name_or_alias)`, `names()`, `ancestors(kind)`,
    `is_descendant(child, ancestor)`, `lca(a, b)`, `join(a, b)`,
    `register(kind)` for additive extension, `__contains__`, `__len__`,
    `__iter__`.

  - **`lca(a, b, *, lattice)`** — module-level convenience that
    delegates to `KindLattice.lca`. There is no implicit global; the
    lattice is always explicit in v1.9.x. (v2.0.0 will host it on
    `UnitSystem`.)

  - Exception family: **`KindError`** (base), **`KindCycle`**,
    **`OrphanParent`**, **`CrossDimensionParent`**, **`NameCollision`**,
    **`AliasCollision`**, **`KindNotFound`**, **`JoinRefused`**. Each
    carries diagnostic attributes (`OrphanParent.missing_parent`,
    `JoinRefused.left/right/parent`, etc.) so callers can format
    error messages without re-parsing the message text.

  Minimal usage:
  ```python
  from ucon.dimension import LENGTH, MASS, TIME
  from ucon.kinds import Kind, KindLattice

  ENERGY = (LENGTH ** 2) * MASS / (TIME ** 2)
  energy = Kind("energy", dimension=ENERGY)
  ke = Kind("kinetic_energy", dimension=ENERGY, parent=energy)
  pe = Kind("potential_energy", dimension=ENERGY, parent=energy)
  lat = KindLattice([energy, ke, pe])

  ancestor, policy = lat.lca(ke, pe)  # (energy, JoinPolicy.LCA)
  ```

- **`ucon.formulas` subpackage** — new public surface for the formula
  registry.

  - **`KindFormula(name, expression, input_kinds, output_kind,
    aspect_rules={}, generalizes=False, commutative=True, notes="")`** —
    frozen dataclass declaring a relationship between kinds. Formulas
    serve three purposes: documentation of the physical relationship,
    kind assignment for multiplication/division (the lattice handles
    addition), and a named computation surface. Equality and hashing key
    off `name` only, matching `Kind`.

  - **`AspectRule`** enum (`CONSUME`, `CARRY`) — declared per facet in
    `KindFormula.aspect_rules`. The field is opaque in v1.9.0; semantics
    activate in v1.9.1 alongside the `Aspect` type.

  - **`FormulaRegistry([formulas...])`** — indexes formulas by name and
    by input-kind tuple. `register(formula)` refuses duplicate names
    (`DuplicateFormula`); `get(name)` and `lookup(*input_kinds)` resolve
    by name and by exact input-kind tuple respectively
    (`FormulaNotFound` on miss). When a formula declares `commutative=True`
    and has exactly two inputs, the registry also indexes the reversed
    ordering, so `voltage × current` and `current × voltage` both
    resolve to the same formula. Higher-arity permutations and subkind
    climbing (`generalizes`) land with v1.9.2's lookup work.

  - Exception family: **`FormulaError`** (base), **`FormulaNotFound`**,
    **`DuplicateFormula`**.

- **TOML loaders in `ucon.parsing`.**

  - **`parse_kinds_payload(payload)`** and **`load_kinds_file(path)`**
    build a `KindLattice` from a TOML payload. Schema:
    ```toml
    [[kinds]]
    name = "kinetic_energy"
    dimension = "L^2·M/T^2"
    parent = "energy"           # optional
    join_policy = "lca"         # optional, default "lca"
    aliases = ["KE"]            # optional
    ```
    The `dimension` field is parsed via the existing
    `ucon.parsing.parse_dimension`. Parent references are resolved in a
    second pass, so out-of-order and forward-reference declarations are
    supported. Load-time validation surfaces as the corresponding
    `KindError` subclass.

  - **`parse_formulas_payload(payload, *, lattice)`** and
    **`load_formulas_file(path, *, lattice)`** build a `FormulaRegistry`
    against a supplied lattice. Schema:
    ```toml
    [[formulas]]
    name = "radiation_weighting"
    expression = "D * w_R"
    output_kind = "equivalent_dose"
    notes = "w_R per ICRP 103; caller selects."
    commutative = true              # optional, default true
    generalizes = false             # optional, default false
      [formulas.inputs]
      D   = { kind = "absorbed_dose" }
      w_R = { kind = "radiation_weighting_factor" }
      [formulas.aspect_rules]       # optional; keys are binding names
      w_R = "consume"
    ```
    Kind references resolve through `lattice.get`, so unknown names
    surface as `KindNotFound`. Both loaders are exported lazily from
    `ucon.parsing` via the same PEP 562 mechanism as `parse_dimension`.

### Notes

- **Not wired to `Number`.** v1.9.0 does not change arithmetic on
  `Number`. Two numbers with the same dimension still combine without
  consulting any lattice; the kind machinery is queried explicitly by
  callers who opt in. Wiring lands at v2.0.0, when `UnitSystem` becomes
  the home for the active lattice and formula registry.

- **No module-level default lattice or registry.** Every API that needs
  one takes it as an explicit argument (`lattice=...`). There is no
  hidden global state in v1.9.x; users compose their own lattice and
  pass it where it is needed. This mirrors the shape `UnitSystem` will
  take in v2.0.0, so v1.9.x code carries forward without an
  import-site rewrite.

- **No top-level re-export.** `Kind`, `KindLattice`, `KindFormula`, and
  the parsers are not exposed on `ucon` directly. Callers opt in via
  `from ucon.kinds import ...` and `from ucon.formulas import ...`.
  This signals that the surface is preview-ish and discourages
  inadvertent dependency before v2.0.0 settles the wiring.

- **`aspect_rules`, `generalizes`, and `commutative` are stored but
  partially inert.** The fields exist on `KindFormula` so v1.9.0 TOML
  files do not need to be rewritten when v1.9.1 and v1.9.2 land. Only
  the two-input commutative case is honored by `FormulaRegistry.lookup`
  in v1.9.0; everything else is data carried through the registry for
  future passes to consult.

- **Parser diagnostic quirk.** `[[kinds]]` with two entries sharing the
  same `name` surfaces as `AliasCollision` rather than `NameCollision`
  because the parser's second pass deduplicates by name before handing
  the lattice a `Kind` instance. The lattice's direct-construction path
  raises the canonical `NameCollision` (covered in
  `tests/ucon/kinds/test_validation.py`); the parser-level diagnostic
  is a minor message-quality issue tracked for v1.9.0.1.

## [1.8.3] - 2026-05-15

Lifts unit prefix-scalability from consumer-side policy into a first-class
`Unit` property, with resolver enforcement, TOML round-trip, a dedicated
`NonScalableError` diagnostic, and a computing-event vocabulary in the
catalog.

Prior to this release, every consumer that wanted to reject nonsensical
prefix decompositions (e.g. `meach` for "milli-each", `kdB` for "kilo-decibel")
had to maintain its own allowlist of scalable units. The ucon-tools MCP
server in particular hardcoded `SCALABLE_UNITS = {"meter", "gram", ...}`
and tagged every other unit as non-scalable by fiat, which both duplicated
catalog knowledge and made it impossible for callers to define new
scalable units via `define_unit`. With `Unit.scalable` as a first-class
field on the catalog entry, the policy lives where the data lives.

### Added

- **`Unit.scalable: bool = True`** — new field on the `Unit` frozen
  dataclass that marks whether the unit accepts SI/binary prefix
  decomposition. The field defaults to `True` so existing catalog entries
  and user-defined units continue to work unchanged. It is declared with
  `compare=False, hash=False` so it does not participate in unit
  identity: two `Unit` instances with the same `name`, `dimension`,
  `aliases`, and `base_form` remain equal regardless of the scalability
  flag. This preserves the established invariant that two catalogs with
  the same vocabulary describe the same algebra.

  Example:
  ```python
  from ucon import Unit, Dimension

  each = Unit("each", Dimension.none, scalable=False)
  meter = Unit("meter", Dimension.length)  # scalable=True by default
  ```

- **`NonScalableError`** — new exception (subclass of `UnknownUnitError`)
  raised by the prefix-decomposition resolver when a prefix is applied
  to a base unit that has opted out of scalability. The exception carries
  `.attempted` (the failing token, e.g. `"meach"`), `.base` (the
  resolved base `Unit`, e.g. `each`), and `.prefix` (the parsed prefix
  descriptor) so callers can format domain-specific diagnostics instead
  of the generic "unknown unit" message.

  Because `NonScalableError` is a subclass of `UnknownUnitError`,
  existing `except UnknownUnitError:` handlers continue to catch the
  new exception — code that does not care about the distinction is
  unaffected.

- **TOML round-trip for `scalable`.** `_serialize_unit()` emits
  `scalable = false` only when the field diverges from its default
  (`True`), keeping catalog TOML compact and preserving backward
  compatibility with packages produced before the field existed.
  `from_toml` reads `scalable = bool(unit_spec.get("scalable", True))`
  so packages serialized by earlier ucon versions load cleanly. The
  field is also plumbed through `UnitDef.scalable` and `materialize()`
  for the package layer.

- **Computing-event family in `comprehensive.ucon.toml`** — six new
  units under the `count` dimension: `flop`, `op`, `instruction`,
  `cycle`, `request`, `event`. All are scalable by default, so common
  HPC and observability vocabulary (`Gflop`, `Mop`, `kreq`, `Mevent`)
  parses out of the box. Future sortal-lattice support on `Number`
  will be the venue for distinguishing these kinds; for now they live
  alongside `each` under `count` and are dimensionally
  interchangeable.

### Changed

- **Prefix-decomposition resolver guards on `Unit.scalable`.** When the
  resolver finds a candidate base for an unknown token via prefix
  decomposition, it now checks `base.scalable` before accepting the
  match. If the base is non-scalable, the resolver raises
  `NonScalableError` instead of returning a `(prefix, base)` pair.
  Shorter-prefix scalable bases continue to win over longer-prefix
  non-scalable bases on the same token, so disambiguation is
  deterministic.

- **Catalog opt-outs in `comprehensive.ucon.toml`.** The following units
  are marked `scalable = false`, since prefix decomposition of them
  produces nonsensical reads:

  - `each` — a counting marker, not a prefixable quantity.
  - `decibel`, `decibel_spl`, `decibel_volt` — logarithmic units whose
    SI prefix on the *outer* symbol would mean "prefix of the logarithm"
    rather than "prefix of the underlying ratio".

  This is a behaviour change for any caller that was relying on
  `meach`, `kdB`, etc. parsing successfully; such tokens now raise
  `NonScalableError`. The failure mode is intentional — the previous
  parse was almost certainly a typo or a model hallucination.

## [1.8.2] - 2026-05-14

Adds a thin convenience for constructing the canonical "append-only" basis
embedding so callers that extend a parent basis with additional components
(e.g. `SI` extended with a `currency` slot) can register the lift in the
active `BasisGraph` and have `unify` succeed across the two bases.

### Added

- **`BasisTransform.append_components_embedding(parent, extended)`** —
  classmethod that returns the zero-pad embedding `parent -> extended`.
  Each parent component is routed by name to the same-named slot in
  `extended`; components present only in `extended` receive a zero
  column. The reverse projection is available via the resulting
  transform's `.embedding()` and raises `LossyProjection` if a non-zero
  added component is asked to drop — the correct behavior for
  unification.

  This is the canonical primitive for an append-only basis extension:
  with the forward transform registered in the active
  `BasisGraph`, `ucon.basis.ops.unify` (and therefore the algebraic
  path through `multiply_via` / `divide_via`) lifts parent-basis
  vectors into the extended basis when composing with extended units.

  Example:
  ```python
  from ucon.basis import Basis, BasisComponent, BasisTransform
  from ucon.basis.builtin import SI
  from ucon.basis.graph import get_basis_graph

  fin = Basis("fin", list(SI) + [BasisComponent("currency", "C")])
  forward = BasisTransform.append_components_embedding(SI, fin)

  graph = get_basis_graph()
  graph.add_transform(forward)
  graph.add_transform(forward.embedding())  # reverse projection
  ```

### Fixed

- **#247 — cross-basis arithmetic with append-extended bases.** Provides
  the missing primitive so downstream callers (notably the ucon-tools
  MCP `extend_basis` tool) can register a parent ↔ extended transform
  pair at basis-creation time. Without an edge in the basis graph,
  `unify` raises `BasisMismatch` when composing a parent-basis vector
  (e.g. `s` on SI) with an extended-basis vector (e.g. `USD` on a
  financial basis); ucon's algebraic surface had no built-in helper for
  the trivial zero-pad case, forcing callers to hand-roll the matrix.
  Registration remains the caller's responsibility — `Basis` and
  `BasisTransform` continue to be value types — but the matrix
  construction is now a one-liner.

## [1.8.1] - 2026-05-12

API correction on the freshly-introduced `UnitSystem` value type.

### Changed

- **`UnitSystem.conversion_graph`** — the `conversions` field on the v1.8.0
  `UnitSystem` value type is renamed to `conversion_graph` for symmetry
  with the sibling `basis_graph` field. The old name remains accepted in
  both directions during the v1.8.x window:

  - `UnitSystem(conversions=...)` constructor kwarg continues to work and
    emits `PendingDeprecationWarning`.
  - `system.conversions` attribute access continues to return
    `system.conversion_graph` and emits `PendingDeprecationWarning`.
  - Passing both `conversion_graph=` and `conversions=` raises `TypeError`.

  The alias is scheduled for removal in v2.0 alongside the other
  `PendingDeprecationWarning` items listed in the v1.8 implementation
  plan.

## [1.8.0] - 2026-05-12

v1.8 introduces a frozen `UnitSystem` value type and routes the algebraic,
parsing, and conversion surfaces through it via an optional `system=` kwarg.
Every change is paired with a PEP-562 alias, a kwarg default, or a
`DeprecationWarning`-emitting delegate, so v1.7 code runs unchanged. Outside
a `with use(sys): ...` block, behaviour is byte-for-byte identical to v1.7.
Deprecated surfaces are scheduled for removal in v2.0.

### Added

- **`ucon.system` subpackage** — new home for system-level value types.
  Exposes `BaseUnits` (the renamed v1.7 `UnitSystem`, a small named
  `Mapping[Dimension, Unit]`), `UnitSystem` (a frozen-dataclass value type
  owning `basis`, `units`, `dimensions`, `base_units`, `conversion_graph`,
  `basis_graph`, `contexts`, `constants`, and a per-instance
  `AlgebraCache`), `AlgebraCache`, plus the activation helpers
  `use(system)` (contextmanager) and `active()` (queries the active
  system, snapshotting from globals if none is set). Construct a
  `UnitSystem` directly or via `UnitSystem.from_globals()`.

- **`system=` kwarg on user-facing entry points.** Optional; ignored when
  omitted. Accepted on:
  - `Number.to(target, *, graph=None, system=None)`
  - `ucon.parsing.units.parse(s, *, system=None)`
  - `ucon.resolver.parse_unit(name, *, system=None)`
  - `ucon.parsing.dimensions.parse_dimension(spec, basis=None, *, system=None)`
  - `ucon.checking.enforce_dimensions(*, system=None)` (factory form;
    bare `@enforce_dimensions` unchanged)

  The compound-unit parser threads `system=` into every internal helper,
  so factor-level lookups inside `"USD/year"` or `"widget*kg/s"` consult
  `system.units` before module globals. Resolution priority when multiple
  sources supply a graph: `graph= > system.basis_graph > active() > module
  default`. Inside `with use(sys): ...` whose `basis_graph` embeds two
  domain bases into a combined basis, `Number(100, USD) * Number(1,
  second)` resolves through `sys.basis_graph` instead of raising
  `BasisMismatch`.

- **`ucon.basis.ops` module — explicit cross-basis arithmetic.** Three
  helpers — `unify(a, b, *, system=None, graph=None)`, `multiply_via`,
  `divide_via` — bring two `Vector`s into a common basis via the active
  or supplied `BasisGraph`. `unify` performs 3-way unification: if no
  direct transform connects the operands' bases, the graph is searched
  for a common target reachable from both.

- **`BasisMismatch(ValueError)`** in `ucon.basis.types` (re-exported from
  `ucon.basis`). Carries `left`, `right`, and `op` attributes. Replaces
  the bare `ValueError("Cannot multiply dimensions from different bases:
  …")` raised by `Vector.__mul__` / `__truediv__` in v1.6.x / v1.7.x.
  Subclasses `ValueError` so existing `except ValueError` and
  `pytest.raises(ValueError, match=...)` callsites continue to catch;
  message format is unchanged.

### Changed

- **`UnitSystem` renamed to `BaseUnits`.** The v1.7 `UnitSystem` was a
  small `@dataclass(frozen=True)` mapping `name + bases:
  Mapping[Dimension, Unit]`. It has been renamed `BaseUnits` to free the
  `UnitSystem` name for the new richer value type. Class shape,
  validation rules, and methods (`base_for`, `covers`, `dimensions`,
  `__hash__`) are unchanged. The pre-defined `ucon.units.si` and
  `ucon.units.imperial` are now `BaseUnits` instances. `from ucon import
  UnitSystem` is retained as a PEP-562 alias (see *Deprecated*).

- **`Vector` arithmetic is now strict same-basis.** `Vector.__mul__` and
  `Vector.__truediv__` raise `BasisMismatch` immediately when operands
  live in different bases. The 1.6.6 implicit consultation of the active
  `BasisGraph` (via the removed `Vector._unify_basis`) has moved to
  explicit `ucon.basis.ops.multiply_via` / `divide_via`. Same-basis
  behaviour is byte-identical. `Dimension.__mul__` and
  `Dimension.__truediv__` now route through `ops.multiply_via` /
  `divide_via`, so dimension-level cross-basis algebra continues to work
  via the active graph without code change.

- **`Dimension` algebra routes through `UnitSystem._algebra_cache`.**
  `Dimension.__mul__`, `__truediv__`, and `__pow__` consult the active
  `UnitSystem`'s per-instance `AlgebraCache` (with `mul` / `div` / `pow`
  sub-dicts) instead of three module-level dicts. Outside a `use(...)`
  block, the new `_DEFAULT_ALGEBRA_CACHE` in `ucon.system` is the stable
  fallback. Cache keys remain structural `(Dimension, Dimension)` /
  `(Dimension, exponent)` tuples, so the v1.7 regression fix against
  `id()`-keyed collisions is preserved.

- **`ucon.basis` subpackage is now a clean DAG.** The load-time cycle
  `vector → graph → transforms → vector` documented in v1.7.0 is fully
  resolved. `ucon/basis/vector.py` depends only on `ucon.basis.types`;
  the two function-body deferred imports in `BasisGraph.get_transform()`
  and `_build_standard_basis_graph()` are now top-of-file. Load order is
  uniform: `types ← vector ← transforms ← graph ← ops`.

- **Deferred imports in `ucon.checking._coerce_via_graph` hoisted.**
  `from ucon.graph import get_default_graph, ConversionNotFound` and
  `from ucon.core import RebasedUnit` are now module-level. Tests that
  patched `ucon.graph.get_default_graph` were updated to patch
  `ucon.checking.get_default_graph` (the binding the function actually
  reads). No production behaviour change.

### Deprecated

- **`from ucon import UnitSystem`** is a PEP-562 alias resolving to
  `BaseUnits` and emits a `PendingDeprecationWarning`. Migration: replace
  with `from ucon import BaseUnits` (or `from ucon.system import
  BaseUnits`). Scheduled for removal in v2.0.

- **`ucon.using_graph`** is retained as a `PendingDeprecationWarning`
  alias to `ucon.using_conversion_graph`, renamed for symmetry with
  `using_basis_graph`. Migration: replace `with using_graph(g):` with
  `with using_conversion_graph(g):`. Scheduled for removal in v2.0.

- **`ucon.dimension._DIM_MUL_CACHE` / `_DIM_DIV_CACHE` /
  `_DIM_POW_CACHE`** are PEP-562 module-level aliases that emit a
  `PendingDeprecationWarning` on read and return the live `mul` / `div` /
  `pow` dict of the active `UnitSystem._algebra_cache`. Migration: read
  via `ucon.system.active()._algebra_cache.{mul,div,pow}`. Scheduled for
  removal in v2.0.

- **`ucon.units.have(name)`** emits a `DeprecationWarning` and delegates
  to `parse_unit()`. The legacy Python-variable-name fallback is dropped;
  `have()` resolves only canonical `Unit.name` and registered aliases.
  Migration: call `parse_unit(name)` and catch `UnknownUnitError`.
  Scheduled for removal in v2.0.

### Removed

- **`ucon.units.pint_volume` / `ucon.units.point_typo`.** Two pre-TOML
  Python-identifier aliases (carried since v0.x to avoid variable-name
  collisions in the hand-built module). The canonical units remain
  accessible as `units.pint` and `units.point`, with TOML-registered
  aliases `pt` / `pints` and `pt_typo`. They were never reachable through
  the resolver. Migration: replace `units.pint_volume` with `units.pint`
  and `units.point_typo` with `units.point`.

## [1.7.0] - 2026-05-09

### Changed

- **`ucon.basis` subpackage internal layout.** The 404-line
  `ucon/basis/__init__.py` has been split along the lines its docstring
  already advertised. `Basis`, `BasisComponent`, `LossyProjection`, and
  `NoTransformPath` move to a new leaf module `ucon/basis/types.py`.
  `Vector` moves to a new module `ucon/basis/vector.py`. `__init__.py`
  is now a thin re-export shim. The public API is unchanged: every
  symbol previously importable from `ucon.basis` (or `ucon`) continues
  to import from the same path. Downstream code that imported via the
  documented entry points needs no modification. Code that reached
  into the package via `from ucon.basis.__init__ import …` or relied
  on these symbols' module-of-definition (`Vector.__module__ ==
  "ucon.basis"`) will need to update — `Vector.__module__` is now
  `"ucon.basis.vector"`, etc.

- **`ucon/basis/graph.py` reorganised** to host the standard-graph
  factory and active-state accessors alongside `BasisGraph` itself.
  The eager top-of-file imports of every standard `*_TO_*` transform
  instance are now deferred inside `_build_standard_basis_graph()`,
  and `BasisTransform.identity` is deferred inside
  `BasisGraph.get_transform()`. These two function-body imports are
  the explicit, documented workaround for the load-time cycle
  `vector → graph → transforms → vector` introduced when `Vector`
  moved out of `__init__.py`. Behaviour is identical: the standard
  graph is still built lazily on first call to `get_basis_graph()`,
  context scoping via `using_basis_graph` / `using_basis` is
  unchanged, and `set_default_basis_graph` /
  `reset_default_basis_graph` retain their semantics.

- **`ucon.parsing` promoted from single-file module to subpackage.**
  The previous `ucon/parsing.py` is now `ucon/parsing/` with three
  leaf modules: `lexer.py` (the shared `_Tokenizer`, `_Token`,
  `_TokenType`, `ParseError`), `units.py` (the unit-expression grammar
  and the quantity-string `parse()` entry point), and `dimensions.py`
  (the dimension-expression grammar and `parse_dimension()`). The
  public surface is unchanged — `from ucon.parsing import parse,
  parse_dimension, parse_unit_expression, ParseError` continues to
  work via re-exports in `ucon/parsing/__init__.py`, as do private
  imports of `_Tokenizer`/`_Token`/`_TokenType`. Modules-of-definition
  shift: e.g., `ParseError.__module__ == "ucon.parsing.lexer"` now
  rather than `"ucon.parsing"`. The dimensions submodule is loaded
  lazily via PEP 562 module `__getattr__` to avoid a load-time cycle
  through `ucon.units → ucon.resolver → ucon.parsing`.

- **`parse_dimension` definition moved out of `ucon/dimension.py`**
  into `ucon/parsing/dimensions.py`. Its public import path is
  `from ucon import parse_dimension` (or `from ucon.parsing import
  parse_dimension`) — both unchanged. `from ucon.dimension import
  parse_dimension` no longer works; nothing in the public docs
  ever advertised that path.

### Added

- **`parse_unit(name)` and `parse_dimension(spec, basis=None)` public
  parsers** as the canonical string-to-object entry points.
  `parse_unit` is the new name for the existing `get_unit_by_name`
  behaviour and is exposed at the top level (`from ucon import
  parse_unit`). `parse_dimension` is a new function: it accepts (a)
  bare component symbols of the active basis (`"M"`, `"L"`, `"T"`,
  `"I"`, `"Θ"`, `"J"`, `"N"`, `"B"`), (b) bare dimension or component
  names (`"mass"`, `"velocity"`, `"force"`, `"energy"`, `"frequency"`,
  …), and (c) algebraic expressions over those atoms with `*`, `·`,
  `⋅`, `/`, `^`, Unicode superscripts, parentheses, and a `1`
  numerator (`"M*L/T^2"`, `"M·L/T²"`, `"L/T"`, `"1/T"`,
  `"M/(L*T^2)"`). Both functions are exported from `ucon`. The unit
  and dimension grammars share a single tokenizer
  (`ucon.parsing.lexer._Tokenizer`).

- **v2.0 design proposal in `ROADMAP.md`** capturing a clean-DAG
  restructure of `ucon.basis` that eliminates the residual cycle by
  changing the API rather than the file layout. The proposal makes
  `Vector.__mul__` / `__truediv__` strictly same-basis and moves
  cross-basis arithmetic (the 1.6.6 implicit-`BasisGraph`
  consultation) to explicit helpers in a new `ucon.basis.ops` module
  (`ops.unify`, `ops.multiply_via`, `ops.divide_via`). Documented as
  proposed; deferred until a major-version window.

### Deprecated

- **`ucon.resolver.get_unit_by_name`** is now a soft-deprecated alias
  for `parse_unit`. It continues to work and returns the same value
  but emits a `DeprecationWarning` on every call. Removal is
  scheduled for v2.0. All internal callers within `ucon/` have been
  migrated to `parse_unit` so the deprecation warning is only
  triggered by external code.

### Fixed

- **`Dimension` algebra caches re-keyed by value instead of by `id()`.**
  The mul/div/pow caches in `ucon/dimension.py` were previously keyed
  on `(id(self), id(other))` (or `(id(self), power)`). Because `id()`
  is only unique among simultaneously-living objects, transient
  `Dimension` instances created during expression parsing
  (`_DimensionParser._resolve_atom` constructs fresh instances per
  symbol) could be garbage-collected and have their ids reassigned to
  later transients of *different* base dimensions. The cache would
  then return a stale entry whose key happened to share an id with
  the new operand. The failure manifested on Python 3.13 in
  `parse_dimension` test sequences: parsing `"L^2"` populated the pow
  cache with `(id(transient_L), 2) → AREA`, and a subsequent parse of
  `"M*L/T^2"` whose transient `T` landed at the freed id of
  `transient_L` returned `AREA` for `T**2`, turning `M·L/T²` into
  `M·L/L² = linear_density`. The caches are now keyed by the
  `Dimension` instances themselves, which use structural hash and
  equality on `(vector, tag)`. Distinct instances with identical
  content collapse to the same key, and id reuse is no longer a
  failure mode. Performance is preserved (the pre-existing `1.2×`
  speedup over `pint` on the Unit-algebra microbenchmark holds) and
  no public API changes. Regression coverage in
  `tests/ucon/test_dimension.py::TestDimensionAlgebraCacheKeying`.

### Notes

- The basis-package split is a structural refactor with no behavioural
  change. The `parse_unit` / `parse_dimension` additions are
  additive-only; the soft-deprecation of `get_unit_by_name` preserves
  call-site compatibility under the v1.x LTS commitment, with
  hard-removal scheduled for v2.0. The `Dimension` cache-keying fix
  is a correctness fix with no API impact. Test suite is green at
  2312 passed, 2 skipped.

## [1.6.6] - 2026-05-06

### Fixed

- **Cross-basis arithmetic in `Vector` now consults the active
  `BasisGraph`.** `Vector.__mul__` and `Vector.__truediv__` previously
  raised `ValueError` on any pair of operands whose bases were not
  equal by identity. They now attempt to unify operands through a
  *clean* (non-lossy) transform path resolved against the active
  basis graph (set via `using_basis_graph` or the module default)
  before raising. Both projection directions are tried; the first
  clean projection wins. A path is "clean" when no non-zero source
  exponent would be discarded — i.e., embeddings such as SI into an
  extended basis (the shape produced by `extend_basis`) compose
  transparently, while genuine dimensional incompatibility (no path,
  or only a lossy path) continues to raise the same `ValueError` as
  before. The redundant basis-equality guard at the `Dimension` layer
  (`Dimension.__mul__`, `Dimension.__truediv__`) has been removed so
  the unification logic lives in exactly one place.

  This unblocks expressions like `USD * year` or `USD / year` when
  `economic` is registered via `extend_basis(name="economic",
  base="SI", additional_components=[currency])`: SI operands promote
  into the extended basis, the currency exponent passes through
  untouched, and the result lives in `economic`. Closes the
  cross-basis blocker in the ucon-tools sovereign-potential demo
  (issue 2.5 in the ucon-tools feedback registry). Regression coverage
  added in `tests/ucon/test_basis.py::TestVectorCrossBasisArithmetic`
  exercising extension-basis multiplication (USD·year), extension-basis
  division (USD/year), left-operand symmetry, no-transform-path
  rejection, and lossy-only-path rejection.

## [1.6.5] - 2026-05-05

### Added

- **Whole-token alias resolution for parenthesised labels.** Aliases
  containing parentheses are now resolved as a single token before the
  composite parser tokenises the input. The resolver maintains an
  internal `_VERBATIM_ALIASES` registry populated automatically when a
  unit's alias contains `(` or `)`; this is consulted at the top of
  `get_unit_by_name()` ahead of composite detection. Aliases that contain
  only multiplication or division operators (e.g. `m/s²`, `J/K`) continue
  to flow through the existing composite parser unchanged. Case-sensitive
  only — convention-bearing labels carry their canonical casing.

- **`Gy(RBE)` alias on `gray`** and **`Sv(RBE)` alias on `sievert`.**
  Used in radiation oncology (proton and heavy-ion therapy) to label
  radiobiological-equivalent dose. At the unit-resolution layer these
  resolve to the canonical SI dose units; the semantic distinction
  between RBE-weighted and unweighted quantities is a Kind-of-Quantity
  concern handled at higher layers.

## [1.6.4] - 2026-05-04

### Added

- **`solar_mass` unit** (dimension `mass`) with aliases `M☉` and
  `solar_masses`. Base-form prefactor `1.98892e+30` against `kilogram`,
  enabling `convert(1, "solar_mass", "kg")` and astrophysics-domain
  expressions of stellar and planetary masses.

- **Plural aliases on common SI and derived units** in
  `comprehensive.ucon.toml`: `amperes`/`amps`, `arcminutes`, `arcseconds`,
  `grams`, `hours`, `joules`, `liters`/`litres` (and singular `litre`),
  `lumens`, `meters`/`metres` (and singular `metre`), `newtons`, `ohms`,
  `pascals`, `radians`, `seconds`, `volts`, `watts`. Inputs like `5 meters`
  or `100 watts` now parse without requiring abbreviation.

- **Spelled-out scaled aliases not covered by prefix decomposition** in
  `ucon/units.py`. The prefix-decomposition machinery handles compact
  forms like `km`, `µs`, `mW`; this release adds the spelled-out and
  plural variants as priority-scaled aliases:
  - Length: `kilometers`, `centimeters`, `millimeters`, `micrometers`,
    `nanometers`, `picometers`.
  - Mass: `milligrams`, `micrograms`.
  - Time: `milliseconds`, `microseconds`, `nanoseconds`.
  - Volume: `milliliters`, `microliters`.
  - Power: `kilowatts`, `megawatts`, `milliwatts`.
  - Energy: `kilojoules`, `megajoules`.
  - Pressure: `kilopascals`, `megapascals`, `hectopascals`.
  - Angle: `microradian`/`microradians`, `milliradian`/`milliradians`.
  - Luminous intensity: `millilumen`/`millilumens`.

- **`dimensionless`/`unitless` aliases on `fraction`.** The existing
  `fraction` unit (dimension `ratio`) now also resolves from the words
  `dimensionless` and `unitless`, which models commonly emit for ratios
  in benchmark prompts.

- **`M` alias on `molar`** plus priority scaled aliases for `mM`, `µM`,
  `uM`, `nM`, and `pM`. `M` is the canonical chemistry symbol for molar
  concentration and now resolves to `units.molar` directly. Prefixed
  forms used in lab/clinical contexts resolve via the priority-scaled
  alias machinery and bypass ambiguous prefix decomposition.

- **Plural aliases for `day` and `minute`** (`days`, `minutes`). Other
  common time units (`hours`, `seconds`, `years`) already had plural
  aliases.

- **Parser-coverage tests** in `tests/ucon/test_unit_parsing.py`
  exercising the new plural and spelled-out scaled aliases, the
  dimensionless aliases, and the molar / prefixed-molar aliases against
  `Number(...)` construction and base-form conversion.

### Changed

- **`get_unit_by_name("M")` now resolves to `units.molar` (was
  `units.meter`).** Previously, lookup case-insensitively matched the
  meter alias `m`. Capital `M` is the universal scientific symbol for
  molar concentration (and also the SI mega prefix when used as a
  prefix), so the new resolution reflects established convention.
  Lowercase `m` continues to resolve to `meter` unchanged. Code that
  intentionally relied on case-insensitive `M`→meter must use lowercase
  `m`.

### Notes

- These additions are surface-level (catalog and aliases only); no
  `Unit`/`UnitFactor`/`ConversionGraph` semantics changed. Existing TOML
  files and pickled units remain compatible.

- Motivated by failure analysis on the UnitSafe benchmark, where natural
  prompts ("convert 100 watts for 8 hours") and gold answers (`M☉`,
  `solar_masses`, `5 mM`, `dimensionless`) used spelled-out, plural, and
  domain-symbol forms the parser did not yet recognize.

## [1.6.3] - 2026-04-15

### Added

- **Cross-basis coercion in `@enforce_dimensions`.** When a CGS-basis argument
  (e.g. dyne, erg, poise) passes dimensional validation against an SI
  constraint, the decorator now automatically coerces it to the coherent SI
  equivalent before the function body runs. This eliminates "Cannot multiply
  dimensions from different bases" errors inside decorated functions.

## [1.6.2] - 2026-04-14

### Added

- **Base-form conversion fallback.** `ConversionGraph._convert_via_base_form()`
  decomposes both source and destination `UnitProduct` expressions to their SI
  base units and computes the conversion factor as the ratio of prefactors.
  This handles conversions where factor structures don't align (e.g.,
  `kg·m/s² → N`, `J/L → Pa`, `W/m² → BTU/(h·ft²)`) without requiring
  explicit product edges — the definitional identity is already encoded in
  each unit's `base_form`.

- **Cross-basis dimensional compatibility for `@enforce_dimensions`.**
  `_dimensions_compatible()` in `ucon/checking.py` normalizes both actual and
  expected dimensions to SI via `BasisGraph` before comparing. CGS units like
  poise (dimension `cgs_dynamic_viscosity`) now satisfy constraints expecting
  the SI equivalent (`dynamic_viscosity`).

- **22 new `base_form` entries** in `comprehensive.ucon.toml` for SI-basis
  units that previously lacked decompositions: acre, ampere_per_meter, barn,
  becquerel, coulomb_meter, curie, farad, gray, hectare, henry,
  joule_per_kelvin, knot, lumen, mile_per_hour, molar, rad_dose, rem,
  siemens, sievert, tesla, weber, webers_per_meter.

### Fixed

- **Liter `base_form` prefactor** corrected from `1.0` to `0.001`
  (1 L = 0.001 m³).

- **Tex `base_form` prefactor** corrected from `9.0` to `1e-6`
  (1 tex = 1 g/km = 1e-6 kg/m).

- **Denier `base_form` prefactor** corrected from `1.0` to
  `1.1111111111111111e-07` (1 denier = 1 g/9000 m).

- **23 volume unit `base_form` prefactors** corrected. All were calibrated
  relative to liter = 1.0 (wrong) instead of m³. Affected units: acre_foot,
  barrel, bushel, cubic_foot, cubic_inch, cubic_yard, cup, fluid_ounce,
  gallon, gill, imperial_cup, imperial_fluid_ounce, imperial_gallon,
  imperial_gill, imperial_pint, imperial_quart, minim, peck, pint, quart,
  stere, tablespoon, teaspoon.

- **`generate_base_forms.py` BFS oracle** no longer assumes all reference
  units are SI-coherent (prefactor = 1.0). The BFS seed prefactor is now
  read from the unit's own TOML `base_form`, making the oracle a consistency
  checker across each dimension partition rather than relying on a hardcoded
  override table.

- **`_dimensions_compatible` crash on isolated bases.** The except clause
  in `_dimensions_compatible()` did not catch `NoTransformPath` (raised by
  `BasisGraph.get_transform()` for disconnected bases), causing an unhandled
  exception instead of returning `False`.

## [1.6.1] - 2026-04-13

### Fixed

- **Unit expression parser unified to standard left-to-right associativity.**
  `_UnitParser` (the recursive-descent parser in `ucon/parsing.py`) was using a
  non-standard "slash-opens-denominator" convention where `a/b*c` was parsed as
  `a/(b·c)`. Reverted to standard order of operations: `*` and `/` have equal
  precedence and associate left-to-right, so `a/b*c` = `(a/b)·c`. Multi-term
  denominators require explicit parentheses: `m³/(kg·s²)`.

- **Gravitational constant (G), molar gas constant (R), and Stefan-Boltzmann
  constant (σ) unit strings** in `comprehensive.ucon.toml` restored to use
  explicit parentheses: `m³/(kg·s²)`, `J/(mol·K)`, `W/(m²·K⁴)`. Without
  parentheses, left-to-right parsing produced incorrect unit decompositions.

- **TOML exponent formatting.** The serializer emitted `^2.0` for integral
  exponents; now emits `^2`. The parser also now accepts float exponents
  (`^2.0`) for backward compatibility with previously-emitted TOML files.

### Removed

- `_parse_product_expression()` and `_resolve_single_factor()` from
  `ucon/serialization.py`. Product expression parsing is now handled
  exclusively by `_UnitParser` via `get_unit_by_name()`, eliminating a
  redundant regex-based parser that had diverged in associativity semantics.

## [1.6.0] - 2026-04-12

### Added

- **TOML as single source of truth.** `ucon/comprehensive.ucon.toml` is now
  the canonical declaration site for all units, conversion edges, and physical
  constants. Python modules (`ucon/units.py`, `ucon/graph.py`,
  `ucon/constants.py`) consume the TOML at import time via a central
  single-load cache (`ucon/_loader.py`). ~1,250 lines of hardcoded Python
  declarations replaced by ~150 lines of loader infrastructure.

- **`ucon/_loader.py`** — central TOML loader with caching. `get_graph()`,
  `get_units()`, `get_constants()` return the same object instances across
  all consumers. `reset()` for test isolation.

- **`ucon/expressions.py`** — AST-based safe expression evaluator for TOML
  factor fields. Evaluates symbolic expressions like `"1 / Eₕ"` and
  `"mP * c**2 / Eₕ"` where symbols resolve to physical constants. Propagates
  relative uncertainty via GUM rules (quadrature for multiply/divide,
  `|n| * rel` for power, absolute quadrature for add/subtract). Only
  `ast.Constant`, `ast.Name`, `ast.BinOp`, and `ast.UnaryOp` nodes are
  accepted — no `eval()`.

- **Symbolic expression factors in TOML.** 14 conversion edges now use
  constant expression strings instead of hardcoded numeric values:
  - `factor = "gₙ"` for kilogram_force → newton, millimeter_water → pascal
  - `factor = "1 / Eₕ"` for joule → hartree
  - `factor = "1 / Ry"` for joule → rydberg
  - `factor = "1 / e"` for joule → electron_volt
  - `factor = "1 / a₀"` for meter → bohr_radius
  - `factor = "1 / mP"`, `"1 / lP"`, `"1 / tP"`, `"1 / TP"` for
    SI → Planck unit edges
  - `factor = "e / Eₕ"`, `"e / (mP * c**2)"`, `"mP * c**2 / Eₕ"` for
    compound cross-basis edges
  - `rel_uncertainty` auto-derived from referenced constants via GUM
    quadrature — no longer hardcoded on these edges.

- **Auto-generated `.pyi` type stubs** for IDE autocomplete:
  - `ucon/units.pyi` — all unit names typed as `Unit`
  - `ucon/constants.pyi` — all constant instances and accessor functions
  - Generated by `scripts/generate_unit_stubs.py` and
    `scripts/generate_constant_stubs.py`

- **Makefile targets for stub generation:**
  - `make stubs` — generate all stubs (units, constants, dimensions)
  - `make unit-stubs`, `make constant-stubs`, `make dimension-stubs` —
    individual targets
  - `make stubs-check` — verify all stubs are current (for CI)

- **`stubs` CI job** (`.github/workflows/tests.yaml`) — verifies `.pyi`
  stubs match the current TOML on every push and PR. Wired into the
  `ci` gate job.

- `tests/ucon/test_expressions.py` — expression parser tests covering
  numeric literals, constant references, division, multiplication, power,
  compound expressions, unknown symbols, and unsupported syntax.

- `tests/ucon/test__loader.py` — loader integration tests covering graph
  construction, unit extraction, constant extraction, object identity
  guarantees, and cache behavior.

### Changed

- **`ucon/units.py` rewritten** — ~400 lines of hardcoded `Unit()`
  declarations removed, replaced by a thin loader that populates module
  globals from the TOML. `register_priority_scaled_alias()` calls,
  `UnitSystem` definitions, and `have()` preserved.

- **`ucon/graph.py` trimmed** — `_build_standard_edges()` (~557 lines of
  hardcoded `graph.add_edge()` calls) removed. `_build_standard_graph()`
  delegates to `_loader.get_graph()`.

- **`ucon/constants.py` rewritten** — `_build_constants()` (~300 lines of
  hardcoded `Constant()` instances) removed, replaced by loader delegation.
  `Constant` gains an `aliases: tuple = ()` field for TOML round-trip
  fidelity.

- **`ucon/serialization.py` enhanced** — constants materialized before edges
  (step 7, was step 10) so expression factors can resolve constant symbols.
  `_build_edge_map()` accepts string expression factors containing constant
  references. `FORMAT_VERSION` bumped to `"1.4"`. NFKC-normalized constant
  symbols registered in the lookup table for Python AST compatibility.

- **`ucon/comprehensive.ucon.toml` moved into package** — canonical copy
  now at `ucon/comprehensive.ucon.toml`, shipped as package data. Includes
  26 constants with full CODATA metadata, 14 expression-based edge factors,
  no `[contexts.*]` section (contexts stay in Python).

- **Makefile `stubs` target expanded** from dimension-only to all three
  stub types (units, constants, dimensions). Old `toml` target removed.

### Removed

- `scripts/generate_comprehensive_toml.py` — the old Python → TOML export
  script. The TOML is now hand-edited as the source of truth.

- `_build_standard_edges()` body in `ucon/graph.py` (retained as no-op
  stub for backward compatibility).

- `_build_constants()` body in `ucon/constants.py`.

- Hardcoded `Unit()` declarations in `ucon/units.py`.

- `make toml` Makefile target.

### Notes

- **Backward compatibility.** All public APIs (`from ucon.units import meter`,
  `from ucon.constants import speed_of_light`, `get_default_graph()`, etc.)
  work identically. The 2,095-test suite passes without modification.

- **Object identity guarantee.** All consumers share the same `Unit` and
  `Constant` instances from a single TOML parse via `_loader.py`. E.g.,
  `units.meter is get_default_graph()._name_registry_cs["meter"]`.

- **Import performance.** The ~4,600-line TOML is parsed once at first
  import and cached. If performance becomes a concern, a pre-compiled
  binary cache can be added in a future release.

## [1.5.0] - 2026-04-10

### Added

- **Conversion factor uncertainty propagation.** When a conversion factor
  derives from a measured physical constant (e.g., Hartree energy, Planck
  mass), its CODATA 2022 relative uncertainty can now propagate into the
  converted result via GUM quadrature:
  `(δy/y)² = (δx/x)² + (δa/a)²`.

- **`rel_uncertainty` field on `Map` subclasses** — optional
  `rel_uncertainty: float = 0.0` on `LinearMap`, `AffineMap`, and
  `ReciprocalMap`. Composition rules:
  - `@` (composition): quadrature `sqrt(r₁² + r₂²)`
  - `inverse()`: preserved unchanged
  - `**n` (power): `|n| * r`
  - `ComposedMap`: computed property via quadrature of `outer` and `inner`
  - Default `0.0` means exact conversions carry zero overhead.

- **`Number.to(target, propagate_factor_uncertainty=False)`** — opt-in
  parameter. When `True`, combines measurement uncertainty and conversion
  factor uncertainty via GUM quadrature. When `False` (default), behavior
  is unchanged from prior versions.

- **8 new physical constants** in `ucon.constants` with CODATA 2022
  uncertainties:
  - Atomic-scale: `hartree_energy` (Eₕ), `rydberg_energy` (Ry),
    `bohr_radius` (a₀), `atomic_unit_of_time` (ℏ/Eₕ)
  - Planck-scale: `planck_mass` (m_P), `planck_length` (l_P),
    `planck_time` (t_P), `planck_temperature` (T_P)
  - All carry `category="measured"` and are accessible via
    `get_constant_by_symbol()` with both Unicode and ASCII aliases.

- **15 default graph edges with `rel_uncertainty`** from measured constants:
  - Atomic: kg↔electron_mass, J↔hartree, eV↔hartree, J↔rydberg,
    m↔bohr_radius, s↔atomic_time, electron_mass→hartree,
    bohr_radius→atomic_time
  - Planck: kg↔planck_mass, J↔planck_energy, eV↔planck_energy,
    m↔planck_length, s↔planck_time, K↔planck_temperature,
    planck_energy↔hartree

- **`EdgeDef.rel_uncertainty`** field in `ucon.packages` — `.ucon.toml`
  packages can now declare conversion factor uncertainty on `[[edges]]`
  entries.

- **TOML serialization of `rel_uncertainty`.** `_edge_dict()` emits
  `rel_uncertainty` when non-zero; `_build_edge_map()` reads it back.
  Backward-compatible: existing TOML files without the field deserialize
  with `rel_uncertainty=0.0`.

- **`to_toml()` dimension collection from unit registry.** Dimensions
  referenced by registered units (e.g., area, velocity, force) are now
  included in the output even when they have no dedicated edge partition.
  Required for self-contained TOML files that don't rely on a runtime
  dimension registry — preparatory for the TOML-as-source-of-truth
  transition.

- **`scripts/generate_comprehensive_toml.py`** — generation script that
  produces `examples/units/comprehensive.ucon.toml` from the default graph
  via `to_toml()`, with cosmetic array collapsing for readability.

- **`make toml`** — Makefile target that runs the TOML generation script.

- `tests/ucon/test_factor_uncertainty.py` — 32 new tests across 8 classes
  covering map construction, composition rules (quadrature, inverse,
  power), `Number.to()` backward compatibility, factor uncertainty
  propagation, multi-hop accumulation, and serialization round-trips.

- `tests/ucon/conversion/test_map.py::TestRelUncertaintyComposition` —
  6 new tests for `rel_uncertainty` composition, inverse, and power on
  `LinearMap` and `AffineMap`.

### Changed

- **`comprehensive.ucon.toml` is now machine-generated** from the default
  graph rather than hand-maintained. Contains 7 bases, 71 dimensions,
  15 transforms, 227 units, 148 edges, 17 product edges, and 42
  cross-basis edges (15 with `rel_uncertainty`).

- **`ucon.constants` used as single source for conversion factors in
  `ucon.graph`.** The default graph's `_build_standard_edges()` now loads
  full `Constant` objects and extracts both `.value` and `.uncertainty`,
  rather than using hard-coded numeric literals. This ensures conversion
  factor values and their uncertainties stay in sync with the constants
  module.

### Notes

- **Backward compatibility.** `propagate_factor_uncertainty` defaults to
  `False`. All existing code produces identical results. The
  `rel_uncertainty` field defaults to `0.0` and is omitted from TOML
  output when exact, so serialized files remain unchanged for exact
  conversions.

- **GUM model.** The implementation uses relative uncertainty because it
  composes cleanly under multiplication and is preserved under inversion.
  For affine maps (temperature), `rel_uncertainty` refers to the slope
  `a` only; the offset `b` is exact by definition.

## [1.4.0] - 2026-04-09

### Added

- **Planck basis** — 1-component energy basis (`E`) where ℏ = c = G = k_B = 1.
  - `PLANCK` basis in `ucon.basis.builtin`
  - `SI_TO_PLANCK` / `PLANCK_TO_SI` transforms via `ConstantBoundBasisTransform`
    with constant bindings for ℏ, c, G, k_B
  - `PLANCK_ENERGY` (E¹) and `PLANCK_LENGTH` (E⁻¹) dimensions
  - 5 Planck units: `planck_energy` (`E_P`), `planck_mass` (`m_P`),
    `planck_length` (`l_P`), `planck_time` (`t_P`),
    `planck_temperature` (`T_P`) — all with CODATA 2018 values
  - Mass and energy share `PLANCK_ENERGY` (E¹); length and time share
    `PLANCK_LENGTH` (E⁻¹). This is physically correct: when c = 1,
    mass ≡ energy and length ≡ time.

- **Atomic basis** — 1-component energy basis (`E`) where ℏ = e = mₑ = 4πε₀ = 1.
  - `ATOMIC` basis in `ucon.basis.builtin`
  - `SI_TO_ATOMIC` / `ATOMIC_TO_SI` transforms with constant bindings
    for a₀, ℏ, mₑc², e/ℏ
  - `ATOMIC_ENERGY` (E¹) and `ATOMIC_LENGTH` (E⁻¹) dimensions
  - 3 new atomic units: `bohr_radius` (`a_0`, `a0`), `atomic_time` (`t_au`),
    `electron_mass` (`m_e`)
  - Differs from Natural/Planck in that electric current is representable
    (I → E¹) but temperature is not (k_B ≠ 1)

- **Inter-basis isomorphisms** — 6 bidirectional 1×1 identity transforms
  connecting NATURAL, PLANCK, and ATOMIC bases:
  - `NATURAL_TO_PLANCK` / `PLANCK_TO_NATURAL` (mediated by G)
  - `NATURAL_TO_ATOMIC` / `ATOMIC_TO_NATURAL` (mediated by e, mₑ, 4πε₀)
  - `PLANCK_TO_ATOMIC` / `ATOMIC_TO_PLANCK` (mediated by G, e, mₑ, 4πε₀)
  - Cross-basis conversion edges: `eV ↔ planck_energy`,
    `eV ↔ hartree`, `planck_energy ↔ hartree`
  - Inter-basis edge factors are computed from shared SI bridge constants
    (e.g., `_eV_J / _EP_J`) rather than independently rounded, ensuring
    exact algebraic cancellation on round-trips.

- **CGS-EMU basis promotion** — `CGS_EMU` promoted from 3-component
  (`L, M, T`) to 4-component (`L, M, T, Φ`) basis to support the
  ESU↔EMU bridge:
  - `SI_TO_CGS_EMU` is now an 8×4 transform with `I → Φ¹` mapping
  - `CGS_ESU_TO_CGS_EMU` and `CGS_EMU_TO_CGS_ESU` bridge transforms
    (4×4) connecting the two electromagnetic subsystems
  - 15 ESU/EMU dimension vectors redefined with integer exponents on
    the expanded bases
  - ESU↔EMU conversion edges via the speed of light c:
    `statcoulomb ↔ abcoulomb`, `statvolt ↔ abvolt`,
    `statampere ↔ biot`, `statohm ↔ abohm`,
    `statfarad ↔ abfarad`, `stathenry ↔ abhenry`
  - Fulfills the v1.3.1 deferral: "ESU↔EMU cross-family conversion
    deferred to v1.4.0"

- 33+ new tests across `test_cross_basis.py`:
  `TestPlanckDimensionIsolation` (5), `TestPlanckConversions` (6),
  `TestAtomicDimensionIsolation` (7), `TestAtomicConversions` (6),
  `TestInterBasisIsomorphisms` (6 including full J→E_P→eV→Eₕ→J
  round-trip at `places=10`), plus ESU↔EMU bridge tests.

### Changed

- **`hartree` and `rydberg` moved from NATURAL to ATOMIC basis.**
  These units physically belong to the atomic system (ℏ = e = mₑ =
  4πε₀ = 1), not the particle-physics natural system. Their dimension
  changes from `NATURAL_ENERGY` to `ATOMIC_ENERGY`; numeric conversion
  values to SI are unchanged. Cross-basis edges from SI
  (`joule → hartree`, `joule → rydberg`) now route through
  `SI_TO_ATOMIC` instead of `SI_TO_NATURAL`.

- BasisGraph standard graph now registers 15 transforms (was 6):
  SI↔CGS, SI↔CGS_ESU, SI↔CGS_EMU, CGS_ESU↔CGS_EMU, SI↔NATURAL,
  SI↔PLANCK, SI↔ATOMIC, NATURAL↔PLANCK, NATURAL↔ATOMIC, PLANCK↔ATOMIC.

### Notes

- **Round-trip precision.** The full cross-basis round-trip
  `joule → planck_energy → electron_volt → hartree → joule` returns
  exactly 1.0 (verified at `places=10`). This is achieved by defining
  physical constants once and computing inter-basis factors from those
  shared values, avoiding independently-rounded intermediate constants.

- **Dimension sharing on reduced bases.** On any 1-component energy
  basis, units mapping to E¹ (energy, mass, temperature) share one
  `Dimension` object, and units mapping to E⁻¹ (length, time) share
  another. This is not a collision — it encodes the physics of
  c = ℏ = 1. Consequently, `planck_mass(1).to(planck_energy)` → 1
  and `planck_length(1).to(planck_time)` → 1 are both valid
  conversions.

## [1.3.1] - 2026-04-09

### Added

- **Photometric luminance units** — 4 new SI-basis ILLUMINANCE units:
  - `nit` (`nt`) — 1 cd/m², the SI-coherent luminance unit
  - `stilb` (`sb`) — 1 cd/cm² = 10,000 cd/m²
  - `lambert` (`La`) — (1/π) cd/cm² ≈ 3183.1 cd/m²
  - `apostilb` (`asb`) — (1/π) cd/m² ≈ 0.3183 cd/m²

  All four carry `base_form` with `prefactor` relative to `cd·m⁻²` and
  same-basis conversion edges (`nit→lux`, `stilb→nit`, `lambert→nit`,
  `apostilb→nit`). No cross-basis edges needed — these are SI-basis
  units because their dimensional formula involves `candela`, which
  belongs exclusively to the SI basis (CGS has no luminous intensity
  component).

- `TestPhotometricConversions` — 6 new tests covering `stilb↔nit`,
  `lambert→nit`, `apostilb→nit`, `stilb→lux` (multi-hop), and
  `phot→stilb` (cross-validation).

- Disposition comment on `phot` in `ucon/units.py` explaining why it
  uses SI-basis ILLUMINANCE despite being conventionally called "CGS".

- Deferral comment on ESU↔EMU cross-family conversion in `ucon/graph.py`,
  noting that the bridge requires promoting `CGS_EMU` to a 4-component
  basis and is scheduled for v1.4.0 (basis isomorphisms release).

### Notes

- **Cross-basis edge audit (24/24 CGS→SI, 7/7 SI→CGS).** All atomic
  CGS-family units were verified to have correct bidirectional edges in
  the default graph. No missing edges found.

- **ESU↔EMU cross-family conversion deferred to v1.4.0.** Requires
  promoting `CGS_EMU` to a 4-component basis (`L, M, T, Φ`),
  redefining ~15 dimension vectors, and adding a quantity-dependent
  `CGS_ESU_TO_CGS_EMU` 4×4 transform. This is a refactoring-scale
  change best done while the drift detector is still active as a safety
  net.

## [1.3.0] - 2026-04-08

### Added

- **`BaseForm`** — a new dataclass at `ucon.core.BaseForm` (re-exported from
  `ucon`) representing a unit's definitional decomposition into the canonical
  base units of its basis:

        1 U  ≡  prefactor × b₁^e₁ × b₂^e₂ × ... × bₙ^eₙ

  `BaseForm` is immutable, dimensionally consistent with its parent `Unit`,
  and references only base units of that unit's own basis.

- **`Unit.base_form`** — new public attribute on `Unit`, set at construction
  and never overwritten thereafter. Carried by 137 atomic units in
  `ucon/units.py`: **129** via constructor literal plus **8** via a
  one-shot `Unit._set_base_form` bootstrap (one per unit) for the
  self-referential SI base units (`kilogram`, `meter`, `second`, `ampere`,
  `kelvin`, `candela`, `mole`, `bit`), whose `base_form` cannot be expressed
  as a constructor literal because each references itself. The 4 affine
  non-base temperature units (`celsius`, `fahrenheit`, `rankine`, `reaumur`)
  carry `base_form = None` because `y = a·x + b` cannot be represented as a
  single `(prefactor, factors)` pair.

- **`Number.to_base()`** — new public method that returns a new `Number`
  expressed in the basis's coherent base units (e.g., SI: `kg, m, s, A, K,
  cd, mol`). It decomposes each factor of `self.unit` through its
  `base_form` and folds scale prefixes, without consulting any
  `ConversionGraph`. Units that lack a `base_form` (affine temperature,
  logarithmic, or graph-only units) are preserved as-is. Uncertainty is
  scaled by the same multiplier as the quantity. Examples:
  `kilometer(5).to_base()` → `<5000.0 m>`;
  `(kilometer(90) / hour(1)).to_base()` → `<25.0 m/s>`;
  `joule(1).to_base()` → `<1.0 m²·kg/s²>`.

- **`Number.canonical_magnitude`** — new public property that returns
  `self._canonical_magnitude` as a plain float. Useful at interop
  boundaries where a raw SI-coherent magnitude is needed (formula
  constants, JSON payloads, plotting libraries). The identity
  `n.to_base().quantity == n.canonical_magnitude` holds for every
  `Number n`. Prefer `to_base()` for unit-safe composition.

- `tests/ucon/test_quantity.py::TestNumberCanonicalBaseForm` — 19 new
  tests covering scaled units, compound units, derived units with
  multi-factor `base_form`, self-referential coherent bases, units with
  `base_form = None`, zero-quantity uncertainty propagation, and the
  `to_base().quantity == canonical_magnitude` identity.

- **`Unit._set_base_form(bf)`** — the single sanctioned post-construction
  mutation point for `base_form`. Guards against re-assignment
  (`ValueError`) and non-`BaseForm` inputs (`TypeError`). Used by the SI
  bootstrap in `ucon/units.py` and by the TOML deserializer in
  `ucon/serialization.py`; no other caller mutates `base_form`.

- **TOML serialization of `base_form`.** `to_toml` now emits each unit's
  `base_form` as an inline dict on the `[[units]]` entry:

        base_form = { prefactor = 1.0, factors = [ [ "meter", 1.0 ], [ "kilogram", 1.0 ], [ "second", -2.0 ] ] }

  `from_toml` resolves the factor references in a second pass after all
  units are registered, so forward references between units in the same
  document are supported. Affine and logarithmic units whose `base_form`
  is `None` omit the key. `examples/units/comprehensive.ucon.toml` ships
  with 134 `base_form` entries, round-trip verified.

- **`TestRoundTrip::test_base_form_roundtrip`** — asserts that every
  non-`RebasedUnit`'s `base_form` (both the `None` case and the populated
  case) survives TOML export/import bit-for-bit. Necessary because
  `Unit.__eq__` ignores `base_form` (`compare=False`), so
  `test_graph_equality` alone cannot detect a dropped or corrupted
  `base_form`.

- **Graph-independent quantity arithmetic.** `Number` equality, comparison,
  and arithmetic now route through `Number._canonical_magnitude`, a pure
  function of `(quantity, unit)` that reads `base_form` directly and never
  consults a `ConversionGraph`. Importing `ucon.units` and evaluating
  `gram(1000) == kilogram(1)`, dimensional ratios, and similar expressions
  no longer requires the default graph to be built. This is enforced by
  `tests/ucon/test_base_form.py::TestNoGraphInit::test_cold_start_subprocess`,
  which runs a subprocess-isolated smoke test against a fresh interpreter.

- **`scripts/generate_base_forms.py`** — a drift detector that compares the
  hand-written `base_form` literals in `ucon/units.py` against an internal
  BFS oracle computed over the standard conversion graph. Modes: `--check`
  (CI gate), `--report` (human-readable diff), `--emit` (regenerate
  literals). *(Scheduled to be superseded in v1.4.0 by a `ucon.toml`
  catalog validator. The drift dimension changes — from "hand-written
  literal vs. graph oracle" to "catalog TOML parseability, structural
  validity, and round-trip integrity" — but the pre-release CI gate
  remains: no malformed catalog reaches a tag.)*

- **`make base-forms-check`** — Makefile target wiring the drift detector
  into CI.

- **`base_forms` CI job** (`.github/workflows/tests.yaml`) — single-version
  GitHub Actions job (Python 3.12) that runs `make base-forms-check` on
  every push to `main` and every pull request, and is included in the
  aggregating `ci` job's `needs:` list so branch-protected merges are
  blocked on drift. This closes a gap in the pytest-based suite:
  `Unit.__eq__` uses `compare=False` for `base_form`, so neither
  `test_graph_equality` nor `test_base_form_roundtrip` can detect a
  hand-edited literal in `ucon/units.py` whose prefactor has silently
  drifted from what the graph would compute; only the BFS oracle
  can. In v1.4.0 this job will be replaced (not removed) by a
  `ucon.toml` catalog-validation job that asserts the shipped catalog
  parses, resolves all references, and round-trips cleanly through
  `to_toml`/`from_toml`. The release-blocking invariant — "no malformed
  catalog reaches a tag" — persists across the transition; only the
  oracle changes.

- **`tests/ucon/test_base_form.py`** — 34 tests covering the `BaseForm`
  contract, the graph-independence invariant, affine-unit `None` handling,
  and the cold-start subprocess smoke test.

- **`Unit.base_signature` / `UnitProduct.base_signature` /
  `Number.base_signature`** — new public properties returning a hashable,
  sorted tuple of `(base_unit_name, exponent)` pairs that fingerprint the
  unit's base-form decomposition. The prefactor is intentionally dropped:
  `base_signature` identifies the *shape* of a quantity (which base units
  participate, and with what exponents), not its scale. Useful as a
  dispatch key for grouping formula inputs by kind. The identity
  `n.base_signature == n.to_base().base_signature` holds for every
  `Number n`. Examples:
  `units.meter.base_signature → (("meter", 1.0),)`;
  `units.joule.base_signature → (("kilogram", 1.0), ("meter", 2.0), ("second", -2.0))`.
  Units with `base_form = None` (affine temperature, logarithmic) report
  themselves as a self-leaf so the API is total.

- **`Number.in_base_form`** — new public property; a fast predicate for
  "is this Number already what `to_base()` would return?" Returns `True`
  when every factor is at `Scale.one`, every underlying `Unit` is a leaf
  (either `base_form is None` or a self-referential coherent base), and
  any residual scale factor on a `UnitProduct` is `1.0`. Useful as a
  hot-path guard against redundant `to_base()` calls and as an invariant
  assertion at formula boundaries.

- **`Number.same_dimension_as(other)`** — new public method that returns
  `True` if `self` and `other` share a `Dimension`. Accepts a `Number`,
  `Unit`, or `UnitProduct`; raises `TypeError` for any other type. A
  lightweight, graph-free compatibility check for the common
  "can these be added / compared / fed into the same formula slot?"
  question, distinct from `Unit.is_compatible` which is unit-to-unit
  and basis-graph-aware.

- `tests/ucon/test_quantity.py::TestBaseSignature`,
  `TestNumberInBaseForm`, and `TestNumberSameDimensionAs` — 24 new tests
  covering coherent base units, derived units, prefactor independence,
  composition under arithmetic, the `to_base()` invariance identity,
  scaled-vs-unscaled distinctions, leaf-detection for `base_form = None`
  units, residual-scale-factor handling on `UnitProduct`, and the
  `TypeError` contract on `same_dimension_as`.

- **`ConversionGraph.add_edge` documented as public API.** The keyword-only
  signature (`src`, `dst`, `map`, `basis_transform`) was already in use
  but unmarked; v1.3.0 promotes it to a public, semver-stable surface
  with an expanded docstring covering the most common usage patterns
  (linear edges, affine temperature edges, composite-unit edges) and a
  cross-reference to `ConversionGraph.connect_systems` for bulk
  cross-basis registration. No behavioral change.

### Changed

- **`FORMAT_VERSION`** bumped from `"1.2"` to `"1.3"` in `ucon.serialization`
  to mark the addition of the optional `base_form` field on `[[units]]`
  entries. Older `1.2` files continue to load without warning (no
  `base_form` data to drop). Newer `1.3` files loaded by an older `1.2`
  library keep the same major version, so `_check_format_version` does
  not raise; it emits a `UserWarning` that the file is newer than
  supported, and any `base_form` entries are silently dropped by the
  older deserializer. Downstream consumers who serialize their own
  `.ucon.toml` files should bump their `format_version` when they begin
  emitting `base_form`.

### Notes

- `Number.to(target)` continues to route through `ConversionGraph.convert()`
  in both its fast path (plain `Unit → Unit`) and its general path
  (`UnitProduct → UnitProduct`). The graph remains load-bearing for
  everything `BaseForm` structurally cannot represent: affine temperature
  conversions, logarithmic and other non-linear conversions, cross-basis
  conversions (SI ↔ CGS ↔ natural via `RebasedUnit` edges), user-registered
  custom edges, and uncertainty propagation via `Map.derivative()`. This
  release decouples *arithmetic* from the graph; explicit conversion via
  `.to()` still uses it.

## [1.2.0] - 2026-04-06

### Added

- Full round-trip `ConversionGraph` serialization to TOML (`to_toml()` / `from_toml()`)
  - Bases, dimensions, and transforms (including `ConstantBoundBasisTransform` with fraction-exact matrices)
  - Unit edges with shorthand (`factor`, `factor`+`offset`) and explicit `map` for all 6 map types
  - Product edges for composite unit conversions (e.g., kWh → joule)
  - Cross-basis edges via `RebasedUnit` provenance (e.g., dyne → newton across CGS/SI)
  - Physical constants with full metadata (symbol, name, value, unit, uncertainty, source, category)
  - `ConversionContext` persistence via `[contexts.*]` TOML sections
  - `graph == restored` equality guaranteed for all graph types after round-trip
- `GraphLoadError` exception for structured error reporting during TOML import
- Strict parsing mode on `from_toml()` (default `strict=True`)
  - Raises `GraphLoadError` on unresolvable unit references in edges, product edges, and cross-basis edges
  - `strict=False` warns and skips unresolvable edges for forward-compatible loading
- Format version validation in `from_toml()`
  - Major version mismatch raises `GraphLoadError`
  - Newer minor version emits `UserWarning`
  - Missing `format_version` or `[package]` table accepted for backward compatibility
- Product expression grammar with `/` division support
  - Parser: `meter/second`, `mg/kg/day`, `kg*m/s^2` all parse correctly
  - Left-to-right arithmetic precedence (`*` and `/` are left-associative)
  - Invalid exponents raise `GraphLoadError` (previously returned `None`)
  - Emitter: uses `/` notation when there are both positive and negative exponents
- Implicit `Map` subclass discovery for TOML deserialization
  - Any imported `Map` subclass with a `_map_type` class attribute is automatically deserializable
  - `_build_map()` recursively resolves nested map specs (dicts with `"type"` keys)
  - Custom `Map` subclasses need only define `_map_type` and be imported before `from_toml()`
- `Map.to_dict()` base implementation with recursive serialization
  - Introspects dataclass fields, skips `_`-prefixed attributes
  - Recursively serializes `Map`-valued fields and lists containing `Map` instances
  - Subclasses may override to omit default values (e.g., `LogMap`, `ExpMap`)
- `_map_type` class attribute on all concrete `Map` subclasses: `LinearMap` (`"linear"`),
  `AffineMap` (`"affine"`), `LogMap` (`"log"`), `ExpMap` (`"exp"`),
  `ReciprocalMap` (`"reciprocal"`), `ComposedMap` (`"composed"`)
- `ConversionGraph.register_context()` for attaching named `ConversionContext` objects to a graph
- `ConversionGraph.__eq__` with comprehensive field comparison
  - Symmetric unit-edge comparison across all dimension partitions
  - Product-edge comparison by key set and map evaluation
  - Cross-basis edge comparison via `_cross_basis_edge_signature()`
  - Constants comparison across all metadata fields plus unit dimension
  - Loaded packages, basis graph topology, and context equality
- Serialization format reference documentation (`docs/reference/serialization-format.md`)
- `ucon[serialization]` optional dependency (`tomli-w`) for TOML export
- Arithmetic expression factors in `from_toml()` via `_parse_factor()`
  - `_build_edge_map()` now accepts string factor expressions (e.g., `"1/3"`, `"1852/3600"`)
  - Parity with `load_package()`, which already supported expression factors
- Production-ready `examples/units/comprehensive.ucon.toml`
  - Complete default conversion graph: 4 bases, 43 dimensions, 214 units, 139 edges, 18 product edges, 26 cross-basis edges, 1 context
  - Exact ratio factors where applicable (e.g., `"1/3"` for foot→yard, `"1/7"` for day→week)
  - Deduplicated cross-basis edges and cleaned empty unit entry from machine-generated export

### Changed

- `ConversionGraph._rebased` changed from `dict[Unit, list[RebasedUnit]]` to `dict[Unit, set[RebasedUnit]]`
  - Prevents duplicate `RebasedUnit` accumulation when multiple cross-basis edges share the same source unit and transform (e.g., joule → electron_volt/hartree/rydberg)
  - Eliminates cubic amplification of `[[cross_basis_edges]]` on repeated round-trips
  - `list_rebased_units()` return type unchanged (`dict[Unit, list[RebasedUnit]]`)
- Product expression parsing (`_parse_product_expression`) uses `get_unit_by_name()` as primary resolver
  - Scale-prefixed names (e.g., `kwatt`) now decompose correctly into `UnitFactor` with proper `Scale`
  - Falls back to `_resolve_unit()` when the full resolver is unavailable
- Map deserialization uses implicit subclass discovery instead of an explicit registry
  - `_build_map()` walks `Map.__subclasses__()` to find the class matching the `"type"` key
  - No registry to manage; defining `_map_type` on a subclass is sufficient
- Updated `docs/external/ucon-tools` submodule from 0.2.1 to 0.3.2

## [1.1.2] - 2026-04-03

### Added

- Binary scale prefixes: `tebi` (Ti, 2^40), `pebi` (Pi, 2^50), `exbi` (Ei, 2^60)
  - Enables parsing of `TiB`, `PiB`, `EiB` and other tebi/pebi/exbi-scaled units
  - Greedy prefix matching ensures `TB`/`PB` still resolve as tera/peta (decimal)
- Spelled-out scale aliases for common unit names via `register_priority_scaled_alias`
  - Length: `kilometer`, `centimeter`, `millimeter`, `micrometer`, `nanometer`, `picometer`
  - Mass: `milligram`, `microgram`
  - Time: `millisecond`, `microsecond`, `nanosecond`, `picosecond`
  - Frequency: `kilohertz`, `megahertz`, `gigahertz`
  - Volume: `milliliter`, `microliter`
  - Power: `kilowatt`, `megawatt`, `gigawatt`, `milliwatt`
  - Energy: `kilojoule`, `megajoule`
  - Pressure: `kilopascal`, `megapascal`, `hectopascal`
  - Voltage: `millivolt`, `kilovolt`
  - Current: `milliampere`, `microampere`
  - Information (decimal): `kilobyte`, `megabyte`, `gigabyte`, `terabyte`, `petabyte`,
    `kilobit`, `megabit`, `gigabit`
  - Information (binary): `kibibyte`, `mebibyte`, `gibibyte`, `tebibyte`, `pebibyte`, `exbibyte`

## [1.1.1] - 2026-04-02

### Fixed

- Cross-basis conversions for composite unit strings (e.g., `poise → Pa·s`, `reyn → Pa·s`)
  - Composite strings like `"Pa·s"`, `"m²/s"`, `"J/m²"` were parsed as multi-factor
    `UnitProduct`s rather than resolving to registered atomic unit aliases, causing
    cross-system (CGS↔SI) and same-dimension conversions to fail with spurious
    dimension mismatch or factor structure errors
  - `_convert_products()` now resolves products to atomic `Unit` equivalents via
    `as_unit()` and the graph's name registry before dimension comparison and
    factorwise decomposition
  - Affected units: poise, stokes, galileo, reyn, kayser, langley, oersted

### Added

- `UnitProduct.as_unit()` method to extract the underlying `Unit` from trivial
  single-factor products (one factor, exponent 1, `Scale.one`)

## [1.1.0] - 2026-04-01

### Added

- `[package]` table in `.ucon.toml` format for structured package metadata
  - `name`, `version`, `description`, `requires` fields
  - Legacy top-level keys still supported with deprecation warning
- `shorthand` field on `UnitDef` for explicit display symbols (e.g., `shorthand = "nmi"`)
- `requires` field on `UnitPackage` for declaring package dependencies
  - Validated during `with_package()` — raises `PackageLoadError` if dependencies not loaded
- `[[constants]]` section in `.ucon.toml` for domain-specific physical constants
  - `ConstantDef` dataclass with `symbol`, `name`, `value`, `unit`, `uncertainty`, `source`, `category`
  - Constants materialized onto graph during `with_package()`
  - Accessible via `graph.package_constants` property
- Explicit `map` type on `[[edges]]` for non-linear conversion maps
  - Supported types: `linear`, `affine`, `log`, `exp`, `reciprocal`
  - `map_spec` field on `EdgeDef` with `_build_map()` dispatch
  - `map` takes precedence over `factor`/`offset` shorthand when both present
- `ExpMap` added to package format map type registry
- Verified composite unit expressions (e.g., `"watt*hour"`, `"kg*m/s^2"`) resolve
  correctly as `src`/`dst` in `EdgeDef.materialize()` — product edges work without
  format changes
- `ConstantDef` exported from `ucon` top-level package

## [1.0.0] - 2026-03-31

### Added

- `ReciprocalMap(a)` conversion map for inversely proportional relationships (`y = a / x`)
  - Self-inverse: `ReciprocalMap(a).inverse()` returns `ReciprocalMap(a)`
  - Used for spectroscopy conversions (e.g., frequency = c / wavelength)
- EXPOSURE dimension (`I·T/M`) and roentgen unit (`R_exp`) for radiation exposure
  - `coulomb_per_kilogram` bridge unit with `C/kg` alias
  - 1 R = 2.58e-4 C/kg conversion edge
- CGS-EMU electromagnetic unit system
  - `SI_TO_CGS_EMU` basis transform mapping SI current to `L^(1/2)·M^(1/2)·T^(-1)` in CGS
  - 6 CGS-EMU dimensions: `CGS_EMU_CURRENT`, `CGS_EMU_CHARGE`, `CGS_EMU_VOLTAGE`, `CGS_EMU_RESISTANCE`, `CGS_EMU_CAPACITANCE`, `CGS_EMU_INDUCTANCE`
  - 7 CGS-EMU units: `biot` (abampere), `abcoulomb`, `abvolt`, `abohm`, `abfarad`, `abhenry`, `gilbert`
  - Cross-basis edges: ampere↔biot, coulomb↔abcoulomb, volt↔abvolt, ohm↔abohm, farad↔abfarad, henry↔abhenry
- `ConversionContext` for scoped cross-dimensional conversions (`ucon/contexts.py`)
  - `ContextEdge` dataclass for cross-dimensional edge specifications
  - `using_context()` context manager that copies the graph, injects context edges, and scopes via `using_graph()`
  - Built-in `spectroscopy` context: wavelength/frequency/energy via c and h
  - Built-in `boltzmann` context: temperature/energy via k_B
  - Cross-dimensional BFS fallback in `ConversionGraph._bfs_convert_cross_dimensional()`
- Réaumur temperature scale (`reaumur`, aliases: `°Ré`, `degRe`)
  - 1 °Ré = 1.25 °C conversion edge
- Historical electrical units
  - `international_ampere` (`A_int`): 1 A_int = 1.000022 A
  - `international_volt` (`V_int`): 1 V_int = 1.00034 V
  - `international_ohm` (`ohm_int`): 1 Ω_int = 1.00049 Ω
- `CyclicInconsistency`, `spectroscopy`, `boltzmann`, `register_unit` exported from top-level package
- `__all__` declarations for `ucon.maps` and `ucon.graph`
- `SECURITY.md` vulnerability disclosure policy
- `SUPPORT.md` semantic versioning, LTS, and backward-compatibility policy

### Changed

- `ConversionGraph._rebased` changed from `dict[Unit, RebasedUnit]` to `dict[Unit, list[RebasedUnit]]`
  - Fixes collision when multiple basis transforms register rebased entries for the same source unit (e.g., CGS-ESU and CGS-EMU both rebasing `ampere`)
  - `list_rebased_units()` now returns `dict[Unit, list[RebasedUnit]]`
- Scalar conversion performance: 5–50x faster than v0.11.0 across all benchmarks
  - Fast paths in `UnitProduct.__init__` for single-factor and two-factor cases
  - Cached `UnitProduct.from_unit()` results
  - Plain-Unit fast path in `Number.to()` bypassing UnitProduct wrapping
  - Hash caching on `Vector`, `Dimension`, `Unit`, `UnitFactor`
  - Dimension algebra caching (`__mul__`, `__truediv__`, `__pow__`)
  - `Vector` components use `int` instead of `Fraction` for common cases
- Removed `_Quantifiable` and `_none` from `ucon.quantity.__all__`

## [0.11.0] - 2026-03-28

### Changed

- `ucon.basis` is now a subpackage (`ucon/basis/`) with four modules:
  - `ucon.basis` (`__init__.py`) — core types: `Basis`, `BasisComponent`, `Vector`, `LossyProjection`, `NoTransformPath`
  - `ucon.basis.builtin` — shipped basis instances: `SI`, `CGS`, `CGS_ESU`, `NATURAL`
  - `ucon.basis.transforms` — transform types and instances: `BasisTransform`, `ConstantBoundBasisTransform`, `ConstantBinding`, `SI_TO_CGS`, `CGS_TO_SI`, `SI_TO_CGS_ESU`, `SI_TO_NATURAL`, `NATURAL_TO_SI`
  - `ucon.basis.graph` — registry and context scoping: `BasisGraph`, `get_default_basis()`, `get_basis_graph()`, `using_basis()`, `using_basis_graph()`
  - All symbols remain importable from `ucon.basis` and `ucon` via re-exports
- Integration modules moved to `ucon.integrations` subpackage:
  - `ucon.numpy` → `ucon.integrations.numpy`
  - `ucon.pandas` → `ucon.integrations.pandas`
  - `ucon.polars` → `ucon.integrations.polars`
  - `ucon.pydantic` → `ucon.integrations.pydantic`
- Package discovery changed from explicit list to `setuptools.packages.find`

### Removed

- `ucon.bases` module (contents split into `ucon.basis.builtin` and `ucon.basis.transforms`)
- `ucon.quantity` module (backward-compatibility shim; import `Number`, `Ratio` from `ucon.core` or `ucon`)

## [0.10.1] - 2026-03-25

### Added

- Affine conversion support in `EdgeDef` (#215)
  - `EdgeDef` gains `offset: float = 0.0` field for affine conversions (e.g., temperature scales)
  - `materialize()` uses `AffineMap(factor, offset)` when offset is non-zero, `LinearMap(factor)` otherwise
  - `load_package()` reads optional `offset` field from TOML `[[edges]]` definitions
  - Backward compatible: existing packages and edge definitions are unaffected
- Domain-Specific Bases documentation (`docs/guides/domain-bases/`)
  - Explains how to resolve SI dimensional degeneracies with extended bases
  - Radiation Dosimetry: Gy vs Sv vs Gy(RBE) vs effective dose
  - Pharmacology: drug potency, IU variations, morphine equivalents
  - Clinical Chemistry: molarity vs osmolarity, Bq vs Hz, mEq vs mmol
  - Classical Mechanics: torque vs energy, surface tension vs spring constant
  - Thermodynamics: heat capacity vs entropy

## [0.10.0] - 2026-03-01

### Added

- NumPy array support via `NumberArray` class
  - Vectorized arithmetic with unit tracking and uncertainty propagation
  - Vectorized conversion: `heights.to(units.foot)`
  - Reduction operations: `sum()`, `mean()`, `std()`, `min()`, `max()`
  - Comparison operators returning boolean arrays for filtering
  - N-D array support with broadcasting
  - Callable syntax: `units.meter([1, 2, 3])` returns `NumberArray`
- Pandas integration via `NumberSeries` and `UconSeriesAccessor`
  - `df['height'].ucon.with_unit(units.meter).to(units.foot)`
  - Arithmetic preserves unit semantics
- Polars integration via `NumberColumn`
  - Wraps `pl.Series` with unit metadata
  - `.to()` conversion with unit tracking
- Map array support for vectorized operations
  - `LinearMap`, `AffineMap`, `LogMap`, `ExpMap` work with numpy arrays
  - `_log()` and `_exp()` helpers for scalar/array compatibility
- Optional dependencies: `ucon[numpy]`, `ucon[pandas]`, `ucon[polars]`
- Performance caching for repeated operations
  - Conversion path caching in `ConversionGraph`
  - Scale factor caching for scale-only conversions
  - Unit multiplication/division caching
  - `fold_scale()` result caching on `UnitProduct`
- Performance benchmarks: `make benchmark`, `make benchmark-pint`
- Documentation: `docs/guides/numpy-arrays.md`, `docs/guides/pandas-integration.md`, `docs/guides/polars-integration.md`
- Example notebook: `examples/scientific_computing.ipynb`

### Changed

- `Unit.__call__` and `UnitProduct.__call__` return `NumberArray` when given list or ndarray input

## [0.9.4] - 2026-02-28

### Changed

- MCP subpackage extracted to [ucon-tools](https://github.com/withtwoemms/ucon-tools) (#212)
  - Install MCP server via `pip install ucon-tools[mcp]`
  - Core ucon package no longer has MCP dependencies
  - Namespace package support via `pkgutil.extend_path()` enables coexistence

### Removed

- `ucon.mcp` subpackage (moved to ucon-tools)
- `ucon-mcp` CLI entry point (now in ucon-tools)
- `mcp` optional dependency
- MCP documentation (moved to ucon-tools, sourced via submodule)

## [0.9.3] - 2026-02-26

### Added

- Natural units support with `ConstantBoundBasisTransform` (#206)
  - `NATURAL` basis where c = ℏ = k_B = 1 (all quantities reduce to powers of energy)
  - `SI_TO_NATURAL` transform maps SI dimensions to natural units (e.g., velocity → dimensionless)
  - `NATURAL_TO_SI` inverse transform with constant bindings for reconstruction
  - `ConstantBinding` records relationships between dimensions via physical constants
  - `LossyProjection` exception for dimensions without natural unit representation (e.g., current)
  - `allow_projection=True` option to drop unrepresentable dimensions
- Example demos for alternative unit systems (`examples/basis/`)
  - `natural_units_demo.py` — particle physics natural units
  - `geometrized_units_demo.py` — general relativity units (c = G = 1)
  - `elemental_units_demo.py` — custom "elemental" basis
- Natural units guide in `docs/guides/natural-units.md`
- Natural units section in API reference `docs/reference/api.md`
- Custom constants documentation in README and API reference
- Comprehensive test suite for natural units (`tests/ucon/test_natural_units.py`)

### Fixed

- MCP session state persistence across tool calls (#209)
  - Custom units defined via `define_unit()` are now resolvable in subsequent `define_conversion()` calls
  - Replaced `ContextVar`-based isolation (per-task) with lifespan context (per-session)
  - Added `SessionState` protocol and `DefaultSessionState` for injectable session management
  - All session-dependent tools now use FastMCP `Context` injection
- MCP session unit safety and visibility improvements (#209)
  - `define_unit()` now rejects duplicate unit names (prevents silent edge destruction)
  - `define_unit()` now rejects alias collisions (prevents silent overwrites and cross-dimension corruption)
  - `check_dimensions()` now sees session-defined units
  - `list_units()` now includes session-defined units
  - `compute()` correctly resolves session-defined units in denominators with numeric prefixes

## [0.9.2] - 2026-02-25

### Added

- MCP tools for physical constants (#204)
  - `list_constants(category)` lists available constants filtered by category
    - Categories: `"exact"` (7), `"derived"` (3), `"measured"` (7), `"session"`, `"all"`
  - `define_constant(symbol, name, value, unit, uncertainty, source)` creates session constants
  - Session constants persist until `reset_session()` is called
- `all_constants()` function to enumerate built-in constants
- `get_constant_by_symbol()` function for constant lookup by symbol or alias
- `Constant.category` field classifying constants as `"exact"`, `"derived"`, `"measured"`, or `"session"`
- MCP tools reference documentation for constants in `docs/reference/mcp-tools.md`
- Physical constants section in API reference `docs/reference/api.md`

### Changed

- `reset_session()` now clears session constants in addition to custom units and conversions

## [0.9.1] - 2026-02-25

### Added

- pH unit with concentration dimension for mol/L ↔ pH conversions (#204)
  - `(units.mole / units.liter)(1e-7).to(units.pH)` returns `<7.0 pH>`
  - `units.pH(7.0).to(units.mole / units.liter)` returns `<1e-07 mol/L>`
  - Follows established pattern: pH has concentration dimension (like dBm has POWER)
- Logarithmic units documentation in `docs/reference/units-and-dimensions.md`
- `examples/units/logarithmic.py` demonstration module

## [0.9.0] - 2026-02-25

### Added

- `Constant` class for physical constants with CODATA uncertainties
- SI defining constants (exact): `c`, `h`, `e`, `k_B`, `N_A`, `K_cd`, `ΔνCs`
- Derived constants (exact): `ℏ` (hbar), `R` (molar gas), `σ` (Stefan-Boltzmann)
- Measured constants: `G`, `α`, `m_e`, `m_p`, `m_n`, `ε₀`, `μ₀`
- Unicode aliases: `c`, `h`, `ℏ`, `k_B`, `N_A`, `G`, `α`, `ε₀`, `μ₀`, `mₑ`, `mₚ`, `mₙ`
- ASCII aliases: `hbar`, `alpha`, `epsilon_0`, `mu_0`, `m_e`, `m_p`, `m_n`
- `Constant` arithmetic returns `Number` with uncertainty propagation
- `constants` module exported from `ucon`

## [0.8.5] - 2026-02-25

### Added

- `parse()` function for parsing human-readable quantity strings into `Number` objects
  - Basic quantities: `parse("60 mi/h")` returns `Number(60, mile/hour)`
  - Scientific notation: `parse("1.5e3 m")` returns `Number(1500, meter)`
  - Uncertainty with `±`: `parse("1.234 ± 0.005 m")` returns `Number` with uncertainty
  - Uncertainty with `+/-`: `parse("1.234 +/- 0.005 m")` (ASCII alternative)
  - Parenthetical uncertainty: `parse("1.234(5) m")` means `1.234 ± 0.005`
  - Pure numbers: `parse("100")` returns dimensionless `Number`

### Removed

- `setup.py` (redundant; `pyproject.toml` is the single source of truth)

## [0.8.4] - 2026-02-25

### Added

- `using_basis()` context manager for thread-safe scoped basis override
- `using_basis_graph()` context manager for thread-safe scoped BasisGraph override
- `get_default_basis()` accessor returning context-local basis or SI fallback
- `get_basis_graph()` accessor returning context-local or standard BasisGraph
- `set_default_basis_graph()` for module-level BasisGraph replacement
- `reset_default_basis_graph()` to restore standard BasisGraph on next access
- `Dimension.from_components()` and `Dimension.pseudo()` now respect context basis

## [0.8.3] - 2026-02-25

### Added

- Auto-generated `dimension.pyi` stubs for IDE code completion (`make stubs`)
- `Unit.is_compatible(other, basis_graph)` method for checking conversion compatibility
- `Unit.basis` property exposing the unit's dimensional basis
- `convert()` validates dimensional compatibility via `BasisGraph`
- `ConversionGraph.connect_systems()` for bulk cross-basis edge registration
- `ConversionGraph.list_rebased_units()` for introspection
- Dual-Graph Architecture documentation (`docs/architecture/dual-graph-architecture.md`)
- Cross-basis conversion guide in Custom Units & Graphs
- Basis System section in API reference
- CI: merge gate job, concurrency control, dependency caching, docs build check
- CI: CHANGELOG entry required for all PRs
- CHANGELOG with full version history
- Automated GitHub Releases from CHANGELOG on tag push
- Tests for Pydantic dimension constraints and constrained_number factory

### Changed

- `RebasedUnit` now uses `ucon.basis.BasisTransform` (unified implementation)
- Removed old `BasisTransform` from `ucon/core.py`
- Removed `NewBasisTransform` alias from exports
- Updated ConversionGraph internals documentation with BasisGraph integration
- Updated API reference with cross-basis conversion methods

## [0.8.2] - 2026-02-24

### Added

- Basis-aware Dimensions (#193)

## [0.8.1] - 2026-02-24

### Added

- BasisGraph and standard bases (#191)

## [0.8.0] - 2026-02-23

### Added

- Basis abstraction (#189)

## [0.7.7] - 2026-02-23

### Added

- MCP server documentation (#188)
- Incompatible Python versions skip MCP tests (#186)
- MCP formula tools (#185)
- Architecture docs (#182)

## [0.7.6] - 2026-02-20

### Added

- Public-facing documentation site (#168)
- Getting Started guides (#175)
- Reference docs and styling (#180)
- Units extensions support for MCP (#167)

### Fixed

- Residual scale factor bug (#178)

## [0.7.5] - 2026-02-13

### Added

- True generic support for Pydantic integration (#166)

## [0.7.4] - 2026-02-12

### Added

- UnitPackage for unit organization (#164)

## [0.7.3] - 2026-02-12

### Added

- Graph-local name resolution (#163)
- MCP "compute" tool (#158)

## [0.7.2] - 2026-02-10

### Added

- Dimension.count for counting dimensions (#157)

## [0.7.1] - 2026-02-10

### Added

- MCP error infrastructure for multi-step chains (#154)

## [0.7.0] - 2026-02-09

### Added

- MCP error suggestions (#152)

## [0.6.11] - 2026-02-08

### Added

- Dimension enforcement decorator (#150)

## [0.6.10] - 2026-02-08

### Added

- Type-safe generics (#149)

## [0.6.9] - 2026-02-08

### Changed

- Improved repr for derived Dimensions (#148)

## [0.6.8] - 2026-02-04

### Added

- Parser revamp (#144)

## [0.6.7] - 2026-02-04

### Changed

- Factor structure normalization (#143)

## [0.6.6] - 2026-02-04

### Added

- New chemical engineering units (#142)

## [0.6.5] - 2026-02-04

### Fixed

- Same unit ratio information loss (#138)

## [0.6.4] - 2026-02-04

### Fixed

- Cubic centimeter (cc) support (#136)

## [0.6.3] - 2026-02-04

### Fixed

- Microgram (mcg) recognition (#134)

## [0.6.2] - 2026-02-04

### Fixed

- Milli-inch disambiguation (#133)

## [0.6.1] - 2026-02-03

### Added

- Nines notation support (#127)

## [0.6.0] - 2026-02-03

### Added

- MCP server (#121)
- Pydantic integration (#117)

### Changed

- uv replaces nox for task running (#120)

## [0.5.2] - 2026-02-02

### Added

- Basis transforms and unit systems (#108, #109, #110, #111, #112, #113)

## [0.5.1] - 2026-02-01

### Added

- Uncertainty propagation (#106)

## [0.5.0] - 2026-02-01

### Added

- Dimensionless units (#104)

## [0.4.2] - 2026-01-30

### Added

- Number simplification (#95)

## [0.4.1] - 2026-01-30

### Added

- Information dimension (#96)

## [0.4.0] - 2026-01-30

### Added

- ConversionGraph and Maps (#90)
- Ergonomic unit conversion with `Number.to()` (#92)

## [0.3.5] - 2026-01-27

### Added

- UnitFactor and UnitProduct exports from main package (#88)

### Changed

- Unit and UnitProduct are now siblings (no inheritance) (#87)
- Unit combination refactor (#85)
- New license and copyright statements (#84)

## [0.3.4] - 2025-11-29

### Added

- Derived dimensions and composite units (#81)
- Scale multiplies Unit (#78)
- Unit provides Scale (#77)
- New package structure (#76)
- Dimension exponentiation (#73)
- Support for derived dimensions (#72)
- ucon.algebra module (#69)

## [0.3.3] - 2025-10-27

### Changed

- Number refactor (#61)

## [0.3.2] - 2025-10-24

### Added

- Scale refactor (#54)
- Mermaid diagram for architecture (#49)

### Changed

- CI simplification (#59, #57, #55)

## [0.3.1] - 2025-10-24

### Added

- Exponent refactor (#45)
- ROADMAP.md (#42)

### Changed

- Formalized Python version support (#39)
- CI workflow sequencing (#37)

## [0.3.0] - 2025-10-18

### Added

- Dimension abstraction (#32)
- Coverage report badge (#30)

### Changed

- File structure for multiple modules (#31)
- CI pipeline upgrades (#34)

## [0.2.2] - 2021-12-08

### Changed

- Maintenance release

## [0.2.1] - 2020-09-07

### Changed

- Maintenance release

## [0.2.0] - 2020-09-07

### Added

- Initial public API

## [0.1.1] - 2020-09-07

### Fixed

- Initial bug fixes

## [0.1.0] - 2020-09-07

### Added

- Initial alpha release

## [0.0.1] - 2020-09-05

### Added

- Project scaffolding

## [0.0.0] - 2020-08-08

### Added

- Initial commit

<!-- Links -->
[2.2.0]: https://github.com/withtwoemms/ucon/compare/2.1.7...2.2.0
[2.1.7]: https://github.com/withtwoemms/ucon/compare/2.1.6...2.1.7
[2.1.6]: https://github.com/withtwoemms/ucon/compare/2.1.5...2.1.6
[2.1.5]: https://github.com/withtwoemms/ucon/compare/2.1.4...2.1.5
[2.1.4]: https://github.com/withtwoemms/ucon/compare/2.1.3...2.1.4
[2.1.3]: https://github.com/withtwoemms/ucon/compare/2.1.2...2.1.3
[2.1.2]: https://github.com/withtwoemms/ucon/compare/2.1.1...2.1.2
[2.1.1]: https://github.com/withtwoemms/ucon/compare/2.1.0...2.1.1
[2.1.0]: https://github.com/withtwoemms/ucon/compare/2.0.1...2.1.0
[2.0.1]: https://github.com/withtwoemms/ucon/compare/2.0.0...2.0.1
[2.0.0]: https://github.com/withtwoemms/ucon/compare/1.12.0...2.0.0
[1.12.0]: https://github.com/withtwoemms/ucon/compare/1.11.0...1.12.0
[1.11.0]: https://github.com/withtwoemms/ucon/compare/1.10.0...1.11.0
[1.10.0]: https://github.com/withtwoemms/ucon/compare/1.9.2...1.10.0
[1.9.2]: https://github.com/withtwoemms/ucon/compare/1.9.1...1.9.2
[1.9.1]: https://github.com/withtwoemms/ucon/compare/1.9.0...1.9.1
[1.9.0]: https://github.com/withtwoemms/ucon/compare/1.8.3...1.9.0
[1.8.3]: https://github.com/withtwoemms/ucon/compare/1.8.2...1.8.3
[1.8.2]: https://github.com/withtwoemms/ucon/compare/1.8.1...1.8.2
[1.8.1]: https://github.com/withtwoemms/ucon/compare/1.8.0...1.8.1
[1.8.0]: https://github.com/withtwoemms/ucon/compare/1.7.0...1.8.0
[1.7.0]: https://github.com/withtwoemms/ucon/compare/1.6.6...1.7.0
[1.6.6]: https://github.com/withtwoemms/ucon/compare/1.6.5...1.6.6
[1.6.5]: https://github.com/withtwoemms/ucon/compare/1.6.4...1.6.5
[1.6.4]: https://github.com/withtwoemms/ucon/compare/1.6.3...1.6.4
[1.6.3]: https://github.com/withtwoemms/ucon/compare/1.6.2...1.6.3
[1.6.2]: https://github.com/withtwoemms/ucon/compare/1.6.1...1.6.2
[1.6.1]: https://github.com/withtwoemms/ucon/compare/1.6.0...1.6.1
[1.6.0]: https://github.com/withtwoemms/ucon/compare/1.5.0...1.6.0
[1.5.0]: https://github.com/withtwoemms/ucon/compare/1.4.0...1.5.0
[1.4.0]: https://github.com/withtwoemms/ucon/compare/1.3.1...1.4.0
[1.3.1]: https://github.com/withtwoemms/ucon/compare/1.3.0...1.3.1
[1.3.0]: https://github.com/withtwoemms/ucon/compare/1.2.0...1.3.0
[1.2.0]: https://github.com/withtwoemms/ucon/compare/1.1.2...1.2.0
[1.1.2]: https://github.com/withtwoemms/ucon/compare/1.1.1...1.1.2
[1.1.1]: https://github.com/withtwoemms/ucon/compare/1.1.0...1.1.1
[1.1.0]: https://github.com/withtwoemms/ucon/compare/1.0.0...1.1.0
[1.0.0]: https://github.com/withtwoemms/ucon/compare/0.11.0...1.0.0
[0.11.0]: https://github.com/withtwoemms/ucon/compare/0.10.1...0.11.0
[0.10.1]: https://github.com/withtwoemms/ucon/compare/0.10.0...0.10.1
[0.10.0]: https://github.com/withtwoemms/ucon/compare/0.9.4...0.10.0
[0.9.4]: https://github.com/withtwoemms/ucon/compare/0.9.3...0.9.4
[0.9.3]: https://github.com/withtwoemms/ucon/compare/0.9.2...0.9.3
[0.9.2]: https://github.com/withtwoemms/ucon/compare/0.9.1...0.9.2
[0.9.1]: https://github.com/withtwoemms/ucon/compare/0.9.0...0.9.1
[0.9.0]: https://github.com/withtwoemms/ucon/compare/0.8.5...0.9.0
[0.8.5]: https://github.com/withtwoemms/ucon/compare/0.8.4...0.8.5
[0.8.4]: https://github.com/withtwoemms/ucon/compare/0.8.3...0.8.4
[0.8.3]: https://github.com/withtwoemms/ucon/compare/0.8.2...0.8.3
[0.8.2]: https://github.com/withtwoemms/ucon/compare/0.8.1...0.8.2
[0.8.1]: https://github.com/withtwoemms/ucon/compare/0.8.0...0.8.1
[0.8.0]: https://github.com/withtwoemms/ucon/compare/0.7.7...0.8.0
[0.7.7]: https://github.com/withtwoemms/ucon/compare/0.7.6...0.7.7
[0.7.6]: https://github.com/withtwoemms/ucon/compare/0.7.5...0.7.6
[0.7.5]: https://github.com/withtwoemms/ucon/compare/0.7.4...0.7.5
[0.7.4]: https://github.com/withtwoemms/ucon/compare/0.7.3...0.7.4
[0.7.3]: https://github.com/withtwoemms/ucon/compare/0.7.2...0.7.3
[0.7.2]: https://github.com/withtwoemms/ucon/compare/0.7.1...0.7.2
[0.7.1]: https://github.com/withtwoemms/ucon/compare/0.7.0...0.7.1
[0.7.0]: https://github.com/withtwoemms/ucon/compare/0.6.11...0.7.0
[0.6.11]: https://github.com/withtwoemms/ucon/compare/0.6.10...0.6.11
[0.6.10]: https://github.com/withtwoemms/ucon/compare/0.6.9...0.6.10
[0.6.9]: https://github.com/withtwoemms/ucon/compare/0.6.8...0.6.9
[0.6.8]: https://github.com/withtwoemms/ucon/compare/0.6.7...0.6.8
[0.6.7]: https://github.com/withtwoemms/ucon/compare/0.6.6...0.6.7
[0.6.6]: https://github.com/withtwoemms/ucon/compare/0.6.5...0.6.6
[0.6.5]: https://github.com/withtwoemms/ucon/compare/0.6.4...0.6.5
[0.6.4]: https://github.com/withtwoemms/ucon/compare/0.6.3...0.6.4
[0.6.3]: https://github.com/withtwoemms/ucon/compare/0.6.2...0.6.3
[0.6.2]: https://github.com/withtwoemms/ucon/compare/0.6.1...0.6.2
[0.6.1]: https://github.com/withtwoemms/ucon/compare/0.6.0...0.6.1
[0.6.0]: https://github.com/withtwoemms/ucon/compare/0.5.2...0.6.0
[0.5.2]: https://github.com/withtwoemms/ucon/compare/0.5.1...0.5.2
[0.5.1]: https://github.com/withtwoemms/ucon/compare/0.5.0...0.5.1
[0.5.0]: https://github.com/withtwoemms/ucon/compare/0.4.2...0.5.0
[0.4.2]: https://github.com/withtwoemms/ucon/compare/0.4.1...0.4.2
[0.4.1]: https://github.com/withtwoemms/ucon/compare/0.4.0...0.4.1
[0.4.0]: https://github.com/withtwoemms/ucon/compare/0.3.5...0.4.0
[0.3.5]: https://github.com/withtwoemms/ucon/compare/0.3.4...0.3.5
[0.3.4]: https://github.com/withtwoemms/ucon/compare/0.3.3...0.3.4
[0.3.3]: https://github.com/withtwoemms/ucon/compare/0.3.2...0.3.3
[0.3.2]: https://github.com/withtwoemms/ucon/compare/0.3.1...0.3.2
[0.3.1]: https://github.com/withtwoemms/ucon/compare/0.3.0...0.3.1
[0.3.0]: https://github.com/withtwoemms/ucon/compare/0.2.2...0.3.0
[0.2.2]: https://github.com/withtwoemms/ucon/compare/0.2.1...0.2.2
[0.2.1]: https://github.com/withtwoemms/ucon/compare/0.2.0...0.2.1
[0.2.0]: https://github.com/withtwoemms/ucon/compare/0.1.1...0.2.0
[0.1.1]: https://github.com/withtwoemms/ucon/compare/0.1.0...0.1.1
[0.1.0]: https://github.com/withtwoemms/ucon/compare/0.0.1...0.1.0
[0.0.1]: https://github.com/withtwoemms/ucon/compare/0.0.0...0.0.1
[0.0.0]: https://github.com/withtwoemms/ucon/releases/tag/0.0.0
