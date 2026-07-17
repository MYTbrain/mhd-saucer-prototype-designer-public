# Final Amended Hover Closure Planner and DPM Measurement-Request Plan

## 1. Summary, invariants, and pinned boundaries

### Objective

Implement a deterministic planner for the bounded 0.3â€“4.0 m prototype domain that evaluates:

- Tethered hover.
- Burst untethered hover.
- Sustained untethered hover.
- Complete force, mass, power, thermal, magnetic, momentum, tether, and onboard-energy closure.
- Root multiplicity and root-isolation completeness.
- Evidence distance, improvement factors, and highest-value measurements.

The principal negative conclusion is:

`no_hover_closure_within_bounded_prototype_search`

It applies only to the evaluated scales, architecture families, parameter bounds, and evidence assumptions. Universal claims about all present or possible architectures are prohibited.

The 10 m case remains a separate scaling reference. It cannot change the principal-search conclusion or ranking. Its report must state whether it materially changes observed scaling behavior.

### Primary confirmatory estimator

The primary DPM-compatible estimator is the four-state B/I interaction contrast:

```text
F_BI =
[
  F(+B,+I)
  - F(-B,+I)
  - F(+B,-I)
  + F(-B,-I)
] / 4
```

The confirmatory design uses randomized complete four-state B/I blocks. Each valid block contains all four states exactly once, and the estimator is calculated blockwise:

```text
F_BI,k =
[
  F_k(+B,+I)
  - F_k(-B,+I)
  - F_k(+B,-I)
  + F_k(-B,-I)
] / 4
```

The primary point estimate is the arithmetic mean of valid blockwise contrasts. Confirmatory uncertainty treats the block as the independent analysis unit; individual observations may not be pooled while ignoring block membership.

The schedule is deterministic and reproducible from a pinned randomization seed:

- Every block contains all four states.
- State counts are balanced.
- Across each four-block superblock, every state occupies every ordinal position once.
- Incomplete blocks are excluded from the primary estimator and retained as diagnostic records.
- Acquisition records use blinded condition labels.
- Magnetic-polarity and current-polarity identities remain separately recorded for post-lock decoding and integrity review.
- The estimator is calculated from signed polarity identities, never UI display order.

The following remain required but secondary:

- B-odd contrast at fixed current.
- I-odd contrast at fixed magnetic field.
- Approximate `IÃ—B` scaling across matched magnitudes.
- `J parallel B` null.

Secondary decompositions are:

```text
F_B_odd | +I = [F(+B,+I) - F(-B,+I)] / 2
F_B_odd | -I = [F(+B,-I) - F(-B,-I)] / 2

F_I_odd | +B = [F(+B,+I) - F(+B,-I)] / 2
F_I_odd | -B = [F(-B,+I) - F(-B,-I)] / 2
```

No B-only, I-only, B-even, or I-even term may be interpreted as the primary interaction effect.

### Scientific and safety invariants

- The 20 Pa boundary over 0.05â€“0.10 mÂ², corresponding to 1â€“2 N, remains diagnostic-only.
- It is never the hover objective, optimization cap, or evidence of hover.
- Candidate hover pressure derives from complete-system mass and active area.
- Magnetic pressure remains a structural/stress audit and is never counted as lift.
- Internal Lorentz-force bookkeeping is excluded from net external force.
- Accepted scientific state and evidence ranges remain unchanged.
- `production_outcome = real_diagnostic_data_required`.
- `physical_build_state = locked_not_authorized`.
- `physical_build_authorized = false`.
- Ideal/manual presets remain visibly idealized.
- Outputs specify measurement envelopes, not hazardous construction instructions.

New outputs use these candidate classifications:

- `diagnostic_only`
- `hover_pressure_candidate`
- `complete_system_hover_candidate`
- `no_hover_closure_within_bounded_prototype_search`
- `exploratory_unaccepted`
- `root_isolation_incomplete`

A read-only compatibility parser may accept the legacy `no_hover_closure` value, but new records and UI text never emit it without the bounded-domain qualifier.

### Hover-threshold semantics

For a target ratio `r`:

```text
F_required(r) = r * m_complete * g0
force_residual(r) = F_net - F_required(r)
```

Each study declares and serializes:

```text
force_abs_tolerance_N = 1e-9 N
force_rel_tolerance = 1e-9
```

The comparison tolerance is:

```text
force_tolerance =
max(
    force_abs_tolerance_N,
    force_rel_tolerance
    * max(abs(F_net), abs(F_required), 1 N)
)
```

Threshold support is:

```text
threshold_supported(r) =
force_residual(r) >= -force_tolerance
```

