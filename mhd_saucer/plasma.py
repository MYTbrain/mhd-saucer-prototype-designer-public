from .constants import E_CHARGE, EPS0, M_E
import math


def conductivity_from_density_mobility(
    electron_density_m3: float,
    electron_mobility_m2_Vs: float,
    ion_density_m3: float = 0.0,
    ion_mobility_m2_Vs: float = 0.0,
) -> float:
    if electron_density_m3 < 0 or ion_density_m3 < 0:
        raise ValueError("densities must be non-negative")
    if electron_mobility_m2_Vs < 0 or ion_mobility_m2_Vs < 0:
        raise ValueError("mobilities must be non-negative")
    return E_CHARGE * (
        electron_density_m3 * electron_mobility_m2_Vs
        + ion_density_m3 * ion_mobility_m2_Vs
    )


def plasma_frequency_Hz(electron_density_m3: float) -> float:
    if electron_density_m3 < 0:
        raise ValueError("electron_density_m3 must be non-negative")
    omega = math.sqrt(electron_density_m3 * E_CHARGE**2 / (EPS0 * M_E))
    return omega / (2.0 * math.pi)


def electron_cyclotron_frequency_Hz(B_T: float) -> float:
    # 27.99 GHz/T
    return 27.99e9 * B_T


def hall_parameter_from_mobility(mobility_m2_Vs: float, B_T: float) -> float:
    return mobility_m2_Vs * B_T
