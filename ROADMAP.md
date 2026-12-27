# ucon Roadmap

> *Major milestones from foundation through v2. `CHANGELOG.md` is the source of truth for incremental updates.*

---

## Vision

ucon is a dimensional analysis library for engineers building systems where unit handling is infrastructure, not just convenience.

**Target users:**

- Library authors embedding unit handling without global state
- Domain specialists defining dimensions that match their field
- Modern stack developers wanting first-class Pydantic, Polars, MCP support

---

## How This Document Relates to CHANGELOG

This roadmap tracks **major milestones** on the path to v2. For incremental updates — every patch and minor release, including bug fixes, new units, parser refinements, and small API additions — see `CHANGELOG.md`. The CHANGELOG is the source of truth; this roadmap exists only to surface the structural waypoints that connect releases into a coherent trajectory.

---

## Milestone Timeline

| Version | Milestone | Status |
|---------|-----------|--------|
| v0.x | Algebraic foundation: Unit/Scale separation, `UnitProduct`, `ConversionGraph`, dimension/basis abstraction, uncertainty propagation, MCP integration | Complete |
| v1.0.0 | API stability: semantic-versioning commitment, 2+ year LTS, ~215 units across 67+ dimensions, cross-dimensional contexts (spectroscopy, Boltzmann) | Complete |
| v1.2.0 | TOML round-trip `ConversionGraph` serialization | Complete |
| v1.3.0 | Graph-independent arithmetic via `BaseForm` decomposition | Complete |
| v1.4.0 | Basis isomorphisms: Atomic and Planck units as first-class bases | Complete |
| v1.5.0 | Conversion factor uncertainty (GUM propagation) | Complete |
| **v1.6.0** | **TOML takeover** — TOML as single source of truth (~1,250 lines of hand-written Python collapsed to a ~150-line loader) | Complete |
| v1.6.x | Cross-basis arithmetic completion: base-form conversion fallback, `@enforce_dimensions` coercion, transform-graph-aware `Vector` arithmetic | Complete |
| v1.7.0 | Basis subpackage layout: `types`/`vector` extraction, deferred-import reduction | Complete |
| **v1.8.0** | **`UnitSystem` value type, `ucon.basis.ops`, basis cycle break.** Introduces `ucon.system.UnitSystem` as a frozen value owning units, dimensions, conversions, basis, basis-graph, base-units, contexts, constants, and a per-instance `AlgebraCache`; renames the v1.7 `UnitSystem` to `BaseUnits` (PEP-562 alias retained with `PendingDeprecationWarning`); makes `Vector` strictly same-basis with explicit cross-basis helpers in `ucon.basis.ops` (`unify`, `multiply_via`, `divide_via`); routes `Dimension` algebra through the active system's `AlgebraCache`; threads an optional `system=` kwarg onto `Number.to`, `parse`, `parse_unit`, `parse_dimension`, `enforce_dimensions`, and the compound-unit parser. Resolves the `vector → graph → transforms → vector` load-time cycle as a side effect. | Complete |
| **v1.9.0** | **Kind-of-Quantity (KOQ) preview surface.** Introduces `ucon.kinds` (sortal lattice with `Kind`, `KindLattice`, `JoinPolicy`) and `ucon.formulas` (`KindFormula`, `FormulaRegistry`, `AspectRule`) as opt-in data models for quantities that share a dimension but differ semantically (kinetic vs. potential energy; absorbed vs. equivalent dose). TOML loaders in `ucon.parsing` (`load_kinds_file`, `load_formulas_file`) make lattices and registries authorable from the same format that defines units. Not wired to `Number` — preview surface only. | Complete |
| v1.9.1 | **Aspect propagation.** Activates the `aspect_rules` field on `KindFormula`. Adds `ucon.aspects` subpackage with `AspectSet`, `AspectJoinPolicy`, and `join_aspects(a, b, policy)`. Adds `KindFormula.project_aspects` and `FormulaRegistry.apply(inputs)` returning `(formula, output_kind, output_aspects)`. Still callable-side; still not wired to `Number`. | Complete |
| v1.9.2 | **Lookup completeness.** Makes the registry consult declared structure that v1.9.0 indexes but does not act on: full `n!` permutation for commutative formulas with `n > 2`, ancestor-walk matching for formulas declared with `generalizes=True`, and opt-in dimension-only fallback. Adds `LookupResult` with `MatchKind` (EXACT/COMMUTATIVE/GENERALIZED/DIMENSIONAL) for diagnostic inspection. No new concepts — completeness pass on existing declarations. | Complete |
| v1.10.0 | **`Number.to()` routed through the active `UnitSystem`.** First step in retiring module-level global state: `UnitSystem` becomes the authority for unit resolution and graph lookup. Adds `UnitSystem.resolve_unit(name)` and top-level `active()` / `use()` exports. All v1.9.x call sites continue to work unchanged. | Complete |
| v1.11.0 | **Eager system initialization.** `ucon/__init__.py` pushes a `UnitSystem` onto the `_active` ContextVar at import time, so the active-system tier in `get_default_graph()` is always hit. The module-level `_default_graph` singleton becomes dead code; `set_default_graph`, `reset_default_graph`, and `UnitSystem.from_globals` are deprecated. | Complete |
| v1.12.0 | **Cycle-break completion — structural rather than runtime.** The `_active` ContextVar relocates to a true Layer-0 leaf (`ucon._active`) with zero intra-ucon imports; `AlgebraCache` moves to `ucon._algebra_cache`; the transitional `_resolve_unit_impl` dependency-injection scaffold and the `constants._constants_cache` cross-module attribute assignment both retire. A static AST audit (`test_no_cross_module_injection.py`) guards against future regressions. No public API change. | Complete |
| **v2.0.0** | **`UnitSystem` algebra, global retirement, and `Number.kind` wiring.** Closes the value-type loop: pure-function operations `extend` / `restrict` / `merge` / `with_*`, first-class relations `subsystem_of` / `compatible_with` / `diff` / `shared_units` / `shared_dimensions`, explicit cross-system value movement (`system.adopt`, `Bridge(A, B)` with `rename` + `basis_transform`), and retirement of the module-global registries (`_REGISTRY`, `_DIMENSION_ATTRS`, default `ConversionGraph`) in favour of the default `UnitSystem` value. Promotes the v1.9.x KOQ surface to first-class: `Number` accepts `kind=`, arithmetic dispatches through the active `FormulaRegistry`, and the `ActiveContext` substrate (single ContextVar payload bundling `system + formulas + kinds + strict`, extended `use(...)` with field-wise inheritance) makes scope explicit. `strict=True` by default raises `UnitDefinitionMismatch` on identity-mismatched source units. Removes the deprecated `UnitSystem` alias for `BaseUnits` and the `_DIM_*_CACHE` shims. Marshal-based graph cache. **Correcting this row’s figure:** it claimed ~15–25× import speedup. Measured on the repository’s own `make benchmark-pint` harness the cache is **3.5× median on graph load** (17.9 ms against 62.5 ms) and **1.4× on total `import ucon`** (153.7 ms against 212.0 ms). The same figure is corrected in `ucon/_cache.py`, which carried it verbatim. | Complete |
| v2.1.x | **Correctness train** — six per-issue patch releases (2.1.2–2.1.7) closing the 2026-09 audit: exact customary prefactors derived from statutory seeds, constant symbols in package edge factors, path resolution through composite edge endpoints, typed `DisjointKinds` refusals, idempotent kind re-add, exact SI `base_form`s for mechanical CGS units. Per-issue detail in [`CHANGELOG.md`](CHANGELOG.md). | Complete |
| **v2.2.0** | **Aspect stratum** — per [decisions/008](docs/internal/decisions/008-aspect-stratum.md): one `Aspect` type (peer of `Kind`), flat additive `Number.aspects`, family-wise resolution, carry rule, D3 namespacing; the never-exported flat `AspectSet` model is removed outright; pseudo-dimension deprecations begin (`PendingDeprecationWarning`). | Complete |
| v2.2.x | **Scale correctness train** — a second per-issue patch train, symmetrical with v2.1.x, closing the ψ (scale) defects [ADR 009](docs/internal/decisions/009-turnstile.md) predicted: additive operands converted before combining (2.2.1, #309), unnormalizable pairs refused rather than combined unscaled (2.2.2, #313). Interim by construction — see *Where the chart defects land*. | Complete |
| v2.3.0 | **Stratum wiring and invariant enforcement** — the three routes by which the kind stratum can be bypassed, closed; the invariants that were allowlists, enforced. Shipped: `[[contexts]]` (#316 ✓), `default_kind` (#306 ✓), `contingent` + its TOML key (#320 ✓), the arrival rule **with its refusing clause** (#322 ✓), unit-declared kinds join `None` permissively (#326 ✓), `PolynomialMap` with domain-restricted branch inverses (#332 ✓), six degeneracy-cluster `default_kind`s (#328 ✓), `rankine`'s `base_form` (#339 ✓), `var` completing the W/VA/var cluster (#345 ✓), the comparison protocol's deliverable half — ordering, explicit `__ne__`, the reflected operators, and `==` consulting the aspect stratum (#353 ✓, partial), scalar `*`/`/` gated on level-vs-gain, `BaseForm` validated to its own documented invariants, and `_set_base_form` guarded so the 2.2.2 proxy is sound by construction rather than by a four-name list (#340 ✓). `==` and `/` consult the kind stratum, so `gray(1) == sievert(1)` stops answering `True` and `Gy / Sv` stops cancelling to `1.0` where `.to()` and `+` refuse (#352 ✓), formula collisions refused at registration, one rule covering `*` and `/` together (#347 ✓). **Not in this release:** `__hash__`, the remaining half of #353 — blocked rather than deferred, since `Number` is a mutable dataclass and the hash waits on freezing it (#362, 3.0.0). **Re-scoped 2026-10-18:** the declared `Unit.chart` field is withdrawn ([decisions/010 §Amendment](docs/internal/decisions/010-chart-nomenclature.md#amendment-2026-10-18)) and the *catalog* half of the KOQ floor splits across v2.4.0 and v3.1.0 by whether it needs the dimensionless fiber before or after 3.0.0 reshapes it. Everything retained here is independent of that fiber. *UnitSafe: low directly; it closes the bypass routes the floor's refusals rely on.* | Complete |
| v2.4.0 | **Unity, the dimensionless fold, and the pre-retirement KOQ floor** — the v2.3.1 and v2.4.0 rows shipped together and are merged here; see CHANGELOG 2.4.0. Canonical `one` resolving from `"1"`, `"dimensionless"` and `"unitless"` (#307); `UnitProduct` keeps a dimension-one unit that names a quantity and folds only the unity (#318); division dispatches kinds through its own table, with the operation part of a formula's identity (#381, widening #347's guard). **The KOQ floor arrived by a different route than planned:** #342/#343 needed a claim at the conversion boundary, not `default_kind` on product signatures — `Number.to(..., kind=)` and `Number.to(..., aspect=)` (#373), gated on implication rather than on the join `+` applies (#376). Clusters closed: torque/energy 8/8 (#342 ✓), pressure/stress/energy-density 6/6 (#343 ✓), plus six of the twenty unclustered `koq_mismatch` must-fails — surface power density, clearance vs blood flow, hydraulic head vs distance, weight basis and administration route. Angle kinds declared and carried (#348, #344). First aspect families in the catalog, and the graph cache taught to carry the aspect forest. **Not in this release:** `angular_velocity` and the first deprecation rung, both carried to v2.5.0; the `Scale` correctness work, carried to v2.4.2. *UnitSafe: high — 12 of the 14 KOQ-floor must-fails are reachable, and the `ea` residue is gone from every multiply step.* | Complete |
| v2.4.1 | **`UnitProduct` identity includes the residual scale** — `__eq__` compared only `factors`, so two products differing solely in `canonical_scale` were equal and hashed equal while yielding magnitudes 100× apart, breaking the hash contract (#388). Invariant 4d permits a non-unity residual exactly when `factors` is empty, which is the case identity missed; a product carrying one no longer equals a bare `Unit`. The invariant list is corrected in place — #318 left 4a asserting "no dimensionless factor survives" and narrowed 5 without saying so, both stating the pre-#318 contract. **Correcting this row's earlier claim that the defect is reachable from ordinary code: measured, it is not.** No catalog unit carries a non-unity residual and none of 40,000 pairwise quotients produces one — cross-scale factors survive separately under invariant 6, so `mcg/kg` leaves its ratio in `fold_scale()`. Only a caller-supplied constructor seed sets the field, which is #387. The release therefore closes a hazard on a field nothing reachable populates. *UnitSafe: none.* | Complete |
| v2.4.2 | **`Scale` calculates exactly** — `Scale × Scale`, `Scale / Scale` and `Scale ** n` computed the exact exponent and then discarded it when no named prefix matched, falling through to `Scale.nearest()`: **244 of 522 single-base operations returned a wrong scale** — `kilo × deca` as `kilo`, `centi × centi` as `milli`, and, where `nearest` clamps at the table's ends, `femto × femto` as `femto`, off by 10¹⁵. Naming cannot close it: a finite set of powers is never closed under multiplication, and adding the full SI set *raises* the unnamed count from 208 to 528. So the conventional prefixes became a **registry over `Exponent`** (#390 ✓) — `Scale.of(base, power)` returns the named member when one exists and an interned unnamed member otherwise, whose `.name` renders `10^-4` the way `Dimension` renders `derived(mass/time^3)`. Unnamed members are built the way `enum.Flag` builds composites, so `isinstance` holds, iteration still yields only the 21 conventional prefixes — leaving `nearest()`, `all()` and the parser's shorthand map untouched — and `Scale.kilo` keeps its identity; verified identical on 3.7 through 3.14. **522/522 single-base operations exact, zero regressions.** Cross-base operands keep `nearest()`, since no exact power exists in either base. The cache's scale wire form became `(base, power)` with `_CACHE_SCHEMA` 4 → 5, replacing a `Scale[name]` read whose two `KeyError` fallbacks returned `Scale.one` — a stored scale read back as a silent 1.0. **Consequence for v2.5.0:** [ADR 013 §2's](docs/internal/decisions/013-the-vector-is-the-only-carrier.md#amendment-2026-11-22) "one member is added" for `basis_point` is withdrawn — 10⁻⁴ is now exactly representable, so that row's `Scale` work is naming, not member addition. *UnitSafe: none — `Number` arithmetic routes through `UnitProduct`, which does not fold scales, so no benchmark path is affected.* | Complete |
| v2.4.3 | **Deprecation rung one — the linear ratio units warn** — `fraction`, `percent`, `permille`, `basis_point`, `ppm` and `ppb` emit `PendingDeprecationWarning` at `Number` construction, each citing its removal version and its replacement scale (#393 ✓): `Scale.one`, `Scale.centi`, `Scale.milli`, `Scale.of(10, -4)`, `Scale.micro`, `Scale.nano`. `basis_point`'s target became expressible only in v2.4.2 — before exact `Scale` powers 10⁻⁴ had no representation, which is why [ADR 013 §2](docs/internal/decisions/013-the-vector-is-the-only-carrier.md#amendment-2026-11-22) called for a new member and why its amendment withdraws that. The warning fires at **construction** rather than on attribute access, because `ucon.units` injects its units into the module dict at import, so a module `__getattr__` never fires for them; construction also catches a unit however it was obtained — attribute, alias or parsed string — and catches one hiding as a factor of a product, so `kg·%` warns too. This is the rung v2.5.0's row anticipated riding a 2.4.x: the ladder wants rung one to precede rung two by a release, so landing it here opens the warning window that would have collapsed had both rungs landed together. **Not in this rung:** the count units (`each`, `flop`, `op`, `instruction`, `cycle`, `request`, `event`) and the logarithmic ratios (`bel`, `decibel`, `neper`, `nines`) — their migration targets are kinds on unity and the transform stratum, which land at v3.2.0, and a warning that cannot name a path a caller can take is noise. *UnitSafe: none — nothing changes behaviourally and `PendingDeprecationWarning` is silent under Python's default filters; `import ucon` emits nothing.* | Complete |
| v2.4.4 | **`simplify()` accumulates exponents** — rebasing every factor to `Scale.one` makes two factors of the same unit at different scales the same `UnitFactor` key, and the write assigned rather than accumulated, so whichever factor was visited last stood in for the sum (#399 ✓): `1 kWh/MWh` simplified to `<0.001 1/Wh>` instead of `<0.001>`, and `1 kWh·J/MWh` to `<0.001 J/Wh>` instead of `<0.001 J>`. **Wider than the issue describes:** collisions that sum rather than cancel were wrong too — `kWh·MWh` folded to `Wh` where the exponents sum to `Wh²`. The quantity was never affected, since `fold_scale()` is computed over the original factors before the rebasing loop runs, so the corruption was carried entirely by the unit — and through it the dimension, which turned `Dimension(none)` into `Dimension(derived(time^2/length^2*mass))` and then refused addition against the very value it came from. `to_base()` already accumulated over the same normalization, so `simplify()` was the lone outlier. **Splitting this out of #321 was load-bearing:** [ADR 013](docs/internal/decisions/013-the-vector-is-the-only-carrier.md) (Proposed) dispositions #321 as closed without fix at v3.0.0 — tags retired rather than taught to compose — and bundled, this fix would have been closed along with it, though it is dimension-agnostic and outlives the tags entirely. *UnitSafe: none — `simplify()` has no callers inside the package; it is a caller-invoked leaf.* | Complete |
| v2.4.5 | **Rendered-name collisions and two inexact prefactors** — two externally reported defects, both wider than reported. **#395 ✓:** `ConversionGraph._convert_products` resolved a `UnitProduct` to an atomic `Unit` by the string it *renders as*, whenever `as_unit()` returned `None` — true of every single-factor product carrying a non-unity scale. That rendering is a scale prefix joined to a symbol, so it can name an unrelated catalog unit: nano·mile renders `nmi` and `nmi` names the nautical mile; femto·metric_ton renders `ft` and `ft` names the foot. **Two of the four call sites sat *inside* the `src.dimension != dst.dimension` branch, as the escape taken before raising**, so the substitution bypassed `DimensionMismatch` itself — 1 femto·metric_ton (mass) to foot (length) returned `<1.0 ft>`, the value unchanged wearing the target's name, because the substituted source and the destination had become the same unit and the conversion collapsed to an identity. Sweeping the 22 spellings where a scaled product's rendering collides with a catalog unit: **17 admitted a cross-dimension conversion and none refused.** The reported case is the subtler half — nano·mile and nautical_mile are both lengths, so the dimension check never fires and no gate could have caught it, and `1 nmi → m` returned `1852.0` instead of `1.609344e-06`. Resolution by rendered name is now restricted to multi-factor products, which is the case it was added for (`Pa·s` parses to two factors and names the registered `pascal_second`); a single-factor product already carries its base unit and its scale, so it converts structurally and never needs a name. `kg`, `kgf` and `klbf` — the three spellings whose two readings denote the same quantity — are untouched, because the fix keys on factor count rather than on the collision. Also removes `n` from `mole`'s aliases: a single letter in the alias table sits inside the prefix grammar's path, which made `kn` kilo·mole rather than the knot and `fn` femto·mole rather than the fortnight. **#397 ✓:** `horsepower` shipped `745.7` W where 550 ft·lbf/s over the catalog's own exact `foot` (`0.3048`) and `pound_force` (`4.4482216152605`) is `745.6998715822702`, and `troy_ounce` shipped `0.031103500000000003` kg where 480 of the catalog's own exact `grain` (`6.479891e-05`) is `0.0311034768` — so the catalog contradicted itself rather than merely rounding. The `horsepower → watt` and `gram → troy_ounce` edges carried the same errors and are the paths `Number.to` actually takes; correcting the `base_form` alone left `1 hp → W` still answering `745.7`. `tests/ucon/test_customary_prefactors.py` — the guard the v2.1.x train created for this class — now derives both from the statutory seeds already in it, and its edge audit gains `gram` and `watt` as anchors, which surfaced no further drift. **Not closed here:** `nmi` still *parses* as nano·mile. That half is parser precedence settled in catalog data rather than in the conversion graph — measured, flipping a unit's `scalable` flag redirects the spelling with no resolver change, because exact match already precedes the `NonScalableError` raise — and it has no issue filed. #396 (uncertainty of `x * x` against `x ** 2`) is a documentation disposition carrying no code and is unaddressed. *UnitSafe: unmeasured — 17 cross-dimension admits became refusals, but whether any benchmark problem reaches a scaled product's rendered name was not checked.* | Complete |
| v2.4.6 | **Performance patch — the caching omissions, closed** — **the array path needed no work**, and still does not: at N=10⁶ `NumberArray.to` runs within **1.12×** of a bare numpy multiply (1638.7 µs against 1462.6 µs) and array construction is O(1) at 0.7–0.9 µs whatever N is, because `NumberArray.__init__` is `_np.asarray` plus a unit reference where pint pays ~10 µs. The deficits were on the scalar and resolution paths, and all of them were caching omissions with precedent already in the repo. **Delivered:** unit resolution is memoized per `UnitSystem` (#410) — `parse_unit` re-parsed the same string on every call and now consults a `ResolutionCache` beside `_algebra_cache`; `UnitProduct` memoizes `shorthand` and `__hash__` on the instance (#411), both pure functions of `factors` and `canonical_scale`, which only `__init__` writes; `UnitFactor.__eq__` and `Unit.__eq__` decide with the cheap comparison first (#423); all three equalities short-circuit on identity (#425), which is sound because every compared field is itself reflexive and none is NaN-like; and `make benchmark-regression` (#428) is the harness that measured them, so the next release does not re-derive its own. **Measured release-wide** by that harness — `BENCH_REF=2.4.5`, one process per case, best-of-5, each row judged against its own repeat noise: resolution **5.58×** (`ft`), **18.21×** (`km`), **70.37×** (`m/s`), **258.33×** (`kg*m/s^2`) and **85.81×** through `UnitSystem.resolve_unit`; compound conversion **1.62×** (21.31 → 13.16 µs); conversion from a string **1.70×** (11.86 → 6.99); scale-only conversion **1.31×**; and underneath them `shorthand` **40.05×**, same-object `Unit` equality **21.31×**, `UnitProduct.__hash__` **6.51×**, structural `UnitProduct` equality **2.75×**. The primitives moved further than the conversions they feed, because a conversion touches each only a handful of times — which is the argument for keeping them as named cases rather than inferring them from conversion rows. **Two bounds the headline must carry.** `resolve.cold-compound`, which drops the memo per call, is **1.01×**: the parser was never slow (cold-to-cold it was 1.16× from pint), so the release stopped ucon parsing twice rather than making it parse faster. And `convert.scalar` is **0.98×** with `convert.cross-dimension` at **0.99×** — a conversion between two already-resolved units costs what it cost at 2.4.5. That path was #409's, and **#409 was measured and declined**: the comparison fixes alone took `m → km` from 10.918 to 7.526 µs (**1.45×**) with no new state, against a projected plan-memo ceiling that kept falling (3.94× → 2.98× → 3.04×) as it was measured properly, so it moved to v2.5.0 with its design recorded on the issue rather than shipping an invalidation surface for the remainder. **Correcting this row's own earlier figures:** #410's memo hit was projected at **0.038 µs** and lands at **0.46–0.52 µs**, because the projection priced the dict lookup alone and not `parse_unit`'s call frame plus two ContextVar reads — the accessors are inlined and that is what remains; against pint's own memo that is ~**11–12×** ahead rather than the projected 119×. #411 was projected at 1.53× on a compound conversion and delivered **1.806×**. **Follow-on:** resolution now returns shared objects, which makes `UnitProduct.factors` immutability load-bearing rather than hygienic (#421, v3.0.0). *UnitSafe: none — no problem's answer changes.* | Awaiting tag |
| v2.5.0 | **Deprecation rungs and `Scale` members** — **received from v2.4.6:** `Number.to` re-derives its dispatch decision on every call (#409), which that release measured and declined; the design is on the issue — host the memo on the `Graph` so graph identity is its address rather than part of its key, key on `(src, dst, strict)` with the strict-scope test written first, hold the conversion license rather than the arrival kind. **carried from v2.4.0:** the `angular_velocity` kind (#344, #348 — insurance for the retirement; `rad/s → Hz` already refuses on base-form signatures, so no must-fail is exposed meanwhile) and the first deprecation rung (`PendingDeprecationWarning`) — **which shipped at v2.4.3 (#393 ✓)**, taking the 2.4.x this row hoped for, so the warning window the ladder wants is open. **This row carries two rungs over different cohorts**, because only six units entered the ladder at v2.4.3. **Rung two ([#404](https://github.com/withtwoemms/ucon/issues/404)):** `DeprecationWarning` on the six linear-ratio units — `fraction`, `percent`, `permille`, `basis_point`, `ppm`, `ppb` (→ `Scale` on unity). **Rung one ([#405](https://github.com/withtwoemms/ucon/issues/405)):** `PendingDeprecationWarning` on three cohorts v2.4.3 held out — the logarithmic ratio units (→ the logarithmic chart), the pseudo-dimension tags (→ the count signature) and the count units. Those three cannot skip a rung, so they reach `DeprecationWarning` at v2.7.0, which is what that row already anticipates. Mechanism for both is `Number.__post_init__` rather than module `__getattr__` (precedent: `constants.py`), since `ucon.units` injects its units into the module dict at import. **Newly eligible: the count units** (`each`, `flop`, `op`, `instruction`, `cycle`, `request`, `event`). v2.4.3 held them out of rung one because their migration target was kinds on unity at v3.2.0 and "a warning that cannot name a path a caller can take is noise" — [ADR 014](docs/internal/decisions/014-counting-is-not-measuring.md) §4 (Accepted 2026-12-24) makes `each` a **count label** landing at v3.0.0, so the path exists a full major sooner and the warning can now name it. This is 014's only effect on this release. `Scale` gains the ten absent SI prefixes ([#406](https://github.com/withtwoemms/ucon/issues/406)) — `quetta`, `ronna`, `yotta`, `zetta`, `exa`, `atto`, `zepto`, `yocto`, `ronto`, `quecto` — as *names over powers already representable* since v2.4.2. **No 10⁻⁴ member is added:** `Scale.of(10, -4)` is exact and renders `10^-4` (#390), and `‱` is a symbol this project would be coining rather than representing. **Scales on unity are dropped in rendering ([#407](https://github.com/withtwoemms/ucon/issues/407)) — re-measured 2026-12-24, and not where this row said.** The bare factor renders correctly (`Number(50.0, UnitFactor(one, Scale.of(10, -4)))` is `<50.0 10^-4>`); the scale is lost one layer up, in `UnitProduct`, and **named prefixes are affected identically** — centi, milli, micro and `10^-4` on unity all render `<50.0>` while `to_base()` returns `0.5`, `0.05`, `5e-05` and `0.005`. So this is not a table of symbols for unnamed scales, and #390's `10^-4` rendering is not the gap; it is one renderer discarding a factor whose unit shorthand is empty. Arithmetic produces `UnitProduct`, so the broken path is the one callers reach. *UnitSafe: low — two problems answer `%`/`ppm`.* | Planned |
| v2.6.0 | **Native currency as a basis component** (#292) — **Review opened 2026-11-20, resolved 2026-12-13 ([#292](https://github.com/withtwoemms/ucon/issues/292)):** the basis-component design rested on currency needing a guard that holds with no kind lattice installed, and the review proposed that #383 had made that guard structural — that base-form signatures carry the currency symbol, so `USD/yr + EUR/yr` already refuses. **Measured, the opposite holds:** with no `base_form` the pair refuses for the generic missing-`base_form` reason any unrelated units get, and *supplying* the self-referential `base_form` the design calls for makes the addition **admit**, returning `<2.0 USD/yr>` — identically under `Dimension(none)` and `Dimension(count)`. This agrees with the *Over-refusals given base_forms* row below, which already counts that refusal among its 62 and lists `100 USD + 50 EUR` as one of them. So the guard is not structural, and the self-referential `base_form` and the denomination signature check are one change rather than two — the former is what breaks the guard the latter restores. **[ADR 014](docs/internal/decisions/014-counting-is-not-measuring.md) (Accepted 2026-12-24) then removed the basis-component design this row was built on:** currency is a count label, so `[bases.SI-currency]` with both embedding transforms, `resolve()` returning canonical `NONE` for any zero vector, `ContingentCollision`, star-topology validation and the slot-9 work all leave this row, and it stops being a 3.0.0 prerequisite. **What survives is the chart-stratum half** — self-referential `base_form` on currency units so cents work — plus #323 (a loaded package's basis graph reaches dimension arithmetic; `extend` included; append-only embeddings registered ambiently) and a loadable `fx` package, which 014 leaves as a context-edge concern untouched. The denomination signature check becomes **redundant** once count signatures land at v3.0.0 and should be built only if this release ships first. #292 is re-scoped to the surviving half; the kinds-plus-contexts route stays superseded. *UnitSafe: none — zero currency problems; may slip without touching the gate.* | Planned |
| v2.7.0 | **Last 2.x minor** — `DeprecationWarning` for anything that entered the ladder at v2.5.0; nothing new. | Planned |
| v3.0.0 | **Lean structural major** — the pseudo-dimension retirement per [decisions/013](docs/internal/decisions/013-the-vector-is-the-only-carrier.md): tags absorbed or dissolved, never deleted to `none`; **the metric basis narrows to seven** — `information` is demoted to a count label per [ADR 014](docs/internal/decisions/014-counting-is-not-measuring.md) §3, which retires the shim transform and makes the basis genuinely SI rather than SI-plus-one, so the rename this row once wanted is answered by the demotion rather than performed; `currency` and `count` become **count labels** in a pair-valued `Dimension` — not a slot-9 column and not kinds on unity; `nat` and `hartley` ship as count-part units with `base_form` prefactors `log₂e` and `log₂10`; `ratio` empties into `Scale`; `angle`/`solid_angle` are kinds on unity. The `%`/`ppm`/`bp` parser flip lands here with the unit retirement ([proposals/percent-on-unity](docs/internal/proposals/percent-on-unity.md)). `from_toml` upgrades 8-component packages to the seven-wide form in place — a **width change, not a relabel**, which is this release's largest migration; migration script; `FORMAT_VERSION` 2.0 carries the pair and must read the 8-wide form or v2.x data does not load. The 2.2.2 normalizability check is **kept** until v3.1.0. **Gated on v2.3.0's refusing clause and angle/frequency `default_kind`s** — without them `xdom-020` and the `angle/solid_angle` must-fail, which refuse today only by the tag, regress. Plus `Number` frozen, `Unit`/`UnitProduct` identity unification, deprecation removals. `Scale` over arbitrary integer bases is wanted here for `dozen`/`gross`/`score`/`ream` but is **not** required by ADR 014 — its membership rule is enumeration and asks nothing of `Scale` ([014 §7.3](docs/internal/decisions/014-counting-is-not-measuring.md)). | Planned |
| v3.1.0 | **The post-retirement KOQ floor** — the half that needs the merged fiber and could not be done sooner. `lumen.base_form = cd·sr`, unwritable while `steradian` is pseudo-dimensional because `BaseForm.factors` may reference only canonical base units and the BFS oracle skips pseudo-dimensional units (#346); the two log edges that target a quantity other than the one they chart — `nines` hiding `x ↦ 1 − x`, and `pH` as a level on `Dimension(concentration)` where ISO 80000-9 item 9-37 makes it dimension one (#341); the ten dimensionless kinds beyond the angle set, now that `Dimension(none)` and `Dimension(ratio)` are one fiber rather than two (#344); `sr = rad²` made representable, which needs both the tags gone and composing kinds (#348). *UnitSafe: moderate — catalog correctness more than score.* | Planned |
| v3.2.0 | **The Turnstile and the kind algebra** — per [decisions/009](docs/internal/decisions/009-turnstile.md): four-stratum arithmetic dispatch, derived point/displacement, cyclic/ordinal kind flags, lazy warrants via `explain()`. Plus [decisions/013](docs/internal/decisions/013-the-vector-is-the-only-carrier.md) §4: kinds compose — a normal-form `DerivedKind` (formula outputs expanded to their inputs; equality of normal forms; shortest registered name for display), anonymous factors for unkinded operands, cancellation to registered kinds, a `**` dispatch row, ⊤_d as the anonymous kind of its fiber; load-time confluence validation. Logarithmic-chart dispatch (`dBm + dB` admits, `dBm + dBm` refuses). Retires the normalizability check — which requires the arithmetic to route through the conversion graph, since `_canonical_magnitude` is contracted not to; dropping the check alone would corrupt magnitudes rather than free them. *UnitSafe: none as harnessed — `compute` does not run ucon arithmetic.* | Planned |
| *unsequenced* | **Array parity and quantity ergonomics** — `NumberArray` receives the kind and aspect strata (#297, #298) and routes `sum`/`mean`/`std` through them (barycenter mean on interval charts; `sum` of points refuses); `kelvin` declared as `celsius`'s displacement unit so `20 °C + 5 K → 25 °C`; `Number.__neg__`, `__abs__`, `__round__`/`quantize`, `Decimal` operands; opt-in `as_of` provenance aspect stamped by contingent contexts. The **only** row checked against 3.0.0 and found not to be a prerequisite: the benchmark's `compute` is a float path, so the array strata are unexercised either way. Left unsequenced rather than renumbered — where it lands is a product call. *UnitSafe: low.* | Unsequenced |

---

## Where the performance line lands

This section is v2.4.6's durable record. It rests on two assays with
different jobs, and they are not interchangeable:

- **Cross-library** figures come from `make benchmark-compare`, re-run
  2026-12-27 on Python 3.12.12 against pint 0.26.2, astropy 8.0.3 and
  numpy 2.4.2. It times every operation in one process, which is what
  makes a row's three cells comparable to each other — and what makes a
  cell incomparable to the same cell in another run. The pre-#410 assay
  of 2026-12-25/26 is kept below only where it is the finding that scoped
  the work.
- **ucon against ucon** comes from `make benchmark-regression`, which
  isolates each case in its own process and calibrates with a control. Its
  figures are the release's own; where the two disagree about a ucon
  number, this one is the measurement and the other is a row in a
  comparison.

Single machine either way, so read magnitudes rather than digits.

**Three-way, identical operations** — ucon / pint 0.26.2 / astropy 8.0.3,
one process, microseconds per call, 2026-12-27:

| operation | ucon | pint | astropy |
|---|---|---|---|
| construct from resolved unit | **1.084** | 6.136 | 4.949 |
| scalar convert (resolved units) | **5.624** | 25.316 | 11.575 |
| compound convert (resolved units) | 12.953 | 27.727 | **10.262** |
| resolve `ft` (warm repeat) | **0.448** | 3.555 | 2.588 |
| resolve `m/s` (warm repeat) | **1.138** | 12.827 | 77.176 |
| resolve `kg*m/s^2` (warm repeat) | **0.421** | 5.048 | 130.276 |
| scalar convert via string | **9.354** | 40.919 | 14.033 |
| array convert, N=10⁶ | 1638.685 | 1551.091 | **1534.133** |
| *raw numpy floor* | *1462.608* | | |

ucon now leads every row but two. astropy is **1.26×** ahead on compound
conversion between resolved units, and the array row is all three sitting
on numpy's floor — ucon within **1.12×** of a bare multiply. The
resolution rows reversed with #410: **11.27×** ahead of pint on `m/s`,
**11.99×** on `kg*m/s^2`, **7.94×** on `ft`, and **4.37×** on a
conversion handed a string.

**ucon against ucon, 2.4.5 to merged** — `make benchmark-regression
BENCH_REF=2.4.5`, one process per case, best-of-5, microseconds per call:

| case | 2.4.5 | merged | factor |
|---|---|---|---|
| `resolve.compound-deep` | 122.6585 | 0.4748 | **258.33×** |
| `resolve.scoped` | 39.7449 | 0.4632 | **85.81×** |
| `resolve.compound` | 36.4052 | 0.5174 | **70.37×** |
| `resolve.scaled` | 8.8990 | 0.4887 | **18.21×** |
| `resolve.plain` | 2.7042 | 0.4850 | **5.58×** |
| `resolve.cold-compound` | 125.8486 | 124.3889 | 1.01× |
| `convert.compound` | 21.3055 | 13.1634 | **1.62×** |
| `convert.string` | 11.8604 | 6.9889 | **1.70×** |
| `convert.scale-only` | 9.6532 | 7.3445 | **1.31×** |
| `convert.scalar` | 5.4658 | 5.5936 | 0.98× |
| `convert.cross-dimension` | 5.6164 | 5.6734 | 0.99× |
| `shorthand.product` | 5.4946 | 0.1372 | **40.05×** |
| `eq.unit-identical` | 2.4952 | 0.1171 | **21.31×** |
| `hash.product` | 1.4879 | 0.2287 | **6.51×** |
| `eq.product-twin` | 6.9719 | 2.5352 | **2.75×** |
| `eq.unit-distinct` | 0.4321 | 0.2780 | **1.55×** |
| `construct.number` | 1.2511 | 1.2179 | 1.03× |

The unbolded rows are the shape of the release as much as the bolded ones.
`resolve.cold-compound` says the parser is untouched — the release stopped
ucon parsing twice, it did not make ucon parse faster. `convert.scalar`
and `convert.cross-dimension` say a conversion between two already-resolved
units costs what it cost at 2.4.5; that path was #409's, and #409 was
declined.

**The lead is architectural, not a cache — and this corrects how the
v2.4.6 row reads.** pint already ships the cache #409 proposes:
`_get_conversion_factor` (`pint/facets/plain/registry.py:856`) memoizes
`(src, dst) → factor` in one of five `RegistryCache` tables, beside an
optional pickled disk cache. With that cache live, pint is still **4.50×**
behind ucon on the same scalar conversion (25.316 µs against 5.624, the
2026-12-27 run above; the 4.68× quoted here before came from the 2026-12-25
one, and cells are not comparable across runs). Ucon's margin comes from
`_convert_via_base_form` reducing any dimensionally-equivalent pair to
`LinearMap(src_pre / dst_pre)` — one division over prefactors computed at
catalog-build time and guarded by `make base-forms-check`. So #409 is
cleanup on a path ucon already wins — which is why it was declined and moved
to v2.5.0 — while #410 was the item that closed a real deficit and #411 the
one that closed the only conversion deficit, taking compound conversion from
2.3× behind astropy to 1.26× behind it.

Caching is table stakes across all three. astropy memoizes `_hash` and
`_decomposed_cache` as `cached_property` on unit objects but does **not**
memoize string parsing at all, which is why its resolution figures are the
worst of the three on compound expressions. pint memoizes `parse_units` in
one of five `RegistryCache` tables, and that memo was the single mechanism
beating ucon anywhere until #410 answered it — a ucon hit now returns a
built `UnitProduct` where pint's returns a `UnitsContainer` it must still
compose. The distinguishing choices are *what* each library precomputes
and *when*, not whether it caches.

**Array path** — m→ft, microseconds per call:

| N | ucon `NumberArray` | pint `Quantity` | raw numpy |
|---|---|---|---|
| 1,000 | 13.1 | 25.8 | 1.4 |
| 100,000 | 69.2 | 84.0 | 55.7 |
| 1,000,000 | 1382.9 | 1426.7 | 1252.5 |

At a million elements ucon is within **1.10×** of a bare multiply
(1382.9 against 1252.5), and the 2026-12-27 run puts it at 1.12×.
**Correcting this section and the v2.4.6 row, which both said 1.02× / "within
2%":** no measurement in either table supports that — the array table's own
figures divide to 1.10× and the earlier three-way table's to 1.08×. The
overhead is a constant, not a proportion, so it shrinks as N grows: 9.36× at
N=10³, 1.24× at N=10⁵, 1.10× at N=10⁶. `NumberArray.to` resolves one scalar
factor and applies `self._quantities * factor`, so the per-element cost is
numpy's; `make benchmark-pint` agrees independently (array creation 90–146×,
conversion 1.4–2.7×).

**Scalar path, as the omissions were found** — the 2026-12-25 assay, kept
because it is the finding that scoped #410 and not because it is current:

| operation | ucon | pint | |
|---|---|---|---|
| construct from a resolved unit | 1.03 | 4.54 | 4.4× ahead |
| convert m→ft | 4.90 | 36.51 | 7.5× ahead |
| convert, 20 distinct pairs | 5.97 | 24.33 | 4.1× ahead |
| parse 20 prefixed symbols | 7.40 | 3.30 | 2.2× behind |
| parse compound, warm | 49.5 | 4.4 | 11.3× behind |
| parse compound, cold | 173.6 | 150.1 | 1.16× behind |

Cold-to-cold the parsers converge, which is the finding that scoped #410:
ucon's parser was not slow, it just answered the same question twice. Only
the last row survives the release unchanged — `resolve.cold-compound`
measures it at 1.01× — which is the point: a memo was missing, not a
parser.

**What the shape means.** ucon is fast where units resolve once and numbers
flow through them, because `_convert_via_base_form` reduces any
dimensionally-equivalent pair to `LinearMap(src_pre / dst_pre)` — one
division over prefactors precomputed at build time and guarded by
`make base-forms-check`. Until v2.4.6 the sentence here ended *“it is not
fast at being handed strings repeatedly”*; #410 removed that clause, and
being handed the same string repeatedly is now the cheapest thing ucon
does. What the structure still does not buy is a *first* answer: the cold
parse is unchanged, and a program that resolves a thousand distinct
spellings once each pays the parser a thousand times. That is the claim
the catalog's structure supports, and it remains narrower than “faster”.

---

## Where the chart defects land

`Number.__add__` gates on dimension and never consults scale.
[ADR 009](docs/internal/decisions/009-turnstile.md) §2 diagnosed this before it
was reported from outside, recording the shipped behavior as
`1 rad + 180 deg → <181 rad>` and `1 Gy + 1 Sv → <2 Gy>`.

The Turnstile is the fix, and it rides after the 3.0.0 breaks. That is several
releases out, so the v2.2.x train converted silence into either a correct answer
or a loud refusal in the meantime. **The interim work is a waypoint, not the
destination** — some of what 2.2.2 refuses, 3.2.0 is meant to compute. Earlier
drafts of this table also described some of its refusals as *accidental*, to be
removed by re-keying the check. That is withdrawn: the refusals are correct and
the message is what misleads, so they are cleared by supplying the missing
`base_form`s, not by relaxing the gate. The two rows below record it.

| Step | Release | What changes |
|---|---|---|
| Ratio-chart operands converted before combining | 2.2.1 | `1 V - 1000 mV` returns `0 V`, not `-999 V` (#309) |
| Unnormalizable pairs refused, not combined unscaled | 2.2.2 | `1 K == 1 °C` raises instead of reporting `True` (#313) |
| Same-dimension KOQ pairs refuse in `.to()` | 2.3.0 → 2.4.0 → 3.1.0 | `1 Gy[absorbed_dose] → Sv` **refuses** instead of relabeling to `dose_equivalent`; likewise `N·m → J`, `W → VA`, `Bq → Hz`, `Pa → J/m³`, `rad → sr`. The arrival rule gains its refusing clause and every degeneracy cluster ships `default_kind`. 27 of UnitSafe's 62 KOQ must-fails convert freely today. |
| Refusal keys on a principled marker | **withdrawn** | The plan was for the `base_form is None` proxy to give way to a declared `Unit.chart`. It cannot: `_canonical_magnitude` is contracted not to consult any graph and falls back to the raw quantity, so admitting `50 % + 1 fraction` yields `51 %` where the answer is `150 %`, and `20 °R + 5 K` yields `25` where it is `16.111 K`. `base_form` is load-bearing for the *arithmetic*, not only for the meaningfulness check. The two predicates are independent and both stay: chart answers "is this meaningful?", `base_form` answers "is this computable without the graph?" |
| Unity folds; named dimensionless units persist | 2.3.1 | `10 kg × 50 % → 5 kg` (today `<500 g·%>`, unconvertible); `rad/s` and `request/s` keep their symbols; the `ea` residue on every multiply step disappears once the placeholder is `one` (#307, #318; [proposals/percent-on-unity](docs/internal/proposals/percent-on-unity.md)) |
| Angle stays a quantity of dimension one | 3.0.0 | SI Brochure §2.3.4 is right: `m·rad = m`, `rad/s` is T⁻¹. `plane_angle` and `solid_angle` are **kinds** on unity; `degree → radian` is an ordinary edge. The earlier plan to promote angle is withdrawn — it fails the independence test and would have made arc length a cross-dimension error. |
| Over-refusals given base_forms, not relaxed gates | 3.0.0 | **62** same-fiber pairs over **34** units refuse today only because a `base_form` is missing — not five, as earlier drafts said. They are *correct* refusals with a misleading message (see *Refusal keys on a principled marker*), so the fix is to supply the `base_form`, never to relax the gate: 27 units are non-SI-basis (#283), 21 pseudo-dimensional (ADR 013's retirement, 3.0.0), 1 is `rankine` (#339), 1 is the unnamed unity unit, and 12 are genuinely non-ratio and must keep refusing. Three refusals are re-owned deliberately instead — `flop/s + Hz` (kinds, 2.3.0), `100 USD + 50 EUR` and `USD/MWh + EUR/MWh` (denomination signature, 2.6.0) — and two become admits: `kg·% + kg → 6 kg` and `m·rad + m → 4 m` (2.3.1). |
| Chart-crossing arithmetic returns a value | 3.2.0 | the chart stratum supplies factors and offsets, so `1 rad + 180 deg` converts rather than refusing; `20 °C + 5 °C` refuses as `point + point`; `20 °C + 5 K` admits |

Two consequences worth stating plainly. `BaseForm.factors` is contracted to
reference only canonical base units of its basis, so giving angle units a
`base_form` to shortcut this would violate the type rather than fix it — the
BFS oracle skips them for that reason — via `dim.is_pseudo`, which covers the
angle, ratio and count families (21 units); its separate empty-`base_expansion`
branch catches exactly one more, the unnamed unity unit. The angle family's
exact factors live on graph edges and its identity on kinds. And the open Turnstile
prerequisites are now #322's refusing clause and the retirement itself (#282
closed as #316) — declared `Unit.chart` is no longer among them, per
[010 §Amendment](docs/internal/decisions/010-chart-nomenclature.md#amendment-2026-10-18) — so v2.3.0 no longer carries the
chart stratum at all.

**Dependency audit, 2026-10-18.** Thirteen issues (#339–#348, #352–#354) reduce
to four root causes, the largest being the pseudo-dimension tags: eight open
issues are their consequences (#307, #318, #321, #336, #341, #344, #346, #348).
The retirement therefore unblocks the most — but it cannot simply move earlier,
because checking its prerequisites showed two of them were mis-read as features
queued in front of it:

- **#292 currency is a prerequisite.** No `currency` dimension or unit exists
  today and the SI basis still carries `information` in slot 8, so 3.0.0's
  "`currency` folds into slot 9 … and the shim transform retires" has nothing to
  fold until v2.6.0 lands.
- **Part of the KOQ floor is a prerequisite.** `xdom-018`, `xdom-020` and
  `pr-028` refuse today *only* because the pseudo-dimension tags differ; the
  retirement removes the tags, so the angle kinds and the product-signature
  `default_kind` mechanism must precede it or three must-fails regress. That half
  is now v2.4.0; the half that genuinely needs the merged fiber is v3.1.0.

Array parity (#297, #298) was the only row checked and found *not* to be a
prerequisite, so it is the only one unsequenced. The retirement is late because
it is genuinely gated, not because it was queued badly.

## The UnitSafe gate

ucon's downstream goal is the [UnitSafe](https://github.com/withtwoemms/ucon-tools/tree/main/benchmarks/unitsafe)
benchmark: 500 problems scored on numerical, unit-string, and kind-of-quantity
accuracy, with 124 must-fail items — 62 dimension mismatches and 62 pairs that
**share a dimension and differ in kind**. The treatment is a language model
driving [ucon-tools](https://github.com/withtwoemms/ucon-tools); its `compute`
tool multiplies floats and tracks kinds as metadata, so the benchmark exercises
ucon's catalog, `.to()`, and unit rendering — not its arithmetic dispatch.

What that makes gate-critical in this repository, in order:

1. **The KOQ floor** (mechanism v2.3.0 ✓, angle clusters v2.4.0, remainder
   v3.1.0) — the arrival rule's refusing clause shipped in #322 and six clusters
   declare `default_kind`; the rest split by whether they precede or follow the
   retirement. Measured end to end through
   ucon-tools against the shipped catalog: the legitimate weighted
   conversion `0.5 Gy × 20 Sv/Gy` is **refused** when its factor is kinded
   (the lattice join is consulted, the `radiation_weighting` formula is not)
   and **mislabeled** `10 Sv [absorbed_dose]` when it is not; the must-fail
   direct `2 Gy → Sv` returns the same label. The tool cannot tell them
   apart. The fix is split across both repositories and ships together.
2. **Unity** (v2.3.1) — `one` as a real, parseable identity, and named
   dimension-one units that survive products. The `ea` placeholder leaking
   into every multiply-by-scalar result is the single largest unit-string
   failure class.
3. **Catalog correctness** — `lumen.base_form` (today `1 lm → 1 cd`
   converts), `Np ↔ dB` (off by 2 against SI Brochure Table 8, #336),
   `rankine`'s suppressed `base_form` (#339), and the two log edges that target
   a quantity other than the one they chart (#341: `nines` hides `x ↦ 1 − x`;
   `pH` is a level on `Dimension(concentration)`, where ISO 80000-9 item 9-37
   makes it dimension one).

What is **not** on the gate: currency (zero problems), the logarithmic chart
(zero), count placement (no count-vs-count items), and the kind algebra of
3.2.0 (unexercised by a float-path `compute`). Those remain library
correctness work and are sequenced accordingly. The larger lever for the score
is on the ucon-tools side — see its roadmap's v0.14.0 and v0.15.0.
## v1.9.x — Kind-of-Quantity Preview Line

**Theme:** Land the kind subsystem as a complete, standalone data model before binding it to arithmetic.

**Motivation:**
A dimension answers *what kind of measurement is this* at the level of physics (length, energy, time). A kind answers it at the level of physical interpretation: kinetic energy and thermal energy share `Dimension.energy` but are not interchangeable in every context; absorbed dose and equivalent dose share `Dimension.absorbed_dose` (J/kg) but only the latter accounts for radiation weighting. Type systems handle the dimensional level; the conceptual level needs its own structure.

The v1.9.x line introduces that structure incrementally, in three releases of decreasing scope:

- **v1.9.0 — Structure.** The data model: `Kind`, `KindLattice`, `KindFormula`, `FormulaRegistry`, TOML loaders. Equality on name, refinement via partial order, formula lookup by input-kind tuple. Indexed but inert fields (`commutative` beyond arity 2, `generalizes`, `aspect_rules`) reserve declarative space for later releases without forcing premature semantics. Shipped as opt-in preview — no top-level `ucon` namespace export, no `Number` integration.
- **v1.9.1 — Propagation.** Aspects (covariant tags carried on quantities) become real. `FormulaRegistry.apply(inputs)` returns the joined aspect set alongside the output kind. Aspect behavior under LCA join is pinned (intersect-on-join). Still caller-side; the library does not yet store kinds on `Number`.
- **v1.9.2 — Lookup completeness.** The registry consults the lattice during lookup. `commutative=True` honors all permutations, not just pairwise swap. `generalizes=True` matches via ancestor walk. Opt-in dimension fallback covers the long tail. Diagnostic surface (`LookupResult`, `MatchKind`) exposes which match tier resolved a call.

**Why three releases and not one:**
Each release establishes a property the next depends on. 1.9.0 fixes the vocabulary and storage shape. 1.9.1 fixes the data flow through application. 1.9.2 fixes the lookup completeness. Shipping these as one release would conflate three different categories of design risk: data model (rare changes, high cost), application semantics (frequent feedback during real use), and matching policy (intricate but mechanical). Separating them lets users adopt 1.9.0 against the eventual stable model while 1.9.1 and 1.9.2 evolve under real workloads.

**Why preview, not wired:**
Wiring kinds to `Number` is a v2.0-shaped change — it modifies arithmetic dispatch, introduces context managers for the active lattice/registry, and forces decisions about how kinds interact with `enforce_dimensions`, `UnitSystem`, conversion, and serialization. v1.9.x deliberately defers all of that. The preview surface lets the data model harden against real usage patterns before the integration that locks it in.

**Status:** Complete. All three releases shipped; full integration landed in v2.0.0.

---

## v2.0 — `UnitSystem` as a Value Type

**Theme:** Make a "system of units" something you *hold*, not something the module *is*. The universe of units becomes a first-class value with semantics, algebra, and lifetime.

**Motivation:**
Three structural threads in v1.x share a root cause and resolve together:

1. The name `UnitSystem` (`ucon/core.py:670`) currently labels a small record — `name + Dict[Dimension, Unit]` — while the responsibilities the name implies (the universe of known units, dimension singletons, conversion topology, parser context, algebra caches) live in module-level globals: `_REGISTRY`, `_DIMENSION_ATTRS`, `_DIM_*_CACHE`, the default `ConversionGraph`, the default `BasisGraph`, and basis-related ContextVars. The class is anemic; the module is the real aggregate. This split makes isolation hard, composition impossible, and invalidation a debugging exercise rather than a structural property. It is also the root cause of the v1.7.0 dimension-cache id-reuse bug.

2. The `ucon.basis` subpackage carries a type-level cycle (`vector → graph → transforms → vector`) that originated with the 1.6.6 implicit cross-basis arithmetic feature: `Vector.__mul__` / `__truediv__` consult the active `BasisGraph` at runtime. The 1.7.x refactors mitigated symptoms (deferred imports, lazy default-graph construction) but the underlying triangle remains.

3. The v1.9.x kind subsystem ships as a preview because wiring it to `Number` requires the same scope decisions v2.0 must make for `UnitSystem`: where does the active lattice/registry live, how do context managers compose with the active system, how do kinds survive conversion and serialization. Promoting KOQ to first-class is a v2.0-shaped problem precisely because it touches the same ambient-state surface.

All three are forms of *ambient state in the arithmetic path*. Eliminating one without eliminating the others leaves the principle violated. Adopting the value-type principle therefore implies the basis cycle break and the KOQ promotion, and each implies the others. They are one piece of work.

**API changes (breaking):**

*Universe of units becomes a value:*

- Today's `UnitSystem` is renamed `BaseUnits` (a mapping from dimension to chosen base unit).
- A new `UnitSystem` is introduced as a frozen value owning:
  - `units`, `dimensions`, `conversion_graph` (formerly `_REGISTRY`, `_DIMENSION_ATTRS`, the default `ConversionGraph`),
  - `basis`, `basis_graph`, `base_units`,
  - per-instance algebra caches (replacing the module-level `_DIM_*_CACHE`).
- Operations on `UnitSystem` are pure functions returning new systems: `extend`, `restrict`, `overlay`, `merge`.
- Relations between systems are first-class queries: `subsystem_of`, `compatible_with`, `diff`.
- Cross-system value movement is explicit: `system.adopt(number)` and `Bridge(A, B)` for translation.
- The default global system is retained as a convenience but is now *one* `UnitSystem` value among many, not the only universe.
- One `ContextVar` (`ucon.system.active._active`) replaces the family of basis-related ContextVars and module globals.

*Kind-of-Quantity becomes first-class:*

- `Number` accepts an optional `kind=` argument; the field is preserved through arithmetic and conversion.
- Arithmetic dispatches through the active `FormulaRegistry`: `a * b` consults the registry, applies the matching `KindFormula`, propagates aspects per `AspectRule`, and stamps the result kind.
- Scope is made explicit via the **`ActiveContext` substrate**: a frozen dataclass bundling `system + formulas + kinds + strict`, carried by a single `ucon._active` ContextVar. The `use(system, *, formulas=None, kinds=None, strict=None)` context manager overrides any subset of fields; unset fields inherit from the enclosing context. Typed read paths are `active()`, `active_system()`, `active_formulas()`, `active_kinds()`, `active_strict()`. This supersedes the earlier sketch of parallel `using_kind_lattice` / `using_formula_registry` context managers — collapsing all four ambient fields into one payload preserves the "one ContextVar" promise above without forcing callers to nest three separate `with` blocks.
- Conversion preserves kind by default (`Number.to(unit)` does not change kind); cross-kind movement is explicit.
- Pydantic and TOML serialization round-trip `kind` alongside `unit` and `quantity`.
- `@enforce_dimensions` gains an optional `kind=` constraint that complements the dimensional check.

*Basis arithmetic becomes explicit:*

- `Vector.__mul__` / `__truediv__` raise on different bases instead of consulting `BasisGraph`. `Vector` becomes strictly same-basis. This breaks the type-level cycle at its source: `Vector` no longer references `BasisGraph` or `BasisTransform`.
- Cross-basis arithmetic moves to explicit helpers in `ucon.basis.ops`:
  - `ops.unify(a, b) -> tuple[Vector, Vector]`
  - `ops.multiply_via(a, b, graph=None) -> Vector`
  - `ops.divide_via(a, b, graph=None) -> Vector`
  - The `graph` parameter defaults to `active().basis_graph`. Passing `system=` is also accepted.
- Migration: callers relying on implicit cross-basis arithmetic call the explicit `ops.*` helper.

**Module layout consequences:**

With ambient state retired, the basis subpackage falls into a clean DAG as a side effect — no separate file-reorganization workstream is needed. `Vector` no longer references `BasisGraph`, so deferred imports disappear; `_default_basis_graph` retires because `system.basis_graph` owns it; the `ucon.basis.active` ContextVars consolidate into one in `ucon.system.active`.

```
ucon/basis/
├── types.py        — Basis, BasisComponent, exceptions
├── builtin.py      — SI, CGS, NATURAL, ATOMIC, PLANCK, …
├── vector.py       — Vector with strict same-basis arithmetic (no BasisGraph reference)
├── transforms.py   — BasisTransform, ConstantBinding, ConstantBoundBasisTransform
├── graph.py        — BasisGraph (pure registry + path-finding)
└── ops.py          — explicit cross-basis helpers
```

Dependency order in `basis/`: `types → {builtin, vector} → transforms → graph → ops`. Every import lives at the top of its file. No `global`, no lazy factory, no deferred imports. The active-state plumbing that previously lived in `basis/active.py` and `basis/standard.py` moves to `ucon/system/` and `ucon/system/default.py` respectively, since "what is the current basis graph" is now equivalent to "what is the current system."

**Outcomes:**

- **Value semantics for the universe of units.** Two `UnitSystem`s coexist, can be compared, combined, and discarded without affecting each other.
- **Invalidation collapses into construction.** Caches are per-instance; "stale" cannot mean "across systems," and id-reuse hazards (the v1.7.0 cache-keying class of bug) are structurally impossible.
- **Closure under composition.** `extend` / `restrict` / `overlay` give `UnitSystem` an algebra with associativity and identity laws callers can rely on.
- **Zero hidden global state in arithmetic operators.** No basis graph consulted implicitly, no unit registry mutated implicitly, no dimension cache shared across logical scopes.
- **Zero deferred imports in `ucon.basis`.** The cycle is broken at the API level, not papered over with import tricks.
- **Cross-basis intent visible at the call site.** `ops.multiply_via(a, b)` instead of `a * b` doing something subtle.
- **Concurrency- and multi-tenant-ready.** Independent systems on independent threads/tasks/tenants without shared mutable state or locks.
- **Test isolation by default.** Tests construct the system they need; nothing leaks across imports.
- **Honest naming.** `UnitSystem` denotes a system; `BaseUnits` denotes a base-unit mapping; each name matches its contract.

**Status:** Complete. Released as v2.0.0 on 2026-06-07.

---

## Guiding Principle

> "If it can be measured, it can be represented.
> If it can be represented, it can be validated.
> If it can be validated, it can be trusted."
