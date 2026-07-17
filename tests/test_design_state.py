from dataclasses import replace

from mhd_saucer.design_state import (
    CURRENT_DESIGN_SIGNATURE_KEYS,
    candidate_differs_from_live,
    candidate_live_control_values,
    current_design_signature,
)
from mhd_saucer.solver import PrototypeConfig, solve_prototype


def _state() -> dict[str, object]:
    return {key: index + 1 for index, key in enumerate(CURRENT_DESIGN_SIGNATURE_KEYS)}


def test_current_design_signature_changes_for_every_dependency():
    baseline = _state()
    baseline_signature = current_design_signature(baseline)

    for key in CURRENT_DESIGN_SIGNATURE_KEYS:
        changed = dict(baseline)
        changed[key] = f"changed-{key}"
        assert current_design_signature(changed) != baseline_signature

    assert {"optimization_target", "use_log_diameter_axis", "test_goal_key"}.issubset(
        CURRENT_DESIGN_SIGNATURE_KEYS
    )


def test_selected_candidate_and_live_design_are_distinguishable():
    candidate = {
        "diameter_m": 2.0,
        "active_area_fraction": 0.6,
        "B_T": 1.2,
        "sigma_S_m": 40.0,
    }
    live = {
        "diameter": 2.0,
        "active_fraction": 0.6,
        "B": 1.2,
        "sigma": 40.0,
    }

    assert not candidate_differs_from_live(candidate, live)
    assert candidate_differs_from_live(candidate, live | {"diameter": 4.0})
    assert candidate_live_control_values(candidate)["diameter"] == 2.0


def test_current_solver_dependencies_recompute_from_changed_inputs():
    base = PrototypeConfig(
        diameter_m=1.0,
        active_area_fraction=0.5,
        dry_mass_kg=10.0,
        target_pressure_Pa=100.0,
        B_T=0.8,
        sigma_S_m=40.0,
    )
    solved = solve_prototype(base)
    larger = solve_prototype(replace(base, diameter_m=2.0))
    more_area = solve_prototype(replace(base, active_area_fraction=0.8))
    more_pressure = solve_prototype(replace(base, target_pressure_Pa=200.0))
    more_mass = solve_prototype(replace(base, dry_mass_kg=20.0))
    more_field = solve_prototype(replace(base, B_T=1.2))
    more_conductive = solve_prototype(replace(base, sigma_S_m=80.0))
    thicker = solve_prototype(replace(base, interaction_thickness_m=0.2))
    better_coupled = solve_prototype(replace(base, coupling_efficiency=0.6))

    assert larger.active_area_m2 > solved.active_area_m2
    assert larger.hover.lift_mass_equivalent_kg > solved.hover.lift_mass_equivalent_kg
    assert (
        more_area.hover.lift_mass_equivalent_kg > solved.hover.lift_mass_equivalent_kg
    )
    assert more_pressure.thrust_N > solved.thrust_N
    assert (
        more_pressure.hover.lift_mass_equivalent_kg
        > solved.hover.lift_mass_equivalent_kg
    )
    assert (
        more_mass.hover.force_margin_tethered_N < solved.hover.force_margin_tethered_N
    )
    assert (
        more_field.required_current_density_A_m2 < solved.required_current_density_A_m2
    )
    assert more_field.ohmic_power_W < solved.ohmic_power_W
    assert more_conductive.ohmic_power_W < solved.ohmic_power_W
    assert thicker.required_current_density_A_m2 < solved.required_current_density_A_m2
    assert thicker.ohmic_power_W < solved.ohmic_power_W
    assert (
        better_coupled.required_current_density_A_m2
        < solved.required_current_density_A_m2
    )
    assert better_coupled.ohmic_power_W < solved.ohmic_power_W
