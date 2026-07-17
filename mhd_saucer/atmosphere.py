import math


def simple_density_kg_m3(altitude_m: float) -> float:
    """Crude exponential atmosphere suitable only for first-pass scaling."""
    rho0 = 1.225
    scale_height_m = 8500.0
    return rho0 * math.exp(-max(altitude_m, 0.0) / scale_height_m)


def dynamic_pressure_Pa(density_kg_m3: float, velocity_m_s: float) -> float:
    return 0.5 * density_kg_m3 * velocity_m_s**2


def drag_force_N(
    density_kg_m3: float,
    velocity_m_s: float,
    cd: float,
    area_m2: float,
    drag_reduction_factor: float = 1.0,
) -> float:
    if cd < 0 or area_m2 < 0 or drag_reduction_factor < 0:
        raise ValueError("cd, area, and drag_reduction_factor must be non-negative")
    return (
        dynamic_pressure_Pa(density_kg_m3, velocity_m_s)
        * cd
        * area_m2
        * drag_reduction_factor
    )
