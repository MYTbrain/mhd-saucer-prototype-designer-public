from mhd_saucer.solver import PrototypeConfig, solve_prototype


def test_solver_returns_positive_force():
    cfg = PrototypeConfig(diameter_m=0.3, target_pressure_Pa=100.0)
    sol = solve_prototype(cfg)
    assert sol.thrust_N > 0
    assert sol.pressure_Pa == 100.0
    assert sol.current_A > 0
    assert sol.total_external_power_W > 0


def test_tethered_mode_flag():
    cfg = PrototypeConfig(
        diameter_m=0.3, target_pressure_Pa=100.0, power_architecture="tethered_external"
    )
    sol = solve_prototype(cfg)
    assert "TETHERED_POWER" in sol.flags


def test_untethered_has_power_mass():
    cfg = PrototypeConfig(
        diameter_m=0.3, target_pressure_Pa=100.0, power_architecture="onboard_battery"
    )
    sol = solve_prototype(cfg)
    assert sol.onboard_power_mass_kg > 0
