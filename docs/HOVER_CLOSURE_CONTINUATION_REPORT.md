# Hover Closure Scientific Search Continuation Report

## Status and scope

This report records the scientific-search continuation performed after the accepted parent release. It does not replace, rewrite, or invalidate the parent acceptance record. The continuation reused the accepted study, candidate results, ledgers, root certificates, and package lineage, and evaluated only work that remained unresolved by the parent search limits.

The scientific continuation is complete:

- Principal bounded lane: all 720 architectures in the 0.3-4.0 m search have complete robust screening.
- Separate scaling-reference lane: all 144 10 m references have complete robust screening.
- Unresolved principal candidates: 0.
- Unresolved 10 m references: 0.
- Final root-isolation coverage: complete for the evaluated continuation domain.

Final continuation release acceptance is **accepted**. The continuation-specific package, quality, runtime, integrity, external-seal, and single read-only acceptance-audit gates all passed with no release-blocking conditions.

## Accepted parent provenance

The continuation is bound to the accepted parent study:

- Parent study: `artifacts/hover_closure/hover_closure_study.json`
- Parent study SHA-256: `fd8d13c269e77b7f9dbde6e411245fabd58adb75dd88bbf891a4966eb5eeee4b`
- Parent study-input identity: `0100ec34ed0eb332c9d4b477564a65752af1bb02cf47384815809c2895d9f340`
- Parent search-domain identity: `18e90a839e7328727a8515a1be702b80b48abcf2da7a9b621883045f2b5a8326`
- Accepted parent candidate-package identity: `f0c51db6eb9cd2fac07378691fa971a2e5e4474cc7eaf1860f021e034e857638`
- Accepted parent request-package identity: `c16c2b37e6c378079b3f336f10c0908e0209791b4274320d11303fd7eb07a950`
- Accepted parent charged work: 13,208 units.

The parent study had completed robust screening for 64 principal candidates and 16 scaling references, while preserving 656 unresolved principal candidate identities and 128 unresolved 10 m reference identities. The continuation consumed those serialized unresolved sets. Completed parent candidate results were reused rather than resubmitted for scientific evaluation.

## Continuation completion and budget

The definitive continued study is:

- Study: `artifacts/hover_closure_continuation/hover_closure_study_continued.json`
- SHA-256: `b57b9391315546c26c4229c5b1506e48057b3845a2e37b01e7a72c4c684a6840`
- Total charged work: 89,270 units.
- Accepted parent work: 13,208 units.
- Continuation work: 76,062 units.

The continuation charge comprises the missing principal and scaling-reference robust corners plus required tangent-root refinement. The accepted ledger contains 784 unique new candidate-stage records: 656 principal Stage-B records and 128 separate 10 m reference records. The Stage-C and Stage-D selected sets remained the accepted 16-candidate sets, so those completed parent results were reused without new accepted charges.

A locked record replay regenerated the definitive study byte-for-byte. The replay output has the same SHA-256 identity shown above.

## Scientific result

With all 720 principal candidates evaluated across the declared 0.3-4.0 m prototype domain, the final bounded result is:

`no_hover_closure_within_bounded_prototype_search`

This conclusion is restricted to the evaluated diameter range, architecture families, parameter bounds, and accepted evidence assumptions. It is not a universal conclusion about all present or possible MHD architectures.

`SEARCH_BUDGET_INCOMPLETE` is cleared because the serialized unresolved sets are empty and the continued study remains within the 100,000-unit study cap. The applicable escalation outcome is:

`LARGE_SCALE_ESCALATION_REQUIRED`

The scientific state remains `real_diagnostic_data_required`. No evidence is promoted by this result, and the bounded no-go does not authorize a physical build.

## Separate 10 m scaling-reference lane

The 10 m cases remain scaling references only:

- All 144 reference architectures are complete.
- They are excluded from principal ranking and cannot alter the bounded 0.3-4.0 m candidate conclusion.
- The final reference assessment reports a material scaling change under the declared trend-deviation rule.
- The best 10 m robust lower T/W is approximately `0.0012697517370538335`, versus the bounded-trend prediction `0.000781966886502459`.
- The relative deviation is approximately `0.6237922077917049`, exceeding the 10% escalation threshold.
- The threshold-support class and dominant limiter do not change.

