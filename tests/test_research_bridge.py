from __future__ import annotations

import copy

from mhd_saucer.research_bridge import (
    SYSTEM_INGREDIENT_IDS,
    build_candidate_research_context,
    candidate_research_sidecar,
    candidate_selection_research_matches,
    ingredient_ids_for_candidate,
    ingredient_ids_for_unresolved_fields,
    top_exact_gaps_for_candidate,
)
from mhd_saucer.research_frontier import load_research_frontier


def full_candidate() -> dict[str, object]:
    return {
        "design_id": "research-bridge-test",
        "prototype_scale": "medium_1m",
        "diameter_m": 1.0,
        "target_pressure_Pa": 100.0,
        "pressure_Pa": 100.0,
        "plasma_method": "rf_assisted_seeded",
        "magnetic_system": "ndfeb_halbach",
        "current_drive": "direct_electrodes",
        "power_architecture": "tethered_external",
        "measurement_snr": 4.0,
        "b_odd_force_N": 0.02,
        "authoritative_checkout_status": "diagnostic_only",
        "authoritative_unresolved_fields": (
            "conductivity",
            "terminal_current_closure",
            "magnetic_accessible_volume",
            "system_power",
            "thermal_rejection",
            "installed_mass",
            "artifact_uncertainty",
        ),
        "B_T": 1.2,
        "sigma_S_m": 10.0,
        "delta_m": 0.01,
        "authoritative_candidate_state": "unresolved_requires_real_data",
    }


def test_candidate_role_mapping_reaches_all_twelve_ingredients():
    candidate = full_candidate()
    assert ingredient_ids_for_candidate(candidate) == SYSTEM_INGREDIENT_IDS


def test_unresolved_field_mapping_is_bounded_to_relevant_ingredients():
    mapped = ingredient_ids_for_unresolved_fields(
        "conductivity; current return; thermal rejection; artifact uncertainty"
    )
    assert mapped == ("I04", "I05", "I10", "I12")


def test_stable_recipe_pressure_and_measurement_fields_map_to_real_lanes():
    mapped = ingredient_ids_for_candidate(
        {
            "target_pressure_Pa": 100.0,
            "pressure_Pa": 98.0,
            "measurement_snr": 3.5,
            "b_odd_force_N": 0.0,
        }
    )

    assert mapped == ("I01", "I08", "I12")


def test_pre_audit_pressure_and_measurement_aliases_remain_supported():
    mapped = ingredient_ids_for_candidate(
        {"pressure_target": "checkout", "measurement_setup": "pendulum_balance"}
    )

    assert mapped == ("I01", "I08", "I12")


def test_missing_numeric_recipe_values_do_not_create_false_lane_matches():
    mapped = ingredient_ids_for_candidate(
        {
            "target_pressure_Pa": float("nan"),
            "pressure_Pa": float("nan"),
            "measurement_snr": float("nan"),
            "plasma_method": "ideal_manual",
        }
    )

    assert mapped == ("I02", "I03", "I04", "I07")


def test_selected_presets_resolve_specific_atlas_technology_analogs():
    snapshot = load_research_frontier()
    candidate = {
        "plasma_method": "ns_dbd",
        "magnetic_system": "hts_superconducting",
        "power_architecture": "onboard_battery",
        "measurement_key": "pendulum_balance",
    }

    matches = candidate_selection_research_matches(snapshot, candidate)
    by_choice = {match.canonical_choice: match for match in matches}

    assert set(by_choice) == {
        "ns_dbd",
        "hts_superconducting",
        "onboard_battery",
        "pendulum_balance",
    }
    assert "I02-DBD-HYBRID" in by_choice["ns_dbd"].technology_ids
    assert "I06-SC-REBCO94" in by_choice["hts_superconducting"].technology_ids
    assert "I09-LIION" in by_choice["onboard_battery"].technology_ids
    assert "I12-V9-SC-AFMPD-BALANCE" in by_choice["pendulum_balance"].technology_ids
    assert all(match.technology_families for match in matches)


def test_selected_method_changes_candidate_specific_technology_context():
    snapshot = load_research_frontier()
    dbd = build_candidate_research_context(snapshot, {"plasma_method": "ns_dbd"})
    seeded = build_candidate_research_context(
        snapshot, {"plasma_method": "potassium_seeded_hot_air"}
    )

    assert "I02-DBD-HYBRID" in dbd.matched_technology_ids
    assert "I04-SEED-K2025" in seeded.matched_technology_ids
    assert dbd.matched_technology_ids != seeded.matched_technology_ids


def test_idealized_choices_do_not_claim_empirical_technology_matches():
    snapshot = load_research_frontier()
    matches = candidate_selection_research_matches(
        snapshot,
        {
            "plasma_method": "ideal_manual",
            "magnetic_system": "ideal_field",
            "current_drive": "ideal_current_drive",
            "power_architecture": "ideal_external",
        },
    )

    assert len(matches) == 4
    assert all(match.technology_ids == () for match in matches)


def test_research_context_is_a_nonmutating_zero_credit_sidecar():
    snapshot = load_research_frontier()
    candidate = full_candidate()
    before = copy.deepcopy(candidate)

    context = build_candidate_research_context(snapshot, candidate)
    sidecar = candidate_research_sidecar(snapshot, candidate)

    assert candidate == before
    assert context.solver_values_changed is False
    assert context.credited_mhd_force_N == 0.0
    assert context.frontier_technology_count == 126
    assert context.historical_technology_count == 404
    assert context.required_gap_count == 187
    assert context.matched_technology_ids
    assert context.matched_technology_families
    assert sidecar["scientific_guardrails"] == {
        "production_outcome": "real_diagnostic_data_required",
        "physical_build_state": "locked_not_authorized",
        "calculation_authority": False,
        "credited_MHD_force_N": 0.0,
    }
    assert sidecar["research_context"]["solver_values_changed"] is False
    assert sidecar["research_context"]["authority_label"] == (
        "DISPLAY_ONLY_RESEARCH_CONTEXT"
    )
    assert sidecar["research_context"]["matched_technology_ids"] == list(
        context.matched_technology_ids
    )
    assert sidecar["research_context"]["matched_technology_families"] == list(
        context.matched_technology_families
    )
    assert sidecar["research_context"]["candidate_selection_matches"]
    assert sidecar["research_bundle_content_sha256"] == str(
        snapshot.manifest.get("bundle_content_sha256")
        or snapshot.manifest.get("research_bundle_content_sha256")
        or "unknown"
    )


def test_candidate_gap_selection_returns_required_context_not_solver_inputs():
    snapshot = load_research_frontier()
    candidate = full_candidate()
    gaps = top_exact_gaps_for_candidate(snapshot, candidate, limit=6)

    assert len(gaps) == 6
    assert gaps["required_resolution"].all()
    assert gaps["ingredient_id"].isin(SYSTEM_INGREDIENT_IDS).all()
    assert not {
        "B_T",
        "sigma_S_m",
        "delta_m",
        "eta",
        "authoritative_candidate_state",
    } & set(gaps.columns)
