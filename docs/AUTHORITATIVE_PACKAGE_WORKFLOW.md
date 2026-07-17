# Authoritative Package Workflow

## Purpose

The evidence repository may regenerate prototype-integration ZIPs frequently. Those candidate exports are mutable snapshots and are not runtime dependencies of the prototype tool. The prototype consumes only a package that has passed explicit promotion into its local accepted-package store.

This workflow changes package custody, not scientific state. Production remains `real_diagnostic_data_required`, physical build remains `locked_not_authorized`, and the confirmatory boundary remains unresolved/null.

## Package States

- **Candidate export**: A mutable ZIP produced outside this repository. It has no runtime authority.
- **Accepted package**: A validated ZIP copied into `mhd_saucer/data/authoritative/` under a SHA-256-addressed filename.
- **Accepted registry**: `mhd_saucer/data/authoritative/accepted_package.json`, which pins the accepted path, ZIP identity, scientific-state hash, canonical-payload hash, golden cases, immutable scientific state, source candidate, Stage 0 result, and rollback target.
- **Promotion history**: immutable JSON records under `mhd_saucer/data/authoritative/promotion_history/` containing the prior and newly accepted records.

Accepted ZIP filenames are content-addressed. Promotion never overwrites an existing accepted filename, and older accepted artifacts remain available for audit. Normal tests and application startup resolve only the registry entry.

## Validation And Comparison

`mhd_saucer.authoritative_workflow` independently validates candidate ZIP safety, manifest declarations, checksums, all 15 required Python payloads, offline verifier execution, immutable scientific state, 240 canonical rows, 56 lineage rows, 19 golden cases and 190 identities, pilot inventory, rights exclusions, and the no-build lock.

Candidate comparison returns one of:

- `identical_artifact`: ZIP bytes match the accepted package;
- `packaging_only_regeneration`: ZIP bytes differ while scientific, evidence, golden, pilot, and integration payloads remain identical;
- `scientific_state_unchanged_with_evidence_or_corpus_changes`: scientific state, canonical core, decision boundary, lineage, golden cases, pilot contract, and integration mappings remain identical while evidence or corpus-derived package payloads change;
- `scientific_state_changed`: scientific-state or scientific-core/integration-contract components differ;
- `invalid_rejected`: structure or Stage 0 validation fails.

Comparison is read-only and never promotes a package.

```powershell
.\.venv\Scripts\python scripts\promote_authoritative_package.py `
  C:\path\to\candidate.zip --compare-only
```

## Explicit Promotion

Promotion requires an explicit script invocation and a human note:

```powershell
.\.venv\Scripts\python scripts\promote_authoritative_package.py `
  C:\path\to\candidate.zip `
  --note "Reason this validated snapshot is being accepted."
```

The script fails closed unless every Stage 0 gate passes. An existing registry requires `identical_artifact`, `packaging_only_regeneration`, or `scientific_state_unchanged_with_evidence_or_corpus_changes`. Identical promotion is a registry no-op. Other eligible candidates are copied into hash-addressed local storage, revalidated there, recorded in promotion history, and only then made active by atomic registry replacement.

## Explicit Rollback

Rollback validates the prior immutable package and its saved registry record before atomically restoring the pointer:

```powershell
.\.venv\Scripts\python scripts\promote_authoritative_package.py `
  --rollback --note "Reason for restoring the prior accepted package."
```

Rollback never deletes the newer package. Running the promotion command again can restore that newer validated package.

## Runtime Candidate Overrides

Runtime candidate overrides are disabled. Setting either
`MHD_AUTHORITATIVE_PACKAGE_ZIP` or `MHD_AUTHORITATIVE_PACKAGE_DEV_MODE` makes
authoritative runtime loading fail closed. Candidate validation remains
available through `scripts/promote_authoritative_package.py --compare-only`;
the application resolves scientific state only through
`mhd_saucer/data/authoritative/accepted_package.json`.

## Why ZIP Hash Drift Is Expected

Packaging timestamps, ZIP metadata, manifests, checksums, or validation wrappers can change when the evidence repository regenerates an export even when scientific payloads are unchanged. Such drift is a candidate event, not automatic acceptance. Compare it, review the classification, and invoke promotion explicitly when appropriate.

No promotion can authorize a physical build, promote evidence, modify the source package, or change the imported scientific contract.
