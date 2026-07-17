/goal Implement the accepted **Final Amended Hover Closure Planner and DPM Measurement-Request Plan** from the immediately preceding Plan-mode turn in the current MHD Saucer Prototype Designer workspace.

This is the implementation run. Do not reopen planning, produce another replacement plan, or ask the user to reconfirm routine architectural choices.

Continue autonomously until H0–H6, deterministic package export, CLI and thin-UI integration, independent acceptance, and the final external acceptance bundle satisfy the accepted plan’s definition of done, or until a genuine hard stop defined below is reached.

The requirements in this Goal prompt are binding. Where this prompt conflicts with wording in the accepted Plan-mode response, this prompt supersedes that conflicting wording.

MODEL / TASK SETTINGS

Use:

Model: 5.6 Sol
Effort: Ultra
Speed: Fast

Keep Fast mode enabled.

ACTIVE WORKSPACE

The only writable production root is:

C:\Users\jarod\Documents\MHD\mhd-saucer-prototype-designer

Read-only inputs include:

C:\Users\jarod\Documents\MHD
excluding the writable Prototype Designer subdirectory

C:\Users\jarod\Documents\mhd-diagnostic-program-manager

C:\Users\jarod\Documents\MHD\contracts\repository_analyzer\
candidate_measured_evidence_join\v1.0.0

Never write outside the Prototype Designer subdirectory except for the single authorized external checkpoint tree:

C:\Users\jarod\Documents\
mhd-saucer-prototype-designer-checkpoints\<UTC timestamp>\

Do not:

- create a nested .git repository;
- stage, commit, clean, reset, rebase, or otherwise modify the unborn/dirty parent MHD Git repository;
- write into the DPM repository;
- write into Repository Analyzer contracts, exports, registries, source corpora, or accepted packages;
- discard or reset the completed Prototype UX cleanup;
- auto-adopt upstream files that change after the run’s pinned snapshot.

The state of the parent MHD Git repository is not a blocker. Evaluate workspace changes only within the Prototype Designer subdirectory and the authorized external checkpoint tree.

DURABLE PROGRAM OBJECTIVE

Extend the existing Prototype Designer into a deterministic, evidence-bounded, complete-system Hover Closure Planner that:

1. searches the bounded 0.3–4.0 m prototype domain;
2. evaluates tethered hover, burst untethered hover, and sustained untethered hover;
3. includes complete force, mass, power, thermal, magnetic, terminal, current-closure, momentum, tether, control, and onboard-energy burdens;
4. may honestly conclude that no evidence-bounded candidate closes hover;
5. identifies the best bounded candidate, best upper-limit candidate, limiting variables, required improvement factors, and highest-value measurement;
6. produces a deterministic HOVER_CLOSURE_CANDIDATE_PACKAGE;
7. produces a rich, four-state DIAGNOSTIC_MEASUREMENT_REQUEST and the applicable one-way DPM adapter;
8. preserves the accepted scientific state and no-build lock.

The 20 Pa / 1–2 N boundary is diagnostic-only. It is not the hover objective, optimization cap, or evidence of hover.

The primary design question is:

Can any evaluated MHD architecture produce net external lift sufficient to support the complete operating mass, with credible power, thermal, magnetic, terminal, current-closure, momentum-transfer, structural, control, and energy-source closure?

The tool must be allowed to return:

no_hover_closure_within_bounded_prototype_search

without treating that result as a software failure.

FIXED SCIENTIFIC AND AUTHORITY STATE

Unless the pinned live accepted package proves an authorized change, preserve:

model_version: 3.0.0
schema_version: 3.0.0
decision_policy_version: 3.0.0
production_outcome: real_diagnostic_data_required

provisional_checkout:
  pressure_Pa: 20
  area_m2: [0.05, 0.10]
  equivalent_force_N: [1, 2]

confirmatory_boundary:
  status: unresolved
  pressure_Pa: null

physical_build_state: locked_not_authorized
physical_build_authorized: false

The Prototype Designer may perform exploratory design analysis, expose uncertainty, rank candidates, identify evidence gaps, and export measurement requests.

It may not:

