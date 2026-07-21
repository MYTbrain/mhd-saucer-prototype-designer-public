# MHD Saucer Prototype Designer

Prototype-first MHD saucer design and scaling tool for **0.3–4.0 m test articles**.

The optimistic goal is untethered hover, but the tool is intentionally structured around a staged test path:

1. measurable B-reversible MHD force;
2. pressure-density demonstration;
3. tethered hover;
4. burst untethered hover;
5. sustained untethered hover.

The existing visual model is a legacy/idealized reduced-order engineering calculator, not CFD, authoritative v3 ranking, proof of propulsion, or build authorization. It supports exploratory comparison while the imported scientific state remains `real_diagnostic_data_required` and `locked_not_authorized`.

The authoritative V1.0.1 integration adds fail-closed package validation, immutable scientific-state checks, 19 cross-tool golden cases, interval-aware candidate interpretation, evidence-tier handling, legacy-ranking quarantine, and diagnostic pilot planning. It does not replace the visual solver or promote legacy hover, cost, mass, or scaling outputs as authoritative.

## Authoritative integration

The application loads only the immutable package selected by the local registry:

```text
mhd_saucer/data/authoritative/accepted_package.json
```

Mutable evidence-repository exports are candidate snapshots and are not normal runtime dependencies. New candidates require explicit Stage 0 validation and promotion into hash-addressed local storage. See [docs/AUTHORITATIVE_PACKAGE_WORKFLOW.md](docs/AUTHORITATIVE_PACKAGE_WORKFLOW.md).

The imported state is fixed at model/schema/policy `3.0.0`, production outcome `real_diagnostic_data_required`, and physical-build state `locked_not_authorized`. Physical build authorization is false. The only provisional checkout is 20 Pa over 0.05-0.10 m2, equivalent to 1-2 N; the confirmatory boundary remains unresolved/null.

If package, scientific-state, or golden-case validation fails, authoritative ranking and pilot interpretation fail closed. The app may still display explicitly labeled legacy exploratory calculations, but those calculations cannot supply authoritative support or build authorization.

See [docs/AUTHORITATIVE_INTEGRATION_V1_0_1.md](docs/AUTHORITATIVE_INTEGRATION_V1_0_1.md) for the Stage 0-5 status, ranking semantics, UI interpretation, pilot contract, and limitations.

## Research frontier and Atlas

Version 0.3 adds a separately validated research-context plane. It bundles the
complete recovered source timeline, ingredient Atlas, exact-gap register,
research-opportunity portfolio, legacy crosswalk, and the conditional Art's
Parts boundary-interface test ledger. The research snapshot is local and
hash-manifested; the deployed app does not read a mutable evidence repository.

The full **Research Atlas** page provides:

- 1,592 identity-resolved timeline resources across I01-I12 plus an
  unmapped/cross-cutting lane;
- 2,357 resource-to-ingredient links, including 560 sources linked to more than
  one ingredient; linked-lane counts are explicitly labeled non-additive;
- 1,142 dated and 450 undated resources from 1902-2026;
- 572 preserved crawl-ledger relationships covering 482 distinct scientific
  resources after alias, duplicate, withdrawal, and pseudo-record resolution;
- 126 reviewed-frontier technologies inside a 404-record research history;
- 205 exact gaps, including 187 requiring further evidence or measurement;
- a native interactive timeline, impact-weighted decade matrix, ingredient
  workbench, research-priority portfolio, boundary-skin hypothesis ledger, and
  complete source-audit downloads.

`Project impact` is a transparent program-decision score, not a journal impact
factor or citation count. The corpus contains no journal-impact-factor field.

Research context also appears beside candidate recipes, accepted pilot gaps,
and the Scientific Status view. These annotations are exported as a sidecar and
never enter the flat recipe schema or solver. The accepted-package registry
remains the sole scientific runtime authority, EAD remains the credited force
baseline, and credited MHD force remains 0 N pending reversible whole-device
force and neutral-momentum closure.

See [docs/RESEARCH_FRONTIER_INTEGRATION.md](docs/RESEARCH_FRONTIER_INTEGRATION.md)
for data custody, validation, scoring, and update rules, and
[docs/RELEASE_NOTES_V0_3_0.md](docs/RELEASE_NOTES_V0_3_0.md) for the complete
product-change summary.

## Research-to-model accuracy audit

Version 0.4 traces source quantities into the actual exploratory inference
chain. The Research Atlas now includes a **Model Translation** view, and each
selected recipe carries a downloadable parameter audit with the reported
range, unit, operating state, duty, package boundary, failure limit, source
lineage, and missing fields.

The audit distinguishes target-relevant component bounds, component-only
values, model-only values, cross-regime tests, non-transferable headlines, and
quantities for which no comparable bound exists. It never splices separate
technology IDs into a synthetic central case. In particular, it exposes that:

- the 40 S/m potassium-hot-air nominal is above the reviewed 4.33-6.06 S/m
  equilibrium model and the separate 10 S/m AVCO state;
