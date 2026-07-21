# Version 0.3.0 — Integrated Research Frontier

## Outcome

Version 0.3.0 updates the full prototype-design workflow with the recovered
research program while keeping research evidence separate from calculation
authority. The release adds an identity-resolved Research Atlas, connects
research context to candidate recipes and measurement gaps, and preserves every
underlying research ledger for audit and export.

## Research incorporated

- 1,592 distinct timeline resources: 1,142 dated and 450 undated, spanning
  1902–2026;
- 67 sources at or above the declared project-impact threshold of 60;
- all 572 latest-crawl ledger rows, resolved to 482 distinct scientific-source
  identities;
- 126 reviewed-frontier technologies inside a 404-record technology history;
- 205 exact research gaps, including 187 requiring further evidence or
  measurement;
- 12 research-opportunity branches and 50 legacy reconciliation records;
- four supplied boundary-skin/project documents identified by filename and
  SHA-256, with page- or section-level hypothesis locators.

The identity resolver reconciles canonical IDs, DOI, URL, accession, and arXiv
aliases. Duplicate manifestations, withdrawn derivations, and internal
model/query pseudo-records remain in the audit ledger but do not inflate the
scientific-resource count.

## Product changes

- New five-tab Research Atlas: timeline and gap coverage, Ingredient Workbench,
  Research Portfolio, Boundary Skin, and Source Audit.
- Impact-sized timeline points and an impact-weighted ingredient/decade matrix.
- Full filtered-source CSV export plus exact downloads of every hash-manifested
  corpus and context payload.
- Candidate-specific research analogs for plasma, magnetic, current-drive,
  power, and measurement selections, exported in a nonmutating sidecar.
- Exact research gaps mapped into the existing Measurement Plan.
- Separate accepted-state and research-frontier sections in Scientific Status.
- Compact research summary and Atlas navigation on Start Here.

## Scientific boundary

The accepted-package registry remains the only runtime scientific authority.
Research records are display-only and cannot set solver inputs, alter candidate
ranking, promote evidence, or authorize a physical build. EAD remains the
credited force baseline. Credited MHD force remains 0 N until reversible
whole-device force and neutral-momentum closure pass the required controls. The
project state remains `real_diagnostic_data_required` and
`locked_not_authorized`.

`Project impact` is a transparent program-decision score, not a journal impact
factor or citation count. Journal impact factor is unavailable in this corpus
and remains null.

## Release validation

The release passed:

- 384 whole-application tests, excluding the inherited host-line-ending
  provenance check described below;
- 44 focused research/frontier/bridge/visualization tests;
- direct Streamlit AppTest rendering of the main app and Research Atlas with no
  application exceptions;
- Ruff checks and formatting, `git diff --check`, a clean sdist/wheel build, and
  a load of the validated 1,592-resource snapshot directly from the built wheel;
- a clean rebuild of all nine research payloads from the canonical corpus and
  explicit boundary-context source, reproducing the bundle content identity.

The research bundle validates its file hashes, schemas, row counts, identities,
authority settings, expected derived counts, and stable content SHA-256 before
any research view is enabled.

One inherited provenance test remains host-line-ending-sensitive: its accepted
registry pin is the SHA-256 of the original Windows CRLF bytes, while this
public Git checkout contains the same registry text with LF bytes. Normalizing
the checkout to CRLF reproduces the pin exactly. The registry, accepted package,
and provenance policy were not weakened or repinned for this release.

## Deployment

The release is source-compatible with the existing Streamlit Community Cloud
entry point, `app/streamlit_app.py`. Publishing the source repository is a
separate external release action.