- promote evidence;
- modify canonical scientific state;
- modify accepted frontier intelligence;
- modify Repository Analyzer adjudication state;
- authorize physical construction;
- present modeled closure as accepted evidence;
- output hazardous apparatus-construction instructions.

FIRST ACTIONS — BEFORE PHYSICS EDITS

1. Verify the active path resolves exactly to:

   C:\Users\jarod\Documents\MHD\mhd-saucer-prototype-designer

2. Record:

   - resolved workspace root;
   - parent Git root, branch, and HEAD presence;
   - Prototype-only file status;
   - current package/model/schema versions;
   - current baseline commands and test counts;
   - current UX/manual-override behavior;
   - current accepted-package registry selection;
   - current accepted scientific-state hash;
   - current Frontier pins;
   - DPM v0.1.0 checkpoint/tag/wheel and measurement-request contract identity;
   - candidate_measured_evidence_join v1.0.0 registry, schema, validator, release ZIP, hash-scope, manifest, checksum, and DPM v0.1.1 integration-note identities.

3. Create the authorized external checkpoint at:

   C:\Users\jarod\Documents\
   mhd-saucer-prototype-designer-checkpoints\<YYYYMMDDTHHMMSSZ>\

   It must contain:

   - source archive;
   - sorted normalized SHA-256 tree manifest;
   - archive SHA-256 and size;
   - workspace/Git status;
   - pinned external-source identities;
   - baseline commands and results;
   - exact exclusion inventory;
   - later, an acceptance\ subdirectory containing final reports, logs, hashes, and write-boundary audit.

   Exclude:

   - .venv;
   - __pycache__;
   - .pytest_cache;
   - .mypy_cache;
   - .ruff_cache;
   - build;
   - dist;
   - *.egg-info;
   - generated packages;
   - temporary files;
   - local or external prior checkpoints.

   Verify the checkpoint before making implementation changes.

4. Save the accepted Plan-mode response verbatim as:

   docs/HOVER_CLOSURE_EXECUTION_PLAN.md

5. Create or update:

   docs/HOVER_CLOSURE_PROGRESS.md
   docs/HOVER_CLOSURE_DECISIONS.md
   docs/HOVER_CLOSURE_BLOCKERS.md
   docs/HOVER_CLOSURE_RISK_REGISTER.md
   docs/HOVER_CLOSURE_EVIDENCE_MAP.md
   docs/HOVER_CLOSURE_WOLFRAM_VERIFICATION.md
   docs/DPM_MEASUREMENT_REQUEST_INTEGRATION.md

6. Run the existing focused and full baseline tests, Ruff, formatting, mypy, package import, and Streamlit/AppTest or health checks before changing production physics.

7. Pin byte-identical snapshots of only the external files actually consumed. Record their exact hashes. Never use changing upstream files at runtime.

8. Bump the Prototype package to 0.2.0 and introduce:

   hover_closure_model_version = 1.0.0
   hover candidate schema = 1.0.0
   rich diagnostic request schema = 1.0.0

   Preserve accepted scientific model/schema/policy 3.0.0.

PINNED CONTRACT BOUNDARIES

Pin the accepted scientific package and Frontier context specified in the accepted plan.

Pin DPM v0.1.0 read-only at:

C:\Users\jarod\Documents\mhd-diagnostic-program-manager

Known release anchors:

checkpoint:
068671a02431cab5dfd6ab9ebb003740059beab5

tag:
v0.1.0

wheel SHA-256:
e144ae911fdb20a11e2f34f3ee8865b674d493665771a1612c4e425d86b4f261

At implementation start, inspect DPM for an authoritative Prototype-to-DPM measurement-request input contract.

If an authoritative input contract exists:

- pin it;
- conform to it;
- document compatibility.

If no authoritative input contract exists:

- retain the rich internal request;
- emit a one-way adapter validated against the pinned
  dpm_v0_1_0_handoff_draft schema;
- label the adapter and manifest as handoff_draft / non-authoritative;
- do not claim DPM acceptance or ingestion;
- treat B-001 as a nonblocking integration condition.

B-002 is resolved upstream through:

