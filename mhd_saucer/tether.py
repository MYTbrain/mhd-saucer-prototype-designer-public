from dataclasses import dataclass


@dataclass(frozen=True)
class TetherResult:
    resistance_ohm: float
    voltage_drop_V: float
    power_loss_W: float
    supported_mass_kg: float


def tether_result(
    current_A: float,
    length_m: float,
    resistance_ohm_per_m: float,
    linear_mass_kg_m: float,
    supported_fraction: float,
) -> TetherResult:
    if length_m < 0 or resistance_ohm_per_m < 0 or linear_mass_kg_m < 0:
        raise ValueError("length, resistance, and mass density must be non-negative")
    if not 0 <= supported_fraction <= 1:
        raise ValueError("supported_fraction must be in [0, 1]")
    resistance = length_m * resistance_ohm_per_m
    voltage_drop = current_A * resistance
    power_loss = current_A**2 * resistance
    supported_mass = length_m * linear_mass_kg_m * supported_fraction
    return TetherResult(resistance, voltage_drop, power_loss, supported_mass)
