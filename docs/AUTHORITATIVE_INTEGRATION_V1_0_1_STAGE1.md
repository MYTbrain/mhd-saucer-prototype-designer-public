# Authoritative Integration V1.0.1 - Stage 1

## Scope

Stage 1 adds a fail-closed scientific-contract layer around the existing visual prototype tool. It does not replace the solver, candidate ranking, Decision Space Workbench, Heatmap Workbench, or recipe views.

The corrected package is loaded from the prototype-local accepted registry:

```text
mhd_saucer/data/authoritative/accepted_package.json
```

The accepted registry pins the immutable local ZIP path, size, SHA-256, scientific-state hash, and canonical payload hash. Runtime candidate overrides are disabled; candidate validation is performed through the explicit comparison/promotion command, and the UI reads only the accepted registry.

## Package Validation

`mhd_saucer.authoritative_package` validates the ZIP before exposing any package file. Validation covers:

- configured ZIP identity;
- CRC integrity;
- absolute, parent-traversal, backslash, duplicate, case-collision, and symlink paths;
- one package root and an exact manifest allowlist;
- required manifest fields, flags, sizes, hashes, and 3.0.0 versions;
- every path, size, and SHA-256 in `CHECKSUMS_SHA256.csv`.

Validation is in-memory. Package contents are never patched or extracted by the application. A failed check raises an authoritative-package error; there is no silent scientific fallback.

## Imported Scientific State

`mhd_saucer.scientific_state` cross-checks the canonical state, evidence pack, integration rules, pilot summary, and export report. The imported frozen state is:

- model/schema/decision policy: `3.0.0` / `3.0.0` / `3.0.0`;
- production outcome: `real_diagnostic_data_required`;
- physical-build state: `locked_not_authorized`;
- physical build authorized: `false`;
- provisional checkout: 20 Pa over 0.05-0.10 m2, equivalent to 1-2 N;
- confirmatory boundary: unresolved with null pressure;
- source PDFs: 0;
- restricted documents: 0;
- accepted scientific state changed: `false`.

These values are exact validation requirements, not user-editable settings.

## Canonical Adapter And Golden Cases

`mhd_saucer.canonical_model_v3` keeps force geometry separate from electrical geometry and exposes the canonical electrical, force, pulse-energy, and average-power identities. It is an adapter skeleton, not a replacement feasibility model.

`mhd_saucer.golden_validation` validates all 19 cross-tool cases against the 240-row decision boundary. It checks exact shared fields, evidence tier, candidate state, the no-build lock, the 20 Pa force anchors, and 190 numerical identities at explicit tolerances.

## Evidence Tiers

The package preserves measured-context, modeled, and sensitivity tiers. Stage 1 displays authoritative status but does not yet use evidence tiers to rerank the existing candidate workbench. Sensitivity-only values are not promoted by the Stage 1 layer.

## Pilot Program

`mhd_saucer.pilot_program` exposes:

- 8 measurement groups;
- 8 required data tables;
- 10 mandatory controls;
- 5 human/institutional inputs;
- structured invalid-result reasons;
- missing-control detection;
- pilot-variance-derived repeat planning;
- confidence-bound artifact acceptance.

The pilot contract contains no construction guidance and cannot authorize a build.

## Legacy Model Disposition

The existing solver, optimizer, workbenches, heatmaps, candidate cards, and recipes remain available as `legacy_idealized_exploratory_not_authoritative`. Their results are not authoritative v3 rankings, accepted confirmatory performance, or physical-build authorization.

If authoritative validation fails, the UI reports that authoritative ranking is unavailable. Existing visual calculations may still render, but only under the explicit legacy/idealized exploratory label.

## Remaining Limitations

- Canonical v3 calculations are not yet connected to candidate generation.
- Robust interval ranking and evidence-quality gating are not yet connected to the UI.
- Existing hover, cost, mass, heatmap, and recipe results remain legacy-model outputs.
- The confirmatory boundary remains unresolved.
- Real diagnostic data are still required.

## Stage 2 Readiness

Stage 2 may begin only while package, scientific-state, golden-case, and pilot-contract validation all pass. Stage 2 should connect robust interval and evidence-aware ranking without changing the imported production outcome or physical-build lock.
