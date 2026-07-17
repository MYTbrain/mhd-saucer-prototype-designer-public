import math


def mhd_pressure(
    J_A_m2: float,
    B_T: float,
    delta_m: float,
    eta: float = 1.0,
    theta_rad: float = math.pi / 2,
) -> float:
    """Return reduced-order MHD pressure in pascals."""
    if delta_m < 0:
        raise ValueError("delta_m cannot be negative")
    if not 0 <= eta <= 1:
        raise ValueError("eta must be in [0, 1]")
    return eta * J_A_m2 * B_T * delta_m * math.sin(theta_rad)


def required_current_density(
    pressure_Pa: float,
    B_T: float,
    delta_m: float,
    eta: float = 1.0,
    theta_rad: float = math.pi / 2,
) -> float:
    denom = eta * B_T * delta_m * math.sin(theta_rad)
    if denom <= 0:
        raise ValueError(
            "B, delta, eta, and sin(theta) must produce a positive denominator"
        )
    return pressure_Pa / denom


def thrust_from_pressure(pressure_Pa: float, area_m2: float) -> float:
    if area_m2 < 0:
        raise ValueError("area_m2 cannot be negative")
    return pressure_Pa * area_m2


def bench_cell_force(
    current_A: float, B_T: float, path_length_m: float, eta: float = 1.0
) -> float:
    """Approximate cross-field bench-cell force F ~= eta I B l."""
    if not 0 <= eta <= 1:
        raise ValueError("eta must be in [0, 1]")
    return eta * current_A * B_T * path_length_m
