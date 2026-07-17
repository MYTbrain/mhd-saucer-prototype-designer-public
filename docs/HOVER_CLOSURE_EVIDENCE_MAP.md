# Hover Closure Evidence and Provenance Map

## Binding continuation input

The durable implementation requirements are pinned to:

- `C:\Users\jarod\.codex\attachments\4ae7875e-cbbb-4820-8f81-2aca0fda0f5e\pasted-text-1.txt`
- SHA-256 `FE33AB70DC0FF2DF77C5CBBED58C6C2B62B58006FE22C769DF023897EE2E0FF0`

This binding goal supersedes conflicting earlier plan/acceptance wording, including Prototype-owned production seeds/schedules, exhaustive all-corners evaluation of all 720 cases, and generic flight-stability labels for mass-feedback behavior.

## Authority flow

```text
Accepted Prototype scientific package (read-only)
    -> Hover Closure Planner model and bounded candidate package
    -> Rich DiagnosticMeasurementRequestV1
    -> Non-authoritative DPM v0.1.0 handoff-draft adapter

Future DPM measured result
    -> Repository Analyzer candidate_measured_evidence_join v1.0.0
    -> Per-result adjudication
```

The downstream B-002 arrow is provenance-only in the Prototype Designer. No downstream join record or validator invocation belongs in a Prototype request package.

Production randomization authority is also directional:

```text
Prototype seedless policy request
    -> DPM secure seed generation, custody, commitment
    -> DPM final schedule, schedule identity, decoding/unblinding
```

No production execution seed or reconstructable final condition order is a Prototype package artifact. Fixed seeds exist only in explicitly synthetic/test fixtures.

## Prototype scientific pins

| Input | SHA-256 / version | Role |
|---|---|---|
| Accepted-package registry | `9857249306d9648189e0899903e85bd15d31059071b44c7ac7074c87d7c8005c` | Canonical accepted-package pointer; read-only. |
| Accepted ZIP | `b9b18351d8612ab154523a3781ea37c77c9fea64632d28f9cae6dcb42fc3fa1c` | Accepted payload release identity. |
| Scientific state | `2a3b1403d35332d63ce1b106b0201968387ec078664e14303f1cf4ab1e906b6e` | Governing scientific/no-build state. |
| Canonical payload | `fc2e2bea80a868269986402f6563488c9392e1d509997607de20c446ab4ec194` | Accepted canonical content. |
| Golden cases | `af4745b60dcfa025a9833e3b016795b06016fb300519f60339e4dc7fddc142f8` | Accepted scientific validation cases. |
| Model/schema/policy | `3.0.0 / 3.0.0 / 3.0.0` | Remains unchanged by hover-closure model `1.0.0`. |

The safe integration surface is the existing authoritative-package and pilot-program loaders. The planner reads the accepted ranges and identifiers without rewriting or promoting them.

## Frontier context pins

| Input | SHA-256 | Permitted use |
|---|---|---|
| Accepted pointer | `9071e315a41d140ecdfea8387d8f0208d14cca44db9d0db0818d0e83850aa601` | Context only. |
| Acceptance manifest | `8feb8bd5a6559f0754635889437a3e059a4e51e1c017f6f904c27af6f34a7047` | Context integrity only. |
| Variable models | `98bcfda3ce8d3573bbd241161be37dc902be383b5de137c0543cfb37d0ef0906` | Context only; not solver bounds. |
| Mechanism cards | `31059bea07be9d76d8017322f14a08707f62a59761eadec4b40542566d9161e2` | Context only; not rank evidence. |
| VOI table | `19bab6d67923f7e62df8f03dd256a719da3f447c0f645c509b73bfba94e8dd57` | Context only; does not replace planner VOI. |
| Transfer experiments | `374426337f6359932aed3c9c7e8f240bb722e1efed3cadf576146b9acf185b8b` | Context only; cannot widen accepted ranges. |

`frontier_used_in_solver` and `frontier_used_to_set_interval` remain false.

## DPM inbound snapshot and B-001

