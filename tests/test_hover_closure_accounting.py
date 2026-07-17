import math

import pytest

from mhd_saucer.hover_closure.accounting import ClosureMassOracle
from mhd_saucer.hover_closure.planner import StudyConfig, generate_architecture_cases


def _case(power_key="tethered_external", magnetic_key="ndfeb_halbach"):
    config = StudyConfig(
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=(magnetic_key,),
        current_drive_keys=("direct_electrodes",),
        power_keys=(power_key,),
        scenario_ids=("nominal",),
        include_scaling_reference=False,
        dense_branch_scan=False,
    )
    return generate_architecture_cases(config)[0][0]


def _zero_force_solution(power_key="tethered_external"):
    oracle = ClosureMassOracle(_case(power_key), 0.0)
    return oracle.assemble(oracle.case.vehicle.dry_mass_kg)


def test_complete_mass_and_power_ledgers_reassemble_exactly():
    solution = _zero_force_solution()
    mass = solution.mass
    expected_mass = (
        mass.dry_structure_kg
        + mass.electrodes_kg
        + mass.magnetic_system_kg
        + mass.plasma_system_kg
        + mass.current_drive_kg
        + mass.controls_kg
        + mass.instrumentation_kg
        + mass.tether_supported_kg
        + mass.buffer_kg
        + mass.thermal_kg
        + mass.onboard_source_kg
        + mass.reserve_kg
        + mass.margin_kg
    )
    assert math.isclose(expected_mass, mass.complete_mass_kg, rel_tol=1e-12)
    power = solution.power
    expected_peak = (
        power.bulk_ohmic_W
        + power.terminal_W
        + power.plasma_sustain_W
        + power.magnet_peak_W
        + power.magnet_cryogenic_W
        + power.conversion_loss_W
        + power.thermal_support_W
        + power.tether_loss_W
        + power.auxiliary_W
    )
    assert math.isclose(expected_peak, power.source_peak_W, rel_tol=1e-12)
    assert math.isclose(
        power.source_energy_J,
        power.source_average_W * solution.thermal.duration_s,
        rel_tol=1e-12,
    )


def test_internal_and_magnetic_bookkeeping_never_become_external_lift():
    solution = _zero_force_solution()
    assert solution.force.internal_force_counted_N == 0.0
    assert solution.force.magnetic_pressure_counted_as_lift_N == 0.0
    assert solution.momentum.internal_reaction_excluded is True
    assert solution.force.sigma_B2_delta_S_T2 > 0.0


def test_complete_magnetic_terminal_control_and_energy_ledgers_are_explicit():
    solution = _zero_force_solution()
    assert solution.magnetic.stored_field_energy_J > 0.0
    assert solution.magnetic.magnetic_pressure_Pa > 0.0
    assert solution.magnetic.stress_margin_Pa > 0.0
    assert solution.magnetic.magnet_mass_kg == solution.mass.magnetic_system_kg
    assert solution.magnetic.peak_power_W == solution.power.magnet_peak_W
    assert solution.magnetic.average_power_W == solution.power.magnet_average_W
    assert (
        solution.magnetic.cryogenic_cooling_power_W == solution.power.magnet_cryogenic_W
    )

    terminal = solution.terminal_current_closure
    assert terminal.current_area_m2 > 0.0
    assert terminal.current_path_m > 0.0
    assert terminal.return_path_included is True
    assert terminal.terminal_loss_W == solution.power.terminal_W
    assert terminal.closure_assumption_status == "modeled_geometry_requires_measurement"

    assert solution.control.controls_mass_kg == solution.mass.controls_kg
    assert solution.control.instrumentation_mass_kg == solution.mass.instrumentation_kg
    assert solution.control.auxiliary_power_W == solution.power.auxiliary_W
    assert solution.control.shielding_and_communications_included is True

    source = solution.energy_source
    assert source.architecture_mode == "externally_powered_laboratory_tethered"
    assert source.onboard_source_required is False
    assert source.onboard_source_mass_kg == 0.0
    assert source.peak_power_W == solution.power.source_peak_W
    assert source.average_power_W == solution.power.source_average_W
    assert source.required_energy_J == solution.power.source_energy_J