Positive control margin is separate:

```text
positive_control_margin =
T/W > 1.00
```

Thus a stable solution at exact weight support is accepted as threshold-supported even when it has no positive acceleration margin.

Report independently:

- `supports_tw_1_00`
- `supports_tw_1_20`
- `supports_tw_1_50`
- `positive_control_margin`
- `threshold_only`
- Unrounded T/W and force residual.
- Absolute and relative tolerances used.

A threshold-supported stable solution may be a `complete_system_hover_candidate` with `positive_control_margin = false`. UI and reports must label it â€œthreshold supportâ€ rather than â€œpositive acceleration margin.â€

### Workspace and recovery boundary

Production writes remain under:

`C:\Users\jarod\Documents\MHD\mhd-saucer-prototype-designer`

Before implementation, create:

`C:\Users\jarod\Documents\mhd-saucer-prototype-designer-checkpoints\<YYYYMMDDTHHMMSSZ>\`

It must contain:

- Source archive.
- Sorted SHA-256 tree manifest.
- Archive identity.
- Git/workspace status.
- Pinned external identities.
- Baseline test results.
- Exclusion inventory.
- Final `acceptance\` bundle.

Exclude `.venv`, caches, generated build outputs, local or external prior checkpoints, and temporary files.

A local `.codex/checkpoints` directory may contain secondary records but cannot be the only recovery copy. No backup material may be written elsewhere under `C:\Users\jarod\Documents\MHD`.

All MHD sources outside the Prototype root, DPM, B-002 contracts, and source-corpus paths remain read-only. No nested Git repository is created.

### Pinned scientific and DPM inputs

Preserve these Prototype pins:

| Input | Identity |
|---|---|
| Accepted-package registry | `9857249306d9648189e0899903e85bd15d31059071b44c7ac7074c87d7c8005c` |
| Accepted ZIP | `b9b18351d8612ab154523a3781ea37c77c9fea64632d28f9cae6dcb42fc3fa1c` |
| Scientific state | `2a3b1403d35332d63ce1b106b0201968387ec078664e14303f1cf4ab1e906b6e` |
| Canonical payload | `fc2e2bea80a868269986402f6563488c9392e1d509997607de20c446ab4ec194` |
| Golden cases | `af4745b60dcfa025a9833e3b016795b06016fb300519f60339e4dc7fddc142f8` |
| Model/schema/policy | `3.0.0 / 3.0.0 / 3.0.0` |

Preserve these Frontier context pins:

| Input | Identity |
|---|---|
| Accepted pointer | `9071e315a41d140ecdfea8387d8f0208d14cca44db9d0db0818d0e83850aa601` |
| Acceptance manifest | `8feb8bd5a6559f0754635889437a3e059a4e51e1c017f6f904c27af6f34a7047` |
| Variable models | `98bcfda3ce8d3573bbd241161be37dc902be383b5de137c0543cfb37d0ef0906` |
| Mechanism cards | `31059bea07be9d76d8017322f14a08707f62a59761eadec4b40542566d9161e2` |
| VOI table | `19bab6d67923f7e62df8f03dd256a719da3f447c0f645c509b73bfba94e8dd57` |
| Transfer experiments | `374426337f6359932aed3c9c7e8f240bb722e1efed3cadf576146b9acf185b8b` |

Frontier remains contextual, not canonical or range-widening.

Preserve the DPM snapshot:

- HEAD: `068671a02431cab5dfd6ab9ebb003740059beab5`
- Tag/package: `v0.1.0 / 0.1.0`
- Handoff-draft request schema:
  `81d0daf479d6709724a9dc1211128e203c53555a0110e11abaf827c5409ca194`
- Entity implementation:
  `fc1ec0a14fe0f39aba36dfbac6450d5fe25a1faf2deba38340ea9f7c4dd39e92`
- Schema registry:
  `60725ec81532bf82e99f6f4fbf2f40b6c88cf269aa31351fdac9ead400c120eb`

At implementation start, inspect only for a newer authoritative Prototypeâ†’DPM input contract. If none exists, retain the rich request plus `dpm_v0_1_0_handoff_draft` adapter. B-001 remains nonblocking.

### Corrected B-002 boundary

B-002 remains resolved at the integrity/lineage-contract level by:

`candidate_measured_evidence_join v1.0.0`

Read-only root:

`C:\Users\jarod\Documents\MHD\contracts\repository_analyzer\candidate_measured_evidence_join\v1.0.0`

Status:

- `B-002 = resolved_by_authoritative_companion_contract`
- `repository_adjudication = pending_per_result`
- `DPM_v0.1.1_detached_export = nonblocking_follow_up`

Pinned identities:

| Artifact | Identity |
|---|---|
| Release ZIP | `565cf7350c4850d45fe1d71d99c24f7c0b2b06b3daa037b6d9a6a685ce8fc795` |
| Join schema | `8fc66b3371d1d8653f58650127ca56d53d2ad9488439c4173b1ad0b37106054e` |
| Receipt schema | `7abcb1c91662865e02f80478fc3c3614c3e317baebe6a5874b29370efac25ab8` |
| Validator core | `0cdae0ec4e6a973e4d4f9a25276471fbf909e2b71f306a2c6405ae129602aca4` |
| Validator entrypoint | `09870023327341a44d6839d73caf33904363cfeca4da8b2f11da4f3871700d0f` |
| Registry entry | `b77cb00e41a2c2c8f04700261f6e90a5ff7ba5011d62c3d8cd4bfc6f3cd3a0c5` |
| Release registry member | `d494f5519937e4ddd1a31521855f7e934e5873a62197c03a165f63debe48f84a` |
| Registry semantic identity | `d1a3902cee8bcd6367663506c5917ab337e7bfa87de3aa0a1fbcd9f86888d007` |
| `HASH_SCOPES.md` | `63a1e7803d9b7bb6350920c09c5fd097957b1bffa1424cba5fafffefb3a291d6` |
| Hash-scope registry | `77476fa5c27357be512ad7edcf57ebd78df7f715d6803ab089a16c0e7766faf2` |
| Fixture index | `84afcfebd40a98418f026ad30fb9d2d16144ed8a7adafea030a9ee85e3050699` |
| Manifest | `685ffaeca363ad6d381e74cdc7f307886bd51d1788d1c4d0340577c88b31f024` |
| Checksum ledger | `68dc7610bec627058e9c14a7ad01dc135c1f46f89a5cdf4b573f631bdde69964` |
| Compatibility report | `25f4088a8c90e8ae6d52d78adeb05f751cdc6b6b4e134f75457faf9948cc1d66` |
| DPM v0.1.1 note | `5229bb5f9d145eb06980ab88d54565ee8ee5ca648a2315ccf43932058ffb90e0` |
| README | `84fd343ece56288e7cde914709199e4d561750ab2ffdbaff1c8cb5717ab196e8` |

Prototype acceptance may verify only:

- Release ZIP identity.
- ZIP/manifest/checksum inventory coherence.
- Schema, receipt-schema, validator, registry, hash-scope, compatibility-report, and integration-note identities.
- Absence of downstream join records in Prototype packages.
- Absence of downstream-validator invocation from measurement-request export.

The fixture index remains pinned as provenance, but Prototype Designer does not execute the Repository Analyzer positive fixture or any of its 26 negative semantic fixtures. That suite belongs to the authoritative contract owner.

Prototype Designer does not implement or invoke the downstream join contract.

## 2. Implementation changes

### Versions and public domain types

- Bump the Prototype package to `0.2.0`.
- Add `hover_closure_model_version = 1.0.0`.
- Add candidate and rich request schemas at `1.0.0`.
- Preserve accepted scientific model/schema/policy `3.0.0`.
- Add `rfc8785` and `jsonschema`.
- Isolate new logic under `mhd_saucer.hover_closure`.

Principal types include:

- `ConfirmatoryEstimatorSpec`
- `FourStateCondition`
- `FourStateBlock`
- `BlockwiseBIContrast`
- `CouplingSpec`
- `ThresholdSupportAssessment`
- Force, power, mass, thermal, momentum, and capacity ledgers
- `RootIsolationInterval`
- `FixedPointRootRecord`
- `FixedPointRootSet`
- `CompleteSystemSolution`
- `RobustCandidateAssessment`
- `HoverCandidate`
- `GapImprovementRoadmap`
- `DiagnosticMeasurementRequestV1`
- `StudyResult`

`ConfirmatoryEstimatorSpec` carries:

- Formula ID `four_state_bi_interaction_contrast_v1`.
- Ordered state coefficients `[+1,-1,-1,+1]/4`.
- Required magnetic/current polarity identities.
- Block-completeness rules.
- Randomization seed and schedule identity.
- Blinding and decoding policy.
- Secondary decomposition definitions.
- J-parallel-B null definition.

`ThresholdSupportAssessment` carries:

- Target T/W.
- Required force and net force.
- Force residual.
- Absolute/relative tolerances.
- `threshold_supported`.
- `positive_control_margin`.
- `threshold_only`.

`FixedPointRootSet` additionally carries:

- `root_isolation_status`.
- Every interval exclusion or root certificate.
- Every tangent-candidate disposition.
- `coverage_complete`.
- `ROOT_ISOLATION_INCOMPLETE` when applicable.

### Coupling convention

Factorized production mode remains:

```text
g_orientation = sin(theta)

