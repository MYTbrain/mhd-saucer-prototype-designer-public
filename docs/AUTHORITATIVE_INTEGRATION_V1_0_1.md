# Authoritative Integration V1.0.1

## Scope

This integration makes the prototype an evidence-bounded diagnostic exploration tool. It does not authorize a physical build, confirm MHD performance, or convert the legacy reduced-order solver into the authoritative v3 model.

Only the package pinned by the prototype-local accepted registry is used:

```text
mhd_saucer/data/authoritative/accepted_package.json
```

The original V1.0 package is not used. Package contents are validated and read in memory; they are not extracted or modified. Mutable external exports require explicit comparison and promotion as documented in `docs/AUTHORITATIVE_PACKAGE_WORKFLOW.md`.

## Stage Status

| Stage | Status | Result |
| --- | --- | --- |
| 0 | Passed | Corrected ZIP, manifest, 124 checksum rows, required files, versions, and frozen scientific state validated. |
| 1 | Passed | Fail-closed loader, scientific-state store, canonical adapter, 19-case golden validator, pilot loader, and status UI added. |
| 2 | Passed | Interval-aware ranking, evidence-tier propagation, candidate states, reason codes, checkout handling, and legacy quarantine added. |
| 3 | Passed | Decision Space, Heatmap, recipes, canonical references, burden ranges, and no-build interpretation integrated. |
| 4 | Passed | Pilot inventory, missing-input checks, invalid-state categories, unresolved-field mapping, and qualitative value-of-information ordering integrated. |
| 5 | Passed | Documentation, readable status labels, exploratory cost/mass labels, and final release checks completed. |

## Immutable Scientific State

The loader rejects any package that differs from these values:

- scientific model version: `3.0.0`;
- scientific schema version: `3.0.0`;
- decision-policy version: `3.0.0`;
- production outcome: `real_diagnostic_data_required`;
- physical-build state: `locked_not_authorized`;
- physical build authorized: `false`;
- provisional checkout: 20 Pa over 0.05-0.10 m2, equivalent to 1-2 N;
- confirmatory boundary: unresolved with null pressure;
- source PDFs included: 0;
- restricted documents included: 0;
- accepted scientific state changed: `false`.

No application control can change these values.

## Package And Golden Validation

`mhd_saucer.authoritative_package` validates ZIP identity, archive safety, manifest allowlisting, CRC integrity, sizes, and every SHA-256 checksum before exposing package data. There is no silent fallback to another package.

`mhd_saucer.golden_validation` evaluates all 19 cross-tool golden cases and 190 canonical identities. A package, state, or golden-case failure disables authoritative interpretation and leaves any visible reduced-model output explicitly legacy and exploratory.

## Robust Authoritative Evaluation

`mhd_saucer.robust_ranking` evaluates lower-burden, higher-burden, contextual, unresolved, and sensitivity-only conditions while keeping force geometry separate from electrical geometry. It preserves these candidate states:

- robustly supported diagnostic candidate;
- provisional pilot candidate;
- unresolved - real data required;
- hard-constraint no-go;
- sensitivity only - not design guidance;
- invalid or incomplete candidate.

It also preserves all eight imported evidence tiers. Missing conductivity, closure, terminal, sheath, electrode, lead/contact, ionization, auxiliary, sensor, pilot-noise, artifact, margin, or lineage inputs propagate to unresolved fields and reason codes.

The 240 imported canonical boundary rows currently contain no robustly supported candidate and authorize no build. Artificial controlled cases test every classification branch; they do not change the imported scientific state.

Targets above the provisional 20 Pa checkout remain exploratory or unresolved unless imported evidence supports them. The confirmatory boundary remains unresolved and has no pressure value.

## Legacy Model Disposition

The existing solver, optimizer, hover calculations, sweeps, Decision Space, Heatmap, cost model, mass model, and recipe generation remain available as:

```text
legacy_idealized_exploratory_not_authoritative
```

Legacy point ranking cannot set authoritative support, become authoritative-rank eligible, or authorize a build. Legacy recipes do not claim canonical geometry or a canonical checkout relationship. Cost and mass displays are labeled legacy exploratory and remain rough-order comparison aids.

## UI Interpretation

The UI separates four levels:

1. scientific exploration - legacy reduced-model workbenches;
2. diagnostic planning - authoritative interval evaluation and real-data needs;
3. apparatus review - a possible future outcome after a complete valid pilot record;
4. physical-build authorization - locked and not authorized.

Selected recipes show authoritative state, evidence tier, reason codes, unresolved fields, checkout status, and build lock. A nearby canonical reference is shown separately and includes distinct force/current geometry plus lower/higher burden ranges for current density, bulk power, terminal power, system power, and average power.

The Heatmap can hide all cells that are not authoritative-rank eligible. Current heatmap cells are legacy sensitivity-only cells, so the fail-closed filter produces a controlled empty chart while retaining rows and flags in the run details.

## Pilot Program

`mhd_saucer.pilot_program` exposes the validated contract inventory:

- 8 measurement groups;
- 8 required data tables;
- 10 mandatory controls;
- 5 human or institutional inputs;
- structured invalid-case examples;
- pilot-variance-derived repeat planning;
- confidence-bound artifact acceptance.

The Pilot Program tab maps selected canonical unresolved fields to required measurement groups. Its value-of-information order is qualitative: it counts direct unresolved-field mappings and does not claim a quantitative expected value or recommend apparatus construction.

The invalid-state checklist includes missing B/I states, state imbalance, insufficient pilot-derived repeats, missing timing validation, missing calibration, corrupted channels, missing controls, missing closure data, missing terminal burden, missing pilot variance, and missing institutional review.

## Validation Commands

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m compileall -q app mhd_saucer tests
.\.venv\Scripts\python -m streamlit run app/streamlit_app.py --server.headless true --server.port 8517
```

Final acceptance also reloads the app in a browser, checks the Pilot Program and authoritative interpretation surfaces, and confirms no browser-console error.

The Stage 5 release gate passed with 156 tests, compile-all success, a healthy Streamlit boot on port 8517, and a clean browser-console check.

## Known Limitations

- Real diagnostic data are still required.
- No imported canonical row currently has robust support.
- Higher-burden terminal and system-power bounds remain unresolved for many canonical rows.
- The legacy optimizer and visual workbenches do not generate canonical v3 candidates.
- The value-of-information order is qualitative, not a statistical experimental-design calculation.
- Cost, mass, hover, and scaling outputs remain legacy reduced-model estimates.
- The confirmatory boundary remains unresolved/null.
- No source PDF, restricted document, evidence corpus, or external MHD repository is ingested.
- No physical build or hazardous test is authorized.
