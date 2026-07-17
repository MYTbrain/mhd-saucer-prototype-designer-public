"""Typed loader for the non-construction Stage 1 diagnostic pilot contract."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from .authoritative_package import AuthoritativePackage


PILOT_BASE = "authoritative_repo/data/decision/"
EXPECTED_PRODUCTION_OUTCOME = "real_diagnostic_data_required"
EXPECTED_PHYSICAL_BUILD_STATE = "locked_not_authorized"
EXPECTED_REPEAT_PLANNING = "derived_from_measured_pilot_variance_not_fixed"
EXPECTED_ARTIFACT_LOGIC = "signal_LCB > artifact_UCB + practical_margin"

UNRESOLVED_MEASUREMENT_GROUPS = (
    (("current_closure", "current_density"), "current_path_and_closure"),
    (
        (
            "terminal",
            "sheath",
            "electrode",
            "lead_contact",
            "ionization",
            "auxiliary",
        ),
        "terminal_burden_components",
    ),
    (("sensor_transfer",), "sensor_transfer_function"),
    (("pilot_noise", "pilot_required", "repeat_"), "large_area_force_noise_and_drift"),
    (("artifact", "signal_confidence", "practical_margin"), "artifact_uncertainty"),
    (("missing_b_i", "missing_states", "state_imbalance"), "four_state_b_i_force"),
    (("timing",), "timing_and_synchronization"),
    (("calibration", "corrupted"), "calibration_and_exclusions"),
)

PILOT_INVALID_STATE_CATEGORIES = (
    ("missing_b_i_states", "Missing B/I states", "four_state_force_summary.csv"),
    ("state_imbalance", "State imbalance", "four_state_force_summary.csv"),
    ("insufficient_repeats", "Insufficient pilot-derived repeats", "run_manifest.csv"),
    (
        "missing_timing_validation",
        "Missing timing validation",
        "timing_calibration.csv",
    ),
    ("missing_calibration", "Missing calibration", "timing_calibration.csv"),
    ("corrupted_channels", "Corrupted channels", "timing_calibration.csv"),
    ("missing_controls", "Missing mandatory controls", "artifact_uncertainty.csv"),
    (
        "missing_closure_data",
        "Missing current-closure data",
        "current_closure_observables.csv",
    ),
    (
        "missing_terminal_burden",
        "Missing terminal burden",
        "terminal_burden_components.csv",
    ),
    ("missing_pilot_variance", "Missing pilot variance", "sensor_characterization.csv"),
    (
        "missing_institutional_review",
        "Missing institutional review",
        "institutional_review.csv",
    ),
)


class PilotProgramError(RuntimeError):
    """Raised when the pilot contract differs from the accepted inventory."""


@dataclass(frozen=True)
class PilotMeasurement:
    measurement_id: str
    measurement_group: str
    quantity: str
    units: str
    minimum_output: str
    decision_use: str


@dataclass(frozen=True)
class PilotTableRequirement:
    table_name: str
    required_columns: tuple[str, ...]
    purpose: str


@dataclass(frozen=True)
class PilotControl:
    control_id: str
    control_type: str
    required_observable: str
    expected_signature: str
    failure_effect: str


@dataclass(frozen=True)
class HumanInstitutionalInput:
    input_id: str
    responsible_role: str
    required_input: str
    minimum_record: str


@dataclass(frozen=True)
class PilotContractSummary:
    pilot_program_version: str
    production_outcome: str
    physical_build_state: str
    physical_build_authorized: bool
    checkout_pressure_Pa: float
    checkout_areas_m2: tuple[float, float]
    checkout_force_range_N: tuple[float, float]
    confirmatory_pressure_Pa: float | None
    repeat_planning: str
    artifact_acceptance_logic: str
    construction_guidance: str


@dataclass(frozen=True)
class PilotInformationPriority:
    measurement_id: str
    measurement_group: str
    quantity: str
    decision_use: str
    matched_unresolved_fields: tuple[str, ...]

    @property
    def match_count(self) -> int:
        return len(self.matched_unresolved_fields)


@dataclass(frozen=True)
class PilotProgram:
    measurement_groups: tuple[PilotMeasurement, ...]
    required_data_tables: tuple[PilotTableRequirement, ...]
    mandatory_controls: tuple[PilotControl, ...]
    human_institutional_inputs: tuple[HumanInstitutionalInput, ...]
    invalid_state_reasons: tuple[tuple[str, tuple[str, ...]], ...]
    decision_outcomes: tuple[str, ...]
    summary: PilotContractSummary

    def missing_controls(
        self, observed_control_types: Iterable[str]
    ) -> tuple[str, ...]:
        observed = set(observed_control_types)
        required = {control.control_type for control in self.mandatory_controls}
        return tuple(sorted(required - observed))

    def missing_institutional_inputs(
        self, observed_input_ids: Iterable[str]
    ) -> tuple[HumanInstitutionalInput, ...]:
        observed = set(observed_input_ids)
        return tuple(
            item
            for item in self.human_institutional_inputs
            if item.input_id not in observed
        )

    def unresolved_measurement_map(
        self, unresolved_fields: Iterable[str]
    ) -> tuple[tuple[str, tuple[str, ...]], ...]:
        rows: list[tuple[str, tuple[str, ...]]] = []
        for unresolved in unresolved_fields:
            field = str(unresolved).strip()
            normalized = field.lower()
            groups = tuple(
                dict.fromkeys(
                    group
                    for prefixes, group in UNRESOLVED_MEASUREMENT_GROUPS
                    if any(prefix in normalized for prefix in prefixes)
                )
            )
            rows.append((field, groups))
        return tuple(rows)

    def measurements_for_unresolved_fields(
        self, unresolved_fields: Iterable[str]
    ) -> tuple[PilotMeasurement, ...]:
        requested_groups: set[str] = set()
        for unresolved in unresolved_fields:
            normalized = str(unresolved).strip().lower()
            for prefixes, group in UNRESOLVED_MEASUREMENT_GROUPS:
                if any(prefix in normalized for prefix in prefixes):
                    requested_groups.add(group)
        return tuple(
            measurement
            for measurement in self.measurement_groups
            if measurement.measurement_group in requested_groups
        )

    def information_priorities(
        self, unresolved_fields: Iterable[str]
    ) -> tuple[PilotInformationPriority, ...]:
        matches_by_group: dict[str, list[str]] = {}
        for unresolved, groups in self.unresolved_measurement_map(unresolved_fields):
            for group in groups:
                matches_by_group.setdefault(group, []).append(unresolved)

        order = {
            measurement.measurement_group: index
            for index, measurement in enumerate(self.measurement_groups)
        }
        priorities = [
            PilotInformationPriority(
                measurement_id=measurement.measurement_id,
                measurement_group=measurement.measurement_group,
                quantity=measurement.quantity,
                decision_use=measurement.decision_use,
                matched_unresolved_fields=tuple(
                    dict.fromkeys(matches_by_group[measurement.measurement_group])
                ),
            )
            for measurement in self.measurement_groups
            if measurement.measurement_group in matches_by_group
        ]
        return tuple(
            sorted(
                priorities,
                key=lambda item: (
                    -item.match_count,
                    order[item.measurement_group],
                ),
            )
        )


def _object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PilotProgramError(f"{label} must be a JSON object")
    return value


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PilotProgramError(message)


def _rows(package: AuthoritativePackage, filename: str) -> tuple[dict[str, str], ...]:
    return package.read_csv(PILOT_BASE + filename)


def load_pilot_program(package: AuthoritativePackage) -> PilotProgram:
    measurements_raw = _rows(package, "stage1_real_diagnostic_pilot_measurements.csv")
    controls_raw = _rows(package, "stage1_real_diagnostic_pilot_controls.csv")
    human_raw = _rows(package, "stage1_real_diagnostic_pilot_human_inputs.csv")
    rules_raw = _rows(package, "stage1_real_diagnostic_pilot_decision_rules.csv")
    analysis_raw = _rows(package, "stage1_real_diagnostic_pilot_analysis.csv")
    schema = _object(
        package.read_json(PILOT_BASE + "stage1_real_diagnostic_pilot_schema.json"),
        "Pilot schema",
    )
    summary_json = _object(
        package.read_json(
            PILOT_BASE + "stage1_real_diagnostic_pilot_program_summary.json"
        ),
        "Pilot summary",
    )
    analysis_summary = _object(
        package.read_json(
            PILOT_BASE + "stage1_real_diagnostic_pilot_analysis_summary.json"
        ),
        "Pilot analysis summary",
    )

    measurements = tuple(PilotMeasurement(**row) for row in measurements_raw)
    controls = tuple(PilotControl(**row) for row in controls_raw)
    humans = tuple(HumanInstitutionalInput(**row) for row in human_raw)
    tables = tuple(
        PilotTableRequirement(
            table_name=str(entry["table_name"]),
            required_columns=tuple(str(column) for column in entry["required_columns"]),
            purpose=str(entry["purpose"]),
        )
        for entry in schema.get("tables", [])
    )
    decision_outcomes = tuple(sorted(row.get("outcome", "") for row in rules_raw))
    invalid_rows = tuple(
        row
        for row in analysis_raw
        if row.get("dataset_classification", "").startswith("invalid_")
    )
    invalid_state_reasons = tuple(
        (
            row["case_id"],
            tuple(
                reason for reason in row.get("reason_trace", "").split(";") if reason
            ),
        )
        for row in invalid_rows
    )

    _require(len(measurements) == 8, "Pilot measurement-group count must be 8")
    _require(
        len({measurement.measurement_id for measurement in measurements}) == 8,
        "Pilot measurement IDs must be unique",
    )
    _require(len(tables) == 8, "Pilot required-table count must be 8")
    _require(
        len({table.table_name for table in tables}) == 8,
        "Pilot table names must be unique",
    )
    _require(len(controls) == 10, "Pilot mandatory-control count must be 10")
    _require(
        len({control.control_type for control in controls}) == 10,
        "Pilot control types must be unique",
    )
    _require(len(humans) == 5, "Pilot human/institutional input count must be 5")
    _require(
        len({item.input_id for item in humans}) == 5,
        "Pilot human/institutional input IDs must be unique",
    )

    expected_outcomes = (
        "diagnostics_design_review_candidate",
        "literature_bounded_large_area_no_go",
        "remain_real_diagnostic_data_required",
    )
    _require(decision_outcomes == expected_outcomes, "Pilot decision outcomes differ")
    _require(
        schema.get("repeat_requirement") == EXPECTED_REPEAT_PLANNING,
        "Pilot repeat planning is not variance-derived",
    )
    _require(
        summary_json.get("repeat_requirement") == EXPECTED_REPEAT_PLANNING,
        "Pilot summary repeat planning differs",
    )
    _require(
        analysis_summary.get("repeat_counts_are_pilot_derived") is True,
        "Pilot analysis does not derive repeat counts from variance",
    )
    _require(
        analysis_summary.get("fixed_repeat_count_used") is False,
        "A fixed repeat-count gate is not permitted",
    )
    _require(
        analysis_summary.get("fixed_signal_artifact_ratio_used") is False,
        "A fixed signal/artifact ratio gate is not permitted",
    )
    _require(
        analysis_summary.get("artifact_acceptance_method") == EXPECTED_ARTIFACT_LOGIC,
        "Pilot artifact acceptance logic differs",
    )
    _require(
        analysis_summary.get("analysis_status") == "pass"
        and analysis_summary.get("outcome_mismatches") == [],
        "Pilot analysis summary did not pass",
    )
    _require(
        len(invalid_rows) == 3,
        "Structured invalid-result inventory must contain 3 cases",
    )
    for row in invalid_rows:
        _require(
            bool(row.get("reason_trace")), "Invalid pilot result lacks a reason trace"
        )
        _require(
            bool(row.get("missing_or_unresolved_inputs")),
            "Invalid pilot result lacks structured missing inputs",
        )
        _require(
            row.get("resolved_scientific_outcome")
            == "remain_real_diagnostic_data_required",
            "Invalid pilot result changed the structured decision outcome",
        )
        _require(
            row.get("canonical_terminal_mapping") == EXPECTED_PRODUCTION_OUTCOME,
            "Invalid pilot result changed the canonical terminal mapping",
        )

    _require(
        summary_json.get("current_production_outcome") == EXPECTED_PRODUCTION_OUTCOME,
        "Pilot summary production outcome differs",
    )
    _require(
        summary_json.get("physical_build_state") == EXPECTED_PHYSICAL_BUILD_STATE,
        "Pilot summary physical-build state differs",
    )
    _require(
        summary_json.get("physical_build_authorized") is False,
        "Pilot summary cannot authorize a physical build",
    )
    _require(
        summary_json.get("construction_guidance") == "none",
        "Pilot contract must not contain construction guidance",
    )
    _require(
        summary_json.get("confirmatory_pressure_pa") is None,
        "Pilot confirmatory pressure must remain unresolved",
    )

    summary = PilotContractSummary(
        pilot_program_version=str(summary_json["pilot_program_version"]),
        production_outcome=EXPECTED_PRODUCTION_OUTCOME,
        physical_build_state=EXPECTED_PHYSICAL_BUILD_STATE,
        physical_build_authorized=False,
        checkout_pressure_Pa=float(summary_json["checkout_pressure_pa"]),
        checkout_areas_m2=tuple(
            float(value) for value in summary_json["checkout_areas_m2"]
        ),
        checkout_force_range_N=tuple(
            float(value) for value in summary_json["checkout_force_range_n"]
        ),
        confirmatory_pressure_Pa=None,
        repeat_planning=EXPECTED_REPEAT_PLANNING,
        artifact_acceptance_logic=EXPECTED_ARTIFACT_LOGIC,
        construction_guidance="none",
    )
    _require(
        summary.checkout_pressure_Pa == 20.0, "Pilot checkout pressure must be 20 Pa"
    )
    _require(summary.checkout_areas_m2 == (0.05, 0.1), "Pilot checkout areas differ")
    _require(
        summary.checkout_force_range_N == (1.0, 2.0), "Pilot checkout force differs"
    )

    return PilotProgram(
        measurement_groups=measurements,
        required_data_tables=tables,
        mandatory_controls=controls,
        human_institutional_inputs=humans,
        invalid_state_reasons=invalid_state_reasons,
        decision_outcomes=decision_outcomes,
        summary=summary,
    )
