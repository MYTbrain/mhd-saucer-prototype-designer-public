"""Deterministic finite-domain architecture search and hover planner."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Callable, Iterable, Mapping

import numpy as np

from ..authoritative_package import load_authoritative_package
from ..pilot_program import PilotProgram, load_pilot_program
from ..presets import load_all_presets
from .accounting import G0, ClosureMassOracle
from .confirmatory import RANDOMIZATION_PROFILE_ID, primary_estimator_spec
from .provenance import source_provenance_snapshot
from .roots import isolate_fixed_points
from .types import (
    ArchitectureCase,
    CandidateClassification,
    CandidateResult,
    ClosureVerificationStatus,
    EvidenceStatus,
    FixedPointRootRecord,
    FixedPointRootSet,
    GapImprovementRoadmap,
    RootStability,
    RobustCandidateAssessment,
    SearchStageAudit,
    ScalingReferenceAssessment,
    StudyResult,
    ThresholdSupportAssessment,
    VehicleCase,
)


PRINCIPAL_SCALE_KEYS = (
    "mini_0p3m",
    "small_0p5m",
    "medium_1m",
    "large_2m",
    "max_4m",
)
PRINCIPAL_PLASMA_KEYS = (
    "rf_assisted_seeded",
    "potassium_seeded_hot_air",
    "arc_seeded_mhd",
)
PRINCIPAL_MAGNETIC_KEYS = (
    "ndfeb_halbach",
    "resistive_coil",
    "pulsed_copper_coil",
    "hts_superconducting",
)
PRINCIPAL_CURRENT_DRIVE_KEYS = (
    "direct_electrodes",
    "segmented_electrodes",
    "inductive_drive",
)
PRINCIPAL_POWER_KEYS = (
    "tethered_external",
    "onboard_battery",
    "onboard_pulse",
    "hybrid_tether_capacitor",
)
SCALING_REFERENCE_KEY = "scaling_10m"
CORNER_IDS = tuple(f"{value:05b}" for value in range(32))
SCENARIO_IDS = ("nominal",) + CORNER_IDS
THRESHOLDS = (1.0, 1.2, 1.5)

HOVER_EXTENSION_MEASUREMENT_IDS = (
    "HC-MEAS-CONDUCTIVITY",
    "HC-MEAS-MAGNETIC-FIELD-OVERLAP",
    "HC-MEAS-NEUTRAL-TRANSFER",
    "HC-MEAS-COMPLETE-MASS",
    "HC-MEAS-THERMAL-CLOSURE",
    "HC-MEAS-MAGNET-BURDEN",
    "HC-MEAS-SOURCE-POWER-ENERGY",
    "HC-MEAS-TETHER-BURDEN",
)

MEASUREMENT_LADDER = (
    "four_state_artifact_and_polarity_identity_qualification",
    "randomized_complete_b_i_blocks_primary_f_bi",
    "j_parallel_b_null_and_secondary_decompositions",
    "large_area_20_pa_diagnostic",
    "candidate_specific_sub_hover_pressure",
    "full_area_tethered_force_and_power_accounting",
    "candidate_specific_threshold_support",
    "burst_onboard_closure",
    "sustained_onboard_closure",
)


@dataclass(frozen=True)
class StudyConfig:
    created_at_utc: str = "2026-07-12T18:50:45Z"
    randomization_profile_id: str = RANDOMIZATION_PROFILE_ID
    scale_keys: tuple[str, ...] = PRINCIPAL_SCALE_KEYS
    plasma_keys: tuple[str, ...] = PRINCIPAL_PLASMA_KEYS
    magnetic_keys: tuple[str, ...] = PRINCIPAL_MAGNETIC_KEYS
    current_drive_keys: tuple[str, ...] = PRINCIPAL_CURRENT_DRIVE_KEYS
    power_keys: tuple[str, ...] = PRINCIPAL_POWER_KEYS
    scenario_ids: tuple[str, ...] = SCENARIO_IDS
    include_scaling_reference: bool = True
    evaluation_cap: int = 100_000
    retained_candidate_limit: int = 64
    large_scale_reference_limit: int = 16
    branch_candidate_limit: int = 16
    dense_branch_scan: bool = True
    scan_points: int = 256
    force_abs_tolerance_N: float = 1e-9
    force_rel_tolerance: float = 1e-9

    def __post_init__(self) -> None:
        if (
            not self.created_at_utc
            or self.randomization_profile_id != RANDOMIZATION_PROFILE_ID
        ):
            raise ValueError(
                "created_at_utc and the supported randomization profile are required"
            )
        if (
            self.evaluation_cap <= 0
            or self.retained_candidate_limit <= 0
            or self.large_scale_reference_limit <= 0
            or self.branch_candidate_limit <= 0
        ):
            raise ValueError("evaluation limits must be positive")
        invalid_scenarios = set(self.scenario_ids) - set(SCENARIO_IDS)
        if invalid_scenarios:
            raise ValueError(f"unsupported scenario IDs: {sorted(invalid_scenarios)}")
        if "nominal" not in self.scenario_ids:
            raise ValueError("scenario_ids must include nominal")


@dataclass(frozen=True)
class StudyContinuationContext:
    parent_study_sha256: str
    parent_study_input_sha256: str
    parent_search_domain_sha256: str
    parent_evaluation_count: int
    parent_budget_ledger: Mapping[str, int]
    parent_completed_principal_stage_b_count: int
    parent_completed_reference_stage_b_count: int
    principal_unresolved_bounds_sha256: str
    large_scale_unresolved_bounds_sha256: str
    scaling_assessment_sha256: str

    def __post_init__(self) -> None:
        hashes = (
            self.parent_study_sha256,
            self.parent_study_input_sha256,
            self.parent_search_domain_sha256,
            self.principal_unresolved_bounds_sha256,
            self.large_scale_unresolved_bounds_sha256,
            self.scaling_assessment_sha256,
        )
        if any(
            len(value) != 64 or any(c not in "0123456789abcdef" for c in value)
            for value in hashes
        ):
            raise ValueError("continuation identities must be lowercase SHA-256 values")
        if (
            self.parent_evaluation_count < 0
            or self.parent_completed_principal_stage_b_count < 0
            or self.parent_completed_reference_stage_b_count < 0
            or any(value < 0 for value in self.parent_budget_ledger.values())
        ):
            raise ValueError("continuation counts must be nonnegative")


CandidateCompletionCallback = Callable[
    [str, CandidateResult, CandidateResult, Mapping[str, int]], None
]


@dataclass
class _EvaluationBudget:
    cap: int
    counts: dict[str, int] = field(default_factory=dict)
    next_unprocessed_work_item: str | None = None

    @property
    def used(self) -> int:
        return sum(self.counts.values())

    @property
    def remaining(self) -> int:
        return self.cap - self.used

    def reserve(self, charges: Mapping[str, int], work_item: str) -> bool:
        units = sum(charges.values())
        if units < 0 or any(value < 0 for value in charges.values()):
            raise ValueError("budget charges must be nonnegative")
        if self.used + units > self.cap:
            self.next_unprocessed_work_item = work_item
            return False
        for key, value in charges.items():
            self.counts[key] = self.counts.get(key, 0) + value
        return True

    def can_fit(self, maximum_units: int, work_item: str) -> bool:
        if maximum_units < 0:
            raise ValueError("maximum_units must be nonnegative")
        if self.used + maximum_units > self.cap:
            self.next_unprocessed_work_item = work_item
            return False
        return True


class _SearchBudgetExhausted(RuntimeError):
    def __init__(self, work_item: str) -> None:
        super().__init__(work_item)
        self.work_item = work_item


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _triple(record: Mapping[str, Any], field: str) -> tuple[float, float, float]:
    value = record.get(field)
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"PRESET_RANGE_INVALID:{field}")
    result = tuple(float(item) for item in value)
    if not all(math.isfinite(item) for item in result):
        raise ValueError(f"PRESET_RANGE_INVALID:{field}")
    return result  # type: ignore[return-value]


def _scenario_values(
    plasma: Mapping[str, Any],
    magnetic: Mapping[str, Any],
    current: Mapping[str, Any],
    scenario_id: str,
) -> dict[str, float]:
    if scenario_id == "nominal":
        b_index = plasma_index = delta_index = coupling_index = path_index = 1
    else:
        bits = tuple(int(bit) for bit in scenario_id)
        if len(bits) != 5:
            raise ValueError(f"invalid corner ID: {scenario_id}")
        b_index, plasma_index, delta_index, coupling_index, path_index = (
            0 if bit == 0 else 2 for bit in bits
        )
    return {
        "magnetic_field_T": _triple(magnetic, "B_T")[b_index],
        "conductivity_S_m": _triple(plasma, "sigma_S_m")[plasma_index],
        "gas_temperature_K": _triple(plasma, "gas_temperature_K")[plasma_index],
        "interaction_thickness_m": _triple(plasma, "interaction_thickness_m")[
            delta_index
        ],
        "eta_nonangular": _triple(plasma, "coupling_efficiency")[coupling_index],
        "current_path_m": _triple(current, "current_path_m")[path_index],
    }


def _vehicle(scale_key: str, scale: Mapping[str, Any], lane: str) -> VehicleCase:
    dry_mass = float(scale["dry_mass_kg"])
    capacity = max(100.0 * dry_mass, 1.0)
    return VehicleCase(
        scale_key=scale_key,
        diameter_m=float(scale["diameter_m"]),
        active_area_fraction=float(scale["active_area_fraction"]),
        dry_mass_kg=dry_mass,
        mass_capacity_kg=capacity,
        mass_scan_lower_kg=max(1e-6, 0.1 * dry_mass),
        mass_scan_upper_kg=max(10.0, 10.0 * capacity),
        lane=lane,
    )


def _power_record(presets: Mapping[str, Any], power_key: str) -> dict[str, Any]:
    records = presets["power_architectures"]["power_architectures"]
    record = dict(records[power_key])
    if power_key == "hybrid_tether_capacitor":
        inherited = dict(records["tethered_external"])
        inherited.update(record)
        record = inherited
    return record


def _architecture_case(
    presets: Mapping[str, Any],
    *,
    scale_key: str,
    plasma_key: str,
    magnetic_key: str,
    current_key: str,
    power_key: str,
    scenario_id: str,
    lane: str,
) -> ArchitectureCase:
    scale = presets["prototype_scales"]["prototype_scales"][scale_key]
    plasma = presets["plasma_methods"]["plasma_methods"][plasma_key]
    magnetic = presets["magnetic_systems"]["magnetic_systems"][magnetic_key]
    current = presets["current_drives"]["current_drives"][current_key]
    power = _power_record(presets, power_key)
    values = _scenario_values(plasma, magnetic, current, scenario_id)
    vehicle = _vehicle(scale_key, scale, lane)
    area = math.pi * (vehicle.diameter_m / 2.0) ** 2 * vehicle.active_area_fraction
    b_field = values["magnetic_field_T"]
    if "coil_power_coefficient_W_per_T2_m2" in magnetic:
        magnet_peak = (
            float(magnetic["coil_power_coefficient_W_per_T2_m2"]) * b_field**2 * area
        )
        magnet_average = magnet_peak * float(magnetic.get("duty_cycle_limit", 1.0))
        magnet_cryogenic = 0.0
    elif "cryogenic_power_coefficient_W_per_T_m2" in magnetic:
        magnet_peak = 0.0
        magnet_average = 0.0
        magnet_cryogenic = (
            float(magnetic["cryogenic_power_coefficient_W_per_T_m2"]) * b_field * area
        )
    else:
        magnet_peak = float(magnetic.get("continuous_power_W", 0.0))
        magnet_average = magnet_peak
        magnet_cryogenic = 0.0
    architecture_id = "__".join(
        (scale_key, plasma_key, magnetic_key, current_key, power_key)
    )
    duration = 60.0 if power_key == "onboard_battery" else 5.0
    plasma_fraction = float(
        plasma.get(
            "rf_power_fraction_of_ohmic",
            0.25 if plasma_key == "potassium_seeded_hot_air" else 0.75,
        )
    )
    unresolved_categorical_burdens: list[str] = [
        "gas_temperature_not_coupled_to_quantified_material_burden"
    ]
    if bool(plasma.get("seed_system_required", False)):
        unresolved_categorical_burdens.append("seed_system_required_unquantified")
    if plasma.get("thermal_penalty"):
        unresolved_categorical_burdens.append(
            f"thermal_penalty_{plasma['thermal_penalty']}_unquantified"
        )
    for support in magnetic.get("support_systems", []):
        unresolved_categorical_burdens.append(
            f"magnetic_support_{support}_unquantified"
        )
    risk_flags = tuple(
        dict.fromkeys(
            [
                *(str(item) for item in plasma.get("risk_flags", [])),
                *(str(item) for item in magnetic.get("risk_flags", [])),
                *(str(item) for item in current.get("risk_flags", [])),
                "modeled_plasma_and_drive_mass_assumption",
                "modeled_electrode_controls_reserve_mass_assumption",
                "modeled_conversion_auxiliary_thermal_support_assumption",
                "modeled_capacity_ceiling_assumption",
                "conservative_coefficientwise_onboard_source_mass_envelope",
            ]
        )
    )
    tether_present = float(power.get("tether_length_m", 0.0)) > 0.0
    tether_contamination = (
        (
            "tether_mechanical_force_transmission_requires_control",
            "tether_wiring_lorentz_force_requires_control",
            "tether_ground_loop_and_emi_requires_control",
        )
        if tether_present
        else ()
    )
    return ArchitectureCase(
        architecture_id=architecture_id,
        vehicle=vehicle,
        plasma_key=plasma_key,
        magnetic_key=magnetic_key,
        current_drive_key=current_key,
        power_key=power_key,
        operating_mode={
            "tethered_external": "externally_powered_laboratory_tethered",
            "hybrid_tether_capacitor": "externally_powered_tethered_with_onboard_buffer",
            "onboard_pulse": "onboard_burst",
            "onboard_battery": "onboard_sustained",
        }[power_key],
        scenario_id=scenario_id,
        conductivity_S_m=values["conductivity_S_m"],
        gas_temperature_K=values["gas_temperature_K"],
        magnetic_field_T=b_field,
        interaction_thickness_m=values["interaction_thickness_m"],
        orientation_factor=1.0,
        eta_nonangular=values["eta_nonangular"],
        eta_total=1.0 * values["eta_nonangular"],
        coupling_source="legacy_coupling_efficiency_with_explicit_theta_pi_over_2_adapter",
        current_path_m=values["current_path_m"],
        field_mass_coefficient_kg_per_T_m2=float(
            magnetic["field_mass_coefficient_kg_per_T_m2"]
        ),
        magnet_peak_power_W=magnet_peak,
        magnet_average_power_W=magnet_average,
        magnet_cryogenic_power_W=magnet_cryogenic,
        max_current_density_A_m2=float(current["max_current_density_A_m2"]),
        max_voltage_V=float(current["max_voltage_V"]),
        electrode_loss_fraction=float(current["electrode_loss_fraction"]),
        plasma_power_fraction=plasma_fraction,
        duration_s=duration,
        specific_energy_Wh_kg=(
            float(power["specific_energy_Wh_kg"])
            if "specific_energy_Wh_kg" in power
            else None
        ),
        specific_power_W_kg=(
            float(power["specific_power_W_kg"])
            if "specific_power_W_kg" in power
            else None
        ),
        electronics_specific_power_W_kg=(
            float(power["power_electronics_specific_power_W_kg"])
            if "power_electronics_specific_power_W_kg" in power
            else None
        ),
        tether_length_m=float(power.get("tether_length_m", 0.0)),
        tether_resistance_ohm_per_m=float(
            power.get("tether_resistance_ohm_per_m", 0.0)
        ),
        tether_linear_mass_kg_m=float(power.get("tether_linear_mass_kg_m", 0.0)),
        tether_supported_fraction=float(power.get("tether_supported_fraction", 0.0)),
        tether_measurement_contamination_flags=tether_contamination,
        buffer_mass_kg=float(power.get("buffer_mass_kg", 0.0)),
        risk_flags=tuple(dict.fromkeys((*risk_flags, *tether_contamination))),
        unresolved_categorical_burdens=tuple(
            dict.fromkeys(unresolved_categorical_burdens)
        ),
    )


def generate_architecture_cases(
    config: StudyConfig,
    presets: Mapping[str, Any] | None = None,
    *,
    scaling_reference: bool = False,
) -> tuple[tuple[ArchitectureCase, ...], ...]:
    presets = presets or load_all_presets()
    scale_keys = (SCALING_REFERENCE_KEY,) if scaling_reference else config.scale_keys
    lane = "large_scale_reference" if scaling_reference else "principal"
    architectures: list[tuple[ArchitectureCase, ...]] = []
    for (
        scale_key,
        plasma_key,
        magnetic_key,
        current_key,
        power_key,
    ) in itertools.product(
        scale_keys,
        config.plasma_keys,
        config.magnetic_keys,
        config.current_drive_keys,
        config.power_keys,
    ):
        architectures.append(
            tuple(
                _architecture_case(
                    presets,
                    scale_key=scale_key,
                    plasma_key=plasma_key,
                    magnetic_key=magnetic_key,
                    current_key=current_key,
                    power_key=power_key,
                    scenario_id=scenario_id,
                    lane=lane,
                )
                for scenario_id in config.scenario_ids
            )
        )
    return tuple(architectures)


def _root_summary(root_set: FixedPointRootSet) -> dict[str, Any]:
    return {
        "scan_lower_mass_kg": root_set.scan_lower_mass_kg,
        "scan_upper_mass_kg": root_set.scan_upper_mass_kg,
        "scan_points": root_set.scan_points,
        "coverage_complete": root_set.coverage_complete,
        "root_isolation_status": root_set.root_isolation_status.value,
        "outcome_codes": list(root_set.outcome_codes),
        "primary_outcome": root_set.primary_outcome,
        "primary_root_mass_kg": root_set.primary_root_mass_kg,
        "evaluation_count": root_set.evaluation_count,
        "isolation_intervals": [
            {
                "low_mass_kg": interval.low_mass_kg,
                "high_mass_kg": interval.high_mass_kg,
                "disposition": interval.disposition,
                "residual_interval_kg": (
                    {
                        "low": interval.residual_interval_kg.low,
                        "high": interval.residual_interval_kg.high,
                    }
                    if interval.residual_interval_kg is not None
                    else None
                ),
                "derivative_interval": (
                    {
                        "low": interval.derivative_interval.low,
                        "high": interval.derivative_interval.high,
                    }
                    if interval.derivative_interval is not None
                    else None
                ),
                "depth": interval.depth,
            }
            for interval in root_set.isolation_intervals
        ],
        "roots": [
            {
                "mass_kg": root.mass_kg,
                "residual_kg": root.residual_kg,
                "normalized_residual": root.normalized_residual,
                "algebraic_closure_verified": root.algebraic_closure_verified,
                "physical_capacity_constraints_passed": root.physical_capacity_constraints_passed,
                "mass_feedback_stability": root.mass_feedback_stability.value,
                "robust_interval_closure": root.robust_interval_closure,
                "flight_stability_not_evaluated": root.flight_stability_not_evaluated,
                "physically_valid": root.physically_valid,
                "capacity_outcomes": list(root.capacity_outcomes),
                "selected_primary": root.selected_primary,
                "originating_methods": list(root.originating_methods),
                "originating_brackets_kg": [
                    list(item) for item in root.originating_brackets_kg
                ],
                "dmass_dassumed_left": root.dmass_dassumed_left,
                "dmass_dassumed_right": root.dmass_dassumed_right,
                "solution": asdict(root.solution)
                if root.solution is not None
                else None,
            }
            for root in root_set.roots
        ],
    }


def _valid_stable_root(
    root_set: FixedPointRootSet,
) -> FixedPointRootRecord | None:
    return next(
        (
            root
            for root in root_set.roots
            if root.selected_primary
            and root.physically_valid
            and root.mass_feedback_stability is RootStability.STABLE
        ),
        None,
    )


def _representative_root(
    root_set: FixedPointRootSet,
) -> FixedPointRootRecord | None:
    return _valid_stable_root(root_set) or (
        root_set.roots[0] if root_set.roots else None
    )


def _threshold_assessment(
    root_set: FixedPointRootSet, oracle: ClosureMassOracle, threshold: float
) -> ThresholdSupportAssessment:
    root = _representative_root(root_set)
    if root is not None and root.solution is not None:
        return root.solution.threshold
    mass = max(oracle.c0, 1e-9)
    from .physics import threshold_support

    return threshold_support(
        net_force_N=0.0,
        complete_mass_kg=mass,
        target_tw=threshold,
        force_abs_tolerance_N=oracle.force_abs_tolerance_N,
        force_rel_tolerance=oracle.force_rel_tolerance,
    )


def _roadmap(
    root_set: FixedPointRootSet, oracle: ClosureMassOracle
) -> GapImprovementRoadmap:
    root = _representative_root(root_set)
    codes = list(root.capacity_outcomes if root else ())
    if not root_set.roots:
        codes.append("mass_power_fixed_point")
    if not codes:
        codes.append("real_diagnostic_data")
    mapping = {
        "CURRENT_DENSITY_CAPACITY_EXCEEDED": "PILOT-MEAS-005",
        "VOLTAGE_CAPACITY_EXCEEDED": "PILOT-MEAS-006",
        "BULK_POWER_CAPACITY_EXCEEDED": "PILOT-MEAS-006",
        "SOURCE_POWER_CAPACITY_EXCEEDED": "HC-MEAS-SOURCE-POWER-ENERGY",
        "SOURCE_ENERGY_CAPACITY_EXCEEDED": "HC-MEAS-SOURCE-POWER-ENERGY",
        "THERMAL_STORAGE_CAPACITY_EXCEEDED": "HC-MEAS-THERMAL-CLOSURE",
        "MAGNET_STRESS_CAPACITY_EXCEEDED": "HC-MEAS-MAGNET-BURDEN",
        "MASS_BOUND_EXCEEDED": "HC-MEAS-COMPLETE-MASS",
        "mass_power_fixed_point": "HC-MEAS-COMPLETE-MASS",
        "real_diagnostic_data": "PILOT-MEAS-003",
    }
    discriminant = 4.0 * oracle.c0 * oracle.c2
    closure_factor = max(1.0, discriminant)
    square_factor = math.sqrt(closure_factor)
    improvement: dict[str, float | None] = {
        "mass_power_discriminant": closure_factor,
        "conductivity_S_m": closure_factor,
        "magnetic_field_T": square_factor,
        "interaction_thickness_m": closure_factor,
        "eta_total": square_factor,
    }
    if root and root.solution:
        for name, margin in root.solution.capacity.margins.items():
            improvement[name] = 1.0 if margin >= 0.0 else None
    else:
        improvement["mass_power_product"] = discriminant
    highest = mapping.get(codes[0], "PILOT-MEAS-003")
    current_required_rows = (
        {
            "parameter_id": "mass_power_discriminant",
            "current": discriminant,
            "required": 1.0,
            "units": "dimensionless",
            "improvement_factor": closure_factor,
            "direction": "decrease_to_at_most",
            "measurement_id": "HC-MEAS-COMPLETE-MASS",
            "evidence_status": "modeled_sensitivity_assumption",
        },
        {
            "parameter_id": "conductivity_S_m",
            "current": oracle.case.conductivity_S_m,
            "required": oracle.case.conductivity_S_m * closure_factor,
            "units": "S/m",
            "improvement_factor": closure_factor,
            "direction": "increase",
            "measurement_id": "HC-MEAS-CONDUCTIVITY",
            "evidence_status": "exploratory_unaccepted",
        },
        {
            "parameter_id": "magnetic_field_T",
            "current": oracle.case.magnetic_field_T,
            "required": oracle.case.magnetic_field_T * square_factor,
            "units": "T",
            "improvement_factor": square_factor,
            "direction": "increase",
            "measurement_id": "HC-MEAS-MAGNETIC-FIELD-OVERLAP",
            "evidence_status": "exploratory_unaccepted",
        },
        {
            "parameter_id": "interaction_thickness_m",
            "current": oracle.case.interaction_thickness_m,
            "required": oracle.case.interaction_thickness_m * closure_factor,
            "units": "m",
            "improvement_factor": closure_factor,
            "direction": "increase",
            "measurement_id": "HC-MEAS-NEUTRAL-TRANSFER",
            "evidence_status": "exploratory_unaccepted",
        },
        {
            "parameter_id": "eta_total",
            "current": oracle.case.eta_total,
            "required": oracle.case.eta_total * square_factor,
            "units": "dimensionless",
            "improvement_factor": square_factor,
            "direction": "increase",
            "measurement_id": "PILOT-MEAS-005",
            "evidence_status": "exploratory_unaccepted",
        },
    )
    sensitivity_ranking = (
        {
            "rank": 1,
            "parameter_id": "magnetic_field_T",
            "local_log_power_exponent": -2.0,
        },
        {"rank": 2, "parameter_id": "eta_total", "local_log_power_exponent": -2.0},
        {
            "rank": 3,
            "parameter_id": "conductivity_S_m",
            "local_log_power_exponent": -1.0,
        },
        {
            "rank": 4,
            "parameter_id": "interaction_thickness_m",
            "local_log_power_exponent": -1.0,
        },
        {
            "rank": 5,
            "parameter_id": "fixed_mass_c0_kg",
            "local_log_closure_direction": "lower_is_better",
        },
    )
    paired_interactions = (
        {
            "pair": ["conductivity_S_m", "magnetic_field_T"],
            "product": "sigma*B^2",
            "power_exponents": [-1.0, -2.0],
        },
        {
            "pair": ["magnetic_field_T", "eta_total"],
            "product": "B^2*eta_total^2",
            "power_exponents": [-2.0, -2.0],
        },
        {
            "pair": ["interaction_thickness_m", "eta_total"],
            "product": "delta*eta_total^2",
            "power_exponents": [-1.0, -2.0],
        },
    )
    no_go_thresholds = (
        {
            "threshold_id": "quadratic_fixed_point_discriminant",
            "current": discriminant,
            "required_relation": "4*c0*c2 <= 1",
            "satisfied": discriminant <= 1.0,
        },
        {
            "threshold_id": "declared_mass_scan_upper_kg",
            "current": oracle.case.vehicle.mass_scan_upper_kg,
            "required_relation": "every reported root lies within serialized bounds",
            "satisfied": all(
                oracle.case.vehicle.mass_scan_lower_kg
                <= item.mass_kg
                <= oracle.case.vehicle.mass_scan_upper_kg
                for item in root_set.roots
            ),
        },
    )
    voi_ids = tuple(
        dict.fromkeys(
            (
                highest,
                "HC-MEAS-COMPLETE-MASS",
                "HC-MEAS-CONDUCTIVITY",
                "HC-MEAS-MAGNETIC-FIELD-OVERLAP",
                "HC-MEAS-NEUTRAL-TRANSFER",
                "HC-MEAS-SOURCE-POWER-ENERGY",
                "HC-MEAS-THERMAL-CLOSURE",
                "PILOT-MEAS-003",
            )
        )
    )
    value_of_information = tuple(
        {
            "rank": index,
            "measurement_id": measurement_id,
            "classification_change_weight": 3 if index == 1 else 2 if index <= 4 else 1,
            "status": "requested_not_measured",
        }
        for index, measurement_id in enumerate(voi_ids, start=1)
    )
    unresolved_fields = tuple(
        dict.fromkeys(
            (
                *codes,
                *oracle.case.unresolved_categorical_burdens,
                "candidate_specific_real_measurement",
            )
        )
    )
    return GapImprovementRoadmap(
        limiting_variables=tuple(dict.fromkeys(codes)),
        improvement_factors=improvement,
        highest_value_measurement_id=highest,
        measurement_ladder=MEASUREMENT_LADDER,
        unresolved_fields=unresolved_fields,
        current_required_rows=current_required_rows,
        sensitivity_ranking=sensitivity_ranking,
        paired_interactions=paired_interactions,
        no_go_thresholds=no_go_thresholds,
        value_of_information=value_of_information,
        outcome_measurement_mapping=mapping,
    )


def _solve_budget_charges(oracle: ClosureMassOracle, category: str) -> dict[str, int]:
    tangent_candidate = bool(
        oracle.stationary_points(
            oracle.case.vehicle.mass_scan_lower_kg,
            oracle.case.vehicle.mass_scan_upper_kg,
        )
        and oracle.residual_interval_kg(
            oracle.case.vehicle.mass_scan_lower_kg,
            oracle.case.vehicle.mass_scan_upper_kg,
        ).contains_zero()
    )
    charges = {category: 1}
    if tangent_candidate:
        charges["tangent_refinement_events"] = 1
    return charges


def _merge_charges(*items: Mapping[str, int]) -> dict[str, int]:
    result: dict[str, int] = {}
    for item in items:
        for key, value in item.items():
            result[key] = result.get(key, 0) + value
    return result


def _stage_b_candidate_charges(
    scenarios: Iterable[ArchitectureCase],
    config: StudyConfig,
    category: str,
    completed_scenario_ids: set[str] | None = None,
) -> dict[str, int]:
    charges: list[Mapping[str, int]] = []
    completed = completed_scenario_ids or set()
    for scenario in scenarios:
        if scenario.scenario_id == "nominal" or scenario.scenario_id in completed:
            continue
        for threshold in THRESHOLDS:
            charges.append(
                _solve_budget_charges(
                    ClosureMassOracle(
                        scenario,
                        threshold,
                        force_abs_tolerance_N=config.force_abs_tolerance_N,
                        force_rel_tolerance=config.force_rel_tolerance,
                    ),
                    category,
                )
            )
    return _merge_charges(*charges)


def _budget_delta(
    before: Mapping[str, int], after: Mapping[str, int]
) -> dict[str, int]:
    keys = set(before) | set(after)
    return {
        key: after.get(key, 0) - before.get(key, 0)
        for key in sorted(keys)
        if after.get(key, 0) != before.get(key, 0)
    }


def _solve_with_budget(
    oracle: ClosureMassOracle,
    config: StudyConfig,
    budget: _EvaluationBudget,
    category: str,
    work_item: str,
) -> FixedPointRootSet:
    charges = _solve_budget_charges(oracle, category)
    if not budget.reserve(charges, work_item):
        raise _SearchBudgetExhausted(work_item)
    return isolate_fixed_points(
        oracle,
        oracle.case.vehicle.mass_scan_lower_kg,
        oracle.case.vehicle.mass_scan_upper_kg,
        scan_points=config.scan_points,
    )


def _candidate_report(
    architecture: ArchitectureCase,
    solution: Any,
    reference_solution_role: str,
    conservative_lower_tw: float,
    conservative_upper_tw: float,
) -> dict[str, Any]:
    area_m2 = (
        math.pi
        * (architecture.vehicle.diameter_m / 2.0) ** 2
        * architecture.vehicle.active_area_fraction
    )
    complete_mass_kg = solution.mass.complete_mass_kg
    required_hover_force_N = complete_mass_kg * G0
    required_hover_pressure_Pa = required_hover_force_N / area_m2
    gross_force_N = solution.force.ideal_pressure_Pa * area_m2
    diagnostic_to_hover_scale = required_hover_pressure_Pa / 20.0
    magnetic_pressure_Pa = architecture.magnetic_field_T**2 / (8.0e-7 * math.pi)
    magnetic_volume_m3 = area_m2 * architecture.interaction_thickness_m
    return {
        "report_role": reference_solution_role,
        "operating_mode": architecture.operating_mode,
        "optimistic_lower_bound_screen": bool(
            architecture.unresolved_categorical_burdens
        ),
        "active_area_m2": area_m2,
        "complete_system_mass_kg": complete_mass_kg,
        "required_hover_force_N": required_hover_force_N,
        "required_hover_pressure_Pa": required_hover_pressure_Pa,
        "diagnostic_fixture_force_mapping_N": {
            "area_0p05_m2": 1.0,
            "area_0p10_m2": 2.0,
        },
        "hover_fixture_force_mapping_N": {
            "area_0p05_m2": required_hover_pressure_Pa * 0.05,
            "area_0p10_m2": required_hover_pressure_Pa * 0.10,
        },
        "gross_lorentz_force_N": gross_force_N,
        "net_external_force_N": solution.force.net_external_force_N,
        "reference_operating_point_tw": solution.threshold.unrounded_tw,
        "upper_bound_is_not_operating_point": True,
        "conservative_lower_tw": conservative_lower_tw,
        "conservative_upper_tw": conservative_upper_tw,
        "peak_power_W": solution.power.source_peak_W,
        "average_power_W": solution.power.source_average_W,
        "accounting_scopes": {
            "actuator_only": {
                "power_W": solution.power.bulk_ohmic_W
                + solution.power.terminal_W
                + solution.power.plasma_sustain_W,
                "complete_system_hover_claim_permitted": False,
            },
            "externally_powered_laboratory_tethered": {
                "applicable": architecture.tether_length_m > 0.0,
                "tether_loss_W": solution.power.tether_loss_W,
                "supported_tether_mass_kg": solution.mass.tether_supported_kg,
                "external_supply_mass_included": False,
            },
            "onboard_burst": {
                "applicable": architecture.operating_mode == "onboard_burst",
                "source_mass_kg": solution.mass.onboard_source_kg,
                "duration_s": architecture.duration_s,
                "source_energy_J": solution.power.source_energy_J,
            },
            "onboard_sustained": {
                "applicable": architecture.operating_mode == "onboard_sustained",
                "source_mass_kg": solution.mass.onboard_source_kg,
                "average_power_W": solution.power.source_average_W,
                "steady_heat_rejection_status": "unresolved_requires_quantified_rejection_system",
            },
            "complete_system_hover": {
                "all_quantified_burdens_included": True,
                "unquantified_burdens": list(
                    architecture.unresolved_categorical_burdens
                ),
                "classification_blocked_by_unquantified_burdens": bool(
                    architecture.unresolved_categorical_burdens
                ),
            },
        },
        "electrical_envelope": {
            "magnetic_field_T": architecture.magnetic_field_T,
            "current_density_A_m2": solution.current_density_A_m2,
            "current_A": solution.current_A,
            "conductivity_S_m": architecture.conductivity_S_m,
            "interaction_thickness_m": architecture.interaction_thickness_m,
            "eta_nonangular": architecture.eta_nonangular,
            "eta_total": architecture.eta_total,
            "voltage_V": solution.bulk_voltage_V,
            "pulse_duration_s": architecture.duration_s,
            "duty_policy": architecture.operating_mode,
        },
        "current_closure_and_terminal_assumptions": {
            "current_path_m": architecture.current_path_m,
            "terminal_loss_fraction": architecture.electrode_loss_fraction,
            "terminal_loss_W": solution.power.terminal_W,
            "return_path_included_in_bulk_geometry": True,
        },
        "magnet_audit": {
            "magnet_mass_kg": solution.mass.magnetic_system_kg,
            "stored_field_energy_J": magnetic_pressure_Pa * magnetic_volume_m3,
            "magnetic_pressure_Pa": magnetic_pressure_Pa,
            "cooling_power_W": solution.power.magnet_cryogenic_W,
            "peak_power_W": solution.power.magnet_peak_W,
            "average_power_W": solution.power.magnet_average_W,
        },
        "thermal_audit": {
            "waste_heat_W": solution.thermal.waste_heat_W,
            "storage_margin_J": solution.thermal.thermal_margin_J,
            "steady_rejection_margin_W": solution.thermal.steady_rejection_margin_W,
            "steady_rejection_status": solution.thermal.steady_rejection_status,
        },
        "evidence_status": "exploratory_unaccepted",
        "diagnostic_to_hover_pressure_scale_factor": diagnostic_to_hover_scale,
        "outcome_update_rules": {
            "positive": "update_mechanism_confidence_only_then_recompute_hover_bounds",
            "null": "tighten_force_upper_bound_and_recompute_no_go_thresholds",
            "artifact_dominated": "retain_unresolved_status_and_prioritize_artifact_controls",
        },
    }


def _candidate_identity(
    declared_scenarios: tuple[ArchitectureCase, ...], config: StudyConfig
) -> str:
    identity_payload = {
        "declared_scenarios": [asdict(item) for item in declared_scenarios],
        "solver_identity": {
            "scan_points": config.scan_points,
            "force_abs_tolerance_N": config.force_abs_tolerance_N,
            "force_rel_tolerance": config.force_rel_tolerance,
            "thresholds": list(THRESHOLDS),
            "staged_search_profile": "stage_a_d_v1",
        },
        "model_version": "1.0.0",
    }
    return f"HC-{_sha(identity_payload)[:24].upper()}"


def _evaluate_architecture(
    scenarios: tuple[ArchitectureCase, ...],
    declared_scenarios: tuple[ArchitectureCase, ...],
    architecture_index: int,
    config: StudyConfig,
    budget: _EvaluationBudget,
    *,
    stage: str,
    prior: CandidateResult | None = None,
    pruning_disposition: str = "unprunable_pending_stage_b",
    pruning_certificate: Mapping[str, Any] | None = None,
) -> CandidateResult:
    scenario_results: dict[str, Any] = {}
    nominal_root_set: FixedPointRootSet | None = None
    nominal_assessments: list[ThresholdSupportAssessment] = []
    nominal_oracle: ClosureMassOracle | None = None
    prior_scenario_ids: set[str] = set()
    if prior is not None:
        prior_scenario_ids = {
            scenario.scenario_id for scenario in prior.evaluated_scenarios
        }
        scenario_results.update(
            {
                key: value
                for key, value in prior.scenario_root_summaries.items()
                if key not in {"conservative_scenario_bounds", "dense_tw_scan"}
            }
        )
        nominal_root_set = prior.nominal_roots
        nominal_assessments = list(prior.threshold_assessments)
        nominal_oracle = ClosureMassOracle(
            declared_scenarios[0],
            1.0,
            force_abs_tolerance_N=config.force_abs_tolerance_N,
            force_rel_tolerance=config.force_rel_tolerance,
        )

    for scenario in scenarios:
        if scenario.scenario_id in prior_scenario_ids:
            continue
        threshold_sets: list[FixedPointRootSet] = []
        highest = 0.0
        capability_oracle: ClosureMassOracle | None = None
        for threshold in THRESHOLDS:
            oracle = ClosureMassOracle(
                scenario,
                threshold,
                force_abs_tolerance_N=config.force_abs_tolerance_N,
                force_rel_tolerance=config.force_rel_tolerance,
            )
            budget_category = {
                "stage_a": "stage_a_nominal_fixed_point_solves",
                "stage_b": "stage_b_corner_fixed_point_solves",
                "large_scale_reference": "large_scale_reference_corner_fixed_point_solves",
            }[stage]
            root_set = _solve_with_budget(
                oracle,
                config,
                budget,
                budget_category,
                f"{stage}:{scenario.architecture_id}:{scenario.scenario_id}:tw_{threshold:.2f}",
            )
            threshold_sets.append(root_set)
            if threshold == 1.0:
                capability_oracle = oracle
            if root_set.coverage_complete and _valid_stable_root(root_set) is not None:
                highest = threshold
            if scenario.scenario_id == "nominal":
                if threshold == 1.0:
                    nominal_root_set = root_set
                    nominal_oracle = oracle
                nominal_assessments.append(
                    _threshold_assessment(root_set, oracle, threshold)
                )
        assert capability_oracle is not None
        capability, capability_certificate = (
            capability_oracle.analytic_stable_physical_tw_capability()
        )
        scenario_results[scenario.scenario_id] = {
            **{
                f"tw_{threshold:.2f}": _root_summary(root_set)
                for threshold, root_set in zip(THRESHOLDS, threshold_sets)
            },
            "highest_supported_exact_tw": highest,
            "continuous_mass_feedback_contracting_physical_tw_capability": capability,
            "analytic_capability_certificate": capability_certificate,
        }

    assert nominal_root_set is not None and nominal_oracle is not None
    bound_records: dict[str, Any] = {}
    declared_capabilities: list[float] = []
    for scenario in declared_scenarios:
        oracle = ClosureMassOracle(
            scenario,
            1.0,
            force_abs_tolerance_N=config.force_abs_tolerance_N,
            force_rel_tolerance=config.force_rel_tolerance,
        )
        capability, certificate = oracle.analytic_stable_physical_tw_capability()
        declared_capabilities.append(capability)
        bound_records[scenario.scenario_id] = {
            "capability_tw": capability,
            "limiting_constraint": certificate["limiting_constraint"],
            "formula_id": certificate["formula_id"],
        }
    conservative_lower = min(declared_capabilities)
    conservative_upper = max(declared_capabilities)
    scenario_results["conservative_scenario_bounds"] = bound_records
    nominal_summary = scenario_results["nominal"]
    nominal_tw = float(
        nominal_summary["continuous_mass_feedback_contracting_physical_tw_capability"]
    )
    nominal_support = _valid_stable_root(nominal_root_set)
    any_nominal_root = _representative_root(nominal_root_set)
    evaluated_root_summaries = [
        value
        for key, value in scenario_results.items()
        if key not in {"conservative_scenario_bounds", "dense_tw_scan"}
    ]
    all_complete = all(
        summary[f"tw_{threshold:.2f}"]["coverage_complete"]
        for summary in evaluated_root_summaries
        for threshold in THRESHOLDS
    )
    evaluated_cases = tuple(
        dict.fromkeys(
            (
                *(prior.evaluated_scenarios if prior is not None else ()),
                *scenarios,
            )
        )
    )
    all_declared_evaluated = {item.scenario_id for item in evaluated_cases} == {
        item.scenario_id for item in declared_scenarios
    }
    threshold_support_by_target = {
        f"supports_tw_{threshold:.2f}".replace(".", "_"): assessment.threshold_supported
        for threshold, assessment in zip(THRESHOLDS, nominal_assessments)
    }
    if all_declared_evaluated:
        highest_values = [
            float(scenario_results[item.scenario_id]["highest_supported_exact_tw"])
            for item in declared_scenarios
        ]
        robust_threshold_support_by_target: dict[str, bool | None] = {
            f"supports_tw_{threshold:.2f}".replace(".", "_"): all(
                value >= threshold for value in highest_values
            )
            for threshold in THRESHOLDS
        }
    else:
        robust_threshold_support_by_target = {
            f"supports_tw_{threshold:.2f}".replace(".", "_"): (
                True
                if conservative_lower >= threshold
                else False
                if conservative_upper < threshold
                else None
            )
            for threshold in THRESHOLDS
        }
    architecture = declared_scenarios[0]
    unresolved_burdens = bool(architecture.unresolved_categorical_burdens)
    if not all_complete:
        classification = CandidateClassification.ROOT_ISOLATION_INCOMPLETE.value
    elif nominal_support is not None and not unresolved_burdens:
        classification = CandidateClassification.COMPLETE_SYSTEM_HOVER_CANDIDATE.value
    elif any_nominal_root is not None:
        classification = CandidateClassification.HOVER_PRESSURE_CANDIDATE.value
    else:
        diagnostic_j = 20.0 / (
            architecture.magnetic_field_T
            * architecture.interaction_thickness_m
            * architecture.eta_total
        )
        classification = (
            CandidateClassification.DIAGNOSTIC_ONLY.value
            if diagnostic_j <= architecture.max_current_density_A_m2
            else CandidateClassification.NO_HOVER_CLOSURE_BOUNDED.value
        )
    representative = nominal_support or any_nominal_root
    reference_mass = min(
        max(nominal_oracle.c0, architecture.vehicle.mass_scan_lower_kg),
        architecture.vehicle.mass_scan_upper_kg,
    )
    reference_solution = nominal_oracle.assemble(reference_mass)
    solution = (
        representative.solution
        if representative and representative.solution
        else reference_solution
    )
    reference_solution_role = (
        "verified_fixed_point_reassembly"
        if representative is not None and representative.solution is not None
        else "diagnostic_reference_reassembly_not_a_fixed_point"
    )
    complete_mass = solution.mass.complete_mass_kg
    source_power = solution.power.source_peak_W
    net_per_mass = (
        solution.force.net_external_force_N / complete_mass
        if complete_mass > 0.0
        else None
    )
    net_per_kw = (
        solution.force.net_external_force_N / (source_power / 1000.0)
        if source_power > 0.0
        else None
    )
    kgf_per_kw = net_per_kw / G0 if net_per_kw is not None else None
    roadmap = _roadmap(nominal_root_set, nominal_oracle)
    dominant = roadmap.limiting_variables[0]
    candidate_id = _candidate_identity(declared_scenarios, config)
    robust_evaluation_complete = all_complete and all_declared_evaluated
    robust_assessment = RobustCandidateAssessment(
        evaluation_complete=robust_evaluation_complete,
        root_isolation_complete=all_complete,
        nominal_tw=nominal_tw,
        robust_lower_tw=conservative_lower,
        robust_upper_tw=conservative_upper,
        threshold_support_by_target=threshold_support_by_target,
        robust_threshold_support_by_target=robust_threshold_support_by_target,
        positive_control_margin=nominal_tw > 1.0,
        evaluated_scenario_count=len(evaluated_cases),
    )
    root_for_status = representative
    mass_feedback = (
        root_for_status.mass_feedback_stability.value
        if root_for_status is not None
        else RootStability.INCOMPLETE.value
    )
    search_audit = SearchStageAudit(
        stage_a_complete=True,
        stage_b_status=(
            "ROOT_ISOLATION_INCOMPLETE"
            if all_declared_evaluated and not all_complete
            else "large_scale_reference_robust_screen_complete"
            if stage == "large_scale_reference" and all_declared_evaluated
            else "complete"
            if stage == "stage_b" and all_declared_evaluated
            else "not_applicable_separate_large_scale_reference"
            if architecture.vehicle.lane == "large_scale_reference"
            else "pending"
        ),
        stage_c_status="not_selected",
        stage_d_status="not_selected",
        conservative_lower_tw=conservative_lower,
        conservative_upper_tw=conservative_upper,
        pruning_disposition=pruning_disposition,
        pruning_certificate=dict(pruning_certificate or {}),
        declared_scenario_ids=tuple(item.scenario_id for item in declared_scenarios),
        evaluated_scenario_ids=tuple(item.scenario_id for item in evaluated_cases),
        search_budget_complete=True,
    )
    closure_verification = ClosureVerificationStatus(
        algebraic_closure_verified=root_for_status is not None,
        physical_capacity_constraints_passed=bool(
            root_for_status is not None and root_for_status.physically_valid
        ),
        mass_feedback_stability=mass_feedback,
        robust_interval_closure=(
            "root_isolation_incomplete"
            if not all_complete
            else "fully_evaluated"
            if all_declared_evaluated
            else "conservative_bounds_only"
        ),
        flight_stability_not_evaluated=True,
    )
    candidate_report = _candidate_report(
        architecture,
        solution,
        reference_solution_role,
        conservative_lower,
        conservative_upper,
    )
    return CandidateResult(
        candidate_id=candidate_id,
        architecture_id=architecture.architecture_id,
        architecture_index=architecture_index,
        lane=architecture.vehicle.lane,
        scale_key=architecture.vehicle.scale_key,
        plasma_key=architecture.plasma_key,
        magnetic_key=architecture.magnetic_key,
        current_drive_key=architecture.current_drive_key,
        power_key=architecture.power_key,
        closure_classification=classification,
        evidence_status=EvidenceStatus.EXPLORATORY_UNACCEPTED.value,
        evidence_tier="sensitivity_assumption",
        source_candidate_state="unresolved_requires_real_data",
        candidate_class=classification,
        search_lane=architecture.vehicle.lane,
        evaluated_scenarios=evaluated_cases,
        risk_flags=architecture.risk_flags,
        unresolved_categorical_burdens=architecture.unresolved_categorical_burdens,
        nominal_roots=nominal_root_set,
        scenario_root_summaries=scenario_results,
        threshold_assessments=tuple(nominal_assessments),
        threshold_support_by_target=threshold_support_by_target,
        robust_threshold_support_by_target=robust_threshold_support_by_target,
        robust_assessment=robust_assessment,
        search_audit=search_audit,
        closure_verification=closure_verification,
        candidate_report=candidate_report,
        stage_d_analysis={},
        reference_solution=reference_solution,
        reference_solution_role=reference_solution_role,
        nominal_tw=nominal_tw,
        robust_lower_tw=conservative_lower,
        robust_upper_tw=conservative_upper,
        robust_complete=robust_evaluation_complete,
        positive_control_margin=nominal_tw > 1.0,
        complete_mass_kg=complete_mass,
        source_power_W=source_power,
        thermal_margin_J=solution.thermal.thermal_margin_J,
        net_N_per_kg=net_per_mass,
        net_N_per_kW=net_per_kw,
        net_kgf_per_kW=kgf_per_kw,
        evidence_distance=float(len(roadmap.unresolved_fields)),
        information_gain=float(
            sum(
                item["classification_change_weight"]
                for item in roadmap.value_of_information
            )
        ),
        dominant_limiter=dominant,
        roadmap=roadmap,
    )


def _descending(value: float | None) -> tuple[int, float]:
    return (1, 0.0) if value is None or not math.isfinite(value) else (0, -value)


def _ascending(value: float | None) -> tuple[int, float]:
    return (1, 0.0) if value is None or not math.isfinite(value) else (0, value)


def rank_candidates(
    candidates: Iterable[CandidateResult],
) -> tuple[CandidateResult, ...]:
    class_priority = {
        CandidateClassification.COMPLETE_SYSTEM_HOVER_CANDIDATE.value: 0,
        CandidateClassification.HOVER_PRESSURE_CANDIDATE.value: 1,
        CandidateClassification.DIAGNOSTIC_ONLY.value: 2,
        CandidateClassification.NO_HOVER_CLOSURE_BOUNDED.value: 3,
        CandidateClassification.ROOT_ISOLATION_INCOMPLETE.value: 4,
    }

    def key(candidate: CandidateResult) -> tuple[Any, ...]:
        stable = _valid_stable_root(candidate.nominal_roots) is not None
        return (
            0 if candidate.robust_complete else 1,
            0 if stable else 1,
            class_priority[candidate.closure_classification],
            0 if candidate.evidence_tier != "unsupported_or_rejected" else 1,
            _descending(candidate.robust_lower_tw),
            0 if candidate.positive_control_margin else 1,
            _descending(candidate.nominal_tw),
            _descending(candidate.net_N_per_kg),
            _descending(candidate.net_N_per_kW),
            _descending(candidate.thermal_margin_J),
            _ascending(candidate.complete_mass_kg),
            _ascending(candidate.source_power_W),
            _ascending(candidate.evidence_distance),
            _descending(candidate.information_gain),
            candidate.candidate_id,
        )

    ordered = sorted(candidates, key=key)
    return tuple(
        replace(candidate, study_rank=index)
        for index, candidate in enumerate(ordered, start=1)
    )


def _pareto(candidates: tuple[CandidateResult, ...]) -> tuple[CandidateResult, ...]:
    eligible = [
        candidate
        for candidate in candidates
        if candidate.lane == "principal"
        and candidate.robust_complete
        and _valid_stable_root(candidate.nominal_roots) is not None
        and all(
            value is not None and math.isfinite(value)
            for value in (
                candidate.robust_lower_tw,
                candidate.complete_mass_kg,
                candidate.source_power_W,
                candidate.thermal_margin_J,
            )
        )
    ]

    def dominates(left: CandidateResult, right: CandidateResult) -> bool:
        assert left.robust_lower_tw is not None
        assert left.complete_mass_kg is not None
        assert left.source_power_W is not None
        assert left.thermal_margin_J is not None
        assert right.robust_lower_tw is not None
        assert right.complete_mass_kg is not None
        assert right.source_power_W is not None
        assert right.thermal_margin_J is not None
        left_values = (
            float(left.robust_lower_tw),
            -float(left.complete_mass_kg),
            -float(left.source_power_W),
            float(left.thermal_margin_J),
        )
        right_values = (
            float(right.robust_lower_tw),
            -float(right.complete_mass_kg),
            -float(right.source_power_W),
            float(right.thermal_margin_J),
        )
        tolerance = 1e-12
        return all(
            a >= b - tolerance for a, b in zip(left_values, right_values)
        ) and any(a > b + tolerance for a, b in zip(left_values, right_values))

    efficient_ids = {
        candidate.candidate_id
        for candidate in eligible
        if not any(
            other.candidate_id != candidate.candidate_id and dominates(other, candidate)
            for other in eligible
        )
    }
    return tuple(
        replace(
            candidate,
            pareto_eligible=candidate in eligible,
            pareto_efficient=candidate.candidate_id in efficient_ids,
        )
        for candidate in candidates
    )


def _retained(candidates: tuple[CandidateResult, ...], limit: int) -> tuple[str, ...]:
    selected: list[str] = []
    for candidate in candidates:
        if (
            candidate.closure_classification
            == CandidateClassification.COMPLETE_SYSTEM_HOVER_CANDIDATE.value
        ):
            selected.append(candidate.candidate_id)
    for scale in PRINCIPAL_SCALE_KEYS:
        for candidate in candidates:
            if candidate.scale_key == scale:
                selected.append(candidate.candidate_id)
                break
    selected.extend(
        candidate.candidate_id for candidate in candidates if candidate.pareto_efficient
    )
    selected.extend(candidate.candidate_id for candidate in candidates)
    return tuple(dict.fromkeys(selected))[:limit]


def _dense_scan(
    case: ArchitectureCase,
    config: StudyConfig,
    budget: _EvaluationBudget,
) -> dict[str, Any]:
    ratios = tuple(float(value) for value in np.linspace(0.0, 1.5, 128))
    support: list[bool | None] = []
    outcomes: list[str] = []
    root_counts: list[int] = []
    stable_root_counts: list[int] = []
    search_budget_complete = True
    for ratio in ratios:
        oracle = ClosureMassOracle(case, ratio)
        try:
            roots = _solve_with_budget(
                oracle,
                config,
                budget,
                "stage_c_branch_fixed_point_solves",
                f"stage_c:{case.architecture_id}:tw_{ratio:.17g}",
            )
        except _SearchBudgetExhausted:
            return {
                "complete": False,
                "search_budget_complete": False,
                "root_isolation_complete_at_every_grid_point": None,
                "outcome": "SEARCH_BUDGET_INCOMPLETE",
            }
        support.append(
            _valid_stable_root(roots) is not None if roots.coverage_complete else None
        )
        outcomes.append(roots.primary_outcome)
        root_counts.append(len(roots.roots))
        stable_root_counts.append(
            sum(
                root.physically_valid
                and root.mass_feedback_stability is RootStability.STABLE
                for root in roots.roots
            )
        )
    transitions: list[float] = []
    refinement_budget = min(96, max(0, budget.remaining))
    transitions_complete = True
    transition_root_isolation_incomplete = False
    for index in range(len(ratios) - 1):
        if support[index] is None or support[index + 1] is None:
            transitions_complete = False
            continue
        if support[index] == support[index + 1]:
            continue
        low, high = ratios[index], ratios[index + 1]
        low_supported = support[index]
        transition_root_incomplete = False
        while high - low > 1e-6 and refinement_budget > 0:
            midpoint = (low + high) / 2.0
            oracle = ClosureMassOracle(case, midpoint)
            try:
                roots = _solve_with_budget(
                    oracle,
                    config,
                    budget,
                    "stage_c_transition_refinement_solves",
                    f"stage_c_transition:{case.architecture_id}:tw_{midpoint:.17g}",
                )
            except _SearchBudgetExhausted:
                transitions_complete = False
                search_budget_complete = False
                break
            refinement_budget -= 1
            if not roots.coverage_complete:
                transitions_complete = False
                transition_root_incomplete = True
                transition_root_isolation_incomplete = True
                break
            midpoint_supported = _valid_stable_root(roots) is not None
            if midpoint_supported == low_supported:
                low = midpoint
            else:
                high = midpoint
        if high - low > 1e-6:
            transitions_complete = False
            if (
                support[index] is not None
                and support[index + 1] is not None
                and not transition_root_incomplete
            ):
                search_budget_complete = False
        transitions.append((low + high) / 2.0)
    supported_ratios = [
        ratio for ratio, supported in zip(ratios, support) if supported is True
    ]
    supported_intervals: list[tuple[float, float]] = []
    interval_start: float | None = None
    interval_end: float | None = None
    for ratio, supported in zip(ratios, support):
        if supported is True:
            interval_start = ratio if interval_start is None else interval_start
            interval_end = ratio
        elif interval_start is not None and interval_end is not None:
            supported_intervals.append((interval_start, interval_end))
            interval_start = interval_end = None
    if interval_start is not None and interval_end is not None:
        supported_intervals.append((interval_start, interval_end))
    coverage_complete = all(value is not None for value in support)
    root_isolation_complete = (
        coverage_complete and not transition_root_isolation_incomplete
    )
    return {
        "complete": transitions_complete and root_isolation_complete,
        "search_budget_complete": search_budget_complete,
        "grid_points": 128,
        "supported_intervals_transition_points": transitions,
        "sampled_supported_intervals": supported_intervals,
        "highest_supported_tw": max(supported_ratios) if supported_ratios else None,
        "positive_control_margin": any(value > 1.0 for value in supported_ratios),
        "root_isolation_complete_at_every_grid_point": root_isolation_complete,
        "root_counts": root_counts,
        "physically_valid_mass_feedback_contracting_root_counts": stable_root_counts,
        "outcomes": outcomes,
    }


_FACTOR_ATTRIBUTES = {
    "magnetic_field": ("magnetic_field_T",),
    "plasma_state": ("conductivity_S_m", "gas_temperature_K"),
    "interaction_layer": ("interaction_thickness_m",),
    "nonangular_coupling": ("eta_nonangular", "eta_total"),
    "current_path": ("current_path_m",),
}


def _stage_d_case(
    nominal: ArchitectureCase,
    endpoint: ArchitectureCase,
    factors: tuple[str, ...],
    scenario_id: str,
) -> ArchitectureCase:
    changes: dict[str, Any] = {"scenario_id": scenario_id}
    for factor in factors:
        for attribute in _FACTOR_ATTRIBUTES[factor]:
            changes[attribute] = getattr(endpoint, attribute)
    return replace(nominal, **changes)


def _stage_d_analysis(
    candidate: CandidateResult,
    declared_scenarios: tuple[ArchitectureCase, ...],
    config: StudyConfig,
    budget: _EvaluationBudget,
) -> CandidateResult:
    by_id = {item.scenario_id: item for item in declared_scenarios}
    nominal = by_id["nominal"]
    low = by_id.get("00000")
    high = by_id.get("11111")
    oat: list[dict[str, Any]] = []
    if low is not None and high is not None:
        for factor in _FACTOR_ATTRIBUTES:
            values: dict[str, Any] = {"factor": factor}
            for endpoint_name, endpoint in (("low", low), ("high", high)):
                case = _stage_d_case(
                    nominal,
                    endpoint,
                    (factor,),
                    f"stage_d_oat_{factor}_{endpoint_name}",
                )
                oracle = ClosureMassOracle(case, 1.0)
                roots = _solve_with_budget(
                    oracle,
                    config,
                    budget,
                    "stage_d_sensitivity_solves",
                    f"stage_d_oat:{candidate.architecture_id}:{factor}:{endpoint_name}",
                )
                capability, _ = oracle.analytic_stable_physical_tw_capability()
                values[endpoint_name] = {
                    "capability_tw": capability,
                    "primary_outcome": roots.primary_outcome,
                    "coverage_complete": roots.coverage_complete,
                }
            values["capability_span"] = abs(
                float(values["high"]["capability_tw"])
                - float(values["low"]["capability_tw"])
            )
            oat.append(values)
    interactions: list[dict[str, Any]] = []
    if high is not None:
        for left, right in (
            ("magnetic_field", "plasma_state"),
            ("magnetic_field", "nonangular_coupling"),
            ("interaction_layer", "nonangular_coupling"),
        ):
            case = _stage_d_case(
                nominal,
                high,
                (left, right),
                f"stage_d_interaction_{left}_{right}",
            )
            oracle = ClosureMassOracle(case, 1.0)
            roots = _solve_with_budget(
                oracle,
                config,
                budget,
                "stage_d_interaction_solves",
                f"stage_d_interaction:{candidate.architecture_id}:{left}:{right}",
            )
            capability, _ = oracle.analytic_stable_physical_tw_capability()
            interactions.append(
                {
                    "factors": [left, right],
                    "capability_tw": capability,
                    "primary_outcome": roots.primary_outcome,
                    "coverage_complete": roots.coverage_complete,
                }
            )
    tangent_oracle = ClosureMassOracle(nominal, 1.0)
    tangent_confirmation = _solve_with_budget(
        tangent_oracle,
        config,
        budget,
        "stage_d_tangent_confirmation_solves",
        f"stage_d_tangent:{candidate.architecture_id}",
    )
    oat_sorted = sorted(
        oat, key=lambda item: (-float(item["capability_span"]), item["factor"])
    )
    detailed_root_coverage = [
        bool(endpoint["coverage_complete"])
        for item in oat
        for endpoint in (item["low"], item["high"])
    ]
    detailed_root_coverage.extend(
        bool(item["coverage_complete"]) for item in interactions
    )
    detailed_root_coverage.append(tangent_confirmation.coverage_complete)
    stage_d_root_isolation_complete = all(detailed_root_coverage)
    stage_d_status = (
        "ROOT_ISOLATION_INCOMPLETE"
        if not stage_d_root_isolation_complete
        else "complete"
        if low is not None and high is not None
        else "partial_declared_bounds_unavailable"
    )
    analysis = {
        "status": stage_d_status,
        "root_isolation_complete": stage_d_root_isolation_complete,
        "oat": oat_sorted,
        "paired_interactions": interactions,
        "tangent_confirmation": _root_summary(tangent_confirmation),
        "value_of_information": [
            {
                "rank": index,
                "factor": item["factor"],
                "capability_span": item["capability_span"],
                "measurement_id": {
                    "plasma_state": "HC-MEAS-CONDUCTIVITY",
                    "magnetic_field": "HC-MEAS-MAGNETIC-FIELD-OVERLAP",
                    "interaction_layer": "HC-MEAS-NEUTRAL-TRANSFER",
                    "nonangular_coupling": "HC-MEAS-NEUTRAL-TRANSFER",
                    "current_path": "PILOT-MEAS-006",
                }[str(item["factor"])],
            }
            for index, item in enumerate(oat_sorted, start=1)
        ],
    }
    return replace(
        candidate,
        stage_d_analysis=analysis,
        search_audit=replace(candidate.search_audit, stage_d_status=stage_d_status),
    )


def _scaling_pairs(
    principal: tuple[CandidateResult, ...],
    references: tuple[CandidateResult, ...],
) -> tuple[ScalingReferenceAssessment, ...]:
    four_m = {
        (
            item.plasma_key,
            item.magnetic_key,
            item.current_drive_key,
            item.power_key,
        ): item
        for item in principal
        if item.scale_key == "max_4m"
    }
    rows: list[ScalingReferenceAssessment] = []
    for reference in references:
        key = (
            reference.plasma_key,
            reference.magnetic_key,
            reference.current_drive_key,
            reference.power_key,
        )
        paired = four_m.get(key)
        if paired is None:
            continue
        tw4 = (
            paired.robust_lower_tw
            if paired.robust_lower_tw is not None
            else paired.robust_upper_tw
        )
        tw10 = (
            reference.robust_lower_tw
            if reference.robust_lower_tw is not None
            else reference.robust_upper_tw
        )
        rows.append(
            ScalingReferenceAssessment(
                paired_4m_architecture_id=paired.architecture_id,
                architecture_id_10m=reference.architecture_id,
                nominal_tw_4m=paired.nominal_tw,
                nominal_tw_10m=reference.nominal_tw,
                bounded_lower_tw_4m=paired.robust_lower_tw,
                bounded_upper_tw_4m=paired.robust_upper_tw,
                bounded_lower_tw_10m=reference.robust_lower_tw,
                bounded_upper_tw_10m=reference.robust_upper_tw,
                tw_4m=tw4,
                tw_10m=tw10,
                tw_ratio_10m_to_4m=(tw10 / tw4 if tw4 and tw10 is not None else None),
                complete_mass_ratio=(
                    reference.complete_mass_kg / paired.complete_mass_kg
                    if reference.complete_mass_kg and paired.complete_mass_kg
                    else None
                ),
                source_power_ratio=(
                    reference.source_power_W / paired.source_power_W
                    if reference.source_power_W and paired.source_power_W
                    else None
                ),
                thermal_margin_delta_J=(
                    reference.thermal_margin_J - paired.thermal_margin_J
                    if reference.thermal_margin_J is not None
                    and paired.thermal_margin_J is not None
                    else None
                ),
                limiter_4m=paired.dominant_limiter,
                limiter_10m=reference.dominant_limiter,
                threshold_classification_changed=(
                    (
                        paired.closure_classification
                        == CandidateClassification.COMPLETE_SYSTEM_HOVER_CANDIDATE.value
                    )
                    != (
                        reference.closure_classification
                        == CandidateClassification.COMPLETE_SYSTEM_HOVER_CANDIDATE.value
                    )
                ),
                active_area_fraction_changed=True,
                search_budget_status=(
                    "complete"
                    if paired.search_audit.search_budget_complete
                    and reference.search_audit.search_budget_complete
                    else "SEARCH_BUDGET_INCOMPLETE"
                ),
            )
        )
    return tuple(rows)


def _scaling_summary(
    principal: tuple[CandidateResult, ...],
    references: tuple[CandidateResult, ...],
) -> dict[str, Any]:
    best_by_scale: list[tuple[float, float]] = []
    diameter = {
        "mini_0p3m": 0.3,
        "small_0p5m": 0.5,
        "medium_1m": 1.0,
        "large_2m": 2.0,
        "max_4m": 4.0,
    }
    for scale in PRINCIPAL_SCALE_KEYS:
        values = [
            item
            for item in principal
            if item.scale_key == scale
            and item.robust_lower_tw is not None
            and math.isfinite(item.robust_lower_tw)
        ]
        if values:
            best = min(values, key=lambda item: item.study_rank or 10**9)
            assert best.robust_lower_tw is not None
            best_by_scale.append((diameter[scale], float(best.robust_lower_tw)))
    values10 = [
        item
        for item in references
        if item.robust_lower_tw is not None and math.isfinite(item.robust_lower_tw)
    ]
    if (
        len(best_by_scale) < 3
        or not values10
        or not any(item.scale_key == "max_4m" for item in principal)
    ):
        return {
            "material_scaling_change": None,
            "reason": "SCALING_COMPARISON_INCOMPLETE",
            "scaling_reference_is_rank_eligible": False,
        }
    best10 = min(values10, key=lambda item: item.study_rank or 10**9)
    assert best10.robust_lower_tw is not None
    best4 = min(
        (item for item in principal if item.scale_key == "max_4m"),
        key=lambda item: item.study_rank or 10**9,
    )
    principal_tw = [item[1] for item in best_by_scale]
    actual = float(best10.robust_lower_tw)
    limiter_flip = best10.dominant_limiter != best4.dominant_limiter
    if all(value == 0.0 for value in principal_tw) and actual == 0.0:
        return {
            "material_scaling_change": limiter_flip,
            "reason": "NO_THRESHOLD_SUPPORT_ACROSS_PRINCIPAL_AND_REFERENCE",
            "predicted_best_tw_10m": 0.0,
            "actual_best_tw_10m": 0.0,
            "relative_scaling_deviation": 0.0,
            "threshold_classification_changed": False,
            "dominant_limiter_changed": limiter_flip,
            "active_area_fraction_changed": True,
            "scaling_reference_is_rank_eligible": False,
        }
    if any(value <= 0.0 for value in principal_tw) or actual <= 0.0:
        return {
            "material_scaling_change": None,
            "reason": "SCALING_COMPARISON_INCOMPLETE",
            "actual_best_tw_10m": actual,
            "dominant_limiter_changed": limiter_flip,
            "active_area_fraction_changed": True,
            "scaling_reference_is_rank_eligible": False,
        }
    x = np.log([item[0] for item in best_by_scale])
    y = np.log(principal_tw)
    slope, intercept = np.polyfit(x, y, 1)
    predicted = float(math.exp(intercept + slope * math.log(10.0)))
    deviation = abs(actual - predicted) / max(abs(predicted), 1e-12)
    threshold_flip = (actual >= 1.0) != (predicted >= 1.0)
    limiter_flip = best10.dominant_limiter != best4.dominant_limiter
    return {
        "material_scaling_change": threshold_flip or limiter_flip or deviation >= 0.10,
        "predicted_best_tw_10m": predicted,
        "actual_best_tw_10m": actual,
        "relative_scaling_deviation": deviation,
        "threshold_classification_changed": threshold_flip,
        "dominant_limiter_changed": limiter_flip,
        "active_area_fraction_changed": True,
        "scaling_reference_is_rank_eligible": False,
    }


def _validate_continuation_parent(
    prior: StudyResult,
    context: StudyContinuationContext,
    config: StudyConfig,
    principal_groups: tuple[tuple[ArchitectureCase, ...], ...],
    reference_groups: tuple[tuple[ArchitectureCase, ...], ...],
) -> dict[str, int]:
    if prior.model_version != "1.0.0" or prior.schema_version != "1.0.0":
        raise ValueError("continuation parent must be StudyResult model/schema 1.0.0")
    if prior.study_input_sha256 != context.parent_study_input_sha256:
        raise ValueError("continuation parent study-input identity mismatch")
    if (
        prior.search_domain.get("search_domain_sha256")
        != context.parent_search_domain_sha256
    ):
        raise ValueError("continuation parent search-domain identity mismatch")
    if prior.source_provenance != source_provenance_snapshot():
        raise ValueError("continuation parent provenance differs from current pins")
    expected_config = {
        "principal_scale_keys": list(config.scale_keys),
        "plasma_method_keys": list(config.plasma_keys),
        "magnetic_system_keys": list(config.magnetic_keys),
        "current_drive_keys": list(config.current_drive_keys),
        "power_architecture_keys": list(config.power_keys),
        "scenario_ids": list(config.scenario_ids),
        "scan_points_per_root_solve": config.scan_points,
        "force_abs_tolerance_N": config.force_abs_tolerance_N,
        "force_rel_tolerance": config.force_rel_tolerance,
    }
    for key, expected in expected_config.items():
        if prior.search_domain.get(key) != expected:
            raise ValueError(f"continuation solver/domain mismatch for {key}")
    candidates = (*prior.candidates, *prior.large_scale_candidates)
    if len({item.candidate_id for item in candidates}) != len(candidates):
        raise ValueError("continuation parent contains duplicate candidate IDs")
    if len({item.architecture_id for item in candidates}) != len(candidates):
        raise ValueError("continuation parent contains duplicate architecture IDs")
    expected_groups = (*principal_groups, *reference_groups)
    expected_by_architecture = {
        group[0].architecture_id: _candidate_identity(group, config)
        for group in expected_groups
    }
    actual_by_architecture = {
        item.architecture_id: item.candidate_id for item in candidates
    }
    if actual_by_architecture != expected_by_architecture:
        raise ValueError("continuation parent candidate inventory/domain mismatch")
    if any(item.search_lane != "principal" for item in prior.candidates) or any(
        item.search_lane != "large_scale_reference"
        for item in prior.large_scale_candidates
    ):
        raise ValueError("continuation parent mixes principal/reference lanes")
    counts = {
        key: int(value)
        for key, value in prior.budget_ledger.items()
        if key != "total_charged_units"
    }
    if (
        any(value < 0 for value in counts.values())
        or sum(counts.values()) != prior.evaluation_count
    ):
        raise ValueError("continuation parent evaluation ledger is incoherent")
    parent_counts = {
        key: int(value)
        for key, value in context.parent_budget_ledger.items()
        if key != "total_charged_units"
    }
    if (
        sum(parent_counts.values()) != context.parent_evaluation_count
        or prior.evaluation_count < context.parent_evaluation_count
        or config.evaluation_cap < prior.evaluation_count
    ):
        raise ValueError("continuation parent/cap accounting is incoherent")
    return counts


def run_bounded_study(
    config: StudyConfig = StudyConfig(),
    *,
    prior_study: StudyResult | None = None,
    continuation_context: StudyContinuationContext | None = None,
    on_candidate_completed: CandidateCompletionCallback | None = None,
) -> StudyResult:
    if (prior_study is None) != (continuation_context is None):
        raise ValueError(
            "prior_study and continuation_context must be supplied together"
        )
    presets = load_all_presets()
    package = load_authoritative_package()
    pilot: PilotProgram = load_pilot_program(package)
    full_scenario_profile = config.scenario_ids == SCENARIO_IDS
    principal_groups = generate_architecture_cases(config, presets)
    reference_groups = (
        generate_architecture_cases(config, presets, scaling_reference=True)
        if config.include_scaling_reference
        else ()
    )
    budget = _EvaluationBudget(config.evaluation_cap)
    principal_by_architecture: dict[str, CandidateResult]
    reference_by_architecture: dict[str, CandidateResult]
    principal_group_by_architecture = {
        group[0].architecture_id: group for group in principal_groups
    }
    reference_group_by_architecture = {
        group[0].architecture_id: group for group in reference_groups
    }
    unprocessed_stage_a: list[str] = []
    if prior_study is not None and continuation_context is not None:
        budget.counts.update(
            _validate_continuation_parent(
                prior_study,
                continuation_context,
                config,
                principal_groups,
                reference_groups,
            )
        )
        principal_by_architecture = {
            item.architecture_id: item for item in prior_study.candidates
        }
        reference_by_architecture = {
            item.architecture_id: item for item in prior_study.large_scale_candidates
        }
    else:
        principal_by_architecture = {}
        reference_by_architecture = {}
        for index, declared in enumerate(principal_groups):
            try:
                candidate = _evaluate_architecture(
                    (declared[0],),
                    declared,
                    index,
                    config,
                    budget,
                    stage="stage_a",
                )
            except _SearchBudgetExhausted:
                unprocessed_stage_a.extend(
                    group[0].architecture_id for group in principal_groups[index:]
                )
                break
            principal_by_architecture[candidate.architecture_id] = candidate
        for index, declared in enumerate(reference_groups):
            try:
                candidate = _evaluate_architecture(
                    (declared[0],),
                    declared,
                    index,
                    config,
                    budget,
                    stage="stage_a",
                )
            except _SearchBudgetExhausted:
                unprocessed_stage_a.extend(
                    group[0].architecture_id for group in reference_groups[index:]
                )
                break
            reference_by_architecture[candidate.architecture_id] = candidate

    stage_a_complete = len(principal_by_architecture) == len(principal_groups) and len(
        reference_by_architecture
    ) == len(reference_groups)
    stage_a_principal = rank_candidates(tuple(principal_by_architecture.values()))
    stage_a_references = rank_candidates(tuple(reference_by_architecture.values()))
    if not stage_a_principal:
        provenance = source_provenance_snapshot()
        empty_search_domain: dict[str, Any] = {
            "search_domain_kind": "finite_preset_endpoint_grid",
            "principal_scale_keys": list(config.scale_keys),
            "plasma_method_keys": list(config.plasma_keys),
            "magnetic_system_keys": list(config.magnetic_keys),
            "current_drive_keys": list(config.current_drive_keys),
            "power_architecture_keys": list(config.power_keys),
            "diameter_min_m": 0.3,
            "diameter_max_m": 4.0,
            "principal_architecture_count": len(principal_groups),
            "reference_architecture_count": len(reference_groups),
            "evaluated_principal_architecture_count": 0,
            "evaluated_reference_architecture_count": 0,
            "exact_threshold_targets_tw": list(THRESHOLDS),
            "evaluation_cap": config.evaluation_cap,
            "evaluation_cap_exhausted": True,
            "next_unprocessed_work_item": budget.next_unprocessed_work_item,
            "evaluation_budget_ledger": {
                **budget.counts,
                "total_charged_units": budget.used,
            },
            "stage_a": {
                "status": "SEARCH_BUDGET_INCOMPLETE",
                "evaluated_principal_architecture_count": 0,
                "evaluated_reference_architecture_count": 0,
                "unprocessed_architecture_ids": unprocessed_stage_a,
            },
            "stage_b": {"status": "not_started"},
            "stage_c": {"status": "not_started"},
            "stage_d": {"status": "not_started"},
            "search_budget_status": "SEARCH_BUDGET_INCOMPLETE",
            "parameter_bounds": {
                "source": "serialized_builtin_preset_triples",
            },
            "evidence_assumptions": {
                "accepted_scientific_state_unchanged": True,
                "preset_intervals": "exploratory_unaccepted",
                "unquantified_burdens": "optimistic_lower_bound_screen_only",
                "frontier_role": "context_only_not_range_widening",
            },
        }
        empty_search_domain["search_domain_sha256"] = _sha(empty_search_domain)
        declared_identities = provenance.get("declared_identities")
        if not isinstance(declared_identities, Mapping):
            raise ValueError("source provenance declared identities are missing")
        identity_payload = {
            "created_at_utc": config.created_at_utc,
            "randomization_profile_id": config.randomization_profile_id,
            "search_domain": empty_search_domain,
            "model_version": "1.0.0",
            "schema_version": "1.0.0",
            "accepted_package_sha256": str(
                declared_identities["prototype_accepted_zip_sha256"]
            ),
        }
        return StudyResult(
            model_version="1.0.0",
            schema_version="1.0.0",
            created_at_utc=config.created_at_utc,
            study_input_sha256=_sha(identity_payload),
            search_domain=empty_search_domain,
            confirmatory_estimator=primary_estimator_spec(),
            candidates=(),
            large_scale_candidates=tuple(stage_a_references),
            scaling_references=(),
            retained_candidate_ids=(),
            evaluation_count=budget.used,
            evaluation_cap=config.evaluation_cap,
            study_complete=False,
            bounded_outcome="bounded_prototype_search_incomplete",
            outcome_codes=("SEARCH_BUDGET_INCOMPLETE",),
            selected_outputs={
                "selected_diagnostic_candidate": None,
                "selected_hover_pressure_candidate": None,
                "best_evidence_bounded_upper_limit_candidate": None,
                "best_small_prototype_candidate": None,
                "best_complete_system_hover_candidate_across_all_evaluated_scales": None,
                "global_winner_declared": False,
            },
            large_scale_escalation={
                "required": False,
                "outcome_code": None,
                "trigger_reasons": [],
                "search_lane": "large_scale_reference",
                "principal_ranking_eligible": False,
                "reason": "principal_stage_a_not_started_within_budget",
            },
            budget_ledger={**budget.counts, "total_charged_units": budget.used},
            source_provenance=provenance,
            accepted_measurement_ids=tuple(
                item.measurement_id for item in pilot.measurement_groups
            ),
            accepted_control_ids=tuple(
                item.control_id for item in pilot.mandatory_controls
            ),
            accepted_human_input_ids=tuple(
                item.input_id for item in pilot.human_institutional_inputs
            ),
            accepted_role_ids=tuple(
                sorted(
                    {item.responsible_role for item in pilot.human_institutional_inputs}
                )
            ),
            accepted_table_names=tuple(
                item.table_name for item in pilot.required_data_tables
            ),
        )

    def priority(candidate: CandidateResult) -> tuple[Any, ...]:
        upper = candidate.search_audit.conservative_upper_tw or 0.0
        return (
            0 if upper >= 1.0 else 1,
            -upper,
            -(candidate.search_audit.conservative_lower_tw or 0.0),
            candidate.evidence_distance,
            -candidate.information_gain,
            candidate.architecture_id,
        )

    diagnostic_stage_a = min(
        stage_a_principal,
        key=lambda item: (
            len(item.unresolved_categorical_burdens),
            _descending(item.net_N_per_kW),
            -item.information_gain,
            item.architecture_id,
        ),
    )
    upper_stage_a = min(stage_a_principal, key=priority)
    mandatory_principal_ids = [
        diagnostic_stage_a.candidate_id,
        upper_stage_a.candidate_id,
    ]
    principal_unprunable = sorted(stage_a_principal, key=priority)
    ordered_principal: list[CandidateResult] = []
    for candidate_id in mandatory_principal_ids:
        ordered_principal.extend(
            item for item in principal_unprunable if item.candidate_id == candidate_id
        )
    ordered_principal.extend(principal_unprunable)
    ordered_principal = list(
        {item.candidate_id: item for item in ordered_principal}.values()
    )
    selected_principal_stage_b = ordered_principal[: config.retained_candidate_limit]
    unprocessed_principal_stage_b = ordered_principal[config.retained_candidate_limit :]
    stage_b_frontier_incomplete = (
        bool(unprocessed_principal_stage_b) or not full_scenario_profile
    )

    reference_unprunable = sorted(stage_a_references, key=priority)
    selected_reference_stage_b = reference_unprunable[
        : config.large_scale_reference_limit
    ]
    unprocessed_reference_stage_b = reference_unprunable[
        config.large_scale_reference_limit :
    ]

    stage_b_budget_exhausted = False
    large_scale_budget_exhausted = False
    processed_stage_b_ids: list[str] = []
    budget_unprocessed_principal: list[CandidateResult] = []
    budget_unprocessed_reference: list[CandidateResult] = []
    for selected_index, selected in enumerate(selected_principal_stage_b):
        declared = principal_group_by_architecture[selected.architecture_id]
        declared_ids = {item.scenario_id for item in declared}
        if {item.scenario_id for item in selected.evaluated_scenarios} == declared_ids:
            processed_stage_b_ids.append(selected.candidate_id)
            continue
        required = _stage_b_candidate_charges(
            declared,
            config,
            "stage_b_corner_fixed_point_solves",
            {item.scenario_id for item in selected.evaluated_scenarios},
        )
        if continuation_context is not None and not budget.can_fit(
            sum(required.values()), f"stage_b_candidate:{selected.architecture_id}"
        ):
            stage_b_budget_exhausted = True
            budget_unprocessed_principal.extend(
                selected_principal_stage_b[selected_index:]
            )
            budget_unprocessed_reference.extend(
                item
                for item in selected_reference_stage_b
                if len(item.evaluated_scenarios) < len(config.scenario_ids)
            )
            break
        before = dict(budget.counts)
        try:
            candidate = _evaluate_architecture(
                declared,
                declared,
                selected.architecture_index,
                config,
                budget,
                stage="stage_b",
                prior=selected,
                pruning_disposition="retained_unprunable_stage_b",
                pruning_certificate={
                    "threshold_exclusion_proven": False,
                    "pareto_exclusion_proven": False,
                    "evidence_frontier_exclusion_proven": False,
                    "information_gain_exclusion_proven": False,
                    "processing_priority": list(priority(selected)[:-1]),
                },
            )
        except _SearchBudgetExhausted:
            stage_b_budget_exhausted = True
            budget_unprocessed_principal.extend(
                selected_principal_stage_b[selected_index:]
            )
            budget_unprocessed_reference.extend(selected_reference_stage_b)
            break
        principal_by_architecture[candidate.architecture_id] = candidate
        processed_stage_b_ids.append(candidate.candidate_id)
        if on_candidate_completed is not None:
            on_candidate_completed(
                "stage_b",
                selected,
                candidate,
                _budget_delta(before, budget.counts),
            )
    for selected_index, selected in enumerate(selected_reference_stage_b):
        if stage_b_budget_exhausted:
            break
        declared = reference_group_by_architecture[selected.architecture_id]
        declared_ids = {item.scenario_id for item in declared}
        if {item.scenario_id for item in selected.evaluated_scenarios} == declared_ids:
            continue
        required = _stage_b_candidate_charges(
            declared,
            config,
            "large_scale_reference_corner_fixed_point_solves",
            {item.scenario_id for item in selected.evaluated_scenarios},
        )
        if continuation_context is not None and not budget.can_fit(
            sum(required.values()),
            f"large_scale_reference_candidate:{selected.architecture_id}",
        ):
            large_scale_budget_exhausted = True
            budget_unprocessed_reference.extend(
                selected_reference_stage_b[selected_index:]
            )
            break
        before = dict(budget.counts)
        try:
            candidate = _evaluate_architecture(
                declared,
                declared,
                selected.architecture_index,
                config,
                budget,
                stage="large_scale_reference",
                prior=selected,
                pruning_disposition="retained_large_scale_reference_screen",
                pruning_certificate={
                    "large_scale_escalation_screen": True,
                    "processing_priority": list(priority(selected)[:-1]),
                },
            )
        except _SearchBudgetExhausted:
            large_scale_budget_exhausted = True
            budget_unprocessed_reference.extend(
                selected_reference_stage_b[selected_index:]
            )
            break
        reference_by_architecture[candidate.architecture_id] = candidate
        if on_candidate_completed is not None:
            on_candidate_completed(
                "large_scale_reference",
                selected,
                candidate,
                _budget_delta(before, budget.counts),
            )

    all_unprocessed_principal = list(
        {
            item.candidate_id: item
            for item in (
                *unprocessed_principal_stage_b,
                *budget_unprocessed_principal,
            )
            if len(item.evaluated_scenarios) < len(config.scenario_ids)
        }.values()
    )
    all_unprocessed_reference = list(
        {
            item.candidate_id: item
            for item in (
                *unprocessed_reference_stage_b,
                *budget_unprocessed_reference,
            )
            if len(item.evaluated_scenarios) < len(config.scenario_ids)
        }.values()
    )
    unprocessed_principal_ids = {
        item.candidate_id for item in all_unprocessed_principal
    }
    unprocessed_reference_ids = {
        item.candidate_id for item in all_unprocessed_reference
    }
    for architecture_id, candidate in tuple(principal_by_architecture.items()):
        if candidate.candidate_id in unprocessed_principal_ids:
            principal_by_architecture[architecture_id] = replace(
                candidate,
                search_audit=replace(
                    candidate.search_audit,
                    stage_b_status="unprocessed_search_budget_incomplete",
                    pruning_disposition="unprunable_not_truncated_as_winner",
                    search_budget_complete=False,
                ),
                candidate_report={
                    **candidate.candidate_report,
                    "search_budget_complete": False,
                    "selection_eligible_as_global_winner": False,
                },
            )
    for architecture_id, candidate in tuple(reference_by_architecture.items()):
        if candidate.candidate_id in unprocessed_reference_ids:
            reference_by_architecture[architecture_id] = replace(
                candidate,
                search_audit=replace(
                    candidate.search_audit,
                    stage_b_status="large_scale_reference_screen_unprocessed",
                    search_budget_complete=False,
                ),
            )

    ranked = rank_candidates(_pareto(tuple(principal_by_architecture.values())))
    reference_ranked = rank_candidates(tuple(reference_by_architecture.values()))
    domain_grid_complete = stage_a_complete
    scaling_pairs = (
        _scaling_pairs(ranked, reference_ranked)
        if reference_ranked and domain_grid_complete
        else ()
    )
    preliminary_scaling = (
        _scaling_summary(ranked, reference_ranked)
        if reference_ranked and domain_grid_complete
        else {
            "material_scaling_change": None,
            "reason": "SCALING_COMPARISON_INCOMPLETE",
            "scaling_reference_is_rank_eligible": False,
        }
    )

    processed_candidates = [
        candidate
        for candidate in (*ranked, *reference_ranked)
        if candidate.search_audit.stage_b_status
        in {"complete", "large_scale_reference_robust_screen_complete"}
    ]
    mandatory_branch_ids: list[str] = [
        diagnostic_stage_a.candidate_id,
        upper_stage_a.candidate_id,
    ]
    if preliminary_scaling.get("material_scaling_change") and reference_ranked:
        mandatory_branch_ids.append(min(reference_ranked, key=priority).candidate_id)
    mandatory_branch_ids.extend(
        candidate.candidate_id
        for candidate in processed_candidates
        if candidate.closure_classification
        == CandidateClassification.COMPLETE_SYSTEM_HOVER_CANDIDATE.value
    )
    branch_order: list[CandidateResult] = []
    for candidate_id in mandatory_branch_ids:
        branch_order.extend(
            item for item in processed_candidates if item.candidate_id == candidate_id
        )
    branch_order.extend(sorted(processed_candidates, key=priority))
    branch_order = list({item.candidate_id: item for item in branch_order}.values())
    branch_required_overflow = (
        len(
            {
                item
                for item in mandatory_branch_ids
                if item in {c.candidate_id for c in processed_candidates}
            }
        )
        > config.branch_candidate_limit
    )
    selected_branch = branch_order[: config.branch_candidate_limit]
    selected_branch_ids = {item.candidate_id for item in selected_branch}
    dense_scan_complete = True
    dense_root_isolation_incomplete = False
    dense_search_budget_incomplete = False
    if (
        config.dense_branch_scan
        and not stage_b_budget_exhausted
        and not large_scale_budget_exhausted
    ):
        for candidate in selected_branch:
            existing_dense = candidate.scenario_root_summaries.get("dense_tw_scan")
            if isinstance(existing_dense, Mapping):
                dense_scan_complete = dense_scan_complete and bool(
                    existing_dense.get("complete")
                )
                dense_root_isolation_incomplete = (
                    dense_root_isolation_incomplete
                    or existing_dense.get("root_isolation_complete_at_every_grid_point")
                    is False
                )
                dense_search_budget_incomplete = (
                    dense_search_budget_incomplete
                    or existing_dense.get("search_budget_complete") is False
                )
                continue
            group_map = (
                principal_group_by_architecture
                if candidate.search_lane == "principal"
                else reference_group_by_architecture
            )
            if continuation_context is not None and not budget.can_fit(
                448,
                f"stage_c_candidate:{candidate.architecture_id}",
            ):
                dense_scan_complete = False
                dense_search_budget_incomplete = True
                break
            before = dict(budget.counts)
            dense = _dense_scan(group_map[candidate.architecture_id][0], config, budget)
            dense_scan_complete = dense_scan_complete and bool(dense.get("complete"))
            dense_root_isolation_incomplete = dense_root_isolation_incomplete or (
                dense.get("root_isolation_complete_at_every_grid_point") is False
            )
            dense_search_budget_incomplete = dense_search_budget_incomplete or (
                dense.get("search_budget_complete") is False
            )
            summaries = dict(candidate.scenario_root_summaries)
            summaries["dense_tw_scan"] = dense
            updated = replace(
                candidate,
                scenario_root_summaries=summaries,
                positive_control_margin=(
                    candidate.positive_control_margin
                    or bool(dense.get("positive_control_margin", False))
                ),
                search_audit=replace(
                    candidate.search_audit,
                    stage_c_status=(
                        "ROOT_ISOLATION_INCOMPLETE"
                        if dense.get("root_isolation_complete_at_every_grid_point")
                        is False
                        else "SEARCH_BUDGET_INCOMPLETE"
                        if dense.get("search_budget_complete") is False
                        else "complete"
                        if dense.get("complete")
                        else "branch_transition_incomplete"
                    ),
                ),
            )
            if candidate.search_lane == "principal":
                principal_by_architecture[candidate.architecture_id] = updated
            else:
                reference_by_architecture[candidate.architecture_id] = updated
            if on_candidate_completed is not None:
                on_candidate_completed(
                    "stage_c",
                    candidate,
                    updated,
                    _budget_delta(before, budget.counts),
                )

    stage_d_complete = True
    stage_d_root_isolation_incomplete = False
    stage_d_budget_exhausted = False
    for candidate_id in sorted(selected_branch_ids):
        candidate = next(
            item
            for item in (
                *principal_by_architecture.values(),
                *reference_by_architecture.values(),
            )
            if item.candidate_id == candidate_id
        )
        if candidate.stage_d_analysis.get("status") in {
            "complete",
            "ROOT_ISOLATION_INCOMPLETE",
            "partial_declared_bounds_unavailable",
        }:
            stage_d_status = str(candidate.stage_d_analysis.get("status"))
            stage_d_complete = stage_d_complete and stage_d_status == "complete"
            stage_d_root_isolation_incomplete = (
                stage_d_root_isolation_incomplete
                or candidate.stage_d_analysis.get("root_isolation_complete") is False
            )
            continue
        group_map = (
            principal_group_by_architecture
            if candidate.search_lane == "principal"
            else reference_group_by_architecture
        )
        if continuation_context is not None and not budget.can_fit(
            28,
            f"stage_d_candidate:{candidate.architecture_id}",
        ):
            stage_d_complete = False
            stage_d_budget_exhausted = True
            break
        before = dict(budget.counts)
        try:
            updated = _stage_d_analysis(
                candidate,
                group_map[candidate.architecture_id],
                config,
                budget,
            )
        except _SearchBudgetExhausted:
            stage_d_complete = False
            stage_d_budget_exhausted = True
            break
        stage_d_status = str(updated.stage_d_analysis.get("status"))
        stage_d_complete = stage_d_complete and stage_d_status == "complete"
        stage_d_root_isolation_incomplete = (
            stage_d_root_isolation_incomplete
            or updated.stage_d_analysis.get("root_isolation_complete") is False
        )
        if candidate.search_lane == "principal":
            principal_by_architecture[candidate.architecture_id] = updated
        else:
            reference_by_architecture[candidate.architecture_id] = updated
        if on_candidate_completed is not None:
            on_candidate_completed(
                "stage_d",
                candidate,
                updated,
                _budget_delta(before, budget.counts),
            )

    ranked = rank_candidates(_pareto(tuple(principal_by_architecture.values())))
    reference_ranked = rank_candidates(tuple(reference_by_architecture.values()))
    scaling_pairs = (
        _scaling_pairs(ranked, reference_ranked)
        if reference_ranked and domain_grid_complete
        else ()
    )
    scaling_summary = (
        _scaling_summary(ranked, reference_ranked)
        if reference_ranked and domain_grid_complete
        else preliminary_scaling
    )
    escalation_reasons: list[str] = []
    if scaling_summary.get("threshold_classification_changed"):
        escalation_reasons.append("threshold_support_classification_changed")
    if any(
        candidate.threshold_support_by_target.get("supports_tw_1_00", False)
        for candidate in reference_ranked
    ) and not any(
        candidate.threshold_support_by_target.get("supports_tw_1_00", False)
        for candidate in ranked
    ):
        escalation_reasons.append("large_scale_tw_1_00_without_small_prototype_support")
    if scaling_summary.get("dominant_limiter_changed"):
        escalation_reasons.append("dominant_limiter_changed")
    relative_scaling_deviation = scaling_summary.get("relative_scaling_deviation")
    if (
        isinstance(relative_scaling_deviation, (int, float))
        and float(relative_scaling_deviation) >= 0.10
    ):
        escalation_reasons.append("best_tw_changed_by_at_least_10_percent_from_trend")
    large_scale_required = bool(escalation_reasons)
    principal_stage_b_root_incomplete = any(
        item.search_audit.stage_b_status == "ROOT_ISOLATION_INCOMPLETE"
        for item in principal_by_architecture.values()
    )
    large_scale_root_incomplete = any(
        item.search_audit.stage_b_status == "ROOT_ISOLATION_INCOMPLETE"
        for item in reference_by_architecture.values()
    )

    preset_snapshot = {
        key: presets[key]
        for key in (
            "prototype_scales",
            "plasma_methods",
            "magnetic_systems",
            "current_drives",
            "power_architectures",
        )
    }
    search_domain: dict[str, Any] = {
        "search_domain_kind": "finite_preset_endpoint_grid",
        "principal_scale_keys": list(config.scale_keys),
        "plasma_method_keys": list(config.plasma_keys),
        "magnetic_system_keys": list(config.magnetic_keys),
        "current_drive_keys": list(config.current_drive_keys),
        "power_architecture_keys": list(config.power_keys),
        "scaling_reference_scale_key": SCALING_REFERENCE_KEY,
        "corner_bundle_order": [
            "magnetic_field",
            "plasma_state",
            "interaction_layer",
            "nonangular_coupling",
            "current_path",
        ],
        "coupling_convention": {
            "mode": "aggregate_compatibility_from_legacy_nonangular_factor",
            "legacy_theta_rad": math.pi / 2.0,
            "orientation_factor": 1.0,
            "eta_total_formula": "sin(theta_rad)*coupling_efficiency",
            "orientation_application_count": 1,
        },
        "principal_architecture_count": len(principal_groups),
        "reference_architecture_count": len(reference_groups),
        "evaluated_principal_architecture_count": len(principal_by_architecture),
        "evaluated_reference_architecture_count": len(reference_by_architecture),
        "declared_scenario_count_per_architecture": len(config.scenario_ids),
        "stage_a_evaluated_scenario_count_per_architecture": 1,
        "stage_b_corner_count_per_retained_architecture": len(config.scenario_ids) - 1,
        "scenario_ids": list(config.scenario_ids),
        "exact_threshold_targets_tw": list(THRESHOLDS),
        "scan_points_per_root_solve": config.scan_points,
        "root_residual_tolerance": 1e-9,
        "root_relative_width_tolerance": 1e-9,
        "root_dedup_absolute_kg": 1e-9,
        "root_dedup_relative": 1e-8,
        "root_max_bisection_iterations": 100,
        "root_max_tangent_iterations": 100,
        "root_max_adaptive_depth": 32,
        "root_max_adaptive_cells": 4096,
        "dense_branch_scan_enabled": config.dense_branch_scan,
        "retained_candidate_limit": config.retained_candidate_limit,
        "large_scale_reference_limit": config.large_scale_reference_limit,
        "branch_candidate_limit": config.branch_candidate_limit,
        "force_abs_tolerance_N": config.force_abs_tolerance_N,
        "force_rel_tolerance": config.force_rel_tolerance,
        "diameter_min_m": 0.3,
        "diameter_max_m": 4.0,
        "evaluation_cap": config.evaluation_cap,
        "stage_a": {
            "status": "complete" if stage_a_complete else "SEARCH_BUDGET_INCOMPLETE",
            "evaluated_principal_architecture_count": len(principal_by_architecture),
            "evaluated_reference_architecture_count": len(reference_by_architecture),
            "unprocessed_architecture_ids": unprocessed_stage_a,
        },
        "stage_b": {
            "status": (
                "SEARCH_BUDGET_INCOMPLETE"
                if stage_b_frontier_incomplete or stage_b_budget_exhausted
                else "ROOT_ISOLATION_INCOMPLETE"
                if principal_stage_b_root_incomplete
                else "complete"
            ),
            "declared_full_32_corner_profile": full_scenario_profile,
            "unprunable_principal_count": len(principal_unprunable),
            "processed_principal_count": sum(
                item.search_audit.stage_b_status
                in {"complete", "ROOT_ISOLATION_INCOMPLETE"}
                for item in principal_by_architecture.values()
            ),
            "unprocessed_principal": [
                {
                    "candidate_id": item.candidate_id,
                    "architecture_id": item.architecture_id,
                    "conservative_lower_tw": item.search_audit.conservative_lower_tw,
                    "conservative_upper_tw": item.search_audit.conservative_upper_tw,
                }
                for item in all_unprocessed_principal
            ],
            "pruned_with_complete_four_axis_certificate": [],
            "maximum_retained_candidate_count": config.retained_candidate_limit,
        },
        "large_scale_reference_stage": {
            "status": (
                "not_evaluated"
                if not config.include_scaling_reference
                else "SEARCH_BUDGET_INCOMPLETE"
                if all_unprocessed_reference or large_scale_budget_exhausted
                else "ROOT_ISOLATION_INCOMPLETE"
                if large_scale_root_incomplete
                else "complete"
            ),
            "processed_count": sum(
                item.search_audit.stage_b_status
                in {
                    "large_scale_reference_robust_screen_complete",
                    "ROOT_ISOLATION_INCOMPLETE",
                }
                for item in reference_by_architecture.values()
            ),
            "limit": (
                config.large_scale_reference_limit
                if config.include_scaling_reference
                else 0
            ),
            "unprocessed": [
                {
                    "candidate_id": item.candidate_id,
                    "architecture_id": item.architecture_id,
                    "conservative_lower_tw": item.search_audit.conservative_lower_tw,
                    "conservative_upper_tw": item.search_audit.conservative_upper_tw,
                }
                for item in all_unprocessed_reference
            ],
            "principal_stage_b_candidate_count_contribution": 0,
        },
        "stage_c": {
            "status": (
                "ROOT_ISOLATION_INCOMPLETE"
                if dense_root_isolation_incomplete
                else "SEARCH_BUDGET_INCOMPLETE"
                if branch_required_overflow or dense_search_budget_incomplete
                else "complete"
            ),
            "selected_candidate_ids": [item.candidate_id for item in selected_branch],
            "selected_count": len(selected_branch),
            "limit": config.branch_candidate_limit,
        },
        "stage_d": {
            "status": (
                "SEARCH_BUDGET_INCOMPLETE"
                if stage_d_budget_exhausted
                else "ROOT_ISOLATION_INCOMPLETE"
                if stage_d_root_isolation_incomplete
                else "complete"
                if stage_d_complete
                else "partial_declared_bounds_unavailable"
            ),
            "selected_candidate_ids": sorted(selected_branch_ids),
        },
        "search_budget_status": (
            "SEARCH_BUDGET_INCOMPLETE"
            if (
                stage_b_frontier_incomplete
                or stage_b_budget_exhausted
                or large_scale_budget_exhausted
                or bool(all_unprocessed_reference)
                or branch_required_overflow
                or dense_search_budget_incomplete
                or stage_d_budget_exhausted
            )
            else "complete"
        ),
        "evaluation_cap_exhausted": budget.next_unprocessed_work_item is not None,
        "next_unprocessed_work_item": budget.next_unprocessed_work_item,
        "evaluation_budget_ledger": {
            **budget.counts,
            "total_charged_units": budget.used,
        },
        "parameter_bounds": {
            "source": "serialized_builtin_preset_triples",
            "corner_bundle_order": [
                "magnetic_field",
                "plasma_state",
                "interaction_layer",
                "nonangular_coupling",
                "current_path",
            ],
        },
        "evidence_assumptions": {
            "accepted_scientific_state_unchanged": True,
            "preset_intervals": "exploratory_unaccepted",
            "unquantified_burdens": "optimistic_lower_bound_screen_only",
            "frontier_role": "context_only_not_range_widening",
        },
        "preset_snapshot_sha256": _sha(preset_snapshot),
    }
    if continuation_context is not None:
        parent_counts = {
            key: int(value)
            for key, value in continuation_context.parent_budget_ledger.items()
            if key != "total_charged_units"
        }
        continuation_counts = {
            key: budget.counts.get(key, 0) - parent_counts.get(key, 0)
            for key in sorted(set(parent_counts) | set(budget.counts))
            if budget.counts.get(key, 0) != parent_counts.get(key, 0)
        }
        if any(value < 0 for value in continuation_counts.values()):
            raise ValueError("continuation ledger cannot reduce accepted work")
        search_domain["continuation"] = {
            "profile": "accepted_study_missing_work_resume_v1",
            "parent_study_sha256": continuation_context.parent_study_sha256,
            "parent_study_input_sha256": (
                continuation_context.parent_study_input_sha256
            ),
            "parent_search_domain_sha256": (
                continuation_context.parent_search_domain_sha256
            ),
            "accepted_parent_evaluation_count": (
                continuation_context.parent_evaluation_count
            ),
            "accepted_parent_budget_ledger": parent_counts,
            "continuation_evaluation_budget_ledger": continuation_counts,
            "continuation_charged_units": sum(continuation_counts.values()),
            "cumulative_charged_units": budget.used,
            "reused_completed_principal_stage_b_count": (
                continuation_context.parent_completed_principal_stage_b_count
            ),
            "reused_completed_large_scale_stage_b_count": (
                continuation_context.parent_completed_reference_stage_b_count
            ),
            "repeated_completed_evaluation_count": 0,
            "principal_unresolved_bounds_sha256": (
                continuation_context.principal_unresolved_bounds_sha256
            ),
            "large_scale_unresolved_bounds_sha256": (
                continuation_context.large_scale_unresolved_bounds_sha256
            ),
            "accepted_scaling_assessment_sha256": (
                continuation_context.scaling_assessment_sha256
            ),
            "large_scale_continuation_scope": (
                "existing_10m_candidate_inventory_only_no_domain_widening"
            ),
            "large_scale_center_diameter_m": 10.0,
            "principal_and_large_scale_rankings_separate": True,
        }
    search_domain["scaling_reference_assessment"] = (
        scaling_summary if config.include_scaling_reference else None
    )
    search_domain["search_domain_sha256"] = _sha(search_domain)
    any_incomplete = (
        any(
            not candidate.robust_assessment.root_isolation_complete
            for candidate in (*ranked, *reference_ranked)
        )
        or dense_root_isolation_incomplete
        or stage_d_root_isolation_incomplete
    )
    any_support = any(
        candidate.closure_classification
        == CandidateClassification.COMPLETE_SYSTEM_HOVER_CANDIDATE.value
        for candidate in ranked
    )
    search_budget_complete = search_domain["search_budget_status"] == "complete"
    study_complete = (
        not any_incomplete
        and dense_scan_complete
        and domain_grid_complete
        and search_budget_complete
        and budget.used <= config.evaluation_cap
    )
    if not study_complete:
        bounded_outcome = "bounded_prototype_search_incomplete"
    elif any_support:
        bounded_outcome = "bounded_prototype_threshold_support_found"
    else:
        bounded_outcome = CandidateClassification.NO_HOVER_CLOSURE_BOUNDED.value
    outcome_codes: list[str] = []
    if not search_budget_complete:
        outcome_codes.append("SEARCH_BUDGET_INCOMPLETE")
    if large_scale_required:
        outcome_codes.append("LARGE_SCALE_ESCALATION_REQUIRED")
    if any_incomplete:
        outcome_codes.append("ROOT_ISOLATION_INCOMPLETE")

    diagnostic_candidate = next(
        item for item in ranked if item.candidate_id == diagnostic_stage_a.candidate_id
    )
    upper_candidate = next(
        item for item in ranked if item.candidate_id == upper_stage_a.candidate_id
    )
    hover_pressure_candidate = min(
        ranked,
        key=lambda item: (
            float(item.candidate_report["required_hover_pressure_Pa"]),
            item.architecture_id,
        ),
    )
    all_scale_hover = [
        item
        for item in (*ranked, *reference_ranked)
        if item.closure_classification
        == CandidateClassification.COMPLETE_SYSTEM_HOVER_CANDIDATE.value
    ]
    best_all_scale_hover = (
        min(all_scale_hover, key=priority) if all_scale_hover else None
    )
    selection_status = (
        "final" if study_complete else "partial_nonwinner_search_incomplete"
    )
    selected_outputs = {
        "selected_diagnostic_candidate": {
            "candidate_id": diagnostic_candidate.candidate_id,
            "status": selection_status,
            "rationale": "artifact_resistant_measurement_value_then_efficiency",
        },
        "selected_hover_pressure_candidate": {
            "candidate_id": hover_pressure_candidate.candidate_id,
            "status": selection_status,
            "rationale": "lowest_complete_mass_hover_pressure_mapping",
        },
        "best_evidence_bounded_upper_limit_candidate": {
            "candidate_id": upper_candidate.candidate_id,
            "status": selection_status,
            "rationale": "highest_conservative_optimistic_tw_bound",
        },
        "best_small_prototype_candidate": (
            {
                "candidate_id": ranked[0].candidate_id,
                "status": "final",
                "rationale": "complete_staged_search_global_rank",
            }
            if study_complete
            else None
        ),
        "best_complete_system_hover_candidate_across_all_evaluated_scales": (
            {
                "candidate_id": best_all_scale_hover.candidate_id,
                "search_lane": best_all_scale_hover.search_lane,
                "status": "verified_hover_candidate",
            }
            if best_all_scale_hover is not None
            else None
        ),
        "global_winner_declared": study_complete,
    }
    best_large_scale = min(reference_ranked, key=priority) if reference_ranked else None
    large_scale_escalation = {
        "required": large_scale_required,
        "outcome_code": "LARGE_SCALE_ESCALATION_REQUIRED"
        if large_scale_required
        else None,
        "trigger_reasons": escalation_reasons,
        "search_lane": "large_scale_reference",
        "principal_ranking_eligible": False,
        "best_large_scale_reference_candidate_id": (
            best_large_scale.candidate_id if best_large_scale is not None else None
        ),
        "best_complete_system_hover_candidate_id": (
            best_all_scale_hover.candidate_id
            if best_all_scale_hover is not None
            else None
        ),
        "scaling_assessment": scaling_summary,
    }
    final_provenance = source_provenance_snapshot()
    final_declared_identities = final_provenance.get("declared_identities")
    if not isinstance(final_declared_identities, Mapping):
        raise ValueError("source provenance declared identities are missing")
    config_payload = {
        "created_at_utc": config.created_at_utc,
        "randomization_profile_id": config.randomization_profile_id,
        "search_domain": search_domain,
        "model_version": "1.0.0",
        "schema_version": "1.0.0",
        "accepted_package_sha256": str(
            final_declared_identities["prototype_accepted_zip_sha256"]
        ),
    }
    return StudyResult(
        model_version="1.0.0",
        schema_version="1.0.0",
        created_at_utc=config.created_at_utc,
        study_input_sha256=_sha(config_payload),
        search_domain=search_domain,
        confirmatory_estimator=primary_estimator_spec(),
        candidates=tuple(ranked),
        large_scale_candidates=tuple(reference_ranked),
        scaling_references=scaling_pairs,
        retained_candidate_ids=tuple(processed_stage_b_ids),
        evaluation_count=budget.used,
        evaluation_cap=config.evaluation_cap,
        study_complete=study_complete,
        bounded_outcome=bounded_outcome,
        outcome_codes=tuple(outcome_codes),
        selected_outputs=selected_outputs,
        large_scale_escalation=large_scale_escalation,
        budget_ledger={**budget.counts, "total_charged_units": budget.used},
        source_provenance=source_provenance_snapshot(),
        accepted_measurement_ids=tuple(
            item.measurement_id for item in pilot.measurement_groups
        ),
        accepted_control_ids=tuple(
            item.control_id for item in pilot.mandatory_controls
        ),
        accepted_human_input_ids=tuple(
            item.input_id for item in pilot.human_institutional_inputs
        ),
        accepted_role_ids=tuple(
            sorted({item.responsible_role for item in pilot.human_institutional_inputs})
        ),
        accepted_table_names=tuple(
            item.table_name for item in pilot.required_data_tables
        ),
    )
