import json

import pandas as pd

from mhd_saucer.recipes import (
    RECIPE_FIELD_LABELS,
    RECIPE_FIELDS,
    candidate_recipe_display_items,
    candidate_recipe_json,
    candidate_recipe_payload,
    find_candidate_by_design_id,
)


def recipe_candidate() -> dict:
    return {
        "design_id": "P0042",
        "rank": 3,
        "prototype_scale": "medium_1m",
        "diameter_m": 1.0,
        "active_area_fraction": 0.6,
        "active_area_m2": 0.47,
        "dry_mass_kg": 10.0,
        "instrumentation_mass_kg": 0.5,
        "plasma_system_mass_kg": 0.7,
        "current_drive_mass_kg": 0.8,
        "margin_fraction": 0.15,
        "power_buffer_mass_kg": 1.0,
        "mass_scaling_mode": "Area-scaled dry mass",
        "test_goal": "pressure_density_demo",
        "calculation_mode": "Solve required current/power for target pressure",
        "plasma_method": "potassium_seeded_hot_air",
        "magnetic_system": "ndfeb_halbach",
        "current_drive": "direct_electrodes",
        "power_architecture": "hybrid_tether_capacitor",
        "solver_power_architecture": "tethered_external",
        "B_T": 0.8,
        "sigma_S_m": 40.0,
        "delta_m": 0.1,
        "eta": 0.3,
        "current_path_m": 0.02,
        "duration_s": 5.0,
        "specific_energy_Wh_kg": 200.0,
        "specific_power_W_kg": 10_000.0,
        "power_electronics_specific_power_W_kg": 3_000.0,
        "max_current_density_A_m2": 5.0e6,
        "max_voltage_V": 1.0e5,
        "force_noise_N": 0.001,
        "pressure_Pa": 100.0,
        "current_density_A_m2": 4166.0,
        "voltage_V": 2.1,
        "current_A": 1963.0,
        "lift_mass_equivalent_kg": 4.8,
        "b_odd_force_N": 47.0,
        "total_power_kW": 23.0,
        "ohmic_power_kW": 22.0,
        "tethered_hover_gap_kg": 10.0,
        "untethered_hover_gap_kg": 12.0,
        "estimated_build_cost_usd": 150000.0,
        "cost_low_usd": 80000.0,
        "cost_high_usd": 280000.0,
        "cost_confidence": "medium",
        "cost_basis_flags": "ROUGH_ORDER_OF_MAGNITUDE",
        "hover_tier": "force_only",
        "bottleneck": "hover gap",
        "flags": "TETHERED_POWER",
        "authoritative_candidate_id": "P0042",
        "authoritative_candidate_state": "sensitivity_only_not_design_guidance",
        "authoritative_evidence_tier": "sensitivity_assumption",
        "authoritative_reason_codes": "LEGACY_RANKING_QUARANTINED",
        "authoritative_unresolved_fields": "CANONICAL_BURDEN_INTERVALS_MISSING",
        "authoritative_checkout_status": "at_provisional_20_pa_checkout",
        "authoritative_rank_eligible": False,
        "authoritative_physical_build_state": "locked_not_authorized",
        "authoritative_build_authorized": False,
        "authoritative_source_mode": "legacy_idealized_exploratory",
    }


def test_selected_design_id_lookup_returns_exact_candidate():
    df = pd.DataFrame(
        [recipe_candidate(), recipe_candidate() | {"design_id": "P0043", "rank": 4}]
    )

    selected = find_candidate_by_design_id(df, "P0043")

    assert selected["design_id"] == "P0043"
    assert selected["rank"] == 4


def test_selected_candidate_recipe_contains_required_fields_and_readable_labels():
    recipe = candidate_recipe_payload(recipe_candidate())
    display_items = candidate_recipe_display_items(recipe)

    assert set(RECIPE_FIELDS) == set(recipe)
    assert ("Conductivity σ (S/m)", 40.0) in display_items
    assert (
        "Authoritative candidate state",
        "sensitivity_only_not_design_guidance",
    ) in display_items
    assert recipe["authoritative_build_authorized"] is False
    assert recipe["tethered_hover_margin_kg"] == -10.0
    assert recipe["untethered_hover_margin_kg"] == -12.0
    assert recipe["tethered_hover_capable"] is False
    assert recipe["untethered_hover_capable"] is False
    assert recipe["power_buffer_mass_kg"] == 1.0
    assert recipe["specific_energy_Wh_kg"] == 200.0
    assert recipe["specific_power_W_kg"] == 10_000.0
    assert recipe["power_electronics_specific_power_W_kg"] == 3_000.0
    assert recipe["max_current_density_A_m2"] == 5.0e6
    assert recipe["max_voltage_V"] == 1.0e5
    assert recipe["force_noise_N"] == 0.001
    assert ("Tethered hover margin", "10 kg short") in display_items
    assert not any(label.startswith("Legacy tethered") for label, _ in display_items)
    assert all("_" not in RECIPE_FIELD_LABELS[field] for field in RECIPE_FIELDS)


def test_recipe_export_payload_is_strict_json_serializable():
    candidate = recipe_candidate() | {
        "voltage_V": float("nan"),
        "current_A": float("inf"),
    }

    payload = json.loads(candidate_recipe_json(candidate))

    assert payload["design_id"] == "P0042"
    assert payload["voltage_V"] is None
    assert payload["current_A"] is None


def test_hybrid_recipe_round_trip_retains_material_solver_inputs():
    payload = json.loads(candidate_recipe_json(recipe_candidate()))

    assert payload["power_architecture"] == "hybrid_tether_capacitor"
    assert payload["solver_power_architecture"] == "tethered_external"
    assert payload["power_buffer_mass_kg"] == 1.0
    assert payload["duration_s"] == 5.0
    assert payload["specific_energy_Wh_kg"] == 200.0
    assert payload["specific_power_W_kg"] == 10_000.0
    assert payload["max_current_density_A_m2"] == 5.0e6
    assert payload["max_voltage_V"] == 1.0e5
    assert payload["force_noise_N"] == 0.001
