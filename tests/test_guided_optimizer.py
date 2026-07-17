import math

import pandas as pd

from app.guided_optimizer import (
    build_comparison_data,
    build_guided_recommendations,
    candidate_explanation_data,
    filter_guided_candidates,
    gap_closure_requirements,
    glossary_help_text,
    guided_objective_keys,
    guided_objective_label,
    hover_feasibility_class,
    hover_gap_color,
    hover_gap_desirability,
    hover_gap_waterfall_data,
    hover_margin_class,
    hover_margin_color,
    hover_margin_desirability,
    hover_margin_display,
    hover_margin_kg,
    hover_sensitivity_ranking,
    metric_context_data,
    path_to_hover_data,
    rank_guided_candidates,
    recommendation_candidate_ids,
    selected_candidate_summary_data,
)
from app.ui_components import (
    candidate_infographic_data,
    comparison_table_html,
    guided_recommendation_card_html,
    guided_recommendation_grid_html,
    metric_context_grid_html,
    saucer_infographic_html,
)


def candidate_frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "design_id": "LOW-COST",
                "diameter_m": 0.5,
                "active_area_m2": 0.12,
                "plasma_method": "potassium_seeded_hot_air",
                "magnetic_system": "ndfeb_halbach",
                "current_drive": "direct_electrodes",
                "power_architecture": "tethered_external",
                "B_T": 0.8,
                "sigma_S_m": 40.0,
                "delta_m": 0.1,
                "eta": 0.3,
                "pressure_Pa": 81.72,
                "dry_mass_kg": 2.0,
                "field_system_mass_kg": 1.0,
                "plasma_system_mass_kg": 0.4,
                "current_drive_mass_kg": 0.2,
                "instrumentation_mass_kg": 0.5,
                "tether_supported_mass_kg": 0.2,
                "thermal_mass_kg": 0.3,
                "margin_mass_kg": 0.4,
                "onboard_power_mass_kg": 2.0,
                "tethered_onboard_mass_kg": 5.0,
                "untethered_gross_mass_kg": 7.0,
                "tethered_hover_margin_kg": -4.0,
                "untethered_hover_margin_kg": -6.0,
                "lift_mass_equivalent_kg": 1.0,
                "total_power_kW": 4.0,
                "ohmic_power_kW": 3.0,
                "lift_kg_per_kW": 0.25,
                "estimated_build_cost_usd": 50_000.0,
                "lift_kg_per_1000_usd": 0.02,
                "tethered_hover_gap_kg": 4.0,
                "untethered_hover_gap_kg": 6.0,
                "measurement_snr": 2.0,
                "b_odd_force_N": 9.8,
                "hover_tier": "FORCE_ONLY",
                "bottleneck": "power burden",
                "flags": "TETHERED_POWER",
                "infeasible": False,
                "authoritative_candidate_state": "sensitivity_only_not_design_guidance",
                "authoritative_rank_eligible": False,
                "authoritative_source_mode": "legacy_idealized_exploratory",
            },
            {
                "design_id": "HIGH-LIFT",
                "diameter_m": 2.0,
                "active_area_m2": 2.2,
                "plasma_method": "rf_assisted_seeded",
                "magnetic_system": "hts_superconducting",
                "current_drive": "direct_electrodes",
                "power_architecture": "untethered_battery",
                "B_T": 4.0,
                "sigma_S_m": 80.0,
                "delta_m": 0.2,
                "eta": 0.5,
                "pressure_Pa": 35.66,
                "dry_mass_kg": 3.0,
                "field_system_mass_kg": 3.0,
                "plasma_system_mass_kg": 1.0,
                "current_drive_mass_kg": 0.5,
                "instrumentation_mass_kg": 0.8,
                "tether_supported_mass_kg": 0.2,
                "thermal_mass_kg": 0.5,
                "margin_mass_kg": 1.0,
                "onboard_power_mass_kg": 7.0,
                "tethered_onboard_mass_kg": 10.0,
                "untethered_gross_mass_kg": 17.0,
                "tethered_hover_margin_kg": -2.0,
                "untethered_hover_margin_kg": -9.0,
                "lift_mass_equivalent_kg": 8.0,
                "total_power_kW": 30.0,
                "ohmic_power_kW": 25.0,
                "lift_kg_per_kW": 0.267,
                "estimated_build_cost_usd": 180_000.0,
                "lift_kg_per_1000_usd": 0.044,
                "tethered_hover_gap_kg": 2.0,
                "untethered_hover_gap_kg": 9.0,
                "measurement_snr": 5.0,
                "b_odd_force_N": 78.4,
                "hover_tier": "FORCE_ONLY",
                "bottleneck": "onboard mass",
                "flags": "",
                "infeasible": False,
                "authoritative_candidate_state": "unresolved_requires_real_data",
                "authoritative_rank_eligible": False,
                "authoritative_source_mode": "canonical_v3",
            },
            {
                "design_id": "AUTH-001",
                "diameter_m": 1.0,
                "active_area_m2": 0.5,
                "plasma_method": "potassium_seeded_hot_air",
                "magnetic_system": "ndfeb_halbach",
                "current_drive": "direct_electrodes",
                "power_architecture": "tethered_external",
                "B_T": 1.2,
                "sigma_S_m": 60.0,
                "delta_m": 0.1,
                "eta": 0.35,
                "pressure_Pa": 58.84,
                "dry_mass_kg": 1.0,
                "field_system_mass_kg": 0.5,
                "plasma_system_mass_kg": 0.3,
                "current_drive_mass_kg": 0.2,
                "instrumentation_mass_kg": 0.3,
                "tether_supported_mass_kg": 0.1,
                "thermal_mass_kg": 0.2,
                "margin_mass_kg": 0.4,
                "onboard_power_mass_kg": 3.0,
                "tethered_onboard_mass_kg": 3.0,
                "untethered_gross_mass_kg": 6.0,
                "tethered_hover_margin_kg": 0.0,
                "untethered_hover_margin_kg": -3.0,
                "lift_mass_equivalent_kg": 3.0,
                "total_power_kW": 8.0,
                "ohmic_power_kW": 6.0,
                "lift_kg_per_kW": 0.375,
                "estimated_build_cost_usd": 90_000.0,
                "lift_kg_per_1000_usd": 0.033,
                "tethered_hover_gap_kg": 0.0,
                "untethered_hover_gap_kg": 3.0,
                "measurement_snr": 7.0,
                "b_odd_force_N": 29.4,
                "hover_tier": "TETHERED_HOVER",
                "bottleneck": "unresolved burden",
                "flags": "",
                "infeasible": False,
                "authoritative_candidate_state": "provisional_pilot_candidate",
                "authoritative_rank_eligible": True,
                "authoritative_robust_score": 0.7,
                "authoritative_rank": 1,
                "authoritative_source_mode": "canonical_v3",
            },
        ]
    )


