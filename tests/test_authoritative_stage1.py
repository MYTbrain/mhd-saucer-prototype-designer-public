from dataclasses import FrozenInstanceError

import pytest

from mhd_saucer.authoritative_package import load_authoritative_package
from mhd_saucer.canonical_model_v3 import (
    ElectricalGeometryV3,
    ForceGeometryV3,
    average_power_W_from_energy,
    bulk_power_W_from_current_density,
    bulk_power_W_from_i2r,
    bulk_power_W_from_iv,
    bulk_resistance_ohm,
    bulk_voltage_V,
    force_N,
    pulse_energy_J,
    total_current_A,
)
from mhd_saucer.golden_validation import (
    GOLDEN_CASES_PATH,
    GoldenValidationError,
    validate_golden_cases,
)
from mhd_saucer.pilot_program import load_pilot_program
from mhd_saucer.scientific_state import (
    LEGACY_MODEL_DISPOSITION,
    LEGACY_MODEL_IS_AUTHORITATIVE,
    SCIENTIFIC_STATE_PATH,
    ScientificStateError,
    load_scientific_state,
)


@pytest.fixture(scope="module")
def package():
    return load_authoritative_package()


def test_scientific_state_exact_match_and_no_build_lock(package):
    state = load_scientific_state(package)

    assert state.model_version == "3.0.0"
    assert state.schema_version == "3.0.0"
    assert state.decision_policy_version == "3.0.0"
    assert state.production_outcome == "real_diagnostic_data_required"
    assert state.physical_build_state == "locked_not_authorized"
    assert state.physical_build_authorized is False
    assert state.provisional_checkout_pressure_Pa == 20.0
    assert state.provisional_checkout_area_min_m2 == 0.05
    assert state.provisional_checkout_area_max_m2 == 0.1
    assert state.provisional_checkout_force_min_N == 1.0
    assert state.provisional_checkout_force_max_N == 2.0
    assert state.confirmatory_boundary_state == "unresolved"
    assert state.confirmatory_boundary_pressure_Pa is None
    assert state.source_pdf_count == 0
    assert state.restricted_document_count == 0
    assert state.accepted_state_changed is False

    with pytest.raises(FrozenInstanceError):
        state.physical_build_authorized = True


def test_scientific_state_fails_closed_if_canonical_outcome_changes(package):
    class TamperedStatePackage:
        validation = package.validation

        def read_json(self, logical_path):
            value = package.read_json(logical_path)
            if logical_path == SCIENTIFIC_STATE_PATH:
                value["terminal_scientific_outcome"] = "changed"
            return value

    with pytest.raises(ScientificStateError, match="embedded scientific state"):
        load_scientific_state(TamperedStatePackage())


def test_canonical_v3_identities_keep_force_and_electrical_geometry_separate():
    force_geometry = ForceGeometryV3(
        force_area_m2=0.05,
        interaction_thickness_m=0.05,
        interaction_volume_m3=0.0025,
    )
    electrical_geometry = ElectricalGeometryV3(
        current_area_m2=0.01,
        current_path_length_m=0.2,
        electrical_volume_m3=0.002,
    )
    current = total_current_A(100.0, electrical_geometry.current_area_m2)
    resistance = bulk_resistance_ohm(
        electrical_geometry.current_path_length_m,
        10.0,
        electrical_geometry.current_area_m2,
    )
    voltage = bulk_voltage_V(current, resistance)
    power = bulk_power_W_from_iv(current, voltage)

    assert force_geometry.force_area_m2 != electrical_geometry.current_area_m2
    assert current == 1.0
    assert resistance == 2.0
    assert voltage == 2.0
    assert power == bulk_power_W_from_i2r(current, resistance)
    assert power == bulk_power_W_from_current_density(
        100.0, electrical_geometry.electrical_volume_m3, 10.0
    )
    assert force_N(20.0, 0.05) == 1.0
    assert force_N(20.0, 0.1) == 2.0
    assert pulse_energy_J(power, 0.1) == 0.2
    assert average_power_W_from_energy(0.2, 2.0) == 0.4


def test_all_19_golden_cases_and_identities_pass(package):
    report = validate_golden_cases(package)

    assert report.passed is True
    assert report.case_count == 19
    assert report.unique_case_count == 19
    assert report.mapped_case_count == 19
    assert report.identity_check_count == 190
    assert report.shared_field_mismatch_count == 0
    assert report.failures == ()


def test_golden_validator_fails_closed_on_differential_result(package):
    class TamperedGoldenPackage:
        def read_csv(self, logical_path):
            rows = [dict(row) for row in package.read_csv(logical_path)]
            if logical_path == GOLDEN_CASES_PATH:
                rows[0]["bulk_voltage_V"] = "999"
            return tuple(rows)

    with pytest.raises(GoldenValidationError):
        validate_golden_cases(TamperedGoldenPackage())


def test_pilot_contract_inventory_and_missing_control_logic(package):
    pilot = load_pilot_program(package)

    assert len(pilot.measurement_groups) == 8
    assert len(pilot.required_data_tables) == 8
    assert len(pilot.mandatory_controls) == 10
    assert len(pilot.human_institutional_inputs) == 5
    assert len(pilot.invalid_state_reasons) == 3
    assert (
        pilot.summary.repeat_planning
        == "derived_from_measured_pilot_variance_not_fixed"
    )
    assert pilot.summary.artifact_acceptance_logic == (
        "signal_LCB > artifact_UCB + practical_margin"
    )
    assert pilot.summary.production_outcome == "real_diagnostic_data_required"
    assert pilot.summary.physical_build_state == "locked_not_authorized"
    assert pilot.summary.physical_build_authorized is False
    assert pilot.summary.construction_guidance == "none"
    assert pilot.summary.confirmatory_pressure_Pa is None

    all_controls = {control.control_type for control in pilot.mandatory_controls}
    assert pilot.missing_controls(all_controls) == ()
    assert pilot.missing_controls(all_controls - {"b_off"}) == ("b_off",)


def test_existing_reduced_model_is_explicitly_not_authoritative():
    assert LEGACY_MODEL_IS_AUTHORITATIVE is False
    assert LEGACY_MODEL_DISPOSITION == "legacy_idealized_exploratory_not_authoritative"