The resulting escalation is a scientific direction for further large-scale analysis, not admission of the 10 m lane into the prototype ranking and not physical-build authorization.

## Process-overlap incident and mitigation

During the long continuation run, the initiating shell reached its timeout while its first Python child process remained alive. A second resume process was started before that orphaned child was discovered. The second process was then stopped, and the surviving first process completed the continuation.

This incident is recorded without claiming that no computational work overlapped:

- Some operational CPU work after the resume point may have been duplicated.
- The amount of duplicated CPU work is unquantified and is not included as accepted scientific work.
- The canonical record layer accepted 784 unique continuation records and contains no duplicate accepted work-unit identities.
- The accepted 89,270-unit accounting is derived from the parent ledger plus unique persisted continuation records, not from process runtime.
- The overlap affected only the new continuation queue; accepted parent scientific evaluations were not recomputed as new accepted records.
- An exclusive continuation-run lock was added so concurrent future resumes fail closed.
- A subsequent locked replay used the persisted record set, performed no new solver work, and reproduced the definitive continued study byte-for-byte with SHA-256 `b57b9391315546c26c4229c5b1506e48057b3845a2e37b01e7a72c4c684a6840`.

The study field for repeated completed evaluations refers to duplicate identities in the accepted persisted ledger. It must not be interpreted as proof that no CPU execution overlapped during the incident.

## Preserved boundaries and invariants

The continuation preserves the accepted boundaries:

- Production outcome remains `real_diagnostic_data_required`.
- Physical-build state remains `locked_not_authorized`.
- `physical_build_authorized` remains `false`.
- Accepted scientific, canonical, DPM, and B-002 provenance identities remain read-only.
- B-002 remains downstream provenance only; the Prototype Designer does not implement or invoke the Repository Analyzer join contract or semantic fixture suite.
- The 20 Pa / 1-2 N boundary remains diagnostic-only and is not hover evidence.
- The 10 m lane remains separate from principal ranking.
- No result in this continuation widens evidence ranges or promotes an exploratory architecture.

## Final continuation acceptance

The final continuation gates passed:

- Canonical continuation audit: passed for all 720 principal and 144 separate 10 m candidates, all 33 declared scenarios per candidate, and all 85,536 scenario/threshold root sets.
- Full suite: `342 passed in 218.21s`.
- Ruff, strict mypy, and whitespace checks: passed.
- Wheel and source distribution: built successfully; the fresh installed-wheel API, schema-resource, continuation-lock, and CLI checks passed from `site-packages`.
- Headless Streamlit health: HTTP 200; the check process was stopped.
- Independent Decimal verification: passed at 50 digits without importing production hover modules.
- Provenance: 27/27 pins verified; B-002 manifest/checksum/release coherence passed without semantic-fixture execution.
- Final study and locked record replay are byte-identical at SHA-256 `b57b9391315546c26c4229c5b1506e48057b3845a2e37b01e7a72c4c684a6840`.
- Candidate A/B packages are byte-identical at SHA-256 `4bdf790c2edca2c55909a0a48737bd93d17320468ca58f577b7f81fca1bd3cd8` and both verify.
- Measurement-request A/B packages are byte-identical at SHA-256 `d55418b946c22878129ad8c6b44ce712c8f7980107eb8a52729a8fe99a2b1750` and both verify.
- External continuation bundle: `C:\Users\jarod\Documents\mhd-saucer-prototype-designer-checkpoints\20260713T012914Z\continuation_acceptance`.
- The single final read-only acceptance auditor returned `accepted` with no release-blocking conditions.

The auditor classified the disclosed process-overlap event as a non-release-blocking historical execution-control incident. Its interpretation remains binding: accepted-ledger duplication is zero, while historical operational CPU duplication remains unquantified and must not be described as zero.