| Input | Identity |
|---|---|
| DPM HEAD | `068671a02431cab5dfd6ab9ebb003740059beab5` |
| Tag/package | `v0.1.0 / 0.1.0` |
| Handoff-draft request schema | `81d0daf479d6709724a9dc1211128e203c53555a0110e11abaf827c5409ca194` |
| Entity implementation | `fc1ec0a14fe0f39aba36dfbac6450d5fe25a1faf2deba38340ea9f7c4dd39e92` |
| Schema registry | `60725ec81532bf82e99f6f4fbf2f40b6c88cf269aa31351fdac9ead400c120eb` |

No newer authoritative Prototype-to-DPM input contract was found at implementation start. B-001 therefore remains a nonblocking handoff-draft adapter. The rich parent request is the complete semantic record.

Accepted pilot identifiers and hover-closure extension identifiers are carried in four separate rich-request arrays:

- `accepted_measurement_ids`
- `accepted_control_ids`
- `confirmatory_extension_measurement_ids`
- `confirmatory_extension_control_ids`

The reduced request carries their exact deterministic namespaced union.

The rich production request carries a DPM-owned randomization policy with `seed_custody_owner = diagnostic_program_manager` and `seed_commitment_required = true`. It does not carry a production execution seed, final schedule/order, or Prototype-generated schedule identity.

## B-002 authoritative downstream provenance

Contract: `candidate_measured_evidence_join v1.0.0`

Read-only root:

`C:\Users\jarod\Documents\MHD\contracts\repository_analyzer\candidate_measured_evidence_join\v1.0.0`

| Artifact | SHA-256 / semantic identity |
|---|---|
| Release ZIP | `565cf7350c4850d45fe1d71d99c24f7c0b2b06b3daa037b6d9a6a685ce8fc795` |
| Join schema | `8fc66b3371d1d8653f58650127ca56d53d2ad9488439c4173b1ad0b37106054e` |
| Receipt schema | `7abcb1c91662865e02f80478fc3c3614c3e317baebe6a5874b29370efac25ab8` |
| Validator core | `0cdae0ec4e6a973e4d4f9a25276471fbf909e2b71f306a2c6405ae129602aca4` |
| Validator entrypoint | `09870023327341a44d6839d73caf33904363cfeca4da8b2f11da4f3871700d0f` |
| Registry entry | `b77cb00e41a2c2c8f04700261f6e90a5ff7ba5011d62c3d8cd4bfc6f3cd3a0c5` |
| Release registry member | `d494f5519937e4ddd1a31521855f7e934e5873a62197c03a165f63debe48f84a` |
| Registry semantic identity | `d1a3902cee8bcd6367663506c5917ab337e7bfa87de3aa0a1fbcd9f86888d007` |
| `HASH_SCOPES.md` | `63a1e7803d9b7bb6350920c09c5fd097957b1bffa1424cba5fafffefb3a291d6` |
| Hash-scope registry | `77476fa5c27357be512ad7edcf57ebd78df7f715d6803ab089a16c0e7766faf2` |
| Fixture index | `84afcfebd40a98418f026ad30fb9d2d16144ed8a7adafea030a9ee85e3050699` |
| Manifest | `685ffaeca363ad6d381e74cdc7f307886bd51d1788d1c4d0340577c88b31f024` |
| Checksum ledger | `68dc7610bec627058e9c14a7ad01dc135c1f46f89a5cdf4b573f631bdde69964` |
| Compatibility report | `25f4088a8c90e8ae6d52d78adeb05f751cdc6b6b4e134f75457faf9948cc1d66` |
| DPM v0.1.1 note | `5229bb5f9d145eb06980ab88d54565ee8ee5ca648a2315ccf43932058ffb90e0` |
| README | `84fd343ece56288e7cde914709199e4d561750ab2ffdbaff1c8cb5717ab196e8` |

Allowed Prototype checks are limited to release identity, manifest/checksum/ZIP inventory coherence, individual artifact identities, absence of downstream join records, and absence of downstream-validator invocation.

The fixture index is pinned provenance. The Repository Analyzer positive fixture and all 26 negative semantic fixtures remain owned and executed by the contract owner, not this repository.

## Implementation trace