contract:
candidate_measured_evidence_join

contract_version:
v1.0.0

read-only root:
C:\Users\jarod\Documents\MHD\contracts\repository_analyzer\
candidate_measured_evidence_join\v1.0.0

release ZIP SHA-256:
565cf7350c4850d45fe1d71d99c24f7c0b2b06b3daa037b6d9a6a685ce8fc795

schema SHA-256:
8fc66b3371d1d8653f58650127ca56d53d2ad9488439c4173b1ad0b37106054e

validator SHA-256:
0cdae0ec4e6a973e4d4f9a25276471fbf909e2b71f306a2c6405ae129602aca4

Treat that contract as read-only downstream provenance only.

It governs:

DPM result
→ Repository Analyzer adjudication

It does not govern:

Prototype Designer
→ DPM measurement request

Do not implement, emit, invoke, or expose a candidate_measured_evidence_join record or validator in the Prototype request workflow.

For Prototype acceptance, verify only:

- release ZIP identity;
- manifest/checksum inventory coherence;
- schema, receipt-schema, validator, registry, hash-scope, compatibility-report, and integration-note identities;
- absence of downstream join records from Prototype packages;
- absence of downstream-validator imports or invocation from measurement-request export.

Do not rerun the Repository Analyzer’s full positive and 26-negative semantic fixture suite.

Record the exact narrow DPM v0.1.1 downstream adapter follow-up, but do not implement it in the Prototype Designer.

BINDING SCIENTIFIC REQUIREMENTS

A. PRIMARY CONFIRMATORY ESTIMATOR

Use the four-state B/I interaction as the primary DPM-compatible estimator:

F_BI =
[
  F(+B,+I)
  - F(-B,+I)
  - F(+B,-I)
  + F(-B,-I)
] / 4

Use randomized complete blocks, with each valid block containing all four states exactly once.

Treat the block as the independent analysis unit.

Retain only as secondary diagnostics:

- B-odd contrast at fixed current;
- I-odd contrast at fixed magnetic field;
- approximate I*B scaling at matched magnitudes;
- J parallel B null.

No B-only, I-only, B-even, or I-even term may be presented as the primary interaction effect.

B. RANDOMIZATION AND SEED CUSTODY — OVERRIDES CONFLICTING PLAN TEXT

The Prototype Designer must not select, expose, persist, or export the real production execution randomization seed.

Any accepted-plan wording requiring a pinned production seed or final schedule identity in the Prototype request is superseded.

The Prototype-owned randomization specification contains:

- all four B/I conditions;
- complete-block rule;
- block and superblock balance;
- ordinal-position balance;
- equal-magnitude B and I policy;
- polarity-identity requirements;
- blinding requirements;
- randomization algorithm/profile identity;
- seed_custody_owner = diagnostic_program_manager;
- seed_commitment_required = true.

The DPM owns:

- secure generation of the production execution seed;
- seed custody;
- seed commitment;
- final schedule generation;
- schedule identity;
- controlled decoding and unblinding.

A fixed seed is allowed only in explicitly marked synthetic/test fixtures. It must never appear in a production measurement-request package.

Add tests proving:

- production packages contain no plaintext seed;
- synthetic fixtures remain deterministic;
- Prototype exports cannot reconstruct condition order;
- DPM can accept one policy request while generating distinct protected execution seeds.

C. HOVER THRESHOLD

For target T/W ratio r:

F_required = r * m_complete * g0

Threshold support is:

F_net >= F_required

within serialized absolute and relative numerical tolerances.

Positive control margin is separate:

T/W > 1.00

Report independently:

- supports_tw_1_00;
- supports_tw_1_20;
- supports_tw_1_50;
- positive_control_margin;
- threshold_only;
- unrounded T/W;
- force residual;
- tolerances used.

D. COUPLING CONVENTION

Apply orientation and every nonangular coupling factor exactly once.

Factorized production mode:

g_orientation = sin(theta)

eta_nonangular =
    field_overlap
    * current_closure
    * neutral_transfer
    * external_force_transfer

p_net =
    J
    * B
    * delta
    * g_orientation
    * eta_nonangular

