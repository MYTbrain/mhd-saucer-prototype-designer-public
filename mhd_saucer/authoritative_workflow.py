"""Stage 0 validation, comparison, and explicit package promotion workflow."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .authoritative_package import (
    EXPECTED_PACKAGE_VERSION,
    AuthoritativePackage,
    AuthoritativePackageError,
    AuthoritativePackageIntegrityError,
    canonical_payload_sha256,
    golden_cases_sha256,
    load_authoritative_package,
    scientific_state_sha256,
    validate_package_against_registry,
)
from .authoritative_registry import (
    ACCEPTED_PACKAGE_REGISTRY,
    REGISTRY_VERSION,
    AcceptedPackageRecord,
    AcceptedPackageRegistryError,
    accepted_package_record_from_dict,
    load_accepted_package_registry,
    resolve_accepted_package_path,
    write_accepted_package_registry,
)
from .golden_validation import GoldenValidationReport, validate_golden_cases
from .pilot_program import PilotProgram, load_pilot_program
from .scientific_state import ScientificState, load_scientific_state


DECISION_BOUNDARY_PATH = "authoritative_repo/data/decision/stage1_decision_boundary.csv"
LINEAGE_PATH = "authoritative_repo/data/evidence/stage1_decision_bound_lineage.csv"
EXPECTED_REQUIRED_PYTHON_FILES = 15
EXPECTED_BOUNDARY_ROWS = 240
EXPECTED_LINEAGE_ROWS = 56
EXPECTED_MANIFEST_PAYLOADS = 123
EXPECTED_CHECKSUM_ROWS = 124
PROMOTION_TOOL_VERSION = "1.1.0"

SCIENTIFIC_CORE_PATHS = (
    "authoritative_repo/data/decision/stage1_scientific_state.json",
    DECISION_BOUNDARY_PATH,
    LINEAGE_PATH,
    "authoritative_repo/docs/STAGE1_SCIENTIFIC_CORE_RECONCILIATION.md",
)
INTEGRATION_SCHEMA_PREFIX = "integration_support/schemas/"
INTEGRATION_MAPPING_PREFIX = "integration_support/mappings/"
VALIDATION_REPORT_PATH = "validation/EXPORT_VALIDATION_REPORT.json"

IDENTICAL_ARTIFACT = "identical_artifact"
PACKAGING_ONLY_REGENERATION = "packaging_only_regeneration"
SCIENTIFIC_STATE_UNCHANGED_WITH_EVIDENCE_OR_CORPUS_CHANGES = (
    "scientific_state_unchanged_with_evidence_or_corpus_changes"
)
SCIENTIFIC_STATE_CHANGED = "scientific_state_changed"
INVALID_REJECTED = "invalid_rejected"


@dataclass(frozen=True)
class ValidatedCandidate:
    package: AuthoritativePackage
    scientific_state: ScientificState
    golden_report: GoldenValidationReport
    pilot_program: PilotProgram
    required_python_files: int
    canonical_boundary_rows: int
    lineage_rows: int
    scientific_state_sha256: str
    canonical_payload_sha256: str
    golden_cases_sha256: str
    export_channel: str
    verifier_exit_code: int
    verifier_stdout: str
    verifier_stderr: str

    @property
    def pilot_inventory(self) -> tuple[int, int, int, int]:
        return (
            len(self.pilot_program.measurement_groups),
            len(self.pilot_program.required_data_tables),
            len(self.pilot_program.mandatory_controls),
            len(self.pilot_program.human_institutional_inputs),
        )


@dataclass(frozen=True)
class PackageComparison:
    classification: str
    reason: str
    candidate_path: str
    candidate_sha256: str | None
    accepted_path: str
    accepted_sha256: str
    scientific_state_matches: bool
    canonical_payload_matches: bool
    golden_cases_match: bool
    pilot_inventory_matches: bool
    decision_boundary_matches: bool
    lineage_matches: bool
    integration_schema_matches: bool
    integration_mapping_matches: bool
    candidate_component_hashes: dict[str, str]
    accepted_component_hashes: dict[str, str]
    changed_payload_paths: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PromotionResult:
    accepted_package_path: Path
    registry_path: Path
    record: AcceptedPackageRecord
    prior_comparison: PackageComparison | None
    promotion_status: str
    history_path: Path | None


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise AuthoritativePackageIntegrityError(message)


def _combined_payload_sha256(
    package: AuthoritativePackage, paths: tuple[str, ...] | list[str]
) -> str:
    digest = hashlib.sha256()
    for path in sorted(set(paths)):
        if path not in package.logical_paths:
            continue
        digest.update(path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(package.read_bytes(path)).digest())
    return digest.hexdigest()


def package_component_hashes(package: AuthoritativePackage) -> dict[str, str]:
    """Hash scientific, evidence, integration, and wrapper components independently."""

    authoritative_paths = tuple(
        path for path in package.logical_paths if path.startswith("authoritative_repo/")
    )
    pilot_paths = tuple(
        path for path in authoritative_paths if "real_diagnostic_pilot" in path.lower()
    )
    schema_paths = tuple(
        path
        for path in package.logical_paths
        if path.startswith(INTEGRATION_SCHEMA_PREFIX)
    )
    mapping_paths = tuple(
        path
        for path in package.logical_paths
        if path.startswith(INTEGRATION_MAPPING_PREFIX)
    )
    package_health_paths = tuple(
        path
        for path in package.logical_paths
        if "package_health" in path.lower() or path == VALIDATION_REPORT_PATH
    )
    return {
        "zip": package.validation.package_sha256,
        "scientific_state": scientific_state_sha256(package),
        "canonical_scientific_payload": _combined_payload_sha256(
            package, list(SCIENTIFIC_CORE_PATHS)
        ),
        "decision_boundary": hashlib.sha256(
            package.read_bytes(DECISION_BOUNDARY_PATH)
        ).hexdigest(),
        "lineage": hashlib.sha256(package.read_bytes(LINEAGE_PATH)).hexdigest(),
        "golden_cases": golden_cases_sha256(package),
        "pilot_contract": _combined_payload_sha256(package, list(pilot_paths)),
        "integration_schema": _combined_payload_sha256(package, list(schema_paths)),
        "integration_mapping": _combined_payload_sha256(package, list(mapping_paths)),
        "authoritative_repo": _combined_payload_sha256(
            package, list(authoritative_paths)
        ),
        "package_health_report": _combined_payload_sha256(
            package, list(package_health_paths)
        ),
        "manifest": hashlib.sha256(package.read_bytes("MANIFEST.json")).hexdigest(),
        "checksums": hashlib.sha256(
            package.read_bytes("CHECKSUMS_SHA256.csv")
        ).hexdigest(),
    }


def _changed_payload_paths(
    accepted: AuthoritativePackage, candidate: AuthoritativePackage
) -> tuple[str, ...]:
    paths = set(accepted.logical_paths) | set(candidate.logical_paths)
    return tuple(
        sorted(
            path
            for path in paths
            if path not in accepted.logical_paths
            or path not in candidate.logical_paths
            or accepted.read_bytes(path) != candidate.read_bytes(path)
        )
    )


def _execute_offline_verifier(package: AuthoritativePackage) -> tuple[int, str, str]:
    with tempfile.TemporaryDirectory(prefix="mhd-stage0-") as temporary_dir:
        root = Path(temporary_dir) / package.validation.archive_root
        for logical_path in package.logical_paths:
            destination = root / logical_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(package.read_bytes(logical_path))
        verifier = root / "validation" / "verify_export.py"
        result = subprocess.run(
            [sys.executable, str(verifier)],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def _compile_required_python(package: AuthoritativePackage) -> int:
    rows = package.manifest.get("files")
    _require(
        isinstance(rows, list), "Manifest files must be available for Python validation"
    )
    python_paths = [
        str(row.get("export_relative_path"))
        for row in rows
        if isinstance(row, dict)
        and row.get("requirement_status") == "required"
        and str(row.get("export_relative_path", "")).endswith(".py")
    ]
    _require(
        len(python_paths) == EXPECTED_REQUIRED_PYTHON_FILES,
        "Required Python payload count changed",
    )
    for path in python_paths:
        try:
            compile(package.read_text(path), path, "exec")
        except (SyntaxError, ValueError, TypeError) as exc:
            raise AuthoritativePackageIntegrityError(
                f"Required Python payload does not compile: {path}"
            ) from exc
    _require(
        "validation/verify_export.py" in python_paths,
        "Required offline verifier is missing",
    )
    return len(python_paths)


def validate_candidate_package(candidate_path: str | Path) -> ValidatedCandidate:
    """Run the independent in-memory Stage 0 acceptance gates."""

    package = load_authoritative_package(
        candidate_path,
        expected_sha256=None,
        source_mode="candidate_validation",
    )
    _require(
        package.validation.package_version == EXPECTED_PACKAGE_VERSION,
        "Candidate package version changed",
    )
    _require(
        package.validation.manifest_payload_count == EXPECTED_MANIFEST_PAYLOADS,
        "Candidate manifest payload count changed",
    )
    _require(
        package.validation.checksum_row_count == EXPECTED_CHECKSUM_ROWS,
        "Candidate checksum row count changed",
    )
    export_channel = str(package.manifest.get("export_channel", ""))
    _require(
        export_channel in {"", "accepted_package", "candidate_export"},
        "Candidate export channel changed",
    )
    _require(
        not any(path.lower().endswith(".pdf") for path in package.logical_paths),
        "Candidate package contains a PDF payload",
    )

    state = load_scientific_state(package)
    golden = validate_golden_cases(package)
    pilot = load_pilot_program(package)
    python_count = _compile_required_python(package)
    boundary_rows = len(package.read_csv(DECISION_BOUNDARY_PATH))
    lineage_rows = len(package.read_csv(LINEAGE_PATH))
    _require(
        boundary_rows == EXPECTED_BOUNDARY_ROWS, "Canonical boundary row count changed"
    )
    _require(
        lineage_rows == EXPECTED_LINEAGE_ROWS, "Canonical lineage row count changed"
    )
    boundary = package.read_csv(DECISION_BOUNDARY_PATH)
    _require(
        {20.0, 50.0, 100.0, 125.0}
        <= {float(row["pressure_target_pa"]) for row in boundary},
        "Canonical pressure coverage changed",
    )
    _require(
        {0.001, 0.05, 0.1} <= {float(row["force_area_m2"]) for row in boundary},
        "Canonical area coverage changed",
    )
    _require(
        {
            "GEO-DISTRIBUTED-RETURN",
            "GEO-EQUAL-VOLUME",
            "GEO-FORCE-CURRENT-EQUAL",
            "GEO-NARROW-CURRENT",
        }
        <= {row["geometry_id"] for row in boundary},
        "Canonical geometry coverage changed",
    )
    _require(
        {
            "direct_measured_stage1",
            "measured_contextual_engineering_bound",
            "modeled_parameter",
            "sensitivity_assumption",
        }
        <= {row["evidence_tier"] for row in boundary},
        "Canonical evidence-tier coverage changed",
    )
    _require(
        golden.passed and golden.identity_check_count == 190,
        "Golden identities changed",
    )
    _require(
        (
            len(pilot.measurement_groups),
            len(pilot.required_data_tables),
            len(pilot.mandatory_controls),
            len(pilot.human_institutional_inputs),
        )
        == (8, 8, 10, 5),
        "Pilot inventory changed",
    )
    _require(state.source_pdf_count == 0, "Candidate contains source PDF payloads")
    _require(
        state.restricted_document_count == 0, "Candidate contains restricted documents"
    )
    _require(
        state.physical_build_state == "locked_not_authorized", "No-build lock changed"
    )
    _require(
        state.physical_build_authorized is False, "Physical build became authorized"
    )
    _require(state.accepted_state_changed is False, "Accepted scientific state changed")
    report = package.read_json(VALIDATION_REPORT_PATH)
    _require(isinstance(report, dict), "Candidate validation report must be an object")
    _require(
        report.get("validation_status") == "pass", "Candidate validation report failed"
    )
    if export_channel:
        _require(
            report.get("export_channel") == export_channel,
            "Validation report channel changed",
        )
    verifier_exit_code, verifier_stdout, verifier_stderr = _execute_offline_verifier(
        package
    )
    _require(verifier_exit_code == 0, "Candidate offline verifier failed")
    _require(
        "checksum_verification=pass" in verifier_stdout,
        "Candidate offline verifier did not report success",
    )

    return ValidatedCandidate(
        package=package,
        scientific_state=state,
        golden_report=golden,
        pilot_program=pilot,
        required_python_files=python_count,
        canonical_boundary_rows=boundary_rows,
        lineage_rows=lineage_rows,
        scientific_state_sha256=scientific_state_sha256(package),
        canonical_payload_sha256=canonical_payload_sha256(package),
        golden_cases_sha256=golden_cases_sha256(package),
        export_channel=export_channel or "legacy_accepted_package",
        verifier_exit_code=verifier_exit_code,
        verifier_stdout=verifier_stdout,
        verifier_stderr=verifier_stderr,
    )


def compare_candidate_package(
    candidate_path: str | Path,
    *,
    registry_path: str | Path = ACCEPTED_PACKAGE_REGISTRY,
) -> PackageComparison:
    """Compare a candidate to the accepted package without promoting it."""

    registry = Path(registry_path)
    record = load_accepted_package_registry(registry)
    accepted_path = resolve_accepted_package_path(record, registry)
    accepted = load_authoritative_package(
        accepted_path,
        expected_sha256=record.accepted_zip_sha256,
        source_mode="accepted_registry",
    )
    validate_package_against_registry(accepted, record)

    candidate = Path(candidate_path)
    empty_hashes: dict[str, str] = {}

    def result(
        *,
        classification: str,
        reason: str,
        candidate_sha256: str | None,
        matches: dict[str, bool] | None = None,
        candidate_hashes: dict[str, str] | None = None,
        accepted_hashes: dict[str, str] | None = None,
        changed_paths: tuple[str, ...] = (),
    ) -> PackageComparison:
        flags = matches or {}
        return PackageComparison(
            classification=classification,
            reason=reason,
            candidate_path=str(candidate.resolve()),
            candidate_sha256=candidate_sha256,
            accepted_path=str(accepted_path),
            accepted_sha256=record.accepted_zip_sha256,
            scientific_state_matches=flags.get("scientific_state", False),
            canonical_payload_matches=flags.get("canonical_scientific_payload", False),
            golden_cases_match=flags.get("golden_cases", False),
            pilot_inventory_matches=flags.get("pilot_contract", False),
            decision_boundary_matches=flags.get("decision_boundary", False),
            lineage_matches=flags.get("lineage", False),
            integration_schema_matches=flags.get("integration_schema", False),
            integration_mapping_matches=flags.get("integration_mapping", False),
            candidate_component_hashes=candidate_hashes or empty_hashes,
            accepted_component_hashes=accepted_hashes or empty_hashes,
            changed_payload_paths=changed_paths,
        )

    try:
        structural = load_authoritative_package(
            candidate,
            expected_sha256=None,
            source_mode="candidate_validation",
        )
    except AuthoritativePackageError as exc:
        return result(
            classification=INVALID_REJECTED,
            reason=str(exc),
            candidate_sha256=None,
        )

    accepted_hashes = package_component_hashes(accepted)
    candidate_hashes = package_component_hashes(structural)
    changed_paths = _changed_payload_paths(accepted, structural)
    matches = {
        key: candidate_hashes[key] == accepted_hashes[key]
        for key in accepted_hashes
        if key != "zip"
    }
    if not matches["scientific_state"]:
        return result(
            classification=SCIENTIFIC_STATE_CHANGED,
            reason="Candidate scientific-state bytes differ from the accepted package.",
            candidate_sha256=structural.validation.package_sha256,
            matches=matches,
            candidate_hashes=candidate_hashes,
            accepted_hashes=accepted_hashes,
            changed_paths=changed_paths,
        )

    try:
        validated = validate_candidate_package(candidate)
    except Exception as exc:
        return result(
            classification=INVALID_REJECTED,
            reason=str(exc),
            candidate_sha256=structural.validation.package_sha256,
            matches=matches,
            candidate_hashes=candidate_hashes,
            accepted_hashes=accepted_hashes,
            changed_paths=changed_paths,
        )

    accepted_pilot = load_pilot_program(accepted)
    pilot_inventory_matches = validated.pilot_inventory == (
        len(accepted_pilot.measurement_groups),
        len(accepted_pilot.required_data_tables),
        len(accepted_pilot.mandatory_controls),
        len(accepted_pilot.human_institutional_inputs),
    )
    matches["pilot_contract"] = matches["pilot_contract"] and pilot_inventory_matches
    core_keys = (
        "canonical_scientific_payload",
        "decision_boundary",
        "lineage",
        "golden_cases",
        "pilot_contract",
        "integration_schema",
        "integration_mapping",
    )
    if validated.package.validation.package_sha256 == record.accepted_zip_sha256:
        classification = IDENTICAL_ARTIFACT
        reason = "Candidate ZIP is byte-identical to the accepted artifact."
    elif not all(matches[key] for key in core_keys):
        classification = SCIENTIFIC_STATE_CHANGED
        changed_core = ", ".join(key for key in core_keys if not matches[key])
        reason = f"Candidate changed scientific-core or integration-contract components: {changed_core}."
    elif matches["authoritative_repo"]:
        classification = PACKAGING_ONLY_REGENERATION
        reason = "Only package wrappers changed; scientific, evidence, golden, pilot, and integration payloads stayed identical."
    else:
        classification = SCIENTIFIC_STATE_UNCHANGED_WITH_EVIDENCE_OR_CORPUS_CHANGES
        reason = "Scientific state, canonical core, golden cases, pilot contract, and integration mappings are unchanged; evidence or corpus-derived package payloads changed."

    return result(
        classification=classification,
        reason=reason,
        candidate_sha256=validated.package.validation.package_sha256,
        matches=matches,
        candidate_hashes=candidate_hashes,
        accepted_hashes=accepted_hashes,
        changed_paths=changed_paths,
    )


def _copy_immutable(source: Path, destination: Path, expected_sha256: str) -> None:
    if destination.exists():
        existing_hash = hashlib.sha256(destination.read_bytes()).hexdigest()
        _require(
            existing_hash == expected_sha256,
            "Immutable accepted package path already contains different bytes",
        )
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f".{destination.name}.{os.getpid()}.tmp")
    try:
        with source.open("rb") as input_file, temporary.open("xb") as output_file:
            shutil.copyfileobj(input_file, output_file)
        copied_hash = hashlib.sha256(temporary.read_bytes()).hexdigest()
        if copied_hash != expected_sha256:
            raise AuthoritativePackageIntegrityError(
                "Accepted package copy verification failed"
            )
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    copied_hash = hashlib.sha256(destination.read_bytes()).hexdigest()
    if copied_hash != expected_sha256:
        raise AuthoritativePackageIntegrityError(
            "Accepted package copy verification failed"
        )


def promote_authoritative_package(
    candidate_path: str | Path,
    *,
    promotion_note: str,
    registry_path: str | Path = ACCEPTED_PACKAGE_REGISTRY,
) -> PromotionResult:
    """Explicitly promote a fully validated candidate into hash-addressed storage."""

    note = str(promotion_note).strip()
    _require(bool(note), "A promotion note is required")
    registry = Path(registry_path)
    accepted_dir = registry.parent
    prior_comparison: PackageComparison | None = None
    prior_record: AcceptedPackageRecord | None = None
    if registry.exists():
        prior_record = load_accepted_package_registry(registry)
        prior_comparison = compare_candidate_package(
            candidate_path, registry_path=registry
        )
        _require(
            prior_comparison.classification
            in {
                IDENTICAL_ARTIFACT,
                PACKAGING_ONLY_REGENERATION,
                SCIENTIFIC_STATE_UNCHANGED_WITH_EVIDENCE_OR_CORPUS_CHANGES,
            },
            f"Candidate is not promotion eligible: {prior_comparison.classification}",
        )
        if prior_comparison.classification == IDENTICAL_ARTIFACT:
            accepted_path = resolve_accepted_package_path(prior_record, registry)
            return PromotionResult(
                accepted_package_path=accepted_path,
                registry_path=registry.resolve(),
                record=prior_record,
                prior_comparison=prior_comparison,
                promotion_status="no_op_identical",
                history_path=None,
            )

    validated = validate_candidate_package(candidate_path)
    package_validation = validated.package.validation
    immutable_name = f"{package_validation.package_id}__sha256_{package_validation.package_sha256}.zip"
    destination = accepted_dir / immutable_name
    _copy_immutable(
        Path(candidate_path), destination, package_validation.package_sha256
    )

    accepted_copy = load_authoritative_package(
        destination,
        expected_sha256=package_validation.package_sha256,
        source_mode="accepted_copy_validation",
    )
    accepted_copy_validation = validate_candidate_package(destination)
    _require(
        accepted_copy_validation.golden_report.passed,
        "Golden validation failed from immutable accepted copy",
    )

    state = validated.scientific_state
    timestamp = datetime.now(timezone.utc).isoformat()
    timestamp_slug = timestamp.replace(":", "").replace("+", "_")
    history_relative = f"promotion_history/{timestamp_slug}__sha256_{package_validation.package_sha256}.json"
    history_path = accepted_dir / Path(history_relative)
    stage0_summary = {
        "status": "passed",
        "zip_sha256": package_validation.package_sha256,
        "zip_size_bytes": package_validation.package_size_bytes,
        "manifest_payload_count": package_validation.manifest_payload_count,
        "checksum_row_count": package_validation.checksum_row_count,
        "required_python_files": validated.required_python_files,
        "verifier_exit_code": validated.verifier_exit_code,
        "verifier_stdout": validated.verifier_stdout,
        "archive_file_count": package_validation.archive_file_count,
        "canonical_boundary_rows": validated.canonical_boundary_rows,
        "lineage_rows": validated.lineage_rows,
        "source_pdf_count": state.source_pdf_count,
        "restricted_document_count": state.restricted_document_count,
    }
    golden_result = {
        "passed": validated.golden_report.passed,
        "case_count": validated.golden_report.case_count,
        "unique_case_count": validated.golden_report.unique_case_count,
        "mapped_case_count": validated.golden_report.mapped_case_count,
        "identity_check_count": validated.golden_report.identity_check_count,
        "shared_field_mismatch_count": validated.golden_report.shared_field_mismatch_count,
    }
    pilot_inventory = {
        "measurement_groups": validated.pilot_inventory[0],
        "data_tables": validated.pilot_inventory[1],
        "mandatory_controls": validated.pilot_inventory[2],
        "human_institutional_inputs": validated.pilot_inventory[3],
    }
    record = AcceptedPackageRecord(
        registry_version=REGISTRY_VERSION,
        accepted_package_path=immutable_name,
        accepted_zip_sha256=package_validation.package_sha256,
        accepted_zip_size_bytes=package_validation.package_size_bytes,
        scientific_state_sha256=validated.scientific_state_sha256,
        canonical_payload_sha256=validated.canonical_payload_sha256,
        golden_cases_sha256=validated.golden_cases_sha256,
        package_id=package_validation.package_id,
        package_version=package_validation.package_version,
        model_version=state.model_version,
        schema_version=state.schema_version,
        decision_policy_version=state.decision_policy_version,
        production_outcome=state.production_outcome,
        physical_build_state=state.physical_build_state,
        physical_build_authorized=state.physical_build_authorized,
        confirmatory_boundary_status=state.confirmatory_boundary_state,
        confirmatory_boundary_pressure_Pa=state.confirmatory_boundary_pressure_Pa,
        provisional_checkout_pressure_Pa=state.provisional_checkout_pressure_Pa,
        provisional_checkout_area_m2=(
            state.provisional_checkout_area_min_m2,
            state.provisional_checkout_area_max_m2,
        ),
        provisional_checkout_force_N=(
            state.provisional_checkout_force_min_N,
            state.provisional_checkout_force_max_N,
        ),
        source_pdf_count=state.source_pdf_count,
        restricted_document_count=state.restricted_document_count,
        accepted_state_changed=state.accepted_state_changed,
        promotion_timestamp=timestamp,
        promotion_note=note,
        source_candidate_path=str(Path(candidate_path).resolve()),
        source_candidate_sha256=package_validation.package_sha256,
        export_channel=validated.export_channel,
        comparison_classification=(
            prior_comparison.classification
            if prior_comparison
            else "initial_acceptance"
        ),
        previous_accepted_package_path=(
            prior_record.accepted_package_path if prior_record else None
        ),
        previous_accepted_package_sha256=(
            prior_record.accepted_zip_sha256 if prior_record else None
        ),
        rollback_package_path=(
            prior_record.accepted_package_path if prior_record else None
        ),
        rollback_package_sha256=(
            prior_record.accepted_zip_sha256 if prior_record else None
        ),
        stage0_validation_summary=stage0_summary,
        golden_case_result=golden_result,
        pilot_inventory=pilot_inventory,
        promotion_tool_version=PROMOTION_TOOL_VERSION,
        promotion_history_path=history_relative,
    )
    validate_package_against_registry(accepted_copy, record)
    _write_json_atomic(
        history_path,
        {
            "history_version": "1.0.0",
            "event": "promotion",
            "promotion_status": "promoted",
            "promotion_timestamp": timestamp,
            "promotion_tool_version": PROMOTION_TOOL_VERSION,
            "source_candidate": {
                "path": str(Path(candidate_path).resolve()),
                "sha256": package_validation.package_sha256,
            },
            "comparison": prior_comparison.to_dict() if prior_comparison else None,
            "previous_record": prior_record.to_json_dict() if prior_record else None,
            "accepted_record": record.to_json_dict(),
        },
    )
    write_accepted_package_registry(record, registry)
    persisted_record = load_accepted_package_registry(registry)
    persisted_path = resolve_accepted_package_path(persisted_record, registry)
    persisted_package = load_authoritative_package(
        persisted_path,
        expected_sha256=persisted_record.accepted_zip_sha256,
        source_mode="accepted_registry_verification",
    )
    validate_package_against_registry(persisted_package, persisted_record)
    return PromotionResult(
        accepted_package_path=destination.resolve(),
        registry_path=registry.resolve(),
        record=record,
        prior_comparison=prior_comparison,
        promotion_status="promoted",
        history_path=history_path.resolve(),
    )


def rollback_authoritative_package(
    *,
    promotion_note: str,
    registry_path: str | Path = ACCEPTED_PACKAGE_REGISTRY,
) -> PromotionResult:
    """Atomically restore the prior immutable accepted record from promotion history."""

    note = str(promotion_note).strip()
    _require(bool(note), "A rollback note is required")
    registry = Path(registry_path)
    current = load_accepted_package_registry(registry)
    _require(
        bool(current.promotion_history_path), "Accepted package has no rollback history"
    )
    history_path = (registry.parent / str(current.promotion_history_path)).resolve()
    try:
        history_path.relative_to(registry.parent.resolve())
    except ValueError as exc:
        raise AcceptedPackageRegistryError(
            "Rollback history resolves outside registry"
        ) from exc
    try:
        history = json.loads(history_path.read_text(encoding="utf-8-sig"))
        previous_payload = history["previous_record"]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError) as exc:
        raise AcceptedPackageRegistryError(
            "Rollback history is missing or invalid"
        ) from exc
    _require(
        isinstance(previous_payload, dict), "Rollback history has no previous record"
    )
    previous = accepted_package_record_from_dict(previous_payload)
    target_path = resolve_accepted_package_path(previous, registry)
    target = load_authoritative_package(
        target_path,
        expected_sha256=previous.accepted_zip_sha256,
        source_mode="rollback_validation",
    )
    validate_package_against_registry(target, previous)

    timestamp = datetime.now(timezone.utc).isoformat()
    timestamp_slug = timestamp.replace(":", "").replace("+", "_")
    rollback_history_relative = f"promotion_history/{timestamp_slug}__rollback_to_sha256_{previous.accepted_zip_sha256}.json"
    rollback_history_path = registry.parent / Path(rollback_history_relative)
    restored = replace(
        previous,
        promotion_timestamp=timestamp,
        promotion_note=note,
        previous_accepted_package_path=current.accepted_package_path,
        previous_accepted_package_sha256=current.accepted_zip_sha256,
        rollback_package_path=current.accepted_package_path,
        rollback_package_sha256=current.accepted_zip_sha256,
        comparison_classification="explicit_rollback",
        promotion_tool_version=PROMOTION_TOOL_VERSION,
        promotion_history_path=rollback_history_relative,
    )
    _write_json_atomic(
        rollback_history_path,
        {
            "history_version": "1.0.0",
            "event": "rollback",
            "promotion_status": "rolled_back",
            "promotion_timestamp": timestamp,
            "promotion_tool_version": PROMOTION_TOOL_VERSION,
            "previous_record": current.to_json_dict(),
            "accepted_record": restored.to_json_dict(),
        },
    )
    write_accepted_package_registry(restored, registry)
    persisted = load_accepted_package_registry(registry)
    persisted_path = resolve_accepted_package_path(persisted, registry)
    persisted_package = load_authoritative_package(
        persisted_path,
        expected_sha256=persisted.accepted_zip_sha256,
        source_mode="accepted_registry_verification",
    )
    validate_package_against_registry(persisted_package, persisted)
    return PromotionResult(
        accepted_package_path=persisted_path,
        registry_path=registry.resolve(),
        record=persisted,
        prior_comparison=None,
        promotion_status="rolled_back",
        history_path=rollback_history_path.resolve(),
    )