def test_guided_objectives_use_beginner_labels_and_existing_metrics():
    assert [guided_objective_label(key) for key in guided_objective_keys()] == [
        "Best balanced design",
        "Lowest cost",
        "Highest lift",
        "Lowest power",
        "Best lift per kW",
        "Best lift per dollar",
        "Maximize tethered hover margin",
        "Maximize untethered hover margin",
        "Closest to tethered hover",
        "Closest to untethered hover",
        "Best diagnostic candidate if hover is not reachable",
    ]


def test_guided_constraints_filter_without_promoting_exploratory_rows():
    frame = candidate_frame()
    constrained = filter_guided_candidates(
        frame,
        max_budget_usd=100_000,
        max_diameter_m=1.5,
        max_power_kW=10,
        tethered_only=True,
    )
    assert set(constrained["design_id"]) == {"LOW-COST", "AUTH-001"}

    authoritative = filter_guided_candidates(frame, authoritative_only=True)
    assert list(authoritative["design_id"]) == ["AUTH-001"]

    missing_authority_column = filter_guided_candidates(
        frame.drop(columns=["authoritative_rank_eligible"]),
        authoritative_only=True,
    )
    assert missing_authority_column.empty


def test_guided_ranking_and_recommendation_cards_are_cautious():
    frame = candidate_frame()
    ranked = rank_guided_candidates(frame, "best_diagnostic_if_no_hover")
    assert ranked.iloc[0]["design_id"] == "AUTH-001"

    recommendations = build_guided_recommendations(frame, "best_balanced_design")
    assert [item["label"] for item in recommendations] == [
        "Best overall",
        "Cheapest",
        "Strongest lift",
        "Most efficient",
        "Best budget prototype",
        "Closest to tethered hover",
        "Closest to untethered hover",
        "Best diagnostic candidate",
    ]
    assert recommendations[5]["candidate"]["design_id"] == "HIGH-LIFT"
    assert recommendation_candidate_ids(recommendations)
    assert "Exploratory decision aid only" in recommendations[0]["explanation"]

    card = guided_recommendation_card_html(recommendations[0])
    grid = guided_recommendation_grid_html(recommendations)
    assert "Main blocker" in card
    assert "Authority" in card
    assert "Hover class" in card
    assert "Nearest path" in card
    assert "mhd-guided-grid" in grid


