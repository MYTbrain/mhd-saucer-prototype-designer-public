import math


def disk_area(diameter_m: float) -> float:
    if diameter_m <= 0:
        raise ValueError("diameter_m must be positive")
    return math.pi * (diameter_m / 2.0) ** 2


def active_area(diameter_m: float, active_fraction: float) -> float:
    if not 0 < active_fraction <= 1:
        raise ValueError("active_fraction must be in (0, 1]")
    return disk_area(diameter_m) * active_fraction


def required_pressure(force_N: float, area_m2: float) -> float:
    if area_m2 <= 0:
        raise ValueError("area_m2 must be positive")
    return force_N / area_m2


def equivalent_lift_mass(force_N: float, g_m_s2: float = 9.80665) -> float:
    return force_N / g_m_s2
