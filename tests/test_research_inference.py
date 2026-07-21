from __future__ import annotations

import copy

import pytest

from mhd_saucer.presets import load_all_presets
from mhd_saucer.research_frontier import load_research_frontier
from mhd_saucer.research_inference import (
    EVIDENCE_BINDINGS,
    build_candidate_research_translation,
    preset_default_audits,
    preset_translation_inventory,
    validate_translation_catalog,
)


@pytest.fixture(scope="module")
def snapshot():
    return load_research_frontier()


@pytest.fixture(scope="module")
def default_audits(snapshot):
    return preset_default_audits(snapshot, load_all_presets())


def test_every_mapped_technology_id_exists_in_the_bundled_atlas(snapshot):
    history_ids = set(snapshot.technology_history["technology_id"])
    mapped_ids = {
        spec.technology_id
        for spec in EVIDENCE_BINDINGS
        if spec.technology_id is not None
    }

    assert mapped_ids
    assert mapped_ids <= history_ids
    validate_translation_catalog(snapshot)

    inventory = preset_translation_inventory(snapshot)
    inventory_ids = {
        technology_id
        for joined_ids in inventory["technology_ids"]
        for technology_id in str(joined_ids).split(";")
        if technology_id
    }
    assert inventory_ids == mapped_ids


def test_preset_nominals_are_compared_to_like_quantity_bounds(default_audits):
    hot_k = default_audits[
        (default_audits["choice_key"] == "potassium_seeded_hot_air")
        & (default_audits["parameter_id"] == "sigma_S_m")
    ].set_index("technology_id")

    assert set(hot_k.index) == {"I04-SEED-K2025", "I04-SEED-AVCO10"}
    assert set(hot_k["candidate_field"]) == {"sigma_S_m"}
    assert set(hot_k["candidate_value"]) == {40.0}
    assert hot_k.loc["I04-SEED-K2025", "evidence_low"] == pytest.approx(4.3325)
    assert hot_k.loc["I04-SEED-K2025", "evidence_high"] == pytest.approx(6.0597)
    assert hot_k.loc["I04-SEED-AVCO10", "evidence_low"] == pytest.approx(10.0)
    assert hot_k.loc["I04-SEED-AVCO10", "evidence_high"] == pytest.approx(10.0)
    assert set(hot_k["comparison"]) == {"ABOVE_REPORTED_RANGE"}

    segmented = default_audits[
        (default_audits["choice_key"] == "segmented_electrodes")
        & (default_audits["parameter_id"] == "current_density_A_m2")
    ].iloc[0]
    assert segmented["candidate_field"] == "max_current_density_A_m2"
    assert segmented["candidate_value"] == pytest.approx(5.0e6)
    assert segmented["evidence_low"] == pytest.approx(7000.0)
    assert segmented["evidence_high"] == pytest.approx(7000.0)
    assert segmented["comparison"] == "ABOVE_REPORTED_RANGE"

    halbach = default_audits[
        (default_audits["choice_key"] == "ndfeb_halbach")
        & (default_audits["parameter_id"] == "B_T")
    ].iloc[0]
    assert halbach["candidate_value"] == pytest.approx(0.8)
    assert halbach["comparison"] == "WITHIN_REPORTED_RANGE"

    pulse = default_audits[
        (default_audits["choice_key"] == "onboard_pulse")
        & (default_audits["parameter_id"] == "specific_power_W_kg")
    ].iloc[0]
    assert pulse["candidate_value"] == pytest.approx(10_000.0)
    assert pulse["evidence_low"] == pytest.approx(9_070.0)
    assert pulse["evidence_high"] == pytest.approx(14_500.0)
    assert pulse["comparison"] == "WITHIN_REPORTED_RANGE"


