import pandas as pd
from types import SimpleNamespace

from app.ui_components import (
    DESIGN_CSS,
    authoritative_status_chip_data,
    candidate_card_display_data,
    candidate_display_columns,
    cockpit_card_html,
    compact_flags,
    flag_label,
    format_power_kw,
    format_number,
    format_unit,
    hover_tier_label,
    legacy_disposition_label,
    metric_card_html,
    next_action_html,
    no_build_status_label,
    pilot_summary_data,
    prepare_primary_candidate_table,
    primary_candidate_columns,
    primary_navigation_sections,
    prepare_candidate_display_table,
    recommendation_card_html,
    readable_label,
    sticky_kpi_bar_html,
)


def test_readable_unit_formatter():
    assert format_power_kw(5.842) == "5.84 kW"
    assert format_power_kw(5840) == "5.84 MW"
    assert format_unit(1.2, "kg") == "1.20 kg"
    assert format_number(0.5) == "0.50"
    assert format_number(11.781, 1) == "11.8"


def test_hover_tier_label_formatter():
    assert hover_tier_label("FORCE_ONLY") == "Force only"
    assert hover_tier_label("tethered_hover_candidate") == "Tethered hover candidate"
    assert (
        hover_tier_label("tethered mass exceeds lift") == "Tethered mass exceeds lift"
    )
    assert readable_label("sigma_S_m") == "Conductivity σ"
    assert readable_label("delta_m") == "Interaction thickness δ"
    assert readable_label("eta") == "Coupling efficiency η"


def test_primary_navigation_and_no_build_wording_are_stable():
    assert primary_navigation_sections() == [
        "Start Here",
        "Compare",
        "Explore",
        "Heatmaps",
        "Candidates",
        "Measurement Plan",
        "Scientific Status",
        "Advanced",
    ]
    assert '.stTabs [role="tablist"]' in DESIGN_CSS
    assert '.stTabs [role="tab"]:hover' in DESIGN_CSS
    assert '.stTabs [aria-selected="true"]' in DESIGN_CSS
    assert (
        no_build_status_label("locked_not_authorized", False)
        == "Locked / not authorized"
    )
    assert no_build_status_label("unexpected", True) == "Invalid authoritative state"
    assert (
        legacy_disposition_label()
        == "Legacy / idealized exploratory - not authoritative"
    )


def test_primary_metric_help_and_next_action_are_accessible_and_compact():
    metric = metric_card_html(
        "Tethered hover margin",
        "2.4 kg short",
        status="bad",
        help_text="Negative means kilograms short of hover.",
    )
    action = next_action_html("Load the selected candidate into live controls.")

    assert 'title="Negative means kilograms short of hover."' in metric
    assert "mhd-next-action" in action
    assert "Next action" in action
    assert "Load the selected candidate into live controls." in action


def test_authoritative_status_chip_generation_is_compact_and_readable():
    chips = authoritative_status_chip_data(
        package_validated=True,
        production_outcome="real_diagnostic_data_required",
        physical_build_state="locked_not_authorized",
        physical_build_authorized=False,
        checkout_pressure_Pa=20.0,
        confirmatory_state="unresolved",
        golden_passed=19,
        golden_total=19,
    )

    assert [chip[0] for chip in chips] == [
        "Authority",
        "Outcome",
        "Physical build",
        "Provisional checkout",
        "Confirmatory",
        "Golden cases",
    ]
    assert chips[1][1] == "Real diagnostic data required"
    assert chips[2][1] == "Locked / not authorized"
    assert chips[3][1] == "20 Pa"


def test_flag_label_formatter_and_compaction():
    assert flag_label("NUMERIC_OVERFLOW") == "Numeric guardrail hit"
    assert compact_flags(
        "NUMERIC_OVERFLOW, REQUIRED_POWER_EXTREME, TETHERED_POWER, NOT_MEASURABLE"
    ) == ("Numeric guardrail hit, Power exceeds guardrail, Tethered power, +1 more")


def test_recommendation_card_helper_contains_best_candidate_fields():
    html = recommendation_card_html(
        {
            "prototype_scale": "medium_1m",
            "diameter_m": 1.0,
            "plasma_method": "potassium_seeded_hot_air",
            "magnetic_system": "hts_superconducting",
            "current_drive": "direct_electrodes",
            "power_architecture": "tethered_external",
            "lift_mass_equivalent_kg": 1.2,
            "total_power_kW": 5.84,
            "lift_kg_per_kW": 0.205,
            "estimated_build_cost_usd": 98790.0,
            "lift_kg_per_1000_usd": 0.0121,
            "cost_confidence": "medium",
            "hover_tier": "force_only",
            "bottleneck": "tethered mass exceeds lift",
        },
        "Lift per kW",
    )

    assert "Legacy exploratory candidate" in html
    assert "medium_1m" in html
    assert "5.84 kW" in html
    assert "$98,790" in html


