# Prototype Test Plan

## First physical milestone

The first meaningful milestone is not free hover. It is an artifact-qualified four-state B/I interaction signal.

Primary confirmatory estimator, calculated within randomized complete blocks:

```text
F_BI = [F(+B,+I) - F(-B,+I) - F(+B,-I) + F(-B,-I)] / 4
```

Secondary decompositions include fixed-current B-odd and fixed-field I-odd. The `J parallel B` state is a required null.

Legacy fixed-current control baseline:

```text
F_even = (F(+B) + F(-B)) / 2
```

## Test ladder

1. Four-state artifact and signed-polarity identity qualification.
2. Randomized complete B/I blocks with primary `F_BI`.
3. `J parallel B` null and secondary B-odd/I-odd decompositions.
4. Large-area 20 Pa / 1-2 N diagnostic.
5. Candidate-specific sub-hover pressure and full-area tethered accounting.
6. Candidate-specific threshold support, then burst and sustained onboard closure.

## Measurement requirements

The tool reports modeled expected `F_BI` separately from observed blockwise `F_BI`; it never manufactures four observed states from one modeled thrust value.

## Four-state and artifact controls

Each experiment should include:

- plasma off / B on;
- plasma on / B off;
- all four signed `(+/-B,+/-I)` states in balanced randomized blocks;
- blinded condition labels with separately retained magnetic/current polarity identities;
- dummy resistor current with +B/-B;
- EHD/corona-only comparison.
