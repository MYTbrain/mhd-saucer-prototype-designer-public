# DPM Measurement-Request Integration

## Direction and authority

This integration covers only:

`Prototype Designer -> DPM measurement request`

At implementation start, no newer authoritative inbound DPM contract was present. The integration therefore emits a complete rich parent request and a reduced compatibility adapter for the existing DPM v0.1.0 handoff draft.

This integration does not implement:

`DPM result -> Repository Analyzer adjudication`

That downstream direction is governed by the read-only B-002 `candidate_measured_evidence_join v1.0.0` companion contract.

## Pinned DPM snapshot

- HEAD: `068671a02431cab5dfd6ab9ebb003740059beab5`
- Tag/package: `v0.1.0 / 0.1.0`
- Handoff-draft request schema SHA-256: `81d0daf479d6709724a9dc1211128e203c53555a0110e11abaf827c5409ca194`
- Entity implementation SHA-256: `fc1ec0a14fe0f39aba36dfbac6450d5fe25a1faf2deba38340ea9f7c4dd39e92`
- Schema registry SHA-256: `60725ec81532bf82e99f6f4fbf2f40b6c88cf269aa31351fdac9ead400c120eb`

B-001 is nonblocking. If a newer authoritative Prototype-to-DPM input contract appears, it requires an explicit compatibility review; B-002 does not substitute for it.

## Rich `DiagnosticMeasurementRequestV1`

The rich schema version is `1.0.0`. It preserves the complete scientific and analysis intent:

- All four signed B/I states.
- Equal-magnitude B and I requirements.
- Balanced randomized complete-block and superblock/ordinal-balance policies.
- Required block and superblock identity fields in the future DPM execution record.
- Randomization algorithm/profile identity.
- `seed_custody_owner = diagnostic_program_manager`.
- `seed_commitment_required = true`.
- No plaintext production execution seed, final condition order, or Prototype-generated schedule identity.
- Separate magnetic- and current-polarity identities.
- Blinding and post-lock decoding requirements; DPM owns the production label mapping and decoding record.
- Primary formula ID `four_state_bi_interaction_contrast_v1`.
- Coefficients bound to `B_POS_I_POS`, `B_NEG_I_POS`, `B_POS_I_NEG`, `B_NEG_I_NEG`.
- Blockwise estimate and block-as-analysis-unit rule.
- Secondary B-odd and I-odd decompositions and approximate `I x B` scaling.
- Required `J parallel B` null.
- Separate diagnostic-only target and candidate hover pressure derived from complete mass/area, plus fixture-force mapping.
- Complete root set and root-isolation status.
- Tolerance-aware threshold support and separate positive control margin.
- Accepted and extension measurement/control identifiers.
- Accepted institutional-input and expected-table identifiers.
- Operating envelopes, accepted versus modeled/unknown inputs, role IDs, artifact classes, uncertainty/pilot-noise objectives, and positive/null/artifact update rules.
- Complete ledgers and selected candidate role identity.
- Root/search-budget completeness and mass-feedback semantics with `flight_stability_not_evaluated`.
- Production/no-build/authority fields.
- Manifest and checksums in the exported package.

The primary estimator is:

```text
F_BI = [F(+B,+I) - F(-B,+I) - F(+B,-I) + F(-B,-I)] / 4
```

The point estimate is the arithmetic mean of complete blockwise contrasts. Standard error is based on the sample standard deviation of blockwise contrasts divided by the square root of the complete-block count. Incomplete blocks remain diagnostic records and do not enter the confirmatory estimate.

Repeat count is not invented by the adapter; the rich request records `derived_from_measured_pilot_variance_not_fixed`.

## Production seed custody and synthetic fixtures

The Prototype exports a seedless policy request that DPM can accept while generating a protected execution seed. DPM owns secure seed generation, custody, commitment, final schedule generation, schedule identity, and controlled decoding/unblinding. The Prototype cannot reconstruct production condition order from the exported request.

A fixed seed is legal only in an explicitly labeled synthetic/test fixture. Tests may prove fixture determinism and distinct seed behavior, but fixture seeds and generated orders must not enter a production request package.

## Identifier preservation

The rich request keeps four disjoint identifier collections:

