# Research Frontier Integration

## Purpose

The prototype now exposes the full recovered research program without allowing
unpromoted literature or technology records to alter accepted physics. The
integration is deliberately split into two independent data planes.

| Plane | Runtime source | Role | May change calculations? |
| --- | --- | --- | ---: |
| Accepted scientific state | `mhd_saucer/data/authoritative/accepted_package.json` | Scientific authority, canonical boundary, pilot contract | Only through explicit accepted-package promotion |
| Bundled research frontier | `mhd_saucer/data/research/research_manifest.json` | Sources, ingredient history, exact gaps, research priorities, test-design context | No |

Failure of the research bundle disables research views only. It cannot disable,
replace, or silently fall back around the accepted package. Failure of the
accepted package continues to fail authoritative interpretation closed.

## Snapshot content

The V10 context bundle contains:

- 1,182 canonical master-source records;
- 572 latest-crawl ingredient/source ledger rows resolving to 482 distinct
  scientific resources;
- a derived 1,592-resource timeline, including 1,142 dated and 450 undated
  records spanning 1902-2026;
- 2,357 resource-to-ingredient links, with 560 distinct resources linked to
  multiple ingredients;
- 126 reviewed-frontier technology IDs and 404 cumulative technology records;
- 80 reviewed-frontier gap IDs and 205 cumulative gap records, 187 of which
  explicitly require more evidence or measurement;
- 12 research-opportunity branches;
- 50 legacy source-reconciliation rows;
- a structured Art's Parts v3.14 and project-handoff test-design ledger.

The 126 compact technology IDs define reviewed-frontier membership. Display
fields come from the cumulative 404-record history so the four revised shared
records retain their richer V10 content. The other 278 technologies remain
research history and receive no automatic scenario credit.

## Calculation boundary

The research loader enforces these manifest values:

```text
calculation_authority = false
may_set_solver_values = false
may_authorize_physical_build = false
production_outcome = real_diagnostic_data_required
physical_build_state = locked_not_authorized
credited_MHD_force_N = 0
```

The loader and UI do not write `PrototypeConfig`, `authoritative_*` columns,
canonical candidate evidence state, hover-closure planner inputs, or the
accepted-package registry. Candidate research annotations are a nested sidecar,
not a change to the stable recipe schema.

Version 0.4 adds an audit-only translation layer in
`mhd_saucer/research_inference.py`. It compares a candidate or preset value with
like-unit Atlas records and carries the record's operating state, duty, duration,
power and mass boundary, failure limit, uncertainty, source lineage, and missing
fields. A within-range result is not solver eligibility. All rows remain
`sensitivity_only`, no joined operating point is declared, and the function is
tested to leave caller data unchanged. See `docs/RESEARCH_TRANSLATION_AUDIT.md`.

Values remain uncredited when they are peak-only, internal-field-only,
vacuum-transfer, destructive or ablative, model-only, measured in incompatible
operating states, or missing complete mass/power/thermal/return-path closure.
Magnetic pressure is shown only as a stress equivalence; it is never lift
credit. The THz/ECR 114-200 T branch is test-design arithmetic, not a measured
vehicle field.

## Ingredient dependency chain

```text
I02 ionization
  -> I03 persistence and chemistry
  -> I04 conductivity
  -> I05 current closure + I06 applied field
  -> I07 coincident E/J/B/conductivity volume
  -> I01 force + I08 pressure/flow recovery
  -> credited external force

I09 power, I10 thermal, I11 structure/package, and I12 diagnostics
constrain the complete system.
```

EAD remains the only credited force baseline. An MHD overlay may be displayed,
but its incremental credited force is zero until a reversible whole-device
force and neutral-momentum experiment passes the required controls.

## Project-impact score

The timeline circle size is `project_impact_score` on a 0-100 scale. It is not a
journal impact factor or citation count. The master-source score begins with an
8-point retained-lead baseline and can add:

- 35 for a direct Atlas parameter link;
- 8 for use in the latest ingredient crawl;
- 30 for a high-decision flag;
- up to 15 for accepted frontier evidence;
- 7 for page-resolved extraction;
- 4 for verified local full text;
- 3 for reconciled identities;
- up to 8 for recovered legacy value.

Latest-crawl-only sources use corresponding explicit points for a new physical
bound, new decision-relevant use, new property extraction, recovered access,
and cross-ingredient use. Every resource stores the component fields and a
human-readable impact reason. Ingredient assignment is labeled as direct or
keyword-inferred. The manifest declares 60 as the high-project-impact threshold;
the current identity-resolved snapshot contains 67 resources at or above it.

Source identity is resolved at token level across canonical IDs, DOI, URL,
accession, and arXiv aliases. Compound crawl cells remain intact in the 572-row
audit ledger, while duplicate manifestations, withdrawn derivations, and
internal model/query pseudo-keys do not inflate the scientific-resource count.

Timeline and decade-matrix filtering defaults to **All linked ingredients**.
One source may therefore appear in multiple ingredient lanes or cells; those
2,357 link counts are intentionally non-additive. The source register and
headline corpus counts remain distinct-resource counts. A **Primary assignment
only** mode provides an additive one-source/one-lane comparison and makes the
classification choice visible instead of silently discarding cross-cutting
evidence.

## User surfaces

- **Research Atlas page:** timeline, decade matrix, complete source register,
  ingredient workbench, exact gaps, research-to-model translation matrix,
  research portfolio, boundary-skin ledger, and a source-audit tab exposing
  every hash-manifested input.
- **Start Here:** compact corpus/frontier/gap status and a link to the Atlas.
- **Candidates:** ingredient context, exact gaps, and downloadable research
  sidecar, while recipe values remain unchanged.
- **Measurement Plan:** exact research gaps mapped to accepted unresolved
  fields; DPM retains experiment-lifecycle and measurement-acceptance custody.
- **Scientific Status:** accepted state and research snapshot are shown as
  separate planes.

## Update workflow

Research updates are built from a resolved local corpus directory, never from a
mutable runtime dependency:

```bash
python scripts/build_research_bundle.py /path/to/corpus mhd_saucer/data/research
```

The command copies the eight canonical CSV inputs and the explicit,
version-controlled `scripts/research_context/boundary_skin_context.json`, then
writes a manifest with schema, row counts, columns, SHA-256 hashes, and a stable
bundle-content identity. An alternate boundary-context source may be supplied
as a third argument, but it may not be the generated output file. Review the
resulting diff and run the complete tests before publishing. This workflow does
not promote an authoritative package.

## Validation

`mhd_saucer.research_frontier` validates every declared hash, row count, column
list, unique source/technology/gap identity, ingredient ID, membership subset,
impact range, and the derived count anchors. Tests also prove that loading or
annotating the frontier cannot mutate a candidate or accepted-package source.

The physical-build state remains locked and not authorized.
