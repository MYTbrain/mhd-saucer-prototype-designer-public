"""Complete-system polynomial mass/power closure oracle."""

from __future__ import annotations

import math

import numpy as np

from .physics import CouplingSpec, evaluate_force_electrical, threshold_support
from .types import (
    ArchitectureCase,
    CapacityAssessment,
    ClosedInterval,
    CompleteSystemSolution,
    ControlLedger,
    EnergySourceLedger,
    ForceLedger,
    MagneticLedger,
    MassLedger,
    MomentumLedger,
    PowerLedger,
    TerminalCurrentClosureLedger,
    ThermalLedger,
    TetherLedger,
)


G0 = 9.80665
MU0 = 4.0e-7 * math.pi
AIR_DENSITY_KG_M3 = 1.225
MARGIN_FRACTION = 0.15
HEAT_CAPACITY_J_KG_K = 900.0
THERMAL_DELTA_T_K = 100.0
THERMAL_RESERVE_FACTOR = 1.25
MAX_TOTAL_CURRENT_A = 1.0e7
MAX_BULK_POWER_W = 1.0e9
MAX_SOURCE_POWER_W = 1.0e9
MAX_SOURCE_ENERGY_J = 1.0e12
MAX_MAGNETIC_PRESSURE_PA = 1.0e8


def _active_area(case: ArchitectureCase) -> float:
    radius_m = case.vehicle.diameter_m / 2.0
    return math.pi * radius_m * radius_m * case.vehicle.active_area_fraction


def _plasma_mass(case: ArchitectureCase, area_m2: float) -> float:
    coefficient = {
        "rf_assisted_seeded": 2.0,
        "potassium_seeded_hot_air": 3.0,
        "arc_seeded_mhd": 4.0,
    }[case.plasma_key]
    return 0.5 + coefficient * area_m2


def _drive_mass(case: ArchitectureCase, area_m2: float) -> float:
    coefficient = {
        "direct_electrodes": 1.0,
        "segmented_electrodes": 1.5,
        "inductive_drive": 2.0,
    }[case.current_drive_key]
    return 0.5 + coefficient * area_m2