F_net = p_net * A_force

Where the electrical/force geometry identity is valid:

P_bulk =
    A_force * p_net^2
    / (
        sigma
        * B^2
        * delta
        * g_orientation^2
        * eta_nonangular^2
      )

Aggregate mode may use eta_total = g_orientation * eta_nonangular, but it may not also receive factorized or angular fields.

Mixed modes return:

COUPLING_MODE_CONFLICT

Add tests proving:

- perfect-coupling identities;
- halving one coupling factor quadruples required bulk ohmic power at fixed net pressure;
- orientation is not double-counted;
- equivalent factorized and aggregate inputs agree;
- mixed modes fail closed.

E. NET EXTERNAL FORCE AND COMPLETE ACCOUNTING

Do not count:

- magnetic pressure as lift;
- internal Lorentz-force cancellation as propulsion;
- offboard hardware as massless in self-powered hover;
- unknown burdens as zero outside explicitly labeled optimistic lower-bound screens.

Complete-system accounting must include, as applicable:

- structure and containment;
- magnets, magnetic structure, stored energy, stress, and cooling;
- plasma generation, sustainment, gas/seed handling;
- electrodes or inductive drive;
- current returns and terminal/sheath losses;
- pulse power, switching, and conversion;
- thermal storage and steady heat rejection;
- sensors, controls, shielding, and communications;
- tether mass/loss for tethered scenarios;
- onboard source power and energy mass for self-powered scenarios;
- documented momentum/control-volume closure or an explicit lower-bound audit.

The tool must distinguish:

- actuator-only;
- externally powered laboratory/tethered;
- onboard burst;
- onboard sustained;
- complete-system hover.

F. ROOT ISOLATION AND MASS FEEDBACK

Preserve and implement the accepted plan’s complete simple-root and tangent/even-multiplicity isolation.

Do not claim exhaustive root coverage when a tangent root cannot be excluded.

Use:

ROOT_ISOLATION_INCOMPLETE

when the bounded method cannot verify or exclude a root.

Enumerate, deduplicate, independently reassemble, verify, and serialize every discovered root.

The dM/dm classification is:

mass_feedback_stability

Use labels such as:

- mass_feedback_contracting;
- mass_feedback_expanding;
- mass_feedback_marginal;
- mass_feedback_incomplete.

The condition abs(dM/dm) < 1 means the mass-sizing feedback map is locally contracting. It does not establish flight, aerodynamic, attitude, plasma, control, or structural-dynamic stability.

Report separately:

- algebraic_closure_verified;
- physical_capacity_constraints_passed;
- mass_feedback_stability;
- robust_interval_closure;
- flight_stability_not_evaluated.

Preserve all verified algebraic roots regardless of contraction status.

A mass-feedback-expanding root may be reported as mathematical closure, but it cannot be the primary robust hover candidate without a separate bounded-margin justification.

G. BOUNDED SEARCH LANGUAGE

For the principal 0.3–4.0 m search, use:

no_hover_closure_within_bounded_prototype_search

Do not make universal architecture claims.

Every negative conclusion must serialize:

- evaluated diameter range;
- architecture families;
- parameter bounds;
- evidence assumptions;
- root-isolation status;
- search-budget status.

Incomplete root isolation or exhausted search budget cannot become a bounded no-go conclusion.

BINDING STAGED SEARCH BUDGET — OVERRIDES CONFLICTING PLAN TEXT

Do not evaluate 32 corners and a 128-point T/W branch scan for all 720 architectures. That exceeds the accepted study budget.

Use this deterministic staged search.

STAGE A — ALL 720 ARCHITECTURES

For every architecture:

- evaluate algebraic dimensional, force, current, voltage, power, energy, thermal, magnetic-stress, momentum, and capacity bounds;
- evaluate the nominal point;
- evaluate exact T/W thresholds 1.00, 1.20, and 1.50;
- derive conservative optimistic upper bounds and pessimistic lower bounds;
- retain a complete audit record.

Prune an architecture only when conservative proof shows it cannot:

- reach threshold support;
- improve the current Pareto set;
- improve the evidence-distance frontier;
- provide higher diagnostic information gain.

