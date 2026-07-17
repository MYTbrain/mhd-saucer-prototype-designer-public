"""Immutable public records for bounded hover-closure studies."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping


class CouplingMode(str, Enum):
    FACTORIZED = "factorized"
    AGGREGATE_COMPATIBILITY = "aggregate_compatibility"


class CandidateClassification(str, Enum):
    DIAGNOSTIC_ONLY = "diagnostic_only"
    HOVER_PRESSURE_CANDIDATE = "hover_pressure_candidate"
    COMPLETE_SYSTEM_HOVER_CANDIDATE = "complete_system_hover_candidate"
    NO_HOVER_CLOSURE_BOUNDED = "no_hover_closure_within_bounded_prototype_search"
    ROOT_ISOLATION_INCOMPLETE = "root_isolation_incomplete"


class EvidenceStatus(str, Enum):
    EXPLORATORY_UNACCEPTED = "exploratory_unaccepted"
    ACCEPTED_CONTEXT_ONLY = "accepted_context_only"


class MassFeedbackStability(str, Enum):
    CONTRACTING = "mass_feedback_contracting"
    EXPANDING = "mass_feedback_expanding"
    MARGINAL = "mass_feedback_marginal"
    INCOMPLETE = "mass_feedback_incomplete"

    # Internal compatibility aliases. Public records use the explicit
    # mass-feedback terminology above and never imply flight stability.
    STABLE = "mass_feedback_contracting"
    UNSTABLE = "mass_feedback_expanding"


# Read-only compatibility alias for callers that imported the pre-0.2 name.
# New records and interfaces use ``mass_feedback_stability`` exclusively.
RootStability = MassFeedbackStability


class RootIsolationStatus(str, Enum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    NONFINITE = "nonfinite"


class OutcomeCode(str, Enum):
    NO_MASS_POWER_FIXED_POINT = "NO_MASS_POWER_FIXED_POINT"
    STABLE_MASS_POWER_FIXED_POINT = "STABLE_MASS_POWER_FIXED_POINT"
    UNSTABLE_MASS_POWER_FIXED_POINT = "UNSTABLE_MASS_POWER_FIXED_POINT"
    MARGINAL_MASS_POWER_FIXED_POINT = "MARGINAL_MASS_POWER_FIXED_POINT"
    MULTIPLE_FIXED_POINTS = "MULTIPLE_FIXED_POINTS"
    MULTIPLE_STABLE_FIXED_POINTS = "MULTIPLE_STABLE_FIXED_POINTS"
    NONFINITE_ACCOUNTING = "NONFINITE_ACCOUNTING"
    ROOT_ISOLATION_INCOMPLETE = "ROOT_ISOLATION_INCOMPLETE"


@dataclass(frozen=True)
class ClosedInterval:
    low: float
    high: float

    def __post_init__(self) -> None:
        if self.low > self.high:
            raise ValueError("interval low must not exceed high")

    def contains_zero(self) -> bool:
        return self.low <= 0.0 <= self.high


@dataclass(frozen=True)
class FourStateCondition:
    condition_id: str
    magnetic_polarity: int
    current_polarity: int
    contrast_coefficient: float


@dataclass(frozen=True)
class FourStateScheduledCondition:
    condition: FourStateCondition
    blinded_label: str
    ordinal_position: int


@dataclass(frozen=True)
class FourStateBlock:
    block_id: str
    superblock_id: str
    scheduled_conditions: tuple[FourStateScheduledCondition, ...]


@dataclass(frozen=True)
class FourStateObservation:
    block_id: str
    condition_id: str
    force_N: float


@dataclass(frozen=True)
class BlockwiseBIContrast:
    block_id: str
    f_bi_N: float
    secondary: Mapping[str, float]


@dataclass(frozen=True)
class ConfirmatoryEstimate:
    formula_id: str
    estimate_N: float | None
    standard_error_N: float | None
    complete_block_count: int
    incomplete_block_ids: tuple[str, ...]
    blockwise_contrasts: tuple[BlockwiseBIContrast, ...]


@dataclass(frozen=True)
class ConfirmatoryEstimatorSpec:
    formula_id: str
    formula: str
    ordered_condition_ids: tuple[str, ...]
    ordered_coefficients: tuple[float, ...]
    coefficient_divisor: float
    required_polarity_identity_fields: tuple[str, ...]
    block_completeness_rule: str
    randomization_profile_id: str
    seed_custody_owner: str
    seed_commitment_required: bool
    prototype_generates_execution_seed: bool
    prototype_generates_final_schedule: bool
    schedule_identity_owner: str
    blinding_policy: str
    decoding_policy: str
    block_is_analysis_unit: bool
    secondary_decompositions: tuple[str, ...]
    required_null: str


@dataclass(frozen=True)
class ThresholdSupportAssessment:
    target_tw: float
    net_force_N: float
    required_force_N: float
    force_residual_N: float
    force_tolerance_N: float
    force_abs_tolerance_N: float
    force_rel_tolerance: float
    unrounded_tw: float
    threshold_supported: bool
    positive_control_margin: bool
    threshold_only: bool
    within_tolerance: bool
    support_basis: str


@dataclass(frozen=True)
class ForceLedger:
    ideal_pressure_Pa: float
    oriented_pressure_Pa: float
    net_pressure_Pa: float
    net_external_force_N: float
    required_force_N: float
    weight_N: float
    modeled_expected_f_bi_N: float
    sigma_B2_delta_S_T2: float
    internal_force_counted_N: float = 0.0
    magnetic_pressure_counted_as_lift_N: float = 0.0


@dataclass(frozen=True)
class PowerLedger:
    bulk_ohmic_W: float
    terminal_W: float
    plasma_sustain_W: float
    magnet_peak_W: float
    magnet_average_W: float
    magnet_cryogenic_W: float
    conversion_loss_W: float
    conversion_loss_average_W: float
    thermal_support_W: float
    tether_loss_W: float
    auxiliary_W: float
    source_peak_W: float
    source_average_W: float
    source_energy_J: float


@dataclass(frozen=True)
class MassLedger:
    dry_structure_kg: float
    electrodes_kg: float
    magnetic_system_kg: float
    plasma_system_kg: float
    current_drive_kg: float
    controls_kg: float
    instrumentation_kg: float
    tether_supported_kg: float
    buffer_kg: float
    thermal_kg: float
    onboard_source_kg: float
    reserve_kg: float
    margin_kg: float
    complete_mass_kg: float


@dataclass(frozen=True)
class ThermalLedger:
    waste_heat_W: float
    duration_s: float
    stored_heat_J: float
    storage_capacity_J: float
    thermal_margin_J: float
    steady_rejection_capacity_W: float | None
    steady_rejection_margin_W: float | None
    steady_rejection_status: str


@dataclass(frozen=True)
class MagneticLedger:
    magnetic_field_T: float
    field_volume_m3: float
    stored_field_energy_J: float
    magnetic_pressure_Pa: float
    stress_capacity_Pa: float
    stress_margin_Pa: float
    magnet_mass_kg: float
    peak_power_W: float
    average_power_W: float
    cryogenic_cooling_power_W: float


@dataclass(frozen=True)
class TerminalCurrentClosureLedger:
    current_area_m2: float
    current_path_m: float
    return_path_included: bool
    terminal_loss_fraction: float
    terminal_loss_W: float
    current_density_margin_A_m2: float
    total_current_margin_A: float
    voltage_margin_V: float
    closure_assumption_status: str


@dataclass(frozen=True)
class ControlLedger:
    controls_mass_kg: float
    instrumentation_mass_kg: float
    auxiliary_power_W: float
    shielding_and_communications_included: bool
    authority_status: str


@dataclass(frozen=True)
class EnergySourceLedger:
    architecture_mode: str
    onboard_source_required: bool
    onboard_source_mass_kg: float
    peak_power_W: float
    average_power_W: float
    required_energy_J: float
    specific_energy_Wh_kg: float | None
    specific_power_W_kg: float | None
    duration_s: float


@dataclass(frozen=True)
class MomentumLedger:
    actuator_disk_lower_bound_W: float
    source_to_induced_power_ratio: float | None
    internal_reaction_excluded: bool
    external_force_transfer_known: bool


@dataclass(frozen=True)
class TetherLedger:
    tether_present: bool
    external_power_supply_mass_included: bool
    tether_loss_included: bool
    supported_tether_mass_included: bool
    measurement_contamination_flags: tuple[str, ...]


@dataclass(frozen=True)
class CapacityAssessment:
    physically_valid: bool
    outcome_codes: tuple[str, ...]
    margins: Mapping[str, float]


@dataclass(frozen=True)
class CompleteSystemSolution:
    assumed_mass_kg: float
    assembled_mass_kg: float
    current_density_A_m2: float
    current_A: float
    bulk_voltage_V: float
    bulk_resistance_ohm: float
    force: ForceLedger
    power: PowerLedger
    mass: MassLedger
    thermal: ThermalLedger
    magnetic: MagneticLedger
    terminal_current_closure: TerminalCurrentClosureLedger
    control: ControlLedger
    energy_source: EnergySourceLedger
    momentum: MomentumLedger
    tether: TetherLedger
    capacity: CapacityAssessment
    threshold: ThresholdSupportAssessment


@dataclass(frozen=True)
class RootIsolationInterval:
    low_mass_kg: float
    high_mass_kg: float
    disposition: str
    residual_interval_kg: ClosedInterval | None = None
    derivative_interval: ClosedInterval | None = None
    depth: int = 0


@dataclass(frozen=True)
class FixedPointRootRecord:
    mass_kg: float
    residual_kg: float
    normalized_residual: float
    originating_methods: tuple[str, ...]
    originating_brackets_kg: tuple[tuple[float, float], ...]
    dmass_dassumed_left: float | None
    dmass_dassumed_right: float | None
    algebraic_closure_verified: bool
    physical_capacity_constraints_passed: bool
    mass_feedback_stability: MassFeedbackStability
    robust_interval_closure: str
    flight_stability_not_evaluated: bool
    physically_valid: bool
    capacity_outcomes: tuple[str, ...]
    selected_primary: bool = False
    solution: CompleteSystemSolution | None = None

    @property
    def stability(self) -> MassFeedbackStability:
        """Compatibility view; canonical records never serialize this alias."""

        return self.mass_feedback_stability


@dataclass(frozen=True)
class FixedPointRootSet:
    scan_lower_mass_kg: float
    scan_upper_mass_kg: float
    scan_points: int
    roots: tuple[FixedPointRootRecord, ...]
    isolation_intervals: tuple[RootIsolationInterval, ...]
    root_isolation_status: RootIsolationStatus
    coverage_complete: bool
    outcome_codes: tuple[str, ...]
    primary_outcome: str
    primary_root_mass_kg: float | None
    evaluation_count: int


@dataclass(frozen=True)
class VehicleCase:
    scale_key: str
    diameter_m: float
    active_area_fraction: float
    dry_mass_kg: float
    mass_capacity_kg: float
    mass_scan_lower_kg: float
    mass_scan_upper_kg: float
    lane: str = "principal"


@dataclass(frozen=True)
class ArchitectureCase:
    architecture_id: str
    vehicle: VehicleCase
    plasma_key: str
    magnetic_key: str
    current_drive_key: str
    power_key: str
    operating_mode: str
    scenario_id: str
    conductivity_S_m: float
    gas_temperature_K: float
    magnetic_field_T: float
    interaction_thickness_m: float
    orientation_factor: float
    eta_nonangular: float
    eta_total: float
    coupling_source: str
    current_path_m: float
    field_mass_coefficient_kg_per_T_m2: float
    magnet_peak_power_W: float
    magnet_average_power_W: float
    magnet_cryogenic_power_W: float
    max_current_density_A_m2: float
    max_voltage_V: float
    electrode_loss_fraction: float
    plasma_power_fraction: float
    duration_s: float
    specific_energy_Wh_kg: float | None
    specific_power_W_kg: float | None
    electronics_specific_power_W_kg: float | None
    tether_length_m: float
    tether_resistance_ohm_per_m: float
    tether_linear_mass_kg_m: float
    tether_supported_fraction: float
    tether_measurement_contamination_flags: tuple[str, ...]
    buffer_mass_kg: float
    risk_flags: tuple[str, ...]
    unresolved_categorical_burdens: tuple[str, ...]


@dataclass(frozen=True)
class GapImprovementRoadmap:
    limiting_variables: tuple[str, ...]
    improvement_factors: Mapping[str, float | None]
    highest_value_measurement_id: str
    measurement_ladder: tuple[str, ...]
    unresolved_fields: tuple[str, ...]
    current_required_rows: tuple[Mapping[str, Any], ...]
    sensitivity_ranking: tuple[Mapping[str, Any], ...]
    paired_interactions: tuple[Mapping[str, Any], ...]
    no_go_thresholds: tuple[Mapping[str, Any], ...]
    value_of_information: tuple[Mapping[str, Any], ...]
    outcome_measurement_mapping: Mapping[str, str]


@dataclass(frozen=True)
class RobustCandidateAssessment:
    evaluation_complete: bool
    root_isolation_complete: bool
    nominal_tw: float
    robust_lower_tw: float | None
    robust_upper_tw: float | None
    threshold_support_by_target: Mapping[str, bool]
    robust_threshold_support_by_target: Mapping[str, bool | None]
    positive_control_margin: bool
    evaluated_scenario_count: int


@dataclass(frozen=True)
class SearchStageAudit:
    stage_a_complete: bool
    stage_b_status: str
    stage_c_status: str
    stage_d_status: str
    conservative_lower_tw: float | None
    conservative_upper_tw: float | None
    pruning_disposition: str
    pruning_certificate: Mapping[str, Any]
    declared_scenario_ids: tuple[str, ...]
    evaluated_scenario_ids: tuple[str, ...]
    search_budget_complete: bool


@dataclass(frozen=True)
class ClosureVerificationStatus:
    algebraic_closure_verified: bool
    physical_capacity_constraints_passed: bool
    mass_feedback_stability: str
    robust_interval_closure: str
    flight_stability_not_evaluated: bool


@dataclass(frozen=True)
class CandidateResult:
    candidate_id: str
    architecture_id: str
    architecture_index: int
    lane: str
    scale_key: str
    plasma_key: str
    magnetic_key: str
    current_drive_key: str
    power_key: str
    closure_classification: str
    evidence_status: str
    evidence_tier: str
    source_candidate_state: str
    candidate_class: str
    search_lane: str
    evaluated_scenarios: tuple[ArchitectureCase, ...]
    risk_flags: tuple[str, ...]
    unresolved_categorical_burdens: tuple[str, ...]
    nominal_roots: FixedPointRootSet
    scenario_root_summaries: Mapping[str, Any]
    threshold_assessments: tuple[ThresholdSupportAssessment, ...]
    threshold_support_by_target: Mapping[str, bool]
    robust_threshold_support_by_target: Mapping[str, bool | None]
    robust_assessment: RobustCandidateAssessment
    search_audit: SearchStageAudit
    closure_verification: ClosureVerificationStatus
    candidate_report: Mapping[str, Any]
    stage_d_analysis: Mapping[str, Any]
    reference_solution: CompleteSystemSolution
    reference_solution_role: str
    nominal_tw: float
    robust_lower_tw: float | None
    robust_upper_tw: float | None
    robust_complete: bool
    positive_control_margin: bool
    complete_mass_kg: float | None
    source_power_W: float | None
    thermal_margin_J: float | None
    net_N_per_kg: float | None
    net_N_per_kW: float | None
    net_kgf_per_kW: float | None
    evidence_distance: float
    information_gain: float
    dominant_limiter: str
    roadmap: GapImprovementRoadmap
    pareto_eligible: bool = False
    pareto_efficient: bool = False
    study_rank: int | None = None


@dataclass(frozen=True)
class ScalingReferenceAssessment:
    paired_4m_architecture_id: str
    architecture_id_10m: str
    nominal_tw_4m: float
    nominal_tw_10m: float
    bounded_lower_tw_4m: float | None
    bounded_upper_tw_4m: float | None
    bounded_lower_tw_10m: float | None
    bounded_upper_tw_10m: float | None
    tw_4m: float | None
    tw_10m: float | None
    tw_ratio_10m_to_4m: float | None
    complete_mass_ratio: float | None
    source_power_ratio: float | None
    thermal_margin_delta_J: float | None
    limiter_4m: str
    limiter_10m: str
    threshold_classification_changed: bool | None
    active_area_fraction_changed: bool
    search_budget_status: str = "complete"


@dataclass(frozen=True)
class StudyResult:
    model_version: str
    schema_version: str
    created_at_utc: str
    study_input_sha256: str
    search_domain: Mapping[str, Any]
    confirmatory_estimator: ConfirmatoryEstimatorSpec
    candidates: tuple[CandidateResult, ...]
    large_scale_candidates: tuple[CandidateResult, ...]
    scaling_references: tuple[ScalingReferenceAssessment, ...]
    retained_candidate_ids: tuple[str, ...]
    evaluation_count: int
    evaluation_cap: int
    study_complete: bool
    bounded_outcome: str
    outcome_codes: tuple[str, ...]
    selected_outputs: Mapping[str, Any]
    large_scale_escalation: Mapping[str, Any]
    budget_ledger: Mapping[str, int]
    source_provenance: Mapping[str, Any]
    accepted_measurement_ids: tuple[str, ...]
    accepted_control_ids: tuple[str, ...]
    accepted_human_input_ids: tuple[str, ...]
    accepted_role_ids: tuple[str, ...]
    accepted_table_names: tuple[str, ...]


@dataclass(frozen=True)
class DiagnosticMeasurementRequestV1:
    request_id: str
    schema_version: str
    created_at_utc: str
    canonical_state_hash: str
    prototype_package_sha256: str
    selected_candidate_id: str
    diagnostic_target_pressure_Pa: float
    diagnostic_target_force_N: float
    diagnostic_active_area_m2: float
    candidate_hover_target: Mapping[str, Any]
    confirmatory_estimator: ConfirmatoryEstimatorSpec
    condition_definitions: tuple[FourStateCondition, ...]
    randomization_policy: Mapping[str, Any]
    block_policy: Mapping[str, Any]
    superblock_policy: Mapping[str, Any]
    polarity_identity_registry: tuple[Mapping[str, Any], ...]
    measurement_design_requirements: Mapping[str, Any]
    repeat_count_policy: str
    block_analysis: Mapping[str, Any]
    accepted_measurement_ids: tuple[str, ...]
    accepted_control_ids: tuple[str, ...]
    confirmatory_extension_measurement_ids: tuple[str, ...]
    confirmatory_extension_control_ids: tuple[str, ...]
    institutional_input_ids: tuple[str, ...]
    role_ids: tuple[str, ...]
    expected_table_names: tuple[str, ...]
    measurement_envelopes: Mapping[str, Any]
    input_evidence_map: Mapping[str, Any]
    artifact_classes: tuple[str, ...]
    uncertainty_objectives: Mapping[str, Any]
    outcome_update_rules: Mapping[str, str]
    search_completeness: Mapping[str, Any]
    unresolved_variables: tuple[str, ...]
    threshold_support: ThresholdSupportAssessment | None
    root_set: FixedPointRootSet
    physical_build_state: str = "locked_not_authorized"
    physical_build_authorized: bool = False
    authoritative: bool = False
    production_outcome: str = "real_diagnostic_data_required"


# Public compatibility name used by package/UI consumers; CandidateResult is
# the complete immutable HoverCandidate record in model v1.0.0.
HoverCandidate = CandidateResult
