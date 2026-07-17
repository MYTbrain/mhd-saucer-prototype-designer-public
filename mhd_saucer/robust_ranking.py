"""Interval-aware authoritative candidate evaluation and ranking.

This module adapts the accepted canonical v3 identities and policy fields. It
does not change the imported production state or authorize a physical build.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Iterable, Mapping, Sequence

import pandas as pd

from .authoritative_package import AuthoritativePackage
from .canonical_model_v3 import (
    average_power_W_from_energy,
    bulk_power_W_from_iv,
    bulk_resistance_ohm,
    bulk_voltage_V,
    pulse_energy_J,
    total_current_A,
)
from .scientific_state import ScientificState


DECISION_BOUNDARY_PATH = "authoritative_repo/data/decision/stage1_decision_boundary.csv"
CURRENT_DENSITY_CONTEXT_MAX_A_M2 = 7000.0
MINIMUM_SENSOR_TRANSFER_FRACTION = 0.95

AUTHORITATIVE_STATES = (
    "robustly_supported_diagnostic_candidate",
    "provisional_pilot_candidate",
    "unresolved_requires_real_data",
    "hard_constraint_no_go",
    "sensitivity_only_not_design_guidance",
    "invalid_or_incomplete_candidate",
)

EVIDENCE_TIERS = (
    "direct_measured_stage1",
    "measured_contextual_engineering_bound",
    "modeled_parameter",
    "comparator_benchmark",
    "diagnostic_method",
    "explicit_design_requirement",
    "sensitivity_assumption",
    "unsupported_or_rejected",
)

EVIDENCE_QUALITY = {
    "direct_measured_stage1": 1.0,
    "measured_contextual_engineering_bound": 0.8,
    "modeled_parameter": 0.6,
    "comparator_benchmark": 0.4,
    "diagnostic_method": 0.4,
    "explicit_design_requirement": 0.4,
    "sensitivity_assumption": 0.1,
    "unsupported_or_rejected": 0.0,
}

STATE_PRIORITY = {
    "robustly_supported_diagnostic_candidate": 5,
    "provisional_pilot_candidate": 4,
    "unresolved_requires_real_data": 3,
    "sensitivity_only_not_design_guidance": 2,
    "hard_constraint_no_go": 1,
    "invalid_or_incomplete_candidate": 0,
}

CRITICAL_UNRESOLVED_PREFIXES = (
    "conductivity",
    "current_closure",
    "terminal",
    "sheath",
    "electrode",
    "lead_contact",
    "ionization",
    "auxiliary",
    "sensor",
    "pilot",
    "artifact",
    "signal_confidence",
    "practical_margin",
    "lineage",
)


class RobustRankingError(RuntimeError):
    """Raised when authoritative evaluation cannot proceed safely."""


@dataclass(frozen=True)
class NumericInterval:
    low: float | None
    high: float | None

    @classmethod
    def unresolved(cls) -> "NumericInterval":
        return cls(None, None)

    @classmethod
    def point(cls, value: float | None) -> "NumericInterval":
        return cls(value, value)

    @property
    def resolved(self) -> bool:
        return self.low is not None and self.high is not None

    def validation_error(
        self,
        *,
        positive: bool = False,
        fraction: bool = False,
    ) -> str | None:
        if not self.resolved:
            return None
        low = float(self.low)
        high = float(self.high)
        if not math.isfinite(low) or not math.isfinite(high):
            return "nonfinite"
        if low > high:
            return "reversed"
        if positive and low <= 0:
            return "nonpositive"
        if not positive and low < 0:
            return "negative"
        if fraction and high > 1:
            return "above_one"
        return None


@dataclass(frozen=True)
class AuthoritativeCandidateInput:
    candidate_id: str
    target_pressure_Pa: float | None
    force_area_m2: float | None
    current_area_m2: float | None
    current_path_length_m: float | None
    interaction_thickness_m: float | None
    magnetic_field_T: float | None
    conductivity_S_m: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    current_closure_effectiveness: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    terminal_voltage_V: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    terminal_peak_power_W: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    sheath_burden_V: NumericInterval = field(default_factory=NumericInterval.unresolved)
    electrode_burden_V: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    lead_contact_burden_V: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    ionization_sustainment_power_W: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    auxiliary_power_W: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    sensor_transfer_fraction: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    artifact_uncertainty_N: NumericInterval = field(
        default_factory=NumericInterval.unresolved
    )
    orientation_factor: float | None = None
    field_overlap_factor: float | None = None
    neutral_momentum_transfer_efficiency: float | None = None
    measured_force_transfer_efficiency: float | None = None
    pulse_duration_s: float | None = None
    repetition_rate_Hz: float | None = None
    pilot_noise_N: float | None = None
    signal_lower_confidence_bound_N: float | None = None
    practical_margin_N: float | None = None
    evidence_tier: str = "unsupported_or_rejected"
    sensitivity_only: bool = False
    lineage_complete: bool = False
    source_lineage_ids: tuple[str, ...] = ()
    assumption_lineage_ids: tuple[str, ...] = ()
    unresolved_fields: tuple[str, ...] = ()
    reason_codes: tuple[str, ...] = ()
    hard_constraint_failures: tuple[str, ...] = ()
    source_candidate_state: str | None = None
    source_mode: str = "canonical_v3"
    imported_supports_above_checkout: bool = False
    physical_build_state: str = "locked_not_authorized"
    physical_build_authorized: bool = False


@dataclass(frozen=True)
class BurdenScenario:
    scenario: str
    coupling: float | None
    current_density_A_m2: float | None
    current_A: float | None
    bulk_resistance_ohm: float | None
    bulk_voltage_V: float | None
    bulk_peak_power_W: float | None
    terminal_voltage_V: float | None
    terminal_peak_power_W: float | None
    system_peak_power_W: float | None
    pulse_energy_J: float | None
    average_power_W: float | None


@dataclass(frozen=True)
class RankingComponents:
    performance_score: float
    worst_traceable_power_score: float
    evidence_quality_score: float
    unresolved_burden_penalty: float
    diagnostic_information_gain_score: float
    artifact_risk_penalty: float
    total_score: float


@dataclass(frozen=True)
class AuthoritativeCandidateEvaluation:
    candidate_id: str
    target_pressure_Pa: float | None
    force_area_m2: float | None
    current_area_m2: float | None
    current_path_length_m: float | None
    interaction_thickness_m: float | None
    candidate_state: str
    evidence_tier: str
    reason_codes: tuple[str, ...]
    unresolved_fields: tuple[str, ...]
    lower_burden: BurdenScenario
    higher_burden: BurdenScenario
    checkout_status: str
    physical_build_state: str
    physical_build_authorized: bool
    source_candidate_state: str | None
    source_mode: str
    rank_eligible: bool
    ranking: RankingComponents

    def as_columns(self) -> dict[str, object]:
        return {
            "authoritative_candidate_id": self.candidate_id,
            "authoritative_target_pressure_Pa": self.target_pressure_Pa,
            "authoritative_force_area_m2": self.force_area_m2,
            "authoritative_current_area_m2": self.current_area_m2,
            "authoritative_current_path_length_m": self.current_path_length_m,
            "authoritative_interaction_thickness_m": self.interaction_thickness_m,
            "authoritative_interaction_volume_m3": (
                None
                if self.force_area_m2 is None or self.interaction_thickness_m is None
                else self.force_area_m2 * self.interaction_thickness_m
            ),
            "authoritative_electrical_volume_m3": (
                None
                if self.current_area_m2 is None or self.current_path_length_m is None
                else self.current_area_m2 * self.current_path_length_m
            ),
            "authoritative_candidate_state": self.candidate_state,
            "authoritative_evidence_tier": self.evidence_tier,
            "authoritative_reason_codes": ";".join(self.reason_codes),
            "authoritative_unresolved_fields": ";".join(self.unresolved_fields),
            "authoritative_checkout_status": self.checkout_status,
            "authoritative_current_density_low_A_m2": self.lower_burden.current_density_A_m2,
            "authoritative_current_density_high_A_m2": self.higher_burden.current_density_A_m2,
            "authoritative_terminal_voltage_low_V": self.lower_burden.terminal_voltage_V,
            "authoritative_terminal_voltage_high_V": self.higher_burden.terminal_voltage_V,
            "authoritative_bulk_power_low_W": self.lower_burden.bulk_peak_power_W,
            "authoritative_bulk_power_high_W": self.higher_burden.bulk_peak_power_W,
            "authoritative_terminal_power_low_W": self.lower_burden.terminal_peak_power_W,
            "authoritative_terminal_power_high_W": self.higher_burden.terminal_peak_power_W,
            "authoritative_system_power_low_W": self.lower_burden.system_peak_power_W,
            "authoritative_system_power_high_W": self.higher_burden.system_peak_power_W,
            "authoritative_pulse_energy_low_J": self.lower_burden.pulse_energy_J,
            "authoritative_pulse_energy_high_J": self.higher_burden.pulse_energy_J,
            "authoritative_average_power_low_W": self.lower_burden.average_power_W,
            "authoritative_average_power_high_W": self.higher_burden.average_power_W,
            "authoritative_performance_score": self.ranking.performance_score,
            "authoritative_worst_power_score": self.ranking.worst_traceable_power_score,
            "authoritative_evidence_quality_score": self.ranking.evidence_quality_score,
            "authoritative_unresolved_penalty": self.ranking.unresolved_burden_penalty,
            "authoritative_information_gain_score": self.ranking.diagnostic_information_gain_score,
            "authoritative_artifact_risk_penalty": self.ranking.artifact_risk_penalty,
            "authoritative_robust_score": self.ranking.total_score,
            "authoritative_rank_eligible": self.rank_eligible,
            "authoritative_physical_build_state": self.physical_build_state,
            "authoritative_build_authorized": self.physical_build_authorized,
            "authoritative_source_mode": self.source_mode,
            "authoritative_source_candidate_state": self.source_candidate_state,
        }


def _finite_positive(value: float | None) -> bool:
    return value is not None and math.isfinite(float(value)) and float(value) > 0


def _finite_nonnegative(value: float | None) -> bool:
    return value is not None and math.isfinite(float(value)) and float(value) >= 0


def _factor_valid(value: float | None) -> bool:
    return _finite_positive(value) and float(value) <= 1


def _interval_from_row(
    row: Mapping[str, object], low_field: str, high_field: str
) -> NumericInterval:
    return NumericInterval(_number(row.get(low_field)), _number(row.get(high_field)))


def _number(value: object) -> float | None:
    if value in {None, ""}:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _truth(value: object) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def _split(value: object) -> tuple[str, ...]:
    if value in {None, ""}:
        return ()
    return tuple(
        sorted({part.strip() for part in str(value).split(";") if part.strip()})
    )


def _sum_intervals(*intervals: NumericInterval) -> NumericInterval:
    if not all(interval.resolved for interval in intervals):
        return NumericInterval.unresolved()
    return NumericInterval(
        sum(float(interval.low) for interval in intervals),
        sum(float(interval.high) for interval in intervals),
    )


def candidate_from_boundary_row(
    row: Mapping[str, object],
) -> AuthoritativeCandidateInput:
    lead_contact = _sum_intervals(
        _interval_from_row(
            row, "lead_voltage_allowance_low_v", "lead_voltage_allowance_high_v"
        ),
        _interval_from_row(
            row,
            "contact_voltage_allowance_low_v",
            "contact_voltage_allowance_high_v",
        ),
    )
    artifact_high = _number(row.get("artifact_upper_confidence_bound_n"))
    artifact_low = _number(row.get("artifact_estimate_n"))
    artifact = NumericInterval(
        None if artifact_low is None else abs(artifact_low),
        artifact_high,
    )
    sensor_transfer = _number(row.get("sensor_transfer_fraction"))
    source_ids = _split(row.get("source_lineage_ids"))
    assumption_ids = _split(row.get("assumption_lineage_ids"))
    lineage_complete = (
        _truth(row.get("all_decision_inputs_traceable"))
        and not _split(row.get("missing_lineage_fields"))
        and bool(source_ids or assumption_ids)
    )
    return AuthoritativeCandidateInput(
        candidate_id=str(row.get("case_id") or "unknown"),
        target_pressure_Pa=_number(row.get("target_pressure_Pa")),
        force_area_m2=_number(row.get("force_area_m2")),
        current_area_m2=_number(row.get("current_area_m2")),
        current_path_length_m=_number(row.get("current_path_length_m")),
        interaction_thickness_m=_number(row.get("interaction_thickness_m")),
        magnetic_field_T=_number(row.get("magnetic_field_T")),
        conductivity_S_m=_interval_from_row(
            row, "conductivity_low_s_m", "conductivity_high_s_m"
        ),
        current_closure_effectiveness=_interval_from_row(
            row,
            "current_closure_effectiveness_low",
            "current_closure_effectiveness_high",
        ),
        terminal_voltage_V=_interval_from_row(
            row, "terminal_voltage_low_burden_v", "terminal_voltage_high_burden_v"
        ),
        terminal_peak_power_W=_interval_from_row(
            row,
            "terminal_peak_power_low_burden_w",
            "terminal_peak_power_high_burden_w",
        ),
        sheath_burden_V=_interval_from_row(
            row,
            "sheath_voltage_allowance_low_v",
            "sheath_voltage_allowance_high_v",
        ),
        electrode_burden_V=_interval_from_row(
            row,
            "electrode_voltage_allowance_low_v",
            "electrode_voltage_allowance_high_v",
        ),
        lead_contact_burden_V=lead_contact,
        ionization_sustainment_power_W=_interval_from_row(
            row,
            "ionization_sustainment_power_low_w",
            "ionization_sustainment_power_high_w",
        ),
        auxiliary_power_W=_interval_from_row(
            row, "auxiliary_power_low_w", "auxiliary_power_high_w"
        ),
        sensor_transfer_fraction=NumericInterval.point(sensor_transfer),
        artifact_uncertainty_N=artifact,
        orientation_factor=_number(row.get("orientation_factor")),
        field_overlap_factor=_number(row.get("field_overlap_factor")),
        neutral_momentum_transfer_efficiency=_number(
            row.get("neutral_momentum_transfer_efficiency")
        ),
        measured_force_transfer_efficiency=_number(
            row.get("measured_force_transfer_efficiency")
        ),
        pulse_duration_s=_number(row.get("pulse_duration_s")),
        repetition_rate_Hz=_number(row.get("repetition_rate_Hz")),
        pilot_noise_N=_number(row.get("pilot_sigma_N")),
        signal_lower_confidence_bound_N=_number(
            row.get("signal_lower_confidence_bound_N")
        ),
        practical_margin_N=_number(row.get("practical_margin_N")),
        evidence_tier=str(row.get("evidence_tier") or "unsupported_or_rejected"),
        sensitivity_only=_truth(row.get("sensitivity_only")),
        lineage_complete=lineage_complete,
        source_lineage_ids=source_ids,
        assumption_lineage_ids=assumption_ids,
        unresolved_fields=_split(row.get("unresolved_fields")),
        reason_codes=_split(row.get("reason_codes")),
        hard_constraint_failures=_split(row.get("hard_fails")),
        source_candidate_state=str(row.get("row_state") or "") or None,
        physical_build_state=str(
            row.get("physical_build_state") or "locked_not_authorized"
        ),
        physical_build_authorized=_truth(row.get("physical_build_authorized")),
    )


def _scenario(
    candidate: AuthoritativeCandidateInput,
    *,
    lower_burden: bool,
) -> BurdenScenario:
    scenario_name = "lower_burden" if lower_burden else "higher_burden"
    conductivity = (
        candidate.conductivity_S_m.high
        if lower_burden
        else candidate.conductivity_S_m.low
    )
    closure = (
        candidate.current_closure_effectiveness.high
        if lower_burden
        else candidate.current_closure_effectiveness.low
    )
    required = (
        candidate.target_pressure_Pa,
        candidate.force_area_m2,
        candidate.current_area_m2,
        candidate.current_path_length_m,
        candidate.interaction_thickness_m,
        candidate.magnetic_field_T,
        candidate.orientation_factor,
        candidate.field_overlap_factor,
        candidate.neutral_momentum_transfer_efficiency,
        candidate.measured_force_transfer_efficiency,
        conductivity,
        closure,
    )
    if any(value is None for value in required):
        return BurdenScenario(scenario_name, *(None,) * 11)

    positive_values = required[:6] + required[10:]
    factor_values = required[6:10]
    if not all(_finite_positive(float(value)) for value in positive_values) or not all(
        _factor_valid(float(value)) for value in factor_values
    ):
        return BurdenScenario(scenario_name, *(None,) * 11)

    coupling = (
        float(candidate.orientation_factor)
        * float(candidate.field_overlap_factor)
        * float(closure)
        * float(candidate.neutral_momentum_transfer_efficiency)
        * float(candidate.measured_force_transfer_efficiency)
    )
    if coupling <= 0:
        return BurdenScenario(scenario_name, coupling, *(None,) * 10)
    current_density = float(candidate.target_pressure_Pa) / (
        float(candidate.magnetic_field_T)
        * float(candidate.interaction_thickness_m)
        * coupling
    )
    current = total_current_A(current_density, float(candidate.current_area_m2))
    resistance = bulk_resistance_ohm(
        float(candidate.current_path_length_m),
        float(conductivity),
        float(candidate.current_area_m2),
    )
    bulk_voltage = bulk_voltage_V(current, resistance)
    bulk_power = bulk_power_W_from_iv(current, bulk_voltage)

    burden_values = (
        candidate.sheath_burden_V.low
        if lower_burden
        else candidate.sheath_burden_V.high,
        candidate.electrode_burden_V.low
        if lower_burden
        else candidate.electrode_burden_V.high,
        candidate.lead_contact_burden_V.low
        if lower_burden
        else candidate.lead_contact_burden_V.high,
    )
    terminal_explicit = (
        candidate.terminal_voltage_V.low
        if lower_burden
        else candidate.terminal_voltage_V.high
    )
    terminal_voltage = None
    if terminal_explicit is not None:
        terminal_voltage = float(terminal_explicit)
    elif all(value is not None for value in burden_values):
        terminal_voltage = bulk_voltage + sum(float(value) for value in burden_values)

    terminal_power_explicit = (
        candidate.terminal_peak_power_W.low
        if lower_burden
        else candidate.terminal_peak_power_W.high
    )
    terminal_power = None
    if terminal_power_explicit is not None:
        terminal_power = float(terminal_power_explicit)
    elif terminal_voltage is not None:
        terminal_power = current * terminal_voltage

    ionization = (
        candidate.ionization_sustainment_power_W.low
        if lower_burden
        else candidate.ionization_sustainment_power_W.high
    )
    auxiliary = (
        candidate.auxiliary_power_W.low
        if lower_burden
        else candidate.auxiliary_power_W.high
    )
    system_peak = None
    pulse_energy = None
    average_power = None
    if terminal_power is not None and ionization is not None and auxiliary is not None:
        system_peak = terminal_power + float(ionization) + float(auxiliary)
        if (
            candidate.pulse_duration_s is not None
            and candidate.repetition_rate_Hz is not None
        ):
            pulse_energy = pulse_energy_J(
                terminal_power + float(ionization), float(candidate.pulse_duration_s)
            )
            average_power = average_power_W_from_energy(
                pulse_energy, float(candidate.repetition_rate_Hz)
            ) + float(auxiliary)

    return BurdenScenario(
        scenario=scenario_name,
        coupling=coupling,
        current_density_A_m2=current_density,
        current_A=current,
        bulk_resistance_ohm=resistance,
        bulk_voltage_V=bulk_voltage,
        bulk_peak_power_W=bulk_power,
        terminal_voltage_V=terminal_voltage,
        terminal_peak_power_W=terminal_power,
        system_peak_power_W=system_peak,
        pulse_energy_J=pulse_energy,
        average_power_W=average_power,
    )


def _ranking_components(
    candidate: AuthoritativeCandidateInput,
    state: str,
    unresolved_fields: Sequence[str],
    lower: BurdenScenario,
    higher: BurdenScenario,
) -> RankingComponents:
    performance = 1.0 if candidate.target_pressure_Pa == 20.0 else 0.4
    if candidate.target_pressure_Pa is not None and candidate.target_pressure_Pa < 20.0:
        performance = max(0.2, candidate.target_pressure_Pa / 20.0)
    high_power = higher.system_peak_power_W
    power_score = (
        0.0
        if high_power is None or high_power < 0
        else 1.0 / (1.0 + math.log10(1.0 + high_power))
    )
    evidence = EVIDENCE_QUALITY.get(candidate.evidence_tier, 0.0)
    unresolved_penalty = min(1.0, len(unresolved_fields) / 10.0)
    information_gain = min(1.0, len(unresolved_fields) / 8.0)
    artifact_high = candidate.artifact_uncertainty_N.high
    signal = candidate.signal_lower_confidence_bound_N
    artifact_penalty = (
        1.0
        if artifact_high is None or signal in {None, 0.0}
        else min(1.0, float(artifact_high) / max(float(signal), 1e-12))
    )
    state_base = STATE_PRIORITY[state] * 20.0
    total = (
        state_base
        + 10.0 * performance
        + 15.0 * power_score
        + 15.0 * evidence
        + 5.0 * information_gain
        - 20.0 * unresolved_penalty
        - 10.0 * artifact_penalty
    )
    return RankingComponents(
        performance_score=performance,
        worst_traceable_power_score=power_score,
        evidence_quality_score=evidence,
        unresolved_burden_penalty=unresolved_penalty,
        diagnostic_information_gain_score=information_gain,
        artifact_risk_penalty=artifact_penalty,
        total_score=total,
    )


def evaluate_authoritative_candidate(
    candidate: AuthoritativeCandidateInput,
    scientific_state: ScientificState,
) -> AuthoritativeCandidateEvaluation:
    """Classify one candidate without relaxing any imported state gate."""

    if scientific_state.physical_build_state != "locked_not_authorized":
        raise RobustRankingError("Imported physical-build lock is not intact")
    if scientific_state.physical_build_authorized:
        raise RobustRankingError(
            "Imported state unexpectedly authorizes a physical build"
        )
    if scientific_state.confirmatory_boundary_pressure_Pa is not None:
        raise RobustRankingError("Confirmatory boundary must remain unresolved/null")

    reasons = set(candidate.reason_codes)
    unresolved = set(candidate.unresolved_fields)
    invalid: list[str] = []
    hard_fails = set(candidate.hard_constraint_failures)

    fundamentals = {
        "TARGET_PRESSURE_INVALID": candidate.target_pressure_Pa,
        "FORCE_AREA_INVALID": candidate.force_area_m2,
        "CURRENT_AREA_INVALID": candidate.current_area_m2,
        "CURRENT_PATH_INVALID": candidate.current_path_length_m,
        "INTERACTION_THICKNESS_INVALID": candidate.interaction_thickness_m,
        "MAGNETIC_FIELD_INVALID": candidate.magnetic_field_T,
    }
    invalid.extend(
        code for code, value in fundamentals.items() if not _finite_positive(value)
    )
    factors = {
        "ORIENTATION_FACTOR_INVALID": candidate.orientation_factor,
        "FIELD_OVERLAP_FACTOR_INVALID": candidate.field_overlap_factor,
        "NEUTRAL_TRANSFER_INVALID": candidate.neutral_momentum_transfer_efficiency,
        "MEASURED_FORCE_TRANSFER_INVALID": candidate.measured_force_transfer_efficiency,
    }
    invalid.extend(code for code, value in factors.items() if not _factor_valid(value))
    if not _finite_positive(candidate.pulse_duration_s):
        invalid.append("PULSE_DURATION_INVALID")
    if not _finite_nonnegative(candidate.repetition_rate_Hz):
        invalid.append("REPETITION_RATE_INVALID")
    elif (
        candidate.pulse_duration_s is not None
        and float(candidate.pulse_duration_s) * float(candidate.repetition_rate_Hz) > 1
    ):
        invalid.append("PULSE_SCHEDULE_INVALID")

    interval_rules = {
        "CONDUCTIVITY_INTERVAL": (candidate.conductivity_S_m, True, False),
        "CURRENT_CLOSURE_INTERVAL": (
            candidate.current_closure_effectiveness,
            True,
            True,
        ),
        "SHEATH_BURDEN_INTERVAL": (candidate.sheath_burden_V, False, False),
        "ELECTRODE_BURDEN_INTERVAL": (
            candidate.electrode_burden_V,
            False,
            False,
        ),
        "LEAD_CONTACT_BURDEN_INTERVAL": (
            candidate.lead_contact_burden_V,
            False,
            False,
        ),
        "IONIZATION_SUSTAINMENT_INTERVAL": (
            candidate.ionization_sustainment_power_W,
            False,
            False,
        ),
        "AUXILIARY_POWER_INTERVAL": (candidate.auxiliary_power_W, False, False),
        "SENSOR_TRANSFER_INTERVAL": (
            candidate.sensor_transfer_fraction,
            False,
            True,
        ),
        "ARTIFACT_UNCERTAINTY_INTERVAL": (
            candidate.artifact_uncertainty_N,
            False,
            False,
        ),
    }
    for label, (interval, positive, fraction) in interval_rules.items():
        if not interval.resolved:
            unresolved.add(f"{label}_UNRESOLVED")
        else:
            error = interval.validation_error(positive=positive, fraction=fraction)
            if error:
                invalid.append(f"{label}_{error.upper()}")

    if not candidate.terminal_voltage_V.resolved and not all(
        interval.resolved
        for interval in (
            candidate.sheath_burden_V,
            candidate.electrode_burden_V,
            candidate.lead_contact_burden_V,
        )
    ):
        unresolved.add("TERMINAL_VOLTAGE_INTERVAL_UNRESOLVED")
    elif candidate.terminal_voltage_V.resolved:
        error = candidate.terminal_voltage_V.validation_error()
        if error:
            invalid.append(f"TERMINAL_VOLTAGE_INTERVAL_{error.upper()}")

    if candidate.terminal_peak_power_W.resolved:
        error = candidate.terminal_peak_power_W.validation_error()
        if error:
            invalid.append(f"TERMINAL_POWER_INTERVAL_{error.upper()}")

    if not _finite_nonnegative(candidate.pilot_noise_N):
        unresolved.add("PILOT_NOISE_UNRESOLVED")
    if not _finite_nonnegative(candidate.signal_lower_confidence_bound_N):
        unresolved.add("SIGNAL_CONFIDENCE_BOUND_UNRESOLVED")
    if not _finite_nonnegative(candidate.practical_margin_N):
        unresolved.add("PRACTICAL_MARGIN_UNRESOLVED")
    if not candidate.lineage_complete:
        unresolved.add("LINEAGE_INCOMPLETE")
    if not candidate.source_lineage_ids and not candidate.assumption_lineage_ids:
        unresolved.add("LINEAGE_IDS_MISSING")

    if candidate.physical_build_state != scientific_state.physical_build_state:
        invalid.append("PHYSICAL_BUILD_STATE_CONFLICT")
    if candidate.physical_build_authorized:
        invalid.append("PHYSICAL_BUILD_AUTHORIZATION_CONFLICT")
    if candidate.evidence_tier not in EVIDENCE_TIERS:
        invalid.append("EVIDENCE_TIER_UNKNOWN")

    lower = _scenario(candidate, lower_burden=True)
    higher = _scenario(candidate, lower_burden=False)
    if (
        lower.current_density_A_m2 is not None
        and lower.current_density_A_m2 > CURRENT_DENSITY_CONTEXT_MAX_A_M2
    ):
        unresolved.add("REQUIRED_CURRENT_EXCEEDS_CONTEXTUAL_RANGE")
    if higher.current_density_A_m2 is None:
        unresolved.add("CURRENT_DENSITY_HIGH_BURDEN_UNRESOLVED")
    elif higher.current_density_A_m2 > CURRENT_DENSITY_CONTEXT_MAX_A_M2:
        unresolved.add("CURRENT_DENSITY_INTERVAL_EXCEEDS_CONTEXT")

    if candidate.sensor_transfer_fraction.resolved:
        sensor_low = float(candidate.sensor_transfer_fraction.low)
        sensor_high = float(candidate.sensor_transfer_fraction.high)
        if sensor_high < MINIMUM_SENSOR_TRANSFER_FRACTION:
            hard_fails.add("SENSOR_TRANSFER_METHOD_NO_GO")
        elif sensor_low < MINIMUM_SENSOR_TRANSFER_FRACTION:
            unresolved.add("SENSOR_TRANSFER_INTERVAL_CROSSES_REQUIREMENT")

    if (
        candidate.artifact_uncertainty_N.high is not None
        and candidate.signal_lower_confidence_bound_N is not None
        and candidate.practical_margin_N is not None
        and float(candidate.signal_lower_confidence_bound_N)
        <= float(candidate.artifact_uncertainty_N.high)
        + float(candidate.practical_margin_N)
    ):
        unresolved.add("ARTIFACT_BOUND_NOT_SEPARATED_FROM_SIGNAL")

    target = candidate.target_pressure_Pa
    area = candidate.force_area_m2
    if (
        target == scientific_state.provisional_checkout_pressure_Pa
        and area is not None
        and (
            scientific_state.provisional_checkout_area_min_m2
            <= float(area)
            <= scientific_state.provisional_checkout_area_max_m2
        )
    ):
        checkout_status = "at_provisional_20_pa_checkout"
    elif (
        target is not None
        and target > scientific_state.provisional_checkout_pressure_Pa
    ):
        checkout_status = "above_provisional_checkout_exploratory"
        if not candidate.imported_supports_above_checkout:
            unresolved.add("ABOVE_PROVISIONAL_CHECKOUT_UNRESOLVED")
    else:
        checkout_status = "outside_provisional_checkout_surface"
    if area is not None and area < scientific_state.provisional_checkout_area_min_m2:
        unresolved.add("OUTSIDE_LARGE_AREA_SCOPE")

    sensitivity = (
        candidate.sensitivity_only
        or candidate.evidence_tier == "sensitivity_assumption"
    )
    if invalid:
        state = "invalid_or_incomplete_candidate"
        reasons.add("INVALID_OR_INCOMPLETE_CANONICAL_INPUT")
        unresolved.update(invalid)
    elif candidate.evidence_tier == "unsupported_or_rejected":
        state = "hard_constraint_no_go"
        reasons.add("EVIDENCE_UNSUPPORTED_OR_REJECTED")
    elif sensitivity:
        state = "sensitivity_only_not_design_guidance"
        reasons.add("SENSITIVITY_ONLY_EVIDENCE_EXCLUDED")
    elif hard_fails:
        state = "hard_constraint_no_go"
        reasons.add("LINEAGED_HARD_CONSTRAINT_FAILED")
        unresolved.update(hard_fails)
    elif unresolved:
        state = "unresolved_requires_real_data"
        reasons.add("CRITICAL_BURDEN_OR_EVIDENCE_UNRESOLVED")
    elif candidate.evidence_tier == "direct_measured_stage1":
        state = "robustly_supported_diagnostic_candidate"
        reasons.add("DIRECT_MEASURED_INTERVALS_ROBUST_FOR_DIAGNOSTIC_REVIEW")
    else:
        state = "provisional_pilot_candidate"
        reasons.add("TRACEABLE_INTERVALS_REQUIRE_PILOT_CONFIRMATION")
        if candidate.evidence_tier in {
            "comparator_benchmark",
            "diagnostic_method",
            "explicit_design_requirement",
        }:
            reasons.add("NON_PERFORMANCE_EVIDENCE_TIER")

    critical_unresolved = any(
        item.lower().startswith(CRITICAL_UNRESOLVED_PREFIXES) for item in unresolved
    )
    rank_eligible = (
        state
        in {
            "robustly_supported_diagnostic_candidate",
            "provisional_pilot_candidate",
        }
        and not critical_unresolved
        and candidate.evidence_tier
        in {
            "direct_measured_stage1",
            "measured_contextual_engineering_bound",
            "modeled_parameter",
        }
    )
    ranking = _ranking_components(candidate, state, tuple(unresolved), lower, higher)
    return AuthoritativeCandidateEvaluation(
        candidate_id=candidate.candidate_id,
        target_pressure_Pa=candidate.target_pressure_Pa,
        force_area_m2=candidate.force_area_m2,
        current_area_m2=candidate.current_area_m2,
        current_path_length_m=candidate.current_path_length_m,
        interaction_thickness_m=candidate.interaction_thickness_m,
        candidate_state=state,
        evidence_tier=candidate.evidence_tier,
        reason_codes=tuple(sorted(reasons)),
        unresolved_fields=tuple(sorted(unresolved)),
        lower_burden=lower,
        higher_burden=higher,
        checkout_status=checkout_status,
        physical_build_state=scientific_state.physical_build_state,
        physical_build_authorized=False,
        source_candidate_state=candidate.source_candidate_state,
        source_mode=candidate.source_mode,
        rank_eligible=rank_eligible,
        ranking=ranking,
    )


def rank_authoritative_evaluations(
    evaluations: Iterable[AuthoritativeCandidateEvaluation],
) -> tuple[AuthoritativeCandidateEvaluation, ...]:
    return tuple(
        sorted(
            evaluations,
            key=lambda item: (
                item.rank_eligible,
                STATE_PRIORITY[item.candidate_state],
                item.ranking.total_score,
                item.candidate_id,
            ),
            reverse=True,
        )
    )


def load_canonical_boundary_evaluations(
    package: AuthoritativePackage,
    scientific_state: ScientificState,
) -> tuple[AuthoritativeCandidateEvaluation, ...]:
    rows = package.read_csv(DECISION_BOUNDARY_PATH)
    evaluations = (
        evaluate_authoritative_candidate(
            candidate_from_boundary_row(row), scientific_state
        )
        for row in rows
    )
    return rank_authoritative_evaluations(evaluations)


def legacy_candidate_evaluation(
    candidate_id: str,
    scientific_state: ScientificState,
) -> AuthoritativeCandidateEvaluation:
    candidate = AuthoritativeCandidateInput(
        candidate_id=candidate_id,
        target_pressure_Pa=20.0,
        force_area_m2=0.05,
        current_area_m2=0.05,
        current_path_length_m=0.05,
        interaction_thickness_m=0.02,
        magnetic_field_T=1.0,
        orientation_factor=1.0,
        field_overlap_factor=1.0,
        neutral_momentum_transfer_efficiency=1.0,
        measured_force_transfer_efficiency=1.0,
        pulse_duration_s=0.01,
        repetition_rate_Hz=1.0,
        evidence_tier="sensitivity_assumption",
        sensitivity_only=True,
        unresolved_fields=(
            "LEGACY_POINT_MODEL_NOT_AUTHORITATIVE",
            "CANONICAL_FORCE_GEOMETRY_MISSING",
            "CANONICAL_CURRENT_GEOMETRY_MISSING",
            "CANONICAL_BURDEN_INTERVALS_MISSING",
        ),
        reason_codes=("LEGACY_RANKING_QUARANTINED",),
        source_mode="legacy_idealized_exploratory",
    )
    evaluation = evaluate_authoritative_candidate(candidate, scientific_state)
    return replace(
        evaluation,
        target_pressure_Pa=None,
        force_area_m2=None,
        current_area_m2=None,
        current_path_length_m=None,
        interaction_thickness_m=None,
        checkout_status="not_applicable_to_legacy_source",
    )


def add_authoritative_columns(
    candidates: pd.DataFrame,
    package: AuthoritativePackage,
    scientific_state: ScientificState,
) -> pd.DataFrame:
    """Annotate rows without allowing legacy point ranking to set v3 state."""

    if candidates.empty:
        result = candidates.copy()
        for column in AuthoritativeCandidateEvaluation(
            candidate_id="empty",
            target_pressure_Pa=None,
            force_area_m2=None,
            current_area_m2=None,
            current_path_length_m=None,
            interaction_thickness_m=None,
            candidate_state="invalid_or_incomplete_candidate",
            evidence_tier="unsupported_or_rejected",
            reason_codes=(),
            unresolved_fields=(),
            lower_burden=BurdenScenario("lower_burden", *(None,) * 11),
            higher_burden=BurdenScenario("higher_burden", *(None,) * 11),
            checkout_status="outside_provisional_checkout_surface",
            physical_build_state=scientific_state.physical_build_state,
            physical_build_authorized=False,
            source_candidate_state=None,
            source_mode="empty",
            rank_eligible=False,
            ranking=RankingComponents(*(0.0,) * 7),
        ).as_columns():
            result[column] = pd.Series(dtype="object")
        result["authoritative_rank"] = pd.Series(dtype="Int64")
        return result

    boundary = {row["case_id"]: row for row in package.read_csv(DECISION_BOUNDARY_PATH)}
    result = candidates.copy()
    evaluations: list[AuthoritativeCandidateEvaluation] = []
    for index, row in result.iterrows():
        canonical_id = row.get("canonical_case_id") or row.get("case_id")
        if canonical_id in boundary:
            evaluation = evaluate_authoritative_candidate(
                candidate_from_boundary_row(boundary[str(canonical_id)]),
                scientific_state,
            )
        else:
            candidate_id = str(row.get("design_id") or canonical_id or index)
            evaluation = legacy_candidate_evaluation(candidate_id, scientific_state)
        evaluations.append(evaluation)

    columns = pd.DataFrame(
        [evaluation.as_columns() for evaluation in evaluations],
        index=result.index,
    )
    for column in columns:
        result[column] = columns[column]

    ranked_ids = {
        evaluation.candidate_id: rank
        for rank, evaluation in enumerate(
            (
                evaluation
                for evaluation in rank_authoritative_evaluations(evaluations)
                if evaluation.rank_eligible
            ),
            start=1,
        )
    }
    result["authoritative_rank"] = pd.array(
        [ranked_ids.get(evaluation.candidate_id) for evaluation in evaluations],
        dtype="Int64",
    )
    return result
