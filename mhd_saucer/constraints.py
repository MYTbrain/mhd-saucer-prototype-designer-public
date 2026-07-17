def feasibility_flags(
    *,
    current_density_A_m2: float,
    current_A: float = 0.0,
    voltage_V: float = 0.0,
    ohmic_power_W: float = 0.0,
    total_power_W: float = 0.0,
    gross_mass_kg: float = 0.0,
    magnetic_pressure_Pa: float = 0.0,
    conductivity_S_m: float = 0.0,
    interaction_thickness_m: float = 0.0,
    idealized_used: bool = False,
    max_current_density_A_m2: float = 1e7,
    max_current_A: float = 1e7,
    max_voltage_V: float = 1e5,
    max_ohmic_power_W: float = 1e9,
    max_total_power_W: float = 1e9,
    max_onboard_gross_mass_kg: float = 1e6,
    max_magnetic_pressure_Pa: float = 1e7,
) -> list[str]:
    flags: list[str] = []
    if idealized_used:
        flags.append("IDEALIZED_PRESET_USED")
    if conductivity_S_m <= 1e-4:
        flags.append("CONDUCTIVITY_LOW")
    if interaction_thickness_m < 0.01:
        flags.append("THIN_LAYER_PENALTY")
    if abs(current_density_A_m2) > max_current_density_A_m2:
        flags.append("CURRENT_DENSITY_EXTREME")
        flags.append("REQUIRED_CURRENT_EXTREME")
    if abs(current_A) > max_current_A:
        flags.append("CURRENT_EXTREME")
    if abs(voltage_V) > max_voltage_V:
        flags.append("VOLTAGE_EXTREME")
    if ohmic_power_W > max_ohmic_power_W or total_power_W > max_total_power_W:
        flags.append("REQUIRED_POWER_EXTREME")
    if gross_mass_kg > max_onboard_gross_mass_kg:
        flags.append("INFEASIBLE_HOVER_GAP")
    if magnetic_pressure_Pa > max_magnetic_pressure_Pa:
        flags.append("MAGNETIC_STRESS_EXTREME")
    return flags