| Concern | Implementation surface |
|---|---|
| Four-state policy, synthetic fixture schedules and `F_BI` | `mhd_saucer/hover_closure/confirmatory.py` |
| Coupling and threshold semantics | `mhd_saucer/hover_closure/physics.py` |
| Complete system ledgers | `mhd_saucer/hover_closure/accounting.py` |
| Complete-mass hover pressure and diagnostic fixture mapping | `mhd_saucer/hover_closure/planner.py`, `mhd_saucer/hover_closure/packages.py` |
| Sign, tangent, multiplicity, and mass-feedback roots | `mhd_saucer/hover_closure/roots.py` |
| Staged A-D 720-case search, budget ledger, ranking and 10 m escalation | `mhd_saucer/hover_closure/planner.py` |
| Candidate/request schemas and deterministic packages | `mhd_saucer/hover_closure/packages.py`, `mhd_saucer/hover_closure/schemas/` |
| Pins and identity-only B-002 checks | `mhd_saucer/hover_closure/provenance.py` |
| CLI | `mhd_saucer/cli.py` |
| Thin UI | `app/hover_closure_views.py`, `app/streamlit_app.py` |

## H6 evidence status

The records below were regenerated after the final source repairs and are current acceptance artifacts. Ruff, formatting, strict mypy, build/installed import, tests, CLI/UI, deterministic packages, source integrity, write boundaries, and read-only acceptance audit pass.

| Evidence | Workspace record | External acceptance copy |
|---|---|---|
| Canonical full study | `artifacts/hover_closure/hover_closure_study.json` | `acceptance/hover_closure_study.json` |
| Full-domain summary | `artifacts/hover_closure/full_study_summary.json` | `acceptance/full_study_summary.json` |
| Candidate package reproducibility builds | `artifacts/hover_closure/hover_closure_candidate_a.zip`, `hover_closure_candidate_b.zip` | `acceptance/hover_closure_candidate_a.zip`, `hover_closure_candidate_b.zip` |
| Rich request plus DPM draft adapter reproducibility builds | `artifacts/hover_closure/diagnostic_measurement_request_a.zip`, `diagnostic_measurement_request_b.zip` | `acceptance/diagnostic_measurement_request_a.zip`, `diagnostic_measurement_request_b.zip` |
| Repeat-build identity proof | `artifacts/hover_closure/deterministic_identity.json` | `acceptance/deterministic_identity.json` |
| Final regression transcript | `artifacts/hover_closure/final_pytest.txt` | `acceptance/final_pytest.txt` |
| Independent equation/root fallback | `artifacts/hover_closure/independent_math_verification.json` | `acceptance/independent_math_verification.json` |
| Pinned/B-002 verification | `artifacts/hover_closure/provenance_verification.json` | `acceptance/provenance_verification.json` |
| Write-boundary audit | `artifacts/hover_closure/write_boundary_audit.json` | `acceptance/write_boundary_audit.json` |
| Streamlit health | `artifacts/hover_closure/streamlit_health.json` | `acceptance/streamlit_health.json` |
| Final acceptance report | `docs/HOVER_CLOSURE_ACCEPTANCE_REPORT.md` | `acceptance/HOVER_CLOSURE_ACCEPTANCE_REPORT.md` |

The external acceptance destination is under the authorized pre-edit checkpoint root `C:\Users\jarod\Documents\mhd-saucer-prototype-designer-checkpoints\20260712T185045Z\acceptance`. Its prior contents were replaced and resealed after H6 completed.

## Claim categories

- **Accepted evidence:** unchanged accepted-package content and identities.
- **Modeled estimate:** planner outputs, ledgers, closures, sensitivities, and `modeled_expected_f_bi_N`.
- **Measurement request:** proposed randomized complete four-state acquisition and controls.
- **Production randomization custody:** DPM-owned seed, commitment, final schedule/identity and decoding; Prototype exports seedless policy only.
- **Measured evidence:** not yet present; `real_diagnostic_data_required` remains true.
- **Repository adjudication:** future downstream per-result action under B-002.
- **Build authority:** absent; physical build remains locked and unauthorized.
