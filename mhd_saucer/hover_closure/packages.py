"""Canonical JSON identities and deterministic candidate/request packages."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import types
import unicodedata
from collections.abc import Mapping as MappingABC
from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import (
    Any,
    Iterable,
    Mapping,
    TypeVar,
    Union,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo

import jsonschema
import rfc8785

from .confirmatory import (
    CONFIRMATORY_CONTROL_IDS,
    CONFIRMATORY_MEASUREMENT_IDS,
    FOUR_STATES,
    primary_estimator_spec,
    production_randomization_policy,
)
from .planner import HOVER_EXTENSION_MEASUREMENT_IDS
from .provenance import (
    DECLARED_IDENTITIES,
    DPM_ROOT,
    source_provenance_snapshot,
)
from .types import CandidateResult, DiagnosticMeasurementRequestV1, StudyResult


SCHEMA_DIR = Path(__file__).with_name("schemas")
CANDIDATE_SCHEMA_PATH = SCHEMA_DIR / "hover_closure_candidate.schema.json"
RICH_REQUEST_SCHEMA_PATH = SCHEMA_DIR / "diagnostic_measurement_request.schema.json"
BUNDLED_DPM_SCHEMA_PATH = SCHEMA_DIR / "dpm_v0_1_0_handoff_draft.schema.json"
ADAPTER_ENVELOPE_SCHEMA_PATH = SCHEMA_DIR / "dpm_v0_1_0_adapter_envelope.schema.json"
EXTERNAL_DPM_SCHEMA_PATH = (
    DPM_ROOT / "fixtures/handoff_draft/measurement_request.schema.json"
)
EXPECTED_DPM_SCHEMA_SHA256 = (
    "81d0daf479d6709724a9dc1211128e203c53555a0110e11abaf827c5409ca194"
)
MAX_JCS_SAFE_INTEGER = (1 << 53) - 1
T = TypeVar("T")


class PackageError(RuntimeError):
    """Raised when deterministic package construction or verification fails."""


def to_primitive(value: Any) -> Any:
    if is_dataclass(value):
        return {
            field.name: to_primitive(getattr(value, field.name))
            for field in fields(value)
        }
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {str(key): to_primitive(item) for key, item in value.items()}
    if isinstance(value, (tuple, list, set, frozenset)):
        return [to_primitive(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    if hasattr(value, "item") and callable(value.item):
        return to_primitive(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        raise PackageError("nonfinite values cannot be serialized")
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise PackageError(f"unsupported package value: {type(value).__name__}")


def _decode_value(annotation: object, value: object, path: str) -> object:
    """Strictly restore immutable public records from their canonical mapping form."""

    if annotation is Any:
        return value
    origin = get_origin(cast(Any, annotation))
    arguments = get_args(cast(Any, annotation))
    if origin in {types.UnionType, Union}:
        if value is None and type(None) in arguments:
            return None
        failures: list[str] = []
        for member in arguments:
            if member is type(None):
                continue
            try:
                return _decode_value(member, value, path)
            except PackageError as exc:
                failures.append(str(exc))
        raise PackageError(
            f"{path} does not match its union type: {'; '.join(failures)}"
        )
    if isinstance(annotation, type) and is_dataclass(annotation):
        if not isinstance(value, MappingABC):
            raise PackageError(f"{path} must be an object")
        mapping = {str(key): item for key, item in value.items()}
        expected_fields = {item.name for item in fields(annotation)}
        if set(mapping) != expected_fields:
            missing = sorted(expected_fields - set(mapping))
            extra = sorted(set(mapping) - expected_fields)
            raise PackageError(
                f"{path} dataclass members differ: missing={missing} extra={extra}"
            )
        hints = get_type_hints(annotation)
        decoded = {
            item.name: _decode_value(
                hints[item.name], mapping[item.name], f"{path}.{item.name}"
            )
            for item in fields(annotation)
        }
        constructor = cast(Any, annotation)
        result: object = constructor(**decoded)
        return result
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        try:
            return annotation(value)
        except (TypeError, ValueError) as exc:
            raise PackageError(f"{path} has an invalid enum value: {value!r}") from exc
    if origin is tuple:
        if not isinstance(value, (tuple, list)):
            raise PackageError(f"{path} must be an array")
        if len(arguments) == 2 and arguments[1] is Ellipsis:
            return tuple(
                _decode_value(arguments[0], item, f"{path}[{index}]")
                for index, item in enumerate(value)
            )
        if len(value) != len(arguments):
            raise PackageError(f"{path} has the wrong tuple length")
        return tuple(
            _decode_value(member, item, f"{path}[{index}]")
            for index, (member, item) in enumerate(zip(arguments, value))
        )
    if origin in {dict, Mapping, MappingABC}:
        if not isinstance(value, MappingABC):
            raise PackageError(f"{path} must be an object")
        key_type, value_type = arguments or (str, Any)
        return {
            _decode_value(key_type, key, f"{path}.<key>"): _decode_value(
                value_type, item, f"{path}.{key}"
            )
            for key, item in value.items()
        }
    if annotation is str:
        if not isinstance(value, str):
            raise PackageError(f"{path} must be a string")
        return value
    if annotation is bool:
        if not isinstance(value, bool):
            raise PackageError(f"{path} must be a boolean")
        return value
    if annotation is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise PackageError(f"{path} must be an integer")
        return value
    if annotation is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise PackageError(f"{path} must be numeric")
        result_float = float(value)
        if not math.isfinite(result_float):
            raise PackageError(f"{path} must be finite")
        return result_float
    if annotation is type(None):
        if value is not None:
            raise PackageError(f"{path} must be null")
        return None
    raise PackageError(f"{path} uses an unsupported annotation: {annotation!r}")


def _dataclass_from_mapping(
    record_type: type[T], payload: Mapping[str, Any], label: str
) -> T:
    restored = _decode_value(
        record_type, cast(Mapping[str, object], dict(payload)), label
    )
    if not isinstance(restored, record_type):
        raise PackageError(f"{label} did not restore as {record_type.__name__}")
    return restored


def candidate_result_from_mapping(payload: Mapping[str, Any]) -> CandidateResult:
    """Restore one canonical CandidateResult without recomputing any solver work."""

    return _dataclass_from_mapping(CandidateResult, payload, "candidate")


def study_result_from_mapping(payload: Mapping[str, Any]) -> StudyResult:
    """Restore a canonical StudyResult for verified continuation/replay workflows."""

    return _dataclass_from_mapping(StudyResult, payload, "study")


def canonical_json_bytes(value: Any) -> bytes:
    try:
        encoded = rfc8785.dumps(to_primitive(value))
    except (TypeError, ValueError) as exc:
        raise PackageError(f"value cannot be encoded as RFC 8785 JSON: {exc}") from exc
    if not isinstance(encoded, bytes):
        raise PackageError("RFC 8785 encoder did not return bytes")
    return encoded


def _reject_duplicate_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise PackageError(f"duplicate JSON object key: {key}")
        result[key] = value
    return result


def _parse_jcs_integer(token: str) -> int | float:
    value = int(token)
    if -MAX_JCS_SAFE_INTEGER <= value <= MAX_JCS_SAFE_INTEGER:
        return value
    as_float = float(token)
    if not math.isfinite(as_float):
        raise PackageError(
            "canonical JSON number is outside the finite IEEE-754 domain"
        )
    return as_float


def canonical_json_loads(data: str | bytes | bytearray) -> Any:
    """Load JCS while preserving large integral-valued IEEE-754 numbers as floats.

    RFC 8785 may render an exactly integral float without a decimal point. Python's
    default decoder then returns an arbitrary-precision ``int`` that the JCS encoder
    correctly rejects outside the interoperable safe-integer domain. Parsing only
    those large integer tokens back to finite binary64 restores byte-stable reloads.
    """

    def reject_constant(token: str) -> None:
        raise PackageError(f"nonfinite JSON constant is prohibited: {token}")

    try:
        return json.loads(
            data,
            parse_int=_parse_jcs_integer,
            parse_constant=reject_constant,
            object_pairs_hook=_reject_duplicate_object,
        )
    except (TypeError, ValueError) as exc:
        raise PackageError(f"invalid canonical JSON: {exc}") from exc


def semantic_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def _schema(path: Path) -> dict[str, Any]:
    schema = canonical_json_loads(path.read_bytes())
    if not isinstance(schema, dict):
        raise PackageError(f"schema is not an object: {path}")
    return schema


def _validate_schema(instance: Mapping[str, Any], schema: Mapping[str, Any]) -> None:
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(
        validator.iter_errors(instance), key=lambda error: list(error.absolute_path)
    )
    if errors:
        first = errors[0]
        location = "/".join(str(item) for item in first.absolute_path) or "$"
        raise PackageError(f"schema validation failed at {location}: {first.message}")


def _validate(instance: Mapping[str, Any], schema_path: Path) -> None:
    _validate_schema(instance, _schema(schema_path))


def _validated_member_paths(names: Iterable[str]) -> tuple[str, ...]:
    result = tuple(names)
    normalized_seen: dict[str, str] = {}
    windows_reserved = {
        "con",
        "prn",
        "aux",
        "nul",
        *(f"com{index}" for index in range(1, 10)),
        *(f"lpt{index}" for index in range(1, 10)),
    }
    for name in result:
        if (
            not name
            or any(ord(character) < 32 for character in name)
            or "\\" in name
            or name.endswith("/")
        ):
            raise PackageError(f"unsafe package path: {name!r}")
        if re.match(r"^[A-Za-z]:", name):
            raise PackageError(f"drive-qualified package path: {name}")
        pure = PurePosixPath(name)
        normalized = pure.as_posix()
        if pure.is_absolute() or any(part in {"", ".", ".."} for part in pure.parts):
            raise PackageError(f"unsafe package path: {name}")
        collision_key = unicodedata.normalize("NFC", name).casefold()
        if collision_key in normalized_seen:
            raise PackageError(
                f"case/Unicode-colliding package paths: {normalized_seen[collision_key]} and {name}"
            )
        if (
            normalized != name
            or "//" in name
            or "/./" in name
            or unicodedata.normalize("NFC", name) != name
        ):
            raise PackageError(f"non-normalized package path: {name}")
        for part in pure.parts:
            reserved_stem = part.casefold().split(".", 1)[0]
            if (
                ":" in part
                or part.endswith((".", " "))
                or reserved_stem in windows_reserved
            ):
                raise PackageError(f"platform-reserved package path: {name}")
        normalized_seen[collision_key] = name
    if len(result) != len(set(result)):
        raise PackageError("package contains duplicate paths")
    return result


def _unique_ids(values: Iterable[str], label: str) -> tuple[str, ...]:
    result = tuple(str(value) for value in values)
    if any(not value for value in result) or len(result) != len(set(result)):
        raise PackageError(f"{label} identifiers must be unique and nonempty")
    return result


def namespaced_requested_measurements(
    *,
    accepted_measurement_ids: Iterable[str],
    extension_measurement_ids: Iterable[str],
    accepted_control_ids: Iterable[str],
    extension_control_ids: Iterable[str],
) -> tuple[str, ...]:
    accepted_measurements = _unique_ids(
        accepted_measurement_ids, "accepted measurement"
    )
    extension_measurements = _unique_ids(
        extension_measurement_ids, "extension measurement"
    )
    accepted_controls = _unique_ids(accepted_control_ids, "accepted control")
    extension_controls = _unique_ids(extension_control_ids, "extension control")
    if set(accepted_measurements) & set(extension_measurements):
        raise PackageError("accepted and extension measurement namespaces collide")
    if set(accepted_controls) & set(extension_controls):
        raise PackageError("accepted and extension control namespaces collide")
    return tuple(
        [f"measurement:{value}" for value in sorted(accepted_measurements)]
        + [f"measurement:{value}" for value in sorted(extension_measurements)]
        + [f"control:{value}" for value in sorted(accepted_controls)]
        + [f"control:{value}" for value in sorted(extension_controls)]
    )


def _selected_candidate(
    study: Mapping[str, Any], candidate_id: str | None = None
) -> Mapping[str, Any]:
    principal = study.get("candidates")
    large_scale = study.get("large_scale_candidates")
    if not isinstance(principal, list) or not isinstance(large_scale, list):
        raise PackageError("study candidate collections are invalid")
    candidates = [
        item for item in (*principal, *large_scale) if isinstance(item, Mapping)
    ]
    if not candidates:
        raise PackageError("study contains no candidates")
    if candidate_id is None:
        selected_outputs = study.get("selected_outputs")
        diagnostic = (
            selected_outputs.get("selected_diagnostic_candidate")
            if isinstance(selected_outputs, Mapping)
            else None
        )
        selected = (
            diagnostic.get("candidate_id") if isinstance(diagnostic, Mapping) else None
        )
        candidate_id = selected or candidates[0].get("candidate_id")
    for candidate in candidates:
        if candidate.get("candidate_id") == candidate_id:
            return candidate
    raise PackageError(f"candidate is not present in study: {candidate_id}")


def _rich_request_payload_from_mapping(
    study: Mapping[str, Any],
    *,
    candidate_id: str | None = None,
    superblock_count: int = 1,
) -> dict[str, Any]:
    candidate = _selected_candidate(study, candidate_id)
    root_set = candidate["nominal_roots"]
    selected_root = next(
        (root for root in root_set.get("roots", []) if root.get("selected_primary")),
        None,
    )
    if selected_root is None and root_set.get("roots"):
        selected_root = root_set["roots"][0]
    solution = selected_root.get("solution") if selected_root else None
    reference_solution = candidate.get("reference_solution") or {}
    complete_mass_kg = (
        solution.get("mass", {}).get("complete_mass_kg")
        if solution
        else reference_solution.get("mass", {}).get("complete_mass_kg")
    )
    evaluated_scenarios = candidate.get("evaluated_scenarios") or []
    nominal_scenario = next(
        (item for item in evaluated_scenarios if item.get("scenario_id") == "nominal"),
        evaluated_scenarios[0] if evaluated_scenarios else None,
    )
    if nominal_scenario is None:
        raise PackageError(
            "candidate has no nominal scenario for hover-pressure mapping"
        )
    vehicle = nominal_scenario["vehicle"]
    active_area_m2 = (
        math.pi
        * (float(vehicle["diameter_m"]) / 2.0) ** 2
        * float(vehicle["active_area_fraction"])
    )
    hover_target_status = (
        "verified_fixed_point_reassembly"
        if solution
        else "modeled_reference_not_a_fixed_point"
    )
    thresholds = candidate.get("threshold_assessments") or []
    threshold_one = next(
        (
            item
            for item in thresholds
            if math.isclose(float(item.get("target_tw", -1.0)), 1.0)
        ),
        None,
    )
    accepted_measurements = tuple(study["accepted_measurement_ids"])
    accepted_controls = tuple(study["accepted_control_ids"])
    extension_measurements = tuple(
        dict.fromkeys((*CONFIRMATORY_MEASUREMENT_IDS, *HOVER_EXTENSION_MEASUREMENT_IDS))
    )
    extension_controls = CONFIRMATORY_CONTROL_IDS
    estimator = to_primitive(primary_estimator_spec())
    randomization_policy = production_randomization_policy(
        requested_superblock_count=superblock_count
    )
    polarity_registry = [
        {
            "condition_id": state.condition_id,
            "magnetic_polarity": state.magnetic_polarity,
            "current_polarity": state.current_polarity,
            "contrast_coefficient": state.contrast_coefficient,
        }
        for state in FOUR_STATES
    ]
    identity_seed = {
        "study_input_sha256": study["study_input_sha256"],
        "candidate_id": candidate["candidate_id"],
        "created_at_utc": study["created_at_utc"],
        "profile": "DiagnosticMeasurementRequestV1",
        "schema_version": "1.0.0",
        "randomization_profile_id": estimator["randomization_profile_id"],
        "superblock_count": superblock_count,
    }
    request_id = f"DMR-{semantic_sha256(identity_seed)[:24].upper()}"
    report = candidate.get("candidate_report") or {}
    required_hover_force_N = float(report.get("required_hover_force_N", 0.0))
    required_hover_pressure_Pa = float(report.get("required_hover_pressure_Pa", 0.0))
    fixture_area_m2 = 0.05

    def envelope(field: str) -> dict[str, float]:
        values = [float(item[field]) for item in evaluated_scenarios]
        return {"minimum": min(values), "maximum": max(values)}

    measurement_envelopes = {
        "magnetic_field_T": envelope("magnetic_field_T"),
        "current_density_A_m2": {
            "minimum": 0.0,
            "maximum": max(
                float(item["max_current_density_A_m2"]) for item in evaluated_scenarios
            ),
        },
        "conductivity_S_m": envelope("conductivity_S_m"),
        "interaction_thickness_m": envelope("interaction_thickness_m"),
        "eta_total": envelope("eta_total"),
        "voltage_V": {
            "minimum": 0.0,
            "maximum": max(
                float(item["max_voltage_V"]) for item in evaluated_scenarios
            ),
        },
        "pulse_duration_s": envelope("duration_s"),
        "power_W": {
            "peak": float(
                reference_solution.get("power", {}).get("source_peak_W", 0.0)
            ),
            "average": float(
                reference_solution.get("power", {}).get("source_average_W", 0.0)
            ),
        },
        "duty_policy": nominal_scenario["operating_mode"],
    }
    payload = {
        "request_id": request_id,
        "schema_version": "1.0.0",
        "created_at_utc": study["created_at_utc"],
        "canonical_state_hash": DECLARED_IDENTITIES[
            "prototype_scientific_state_sha256"
        ],
        "prototype_package_sha256": DECLARED_IDENTITIES[
            "prototype_accepted_zip_sha256"
        ],
        "selected_candidate_id": candidate["candidate_id"],
        "diagnostic_target": {
            "pressure_Pa": 20.0,
            "force_N": 2.0,
            "active_area_m2": 0.1,
            "role": "diagnostic_only_not_hover_objective",
        },
        "candidate_hover_target": {
            "complete_system_mass_kg": float(complete_mass_kg),
            "active_area_m2": active_area_m2,
            "required_hover_force_N": required_hover_force_N,
            "required_hover_pressure_Pa": required_hover_pressure_Pa,
            "derivation_status": hover_target_status,
            "fixture_policy": "smallest_declared_stationary_fixture_area",
            "fixture_area_m2": fixture_area_m2,
            "fixture_force_N": required_hover_pressure_Pa * fixture_area_m2,
            "fixture_force_mapping_N": {
                "area_0p05_m2": required_hover_pressure_Pa * 0.05,
                "area_0p10_m2": required_hover_pressure_Pa * 0.10,
            },
        },
        "confirmatory_estimator": estimator,
        "condition_definitions": to_primitive(FOUR_STATES),
        "randomization_policy": randomization_policy,
        "block_policy": {
            "analysis_unit": "complete_randomized_four_state_block",
            "complete_block_rule": "all_four_signed_polarity_states_exactly_once",
            "incomplete_blocks_excluded_from_primary_estimator": True,
        },
        "superblock_policy": {
            "requested_superblock_count": superblock_count,
            "blocks_per_superblock": 4,
            "state_count_balance_required": True,
            "ordinal_position_balance_required": True,
        },
        "polarity_identity_registry": polarity_registry,
        "measurement_design_requirements": {
            "equal_absolute_magnetic_field_required": True,
            "equal_absolute_current_required": True,
            "primary_blockwise_contrast_required": True,
            "secondary_b_odd_at_fixed_current_required": True,
            "secondary_i_odd_at_fixed_field_required": True,
            "approximate_i_times_b_scaling_required": True,
            "j_parallel_b_null_required": True,
            "j_parallel_b_null_role": "mandatory_secondary_null_not_primary_estimator",
        },
        "repeat_count_policy": "derived_from_measured_pilot_variance_not_fixed",
        "block_analysis": {
            "analysis_unit": "complete_randomized_four_state_block",
            "point_estimate": "arithmetic_mean_of_blockwise_f_bi",
            "standard_error": "sample_sd_of_blockwise_f_bi_div_sqrt_complete_blocks",
            "single_block_uncertainty": None,
        },
        "accepted_measurement_ids": list(accepted_measurements),
        "accepted_control_ids": list(accepted_controls),
        "confirmatory_extension_measurement_ids": list(extension_measurements),
        "confirmatory_extension_control_ids": list(extension_controls),
        "institutional_input_ids": list(study["accepted_human_input_ids"]),
        "role_ids": list(study["accepted_role_ids"]),
        "expected_table_names": list(study["accepted_table_names"]),
        "measurement_envelopes": measurement_envelopes,
        "input_evidence_map": {
            "accepted_scientific_package": "accepted",
            "frontier_context": "accepted_context_only",
            "architecture_presets": "exploratory_unaccepted",
            "complete_system_ledgers": "modeled",
            "unquantified_burdens": list(
                candidate.get("unresolved_categorical_burdens", [])
            ),
        },
        "artifact_classes": [
            "electromagnetic_pickup",
            "tether_force_transmission",
            "thermal_drift",
            "gas_flow_and_buoyancy",
            "electrode_and_lead_lorentz_force",
            "vibration_and_fixture_coupling",
        ],
        "uncertainty_objectives": {
            "pilot_noise_required": True,
            "repeat_count_derived_from_pilot_variance": True,
            "block_is_independent_analysis_unit": True,
        },
        "outcome_update_rules": dict(report.get("outcome_update_rules", {})),
        "search_completeness": {
            "study_complete": bool(study["study_complete"]),
            "bounded_outcome": study["bounded_outcome"],
            "outcome_codes": list(study.get("outcome_codes", [])),
            "candidate_search_audit": candidate["search_audit"],
            "candidate_closure_verification": candidate["closure_verification"],
            "selection_status": (
                study.get("selected_outputs", {})
                .get("selected_diagnostic_candidate", {})
                .get("status")
            ),
        },
        "unresolved_variables": list(candidate["roadmap"]["unresolved_fields"]),
        "threshold_support": threshold_one,
        "root_set": root_set,
        "production_outcome": "real_diagnostic_data_required",
        "physical_build_state": "locked_not_authorized",
        "physical_build_authorized": False,
        "authoritative": False,
    }
    _validate(payload, RICH_REQUEST_SCHEMA_PATH)
    return payload


def build_diagnostic_request(
    study: StudyResult,
    *,
    candidate_id: str | None = None,
    superblock_count: int = 1,
) -> DiagnosticMeasurementRequestV1:
    """Build the typed rich request while retaining deterministic raw export support."""

    payload = _rich_request_payload_from_mapping(
        to_primitive(study),
        candidate_id=candidate_id,
        superblock_count=superblock_count,
    )
    candidate = next(
        item
        for item in (*study.candidates, *study.large_scale_candidates)
        if item.candidate_id == payload["selected_candidate_id"]
    )
    return DiagnosticMeasurementRequestV1(
        request_id=payload["request_id"],
        schema_version=payload["schema_version"],
        created_at_utc=payload["created_at_utc"],
        canonical_state_hash=payload["canonical_state_hash"],
        prototype_package_sha256=payload["prototype_package_sha256"],
        selected_candidate_id=payload["selected_candidate_id"],
        diagnostic_target_pressure_Pa=20.0,
        diagnostic_target_force_N=2.0,
        diagnostic_active_area_m2=0.1,
        candidate_hover_target=payload["candidate_hover_target"],
        confirmatory_estimator=primary_estimator_spec(),
        condition_definitions=FOUR_STATES,
        randomization_policy=payload["randomization_policy"],
        block_policy=payload["block_policy"],
        superblock_policy=payload["superblock_policy"],
        polarity_identity_registry=tuple(payload["polarity_identity_registry"]),
        measurement_design_requirements=payload["measurement_design_requirements"],
        repeat_count_policy=payload["repeat_count_policy"],
        block_analysis=payload["block_analysis"],
        accepted_measurement_ids=study.accepted_measurement_ids,
        accepted_control_ids=study.accepted_control_ids,
        confirmatory_extension_measurement_ids=tuple(
            payload["confirmatory_extension_measurement_ids"]
        ),
        confirmatory_extension_control_ids=tuple(
            payload["confirmatory_extension_control_ids"]
        ),
        institutional_input_ids=study.accepted_human_input_ids,
        role_ids=study.accepted_role_ids,
        expected_table_names=study.accepted_table_names,
        measurement_envelopes=payload["measurement_envelopes"],
        input_evidence_map=payload["input_evidence_map"],
        artifact_classes=tuple(payload["artifact_classes"]),
        uncertainty_objectives=payload["uncertainty_objectives"],
        outcome_update_rules=payload["outcome_update_rules"],
        search_completeness=payload["search_completeness"],
        unresolved_variables=tuple(payload["unresolved_variables"]),
        threshold_support=next(
            (
                item
                for item in candidate.threshold_assessments
                if math.isclose(item.target_tw, 1.0)
            ),
            None,
        ),
        root_set=candidate.nominal_roots,
    )


def reduced_dpm_adapter(rich_request: Mapping[str, Any]) -> dict[str, Any]:
    requested = namespaced_requested_measurements(
        accepted_measurement_ids=rich_request["accepted_measurement_ids"],
        extension_measurement_ids=rich_request[
            "confirmatory_extension_measurement_ids"
        ],
        accepted_control_ids=rich_request["accepted_control_ids"],
        extension_control_ids=rich_request["confirmatory_extension_control_ids"],
    )
    payload = {
        "request_id": rich_request["request_id"],
        "created_at_utc": rich_request["created_at_utc"],
        "prototype_package_sha256": rich_request["prototype_package_sha256"],
        "canonical_state_hash": rich_request["canonical_state_hash"],
        "scenario_id": rich_request["selected_candidate_id"],
        "scientific_question": (
            "Estimate the primary randomized complete-block four-state B/I interaction "
            f"F_BI for rich request {rich_request['request_id']}; the 20 Pa target is diagnostic-only."
        ),
        "target_pressure_Pa": 20.0,
        "target_force_N": 2.0,
        "active_area_m2": 0.1,
        "unresolved_variables": list(rich_request["unresolved_variables"]),
        "requested_measurements": list(requested),
        "frontier_context_ids": [DECLARED_IDENTITIES["frontier_version"]],
        "physical_build_state": "locked_not_authorized",
        "authoritative": False,
    }
    schema_path = (
        EXTERNAL_DPM_SCHEMA_PATH
        if EXTERNAL_DPM_SCHEMA_PATH.is_file()
        else BUNDLED_DPM_SCHEMA_PATH
    )
    if schema_path == EXTERNAL_DPM_SCHEMA_PATH:
        actual = hashlib.sha256(schema_path.read_bytes()).hexdigest()
        if actual != EXPECTED_DPM_SCHEMA_SHA256:
            raise PackageError("DPM handoff-draft schema identity changed")
    _validate(payload, schema_path)
    return payload


def reduced_dpm_adapter_envelope(
    rich_request: Mapping[str, Any],
    reduced_payload: Mapping[str, Any],
) -> dict[str, Any]:
    envelope = {
        "profile": "dpm_v0_1_0_handoff_draft",
        "authority": "prototype_measurement_request_handoff_draft",
        "authoritative": False,
        "physical_build_state": "locked_not_authorized",
        "rich_parent_request_id": rich_request["request_id"],
        "rich_parent_identity_sha256": semantic_sha256(rich_request),
        "payload_member": "request/dpm_v0_1_0_handoff_draft.json",
        "payload_sha256": hashlib.sha256(
            canonical_json_bytes(reduced_payload)
        ).hexdigest(),
        "diagnostic_target_role": "20_pa_2_n_0p10_m2_diagnostic_only",
    }
    _validate(envelope, ADAPTER_ENVELOPE_SCHEMA_PATH)
    return envelope


def _dpm_schema_export_source() -> tuple[Path, str]:
    if EXTERNAL_DPM_SCHEMA_PATH.is_file():
        actual = hashlib.sha256(EXTERNAL_DPM_SCHEMA_PATH.read_bytes()).hexdigest()
        if actual != EXPECTED_DPM_SCHEMA_SHA256:
            raise PackageError("DPM handoff-draft schema identity changed")
        return EXTERNAL_DPM_SCHEMA_PATH, "pinned_external_dpm_v0_1_0_handoff_draft"
    return BUNDLED_DPM_SCHEMA_PATH, "bundled_semantic_fallback_not_authoritative"


def _candidate_record(study: Mapping[str, Any]) -> dict[str, Any]:
    identity = semantic_sha256(study)
    record = {
        "package_format": "HOVER_CLOSURE_CANDIDATE_PACKAGE",
        "schema_version": "1.0.0",
        "semantic_identity_sha256": identity,
        "bounded_outcome": study["bounded_outcome"],
        "search_domain": study["search_domain"],
        "study": study,
        "production_outcome": "real_diagnostic_data_required",
        "physical_build_state": "locked_not_authorized",
        "physical_build_authorized": False,
        "automatic_promotion_permitted": False,
    }
    _validate(record, CANDIDATE_SCHEMA_PATH)
    return record


def _manifest(files: Mapping[str, bytes], package_format: str) -> bytes:
    payload = {
        "manifest_format": package_format,
        "manifest_format_version": "1",
        "files": [
            {
                "path": path,
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            for path, data in sorted(files.items())
        ],
        "physical_build_authorized": False,
    }
    return canonical_json_bytes(payload)


def _checksums(files: Mapping[str, bytes]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("path", "size_bytes", "sha256"))
    for path, data in sorted(files.items()):
        writer.writerow((path, len(data), hashlib.sha256(data).hexdigest()))
    return stream.getvalue().encode("utf-8")


def _zip_bytes(files: Mapping[str, bytes]) -> bytes:
    _validated_member_paths(files)
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for path, data in sorted(files.items()):
            info = ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            archive.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def write_study_json(
    study: StudyResult | Mapping[str, Any], output_path: str | Path
) -> dict[str, Any]:
    data = canonical_json_bytes(study)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    return {
        "path": str(output.resolve()),
        "sha256": hashlib.sha256(data).hexdigest(),
        "size_bytes": len(data),
    }


def write_candidate_package(
    study: StudyResult | Mapping[str, Any], output_path: str | Path
) -> dict[str, Any]:
    archive = candidate_package_bytes(study)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(archive)
    return {
        "path": str(output.resolve()),
        "sha256": hashlib.sha256(archive).hexdigest(),
        "size_bytes": len(archive),
        "member_count": _zip_member_count(archive),
    }


def candidate_package_bytes(study: StudyResult | Mapping[str, Any]) -> bytes:
    primitive = to_primitive(study)
    record = _candidate_record(primitive)
    files = {
        "candidate/hover_closure_candidate.json": canonical_json_bytes(record),
        "schemas/hover_closure_candidate.schema.json": CANDIDATE_SCHEMA_PATH.read_bytes(),
        "SOURCE_PROVENANCE.json": canonical_json_bytes(source_provenance_snapshot()),
    }
    return _package_bytes(files, "HOVER_CLOSURE_CANDIDATE_PACKAGE")


def write_measurement_request_package(
    study: StudyResult | Mapping[str, Any],
    output_path: str | Path,
    *,
    candidate_id: str | None = None,
) -> dict[str, Any]:
    archive = measurement_request_package_bytes(study, candidate_id=candidate_id)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(archive)
    return {
        "path": str(output.resolve()),
        "sha256": hashlib.sha256(archive).hexdigest(),
        "size_bytes": len(archive),
        "member_count": _zip_member_count(archive),
    }


def measurement_request_package_bytes(
    study: StudyResult | Mapping[str, Any],
    *,
    candidate_id: str | None = None,
) -> bytes:
    primitive = to_primitive(study)
    rich = _rich_request_payload_from_mapping(primitive, candidate_id=candidate_id)
    reduced = reduced_dpm_adapter(rich)
    adapter_envelope = reduced_dpm_adapter_envelope(rich, reduced)
    dpm_schema_path, dpm_schema_source = _dpm_schema_export_source()
    dpm_schema_bytes = dpm_schema_path.read_bytes()
    compatibility = {
        "adapter_profile": "dpm_v0_1_0_handoff_draft",
        "authority_label": "prototype_measurement_request_handoff_draft",
        "schema_sha256": EXPECTED_DPM_SCHEMA_SHA256,
        "exported_schema_member_sha256": hashlib.sha256(dpm_schema_bytes).hexdigest(),
        "exported_schema_source": dpm_schema_source,
        "rich_request_identity_sha256": semantic_sha256(rich),
        "rich_request_schema_sha256": hashlib.sha256(
            RICH_REQUEST_SCHEMA_PATH.read_bytes()
        ).hexdigest(),
        "adapter_envelope_identity_sha256": semantic_sha256(adapter_envelope),
        "b001_status": "nonblocking_external_contract_gap",
        "b002_status": "resolved_by_authoritative_companion_contract",
        "b002_direction": "DPM result -> Repository Analyzer adjudication",
        "b002_join_record_emitted": False,
        "downstream_validator_invoked": False,
    }
    files = {
        "request/diagnostic_measurement_request.json": canonical_json_bytes(rich),
        "request/dpm_v0_1_0_handoff_draft.json": canonical_json_bytes(reduced),
        "request/dpm_v0_1_0_handoff_draft_adapter.json": canonical_json_bytes(
            adapter_envelope
        ),
        "request/DPM_COMPATIBILITY.json": canonical_json_bytes(compatibility),
        "schemas/diagnostic_measurement_request.schema.json": RICH_REQUEST_SCHEMA_PATH.read_bytes(),
        "schemas/dpm_v0_1_0_handoff_draft.schema.json": dpm_schema_bytes,
        "schemas/dpm_v0_1_0_adapter_envelope.schema.json": ADAPTER_ENVELOPE_SCHEMA_PATH.read_bytes(),
        "SOURCE_PROVENANCE.json": canonical_json_bytes(source_provenance_snapshot()),
    }
    return _package_bytes(files, "DIAGNOSTIC_MEASUREMENT_REQUEST")


def _package_bytes(base_files: dict[str, bytes], package_format: str) -> bytes:
    manifest = _manifest(base_files, package_format)
    with_manifest = {**base_files, "MANIFEST.json": manifest}
    checksums = _checksums(with_manifest)
    return _zip_bytes({**with_manifest, "CHECKSUMS_SHA256.csv": checksums})


def _zip_member_count(archive_bytes: bytes) -> int:
    with ZipFile(io.BytesIO(archive_bytes)) as archive:
        return sum(not item.is_dir() for item in archive.infolist())


def _verify_hover_mapping(
    target: Mapping[str, Any],
    *,
    fixture_mapping_key: str,
    fixture_area_key: str | None = None,
    fixture_force_key: str | None = None,
) -> None:
    expected_force = float(target["complete_system_mass_kg"]) * 9.80665
    expected_pressure = expected_force / float(target["active_area_m2"])
    identities: list[tuple[Any, float, str]] = [
        (target["required_hover_force_N"], expected_force, "hover force"),
        (target["required_hover_pressure_Pa"], expected_pressure, "hover pressure"),
    ]
    if fixture_area_key is not None and fixture_force_key is not None:
        identities.append(
            (
                target[fixture_force_key],
                expected_pressure * float(target[fixture_area_key]),
                "fixture force",
            )
        )
    for actual, expected, label in identities:
        if not math.isclose(float(actual), expected, rel_tol=1e-12, abs_tol=1e-9):
            raise PackageError(f"candidate {label} identity mismatch")
    fixture_mapping = target.get(fixture_mapping_key)
    if not isinstance(fixture_mapping, dict):
        raise PackageError("candidate fixture force mapping is missing")
    for key, area_m2 in (("area_0p05_m2", 0.05), ("area_0p10_m2", 0.10)):
        actual = fixture_mapping.get(key)
        expected = expected_pressure * area_m2
        if not isinstance(actual, (int, float)) or not math.isclose(
            float(actual), expected, rel_tol=1e-12, abs_tol=1e-9
        ):
            raise PackageError("candidate fixture force mapping identity mismatch")


def verify_package(path: str | Path) -> dict[str, Any]:
    package_path = Path(path)
    archive_bytes = package_path.read_bytes()
    try:
        with ZipFile(io.BytesIO(archive_bytes)) as archive:
            infos = archive.infolist()
            names = list(_validated_member_paths(info.filename for info in infos))
            for info in infos:
                if info.is_dir():
                    raise PackageError(
                        f"directory entries are prohibited: {info.filename}"
                    )
                if info.date_time != (1980, 1, 1, 0, 0, 0):
                    raise PackageError(
                        f"nondeterministic ZIP timestamp: {info.filename}"
                    )
                if info.compress_type != ZIP_DEFLATED:
                    raise PackageError(f"unexpected ZIP compression: {info.filename}")
                if info.create_system != 3 or (info.external_attr >> 16) != 0o100644:
                    raise PackageError(
                        f"unexpected ZIP permissions/type: {info.filename}"
                    )
            failure = archive.testzip()
            if failure:
                raise PackageError(f"package CRC failure: {failure}")
            files = {name: archive.read(name) for name in names}
    except BadZipFile as exc:
        raise PackageError("invalid ZIP package") from exc
    if "MANIFEST.json" not in files or "CHECKSUMS_SHA256.csv" not in files:
        raise PackageError("package manifest/checksum ledger is missing")
    parsed_json: dict[str, Any] = {}
    for name, data in files.items():
        if name.endswith(".json"):
            parsed_json[name] = canonical_json_loads(data)
    manifest = parsed_json["MANIFEST.json"]
    if not isinstance(manifest, dict) or manifest.get("manifest_format_version") != "1":
        raise PackageError("unsupported package manifest")
    manifest_rows = manifest.get("files")
    if not isinstance(manifest_rows, list) or any(
        not isinstance(row, dict) for row in manifest_rows
    ):
        raise PackageError("invalid package manifest rows")
    manifest_path_list = [row.get("path") for row in manifest_rows]
    if len(manifest_path_list) != len(set(manifest_path_list)):
        raise PackageError("duplicate package manifest rows")
    manifest_paths = set(manifest_path_list)
    if manifest_paths != set(files) - {"MANIFEST.json", "CHECKSUMS_SHA256.csv"}:
        raise PackageError("package manifest inventory mismatch")
    for row in manifest_rows:
        data = files[row["path"]]
        if (
            len(data) != row["size_bytes"]
            or hashlib.sha256(data).hexdigest() != row["sha256"]
        ):
            raise PackageError(f"package manifest hash mismatch: {row['path']}")
    ledger_text = files["CHECKSUMS_SHA256.csv"].decode("utf-8")
    reader = csv.DictReader(io.StringIO(ledger_text))
    if reader.fieldnames != ["path", "size_bytes", "sha256"]:
        raise PackageError("package checksum ledger has unexpected headers")
    ledger = tuple(reader)
    ledger_path_list = [row["path"] for row in ledger]
    if len(ledger_path_list) != len(set(ledger_path_list)):
        raise PackageError("duplicate package checksum rows")
    ledger_paths = set(ledger_path_list)
    if ledger_paths != set(files) - {"CHECKSUMS_SHA256.csv"}:
        raise PackageError("package checksum inventory mismatch")
    for row in ledger:
        data = files[row["path"]]
        if (
            len(data) != int(row["size_bytes"])
            or hashlib.sha256(data).hexdigest() != row["sha256"]
        ):
            raise PackageError(f"package checksum mismatch: {row['path']}")
    if any("candidate_measured_evidence_join" in name for name in names):
        raise PackageError(
            "Prototype package must not contain a downstream join record"
        )
    candidate_name = "candidate/hover_closure_candidate.json"
    rich_name = "request/diagnostic_measurement_request.json"
    candidate_members = {
        candidate_name,
        "schemas/hover_closure_candidate.schema.json",
        "SOURCE_PROVENANCE.json",
        "MANIFEST.json",
        "CHECKSUMS_SHA256.csv",
    }
    request_members = {
        rich_name,
        "request/dpm_v0_1_0_handoff_draft.json",
        "request/dpm_v0_1_0_handoff_draft_adapter.json",
        "request/DPM_COMPATIBILITY.json",
        "schemas/diagnostic_measurement_request.schema.json",
        "schemas/dpm_v0_1_0_handoff_draft.schema.json",
        "schemas/dpm_v0_1_0_adapter_envelope.schema.json",
        "SOURCE_PROVENANCE.json",
        "MANIFEST.json",
        "CHECKSUMS_SHA256.csv",
    }
    if candidate_name in files:
        if (
            set(files) != candidate_members
            or manifest.get("manifest_format") != "HOVER_CLOSURE_CANDIDATE_PACKAGE"
        ):
            raise PackageError("candidate package member set is not exact")
        embedded_schema_bytes = files["schemas/hover_closure_candidate.schema.json"]
        if (
            hashlib.sha256(embedded_schema_bytes).digest()
            != hashlib.sha256(CANDIDATE_SCHEMA_PATH.read_bytes()).digest()
        ):
            raise PackageError("candidate embedded schema identity mismatch")
        candidate_schema = parsed_json["schemas/hover_closure_candidate.schema.json"]
        candidate = parsed_json[candidate_name]
        _validate_schema(candidate, candidate_schema)
        if canonical_json_bytes(candidate) != files[candidate_name]:
            raise PackageError("candidate record is not RFC 8785 canonical JSON")
        expected_study_identity = semantic_sha256(candidate["study"])
        if candidate.get("semantic_identity_sha256") != expected_study_identity:
            raise PackageError(
                "candidate semantic identity does not match the embedded study"
            )
        if candidate.get("bounded_outcome") != candidate["study"].get(
            "bounded_outcome"
        ):
            raise PackageError(
                "candidate bounded outcome does not match the embedded study"
            )
        if candidate.get("search_domain") != candidate["study"].get("search_domain"):
            raise PackageError(
                "candidate search domain does not match the embedded study"
            )
        for item in (
            *(candidate["study"].get("candidates") or []),
            *(candidate["study"].get("large_scale_candidates") or []),
        ):
            report = item["candidate_report"]
            _verify_hover_mapping(
                report,
                fixture_mapping_key="hover_fixture_force_mapping_N",
            )
            diagnostic_mapping = report.get("diagnostic_fixture_force_mapping_N")
            if diagnostic_mapping != {
                "area_0p05_m2": 1.0,
                "area_0p10_m2": 2.0,
            }:
                raise PackageError("20 Pa diagnostic fixture mapping identity mismatch")
            nominal = next(
                (
                    scenario
                    for scenario in item.get("evaluated_scenarios", [])
                    if scenario.get("scenario_id") == "nominal"
                ),
                None,
            )
            if nominal is None:
                raise PackageError("candidate is missing its nominal scenario")
            vehicle = nominal["vehicle"]
            expected_area = (
                math.pi
                * (float(vehicle["diameter_m"]) / 2.0) ** 2
                * float(vehicle["active_area_fraction"])
            )
            if not math.isclose(
                float(report["active_area_m2"]),
                expected_area,
                rel_tol=1e-12,
                abs_tol=1e-12,
            ):
                raise PackageError("candidate active-area identity mismatch")
            if not math.isclose(
                float(report["complete_system_mass_kg"]),
                float(item["complete_mass_kg"]),
                rel_tol=1e-12,
                abs_tol=1e-12,
            ):
                raise PackageError("candidate complete-mass identity mismatch")
        if candidate.get("physical_build_authorized") is not False:
            raise PackageError("candidate package violates the physical-build lock")
    elif rich_name in files:
        if (
            set(files) != request_members
            or manifest.get("manifest_format") != "DIAGNOSTIC_MEASUREMENT_REQUEST"
        ):
            raise PackageError("measurement-request package member set is not exact")
        reduced_name = "request/dpm_v0_1_0_handoff_draft.json"
        adapter_name = "request/dpm_v0_1_0_handoff_draft_adapter.json"
        compatibility_name = "request/DPM_COMPATIBILITY.json"
        rich_schema_bytes = files["schemas/diagnostic_measurement_request.schema.json"]
        adapter_schema_bytes = files["schemas/dpm_v0_1_0_adapter_envelope.schema.json"]
        dpm_schema_bytes = files["schemas/dpm_v0_1_0_handoff_draft.schema.json"]
        if (
            hashlib.sha256(rich_schema_bytes).digest()
            != hashlib.sha256(RICH_REQUEST_SCHEMA_PATH.read_bytes()).digest()
        ):
            raise PackageError("rich request embedded schema identity mismatch")
        if (
            hashlib.sha256(adapter_schema_bytes).digest()
            != hashlib.sha256(ADAPTER_ENVELOPE_SCHEMA_PATH.read_bytes()).digest()
        ):
            raise PackageError("adapter envelope embedded schema identity mismatch")
        if hashlib.sha256(dpm_schema_bytes).hexdigest() != EXPECTED_DPM_SCHEMA_SHA256:
            raise PackageError("DPM handoff-draft embedded schema identity mismatch")
        rich = parsed_json[rich_name]
        reduced = parsed_json[reduced_name]
        adapter = parsed_json[adapter_name]
        compatibility = parsed_json[compatibility_name]
        _validate_schema(
            rich, parsed_json["schemas/diagnostic_measurement_request.schema.json"]
        )
        _validate_schema(
            reduced, parsed_json["schemas/dpm_v0_1_0_handoff_draft.schema.json"]
        )
        _validate_schema(
            adapter, parsed_json["schemas/dpm_v0_1_0_adapter_envelope.schema.json"]
        )
        if any(
            canonical_json_bytes(record) != files[name]
            for record, name in (
                (rich, rich_name),
                (reduced, reduced_name),
                (adapter, adapter_name),
                (compatibility, compatibility_name),
            )
        ):
            raise PackageError(
                "measurement request records are not RFC 8785 canonical JSON"
            )
        expected_rich_identity = semantic_sha256(rich)
        if compatibility.get("rich_request_identity_sha256") != expected_rich_identity:
            raise PackageError(
                "DPM compatibility record is not bound to the rich request"
            )
        if reduced.get("request_id") != rich.get("request_id"):
            raise PackageError(
                "reduced DPM adapter request ID does not match the rich parent"
            )
        if rich.get("request_id") not in reduced.get("scientific_question", ""):
            raise PackageError(
                "reduced DPM adapter does not identify its rich parent request"
            )
        expected_requested = list(
            namespaced_requested_measurements(
                accepted_measurement_ids=rich["accepted_measurement_ids"],
                extension_measurement_ids=rich[
                    "confirmatory_extension_measurement_ids"
                ],
                accepted_control_ids=rich["accepted_control_ids"],
                extension_control_ids=rich["confirmatory_extension_control_ids"],
            )
        )
        if reduced.get("requested_measurements") != expected_requested:
            raise PackageError("reduced DPM adapter identifier union mismatch")
        if adapter.get("rich_parent_identity_sha256") != expected_rich_identity:
            raise PackageError("adapter envelope is not bound to the rich request")
        if (
            adapter.get("payload_sha256")
            != hashlib.sha256(files[reduced_name]).hexdigest()
        ):
            raise PackageError("adapter envelope payload identity mismatch")
        target = rich["candidate_hover_target"]
        _verify_hover_mapping(
            target,
            fixture_mapping_key="fixture_force_mapping_N",
            fixture_area_key="fixture_area_m2",
            fixture_force_key="fixture_force_N",
        )
        forbidden_execution_keys = {
            "randomization_seed",
            "schedule_identity_sha256",
            "schedule",
            "blinded_acquisition_schedule",
            "blinded_label",
            "ordinal_position",
        }

        def keys(value: Any) -> set[str]:
            if isinstance(value, dict):
                return set(value) | set().union(
                    *(keys(item) for item in value.values())
                )
            if isinstance(value, list):
                return set().union(*(keys(item) for item in value), set())
            return set()

        leaked = keys(rich) & forbidden_execution_keys
        if leaked:
            raise PackageError(
                f"production request leaks execution schedule data: {sorted(leaked)}"
            )
        if (
            compatibility.get("b002_join_record_emitted") is not False
            or compatibility.get("downstream_validator_invoked") is not False
        ):
            raise PackageError(
                "measurement-request package crosses the downstream B-002 boundary"
            )
        if (
            rich.get("physical_build_authorized") is not False
            or reduced.get("physical_build_state") != "locked_not_authorized"
        ):
            raise PackageError("measurement request violates the physical-build lock")
        if compatibility.get("schema_sha256") != EXPECTED_DPM_SCHEMA_SHA256:
            raise PackageError("compatibility DPM schema identity mismatch")
        if (
            compatibility.get("rich_request_schema_sha256")
            != hashlib.sha256(rich_schema_bytes).hexdigest()
        ):
            raise PackageError("compatibility rich schema identity mismatch")
    else:
        raise PackageError("unrecognized package format")
    provenance = parsed_json.get("SOURCE_PROVENANCE.json")
    if (
        not isinstance(provenance, dict)
        or provenance.get("physical_build_authorized") is not False
    ):
        raise PackageError("package source provenance violates the physical-build lock")
    trusted_provenance = to_primitive(source_provenance_snapshot())
    if provenance != trusted_provenance:
        raise PackageError("package source provenance does not match trusted pins")
    if candidate_name in files:
        embedded_study_provenance = parsed_json[candidate_name]["study"].get(
            "source_provenance"
        )
        if embedded_study_provenance != provenance:
            raise PackageError(
                "candidate study provenance does not match the package provenance"
            )
    return {
        "path": str(package_path.resolve()),
        "sha256": hashlib.sha256(archive_bytes).hexdigest(),
        "size_bytes": len(archive_bytes),
        "member_count": len(files),
        "status": "passed",
    }
