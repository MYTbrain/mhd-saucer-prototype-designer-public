from .solver import PrototypeSolution


def solution_summary(solution: PrototypeSolution) -> dict:
    return {
        "diameter_m": solution.config.diameter_m,
        "active_area_m2": solution.active_area_m2,
        "pressure_Pa": solution.pressure_Pa,
        "thrust_N": solution.thrust_N,
        "lift_mass_equivalent_kg": solution.hover.lift_mass_equivalent_kg,
        "B_T": solution.config.B_T,
        "sigma_S_m": solution.config.sigma_S_m,
        "delta_m": solution.config.interaction_thickness_m,
        "J_A_m2": solution.required_current_density_A_m2,
        "voltage_V": solution.voltage_V,
        "current_A": solution.current_A,
        "ohmic_power_W": solution.ohmic_power_W,
        "total_power_W": solution.total_external_power_W,
        "tethered_onboard_mass_kg": solution.tethered_onboard_mass_kg,
        "untethered_gross_mass_kg": solution.untethered_gross_mass_kg,
        "hover_tier": solution.hover.tier,
        "b_odd_force_N": solution.measurement.b_odd_force_N,
        "measurement_snr": solution.measurement.snr,
        "flags": ", ".join(solution.flags),
    }
