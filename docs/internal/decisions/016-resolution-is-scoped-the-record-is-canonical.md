# 016 — Resolution is scoped; the record is canonical

**Status:** **Proposed (2027-01-01)** — design settled across the imperial/us_customary
discussions of late December 2026; resolver precedence spine landed with
[#467](https://github.com/withtwoemms/ucon/issues/467)/[#468](https://github.com/withtwoemms/ucon/pull/468);
demand evidence live in the packages.ucon.dev registry POC.
**Builds on:** [`015-from-arena-to-label.md`](015-from-arena-to-label.md) — fixes the five-stratum
taxonomy (extracted from an earlier draft of this ADR); this ADR supplies the carrier type for its
convention rung. [`014-counting-is-not-measuring.md`](014-counting-is-not-measuring.md) — its
one-type-with-strata pattern is reused here, and its closed/open split is instanced a second time,
one stratum up. [`007-bridge-cross-system-movement.md`](007-bridge-cross-system-movement.md) —
`Bridge.rename` refuses definitional differences (`InvalidRename`: "rename is for synonyms, not
definitional differences"); this ADR supplies the type that refusal was pointing at.
**Context:** the catalog adjudicates every contested spelling once, globally: `gallon` is the US
gallon, `pint` the US pint, `ton` the short ton, and the United Kingdom's statutory readings of
those same words are reachable only under other canonical names (`imperial_gallon`). #467
established that declared names win at resolution — the catalog's claim on a spelling is now
absolute. That makes the remaining question sharp: *whose* catalog claim, when two legitimate
communities of practice disagree?

## 0. The questions

**Q1 — What does a spelling denote when two communities both own it?** `gallon` is 3.785 L in
Ohio and 4.546 L in Leeds, both by statute. `kt` is the knot to a navigator, the kilotonne to a
freight broker, and the carat to a jeweler. `bbl` is 36 imperial gallons of beer and 42 US gallons
of crude. `GB` is 10⁹ bytes to a drive vendor and 2³⁰ to an allocator. None of these is an error
in the catalog; each is homonymy — a fact about language, not a bug in it. The catalog currently
answers by fiat, once, for everyone.

**Q2 — What kind of thing is "imperial"?** Not a basis: it proposes no new dimensions. Not a
re-coordinatization: it moves no exponents. Not a gauge in the SI/CGS sense either — it is not
coherent (the stone is 14 pounds, the long ton 2240; no choice of base units makes those factors
unity), it has no single completion (at least three incompatible FPS extensions contest the mass
slot), and its temperature is affine. It is a *vocabulary with statutory factors*: a set of spoken
names bound to exactly-defined quantities — the **convention stratum** of
[015](015-from-arena-to-label.md), which fixes the full ladder (arena → re-coordinatization →
gauge → convention → label) and the placement tests this paragraph just ran.

**Q3 — Where does adjudication live so that records stay unambiguous?** If the answer to Q1 is
"it depends on scope," then a stored result whose unit field says `gallon` is corrupted by design.
The split must be architectural, not disciplinary.

**Q4 — How does a community's vocabulary enter without forking the catalog?** Every extant unit
library answers Q1 with a global table and offers the same escape hatch: copy the registry and
edit it. The packages.ucon.dev registry POC already exhibits the cost — its first four example
packages produced three contested claims (`bbl` twice, `kt` once), each one reported as
"unreachable until a convention scopes it." The demand is pre-filed.

## The decision

**A name is a scoped claim on a node; the node is the identity.** Two layers, with the guarantee
placed on the layer where it is achievable:

- The **identity layer** — catalog nodes, conversion edges, stored records — is closed and
  globally unambiguous. A record never contains a pun.
- The **resolution layer** — what a spelling denotes on the way in, and how a quantity is spoken
  on the way out — is openly contextual: scoped, explicit, and composable.

This is ADR 014's move, one stratum up. 014 split the closed part of dimension (the ℚ⁷ metric
vector) from the open part (count labels, where language keeps coining). 016 splits the closed
part of nomenclature (node identities) from the open part (spoken names). The house principle,
stated once: **identities form a closed set; names form an open one — the library guarantees the
closed set and scopes the open one.**

The carrier is a new small data type, and one field on the bundle that already exists.

## 1. What a convention is

A `Convention` is an editorial binding of spoken names to catalog nodes. It owns no factors — the
graph is the single source of every magnitude — and every binding carries its provenance, because
a convention is a citation, not an invention.

```python
# ucon/conventions.py — mirror of contexts.py

@dataclass(frozen=True)
class Term:
    """One spoken name, bound to one catalog node, with its citation."""
    name: str                      # the spelling this convention claims
    unit: str                      # canonical node name it binds to
    provenance: str = ""           # statute, standard, or usage cited
    aliases: tuple[str, ...] = ()

@dataclass(frozen=True)
class Convention:
    name: str
    terms: tuple[Term, ...]
    description: str = ""
```

(`Term` was chosen over `Socket` for the binding row: it is a noun that does not double as a verb,
and it is what a vocabulary is made of. `Appellation` was the runner-up.)

Instances are data, not code — `[[conventions]]` blocks in the TOML dialect, valid wherever
`[[contexts]]` is:

```toml
[[conventions]]
name = "imperial"
description = "United Kingdom statutory measures"

  [[conventions.terms]]
  name = "gallon"
  unit = "imperial_gallon"
  provenance = "4.54609 L exactly — Weights and Measures Act 1985, Sch. 1"

  [[conventions.terms]]
  name = "pint"
  unit = "imperial_pint"

  [[conventions.terms]]
  name = "ton"
  unit = "long_ton"
```

The name `Convention` carries its own pedigree: the Metre Convention (1875) and the Yard and
Pound Agreement (1959) are precisely this artifact — communities agreeing which quantities their
words denote. `Vocabulary` was rejected for its VIM collision and for underselling the statutory
factors; `Measures` for doubling as a verb.

## 2. What a convention is not

A convention is not a `UnitSystem`, and per the 014 pattern it does not get a parallel type
hierarchy. `UnitSystem` remains the one bundle and gains one field, a peer of `contexts`:

```python
@dataclass(frozen=True)
class UnitSystem:
    ...
    contexts: Mapping[str, ConversionContext]
    conventions: Mapping[str, Convention]    # appended — positional compat, as aspects was
```

Coherence is a checkable property, not a type boundary. A gauge is a convention whose factors to
its base units are all unity; imperial is not, and the deviation is a *fingerprint*, not a defect:

```python
system.coherence_of("imperial")   # {'stone': 14.0, 'long_ton': 2240.0, ...}
```

The one operation that genuinely requires coherence — adopting a vocabulary as `BaseUnits` —
refuses with `IncoherentSystem` rather than silently producing a gauge that is not one. Which
names the standing category error ([015 §6](015-from-arena-to-label.md) runs the placement
procedure that exposes it): `ucon.units.imperial` ships today *as* a `BaseUnits`. It is one
FPS completion wearing a jurisdiction's name. It enters the deprecation ladder for rename to
`fps_engineering` (rung one next minor, removal 3.0.0), and `imperial` becomes what it always
was — a convention.

## 3. Resolution

Activation is ambient, explicit, and bounded — the same scoping discipline `contexts`, `kinds`,
`formulas` and `aspects` already use:

```python
@dataclass(frozen=True)
class ActiveContext:
    ...
    aspects: AspectForest | None = None
    convention: Convention | None = None   # appended — positional compat

with use(convention="imperial"):
    parse_unit("gallon")        # imperial_gallon, 4.54609 L
    Number(3.0, "pint").to("mL")  # 1704.8 — the British pint

parse_unit("gallon")            # back outside: the catalog's gallon, 3.785 L
```

The resolver gains exactly one slot, in the precedence spine #467 fixed:

```
system.units → graph-local → active convention → declared catalog names
             → prefix decomposition → case-insensitive fallback
```

A convention outranks the catalog's global adjudication and nothing else; session-defined units
and graph-local shadowing keep their priority. **The degenerate case is the guarantee of
compatibility:** with no convention active, resolution is bit-for-bit today's post-#467 behavior.
Every other library's global-fixity model is the zero-conventions special case of this design,
which is also the adoption story — ignore the feature and lose nothing.

## 4. Records

Conventions govern resolution and display only. Everything stored — receipt payloads, serialized
numbers, graph edges, `to_toml` output — speaks canonical node names, always. `1 gallon` parsed
under imperial is *recorded* as `imperial_gallon`; the convention is how it was heard, not what it
was.

This is UCUM's discipline, adopted wholesale: UCUM solved the pun problem for healthcare by
banning puns from the wire format (`[gal_us]` vs `[gal_br]`) — it gave up on spoken names and
standardized the record layer. ucon keeps the spoken layer *and* the UCUM-grade record layer,
which is exactly the factoring UCUM's existence validates. The ambient-state designs that burned
people (pint's contexts among them) let scope touch *values*; a convention touches only which
node a spelling lands on, and the record shows which node it landed on.

## 5. Movement between conventions

Re-expressing a quantity from one vocabulary into another is directional, and its unit pairs fall
into exactly three classes:

1. **Shared spellings** (`gallon`, `pint`, `ton`) — re-resolve toward the destination: the word
   keeps its spelling and changes its node. No declaration needed; direction supplies it.
2. **Common role, different names** (imperial `stone` has no US spelling; US `short_ton` vs
   `long_ton` where the roles pair but names differ) — declared counterpart pairs. The
   declaration names nodes only; the factor always comes from the graph, never stored.
3. **Orphans** (a unit with no counterpart at all) — refusal, `OrphanUnit`. Silence would be a
   guess wearing a conversion's clothes.

```python
@dataclass(frozen=True)
class ConventionTransform:
    src: Convention
    dst: Convention
    counterparts: Mapping[str, str] = MappingProxyType({})  # src node → dst node

n = Number(5.0, "gallon")              # parsed under us_customary
n.into("imperial")                     # 4.1634 imperial gallons — sugar over the transform
```

A counterpart whose two nodes do not share a dimension refuses at declaration (`InvalidCounterpart`)
— the transform-level analog of 007's `InvalidRename`, and the completion of what that refusal
was for: `Bridge.rename` correctly refuses `gallon → imperial_gallon` because rename is for
synonyms; `ConventionTransform` is where definitional differences go.

## 6. Carriers

`[[conventions]]` rides the two carriers `[[contexts]]` already does:

- **`comprehensive.ucon.toml` ships `imperial` and `us_customary`.** The rule for what the
  comprehensive catalog owes: *a convention belongs in comprehensive wherever comprehensive owns
  the pun.* The catalog created the gallon/pint/ton adjudications; it ships the vocabularies that
  un-adjudicate them. Their terms reference only comprehensive nodes, so validation closes over
  the file.
- **Every other convention ships as a `UnitPackage`** (`nautical`, `medical`, `computing_binary`,
  …), which gains `conventions: tuple[ConventionDef, ...]` beside `contexts`. A package already
  carries `[[units]]` and `[[edges]]`, so a vocabulary that needs nodes the catalog lacks brings
  them in the same artifact. `with_package` *registers* conventions inert, exactly as it registers
  contexts; activation stays a separate explicit act — installing a package changes nothing until
  `use(convention=...)` says so.

Mechanics: every term's node must resolve within the declaring file's scope at **load time**
(`OrphanUnit` at load, not at use — the TOML-level analog of `test_alias_integrity.py`, the single
check that would have caught all twenty #467 defects). The comprehensive cache serializes
conventions with a cache-version bump. The registry's composition audit gains the corresponding
happy path: a contested claim plus a shipped convention is a *resolved* contention, not an amber
badge.

## 7. Prior art, and why nobody ships this

Surveyed empirically (pint 0.26.2 probed live) and from the standards:

- **pint**: declared-names-first resolution (#468 brought ucon to parity) and one global
  adjudication of every pun in its definitions file. Its "systems" are gauge selection only:
  `default_system = "imperial"` re-expresses the US gallon in yards³ — the vocabulary never moves.
  Escape hatch: fork the registry.
- **astropy.units**: `enable()` context managers scope what the parser *accepts* — the closest
  ambient precedent — but additively; contested spellings are never rebound. Its per-call format
  parsers (FITS/OGIP/CDS) are real dialects, per call rather than per scope.
- **JSR-385/Indriya**: formally separates `SystemOfUnits` from `UnitFormat`, and a format carries
  its own label map — a real binding object, but plumbing, not ambient scope, with no curated
  vocabularies shipped.
- **Unitful.jl / F# units of measure**: units are identifiers, so the host language's modules do
  the scoping. Correct, and available only when the interface is code.
- **UCUM**: bans puns from its code space with jurisdiction-explicit bracketed codes. The record
  layer of this ADR, standardized; the spoken layer, abandoned.

Each piece of this design has precedent — scoped activation (astropy), binding maps (JSR-385),
pun-free records (UCUM), vocabularies as shippable data (pint files, Unitful packages). The
combination does not exist anywhere, and the reason is structural: every one of those libraries
assumes the unit string was written by a programmer who can be told to type `imperial_gallon`.
ucon's interface is increasingly *language* — prose arriving through LLMs and MCP sessions that
span domains the process did not choose, where "winds 15 kt," "2 mcg/kg/min" and "a pint of
bitter" arrive as speech. The library whose input is speech needs speech's scoping rules. Global
fixity was never wisdom; it was a simplification licensed by an interface assumption ucon does not
share.

## 8. The residual pun

Canonical names are themselves adjudicated: `gallon` is simultaneously the canonical name of the
US node and the spoken word imperial rebinds — the node's identity and a convention's term
collide in one string. Conventions make the collision scoped and visible, but the principled fix
is jurisdiction-explicit canonical names (`us_gallon`, `us_pint`, `short_ton`) with the bare
spellings demoted to terms of a default `us_customary` convention. That is a rename of record
vocabulary — v3.0.0 material, alongside 014's migrations. Interim: the shadow is documented, and
records carrying today's canonical names remain exactly as unambiguous as they are now.

## 9. Scope, staging, compatibility

**v1 (next minor):** resolution side only — `Convention`/`Term`, both TOML carriers,
`UnitSystem.conventions`, `ActiveContext.convention`, `use(convention=...)`, the resolver slot,
`coherence_of`, load-time validation, cache bump. Shipped vocabularies: `imperial`,
`us_customary`.

**v1.x:** movement — `ConventionTransform`, counterparts, `Number.into`, `OrphanUnit` /
`InvalidCounterpart` at the transform layer. Then the package vocabularies (`nautical`, `medical`,
`computing_binary`), each retiring a standing global ambiguity (`kt`, `mcg`-adjacent register,
`GB`).

**Deferred with design notes:** convention *composition* (an ordered stack for, e.g., medical
over us_customary) — the resolution rule is first-match-wins down the stack, but no shipped pair
yet requires it; count-notation conventions (`MM`, lakh/crore) — those are label-stratum
spellings and belong to ADR 014's machinery, not here.

**Compatibility:** purely additive. Both new fields append (positional construction preserved,
as with `aspects` in 2.4.9). No convention active means no behavior change, pinned by test. The
one deprecation is the `ucon.units.imperial` BaseUnits rename, which rides the standard ladder.
