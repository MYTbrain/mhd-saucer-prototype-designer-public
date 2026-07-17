from .constants import G0
from .geometry import active_area


def force_for_pressure(
    diameter_m: float, pressure_Pa: float, active_fraction: float = 1.0
) -> float:
    return pressure_Pa * active_area(diameter_m, active_fraction)


def lift_mass_for_pressure(
    diameter_m: float,
    pressure_Pa: float,
    active_fraction: float = 1.0,
    g_m_s2: float = G0,
) -> float:
    return force_for_pressure(diameter_m, pressure_Pa, active_fraction) / g_m_s2


def scaling_table(
    diameters_m: list[float], pressures_Pa: list[float], active_fraction: float = 1.0
) -> list[dict]:
    rows = []
    for diameter in diameters_m:
        row = {"diameter_m": diameter}
        for pressure in pressures_Pa:
            row[f"force_at_{pressure:g}_Pa_N"] = force_for_pressure(
                diameter, pressure, active_fraction
            )
            row[f"lift_mass_at_{pressure:g}_Pa_kg"] = lift_mass_for_pressure(
                diameter, pressure, active_fraction
            )
        rows.append(row)
    return rows
