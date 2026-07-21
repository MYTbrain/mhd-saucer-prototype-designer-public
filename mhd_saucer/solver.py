from dataclasses import dataclass, field
import math
from collections.abc import Iterable

from .constants import G0
from .geometry import active_area
from .mhd_force import mhd_pressure, required_current_density, thrust_from_pressure
from .power import (
    electric_field_from_current_density,
    voltage_from_field,
    total_current,
    ohmic_power,
    source_mass_from_power_and_energy,
)
from .magnetics import (
    magnetic_pressure,
    magnetic_energy,
    rough_field_system_mass,
    rough_resistive_coil_power,
)
from .mass_model import MassBreakdown, thermal_mass_from_waste_heat
from .tether import tether_result
from .hover import classify_hover, HoverClassification
from .measurement import measurement_result, MeasurementResult
from .constraints import feasibility_flags


@dataclass
class PrototypeConfig:
    diameter_m: float
    active_area_fraction: float = 0.6
    dry_mass_kg: float = 1.0
    instrumentation_mass_kg: float = 0.5
    plasma_system_mass_kg: float = 0.5
    current_drive_mass_kg: float = 0.5
    margin_fraction: float = 0.15

    B_T: float = 0.8
    sigma_S_m: float = 40.0
    interaction_thickness_m: float = 0.1
    coupling_efficiency: float = 0.3
    theta_rad: float = math.pi / 2
    current_path_m: float = 0.02

    target_pressure_Pa: float | None = 100.0
    solve_hover_pressure: bool = False

    field_mass_coefficient_kg_per_T_m2: float = 60.0
    coil_power_coefficient_W_per_T2_m2: float = 0.0
    field_volume_factor_m: float = 0.1

    duration_s: float = 5.0
    power_architecture: str = "tethered_external"
    specific_energy_Wh_kg: float = 200.0
    specific_power_W_kg: float = 1500.0
    power_electronics_specific_power_W_kg: float = 3000.0
    power_buffer_mass_kg: float = 0.0

    tether_length_m: float = 3.0
    tether_resistance_ohm_per_m: float = 0.001
    tether_linear_mass_kg_m: float = 0.05
    tether_supported_fraction: float = 0.5

    force_noise_N: float = 0.01
    emi_penalty_factor: float = 2.0

    max_current_density_A_m2: float = 1e7
    max_current_A: float = 1e7
    max_voltage_V: float = 1e5
    max_ohmic_power_W: float = 1e9
    max_total_power_W: float = 1e9
    max_onboard_gross_mass_kg: float = 1e6
    max_magnetic_pressure_Pa: float = 1e7
    idealized_used: bool = False


@dataclass
class PrototypeSolution:
    config: PrototypeConfig
    active_area_m2: float
    pressure_Pa: float
    thrust_N: float
    required_current_density_A_m2: float
    electric_field_V_m: float
    voltage_V: float
    current_A: float
    ohmic_power_W: float
    coil_power_W: float
    tether_power_loss_W: float
    total_external_power_W: float
    onboard_power_mass_kg: float
    field_mass_kg: float
    thermal_mass_kg: float
    mass_breakdown: MassBreakdown
    magnetic_pressure_Pa: float
    magnetic_energy_J: float
    hover: HoverClassification
    measurement: MeasurementResult
    flags: list[str] = field(default_factory=list)

    @property
    def tethered_onboard_mass_kg(self) -> float:
        return self.mass_breakdown.onboard_without_power_kg

    @property
    def untethered_gross_mass_kg(self) -> float:
        return self.mass_breakdown.gross_untethered_kg

    @property
    def pressure_density_Pa(self) -> float:
        return self.pressure_Pa

    @property
    def force_per_watt_N_W(self) -> float:
        if self.total_external_power_W <= 0:
            return float("inf")
        return self.thrust_N / self.total_external_power_W


INTERNAL_NUMERIC_CAP = 1e150


def _add_flag(flags: list[str], flag: str) -> None:
    if flag not in flags:
        flags.append(flag)