- the segmented-electrode 5,000,000 A/m2 numerical cap is above the closest
  reviewed 7,000 A/m2 hot seeded measurement;
- a 200 Wh/kg battery assumption is above the reviewed 149 Wh/kg complete-pack
  model even though it is below the separate 270 Wh/kg cell headline;
- field amplitude, useful field volume, field-system mass, duty, and cooling
  cannot be interchanged across magnet records;
- instrument resolution is not installed force uncertainty.

The release also fixes cross-method sampling contamination, fair method-budget
allocation, selected-objective propagation in the small optimizer, test-goal
workflow application, and the omitted onboard buffer mass in hybrid tethered
cases. Timeline filtering now defaults to every linked ingredient, with a
primary-assignment-only comparison mode, and recipe exports retain the material
power, current, measurement, tether, mass, and limit inputs used by the selected
candidate. See [docs/RESEARCH_TRANSLATION_AUDIT.md](docs/RESEARCH_TRANSLATION_AUDIT.md)
and [docs/RELEASE_NOTES_V0_4_0.md](docs/RELEASE_NOTES_V0_4_0.md).

## Diameter exploration

The default workflow remains the 0.3-4 m prototype/test-article range. The sidebar `Diameter exploration range` selector can explicitly add a 10 m scaling reference or extend exploratory solver sweeps to 20 m or 100 m. The milestone candidate grids are:

- prototype: `0.3, 0.5, 1, 2, 4 m`;
- include reference: prototype grid plus `10 m`;
- large-scale extrapolation: prior grid plus `20 m`;
- extreme extrapolation: prior grid plus `50 m` and `100 m`.

Cases above 4 m are labeled scaling/extrapolation, use explicit mass-scaling assumptions, receive reduced-confidence cost flags, and are never presented as build recommendations. Log diameter axes keep prototype-scale points readable when a large range is enabled.

## Core physics

The basic force model is:

```text
f_MHD = J × B
Δp_MHD = eta_nonangular J B δ sin(theta)
F_MHD = A_active Δp_MHD
P_ohmic = A_active δ J² / σ
```

The key design product is:

```text
σ B² δ
```

where:

- `σ` is effective plasma/gas conductivity in S/m;
- `B` is magnetic field in tesla;
- `δ` is MHD interaction-layer thickness in meters.

`eta_nonangular` excludes orientation. Aggregate compatibility inputs instead use `eta_total = sin(theta) * eta_nonangular` with no separate angular factor; mixed modes are rejected.

The primary confirmatory signature is the randomized complete-block four-state B/I interaction:

```text
F_BI = [F(+B,+I) - F(-B,+I) - F(+B,-I) + F(-B,-I)] / 4
```

Fixed-current B-odd and fixed-field I-odd contrasts remain secondary artifact diagnostics. The `J parallel B` case is a required null.

## Hover closure CLI

```powershell
mhd-saucer hover-closure run --output artifacts/hover_closure/study.json
mhd-saucer hover-closure export-candidate --study artifacts/hover_closure/study.json --output artifacts/hover_closure/HOVER_CLOSURE_CANDIDATE_PACKAGE.zip
mhd-saucer hover-closure export-measurement-request --study artifacts/hover_closure/study.json --output artifacts/hover_closure/DIAGNOSTIC_MEASUREMENT_REQUEST.zip
mhd-saucer hover-closure verify-package artifacts/hover_closure/HOVER_CLOSURE_CANDIDATE_PACKAGE.zip
```

New negative conclusions are explicitly bounded to the evaluated 0.3-4.0 m prototype search. The 10 m lane is a separate scaling reference and never enters principal ranking.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e .[dev]
pytest
streamlit run app/streamlit_app.py
```

## Public deployment

The repository includes the files needed for Streamlit Community Cloud:

- Entry point: `app/streamlit_app.py`
- Python runtime: `runtime.txt`
- Runtime dependencies: `requirements.txt`
- Streamlit theme and telemetry setting: `.streamlit/config.toml`

No secrets are required. The accepted authoritative package used by the app is
bundled under `mhd_saucer/data/authoritative/`; generated study artifacts and
local development environments are excluded from deployment.

For the integrated UI validation port used by the release checks:

```powershell
.\.venv\Scripts\python -m streamlit run app/streamlit_app.py --server.headless true --server.port 8517
```

## Repository layout

```text
mhd-saucer-prototype-designer/
  docs/                  Product and physics documentation
  presets/               YAML technology and scenario presets
  mhd_saucer/            Python physics kernel
  app/                   Streamlit UI shell
  tests/                 Validation anchors and unit tests
  examples/              Example scenarios
```

## Codex workflow

Do not ask Codex to redesign the model first. Upload this repository and use the prompt in `docs/CODEX_HANDOFF.md`.

Codex's first job should be:

1. install dependencies;
2. run tests;
3. fix packaging/import/runtime issues only;
4. verify the Streamlit app starts;
5. report changes and blockers.