def test_diagnostic_recommendation_does_not_promote_authority():
    frame = candidate_frame().assign(authoritative_rank_eligible=False)
    recommendation = build_guided_recommendations(frame, "best_balanced_design")[-1]
    assert recommendation["candidate"]
    assert "does not create authoritative support" in recommendation["explanation"]
    assert recommendation["candidate"]["authoritative_rank_eligible"] is False


def test_candidate_explanation_names_tradeoffs_blocker_and_next_measurement():
    candidate = candidate_frame().iloc[0].to_dict()
    candidate["rank"] = 2
    explanation = candidate_explanation_data(
        candidate,
        "lowest_cost",
        candidate_count=3,
        next_measurement="Terminal burden components",
    )
    assert "is ranked #2" in explanation["why"]
    assert "exploratory decision aid only" in explanation["why"].lower()
    assert "not feasibility proof" in explanation["tradeoffs"]
    assert "Main blocker" in explanation["blocker"]
    assert "Closer hover path" in explanation["closer_hover_path"]
    assert "short of hover" in explanation["hover_relevance"]
    assert "Terminal burden components" in explanation["next_measurement"]


def test_infographic_data_and_html_include_scale_and_no_build_lock():
    candidate = candidate_frame().iloc[0].to_dict()
    data = candidate_infographic_data(candidate)
    rendered = saucer_infographic_html(data)

    assert data["specs"]["Active area"] == "0.12 m2"
    assert data["specs"]["Magnetic system"] == "NdFeB Halbach/yoke"
    assert data["specs"]["Scale class"] == "Prototype / test article"
    assert "Diagnostic only" in data["status"]
    assert data["hover_gauge"]["gap_label"] == "4 kg short of tethered hover"
    assert data["specs"]["Tethered hover margin"] == "4 kg short"
    assert "mhd-saucer-visual" in rendered
    assert "Human 1.75 m" in rendered
    assert "physical build remains locked / not authorized" in rendered.lower()
    assert "mhd-hover-gauge" in rendered


def test_extreme_scale_infographic_is_capped_and_explicitly_labeled():
    candidate = candidate_frame().iloc[0].to_dict() | {
        "diameter_m": 100.0,
        "tethered_hover_margin_kg": 5.0,
        "tethered_hover_gap_kg": -5.0,
    }

    data = candidate_infographic_data(candidate)
    rendered = saucer_infographic_html(data)

    assert math.isclose(data["visual_width_px"], 235.0)
    assert math.isclose(
        data["visual_width_px"] / data["human_height_px"],
        100.0 / 1.75,
    )
    assert data["scale_badge"] == "Extreme scaling extrapolation"
    assert "100 m" in rendered
    assert "Shared physical scale" in rendered
    assert "real diagnostic data required" in rendered.lower()


