# 015 — From arena to label: the strata of unit semantics

**Status:** Proposed (2027-01-01) — extracted from the conventions design
([016](016-resolution-is-scoped-the-record-is-canonical.md)) when its answer to "what kind of
thing is *imperial*?" turned out to be a classification the whole decision record needs, not one
ADR's aside.
**Builds on:** [`010-chart-nomenclature.md`](010-chart-nomenclature.md) — a unit is a coordinate
chart on the quantity manifold; this ADR extends that geometry upward and names the strata above
it. [`013-the-vector-is-the-only-carrier.md`](013-the-vector-is-the-only-carrier.md) and
[`014-counting-is-not-measuring.md`](014-counting-is-not-measuring.md) — built and closed the
bottom rung (the ℚ⁷ metric vector, with the open count-signature label map beside it).
**Consumed by:** [016](016-resolution-is-scoped-the-record-is-canonical.md) — supplies the
carrier type for the one rung that had none.

**Context:** The conventions design stalled on a deceptively simple question: what kind of thing
is "imperial"? The codebase already held four distinct kinds of machinery — basis components,
`BasisTransform`, `BaseUnits`, count labels — each answering "what kind of thing is X" for its
own cases, but the strata had no collective names. Every design discussion re-derived the
distinctions ad hoc, and one category error shipped in public API precisely because the
categories were unnamed: `ucon.units.imperial` is a `BaseUnits` — one FPS completion wearing a
jurisdiction's name. Like [010](010-chart-nomenclature.md), this ADR decides nomenclature, not
machinery: the classification, its placement tests, and the names its error messages and sibling
ADRs will use.

## The decision

Five strata, ordered by how much they hold fixed. Each rung down touches less of the quantity
and more of the language:

```
arena                the ℚ⁷ dimension space itself
re-coordinatization  Gaussian, natural, Planck      — BasisTransform
gauge                SI, CGS, FPS                   — BaseUnits, coherent
convention           imperial, us_customary, …      — names bound to nodes, statutory factors
label                currency, count                — names with no factor at all (ADR 014)
```

The top three rungs are *quantitative*: they decide how quantities are coordinatized. The bottom
two are *linguistic*: they decide what spoken names denote, and move no quantity at all. That
horizon — between gauge and convention — is the load-bearing line in the ladder, and the one no
surveyed library draws (016 §7).

## 1. Arena

The stage itself: dimension as the pair 014 fixed — a metric vector in ℚ⁷ over the seven SI base
quantities (closed), beside an open count-signature label map. Nothing on this rung is a choice;
it is what every rung below coordinatizes. The only operation *on* the arena is extending it,
which 013's independence veto and 014's closure make a near-categorical refusal — the `¤`
basis-component escape hatch died here, and `information` was demoted out.

**Placement test:** does it propose a new dimension component? Then it is an arena claim, and the
answer is almost certainly that it belongs on a lower rung (014's currency ruling is the
precedent: what looked like a basis extension was a label).

## 2. Re-coordinatization

A change of basis on the arena: Gaussian, natural, and Planck unit systems genuinely move
exponents — charge in Gaussian units carries a different dimension vector than in SI, because the
coordinatization of the arena itself has changed. Carrier: `BasisTransform`; embeddings are
forward-only per the shim pattern. **Invariant:** the physical quantity. **Placement test:** does
it move exponents between dimension components? Only this rung does.

## 3. Gauge

A choice of representative units — one per basis slot, every derived unit reachable by factor
unity. SI, CGS, FPS: same arena, same coordinatization, different representatives. Carrier:
`BaseUnits`; movement between gauges is [007](007-bridge-cross-system-movement.md)'s `Bridge`.
**Invariant:** the dimension vector — a gauge never moves exponents and never renames quantities.
**Placement test:** coherence (all derived factors unity against its bases) and completion (every
basis slot filled, once). The word is physics' *gauge choice*: same underlying object, a choice
of representative, all choices related by exact transformations. The VIM would say "coherent
system of units"; the rung means exactly that.

## 4. Convention

A vocabulary with statutory factors: spoken names bound to catalog nodes, each binding a
citation. Imperial, US customary. Not a gauge, demonstrably: imperial is not coherent (the stone
is 14 pounds, the long ton 2240 — no choice of base units makes those factors unity), has no
single completion (at least three incompatible FPS extensions contest the mass slot), and its
temperature is affine. Carrier: `Convention`
([016](016-resolution-is-scoped-the-record-is-canonical.md), which this ADR was extracted from);
movement within the rung is `ConventionTransform`. **Invariant:** node identities and magnitudes
— a convention changes what a spelling denotes, never what a node is; it owns no factors, the
graph being the single source of every magnitude. **Placement test:** binds names to nodes with
factors that are statutory rather than unity.

## 5. Label

Names with no factor at all: currency, count, each — 014's machinery, placed in the ladder
unchanged. A label makes no magnitude claim; it is pure nomenclature on the count signature.
**Invariant:** everything quantitative. **Placement test:** would a conversion factor between two
of them ever be definitional? If the factor is contingent (USD→JPY) or nonexistent, it is a
label, not a convention.

## 6. Placement is a decision procedure

The rung is found by asking four questions in order, stopping at the first yes:

1. Does it propose a new dimension component? → **arena** claim (expect refusal; see §1).
2. Does it move exponents? → **re-coordinatization**.
3. Is it coherent and complete? → **gauge**.
4. Does it bind names with factors? → **convention**. Otherwise → **label**.

The refusals live at the boundaries. `IncoherentSystem` guards the gauge/convention line:
adopting a vocabulary as `BaseUnits` demands coherence, and the deviation is reported as a
fingerprint (`coherence_of("imperial")` → `{'stone': 14.0, 'long_ton': 2240.0, …}`), not a
defect. 007's `InvalidRename` guards the convention/gauge line from the other side: rename is for
synonyms within a gauge, never for the definitional differences conventions carry. 014's
`UnitsNotNormalizable` guards the label line: no arithmetic across labels without a declared,
dated context.

Running the procedure over the public API names the standing category error: `ucon.units.imperial`
answers question 3, not a jurisdiction — it is one FPS completion and belongs under a gauge's
name (`fps_engineering`), while `imperial` names a convention.
[016 §2](016-resolution-is-scoped-the-record-is-canonical.md) carries the deprecation.

## 7. The geometry, extended

[010](010-chart-nomenclature.md) committed ucon to the differential-geometry reading: a unit is a
coordinate chart on the quantity manifold, conversions the transition maps. The ladder is that
metaphor run upward — arena as the manifold, re-coordinatization as change of basis,
gauge as choice of representative coordinates — until it runs out: geometry has no word for the
bottom two rungs because they are linguistic, not geometric. That is where the minting happened,
and it is also the novelty claim in miniature: the surveyed libraries (016 §7) each ship
machinery for some quantitative rung, and every one of them fuses the linguistic strata into a
single global name table. Naming the strata is what makes the fusion visible enough to refuse.

## Non-goals

No new runtime type, no `stratum` field, no dispatch on the classification — exactly as 010
shipped "chart" as a name before the turnstile read it. The strata are how the decision record
speaks; machinery cites them (`IncoherentSystem` is a gauge-rung word, `Convention` a
convention-rung type) without reifying the ladder itself.
