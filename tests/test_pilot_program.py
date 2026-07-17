from mhd_saucer.authoritative_package import load_authoritative_package
from mhd_saucer.pilot_program import (
    PILOT_INVALID_STATE_CATEGORIES,
    load_pilot_program,
)


def pilot_program():
    return load_pilot_program(load_authoritative_package())


def test_pilot_inventory_and_invalid_state_categories_are_complete():
    pilot = pilot_program()

    assert len(pilot.measurement_groups) == 8
    assert len(pilot.required_data_tables) == 8
    assert len(pilot.mandatory_controls) == 10
    assert len(pilot.human_institutional_inputs) == 5
    assert {category[0] for category in PILOT_INVALID_STATE_CATEGORIES} == {
        "missing_b_i_states",
        "state_imbalance",
        "insufficient_repeats",
        "missing_timing_validation",
        "missing_calibration",
        "corrupted_channels",
        "missing_controls",
        "missing_closure_data",
        "missing_terminal_burden",
        "missing_pilot_variance",
        "missing_institutional_review",
    }


def test_missing_control_and_institutional_checks_are_fail_closed():
    pilot = pilot_program()

    assert len(pilot.missing_controls(())) == 10
    assert len(pilot.missing_controls(("b_off",))) == 9
    assert len(pilot.missing_institutional_inputs(())) == 5
    assert len(pilot.missing_institutional_inputs(("PILOT-HUMAN-001",))) == 4


def test_information_priorities_map_current_uncertainties_without_authorizing_build():
    pilot = pilot_program()
    unresolved = (
        "TERMINAL_VOLTAGE_INTERVAL_UNRESOLVED",
        "SHEATH_BURDEN_INTERVAL_UNRESOLVED",
        "CURRENT_CLOSURE_INTERVAL_UNRESOLVED",
        "PILOT_NOISE_UNRESOLVED",
    )

    priorities = pilot.information_priorities(unresolved)

    assert priorities[0].measurement_group == "terminal_burden_components"
    assert priorities[0].match_count == 2
    assert {priority.measurement_group for priority in priorities} == {
        "terminal_burden_components",
        "current_path_and_closure",
        "large_area_force_noise_and_drift",
    }
    assert pilot.summary.physical_build_state == "locked_not_authorized"
    assert pilot.summary.physical_build_authorized is False