def test_infographic_uses_one_physical_scale_across_requested_diameters():
    candidate = candidate_frame().iloc[0].to_dict()

    for diameter in [0.3, 0.5, 1.0, 3.0, 10.0, 20.0, 50.0, 100.0]:
        data = candidate_infographic_data(candidate | {"diameter_m": diameter})
        assert math.isclose(
            data["visual_width_px"] / data["human_height_px"],
            diameter / 1.75,
            rel_tol=1e-9,
        )
        assert 0 < data["visual_width_px"] <= 235.0
        assert 0 < data["human_height_px"] <= 102.0


def test_infographic_explicitly_distinguishes_selected_and_live_diameters():
    candidate = candidate_frame().iloc[0].to_dict() | {"diameter_m": 10.0}

    data = candidate_infographic_data(candidate, live_diameter_m=0.5)
    rendered = saucer_infographic_html(data)

    assert data["viewing_label"] == "Viewing: selected candidate"
    assert "selected candidate at 10 m" in data["subtitle"]
    assert "Live slider design: 0.5 m" in data["subtitle"]
    assert "mhd-viewing-banner" in rendered

    live_data = candidate_infographic_data(
        candidate,
        selected_diameter_m=0.5,
        viewing_mode="live_design",
    )
    assert live_data["viewing_label"] == "Viewing: live slider design"
    assert "canonical live controls at 10 m" in live_data["subtitle"]
    assert "Selected candidate: 0.5 m" in live_data["subtitle"]


def test_comparison_data_highlights_correct_lower_and_higher_values():
    candidates = candidate_frame().to_dict("records")
    comparison = build_comparison_data(candidates)
    rows = {row["metric"]: row for row in comparison["rows"]}

    cost_best = [
        cell["design_id"]
        for cell in rows["estimated_build_cost_usd"]["values"]
        if cell["is_best"]
    ]
    lift_best = [
        cell["design_id"]
        for cell in rows["lift_mass_equivalent_kg"]["values"]
        if cell["is_best"]
    ]
    authority_best = [
        cell["design_id"]
        for cell in rows["authoritative_candidate_state"]["values"]
        if cell["is_best"]
    ]
    assert cost_best == ["LOW-COST"]
    assert lift_best == ["HIGH-LIFT"]
    assert authority_best == ["AUTH-001"]
    assert 'class="best"' in comparison_table_html(comparison)


def test_glossary_explains_terms_without_claiming_confirmation():
    coupling = glossary_help_text("coupling efficiency")
    checkout = glossary_help_text("provisional checkout")
    assert "editable assumption" in coupling
    assert "not a measured guarantee" in coupling
    assert "20 Pa" in checkout
    assert "not the unresolved confirmatory boundary" in checkout


def test_hover_feasibility_classification_covers_all_requested_classes():
    base = candidate_frame().iloc[0].to_dict()
    near = hover_feasibility_class(base)
    assert near["key"] == "near_tethered_hover"
    assert near["diagnostic_only"] is True

    force_only = {
        **base,
        "tethered_hover_margin_kg": -40.0,
        "untethered_hover_margin_kg": -45.0,
    }
    assert hover_feasibility_class(force_only)["key"] == "force_only_diagnostic"

    tethered = candidate_frame().iloc[2].to_dict()
    threshold = hover_feasibility_class(tethered)
    assert threshold["key"] == "tethered_hover_threshold"
    assert threshold["tethered_capable"] is True

    burst = {
        **base,
        "tethered_hover_margin_kg": 2.0,
        "untethered_hover_margin_kg": 1.0,
        "hover_tier": "BURST_UNTETHERED_POSSIBLE",
    }
    assert hover_feasibility_class(burst)["key"] == "untethered_burst_candidate"

    sustained = {
        **burst,
        "hover_tier": "SUSTAINED_UNTETHERED_POSSIBLE",
        "duration_s": 60.0,
    }
    assert hover_feasibility_class(sustained)["key"] == "sustained_untethered_candidate"

    invalid = {**base, "infeasible": True}
    assert hover_feasibility_class(invalid)["key"] == "not_hover_relevant"