STAGE B — ROBUST CORNERS

Run the 32 serialized interval corners only for candidates that remain nondominated or cannot be conservatively pruned.

Default maximum retained set:

64 candidates

If more than 64 candidates remain genuinely unprunable:

- do not truncate arbitrarily;
- return SEARCH_BUDGET_INCOMPLETE;
- record every unprocessed identity and conservative bound;
- continue all valid partial reporting without fabricating a winner.

STAGE C — FULL T/W BRANCH SCAN

Run the 128-point branch-aware T/W scan and transition refinement only for the final Pareto/near-Pareto set.

Default maximum:

16 candidates

All other candidates retain exact 1.00, 1.20, and 1.50 evaluations from Stage A.

STAGE D — SENSITIVITY, INTERACTIONS, TANGENT REFINEMENT, AND VOI

Run full OAT, paired interactions, detailed tangent-root isolation, and detailed VOI only for:

- final Pareto candidates;
- the selected diagnostic candidate;
- the best evidence-bounded upper-limit candidate;
- any candidate whose 10 m reference changes closure classification.

Count every complete fixed-point solve, corner solve, branch point, transition refinement, tangent refinement, and sensitivity solve against the serialized study budget.

Never fabricate a winner when the budget is exhausted.

10 M LARGE-SCALE ESCALATION — OVERRIDES CONFLICTING PLAN TEXT

The principal ranking remains the bounded 0.3–4.0 m prototype search.

The 10 m case remains separately labeled and does not silently enter the small-prototype Pareto ranking.

However, if the 10 m reference:

- changes threshold-support classification;
- produces T/W >= 1.00 when no 0.3–4.0 m candidate does;
- changes the dominant limiter;
- or improves best T/W by at least 10% relative to the bounded-domain trend;

emit:

LARGE_SCALE_ESCALATION_REQUIRED

If the 10 m case has a verified complete-system hover solution, preserve it as:

candidate_class = complete_system_hover_candidate
search_lane = large_scale_reference

It must appear in a separate large-scale escalation report and may be reported as the scientifically best hover path across all evaluated scales.

Report separately:

- best small-prototype candidate;
- best complete-system hover candidate across all evaluated scales;
- whether larger-scale follow-up is required.

Do not suppress a hover-positive 10 m result because it is outside the 0.3–4.0 m principal ranking.

REQUIRED CANDIDATE CLASSES AND OUTPUTS

Produce and distinguish:

1. DIAGNOSTIC CANDIDATE

   Optimized for the clearest, artifact-resistant four-state B/I measurement.

   It may use the current 20 Pa / 1–2 N diagnostic boundary.

2. HOVER-PRESSURE CANDIDATE

   Maps complete-system mass and area to candidate-specific hover pressure, then maps that pressure to the smallest practical stationary fixture force.

3. COMPLETE-SYSTEM HOVER CANDIDATE

   Requires net external force sufficient for complete-system weight after all operating burdens.

4. NO-CLOSURE / UPPER-LIMIT RESULT

   If no accepted-range candidate closes hover, report:

   - best evidence-bounded upper bound;
   - smallest required improvement combination;
   - limiting variables;
   - exact no-go thresholds;
   - best diagnostic experiment for discriminating the path.

For each retained candidate report:

- complete-system mass;
- active area;
- required hover force and pressure;
- gross and net external force;
- nominal and robust T/W;
- T/W 1.00, 1.20, and 1.50 support;
- positive control margin;
- N/kg and N/kW;
- peak and average power;
- external and onboard variants;
- B, J, sigma, delta, coupling, voltage, current, pulse, and duty;
- current-closure and terminal assumptions;
- magnet mass, stored energy, stress, and cooling;
- thermal storage/rejection margin;
- evidence status and provenance;
- required improvement factors;
- dominant sensitivities and interactions;
- evidence distance;
- no-go thresholds;
- highest-value measurement;
- consequence of positive, null, and artifact-dominated results;
- diagnostic-to-hover scale mapping;
- root-isolation and search-budget completeness;
- mass-feedback status;
- flight_stability_not_evaluated.

