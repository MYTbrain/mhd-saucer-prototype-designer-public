# Hover Closure Decisions

This ledger records binding implementation boundaries. The attached goal at `C:\Users\jarod\.codex\attachments\4ae7875e-cbbb-4820-8f81-2aca0fda0f5e\pasted-text-1.txt` (SHA-256 `FE33AB70DC0FF2DF77C5CBBED58C6C2B62B58006FE22C769DF023897EE2E0FF0`) supersedes conflicting earlier plan or acceptance text.

## D-001 - Bounded objective and wording

The principal search is the serialized 0.3-4.0 m Prototype domain. A negative result may use `no_hover_closure_within_bounded_prototype_search` only when root-isolation and search-budget coverage are complete. Every conclusion identifies the evaluated scale, families, bounds, evidence assumptions, root status, and budget status. Universal architecture claims are prohibited.

## D-002 - Complete-system hover objective and candidate mapping

Hover pressure is derived from complete-system mass and active area: `p_hover = m_complete * g0 / A_active`. Tethered cases exclude the external supply mass but include tether loss, supported tether mass, and contamination flags. Burst and sustained cases include onboard source-power and energy mass in the fixed-point loop.

The 20 Pa / 1-2 N boundary remains diagnostic-only. A candidate-specific hover pressure is mapped separately to the smallest practical stationary diagnostic fixture area and force; the diagnostic reference point may not replace the complete-system requirement.

## D-003 - Primary confirmatory estimator

The primary estimator is:

```text
F_BI = [F(+B,+I) - F(-B,+I) - F(+B,-I) + F(-B,-I)] / 4
```

It is evaluated blockwise from randomized complete four-state blocks. Polarity identities, not display order, bind coefficients. Incomplete blocks remain diagnostic and do not enter the confirmatory mean. B-odd at fixed I, I-odd at fixed B, approximate matched-magnitude `I x B` scaling, and the `J parallel B` null are required secondary diagnostics.

## D-004 - Production randomization belongs to DPM

The Prototype production request specifies the four conditions, complete block/superblock and ordinal balance, magnitude matching, polarity identities, blinding, algorithm/profile identity, `seed_custody_owner = diagnostic_program_manager`, and `seed_commitment_required = true`.

The Prototype does not select, expose, persist, or export the production execution seed, final order, or schedule identity. DPM owns secure seed generation/custody/commitment, final schedule generation and identity, and controlled decoding/unblinding. A fixed seed is permitted only in an explicitly marked synthetic/test fixture.

## D-005 - Single coupling application

Factorized mode uses `sin(theta)` once and excludes orientation from `eta_nonangular`. Aggregate mode receives only `eta_total`. Mixed modes return `COUPLING_MODE_CONFLICT`. Canonical orientation factors and nonangular products are not transformed or applied twice. The pressure-derived bulk-power form is legal only under the declared volume identity; the general current/resistance/voltage/`I^2 R` equations otherwise govern.

## D-006 - Threshold support and positive margin are distinct

Threshold support accepts `F_net >= r * m_complete * g0` within declared absolute/relative tolerances. Positive control margin requires unrounded `T/W > 1.00`. Exact threshold support can therefore be true when positive margin is false. Support at 1.00, 1.20, and 1.50 is reported independently.

## D-007 - Root coverage includes tangent roots

Root isolation preserves every verified algebraic root and searches sign changes, sampled zeros, stationary intervals, and tangent/even-multiplicity minima without bridging nonfinite regions. Unresolved coverage returns `ROOT_ISOLATION_INCOMPLETE`; it cannot become a bounded no-go or final robust ranking.

Local `dM/dm` is `mass_feedback_stability`, with contracting, expanding, marginal, or incomplete values. It is not flight stability. Every root separately reports algebraic closure, physical capacity, mass-feedback classification, robust interval closure, and `flight_stability_not_evaluated`.

## D-008 - Search is staged and budget-explicit