def test_tethered_and_onboard_source_mass_are_separate():
    tethered = _zero_force_solution("tethered_external")
    onboard = _zero_force_solution("onboard_battery")
    assert tethered.mass.onboard_source_kg == 0.0
    assert onboard.mass.onboard_source_kg > 0.0
    assert tethered.mass.tether_supported_kg > 0.0
    assert onboard.mass.tether_supported_kg == 0.0
    assert tethered.tether.tether_present is True
    assert tethered.tether.external_power_supply_mass_included is False
    assert tethered.tether.tether_loss_included is True
    assert tethered.tether.supported_tether_mass_included is True
    assert tethered.tether.measurement_contamination_flags
    assert onboard.tether.tether_present is False
    assert onboard.tether.measurement_contamination_flags == ()


@pytest.mark.parametrize(
    ("power_key", "expected_mode", "onboard_required"),
    [
        ("tethered_external", "externally_powered_laboratory_tethered", False),
        (
            "hybrid_tether_capacitor",
            "externally_powered_tethered_with_onboard_buffer",
            False,
        ),
        ("onboard_pulse", "onboard_burst", True),
        ("onboard_battery", "onboard_sustained", True),
    ],
)
def test_operating_modes_and_onboard_energy_semantics_are_not_collapsed(
    power_key, expected_mode, onboard_required
):
    case = _case(power_key)
    solution = _zero_force_solution(power_key)
    assert case.operating_mode == expected_mode
    assert solution.energy_source.architecture_mode == expected_mode
    assert solution.energy_source.onboard_source_required is onboard_required
    assert (solution.energy_source.onboard_source_mass_kg > 0.0) is onboard_required


def test_sustained_mode_has_explicit_unquantified_steady_heat_rejection():
    sustained = _zero_force_solution("onboard_battery")
    assert sustained.thermal.steady_rejection_capacity_W == 0.0
    assert sustained.thermal.steady_rejection_margin_W == pytest.approx(
        -sustained.thermal.waste_heat_W
    )
    assert (
        sustained.thermal.steady_rejection_status
        == "unquantified_rejection_system_blocks_sustained_closure"
    )
    assert "STEADY_HEAT_REJECTION_UNQUANTIFIED" in sustained.capacity.outcome_codes


def test_unknown_system_burdens_and_external_transfer_block_physical_acceptance():
    case = _case()
    solution = _zero_force_solution()
    assert case.unresolved_categorical_burdens
    assert solution.capacity.physically_valid is False
    assert "UNQUANTIFIED_SYSTEM_BURDENS" in solution.capacity.outcome_codes
    assert "EXTERNAL_FORCE_TRANSFER_UNVERIFIED" in solution.capacity.outcome_codes
    assert solution.momentum.external_force_transfer_known is False


def test_coil_average_and_hts_cryogenic_power_are_not_conflated():
    pulsed = _case(magnetic_key="pulsed_copper_coil")
    assert pulsed.magnet_peak_power_W > pulsed.magnet_average_power_W > 0.0
    assert pulsed.magnet_cryogenic_power_W == 0.0
    pulsed_solution = ClosureMassOracle(pulsed, 0.0).assemble(
        pulsed.vehicle.dry_mass_kg
    )
    assert pulsed_solution.power.source_average_W < pulsed_solution.power.source_peak_W
    assert pulsed_solution.power.source_energy_J == pytest.approx(
        pulsed_solution.power.source_average_W * pulsed.duration_s
    )
    hts = _case(magnetic_key="hts_superconducting")
    assert hts.magnet_peak_power_W == 0.0
    assert hts.magnet_average_power_W == 0.0
    assert hts.magnet_cryogenic_power_W > 0.0
    hts_solution = ClosureMassOracle(hts, 0.0).assemble(hts.vehicle.dry_mass_kg)
    assert hts_solution.power.magnet_peak_W == 0.0
    assert hts_solution.power.magnet_average_W == 0.0
    assert hts_solution.power.magnet_cryogenic_W == hts.magnet_cryogenic_power_W
