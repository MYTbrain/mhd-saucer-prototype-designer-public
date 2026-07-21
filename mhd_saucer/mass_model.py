from dataclasses import dataclass


@dataclass(frozen=True)
class MassBreakdown:
    dry_mass_kg: float
    field_mass_kg: float
    plasma_system_mass_kg: float
    current_drive_mass_kg: float
    thermal_mass_kg: float
    instrumentation_mass_kg: float
    tether_supported_mass_kg: float
    power_buffer_mass_kg: float
    onboard_power_mass_kg: float
    margin_mass_kg: float

    @property
    def onboard_without_power_kg(self) -> float:
        return (
            self.dry_mass_kg
            + self.field_mass_kg
            + self.plasma_system_mass_kg
            + self.current_drive_mass_kg
            + self.thermal_mass_kg
            + self.instrumentation_mass_kg
            + self.tether_supported_mass_kg
            + self.power_buffer_mass_kg
            + self.margin_mass_kg
        )

    @property
    def gross_untethered_kg(self) -> float:
        return self.onboard_without_power_kg + self.onboard_power_mass_kg


def thermal_mass_from_waste_heat(
    power_W: float,
    duration_s: float,
    heat_capacity_J_kg_K: float = 900.0,
    delta_T_allow_K: float = 100.0,
) -> float:
    """Coarse heat-storage mass. Not a radiator design."""
    if power_W <= 0 or duration_s <= 0:
        return 0.0
    if heat_capacity_J_kg_K <= 0 or delta_T_allow_K <= 0:
        raise ValueError("heat capacity and delta T must be positive")
    return power_W * duration_s / (heat_capacity_J_kg_K * delta_T_allow_K)
