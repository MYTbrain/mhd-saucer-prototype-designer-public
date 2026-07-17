"""Unclipped hover-closure force, electrical, and threshold identities."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .types import CouplingMode, ThresholdSupportAssessment


class HoverClosurePhysicsError(ValueError):
    """Raised when a closure input cannot support a physical identity."""


def _finite(name: str, value: float) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise HoverClosurePhysicsError(f"{name} must be finite")
    return result


def _positive(name: str, value: float) -> float:
    result = _finite(name, value)
    if result <= 0.0:
        raise HoverClosurePhysicsError(f"{name} must be positive")
    return result


def _factor(name: str, value: float) -> float:
    result = _finite(name, value)
    if not 0.0 <= result <= 1.0:
        raise HoverClosurePhysicsError(f"{name} must be in [0, 1]")
    return result


def _required(name: str, value: float | None) -> float:
    """Narrow an optional coupling field after its mode invariant is checked."""

    if value is None:
        raise HoverClosurePhysicsError(f"{name} is required for this coupling mode")
    return value


@dataclass(frozen=True)
class CouplingSpec:
    mode: CouplingMode
    theta_rad: float | None = None
    field_overlap: float | None = None
    current_closure: float | None = None
    neutral_transfer: float | None = None
    external_force_transfer: float | None = None
    eta_total: float | None = None

    def __post_init__(self) -> None:
        factorized_values = (
            self.theta_rad,
            self.field_overlap,
            self.current_closure,
            self.neutral_transfer,
            self.external_force_transfer,
        )
        if self.mode is CouplingMode.FACTORIZED:
            if self.eta_total is not None or any(
                value is None for value in factorized_values
            ):
                raise HoverClosurePhysicsError("COUPLING_MODE_CONFLICT")
            theta = _finite("theta_rad", _required("theta_rad", self.theta_rad))
            if not 0.0 <= theta <= math.pi:
                raise HoverClosurePhysicsError("theta_rad must be in [0, pi]")
            _factor("field_overlap", _required("field_overlap", self.field_overlap))
            _factor(
                "current_closure", _required("current_closure", self.current_closure)
            )
            _factor(
                "neutral_transfer", _required("neutral_transfer", self.neutral_transfer)
            )
            _factor(
                "external_force_transfer",
                _required("external_force_transfer", self.external_force_transfer),
            )
        elif self.mode is CouplingMode.AGGREGATE_COMPATIBILITY:
            if self.eta_total is None or any(
                value is not None for value in factorized_values
            ):
                raise HoverClosurePhysicsError("COUPLING_MODE_CONFLICT")
            _factor("eta_total", self.eta_total)
        else:
            raise HoverClosurePhysicsError("unsupported coupling mode")

    @classmethod
    def factorized(
        cls,
        *,
        theta_rad: float,
        field_overlap: float,
        current_closure: float,
        neutral_transfer: float,
        external_force_transfer: float,
    ) -> "CouplingSpec":
        return cls(
            mode=CouplingMode.FACTORIZED,
            theta_rad=theta_rad,
            field_overlap=field_overlap,
            current_closure=current_closure,
            neutral_transfer=neutral_transfer,
            external_force_transfer=external_force_transfer,
        )

    @classmethod
    def aggregate(cls, eta_total: float) -> "CouplingSpec":
        return cls(mode=CouplingMode.AGGREGATE_COMPATIBILITY, eta_total=eta_total)

    @classmethod
    def from_legacy(
        cls, *, coupling_efficiency: float, theta_rad: float
    ) -> "CouplingSpec":
        theta = _finite("theta_rad", theta_rad)
        if not 0.0 <= theta <= math.pi:
            raise HoverClosurePhysicsError("theta_rad must be in [0, pi]")
        return cls.aggregate(
            math.sin(theta) * _factor("coupling_efficiency", coupling_efficiency)
        )

    @classmethod
    def from_canonical_factors(
        cls,
        *,
        orientation_factor: float,
        force_transfer_product: float,
    ) -> "CouplingSpec":
        """Map already-projected canonical factors exactly once, without another sine."""

        return cls.aggregate(
            _factor("orientation_factor", orientation_factor)
            * _factor("force_transfer_product", force_transfer_product)
        )

    @property
    def g_orientation(self) -> float | None:
        if self.mode is CouplingMode.FACTORIZED:
            return math.sin(_required("theta_rad", self.theta_rad))
        return None

    @property
    def eta_nonangular(self) -> float | None:
        if self.mode is CouplingMode.FACTORIZED:
            return (
                _required("field_overlap", self.field_overlap)
                * _required("current_closure", self.current_closure)
                * _required("neutral_transfer", self.neutral_transfer)
                * _required("external_force_transfer", self.external_force_transfer)
            )
        return None

    @property
    def effective_total(self) -> float:
        if self.mode is CouplingMode.FACTORIZED:
            return _required("g_orientation", self.g_orientation) * _required(
                "eta_nonangular", self.eta_nonangular
            )
        return _required("eta_total", self.eta_total)


@dataclass(frozen=True)
class ForceElectricalResult:
    ideal_pressure_Pa: float
    oriented_pressure_Pa: float
    net_pressure_Pa: float
    net_force_N: float
    current_A: float
    resistance_ohm: float
    voltage_V: float
    bulk_power_W: float
    power_from_i2r_W: float
    power_from_density_W: float
    power_from_pressure_W: float | None
    geometry_identity_valid: bool


def evaluate_force_electrical(
    *,
    current_density_A_m2: float,
    magnetic_field_T: float,
    interaction_thickness_m: float,
    force_area_m2: float,
    current_area_m2: float,
    current_path_m: float,
    conductivity_S_m: float,
    coupling: CouplingSpec,
) -> ForceElectricalResult:
    j = _finite("current_density_A_m2", current_density_A_m2)
    b = _positive("magnetic_field_T", magnetic_field_T)
    delta = _positive("interaction_thickness_m", interaction_thickness_m)
    force_area = _positive("force_area_m2", force_area_m2)
    current_area = _positive("current_area_m2", current_area_m2)
    path = _positive("current_path_m", current_path_m)
    sigma = _positive("conductivity_S_m", conductivity_S_m)
    effective = coupling.effective_total
    if effective <= 0.0:
        raise HoverClosurePhysicsError("ZERO_EFFECTIVE_COUPLING")
    ideal_pressure = j * b * delta
    oriented_pressure = (
        ideal_pressure * _required("g_orientation", coupling.g_orientation)
        if coupling.mode is CouplingMode.FACTORIZED
        else ideal_pressure
    )
    net_pressure = ideal_pressure * effective
    current = j * current_area
    resistance = path / (sigma * current_area)
    voltage = current * resistance
    power = current * voltage
    power_i2r = current * current * resistance
    electrical_volume = current_area * path
    power_density = j * j * electrical_volume / sigma
    force_volume = force_area * delta
    geometry_valid = math.isclose(
        electrical_volume, force_volume, rel_tol=1e-9, abs_tol=1e-12
    )
    power_pressure = None
    if geometry_valid:
        power_pressure = (
            force_area
            * net_pressure
            * net_pressure
            / (sigma * b * b * delta * effective * effective)
        )
    for left, right in ((power, power_i2r), (power, power_density)):
        if not math.isclose(left, right, rel_tol=1e-9, abs_tol=1e-9):
            raise HoverClosurePhysicsError("bulk electrical identities disagree")
    if power_pressure is not None and not math.isclose(
        power, power_pressure, rel_tol=1e-9, abs_tol=1e-9
    ):
        raise HoverClosurePhysicsError("pressure-derived power identity disagrees")
    return ForceElectricalResult(
        ideal_pressure_Pa=ideal_pressure,
        oriented_pressure_Pa=oriented_pressure,
        net_pressure_Pa=net_pressure,
        net_force_N=net_pressure * force_area,
        current_A=current,
        resistance_ohm=resistance,
        voltage_V=voltage,
        bulk_power_W=power,
        power_from_i2r_W=power_i2r,
        power_from_density_W=power_density,
        power_from_pressure_W=power_pressure,
        geometry_identity_valid=geometry_valid,
    )


def threshold_support(
    *,
    net_force_N: float,
    complete_mass_kg: float,
    target_tw: float,
    g0_m_s2: float = 9.80665,
    force_abs_tolerance_N: float = 1e-9,
    force_rel_tolerance: float = 1e-9,
) -> ThresholdSupportAssessment:
    force = _finite("net_force_N", net_force_N)
    mass = _positive("complete_mass_kg", complete_mass_kg)
    ratio = _finite("target_tw", target_tw)
    if ratio < 0.0:
        raise HoverClosurePhysicsError("target_tw must be nonnegative")
    g0 = _positive("g0_m_s2", g0_m_s2)
    abs_tolerance = _positive("force_abs_tolerance_N", force_abs_tolerance_N)
    rel_tolerance = _positive("force_rel_tolerance", force_rel_tolerance)
    required = ratio * mass * g0
    residual = force - required
    tolerance = max(abs_tolerance, rel_tolerance * max(abs(force), abs(required), 1.0))
    unrounded_tw = force / (mass * g0)
    supported = residual >= -tolerance
    positive = unrounded_tw > 1.0
    within_tolerance = abs(residual) <= tolerance
    support_basis = (
        "exceeds_required_force"
        if residual > tolerance
        else "exact_or_within_tolerance"
        if supported
        else "unsupported"
    )
    return ThresholdSupportAssessment(
        target_tw=ratio,
        net_force_N=force,
        required_force_N=required,
        force_residual_N=residual,
        force_tolerance_N=tolerance,
        force_abs_tolerance_N=abs_tolerance,
        force_rel_tolerance=rel_tolerance,
        unrounded_tw=unrounded_tw,
        threshold_supported=supported,
        positive_control_margin=positive,
        threshold_only=supported and not positive,
        within_tolerance=within_tolerance,
        support_basis=support_basis,
    )