```text
accepted_measurement_ids
accepted_control_ids
confirmatory_extension_measurement_ids
confirmatory_extension_control_ids
```

The reduced `requested_measurements` field is the deterministic ordered union:

```text
measurement:<accepted measurement ID>
measurement:<confirmatory extension measurement ID>
control:<accepted control ID>
control:<confirmatory extension control ID>
```

Every identifier is retained exactly. No ID may be truncated, summarized, deduplicated across namespaces, or replaced with prose.

## Reduced DPM v0.1.0 adapter

Compatibility metadata labels the adapter:

- Profile: `dpm_v0_1_0_handoff_draft`
- Authority: `prototype_measurement_request_handoff_draft`
- `authoritative = false`
- `physical_build_state = locked_not_authorized`

The reduced payload validates against the pinned external draft schema when it is present and its SHA-256 matches. The fallback bundled schema preserves the same profile for standalone verification.

The reduced diagnostic target remains:

```text
target_pressure_Pa = 20
target_force_N = 2
active_area_m2 = 0.10
```

This is explicitly diagnostic-only. The candidate-specific hover requirement remains in the rich parent request. The reduced `scientific_question` names the randomized four-state `F_BI` objective and rich request identity without attempting to serialize the full estimator as prose.

## Package contents

The measurement-request ZIP contains canonical rich and reduced request records, schema copies, provenance/compatibility metadata, a manifest, and a SHA-256 checksum ledger. Paths and JSON are deterministic; ZIP metadata is fixed.

Offline verification uses the package's trusted embedded schemas and strict canonical parsing. It rejects duplicate JSON keys or manifest/checksum rows, unsafe/non-normalized/case- or Unicode-colliding paths, incorrect ZIP metadata, incomplete/extra inventories, schema or semantic-link mismatch, and a reduced ID union not exactly recomputed from the rich request.

The package must not contain:

- A `candidate_measured_evidence_join` record.
- A Repository Analyzer adjudication receipt.
- An import or invocation of the downstream validator.
- A claim that future per-result repository adjudication is complete.
- Physical-build authorization.
- A plaintext production seed, final execution order, or Prototype-owned final schedule identity.

## Correct B-002 acceptance boundary

Prototype acceptance may:

- Rehash the B-002 release ZIP and pinned contract artifacts.
- Verify ZIP, manifest, and checksum inventory coherence.
- Verify schema, receipt schema, validator, registry, hash-scope, compatibility-report, and integration-note identities.
- Assert the Prototype request package contains no downstream join record.
- Statically assert measurement-request export neither imports nor invokes the downstream validator.

Prototype acceptance must not execute the Repository Analyzer positive fixture or any of its 26 negative semantic fixtures. Those semantics belong to the contract owner.

## Exact DPM v0.1.1 follow-up

The nonblocking follow-up is a detached DPM result export that can later be paired with a Prototype candidate/request identity and submitted to Repository Analyzer under `candidate_measured_evidence_join v1.0.0`. It is downstream of measurement execution and outside this repository's request-export implementation.

## H6 verification results

- [x] Rich request validates against schema `1.0.0`.
- [x] Reduced payload validates against the pinned DPM draft schema.
- [x] Namespaced union exactly equals the four rich ID sets.
- [x] `F_BI`, polarity identities, blinding policy, secondary/null fields, hover mapping, and search completeness survive deterministic serialization.
- [x] Production packages contain no plaintext seed, final order, or Prototype-generated schedule identity.
- [x] Synthetic fixture schedules are deterministic and distinct fixture seeds can yield distinct schedules without altering production policy.
- [x] Request builds A/B are byte-identical: `13,907` bytes, SHA-256 `c16c2b37e6c378079b3f336f10c0908e0209791b4274320d11303fd7eb07a950`.
- [x] Offline verification and duplicate/path/metadata/member/schema/semantic tamper tests pass.
- [x] No downstream join/receipt record or downstream validator import/call exists.
- [x] `semantic_fixtures_executed = false`; the B-002 semantic suite was not executed.
- [x] `real_diagnostic_data_required` and all no-build locks remain preserved.

B-001 remains the explicitly non-authoritative inbound draft adapter. The exact nonblocking DPM v0.1.1 follow-up is a detached measured-result export for later Repository Analyzer submission; it is not part of Prototype measurement-request export.