DPM MEASUREMENT REQUEST

Produce a rich DiagnosticMeasurementRequestV1 containing:

- accepted scientific-package identity;
- selected hover-candidate identity;
- all four B/I states;
- complete-block and superblock policy;
- polarity identities;
- blinding policy;
- primary F_BI formula and coefficient order;
- blockwise contrast rule;
- secondary B-odd and I-odd decompositions;
- approximate I*B scaling request;
- J-parallel-B null;
- diagnostic target and candidate-specific hover target as separate fields;
- active area and fixture-force mapping;
- B, I, J, sigma, delta, coupling, voltage, power, pulse, and duty envelopes;
- accepted versus modeled/unknown inputs;
- measurement, control, role, institutional-input, and expected-table identifiers;
- artifact classes;
- uncertainty and pilot-noise objectives;
- positive/null/artifact update rules;
- seed custody policy owned by DPM;
- seed commitment requirement;
- no plaintext execution seed;
- root/search completeness;
- no-build and authority fields;
- manifest, checksums, and deterministic identity.

If the DPM input remains handoff-draft only, emit the reduced one-way adapter with:

profile:
dpm_v0_1_0_handoff_draft

authority:
prototype_measurement_request_handoff_draft

authoritative:
false

physical_build_state:
locked_not_authorized

The reduced adapter must keep:

target_pressure_Pa = 20
target_force_N = 2
active_area_m2 = 0.10

and explicitly identify that target as diagnostic-only through the rich parent identity and manifest.

The reduced requested_measurements field must preserve the deterministic namespaced union of every accepted and confirmatory extension measurement/control identifier. Do not replace identifiers with prose or truncate them.

DETERMINISTIC PACKAGES

Produce:

HOVER_CLOSURE_CANDIDATE_PACKAGE

and:

DIAGNOSTIC_MEASUREMENT_REQUEST

Use:

- RFC 8785/JCS semantic JSON;
- sorted normalized paths;
- non-self-referential identities;
- complete payload inventories;
- SHA-256;
- fixed ZIP timestamps and permissions;
- stable compression;
- no ambient timestamps in semantic content;
- deterministic study identity;
- duplicate-key rejection;
- unsafe/case-colliding path rejection;
- byte-identical regeneration from identical inputs.

Required CLI:

mhd-saucer hover-closure run
mhd-saucer hover-closure export-candidate
mhd-saucer hover-closure export-measurement-request
mhd-saucer hover-closure verify-package

Export commands consume a completed StudyResult and must not recompute from hidden defaults.

THIN UI

Preserve the existing eight tabs and completed UX cleanup:

- Start Here
- Compare
- Explore
- Heatmaps
- Candidates
- Measurement Plan
- Scientific Status
- Advanced

Do not conduct another broad UI redesign.

Use one shared current StudyResult.

Make these distinctions impossible to miss:

- diagnostic checkout versus hover requirement;
- selected candidate versus live controls;
- gross force versus net external force;
- actuator-only versus complete-system accounting;
- external versus onboard power;
- accepted versus modeled/exploratory inputs;
- nominal versus robust interval;
- mechanism detected versus hover closed;
- threshold support versus positive control margin;
- mass-feedback status versus flight stability;
- bounded small-prototype result versus 10 m escalation.

When controls differ from the completed study signature:

- mark results stale;
- disable export;
- require explicit rerun;
- never present stale session values as current.

PLUGIN USE

Use installed plugins deliberately.

Wolfram:

- use as the independent equation, dimensional, magnetic-energy/stress, fixed-point, threshold, and selected optimization verifier;
- persist queries, assumptions, equations, and golden vectors.

Elicit:

- use only for one specifically identified unresolved parameter after exhausting accepted Repository inputs;
- save a candidate-source memo for Repository Analyzer review;
- never widen accepted ranges or promote evidence.

GitHub:

- do not create, push, publish, or open a PR without an existing unambiguous authorized remote.

Linear:

- use only if an existing unambiguous Prototype Designer project is already available;
- otherwise maintain local durable records and continue.

Codex Security:

- do not invoke;
- do not create a security reviewer;
- use ordinary tests and one bounded final integrity review.