eta_nonangular =
    field_overlap
    * current_closure
    * neutral_transfer
    * external_force_transfer

p_net =
    J * B * delta
    * g_orientation
    * eta_nonangular

F_net = p_net * A_force
```

Aggregate compatibility mode uses:

```text
eta_total =
    g_orientation * eta_nonangular

p_net = J * B * delta * eta_total
```

Aggregate mode may not also receive angular or factorized inputs. Mixed modes return `COUPLING_MODE_CONFLICT`.

Legacy `coupling_efficiency` maps once through:

```text
eta_total = sin(theta) * coupling_efficiency
```

Canonical `orientation_factor` is never passed through `sin` again, and canonical `force_transfer_product` is never reused as nonangular coupling.

General electrical identities remain:

```text
I = J * A_current
R_bulk = L_current / (sigma * A_current)
V_bulk = I * R_bulk
P_bulk = I * V_bulk
       = I^2 * R_bulk
       = J^2 * A_current * L_current / sigma
```

Only when:

```text
A_current * L_current = A_force * delta
```

may the pressure reduction be used:

```text
P_bulk =
    A_force * p_net^2
    / (
        sigma
        * B^2
        * delta
        * g_orientation^2
        * eta_nonangular^2
      )
```

### Complete-system accounting

Preserve complete ledgers for:

- Structure, electrodes, plasma equipment, magnets, current drive, thermal systems, controls, instrumentation, source/energy mass, reserves, and supported tether mass.
- Bulk, terminal, plasma-sustain, magnet/cryogenic, conversion, auxiliary, thermal-support, tether, source-power, and source-energy burdens.
- Magnetic stress, actuator-disk lower-bound comparison, current/voltage/power capacities, thermal limits, and momentum closure.
- Tethered, burst onboard, and sustained onboard cases.

Report Pa, N, N/kg, N/kW, kgf/kW, `sigma BÂ² delta`, nominal/bounded T/W, and threshold/positive-margin status.

### Deterministic root isolation, including tangent roots

For each target ratio:

```text
R(m; r) = M_assembled(m; r) - m
```

Every case declares serialized positive mass bounds.

#### Initial scan

- Evaluate 256 inclusive geometric mass points.
- Evaluate zero separately when it is the lower bound.
- Never bridge nonfinite points.
- Collect all finite sign-change brackets and sampled zeros.

#### Interval and tangent isolation

The production assembler exposes conservative interval bounds for:

```text
R([m_low,m_high])
```

and, where calculable:

```text
dR/dm([m_low,m_high])
```

For every finite adjacent scan interval:

1. If `0` is excluded from the residual interval, certify it root-free.
2. If the derivative interval excludes zero, treat the interval as monotone:
   - Bisect a sign-changing interval.
   - Certify a same-sign interval root-free.
3. If the residual interval contains zero and the derivative interval contains zero, treat it as a tangent/even-multiplicity candidate.
4. Also create tangent candidates from:
   - A sampled local minimum of `abs(R)`.
   - A reversal in adjacent secant-slope sign.
   - A stationary-point bracket from derivative behavior.
   - A sampled zero with no residual sign change.
5. Subdivide unresolved same-sign intervals deterministically:
   - Geometric midpoint for positive-mass intervals.
   - Maximum depth: 32.
   - Maximum adaptive cells per fixed-point solve: 4,096.
6. Run bounded minimization of `abs(R)` within each tangent candidate:
   - At most 100 refinement iterations.
   - Same normalized residual and relative-width tolerance of `1e-9`.
7. Classify each candidate as:
   - Verified root.
   - Certified nonzero local minimum.
   - `ROOT_ISOLATION_INCOMPLETE`.

A local minimum is rejected as nonroot only when its certified residual lower bound remains above the normalized root tolerance.

If refinement cannot verify a root or exclude zero within the declared bounds and budgets:

- Preserve the interval and all evidence.
- Return `ROOT_ISOLATION_INCOMPLETE`.
- Set `coverage_complete = false`.
- Do not claim exhaustive multiplicity.
- Do not issue `no_hover_closure_within_bounded_prototype_search`.
- A verified supporting root may be reported as known support, but the candidate remains `root_isolation_incomplete` and is ineligible for final primary/robust ranking until coverage is complete.

#### Root refinement and deduplication

- Bisect every sign bracket independently for at most 100 iterations.
- Refine tangent roots through the bounded interval/minimization path.
- Require normalized residual and relative interval width `<=1e-9`.
- Deduplicate all detection paths when:

```text
abs(mi - mj)
<=
max(
    1e-9 kg,
    1e-8 * max(abs(mi), abs(mj), 1 kg)
)
```

Retain every originating sign, sampled-zero, tangent, derivative, and minimization certificate in the merged root record.

#### Verification and stability

Independently reassemble every root and verify all force, mass, electrical, thermal, magnetic, momentum, and capacity identities.

Estimate local `dM/dm` using:

```text
h = max(1e-6 kg, 1e-6 * abs(m))
```

Classify:

- Stable when every available finite side has `abs(dM/dm) < 1 - 1e-6`.
- Unstable when any side has `abs(dM/dm) > 1 + 1e-6`.
- Marginal inside the tolerance band.
- Incomplete when slope evaluation is nonfinite.

A saddle-node tangent normally has `dM/dm â‰ˆ 1` and is therefore marginal, not stable.

When multiple physically valid stable roots exist, select the lowest-complete-mass stable root and preserve all others.

#### Outcomes

Always retain applicable codes:

- `NO_MASS_POWER_FIXED_POINT`
- `UNSTABLE_MASS_POWER_FIXED_POINT`
- `MULTIPLE_FIXED_POINTS`
- `MULTIPLE_STABLE_FIXED_POINTS`
- `NONFINITE_ACCOUNTING`
- `ROOT_ISOLATION_INCOMPLETE`
- Capacity no-go codes

Primary precedence:

1. `NONFINITE_ACCOUNTING`
2. `ROOT_ISOLATION_INCOMPLETE`
3. `MULTIPLE_STABLE_FIXED_POINTS`
4. `MULTIPLE_FIXED_POINTS` with one valid stable root
5. `STABLE_MASS_POWER_FIXED_POINT`
6. `UNSTABLE_MASS_POWER_FIXED_POINT`
7. Highest-priority capacity no-go
8. `NO_MASS_POWER_FIXED_POINT`

`NO_MASS_POWER_FIXED_POINT` is emitted only after complete finite root isolation, including certified exclusion of unresolved tangent roots.

### Branch-aware T/W support

- Scan target T/W over `[0,1.5]` at 128 deterministic points.
- Run complete root isolation at every point.
- Detect every supported/unsupported transition.
- Preserve disjoint intervals and root multiplicity.
- Report exact support at 1.00, 1.20, and 1.50.
- Report positive control margin separately.
- Propagate root-isolation incompleteness rather than treating it as no closure.

### Bounded architecture search

Principal scales remain:

| Diameter | Reference dry mass |
|---:|---:|
| 0.3 m | 0.8 kg |
| 0.5 m | 2 kg |
| 1.0 m | 10 kg |
| 2.0 m | 45 kg |
| 4.0 m | 200 kg |

Search:

- Three MHD plasma families.
- Four nonideal magnetic systems.
- Three nonideal current drives.
- Four operational power architectures.

Total:

`5 Ã— 3 Ã— 4 Ã— 3 Ã— 4 = 720`

Evaluate each nominal anchor and 32 serialized interval corners, with a hard study cap of 100,000 complete evaluations.

Comparator and idealized lanes remain separate and cannot become accepted engineering candidates.

Negative conclusions must identify:

- Evaluated diameter range.
- Architecture families.
- Parameter and evidence bounds.
- Any evaluation-cap or root-isolation incompleteness.

The 10 m scaling-reference report includes:

- Its nominal and bounded T/W.
- Its limiting subsystem.
- Difference from the 4 m case and the 0.3â€“4.0 m trend.
- `material_scaling_change = true` when it changes threshold-support classification, changes the dominant limiter, or changes best T/W by at least 10% relative to the bounded-domain trend.
- A statement that it is not part of the principal candidate ranking.

### Ranking and planner

Retain deterministic lexicographic ranking by:

1. Complete root isolation.
2. Physically valid stable threshold support.
3. Candidate and evidence class.
4. Robust lower T/W.
5. Positive control margin.
6. Nominal T/W.
7. N/kg and N/kW.
8. Thermal margin.
9. Mass and source-power burden.
10. Evidence distance.
11. Information gain.
12. Canonical identity.

Produce current/required tables, improvement factors, sensitivities, paired interactions, no-go thresholds, VOI, outcome mapping, and the scale-down measurement ladder.

The measurement ladder becomes:

1. Four-state artifact and polarity-identity qualification.
2. Randomized complete B/I blocks with the primary `F_BI` contrast.
3. J-parallel-B null and secondary decompositions.
4. Large-area 20 Pa / 1â€“2 N diagnostic.
5. Candidate-specific sub-hover pressure.
6. Full-area tethered force and power accounting.
7. Candidate-specific threshold support.
8. Burst onboard closure.
9. Sustained onboard closure.

### Rich measurement request

`DiagnosticMeasurementRequestV1` explicitly contains:

- All four B/I states.
- Equal-magnitude B and I requirements.
- Balanced randomized complete blocks.
- Block and superblock identities.
- Pinned randomization seed and schedule identity.
- Magnetic-polarity identity.
- Current-polarity identity.
- Blinded condition labels and post-lock decoding rules.
- Primary `F_BI` formula and coefficient order.
- Blockwise contrast rule.
- Secondary B-odd and I-odd decompositions.
- Approximate `IÃ—B` scaling request.
- J-parallel-B null.
- Diagnostic target and candidate-specific hover target as separate fields.
- Root-isolation status and complete root set.
- Threshold-support and positive-margin semantics.
- Accepted measurement, control, institutional-input, and expected-table identifiers.
- No-build and authority fields.
- Manifest and checksums.

The rich schema separates:

- `accepted_measurement_ids`
- `accepted_control_ids`
- `confirmatory_extension_measurement_ids`
- `confirmatory_extension_control_ids`

The extension IDs cover the four states, primary contrast, secondary decompositions, randomization/balance, polarity identity, blinding, block identity, magnitude matching, and J-parallel-B null.

### Reduced DPM adapter

If no authoritative replacement appears, emit:

- Profile: `dpm_v0_1_0_handoff_draft`
- Authority: `prototype_measurement_request_handoff_draft`
- `authoritative = false`
- `physical_build_state = locked_not_authorized`

The reduced target remains:

- `target_pressure_Pa = 20`
- `target_force_N = 2`
- `active_area_m2 = 0.10`

The estimator definition remains in the rich parent request.

To prevent identifier loss, the reduced `requested_measurements` array is the deterministic ordered union of:

```text
measurement:<accepted measurement ID>
measurement:<confirmatory extension measurement ID>
control:<accepted control ID>
control:<confirmatory extension control ID>
```

No identifier may be truncated, summarized, or replaced by prose. Tests compare the rich identifier sets with the reduced namespaced union.

The reduced `scientific_question` identifies the four-state confirmatory objective and rich parent identity without attempting to embed the full estimator schema.

### Candidate packages and deterministic serialization

`HOVER_CLOSURE_CANDIDATE_PACKAGE` contains:

- Evaluated search-domain declaration.
- Source pins.
- Candidate/Pareto report.
- Complete ledgers.
- Root-isolation certificates and all roots.
- Threshold-support assessment.
- Scaling-reference assessment.
- Four-state measurement roadmap.
- Calculation trace.
- No-build and nonpromotion fields.
- Manifest and checksum ledger.

Use RFC 8785/JCS, sorted paths, normalized separators, fixed ZIP metadata, stable compression, and a persisted study identity context. Rebuilding from identical inputs must be byte-identical.

### CLI and UI

CLI commands remain:

```text
mhd-saucer hover-closure run
mhd-saucer hover-closure export-candidate
mhd-saucer hover-closure export-measurement-request
mhd-saucer hover-closure verify-package
```

CLI output must expose:

- `F_BI` as the primary estimator.
- Secondary B-odd/I-odd/null results as diagnostics.
- Root-isolation completeness.
- Every root and primary-root rationale.
- Threshold support versus positive control margin.
- Evaluated search-domain wording.
- 10 m scaling-reference effect.
- B-001 and B-002 status separation.

Preserve the existing eight UI tabs. Update them so:

- Measurement Plan leads with randomized four-state B/I blocks and `F_BI`.
- Candidate views show all roots, tangent-root provenance, and isolation completeness.
- Threshold support and positive margin are separate labels.
- Negative results say â€œNo hover closure within bounded 0.3â€“4.0 m prototype search.â€
- The 10 m result is visibly a scaling reference.
- Scientific Status shows B-002 as authoritative downstream provenance, not implemented here.
- One current `StudyResult` feeds every view.
- True manual overrides remain preserved.
- A stale workflow signature disables export.

## 3. Workflow, documentation, and delegation

Create or update:

- `docs/HOVER_CLOSURE_EXECUTION_PLAN.md`
- `docs/HOVER_CLOSURE_PROGRESS.md`
- `docs/HOVER_CLOSURE_DECISIONS.md`
- `docs/HOVER_CLOSURE_BLOCKERS.md`
- `docs/HOVER_CLOSURE_RISK_REGISTER.md`
- `docs/HOVER_CLOSURE_EVIDENCE_MAP.md`
- `docs/HOVER_CLOSURE_WOLFRAM_VERIFICATION.md`
- `docs/DPM_MEASUREMENT_REQUEST_INTEGRATION.md`

Use the existing six read-only roles:

- `current_state_mapper`
- `physics_closure_verifier`
- `evidence_boundary_mapper`
- `optimization_reviewer`
- `dpm_contract_mapper`
- `acceptance_auditor`

No Codex Security invocation or security reviewer is added.

Milestones remain:

- H0: external checkpoint, baseline, input pins, DPM input inspection, and plan records.
- H1: coupling, complete accounting, threshold semantics, simple and tangent root isolation.
- H2: bounded search, intervals, Pareto behavior, and 10 m reference analysis.
- H3: planner, four-state confirmatory design, gap and VOI roadmap.
- H4: deterministic packages and inbound DPM adapter only.
- H5: CLI and thin UI integration.
- H6: full testing, deterministic regeneration, identity-only B-002 checks, write-boundary audit, and external acceptance bundle.

Wolfram remains the primary independent equation/dimensional verifier, with a documented local symbolic/high-precision fallback if unavailable. Elicit remains limited to specific unresolved parameters and cannot widen accepted ranges. GitHub and Linear remain unused absent an authorized target.

## 4. Test plan

### Primary estimator tests

For a model:

```text
F(b,i) =
C
+ a_B * b
+ a_I * i
+ a_BI * b * i
+ even_B_terms
+ even_I_terms
```

verify that `F_BI` recovers `a_BI` and rejects other components.

Required tests:

- Constant and pure B-even offsets cancel.
- Pure I-even offsets cancel.
- B-only effects cancel.
- I-only effects cancel.
- Combined B-only and I-only effects cannot masquerade as `F_BI`.
- A true `BÃ—I` interaction is recovered with the correct sign and scale.
- State ordering cannot alter the result because coefficients bind to polarity identities.
- Incomplete blocks are excluded from the confirmatory estimate.
- Complete block counts and ordinal positions are balanced.
- Blinded labels serialize separately from polarity identities.
- The primary estimator and secondary decompositions survive deterministic serialization.
- The reduced DPM adapter retains every rich measurement and control identifier.
- The reduced adapter does not attempt to replace the rich formula with prose.
- J-parallel-B null remains mandatory and secondary.

### Coupling goldens

Retain the exact vector:

```text
J = 1200 A/mÂ²
B = 0.8 T
delta = 0.05 m
A_force = 0.5 mÂ²
A_current = 0.1 mÂ²
L_current = 0.25 m
sigma = 30 S/m
theta = pi/2
all nonangular factors = 1
```

Expected:

```text
p_net = 48 Pa
F_net = 24 N
I = 120 A
R_bulk = 1/12 ohm
V_bulk = 10 V
P_bulk = 1200 W
```

Retain regressions proving:

- Perfect coupling reproduces `J B delta`.
- Halving one nonangular factor gives 4Ã— power.
- Halving orientation gives 4Ã—, not 16Ã—.
- Equivalent factorized and aggregate inputs agree.
- Mixed modes return `COUPLING_MODE_CONFLICT`.
- Canonical orientation is not transformed twice.
- Zero/unknown coupling is typed rather than clipped.

### Fixed-point goldens

Preserve:

- Zero roots: `M(m)=m+1`.
- One stable root: `M(m)=10+0.5m`.
- One unstable root: `M(m)=1.5m-5`.
- Multiple roots with one stable:
  `M(m)=m+0.04(m-10)(m-30)`.
- Multiple stable roots:
  `M(m)=m-0.003(m-10)(m-20)(m-40)`.

Add:

- Double/tangent root:
  `R(m)=(m-20)^2`.
- Saddle-node family:
  `R(m;lambda)=(m-20)^2-lambda`, testing negative, zero, and positive `lambda`.
- Near-zero nonroot:
  `R(m)=(m-20)^2+1e-6`, certified as a nonzero local minimum.
- Tangent plus adjacent simple root:
  `R(m)=(m-10)^2(m-30)`.
- Sign-change and stationary/minimum-path deduplication:
  `R(m)=(m-20)^3`.
- Tangent candidate whose interval budget is intentionally exhausted, returning `ROOT_ISOLATION_INCOMPLETE`.
- Nonfinite gaps never bridged.
- Root order, multiplicity, stability, capacity outcomes, and serialization remain deterministic.

### Threshold tests

Verify:

- Exact `F_net = m_complete*g0` is threshold-supported.
- A force residual inside negative tolerance is supported and labeled within tolerance.
- A residual outside tolerance is unsupported.
- Exact threshold support does not imply positive control margin.
- Unrounded `T/W > 1.00` sets positive control margin.
- T/W 1.00, 1.20, and 1.50 remain independently reported.
- CLI, UI, schemas, and packages preserve both predicates.

### Bounded-search tests

Verify:

- Principal negative outcomes use `no_hover_closure_within_bounded_prototype_search`.
- Search domain and evaluated families are serialized.
- Incomplete root isolation cannot produce a bounded no-go conclusion.
- Evaluation-cap exhaustion produces an incomplete result, not a no-go.
- The 10 m case cannot enter principal ranking.
- The 10 m material-change flag follows the declared 10%/classification/limiter rules.
- No universal architecture claim appears in CLI, UI, reports, or packages.

### B-002 boundary tests

Prototype acceptance tests only:

- Rehash the release ZIP.
- Verify manifest/checksum inventory coherence.
- Rehash schema, receipt schema, validator, registry, hash-scope, compatibility, and integration-note artifacts.
- Assert Prototype packages contain no downstream join record.
- Assert measurement-request export neither imports nor invokes the downstream validator.
- Assert no B-002 semantic fixture runner is called.

Do not execute the positive fixture or the 26 negative fixtures.

### Remaining regression coverage

Retain tests for:

- Dimensional consistency.
- Magnetic pressure not counted as lift.
- Internal-force cancellation.
- Complete mass/power inclusion.
- Tethered/onboard separation.
- Capacity precedence.
- Diagnostic-only 20 Pa behavior.
- Accepted versus exploratory evidence.
- Interval/sensitivity correctness.
- Deterministic Pareto ranking.
- Deterministic package identities.
- Physical-build lock.
- Existing Prototype regressions.
- CLI end-to-end workflow.
- Streamlit state synchronization and headless boot.
- External checkpoint and authorized-write boundaries.

## 5. Acceptance criteria, outputs, and stopping policy

Acceptance requires:

- The external checkpoint predates implementation edits and verifies.
- Writes occur only under the Prototype and authorized checkpoint roots.
- No nested Git repository exists.
- Existing UX/manual-override behavior remains intact.
- All existing and new tests pass.
- Streamlit and CLI workflows pass.
- Candidate and request packages regenerate byte-identically.
- Accepted scientific and canonical identities remain unchanged.
- `F_BI` is primary everywhere; B-odd and I-odd are secondary.
- Four-state blocks are complete, balanced, randomized, polarity-identified, and blinded.
- The reduced adapter preserves every required measurement/control identifier.
- Tangent and even-multiplicity roots are detected, excluded with a certificate, or explicitly reported incomplete.
- No exhaustive root or bounded no-go claim is made when isolation is incomplete.
- Exact threshold support is not rejected for lacking positive acceleration margin.
- Negative search language is bounded to the evaluated 0.3â€“4.0 m domain.
- The 10 m reference reports whether it materially changes observed scaling.
- B-002 identities and inventory coherence verify without executing its semantic fixture suite.
- No downstream join or validator invocation exists in Prototype exports.
- No evidence is promoted and no physical build is authorized.

Final outputs remain:

1. Working Hover Closure Planner.
2. Deterministic bounded candidate and Pareto report.
3. Gap/improvement/VOI roadmap.
4. `HOVER_CLOSURE_CANDIDATE_PACKAGE`.
5. Rich four-state `DIAGNOSTIC_MEASUREMENT_REQUEST`.
6. DPM handoff-draft adapter when still applicable.
7. First-experiment brief centered on randomized complete B/I blocks.
8. Independent equation/root verification records.
9. DPM compatibility and B-002 boundary report.
10. Final test, checkpoint, integrity, and acceptance report.
11. Exact nonblocking DPM v0.1.1 detached-join follow-up.

Hard stops remain limited to:

- Wrong workspace.
- Unverifiable pre-edit checkpoint.
- Authoritative identity mismatch.
- Inability to maintain write boundaries.
- Inability to preserve scientific/no-build invariants.
- Unresolved deterministic identity failure.

Do not stop merely because:

- No hover closure is found within the bounded prototype search.
- Root isolation returns an explicit incomplete outcome.
- B-001 remains a handoff draft.
- DPM v0.1.1 follow-up is unfinished.
- Per-result Repository Analyzer adjudication is pending.
- A plugin is unavailable.
- Parent Git is unborn or dirty.
- A test initially fails.
- Search reaches an infeasible region or its declared cap.

No implementation begins until this amended plan is accepted.