def _finite(value: float, flags: list[str], fallback: float = 0.0) -> float:
    try:
        value = float(value)
    except (OverflowError, TypeError, ValueError):
        _add_flag(flags, "NONFINITE_RESULT")
        return fallback
    if not math.isfinite(value):
        _add_flag(flags, "NONFINITE_RESULT")
        return fallback
    return value


def _bounded(
    value: float, limit: float, flag: str, flags: list[str], fallback: float = 0.0
) -> float:
    value = _finite(value, flags, fallback)
    limit = abs(_finite(limit, flags, INTERNAL_NUMERIC_CAP))
    if limit <= 0:
        limit = INTERNAL_NUMERIC_CAP
    limit = min(limit, INTERNAL_NUMERIC_CAP)
    if abs(value) > limit:
        _add_flag(flags, flag)
        return math.copysign(limit, value)
    return value


def _bounded_nonnegative(
    value: float, limit: float, flag: str, flags: list[str]
) -> float:
    return max(0.0, _bounded(value, limit, flag, flags))


def _safe_sum(
    values: Iterable[float], flags: list[str], limit: float, flag: str
) -> float:
    total = 0.0
    for value in values:
        try:
            total += _finite(value, flags)
        except OverflowError:
            _add_flag(flags, "NUMERIC_OVERFLOW")
            total = INTERNAL_NUMERIC_CAP
            break
        if not math.isfinite(total):
            _add_flag(flags, "NONFINITE_RESULT")
            total = INTERNAL_NUMERIC_CAP
            break
    return _bounded_nonnegative(total, limit, flag, flags)


def _safe_product(
    values: Iterable[float], flags: list[str], limit: float, flag: str
) -> float:
    product = 1.0
    for value in values:
        try:
            product *= _finite(value, flags)
        except OverflowError:
            _add_flag(flags, "NUMERIC_OVERFLOW")
            product = INTERNAL_NUMERIC_CAP
            break
        if not math.isfinite(product):
            _add_flag(flags, "NONFINITE_RESULT")
            product = INTERNAL_NUMERIC_CAP
            break
    return _bounded(product, limit, flag, flags)


def _safe_call(
    fn, flags: list[str], fallback: float, overflow_flag: str, *args: float
) -> float:
    try:
        value = fn(*args)
    except OverflowError:
        _add_flag(flags, "NUMERIC_OVERFLOW")
        _add_flag(flags, overflow_flag)
        return fallback
    except ValueError:
        _add_flag(flags, overflow_flag)
        return fallback
    return _finite(value, flags, fallback)


