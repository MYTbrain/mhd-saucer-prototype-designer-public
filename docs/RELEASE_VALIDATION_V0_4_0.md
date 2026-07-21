# Version 0.4.0 Release Validation

Validation was run from the recovered standalone checkout on 2026-07-20. The
results below describe fresh v0.4.0 executions. They are not reconstructed
historical Hover Closure, DPM, Repository Analyzer, or Wolfram records.

Before public deployment, two host-local `legacy_locations` values were
replaced by stable `project-source://` locators. The redacted research-bundle
identity is
`455aa0d53c6c8c0ec5457e2bc1af64fad17f173c799a0742a8ff60e3f07b19e6`.
Resource counts, evidence classifications, solver authority, and the physical
build lock are unchanged. The focused research/frontier/bridge/UI suite passed
46 of 46 tests after the privacy edit.

## Regression and static validation

- Full suite: **401 passed, 1 skipped, 10 warnings** in 230.73 seconds.
- The skip is the complete 27-file cross-repository provenance integration
  check because its external MHD, DPM, and B-002 repositories are not bundled
  in this checkout.
- A separate standalone test verifies the bundled accepted registry, accepted
  ZIP, and DPM draft-schema bytes. The focused research/package suite reported
  **171 passed, 1 skipped**.
- Ruff lint, Ruff format check, and `git diff --check` passed.
- The warnings are existing pandas future/downcasting advisories; they do not
  change current results.

## Byte and data identity

- Accepted registry SHA-256:
  `9857249306d9648189e0899903e85bd15d31059071b44c7ac7074c87d7c8005c`
- Bundled DPM draft-schema SHA-256:
  `81d0daf479d6709724a9dc1211128e203c53555a0110e11abaf827c5409ca194`
- Research bundle hashes, row counts, columns, IDs, and membership constraints
  pass the fail-closed loader.
- Timeline census: 1,592 distinct resources, 2,357 resource-to-ingredient
  links, and 560 multi-ingredient resources.

## Fresh Hover Closure validation

- Quick-study SHA-256:
  `e0ad53f6085921e500ebc6df5863b30c10c7d85b01d131f08461809d965ed45c`
- The quick study used 23 of 1,000 charged evaluations and correctly reported
  `bounded_prototype_search_incomplete`; it declared no global winner and no
  mass/power fixed point.
- Candidate package SHA-256:
  `be4c4685849c0c17458472bb5aef8ae45f96208881879f7f51b8b25f867e50eb`
  (5 members; deterministic verification passed).
- Measurement-request package SHA-256:
  `2e0d6bc3c055702067f6c4c032b89bd47253af2911588b7223de589904220268`
  (10 members; deterministic verification passed).
- The independent Decimal verifier passed the four-state estimator, coupling
  identities, threshold semantics, dimensional audit, and fixed-point goldens
  at 50-digit precision without importing production modules.

## Application and distribution validation

- A headless Streamlit server started successfully and returned `ok` from its
  health endpoint.
- Pre-redaction validation wheel (not byte-identical to the public source tree):
  `mhd_saucer_prototype_designer-0.4.0-py3-none-any.whl`, SHA-256
  `ea10e2e2786c73f9dcc816d38924e12409c58227f458fbef78265345f1284f5c`.
- A no-dependency wheel install, supplied with the existing runtime dependency
  set, loaded version 0.4.0, all nine preset families, cost assumptions, the
  1,592-resource research bundle, and both bundled byte pins.
- The environment could not redownload isolated PEP 517 build dependencies
  through its proxy, so the final wheel was built without build isolation using
  the installed setuptools 82.0.1. No project or research inputs were fetched.

## Scientific guardrails

- Accepted model/schema/policy remain 3.0.0.
- `production_outcome=real_diagnostic_data_required`.
- `physical_build_state=locked_not_authorized`.
- The accepted registry remains the sole numerical runtime authority.
- Research translation remains advisory and sensitivity-only.
- Credited MHD force remains 0 N pending reversible whole-device force and
  neutral-momentum closure.
