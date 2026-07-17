"""Immutable scientific state imported from the authoritative package."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .authoritative_package import AuthoritativePackage


SCIENTIFIC_STATE_PATH = "authoritative_repo/data/decision/stage1_scientific_state.json"
EVIDENCE_PACK_PATH = "export/stage1_prototype_evidence_pack_v3.json"
PILOT_SUMMARY_PATH = (
    "authoritative_repo/data/decision/stage1_real_diagnostic_pilot_program_summary.json"
)
EXPORT_REPORT_PATH = "validation/EXPORT_VALIDATION_REPORT.json"

EXPECTED_VERSION = "3.0.0"
EXPECTED_PRODUCTION_OUTCOME = "real_diagnostic_data_required"
EXPECTED_PHYSICAL_BUILD_STATE = "locked_not_authorized"

LEGACY_MODEL_IS_AUTHORITATIVE = False
LEGACY_MODEL_DISPOSITION = "legacy_idealized_exploratory_not_authoritative"


class ScientificStateError(RuntimeError):
    """Raised when an immutable authoritative state value differs."""


@dataclass(frozen=True)
class ScientificState:
    model_version: str
    schema_version: str
    decision_policy_version: str
    production_outcome: str
    physical_build_state: str
    physical_build_authorized: bool
    provisional_checkout_pressure_Pa: float
    provisional_checkout_area_min_m2: float
    provisional_checkout_area_max_m2: float
    provisional_checkout_force_min_N: float
    provisional_checkout_force_max_N: float
    confirmatory_boundary_state: str
    confirmatory_boundary_pressure_Pa: float | None
    source_pdf_count: int
    restricted_document_count: int
    accepted_state_changed: bool


def _object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ScientificStateError(f"{label} must be a JSON object")
    return value


def _expect(label: str, actual: Any, expected: Any) -> None:
    if actual != expected:
        raise ScientificStateError(
            f"Immutable scientific state mismatch for {label}: "
            f"expected {expected!r}, received {actual!r}"
        )


def load_scientific_state(package: AuthoritativePackage) -> ScientificState:
    """Load cross-checked state and reject any change to accepted values."""

    canonical = _object(package.read_json(SCIENTIFIC_STATE_PATH), "Scientific state")
    evidence_pack = _object(package.read_json(EVIDENCE_PACK_PATH), "Evidence pack")
    report = _object(package.read_json(EXPORT_REPORT_PATH), "Export report")
    pilot_summary_file = _object(package.read_json(PILOT_SUMMARY_PATH), "Pilot summary")

    embedded_state = _object(
        evidence_pack.get("scientific_state"), "Embedded scientific state"
    )
    integration_rules = _object(
        evidence_pack.get("integration_rules"), "Integration rules"
    )
    source_contract = _object(evidence_pack.get("source_contract"), "Source contract")
    pilot_program = _object(evidence_pack.get("pilot_program"), "Pilot program")
    pilot_summary = _object(pilot_program.get("summary"), "Embedded pilot summary")
    pilot_analysis = _object(
        pilot_program.get("analysis_summary"), "Pilot analysis summary"
    )
    report_core = _object(report.get("scientific_core"), "Scientific core report")
    report_versions = _object(report_core.get("versions"), "Scientific core versions")

    _expect("embedded scientific state", embedded_state, canonical)
    _expect("embedded pilot summary", pilot_summary, pilot_summary_file)
    _expect("pack version", evidence_pack.get("pack_version"), EXPECTED_VERSION)
    expected_contract = {
        "scientific_model_version": EXPECTED_VERSION,
        "scientific_schema_version": EXPECTED_VERSION,
        "decision_policy_version": EXPECTED_VERSION,
    }
    _expect("source contract", source_contract, expected_contract)
    _expect("export report versions", report_versions, expected_contract)

    _expect(
        "model version", canonical.get("scientific_model_version"), EXPECTED_VERSION
    )
    _expect("schema version", canonical.get("schema_version"), EXPECTED_VERSION)
    _expect(
        "decision policy version",
        canonical.get("decision_policy_version"),
        EXPECTED_VERSION,
    )
    _expect(
        "production outcome",
        canonical.get("terminal_scientific_outcome"),
        EXPECTED_PRODUCTION_OUTCOME,
    )
    _expect(
        "integration production outcome",
        integration_rules.get("production_outcome"),
        EXPECTED_PRODUCTION_OUTCOME,
    )
    _expect(
        "pilot production outcome",
        pilot_summary.get("current_production_outcome"),
        EXPECTED_PRODUCTION_OUTCOME,
    )
    _expect(
        "report production outcome",
        report.get("production_outcome"),
        EXPECTED_PRODUCTION_OUTCOME,
    )

    _expect(
        "physical build state",
        canonical.get("physical_build_state"),
        EXPECTED_PHYSICAL_BUILD_STATE,
    )
    _expect(
        "integration physical build state",
        integration_rules.get("physical_build_state"),
        EXPECTED_PHYSICAL_BUILD_STATE,
    )
    _expect(
        "pilot physical build state",
        pilot_summary.get("physical_build_state"),
        EXPECTED_PHYSICAL_BUILD_STATE,
    )
    _expect(
        "report physical build state",
        report.get("physical_build_state"),
        EXPECTED_PHYSICAL_BUILD_STATE,
    )
    _expect(
        "physical build authorization",
        canonical.get("physical_build_authorized"),
        False,
    )
    _expect(
        "pilot physical build authorization",
        pilot_summary.get("physical_build_authorized"),
        False,
    )

    checkout = _object(
        integration_rules.get("provisional_checkout"), "Provisional checkout"
    )
    _expect("checkout pressure", checkout.get("pressure_pa"), 20.0)
    _expect("checkout areas", checkout.get("force_areas_m2"), [0.05, 0.1])
    _expect("checkout force range", checkout.get("force_range_n"), [1.0, 2.0])
    _expect("checkout status", checkout.get("status"), "provisional_only")
    _expect("canonical checkout pressure", canonical.get("checkout_pressure_pa"), 20.0)

    confirmatory = _object(
        integration_rules.get("confirmatory_boundary"), "Confirmatory boundary"
    )
    _expect("confirmatory state", confirmatory.get("status"), "unresolved")
    _expect("confirmatory pressure", confirmatory.get("pressure_pa"), None)
    _expect(
        "canonical confirmatory state",
        canonical.get("confirmatory_boundary_status"),
        "boundary_unresolved",
    )
    _expect(
        "canonical confirmatory pressure",
        canonical.get("confirmatory_pressure_pa"),
        None,
    )
    _expect(
        "report confirmatory state",
        report.get("confirmatory_status"),
        "boundary_unresolved",
    )

    source_pdf_count = report.get("source_corpus_pdfs_included")
    restricted_count = report.get("restricted_documents_included")
    _expect("source PDF count", source_pdf_count, 0)
    _expect("restricted document count", restricted_count, 0)
    _expect(
        "canonical sources unchanged", report.get("canonical_sources_unchanged"), True
    )
    _expect(
        "synthetic data changes production state",
        pilot_analysis.get("synthetic_data_changes_production_state"),
        False,
    )

    accepted_state_changed = not (
        embedded_state == canonical
        and report.get("canonical_sources_unchanged") is True
        and pilot_analysis.get("synthetic_data_changes_production_state") is False
    )
    _expect("accepted scientific state changed", accepted_state_changed, False)

    validation = package.validation
    _expect(
        "validated package model version",
        validation.scientific_model_version,
        EXPECTED_VERSION,
    )
    _expect(
        "validated package schema version",
        validation.scientific_schema_version,
        EXPECTED_VERSION,
    )
    _expect(
        "validated package policy version",
        validation.decision_policy_version,
        EXPECTED_VERSION,
    )

    return ScientificState(
        model_version=EXPECTED_VERSION,
        schema_version=EXPECTED_VERSION,
        decision_policy_version=EXPECTED_VERSION,
        production_outcome=EXPECTED_PRODUCTION_OUTCOME,
        physical_build_state=EXPECTED_PHYSICAL_BUILD_STATE,
        physical_build_authorized=False,
        provisional_checkout_pressure_Pa=20.0,
        provisional_checkout_area_min_m2=0.05,
        provisional_checkout_area_max_m2=0.1,
        provisional_checkout_force_min_N=1.0,
        provisional_checkout_force_max_N=2.0,
        confirmatory_boundary_state="unresolved",
        confirmatory_boundary_pressure_Pa=None,
        source_pdf_count=int(source_pdf_count),
        restricted_document_count=int(restricted_count),
        accepted_state_changed=False,
    )