def solve_prototype(
    config: PrototypeConfig, max_iter: int = 50, tol: float = 1e-3
) -> PrototypeSolution:
    numeric_flags: list[str] = []
    area = _safe_call(
        active_area,
        numeric_flags,
        0.0,
        "NONFINITE_RESULT",
        config.diameter_m,
        config.active_area_fraction,
    )
    if area <= 0:
        _add_flag(numeric_flags, "INFEASIBLE_HOVER_GAP")
        area = 1e-12
    area = _bounded_nonnegative(
        area, INTERNAL_NUMERIC_CAP, "NUMERIC_OVERFLOW", numeric_flags
    )
    field_volume = _safe_product(
        [area, config.field_volume_factor_m],
        numeric_flags,
        INTERNAL_NUMERIC_CAP,
        "NUMERIC_OVERFLOW",
    )
    p_mag = _safe_call(
        magnetic_pressure,
        numeric_flags,
        config.max_magnetic_pressure_Pa,
        "NUMERIC_OVERFLOW",
        config.B_T,
    )
    p_mag = _bounded_nonnegative(
        p_mag,
        max(config.max_magnetic_pressure_Pa, 1.0),
        "MAGNETIC_STRESS_EXTREME",
        numeric_flags,
    )
    u_mag = _safe_call(
        magnetic_energy,
        numeric_flags,
        0.0,
        "NUMERIC_OVERFLOW",
        config.B_T,
        field_volume,
    )
    u_mag = _bounded_nonnegative(
        u_mag, INTERNAL_NUMERIC_CAP, "NUMERIC_OVERFLOW", numeric_flags
    )
    field_mass = _safe_call(
        rough_field_system_mass,
        numeric_flags,
        config.max_onboard_gross_mass_kg,
        "INFEASIBLE_HOVER_GAP",
        config.B_T,
        area,
        config.field_mass_coefficient_kg_per_T_m2,
    )
    field_mass = _bounded_nonnegative(
        field_mass,
        config.max_onboard_gross_mass_kg,
        "INFEASIBLE_HOVER_GAP",
        numeric_flags,
    )
    coil_power = _safe_call(
        rough_resistive_coil_power,
        numeric_flags,
        config.max_total_power_W,
        "REQUIRED_POWER_EXTREME",
        config.B_T,
        area,
        config.coil_power_coefficient_W_per_T2_m2,
    )
    coil_power = _bounded_nonnegative(
        coil_power, config.max_total_power_W, "REQUIRED_POWER_EXTREME", numeric_flags
    )

    onboard_power_mass = 0.0
    thermal_mass = 0.0
    tether_supported_mass = 0.0
    tether_loss = 0.0
    pressure = _finite(config.target_pressure_Pa or 0.0, numeric_flags)

    solution = None
    previous_gross = None

    for _ in range(max_iter):
        dry_mass = _bounded_nonnegative(
            config.dry_mass_kg,
            config.max_onboard_gross_mass_kg,
            "INFEASIBLE_HOVER_GAP",
            numeric_flags,
        )
        plasma_system_mass = _bounded_nonnegative(
            config.plasma_system_mass_kg,
            config.max_onboard_gross_mass_kg,
            "INFEASIBLE_HOVER_GAP",
            numeric_flags,
        )
        current_drive_mass = _bounded_nonnegative(
            config.current_drive_mass_kg,
            config.max_onboard_gross_mass_kg,
            "INFEASIBLE_HOVER_GAP",
            numeric_flags,
        )
        instrumentation_mass = _bounded_nonnegative(
            config.instrumentation_mass_kg,
            config.max_onboard_gross_mass_kg,
            "INFEASIBLE_HOVER_GAP",
            numeric_flags,
        )
        power_buffer_mass = _bounded_nonnegative(
            config.power_buffer_mass_kg,
            config.max_onboard_gross_mass_kg,
            "INFEASIBLE_HOVER_GAP",
            numeric_flags,
        )
        margin_base = _safe_sum(
            [
                dry_mass,
                field_mass,
                plasma_system_mass,
                current_drive_mass,
                thermal_mass,
                instrumentation_mass,
                tether_supported_mass,
                power_buffer_mass,
                onboard_power_mass,
            ],
            numeric_flags,
            config.max_onboard_gross_mass_kg,
            "INFEASIBLE_HOVER_GAP",
        )
        margin_mass = _safe_product(
            [config.margin_fraction, margin_base],
            numeric_flags,
            config.max_onboard_gross_mass_kg,
            "INFEASIBLE_HOVER_GAP",
        )
        mb = MassBreakdown(
            dry_mass_kg=dry_mass,
            field_mass_kg=field_mass,
            plasma_system_mass_kg=plasma_system_mass,
            current_drive_mass_kg=current_drive_mass,
            thermal_mass_kg=thermal_mass,
            instrumentation_mass_kg=instrumentation_mass,
            tether_supported_mass_kg=tether_supported_mass,
            power_buffer_mass_kg=power_buffer_mass,
            onboard_power_mass_kg=onboard_power_mass,
            margin_mass_kg=margin_mass,
        )
        if config.solve_hover_pressure:
            hover_mass = (
                mb.onboard_without_power_kg
                if config.power_architecture.startswith("tethered")
                else mb.gross_untethered_kg
            )
            pressure = (
                _safe_product(
                    [hover_mass, G0],
                    numeric_flags,
                    INTERNAL_NUMERIC_CAP,
                    "INFEASIBLE_HOVER_GAP",
                )
                / area
            )
            pressure = _bounded_nonnegative(
                pressure, INTERNAL_NUMERIC_CAP, "INFEASIBLE_HOVER_GAP", numeric_flags
            )
        elif config.target_pressure_Pa is not None:
            pressure = _bounded_nonnegative(
                config.target_pressure_Pa,
                INTERNAL_NUMERIC_CAP,
                "NONFINITE_RESULT",
                numeric_flags,
            )
        else:
            raise ValueError(
                "target_pressure_Pa must be set unless solve_hover_pressure=True"
            )

        J = _safe_call(
            required_current_density,
            numeric_flags,
            config.max_current_density_A_m2,
            "REQUIRED_CURRENT_EXTREME",
            pressure,
            config.B_T,
            config.interaction_thickness_m,
            config.coupling_efficiency,
            config.theta_rad,
        )
        J = _bounded(
            J,
            config.max_current_density_A_m2,
            "REQUIRED_CURRENT_EXTREME",
            numeric_flags,
        )
        E = _safe_call(
            electric_field_from_current_density,
            numeric_flags,
            0.0,
            "VOLTAGE_EXTREME",
            J,
            config.sigma_S_m,
        )
        voltage_limit = config.max_voltage_V / max(abs(config.current_path_m), 1e-12)
        E = _bounded(E, voltage_limit, "VOLTAGE_EXTREME", numeric_flags)
        V = _safe_call(
            voltage_from_field,
            numeric_flags,
            config.max_voltage_V,
            "VOLTAGE_EXTREME",
            E,
            config.current_path_m,
        )
        V = _bounded(V, config.max_voltage_V, "VOLTAGE_EXTREME", numeric_flags)
        current = _safe_call(
            total_current,
            numeric_flags,
            config.max_current_A,
            "CURRENT_EXTREME",
            J,
            area,
        )
        current = _bounded(
            current, config.max_current_A, "CURRENT_EXTREME", numeric_flags
        )
        modeled_pressure = _safe_call(
            mhd_pressure,
            numeric_flags,
            0.0,
            "NONFINITE_RESULT",
            J,
            config.B_T,
            config.interaction_thickness_m,
            config.coupling_efficiency,
            config.theta_rad,
        )
        thrust = _safe_call(
            thrust_from_pressure,
            numeric_flags,
            0.0,
            "NONFINITE_RESULT",
            modeled_pressure,
            area,
        )
        thrust = _bounded(
            thrust, INTERNAL_NUMERIC_CAP, "NUMERIC_OVERFLOW", numeric_flags
        )
        p_ohmic = _safe_call(
            ohmic_power,
            numeric_flags,
            config.max_ohmic_power_W,
            "REQUIRED_POWER_EXTREME",
            area,
            config.interaction_thickness_m,
            J,
            config.sigma_S_m,
        )
        p_ohmic = _bounded_nonnegative(
            p_ohmic, config.max_ohmic_power_W, "REQUIRED_POWER_EXTREME", numeric_flags
        )

        tether_loss = 0.0
        tether_supported_mass = 0.0
        if config.power_architecture.startswith("tethered"):
            try:
                tether = tether_result(
                    current_A=current,
                    length_m=config.tether_length_m,
                    resistance_ohm_per_m=config.tether_resistance_ohm_per_m,
                    linear_mass_kg_m=config.tether_linear_mass_kg_m,
                    supported_fraction=config.tether_supported_fraction,
                )
                tether_loss = _bounded_nonnegative(
                    tether.power_loss_W,
                    config.max_total_power_W,
                    "REQUIRED_POWER_EXTREME",
                    numeric_flags,
                )
                tether_supported_mass = _bounded_nonnegative(
                    tether.supported_mass_kg,
                    config.max_onboard_gross_mass_kg,
                    "INFEASIBLE_HOVER_GAP",
                    numeric_flags,
                )
            except (OverflowError, ValueError):
                _add_flag(numeric_flags, "NUMERIC_OVERFLOW")
                _add_flag(numeric_flags, "REQUIRED_POWER_EXTREME")
                tether_loss = config.max_total_power_W
                tether_supported_mass = _bounded_nonnegative(
                    _safe_product(
                        [
                            config.tether_length_m,
                            config.tether_linear_mass_kg_m,
                            config.tether_supported_fraction,
                        ],
                        numeric_flags,
                        config.max_onboard_gross_mass_kg,
                        "INFEASIBLE_HOVER_GAP",
                    ),
                    config.max_onboard_gross_mass_kg,
                    "INFEASIBLE_HOVER_GAP",
                    numeric_flags,
                )

        total_power = _safe_sum(
            [p_ohmic, coil_power, tether_loss],
            numeric_flags,
            config.max_total_power_W,
            "REQUIRED_POWER_EXTREME",
        )
        if not config.power_architecture.startswith("tethered"):
            onboard_power_mass = _safe_call(
                source_mass_from_power_and_energy,
                numeric_flags,
                config.max_onboard_gross_mass_kg,
                "INFEASIBLE_HOVER_GAP",
                total_power,
                config.duration_s,
                config.specific_energy_Wh_kg,
                config.specific_power_W_kg,
            )
            # add coarse power electronics penalty
            onboard_power_mass = _safe_sum(
                [
                    onboard_power_mass,
                    total_power
                    / max(
                        _finite(
                            config.power_electronics_specific_power_W_kg,
                            numeric_flags,
                            1e-12,
                        ),
                        1e-12,
                    ),
                ],
                numeric_flags,
                config.max_onboard_gross_mass_kg,
                "INFEASIBLE_HOVER_GAP",
            )
        else:
            onboard_power_mass = 0.0

        thermal_mass = _safe_call(
            thermal_mass_from_waste_heat,
            numeric_flags,
            config.max_onboard_gross_mass_kg,
            "INFEASIBLE_HOVER_GAP",
            total_power,
            config.duration_s,
        )
        thermal_mass = _bounded_nonnegative(
            thermal_mass,
            config.max_onboard_gross_mass_kg,
            "INFEASIBLE_HOVER_GAP",
            numeric_flags,
        )

        gross = mb.gross_untethered_kg
        hover = classify_hover(
            thrust,
            mb.onboard_without_power_kg,
            mb.gross_untethered_kg,
            config.duration_s,
        )
        meas = measurement_result(
            thrust, -thrust, config.force_noise_N, config.emi_penalty_factor
        )
        flags = feasibility_flags(
            current_density_A_m2=J,
            current_A=current,
            voltage_V=V,
            ohmic_power_W=p_ohmic,
            total_power_W=total_power,
            gross_mass_kg=mb.gross_untethered_kg,
            magnetic_pressure_Pa=p_mag,
            conductivity_S_m=config.sigma_S_m,
            interaction_thickness_m=config.interaction_thickness_m,
            idealized_used=config.idealized_used,
            max_current_density_A_m2=config.max_current_density_A_m2,
            max_current_A=config.max_current_A,
            max_voltage_V=config.max_voltage_V,
            max_ohmic_power_W=config.max_ohmic_power_W,
            max_total_power_W=config.max_total_power_W,
            max_onboard_gross_mass_kg=config.max_onboard_gross_mass_kg,
            max_magnetic_pressure_Pa=config.max_magnetic_pressure_Pa,
        )
        for flag in numeric_flags:
            _add_flag(flags, flag)
        if meas.classification == "not_measurable":
            _add_flag(flags, "NOT_MEASURABLE")
        if config.power_architecture.startswith("tethered"):
            _add_flag(flags, "TETHERED_POWER")

        solution = PrototypeSolution(
            config=config,
            active_area_m2=area,
            pressure_Pa=pressure,
            thrust_N=thrust,
            required_current_density_A_m2=J,
            electric_field_V_m=E,
            voltage_V=V,
            current_A=current,
            ohmic_power_W=p_ohmic,
            coil_power_W=coil_power,
            tether_power_loss_W=tether_loss,
            total_external_power_W=total_power,
            onboard_power_mass_kg=onboard_power_mass,
            field_mass_kg=field_mass,
            thermal_mass_kg=thermal_mass,
            mass_breakdown=mb,
            magnetic_pressure_Pa=p_mag,
            magnetic_energy_J=u_mag,
            hover=hover,
            measurement=meas,
            flags=flags,
        )

        if (
            previous_gross is not None
            and abs(gross - previous_gross) / max(previous_gross, 1.0) < tol
        ):
            return solution
        previous_gross = gross

    assert solution is not None
    _add_flag(solution.flags, "NO_CONVERGENCE")
    return solution
