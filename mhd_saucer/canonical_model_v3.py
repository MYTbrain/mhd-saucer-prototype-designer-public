"""Typed canonical v3 schema skeleton and electrical identity helpers."""

from __future__ import annotations

import math
from dataclasses import dataclass


class CanonicalModelV3Error(ValueError):
    """Raised when canonical fields cannot support a finite identity check."""


def _finite(name: str, value: float) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise CanonicalModelV3Error(f"{name} must be finite")
    return result


def _positive(name: str, value: float) -> float:
    result = _finite(name, value)
    if result <= 0:
        raise CanonicalModelV3Error(f"{name} must be greater than zero")
    return result


def _nonnegative(name: str, value: float) -> float:
    result = _finite(name, value)
    if result < 0:
        raise CanonicalModelV3Error(f"{name} must be nonnegative")
    return result


@dataclass(frozen=True)
class ForceGeometryV3:
    force_area_m2: float
    interaction_thickness_m: float
    interaction_volume_m3: float

    def __post_init__(self) -> None:
        area = _positive("force_area_m2", self.force_area_m2)
        thickness = _positive("interaction_thickness_m", self.interaction_thickness_m)
        volume = _positive("interaction_volume_m3", self.interaction_volume_m3)
        if not math.isclose(volume, area * thickness, rel_tol=1e-9, abs_tol=1e-12):
            raise CanonicalModelV3Error(
                "interaction_volume_m3 must equal force area times interaction thickness"
            )


@dataclass(frozen=True)
class ElectricalGeometryV3:
    current_area_m2: float
    current_path_length_m: float
    electrical_volume_m3: float

    def __post_init__(self) -> None:
        area = _positive("current_area_m2", self.current_area_m2)
        length = _positive("current_path_length_m", self.current_path_length_m)
        volume = _positive("electrical_volume_m3", self.electrical_volume_m3)
        if not math.isclose(volume, area * length, rel_tol=1e-9, abs_tol=1e-12):
            raise CanonicalModelV3Error(
                "electrical_volume_m3 must equal current area times current path length"
            )


@dataclass(frozen=True)
class PhysicalEffectV3:
    conductivity_S_m: float
    magnetic_field_T: float
    orientation_factor: float
    field_overlap_factor: float
    current_closure_effectiveness: float | None
    neutral_momentum_transfer_efficiency: float
    measured_force_transfer_efficiency: float
    pressure_Pa: float
    current_density_A_m2: float
    current_A: float


@dataclass(frozen=True)
class ElectricalBurdenV3:
    bulk_resistance_ohm: float
    bulk_voltage_V: float
    bulk_peak_power_W: float
    terminal_voltage_V: float | None
    terminal_peak_power_W: float | None
    sheath_burden_V: float | None
    electrode_burden_V: float | None
    lead_contact_burden_V: float | None
    ionization_sustainment_power_W: float | None
    auxiliary_power_W: float | None
    pulse_energy_J: float
    average_power_W: float


@dataclass(frozen=True)
class EvidenceStateV3:
    evidence_tier: str
    candidate_state: str
    reason_codes: tuple[str, ...]
    unresolved_fields: tuple[str, ...]


@dataclass(frozen=True)
class CanonicalCandidateV3:
    case_id: str
    force_geometry: ForceGeometryV3
    electrical_geometry: ElectricalGeometryV3
    physical_effect: PhysicalEffectV3
    electrical_burden: ElectricalBurdenV3
    evidence_state: EvidenceStateV3


def bulk_resistance_ohm(
    current_path_length_m: float,
    conductivity_S_m: float,
    current_area_m2: float,
) -> float:
    length = _positive("current_path_length_m", current_path_length_m)
    conductivity = _positive("conductivity_S_m", conductivity_S_m)
    area = _positive("current_area_m2", current_area_m2)
    return length / (conductivity * area)


def total_current_A(current_density_A_m2: float, current_area_m2: float) -> float:
    density = _nonnegative("current_density_A_m2", current_density_A_m2)
    area = _positive("current_area_m2", current_area_m2)
    return density * area


def bulk_voltage_V(current_A: float, resistance_ohm: float) -> float:
    current = _nonnegative("current_A", current_A)
    resistance = _nonnegative("resistance_ohm", resistance_ohm)
    return current * resistance


def bulk_power_W_from_iv(current_A: float, voltage_V: float) -> float:
    current = _nonnegative("current_A", current_A)
    voltage = _nonnegative("voltage_V", voltage_V)
    return current * voltage


def bulk_power_W_from_i2r(current_A: float, resistance_ohm: float) -> float:
    current = _nonnegative("current_A", current_A)
    resistance = _nonnegative("resistance_ohm", resistance_ohm)
    return current * current * resistance


def bulk_power_W_from_current_density(
    current_density_A_m2: float,
    electrical_volume_m3: float,
    conductivity_S_m: float,
) -> float:
    density = _nonnegative("current_density_A_m2", current_density_A_m2)
    volume = _positive("electrical_volume_m3", electrical_volume_m3)
    conductivity = _positive("conductivity_S_m", conductivity_S_m)
    return density * density * volume / conductivity


def force_N(pressure_Pa: float, force_area_m2: float) -> float:
    pressure = _nonnegative("pressure_Pa", pressure_Pa)
    area = _positive("force_area_m2", force_area_m2)
    return pressure * area


def pulse_energy_J(peak_power_W: float, pulse_duration_s: float) -> float:
    power = _nonnegative("peak_power_W", peak_power_W)
    duration = _nonnegative("pulse_duration_s", pulse_duration_s)
    return power * duration


def average_power_W_from_energy(
    pulse_energy_joule: float, repetition_rate_Hz: float
) -> float:
    energy = _nonnegative("pulse_energy_J", pulse_energy_joule)
    rate = _nonnegative("repetition_rate_Hz", repetition_rate_Hz)
    return energy * rate


def average_power_W_from_duty(peak_power_W: float, duty_cycle: float) -> float:
    power = _nonnegative("peak_power_W", peak_power_W)
    duty = _nonnegative("duty_cycle", duty_cycle)
    if duty > 1:
        raise CanonicalModelV3Error("duty_cycle must not exceed one")
    return power * duty