def test_table_display_column_selection_helper():
    assert candidate_display_columns()[0] == "rank"

    df = pd.DataFrame(
        [
            {
                "rank": 1,
                "diameter_m": 0.5,
                "plasma_method": "potassium_seeded_hot_air",
                "magnetic_system": "ndfeb_halbach",
                "current_drive": "direct_electrodes",
                "power_architecture": "tethered_external",
                "lift_mass_equivalent_kg": 1.2,
                "total_power_kW": 5.84,
                "lift_kg_per_kW": 0.205,
                "estimated_build_cost_usd": 98790.0,
                "lift_kg_per_1000_usd": 0.0121,
                "cost_confidence": "medium",
                "tethered_hover_gap_kg": 0.0,
                "hover_tier": "force_only",
                "bottleneck": "none",
            }
        ]
    )

    table = prepare_candidate_display_table(df)

    assert list(table.columns) == [
        "Rank",
        "Diameter (m)",
        "Plasma method",
        "Magnetic system",
        "Current drive",
        "Power architecture",
        "Lift (kg)",
        "Power (kW)",
        "Lift per kW",
        "Estimated cost (USD)",
        "Lift per $1k",
        "Cost confidence",
        "Tethered hover margin",
        "Hover tier",
        "Bottleneck",
    ]


def test_primary_candidate_table_defaults_to_readable_decision_columns():
    assert primary_candidate_columns()[0:3] == [
        "rank",
        "feasibility_label",
        "diameter_m",
    ]
    df = pd.DataFrame(
        [
            {
                "rank": 1,
                "feasibility_label": "infeasible",
                "diameter_m": 0.5,
                "plasma_method": "potassium_seeded_hot_air",
                "magnetic_system": "ndfeb_halbach",
                "current_drive": "direct_electrodes",
                "power_architecture": "tethered_external",
                "lift_mass_equivalent_kg": 1.2,
                "total_power_kW": 5.84,
                "estimated_build_cost_usd": 98790.0,
                "lift_kg_per_kW": 0.205,
                "tethered_hover_gap_kg": 9.8,
                "authoritative_candidate_state": "sensitivity_only_not_design_guidance",
                "bottleneck": "hover gap",
                "flags": "TETHERED_POWER",
            }
        ]
    )

    table = prepare_primary_candidate_table(df)

    assert list(table.columns) == [
        "Rank",
        "Candidate state",
        "Diameter (m)",
        "Plasma method",
        "Magnetic system",
        "Current drive",
        "Power architecture",
        "Lift equivalent (kg)",
        "Power (kW)",
        "Estimated cost",
        "Lift per kW",
        "Tethered hover margin",
        "Authoritative state",
        "Main blocker",
    ]
    assert (
        table.loc[0, "Authoritative state"] == "Sensitivity only - not design guidance"
    )
    assert table.loc[0, "Estimated cost"] == "$98,790"
    assert table.loc[0, "Tethered hover margin"] == "9.8 kg short"


def test_candidate_card_and_pilot_summary_helpers_remain_cautious():
    candidate = {
        "design_id": "M001-P0001",
        "diameter_m": 0.5,
        "plasma_method": "potassium_seeded_hot_air",
        "magnetic_system": "ndfeb_halbach",
        "current_drive": "direct_electrodes",
        "power_architecture": "tethered_external",
        "lift_mass_equivalent_kg": 1.2,
        "total_power_kW": 5.84,
        "lift_kg_per_kW": 0.205,
        "tethered_hover_gap_kg": 9.8,
        "estimated_build_cost_usd": 98790.0,
        "authoritative_candidate_state": "unresolved_requires_real_data",
        "bottleneck": "hover gap",
    }
    display = candidate_card_display_data(candidate)
    card = cockpit_card_html(
        "Recommendation",
        "Best exploratory diagnostic candidate under current assumptions",
        display,
        "No physical build is authorized.",
    )

    assert display["Authoritative state"] == "Unresolved - real data required"
    assert display["Tethered hover margin"] == "9.8 kg short"
    assert "Best exploratory diagnostic candidate under current assumptions" in card
    assert "No physical build is authorized" in card

    priority = SimpleNamespace(measurement_group="terminal_burden_components")
    fake_pilot = SimpleNamespace(
        summary=SimpleNamespace(
            production_outcome="real_diagnostic_data_required",
            physical_build_state="locked_not_authorized",
            physical_build_authorized=False,
        ),
        measurement_groups=tuple(range(8)),
        information_priorities=lambda unresolved: (priority,) if unresolved else (),
        missing_controls=lambda observed: tuple(range(10 - len(observed))),
    )
    summary = pilot_summary_data(
        fake_pilot,
        ("TERMINAL_VOLTAGE_INTERVAL_UNRESOLVED",),
        ("b_off",),
    )

    assert summary["next_measurement"] == "Terminal burden components"
    assert summary["physical_build"] == "Locked / not authorized"
    assert summary["missing_control_count"] == 9


def test_sticky_kpi_bar_helper_wraps_metric_cards():
    html = sticky_kpi_bar_html(["<div>Diameter</div>"])

    assert "mhd-sticky-kpi" in html
    assert "Diameter" in html
    assert 'div[data-testid="stElementContainer"]:has(.mhd-sticky-kpi)' in DESIGN_CSS