SUBAGENTS

Use these six logical read-only roles:

- current_state_mapper
- physics_closure_verifier
- evidence_boundary_mapper
- optimization_reviewer
- dpm_contract_mapper
- acceptance_auditor

Use at most three workers concurrently plus the root coordinator; run them in waves if necessary.

The root coordinator owns all writes, production equations, search bounds, schemas, stable IDs, versions, packages, and merges.

Do not allow concurrent agents to edit the same physics, optimization, schema, package, identity, or UI files.

MILESTONE EXECUTION

H0 — PRESERVATION AND PINNING

- external checkpoint;
- baseline;
- source pins;
- DPM input inspection;
- B-002 provenance pinning;
- durable records;
- versioning.

Gate:

- verified external checkpoint;
- baseline green;
- all consumed hashes verified;
- no upstream writes.

H1 — COMPLETE-SYSTEM PHYSICS AND FIXED POINTS

- typed domain;
- coupling union;
- force/electrical/mass/power/thermal/magnetic/momentum ledgers;
- threshold semantics;
- simple and tangent root isolation;
- mass-feedback classification;
- Wolfram goldens.

Gate:

- dimensional, coupling, accounting, threshold, root, tangent, and no-false-lift tests pass.

H2 — STAGED CANDIDATE SEARCH

- Stage A all 720;
- Stage B robust corners;
- Stage C branch scans;
- Stage D sensitivities/VOI;
- comparator and ideal upper-bound lanes;
- Pareto behavior;
- search-budget completeness;
- 10 m escalation lane.

Gate:

- deterministic rerun;
- budget accounting;
- no fabricated winner;
- bounded no-go language;
- large-scale escalation behavior.

H3 — HOVER CLOSURE PLANNER

- current/required tables;
- improvement factors;
- no-go thresholds;
- evidence-distance map;
- OAT and interactions;
- VOI;
- positive/null/artifact consequence mapping;
- scale-down measurement ladder;
- selected first diagnostic experiment.

Gate:

- every retained candidate has a complete roadmap and hover mapping.

H4 — PACKAGES AND DPM REQUEST

- rich candidate schema;
- rich request schema;
- deterministic package builder/verifier;
- actual inbound DPM adapter only;
- seed-custody correction;
- B-002 separation;
- no-build metadata.

Gate:

- byte-identical regeneration;
- schema validation;
- no seed leakage;
- no downstream join invocation;
- package tampering failures.

H5 — CLI AND THIN UI

- four CLI commands;
- CLI end-to-end workflow;
- thin integration into existing tabs;
- stale-signature/export protection;
- AppTest/headless boot.

Gate:

- CLI/API parity;
- UI state synchronization;
- existing UX/manual overrides preserved.

H6 — FINAL ACCEPTANCE

- all focused/full tests;
- Ruff;
- formatting;
- strict mypy;
- package build/import;
- headless Streamlit health;
- two-pass deterministic package regeneration;
- consumed-source rehash;
- write-boundary audit;
- identity-only B-002 checks;
- one read-only acceptance_auditor pass;
- repair accepted findings;
- final external acceptance bundle.

AUTONOMOUS MILESTONE LOOP

For every milestone:

inspect
→ delegate bounded read-only reviews
→ implement
→ run focused tests
→ repair
→ run milestone gate
→ update durable records
→ create a verified external checkpoint
→ continue

Do not stop after scaffolding, one equation, one candidate, one chart, one package, or one passing test subset.

Choose conservative defaults for routine ambiguities and record them.

Resume from durable records after context compaction.

Do not ask the user to choose routine libraries, field names, internal layouts, or UI details.

TEST REQUIREMENTS

At minimum test:

1. dimensional consistency;
2. eta-aware MHD and ohmic identities;
3. no orientation/coupling double penalty;
4. magnetic pressure not counted as lift;
5. internal-force cancellation excluded;
6. complete mass and power inclusion;
7. external versus onboard separation;
8. threshold support versus positive margin;
9. complete simple-root enumeration;
10. tangent/even-multiplicity root detection;
11. ROOT_ISOLATION_INCOMPLETE behavior;
12. mass-feedback labels and flight_stability_not_evaluated;
13. Stage A–D budget accounting;
14. SEARCH_BUDGET_INCOMPLETE behavior;
15. bounded no-go language;
16. 10 m LARGE_SCALE_ESCALATION_REQUIRED behavior;
17. 20 Pa remains diagnostic-only;
18. fixture force maps correctly from candidate hover pressure;
19. F_BI primary with B-odd/I-odd secondary;
20. pure B-even and I-even terms cancel from F_BI;
21. no production seed leakage;
22. deterministic synthetic schedules;
23. accepted versus modeled/exploratory evidence;
24. deterministic Pareto ranking;
25. deterministic candidate/request identities;
26. DPM request compatibility;
27. rich identifier preservation in the reduced adapter;
28. B-002 separation;
29. physical-build lock preservation;
30. existing Prototype regression suite;
31. CLI end-to-end;
32. Streamlit state synchronization and boot;
33. external checkpoint and write boundaries;
34. fixed-clock byte-identical packages;
35. unsafe/tampered/incomplete packages fail closed.

FINAL OUTPUTS

Produce:

1. working Hover Closure Planner;
2. deterministic bounded candidate and Pareto report;
3. gap/improvement/VOI roadmap;
4. separate 10 m escalation report when triggered;
5. HOVER_CLOSURE_CANDIDATE_PACKAGE;
6. rich four-state DIAGNOSTIC_MEASUREMENT_REQUEST;
7. DPM handoff-draft adapter when applicable;
8. first-experiment brief centered on randomized complete B/I blocks;
9. Wolfram verification record;
10. DPM compatibility and B-002 boundary report;
11. test and acceptance report;
12. external acceptance bundle;
13. exact narrow DPM v0.1.1 downstream adapter follow-up.

FINAL ACCEPTANCE

Do not declare completion merely because files exist.

Acceptance requires:

- external checkpoint predates implementation and verifies;
- all writes remain within authorized roots;
- no nested Git repository;
- accepted scientific state unchanged;
- no evidence promotion;
- physical_build_state remains locked_not_authorized;
- physical_build_authorized remains false;
- existing UX/manual overrides preserved;
- all existing and new tests pass;
- CLI and Streamlit workflows pass;
- candidate/request packages verify offline;
- repeated exports are byte-identical;
- F_BI is primary everywhere;
- production requests contain no execution seed;
- tangent roots are detected, excluded, or explicitly incomplete;
- no bounded no-go result is emitted with incomplete roots or search budget;
- threshold support is not rejected merely for lacking positive acceleration margin;
- negative conclusions are limited to the evaluated domain;
- 10 m hover-positive behavior is preserved in the escalation lane;
- mass-feedback status is not mislabeled as flight stability;
- B-002 identities verify without rerunning its semantic fixture suite;
- no downstream join or validator invocation exists in Prototype exports;
- consumed external hashes remain unchanged;
- acceptance_auditor returns accepted or accepted_with_conditions;
- all conditions have exact owners and dependencies;
- the final external acceptance bundle contains exact commands, results, hashes, versions, limitations, and next integration steps.

HARD STOPS

Stop only for:

- wrong active workspace;
- inability to create or verify the external pre-edit checkpoint;
- authoritative hash mismatch;
- attempted write outside authorized roots;
- contradiction in accepted scientific/no-build state;
- irreconcilable dimensional inconsistency;
- unresolved deterministic identity failure;
- a required external secret, payment, legal identity, or ambiguous account choice;
- a request crossing into physical-build authorization or hazardous construction instructions.

NOT HARD STOPS

Do not stop because:

- no hover closure is found;
- B-001 remains a handoff-draft input condition;
- DPM v0.1.1 has not yet integrated the downstream join;
- the parent Git tree is unborn or dirty;
- no GitHub remote exists;
- Linear, Elicit, or another optional plugin is unavailable;
- a test fails;
- root isolation or search returns an explicit incomplete status;
- the optimization is infeasible;
- a routine implementation choice is unspecified.

Continue autonomously through final acceptance unless a genuine hard stop occurs.