def test_hover_gap_waterfall_accounts_for_tethered_and_untethered_mass():
    data = hover_gap_waterfall_data(candidate_frame().iloc[0].to_dict())

    assert data["valid"] is True
    assert math.isclose(data["tethered_total_mass_kg"], 5.0)
    assert math.isclose(data["untethered_total_mass_kg"], 7.0)
    assert math.isclose(data["tethered_gap_kg"], 4.0)
    assert math.isclose(data["untethered_gap_kg"], 6.0)
    assert any(
        item["label"] == "Onboard power mass" and not item["tethered"]
        for item in data["components"]
    )


def test_gap_closure_calculator_preserves_pressure_and_power_scaling():
    closure = gap_closure_requirements(candidate_frame().iloc[0].to_dict(), "tethered")

    assert closure["valid"] is True
    assert closure["already_closed"] is False
    assert math.isclose(closure["required_lift_increase_kg"], 4.0)
    assert math.isclose(closure["required_force_increase_N"], 4.0 * 9.80665)
    assert math.isclose(closure["pressure_multiplier"], 5.0)
    assert math.isclose(closure["required_pressure_Pa"], 5.0 * 9.80665 / 0.12)
    assert math.isclose(closure["B_multiplier_fixed_current_density"], 5.0)
    assert math.isclose(closure["sigma_multiplier_fixed_ohmic_power"], 25.0)
    assert math.isclose(closure["delta_multiplier_fixed_current_density"], 5.0)
    assert math.isclose(closure["eta_multiplier_fixed_current_density"], 5.0)
    assert math.isclose(closure["active_area_multiplier"], 5.0)
    assert math.isclose(closure["required_total_power_kW_estimate"], 76.0)
    assert closure["eta_exceeds_one"] is True
    assert "does not directly increase force" in closure["sigma_force_note"]


def test_gap_closure_handles_nonfinite_or_impossible_inputs():
    base = candidate_frame().iloc[0].to_dict()
    assert (
        gap_closure_requirements({**base, "pressure_Pa": float("inf")})["valid"]
        is False
    )
    assert gap_closure_requirements({**base, "active_area_m2": 0.0})["valid"] is False
    assert (
        gap_closure_requirements({**base, "lift_mass_equivalent_kg": 0.0})["valid"]
        is False
    )


def test_hover_gap_filters_and_shortlists_use_signed_gap():
    frame = candidate_frame()
    near = filter_guided_candidates(
        frame, near_hover_threshold_kg=3.0, show_only_near_hover=True
    )
    assert list(near["design_id"]) == ["HIGH-LIFT"]

    capable = filter_guided_candidates(frame, tethered_hover_only=True)
    assert list(capable["design_id"]) == ["AUTH-001"]

    bounded = filter_guided_candidates(frame, max_tethered_gap_kg=2.0)
    assert set(bounded["design_id"]) == {"HIGH-LIFT", "AUTH-001"}

    no_diagnostic = filter_guided_candidates(
        frame,
        near_hover_threshold_kg=1.0,
        show_diagnostic_only_candidates=False,
    )
    assert list(no_diagnostic["design_id"]) == ["AUTH-001"]

    shortlisted = filter_guided_candidates(frame, hover_shortlist="closest_tethered_10")
    assert list(shortlisted["design_id"]) == ["HIGH-LIFT", "LOW-COST", "AUTH-001"]


def test_hover_objective_prefers_negative_signed_margin():
    frame = candidate_frame()
    hover_row = frame.iloc[2].copy()
    hover_row["design_id"] = "HOVER-MARGIN"
    hover_row["tethered_hover_margin_kg"] = 2.0
    hover_row["tethered_hover_gap_kg"] = 0.0
    hover_row["tethered_onboard_mass_kg"] = 1.0
    ranked = rank_guided_candidates(
        pd.concat([frame, hover_row.to_frame().T], ignore_index=True),
        "lowest_tethered_hover_gap",
    )

    assert ranked.iloc[0]["design_id"] == "HOVER-MARGIN"


