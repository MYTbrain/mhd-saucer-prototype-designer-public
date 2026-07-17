def electric_field_from_current_density(J_A_m2: float, sigma_S_m: float) -> float:
    if sigma_S_m <= 0:
        raise ValueError("conductivity must be positive")
    return J_A_m2 / sigma_S_m


def voltage_from_field(E_V_m: float, path_m: float) -> float:
    if path_m < 0:
        raise ValueError("path_m cannot be negative")
    return E_V_m * path_m


def total_current(J_A_m2: float, area_m2: float) -> float:
    if area_m2 < 0:
        raise ValueError("area_m2 cannot be negative")
    return J_A_m2 * area_m2


def ohmic_power(
    area_m2: float, delta_m: float, J_A_m2: float, sigma_S_m: float
) -> float:
    if area_m2 < 0 or delta_m < 0:
        raise ValueError("area and delta must be non-negative")
    if sigma_S_m <= 0:
        raise ValueError("conductivity must be positive")
    return area_m2 * delta_m * (J_A_m2**2) / sigma_S_m


def required_ohmic_power(
    area_m2: float,
    required_pressure_Pa: float,
    sigma_S_m: float,
    B_T: float,
    delta_m: float,
    eta: float = 1.0,
    sin_theta: float = 1.0,
) -> float:
    denom = (eta**2) * sigma_S_m * (B_T**2) * delta_m * (sin_theta**2)
    if denom <= 0:
        raise ValueError("denominator must be positive")
    return area_m2 * (required_pressure_Pa**2) / denom


def source_mass_from_power_and_energy(
    power_W: float,
    duration_s: float,
    specific_energy_Wh_kg: float,
    specific_power_W_kg: float,
) -> float:
    """Return onboard source mass governed by energy or power limit, whichever is larger."""
    if power_W < 0 or duration_s < 0:
        raise ValueError("power and duration must be non-negative")
    if specific_energy_Wh_kg <= 0 or specific_power_W_kg <= 0:
        raise ValueError("specific energy and specific power must be positive")
    energy_Wh = power_W * duration_s / 3600.0
    mass_energy = energy_Wh / specific_energy_Wh_kg
    mass_power = power_W / specific_power_W_kg
    return max(mass_energy, mass_power)
