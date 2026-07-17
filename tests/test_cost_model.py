import math

import pandas as pd

from mhd_saucer.cost_model import (
    COST_REQUIRED_FIELDS,
    apply_cost_model_to_candidates,
    estimate_candidate_cost,
)


def normal_candidate() -> dict:
    return {
        "design_id": "A",
        "dry_mass_kg": 10.0,
        "field_system_mass_kg": 20.0,
        "current_drive_mass_kg": 2.0,
        "instrumentation_mass_kg": 1.0,
        "thermal_mass_kg": 3.0,
        "onboard_power_mass_kg": 0.0,
        "active_area_m2": 0.5,
        "total_power_kW": 25.0,
        "duration_s": 5.0,
        "tether_length_m": 3.0,
        "lift_mass_equivalent_kg": 5.0,
        "magnetic_system": "ndfeb_halbach",
        "current_drive": "direct_electrodes",
        "plasma_method": "potassium_seeded_hot_air",
        "power_architecture": "tethered_external",
        "flags": "TETHERED_POWER",
    }


def test_cost_model_returns_required_finite_nonnegative_fields():
    estimate = estimate_candidate_cost(normal_candidate())

    assert set(COST_REQUIRED_FIELDS).issubset(estimate)
    for field in [
        "estimated_build_cost_usd",
        "cost_low_usd",
        "cost_high_usd",
        "cost_per_lift_kg",
        "lift_kg_per_1000_usd",
    ]:
        assert math.isfinite(float(estimate[field]))
        assert float(estimate[field]) >= 0
    assert (
        estimate["cost_low_usd"]
        <= estimate["estimated_build_cost_usd"]
        <= estimate["cost_high_usd"]
    )
    assert "EXTERNAL_POWER_COST_INCLUDED" in estimate["cost_basis_flags"]


def test_idealized_cost_is_flagged_and_low_confidence():
    candidate = normal_candidate() | {
        "magnetic_system": "ideal_field",
        "current_drive": "ideal_current_drive",
        "plasma_method": "ideal_manual",
        "flags": "IDEALIZED_PRESET_USED",
    }

    estimate = estimate_candidate_cost(candidate)

    assert estimate["cost_confidence"] == "low"
    assert "IDEALIZED_COST" in estimate["cost_basis_flags"]


def test_lift_per_thousand_dollars_handles_zero_or_nonfinite_cost_inputs_safely():
    zero_lift = estimate_candidate_cost(
        normal_candidate() | {"lift_mass_equivalent_kg": 0.0}
    )
    disabled = estimate_candidate_cost(normal_candidate(), mode="disabled")

    assert math.isnan(float(zero_lift["cost_per_lift_kg"]))
    assert zero_lift["lift_kg_per_1000_usd"] == 0.0
    assert math.isnan(float(disabled["estimated_build_cost_usd"]))
    assert math.isnan(float(disabled["lift_kg_per_1000_usd"]))


def test_cost_model_enriches_candidate_dataframe():
    candidates = pd.DataFrame(
        [
            normal_candidate(),
            normal_candidate() | {"design_id": "B", "lift_mass_equivalent_kg": 8.0},
        ]
    )

    enriched = apply_cost_model_to_candidates(candidates)

    assert set(COST_REQUIRED_FIELDS).issubset(enriched.columns)
    assert list(enriched["design_id"]) == ["A", "B"]
    assert enriched["estimated_build_cost_usd"].notna().all()


def test_large_scale_cost_is_flagged_as_very_low_confidence():
    estimate = estimate_candidate_cost(normal_candidate() | {"diameter_m": 100.0})

    assert estimate["cost_confidence"] == "very low"
    assert "LARGE_SCALE_COST_EXTRAPOLATION" in estimate["cost_basis_flags"]