def test_cell_and_complete_pack_energy_bounds_remain_separate(default_audits):
    battery = default_audits[
        (default_audits["choice_key"] == "onboard_battery")
        & (default_audits["parameter_id"] == "specific_energy_Wh_kg")
    ].set_index("technology_id")

    assert set(battery.index) == {"V3-I09-X57-PACK", "I09-LIION"}
    assert set(battery["candidate_value"]) == {200.0}

    pack = battery.loc["V3-I09-X57-PACK"]
    cell = battery.loc["I09-LIION"]
    assert pack["evidence_low"] == pytest.approx(149.0)
    assert pack["evidence_high"] == pytest.approx(149.0)
    assert pack["comparison"] == "ABOVE_REPORTED_RANGE"
    assert "full packaging included" in pack["operating_state"]

    assert cell["evidence_low"] == pytest.approx(270.0)
    assert cell["evidence_high"] == pytest.approx(270.0)
    assert cell["comparison"] == "BELOW_REPORTED_RANGE"
    assert "cell boundary" in cell["operating_state"]
    assert "complete pack" in cell["missing_fields"]


def test_target_above_reported_comparator_is_counted_as_overreach(snapshot):
    translation = build_candidate_research_translation(
        snapshot,
        {
            "plasma_method": "unseeded_ehd",
            "pressure_Pa": 100.0,
        },
    )

    assert any(
        audit.comparison == "TARGET_ABOVE_REPORTED_COMPARATOR"
        for audit in translation.audits
    )
    assert translation.reported_bound_exceedance_count == 1


def test_translation_sidecar_is_nonmutating_and_never_solver_eligible(snapshot):
    candidate = {
        "design_id": "inference-audit",
        "plasma_method": "potassium_seeded_hot_air",
        "magnetic_system": "ndfeb_halbach",
        "current_drive": "segmented_electrodes",
        "power_architecture": "onboard_battery",
        "measurement_key": "precision_load_cell",
        "sigma_S_m": 40.0,
        "B_T": 0.8,
        "delta_m": 0.1,
        "eta": 0.3,
        "active_area_m2": 0.2,
        "max_current_density_A_m2": 5.0e6,
        "specific_energy_Wh_kg": 200.0,
        "force_noise_N": 0.001,
        "metadata": {"owner": "caller", "tags": ["keep", "unchanged"]},
    }
    before = copy.deepcopy(candidate)

    translation = build_candidate_research_translation(snapshot, candidate)
    sidecar = translation.to_dict()

    assert candidate == before
    assert translation.joint_operating_point is False
    assert translation.solver_values_changed is False
    assert translation.credited_mhd_force_N == 0.0
    assert translation.reported_bound_exceedance_count >= 2
    assert translation.audits
    assert all(audit.solver_eligible is False for audit in translation.audits)
    assert sidecar["joint_operating_point"] is False
    assert sidecar["solver_values_changed"] is False
    assert sidecar["credited_mhd_force_N"] == 0.0
    assert all(
        audit["solver_eligible"] is False for audit in sidecar["parameter_audits"]
    )

    inventory = preset_translation_inventory(snapshot)
    assert not inventory["joined_operating_point"].any()
    assert not inventory["solver_eligible"].any()


def test_ideal_choices_have_no_empirical_binding_or_credit(snapshot):
    candidate = {
        "plasma_method": "ideal_manual",
        "magnetic_system": "ideal_field",
        "current_drive": "ideal_current_drive",
        "power_architecture": "ideal_external",
        "measurement_key": "coarse_hover_observation",
        "sigma_S_m": 1_000.0,
        "B_T": 10.0,
        "current_A": 1.0e6,
        "total_external_power_W": 1.0,
        "force_noise_N": 1.0,
    }

    translation = build_candidate_research_translation(snapshot, candidate)

    assert translation.audits
    assert all(not audit.technology_id for audit in translation.audits)
    assert {audit.support_class for audit in translation.audits} <= {
        "IDEALIZED_ASSUMPTION",
        "NO_COMPARABLE_BOUND",
    }
    assert not any(
        audit.support_class
        in {"TARGET_RELEVANT_COMPONENT", "COMPONENT_ONLY", "CROSS_REGIME"}
        for audit in translation.audits
    )
    assert translation.reported_bound_match_count == 0
    assert translation.reported_bound_exceedance_count == 0
    assert translation.joint_operating_point is False
    assert translation.solver_values_changed is False
    assert translation.credited_mhd_force_N == 0.0
