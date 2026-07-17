import math

from mhd_saucer.solver import PrototypeConfig, solve_prototype


def assert_finite_solution(sol):
    values = [
        sol.active_area_m2,
        sol.pressure_Pa,
        sol.thrust_N,
        sol.required_current_density_A_m2,
        sol.electric_field_V_m,
        sol.voltage_V,
        sol.current_A,
        sol.ohmic_power_W,
        sol.total_external_power_W,
        sol.onboard_power_mass_kg,
        sol.thermal_mass_kg,
        sol.tethered_onboard_mass_kg,
        sol.untethered_gross_mass_kg,
        sol.hover.force_margin_tethered_N,
        sol.hover.force_margin_untethered_N,
        sol.hover.lift_mass_equivalent_kg,
    ]
    assert all(math.isfinite(value) for value in values)


def test_extreme_hover_gap_configuration_does_not_overflow():
    cfg = PrototypeConfig(
        diameter_m=0.3,
        dry_mass_kg=1e120,
        target_pressure_Pa=None,
        solve_hover_pressure=True,
        B_T=1e-12,
        sigma_S_m=1e-300,
        interaction_thickness_m=1e-12,
        coupling_efficiency=0.001,
        power_architecture="onboard_battery",
        specific_energy_Wh_kg=0.001,
        specific_power_W_kg=0.001,
        power_electronics_specific_power_W_kg=0.001,
        max_current_density_A_m2=1e12,
        max_current_A=1e12,
        max_voltage_V=1e12,
        max_ohmic_power_W=1e12,
        max_total_power_W=1e12,
        max_onboard_gross_mass_kg=1e6,
    )

    sol = solve_prototype(cfg)

    assert_finite_solution(sol)
    assert "INFEASIBLE_HOVER_GAP" in sol.flags
    assert "REQUIRED_CURRENT_EXTREME" in sol.flags


def test_infeasible_configuration_returns_flagged_solution():
    cfg = PrototypeConfig(
        diameter_m=0.3,
        target_pressure_Pa=1e80,
        B_T=0.01,
        sigma_S_m=1e-20,
        interaction_thickness_m=1e-6,
        coupling_efficiency=0.001,
        current_path_m=10.0,
        power_architecture="tethered_external",
        max_current_density_A_m2=1e9,
        max_current_A=1e5,
        max_voltage_V=1e4,
        max_ohmic_power_W=1e6,
        max_total_power_W=1e6,
    )

    sol = solve_prototype(cfg)

    assert_finite_solution(sol)
    assert {
        "REQUIRED_CURRENT_EXTREME",
        "CURRENT_EXTREME",
        "VOLTAGE_EXTREME",
        "REQUIRED_POWER_EXTREME",
    }.issubset(set(sol.flags))
