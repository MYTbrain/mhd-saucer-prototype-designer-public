from .constants import MU0


def magnetic_pressure(B_T: float) -> float:
    return B_T**2 / (2.0 * MU0)


def magnetic_energy(B_T: float, field_volume_m3: float) -> float:
    if field_volume_m3 < 0:
        raise ValueError("field_volume_m3 cannot be negative")
    return magnetic_pressure(B_T) * field_volume_m3


def rough_field_system_mass(
    B_T: float, active_area_m2: float, coefficient_kg_per_T_m2: float
) -> float:
    """Placeholder field-system mass model for optimizer trade studies."""
    if active_area_m2 < 0 or coefficient_kg_per_T_m2 < 0:
        raise ValueError("area and coefficient must be non-negative")
    return coefficient_kg_per_T_m2 * abs(B_T) * active_area_m2


def rough_resistive_coil_power(
    B_T: float, active_area_m2: float, coefficient_W_per_T2_m2: float
) -> float:
    if active_area_m2 < 0 or coefficient_W_per_T2_m2 < 0:
        raise ValueError("area and coefficient must be non-negative")
    return coefficient_W_per_T2_m2 * (B_T**2) * active_area_m2