Stage A evaluates all 720 principal architectures at nominal and exact T/W 1.00, 1.20, and 1.50 with algebraic/capacity bounds and an audit record. Stage B runs 32 corners only for nondominated or conservatively unprunable cases, maximum 64. Stage C runs the full 128-point branch scan only for the final Pareto/near-Pareto set, maximum 16. Stage D runs full sensitivity, paired interaction, tangent refinement, and VOI for the selected union.

If more than 64 Stage B cases remain genuinely unprunable or any budget is exhausted before required work completes, return `SEARCH_BUDGET_INCOMPLETE`, record every unprocessed identity and conservative bound, retain valid partial results, and do not fabricate a winner or bounded no-go.

## D-009 - 10 m is a separate escalation lane

The 10 m reference never enters the 0.3-4.0 m principal ranking. Emit `LARGE_SCALE_ESCALATION_REQUIRED` for a threshold-classification change, T/W >= 1.00 only at 10 m, a dominant-limiter change, or at least a 10% best-T/W trend change. A verified hover-positive result remains a full `complete_system_hover_candidate` in the `large_scale_reference` lane. Reports distinguish best small-prototype from best all-scale hover paths.

## D-010 - Complete accounting is explicit

Candidate records distinguish actuator-only, tethered laboratory, onboard burst, onboard sustained, and complete-system scopes. Ledgers include magnetic stored energy/stress/cooling, terminal/current closure and sheath losses, control/communications, onboard source power/energy, and steady heat rejection. Unknown burdens remain typed unknowns except in visibly optimistic screens.

## D-011 - Scientific state remains locked

Accepted model/schema/policy `3.0.0` and canonical identities remain unchanged. Frontier inputs remain contextual. Results cannot promote evidence or authorize a physical build. Required state remains `real_diagnostic_data_required`, `locked_not_authorized`, and `physical_build_authorized = false`.

## D-012 - B-001 remains a nonblocking inbound draft

Unless a newer authoritative Prototype-to-DPM input contract is found, the rich request remains the complete Prototype semantic record and the reduced adapter is labeled `dpm_v0_1_0_handoff_draft`, `prototype_measurement_request_handoff_draft`, and `authoritative = false`. It retains the exact deterministic namespaced union of every accepted/extension measurement and control ID.

## D-013 - B-002 is downstream and provenance-only

B-002 is resolved at the integrity/lineage-contract level by `candidate_measured_evidence_join v1.0.0` for `DPM result -> Repository Analyzer adjudication`. Prototype neither implements nor invokes that contract. It verifies only pinned identities/inventory coherence and absence of downstream join records or validator calls. The positive fixture and all 26 negative semantic fixtures are not run here.

## D-014 - Packages verify offline and fail closed

Candidate and request packages use canonical JSON, safe normalized paths, fixed ZIP metadata and stable compression. Verification rejects duplicate JSON keys/ledger rows, unsafe or case/Unicode-colliding paths, unexpected/missing members, invalid metadata, untrusted/mismatched schemas, semantic-link or ID-union mismatch, execution-seed/order leakage, B-002 downstream content, and no-build violations. Repeat builds from identical inputs must be byte-identical.

## D-015 - UI integration remains thin

The existing eight tabs and true manual overrides remain. One current `StudyResult` feeds every hover-closure view. Stale workflow signatures disable export. UI and CLI distinguish mass-feedback behavior from `flight_stability_not_evaluated`, diagnostic from hover targets, gross from net force, threshold support from positive margin, search completeness, and bounded versus 10 m escalation results.

## D-016 - Recovery and current acceptance state

The external checkpoint under `C:\Users\jarod\Documents\mhd-saucer-prototype-designer-checkpoints\20260712T185045Z` predates implementation and remains the primary recovery record. Its source archive SHA-256 is `27840bae7e86c7a870060329ec5a71b5ba9ff6ab8be99ac45519163305d6b2f1`. Production writes remain confined to the Prototype root and authorized checkpoint; no nested Git repository is permitted.

H6 passed with a resealed external acceptance bundle. The software is accepted with the declared scientific/search condition that Stage B and the separate 10 m robust screen reached their configured limits; no bounded no-go or global winner is therefore emitted.
