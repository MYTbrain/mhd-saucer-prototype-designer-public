# First Experiment Brief: Four-State B/I Confirmation

## Status and purpose

This is a measurement-program brief, not a construction procedure or build authorization.

- `production_outcome = real_diagnostic_data_required`
- `physical_build_state = locked_not_authorized`
- `physical_build_authorized = false`

Its purpose is to determine whether a reproducible B/I interaction force exists after B-only, I-only, B-even, I-even, ordering, drift, and geometry artifacts are controlled. It precedes any hover interpretation.

## Primary question

Does a complete randomized four-state block produce a nonzero interaction contrast:

```text
F_BI,k =
[
  F_k(+B,+I)
  - F_k(-B,+I)
  - F_k(+B,-I)
  + F_k(-B,-I)
] / 4
```

The primary estimate is the arithmetic mean of valid blockwise contrasts. Blocks, not individual observations pooled across blocks, are the independent analysis units.

## Required block structure

Each block contains exactly one observation in every signed state:

| State identity | Magnetic polarity | Current polarity | Contrast coefficient |
|---|---:|---:|---:|
| `B_POS_I_POS` | +1 | +1 | +1/4 |
| `B_NEG_I_POS` | -1 | +1 | -1/4 |
| `B_POS_I_NEG` | +1 | -1 | -1/4 |
| `B_NEG_I_NEG` | -1 | -1 | +1/4 |

The rich Prototype request specifies the randomized complete-block policy, four-block ordinal balance, equal-magnitude policy, polarity requirements, blinding rules, and randomization profile. It does not choose or export the production execution seed or final condition order.

DPM owns secure production-seed generation and custody, the seed commitment, final schedule generation and schedule identity, and controlled decoding/unblinding. The production request declares `seed_custody_owner = diagnostic_program_manager` and `seed_commitment_required = true`. A fixed seed may appear only in an explicitly synthetic/test fixture and never in the production package.

Acquisition personnel and records use blinded condition labels. Magnetic- and current-polarity identities are retained separately for post-lock decoding and integrity review. UI display order never determines the estimator signs.

Incomplete blocks are excluded from the confirmatory point estimate and uncertainty calculation, but are retained with their completeness and failure reason.

## Required controls and secondary analyses

Secondary diagnostic decompositions are retained without replacing the primary estimate:

```text
F_B_odd | +I = [F(+B,+I) - F(-B,+I)] / 2
F_B_odd | -I = [F(+B,-I) - F(-B,-I)] / 2

F_I_odd | +B = [F(+B,+I) - F(+B,-I)] / 2
F_I_odd | -B = [F(-B,+I) - F(-B,-I)] / 2
```

Also required:

- Matched absolute B and I magnitudes across signed conditions.
- Approximate `I x B` scaling across matched magnitude levels.
- A `J parallel B` null geometry.
- Block, superblock, ordinal, polarity, blind-label, seed-commitment, schedule-identity, and decoding identities in the DPM execution record.
- Accepted artifact, instrumentation, and institutional controls from the pinned pilot program.

No B-only, I-only, B-even, or I-even response can be interpreted as the primary interaction effect.

## Measurement ladder

Progress only through evidence gates; none of these stages authorizes physical construction:

1. Four-state artifact and polarity-identity qualification.
2. Randomized complete B/I blocks with primary `F_BI`.
3. `J parallel B` null and secondary B-odd/I-odd decompositions.
4. Large-area 20 Pa / 1-2 N diagnostic.
5. Candidate-specific sub-hover pressure.
6. Full-area tethered force and power accounting.
7. Candidate-specific threshold support.
8. Burst onboard complete-system closure.
9. Sustained onboard complete-system closure.

The 20 Pa stage is a diagnostic checkpoint only. Candidate hover targets come from the complete-system mass and active area in the selected root record:

```text
required_hover_force_N = m_complete * g0
required_hover_pressure_Pa = required_hover_force_N / A_active
fixture_force_N = required_hover_pressure_Pa * selected_fixture_area_m2
```

The fixture force is a scale-mapping result, not a replacement for complete-system weight support.

## Analysis and reporting

Report:

- Every complete blockwise `F_BI,k`.
- Mean `F_BI` across complete blocks.
- Block-level standard deviation and standard error when enough complete blocks exist.
- Complete/incomplete block counts and disposition of every incomplete block.
- State balance and ordinal-position balance.
- Signed polarity integrity, seed-commitment, final schedule identity, and blind-decoding record generated and controlled by DPM.
- Secondary B-odd and I-odd decompositions.
- Approximate `I x B` behavior.
- `J parallel B` null result.
- Force in N, pressure in Pa, active area, power, and uncertainty.
- Candidate root-isolation/search-budget status, algebraic closure, physical capacity, mass-feedback classification, robust interval closure, `flight_stability_not_evaluated`, threshold support, and positive margin as separate fields.

Repeat count must be derived from measured pilot variance and the declared analysis target. It is not fixed by the compatibility adapter.

## Interpretation boundary

A positive `F_BI` is confirmatory evidence for a signed B/I interaction within the tested measurement envelope. It is not by itself proof of complete-system hover, momentum closure, thermal closure, scalable efficiency, or safe construction.

Threshold support means `F_net >= m_complete * g0` within declared tolerance. Positive acceleration margin separately requires unrounded `T/W > 1.00`. Both must be reported without conflation.

Any negative hover conclusion is limited to the evaluated 0.3-4.0 m bounded Prototype search and requires complete root isolation and search coverage. A 10 m result is a separate scaling reference. A threshold/limiter/trend change or hover-positive reference emits `LARGE_SCALE_ESCALATION_REQUIRED` and remains visible in the large-scale lane without altering principal ranking.

## Safety and authority gate

This brief intentionally omits equipment construction, high-voltage/current implementation, plasma generation, magnet assembly, seed handling, and pulsed-power instructions. Any future physical program requires a separate build/no-build decision package, institutional authorization, professional electrical and magnet safety review, current-limited commercial equipment, remote/interlocked operation, shielding, ventilation, EMI controls, and chemical review.

Until those authorities exist, this remains a deterministic request specification only.