class ClosureMassOracle:
    """Unclipped M(m)=c0+c2*m^2 closure with full root reassembly."""

    c0: float
    c2: float
    source_average_constant_W: float
    source_average_per_mass2: float

    def __init__(
        self,
        case: ArchitectureCase,
        target_tw: float,
        *,
        force_abs_tolerance_N: float = 1e-9,
        force_rel_tolerance: float = 1e-9,
    ) -> None:
        if target_tw < 0.0 or not math.isfinite(target_tw):
            raise ValueError("target_tw must be finite and nonnegative")
        self.case = case
        self.target_tw = float(target_tw)
        self.force_abs_tolerance_N = force_abs_tolerance_N
        self.force_rel_tolerance = force_rel_tolerance
        self.area_m2 = _active_area(case)
        self.coupling = CouplingSpec.aggregate(case.eta_total)
        if self.coupling.effective_total <= 0.0:
            raise ValueError("ZERO_EFFECTIVE_COUPLING")
        self.force_volume_m3 = self.area_m2 * case.interaction_thickness_m
        self.current_area_m2 = self.force_volume_m3 / case.current_path_m
        self.pressure_per_mass = target_tw * G0 / self.area_m2
        self.current_density_per_mass = self.pressure_per_mass / (
            case.magnetic_field_T * case.interaction_thickness_m * case.eta_total
        )
        self.current_per_mass = self.current_density_per_mass * self.current_area_m2
        self.bulk_power_per_mass2 = (
            self.current_density_per_mass**2
            * self.force_volume_m3
            / case.conductivity_S_m
        )
        self.terminal_power_per_mass2 = (
            case.electrode_loss_fraction * self.bulk_power_per_mass2
        )
        self.plasma_power_per_mass2 = (
            case.plasma_power_fraction * self.bulk_power_per_mass2
        )
        tether_resistance = case.tether_length_m * case.tether_resistance_ohm_per_m
        self.tether_power_per_mass2 = self.current_per_mass**2 * tether_resistance
        variable_peak = (
            self.bulk_power_per_mass2
            + self.terminal_power_per_mass2
            + self.plasma_power_per_mass2
            + self.tether_power_per_mass2
        )
        self.auxiliary_constant_W = 50.0 + 10.0 * self.area_m2
        self.source_peak_constant_W = (
            case.magnet_peak_power_W
            + case.magnet_cryogenic_power_W
            + 0.02 * (case.magnet_peak_power_W + case.magnet_cryogenic_power_W)
            + 0.02 * (case.magnet_average_power_W + case.magnet_cryogenic_power_W)
            + self.auxiliary_constant_W
        )
        self.source_peak_per_mass2 = 1.04 * variable_peak
        self.source_average_constant_W = (
            case.magnet_average_power_W
            + case.magnet_cryogenic_power_W
            + 0.04 * (case.magnet_average_power_W + case.magnet_cryogenic_power_W)
            + self.auxiliary_constant_W
        )
        self.source_average_per_mass2 = 1.04 * variable_peak
        self.waste_heat_constant_W = self.source_average_constant_W
        self.waste_heat_per_mass2 = self.source_average_per_mass2
        thermal_mass_factor = (
            THERMAL_RESERVE_FACTOR
            * case.duration_s
            / (HEAT_CAPACITY_J_KG_K * THERMAL_DELTA_T_K)
        )
        self.thermal_mass_constant_kg = self.waste_heat_constant_W * thermal_mass_factor
        self.thermal_mass_per_mass2 = self.waste_heat_per_mass2 * thermal_mass_factor
        (
            self.source_mass_constant_kg,
            self.source_mass_per_mass2,
        ) = self._source_mass_coefficients()

        field_mass = (
            case.field_mass_coefficient_kg_per_T_m2
            * case.magnetic_field_T
            * self.area_m2
        )
        tether_mass = (
            case.tether_length_m
            * case.tether_linear_mass_kg_m
            * case.tether_supported_fraction
        )
        self.fixed_components = {
            "dry_structure_kg": case.vehicle.dry_mass_kg,
            "electrodes_kg": 0.25 + 0.75 * self.area_m2,
            "magnetic_system_kg": field_mass,
            "plasma_system_kg": _plasma_mass(case, self.area_m2),
            "current_drive_kg": _drive_mass(case, self.area_m2),
            "controls_kg": 0.25 + 0.25 * self.area_m2,
            "instrumentation_kg": 0.5 + 0.5 * self.area_m2,
            "tether_supported_kg": tether_mass,
            "buffer_kg": case.buffer_mass_kg,
            "reserve_kg": 0.05 * case.vehicle.dry_mass_kg,
        }
        fixed_before_margin = (
            sum(self.fixed_components.values())
            + self.thermal_mass_constant_kg
            + self.source_mass_constant_kg
        )
        variable_before_margin = (
            self.thermal_mass_per_mass2 + self.source_mass_per_mass2
        )
        self.c0 = (1.0 + MARGIN_FRACTION) * fixed_before_margin
        self.c2 = (1.0 + MARGIN_FRACTION) * variable_before_margin

    def _source_mass_coefficients(self) -> tuple[float, float]:
        if self.case.power_key not in {"onboard_battery", "onboard_pulse"}:
            return 0.0, 0.0
        assert self.case.specific_energy_Wh_kg is not None
        assert self.case.specific_power_W_kg is not None
        assert self.case.electronics_specific_power_W_kg is not None
        energy_factor = self.case.duration_s / (
            3600.0 * self.case.specific_energy_Wh_kg
        )
        power_factor = 1.0 / self.case.specific_power_W_kg
        electronics_factor = 1.0 / self.case.electronics_specific_power_W_kg
        constant = (
            max(
                self.source_average_constant_W * energy_factor,
                self.source_peak_constant_W * power_factor,
            )
            + self.source_peak_constant_W * electronics_factor
        )
        per_mass2 = (
            max(
                self.source_average_per_mass2 * energy_factor,
                self.source_peak_per_mass2 * power_factor,
            )
            + self.source_peak_per_mass2 * electronics_factor
        )
        return constant, per_mass2

    def assembled_mass_kg(self, mass_kg: float) -> float:
        return self.c0 + self.c2 * mass_kg * mass_kg

    def residual_kg(self, mass_kg: float) -> float:
        return self.assembled_mass_kg(mass_kg) - mass_kg

    def residual_interval_kg(self, low_kg: float, high_kg: float) -> ClosedInterval:
        values = [self.residual_kg(low_kg), self.residual_kg(high_kg)]
        if self.c2 > 0.0:
            stationary = 1.0 / (2.0 * self.c2)
            if low_kg <= stationary <= high_kg:
                values.append(self.residual_kg(stationary))
        return ClosedInterval(min(values), max(values))

    def residual_derivative_interval(
        self, low_kg: float, high_kg: float
    ) -> ClosedInterval:
        return ClosedInterval(
            2.0 * self.c2 * low_kg - 1.0, 2.0 * self.c2 * high_kg - 1.0
        )

    def stationary_points(self, low_kg: float, high_kg: float) -> tuple[float, ...]:
        if self.c2 <= 0.0:
            return ()
        stationary = 1.0 / (2.0 * self.c2)
        return (stationary,) if low_kg <= stationary <= high_kg else ()

    def mass_derivative(self, mass_kg: float) -> float:
        return 2.0 * self.c2 * mass_kg

    def analytic_stable_physical_tw_capability(
        self,
        maximum_tw: float = 1.5,
    ) -> tuple[float, dict[str, object]]:
        """Certified current-model branch supremum without iterative target solves.

        This method is valid for an oracle constructed at target T/W=1, where
        ``c2`` is the coefficient of ``y^2`` for ``y = target_tw * mass``.
        """

        if not math.isclose(self.target_tw, 1.0, rel_tol=0.0, abs_tol=1e-15):
            raise ValueError("analytic capability certificate requires target_tw=1")
        if maximum_tw <= 0.0 or not math.isfinite(maximum_tw):
            raise ValueError("maximum_tw must be finite and positive")
        k = self.c2
        c0 = self.c0
        if k <= 0.0:
            saddle_tw = math.inf
            y_domain = maximum_tw * c0
        else:
            saddle_y = math.sqrt(c0 / k)
            saddle_tw = 1.0 / (2.0 * math.sqrt(c0 * k))
            if maximum_tw >= saddle_tw:
                y_domain = saddle_y
            else:
                discriminant = 1.0 - 4.0 * k * c0 * maximum_tw**2
                y_domain = (
                    2.0 * maximum_tw * c0 / (1.0 + math.sqrt(max(0.0, discriminant)))
                )

        limits: dict[str, float] = {"stable_branch_or_declared_max": y_domain}

        def linear_limit(name: str, coefficient: float, maximum: float) -> None:
            if coefficient > 0.0:
                limits[name] = maximum / coefficient

        def quadratic_limit(
            name: str,
            constant: float,
            coefficient: float,
            maximum: float,
        ) -> None:
            if constant > maximum:
                limits[name] = 0.0
            elif coefficient > 0.0:
                limits[name] = math.sqrt(max(0.0, (maximum - constant) / coefficient))

        linear_limit(
            "current_density_capacity",
            self.current_density_per_mass,
            self.case.max_current_density_A_m2,
        )
        linear_limit(
            "total_current_capacity", self.current_per_mass, MAX_TOTAL_CURRENT_A
        )
        voltage_per_y = (
            self.current_density_per_mass
            * self.case.current_path_m
            / self.case.conductivity_S_m
        )
        linear_limit("voltage_capacity", voltage_per_y, self.case.max_voltage_V)
        quadratic_limit(
            "bulk_power_capacity", 0.0, self.bulk_power_per_mass2, MAX_BULK_POWER_W
        )
        quadratic_limit(
            "source_peak_power_capacity",
            self.source_peak_constant_W,
            self.source_peak_per_mass2,
            MAX_SOURCE_POWER_W,
        )
        quadratic_limit(
            "source_energy_capacity",
            self.source_average_constant_W * self.case.duration_s,
            self.source_average_per_mass2 * self.case.duration_s,
            MAX_SOURCE_ENERGY_J,
        )
        quadratic_limit(
            "complete_mass_capacity",
            c0,
            k,
            self.case.vehicle.mass_capacity_kg,
        )
        magnetic_pressure = self.case.magnetic_field_T**2 / (2.0 * MU0)
        if magnetic_pressure > MAX_MAGNETIC_PRESSURE_PA:
            limits["magnetic_stress_capacity"] = 0.0

        storage_constant = (
            self.thermal_mass_constant_kg * HEAT_CAPACITY_J_KG_K * THERMAL_DELTA_T_K
        )
        storage_coefficient = (
            self.thermal_mass_per_mass2 * HEAT_CAPACITY_J_KG_K * THERMAL_DELTA_T_K
        )
        stored_constant = self.waste_heat_constant_W * self.case.duration_s
        stored_coefficient = self.waste_heat_per_mass2 * self.case.duration_s
        thermal_constant_margin = storage_constant - stored_constant
        thermal_coefficient_margin = storage_coefficient - stored_coefficient
        if thermal_constant_margin < 0.0:
            limits["thermal_storage_capacity"] = 0.0
        elif thermal_coefficient_margin < 0.0:
            limits["thermal_storage_capacity"] = math.sqrt(
                thermal_constant_margin / -thermal_coefficient_margin
            )

        monotone_y_limit = min(limits.values())
        monotone_y_limit = max(0.0, min(monotone_y_limit, y_domain))
        induced_coefficient = math.pow(G0, 1.5) / math.sqrt(
            2.0 * AIR_DENSITY_KG_M3 * self.area_m2
        )

        def momentum_margin(y_value: float) -> float:
            return (
                self.source_average_constant_W
                + self.source_average_per_mass2 * y_value**2
                - induced_coefficient * math.pow(y_value, 1.5)
            )

        z_limit = math.sqrt(monotone_y_limit)
        actuator_roots_y: list[float] = []
        if monotone_y_limit > 0.0 and momentum_margin(monotone_y_limit) < 0.0:
            coefficients = (
                self.source_average_per_mass2,
                -induced_coefficient,
                0.0,
                0.0,
                self.source_average_constant_W,
            )
            for root in np.roots(coefficients):
                if abs(float(root.imag)) <= 1e-8:
                    z_value = float(root.real)
                    if 0.0 < z_value <= z_limit * (1.0 + 1e-10):
                        actuator_roots_y.append(z_value * z_value)
            actuator_roots_y.sort()
            boundaries = [0.0, *actuator_roots_y, monotone_y_limit]
            valid_upper = 0.0
            for low, high in zip(boundaries, boundaries[1:]):
                midpoint = (low + high) / 2.0
                if momentum_margin(midpoint) >= 0.0:
                    valid_upper = max(valid_upper, high)
            monotone_y_limit = min(monotone_y_limit, valid_upper)

        if k <= 0.0:
            capability_tw = monotone_y_limit / c0
        else:
            capability_tw = monotone_y_limit / (c0 + k * monotone_y_limit**2)
        capability_tw = max(0.0, min(maximum_tw, capability_tw))
        limiting_name = min(limits, key=lambda name: (limits[name], name))
        if monotone_y_limit < min(limits.values()) - 1e-12:
            limiting_name = "actuator_disk_momentum_capacity"
        return capability_tw, {
            "formula_id": "quadratic_stable_branch_capacity_certificate_v1",
            "iterative_target_probe_count": 0,
            "c0_kg": c0,
            "k_mass_per_tw_mass_squared": k,
            "saddle_tw": saddle_tw,
            "declared_maximum_tw": maximum_tw,
            "y_capacity_limits": limits,
            "actuator_disk_boundary_y": actuator_roots_y,
            "selected_y": monotone_y_limit,
            "limiting_constraint": limiting_name,
            "capability_tw": capability_tw,
        }

    def _assembly(self, mass_kg: float) -> CompleteSystemSolution:
        case = self.case
        pressure = self.pressure_per_mass * mass_kg
        current_density = self.current_density_per_mass * mass_kg
        electrical = evaluate_force_electrical(
            current_density_A_m2=current_density,
            magnetic_field_T=case.magnetic_field_T,
            interaction_thickness_m=case.interaction_thickness_m,
            force_area_m2=self.area_m2,
            current_area_m2=self.current_area_m2,
            current_path_m=case.current_path_m,
            conductivity_S_m=case.conductivity_S_m,
            coupling=self.coupling,
        )
        bulk = electrical.bulk_power_W
        terminal = case.electrode_loss_fraction * bulk
        plasma = case.plasma_power_fraction * bulk
        tether = self.tether_power_per_mass2 * mass_kg * mass_kg
        variable_peak = bulk + terminal + plasma + tether
        conversion_loss = 0.02 * (
            variable_peak + case.magnet_peak_power_W + case.magnet_cryogenic_power_W
        )
        thermal_support = 0.02 * (
            variable_peak + case.magnet_average_power_W + case.magnet_cryogenic_power_W
        )
        auxiliary = self.auxiliary_constant_W
        conversion_loss_average = 0.02 * (
            variable_peak + case.magnet_average_power_W + case.magnet_cryogenic_power_W
        )
        source_peak = (
            variable_peak
            + case.magnet_peak_power_W
            + case.magnet_cryogenic_power_W
            + conversion_loss
            + thermal_support
            + auxiliary
        )
        source_average = (
            variable_peak
            + case.magnet_average_power_W
            + case.magnet_cryogenic_power_W
            + conversion_loss_average
            + thermal_support
            + auxiliary
        )
        waste_heat = (
            variable_peak
            + case.magnet_average_power_W
            + case.magnet_cryogenic_power_W
            + conversion_loss_average
            + thermal_support
            + auxiliary
        )
        thermal_mass = (
            self.thermal_mass_constant_kg
            + self.thermal_mass_per_mass2 * mass_kg * mass_kg
        )
        source_mass = (
            self.source_mass_constant_kg
            + self.source_mass_per_mass2 * mass_kg * mass_kg
        )
        before_margin = sum(self.fixed_components.values()) + thermal_mass + source_mass
        margin = MARGIN_FRACTION * before_margin
        complete_mass = before_margin + margin
        force_required = self.target_tw * mass_kg * G0
        weight = complete_mass * G0
        threshold = threshold_support(
            net_force_N=electrical.net_force_N,
            complete_mass_kg=complete_mass,
            target_tw=self.target_tw,
            force_abs_tolerance_N=self.force_abs_tolerance_N,
            force_rel_tolerance=self.force_rel_tolerance,
        )
        stored_heat = waste_heat * case.duration_s
        storage_capacity = thermal_mass * HEAT_CAPACITY_J_KG_K * THERMAL_DELTA_T_K
        if case.operating_mode == "onboard_sustained":
            steady_rejection_capacity = 0.0
            steady_rejection_margin = -waste_heat
            steady_rejection_status = (
                "unquantified_rejection_system_blocks_sustained_closure"
            )
        else:
            steady_rejection_capacity = None
            steady_rejection_margin = None
            steady_rejection_status = "not_credited_for_transient_or_external_mode"
        induced = (
            math.pow(electrical.net_force_N, 1.5)
            / math.sqrt(2.0 * AIR_DENSITY_KG_M3 * self.area_m2)
            if electrical.net_force_N > 0.0
            else 0.0
        )
        capacity_codes: list[str] = []
        margins = {
            "current_density_A_m2": case.max_current_density_A_m2 - current_density,
            "total_current_A": MAX_TOTAL_CURRENT_A - electrical.current_A,
            "voltage_V": case.max_voltage_V - electrical.voltage_V,
            "bulk_power_W": MAX_BULK_POWER_W - bulk,
            "source_power_W": MAX_SOURCE_POWER_W - source_peak,
            "source_energy_J": MAX_SOURCE_ENERGY_J - source_average * case.duration_s,
            "magnetic_pressure_Pa": MAX_MAGNETIC_PRESSURE_PA
            - case.magnetic_field_T**2 / (2.0 * MU0),
            "mass_kg": case.vehicle.mass_capacity_kg - complete_mass,
            "thermal_storage_J": storage_capacity - stored_heat,
            "actuator_disk_power_W": source_average - induced,
        }
        code_map = (
            ("current_density_A_m2", "CURRENT_DENSITY_CAPACITY_EXCEEDED"),
            ("total_current_A", "TOTAL_CURRENT_CAPACITY_EXCEEDED"),
            ("voltage_V", "VOLTAGE_CAPACITY_EXCEEDED"),
            ("bulk_power_W", "BULK_POWER_CAPACITY_EXCEEDED"),
            ("source_power_W", "SOURCE_POWER_CAPACITY_EXCEEDED"),
            ("source_energy_J", "SOURCE_ENERGY_CAPACITY_EXCEEDED"),
            ("thermal_storage_J", "THERMAL_STORAGE_CAPACITY_EXCEEDED"),
            ("magnetic_pressure_Pa", "MAGNET_STRESS_CAPACITY_EXCEEDED"),
            ("mass_kg", "MASS_BOUND_EXCEEDED"),
            ("actuator_disk_power_W", "ACTUATOR_DISK_LOWER_BOUND_VIOLATION"),
        )
        for key, code in code_map:
            if margins[key] < -1e-9:
                capacity_codes.append(code)
        if case.operating_mode == "onboard_sustained":
            capacity_codes.append("STEADY_HEAT_REJECTION_UNQUANTIFIED")
        if case.unresolved_categorical_burdens:
            capacity_codes.append("UNQUANTIFIED_SYSTEM_BURDENS")
        capacity_codes.append("EXTERNAL_FORCE_TRANSFER_UNVERIFIED")
        magnetic_pressure = case.magnetic_field_T**2 / (2.0 * MU0)
        field_volume = self.force_volume_m3
        return CompleteSystemSolution(
            assumed_mass_kg=mass_kg,
            assembled_mass_kg=complete_mass,
            current_density_A_m2=current_density,
            current_A=electrical.current_A,
            bulk_voltage_V=electrical.voltage_V,
            bulk_resistance_ohm=electrical.resistance_ohm,
            force=ForceLedger(
                ideal_pressure_Pa=electrical.ideal_pressure_Pa,
                oriented_pressure_Pa=electrical.oriented_pressure_Pa,
                net_pressure_Pa=pressure,
                net_external_force_N=electrical.net_force_N,
                required_force_N=force_required,
                weight_N=weight,
                modeled_expected_f_bi_N=electrical.net_force_N,
                sigma_B2_delta_S_T2=(
                    case.conductivity_S_m
                    * case.magnetic_field_T**2
                    * case.interaction_thickness_m
                ),
            ),
            power=PowerLedger(
                bulk_ohmic_W=bulk,
                terminal_W=terminal,
                plasma_sustain_W=plasma,
                magnet_peak_W=case.magnet_peak_power_W,
                magnet_average_W=case.magnet_average_power_W,
                magnet_cryogenic_W=case.magnet_cryogenic_power_W,
                conversion_loss_W=conversion_loss,
                conversion_loss_average_W=conversion_loss_average,
                thermal_support_W=thermal_support,
                tether_loss_W=tether,
                auxiliary_W=auxiliary,
                source_peak_W=source_peak,
                source_average_W=source_average,
                source_energy_J=source_average * case.duration_s,
            ),
            mass=MassLedger(
                dry_structure_kg=self.fixed_components["dry_structure_kg"],
                electrodes_kg=self.fixed_components["electrodes_kg"],
                magnetic_system_kg=self.fixed_components["magnetic_system_kg"],
                plasma_system_kg=self.fixed_components["plasma_system_kg"],
                current_drive_kg=self.fixed_components["current_drive_kg"],
                controls_kg=self.fixed_components["controls_kg"],
                instrumentation_kg=self.fixed_components["instrumentation_kg"],
                tether_supported_kg=self.fixed_components["tether_supported_kg"],
                buffer_kg=self.fixed_components["buffer_kg"],
                thermal_kg=thermal_mass,
                onboard_source_kg=source_mass,
                reserve_kg=self.fixed_components["reserve_kg"],
                margin_kg=margin,
                complete_mass_kg=complete_mass,
            ),
            thermal=ThermalLedger(
                waste_heat_W=waste_heat,
                duration_s=case.duration_s,
                stored_heat_J=stored_heat,
                storage_capacity_J=storage_capacity,
                thermal_margin_J=storage_capacity - stored_heat,
                steady_rejection_capacity_W=steady_rejection_capacity,
                steady_rejection_margin_W=steady_rejection_margin,
                steady_rejection_status=steady_rejection_status,
            ),
            magnetic=MagneticLedger(
                magnetic_field_T=case.magnetic_field_T,
                field_volume_m3=field_volume,
                stored_field_energy_J=magnetic_pressure * field_volume,
                magnetic_pressure_Pa=magnetic_pressure,
                stress_capacity_Pa=MAX_MAGNETIC_PRESSURE_PA,
                stress_margin_Pa=MAX_MAGNETIC_PRESSURE_PA - magnetic_pressure,
                magnet_mass_kg=self.fixed_components["magnetic_system_kg"],
                peak_power_W=case.magnet_peak_power_W,
                average_power_W=case.magnet_average_power_W,
                cryogenic_cooling_power_W=case.magnet_cryogenic_power_W,
            ),
            terminal_current_closure=TerminalCurrentClosureLedger(
                current_area_m2=self.current_area_m2,
                current_path_m=case.current_path_m,
                return_path_included=True,
                terminal_loss_fraction=case.electrode_loss_fraction,
                terminal_loss_W=terminal,
                current_density_margin_A_m2=case.max_current_density_A_m2
                - current_density,
                total_current_margin_A=MAX_TOTAL_CURRENT_A - electrical.current_A,
                voltage_margin_V=case.max_voltage_V - electrical.voltage_V,
                closure_assumption_status="modeled_geometry_requires_measurement",
            ),
            control=ControlLedger(
                controls_mass_kg=self.fixed_components["controls_kg"],
                instrumentation_mass_kg=self.fixed_components["instrumentation_kg"],
                auxiliary_power_W=auxiliary,
                shielding_and_communications_included=True,
                authority_status="modeled_not_accepted_evidence",
            ),
            energy_source=EnergySourceLedger(
                architecture_mode=case.operating_mode,
                onboard_source_required=case.power_key
                in {"onboard_battery", "onboard_pulse"},
                onboard_source_mass_kg=source_mass,
                peak_power_W=source_peak,
                average_power_W=source_average,
                required_energy_J=source_average * case.duration_s,
                specific_energy_Wh_kg=case.specific_energy_Wh_kg,
                specific_power_W_kg=case.specific_power_W_kg,
                duration_s=case.duration_s,
            ),
            momentum=MomentumLedger(
                actuator_disk_lower_bound_W=induced,
                source_to_induced_power_ratio=(
                    source_average / induced if induced > 0.0 else None
                ),
                internal_reaction_excluded=True,
                external_force_transfer_known=False,
            ),
            tether=TetherLedger(
                tether_present=case.tether_length_m > 0.0,
                external_power_supply_mass_included=False,
                tether_loss_included=case.tether_length_m > 0.0,
                supported_tether_mass_included=case.tether_length_m > 0.0,
                measurement_contamination_flags=case.tether_measurement_contamination_flags,
            ),
            capacity=CapacityAssessment(
                physically_valid=not capacity_codes,
                outcome_codes=tuple(capacity_codes),
                margins=margins,
            ),
            threshold=threshold,
        )

    def assess_root(
        self, mass_kg: float
    ) -> tuple[bool, tuple[str, ...], CompleteSystemSolution]:
        solution = self._assembly(mass_kg)
        return (
            solution.capacity.physically_valid,
            solution.capacity.outcome_codes,
            solution,
        )

    def assemble(self, mass_kg: float) -> CompleteSystemSolution:
        """Independently assemble a declared mass without claiming it is a fixed point."""

        if not math.isfinite(mass_kg) or mass_kg < 0.0:
            raise ValueError("mass_kg must be finite and nonnegative")
        return self._assembly(mass_kg)
