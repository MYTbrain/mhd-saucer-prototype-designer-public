# Research-to-Model Translation Audit

## Purpose

The research corpus and the legacy reduced-order solver answer different
questions. The corpus records what was demonstrated, bounded, modeled, or left
unresolved at a particular operating state. The solver evaluates explicit
sensitivity assumptions. Version 0.4 connects those planes with an audit layer
without treating unpromoted literature as calculation authority.

The audit is implemented in `mhd_saucer/research_inference.py`. It reads only
the hash-validated technology Atlas and candidate/preset values. It does not
write `PrototypeConfig`, accepted-package fields, canonical IDs, ranking
eligibility, or the physical-build state.

## Compatibility contract

A value can be considered operating-state compatible only when all relevant
items below match or have an explicit transfer model:

1. technology ID and source lineage;
2. gas/species and seed chemistry/fraction;
3. pressure, gas temperature, relative humidity, and flow state;
4. geometry, gap, active area, and active volume;
5. pulse width, repetition rate, duty, and duration;
6. field topology, location, uniformity, and useful volume;
7. terminal, converter, and complete wall-power boundary;
8. cell, component, pack, and complete installed-mass boundary;
9. thermal rejection, environment, failure limit, and uncertainty.

The following conversions are prohibited without the missing geometry or
measurement: force density to pressure without thickness; T*m3 to T without
mapped volume; A to A/m2 without conduction area; source volume to coincident
E/J/B interaction volume; terminal power to wall power; and cell mass to
installed pack mass.

No reviewed record closes conductivity, current, field, interaction thickness,
complete current return, wall power, installed mass, thermal rejection, and
whole-device B/I-reversible force at one state. Every translated scenario is
therefore `sensitivity_only`, carries
`RESEARCH_OPERATING_STATE_UNJOINED`, and retains credited MHD force of 0 N.

## Evidence roles

| Role | Meaning in the audit | Solver authority |
| --- | --- | ---: |
| Target-relevant component bound | Same broad environment and like quantity, but incomplete system boundary | no |
| Component-only bound | Measured or modeled component value with missing installation/package axes | no |
| Model-only bound | Computed state without direct same-state validation or package closure | no |
| Cross-regime bound | Like quantity from incompatible gas, pressure, temperature, duty, geometry, or topology | no |
| Non-transferable headline | Peak/facility/internal/local value useful only as a kill bound or test range | no |
| No comparable bound | The corpus does not report the solver quantity in compatible units | no |
| Idealized assumption | Manual or ideal choice without empirical binding | no |

A current value can be within a cited range and still be unfit for a system
calculation. The UI therefore displays both the numeric comparison and the
evidence role.

## Current high-decision findings

| Preset/input | Current nominal or cap | Research comparison | Disposition |
| --- | ---: | --- | --- |
| Potassium-seeded hot-air conductivity | 40 S/m | 4.3325-6.0597 S/m equilibrium model at 1 atm/2300 K; separate direct 10 S/m AVCO state at 3.5 atm/about 2800 K | above both separate-state bounds; sensitivity-only |
| Segmented-electrode current-density cap | 5,000,000 A/m2 | 7,000 A/m2 closest reviewed atmospheric segmented hot-plasma result | numerical cap, not empirical closure bound |
| HTS nominal field | 5 T | 1 T target-adjacent center-field component; higher records have different internal/facility/package boundaries | portable package unjoined |
| NdFeB nominal field | 0.8 T | within a 0.36-1.5 T variable-gap component range | amplitude is plausible; scaled useful volume and mass are not closed |
| NdFeB solver interaction volume | area x thickness | 1.2 T AMTC package guarantees only 2.51327e-5 m3 uniform bore volume at 13 kg | generic B x area mass/volume scaling is a placeholder |
| Battery specific energy | 200 Wh/kg | 149 Wh/kg complete modeled aircraft pack; separate 270 Wh/kg cell headline | above complete-pack comparator, below cell headline |
| Pulse specific power | 10 kW/kg | within 9.07-14.5 kW/kg Maxwell cell range | module, bus, converter, enclosure, and thermal derating missing |
| Precision force noise | 0.001 N | above 1 micro-newton instrument resolution and about 29.4 micro-newton accuracy equivalent | conservative relative to component floors; installed covariance still required |

The handoff and conversation-brief values are inverse-design targets and
sensitivity coordinates. They are not joined evidence. Art's Parts v3.14 and
its supplement remain a conditional material-test branch with no propulsion,
structure, magnet, or power credit.

## Reduced-model limitations exposed by the corpus

- Scalar conductivity omits Hall/Pedersen tensor behavior and the joined
  chemistry/pressure/temperature/time state.
- Aggregate coupling `eta` collapses orientation, overlap, current closure,
  neutral transfer, and external force transfer into one unmeasured factor.
- `active_area * thickness` assumes a uniformly conductive, current-carrying,
  magnetized volume that has not been demonstrated.
- Magnet mass and power coefficients do not preserve gap, useful volume,
  support, shielding, cryogenics, or duty.
- Required current does not include a complete signed conduction,
  displacement, leakage, storage, and return-path ledger.
- Source-to-load conversion, cooling, and sustained heat rejection are not
  closed by the legacy power and thermal models.
- `force_noise * EMI_penalty` is not a calibration, drift, artifact, and
  covariance model for randomized four-state B/I blocks.

These limitations are shown in the Model Translation tab and exported in every
candidate research sidecar.

## Search-path accuracy corrections

Version 0.4 also corrects legacy dataflows that could distort comparisons:

- every plasma/magnet method now samples its own preset B, conductivity,
  thickness, and coupling ranges;
- candidate budgets represent every selected method before distributing extra
  samples, with no tail truncation;
- the small optimizer receives and is finally ordered by the selected UI
  objective;
- hover-required goals apply their declared analysis mode and power
  architecture when selected;
- hybrid tethered cases now carry their onboard buffer mass in physics and the
  mass ledger.

These remain exploratory-model corrections. They do not promote an MHD
candidate or change accepted ranking eligibility.

## Cross-tool custody

The accepted MHD package and V10 research bundle are present and validated.
The Hover Closure source can generate a new fixed-preset study and deterministic
candidate/request packages. Historical sealed Hover Closure continuation
artifacts are not bundled and are never reconstructed from prose. The DPM
request/adapter schemas are present, but DPM execution results are absent. The
B-002 Repository Analyzer contract/result/adjudication artifacts are absent.
The independent Decimal verifier is runnable; a Wolfram engine and recovered
sealed transcript are not present.

## Validation

Focused tests prove that all mapped technology IDs exist, preset comparisons
preserve units and package levels, ideal choices receive no empirical binding,
candidate and sidecar generation are nonmutating, no translation row is solver
eligible, no joined operating point is claimed, and credited MHD force remains
0 N.
