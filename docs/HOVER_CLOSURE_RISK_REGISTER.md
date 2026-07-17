# Hover Closure Risk Register

H6 evidence is complete. “Controlled; H6 verified” means the listed design control and its acceptance evidence passed; it does not promote modeled results or authorize a build.

| ID | Risk | Consequence | Control | H6 evidence required | State |
|---|---|---|---|---|---|
| R-001 | Orientation loss is applied twice. | False 16x power penalty. | Mutually exclusive factorized/aggregate modes and one angular factor. | Coupling dimensional/numerical goldens. | Controlled; H6 verified. |
| R-002 | Tangent/even-multiplicity root is missed. | False fixed-point no-go. | Interval residual/derivative evidence, local-minimum search, deterministic refinement, explicit incomplete status. | Tangent, saddle-node, nonroot-minimum, adjacent-root and deduplication tests. | Controlled; H6 verified. |
| R-003 | Nonfinite interval is bridged. | Invalid root/coverage certificate. | Never bridge nonfinite samples; preserve interval disposition. | Nonfinite-gap and outcome-precedence tests. | Controlled; H6 verified. |
| R-004 | Root multiplicity or algebraic roots are hidden. | Wrong design point. | Retain all roots/certificates and reassemble independently. | Zero/one/multiple root and serialization goldens. | Controlled; H6 verified. |
| R-005 | Local `dM/dm` is mislabeled flight stability. | Unsupported safety/control claim. | Use `mass_feedback_contracting/expanding/marginal/incomplete`; report `flight_stability_not_evaluated`. | Types, schema, CLI, UI and package checks. | Controlled; H6 verified. |
| R-006 | Exact weight support is rejected without positive acceleration margin. | False hover-threshold failure. | Separate tolerance-aware support from unrounded T/W positive margin. | Boundary/inside/outside tolerance tests. | Controlled; H6 verified. |
| R-007 | Modeled force is presented as measured. | Evidence promotion. | Mark modeled expectation; preserve real-data and no-build locks. | Schema/package/UI inspection. | Controlled; H6 verified. |
| R-008 | B-only or I-only artifacts masquerade as interaction. | False confirmation. | Four-state `F_BI`, signed identities, blocks, blinding, secondary contrasts and null. | Offset/even/B-only/I-only/order tests. | Controlled; H6 verified. |
| R-009 | Prototype leaks or chooses production randomization. | Unblinding, reconstruction, or custody violation. | Seedless policy; DPM owns seed, commitment, final schedule/identity and decoding; fixed seeds synthetic-only. | No-seed/order production scan and distinct deterministic synthetic-fixture tests. | Controlled; H6 verified. |
| R-010 | Reduced DPM adapter loses IDs. | DPM cannot recover required measurements/controls. | Recompute exact namespaced union from rich sets. | Set-equality, tamper and deterministic serialization tests. | Controlled; H6 verified. |
| R-011 | B-002 is implemented in the wrong direction. | Prototype invokes Repository Analyzer semantics. | Provenance-only pins; prohibit join records and downstream validator calls. | Static/package checks; semantic-fixture execution remains zero. | Controlled; H6 verified. |
| R-012 | Bounded no-go is generalized or emitted from incomplete coverage. | Unsupported universal claim. | Typed bounded language; serialize domain/root/budget status; suppress no-go when incomplete. | Search, CLI, UI and package wording tests. | Controlled; H6 verified. |
| R-013 | Stage B/C limits truncate silently. | Partial search appears exhaustive or fabricates winner. | Conservative pruning; `SEARCH_BUDGET_INCOMPLETE`; retain all unprocessed IDs/bounds. | >64 unprunable, max-16 branch, budget-ledger and no-winner tests. | Controlled; H6 verified; continuation condition remains visible. |
| R-014 | 10 m result is suppressed or contaminates principal ranking. | Best all-scale path lost or small-domain ranking changed. | Separate reference lane and `LARGE_SCALE_ESCALATION_REQUIRED` triggers. | Threshold/limiter/10%/hover-positive lane tests. | Controlled; H6 verified. |
| R-015 | Complete-system burden is omitted or unknown set to zero. | False hover closure. | Explicit magnetic, terminal/current, control, source-energy and steady-thermal ledgers; typed unknowns. | Accounting/constraint/operating-scope tests. | Controlled; H6 verified. |
| R-016 | Diagnostic 20 Pa target substitutes for hover requirement. | Invalid hover candidate. | Compute hover pressure from complete mass/area, then fixture force separately. | Candidate/report/request mapping tests. | Controlled; H6 verified. |
| R-017 | Package output is nondeterministic or verifier trusts hostile content. | Identity/audit failure. | JCS, fixed ZIP metadata, trusted embedded schemas, strict member inventory, duplicate/path checks. | Two-pass regeneration plus duplicate-key/path/member/metadata/schema tamper tests. | Controlled; H6 verified. |
| R-018 | UI mixes stale inputs with current solver results. | Inconsistent views/exports. | One `StudyResult`, workflow signature and stale export lock; preserve manual overrides. | AppTests and headless health. | Controlled; H6 verified. |
| R-019 | Accepted/read-only inputs are modified. | Provenance loss. | Pinned hashes, context-only Frontier, authorized write roots. | Pre/post source and write-boundary audits. | Controlled; H6 verified. |
| R-020 | Recovery or acceptance bundle is stale. | No reliable rollback or false H6 record. | Reverify pre-edit checkpoint; regenerate/reseal acceptance evidence only after new gates. | Archive rehash and sorted acceptance manifest. | Controlled; H6 verified. |
| R-021 | Planner enables unsafe construction. | Electrical, plasma, magnetic or thermal hazard. | Measurement envelopes only; locked no-build state; professional authorization required. | Schema/package/document audit. | Controlled; H6 verified. |
| R-022 | Independent verifier shares production error. | Common-mode equation/root defect. | Wolfram preferred; isolated symbolic/high-precision fallback with no production imports. | New independent transcript and root-by-root comparison. | Controlled; H6 verified with fallback. |

## Acceptance rule

An open validation item is not automatically a blocker. A hard stop exists only for wrong workspace, unverifiable checkpoint, authoritative mismatch, unauthorized write, lost scientific/no-build state, irreconcilable dimensional inconsistency, or unresolved deterministic identity failure.