def test_hover_gap_color_and_desirability_treat_lower_as_better():
    assert hover_gap_color(-1.0) == "#2dd4bf"
    assert hover_gap_color(2.0, 5.0) == "#f59e0b"
    assert hover_gap_color(20.0, 5.0) == "#fb7185"
    assert hover_gap_color(100.0, 5.0) == "#be185d"
    assert hover_gap_color(float("nan")) == "#64748b"
    assert hover_gap_desirability(-1.0) > hover_gap_desirability(1.0)
    assert hover_gap_desirability(5.0, 5.0) > hover_gap_desirability(25.0, 5.0)


def test_hover_margin_helpers_make_sign_and_capability_plain_english():
    assert hover_margin_display(1.2) == "+1.2 kg spare"
    assert hover_margin_display(-9.8) == "9.8 kg short"
    assert hover_margin_display(0.0) == "0 kg: hover threshold"
    assert hover_margin_class(1.2) == "hover_capable"
    assert hover_margin_class(-9.8) == "shortfall"
    assert hover_margin_class(0.0) == "threshold"
    assert hover_margin_color(1.0) == "#2dd4bf"
    assert hover_margin_color(0.0) == "#e2e8f0"
    assert hover_margin_color(-1.0) == "#f59e0b"
    assert hover_margin_desirability(2.0) > hover_margin_desirability(-2.0)

    candidate = candidate_frame().iloc[0].to_dict()
    assert hover_margin_kg(candidate, "tethered") == -4.0
    assert hover_margin_kg(candidate, "untethered") == -6.0


def test_metric_context_summary_and_path_to_hover_are_plain_english():
    frame = filter_guided_candidates(candidate_frame())
    candidate = frame.iloc[1].to_dict()
    candidate["rank"] = 1
    contexts = metric_context_data(candidate, frame)
    summary = selected_candidate_summary_data(
        candidate,
        frame,
        "lowest_tethered_hover_gap",
        near_threshold_kg=3.0,
        next_measurement="Terminal burden components",
    )
    path = path_to_hover_data(
        candidate,
        near_threshold_kg=3.0,
        next_measurement="Terminal burden components",
    )

    assert len(contexts) == 10
    assert {item["tier"] for item in contexts} <= {
        "Strong",
        "Competitive",
        "Burden",
        "Major burden",
        "Unavailable",
    }
    assert "exploratory decision aid only" in summary["ranking_reason"]
    assert summary["next_measurement"] == "Terminal burden components"
    assert "2 kg short" in path["guidance"]
    assert path["next_measurement"] == "Terminal burden components"
    assert "mhd-context-grid" in metric_context_grid_html(contexts)


def test_hover_sensitivity_returns_ranked_finite_reductions():
    rows = hover_sensitivity_ranking(candidate_frame().iloc[1].to_dict())
    values = [row["estimated_gap_reduction_kg"] for row in rows]

    assert len(rows) == 10
    assert values == sorted(values, reverse=True)
    assert all(math.isfinite(value) and value >= 0 for value in values)


def test_comparison_uses_signed_hover_margin_and_infographic_shows_margin():
    candidate = candidate_frame().iloc[2].to_dict()
    candidate["tethered_hover_margin_kg"] = 1.5
    candidate["tethered_onboard_mass_kg"] = 1.5
    comparison = build_comparison_data([candidate])
    rows = {row["metric"]: row for row in comparison["rows"]}
    assert rows["tethered_hover_margin_kg"]["values"][0]["value"] == 1.5

    infographic = candidate_infographic_data(
        candidate,
        hover_classification=hover_feasibility_class(candidate),
    )
    assert (
        infographic["hover_gauge"]["gap_label"] == "1.5 kg spare tethered hover margin"
    )
    assert "real diagnostic data is required" in infographic["status"]
