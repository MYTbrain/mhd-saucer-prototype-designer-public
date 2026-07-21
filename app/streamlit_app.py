import math
import html
import itertools
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from mhd_saucer.authoritative_package import (
    AuthoritativePackageError,
    configured_package_source,
    load_authoritative_package,
)
from mhd_saucer.constants import G0
from mhd_saucer.cost_model import (
    COST_MODEL_MODE_LABELS,
    apply_cost_model_to_candidates,
    cost_breakdown_rows,
)
from mhd_saucer.dashboard_data import (
    DEFAULT_HEATMAP_VIEW_PRESET,
    HEATMAP_VIEW_PRESETS,
    PARALLEL_COORDINATE_LABELS,
    PARALLEL_DEFAULT_DIMENSIONS,
    b_sensitivity,
    b_sigma_heatmap,
    build_faceted_heatmaps,
    build_diameter_trade_sweep,
    build_decision_space_sample,
    build_heatmap_grid,
    build_heatmap_marker_rows,
    build_heatmap_workbench_grid,
    build_method_matrix,
    build_method_parameter_sample,
    build_parameter_sample,
    build_scatter_matrix_data,
    build_sensitivity_ranking,
    build_top_candidate_cards,
    diameter_sweep,
    encode_categories,
    filter_candidates,
    filter_heatmap_markers_to_visible_domain,
    finite_plot_df,
    finite_series_or_none,
    has_finite_xy,
    heatmap_fixed_assumption_items,
    heatmap_visible_range,
    heatmap_view_preset,
    parallel_dimension_label,
    prepare_parallel_coordinates_data,
    prototype_heatmap_ranges,
    rank_candidates,
    readable_method_label,
    sanitize_for_plotly_scatter,
    select_best_method_combination,
    sigma_sensitivity,
    solution_dashboard_row,
    summarize_best_candidate,
    summarize_hover_margin,
    summarize_infeasible_cells,
    should_show_heatmap_cell_labels,
)
from mhd_saucer.design_state import (
    candidate_differs_from_live,
    candidate_live_control_values,
    current_design_signature,
)
from mhd_saucer.geometry import active_area
from mhd_saucer.golden_validation import GoldenValidationError, validate_golden_cases
from mhd_saucer.mhd_force import mhd_pressure
from mhd_saucer.objectives import (
    metric_desirability,
    metric_goodness_label,
    metric_is_lower_better,
    raw_metric_note,
)
from mhd_saucer.optimizer import grid_search, pareto_filter
from mhd_saucer.pilot_program import (
    PILOT_INVALID_STATE_CATEGORIES,
    PilotProgramError,
    load_pilot_program,
)
from mhd_saucer.presets import load_all_presets, triple_nominal
from mhd_saucer.recipes import (
    candidate_recipe_display_items,
    candidate_recipe_json,
    candidate_recipe_payload,
    find_candidate_by_design_id,
)
from mhd_saucer.research_frontier import (
    ResearchBundleError,
    load_research_frontier,
)
from mhd_saucer.reporting import solution_summary
from mhd_saucer.robust_ranking import (
    EVIDENCE_TIERS,
    AuthoritativeCandidateEvaluation,
    add_authoritative_columns,
    load_canonical_boundary_evaluations,
)
from mhd_saucer.scaling import scaling_table
from mhd_saucer.scale_domain import (
    CUSTOM_MAX_RANGE,
    DIAMETER_EXPLORATION_OPTIONS,
    PROTOTYPE_RANGE,
    classify_scale,
    diameter_grid_for_max,
    diameter_grid_for_mode,
    diameter_max_for_mode,
    scale_keys_within_maximum,
)
from mhd_saucer.scientific_state import ScientificStateError, load_scientific_state
from mhd_saucer.solver import PrototypeConfig, PrototypeSolution, solve_prototype
from app.ui_components import (
    apply_plotly_style,
    authoritative_status_chip_data,
    badge_html,
    candidate_card_display_data,
    candidate_infographic_data,
    candidate_display_columns,
    comparison_table_html,
    cockpit_card_html,
    compact_flags,
    format_number,
    format_power_kw,
    format_unit,
    guided_recommendation_card_html,
    hero_html,
    hover_tier_label,
    inject_design_system,
    metric_card_html,
    metric_context_grid_html,
    next_action_html,
    pilot_summary_data,
    prepare_candidate_display_table,
    prepare_primary_candidate_table,
    primary_navigation_sections,
    recommendation_card_html,
    saucer_infographic_html,
    section_header_html,
    status_class,
    sticky_kpi_bar_html,
)
from app.guided_optimizer import (
    DEFAULT_NEAR_HOVER_THRESHOLD_KG,
    build_comparison_data,
    build_guided_recommendations,
    candidate_explanation_data,
    filter_guided_candidates,
    gap_closure_requirements,
    glossary_help_text,
    guided_glossary_items,
    guided_objective_help,
    guided_objective_keys,
    guided_objective_label,
    hover_feasibility_class,
    hover_gap_waterfall_data,
    hover_margin_color,
    hover_margin_display,
    hover_sensitivity_ranking,
    hover_shortlist_keys,
    hover_shortlist_label,
    hover_status_statement,
    metric_context_data,
    path_to_hover_data,
    rank_guided_candidates,
    recommendation_candidate_ids,
    selected_candidate_summary_data,
)
from app.hover_closure_views import (
    render_candidate_roots,
    render_measurement_plan,
    render_root_isolation_status,
    render_run_and_export_panel,
    render_scientific_status,
    render_search_scope,
)
from app.research_views import (
    render_candidate_research_context,
    render_measurement_gap_context,
    render_research_status,
    render_research_summary,
)
from app.ux_scorecard import (
    current_app_ux_context,
    evaluate_ux_scorecard,
    metric_help_text,
    pre_cleanup_ux_context,
    scorecard_category_rows,
    scorecard_issue_rows,
    selected_candidate_note,
)

px.defaults.template = "plotly_dark"


CALCULATION_MODES = [
    "Solve required current/power for target pressure",
    "Predict thrust from entered current density",
    "Predict thrust from entered total current",
    "Hover-margin analysis",
]

OPTIMIZATION_TARGETS = [
    "Maximize secondary B-odd force per kW (legacy)",
    "Maximize tethered hover margin",
    "Maximize untethered hover margin",
    "Maximize measurement SNR",
    "Minimize required current density",
]

MASS_SCALING_MODES = [
    "Area-scaled dry mass",
    "Fixed current mass",
    "Volume-scaled dry mass",
    "Preset mass per prototype scale",
]

PARAMETER_SAMPLING_MODES = [
    "diameter sweep only",
    "small structured grid",
    "random multivariable sample",
]

METHOD_SAMPLING_MODES = [
    "Current methods only",
    "Sweep selected method families",
    "Broad method comparison",
]

PARAMETER_VARIABLE_OPTIONS = ["B_T", "sigma_S_m", "delta_m", "diameter_m", "eta"]
HEATMAP_VARIABLE_OPTIONS = [
    "diameter_m",
    "B_T",
    "sigma_S_m",
    "delta_m",
    "eta",
    "active_area_fraction",
    "dry_mass_kg",
    "pressure_Pa",
]
COLOR_MODES = ["Optimization goodness", "Raw metric"]
ENGINEERING_GOODNESS_COLORSCALE = [
    [0.0, "#be185d"],
    [0.5, "#f59e0b"],
    [1.0, "#2dd4bf"],
]
ENGINEERING_LOWER_IS_BETTER_COLORSCALE = [
    [0.0, "#2dd4bf"],
    [0.5, "#f59e0b"],
    [1.0, "#be185d"],
]
HOVER_MARGIN_DIVERGING_COLORSCALE = [
    [0.0, "#be185d"],
    [0.32, "#fb7185"],
    [0.46, "#f59e0b"],
    [0.5, "#e2e8f0"],
    [0.7, "#38bdf8"],
    [1.0, "#2dd4bf"],
]
HOVER_MARGIN_METRICS = {"tethered_hover_margin_kg", "untethered_hover_margin_kg"}
PARAMETER_COLOR_METRICS = [
    "lift_kg_per_kW",
    "total_power_kW",
    "lift_mass_equivalent_kg",
    "b_odd_force_N",
    "tethered_hover_margin_kg",
    "untethered_hover_margin_kg",
    "current_density_A_m2",
    "voltage_V",
    "estimated_build_cost_usd",
    "cost_per_lift_kg",
    "lift_kg_per_1000_usd",
]
HEATMAP_FACET_OPTIONS = [
    "None",
    *HEATMAP_VARIABLE_OPTIONS,
    "plasma_method",
    "magnetic_system",
    "current_drive",
    "power_architecture",
]
HEATMAP_LABELS = {
    "diameter_m": "Diameter (m)",
    "B_T": "Magnetic field B (T)",
    "sigma_S_m": "Conductivity σ (S/m)",
    "delta_m": "Interaction thickness δ (m)",
    "eta": "Coupling efficiency η",
    "active_area_fraction": "Active area fraction",
    "dry_mass_kg": "Dry mass (kg)",
    "pressure_Pa": "Pressure target (Pa)",
    "lift_kg_per_kW": "Lift per kW",
    "total_power_kW": "Total power (kW)",
    "lift_mass_equivalent_kg": "Lift equivalent (kg)",
    "b_odd_force_N": "B-odd force, secondary diagnostic (N)",
    "tethered_hover_margin_kg": "Tethered hover margin (kg)",
    "untethered_hover_margin_kg": "Untethered hover margin (kg)",
    "tethered_hover_gap_kg": "Legacy tethered shortfall field (kg)",
    "untethered_hover_gap_kg": "Legacy untethered shortfall field (kg)",
    "current_density_A_m2": "Current density (A/m2)",
    "voltage_V": "Voltage (V)",
    "estimated_build_cost_usd": "Estimated build cost (USD)",
    "cost_per_lift_kg": "Cost per lift kg (USD/kg)",
    "lift_kg_per_1000_usd": "Lift per $1k (kg/$1k)",
    "lift_kw_cost_score": "Lift / power / cost score",
    "balanced_score": "Balanced exploratory trade score",
    "balanced_first_build_score": "Balanced exploratory cost / performance score",
}
HEATMAP_VIEW_OPTIONS = [*HEATMAP_VIEW_PRESETS.keys(), "Custom"]
HEATMAP_PRESET_STATE_KEYS = {
    "x_variable": "parameter_heatmap_x",
    "y_variable": "parameter_heatmap_y",
    "color_metric": "parameter_heatmap_metric",
    "contour_metric": "parameter_heatmap_contour_metric",
    "facet_variable": "parameter_heatmap_facet",
    "log_axes": "parameter_heatmap_log_axes",
}
PARAMETER_OBJECTIVES = [
    "total_power_kW",
    "lift_mass_equivalent_kg",
    "lift_kg_per_kW",
    "tethered_hover_margin_kg",
    "untethered_hover_margin_kg",
    "measurement_snr",
    "required_current_density_A_m2",
]
DECISION_OBJECTIVE_OPTIONS = {
    "maximize_lift_per_kW": "Maximize lift per kW",
    "maximize_lift": "Maximize lift",
    "minimize_total_power": "Minimize total power",
    "minimize_diameter": "Minimize diameter",
    "maximize_tethered_hover_margin": "Maximize tethered hover margin",
    "maximize_untethered_hover_margin": "Maximize untethered hover margin",
    "balanced_build_candidate": "Balanced exploratory trade score",
    "minimize_estimated_build_cost": "Minimize estimated build cost",
    "maximize_lift_per_1000_usd": "Maximize lift per $1k",
    "minimize_cost_per_lift_kg": "Minimize cost per lift kg",
    "maximize_lift_kw_cost_blended": "Maximize lift / kW / cost score",
    "balanced_first_build": "Balanced exploratory cost / performance score",
}
DECISION_OBJECTIVE_METRIC = {
    "maximize_lift_per_kW": "lift_kg_per_kW",
    "maximize_lift": "lift_mass_equivalent_kg",
    "minimize_total_power": "total_power_kW",
    "minimize_diameter": "diameter_m",
    "maximize_tethered_hover_margin": "tethered_hover_margin_kg",
    "maximize_untethered_hover_margin": "untethered_hover_margin_kg",
    "balanced_build_candidate": "balanced_score",
    "minimize_estimated_build_cost": "estimated_build_cost_usd",
    "maximize_lift_per_1000_usd": "lift_kg_per_1000_usd",
    "minimize_cost_per_lift_kg": "cost_per_lift_kg",
    "maximize_lift_kw_cost_blended": "lift_kw_cost_score",
    "balanced_first_build": "balanced_first_build_score",
}
SCATTER_MATRIX_VARIABLES = [
    "diameter_m",
    "B_T",
    "sigma_S_m",
    "delta_m",
    "eta",
    "current_density_A_m2",
    "voltage_V",
    "total_power_kW",
    "lift_mass_equivalent_kg",
    "lift_kg_per_kW",
    "tethered_hover_margin_kg",
    "estimated_build_cost_usd",
    "lift_kg_per_1000_usd",
]

PARALLEL_LABELS = dict(PARALLEL_COORDINATE_LABELS)
PARALLEL_DATA_SOURCES = [
    "Broad numeric sample",
    "Current sweep / visible candidates",
    "Top ranked candidates",
    "Feasible candidates only",
    "Current method family sample",
]
PARALLEL_RANK_OPTIONS = {
    "selected_objective": "Selected objective",
    "lift_kg_per_kW": "Lift per kW",
    "total_power_kW": "Total power",
    "lift_mass_equivalent_kg": "Lift equivalent",
    "tethered_hover_margin_kg": "Tethered hover margin",
    "estimated_build_cost_usd": "Estimated build cost",
    "lift_kg_per_1000_usd": "Lift per $1k",
}
PARALLEL_COLOR_OPTIONS = {
    "lift_kg_per_kW": "Lift per kW",
    "lift_mass_equivalent_kg": "Lift equivalent",
    "total_power_kW": "Total power",
    "tethered_hover_margin_kg": "Tethered hover margin",
    "estimated_build_cost_usd": "Estimated build cost",
    "lift_kg_per_1000_usd": "Lift per $1k",
    "hover_tier": "Hover tier",
    "feasibility_label": "Feasibility",
}

DEFAULT_KEYS = {
    "test_goal_key": "pressure_density_demo",
    "scale_key": "small_0p5m",
    "calculation_mode": CALCULATION_MODES[0],
    "power_key": "tethered_external",
    "plasma_key": "potassium_seeded_hot_air",
    "magnetic_key": "ndfeb_halbach",
    "current_key": "direct_electrodes",
    "pressure_key": "strong_lab_100pa",
    "measurement_key": "pendulum_balance",
    "optimization_target": OPTIMIZATION_TARGETS[0],
    "mass_scaling_mode": MASS_SCALING_MODES[0],
    "diameter_exploration_range": PROTOTYPE_RANGE,
    "custom_max_diameter_m": 4.0,
    "use_log_diameter_axis": True,
    "parallel_data_source": PARALLEL_DATA_SOURCES[0],
    "parallel_top_n": 50,
    "parallel_rank_metric": "selected_objective",
    "parallel_color_mode": "lift_kg_per_kW",
    "parallel_hide_infeasible": True,
    "parallel_show_constant_dimensions": False,
    "parallel_use_log_dimensions": True,
    "decision_objective": "maximize_lift_per_kW",
    "color_mode": "Optimization goodness",
    "cost_model_mode": "rough_default_estimates",
    "cost_contingency_factor": 1.3,
    "cost_surplus_discount_factor": 1.0,
    "cost_custom_fabrication_multiplier": 1.0,
    "filter_tethered_hover_capable": False,
    "filter_untethered_hover_capable": False,
    "filter_hide_idealized_candidates": False,
    "guided_objective": "lowest_tethered_hover_gap",
    "guided_max_budget_usd": 0.0,
    "guided_max_diameter_m": 4.0,
    "guided_max_power_kW": 0.0,
    "guided_tethered_only": False,
    "guided_hide_invalid_unresolved": False,
    "guided_authoritative_only": False,
    "guided_exploratory_allowed": True,
    "guided_near_hover_threshold_kg": DEFAULT_NEAR_HOVER_THRESHOLD_KG,
    "guided_show_only_near_hover": False,
    "guided_show_diagnostic_only": True,
    "guided_tethered_hover_only": False,
    "guided_max_tethered_gap_kg": 0.0,
    "guided_max_untethered_gap_kg": 0.0,
    "guided_hover_shortlist": "all",
    "guided_hover_workbench_mode": "Tethered",
}

SECTION_KEYS = {
    "Prototype": [
        "diameter",
        "active_fraction",
        "dry_mass",
        "instrumentation_mass",
        "plasma_mass",
        "current_drive_mass",
        "margin_fraction",
    ],
    "MHD / plasma": [
        "B",
        "sigma",
        "delta",
        "eta",
        "current_path",
        "target_pressure",
        "entered_current_density",
        "entered_total_current",
    ],
    "Power": [
        "duration",
        "specific_energy",
        "specific_power",
        "electronics_specific_power",
        "tether_length",
        "tether_resistance",
        "tether_linear_mass",
        "tether_supported_fraction",
    ],
    "Measurement": ["force_noise", "emi_penalty"],
    "Advanced": [
        "max_current_density",
        "max_current",
        "max_voltage",
        "max_ohmic_power",
        "max_total_power",
        "max_gross_mass",
    ],
}

QUICK_CONTROL_KEYS = [
    "diameter",
    "active_fraction",
    "dry_mass",
    "target_pressure",
    "B",
    "sigma",
    "delta",
    "eta",
    "current_path",
    "entered_current_density",
    "entered_total_current",
    "duration",
    "force_noise",
    "emi_penalty",
]
LIVE_CONTROL_KEYS = [
    "diameter",
    "active_fraction",
    "target_pressure",
    "B",
    "sigma",
    "delta",
    "eta",
]

PRESET_SYNC_KEYS = [
    key for section_keys in SECTION_KEYS.values() for key in section_keys
]
WORKFLOW_SIGNATURE_KEYS = [
    "test_goal_key",
    "scale_key",
    "calculation_mode",
    "power_key",
    "plasma_key",
    "magnetic_key",
    "current_key",
    "pressure_key",
    "measurement_key",
    "optimization_target",
]

UI_NUMERIC_CAP = 1e150

FALLBACK_PRESETS: dict[str, dict[str, dict[str, Any]]] = {
    "test_goals": {
        "pressure_density_demo": {
            "label": "Pressure-density demonstration",
            "target_pressure_Pa": 100,
            "hover_required": False,
        }
    },
    "prototype_scales": {
        "small_0p5m": {
            "label": "Small saucer, 0.5 m",
            "diameter_m": 0.5,
            "active_area_fraction": 0.6,
            "dry_mass_kg": 2.0,
        }
    },
    "pressure_targets": {
        "strong_lab_100pa": {
            "label": "100 Pa strong lab-scale pressure",
            "pressure_Pa": 100,
        }
    },
    "power_architectures": {
        "tethered_external": {
            "label": "Tethered external power",
            "onboard_energy_required": False,
            "include_tether_losses": True,
            "tether_supported_fraction": 0.5,
            "tether_length_m": 3.0,
            "tether_resistance_ohm_per_m": 0.001,
            "tether_linear_mass_kg_m": 0.05,
        }
    },
    "plasma_methods": {
        "potassium_seeded_hot_air": {
            "label": "Potassium-seeded hot-air MHD",
            "sigma_S_m": [5.0, 40.0, 100.0],
            "interaction_thickness_m": [0.03, 0.10, 0.50],
            "coupling_efficiency": [0.05, 0.30, 0.70],
            "risk_flags": ["high temperature", "alkali chemistry"],
        }
    },
    "magnetic_systems": {
        "ndfeb_halbach": {
            "label": "NdFeB Halbach/yoke",
            "B_T": [0.2, 0.8, 1.2],
            "field_mass_coefficient_kg_per_T_m2": 60,
            "coil_power_coefficient_W_per_T2_m2": 0,
            "risk_flags": ["field limited"],
        }
    },
    "current_drives": {
        "direct_electrodes": {
            "label": "Direct Faraday electrodes",
            "current_path_m": [0.005, 0.02, 0.10],
            "max_current_density_A_m2": 1.0e7,
            "max_voltage_V": 100000,
            "risk_flags": ["electrode erosion"],
        }
    },
    "measurement_setups": {
        "pendulum_balance": {
            "label": "Pendulum thrust balance",
            "force_noise_N": 0.01,
            "emi_penalty_factor": 2,
        }
    },
}


def preset_family(
    presets: dict[str, Any], family_name: str
) -> dict[str, dict[str, Any]]:
    family = presets.get(family_name, {}).get(family_name, {})
    if isinstance(family, dict) and family:
        return family
    return FALLBACK_PRESETS[family_name]


def label_for(key: str, record: dict[str, Any]) -> str:
    return str(record.get("label", key.replace("_", " ")))


def preset_default(record: dict[str, Any], key: str, fallback: Any) -> Any:
    return triple_nominal(record.get(key, fallback))


def preset_bounds(
    record: dict[str, Any], key: str, fallback: tuple[float, float, float]
) -> tuple[float, float, float]:
    value = record.get(key)
    if isinstance(value, list) and len(value) == 3:
        return float(value[0]), float(value[1]), float(value[2])
    return fallback


def money_power(power_W: float) -> str:
    if not math.isfinite(power_W):
        return "infeasible"
    if abs(power_W) >= 1e6:
        return f"{power_W / 1e6:,.2f} MW"
    return f"{power_W / 1e3:,.2f} kW"


def status_label(ok: bool) -> str:
    return "PASS" if ok else "GAP"


def kg_gap(force_margin_N: float) -> float:
    if not math.isfinite(force_margin_N):
        return float("nan")
    return max(0.0, -force_margin_N / G0)


def kg_margin(force_margin_N: float) -> float:
    if not math.isfinite(force_margin_N):
        return float("nan")
    return force_margin_N / G0


def ui_safe_value(
    value: float, label: str, warnings: list[str], fallback: float = 0.0
) -> float:
    try:
        value = float(value)
    except (OverflowError, TypeError, ValueError):
        warnings.append(
            f"{label} was not finite and was replaced with a bounded infeasible value."
        )
        return fallback
    if not math.isfinite(value):
        warnings.append(
            f"{label} became non-finite and was replaced with a bounded infeasible value."
        )
        return fallback
    if abs(value) > UI_NUMERIC_CAP:
        warnings.append(
            f"{label} exceeded the numeric guardrail and was capped for display."
        )
        return math.copysign(UI_NUMERIC_CAP, value)
    return value


def ui_mhd_pressure(
    J_A_m2: float, B_T: float, delta_m: float, eta: float, warnings: list[str]
) -> float:
    try:
        pressure = mhd_pressure(J_A_m2, B_T, delta_m, eta)
    except (OverflowError, ValueError):
        warnings.append(
            "Prediction pressure exceeded the numeric guardrail; result is marked infeasible."
        )
        return UI_NUMERIC_CAP
    return ui_safe_value(pressure, "Prediction pressure", warnings, UI_NUMERIC_CAP)


def pressure_target_from_goal(goal: dict[str, Any], pressure: dict[str, Any]) -> float:
    return float(goal.get("target_pressure_Pa", pressure.get("pressure_Pa", 100.0)))


def solver_power_architecture(power_key: str, power_record: dict[str, Any]) -> str:
    if power_record.get("onboard_energy_required", False):
        return power_key
    return "tethered_external"


def test_goal_workflow_updates(
    goal: dict[str, Any], available_power_keys: set[str]
) -> dict[str, str]:
    """Return the workflow defaults explicitly required by a test-goal preset."""

    updates: dict[str, str] = {}
    if bool(goal.get("hover_required", False)):
        updates["calculation_mode"] = "Hover-margin analysis"
    elif goal.get("target_pressure_Pa") is not None:
        updates["calculation_mode"] = "Solve required current/power for target pressure"
    requested_power = goal.get("power_architecture")
    if isinstance(requested_power, str) and requested_power in available_power_keys:
        updates["power_key"] = requested_power
    return updates


def apply_test_goal_workflow_updates() -> None:
    """Apply goal-declared workflow fields when the goal selector changes."""

    goal_key = st.session_state.get("test_goal_key")
    goal = test_goals.get(goal_key, {})
    updates = test_goal_workflow_updates(goal, set(power_architectures))
    for key, value in updates.items():
        st.session_state[key] = value


def collect_risk_flags(*records: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    for record in records:
        for flag in record.get("risk_flags", []):
            if flag not in flags:
                flags.append(str(flag))
        if record.get("idealized") and "idealized preset used" not in flags:
            flags.append("idealized preset used")
    return flags


def current_records() -> tuple[dict[str, Any], ...]:
    return (
        test_goals[st.session_state["test_goal_key"]],
        prototype_scales[st.session_state["scale_key"]],
        pressure_targets[st.session_state["pressure_key"]],
        power_architectures[st.session_state["power_key"]],
        plasma_methods[st.session_state["plasma_key"]],
        magnetic_systems[st.session_state["magnetic_key"]],
        current_drives[st.session_state["current_key"]],
        measurement_setups[st.session_state["measurement_key"]],
    )


def scenario_defaults() -> dict[str, float]:
    goal, scale, pressure, power_arch, plasma, magnetic, current_drive, measurement = (
        current_records()
    )
    B_min, B_default, B_max = preset_bounds(magnetic, "B_T", (0.01, 0.8, 20.0))
    sigma_min, sigma_default, sigma_max = preset_bounds(
        plasma, "sigma_S_m", (1.0e-8, 40.0, 1000.0)
    )
    delta_min, delta_default, delta_max = preset_bounds(
        plasma, "interaction_thickness_m", (1.0e-6, 0.1, 1.0)
    )
    eta_min, eta_default, eta_max = preset_bounds(
        plasma, "coupling_efficiency", (0.001, 0.3, 1.0)
    )
    path_min, path_default, path_max = preset_bounds(
        current_drive, "current_path_m", (1.0e-5, 0.02, 0.5)
    )

    return {
        "diameter": float(scale.get("diameter_m", 0.5)),
        "active_fraction": float(scale.get("active_area_fraction", 0.6)),
        "dry_mass": float(scale.get("dry_mass_kg", 2.0)),
        "instrumentation_mass": 0.5,
        "plasma_mass": 0.5,
        "current_drive_mass": 0.5,
        "margin_fraction": 0.15,
        "target_pressure": pressure_target_from_goal(goal, pressure),
        "entered_current_density": 1.0e5,
        "entered_total_current": 1000.0,
        "B": B_default,
        "B_min": B_min,
        "B_max": B_max,
        "sigma": sigma_default,
        "sigma_min": sigma_min,
        "sigma_max": sigma_max,
        "delta": delta_default,
        "delta_min": delta_min,
        "delta_max": delta_max,
        "eta": eta_default,
        "eta_min": eta_min,
        "eta_max": eta_max,
        "current_path": path_default,
        "current_path_min": path_min,
        "current_path_max": path_max,
        "duration": float(goal.get("duration_s", 5.0)),
        "specific_energy": float(power_arch.get("specific_energy_Wh_kg", 200.0)),
        "specific_power": float(power_arch.get("specific_power_W_kg", 1500.0)),
        "electronics_specific_power": float(
            power_arch.get("power_electronics_specific_power_W_kg", 3000.0)
        ),
        "tether_length": float(power_arch.get("tether_length_m", 3.0)),
        "tether_resistance": float(
            power_arch.get("tether_resistance_ohm_per_m", 0.001)
        ),
        "tether_linear_mass": float(power_arch.get("tether_linear_mass_kg_m", 0.05)),
        "tether_supported_fraction": float(
            power_arch.get("tether_supported_fraction", 0.5)
        ),
        "force_noise": float(measurement.get("force_noise_N", 0.01)),
        "emi_penalty": float(measurement.get("emi_penalty_factor", 2.0)),
        "max_current_density": float(
            current_drive.get("max_current_density_A_m2", 1.0e7)
        ),
        "max_current": 1.0e7,
        "max_voltage": float(current_drive.get("max_voltage_V", 1.0e5)),
        "max_ohmic_power": 1.0e9,
        "max_total_power": 1.0e9,
        "max_gross_mass": 1.0e6,
    }


def apply_defaults(
    defaults: dict[str, float],
    keys: list[str] | None = None,
    include_quick: bool = False,
) -> None:
    keys = keys or [
        key for section_keys in SECTION_KEYS.values() for key in section_keys
    ]
    for key in keys:
        if key in defaults:
            st.session_state[key] = defaults[key]
            if include_quick and key in QUICK_CONTROL_KEYS:
                st.session_state[f"quick_{key}"] = defaults[key]
            if include_quick and key in LIVE_CONTROL_KEYS:
                st.session_state[f"live_{key}"] = defaults[key]


def apply_heatmap_view_to_state(preset_name: str) -> None:
    settings = heatmap_view_preset(preset_name)
    for setting_key, state_key in HEATMAP_PRESET_STATE_KEYS.items():
        value = settings.get(setting_key)
        if setting_key in {"contour_metric", "facet_variable"} and value is None:
            value = "None"
        st.session_state[state_key] = value


def initialize_heatmap_state() -> None:
    st.session_state.setdefault(
        "parameter_heatmap_view_preset", DEFAULT_HEATMAP_VIEW_PRESET
    )
    if st.session_state["parameter_heatmap_view_preset"] not in HEATMAP_VIEW_OPTIONS:
        st.session_state["parameter_heatmap_view_preset"] = DEFAULT_HEATMAP_VIEW_PRESET
        apply_heatmap_view_to_state(DEFAULT_HEATMAP_VIEW_PRESET)
    settings = heatmap_view_preset(DEFAULT_HEATMAP_VIEW_PRESET)
    for setting_key, state_key in HEATMAP_PRESET_STATE_KEYS.items():
        value = settings.get(setting_key)
        if setting_key in {"contour_metric", "facet_variable"} and value is None:
            value = "None"
        st.session_state.setdefault(state_key, value)
    if st.session_state.get("parameter_heatmap_metric") not in PARAMETER_COLOR_METRICS:
        st.session_state["parameter_heatmap_view_preset"] = DEFAULT_HEATMAP_VIEW_PRESET
        apply_heatmap_view_to_state(DEFAULT_HEATMAP_VIEW_PRESET)
    st.session_state.setdefault("parameter_heatmap_grid_resolution", 25)
    st.session_state.setdefault("parameter_heatmap_current_marker", True)
    st.session_state.setdefault("parameter_heatmap_best_marker", True)
    st.session_state.setdefault("parameter_heatmap_show_infeasible", True)
    st.session_state.setdefault("parameter_heatmap_authoritative_only", False)
    st.session_state.setdefault("parameter_heatmap_cell_labels", False)
    st.session_state.setdefault("parameter_heatmap_include_10m_reference", False)
    st.session_state.setdefault("parameter_heatmap_refresh_nonce", 0)


def apply_selected_heatmap_view() -> None:
    preset_name = str(
        st.session_state.get(
            "parameter_heatmap_view_preset", DEFAULT_HEATMAP_VIEW_PRESET
        )
    )
    if preset_name != "Custom":
        apply_heatmap_view_to_state(preset_name)


def mark_heatmap_view_custom() -> None:
    st.session_state["parameter_heatmap_view_preset"] = "Custom"


def request_heatmap_refresh() -> None:
    st.session_state["parameter_heatmap_refresh_nonce"] = (
        int(st.session_state.get("parameter_heatmap_refresh_nonce", 0)) + 1
    )


def current_workflow_signature(session_state: Any) -> tuple[tuple[str, Any], ...]:
    return tuple((key, session_state.get(key)) for key in WORKFLOW_SIGNATURE_KEYS)


def _value_matches_default(value: Any, default: Any, rel_tol: float = 1e-9) -> bool:
    if isinstance(value, (int, float)) and isinstance(default, (int, float)):
        return math.isclose(
            float(value), float(default), rel_tol=rel_tol, abs_tol=rel_tol
        )
    return value == default


def manual_override_keys_against(
    defaults: dict[str, float], keys: list[str] | None = None
) -> list[str]:
    override_keys: list[str] = []
    for key in keys or PRESET_SYNC_KEYS:
        if (
            key in defaults
            and key in st.session_state
            and not _value_matches_default(st.session_state[key], defaults[key])
        ):
            override_keys.append(key)
    return override_keys


def sync_canonical_state_to_workflow_defaults(defaults: dict[str, float]) -> list[str]:
    signature = current_workflow_signature(st.session_state)
    previous_signature = st.session_state.get("_workflow_signature")
    previous_defaults = st.session_state.get("_workflow_defaults")
    if previous_defaults is None:
        st.session_state["_workflow_signature"] = signature
        st.session_state["_workflow_defaults"] = dict(defaults)
        return manual_override_keys_against(defaults)
    if previous_signature == signature:
        st.session_state["_workflow_defaults"] = dict(defaults)
        return manual_override_keys_against(defaults)

    preserved_overrides: list[str] = []
    for key in PRESET_SYNC_KEYS:
        if key not in defaults:
            continue
        was_manual = (
            key in previous_defaults
            and key in st.session_state
            and not _value_matches_default(
                st.session_state[key], previous_defaults[key]
            )
        )
        if was_manual:
            preserved_overrides.append(key)
            continue
        st.session_state[key] = defaults[key]
        if key in QUICK_CONTROL_KEYS:
            st.session_state[f"quick_{key}"] = defaults[key]
        if key in LIVE_CONTROL_KEYS:
            st.session_state[f"live_{key}"] = defaults[key]
    st.session_state["_workflow_signature"] = signature
    st.session_state["_workflow_defaults"] = dict(defaults)
    return preserved_overrides


def sync_state_from_quick(key: str) -> None:
    st.session_state[key] = st.session_state[f"quick_{key}"]
    if key in LIVE_CONTROL_KEYS:
        st.session_state[f"live_{key}"] = st.session_state[key]


def sync_state_from_live(key: str) -> None:
    st.session_state[key] = st.session_state[f"live_{key}"]
    if key in QUICK_CONTROL_KEYS:
        st.session_state[f"quick_{key}"] = st.session_state[key]


def sync_widget_states_from_canonical(key: str) -> None:
    if key in QUICK_CONTROL_KEYS:
        st.session_state[f"quick_{key}"] = st.session_state[key]
    if key in LIVE_CONTROL_KEYS:
        st.session_state[f"live_{key}"] = st.session_state[key]


def sync_form_widget_states(keys: tuple[str, ...]) -> None:
    for key in keys:
        if key in st.session_state:
            sync_widget_states_from_canonical(key)


def reset_all_to_default_keys() -> None:
    for key, value in DEFAULT_KEYS.items():
        st.session_state[key] = value
    apply_defaults(scenario_defaults(), include_quick=True)
    st.session_state.pop("_workflow_signature", None)
    st.session_state.pop("_workflow_defaults", None)
    st.session_state["parameter_heatmap_view_preset"] = DEFAULT_HEATMAP_VIEW_PRESET
    apply_heatmap_view_to_state(DEFAULT_HEATMAP_VIEW_PRESET)
    st.session_state["parameter_heatmap_grid_resolution"] = 25
    st.session_state["parameter_heatmap_cell_labels"] = False
    st.session_state["parameter_heatmap_include_10m_reference"] = False
    st.session_state["parameter_heatmap_refresh_nonce"] = 0
    st.session_state.pop("guided_selected_candidate", None)
    st.session_state.pop("_diameter_range_max", None)
    st.session_state.pop("_loaded_candidate_notice", None)


def select_guided_candidate(design_id: str) -> None:
    st.session_state["guided_selected_candidate"] = design_id


def initialize_state() -> None:
    for key, value in DEFAULT_KEYS.items():
        st.session_state.setdefault(key, value)
    if st.session_state.get("calculation_mode") == "Hover-gap analysis":
        st.session_state["calculation_mode"] = "Hover-margin analysis"
    margin_state_migrations = {
        "tethered_hover_gap_kg": "tethered_hover_margin_kg",
        "untethered_hover_gap_kg": "untethered_hover_margin_kg",
    }
    for state_key in (
        "decision_scatter_matrix_color",
        "parameter_table_sort",
        "parameter_sensitivity_objective",
    ):
        current_value = st.session_state.get(state_key)
        if current_value in margin_state_migrations:
            st.session_state[state_key] = margin_state_migrations[current_value]
    if st.session_state.pop("_reset_all_pending", False):
        reset_all_to_default_keys()
        return
    pending_candidate = st.session_state.pop("_pending_live_candidate", None)
    if isinstance(pending_candidate, dict):
        for key, value in pending_candidate.items():
            if key in PRESET_SYNC_KEYS or key in WORKFLOW_SIGNATURE_KEYS:
                st.session_state[key] = value
                if key in QUICK_CONTROL_KEYS:
                    st.session_state[f"quick_{key}"] = value
                if key in LIVE_CONTROL_KEYS:
                    st.session_state[f"live_{key}"] = value
    pending_section = st.session_state.pop("_section_reset_pending", None)
    if pending_section in SECTION_KEYS:
        apply_defaults(
            scenario_defaults(), SECTION_KEYS[pending_section], include_quick=True
        )
    defaults = scenario_defaults()
    valid_parallel_values = {
        "parallel_data_source": set(PARALLEL_DATA_SOURCES),
        "parallel_rank_metric": set(PARALLEL_RANK_OPTIONS),
        "parallel_color_mode": set(PARALLEL_COLOR_OPTIONS),
        "decision_objective": set(DECISION_OBJECTIVE_OPTIONS),
        "color_mode": set(COLOR_MODES),
        "cost_model_mode": set(COST_MODEL_MODE_LABELS),
        "guided_objective": set(guided_objective_keys()),
        "guided_hover_shortlist": set(hover_shortlist_keys()),
        "guided_hover_workbench_mode": {"Tethered", "Untethered"},
        "optimization_target": set(OPTIMIZATION_TARGETS),
        "diameter_exploration_range": set(DIAMETER_EXPLORATION_OPTIONS),
    }
    for key, valid_values in valid_parallel_values.items():
        if st.session_state.get(key) not in valid_values:
            st.session_state[key] = DEFAULT_KEYS[key]
    for key in [key for section_keys in SECTION_KEYS.values() for key in section_keys]:
        st.session_state.setdefault(key, defaults[key])
    for key in QUICK_CONTROL_KEYS:
        if key in st.session_state:
            st.session_state.setdefault(f"quick_{key}", st.session_state[key])
    for key in LIVE_CONTROL_KEYS:
        if key in st.session_state:
            st.session_state.setdefault(f"live_{key}", st.session_state[key])


def sync_diameter_range_state(max_diameter_m: float) -> None:
    previous_max = float(st.session_state.get("_diameter_range_max", 4.0))
    guided_max = float(st.session_state.get("guided_max_diameter_m", previous_max))
    if _value_matches_default(guided_max, previous_max):
        st.session_state["guided_max_diameter_m"] = max_diameter_m
    else:
        st.session_state["guided_max_diameter_m"] = min(guided_max, max_diameter_m)
    st.session_state["_diameter_range_max"] = max_diameter_m
    clamp_state_value("diameter", 0.3, max_diameter_m, include_quick=True)


def changed_from_default(
    key: str, defaults: dict[str, float], rel_tol: float = 1e-9
) -> bool:
    if key not in defaults:
        return False
    current = st.session_state.get(key)
    target = defaults[key]
    if isinstance(current, (int, float)) and isinstance(target, (int, float)):
        return not math.isclose(
            float(current), float(target), rel_tol=rel_tol, abs_tol=rel_tol
        )
    return current != target


def section_override_status(section: str, defaults: dict[str, float]) -> None:
    changed = [
        key for key in SECTION_KEYS[section] if changed_from_default(key, defaults)
    ]
    if changed:
        st.warning(f"Manual override active: {', '.join(changed)}")
    else:
        st.caption("Using preset defaults for this section.")


def revert_section_button(section: str, defaults: dict[str, float]) -> None:
    if st.button(f"Revert {section} to preset", key=f"revert_{section}"):
        st.session_state["_section_reset_pending"] = section
        st.rerun()


def clamp_state_value(
    key: str, low: float, high: float, include_quick: bool = False
) -> None:
    value = float(st.session_state.get(key, low))
    st.session_state[key] = min(max(value, low), high)
    quick = f"quick_{key}"
    if include_quick and quick in st.session_state:
        st.session_state[quick] = min(max(float(st.session_state[quick]), low), high)
    live = f"live_{key}"
    if include_quick and live in st.session_state:
        st.session_state[live] = min(max(float(st.session_state[live]), low), high)


def slider_step(low: float, high: float, fallback: float) -> float:
    span = abs(high - low)
    if span <= 0:
        return fallback
    return max(span / 100.0, fallback)


def classify_bottleneck(solution: PrototypeSolution, risk_flags: list[str]) -> str:
    cfg = solution.config
    idealized = (
        cfg.idealized_used
        or "IDEALIZED_PRESET_USED" in solution.flags
        or "idealized preset used" in risk_flags
    )
    if idealized:
        return "idealized assumptions active"
    if solution.measurement.snr < 5:
        return "measurement SNR too low"
    if cfg.sigma_S_m <= 1.0e-3 or "CONDUCTIVITY_LOW" in solution.flags:
        return "conductivity too low"
    if cfg.B_T < 0.2:
        return "magnetic field too low"
    if cfg.interaction_thickness_m < 0.01 or "THIN_LAYER_PENALTY" in solution.flags:
        return "interaction thickness too small"
    if (
        not solution.hover.tethered_hover
        and solution.config.power_architecture.startswith("tethered")
    ):
        return "tethered mass too high"
    if (
        not solution.hover.burst_untethered_hover
        and solution.onboard_power_mass_kg > solution.tethered_onboard_mass_kg
    ):
        return "onboard power mass too high"
    if solution.total_external_power_W > 100_000:
        return "power too high"
    if not solution.hover.burst_untethered_hover:
        return "force-only / below hover"
    return "force-only / below hover"


def hover_rows(solution: PrototypeSolution) -> pd.DataFrame:
    lift_kg = solution.hover.lift_mass_equivalent_kg
    force_only_ok = solution.thrust_N > 0 and solution.measurement.snr >= 5
    pressure_demo_ok = solution.pressure_Pa >= 100
    sustained_ok = solution.hover.sustained_untethered_hover
    sustained_margin = solution.hover.force_margin_untethered_N
    if solution.config.duration_s < 60 and solution.hover.burst_untethered_hover:
        sustained_margin = min(sustained_margin, -1e-9)

    return pd.DataFrame(
        [
            {
                "tier": "Force-only / secondary B-reversal diagnostic",
                "status": status_label(force_only_ok),
                "force_margin_N": solution.thrust_N,
                "lift_mass_equivalent_kg": lift_kg,
                "mass_gap_kg": 0.0 if force_only_ok else float("nan"),
            },
            {
                "tier": "Pressure-density demo (>=100 Pa)",
                "status": status_label(pressure_demo_ok),
                "force_margin_N": solution.thrust_N,
                "lift_mass_equivalent_kg": lift_kg,
                "mass_gap_kg": 0.0 if pressure_demo_ok else float("nan"),
            },
            {
                "tier": "Tethered hover",
                "status": status_label(solution.hover.tethered_hover),
                "force_margin_N": solution.hover.force_margin_tethered_N,
                "lift_mass_equivalent_kg": lift_kg,
                "mass_gap_kg": kg_gap(solution.hover.force_margin_tethered_N),
            },
            {
                "tier": "Burst untethered hover",
                "status": status_label(solution.hover.burst_untethered_hover),
                "force_margin_N": solution.hover.force_margin_untethered_N,
                "lift_mass_equivalent_kg": lift_kg,
                "mass_gap_kg": kg_gap(solution.hover.force_margin_untethered_N),
            },
            {
                "tier": "Sustained untethered hover (>=60 s)",
                "status": status_label(sustained_ok),
                "force_margin_N": sustained_margin,
                "lift_mass_equivalent_kg": lift_kg,
                "mass_gap_kg": kg_gap(sustained_margin),
            },
        ]
    )


def mass_breakdown_rows(solution: PrototypeSolution) -> pd.DataFrame:
    mb = solution.mass_breakdown
    return pd.DataFrame(
        [
            {"item": "Dry mass", "mass_kg": mb.dry_mass_kg, "kind": "component"},
            {
                "item": "Field system mass",
                "mass_kg": mb.field_mass_kg,
                "kind": "component",
            },
            {
                "item": "Plasma/current system mass",
                "mass_kg": mb.plasma_system_mass_kg + mb.current_drive_mass_kg,
                "kind": "component",
            },
            {
                "item": "Instrumentation mass",
                "mass_kg": mb.instrumentation_mass_kg,
                "kind": "component",
            },
            {
                "item": "Tether-supported mass",
                "mass_kg": mb.tether_supported_mass_kg,
                "kind": "component",
            },
            {
                "item": "Onboard power-buffer mass",
                "mass_kg": mb.power_buffer_mass_kg,
                "kind": "component",
            },
            {
                "item": "Onboard power mass",
                "mass_kg": mb.onboard_power_mass_kg,
                "kind": "component",
            },
            {
                "item": "Thermal/system margin mass",
                "mass_kg": mb.thermal_mass_kg + mb.margin_mass_kg,
                "kind": "component",
            },
            {
                "item": "Gross tethered onboard mass",
                "mass_kg": mb.onboard_without_power_kg,
                "kind": "total",
            },
            {
                "item": "Gross untethered mass",
                "mass_kg": mb.gross_untethered_kg,
                "kind": "total",
            },
        ]
    )


def power_breakdown_rows(solution: PrototypeSolution) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"item": "Ohmic plasma power", "power_W": solution.ohmic_power_W},
            {"item": "Field/coil power", "power_W": solution.coil_power_W},
            {"item": "Tether loss", "power_W": solution.tether_power_loss_W},
        ]
    )


def render_metric_card(
    column: Any, label: str, value: str, help_text: str | None = None
) -> None:
    column.metric(label, value, help=help_text)


def unique_sorted(values: list[float]) -> list[float]:
    return sorted(
        {round(float(value), 9) for value in values if math.isfinite(float(value))}
    )


def linear_values(
    low: float, high: float, current: float, count: int = 9
) -> list[float]:
    low, high = float(min(low, high)), float(max(low, high))
    if math.isclose(low, high):
        return [low]
    step = (high - low) / max(count - 1, 1)
    return unique_sorted([low + i * step for i in range(count)] + [current])


def log_values(low: float, high: float, current: float, count: int = 9) -> list[float]:
    low = max(float(min(low, high)), 1.0e-8)
    high = max(float(max(low, high)), low * 1.0001)
    if math.isclose(low, high):
        return [low]
    start = math.log10(low)
    end = math.log10(high)
    step = (end - start) / max(count - 1, 1)
    return unique_sorted(
        [10 ** (start + i * step) for i in range(count)] + [max(current, 1.0e-8)]
    )


def add_current_vline(fig: Any, x_value: float, label: str = "current") -> None:
    fig.add_vline(
        x=x_value,
        line_width=2,
        line_dash="dash",
        line_color="#111827",
        annotation_text=label,
    )


def apply_diameter_axis(fig: Any, max_diameter_m: float, use_log_axis: bool) -> None:
    if max_diameter_m > 10.0 and use_log_axis:
        fig.update_xaxes(type="log")
    if max_diameter_m > 4.0:
        fig.add_vrect(
            x0=0.3,
            x1=4.0,
            fillcolor="#2dd4bf",
            opacity=0.035,
            line_width=0,
            layer="below",
        )
        fig.add_vline(x=10.0, line_width=1, line_dash="dot", line_color="#f59e0b")
    if max_diameter_m > 20.0:
        fig.add_vrect(
            x0=20.0,
            x1=max_diameter_m,
            fillcolor="#f472b6",
            opacity=0.035,
            line_width=0,
            layer="below",
        )


def infeasible_count(*frames: pd.DataFrame) -> int:
    total = 0
    for frame in frames:
        if "infeasible" in frame:
            total += int(frame["infeasible"].sum())
    return total


def power_per_lift_kg(solution: PrototypeSolution) -> float:
    lift_kg = solution.hover.lift_mass_equivalent_kg
    if lift_kg <= 0 or not math.isfinite(lift_kg):
        return float("inf")
    return solution.total_external_power_W / lift_kg


def preset_dry_mass_map(scales: dict[str, dict[str, Any]]) -> dict[float, float]:
    mass_map: dict[float, float] = {}
    for record in scales.values():
        if "diameter_m" in record and "dry_mass_kg" in record:
            mass_map[float(record["diameter_m"])] = float(record["dry_mass_kg"])
    return mass_map


def best_trade_label(df: pd.DataFrame, metric: str, mode: str) -> str:
    feasible = df[(~df["infeasible"]) & df[metric].notna()]
    if feasible.empty:
        return "none"
    row = feasible.loc[
        feasible[metric].idxmax() if mode == "max" else feasible[metric].idxmin()
    ]
    if metric in {"lift_kg_per_kW", "lift_mass_equivalent_kg"}:
        return f"{row[metric]:,.3g} at {row['diameter_m']:g} m"
    return f"{row[metric]:,.3g} kW at {row['diameter_m']:g} m"


def smallest_hover_label(df: pd.DataFrame) -> str:
    feasible = df[(~df["infeasible"]) & (df["tethered_hover_margin_kg"] >= 0)]
    if feasible.empty:
        return "none in sweep"
    row = feasible.loc[feasible["diameter_m"].idxmin()]
    return f"{row['diameter_m']:g} m"


def parameter_variable_ranges(
    defaults: dict[str, float],
) -> dict[str, tuple[float, float]]:
    pressure_center = max(float(st.session_state.get("target_pressure", 100.0)), 0.001)
    diameter_max = diameter_max_for_mode(
        str(st.session_state.get("diameter_exploration_range", PROTOTYPE_RANGE)),
        float(st.session_state.get("custom_max_diameter_m", 4.0)),
    )
    return prototype_heatmap_ranges(
        {
            "diameter_m": (0.3, diameter_max),
            "B_T": (
                float(min(defaults["B_min"], defaults["B_max"])),
                float(max(defaults["B_min"], defaults["B_max"])),
            ),
            "sigma_S_m": (
                max(float(min(defaults["sigma_min"], defaults["sigma_max"])), 1.0e-8),
                float(max(defaults["sigma_min"], defaults["sigma_max"])),
            ),
            "delta_m": (
                max(float(min(defaults["delta_min"], defaults["delta_max"])), 1.0e-6),
                float(max(defaults["delta_min"], defaults["delta_max"])),
            ),
            "eta": (
                max(0.001, float(min(defaults["eta_min"], defaults["eta_max"]))),
                min(1.0, float(max(defaults["eta_min"], defaults["eta_max"]))),
            ),
            "active_area_fraction": (0.05, 1.0),
            "dry_mass_kg": (
                0.1,
                max(200.0, float(st.session_state.get("dry_mass", 1.0)) * 4.0),
            ),
            "pressure_Pa": (
                max(0.001, pressure_center * 0.25),
                min(5000.0, max(pressure_center * 2.0, pressure_center + 1.0)),
            ),
        }
    )


def metric_title(metric: str) -> str:
    return HEATMAP_LABELS.get(metric, metric.replace("_", " "))


def optimization_colorbar_title(metric: str, color_mode: str) -> str:
    if metric in HOVER_MARGIN_METRICS:
        return "Hover capability: kg above/below hover"
    if color_mode == "Optimization goodness":
        return metric_goodness_label(metric, HEATMAP_LABELS)
    label = metric_title(metric)
    return f"{label} (lower is better)" if metric_is_lower_better(metric) else label


def metric_colorscale(metric: str, color_mode: str) -> list[list[float | str]]:
    if metric in HOVER_MARGIN_METRICS:
        return HOVER_MARGIN_DIVERGING_COLORSCALE
    if color_mode == "Raw metric" and metric_is_lower_better(metric):
        return ENGINEERING_LOWER_IS_BETTER_COLORSCALE
    return ENGINEERING_GOODNESS_COLORSCALE


def color_semantics_note(metric: str, color_mode: str) -> str:
    if metric in HOVER_MARGIN_METRICS:
        return "Hover capability: positive kg is spare lift, 0 kg is the hover threshold, and negative kg is short of hover."
    if color_mode == "Optimization goodness":
        return "Teal indicates better values, amber indicates caution, and magenta indicates worse or blocked values."
    return raw_metric_note(metric)


def apply_metric_color_mode(
    df: pd.DataFrame,
    metric: str,
    color_mode: str,
    *,
    source_column: str | None = None,
    target_column: str = "_display_color",
) -> pd.DataFrame:
    result = df.copy()
    source = source_column or metric
    source_values = (
        result[source]
        if source in result
        else pd.Series(float("nan"), index=result.index, dtype=float)
    )
    raw = pd.to_numeric(source_values, errors="coerce").replace(
        [float("inf"), float("-inf")], float("nan")
    )
    score_frame = result.copy()
    score_frame[metric] = raw
    result["_metric_raw"] = raw
    result["_metric_goodness"] = metric_desirability(score_frame, metric)
    result[target_column] = (
        raw
        if metric in HOVER_MARGIN_METRICS
        else result["_metric_goodness"]
        if color_mode == "Optimization goodness"
        else raw
    )
    if "infeasible" in result:
        result.loc[result["infeasible"].fillna(True).astype(bool), target_column] = (
            float("nan")
        )
    return result


def apply_current_cost_model(df: pd.DataFrame) -> pd.DataFrame:
    return apply_cost_model_to_candidates(
        df,
        mode=str(st.session_state["cost_model_mode"]),
        contingency_factor=float(st.session_state["cost_contingency_factor"]),
        surplus_discount_factor=float(st.session_state["cost_surplus_discount_factor"]),
        custom_fabrication_multiplier=float(
            st.session_state["cost_custom_fabrication_multiplier"]
        ),
    )


def format_cost_usd(value: object) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return "n/a"
    return f"${number:,.0f}" if math.isfinite(number) else "n/a"


def finite_chart_warning(title: str) -> None:
    st.warning(
        f"No feasible finite points for this chart under current assumptions: {title}. Infeasible rows remain visible in the tables with flags."
    )


def finite_line_df(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    *,
    positive_x: bool = False,
    positive_y: bool = False,
) -> pd.DataFrame:
    positive_columns: list[str] = []
    if positive_x:
        positive_columns.append(x_col)
    if positive_y:
        positive_columns.append(y_col)
    return finite_plot_df(df, [x_col, y_col], positive_columns=positive_columns)


_CHART_KEY_COUNTER = itertools.count()


def show_chart(
    fig: Any, height: int | None = None, margin: dict[str, int] | None = None
) -> None:
    styled = apply_plotly_style(fig, height=height)
    if margin is not None:
        styled.update_layout(margin=margin)
    st.plotly_chart(
        styled,
        width="stretch",
        key=f"mhd_plot_{next(_CHART_KEY_COUNTER)}",
    )


def hover_gap_waterfall_figure(data: dict[str, Any], mode: str) -> go.Figure | None:
    if not data.get("valid"):
        return None
    mode_key = (
        "untethered" if str(mode).lower().startswith("untethered") else "tethered"
    )
    try:
        lift = float(data["lift_kg"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(lift):
        return None

    labels = ["Available lift"]
    values = [lift]
    for component in data.get("components", []):
        if not isinstance(component, dict) or not component.get(mode_key):
            continue
        raw_value = component.get(f"{mode_key}_mass_kg", component.get("mass_kg"))
        try:
            mass = float(raw_value)
        except (TypeError, ValueError, OverflowError):
            continue
        if not math.isfinite(mass) or mass <= 0:
            continue
        labels.append(str(component.get("label") or "Mass burden"))
        values.append(-mass)
    labels.append("Remaining lift margin")
    values.append(0.0)
    figure = go.Figure(
        go.Waterfall(
            x=labels,
            y=values,
            measure=["absolute", *(["relative"] * (len(values) - 2)), "total"],
            connector={"line": {"color": "rgba(148,163,184,0.45)"}},
            increasing={"marker": {"color": "#2dd4bf"}},
            decreasing={"marker": {"color": "#be185d"}},
            totals={"marker": {"color": "#38bdf8"}},
            text=[f"{abs(value):,.3g} kg" for value in values],
            textposition="outside",
        )
    )
    figure.update_layout(
        title=f"{mode_key.title()} hover margin waterfall",
        yaxis_title="Lift and mass burden (kg)",
        showlegend=False,
    )
    figure.add_hline(y=0, line_color="#94a3b8", line_width=1)
    return figure


def hover_sensitivity_figure(rows: list[dict[str, Any]]) -> go.Figure | None:
    finite_rows = []
    for row in rows:
        try:
            value = float(row.get("estimated_gap_reduction_kg"))
        except (TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(value) and value >= 0:
            finite_rows.append(
                (
                    str(row.get("lever") or "Unknown"),
                    value,
                    str(row.get("action") or ""),
                )
            )
    if not finite_rows:
        return None
    selected = finite_rows[:8]
    figure = go.Figure(
        go.Bar(
            x=[item[1] for item in selected][::-1],
            y=[item[0] for item in selected][::-1],
            orientation="h",
            marker_color="#38bdf8",
            customdata=[item[2] for item in selected][::-1],
            hovertemplate="%{y}<br>Estimated margin improvement: %{x:.3g} kg<br>%{customdata}<extra></extra>",
        )
    )
    figure.update_layout(
        title="Most effective local ways to improve hover margin",
        xaxis_title="Estimated tethered margin improvement for the stated change (kg)",
        yaxis_title="",
        showlegend=False,
    )
    return figure


def hover_cost_margin_figure(
    candidates: pd.DataFrame,
    selected_design_id: str | None,
    near_threshold_kg: float,
) -> go.Figure | None:
    plot_df = finite_plot_df(
        candidates,
        ["estimated_build_cost_usd", "tethered_hover_margin_kg"],
        positive_columns=["estimated_build_cost_usd"],
    )
    if plot_df.empty:
        return None
    margins = pd.to_numeric(plot_df["tethered_hover_margin_kg"], errors="coerce")
    colors = [hover_margin_color(value, near_threshold_kg) for value in margins]
    design_ids = plot_df.get(
        "design_id", pd.Series("Candidate", index=plot_df.index)
    ).astype(str)
    sizes = [15 if design_id == selected_design_id else 9 for design_id in design_ids]
    figure = go.Figure(
        go.Scatter(
            x=plot_df["estimated_build_cost_usd"],
            y=margins,
            mode="markers",
            marker={
                "color": colors,
                "size": sizes,
                "line": {"color": "#dbeafe", "width": 0.5},
            },
            text=design_ids,
            customdata=plot_df.get(
                "hover_feasibility_class", pd.Series("Unavailable", index=plot_df.index)
            ),
            hovertemplate="%{text}<br>Cost: $%{x:,.0f}<br>Tethered hover margin: %{y:.3g} kg<br>%{customdata}<extra></extra>",
        )
    )
    figure.add_hline(y=0, line_color="#2dd4bf", line_dash="dash")
    figure.update_layout(
        title="Cost versus tethered hover margin",
        xaxis_title="Estimated comparative cost (USD)",
        yaxis_title="Tethered hover margin (kg, positive is spare lift)",
        showlegend=False,
    )
    return figure


def current_heatmap_value(
    variable: str, config: PrototypeConfig, solution: PrototypeSolution
) -> float:
    values = {
        "diameter_m": config.diameter_m,
        "B_T": config.B_T,
        "sigma_S_m": config.sigma_S_m,
        "delta_m": config.interaction_thickness_m,
        "eta": config.coupling_efficiency,
        "active_area_fraction": config.active_area_fraction,
        "dry_mass_kg": config.dry_mass_kg,
        "pressure_Pa": config.target_pressure_Pa
        if config.target_pressure_Pa is not None
        else solution.pressure_Pa,
    }
    return float(values.get(variable, float("nan")))


def _heatmap_cell_lookup(df: pd.DataFrame) -> dict[tuple[float, float], pd.Series]:
    return {
        (float(row["y_value"]), float(row["x_value"])): row for _, row in df.iterrows()
    }


def _heatmap_customdata(
    df: pd.DataFrame, x_values: list[float], y_values: list[float]
) -> list[list[list[Any]]]:
    lookup = _heatmap_cell_lookup(df)
    rows: list[list[list[Any]]] = []
    for y_value in y_values:
        row_values: list[list[Any]] = []
        for x_value in x_values:
            row = lookup.get((float(y_value), float(x_value)))
            row_values.append(
                [
                    row.get("contour_value", float("nan"))
                    if row is not None
                    else float("nan"),
                    row.get("diameter_m", float("nan"))
                    if row is not None
                    else float("nan"),
                    row.get("B_T", float("nan")) if row is not None else float("nan"),
                    row.get("sigma_S_m", float("nan"))
                    if row is not None
                    else float("nan"),
                    row.get("delta_m", float("nan"))
                    if row is not None
                    else float("nan"),
                    row.get("eta", float("nan")) if row is not None else float("nan"),
                    row.get("pressure_Pa", float("nan"))
                    if row is not None
                    else float("nan"),
                    row.get("lift_mass_equivalent_kg", float("nan"))
                    if row is not None
                    else float("nan"),
                    row.get("total_power_kW", float("nan"))
                    if row is not None
                    else float("nan"),
                    row.get("lift_kg_per_kW", float("nan"))
                    if row is not None
                    else float("nan"),
                    row.get("hover_tier", "") if row is not None else "",
                    row.get("bottleneck", "") if row is not None else "",
                    compact_flags(str(row.get("flags", ""))) if row is not None else "",
                    row.get("_metric_raw", float("nan"))
                    if row is not None
                    else float("nan"),
                    row.get("_metric_goodness", float("nan"))
                    if row is not None
                    else float("nan"),
                    hover_margin_display(row.get("_metric_raw"))
                    if row is not None
                    else "Unavailable",
                ]
            )
        rows.append(row_values)
    return rows


def heatmap_fixed_assumption_badges(
    x_variable: str,
    y_variable: str,
    facet_variable: str,
    config: PrototypeConfig,
    solution: PrototypeSolution,
    method_context: dict[str, str] | None = None,
) -> list[str]:
    current_values = {
        variable: current_heatmap_value(variable, config, solution)
        for variable in HEATMAP_VARIABLE_OPTIONS
    }
    items = heatmap_fixed_assumption_items(
        current_values,
        x_variable,
        y_variable,
        facet_variable if facet_variable in HEATMAP_VARIABLE_OPTIONS else None,
        method_context,
    )
    context_labels = {
        "plasma_method": "Plasma",
        "magnetic_system": "Magnetic",
        "current_drive": "Current drive",
        "power_architecture": "Power mode",
    }
    badges: list[str] = []
    for key, value in items:
        label = context_labels.get(key, metric_title(key))
        display_value = str(value) if key in context_labels else format_number(value, 3)
        badges.append(badge_html(label, display_value))
    return badges


def finite_metric_range(df: pd.DataFrame, column: str) -> tuple[float, float] | None:
    series = finite_series_or_none(df.get(column))
    if series is None or series.empty:
        return None
    return float(series.min()), float(series.max())


def heatmap_workbench_figure(
    df: pd.DataFrame,
    x_variable: str,
    y_variable: str,
    color_metric: str,
    contour_metric: str | None,
    markers_df: pd.DataFrame | None = None,
    title: str = "Heatmap Workbench",
    log_axes: bool = False,
    show_cell_labels: bool = False,
    color_range: tuple[float, float] | None = None,
    show_colorbar: bool = True,
    visible_ranges: dict[str, tuple[float, float]] | None = None,
    color_mode: str = "Optimization goodness",
) -> go.Figure | None:
    hover_margin_metric = color_metric in HOVER_MARGIN_METRICS
    xy_df = finite_plot_df(df, ["x_value", "y_value"])
    if xy_df.empty:
        return None
    if "_metric_raw" not in xy_df or "_metric_goodness" not in xy_df:
        xy_df = apply_metric_color_mode(
            xy_df,
            color_metric,
            color_mode,
            source_column="color_value",
            target_column="color_value",
        )
    else:
        xy_df["color_value"] = (
            xy_df["_metric_raw"]
            if hover_margin_metric
            else xy_df["_metric_goodness"]
            if color_mode == "Optimization goodness"
            else xy_df["_metric_raw"]
        )
        if "infeasible" in xy_df:
            xy_df.loc[xy_df["infeasible"].fillna(True).astype(bool), "color_value"] = (
                float("nan")
            )
    if not xy_df["color_value"].notna().any():
        return None
    margin_summary = (
        summarize_hover_margin(xy_df["_metric_raw"]) if hover_margin_metric else None
    )
    if hover_margin_metric:
        if color_range is None:
            color_range = margin_summary.get("color_range") if margin_summary else None
        elif color_range:
            extent = max(abs(float(color_range[0])), abs(float(color_range[1])), 1.0e-9)
            color_range = (-extent, extent)
    x_values = sorted(float(value) for value in xy_df["x_value"].dropna().unique())
    y_values = sorted(float(value) for value in xy_df["y_value"].dropna().unique())
    z = xy_df.pivot_table(
        index="y_value", columns="x_value", values="color_value", aggfunc="mean"
    ).reindex(index=y_values, columns=x_values)
    fig = go.Figure()
    contour_label = (
        metric_title(contour_metric) if contour_metric else "Secondary metric"
    )
    shared_hover_detail = (
        f"{contour_label}: %{{customdata[0]:.4g}}<br>"
        "Diameter: %{customdata[1]:.4g} m<br>"
        "B field: %{customdata[2]:.4g} T<br>"
        "Conductivity: %{customdata[3]:.4g} S/m<br>"
        "Thickness: %{customdata[4]:.4g} m<br>"
        "Coupling: %{customdata[5]:.4g}<br>"
        "Pressure: %{customdata[6]:.4g} Pa<br>"
        "Lift equivalent: %{customdata[7]:.4g} kg<br>"
        "Total power: %{customdata[8]:.4g} kW<br>"
        "Lift per kW: %{customdata[9]:.4g} kg/kW<br>"
        "Hover tier: %{customdata[10]}<br>"
        "Bottleneck: %{customdata[11]}<br>"
        "Flags: %{customdata[12]}<extra></extra>"
    )
    hover_template = (
        f"{metric_title(x_variable)}: %{{x:.4g}}<br>"
        f"{metric_title(y_variable)}: %{{y:.4g}}<br>"
        "Hover margin: %{z:.4g} kg<br>"
        "Hover capability: %{customdata[15]}<br>" + shared_hover_detail
        if hover_margin_metric
        else f"{metric_title(x_variable)}: %{{x:.4g}}<br>"
        f"{metric_title(y_variable)}: %{{y:.4g}}<br>"
        "Displayed color: %{z:.4g}<br>"
        f"Raw {metric_title(color_metric)}: %{{customdata[13]:.4g}}<br>"
        "Optimization goodness: %{customdata[14]:.3f}<br>" + shared_hover_detail
    )
    heatmap_kwargs: dict[str, Any] = {
        "x": x_values,
        "y": y_values,
        "z": z.values,
        "colorscale": metric_colorscale(color_metric, color_mode),
        "customdata": _heatmap_customdata(xy_df, x_values, y_values),
        "hoverongaps": False,
        "showscale": show_colorbar,
        "colorbar": {
            "title": {
                "text": optimization_colorbar_title(color_metric, color_mode),
                "side": "right",
            },
            "thickness": 14,
            "len": 0.72,
            "x": 1.02,
            "xanchor": "left",
        },
        "hovertemplate": hover_template,
    }
    if color_range is not None:
        heatmap_kwargs["zmin"], heatmap_kwargs["zmax"] = color_range
    if hover_margin_metric:
        heatmap_kwargs["zmid"] = 0.0
    if show_cell_labels and len(x_values) <= 15 and len(y_values) <= 15:
        heatmap_kwargs["text"] = z.values
        heatmap_kwargs["texttemplate"] = "%{text:.3g}"
        heatmap_kwargs["textfont"] = {"size": 9, "color": "rgba(248,250,252,0.88)"}
    fig.add_trace(go.Heatmap(**heatmap_kwargs))
    if hover_margin_metric and margin_summary and margin_summary["state"] == "mixed":
        margin_z = xy_df.pivot_table(
            index="y_value",
            columns="x_value",
            values="_metric_raw",
            aggfunc="mean",
        ).reindex(index=y_values, columns=x_values)
        fig.add_trace(
            go.Contour(
                x=x_values,
                y=y_values,
                z=margin_z.values,
                autocontour=False,
                showscale=False,
                contours={
                    "start": 0.0,
                    "end": 0.0,
                    "size": 1.0,
                    "coloring": "none",
                    "showlabels": True,
                    "labelfont": {"color": "#f8fafc", "size": 11},
                },
                line={"color": "#f8fafc", "width": 2},
                hoverinfo="skip",
                name="Hover threshold (0 kg margin)",
                showlegend=False,
            )
        )
    if contour_metric:
        contour_values = pd.to_numeric(
            xy_df.get("contour_value"), errors="coerce"
        ).replace([float("inf"), float("-inf")], float("nan"))
        if "infeasible" in xy_df:
            contour_values = contour_values.mask(xy_df["infeasible"].astype(bool))
        if contour_values.notna().any():
            contour_df = xy_df.assign(contour_value=contour_values)
            contour_z = contour_df.pivot_table(
                index="y_value",
                columns="x_value",
                values="contour_value",
                aggfunc="mean",
            ).reindex(
                index=y_values,
                columns=x_values,
            )
            fig.add_trace(
                go.Contour(
                    x=x_values,
                    y=y_values,
                    z=contour_z.values,
                    showscale=False,
                    contours={"coloring": "none", "showlabels": False},
                    line={"color": "rgba(255,255,255,0.55)", "width": 1},
                    hoverinfo="skip",
                    name=contour_label,
                    showlegend=False,
                )
            )
    if markers_df is not None and not markers_df.empty:
        marker_styles = {
            "current": {"color": "#ffffff", "symbol": "circle-open", "size": 15},
            "best": {"color": "#2dd4bf", "symbol": "diamond-open", "size": 13},
            "lowest_power": {"color": "#facc15", "symbol": "square-open", "size": 11},
            "smallest_hover": {"color": "#fb7185", "symbol": "circle-open", "size": 9},
            "reference": {"color": "#f59e0b", "symbol": "circle-open-dot", "size": 15},
        }
        for marker_type in [
            "current",
            "best",
            "lowest_power",
            "smallest_hover",
            "reference",
        ]:
            group = markers_df[markers_df["marker_type"] == marker_type]
            if group.empty:
                continue
            style = marker_styles[marker_type]
            scatter_args: dict[str, Any] = {
                "x": group["x_value"],
                "y": group["y_value"],
                "mode": "markers",
                "name": str(group["marker_label"].iloc[0]),
                "marker": {
                    "size": style["size"],
                    "symbol": style["symbol"],
                    "color": style["color"],
                    "line": {"color": style["color"], "width": 2},
                },
                "customdata": group[["marker_label", "metric_value"]],
                "hovertemplate": "<b>%{customdata[0]}</b><br>x: %{x:.4g}<br>y: %{y:.4g}<br>Metric: %{customdata[1]:.4g}<extra></extra>",
                "showlegend": False,
            }
            if marker_type == "reference" and x_variable == "diameter_m":
                scatter_args["xaxis"] = "x2"
            if marker_type == "reference" and y_variable == "diameter_m":
                scatter_args["yaxis"] = "y2"
            fig.add_trace(go.Scatter(**scatter_args))
    fig.update_layout(
        title=title,
        xaxis_title=metric_title(x_variable),
        yaxis_title=metric_title(y_variable),
        showlegend=False,
        hovermode="closest",
    )
    if log_axes:
        if x_variable in {"B_T", "sigma_S_m", "diameter_m"}:
            fig.update_xaxes(type="log")
        if y_variable in {"B_T", "sigma_S_m", "diameter_m"}:
            fig.update_yaxes(type="log")
    if visible_ranges:
        x_bounds = heatmap_visible_range(x_variable, visible_ranges)
        y_bounds = heatmap_visible_range(y_variable, visible_ranges)
        x_range = list(x_bounds)
        y_range = list(y_bounds)
        if (
            log_axes
            and x_variable in {"B_T", "sigma_S_m", "diameter_m"}
            and x_bounds[0] > 0
        ):
            x_range = [math.log10(x_bounds[0]), math.log10(x_bounds[1])]
        if (
            log_axes
            and y_variable in {"B_T", "sigma_S_m", "diameter_m"}
            and y_bounds[0] > 0
        ):
            y_range = [math.log10(y_bounds[0]), math.log10(y_bounds[1])]
        fig.update_xaxes(range=x_range)
        fig.update_yaxes(range=y_range)

        if x_variable == "diameter_m":
            diameter_ticks = diameter_grid_for_max(x_bounds[1])
            fig.update_xaxes(
                tickmode="array",
                tickvals=list(diameter_ticks),
                ticktext=[f"{value:g} m" for value in diameter_ticks],
            )
            fig.add_vline(
                x=x_bounds[1],
                line_color="rgba(125,211,252,0.75)",
                line_dash="dash",
                line_width=1,
            )
            fig.add_annotation(
                x=x_bounds[1],
                y=1.02,
                xref="x",
                yref="paper",
                text=f"Domain max {x_bounds[1]:g} m",
                showarrow=False,
                xanchor="right",
                font={"size": 10, "color": "#bae6fd"},
            )
        if y_variable == "diameter_m":
            diameter_ticks = diameter_grid_for_max(y_bounds[1])
            fig.update_yaxes(
                tickmode="array",
                tickvals=list(diameter_ticks),
                ticktext=[f"{value:g} m" for value in diameter_ticks],
            )
            fig.add_hline(
                y=y_bounds[1],
                line_color="rgba(125,211,252,0.75)",
                line_dash="dash",
                line_width=1,
            )
            fig.add_annotation(
                x=1.0,
                y=y_bounds[1],
                xref="paper",
                yref="y",
                text=f"Domain max {y_bounds[1]:g} m",
                showarrow=False,
                yanchor="top",
                font={"size": 10, "color": "#bae6fd"},
            )

        diameter_bounds = (
            x_bounds
            if x_variable == "diameter_m"
            else y_bounds
            if y_variable == "diameter_m"
            else None
        )
        if diameter_bounds and diameter_bounds[1] > 4.0:
            if x_variable == "diameter_m":
                fig.add_vrect(
                    x0=0.3,
                    x1=4.0,
                    fillcolor="#2dd4bf",
                    opacity=0.035,
                    line_width=0,
                    layer="below",
                )
                fig.add_vline(
                    x=10.0, line_color="#f59e0b", line_dash="dot", line_width=1
                )
                if diameter_bounds[1] > 20.0:
                    fig.add_vrect(
                        x0=20.0,
                        x1=diameter_bounds[1],
                        fillcolor="#f472b6",
                        opacity=0.035,
                        line_width=0,
                        layer="below",
                    )
            else:
                fig.add_hrect(
                    y0=0.3,
                    y1=4.0,
                    fillcolor="#2dd4bf",
                    opacity=0.035,
                    line_width=0,
                    layer="below",
                )
                fig.add_hline(
                    y=10.0, line_color="#f59e0b", line_dash="dot", line_width=1
                )
                if diameter_bounds[1] > 20.0:
                    fig.add_hrect(
                        y0=20.0,
                        y1=diameter_bounds[1],
                        fillcolor="#f472b6",
                        opacity=0.035,
                        line_width=0,
                        layer="below",
                    )

    reference_markers = (
        markers_df[markers_df["marker_type"] == "reference"]
        if markers_df is not None
        and not markers_df.empty
        and "marker_type" in markers_df
        else pd.DataFrame()
    )
    if not reference_markers.empty and x_variable == "diameter_m":
        fig.update_layout(
            xaxis={"domain": [0.0, 0.9]},
            xaxis2={
                "domain": [0.94, 1.0],
                "range": [9.75, 10.25],
                "anchor": "y",
                "title": {"text": "10 m ref", "font": {"size": 10}},
                "tickvals": [10.0],
                "ticktext": ["10 m"],
                "showgrid": False,
                "zeroline": False,
            },
        )
        fig.update_traces(colorbar={"x": 1.08}, selector={"type": "heatmap"})
    if not reference_markers.empty and y_variable == "diameter_m":
        fig.update_layout(
            yaxis={"domain": [0.0, 0.88]},
            yaxis2={
                "domain": [0.93, 1.0],
                "range": [9.75, 10.25],
                "anchor": "x",
                "title": {"text": "10 m ref", "font": {"size": 10}},
                "tickvals": [10.0],
                "ticktext": ["10 m"],
                "showgrid": False,
                "zeroline": False,
            },
        )
    return fig


def method_matrix_figure(
    matrix: pd.DataFrame,
    metric: str = "lift_kg_per_kW",
    color_mode: str = "Optimization goodness",
) -> go.Figure | None:
    plot_df = finite_plot_df(matrix, [metric]) if not matrix.empty else matrix
    if plot_df.empty:
        return None
    plot_df = apply_metric_color_mode(
        plot_df, metric, color_mode, target_column="_matrix_color"
    )
    if "best_hover_tier" in plot_df:
        plot_df["best_hover_tier"] = plot_df["best_hover_tier"].map(hover_tier_label)
    if "best_flags" in plot_df:
        plot_df["best_flags"] = plot_df["best_flags"].map(compact_flags)
    fig = px.density_heatmap(
        plot_df,
        x="column_label",
        y="row_label",
        z="_matrix_color",
        histfunc="max",
        color_continuous_scale=metric_colorscale(metric, color_mode),
        title="Plasma method x magnetic system",
        labels={
            "column_label": "Magnetic system",
            "row_label": "Plasma method",
            metric: metric_title(metric),
            "_metric_raw": f"Raw {metric_title(metric)}",
            "_metric_goodness": "Optimization goodness",
            "_matrix_color": optimization_colorbar_title(metric, color_mode),
            "best_design_id": "Best design",
            "best_total_power_kW": "Power (kW)",
            "best_lift_mass_equivalent_kg": "Lift (kg)",
            "best_hover_tier": "Hover tier",
            "best_flags": "Flags",
        },
        hover_data=[
            column
            for column in [
                "_metric_raw",
                "_metric_goodness",
                "best_design_id",
                "best_total_power_kW",
                "best_lift_mass_equivalent_kg",
                "best_hover_tier",
                "best_flags",
            ]
            if column in plot_df
        ],
    )
    fig.update_layout(
        showlegend=False,
        coloraxis_colorbar={
            "title": {
                "text": optimization_colorbar_title(metric, color_mode),
                "side": "right",
            },
            "thickness": 14,
            "len": 0.72,
            "x": 1.02,
        },
    )
    fig.update_xaxes(tickangle=0)
    return fig


SCATTER_HOVER_TEMPLATE = (
    "Diameter: %{customdata[0]:.2f} m<br>"
    "B field: %{customdata[1]:.3g} T<br>"
    "Conductivity: %{customdata[2]:.3g} S/m<br>"
    "Thickness: %{customdata[3]:.3g} m<br>"
    "Coupling: %{customdata[4]:.3g}<br>"
    "Lift equivalent: %{customdata[5]:.3g} kg<br>"
    "Total power: %{customdata[6]:.3g} kW<br>"
    "Lift per kW: %{customdata[7]:.3g} kg/kW<br>"
    "Hover tier: %{customdata[8]}<br>"
    "Bottleneck: %{customdata[9]}<br>"
    "Flags: %{customdata[10]}<br>"
    "Estimated build cost: $%{customdata[11]:,.0f}<br>"
    "Lift per $1k: %{customdata[12]:.4g} kg/$1k<br>"
    "Cost confidence: %{customdata[13]}<extra>%{fullData.name}</extra>"
)


def scatter_custom_data(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "diameter_m",
        "B_T",
        "sigma_S_m",
        "delta_m",
        "eta",
        "lift_mass_equivalent_kg",
        "total_power_kW",
        "lift_kg_per_kW",
        "hover_tier",
        "bottleneck",
        "flags",
        "estimated_build_cost_usd",
        "lift_kg_per_1000_usd",
        "cost_confidence",
    ]
    custom = df.copy()
    for column in columns:
        if column not in custom:
            custom[column] = ""
    return custom[columns]


def professional_scatter_figure(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    x_label: str,
    y_label: str,
    size_col: str | None = None,
    show_infeasible: bool = False,
) -> go.Figure:
    fig = go.Figure()
    base_df = df.copy()
    if not show_infeasible and "infeasible" in base_df:
        base_df = base_df[~base_df["infeasible"]]
    plot_df, marker_size_col = sanitize_for_plotly_scatter(
        base_df,
        x_col,
        y_col,
        size_col=size_col,
        positive_x=x_col.endswith("kW") or x_col == "estimated_build_cost_usd",
    )
    if plot_df.empty:
        fig.update_layout(title=title, xaxis_title=x_label, yaxis_title=y_label)
        return fig
    marker_size = (
        plot_df[marker_size_col]
        if marker_size_col
        else pd.Series([8] * len(plot_df), index=plot_df.index)
    )
    normal = (
        plot_df[~plot_df.get("pareto_efficient", False).astype(bool)]
        if "pareto_efficient" in plot_df
        else plot_df
    )
    pareto = (
        plot_df[plot_df.get("pareto_efficient", False).astype(bool)]
        if "pareto_efficient" in plot_df
        else plot_df.iloc[0:0]
    )
    if not normal.empty:
        fig.add_trace(
            go.Scatter(
                x=normal[x_col],
                y=normal[y_col],
                mode="markers",
                name="Candidate designs",
                marker={
                    "size": marker_size.loc[normal.index],
                    "color": "#38bdf8",
                    "opacity": 0.72,
                },
                customdata=scatter_custom_data(normal),
                hovertemplate=SCATTER_HOVER_TEMPLATE,
            )
        )
    if not pareto.empty:
        fig.add_trace(
            go.Scatter(
                x=pareto[x_col],
                y=pareto[y_col],
                mode="markers",
                name="Pareto-efficient",
                marker={
                    "size": 13,
                    "color": "rgba(0,0,0,0)",
                    "line": {"color": "#67e8f9", "width": 2},
                    "symbol": "circle",
                },
                customdata=scatter_custom_data(pareto),
                hovertemplate=SCATTER_HOVER_TEMPLATE,
            )
        )
    for flag_col, name, color, symbol in [
        ("current_selected", "Current design", "#ffffff", "circle-open"),
        ("best_lift_per_kW", "Best candidate", "#2dd4bf", "diamond"),
        ("lowest_power_feasible", "Lowest-power feasible", "#facc15", "circle-open"),
        ("selected_candidate", "Selected candidate", "#f472b6", "square-open"),
    ]:
        if flag_col in plot_df:
            special = plot_df[plot_df[flag_col].astype(bool)].head(1)
            if not special.empty:
                fig.add_trace(
                    go.Scatter(
                        x=special[x_col],
                        y=special[y_col],
                        mode="markers",
                        name=name,
                        marker={
                            "size": 15,
                            "color": color,
                            "symbol": symbol,
                            "line": {"color": "#0f172a", "width": 1},
                        },
                        customdata=scatter_custom_data(special),
                        hovertemplate=SCATTER_HOVER_TEMPLATE,
                    )
                )
    fig.update_layout(
        title=title, xaxis_title=x_label, yaxis_title=y_label, legend_title_text=""
    )
    return fig


def decision_candidate_card_html(card: dict[str, Any]) -> str:
    fields = [
        (
            "Prototype",
            f"{readable_method_label(card.get('prototype_scale'))} / {format_unit(card.get('diameter_m'), 'm')}",
        ),
        (
            "Scale class",
            str(
                card.get("scale_class_label")
                or classify_scale(card.get("diameter_m")).label
            ),
        ),
        ("Plasma", readable_method_label(card.get("plasma_method"))),
        ("Magnetic", readable_method_label(card.get("magnetic_system"))),
        ("Current drive", readable_method_label(card.get("current_drive"))),
        ("Power architecture", readable_method_label(card.get("power_architecture"))),
        ("Magnetic field", format_unit(card.get("B_T"), "T")),
        ("Conductivity", format_unit(card.get("sigma_S_m"), "S/m")),
        ("Interaction thickness", format_unit(card.get("delta_m"), "m")),
        ("Coupling efficiency", format_number(card.get("eta"), 3)),
        ("Lift", format_unit(card.get("lift_mass_equivalent_kg"), "kg")),
        ("Total power", format_power_kw(card.get("total_power_kW"))),
        ("Lift per kW", format_unit(card.get("lift_kg_per_kW"), "kg/kW", 3)),
        ("Estimated build cost", format_cost_usd(card.get("estimated_build_cost_usd"))),
        (
            "Cost range",
            f"{format_cost_usd(card.get('cost_low_usd'))} - {format_cost_usd(card.get('cost_high_usd'))}",
        ),
        ("Lift per $1k", format_unit(card.get("lift_kg_per_1000_usd"), "kg/$1k", 4)),
        ("Cost confidence", readable_method_label(card.get("cost_confidence"))),
        ("Hover tier", hover_tier_label(card.get("hover_tier"))),
        ("Bottleneck", hover_tier_label(card.get("bottleneck"))),
        ("Flags", compact_flags(card.get("flags"), limit=2) or "None"),
        (
            "Authoritative state",
            readable_authoritative_label(card.get("authoritative_candidate_state")),
        ),
        (
            "Evidence tier",
            readable_authoritative_label(card.get("authoritative_evidence_tier")),
        ),
        (
            "Provisional checkout",
            readable_authoritative_label(card.get("authoritative_checkout_status")),
        ),
        (
            "Physical build",
            readable_authoritative_label(
                card.get("authoritative_physical_build_state")
            ),
        ),
    ]
    items = "".join(
        f'<div class="mhd-rec-item"><span>{html.escape(label)}</span><strong>{html.escape(value)}</strong></div>'
        for label, value in fields
    )
    rank = html.escape(str(card.get("rank", "?")))
    design = html.escape(str(card.get("design_id", "")))
    return (
        '<div class="mhd-recommendation">'
        f"<h3>Rank {rank} candidate {design}</h3>"
        f'<div class="mhd-rec-grid">{items}</div>'
        "</div>"
    )


def method_path_figure(
    candidates: pd.DataFrame,
    metric: str,
    color_mode: str,
) -> go.Figure | None:
    required = [
        "plasma_method",
        "magnetic_system",
        "current_drive",
        "power_architecture",
        "prototype_scale",
        "hover_tier",
    ]
    if candidates.empty or any(column not in candidates for column in required):
        return None
    plot_df = candidates.dropna(subset=required).copy()
    if plot_df.empty:
        return None
    for column in required:
        formatter = (
            hover_tier_label if column == "hover_tier" else readable_method_label
        )
        plot_df[f"{column}_display"] = plot_df[column].map(formatter)
    plot_df = apply_metric_color_mode(
        plot_df,
        metric,
        color_mode,
        target_column="_path_color",
    )
    color_values = pd.to_numeric(plot_df["_path_color"], errors="coerce")
    finite_color = color_values.dropna()
    color_values = color_values.fillna(
        float(finite_color.median()) if not finite_color.empty else 0.0
    )
    figure = go.Figure(
        data=[
            go.Parcats(
                dimensions=[
                    {"label": "Plasma", "values": plot_df["plasma_method_display"]},
                    {"label": "Magnetic", "values": plot_df["magnetic_system_display"]},
                    {
                        "label": "Current drive",
                        "values": plot_df["current_drive_display"],
                    },
                    {"label": "Power", "values": plot_df["power_architecture_display"]},
                    {
                        "label": "Prototype",
                        "values": plot_df["prototype_scale_display"],
                    },
                    {"label": "Hover tier", "values": plot_df["hover_tier_display"]},
                ],
                line={
                    "color": color_values,
                    "colorscale": metric_colorscale(metric, color_mode),
                    "showscale": True,
                    "colorbar": {
                        "title": optimization_colorbar_title(metric, color_mode),
                        "thickness": 12,
                        "len": 0.68,
                    },
                },
                hoveron="color",
            )
        ]
    )
    figure.update_layout(
        title="Method path to outcome",
        margin={"l": 36, "r": 88, "t": 54, "b": 34},
    )
    return figure


def numeric_parallel_figure(
    parallel_data: Any,
    color_metric: str = "lift_kg_per_kW",
    color_mode: str = "Optimization goodness",
) -> go.Figure | None:
    plot_df = parallel_data.dataframe
    if plot_df.empty or not parallel_data.has_enough_dimensions:
        return None
    colored = apply_metric_color_mode(
        plot_df,
        color_metric,
        color_mode,
        target_column="_primary_parallel_color",
    )
    color_values = pd.to_numeric(colored["_primary_parallel_color"], errors="coerce")
    finite_color = color_values.dropna()
    color_values = color_values.fillna(
        float(finite_color.median()) if not finite_color.empty else 0.0
    )
    figure = go.Figure(
        data=[
            go.Parcoords(
                dimensions=[
                    {
                        "label": parallel_dimension_label(column),
                        "values": plot_df[column],
                    }
                    for column in parallel_data.dimensions
                ],
                line={
                    "color": color_values,
                    "colorscale": metric_colorscale(color_metric, color_mode),
                    "showscale": True,
                    "colorbar": {
                        "title": optimization_colorbar_title(color_metric, color_mode),
                        "thickness": 12,
                        "len": 0.68,
                    },
                },
                labelangle=-18,
                labelfont={"size": 11, "color": "#e5edf7"},
                tickfont={"size": 9, "color": "#cbd5e1"},
                rangefont={"size": 8, "color": "#94a3b8"},
            )
        ]
    )
    figure.update_layout(margin={"l": 42, "r": 86, "t": 30, "b": 50})
    return figure


def selected_candidate_options(df: pd.DataFrame) -> list[str]:
    if df.empty or "design_id" not in df:
        return []
    return list(dict.fromkeys(df.head(100)["design_id"].astype(str)))


def selected_candidate_labels(df: pd.DataFrame) -> dict[str, str]:
    labels: dict[str, str] = {}
    for row in df.head(100).itertuples():
        design_id = str(getattr(row, "design_id", ""))
        rank = getattr(row, "rank", "")
        diameter = getattr(row, "diameter_m", float("nan"))
        lift = getattr(row, "lift_mass_equivalent_kg", float("nan"))
        power = getattr(row, "total_power_kW", float("nan"))
        cost = getattr(row, "estimated_build_cost_usd", float("nan"))
        labels[design_id] = (
            f"#{rank} {design_id} | D={format_number(diameter)} m | "
            f"lift={format_number(lift)} kg | power={format_power_kw(power)} | cost={format_cost_usd(cost)}"
        )
    return labels


def authoritative_items(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return tuple(item.strip() for item in value.split(";") if item.strip())
    if isinstance(value, (list, tuple, set)):
        return tuple(str(item).strip() for item in value if str(item).strip())
    text = str(value).strip()
    return (text,) if text else ()


def readable_authoritative_label(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return "Unresolved"
    labels = {
        "robustly_supported_diagnostic_candidate": "Robustly supported diagnostic candidate",
        "provisional_pilot_candidate": "Provisional pilot candidate",
        "unresolved_requires_real_data": "Unresolved - real data required",
        "hard_constraint_no_go": "Hard-constraint no-go",
        "sensitivity_only_not_design_guidance": "Sensitivity only - not design guidance",
        "invalid_or_incomplete_candidate": "Invalid or incomplete candidate",
        "at_provisional_20_pa_checkout": "At provisional 20 Pa checkout",
        "above_provisional_checkout_exploratory": "Above provisional checkout - exploratory",
        "outside_provisional_checkout_surface": "Outside provisional checkout surface",
        "not_applicable_to_legacy_source": "Not applicable to legacy source",
        "locked_not_authorized": "Locked / not authorized",
        "real_diagnostic_data_required": "Real diagnostic data required",
        "legacy_idealized_exploratory": "Legacy / idealized exploratory",
        "legacy_idealized_exploratory_not_authoritative": "Legacy / idealized exploratory - not authoritative",
    }
    if text in labels:
        return labels[text]
    return text.replace("_", " ").replace("-", " ").replace(":", ": ").capitalize()


def readable_authoritative_list(value: object, limit: int = 6) -> str:
    items = authoritative_items(value)
    if not items:
        return "None recorded"
    shown = [readable_authoritative_label(item) for item in items[:limit]]
    if len(items) > limit:
        shown.append(f"{len(items) - limit} more")
    return "; ".join(shown)


def format_authoritative_range(low: object, high: object, unit: str) -> str:
    def finite(value: object) -> float | None:
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return None
        return numeric if math.isfinite(numeric) else None

    low_value = finite(low)
    high_value = finite(high)
    if low_value is not None and high_value is not None:
        if math.isclose(low_value, high_value, rel_tol=1e-12, abs_tol=0.0):
            return format_unit(low_value, unit)
        return f"{format_number(low_value, 4)} to {format_number(high_value, 4)} {unit}"
    if low_value is not None:
        return f"{format_number(low_value, 4)} {unit} to unresolved"
    if high_value is not None:
        return f"Unresolved to {format_number(high_value, 4)} {unit}"
    return "Unresolved"


def nearest_authoritative_reference(
    evaluations: tuple[AuthoritativeCandidateEvaluation, ...] | None,
    target_pressure_Pa: object,
    force_area_m2: object,
) -> AuthoritativeCandidateEvaluation | None:
    if not evaluations:
        return None

    def finite(value: object, fallback: float) -> float:
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return fallback
        return numeric if math.isfinite(numeric) else fallback

    target = finite(target_pressure_Pa, 20.0)
    area = finite(force_area_m2, 0.05)

    def distance(
        evaluation: AuthoritativeCandidateEvaluation,
    ) -> tuple[float, float, str]:
        pressure = finite(evaluation.target_pressure_Pa, target)
        force_area = finite(evaluation.force_area_m2, area)
        pressure_delta = abs(pressure - target) / max(abs(target), 1.0)
        area_delta = abs(force_area - area) / max(abs(area), 0.001)
        return pressure_delta, area_delta, evaluation.candidate_id

    return min(evaluations, key=distance)


def recipe_display_value(label: str, value: object) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and not math.isfinite(value):
        return "n/a"
    if "USD" in label:
        return format_cost_usd(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{float(value):,.6g}"
    if label in {
        "Prototype scale",
        "Test goal",
        "Plasma method",
        "Magnetic system",
        "Current drive",
        "Power architecture",
        "Cost confidence",
    }:
        return readable_method_label(value)
    if label in {"Hover tier", "Bottleneck"}:
        return hover_tier_label(value)
    if label in {"Cost basis flags", "Feasibility flags"}:
        return compact_flags(value, limit=10) or "None"
    if label in {"Authoritative reason codes", "Authoritative unresolved fields"}:
        return readable_authoritative_list(value, limit=10)
    if label in {
        "Authoritative candidate state",
        "Authoritative evidence tier",
        "Provisional checkout status",
        "Physical-build state",
        "Authoritative source mode",
    }:
        return readable_authoritative_label(value)
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return str(value)


def selected_candidate_recipe_html(candidate: dict[str, Any]) -> str:
    recipe = candidate_recipe_payload(candidate)
    fields = "".join(
        '<div class="mhd-rec-item">'
        f"<span>{html.escape(label)}</span>"
        f"<strong>{html.escape(recipe_display_value(label, value))}</strong>"
        "</div>"
        for label, value in candidate_recipe_display_items(recipe)
    )
    design_id = html.escape(str(recipe.get("design_id") or "unknown"))
    return (
        '<div class="mhd-recommendation">'
        f"<h3>Selected legacy exploratory recipe: {design_id}</h3>"
        f'<div class="mhd-rec-grid">{fields}</div>'
        "</div>"
    )


def candidate_cost_scatter_figure(
    df: pd.DataFrame,
    y_metric: str,
    selected_design_id: str | None,
) -> go.Figure:
    plot_df = df.copy()
    plot_df["selected_candidate"] = (
        plot_df["design_id"].astype(str) == str(selected_design_id)
        if selected_design_id and "design_id" in plot_df
        else False
    )
    fig = professional_scatter_figure(
        plot_df,
        x_col="estimated_build_cost_usd",
        y_col=y_metric,
        title=f"{metric_title(y_metric)} vs estimated build cost",
        x_label="Estimated build cost (USD, rough order of magnitude)",
        y_label=metric_title(y_metric),
        size_col="diameter_m",
    )
    fig.update_xaxes(tickprefix="$", separatethousands=True)
    return fig


def candidate_method_path(row: pd.Series) -> str:
    return " / ".join(
        readable_method_label(row.get(column))
        for column in [
            "prototype_scale",
            "plasma_method",
            "magnetic_system",
            "current_drive",
            "power_architecture",
        ]
        if column in row
    )


def decision_scatter_custom_data(df: pd.DataFrame) -> pd.DataFrame:
    custom = scatter_custom_data(df).copy()
    custom.insert(0, "method_path", df.apply(candidate_method_path, axis=1))
    custom["tethered_hover_margin_kg"] = df.get("tethered_hover_margin_kg", "")
    custom["objective_raw"] = df.get("_objective_raw", float("nan"))
    custom["objective_goodness"] = df.get("_objective_goodness", float("nan"))
    return custom


def decision_scatter_hover_template(objective_metric: str) -> str:
    return (
        "Method path: %{customdata[0]}<br>"
        "Diameter: %{customdata[1]:.2f} m<br>"
        "B field: %{customdata[2]:.3g} T<br>"
        "Conductivity: %{customdata[3]:.3g} S/m<br>"
        "Thickness: %{customdata[4]:.3g} m<br>"
        "Coupling: %{customdata[5]:.3g}<br>"
        "Lift equivalent: %{customdata[6]:.3g} kg<br>"
        "Total power: %{customdata[7]:.3g} kW<br>"
        "Lift per kW: %{customdata[8]:.3g} kg/kW<br>"
        "Hover tier: %{customdata[9]}<br>"
        "Bottleneck: %{customdata[10]}<br>"
        "Flags: %{customdata[11]}<br>"
        "Estimated build cost: $%{customdata[12]:,.0f}<br>"
        "Lift per $1k: %{customdata[13]:.4g} kg/$1k<br>"
        "Cost confidence: %{customdata[14]}<br>"
        "Tethered hover margin: %{customdata[15]:.3g} kg (positive = spare)<br>"
        f"Raw {metric_title(objective_metric)}: %{{customdata[16]:.4g}}<br>"
        "Optimization goodness: %{customdata[17]:.3f}<extra>%{fullData.name}</extra>"
    )


def decision_pareto_figure(
    df: pd.DataFrame,
    objective_metric: str,
    selected_design_id: str | None = None,
    color_mode: str = "Optimization goodness",
) -> go.Figure:
    fig = go.Figure()
    plot_df, marker_size_col = sanitize_for_plotly_scatter(
        df,
        "total_power_kW",
        "lift_mass_equivalent_kg",
        size_col="diameter_m",
        positive_x=True,
        default_marker_size=10.0,
    )
    if plot_df.empty:
        fig.update_layout(
            title="Exploratory design map: lift vs power vs diameter",
            xaxis_title="Total power (kW)",
            yaxis_title="Lift equivalent (kg)",
        )
        return fig
    marker_size = (
        plot_df[marker_size_col] * 8.0
        if marker_size_col
        else pd.Series([10] * len(plot_df), index=plot_df.index)
    )
    plot_df = apply_metric_color_mode(
        plot_df, objective_metric, color_mode, target_column="_objective_color"
    )
    plot_df["_objective_raw"] = plot_df["_metric_raw"]
    plot_df["_objective_goodness"] = plot_df["_metric_goodness"]
    color_values = (
        plot_df["_objective_goodness"]
        if color_mode == "Optimization goodness"
        else plot_df["_objective_raw"]
    )
    if color_values.notna().any():
        marker_color: Any = color_values.fillna(color_values.median())
        colorscale = metric_colorscale(objective_metric, color_mode)
        showscale = True
    else:
        marker_color = "#38bdf8"
        colorscale = "Viridis"
        showscale = False
    normal = (
        plot_df[~plot_df.get("pareto_efficient", False).astype(bool)]
        if "pareto_efficient" in plot_df
        else plot_df
    )
    pareto = (
        plot_df[plot_df.get("pareto_efficient", False).astype(bool)]
        if "pareto_efficient" in plot_df
        else plot_df.iloc[0:0]
    )
    if not normal.empty:
        fig.add_trace(
            go.Scatter(
                x=normal["total_power_kW"],
                y=normal["lift_mass_equivalent_kg"],
                mode="markers",
                name="Candidate designs",
                marker={
                    "size": marker_size.loc[normal.index].clip(lower=7, upper=30),
                    "color": marker_color.loc[normal.index]
                    if hasattr(marker_color, "loc")
                    else marker_color,
                    "colorscale": colorscale,
                    "showscale": showscale,
                    "colorbar": {
                        "title": optimization_colorbar_title(
                            objective_metric, color_mode
                        )
                    },
                    "opacity": 0.72,
                },
                customdata=decision_scatter_custom_data(normal),
                hovertemplate=decision_scatter_hover_template(objective_metric),
            )
        )
    if not pareto.empty:
        fig.add_trace(
            go.Scatter(
                x=pareto["total_power_kW"],
                y=pareto["lift_mass_equivalent_kg"],
                mode="markers",
                name="Pareto-efficient",
                marker={
                    "size": 15,
                    "color": "rgba(0,0,0,0)",
                    "line": {"color": "#67e8f9", "width": 2},
                    "symbol": "circle",
                },
                customdata=decision_scatter_custom_data(pareto),
                hovertemplate=decision_scatter_hover_template(objective_metric),
            )
        )
    marker_specs = [
        ("current_selected", "Current design", "#ffffff", "circle-open"),
        ("best_lift_per_kW", "Best lift/kW", "#2dd4bf", "diamond"),
        ("lowest_power_feasible", "Lowest-power feasible", "#facc15", "square-open"),
        (
            "smallest_diameter_meeting_target",
            "Smallest hover-ready",
            "#fb7185",
            "circle-open",
        ),
    ]
    for flag_col, name, color, symbol in marker_specs:
        if flag_col in plot_df:
            special = plot_df[plot_df[flag_col].astype(bool)].head(1)
            if not special.empty:
                fig.add_trace(
                    go.Scatter(
                        x=special["total_power_kW"],
                        y=special["lift_mass_equivalent_kg"],
                        mode="markers",
                        name=name,
                        marker={
                            "size": 16,
                            "color": color,
                            "symbol": symbol,
                            "line": {"color": "#0f172a", "width": 1.5},
                        },
                        customdata=decision_scatter_custom_data(special),
                        hovertemplate=decision_scatter_hover_template(objective_metric),
                    )
                )
    if selected_design_id and "design_id" in plot_df:
        selected = plot_df[
            plot_df["design_id"].astype(str) == str(selected_design_id)
        ].head(1)
        if not selected.empty:
            fig.add_trace(
                go.Scatter(
                    x=selected["total_power_kW"],
                    y=selected["lift_mass_equivalent_kg"],
                    mode="markers",
                    name="Selected candidate",
                    marker={
                        "size": 20,
                        "color": "rgba(0,0,0,0)",
                        "symbol": "square-open",
                        "line": {"color": "#f472b6", "width": 3},
                    },
                    customdata=decision_scatter_custom_data(selected),
                    hovertemplate=decision_scatter_hover_template(objective_metric),
                )
            )
    fig.update_layout(
        title="Exploratory design map: lift vs power vs diameter",
        xaxis_title="Total power (kW)",
        yaxis_title="Lift equivalent (kg)",
        legend_title_text="",
    )
    fig.update_xaxes(type="log")
    return fig


def objective_metric_from_target(target: str) -> str:
    return {
        "Maximize secondary B-odd force per kW (legacy)": "lift_kg_per_kW",
        "Maximize tethered hover margin": "tethered_hover_margin_kg",
        "Maximize untethered hover margin": "untethered_hover_margin_kg",
        "Maximize measurement SNR": "measurement_snr",
        "Minimize required current density": "required_current_density_A_m2",
    }.get(target, "lift_kg_per_kW")


def grid_search_objective_from_target(target: str) -> str:
    """Map the UI metric onto the closest supported legacy grid-search objective."""

    metric = objective_metric_from_target(target)
    return {
        "lift_kg_per_kW": "best_scaling_path",
        "tethered_hover_margin_kg": "minimum_tethered_hover_power",
        "untethered_hover_margin_kg": "minimum_untethered_gap",
        "measurement_snr": "max_b_odd_force",
        "required_current_density_A_m2": "max_pressure_density",
    }.get(metric, "best_scaling_path")


def rank_small_optimizer_results(
    solutions: list[PrototypeSolution], target: str
) -> list[PrototypeSolution]:
    """Apply the selected UI metric exactly after the legacy grid evaluation."""

    metric = objective_metric_from_target(target)
    lower_is_better = metric_is_lower_better(metric)

    def ranking_key(solution: PrototypeSolution) -> tuple[bool, bool, float]:
        row = solution_dashboard_row(solution)
        try:
            value = float(row.get(metric, float("nan")))
        except (TypeError, ValueError):
            value = float("nan")
        finite = math.isfinite(value)
        score = -value if lower_is_better else value
        return (
            not bool(row.get("infeasible", False)),
            finite,
            score if finite else 0.0,
        )

    return sorted(solutions, key=ranking_key, reverse=True)


def method_context(
    test_goal_key: str,
    scale_key: str,
    calculation_mode: str,
    power_key: str,
    plasma_key: str,
    magnetic_key: str,
    current_key: str,
    objective_used: str,
) -> dict[str, str]:
    return {
        "test_goal": test_goal_key,
        "prototype_scale": scale_key,
        "calculation_mode": calculation_mode,
        "power_architecture": power_key,
        "plasma_method": plasma_key,
        "magnetic_system": magnetic_key,
        "current_drive": current_key,
        "objective_used": objective_used,
    }


def config_for_method_path(
    base_config: PrototypeConfig,
    test_goal_key: str,
    scale_key: str,
    calculation_mode: str,
    power_key: str,
    plasma_key: str,
    magnetic_key: str,
    current_key: str,
) -> PrototypeConfig:
    goal_record = test_goals[test_goal_key]
    scale_record = prototype_scales[scale_key]
    pressure_record = pressure_targets[st.session_state["pressure_key"]]
    power_record = power_architectures[power_key]
    plasma_record = plasma_methods[plasma_key]
    magnetic_record = magnetic_systems[magnetic_key]
    current_record = current_drives[current_key]
    live_scale = scale_key == st.session_state["scale_key"]
    live_goal = test_goal_key == st.session_state["test_goal_key"]
    live_mode = calculation_mode == st.session_state["calculation_mode"]
    live_power = power_key == st.session_state["power_key"]
    live_plasma = plasma_key == st.session_state["plasma_key"]
    live_magnetic = magnetic_key == st.session_state["magnetic_key"]
    live_current = current_key == st.session_state["current_key"]
    method_external_mode = not power_record.get("onboard_energy_required", False)
    method_solve_hover = calculation_mode in {
        "Hover-gap analysis",
        "Hover-margin analysis",
    }
    method_target_pressure = (
        None
        if method_solve_hover
        else pressure_target_from_goal(goal_record, pressure_record)
    )
    if live_goal and live_mode:
        method_solve_hover = base_config.solve_hover_pressure
        method_target_pressure = base_config.target_pressure_Pa

    return replace(
        base_config,
        diameter_m=base_config.diameter_m
        if live_scale
        else float(scale_record.get("diameter_m", base_config.diameter_m)),
        active_area_fraction=base_config.active_area_fraction
        if live_scale
        else float(
            scale_record.get("active_area_fraction", base_config.active_area_fraction)
        ),
        dry_mass_kg=base_config.dry_mass_kg
        if live_scale
        else float(scale_record.get("dry_mass_kg", base_config.dry_mass_kg)),
        target_pressure_Pa=method_target_pressure,
        solve_hover_pressure=method_solve_hover,
        B_T=base_config.B_T
        if live_magnetic
        else float(triple_nominal(magnetic_record.get("B_T", base_config.B_T))),
        sigma_S_m=base_config.sigma_S_m
        if live_plasma
        else float(
            triple_nominal(plasma_record.get("sigma_S_m", base_config.sigma_S_m))
        ),
        interaction_thickness_m=base_config.interaction_thickness_m
        if live_plasma
        else float(
            triple_nominal(
                plasma_record.get(
                    "interaction_thickness_m", base_config.interaction_thickness_m
                )
            )
        ),
        coupling_efficiency=base_config.coupling_efficiency
        if live_plasma
        else float(
            triple_nominal(
                plasma_record.get(
                    "coupling_efficiency", base_config.coupling_efficiency
                )
            )
        ),
        current_path_m=base_config.current_path_m
        if live_current
        else float(
            triple_nominal(
                current_record.get("current_path_m", base_config.current_path_m)
            )
        ),
        field_mass_coefficient_kg_per_T_m2=float(
            base_config.field_mass_coefficient_kg_per_T_m2
            if live_magnetic
            else magnetic_record.get(
                "field_mass_coefficient_kg_per_T_m2",
                base_config.field_mass_coefficient_kg_per_T_m2,
            )
        ),
        coil_power_coefficient_W_per_T2_m2=float(
            base_config.coil_power_coefficient_W_per_T2_m2
            if live_magnetic
            else magnetic_record.get(
                "coil_power_coefficient_W_per_T2_m2",
                base_config.coil_power_coefficient_W_per_T2_m2,
            )
        ),
        power_architecture=solver_power_architecture(power_key, power_record),
        specific_energy_Wh_kg=base_config.specific_energy_Wh_kg
        if live_power
        else float(
            power_record.get("specific_energy_Wh_kg", base_config.specific_energy_Wh_kg)
        ),
        specific_power_W_kg=base_config.specific_power_W_kg
        if live_power
        else float(
            power_record.get("specific_power_W_kg", base_config.specific_power_W_kg)
        ),
        power_electronics_specific_power_W_kg=float(
            base_config.power_electronics_specific_power_W_kg
            if live_power
            else power_record.get(
                "power_electronics_specific_power_W_kg",
                base_config.power_electronics_specific_power_W_kg,
            )
        ),
        power_buffer_mass_kg=(
            base_config.power_buffer_mass_kg
            if live_power
            else float(power_record.get("buffer_mass_kg", 0.0))
        ),
        tether_length_m=base_config.tether_length_m
        if live_power
        else float(power_record.get("tether_length_m", base_config.tether_length_m))
        if method_external_mode
        else 0.0,
        tether_resistance_ohm_per_m=base_config.tether_resistance_ohm_per_m
        if live_power
        else float(
            power_record.get(
                "tether_resistance_ohm_per_m", base_config.tether_resistance_ohm_per_m
            )
        )
        if power_record.get("include_tether_losses", False)
        else 0.0,
        tether_linear_mass_kg_m=base_config.tether_linear_mass_kg_m
        if live_power
        else float(
            power_record.get(
                "tether_linear_mass_kg_m", base_config.tether_linear_mass_kg_m
            )
        )
        if method_external_mode
        else 0.0,
        tether_supported_fraction=base_config.tether_supported_fraction
        if live_power
        else float(
            power_record.get(
                "tether_supported_fraction", base_config.tether_supported_fraction
            )
        )
        if method_external_mode
        else 0.0,
        max_current_density_A_m2=base_config.max_current_density_A_m2
        if live_current
        else float(
            current_record.get(
                "max_current_density_A_m2", base_config.max_current_density_A_m2
            )
        ),
        max_voltage_V=base_config.max_voltage_V
        if live_current
        else float(current_record.get("max_voltage_V", base_config.max_voltage_V)),
        idealized_used=base_config.idealized_used
        if all((live_power, live_plasma, live_magnetic, live_current))
        else any(
            record.get("idealized", False)
            for record in [power_record, plasma_record, magnetic_record, current_record]
        ),
    )


def method_config_contexts(
    test_goal_keys: list[str],
    scale_keys: list[str],
    calculation_modes: list[str],
    power_keys: list[str],
    plasma_keys: list[str],
    magnetic_keys: list[str],
    current_keys: list[str],
    objective_used: str,
) -> list[tuple[PrototypeConfig, dict[str, str]]]:
    contexts = []
    for test_goal_key in test_goal_keys:
        for scale_key in scale_keys:
            for calculation_mode in calculation_modes:
                for power_key in power_keys:
                    for plasma_key in plasma_keys:
                        for magnetic_key in magnetic_keys:
                            for current_key in current_keys:
                                contexts.append(
                                    (
                                        config_for_method_path(
                                            cfg,
                                            test_goal_key,
                                            scale_key,
                                            calculation_mode,
                                            power_key,
                                            plasma_key,
                                            magnetic_key,
                                            current_key,
                                        ),
                                        method_context(
                                            test_goal_key,
                                            scale_key,
                                            calculation_mode,
                                            power_key,
                                            plasma_key,
                                            magnetic_key,
                                            current_key,
                                            objective_used,
                                        ),
                                    )
                                )
    return contexts


@st.cache_data(show_spinner=False)
def cached_parameter_sample(
    base_config: PrototypeConfig,
    sampling_mode: str,
    sample_count: int,
    random_seed: int,
    variable_range_items: tuple[tuple[str, tuple[float, float]], ...],
    mass_scaling_mode: str,
    calculation_mode: str,
    entered_current_density_A_m2: float,
    entered_total_current_A: float,
    preset_dry_mass_items: tuple[tuple[float, float], ...],
    design_signature: tuple[tuple[str, object], ...],
) -> pd.DataFrame:
    return build_parameter_sample(
        base_config,
        sampling_mode=sampling_mode,
        sample_count=sample_count,
        random_seed=random_seed,
        variable_ranges=dict(variable_range_items),
        mass_scaling_mode=mass_scaling_mode,
        calculation_mode=calculation_mode,
        entered_current_density_A_m2=entered_current_density_A_m2,
        entered_total_current_A=entered_total_current_A,
        preset_dry_masses_by_diameter=dict(preset_dry_mass_items),
    )


@st.cache_data(show_spinner=False)
def cached_method_parameter_sample(
    config_contexts: tuple[tuple[PrototypeConfig, tuple[tuple[str, str], ...]], ...],
    numeric_sampling_mode: str,
    max_candidates: int,
    random_seed: int,
    variable_range_items: tuple[tuple[str, tuple[float, float]], ...],
    mass_scaling_mode: str,
    entered_current_density_A_m2: float,
    entered_total_current_A: float,
    preset_dry_mass_items: tuple[tuple[float, float], ...],
    objective_used: str,
    design_signature: tuple[tuple[str, object], ...],
) -> pd.DataFrame:
    return build_method_parameter_sample(
        [(config, dict(context_items)) for config, context_items in config_contexts],
        numeric_sampling_mode=numeric_sampling_mode,
        max_candidates=max_candidates,
        random_seed=random_seed,
        variable_ranges=dict(variable_range_items),
        mass_scaling_mode=mass_scaling_mode,
        entered_current_density_A_m2=entered_current_density_A_m2,
        entered_total_current_A=entered_total_current_A,
        preset_dry_masses_by_diameter=dict(preset_dry_mass_items),
        objective_used=objective_used,
    )


@st.cache_data(show_spinner=False)
def cached_heatmap_grid(
    base_config: PrototypeConfig,
    x_variable: str,
    y_variable: str,
    color_metric: str,
    grid_size: int,
    variable_range_items: tuple[tuple[str, tuple[float, float]], ...],
    mass_scaling_mode: str,
    calculation_mode: str,
    entered_current_density_A_m2: float,
    entered_total_current_A: float,
    preset_dry_mass_items: tuple[tuple[float, float], ...],
    design_signature: tuple[tuple[str, object], ...],
) -> pd.DataFrame:
    return build_heatmap_grid(
        base_config,
        x_variable=x_variable,
        y_variable=y_variable,
        color_metric=color_metric,
        grid_size=grid_size,
        variable_ranges=dict(variable_range_items),
        mass_scaling_mode=mass_scaling_mode,
        calculation_mode=calculation_mode,
        entered_current_density_A_m2=entered_current_density_A_m2,
        entered_total_current_A=entered_total_current_A,
        preset_dry_masses_by_diameter=dict(preset_dry_mass_items),
    )


@st.cache_data(show_spinner=False)
def cached_heatmap_workbench_grid(
    base_config: PrototypeConfig,
    x_variable: str,
    y_variable: str,
    color_metric: str,
    contour_metric: str | None,
    grid_size: int,
    variable_range_items: tuple[tuple[str, tuple[float, float]], ...],
    mass_scaling_mode: str,
    calculation_mode: str,
    entered_current_density_A_m2: float,
    entered_total_current_A: float,
    preset_dry_mass_items: tuple[tuple[float, float], ...],
    log_variables: tuple[str, ...],
    refresh_nonce: int,
    design_signature: tuple[tuple[str, object], ...],
) -> pd.DataFrame:
    return build_heatmap_workbench_grid(
        base_config,
        x_variable=x_variable,
        y_variable=y_variable,
        color_metric=color_metric,
        contour_metric=contour_metric,
        grid_size=grid_size,
        variable_ranges=dict(variable_range_items),
        mass_scaling_mode=mass_scaling_mode,
        calculation_mode=calculation_mode,
        entered_current_density_A_m2=entered_current_density_A_m2,
        entered_total_current_A=entered_total_current_A,
        preset_dry_masses_by_diameter=dict(preset_dry_mass_items),
        log_variables=log_variables,
    )


@st.cache_data(show_spinner=False)
def cached_faceted_heatmaps(
    base_config: PrototypeConfig,
    x_variable: str,
    y_variable: str,
    color_metric: str,
    contour_metric: str | None,
    facet_variable: str,
    grid_size: int,
    variable_range_items: tuple[tuple[str, tuple[float, float]], ...],
    mass_scaling_mode: str,
    calculation_mode: str,
    entered_current_density_A_m2: float,
    entered_total_current_A: float,
    preset_dry_mass_items: tuple[tuple[float, float], ...],
    config_contexts: tuple[tuple[PrototypeConfig, tuple[tuple[str, str], ...]], ...],
    log_variables: tuple[str, ...],
    refresh_nonce: int,
    design_signature: tuple[tuple[str, object], ...],
) -> pd.DataFrame:
    return build_faceted_heatmaps(
        base_config,
        x_variable=x_variable,
        y_variable=y_variable,
        color_metric=color_metric,
        contour_metric=contour_metric,
        facet_variable=facet_variable,
        grid_size=grid_size,
        variable_ranges=dict(variable_range_items),
        mass_scaling_mode=mass_scaling_mode,
        calculation_mode=calculation_mode,
        entered_current_density_A_m2=entered_current_density_A_m2,
        entered_total_current_A=entered_total_current_A,
        preset_dry_masses_by_diameter=dict(preset_dry_mass_items),
        config_contexts=[
            (config, dict(context_items)) for config, context_items in config_contexts
        ],
        log_variables=log_variables,
    )


@st.cache_data(show_spinner=False)
def cached_sensitivity_ranking(
    base_config: PrototypeConfig,
    objective_metric: str,
    variable_range_items: tuple[tuple[str, tuple[float, float]], ...],
    mass_scaling_mode: str,
    calculation_mode: str,
    entered_current_density_A_m2: float,
    entered_total_current_A: float,
    preset_dry_mass_items: tuple[tuple[float, float], ...],
    design_signature: tuple[tuple[str, object], ...],
) -> pd.DataFrame:
    return build_sensitivity_ranking(
        base_config,
        objective_metric=objective_metric,
        variable_ranges=dict(variable_range_items),
        mass_scaling_mode=mass_scaling_mode,
        calculation_mode=calculation_mode,
        entered_current_density_A_m2=entered_current_density_A_m2,
        entered_total_current_A=entered_total_current_A,
        preset_dry_masses_by_diameter=dict(preset_dry_mass_items),
    )


@st.cache_resource(show_spinner=False)
def cached_authoritative_stage1(
    package_path: str,
    expected_sha256: str | None,
    source_mode: str,
):
    package = load_authoritative_package(
        package_path,
        expected_sha256=expected_sha256,
        source_mode=source_mode,
    )
    state = load_scientific_state(package)
    golden = validate_golden_cases(package)
    pilot = load_pilot_program(package)
    evaluations = load_canonical_boundary_evaluations(package, state)
    return package, state, golden, pilot, evaluations


@st.cache_resource(show_spinner=False)
def cached_research_frontier():
    return load_research_frontier()


st.set_page_config(page_title="MHD Saucer Prototype Designer", layout="wide")
inject_design_system(st)

authoritative_package = None
authoritative_state = None
authoritative_golden = None
authoritative_pilot = None
authoritative_evaluations = None
authoritative_error: Exception | None = None
authoritative_package_path = ""
authoritative_source_mode = "unavailable"
authoritative_acceptance_timestamp = "unavailable"
try:
    configured_authority = configured_package_source()
    authoritative_package_path = str(configured_authority.package_path)
    authoritative_source_mode = configured_authority.source_mode
    if configured_authority.registry_record is not None:
        authoritative_acceptance_timestamp = (
            configured_authority.registry_record.promotion_timestamp
        )
    (
        authoritative_package,
        authoritative_state,
        authoritative_golden,
        authoritative_pilot,
        authoritative_evaluations,
    ) = cached_authoritative_stage1(
        authoritative_package_path,
        configured_authority.expected_sha256,
        authoritative_source_mode,
    )
except (
    AuthoritativePackageError,
    ScientificStateError,
    GoldenValidationError,
    PilotProgramError,
) as exc:
    authoritative_error = exc

research_frontier = None
research_error: Exception | None = None
try:
    research_frontier = cached_research_frontier()
except ResearchBundleError as exc:
    research_error = exc
except Exception as exc:  # Research failures must never take down the core tool.
    research_error = ResearchBundleError(
        f"Unexpected research snapshot failure: {type(exc).__name__}: {exc}"
    )

presets = load_all_presets()
test_goals = preset_family(presets, "test_goals")
prototype_scales = preset_family(presets, "prototype_scales")
pressure_targets = preset_family(presets, "pressure_targets")
power_architectures = preset_family(presets, "power_architectures")
plasma_methods = preset_family(presets, "plasma_methods")
magnetic_systems = preset_family(presets, "magnetic_systems")
current_drives = preset_family(presets, "current_drives")
measurement_setups = preset_family(presets, "measurement_setups")

initialize_state()
initialize_heatmap_state()

with st.sidebar:
    st.header("Workflow")
    st.page_link(
        "pages/1_Research_Atlas.py",
        label="Research Atlas",
        icon=":material/science:",
    )
    if research_frontier is not None:
        st.caption(
            f"{research_frontier.summary.resource_count:,} research resources; "
            "display-only / uncredited"
        )
    elif research_error is not None:
        st.caption("Research snapshot unavailable; core calculations unaffected")
    st.selectbox(
        "Test goal",
        list(test_goals.keys()),
        key="test_goal_key",
        format_func=lambda key: label_for(key, test_goals[key]),
        on_change=apply_test_goal_workflow_updates,
    )
    st.selectbox(
        "Diameter exploration range",
        DIAMETER_EXPLORATION_OPTIONS,
        key="diameter_exploration_range",
        help="The default remains the 0.3-4 m prototype/test-article domain. Larger modes are extrapolation only.",
    )
    if st.session_state["diameter_exploration_range"] == CUSTOM_MAX_RANGE:
        st.number_input(
            "Custom max diameter (m)",
            min_value=0.3,
            max_value=100.0,
            step=0.5,
            key="custom_max_diameter_m",
        )
    diameter_exploration_max_m = diameter_max_for_mode(
        st.session_state["diameter_exploration_range"],
        st.session_state["custom_max_diameter_m"],
    )
    sync_diameter_range_state(diameter_exploration_max_m)
    st.checkbox(
        "Use log diameter axis",
        key="use_log_diameter_axis",
        disabled=diameter_exploration_max_m <= 10.0,
        help="Recommended above 10 m so prototype-scale points remain readable.",
    )
    visible_scale_keys = scale_keys_within_maximum(
        prototype_scales,
        diameter_exploration_max_m,
    )
    if st.session_state.get("scale_key") not in visible_scale_keys:
        st.session_state["scale_key"] = DEFAULT_KEYS["scale_key"]
    st.selectbox(
        "Prototype scale",
        visible_scale_keys,
        key="scale_key",
        format_func=lambda key: label_for(key, prototype_scales[key]),
    )
    st.selectbox("Calculation mode", CALCULATION_MODES, key="calculation_mode")
    st.selectbox(
        "Power architecture",
        list(power_architectures.keys()),
        key="power_key",
        format_func=lambda key: label_for(key, power_architectures[key]),
    )
    st.selectbox(
        "Plasma method",
        list(plasma_methods.keys()),
        key="plasma_key",
        format_func=lambda key: label_for(key, plasma_methods[key]),
    )
    st.selectbox(
        "Magnetic system",
        list(magnetic_systems.keys()),
        key="magnetic_key",
        format_func=lambda key: label_for(key, magnetic_systems[key]),
    )
    st.selectbox(
        "Current drive",
        list(current_drives.keys()),
        key="current_key",
        format_func=lambda key: label_for(key, current_drives[key]),
    )
    st.selectbox(
        "Optimization target",
        OPTIMIZATION_TARGETS,
        key="optimization_target",
    )

    st.divider()
    defaults = scenario_defaults()
    preserved_workflow_overrides = sync_canonical_state_to_workflow_defaults(defaults)
    if preserved_workflow_overrides:
        st.markdown(
            '<div class="mhd-badge-row" style="margin:0 0 0.45rem;">'
            + badge_html(
                "Manual overrides",
                ", ".join(preserved_workflow_overrides[:6]),
                "warn",
            )
            + "</div>",
            unsafe_allow_html=True,
        )
    if st.button("Apply preset defaults", type="primary", width="stretch"):
        apply_defaults(defaults, include_quick=True)
        st.session_state["_workflow_defaults"] = dict(defaults)
        st.session_state["_workflow_signature"] = current_workflow_signature(
            st.session_state
        )
        st.rerun()
    if st.button("Reset all", width="stretch"):
        st.session_state["_reset_all_pending"] = True
        st.rerun()
    section_to_reset = st.selectbox(
        "Reset section", list(SECTION_KEYS.keys()), key="reset_section_choice"
    )
    if st.button("Reset current section", width="stretch"):
        apply_defaults(defaults, SECTION_KEYS[section_to_reset], include_quick=True)
        st.session_state["_workflow_defaults"] = dict(defaults)
        st.session_state["_workflow_signature"] = current_workflow_signature(
            st.session_state
        )
        st.rerun()

    st.divider()
    st.header("Quick numeric controls")
    st.caption(
        "Preset-derived values update from the dropdowns; moving a slider marks a manual override."
    )

    B_min, _, B_max = defaults["B_min"], defaults["B"], defaults["B_max"]
    eta_min, _, eta_max = defaults["eta_min"], defaults["eta"], defaults["eta_max"]
    sigma_min, sigma_max = defaults["sigma_min"], defaults["sigma_max"]
    delta_min, delta_max = defaults["delta_min"], defaults["delta_max"]
    path_min, path_max = defaults["current_path_min"], defaults["current_path_max"]
    clamp_state_value("diameter", 0.3, diameter_exploration_max_m, include_quick=True)
    clamp_state_value("active_fraction", 0.05, 1.0, include_quick=True)
    clamp_state_value(
        "dry_mass",
        0.01,
        max(defaults["dry_mass"] * 5.0, st.session_state["dry_mass"] * 2.0, 1.0),
        include_quick=True,
    )
    clamp_state_value("target_pressure", 0.001, 5000.0, include_quick=True)
    clamp_state_value("B", min(B_min, B_max), max(B_min, B_max), include_quick=True)
    clamp_state_value(
        "sigma",
        min(sigma_min, sigma_max),
        max(sigma_min, sigma_max),
        include_quick=True,
    )
    clamp_state_value(
        "delta",
        min(delta_min, delta_max),
        max(delta_min, delta_max),
        include_quick=True,
    )
    clamp_state_value(
        "eta",
        max(0.001, min(eta_min, eta_max)),
        min(1.0, max(eta_min, eta_max)),
        include_quick=True,
    )
    clamp_state_value(
        "current_path",
        min(path_min, path_max),
        max(path_min, path_max),
        include_quick=True,
    )
    clamp_state_value("duration", 0.5, 120.0, include_quick=True)
    clamp_state_value("force_noise", 0.0, 10.0, include_quick=True)
    clamp_state_value("emi_penalty", 0.0, 20.0, include_quick=True)

    with st.expander("Prototype quick controls", expanded=False):
        st.slider(
            "Diameter (m) - editable assumption",
            min_value=0.3,
            max_value=float(diameter_exploration_max_m),
            step=0.1,
            key="quick_diameter",
            on_change=sync_state_from_quick,
            args=("diameter",),
            help="0.3-4 m is the primary prototype range. Larger values are explicit scaling/extrapolation cases.",
        )
        st.slider(
            "Active area fraction - editable assumption",
            min_value=0.05,
            max_value=1.0,
            step=0.05,
            key="quick_active_fraction",
            on_change=sync_state_from_quick,
            args=("active_fraction",),
        )
        st.slider(
            "Dry/onboard structure mass (kg) - editable assumption",
            min_value=0.01,
            max_value=float(
                max(defaults["dry_mass"] * 5.0, st.session_state["dry_mass"] * 2.0, 1.0)
            ),
            step=0.5,
            key="quick_dry_mass",
            on_change=sync_state_from_quick,
            args=("dry_mass",),
        )
        if any(
            changed_from_default(key, defaults)
            for key in ["diameter", "active_fraction", "dry_mass"]
        ):
            st.caption("Manual override active")
        else:
            st.caption("Preset-derived value")

    with st.expander("MHD/plasma quick controls", expanded=True):
        mode = st.session_state["calculation_mode"]
        pressure_editable = mode == "Solve required current/power for target pressure"
        current_density_editable = mode == "Predict thrust from entered current density"
        total_current_editable = mode == "Predict thrust from entered total current"
        st.slider(
            "Pressure target (Pa) - editable assumption",
            min_value=0.001,
            max_value=5000.0,
            step=1.0,
            key="quick_target_pressure",
            on_change=sync_state_from_quick,
            args=("target_pressure",),
            disabled=not pressure_editable,
        )
        if not pressure_editable:
            st.caption("Derived result for the selected calculation mode")
        if current_density_editable:
            st.slider(
                "Entered current density (A/m^2) - editable assumption",
                min_value=0.0,
                max_value=max(
                    float(st.session_state["entered_current_density"] * 2.0), 1.0e6
                ),
                step=max(
                    float(st.session_state["entered_current_density"] / 100.0), 100.0
                ),
                key="quick_entered_current_density",
                on_change=sync_state_from_quick,
                args=("entered_current_density",),
            )
        if total_current_editable:
            st.slider(
                "Entered total current (A) - editable assumption",
                min_value=0.0,
                max_value=max(
                    float(st.session_state["entered_total_current"] * 2.0), 1000.0
                ),
                step=max(
                    float(st.session_state["entered_total_current"] / 100.0), 10.0
                ),
                key="quick_entered_total_current",
                on_change=sync_state_from_quick,
                args=("entered_total_current",),
            )
        st.slider(
            "Magnetic field B (T) - editable assumption",
            min_value=float(min(B_min, B_max)),
            max_value=float(max(B_min, B_max)),
            step=slider_step(float(min(B_min, B_max)), float(max(B_min, B_max)), 0.01),
            key="quick_B",
            on_change=sync_state_from_quick,
            args=("B",),
            help=metric_help_text("B field"),
        )
        st.slider(
            "Conductivity σ (S/m) - editable assumption",
            min_value=float(min(sigma_min, sigma_max)),
            max_value=float(max(sigma_min, sigma_max)),
            step=slider_step(
                float(min(sigma_min, sigma_max)),
                float(max(sigma_min, sigma_max)),
                1.0e-8,
            ),
            key="quick_sigma",
            on_change=sync_state_from_quick,
            args=("sigma",),
            help=metric_help_text("conductivity"),
        )
        st.slider(
            "Interaction thickness δ (m) - editable assumption",
            min_value=float(min(delta_min, delta_max)),
            max_value=float(max(delta_min, delta_max)),
            step=slider_step(
                float(min(delta_min, delta_max)),
                float(max(delta_min, delta_max)),
                1.0e-6,
            ),
            key="quick_delta",
            on_change=sync_state_from_quick,
            args=("delta",),
            help=metric_help_text("interaction thickness"),
        )
        st.slider(
            "Coupling efficiency η - editable assumption",
            min_value=float(max(0.001, min(eta_min, eta_max))),
            max_value=float(min(1.0, max(eta_min, eta_max))),
            step=0.001,
            key="quick_eta",
            on_change=sync_state_from_quick,
            args=("eta",),
            help=metric_help_text("coupling efficiency"),
        )
        st.slider(
            "Current path/gap (m) - editable assumption",
            min_value=float(min(path_min, path_max)),
            max_value=float(max(path_min, path_max)),
            step=slider_step(
                float(min(path_min, path_max)), float(max(path_min, path_max)), 1.0e-5
            ),
            key="quick_current_path",
            on_change=sync_state_from_quick,
            args=("current_path",),
        )
        if any(
            changed_from_default(key, defaults)
            for key in ["target_pressure", "B", "sigma", "delta", "eta", "current_path"]
        ):
            st.caption("Manual override active")
        else:
            st.caption("Preset-derived value")

    with st.expander("Power quick controls", expanded=False):
        st.slider(
            "Duration (s) - editable assumption",
            min_value=0.5,
            max_value=120.0,
            step=0.5,
            key="quick_duration",
            on_change=sync_state_from_quick,
            args=("duration",),
        )
        if changed_from_default("duration", defaults):
            st.caption("Manual override active")
        else:
            st.caption("Preset-derived value")
        if power_architectures[st.session_state["power_key"]].get(
            "onboard_energy_required", False
        ):
            st.caption("Duration contributes to onboard energy/power mass.")
        else:
            st.caption(
                "Tethered mode excludes external supply mass; duration still affects thermal burden."
            )

    with st.expander("Measurement quick controls", expanded=False):
        st.slider(
            "Force noise floor (N) - editable assumption",
            min_value=0.0,
            max_value=10.0,
            step=0.001,
            key="quick_force_noise",
            on_change=sync_state_from_quick,
            args=("force_noise",),
        )
        st.slider(
            "EMI/noise penalty - editable assumption",
            min_value=0.0,
            max_value=20.0,
            step=0.1,
            key="quick_emi_penalty",
            on_change=sync_state_from_quick,
            args=("emi_penalty",),
        )
        if any(
            changed_from_default(key, defaults)
            for key in ["force_noise", "emi_penalty"]
        ):
            st.caption("Manual override active")
        else:
            st.caption("Preset-derived value")

(
    goal,
    scale,
    pressure_record,
    power_arch,
    plasma,
    magnetic,
    current_drive,
    measurement,
) = current_records()
defaults = scenario_defaults()
external_mode = not power_arch.get("onboard_energy_required", False)
risk_flags = collect_risk_flags(power_arch, plasma, magnetic, current_drive)
idealized_used = any(
    record.get("idealized", False)
    for record in [power_arch, plasma, magnetic, current_drive]
)

ui_warnings: list[str] = []
try:
    area = active_area(
        st.session_state["diameter"], st.session_state["active_fraction"]
    )
except (OverflowError, ValueError):
    ui_warnings.append(
        "Active area could not be computed from the selected geometry; using a bounded infeasible area."
    )
    area = 1e-12
area = max(1e-12, ui_safe_value(area, "Active area", ui_warnings, 1e-12))

mode_note = "required"
solve_hover_pressure = False
target_pressure = st.session_state["target_pressure"]
entered_current_density = st.session_state["entered_current_density"]

if (
    st.session_state["calculation_mode"]
    == "Predict thrust from entered current density"
):
    target_pressure = ui_mhd_pressure(
        entered_current_density,
        st.session_state["B"],
        st.session_state["delta"],
        st.session_state["eta"],
        ui_warnings,
    )
    mode_note = "predicted"
elif (
    st.session_state["calculation_mode"] == "Predict thrust from entered total current"
):
    entered_current_density = (
        st.session_state["entered_total_current"] / area if area > 0 else 0.0
    )
    target_pressure = ui_mhd_pressure(
        entered_current_density,
        st.session_state["B"],
        st.session_state["delta"],
        st.session_state["eta"],
        ui_warnings,
    )
    mode_note = "predicted"
elif st.session_state["calculation_mode"] in {
    "Hover-gap analysis",
    "Hover-margin analysis",
}:
    solve_hover_pressure = True
    mode_note = "hover-margin required"

cfg = PrototypeConfig(
    diameter_m=st.session_state["diameter"],
    active_area_fraction=st.session_state["active_fraction"],
    dry_mass_kg=st.session_state["dry_mass"],
    instrumentation_mass_kg=st.session_state["instrumentation_mass"],
    plasma_system_mass_kg=st.session_state["plasma_mass"],
    current_drive_mass_kg=st.session_state["current_drive_mass"],
    margin_fraction=st.session_state["margin_fraction"],
    target_pressure_Pa=None if solve_hover_pressure else target_pressure,
    solve_hover_pressure=solve_hover_pressure,
    B_T=st.session_state["B"],
    sigma_S_m=st.session_state["sigma"],
    interaction_thickness_m=st.session_state["delta"],
    coupling_efficiency=st.session_state["eta"],
    current_path_m=st.session_state["current_path"],
    field_mass_coefficient_kg_per_T_m2=float(
        magnetic.get("field_mass_coefficient_kg_per_T_m2", 60.0)
    ),
    coil_power_coefficient_W_per_T2_m2=float(
        magnetic.get("coil_power_coefficient_W_per_T2_m2", 0.0)
    ),
    duration_s=st.session_state["duration"],
    power_architecture=solver_power_architecture(
        st.session_state["power_key"], power_arch
    ),
    specific_energy_Wh_kg=st.session_state["specific_energy"],
    specific_power_W_kg=st.session_state["specific_power"],
    power_electronics_specific_power_W_kg=st.session_state[
        "electronics_specific_power"
    ],
    power_buffer_mass_kg=float(power_arch.get("buffer_mass_kg", 0.0)),
    tether_length_m=st.session_state["tether_length"] if external_mode else 0.0,
    tether_resistance_ohm_per_m=st.session_state["tether_resistance"]
    if power_arch.get("include_tether_losses", False)
    else 0.0,
    tether_linear_mass_kg_m=st.session_state["tether_linear_mass"]
    if external_mode
    else 0.0,
    tether_supported_fraction=st.session_state["tether_supported_fraction"]
    if external_mode
    else 0.0,
    force_noise_N=st.session_state["force_noise"],
    emi_penalty_factor=st.session_state["emi_penalty"],
    max_current_density_A_m2=st.session_state["max_current_density"],
    max_current_A=st.session_state["max_current"],
    max_voltage_V=st.session_state["max_voltage"],
    max_ohmic_power_W=st.session_state["max_ohmic_power"],
    max_total_power_W=st.session_state["max_total_power"],
    max_onboard_gross_mass_kg=st.session_state["max_gross_mass"],
    idealized_used=idealized_used,
)

try:
    sol = solve_prototype(cfg)
except Exception as exc:
    ui_warnings.append(
        f"Solver returned a controlled infeasible fallback instead of a raw error: {type(exc).__name__}."
    )
    fallback_cfg = PrototypeConfig(
        diameter_m=max(0.3, min(st.session_state["diameter"], 100.0)),
        active_area_fraction=max(0.05, min(st.session_state["active_fraction"], 1.0)),
        dry_mass_kg=max(0.01, min(st.session_state["dry_mass"], 1e6)),
        target_pressure_Pa=0.001,
        B_T=max(0.01, min(st.session_state["B"], 20.0)),
        sigma_S_m=max(st.session_state["sigma"], 1.0e-8),
        interaction_thickness_m=max(st.session_state["delta"], 1.0e-6),
        coupling_efficiency=max(0.001, min(st.session_state["eta"], 1.0)),
        current_path_m=max(st.session_state["current_path"], 1.0e-5),
        force_noise_N=max(st.session_state["force_noise"], 0.0),
        emi_penalty_factor=max(st.session_state["emi_penalty"], 0.0),
    )
    sol = solve_prototype(fallback_cfg)
    sol.flags.extend(["NONFINITE_RESULT", "NUMERIC_OVERFLOW"])

main_bottleneck = classify_bottleneck(sol, risk_flags)
current_scale_class = classify_scale(sol.config.diameter_m)
design_signature = current_design_signature(st.session_state)

hero_badges = [
    badge_html("Mode", st.session_state["calculation_mode"]),
    badge_html("Objective", st.session_state["optimization_target"]),
    badge_html("Scale", label_for(st.session_state["scale_key"], scale)),
    badge_html(
        "Scale class",
        current_scale_class.label,
        "warn" if current_scale_class.outside_prototype_range else "good",
    ),
]

top_metric_cards = [
    metric_card_html(
        "Diameter",
        format_number(sol.config.diameter_m),
        "m",
        help_text="Current live design diameter in meters.",
    ),
    metric_card_html(
        "Lift equivalent",
        format_number(sol.hover.lift_mass_equivalent_kg),
        "kg",
        status_class(sol.hover.tier),
        metric_help_text("lift equivalent"),
    ),
    metric_card_html(
        "Total power",
        format_power_kw(sol.total_external_power_W / 1000.0),
        "",
        help_text="Total modeled electrical power, formatted in kW, MW, or GW.",
    ),
    metric_card_html(
        "Lift per kW",
        format_number(
            sol.hover.lift_mass_equivalent_kg / (sol.total_external_power_W / 1000.0)
            if sol.total_external_power_W > 0
            else float("nan"),
            3,
        ),
        "kg/kW",
        help_text=metric_help_text("lift per kW"),
    ),
    metric_card_html(
        "Tethered margin",
        hover_margin_display(kg_margin(sol.hover.force_margin_tethered_N)),
        "",
        "good" if kg_margin(sol.hover.force_margin_tethered_N) >= 0 else "bad",
        metric_help_text("tethered hover margin"),
    ),
    metric_card_html(
        "Untethered margin",
        hover_margin_display(kg_margin(sol.hover.force_margin_untethered_N)),
        "",
        "good" if kg_margin(sol.hover.force_margin_untethered_N) >= 0 else "bad",
        metric_help_text("untethered hover margin"),
    ),
    metric_card_html(
        "Hover tier",
        hover_tier_label(sol.hover.tier),
        "",
        status_class(sol.hover.tier),
        metric_help_text("diagnostic-only"),
    ),
    metric_card_html(
        "Main bottleneck",
        hover_tier_label(main_bottleneck),
        "",
        status_class(main_bottleneck),
        "Primary modeled constraint preventing hover closure or a stronger diagnostic result.",
    ),
]
st.markdown(
    hero_html(
        "MHD Saucer Prototype Designer",
        "Evidence-bounded MHD design exploration and diagnostic planning cockpit.",
        hero_badges,
    ),
    unsafe_allow_html=True,
)

authoritative_state_counts: dict[str, int] = {}
robust_candidate_count = 0
if authoritative_error is None:
    authoritative_state_counts = {
        state_name: sum(
            evaluation.candidate_state == state_name
            for evaluation in authoritative_evaluations
        )
        for state_name in {
            evaluation.candidate_state for evaluation in authoritative_evaluations
        }
    }
    robust_candidate_count = authoritative_state_counts.get(
        "robustly_supported_diagnostic_candidate", 0
    )
    status_chip_data = authoritative_status_chip_data(
        package_validated=True,
        production_outcome=authoritative_state.production_outcome,
        physical_build_state=authoritative_state.physical_build_state,
        physical_build_authorized=authoritative_state.physical_build_authorized,
        checkout_pressure_Pa=authoritative_state.provisional_checkout_pressure_Pa,
        confirmatory_state=authoritative_state.confirmatory_boundary_state,
        golden_passed=authoritative_golden.case_count,
        golden_total=authoritative_golden.case_count,
    )
else:
    status_chip_data = authoritative_status_chip_data(
        package_validated=False,
        production_outcome="real_diagnostic_data_required",
        physical_build_state="locked_not_authorized",
        physical_build_authorized=False,
        checkout_pressure_Pa=20.0,
        confirmatory_state="unresolved",
        golden_passed=0,
        golden_total=19,
    )
    st.error(
        "Authoritative package validation failed. Authoritative ranking is unavailable; the existing visual calculations remain legacy/idealized exploratory only and cannot authorize a build."
    )

primary_status_labels = {
    "Authority",
    "Outcome",
    "Physical build",
    "Provisional checkout",
}
status_badges = [
    badge_html(label, value, status)
    for label, value, status in status_chip_data
    if label in primary_status_labels
]
secondary_status_badges = [
    badge_html(label, value, status)
    for label, value, status in status_chip_data
    if label not in primary_status_labels
]
st.markdown(
    f'<div class="mhd-badge-row mhd-status-strip" style="margin:0.35rem 0 0.4rem;">{"".join(status_badges)}</div>',
    unsafe_allow_html=True,
)
st.markdown(sticky_kpi_bar_html(top_metric_cards), unsafe_allow_html=True)

warning_badges = [
    badge_html(
        "Assumptions",
        "Idealized active" if idealized_used else "Preset-bounded",
        "warn" if idealized_used else "",
    ),
    badge_html("Confirmatory requirement", "Four-state F_BI", "warn"),
    badge_html(
        "Guardrails",
        f"{len(sol.flags)} active" if sol.flags else "Clear",
        "bad" if sol.flags else "good",
    ),
]
if current_scale_class.outside_prototype_range:
    warning_badges.extend(
        [
            badge_html("Range", "Outside primary prototype range", "warn"),
            badge_html("Use", "Extrapolation only", "warn"),
            badge_html("Build", "Not a build recommendation", "bad"),
            badge_html("Scaling", "Mass / cost / power dominant", "warn"),
        ]
    )
st.markdown(
    f'<div class="mhd-badge-row" style="margin:0.2rem 0 0.4rem;">{"".join(warning_badges)}</div>',
    unsafe_allow_html=True,
)
with st.expander("Assumptions and warnings", expanded=False):
    if secondary_status_badges:
        st.markdown(
            '<div class="mhd-badge-row" style="margin:0 0 0.55rem;">'
            + "".join(secondary_status_badges)
            + "</div>",
            unsafe_allow_html=True,
        )
    st.caption(
        "Legacy / idealized exploratory - not authoritative. Confirmatory evidence requires randomized four-state B/I blocks with primary F_BI; physical build remains locked / not authorized."
    )
    assumption_rows = [
        {
            "Item": "Calculation mode",
            "Current value": st.session_state["calculation_mode"],
        },
        {"Item": "Active area", "Current value": format_unit(sol.active_area_m2, "m2")},
        {
            "Item": f"{mode_note.title()} pressure",
            "Current value": format_unit(sol.pressure_Pa, "Pa"),
        },
        {
            "Item": "B-odd force (secondary diagnostic)",
            "Current value": format_unit(sol.measurement.b_odd_force_N, "N"),
        },
        {
            "Item": "Power mode",
            "Current value": "Tethered" if external_mode else "Untethered",
        },
    ]
    st.dataframe(pd.DataFrame(assumption_rows), width="stretch", hide_index=True)
    if risk_flags:
        st.write(
            "Preset risks: "
            + ", ".join(readable_authoritative_label(flag) for flag in risk_flags)
        )
    if sol.flags:
        st.write("Solver guardrails: " + compact_flags(", ".join(sol.flags), limit=10))
    for warning in ui_warnings:
        st.write(warning)
    if sol.config.diameter_m > 4.0:
        st.warning(
            f"{current_scale_class.label}: outside the primary 0.3-4 m prototype range. "
            "Mass, cost, and power scaling assumptions may dominate."
        )
        st.caption(f"Mass-scaling assumption: {st.session_state['mass_scaling_mode']}")
        if st.session_state["mass_scaling_mode"] == "Fixed current mass":
            st.warning(
                "Fixed mass across large diameter range is likely nonphysical; use area or volume scaling for extrapolation."
            )
    if authoritative_error is not None:
        st.write(
            f"Authoritative validation error: {type(authoritative_error).__name__}"
        )

(
    guided_optimizer_tab,
    decision_cockpit_tab,
    design_space_tab,
    heatmap_workbench_tab,
    candidate_recipes_tab,
    pilot_program_tab,
    scientific_contract_tab,
    advanced_legacy_tab,
) = st.tabs(primary_navigation_sections())

with advanced_legacy_tab:
    st.caption(
        "Legacy / idealized exploratory - not authoritative. Detailed controls and original analysis surfaces; legacy B-odd fields are secondary diagnostics, not the primary F_BI estimator."
    )
    (
        parameter_space_tab,
        live_summary_tab,
        live_scaling_tab,
        live_sensitivity_tab,
        live_mass_power_tab,
    ) = st.tabs(
        ["Legacy workbench", "Live summary", "Scaling", "Sensitivity", "Mass / power"]
    )

exploration_diameter_values = diameter_grid_for_mode(
    st.session_state["diameter_exploration_range"],
    st.session_state["custom_max_diameter_m"],
)
trade_diameter_values = unique_sorted(
    [*exploration_diameter_values, st.session_state["diameter"]]
)
diameter_values = unique_sorted(
    [*exploration_diameter_values, st.session_state["diameter"]]
)
B_values = linear_values(
    defaults["B_min"], defaults["B_max"], st.session_state["B"], count=9
)
sigma_values = log_values(
    defaults["sigma_min"], defaults["sigma_max"], st.session_state["sigma"], count=9
)
heatmap_B_values = linear_values(
    defaults["B_min"], defaults["B_max"], st.session_state["B"], count=7
)
heatmap_sigma_values = log_values(
    defaults["sigma_min"], defaults["sigma_max"], st.session_state["sigma"], count=7
)

trade_df = build_diameter_trade_sweep(
    cfg,
    trade_diameter_values,
    mass_scaling_mode=st.session_state["mass_scaling_mode"],
    calculation_mode=st.session_state["calculation_mode"],
    entered_current_density_A_m2=st.session_state["entered_current_density"],
    entered_total_current_A=st.session_state["entered_total_current"],
    preset_dry_masses_by_diameter=preset_dry_mass_map(prototype_scales),
    current_diameter_m=st.session_state["diameter"],
)
trade_df = apply_current_cost_model(trade_df)
if authoritative_error is None:
    trade_df = add_authoritative_columns(
        trade_df,
        authoritative_package,
        authoritative_state,
    )
pareto_df = (
    trade_df[(~trade_df["infeasible"]) & trade_df["total_power_kW"].notna()]
    .sort_values("total_power_kW")
    .copy()
)
if not pareto_df.empty:
    pareto_df["pareto_efficient"] = (
        pareto_df["lift_mass_equivalent_kg"].cummax()
        <= pareto_df["lift_mass_equivalent_kg"]
    )
    trade_df = trade_df.merge(
        pareto_df[["diameter_m", "pareto_efficient"]], on="diameter_m", how="left"
    )
    trade_df["pareto_efficient"] = trade_df["pareto_efficient"].fillna(False)
else:
    trade_df["pareto_efficient"] = False

diameter_df = diameter_sweep(cfg, diameter_values)
B_df = b_sensitivity(cfg, B_values)
sigma_df = sigma_sensitivity(cfg, sigma_values)
heatmap_df = b_sigma_heatmap(cfg, heatmap_B_values, heatmap_sigma_values)
live_infeasible_count = infeasible_count(
    trade_df, diameter_df, B_df, sigma_df, heatmap_df
)

trade_context_df = trade_df.assign(
    prototype_scale=st.session_state["scale_key"],
    plasma_method=st.session_state["plasma_key"],
    magnetic_system=st.session_state["magnetic_key"],
    current_drive=st.session_state["current_key"],
    power_architecture=st.session_state["power_key"],
)
top_recommendation = select_best_method_combination(trade_context_df, "lift_kg_per_kW")
with live_summary_tab:
    st.markdown(
        section_header_html(
            "Diameter Trade Overview",
            "Current-method scaling view for lift, power, and selected diameter range.",
        ),
        unsafe_allow_html=True,
    )
    st.caption(f"Mass-scaling assumption: {st.session_state['mass_scaling_mode']}")
    if live_infeasible_count:
        st.warning(
            f"{live_infeasible_count} sweep points hit numeric or engineering guardrails and are marked infeasible."
        )
    st.markdown(
        recommendation_card_html(top_recommendation, "lift per kW"),
        unsafe_allow_html=True,
    )

    objective_badges = [
        badge_html(
            "Best lift/kW", best_trade_label(trade_df, "lift_kg_per_kW", "max"), "good"
        ),
        badge_html("Lowest power", best_trade_label(trade_df, "total_power_kW", "min")),
        badge_html("Smallest target", smallest_hover_label(trade_df)),
        badge_html("Current", f"{sol.config.diameter_m:g} m"),
    ]
    st.markdown(
        f'<div class="mhd-badge-row" style="margin:0.55rem 0 0.8rem;">{"".join(objective_badges)}</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Best designs move up and left: more lift, less power, with guardrail flags kept visible in the tables."
    )

    trade_c1, trade_c2 = st.columns(2)
    with trade_c1:
        if not has_finite_xy(
            trade_df, "diameter_m", "lift_mass_equivalent_kg", positive_x=True
        ):
            finite_chart_warning("Prototype lift / power / diameter trade space")
        else:
            fig = professional_scatter_figure(
                trade_df,
                x_col="diameter_m",
                y_col="lift_mass_equivalent_kg",
                title="Prototype lift / power / diameter trade space",
                x_label="Diameter (m)",
                y_label="Lift equivalent (kg)",
                size_col="total_power_kW",
            )
            fig.add_vline(
                x=10.0,
                line_width=1,
                line_dash="dot",
                line_color="#6b7280",
                annotation_text="10 m scaling reference only",
            )
            show_chart(fig)
            st.caption("10 m is a scaling reference, not the current prototype target.")
    with trade_c2:
        if not has_finite_xy(
            trade_df, "total_power_kW", "lift_mass_equivalent_kg", positive_x=True
        ):
            finite_chart_warning("Lift vs power tradeoff")
        else:
            fig = professional_scatter_figure(
                trade_df,
                x_col="total_power_kW",
                y_col="lift_mass_equivalent_kg",
                title="Lift vs power tradeoff",
                x_label="Total power (kW)",
                y_label="Lift equivalent (kg)",
            )
            fig.update_xaxes(type="log")
            show_chart(fig)
            st.caption(
                "Best designs provide more lift for less power under the selected mass-scaling assumption."
            )

    trade_line_df = finite_line_df(
        trade_df, "diameter_m", "lift_kg_per_kW", positive_x=True
    )
    if trade_line_df.empty:
        finite_chart_warning("Lift per kW vs diameter")
    else:
        fig = px.line(
            trade_line_df,
            x="diameter_m",
            y="lift_kg_per_kW",
            markers=True,
            title="Lift per kW vs diameter",
            labels={
                "diameter_m": "Diameter (m)",
                "lift_kg_per_kW": "Lift per kW (kg/kW)",
            },
            hover_data=["infeasible", "flags"],
        )
        add_current_vline(fig, sol.config.diameter_m)
        apply_diameter_axis(
            fig, diameter_exploration_max_m, st.session_state["use_log_diameter_axis"]
        )
        show_chart(fig)

    with st.expander("Diameter trade table", expanded=False):
        trade_table_columns = [
            "diameter_m",
            "scale_class_label",
            "active_area_m2",
            "dry_mass_kg",
            "pressure_Pa",
            "B_T",
            "sigma_S_m",
            "delta_m",
            "eta",
            "b_odd_force_N",
            "lift_mass_equivalent_kg",
            "total_power_kW",
            "ohmic_power_kW",
            "lift_kg_per_kW",
            "estimated_build_cost_usd",
            "cost_low_usd",
            "cost_high_usd",
            "lift_kg_per_1000_usd",
            "cost_confidence",
            "tethered_hover_margin_kg",
            "untethered_hover_margin_kg",
            "hover_tier",
            "bottleneck",
            "flags",
        ]
        st.dataframe(trade_df[trade_table_columns], width="stretch", hide_index=True)

    with st.expander("Assumptions / warnings", expanded=False):
        if st.session_state["diameter"] > 4.0:
            st.info(
                f"{classify_scale(st.session_state['diameter']).label}: outside primary prototype range, "
                "extrapolation only, and not a build recommendation."
            )
            st.caption(
                f"Mass-scaling assumption: {st.session_state['mass_scaling_mode']}"
            )
            if st.session_state["mass_scaling_mode"] == "Fixed current mass":
                st.warning(
                    "Fixed mass across large diameter range is likely nonphysical; use area or volume scaling for extrapolation."
                )
        if ui_warnings or any(
            flag in sol.flags
            for flag in [
                "NUMERIC_OVERFLOW",
                "NONFINITE_RESULT",
                "REQUIRED_CURRENT_EXTREME",
                "REQUIRED_POWER_EXTREME",
            ]
        ):
            st.error(
                "Controlled infeasible design state. The app capped one or more extreme calculations instead of showing a raw traceback. "
                "Try reducing target pressure/current, increasing B, conductivity, or interaction thickness, or switching to a less mass-constrained power architecture."
            )
            for warning in ui_warnings:
                st.caption(warning)
        st.warning(
            "Ideal/manual values are idealized assumptions, not validated engineering claims."
        )
        if external_mode:
            st.info(
                "Tethered mode excludes external power supply mass, but includes configured tether loss and supported tether mass."
            )
        else:
            st.info(
                "Untethered mode includes onboard power and energy mass in the mass-power closure loop."
            )
        st.info(
            "Primary confirmation uses the randomized four-state F_BI interaction contrast; B-odd at fixed current remains a secondary artifact diagnostic."
        )
        if sol.flags:
            st.write("Flags: " + compact_flags(", ".join(sol.flags), limit=6))

with live_summary_tab:
    c1, c2 = st.columns(2)
    with c1:
        force_chart_df = diameter_df.melt(
            id_vars=["diameter_m", "infeasible", "flags"],
            value_vars=["b_odd_force_N", "lift_mass_equivalent_kg"],
            var_name="quantity",
            value_name="value",
        )
        force_chart_df["quantity"] = force_chart_df["quantity"].map(
            {
                "b_odd_force_N": "B-odd force, secondary diagnostic (N)",
                "lift_mass_equivalent_kg": "Lift mass equivalent (kg)",
            }
        )
        force_chart_df = finite_line_df(
            force_chart_df, "diameter_m", "value", positive_x=True
        )
        if force_chart_df.empty:
            finite_chart_warning("How force scales with diameter")
        else:
            fig = px.line(
                force_chart_df,
                x="diameter_m",
                y="value",
                color="quantity",
                markers=True,
                title="How force scales with diameter",
                labels={
                    "diameter_m": "diameter (m)",
                    "value": "force or lift equivalent",
                },
                hover_data=["infeasible", "flags"],
            )
            add_current_vline(fig, sol.config.diameter_m)
            apply_diameter_axis(
                fig,
                diameter_exploration_max_m,
                st.session_state["use_log_diameter_axis"],
            )
            show_chart(fig)
            st.caption(
                "0.3-4 m is the prototype band; 10 m and larger cases are scaling/extrapolation only."
            )
    with c2:
        power_diameter_df = finite_line_df(
            diameter_df, "diameter_m", "total_power_W", positive_x=True, positive_y=True
        )
        if power_diameter_df.empty:
            finite_chart_warning("Power burden vs diameter")
        else:
            fig = px.line(
                power_diameter_df,
                x="diameter_m",
                y="total_power_W",
                markers=True,
                title="Power burden vs diameter",
                labels={
                    "diameter_m": "diameter (m)",
                    "total_power_W": "total power (W)",
                },
                hover_data=["infeasible", "flags"],
                log_y=True,
            )
            add_current_vline(fig, sol.config.diameter_m)
            apply_diameter_axis(
                fig,
                diameter_exploration_max_m,
                st.session_state["use_log_diameter_axis"],
            )
            show_chart(fig)
            st.caption(
                "Power curves use current pressure target and coupling assumptions."
            )

    c1, c2 = st.columns(2)
    with c1:
        B_power_df = finite_line_df(
            B_df, "B_T", "total_power_W", positive_x=True, positive_y=True
        )
        if B_power_df.empty:
            finite_chart_warning("Power sensitivity to magnetic field")
        else:
            fig = px.line(
                B_power_df,
                x="B_T",
                y="total_power_W",
                markers=True,
                title="Power sensitivity to magnetic field",
                labels={
                    "B_T": "magnetic field B (T)",
                    "total_power_W": "total power (W)",
                },
                hover_data=["infeasible", "flags"],
                log_y=True,
            )
            add_current_vline(fig, sol.config.B_T)
            show_chart(fig)
            st.caption(
                "Increasing B can reduce required current density and ohmic power for a fixed pressure target."
            )
    with c2:
        sigma_power_df = finite_line_df(
            sigma_df, "sigma_S_m", "total_power_W", positive_x=True, positive_y=True
        )
        if sigma_power_df.empty:
            finite_chart_warning("Power sensitivity to plasma conductivity")
        else:
            fig = px.line(
                sigma_power_df,
                x="sigma_S_m",
                y="total_power_W",
                markers=True,
                title="Power sensitivity to plasma conductivity",
                labels={
                    "sigma_S_m": "conductivity sigma (S/m)",
                    "total_power_W": "total power (W)",
                },
                hover_data=["infeasible", "flags"],
                log_x=True,
                log_y=True,
            )
            add_current_vline(fig, sol.config.sigma_S_m)
            show_chart(fig)
            st.caption(
                "Higher conductivity lowers ohmic power in the reduced-order model."
            )

with parameter_space_tab:
    st.markdown(
        section_header_html(
            "Decision Space Workbench",
            "Which exploratory design region best balances modeled lift, power, and diameter under current assumptions?",
        ),
        unsafe_allow_html=True,
    )
    st.caption(
        "This workbench uses the legacy/idealized reduced model. Its ranking is not authoritative and does not authorize a physical build."
    )
    parameter_ranges = parameter_variable_ranges(defaults)
    variable_range_items = tuple(sorted(parameter_ranges.items()))
    preset_mass_items = tuple(sorted(preset_dry_mass_map(prototype_scales).items()))
    active_objective = objective_metric_from_target(
        st.session_state["optimization_target"]
    )
    path_badges = [
        badge_html("Goal", label_for(st.session_state["test_goal_key"], goal)),
        badge_html("Scale", label_for(st.session_state["scale_key"], scale)),
        badge_html("Power", label_for(st.session_state["power_key"], power_arch)),
        badge_html("Plasma", label_for(st.session_state["plasma_key"], plasma)),
        badge_html("Magnetic", label_for(st.session_state["magnetic_key"], magnetic)),
        badge_html(
            "Current", label_for(st.session_state["current_key"], current_drive)
        ),
    ]
    st.markdown(
        f'<div class="mhd-badge-row" style="margin:0.35rem 0 0.65rem;">{"".join(path_badges)}</div>',
        unsafe_allow_html=True,
    )
    color_controls = st.columns([1.8, 4.2])
    color_mode = color_controls[0].radio(
        "Color mode",
        COLOR_MODES,
        key="color_mode",
        horizontal=True,
    )
    color_controls[1].caption(
        "Optimization goodness uses robust displayed-set scaling. Teal is better, amber is caution, and magenta is worse or blocked."
        if color_mode == "Optimization goodness"
        else "Raw values remain visible; lower-is-better metrics reverse the scale so teal still indicates better values."
    )

    with st.expander("Live tuning controls", expanded=False):
        live_primary = st.columns(4)
        live_primary[0].slider(
            "Diameter (m)",
            min_value=0.3,
            max_value=float(diameter_exploration_max_m),
            step=0.1,
            key="live_diameter",
            on_change=sync_state_from_live,
            args=("diameter",),
            help="0.3-4.0 m is the prototype domain; larger values require an explicit extrapolation range.",
        )
        live_primary[1].slider(
            "Magnetic field B (T)",
            min_value=float(min(defaults["B_min"], defaults["B_max"])),
            max_value=float(max(defaults["B_min"], defaults["B_max"])),
            step=slider_step(float(defaults["B_min"]), float(defaults["B_max"]), 0.01),
            key="live_B",
            on_change=sync_state_from_live,
            args=("B",),
        )
        live_primary[2].slider(
            "Conductivity σ (S/m)",
            min_value=float(min(defaults["sigma_min"], defaults["sigma_max"])),
            max_value=float(max(defaults["sigma_min"], defaults["sigma_max"])),
            step=slider_step(
                float(defaults["sigma_min"]), float(defaults["sigma_max"]), 1.0e-8
            ),
            key="live_sigma",
            on_change=sync_state_from_live,
            args=("sigma",),
        )
        live_primary[3].slider(
            "Interaction thickness δ (m)",
            min_value=float(min(defaults["delta_min"], defaults["delta_max"])),
            max_value=float(max(defaults["delta_min"], defaults["delta_max"])),
            step=slider_step(
                float(defaults["delta_min"]), float(defaults["delta_max"]), 1.0e-6
            ),
            key="live_delta",
            on_change=sync_state_from_live,
            args=("delta",),
        )
        live_secondary = st.columns(3)
        live_secondary[0].slider(
            "Coupling efficiency η",
            min_value=float(max(0.001, min(defaults["eta_min"], defaults["eta_max"]))),
            max_value=float(min(1.0, max(defaults["eta_min"], defaults["eta_max"]))),
            step=slider_step(
                float(defaults["eta_min"]), float(defaults["eta_max"]), 0.001
            ),
            key="live_eta",
            on_change=sync_state_from_live,
            args=("eta",),
        )
        live_secondary[1].number_input(
            "Pressure target (Pa)",
            min_value=0.001,
            max_value=5000.0,
            step=1.0,
            key="live_target_pressure",
            on_change=sync_state_from_live,
            args=("target_pressure",),
        )
        live_secondary[2].slider(
            "Active area fraction",
            min_value=0.05,
            max_value=1.0,
            step=0.05,
            key="live_active_fraction",
            on_change=sync_state_from_live,
            args=("active_fraction",),
        )

    with st.expander("Candidate generation", expanded=False):
        generation_primary = st.columns(4)
        method_sampling_mode = generation_primary[0].selectbox(
            "Sampling mode", METHOD_SAMPLING_MODES, key="parameter_method_sampling_mode"
        )
        numeric_sampling_mode = generation_primary[1].selectbox(
            "Numeric variation",
            PARAMETER_SAMPLING_MODES,
            key="parameter_numeric_sampling_mode",
        )
        decision_objective = generation_primary[2].selectbox(
            "Ranking objective",
            list(DECISION_OBJECTIVE_OPTIONS),
            index=0,
            format_func=lambda value: DECISION_OBJECTIVE_OPTIONS[value],
            key="decision_objective",
        )
        generation_primary[3].selectbox(
            "Mass scaling",
            MASS_SCALING_MODES,
            key="mass_scaling_mode",
            help="Area scaling is the default because fixed dry mass across prototype sizes can be misleading.",
        )
        if diameter_exploration_max_m > 4.0:
            st.caption(
                f"Large-scale candidate mass assumption: {st.session_state['mass_scaling_mode']}. "
                "Extrapolation results are not build recommendations."
            )
            if st.session_state["mass_scaling_mode"] == "Fixed current mass":
                st.warning(
                    "Fixed mass across large diameter range is likely nonphysical; use area or volume scaling for extrapolation."
                )
        decision_metric = DECISION_OBJECTIVE_METRIC[decision_objective]
        objective_used = decision_metric
        generation_secondary = st.columns(3)
        sample_count = generation_secondary[0].slider(
            "Max candidates",
            min_value=20,
            max_value=1000,
            value=300,
            step=20,
            key="parameter_sample_count",
        )
        random_seed = generation_secondary[1].number_input(
            "Random seed",
            min_value=0,
            max_value=9999,
            value=7,
            step=1,
            key="parameter_random_seed",
        )
        hide_infeasible_plots = generation_secondary[2].checkbox(
            "Hide infeasible in plots",
            value=True,
            key="parameter_hide_infeasible_plots",
        )

        selected_goal_keys = [st.session_state["test_goal_key"]]
        selected_scale_keys = [st.session_state["scale_key"]]
        selected_calculation_modes = [st.session_state["calculation_mode"]]
        selected_power_keys = [st.session_state["power_key"]]
        selected_plasma_keys = [st.session_state["plasma_key"]]
        selected_magnetic_keys = [st.session_state["magnetic_key"]]
        selected_current_keys = [st.session_state["current_key"]]

        if method_sampling_mode == "Sweep selected method families":
            method_cols_a = st.columns(3)
            selected_scale_keys = method_cols_a[0].multiselect(
                "Prototype scales",
                list(prototype_scales.keys()),
                default=[st.session_state["scale_key"]],
                format_func=lambda key: label_for(key, prototype_scales[key]),
                key="method_scale_keys",
            ) or [st.session_state["scale_key"]]
            selected_calculation_modes = method_cols_a[1].multiselect(
                "Calculation modes",
                CALCULATION_MODES,
                default=[st.session_state["calculation_mode"]],
                key="method_calculation_modes",
            ) or [st.session_state["calculation_mode"]]
            selected_power_keys = method_cols_a[2].multiselect(
                "Power architectures",
                list(power_architectures.keys()),
                default=[st.session_state["power_key"]],
                format_func=lambda key: label_for(key, power_architectures[key]),
                key="method_power_keys",
            ) or [st.session_state["power_key"]]
            method_cols_b = st.columns(3)
            selected_plasma_keys = method_cols_b[0].multiselect(
                "Plasma methods",
                list(plasma_methods.keys()),
                default=[st.session_state["plasma_key"]],
                format_func=lambda key: label_for(key, plasma_methods[key]),
                key="method_plasma_keys",
            ) or [st.session_state["plasma_key"]]
            selected_magnetic_keys = method_cols_b[1].multiselect(
                "Magnetic systems",
                list(magnetic_systems.keys()),
                default=[st.session_state["magnetic_key"]],
                format_func=lambda key: label_for(key, magnetic_systems[key]),
                key="method_magnetic_keys",
            ) or [st.session_state["magnetic_key"]]
            selected_current_keys = method_cols_b[2].multiselect(
                "Current drives",
                list(current_drives.keys()),
                default=[st.session_state["current_key"]],
                format_func=lambda key: label_for(key, current_drives[key]),
                key="method_current_keys",
            ) or [st.session_state["current_key"]]
        elif method_sampling_mode == "Broad method comparison":
            selected_scale_keys = [
                key
                for key, record in prototype_scales.items()
                if 0.3
                <= float(record.get("diameter_m", 0.0))
                <= diameter_exploration_max_m
            ]
            selected_calculation_modes = [
                "Solve required current/power for target pressure",
                "Hover-margin analysis",
            ]
            selected_power_keys = list(power_architectures.keys())
            selected_plasma_keys = list(plasma_methods.keys())
            selected_magnetic_keys = list(magnetic_systems.keys())
            selected_current_keys = list(current_drives.keys())

    with st.expander("Cost model", expanded=False):
        st.caption(
            "Ballpark comparison layer only. It reprices solver-produced candidates without changing mass, power, force, or feasibility calculations."
        )
        cost_controls = st.columns(4)
        cost_controls[0].selectbox(
            "Cost model mode",
            list(COST_MODEL_MODE_LABELS),
            format_func=lambda value: COST_MODEL_MODE_LABELS[value],
            key="cost_model_mode",
        )
        cost_controls[1].number_input(
            "Cost contingency factor",
            min_value=1.0,
            max_value=3.0,
            step=0.05,
            format="%.2f",
            key="cost_contingency_factor",
        )
        cost_controls[2].number_input(
            "Surplus / used discount factor",
            min_value=0.05,
            max_value=1.5,
            step=0.05,
            format="%.2f",
            key="cost_surplus_discount_factor",
        )
        cost_controls[3].number_input(
            "Custom fabrication multiplier",
            min_value=0.25,
            max_value=5.0,
            step=0.05,
            format="%.2f",
            key="cost_custom_fabrication_multiplier",
        )
        st.caption(
            "Editable baseline assumptions live in presets/cost_assumptions.yaml. See docs/COST_MODEL.md for scope, volatility, and confidence caveats."
        )

    method_contexts = method_config_contexts(
        selected_goal_keys,
        selected_scale_keys,
        selected_calculation_modes,
        selected_power_keys,
        selected_plasma_keys,
        selected_magnetic_keys,
        selected_current_keys,
        objective_used,
    )
    total_method_combinations = len(method_contexts)
    config_context_items = tuple(
        (config, tuple(sorted(context.items()))) for config, context in method_contexts
    )

    parameter_df = cached_method_parameter_sample(
        config_context_items,
        numeric_sampling_mode,
        int(sample_count),
        int(random_seed),
        variable_range_items,
        st.session_state["mass_scaling_mode"],
        st.session_state["entered_current_density"],
        st.session_state["entered_total_current"],
        preset_mass_items,
        objective_used,
        design_signature,
    )
    parameter_df = apply_current_cost_model(parameter_df)
    parameter_df = build_decision_space_sample(parameter_df, decision_objective)
    if authoritative_error is None:
        parameter_df = add_authoritative_columns(
            parameter_df,
            authoritative_package,
            authoritative_state,
        )
    sampled_method_combinations = int(
        parameter_df.attrs.get("sampled_method_combinations", total_method_combinations)
    )
    method_space_truncated = sampled_method_combinations < total_method_combinations
    parameter_infeasible = (
        int(parameter_df["infeasible"].sum()) if "infeasible" in parameter_df else 0
    )

    with st.expander("Candidate filters", expanded=False):
        filter_cols = st.columns(5)
        filter_scale = filter_cols[0].multiselect(
            "Filter scale",
            sorted(parameter_df["prototype_scale"].dropna().unique()),
            format_func=readable_method_label,
            key="filter_scale",
        )
        filter_power = filter_cols[1].multiselect(
            "Filter power",
            sorted(parameter_df["power_architecture"].dropna().unique()),
            format_func=readable_method_label,
            key="filter_power",
        )
        filter_plasma = filter_cols[2].multiselect(
            "Filter plasma",
            sorted(parameter_df["plasma_method"].dropna().unique()),
            format_func=readable_method_label,
            key="filter_plasma",
        )
        filter_magnetic = filter_cols[3].multiselect(
            "Filter magnetic",
            sorted(parameter_df["magnetic_system"].dropna().unique()),
            format_func=readable_method_label,
            key="filter_magnetic",
        )
        filter_current = filter_cols[4].multiselect(
            "Filter current",
            sorted(parameter_df["current_drive"].dropna().unique()),
            format_func=readable_method_label,
            key="filter_current",
        )
        numeric_filter_cols = st.columns(5)
        filter_hover = numeric_filter_cols[0].multiselect(
            "Filter hover tier",
            sorted(parameter_df["hover_tier"].dropna().unique()),
            format_func=hover_tier_label,
            key="filter_hover",
        )
        hide_infeasible_table = numeric_filter_cols[1].checkbox(
            "Hide infeasible", value=False, key="parameter_hide_infeasible_table"
        )
        max_power_filter = numeric_filter_cols[2].number_input(
            "Max power kW", min_value=0.0, value=0.0, step=10.0, key="filter_max_power"
        )
        max_diameter_filter = numeric_filter_cols[3].number_input(
            "Max diameter m",
            min_value=0.0,
            value=0.0,
            step=0.5,
            key="filter_max_diameter",
        )
        min_lift_filter = numeric_filter_cols[4].number_input(
            "Min lift kg", min_value=0.0, value=0.0, step=0.1, key="filter_min_lift"
        )
        min_lift_per_kw_filter = st.number_input(
            "Minimum lift per kW",
            min_value=0.0,
            value=0.0,
            step=0.001,
            key="filter_min_lift_per_kw",
        )
        hover_capability_cols = st.columns(3)
        require_tethered_hover = hover_capability_cols[0].checkbox(
            "Tethered hover-capable only",
            key="filter_tethered_hover_capable",
            help="Only show candidates with tethered hover margin at or above 0 kg. Positive means spare lift.",
        )
        require_untethered_hover = hover_capability_cols[1].checkbox(
            "Untethered hover-capable only",
            key="filter_untethered_hover_capable",
            help="Only show candidates with untethered hover margin at or above 0 kg, including onboard energy and power mass.",
        )
        hide_idealized_candidates = hover_capability_cols[2].checkbox(
            "Hide idealized candidates",
            key="filter_hide_idealized_candidates",
            help="Exclude candidates using ideal plasma, magnetic field, current-drive, or power assumptions. Idealized is not treated as demonstrated feasibility.",
        )

    filtered_df = filter_candidates(
        parameter_df,
        max_diameter_m=float(max_diameter_filter),
        max_power_kW=float(max_power_filter),
        min_lift_kg=float(min_lift_filter),
        min_lift_per_kW=float(min_lift_per_kw_filter),
        require_tethered_hover=bool(require_tethered_hover),
        require_untethered_hover=bool(require_untethered_hover),
        hide_idealized=bool(hide_idealized_candidates),
        hover_tiers=filter_hover,
        method_filters={
            "prototype_scale": filter_scale,
            "power_architecture": filter_power,
            "plasma_method": filter_plasma,
            "magnetic_system": filter_magnetic,
            "current_drive": filter_current,
        },
        hide_infeasible=hide_infeasible_table,
    )
    ranked_df = rank_candidates(
        filtered_df, decision_objective, include_infeasible=not hide_infeasible_table
    )

    filtered_infeasible = (
        int(filtered_df["infeasible"].sum()) if "infeasible" in filtered_df else 0
    )
    feasible_candidates = max(0, len(filtered_df) - filtered_infeasible)
    run_badges = [
        badge_html("Candidates", f"{len(filtered_df):,}"),
        badge_html(
            "Finite feasible",
            f"{feasible_candidates:,}",
            "good" if feasible_candidates else "bad",
        ),
        badge_html("Method paths", f"{sampled_method_combinations:,}"),
        badge_html("Objective", DECISION_OBJECTIVE_OPTIONS[decision_objective]),
        badge_html(
            "Color",
            "Goodness" if color_mode == "Optimization goodness" else "Raw metric",
        ),
        badge_html("Cost", COST_MODEL_MODE_LABELS[st.session_state["cost_model_mode"]]),
        badge_html("Mass scaling", st.session_state["mass_scaling_mode"]),
    ]
    if authoritative_error is None:
        run_badges.append(
            badge_html(
                "Authoritative state",
                "Legacy rows quarantined",
                "warn",
            )
        )
    else:
        run_badges.append(badge_html("Authoritative state", "Unavailable", "bad"))
    active_hover_filters = []
    if require_tethered_hover:
        active_hover_filters.append("Tethered capable")
    if require_untethered_hover:
        active_hover_filters.append("Untethered capable")
    if active_hover_filters:
        run_badges.append(
            badge_html("Hover filter", " + ".join(active_hover_filters), "good")
        )
    if hide_idealized_candidates:
        run_badges.append(badge_html("Assumptions", "Idealized hidden", "good"))
    st.markdown(
        f'<div class="mhd-badge-row" style="margin:0.45rem 0 0.65rem;">{"".join(run_badges)}</div>',
        unsafe_allow_html=True,
    )
    if active_hover_filters and hide_idealized_candidates and filtered_df.empty:
        st.warning(
            "No candidates meet both the selected hover-capability and non-idealized assumption filters."
        )
    elif active_hover_filters and filtered_df.empty:
        st.warning(
            "No candidates can hover under the selected hover-capability filter and current assumptions."
        )
    elif hide_idealized_candidates and filtered_df.empty:
        st.warning(
            "No non-idealized candidates remain under the current assumptions and filters."
        )
    if method_space_truncated or parameter_infeasible:
        with st.expander("Candidate run details", expanded=False):
            if method_space_truncated:
                st.warning(
                    f"Selected method space is large; sampled {sampled_method_combinations} of "
                    f"{total_method_combinations} possible method combinations."
                )
            if parameter_infeasible:
                st.warning(
                    f"{parameter_infeasible} parameter-space candidates hit guardrails or infeasible states and were retained with flags."
                )

    cost_objective_selected = decision_metric in {
        "estimated_build_cost_usd",
        "cost_per_lift_kg",
        "lift_kg_per_1000_usd",
        "lift_kw_cost_score",
        "balanced_first_build_score",
    }
    if st.session_state["cost_model_mode"] == "disabled" and cost_objective_selected:
        st.warning(
            "The selected ranking objective requires the cost model. Choose a cost mode or select a non-cost objective."
        )

    best_summary = summarize_best_candidate(filtered_df, decision_objective)
    selected_options = selected_candidate_options(ranked_df)
    selected_design_id = None
    selected_candidate: dict[str, Any] = {}
    selected_row = pd.DataFrame()
    canonical_reference: AuthoritativeCandidateEvaluation | None = None
    if selected_options:
        selection_labels = selected_candidate_labels(ranked_df)
        if st.session_state.get("selected_decision_candidate") not in selected_options:
            st.session_state["selected_decision_candidate"] = selected_options[0]
        selected_design_id = st.selectbox(
            "Selected candidate",
            selected_options,
            format_func=lambda value: selection_labels.get(value, value),
            key="selected_decision_candidate",
        )
        selected_candidate = find_candidate_by_design_id(ranked_df, selected_design_id)
        selected_row = (
            pd.DataFrame([selected_candidate]) if selected_candidate else pd.DataFrame()
        )

    parameter_plot_df = ranked_df.copy()
    if "design_id" in parameter_plot_df:
        parameter_plot_df["selected_candidate"] = parameter_plot_df["design_id"].astype(
            str
        ) == str(selected_design_id)
    if hide_infeasible_plots:
        parameter_plot_df = parameter_plot_df[~parameter_plot_df["infeasible"]]

    st.caption(color_semantics_note(decision_metric, color_mode))
    if not has_finite_xy(
        parameter_plot_df, "total_power_kW", "lift_mass_equivalent_kg", positive_x=True
    ):
        st.info(
            "No finite feasible candidate points are available for the prototype design map under the current filters."
        )
    else:
        fig = decision_pareto_figure(
            parameter_plot_df,
            decision_metric,
            selected_design_id=selected_design_id,
            color_mode=color_mode,
        )
        show_chart(fig, height=690)

    st.markdown(
        recommendation_card_html(
            best_summary, DECISION_OBJECTIVE_OPTIONS[decision_objective]
        ),
        unsafe_allow_html=True,
    )
    if best_summary:
        st.caption(
            best_summary.get(
                "reason",
                "Selected objective ranked this candidate highest under the active filters.",
            )
        )
    else:
        st.caption(
            "No finite candidate is available for the current method filters and objective."
        )

    if selected_candidate:
        st.markdown(
            selected_candidate_recipe_html(selected_candidate), unsafe_allow_html=True
        )
        selected_authority_badges = [
            badge_html(
                "Authoritative state",
                readable_authoritative_label(
                    selected_candidate.get("authoritative_candidate_state")
                ),
                "warn",
            ),
            badge_html(
                "Evidence tier",
                readable_authoritative_label(
                    selected_candidate.get("authoritative_evidence_tier")
                ),
            ),
            badge_html(
                "Provisional checkout",
                readable_authoritative_label(
                    selected_candidate.get("authoritative_checkout_status")
                ),
                "warn",
            ),
            badge_html("Physical build", "Locked / not authorized", "bad"),
        ]
        st.markdown(
            "**Authoritative interpretation of selected row**",
        )
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0.25rem 0 0.45rem;">{"".join(selected_authority_badges)}</div>',
            unsafe_allow_html=True,
        )
        selected_authority_cols = st.columns(2)
        selected_authority_cols[0].markdown(
            "**Reason codes**  \n"
            + readable_authoritative_list(
                selected_candidate.get("authoritative_reason_codes"), limit=8
            )
        )
        selected_authority_cols[1].markdown(
            "**Unresolved fields**  \n"
            + readable_authoritative_list(
                selected_candidate.get("authoritative_unresolved_fields"), limit=8
            )
        )
        selected_unresolved = authoritative_items(
            selected_candidate.get("authoritative_unresolved_fields")
        )
        selected_pilot_needs = (
            authoritative_pilot.measurements_for_unresolved_fields(selected_unresolved)
            if authoritative_pilot is not None
            else ()
        )
        if selected_pilot_needs:
            st.markdown("**Pilot inputs needed for this selected row**")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Measurement group": readable_authoritative_label(
                                item.measurement_group
                            ),
                            "Quantity": item.quantity,
                            "Decision use": item.decision_use,
                        }
                        for item in selected_pilot_needs
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
        else:
            st.info(
                "This legacy row lacks enough canonical lineage for a direct pilot-input mapping. Use the nearby canonical v3 reference below."
            )

        canonical_reference = nearest_authoritative_reference(
            authoritative_evaluations,
            selected_candidate.get("pressure_Pa"),
            selected_candidate.get("active_area_m2"),
        )
        if canonical_reference is not None:
            with st.expander(
                "Nearby canonical v3 diagnostic reference",
                expanded=True,
            ):
                st.caption(
                    "Nearest by target pressure and force area. This is a separate canonical boundary case, not an upgrade of the selected legacy recipe."
                )
                reference_badges = [
                    badge_html("Case", canonical_reference.candidate_id),
                    badge_html(
                        "Candidate state",
                        readable_authoritative_label(
                            canonical_reference.candidate_state
                        ),
                        "warn",
                    ),
                    badge_html(
                        "Evidence tier",
                        readable_authoritative_label(canonical_reference.evidence_tier),
                    ),
                    badge_html(
                        "Checkout",
                        readable_authoritative_label(
                            canonical_reference.checkout_status
                        ),
                        "good"
                        if canonical_reference.checkout_status
                        == "at_provisional_20_pa_checkout"
                        else "warn",
                    ),
                    badge_html("Physical build", "Locked / not authorized", "bad"),
                ]
                st.markdown(
                    f'<div class="mhd-badge-row" style="margin:0.15rem 0 0.55rem;">{"".join(reference_badges)}</div>',
                    unsafe_allow_html=True,
                )
                reference_cols = st.columns(2)
                reference_cols[0].markdown(
                    "**Force geometry**  \n"
                    f"Force area: {format_unit(canonical_reference.force_area_m2, 'm2')}  \n"
                    f"Interaction thickness: {format_unit(canonical_reference.interaction_thickness_m, 'm')}"
                )
                reference_cols[1].markdown(
                    "**Current geometry**  \n"
                    f"Current area: {format_unit(canonical_reference.current_area_m2, 'm2')}  \n"
                    f"Current path: {format_unit(canonical_reference.current_path_length_m, 'm')}"
                )
                st.markdown("**Canonical burden ranges**")
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Quantity": "Required current density",
                                "Lower-to-higher burden range": format_authoritative_range(
                                    canonical_reference.lower_burden.current_density_A_m2,
                                    canonical_reference.higher_burden.current_density_A_m2,
                                    "A/m2",
                                ),
                            },
                            {
                                "Quantity": "Bulk peak power",
                                "Lower-to-higher burden range": format_authoritative_range(
                                    canonical_reference.lower_burden.bulk_peak_power_W,
                                    canonical_reference.higher_burden.bulk_peak_power_W,
                                    "W",
                                ),
                            },
                            {
                                "Quantity": "Terminal peak power",
                                "Lower-to-higher burden range": format_authoritative_range(
                                    canonical_reference.lower_burden.terminal_peak_power_W,
                                    canonical_reference.higher_burden.terminal_peak_power_W,
                                    "W",
                                ),
                            },
                            {
                                "Quantity": "System peak power",
                                "Lower-to-higher burden range": format_authoritative_range(
                                    canonical_reference.lower_burden.system_peak_power_W,
                                    canonical_reference.higher_burden.system_peak_power_W,
                                    "W",
                                ),
                            },
                            {
                                "Quantity": "Average power",
                                "Lower-to-higher burden range": format_authoritative_range(
                                    canonical_reference.lower_burden.average_power_W,
                                    canonical_reference.higher_burden.average_power_W,
                                    "W",
                                ),
                            },
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )
                reference_reason_cols = st.columns(2)
                reference_reason_cols[0].markdown(
                    "**Reason codes**  \n"
                    + readable_authoritative_list(
                        canonical_reference.reason_codes, limit=8
                    )
                )
                reference_reason_cols[1].markdown(
                    "**Unresolved fields**  \n"
                    + readable_authoritative_list(
                        canonical_reference.unresolved_fields, limit=8
                    )
                )
                reference_pilot_needs = (
                    authoritative_pilot.measurements_for_unresolved_fields(
                        canonical_reference.unresolved_fields
                    )
                )
                if reference_pilot_needs:
                    st.markdown("**Pilot measurements needed to reduce uncertainty**")
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {
                                    "Measurement group": readable_authoritative_label(
                                        item.measurement_group
                                    ),
                                    "Quantity": item.quantity,
                                    "Decision use": item.decision_use,
                                }
                                for item in reference_pilot_needs
                            ]
                        ),
                        width="stretch",
                        hide_index=True,
                    )
        selected_cost_badges = [
            badge_html(
                "Selected cost",
                format_cost_usd(selected_candidate.get("estimated_build_cost_usd")),
            ),
            badge_html(
                "ROM range",
                f"{format_cost_usd(selected_candidate.get('cost_low_usd'))} - {format_cost_usd(selected_candidate.get('cost_high_usd'))}",
            ),
            badge_html(
                "Cost confidence",
                readable_method_label(selected_candidate.get("cost_confidence")),
                "warn",
            ),
            badge_html(
                "Lift / $1k",
                format_unit(
                    selected_candidate.get("lift_kg_per_1000_usd"), "kg/$1k", 4
                ),
            ),
        ]
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0.35rem 0 0.5rem;">{"".join(selected_cost_badges)}</div>',
            unsafe_allow_html=True,
        )
        if not bool(selected_candidate.get("current_selected", False)):
            st.warning("Selected candidate differs from live slider design.")
        st.caption(
            "Inspection only; live sliders are unchanged. Loading a sampled method path is deferred to avoid widget-state regressions."
        )
        recipe_payload = candidate_recipe_payload(selected_candidate)
        recipe_downloads = st.columns([1, 1, 3])
        recipe_downloads[0].download_button(
            "Download recipe JSON",
            data=candidate_recipe_json(selected_candidate).encode("utf-8"),
            file_name=f"mhd_recipe_{selected_design_id}.json",
            mime="application/json",
            key="download_selected_recipe_json",
        )
        recipe_downloads[1].download_button(
            "Download recipe CSV",
            data=pd.DataFrame([recipe_payload]).to_csv(index=False).encode("utf-8"),
            file_name=f"mhd_recipe_{selected_design_id}.csv",
            mime="text/csv",
            key="download_selected_recipe_csv",
        )

    st.markdown("**Legacy exploratory build-cost trade view**")
    st.caption(
        "Cost estimates reprice legacy reduced-model candidates. They are rough-order comparisons, not authoritative feasibility or procurement guidance."
    )
    if st.session_state["cost_model_mode"] == "disabled":
        st.info(
            "Cost charts are disabled. Candidate physics and feasibility results remain available."
        )
    else:
        cost_chart_columns = st.columns(2)
        for column, y_metric in zip(
            cost_chart_columns,
            ["lift_mass_equivalent_kg", "lift_kg_per_kW"],
            strict=True,
        ):
            with column:
                if not has_finite_xy(
                    parameter_plot_df,
                    "estimated_build_cost_usd",
                    y_metric,
                    positive_x=True,
                ):
                    finite_chart_warning(
                        f"{metric_title(y_metric)} vs estimated build cost"
                    )
                else:
                    show_chart(
                        candidate_cost_scatter_figure(
                            parameter_plot_df, y_metric, selected_design_id
                        ),
                        height=480,
                    )
        if selected_candidate:
            with st.expander("Selected candidate cost breakdown", expanded=False):
                breakdown_df = cost_breakdown_rows(selected_candidate)
                breakdown_df = breakdown_df[breakdown_df["cost_usd"] > 0]
                if breakdown_df.empty:
                    st.caption(
                        "No finite component costs are available for the selected candidate."
                    )
                else:
                    breakdown_fig = px.bar(
                        breakdown_df.sort_values("cost_usd"),
                        x="cost_usd",
                        y="component",
                        orientation="h",
                        labels={
                            "cost_usd": "Estimated cost (USD)",
                            "component": "Component",
                        },
                        title="Selected candidate rough cost basis",
                    )
                    breakdown_fig.update_xaxes(tickprefix="$", separatethousands=True)
                    show_chart(breakdown_fig, height=430)
                    st.caption(
                        f"Basis flags: {selected_candidate.get('cost_basis_flags') or 'none'}"
                    )

    method_path_df = parameter_plot_df.dropna(
        subset=[
            "plasma_method",
            "magnetic_system",
            "current_drive",
            "power_architecture",
            "prototype_scale",
            "hover_tier",
        ]
    ).copy()
    if method_path_df.empty:
        st.info(
            "No rows are available for the method-path visualization under the current filters."
        )
    else:
        for column in [
            "plasma_method",
            "magnetic_system",
            "current_drive",
            "power_architecture",
            "prototype_scale",
            "hover_tier",
        ]:
            method_path_df[f"{column}_display"] = method_path_df[column].map(
                hover_tier_label if column == "hover_tier" else readable_method_label
            )
        method_path_df = apply_metric_color_mode(
            method_path_df, decision_metric, color_mode, target_column="_path_color"
        )
        path_color = pd.to_numeric(method_path_df["_path_color"], errors="coerce")
        finite_path_color = path_color.dropna()
        path_color = path_color.fillna(
            float(finite_path_color.median()) if not finite_path_color.empty else 0.0
        )
        fig = go.Figure(
            data=[
                go.Parcats(
                    dimensions=[
                        {
                            "label": "Plasma",
                            "values": method_path_df["plasma_method_display"],
                        },
                        {
                            "label": "Magnetic",
                            "values": method_path_df["magnetic_system_display"],
                        },
                        {
                            "label": "Current drive",
                            "values": method_path_df["current_drive_display"],
                        },
                        {
                            "label": "Power",
                            "values": method_path_df["power_architecture_display"],
                        },
                        {
                            "label": "Prototype",
                            "values": method_path_df["prototype_scale_display"],
                        },
                        {
                            "label": "Hover tier",
                            "values": method_path_df["hover_tier_display"],
                        },
                    ],
                    line={
                        "color": path_color,
                        "colorscale": metric_colorscale(decision_metric, color_mode),
                        "showscale": True,
                        "colorbar": {
                            "title": optimization_colorbar_title(
                                decision_metric, color_mode
                            )
                        },
                    },
                    hoveron="color",
                    hovertemplate=(
                        f"{optimization_colorbar_title(decision_metric, color_mode)}: %{{color:.4g}}"
                        "<extra>Method path</extra>"
                    ),
                )
            ]
        )
        fig.update_layout(title="Method path to outcome", height=520)
        show_chart(fig, height=560)

    st.markdown("**Parallel coordinates: numeric design pattern**")
    st.caption(
        "Each line is a candidate design. Good candidates have high lift/kW, low power, and high hover margin."
    )
    st.caption(
        "Categorical method choices stay in Method path to outcome; this chart compares numeric design variables only."
    )

    with st.expander("Parallel coordinate controls", expanded=False):
        parallel_primary = st.columns(4)
        parallel_data_source = parallel_primary[0].selectbox(
            "Parallel coordinates data source",
            PARALLEL_DATA_SOURCES,
            key="parallel_data_source",
        )
        parallel_top_n = parallel_primary[1].slider(
            "Show top N candidates",
            min_value=10,
            max_value=200,
            step=10,
            key="parallel_top_n",
        )
        parallel_rank_choice = parallel_primary[2].selectbox(
            "Parallel rank metric",
            list(PARALLEL_RANK_OPTIONS),
            format_func=lambda value: PARALLEL_RANK_OPTIONS[value],
            key="parallel_rank_metric",
        )
        parallel_color_mode = parallel_primary[3].selectbox(
            "Parallel color metric",
            list(PARALLEL_COLOR_OPTIONS),
            format_func=lambda value: PARALLEL_COLOR_OPTIONS[value],
            key="parallel_color_mode",
        )
        parallel_secondary = st.columns(3)
        parallel_hide_infeasible = parallel_secondary[0].checkbox(
            "Hide infeasible",
            key="parallel_hide_infeasible",
        )
        parallel_show_constants = parallel_secondary[1].checkbox(
            "Show constant dimensions",
            key="parallel_show_constant_dimensions",
        )
        parallel_use_logs = parallel_secondary[2].checkbox(
            "Use log-scaled dimensions for large-range variables",
            key="parallel_use_log_dimensions",
        )

    family_source_df = parameter_df.copy()
    family_filters = {
        "prototype_scale": st.session_state["scale_key"],
        "power_architecture": st.session_state["power_key"],
        "plasma_method": st.session_state["plasma_key"],
        "magnetic_system": st.session_state["magnetic_key"],
        "current_drive": st.session_state["current_key"],
    }
    for column, value in family_filters.items():
        if column in family_source_df:
            family_source_df = family_source_df[
                family_source_df[column].astype(str) == str(value)
            ]

    if parallel_data_source == "Broad numeric sample":
        parallel_source_df = cached_parameter_sample(
            cfg,
            "random multivariable sample",
            180,
            int(random_seed),
            variable_range_items,
            st.session_state["mass_scaling_mode"],
            st.session_state["calculation_mode"],
            st.session_state["entered_current_density"],
            st.session_state["entered_total_current"],
            preset_mass_items,
            design_signature,
        )
        parallel_source_df = apply_current_cost_model(parallel_source_df)
        parallel_source_df = build_decision_space_sample(
            parallel_source_df, decision_objective
        )
    elif parallel_data_source == "Top ranked candidates":
        parallel_source_df = ranked_df
    elif parallel_data_source == "Feasible candidates only":
        parallel_source_df = ranked_df[~ranked_df.get("infeasible", False)].copy()
    elif parallel_data_source == "Current method family sample":
        parallel_source_df = family_source_df
    else:
        parallel_source_df = parameter_plot_df

    parallel_rank_metric = (
        decision_metric
        if parallel_rank_choice == "selected_objective"
        else parallel_rank_choice
    )
    parallel_data = prepare_parallel_coordinates_data(
        parallel_source_df,
        PARALLEL_DEFAULT_DIMENSIONS,
        rank_metric=parallel_rank_metric,
        top_n=int(parallel_top_n),
        hide_infeasible=bool(parallel_hide_infeasible),
        show_constant_dimensions=bool(parallel_show_constants),
        use_log_dimensions=bool(parallel_use_logs),
    )
    parallel_df = parallel_data.dataframe

    parallel_badges = [
        badge_html("Source", parallel_data_source),
        badge_html("Displayed", f"{len(parallel_df):,}"),
        badge_html("Dimensions", f"{len(parallel_data.dimensions):,}"),
        badge_html("Rank", PARALLEL_RANK_OPTIONS[parallel_rank_choice]),
    ]
    if parallel_data.hidden_constants:
        hidden_labels = ", ".join(
            parallel_dimension_label(column).split(" (")[0]
            for column in parallel_data.hidden_constants
        )
        parallel_badges.append(badge_html("Hidden constants", hidden_labels, "warn"))
    if parallel_data.transformed_dimensions:
        log_labels = ", ".join(
            parallel_dimension_label(column)
            for column in parallel_data.transformed_dimensions
        )
        parallel_badges.append(badge_html("Log dimensions", log_labels))
    st.markdown(
        f'<div class="mhd-badge-row" style="margin:0.35rem 0 0.65rem;">{"".join(parallel_badges)}</div>',
        unsafe_allow_html=True,
    )

    if not parallel_data.has_enough_dimensions:
        st.info(
            "Parallel coordinates are not useful for this selection because most variables are fixed. "
            "Switch to Broad numeric sample or enable Show constant dimensions."
        )
    else:
        if parallel_color_mode in {"hover_tier", "feasibility_label"}:
            color_source = parallel_df[parallel_color_mode]
            if parallel_color_mode == "hover_tier":
                color_source = color_source.map(hover_tier_label)
            color_values, tickvals, ticktext = encode_categories(color_source)
            colorbar = {
                "title": {"text": PARALLEL_COLOR_OPTIONS[parallel_color_mode]},
                "tickvals": tickvals,
                "ticktext": ticktext,
            }
        else:
            parallel_color_df = apply_metric_color_mode(
                parallel_df,
                parallel_color_mode,
                color_mode,
                target_column="_parallel_color",
            )
            numeric_color = pd.to_numeric(
                parallel_color_df["_parallel_color"], errors="coerce"
            )
            finite_color = numeric_color.dropna()
            color_values = numeric_color.fillna(
                float(finite_color.median()) if not finite_color.empty else 0.0
            )
            colorbar = {
                "title": {
                    "text": optimization_colorbar_title(parallel_color_mode, color_mode)
                }
            }
        fig = go.Figure(
            data=[
                go.Parcoords(
                    dimensions=[
                        {
                            "label": parallel_dimension_label(column),
                            "values": parallel_df[column],
                        }
                        for column in parallel_data.dimensions
                    ],
                    line={
                        "color": color_values,
                        "colorscale": (
                            "Viridis"
                            if parallel_color_mode
                            in {"hover_tier", "feasibility_label"}
                            else metric_colorscale(parallel_color_mode, color_mode)
                        ),
                        "showscale": True,
                        "colorbar": colorbar,
                    },
                    labelangle=-18,
                    labelfont={"size": 12, "color": "#e5edf7"},
                    tickfont={"size": 10, "color": "#cbd5e1"},
                    rangefont={"size": 9, "color": "#94a3b8"},
                )
            ]
        )
        fig.update_layout(
            title={"text": ""},
            margin={"l": 46, "r": 96, "t": 34, "b": 54},
            font={"size": 11},
        )
        show_chart(fig, height=640)
        if parallel_color_mode not in {"hover_tier", "feasibility_label"}:
            st.caption(color_semantics_note(parallel_color_mode, color_mode))

    if not parallel_df.empty:
        st.markdown("**Displayed candidate rows**")
        parallel_table_columns = [
            "rank",
            "diameter_m",
            "B_T",
            "sigma_S_m",
            "delta_m",
            "eta",
            "lift_mass_equivalent_kg",
            "total_power_kW",
            "lift_kg_per_kW",
            "estimated_build_cost_usd",
            "lift_kg_per_1000_usd",
            "hover_tier",
            "bottleneck",
        ]
        parallel_table = (
            parallel_df[
                [column for column in parallel_table_columns if column in parallel_df]
            ]
            .head(20)
            .copy()
        )
        if "hover_tier" in parallel_table:
            parallel_table["hover_tier"] = parallel_table["hover_tier"].map(
                hover_tier_label
            )
        if "bottleneck" in parallel_table:
            parallel_table["bottleneck"] = parallel_table["bottleneck"].map(
                hover_tier_label
            )
        parallel_table = parallel_table.rename(
            columns={
                "rank": "Rank",
                "diameter_m": "Diameter (m)",
                "B_T": "B field (T)",
                "sigma_S_m": "Conductivity σ (S/m)",
                "delta_m": "Thickness δ (m)",
                "eta": "Coupling η",
                "lift_mass_equivalent_kg": "Lift eq. (kg)",
                "total_power_kW": "Power (kW)",
                "lift_kg_per_kW": "Lift/kW (kg/kW)",
                "estimated_build_cost_usd": "Estimated cost (USD)",
                "lift_kg_per_1000_usd": "Lift/$1k (kg/$1k)",
                "hover_tier": "Hover tier",
                "bottleneck": "Bottleneck",
            }
        )
        st.dataframe(parallel_table, width="stretch", hide_index=True, height=280)
        if len(parallel_df) > len(parallel_table):
            st.caption(
                f"Showing the first {len(parallel_table):,} of {len(parallel_df):,} displayed candidates."
            )

    st.markdown("**Pairwise relationship view**")
    st.caption(
        "Scan numeric interdependence among the candidate variables without changing the underlying solver sample."
    )
    scatter_defaults = [
        "diameter_m",
        "B_T",
        "sigma_S_m",
        "delta_m",
        "total_power_kW",
        "lift_kg_per_kW",
    ]
    scatter_variables = st.multiselect(
        "Scatter matrix variables",
        SCATTER_MATRIX_VARIABLES,
        default=scatter_defaults,
        format_func=metric_title,
        key="decision_scatter_matrix_variables",
    )
    if len(scatter_variables) > 6:
        st.warning(
            "Showing the first six selected variables to keep the scatter matrix readable."
        )
        scatter_variables = scatter_variables[:6]
    scatter_color = st.selectbox(
        "Scatter matrix color",
        [
            "lift_kg_per_kW",
            "total_power_kW",
            "tethered_hover_margin_kg",
            "estimated_build_cost_usd",
            "lift_kg_per_1000_usd",
            "hover_tier",
        ],
        format_func=metric_title,
        key="decision_scatter_matrix_color",
    )
    scatter_source_df = ranked_df.head(220)
    scatter_matrix_df = build_scatter_matrix_data(
        scatter_source_df, scatter_variables, color_column=scatter_color
    )
    if scatter_matrix_df.empty:
        st.info(
            "No finite rows are available for the pairwise relationship view under the current filters."
        )
    else:
        scatter_plot_variables = list(scatter_variables)
        if (
            "diameter_m" in scatter_plot_variables
            and diameter_exploration_max_m > 10.0
            and st.session_state["use_log_diameter_axis"]
        ):
            scatter_matrix_df["log_diameter_m"] = pd.to_numeric(
                scatter_matrix_df["diameter_m"], errors="coerce"
            ).map(
                lambda value: (
                    math.log10(value)
                    if math.isfinite(value) and value > 0
                    else float("nan")
                )
            )
            scatter_plot_variables = [
                "log_diameter_m" if variable == "diameter_m" else variable
                for variable in scatter_plot_variables
            ]
        scatter_color_column = scatter_color
        scatter_hover_columns = [
            column
            for column in [
                "design_id",
                "diameter_m",
                "scale_class_label",
                "hover_tier",
                "flags",
            ]
            if column in scatter_matrix_df
        ]
        scatter_scale = None
        if scatter_color != "hover_tier":
            scatter_matrix_df = apply_metric_color_mode(
                scatter_matrix_df,
                scatter_color,
                color_mode,
                target_column="_scatter_color",
            )
            scatter_color_column = "_scatter_color"
            scatter_hover_columns = [
                column
                for column in [
                    "_metric_raw",
                    "_metric_goodness",
                    "design_id",
                    "hover_tier",
                    "flags",
                ]
                if column in scatter_matrix_df
            ]
            scatter_scale = metric_colorscale(scatter_color, color_mode)
        fig = px.scatter_matrix(
            scatter_matrix_df,
            dimensions=[
                column
                for column in scatter_plot_variables
                if column in scatter_matrix_df
            ],
            color=scatter_color_column
            if scatter_color_column in scatter_matrix_df
            else None,
            title="Pairwise relationships across ranked candidate designs",
            labels={
                **{
                    column: PARALLEL_LABELS.get(column, metric_title(column))
                    for column in scatter_plot_variables
                },
                "_metric_raw": f"Raw {metric_title(scatter_color)}",
                "_metric_goodness": "Optimization goodness",
                "_scatter_color": optimization_colorbar_title(
                    scatter_color, color_mode
                ),
            },
            hover_data=scatter_hover_columns,
            color_continuous_scale=scatter_scale,
        )
        if scatter_color != "hover_tier":
            fig.update_layout(
                coloraxis_colorbar={
                    "title": optimization_colorbar_title(scatter_color, color_mode)
                }
            )
        fig.update_traces(diagonal_visible=False, marker={"size": 5, "opacity": 0.66})
        fig.update_xaxes(title_font={"size": 10}, tickfont={"size": 9})
        fig.update_yaxes(title_font={"size": 10}, tickfont={"size": 9})
        show_chart(fig, height=720)
        if scatter_color != "hover_tier":
            st.caption(color_semantics_note(scatter_color, color_mode))

    st.markdown("**Heatmap Workbench**")
    st.caption(
        "Inspect local design slices, compare a third variable in facets, and trace every cell back to the current solver assumptions."
    )

    heatmap_bar = st.columns([2.4, 1.45, 1])
    selected_heatmap_view = heatmap_bar[0].selectbox(
        "Heatmap view preset",
        HEATMAP_VIEW_OPTIONS,
        key="parameter_heatmap_view_preset",
        on_change=apply_selected_heatmap_view,
    )
    heatmap_mode = (
        str(heatmap_view_preset(selected_heatmap_view).get("mode", "numeric"))
        if selected_heatmap_view != "Custom"
        else "numeric"
    )
    include_10m_reference = heatmap_bar[1].checkbox(
        "Include 10 m scaling reference",
        key="parameter_heatmap_include_10m_reference",
        disabled=heatmap_mode == "method_matrix",
    )
    heatmap_bar[2].button(
        "Run / refresh",
        key="parameter_heatmap_refresh",
        type="primary",
        width="stretch",
        on_click=request_heatmap_refresh,
    )

    with st.expander("Heatmap controls", expanded=False):
        primary_controls = st.columns(4)
        x_variable = primary_controls[0].selectbox(
            "Heatmap x variable",
            HEATMAP_VARIABLE_OPTIONS,
            format_func=metric_title,
            key="parameter_heatmap_x",
            on_change=mark_heatmap_view_custom,
            disabled=heatmap_mode == "method_matrix",
        )
        y_variable = primary_controls[1].selectbox(
            "Heatmap y variable",
            HEATMAP_VARIABLE_OPTIONS,
            format_func=metric_title,
            key="parameter_heatmap_y",
            on_change=mark_heatmap_view_custom,
            disabled=heatmap_mode == "method_matrix",
        )
        color_metric = primary_controls[2].selectbox(
            "Heatmap color metric",
            PARAMETER_COLOR_METRICS,
            format_func=metric_title,
            key="parameter_heatmap_metric",
            on_change=mark_heatmap_view_custom,
            disabled=heatmap_mode == "method_matrix",
        )
        contour_choice = primary_controls[3].selectbox(
            "Contour metric",
            ["None"] + PARAMETER_COLOR_METRICS,
            format_func=lambda value: (
                "None" if value == "None" else metric_title(value)
            ),
            key="parameter_heatmap_contour_metric",
            on_change=mark_heatmap_view_custom,
            disabled=heatmap_mode == "method_matrix",
        )
        secondary_controls = st.columns(4)
        facet_variable = secondary_controls[0].selectbox(
            "Facet by",
            HEATMAP_FACET_OPTIONS,
            format_func=lambda value: (
                "None" if value == "None" else metric_title(value)
            ),
            key="parameter_heatmap_facet",
            on_change=mark_heatmap_view_custom,
            disabled=heatmap_mode == "method_matrix",
        )
        heatmap_grid_size = secondary_controls[1].selectbox(
            "Grid resolution",
            [15, 25, 40, 60],
            format_func=lambda value: {
                15: "15 fast",
                25: "25 standard",
                40: "40 detailed",
                60: "60 high detail",
            }[value],
            key="parameter_heatmap_grid_resolution",
        )
        show_cell_labels_requested = secondary_controls[2].checkbox(
            "Show cell values (15 only)",
            key="parameter_heatmap_cell_labels",
            disabled=int(heatmap_grid_size) > 15 or heatmap_mode == "method_matrix",
        )
        show_infeasible_cells = secondary_controls[3].checkbox(
            "Keep infeasible cells as gaps",
            key="parameter_heatmap_show_infeasible",
            disabled=heatmap_mode == "method_matrix",
        )
        marker_controls = st.columns(4)
        show_current_marker = marker_controls[0].checkbox(
            "Current marker",
            key="parameter_heatmap_current_marker",
            disabled=heatmap_mode == "method_matrix",
        )
        show_best_marker = marker_controls[1].checkbox(
            "Best / lowest-power markers",
            key="parameter_heatmap_best_marker",
            disabled=heatmap_mode == "method_matrix",
        )
        log_heatmap_axes = marker_controls[2].checkbox(
            "Log B / sigma axes",
            key="parameter_heatmap_log_axes",
            on_change=mark_heatmap_view_custom,
            disabled=heatmap_mode == "method_matrix",
        )
        authoritative_heatmap_only = marker_controls[3].checkbox(
            "Authoritative rank-eligible cells only",
            key="parameter_heatmap_authoritative_only",
            help="Legacy heatmap cells are sensitivity-only and are hidden when this fail-closed filter is active.",
            disabled=heatmap_mode == "method_matrix" or authoritative_error is not None,
        )

    contour_metric = None if contour_choice == "None" else contour_choice
    diameter_log_active = bool(
        st.session_state["use_log_diameter_axis"]
        and diameter_exploration_max_m > 10.0
        and "diameter_m" in {x_variable, y_variable}
    )
    log_variables = tuple(
        variable
        for variable in (x_variable, y_variable)
        if (log_heatmap_axes and variable in {"B_T", "sigma_S_m"})
        or (diameter_log_active and variable == "diameter_m")
    )
    refresh_nonce = int(st.session_state["parameter_heatmap_refresh_nonce"])
    show_cell_labels = should_show_heatmap_cell_labels(
        show_cell_labels_requested, int(heatmap_grid_size)
    )
    facet_grid_size = min(int(heatmap_grid_size), 15)

    parameter_heatmap_df = pd.DataFrame()
    facet_df = pd.DataFrame()
    facet_labels: list[str] = []
    heatmap_summary = summarize_infeasible_cells(parameter_heatmap_df)
    facet_summary = summarize_infeasible_cells(facet_df)
    plasma_matrix = build_method_matrix(
        parameter_plot_df, "plasma_method", "magnetic_system", "lift_kg_per_kW"
    )
    matrix_fig = method_matrix_figure(plasma_matrix, color_mode=color_mode)

    if heatmap_mode == "method_matrix":
        matrix_infeasible = (
            int(ranked_df["infeasible"].sum()) if "infeasible" in ranked_df else 0
        )
        matrix_badges = [
            badge_html("Matrix cells", f"{len(plasma_matrix):,}"),
            badge_html("Candidate rows", f"{len(parameter_plot_df):,}"),
            badge_html(
                "Infeasible",
                f"{matrix_infeasible:,}",
                "warn" if matrix_infeasible else "good",
            ),
            badge_html("Run", f"candidate cache / refresh {refresh_nonce}"),
            badge_html("Mass scaling", st.session_state["mass_scaling_mode"]),
            badge_html("Authority", "Legacy / sensitivity only", "warn"),
        ]
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0.4rem 0 0.7rem;">{"".join(matrix_badges)}</div>',
            unsafe_allow_html=True,
        )
        if matrix_fig is None:
            st.info(
                "No finite plasma-by-magnet cells are available under the current candidate filters."
            )
        else:
            show_chart(
                matrix_fig, height=560, margin={"l": 86, "r": 112, "t": 58, "b": 72}
            )
            st.caption(color_semantics_note("lift_kg_per_kW", color_mode))
    else:
        parameter_heatmap_df = cached_heatmap_workbench_grid(
            cfg,
            x_variable,
            y_variable,
            color_metric,
            contour_metric,
            int(heatmap_grid_size),
            variable_range_items,
            st.session_state["mass_scaling_mode"],
            st.session_state["calculation_mode"],
            st.session_state["entered_current_density"],
            st.session_state["entered_total_current"],
            preset_mass_items,
            log_variables,
            refresh_nonce,
            design_signature,
        )
        parameter_heatmap_df = apply_current_cost_model(parameter_heatmap_df)
        if color_metric in parameter_heatmap_df:
            parameter_heatmap_df["color_value"] = parameter_heatmap_df[color_metric]
        if contour_metric and contour_metric in parameter_heatmap_df:
            parameter_heatmap_df["contour_value"] = parameter_heatmap_df[contour_metric]
        parameter_heatmap_df = apply_metric_color_mode(
            parameter_heatmap_df,
            color_metric,
            color_mode,
            source_column="color_value",
            target_column="color_value",
        )
        heatmap_summary = summarize_infeasible_cells(parameter_heatmap_df)
        heatmap_plot_df = parameter_heatmap_df.copy()
        if not show_infeasible_cells and "infeasible" in heatmap_plot_df:
            infeasible_mask = heatmap_plot_df["infeasible"].fillna(True).astype(bool)
            for column in [
                "color_value",
                "contour_value",
                "_metric_raw",
                "_metric_goodness",
            ]:
                if column in heatmap_plot_df:
                    heatmap_plot_df.loc[infeasible_mask, column] = float("nan")
        if authoritative_heatmap_only:
            heatmap_plot_df = heatmap_plot_df.iloc[0:0]
        hover_margin_summary = (
            summarize_hover_margin(
                heatmap_plot_df.get("_metric_raw", pd.Series(dtype=float))
            )
            if color_metric in HOVER_MARGIN_METRICS
            else None
        )

        marker_df = pd.DataFrame()
        marker_statuses: list[str] = []
        if show_current_marker or show_best_marker:
            marker_df = build_heatmap_marker_rows(
                heatmap_plot_df,
                objective_metric=color_metric,
                current_x_value=current_heatmap_value(x_variable, cfg, sol)
                if show_current_marker
                else None,
                current_y_value=current_heatmap_value(y_variable, cfg, sol)
                if show_current_marker
                else None,
                current_diameter_m=cfg.diameter_m if show_current_marker else None,
            )
            if not show_best_marker and not marker_df.empty:
                marker_df = marker_df[marker_df["marker_type"] == "current"]
            marker_df, marker_statuses = filter_heatmap_markers_to_visible_domain(
                marker_df,
                x_variable,
                y_variable,
                parameter_ranges,
                include_10m_reference=bool(include_10m_reference),
            )

        if facet_variable != "None":
            facet_df = cached_faceted_heatmaps(
                cfg,
                x_variable,
                y_variable,
                color_metric,
                contour_metric,
                facet_variable,
                facet_grid_size,
                variable_range_items,
                st.session_state["mass_scaling_mode"],
                st.session_state["calculation_mode"],
                st.session_state["entered_current_density"],
                st.session_state["entered_total_current"],
                preset_mass_items,
                config_context_items,
                log_variables,
                refresh_nonce,
                design_signature,
            )
            facet_df = apply_current_cost_model(facet_df)
            if color_metric in facet_df:
                facet_df["color_value"] = facet_df[color_metric]
            if contour_metric and contour_metric in facet_df:
                facet_df["contour_value"] = facet_df[contour_metric]
            facet_df = apply_metric_color_mode(
                facet_df,
                color_metric,
                color_mode,
                source_column="color_value",
                target_column="color_value",
            )
            facet_summary = summarize_infeasible_cells(facet_df)
            facet_labels = (
                [str(label) for label in facet_df["facet_label"].dropna().unique()[:4]]
                if not facet_df.empty
                else []
            )

        status_badges = [
            badge_html("Cells", f"{heatmap_summary['total_cells']:,}"),
            badge_html(
                "Infeasible",
                f"{heatmap_summary['infeasible_cells']:,}",
                "warn" if heatmap_summary["infeasible_cells"] else "good",
            ),
            badge_html("Facets", f"{len(facet_labels):,}"),
            badge_html("Grid", f"{int(heatmap_grid_size)} x {int(heatmap_grid_size)}"),
            badge_html("Run", f"cache on / refresh {refresh_nonce}"),
            badge_html("Mass scaling", st.session_state["mass_scaling_mode"]),
            badge_html("Authority", "Legacy / sensitivity only", "warn"),
        ]
        diameter_axis_column = (
            "x_value"
            if x_variable == "diameter_m"
            else "y_value"
            if y_variable == "diameter_m"
            else None
        )
        diameter_domain = (
            finite_metric_range(parameter_heatmap_df, diameter_axis_column)
            if diameter_axis_column
            else None
        )
        if diameter_domain is not None:
            status_badges.append(
                badge_html(
                    "Diameter domain",
                    f"{diameter_domain[0]:g}-{diameter_domain[1]:g} m",
                    "warn" if diameter_domain[1] > 4.0 else "good",
                )
            )
        if hover_margin_summary is not None:
            status_badges.append(badge_html("Hover threshold", "0 kg margin", "warn"))
        if x_variable == y_variable:
            status_badges.append(badge_html("Axes", "choose two variables", "bad"))
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0.4rem 0 0.45rem;">{"".join(status_badges)}</div>',
            unsafe_allow_html=True,
        )
        if marker_statuses:
            marker_status_badges = [
                badge_html("Map", status, "warn") for status in marker_statuses
            ]
            st.markdown(
                f'<div class="mhd-badge-row" style="margin:0 0 0.45rem;">{"".join(marker_status_badges)}</div>',
                unsafe_allow_html=True,
            )
        fixed_badges = heatmap_fixed_assumption_badges(
            x_variable,
            y_variable,
            facet_variable,
            cfg,
            sol,
            {
                "plasma_method": label_for(st.session_state["plasma_key"], plasma),
                "magnetic_system": label_for(
                    st.session_state["magnetic_key"], magnetic
                ),
                "current_drive": label_for(
                    st.session_state["current_key"], current_drive
                ),
                "power_architecture": label_for(
                    st.session_state["power_key"], power_arch
                ),
            },
        )
        if fixed_badges:
            st.markdown(
                f'<div class="mhd-badge-row" style="margin:0 0 0.7rem;">{"".join(fixed_badges)}</div>',
                unsafe_allow_html=True,
            )
        st.caption(color_semantics_note(color_metric, color_mode))
        if hover_margin_summary is not None:
            if hover_margin_summary["state"] == "all_below":
                st.warning(str(hover_margin_summary["message"]))
            elif hover_margin_summary["state"] == "all_capable":
                st.info(
                    str(hover_margin_summary["message"])
                    + " This remains exploratory; physical build is locked / not authorized."
                )
            elif hover_margin_summary["state"] == "mixed":
                st.caption(
                    str(hover_margin_summary["message"])
                    + " The white contour marks 0 kg margin."
                )
        if authoritative_heatmap_only:
            st.warning(
                "No authoritative rank-eligible heatmap cells are available. Legacy sensitivity-only cells remain in the run details but are hidden from the chart."
            )

        fig = heatmap_workbench_figure(
            heatmap_plot_df,
            x_variable,
            y_variable,
            color_metric,
            contour_metric,
            markers_df=marker_df,
            title=f"{metric_title(color_metric)} across {metric_title(x_variable)} and {metric_title(y_variable)}",
            log_axes=bool(log_heatmap_axes or diameter_log_active),
            show_cell_labels=show_cell_labels,
            visible_ranges=parameter_ranges,
            color_mode=color_mode,
        )
        if fig is None:
            st.info(
                "No feasible finite cells for this heatmap under the current assumptions. Counts and flags remain available below."
            )
        else:
            marker_key = (
                badge_html("Markers", "current / best / lowest power")
                if not marker_df.empty
                else ""
            )
            if marker_key:
                st.markdown(
                    f'<div class="mhd-badge-row" style="margin:0 0 0.25rem;">{marker_key}</div>',
                    unsafe_allow_html=True,
                )
            show_chart(fig, height=650, margin={"l": 76, "r": 112, "t": 58, "b": 64})
            if (
                "diameter_m" in {x_variable, y_variable}
                and diameter_exploration_max_m > 4.0
            ):
                st.caption(
                    "Scale bands: prototype 0.3-4 m; 10 m scaling reference; 20-100 m large/extreme extrapolation."
                )

        if facet_labels:
            st.markdown(f"**Faceted slices: {metric_title(facet_variable)}**")
            facet_color_range = (
                summarize_hover_margin(
                    facet_df.get("_metric_raw", pd.Series(dtype=float))
                ).get("color_range")
                if color_metric in HOVER_MARGIN_METRICS
                else finite_metric_range(facet_df, "color_value")
            )
            facet_columns = st.columns(2)
            colorbar_index = 1 if len(facet_labels) > 1 else 0
            for index, label in enumerate(facet_labels):
                facet_plot_df = facet_df[facet_df["facet_label"] == label].copy()
                if not show_infeasible_cells and "infeasible" in facet_plot_df:
                    infeasible_mask = (
                        facet_plot_df["infeasible"].fillna(True).astype(bool)
                    )
                    for column in [
                        "color_value",
                        "contour_value",
                        "_metric_raw",
                        "_metric_goodness",
                    ]:
                        if column in facet_plot_df:
                            facet_plot_df.loc[infeasible_mask, column] = float("nan")
                if authoritative_heatmap_only:
                    facet_plot_df = facet_plot_df.iloc[0:0]
                show_facet_colorbar = index == colorbar_index
                facet_fig = heatmap_workbench_figure(
                    facet_plot_df,
                    x_variable,
                    y_variable,
                    color_metric,
                    contour_metric,
                    markers_df=None,
                    title=str(label),
                    log_axes=bool(log_heatmap_axes or diameter_log_active),
                    color_range=facet_color_range,
                    show_colorbar=show_facet_colorbar,
                    visible_ranges=parameter_ranges,
                    color_mode=color_mode,
                )
                with facet_columns[index % 2]:
                    if facet_fig is None:
                        st.caption(f"{label}: no finite cells")
                    else:
                        show_chart(
                            facet_fig,
                            height=420,
                            margin={
                                "l": 68,
                                "r": 96 if show_facet_colorbar else 24,
                                "t": 48,
                                "b": 58,
                            },
                        )

        st.markdown("**Method matrix: plasma x magnet**")
        st.caption(
            "Best finite lift-per-kW candidate in each method pairing; full candidate details remain in hover text."
        )
        if matrix_fig is None:
            st.caption("No finite plasma-by-magnet cells under the current filters.")
        else:
            show_chart(
                matrix_fig, height=460, margin={"l": 86, "r": 112, "t": 58, "b": 72}
            )
            st.caption(color_semantics_note("lift_kg_per_kW", color_mode))

    with st.expander("Heatmap run details and warnings", expanded=False):
        st.write(f"View: {selected_heatmap_view}")
        st.write(f"Mass scaling: {st.session_state['mass_scaling_mode']}")
        if heatmap_mode == "method_matrix":
            st.write(f"Candidate rows used: {len(parameter_plot_df):,}")
        else:
            st.write(
                f"Primary grid: {heatmap_summary['total_cells']:,} cells; "
                f"{heatmap_summary['infeasible_cells']:,} infeasible; "
                f"{heatmap_summary['nonfinite_color_cells']:,} without finite color values."
            )
            if facet_variable != "None":
                st.write(
                    f"Faceted preview: {len(facet_labels)} facets at {facet_grid_size} x {facet_grid_size}; "
                    f"{facet_summary['infeasible_cells']:,} infeasible cells."
                )
            if x_variable == y_variable:
                st.warning(
                    "Choose two different variables for a full two-dimensional slice."
                )
            if int(heatmap_grid_size) >= 40:
                st.warning(
                    "Detailed grids run many solver evaluations. Cached rows are reused until Run / refresh is selected."
                )
            if show_cell_labels_requested and not show_cell_labels:
                st.info("Cell labels hidden at high resolution to prevent clutter.")
            for marker_status in marker_statuses:
                st.write(marker_status)
            infeasible_frames = [
                frame[frame["infeasible"]]
                for frame in [parameter_heatmap_df, facet_df]
                if not frame.empty
                and "infeasible" in frame
                and frame["infeasible"].any()
            ]
            if infeasible_frames:
                st.warning(
                    "Infeasible cells are retained as chart gaps and remain inspectable here with their solver flags."
                )
                infeasible_cells_df = pd.concat(
                    infeasible_frames, ignore_index=True
                ).head(120)
                detail_columns = [
                    column
                    for column in [
                        "facet_label",
                        "x_value",
                        "y_value",
                        "color_value",
                        "_metric_raw",
                        "_metric_goodness",
                        "contour_value",
                        "diameter_m",
                        "B_T",
                        "sigma_S_m",
                        "delta_m",
                        "eta",
                        "hover_tier",
                        "bottleneck",
                        "flags",
                    ]
                    if column in infeasible_cells_df.columns
                ]
                st.dataframe(
                    infeasible_cells_df[detail_columns],
                    width="stretch",
                    hide_index=True,
                )

    top_cards = build_top_candidate_cards(filtered_df, decision_objective, limit=3)
    if top_cards:
        st.markdown("**Top legacy exploratory candidate recipes**")
        card_cols = st.columns(len(top_cards))
        for index, card in enumerate(top_cards):
            with card_cols[index]:
                st.markdown(decision_candidate_card_html(card), unsafe_allow_html=True)

    if not selected_row.empty:
        with st.expander("Selected candidate raw row", expanded=False):
            st.dataframe(
                prepare_candidate_display_table(
                    selected_row, candidate_display_columns() + ["flags"]
                ),
                width="stretch",
                hide_index=True,
            )

    sensitivity_objective = st.selectbox(
        "Sensitivity objective",
        PARAMETER_OBJECTIVES,
        key="parameter_sensitivity_objective",
    )
    sensitivity_df = cached_sensitivity_ranking(
        cfg,
        sensitivity_objective,
        variable_range_items,
        st.session_state["mass_scaling_mode"],
        st.session_state["calculation_mode"],
        st.session_state["entered_current_density"],
        st.session_state["entered_total_current"],
        preset_mass_items,
        design_signature,
    )
    sensitivity_plot_df = finite_plot_df(sensitivity_df, ["impact_relative"])
    if sensitivity_plot_df.empty:
        finite_chart_warning(
            f"Sensitivity ranking for {metric_title(sensitivity_objective)}"
        )
    else:
        fig = px.bar(
            sensitivity_plot_df.sort_values("impact_relative"),
            x="impact_relative",
            y="variable",
            orientation="h",
            title=f"Sensitivity ranking: which slider matters most for {metric_title(sensitivity_objective)}",
            labels={"impact_relative": "relative impact", "variable": "variable"},
            hover_data=[
                "low_value",
                "high_value",
                "low_metric",
                "high_metric",
                "flags",
            ],
        )
        show_chart(fig)

    table_controls = st.columns(3)
    table_sort = table_controls[0].selectbox(
        "Rank table by",
        [
            "lift_kg_per_kW",
            "total_power_kW",
            "lift_mass_equivalent_kg",
            "tethered_hover_margin_kg",
            "measurement_snr",
            "estimated_build_cost_usd",
            "cost_per_lift_kg",
            "lift_kg_per_1000_usd",
            "diameter_m",
        ],
        key="parameter_table_sort",
    )
    ascending = metric_is_lower_better(table_sort)
    table_limit = table_controls[1].slider(
        "Table rows",
        min_value=20,
        max_value=300,
        value=80,
        step=20,
        key="parameter_table_rows",
    )
    table_controls[2].metric("Filtered rows", f"{len(filtered_df):,}")
    table_df = filtered_df.copy()
    table_df = table_df.sort_values(
        table_sort, ascending=ascending, na_position="last"
    ).head(int(table_limit))
    if (
        selected_design_id
        and "design_id" in filtered_df
        and not (
            table_df.get("design_id", pd.Series(dtype=str)).astype(str)
            == str(selected_design_id)
        ).any()
    ):
        selected_table_row = filtered_df[
            filtered_df["design_id"].astype(str) == str(selected_design_id)
        ].head(1)
        table_df = pd.concat([table_df, selected_table_row], ignore_index=True)
    if "rank" not in table_df:
        table_df.insert(0, "rank", range(1, len(table_df) + 1))
    table_df["selection"] = (
        table_df.get("design_id", "")
        .astype(str)
        .map(lambda value: "Selected" if value == str(selected_design_id) else "")
    )
    st.dataframe(
        prepare_candidate_display_table(
            table_df, ["selection", *candidate_display_columns()]
        ),
        width="stretch",
        hide_index=True,
    )
    with st.expander("Full candidate table", expanded=False):
        candidate_table_columns = [
            "rank",
            "selection",
            "design_id",
            "prototype_scale",
            "plasma_method",
            "magnetic_system",
            "current_drive",
            "power_architecture",
            "diameter_m",
            "B_T",
            "sigma_S_m",
            "delta_m",
            "eta",
            "lift_mass_equivalent_kg",
            "total_power_kW",
            "lift_kg_per_kW",
            "estimated_build_cost_usd",
            "cost_low_usd",
            "cost_high_usd",
            "cost_per_lift_kg",
            "lift_kg_per_1000_usd",
            "cost_confidence",
            "cost_basis_flags",
            "tethered_hover_margin_kg",
            "untethered_hover_margin_kg",
            "hover_tier",
            "bottleneck",
            "flags",
        ]
        full_table_df = table_df[
            [column for column in candidate_table_columns if column in table_df.columns]
        ].copy()
        if "flags" in full_table_df:
            full_table_df["flags"] = full_table_df["flags"].map(compact_flags)
        st.dataframe(full_table_df, width="stretch", hide_index=True)
        st.download_button(
            "Download candidates CSV",
            data=table_df.to_csv(index=False).encode("utf-8"),
            file_name="mhd_parameter_space_candidates.csv",
            mime="text/csv",
        )

with live_scaling_tab:
    c1, c2 = st.columns(2)
    with c1:
        hover_margin_df = finite_line_df(
            diameter_df, "diameter_m", "tethered_hover_margin_kg", positive_x=True
        )
        if hover_margin_df.empty:
            finite_chart_warning("Hover margin across selected diameters")
        else:
            fig = px.line(
                hover_margin_df,
                x="diameter_m",
                y="tethered_hover_margin_kg",
                markers=True,
                title="Tethered hover margin across selected diameters",
                labels={
                    "diameter_m": "diameter (m)",
                    "tethered_hover_margin_kg": "hover margin (kg; positive = spare)",
                },
                hover_data=["infeasible", "flags"],
            )
            fig.add_hline(y=0, line_width=1, line_dash="dash", line_color="#111827")
            add_current_vline(fig, sol.config.diameter_m)
            apply_diameter_axis(
                fig,
                diameter_exploration_max_m,
                st.session_state["use_log_diameter_axis"],
            )
            show_chart(fig)
    with c2:
        ohmic_diameter_df = finite_line_df(
            diameter_df, "diameter_m", "ohmic_power_W", positive_x=True, positive_y=True
        )
        if ohmic_diameter_df.empty:
            finite_chart_warning("Ohmic power vs diameter")
        else:
            fig = px.line(
                ohmic_diameter_df,
                x="diameter_m",
                y="ohmic_power_W",
                markers=True,
                title="Ohmic power vs diameter",
                labels={
                    "diameter_m": "diameter (m)",
                    "ohmic_power_W": "ohmic power (W)",
                },
                hover_data=["infeasible", "flags"],
                log_y=True,
            )
            add_current_vline(fig, sol.config.diameter_m)
            apply_diameter_axis(
                fig,
                diameter_exploration_max_m,
                st.session_state["use_log_diameter_axis"],
            )
            show_chart(fig)
    st.dataframe(diameter_df, width="stretch", hide_index=True)

with live_sensitivity_tab:
    c1, c2 = st.columns(2)
    with c1:
        current_density_df = finite_line_df(
            B_df,
            "B_T",
            "required_current_density_A_m2",
            positive_x=True,
            positive_y=True,
        )
        if current_density_df.empty:
            finite_chart_warning("Required current density vs magnetic field")
        else:
            fig = px.line(
                current_density_df,
                x="B_T",
                y="required_current_density_A_m2",
                markers=True,
                title="Required current density vs magnetic field",
                labels={
                    "B_T": "magnetic field B (T)",
                    "required_current_density_A_m2": "current density (A/m^2)",
                },
                hover_data=["total_power_W", "infeasible", "flags"],
                log_y=True,
            )
            add_current_vline(fig, sol.config.B_T)
            show_chart(fig)
    with c2:
        sigma_ohmic_df = finite_line_df(
            sigma_df, "sigma_S_m", "ohmic_power_W", positive_x=True, positive_y=True
        )
        if sigma_ohmic_df.empty:
            finite_chart_warning("Ohmic power vs conductivity")
        else:
            fig = px.line(
                sigma_ohmic_df,
                x="sigma_S_m",
                y="ohmic_power_W",
                markers=True,
                title="Ohmic power vs conductivity",
                labels={
                    "sigma_S_m": "conductivity sigma (S/m)",
                    "ohmic_power_W": "ohmic power (W)",
                },
                hover_data=["infeasible", "flags"],
                log_x=True,
                log_y=True,
            )
            add_current_vline(fig, sol.config.sigma_S_m)
            show_chart(fig)

    heatmap_plot_df = heatmap_df.copy()
    heatmap_plot_df["power_MW"] = heatmap_plot_df["total_power_W"] / 1.0e6
    heatmap_plot_df = finite_plot_df(
        heatmap_plot_df,
        ["B_T", "sigma_S_m", "power_MW"],
        positive_columns=["B_T", "sigma_S_m"],
    )
    if heatmap_plot_df.empty:
        finite_chart_warning("Required power heatmap across B and conductivity")
    else:
        fig = px.density_heatmap(
            heatmap_plot_df,
            x="B_T",
            y="sigma_S_m",
            z="power_MW",
            histfunc="avg",
            title="Required power heatmap across B and conductivity",
            labels={
                "B_T": "magnetic field B (T)",
                "sigma_S_m": "conductivity sigma (S/m)",
                "power_MW": "total power (MW)",
            },
        )
        fig.update_yaxes(type="log")
        show_chart(fig)
        st.caption(
            "Infeasible points hit numeric or engineering guardrails and are omitted from finite power color averages."
        )

with live_mass_power_tab:
    st.caption(
        "Legacy exploratory mass and power accounting from the reduced-order solver; not authoritative v3 burden closure."
    )
    mass_df = mass_breakdown_rows(sol)
    power_df = power_breakdown_rows(sol)
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(
            mass_df[mass_df["kind"] == "component"],
            x="item",
            y="mass_kg",
            title="Current mass breakdown",
            labels={"mass_kg": "mass (kg)", "item": ""},
        )
        show_chart(fig)
    with c2:
        fig = px.bar(
            power_df,
            x="item",
            y="power_W",
            title="Current power breakdown",
            labels={"power_W": "power (W)", "item": ""},
        )
        show_chart(fig)

with pilot_program_tab:
    st.markdown(
        section_header_html(
            "Pilot Program",
            "Which real diagnostic measurements and controls are still needed before the scientific decision state can advance?",
        ),
        unsafe_allow_html=True,
    )
    render_measurement_plan()
    if authoritative_error is not None or authoritative_pilot is None:
        st.error(
            "The validated pilot contract is unavailable. Pilot planning is disabled and no fallback checklist is used."
        )
    else:
        pilot_summary = authoritative_pilot.summary
        pilot_badges = [
            badge_html("Pilot contract", pilot_summary.pilot_program_version, "good"),
            badge_html(
                "Measurement groups", len(authoritative_pilot.measurement_groups)
            ),
            badge_html(
                "Required tables", len(authoritative_pilot.required_data_tables)
            ),
            badge_html(
                "Mandatory controls", len(authoritative_pilot.mandatory_controls)
            ),
            badge_html(
                "Institutional inputs",
                len(authoritative_pilot.human_institutional_inputs),
            ),
            badge_html("Outcome", "Real diagnostic data required", "warn"),
            badge_html("Physical build", "Locked / not authorized", "bad"),
        ]
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0.35rem 0 0.55rem;">{"".join(pilot_badges)}</div>',
            unsafe_allow_html=True,
        )
        boundary_badges = [
            badge_html(
                "Provisional checkout",
                f"{pilot_summary.checkout_pressure_Pa:g} Pa / "
                f"{pilot_summary.checkout_areas_m2[0]:.2f}-{pilot_summary.checkout_areas_m2[1]:.2f} m2 / "
                f"{pilot_summary.checkout_force_range_N[0]:g}-{pilot_summary.checkout_force_range_N[1]:g} N",
                "warn",
            ),
            badge_html("Confirmatory boundary", "Unresolved / no pressure", "warn"),
            badge_html("Construction guidance", "None", "bad"),
        ]
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0 0 0.55rem;">{"".join(boundary_badges)}</div>',
            unsafe_allow_html=True,
        )
        st.warning(
            "This panel plans diagnostic evidence only. It does not authorize apparatus construction, hazardous testing, or a physical build."
        )
        st.caption(
            "Checklist selections below are session planning notes, not validation that a measurement, control, or institutional review exists."
        )

        if canonical_reference is None:
            canonical_reference = nearest_authoritative_reference(
                authoritative_evaluations,
                sol.pressure_Pa,
                sol.active_area_m2,
            )

        st.markdown("**Selected canonical reference and value of information**")
        if canonical_reference is None:
            st.info(
                "No validated canonical reference is available, so unresolved-field mapping remains disabled."
            )
        else:
            pilot_reference_badges = [
                badge_html("Case", canonical_reference.candidate_id),
                badge_html(
                    "Candidate state",
                    readable_authoritative_label(canonical_reference.candidate_state),
                    "warn",
                ),
                badge_html(
                    "Evidence tier",
                    readable_authoritative_label(canonical_reference.evidence_tier),
                ),
                badge_html("Physical build", "Locked / not authorized", "bad"),
            ]
            st.markdown(
                f'<div class="mhd-badge-row" style="margin:0.25rem 0 0.45rem;">{"".join(pilot_reference_badges)}</div>',
                unsafe_allow_html=True,
            )
            unresolved_map = authoritative_pilot.unresolved_measurement_map(
                canonical_reference.unresolved_fields
            )
            unresolved_rows = pd.DataFrame(
                [
                    {
                        "Unresolved quantity": readable_authoritative_label(field),
                        "Mapped pilot measurement groups": ", ".join(
                            readable_authoritative_label(group) for group in groups
                        )
                        or "No direct contract mapping",
                    }
                    for field, groups in unresolved_map
                ]
            )
            st.markdown("**Unresolved quantities preventing state advancement**")
            st.dataframe(
                unresolved_rows.head(8),
                width="stretch",
                hide_index=True,
                height=250,
            )

            information_priorities = authoritative_pilot.information_priorities(
                canonical_reference.unresolved_fields
            )
            st.markdown("**Value-of-information planning order**")
            if not information_priorities:
                st.info(
                    "No unresolved field has a direct measurement-group mapping in the validated pilot contract."
                )
            else:
                top_priority = information_priorities[0]
                st.info(
                    "Most direct uncertainty reduction: "
                    f"{readable_authoritative_label(top_priority.measurement_group)}. "
                    f"It maps to {top_priority.match_count} currently unresolved field(s)."
                )
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Planning order": index,
                                "Measurement group": readable_authoritative_label(
                                    priority.measurement_group
                                ),
                                "Matched unresolved fields": priority.match_count,
                                "Quantity": priority.quantity,
                                "Decision use": priority.decision_use,
                            }
                            for index, priority in enumerate(
                                information_priorities, start=1
                            )
                        ]
                    ).head(5),
                    width="stretch",
                    hide_index=True,
                    height=235,
                )
                st.caption(
                    "Order is qualitative and based only on how many current unresolved fields map to each contract measurement group; it is not a quantitative information-value claim."
                )

            if research_frontier is not None:
                with st.expander(
                    "Exact research gaps linked to these unresolved fields",
                    expanded=False,
                ):
                    render_measurement_gap_context(
                        research_frontier,
                        canonical_reference.unresolved_fields,
                    )
            elif research_error is not None:
                st.caption(
                    "The bundled research gap register failed validation; the "
                    "validated pilot contract remains available and unchanged."
                )

        observed_controls = st.session_state.get("pilot_observed_controls", [])
        observed_human_inputs = st.session_state.get(
            "pilot_observed_institutional_inputs", []
        )
        missing_controls = authoritative_pilot.missing_controls(observed_controls)
        missing_human_inputs = authoritative_pilot.missing_institutional_inputs(
            observed_human_inputs
        )
        pilot_gap_badges = [
            badge_html(
                "Missing controls",
                str(len(missing_controls)),
                "bad" if missing_controls else "good",
            ),
            badge_html(
                "Missing institutional inputs",
                str(len(missing_human_inputs)),
                "bad" if missing_human_inputs else "good",
            ),
            badge_html(
                "Required measurement groups",
                str(len(authoritative_pilot.measurement_groups)),
                "warn",
            ),
        ]
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0.25rem 0 0.55rem;">{"".join(pilot_gap_badges)}</div>',
            unsafe_allow_html=True,
        )
        if missing_controls:
            st.caption(
                "Top missing controls: "
                + ", ".join(
                    readable_authoritative_label(control)
                    for control in missing_controls[:5]
                )
            )

        with st.expander("Pilot record checklist", expanded=False):
            planning_columns = st.columns(2)
            with planning_columns[0]:
                observed_controls = st.multiselect(
                    "Controls documented in current pilot record",
                    [
                        item.control_type
                        for item in authoritative_pilot.mandatory_controls
                    ],
                    format_func=readable_authoritative_label,
                    key="pilot_observed_controls",
                )
                missing_controls = authoritative_pilot.missing_controls(
                    observed_controls
                )
                if missing_controls:
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {
                                    "Control": readable_authoritative_label(
                                        item.control_type
                                    ),
                                    "Required observable": item.required_observable,
                                    "Expected signature": item.expected_signature,
                                }
                                for item in authoritative_pilot.mandatory_controls
                                if item.control_type in missing_controls
                            ]
                        ),
                        width="stretch",
                        hide_index=True,
                        height=280,
                    )
                else:
                    st.success(
                        "All mandatory control types are marked as documented for planning."
                    )
            with planning_columns[1]:
                observed_human_inputs = st.multiselect(
                    "Institutional inputs documented in current pilot record",
                    [
                        item.input_id
                        for item in authoritative_pilot.human_institutional_inputs
                    ],
                    format_func=lambda input_id: next(
                        (
                            item.responsible_role.title()
                            for item in authoritative_pilot.human_institutional_inputs
                            if item.input_id == input_id
                        ),
                        input_id,
                    ),
                    key="pilot_observed_institutional_inputs",
                )
                missing_human_inputs = authoritative_pilot.missing_institutional_inputs(
                    observed_human_inputs
                )
                if missing_human_inputs:
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {
                                    "Responsible role": item.responsible_role.title(),
                                    "Required input": item.required_input,
                                    "Minimum record": item.minimum_record,
                                }
                                for item in missing_human_inputs
                            ]
                        ),
                        width="stretch",
                        hide_index=True,
                        height=280,
                    )
                else:
                    st.success(
                        "All human and institutional inputs are marked as documented for planning."
                    )

        with st.expander("Full measurement and table inventory", expanded=False):
            inventory_columns = st.columns(2)
            with inventory_columns[0]:
                st.markdown("**Measurement groups**")
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "ID": item.measurement_id,
                                "Measurement group": readable_authoritative_label(
                                    item.measurement_group
                                ),
                                "Quantity": item.quantity,
                                "Units": item.units,
                                "Minimum output": item.minimum_output,
                                "Decision use": item.decision_use,
                            }
                            for item in authoritative_pilot.measurement_groups
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                    height=340,
                )
            with inventory_columns[1]:
                st.markdown("**Required data tables**")
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Table": item.table_name,
                                "Required columns": ", ".join(item.required_columns),
                                "Purpose": item.purpose,
                            }
                            for item in authoritative_pilot.required_data_tables
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                    height=340,
                )

        with st.expander(
            "Invalid-state reasons and decision boundaries", expanded=False
        ):
            st.markdown("**Required invalid-state category checklist**")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Invalid-state category": label,
                            "Required contract record": source,
                        }
                        for _, label, source in PILOT_INVALID_STATE_CATEGORIES
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
            st.markdown("**Validated invalid-case examples**")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Case": readable_authoritative_label(case_id),
                            "Reason trace": readable_authoritative_list(reasons),
                            "Result": "Remain at real diagnostic data required",
                        }
                        for case_id, reasons in authoritative_pilot.invalid_state_reasons
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
            st.markdown("**Permitted scientific outcomes**")
            st.dataframe(
                pd.DataFrame(
                    {
                        "Outcome": [
                            readable_authoritative_label(outcome)
                            for outcome in authoritative_pilot.decision_outcomes
                        ],
                        "Physical-build lock": [
                            "Locked / not authorized"
                            for _ in authoritative_pilot.decision_outcomes
                        ],
                    }
                ),
                width="stretch",
                hide_index=True,
            )
            st.caption(
                f"Repeat planning: {readable_authoritative_label(pilot_summary.repeat_planning)}. "
                f"Artifact acceptance: {pilot_summary.artifact_acceptance_logic}."
            )

with guided_optimizer_tab:
    st.markdown(
        section_header_html(
            "Guided Optimizer",
            "Start here: choose what matters, set a few limits, and inspect the strongest modeled candidates under those constraints.",
        ),
        unsafe_allow_html=True,
    )
    if research_frontier is not None:
        render_research_summary(research_frontier)
    elif research_error is not None:
        st.warning(
            "The research snapshot failed validation, so research annotations are "
            "disabled. The accepted package and core calculations are unaffected."
        )
    render_run_and_export_panel(
        (current_workflow_signature(st.session_state), design_signature)
    )
    guided_intro = st.columns([1.35, 2.65])
    with guided_intro[0]:
        guided_objective = st.selectbox(
            "What are you optimizing for?",
            guided_objective_keys(),
            format_func=guided_objective_label,
            key="guided_objective",
            help="This selects an existing modeled metric or existing balanced exploratory score. It does not change the physics.",
        )
    with guided_intro[1]:
        st.caption(guided_objective_help(guided_objective))
        st.caption(
            "All recommendation scores are exploratory decision aids only. Legacy rows remain non-authoritative, and physical build remains locked / not authorized."
        )

    with st.expander("Candidate filters", expanded=False):
        guided_limits = st.columns(3)
        guided_limits[0].number_input(
            "Max budget (USD; 0 = no limit)",
            min_value=0.0,
            max_value=100_000_000.0,
            step=10_000.0,
            key="guided_max_budget_usd",
            help=metric_help_text("estimated cost"),
        )
        guided_limits[1].number_input(
            "Max diameter (m)",
            min_value=0.3,
            max_value=float(diameter_exploration_max_m),
            step=0.1,
            key="guided_max_diameter_m",
            help="The default prototype design domain is 0.3-4.0 m. Larger limits are enabled only by the explicit exploration range.",
        )
        guided_limits[2].number_input(
            "Max power (kW; 0 = no limit)",
            min_value=0.0,
            max_value=10_000_000.0,
            step=10.0,
            key="guided_max_power_kW",
            help="Filters on total modeled power after numeric guardrails are applied.",
        )
        guided_toggles = st.columns(4)
        guided_toggles[0].checkbox(
            "Tethered only",
            key="guided_tethered_only",
            help="Keep only external tethered power architectures.",
        )
        guided_toggles[1].checkbox(
            "Hide invalid / unresolved",
            key="guided_hide_invalid_unresolved",
            help="Hide infeasible, hard no-go, invalid, and explicitly unresolved candidate states.",
        )
        guided_toggles[2].checkbox(
            "Authoritative candidates only",
            key="guided_authoritative_only",
            help=glossary_help_text("authoritative diagnostic candidate"),
        )
        guided_toggles[3].checkbox(
            "Exploratory candidates allowed",
            key="guided_exploratory_allowed",
            help="Legacy reduced-model candidates remain visible only as exploratory sensitivity results.",
        )

        guided_hover_limits = st.columns(4)
        guided_hover_limits[0].number_input(
            "Near-hover threshold (kg)",
            min_value=0.1,
            max_value=1_000_000.0,
            step=1.0,
            key="guided_near_hover_threshold_kg",
            help=metric_help_text("hover margin"),
        )
        guided_hover_limits[1].number_input(
            "Max tethered shortfall (kg; 0 = no limit)",
            min_value=0.0,
            max_value=1_000_000.0,
            step=1.0,
            key="guided_max_tethered_gap_kg",
            help=metric_help_text("tethered hover margin"),
        )
        guided_hover_limits[2].number_input(
            "Max untethered shortfall (kg; 0 = no limit)",
            min_value=0.0,
            max_value=1_000_000.0,
            step=1.0,
            key="guided_max_untethered_gap_kg",
            help=metric_help_text("untethered hover margin"),
        )
        guided_hover_limits[3].selectbox(
            "Hover shortlist",
            hover_shortlist_keys(),
            format_func=hover_shortlist_label,
            key="guided_hover_shortlist",
        )
        guided_hover_toggles = st.columns(3)
        guided_hover_toggles[0].checkbox(
            "Show only tethered margin >= 0",
            key="guided_tethered_hover_only",
            help=metric_help_text("tethered hover margin"),
        )
        guided_hover_toggles[1].checkbox(
            "Show only near-hover candidates",
            key="guided_show_only_near_hover",
            help="Keep candidates with a negative tethered margin within the configured threshold of zero.",
        )
        guided_hover_toggles[2].checkbox(
            "Show diagnostic-only candidates",
            key="guided_show_diagnostic_only",
            help=metric_help_text("diagnostic-only"),
        )

    guided_filtered_df = filter_guided_candidates(
        parameter_df,
        max_budget_usd=st.session_state["guided_max_budget_usd"],
        max_diameter_m=st.session_state["guided_max_diameter_m"],
        max_power_kW=st.session_state["guided_max_power_kW"],
        tethered_only=st.session_state["guided_tethered_only"],
        hide_invalid_unresolved=st.session_state["guided_hide_invalid_unresolved"],
        authoritative_only=st.session_state["guided_authoritative_only"],
        exploratory_allowed=st.session_state["guided_exploratory_allowed"],
        near_hover_threshold_kg=st.session_state["guided_near_hover_threshold_kg"],
        show_only_near_hover=st.session_state["guided_show_only_near_hover"],
        show_diagnostic_only_candidates=st.session_state["guided_show_diagnostic_only"],
        tethered_hover_only=st.session_state["guided_tethered_hover_only"],
        max_tethered_gap_kg=st.session_state["guided_max_tethered_gap_kg"],
        max_untethered_gap_kg=st.session_state["guided_max_untethered_gap_kg"],
        hover_shortlist=st.session_state["guided_hover_shortlist"],
    )
    guided_ranked_df = rank_guided_candidates(guided_filtered_df, guided_objective)
    guided_recommendations = build_guided_recommendations(
        guided_filtered_df,
        guided_objective,
        near_hover_threshold_kg=float(
            st.session_state["guided_near_hover_threshold_kg"]
        ),
    )
    guided_badges = [
        badge_html("Objective", guided_objective_label(guided_objective)),
        badge_html("Matching rows", f"{len(guided_filtered_df):,}"),
        badge_html(
            "Finite recommendations",
            f"{len(guided_ranked_df):,}",
            "good" if len(guided_ranked_df) else "bad",
        ),
        badge_html("Candidate source", "Current solver sample", "warn"),
        badge_html("Authority", "Legacy rows quarantined", "warn"),
    ]
    st.markdown(
        '<div class="mhd-badge-row" style="margin:0.35rem 0 0.55rem;">'
        + "".join(guided_badges)
        + "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="mhd-semantic-legend">'
        '<span class="mhd-semantic-key good">Teal: better</span>'
        '<span class="mhd-semantic-key warn">Amber: caution / middling</span>'
        '<span class="mhd-semantic-key bad">Magenta: blocked / worse</span>'
        '<span class="mhd-semantic-key unknown">Gray: unresolved / unavailable</span>'
        "</div>",
        unsafe_allow_html=True,
    )
    if guided_filtered_df.empty:
        st.warning(
            "No candidates meet all guided constraints. Relax a limit or allow exploratory candidates. Authoritative-only filtering fails closed when no rank-eligible canonical candidate exists."
        )
    elif guided_ranked_df.empty:
        st.warning(
            "Rows match the constraints, but none has a finite value for the selected objective. Try another objective or relax the limits."
        )

    guided_ranked_options = selected_candidate_options(guided_ranked_df)
    guided_recommendation_ids = recommendation_candidate_ids(guided_recommendations)
    guided_options = list(
        dict.fromkeys([*guided_recommendation_ids, *guided_ranked_options])
    )
    guided_selected_candidate: dict[str, Any] = {}
    guided_selected_id: str | None = None
    if guided_options:
        if st.session_state.get("guided_selected_candidate") not in guided_options:
            st.session_state["guided_selected_candidate"] = guided_options[0]

    st.markdown("### Primary recommendation")
    if guided_recommendations:
        primary_recommendation = guided_recommendations[0]
        st.markdown(
            guided_recommendation_card_html(primary_recommendation),
            unsafe_allow_html=True,
        )
        primary_candidate = primary_recommendation.get("candidate")
        primary_recommendation_id = (
            str(primary_candidate.get("design_id") or "")
            if isinstance(primary_candidate, dict)
            else ""
        )
        if primary_recommendation_id:
            st.button(
                "Select primary recommendation",
                key=f"guided_select_recommendation_0_{primary_recommendation_id}",
                on_click=select_guided_candidate,
                args=(primary_recommendation_id,),
                type="primary",
                width="stretch",
            )
        st.markdown(
            next_action_html(
                "Review the selected design below, then load it into live controls only if you want the sliders and current-design outputs to match."
            ),
            unsafe_allow_html=True,
        )

    remaining_recommendations = guided_recommendations[1:]
    if remaining_recommendations:
        with st.expander(
            f"More recommendation lenses ({len(remaining_recommendations)})",
            expanded=False,
        ):
            recommendation_columns: list[Any] = []
            for recommendation_index, recommendation in enumerate(
                remaining_recommendations,
                start=1,
            ):
                column_index = recommendation_index - 1
                if column_index % 3 == 0:
                    recommendation_columns = st.columns(3)
                recommendation_column = recommendation_columns[column_index % 3]
                with recommendation_column:
                    st.markdown(
                        guided_recommendation_card_html(recommendation),
                        unsafe_allow_html=True,
                    )
                    recommendation_candidate = recommendation.get("candidate")
                    recommendation_id = (
                        str(recommendation_candidate.get("design_id") or "")
                        if isinstance(recommendation_candidate, dict)
                        else ""
                    )
                    if recommendation_id:
                        st.button(
                            "Select design",
                            key=f"guided_select_recommendation_{recommendation_index}_{recommendation_id}",
                            on_click=select_guided_candidate,
                            args=(recommendation_id,),
                            width="stretch",
                        )

    if guided_options:
        guided_labels = selected_candidate_labels(guided_ranked_df)
        guided_labels.update(selected_candidate_labels(guided_filtered_df))
        st.markdown("### Selected design")
        st.caption(
            "Select a candidate card or comparison row to update this candidate view. Live controls remain separate until you load the selected candidate."
        )
        guided_selected_id = st.selectbox(
            "Manual candidate selection",
            guided_options,
            format_func=lambda value: guided_labels.get(value, value),
            key="guided_selected_candidate",
            help="Secondary selection control for any visible guided candidate.",
        )
        guided_selected_candidate = find_candidate_by_design_id(
            guided_ranked_df,
            guided_selected_id,
        )
        if not guided_selected_candidate:
            guided_selected_candidate = find_candidate_by_design_id(
                guided_filtered_df,
                guided_selected_id,
            )

    if guided_selected_candidate:
        selected_differs_from_live = candidate_differs_from_live(
            guided_selected_candidate,
            st.session_state,
        )
        st.markdown(
            '<div class="mhd-badge-row" style="margin:0.15rem 0 0.5rem;">'
            + badge_html(
                "Candidate state",
                selected_candidate_note(selected_differs_from_live),
                "warn" if selected_differs_from_live else "good",
            )
            + "</div>",
            unsafe_allow_html=True,
        )
        if st.button(
            "Load selected candidate into live controls",
            key="load_guided_candidate_into_live_controls",
            type="primary",
        ):
            pending_live = candidate_live_control_values(guided_selected_candidate)
            method_state_fields = {
                "calculation_mode": "calculation_mode",
                "power_architecture": "power_key",
                "plasma_method": "plasma_key",
                "magnetic_system": "magnetic_key",
                "current_drive": "current_key",
            }
            valid_method_values = {
                "calculation_mode": set(CALCULATION_MODES),
                "power_key": set(power_architectures),
                "plasma_key": set(plasma_methods),
                "magnetic_key": set(magnetic_systems),
                "current_key": set(current_drives),
            }
            for candidate_key, state_key in method_state_fields.items():
                candidate_value = guided_selected_candidate.get(candidate_key)
                if candidate_value in valid_method_values[state_key]:
                    pending_live[state_key] = candidate_value
            st.session_state["_pending_live_candidate"] = pending_live
            st.session_state["_loaded_candidate_notice"] = str(
                guided_selected_id or "selected candidate"
            )
            st.rerun()
        near_hover_threshold = float(st.session_state["guided_near_hover_threshold_kg"])
        guided_classification = hover_feasibility_class(
            guided_selected_candidate,
            near_hover_threshold,
        )
        guided_reference = nearest_authoritative_reference(
            authoritative_evaluations,
            guided_selected_candidate.get("pressure_Pa"),
            guided_selected_candidate.get("active_area_m2"),
        )
        guided_unresolved = (
            guided_reference.unresolved_fields if guided_reference is not None else ()
        )
        guided_pilot_summary = (
            pilot_summary_data(authoritative_pilot, guided_unresolved)
            if authoritative_pilot is not None
            else {"next_measurement": "Real diagnostic data required"}
        )
        guided_explanation = candidate_explanation_data(
            guided_selected_candidate,
            guided_objective,
            candidate_count=len(guided_ranked_df),
            next_measurement=str(guided_pilot_summary["next_measurement"]),
            near_hover_threshold_kg=near_hover_threshold,
        )
        guided_contexts = metric_context_data(
            guided_selected_candidate,
            guided_filtered_df,
        )
        guided_summary = selected_candidate_summary_data(
            guided_selected_candidate,
            guided_filtered_df,
            guided_objective,
            near_threshold_kg=near_hover_threshold,
            next_measurement=str(guided_pilot_summary["next_measurement"]),
        )
        live_candidate_rows = (
            parameter_df[parameter_df["current_selected"].fillna(False).astype(bool)]
            if "current_selected" in parameter_df
            else pd.DataFrame()
        )
        guided_live_candidate = (
            dict(live_candidate_rows.iloc[0].to_dict())
            if not live_candidate_rows.empty
            else {}
        )
        if not guided_live_candidate:
            live_display_df = apply_current_cost_model(
                pd.DataFrame(
                    [
                        solution_dashboard_row(
                            sol,
                            design_id="live-current",
                            current_selected=True,
                            plasma_method=st.session_state["plasma_key"],
                            magnetic_system=st.session_state["magnetic_key"],
                            current_drive=st.session_state["current_key"],
                            power_architecture=st.session_state["power_key"],
                            calculation_mode=st.session_state["calculation_mode"],
                            objective_used=active_objective,
                        )
                    ]
                )
            )
            guided_live_candidate = dict(live_display_df.iloc[0].to_dict())
        infographic_source = (
            st.segmented_control(
                "Infographic source",
                ["Selected candidate", "Live slider design"],
                key="guided_infographic_source",
                default="Selected candidate",
            )
            or "Selected candidate"
        )
        show_live_infographic = infographic_source == "Live slider design" and bool(
            guided_live_candidate
        )
        infographic_candidate = (
            guided_live_candidate
            if show_live_infographic
            else guided_selected_candidate
        )
        infographic_classification = (
            hover_feasibility_class(
                infographic_candidate,
                near_hover_threshold,
            )
            if show_live_infographic
            else guided_classification
        )
        st.markdown(
            saucer_infographic_html(
                candidate_infographic_data(
                    infographic_candidate,
                    hover_classification=infographic_classification,
                    live_diameter_m=cfg.diameter_m,
                    selected_diameter_m=guided_selected_candidate.get("diameter_m"),
                    viewing_mode="live_design"
                    if show_live_infographic
                    else "selected_candidate",
                )
            ),
            unsafe_allow_html=True,
        )
        with st.expander("Metric context and explanations", expanded=False):
            st.markdown(
                metric_context_grid_html(guided_contexts),
                unsafe_allow_html=True,
            )
        summary_columns = st.columns(2)
        with summary_columns[0]:
            st.markdown(
                cockpit_card_html(
                    "What matters most",
                    str(guided_selected_id),
                    {
                        "Main blocker": guided_summary["main_blocker"],
                        "Strongest attribute": guided_summary["strongest_attribute"],
                        "Biggest burden": guided_summary["biggest_burden"],
                        "Why it ranked here": guided_summary["ranking_reason"],
                        "Best use": guided_summary["best_use"],
                        "Next measurement": guided_summary["next_measurement"],
                    },
                    guided_summary["interpretation"],
                    str(guided_classification["status"]),
                ),
                unsafe_allow_html=True,
            )
        with summary_columns[1]:
            st.markdown(
                cockpit_card_html(
                    "Why this candidate?",
                    str(guided_selected_id),
                    {
                        "Why it ranks highly": guided_explanation["why"],
                        "Tradeoffs": guided_explanation["tradeoffs"],
                        "What still blocks it": guided_explanation["blocker"],
                        "Closer hover path": guided_explanation["closer_hover_path"],
                        "Hover relevance": guided_explanation["hover_relevance"],
                        "What to measure next": guided_explanation["next_measurement"],
                    },
                    "Randomized four-state F_BI is primary; fixed-current B-odd is secondary. The validated scientific state still requires real diagnostic data.",
                    "warn",
                ),
                unsafe_allow_html=True,
            )

        st.markdown(
            section_header_html(
                "Hover Closure Workbench",
                "Shows the selected design's hover margin, the burdens behind it, and modeled closure requirements. Exploratory decision aid only.",
            ),
            unsafe_allow_html=True,
        )
        tethered_margin = guided_classification.get("tethered_margin_kg")
        untethered_margin = guided_classification.get("untethered_margin_kg")
        hover_badges = [
            badge_html(
                "Feasibility class",
                str(guided_classification["label"]),
                str(guided_classification["status"]),
            ),
            badge_html(
                "Tethered hover margin",
                hover_margin_display(tethered_margin),
                "good"
                if tethered_margin is not None and float(tethered_margin) >= 0
                else "bad",
            ),
            badge_html(
                "Untethered hover margin",
                hover_margin_display(untethered_margin),
                "good"
                if untethered_margin is not None and float(untethered_margin) >= 0
                else "bad",
            ),
            badge_html("Physical build", "Locked / not authorized", "bad"),
        ]
        st.markdown(
            '<div class="mhd-badge-row">' + "".join(hover_badges) + "</div>",
            unsafe_allow_html=True,
        )
        status_statement = hover_status_statement(guided_classification)
        if guided_classification.get("tethered_capable") or guided_classification.get(
            "untethered_capable"
        ):
            st.info(status_statement)
        else:
            st.warning(status_statement)

        closure_mode = (
            st.segmented_control(
                "Closure mode",
                ["Tethered", "Untethered"],
                key="guided_hover_workbench_mode",
            )
            or "Tethered"
        )
        waterfall = hover_gap_waterfall_data(guided_selected_candidate)
        closure = gap_closure_requirements(
            guided_selected_candidate,
            str(closure_mode).lower(),
        )
        sensitivity = hover_sensitivity_ranking(guided_selected_candidate)
        workbench_charts = st.columns(2)
        waterfall_figure = hover_gap_waterfall_figure(waterfall, str(closure_mode))
        with workbench_charts[0]:
            if waterfall_figure is None:
                st.warning(
                    str(
                        waterfall.get("reason")
                        or "Finite mass-burden data are unavailable."
                    )
                )
            else:
                show_chart(waterfall_figure, height=460)
        sensitivity_figure = hover_sensitivity_figure(sensitivity)
        with workbench_charts[1]:
            if sensitivity_figure is None:
                st.warning(
                    "Finite sensitivity estimates are unavailable for this candidate."
                )
            else:
                show_chart(sensitivity_figure, height=460)
                st.caption(
                    "Local 10% comparisons unless the action label states otherwise. Conductivity reduces ohmic or onboard power burden; it does not directly add force at fixed current density."
                )

        st.markdown("**Hover margin closure calculator**")
        if not closure.get("valid"):
            st.warning(
                f"Hover-margin closure is unavailable: {closure.get('reason', 'finite inputs are required')}."
            )
        elif closure.get("already_closed"):
            st.success(
                f"The exploratory model has {format_unit(closure.get('hover_margin_kg'), 'kg')} of {str(closure_mode).lower()} hover margin. Physical build remains locked / not authorized."
            )
        else:
            closure_metrics = st.columns(4)
            closure_metrics[0].metric(
                "Required lift increase",
                format_unit(closure.get("required_lift_increase_kg"), "kg"),
            )
            closure_metrics[1].metric(
                "Required force increase",
                format_unit(closure.get("required_force_increase_N"), "N"),
            )
            closure_metrics[2].metric(
                "Required pressure",
                format_unit(closure.get("required_pressure_Pa"), "Pa"),
            )
            closure_metrics[3].metric(
                "Required mass reduction",
                format_unit(closure.get("required_mass_reduction_kg"), "kg"),
            )
            closure_levers = st.columns(4)
            closure_levers[0].metric(
                "B multiplier",
                format_unit(closure.get("B_multiplier_fixed_current_density"), "x"),
            )
            closure_levers[1].metric(
                "Conductivity multiplier",
                format_unit(closure.get("sigma_multiplier_fixed_ohmic_power"), "x"),
            )
            closure_levers[2].metric(
                "Thickness multiplier",
                format_unit(closure.get("delta_multiplier_fixed_current_density"), "x"),
            )
            closure_levers[3].metric(
                "Coupling multiplier",
                format_unit(closure.get("eta_multiplier_fixed_current_density"), "x"),
            )
            st.info(
                f"Needs {format_unit(closure.get('required_lift_increase_kg'), 'kg')} more lift for {str(closure_mode).lower()} hover. "
                f"At fixed active area, pressure would need to rise from {format_unit(closure.get('current_pressure_Pa'), 'Pa')} to {format_unit(closure.get('required_pressure_Pa'), 'Pa')}. "
                f"Equivalent active area is {format_unit(closure.get('required_active_area_m2'), 'm2')} at current pressure. "
                f"Estimated total power at the inverse-sized pressure is {format_power_kw(closure.get('required_total_power_kW_estimate'))}."
            )
            if closure.get("eta_exceeds_one"):
                st.warning(
                    "Coupling-only closure would require eta above 1 and is not a valid closure path."
                )
            st.caption(str(closure.get("sigma_force_note") or ""))

        path = path_to_hover_data(
            guided_selected_candidate,
            near_threshold_kg=near_hover_threshold,
            next_measurement=str(guided_pilot_summary["next_measurement"]),
        )
        st.markdown(
            cockpit_card_html(
                "Path to hover",
                path["best_near_term_path"],
                {
                    "Main limiting factor": path["main_limiting_factor"],
                    "Largest local lever": path["most_useful_parameter"],
                    "Modeled action": path["most_useful_action"],
                    "Next measurement": path["next_measurement"],
                    "Interpretation": path["interpretation"],
                },
                path["guidance"],
                str(guided_classification["status"]),
            ),
            unsafe_allow_html=True,
        )
        cost_margin_figure = hover_cost_margin_figure(
            guided_filtered_df,
            guided_selected_id,
            near_hover_threshold,
        )
        if cost_margin_figure is not None:
            show_chart(cost_margin_figure, height=440)
            st.caption(
                "Higher tethered hover margin is better. Point selection is informational; use the card, comparison, or manual controls to change the selected design."
            )
    else:
        st.info(
            "No candidate is available for the live infographic under the active constraints."
        )

    comparison_candidates = [
        dict(row.to_dict()) for _, row in guided_ranked_df.head(5).iterrows()
    ]
    guided_comparison = build_comparison_data(comparison_candidates, limit=5)
    with st.expander("Compare top candidates", expanded=False):
        st.markdown(
            comparison_table_html(guided_comparison),
            unsafe_allow_html=True,
        )
        st.caption(
            "Teal cells mark the best visible value in each row. Ties are all highlighted. Cost and power are lower-is-better; lift, efficiency, and hover margin are higher-is-better."
        )
        if comparison_candidates:
            comparison_select_columns = st.columns(len(comparison_candidates))
            for comparison_index, comparison_candidate in enumerate(
                comparison_candidates
            ):
                comparison_id = str(
                    comparison_candidate.get("design_id")
                    or f"Candidate {comparison_index + 1}"
                )
                comparison_select_columns[comparison_index].button(
                    f"Select {comparison_id}",
                    key=f"guided_select_comparison_{comparison_index}_{comparison_id}",
                    on_click=select_guided_candidate,
                    args=(comparison_id,),
                    width="stretch",
                )

    with st.expander("Plain-English glossary", expanded=False):
        glossary_columns = st.columns(2)
        for glossary_index, (term, definition) in enumerate(guided_glossary_items()):
            glossary_columns[glossary_index % 2].markdown(f"**{term}**: {definition}")
    st.caption(
        "Guided recommendations reflect the current solver-generated candidate sample. Broader method-family sampling remains available under Advanced."
    )

with decision_cockpit_tab:
    st.markdown(
        section_header_html(
            "Decision Cockpit",
            "What looks most promising, what blocks it, and which measurement helps next?",
        ),
        unsafe_allow_html=True,
    )
    render_candidate_roots()
    cockpit_reference = canonical_reference or nearest_authoritative_reference(
        authoritative_evaluations,
        selected_candidate.get("pressure_Pa")
        if selected_candidate
        else sol.pressure_Pa,
        selected_candidate.get("active_area_m2")
        if selected_candidate
        else sol.active_area_m2,
    )
    cockpit_unresolved = (
        cockpit_reference.unresolved_fields if cockpit_reference is not None else ()
    )
    cockpit_pilot = (
        pilot_summary_data(authoritative_pilot, cockpit_unresolved)
        if authoritative_pilot is not None
        else {
            "next_measurement": "Authoritative contract unavailable",
            "unresolved_count": 0,
            "missing_control_count": 0,
        }
    )
    best_display = candidate_card_display_data(best_summary) if best_summary else {}
    recommendation_items = {
        key: best_display[key]
        for key in [
            "Candidate",
            "Diameter",
            "Lift equivalent",
            "Total power",
            "Lift per kW",
            "Authoritative state",
        ]
        if key in best_display
    }
    recommendation_title = (
        "Best exploratory diagnostic candidate under current assumptions"
        if best_summary
        else "No finite exploratory candidate under current filters"
    )
    recommendation_card = cockpit_card_html(
        "Current recommendation",
        recommendation_title,
        recommendation_items,
        "Legacy reduced-model ranking; not design guidance and not build authorization.",
        "warn",
    )
    blocker_card = cockpit_card_html(
        "Current blocker",
        hover_tier_label(main_bottleneck),
        {
            "Hover tier": hover_tier_label(sol.hover.tier),
            "Tethered hover margin": hover_margin_display(
                kg_margin(sol.hover.force_margin_tethered_N)
            ),
            "Untethered hover margin": hover_margin_display(
                kg_margin(sol.hover.force_margin_untethered_N)
            ),
            "Guardrails": compact_flags(", ".join(sol.flags), limit=3) or "Clear",
            "Robust support": f"{robust_candidate_count} canonical candidates",
        },
        (
            "No robustly supported diagnostic candidate is present."
            if robust_candidate_count == 0
            else "Robust support exists in the validated canonical set."
        ),
        "bad" if robust_candidate_count == 0 else "good",
    )
    next_measurement_card = cockpit_card_html(
        "Next useful measurement",
        str(cockpit_pilot["next_measurement"]),
        {
            "Canonical reference": (
                cockpit_reference.candidate_id
                if cockpit_reference is not None
                else "Unavailable"
            ),
            "Unresolved quantities": str(cockpit_pilot["unresolved_count"]),
            "Missing controls": str(cockpit_pilot["missing_control_count"]),
            "Decision state": (
                readable_authoritative_label(cockpit_reference.candidate_state)
                if cockpit_reference is not None
                else "Unavailable"
            ),
        },
        "Prioritized by direct unresolved-field coverage in the validated pilot contract.",
        "warn",
    )
    st.markdown(
        '<div class="mhd-cockpit-grid">'
        + recommendation_card
        + blocker_card
        + next_measurement_card
        + "</div>",
        unsafe_allow_html=True,
    )
    st.markdown("**Primary Pareto design map**")
    if has_finite_xy(
        parameter_plot_df,
        "total_power_kW",
        "lift_mass_equivalent_kg",
        positive_x=True,
    ):
        cockpit_fig = decision_pareto_figure(
            parameter_plot_df,
            decision_metric,
            selected_design_id=selected_design_id,
            color_mode=color_mode,
        )
        show_chart(cockpit_fig, height=570)
    else:
        st.info(
            "No finite candidate points are available under the current assumptions."
        )
    with st.expander("Current design details", expanded=False):
        current_detail_rows = pd.DataFrame(
            [
                {
                    "Quantity": "Active area",
                    "Value": format_unit(sol.active_area_m2, "m2"),
                },
                {"Quantity": "Pressure", "Value": format_unit(sol.pressure_Pa, "Pa")},
                {
                    "Quantity": "B-odd force (secondary)",
                    "Value": format_unit(sol.measurement.b_odd_force_N, "N"),
                },
                {"Quantity": "Current", "Value": format_unit(sol.current_A, "A")},
                {"Quantity": "Voltage", "Value": format_unit(sol.voltage_V, "V")},
                {"Quantity": "Physical build", "Value": "Locked / not authorized"},
            ]
        )
        st.dataframe(current_detail_rows, width="stretch", hide_index=True)
        st.caption(
            "Use Explore for comparative charts, Candidates for reproducible values, and Measurement Plan for missing evidence."
        )

with design_space_tab:
    st.markdown(
        section_header_html(
            "Design Space",
            "Compare exploratory candidate geometry, method paths, power, lift, and cost before inspecting tables.",
        ),
        unsafe_allow_html=True,
    )
    render_search_scope()
    design_badges = [
        badge_html("Candidates", f"{len(ranked_df):,}"),
        badge_html("Objective", DECISION_OBJECTIVE_OPTIONS[decision_objective]),
        badge_html("Color", color_mode),
        badge_html("Authority", "Legacy rows quarantined", "warn"),
        badge_html("Robust support", str(robust_candidate_count), "warn"),
    ]
    st.markdown(
        f'<div class="mhd-badge-row" style="margin:0.25rem 0 0.65rem;">{"".join(design_badges)}</div>',
        unsafe_allow_html=True,
    )
    if has_finite_xy(
        parameter_plot_df,
        "total_power_kW",
        "lift_mass_equivalent_kg",
        positive_x=True,
    ):
        design_fig = decision_pareto_figure(
            parameter_plot_df,
            decision_metric,
            selected_design_id=selected_design_id,
            color_mode=color_mode,
        )
        show_chart(design_fig, height=650)
    else:
        st.info("No finite candidates are available for the primary design map.")

    method_fig = method_path_figure(parameter_plot_df, decision_metric, color_mode)
    if method_fig is None:
        st.info("No finite method paths are available under the current filters.")
    else:
        show_chart(method_fig, height=520)

    primary_parallel_data = prepare_parallel_coordinates_data(
        parameter_df,
        PARALLEL_DEFAULT_DIMENSIONS,
        rank_metric=decision_metric,
        top_n=80,
        hide_infeasible=True,
        show_constant_dimensions=False,
        use_log_dimensions=True,
    )
    primary_parallel_fig = numeric_parallel_figure(
        primary_parallel_data,
        color_metric="lift_kg_per_kW",
        color_mode=color_mode,
    )
    st.markdown("**Numeric design pattern**")
    if primary_parallel_fig is None:
        st.info("Not enough varying finite dimensions for parallel coordinates.")
    else:
        show_chart(primary_parallel_fig, height=580)

    with st.expander("Scatter matrix", expanded=False):
        primary_scatter_df = build_scatter_matrix_data(
            parameter_plot_df,
            [
                "diameter_m",
                "B_T",
                "sigma_S_m",
                "delta_m",
                "total_power_kW",
                "lift_kg_per_kW",
            ],
            color_column="lift_kg_per_kW",
        )
        if primary_scatter_df.empty:
            st.caption("No finite rows are available for the scatter matrix.")
        else:
            primary_scatter_color = apply_metric_color_mode(
                primary_scatter_df,
                "lift_kg_per_kW",
                color_mode,
                target_column="_primary_scatter_color",
            )
            scatter_fig = px.scatter_matrix(
                primary_scatter_color,
                dimensions=[
                    column
                    for column in [
                        "diameter_m",
                        "B_T",
                        "sigma_S_m",
                        "delta_m",
                        "total_power_kW",
                        "lift_kg_per_kW",
                    ]
                    if column in primary_scatter_color
                ],
                color="_primary_scatter_color",
                color_continuous_scale=metric_colorscale("lift_kg_per_kW", color_mode),
                labels=HEATMAP_LABELS,
            )
            scatter_fig.update_traces(
                diagonal_visible=False,
                marker={"size": 5, "opacity": 0.66},
            )
            show_chart(scatter_fig, height=680)

    with st.expander("Candidate table", expanded=False):
        st.dataframe(
            prepare_primary_candidate_table(ranked_df, limit=30),
            width="stretch",
            hide_index=True,
            height=390,
        )
    with st.expander("Full candidate data", expanded=False):
        st.caption(
            "Technical/internal field names are retained in this full export view."
        )
        st.dataframe(ranked_df, width="stretch", hide_index=True, height=480)

with heatmap_workbench_tab:
    st.markdown(
        section_header_html(
            "Heatmap Workbench",
            "Inspect local design slices and method pairings without leaving the current solver assumptions.",
        ),
        unsafe_allow_html=True,
    )
    render_root_isolation_status()
    st.session_state.setdefault("primary_heatmap_refresh_nonce", 0)
    heatmap_controls = st.columns([2.2, 1.15, 1.1, 1.2, 0.8])
    primary_heatmap_view = heatmap_controls[0].selectbox(
        "Heatmap view",
        list(HEATMAP_VIEW_PRESETS),
        index=list(HEATMAP_VIEW_PRESETS).index(DEFAULT_HEATMAP_VIEW_PRESET),
        key="primary_heatmap_view",
    )
    primary_heatmap_grid = heatmap_controls[1].selectbox(
        "Resolution",
        [15, 25, 40],
        index=1,
        key="primary_heatmap_grid",
    )
    primary_heatmap_show_facets = heatmap_controls[2].checkbox(
        "Show facets",
        value=True,
        key="primary_heatmap_show_facets",
    )
    primary_heatmap_keep_infeasible = heatmap_controls[3].checkbox(
        "Keep infeasible cells",
        value=True,
        key="primary_heatmap_keep_infeasible",
    )
    if heatmap_controls[4].button(
        "Refresh",
        key="primary_heatmap_refresh",
        width="stretch",
    ):
        st.session_state["primary_heatmap_refresh_nonce"] += 1

    primary_settings = heatmap_view_preset(primary_heatmap_view)
    primary_heatmap_mode = str(primary_settings.get("mode", "numeric"))
    primary_x = str(primary_settings.get("x_variable", "B_T"))
    primary_y = str(primary_settings.get("y_variable", "sigma_S_m"))
    primary_color_metric = str(primary_settings.get("color_metric", "lift_kg_per_kW"))
    primary_contour_metric = primary_settings.get("contour_metric")
    primary_facet_variable = primary_settings.get("facet_variable")
    primary_diameter_log_active = bool(
        st.session_state["use_log_diameter_axis"]
        and diameter_exploration_max_m > 10.0
        and "diameter_m" in {primary_x, primary_y}
    )
    primary_log_axes = bool(
        primary_settings.get("log_axes", False) or primary_diameter_log_active
    )

    primary_authority_only = st.checkbox(
        "Authoritative rank-eligible cells only",
        value=False,
        key="primary_heatmap_authority_only",
        help="Current heatmap cells are legacy sensitivity-only calculations, so this fail-closed filter may leave no plotted cells.",
    )

    primary_method_matrix = build_method_matrix(
        parameter_plot_df,
        "plasma_method",
        "magnetic_system",
        "lift_kg_per_kW",
    )
    primary_matrix_fig = method_matrix_figure(
        primary_method_matrix,
        color_mode=color_mode,
    )

    if primary_heatmap_mode == "method_matrix":
        matrix_badges = [
            badge_html("Matrix cells", f"{len(primary_method_matrix):,}"),
            badge_html("Candidate rows", f"{len(parameter_plot_df):,}"),
            badge_html("Authority", "Legacy / sensitivity only", "warn"),
        ]
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0.25rem 0 0.6rem;">{"".join(matrix_badges)}</div>',
            unsafe_allow_html=True,
        )
        if primary_matrix_fig is None:
            st.info("No finite method-pairing cells are available.")
        else:
            show_chart(
                primary_matrix_fig,
                height=610,
                margin={"l": 86, "r": 112, "t": 58, "b": 72},
            )
    else:
        primary_log_variables = tuple(
            variable
            for variable in (primary_x, primary_y)
            if primary_log_axes and variable in {"B_T", "sigma_S_m", "diameter_m"}
        )
        primary_heatmap_df = cached_heatmap_workbench_grid(
            cfg,
            primary_x,
            primary_y,
            primary_color_metric,
            primary_contour_metric,
            int(primary_heatmap_grid),
            variable_range_items,
            st.session_state["mass_scaling_mode"],
            st.session_state["calculation_mode"],
            st.session_state["entered_current_density"],
            st.session_state["entered_total_current"],
            preset_mass_items,
            primary_log_variables,
            int(st.session_state["primary_heatmap_refresh_nonce"]),
            design_signature,
        )
        primary_heatmap_df = apply_current_cost_model(primary_heatmap_df)
        if primary_color_metric in primary_heatmap_df:
            primary_heatmap_df["color_value"] = primary_heatmap_df[primary_color_metric]
        if primary_contour_metric and primary_contour_metric in primary_heatmap_df:
            primary_heatmap_df["contour_value"] = primary_heatmap_df[
                primary_contour_metric
            ]
        primary_heatmap_df = apply_metric_color_mode(
            primary_heatmap_df,
            primary_color_metric,
            color_mode,
            source_column="color_value",
            target_column="color_value",
        )
        primary_summary = summarize_infeasible_cells(primary_heatmap_df)
        primary_plot_df = primary_heatmap_df.copy()
        if not primary_heatmap_keep_infeasible and "infeasible" in primary_plot_df:
            infeasible_mask = primary_plot_df["infeasible"].fillna(True).astype(bool)
            for column in [
                "color_value",
                "contour_value",
                "_metric_raw",
                "_metric_goodness",
            ]:
                if column in primary_plot_df:
                    primary_plot_df.loc[infeasible_mask, column] = float("nan")
        if primary_authority_only:
            primary_plot_df = primary_plot_df.iloc[0:0]
        primary_margin_summary = (
            summarize_hover_margin(
                primary_plot_df.get("_metric_raw", pd.Series(dtype=float))
            )
            if primary_color_metric in HOVER_MARGIN_METRICS
            else None
        )

        primary_status_badges = [
            badge_html("Cells", f"{primary_summary['total_cells']:,}"),
            badge_html(
                "Infeasible",
                f"{primary_summary['infeasible_cells']:,}",
                "warn" if primary_summary["infeasible_cells"] else "good",
            ),
            badge_html("Grid", f"{primary_heatmap_grid} x {primary_heatmap_grid}"),
            badge_html("Metric", metric_title(primary_color_metric)),
            badge_html("Authority", "Legacy / sensitivity only", "warn"),
        ]
        primary_diameter_axis_column = (
            "x_value"
            if primary_x == "diameter_m"
            else "y_value"
            if primary_y == "diameter_m"
            else None
        )
        primary_diameter_domain = (
            finite_metric_range(primary_heatmap_df, primary_diameter_axis_column)
            if primary_diameter_axis_column
            else None
        )
        if primary_diameter_domain is not None:
            primary_status_badges.append(
                badge_html(
                    "Diameter domain",
                    f"{primary_diameter_domain[0]:g}-{primary_diameter_domain[1]:g} m",
                    "warn" if primary_diameter_domain[1] > 4.0 else "good",
                )
            )
        if primary_margin_summary is not None:
            primary_status_badges.append(
                badge_html("Hover threshold", "0 kg margin", "warn")
            )
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0.25rem 0 0.6rem;">{"".join(primary_status_badges)}</div>',
            unsafe_allow_html=True,
        )
        if primary_authority_only:
            st.warning(
                "No authoritative rank-eligible heatmap cells are available. Legacy rows remain in run details."
            )
        elif primary_margin_summary is not None:
            if primary_margin_summary["state"] == "all_below":
                st.warning(str(primary_margin_summary["message"]))
            elif primary_margin_summary["state"] == "all_capable":
                st.info(
                    str(primary_margin_summary["message"])
                    + " This remains exploratory; physical build is locked / not authorized."
                )
            elif primary_margin_summary["state"] == "mixed":
                st.caption(
                    str(primary_margin_summary["message"])
                    + " The white contour marks 0 kg margin."
                )

        primary_marker_df = build_heatmap_marker_rows(
            primary_plot_df,
            objective_metric=primary_color_metric,
            current_x_value=current_heatmap_value(primary_x, cfg, sol),
            current_y_value=current_heatmap_value(primary_y, cfg, sol),
            current_diameter_m=cfg.diameter_m,
        )
        primary_marker_df, _ = filter_heatmap_markers_to_visible_domain(
            primary_marker_df,
            primary_x,
            primary_y,
            parameter_ranges,
            include_10m_reference=False,
        )
        primary_heatmap_fig = heatmap_workbench_figure(
            primary_plot_df,
            primary_x,
            primary_y,
            primary_color_metric,
            primary_contour_metric,
            markers_df=primary_marker_df,
            title=f"{metric_title(primary_color_metric)} across {metric_title(primary_x)} and {metric_title(primary_y)}",
            log_axes=primary_log_axes,
            show_cell_labels=False,
            visible_ranges=parameter_ranges,
            color_mode=color_mode,
        )
        if primary_heatmap_fig is None:
            st.info("No finite cells are available for this heatmap view.")
        else:
            show_chart(
                primary_heatmap_fig,
                height=650,
                margin={"l": 76, "r": 112, "t": 58, "b": 64},
            )
            if (
                "diameter_m" in {primary_x, primary_y}
                and diameter_exploration_max_m > 4.0
            ):
                st.caption(
                    "Scale bands: prototype 0.3-4 m; 10 m scaling reference; 20-100 m large/extreme extrapolation."
                )

        primary_facet_df = pd.DataFrame()
        if primary_heatmap_show_facets and primary_facet_variable:
            primary_facet_df = cached_faceted_heatmaps(
                cfg,
                primary_x,
                primary_y,
                primary_color_metric,
                primary_contour_metric,
                str(primary_facet_variable),
                min(int(primary_heatmap_grid), 15),
                variable_range_items,
                st.session_state["mass_scaling_mode"],
                st.session_state["calculation_mode"],
                st.session_state["entered_current_density"],
                st.session_state["entered_total_current"],
                preset_mass_items,
                config_context_items,
                primary_log_variables,
                int(st.session_state["primary_heatmap_refresh_nonce"]),
                design_signature,
            )
            primary_facet_df = apply_current_cost_model(primary_facet_df)
            if primary_color_metric in primary_facet_df:
                primary_facet_df["color_value"] = primary_facet_df[primary_color_metric]
            if primary_contour_metric and primary_contour_metric in primary_facet_df:
                primary_facet_df["contour_value"] = primary_facet_df[
                    primary_contour_metric
                ]
            primary_facet_df = apply_metric_color_mode(
                primary_facet_df,
                primary_color_metric,
                color_mode,
                source_column="color_value",
                target_column="color_value",
            )
            facet_labels = [
                str(value)
                for value in primary_facet_df.get(
                    "facet_label", pd.Series(dtype="object")
                )
                .dropna()
                .unique()[:4]
            ]
            if facet_labels:
                st.markdown(
                    f"**Faceted slices: {metric_title(str(primary_facet_variable))}**"
                )
                facet_columns = st.columns(2)
                facet_color_range = finite_metric_range(primary_facet_df, "color_value")
                for index, label in enumerate(facet_labels):
                    facet_plot = primary_facet_df[
                        primary_facet_df["facet_label"] == label
                    ].copy()
                    if (
                        not primary_heatmap_keep_infeasible
                        and "infeasible" in facet_plot
                    ):
                        facet_plot = facet_plot[~facet_plot["infeasible"]]
                    if primary_authority_only:
                        facet_plot = facet_plot.iloc[0:0]
                    facet_fig = heatmap_workbench_figure(
                        facet_plot,
                        primary_x,
                        primary_y,
                        primary_color_metric,
                        primary_contour_metric,
                        markers_df=None,
                        title=label,
                        log_axes=primary_log_axes,
                        color_range=facet_color_range,
                        show_colorbar=index == min(1, len(facet_labels) - 1),
                        visible_ranges=parameter_ranges,
                        color_mode=color_mode,
                    )
                    with facet_columns[index % 2]:
                        if facet_fig is None:
                            st.caption(f"{label}: no finite cells")
                        else:
                            show_chart(
                                facet_fig,
                                height=410,
                                margin={"l": 66, "r": 88, "t": 46, "b": 56},
                            )

        st.markdown("**Method matrix: plasma x magnet**")
        if primary_matrix_fig is None:
            st.caption("No finite method-pairing cells are available.")
        else:
            show_chart(
                primary_matrix_fig,
                height=470,
                margin={"l": 86, "r": 112, "t": 58, "b": 72},
            )
        with st.expander("Heatmap run details", expanded=False):
            st.write(
                f"{primary_summary['total_cells']:,} cells; "
                f"{primary_summary['infeasible_cells']:,} infeasible; "
                f"{primary_summary['nonfinite_color_cells']:,} without finite color values."
            )
            detail_columns = [
                column
                for column in [
                    "x_value",
                    "y_value",
                    "color_value",
                    "diameter_m",
                    "B_T",
                    "sigma_S_m",
                    "delta_m",
                    "eta",
                    "hover_tier",
                    "bottleneck",
                    "flags",
                ]
                if column in primary_heatmap_df
            ]
            st.dataframe(
                primary_heatmap_df[detail_columns].head(120),
                width="stretch",
                hide_index=True,
                height=360,
            )

with candidate_recipes_tab:
    st.markdown(
        section_header_html(
            "Candidate Recipes",
            "Browse reproducible exploratory recipes while keeping authoritative diagnostic interpretation separate.",
        ),
        unsafe_allow_html=True,
    )
    render_search_scope()
    recipe_options = selected_candidate_options(ranked_df)
    primary_recipe: dict[str, Any] = {}
    primary_recipe_id: str | None = None
    if recipe_options:
        if st.session_state.get("primary_recipe_candidate") not in recipe_options:
            st.session_state["primary_recipe_candidate"] = (
                selected_design_id
                if selected_design_id in recipe_options
                else recipe_options[0]
            )
        primary_recipe_id = st.selectbox(
            "Selected recipe",
            recipe_options,
            format_func=lambda value: selected_candidate_labels(ranked_df).get(
                value, value
            ),
            key="primary_recipe_candidate",
        )
        primary_recipe = find_candidate_by_design_id(ranked_df, primary_recipe_id)

    if primary_recipe:
        recipe_display = candidate_card_display_data(primary_recipe)
        recipe_columns = st.columns(2)
        with recipe_columns[0]:
            st.markdown(
                cockpit_card_html(
                    "Exploratory legacy recipe",
                    str(primary_recipe_id),
                    {
                        key: recipe_display[key]
                        for key in [
                            "Diameter",
                            "Plasma",
                            "Magnetic",
                            "Current drive",
                            "Power architecture",
                            "Lift equivalent",
                            "Total power",
                            "Estimated cost",
                        ]
                    },
                    "Exact reduced-model inputs are available below. This is not an authoritative design recommendation.",
                    "warn",
                ),
                unsafe_allow_html=True,
            )
        with recipe_columns[1]:
            recipe_unresolved = authoritative_items(
                primary_recipe.get("authoritative_unresolved_fields")
            )
            recipe_pilot_needs = (
                authoritative_pilot.measurements_for_unresolved_fields(
                    recipe_unresolved
                )
                if authoritative_pilot is not None
                else ()
            )
            st.markdown(
                cockpit_card_html(
                    "Authoritative diagnostic interpretation",
                    readable_authoritative_label(
                        primary_recipe.get("authoritative_candidate_state")
                    ),
                    {
                        "Evidence tier": readable_authoritative_label(
                            primary_recipe.get("authoritative_evidence_tier")
                        ),
                        "Checkout": readable_authoritative_label(
                            primary_recipe.get("authoritative_checkout_status")
                        ),
                        "Unresolved fields": str(len(recipe_unresolved)),
                        "Pilot measurements": str(len(recipe_pilot_needs)),
                        "Physical build": "Locked / not authorized",
                    },
                    "Legacy point ranking cannot set authoritative support.",
                    "bad",
                ),
                unsafe_allow_html=True,
            )
        st.markdown("**Unresolved fields**")
        st.caption(readable_authoritative_list(recipe_unresolved, limit=12))
        if recipe_pilot_needs:
            pilot_need_badges = [
                badge_html(
                    "Measurement",
                    readable_authoritative_label(item.measurement_group),
                    "warn",
                )
                for item in recipe_pilot_needs[:6]
            ]
            st.markdown(
                f'<div class="mhd-badge-row" style="margin:0.2rem 0 0.7rem;">{"".join(pilot_need_badges)}</div>',
                unsafe_allow_html=True,
            )

        if research_frontier is not None:
            with st.expander(
                "Research context for this recipe - uncredited",
                expanded=False,
            ):
                research_candidate = dict(primary_recipe)
                research_candidate.setdefault(
                    "measurement_key", st.session_state.get("measurement_key")
                )
                render_candidate_research_context(
                    research_frontier,
                    research_candidate,
                )
        elif research_error is not None:
            st.caption(
                "Research context is unavailable because the bundled snapshot "
                "failed validation; recipe calculations are unchanged."
            )

        st.markdown("**Top exploratory candidates**")
        primary_cards = build_top_candidate_cards(
            filtered_df, decision_objective, limit=3
        )
        if primary_cards:
            card_columns = st.columns(len(primary_cards))
            for index, card in enumerate(primary_cards):
                card_display = candidate_card_display_data(card)
                with card_columns[index]:
                    st.markdown(
                        cockpit_card_html(
                            f"Rank {card.get('rank', '?')}",
                            str(card.get("design_id") or "Candidate"),
                            {
                                key: card_display[key]
                                for key in [
                                    "Diameter",
                                    "Lift equivalent",
                                    "Total power",
                                    "Lift per kW",
                                    "Estimated cost",
                                    "Authoritative state",
                                ]
                            },
                            "Exploratory legacy recipe",
                            "warn",
                        ),
                        unsafe_allow_html=True,
                    )
        with st.expander("Exact recipe values", expanded=False):
            st.markdown(
                selected_candidate_recipe_html(primary_recipe), unsafe_allow_html=True
            )
            recipe_payload = candidate_recipe_payload(primary_recipe)
            recipe_downloads = st.columns([1, 1, 3])
            recipe_downloads[0].download_button(
                "Download recipe JSON",
                data=candidate_recipe_json(primary_recipe).encode("utf-8"),
                file_name=f"mhd_recipe_{primary_recipe_id}.json",
                mime="application/json",
                key="download_primary_recipe_json",
            )
            recipe_downloads[1].download_button(
                "Download recipe CSV",
                data=pd.DataFrame([recipe_payload]).to_csv(index=False).encode("utf-8"),
                file_name=f"mhd_recipe_{primary_recipe_id}.csv",
                mime="text/csv",
                key="download_primary_recipe_csv",
            )
    else:
        st.info("No candidate recipe is available under the current filters.")

with scientific_contract_tab:
    st.markdown(
        section_header_html(
            "Scientific Contract",
            "Validated package identity, immutable scientific state, evidence tiers, and decision boundaries.",
        ),
        unsafe_allow_html=True,
    )
    render_scientific_status()
    if authoritative_error is not None:
        st.error(
            "Authoritative validation failed. Scientific-contract interpretation is disabled."
        )
        st.caption(f"{type(authoritative_error).__name__}: {authoritative_error}")
    else:
        contract_badges = [
            badge_html("Package", "Validated", "good"),
            badge_html("Versions", "3.0.0 / 3.0.0 / 3.0.0", "good"),
            badge_html("Golden cases", "19/19", "good"),
            badge_html("Canonical identities", "190/190", "good"),
            badge_html("Canonical rows", str(len(authoritative_evaluations))),
            badge_html("Physical build", "Locked / not authorized", "bad"),
        ]
        st.markdown(
            f'<div class="mhd-badge-row" style="margin:0.25rem 0 0.75rem;">{"".join(contract_badges)}</div>',
            unsafe_allow_html=True,
        )
        contract_columns = st.columns(2)
        with contract_columns[0]:
            st.markdown("**Package identity**")
            st.code(
                f"Path: {authoritative_package.validation.package_path}\n"
                f"SHA-256: {authoritative_package.validation.package_sha256}\n"
                f"Accepted: {authoritative_acceptance_timestamp}\n"
                f"Source: {readable_authoritative_label(authoritative_source_mode)}\n"
                f"Manifest payloads: {authoritative_package.validation.manifest_payload_count}\n"
                f"Checksum rows: {authoritative_package.validation.checksum_row_count}",
                language="text",
            )
        with contract_columns[1]:
            st.markdown("**Immutable scientific state**")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Field": "Production outcome",
                            "Value": "Real diagnostic data required",
                        },
                        {"Field": "Physical build", "Value": "Locked / not authorized"},
                        {
                            "Field": "Provisional checkout",
                            "Value": "20 Pa over 0.05-0.10 m2 / 1-2 N",
                        },
                        {
                            "Field": "Confirmatory boundary",
                            "Value": "Unresolved / null",
                        },
                        {"Field": "Source PDFs", "Value": "0"},
                        {"Field": "Restricted documents", "Value": "0"},
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
        st.markdown("**Canonical candidate-state inventory**")
        state_inventory = pd.DataFrame(
            [
                {
                    "Candidate state": readable_authoritative_label(state_name),
                    "Canonical rows": count,
                }
                for state_name, count in sorted(authoritative_state_counts.items())
            ]
        )
        st.dataframe(state_inventory, width="stretch", hide_index=True)
        if robust_candidate_count == 0:
            st.warning(
                "Zero robustly supported diagnostic candidates are present in the validated canonical boundary."
            )
        contract_detail_columns = st.columns(2)
        with contract_detail_columns[0]:
            st.markdown("**Evidence tiers**")
            st.dataframe(
                pd.DataFrame(
                    {
                        "Evidence tier": [
                            readable_authoritative_label(tier)
                            for tier in EVIDENCE_TIERS
                        ]
                    }
                ),
                width="stretch",
                hide_index=True,
            )
        with contract_detail_columns[1]:
            st.markdown("**Pilot contract inventory**")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Item": "Measurement groups",
                            "Count": len(authoritative_pilot.measurement_groups),
                        },
                        {
                            "Item": "Required tables",
                            "Count": len(authoritative_pilot.required_data_tables),
                        },
                        {
                            "Item": "Mandatory controls",
                            "Count": len(authoritative_pilot.mandatory_controls),
                        },
                        {
                            "Item": "Human / institutional inputs",
                            "Count": len(
                                authoritative_pilot.human_institutional_inputs
                            ),
                        },
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
        st.divider()
        if research_frontier is not None:
            render_research_status(research_frontier)
        elif research_error is not None:
            st.error(
                "The bundled research frontier failed validation. Research views "
                "are disabled, while the accepted scientific contract remains valid."
            )
            st.caption(f"{type(research_error).__name__}: {research_error}")
        st.warning(
            "This contract supports evidence-bounded diagnostic exploration only. It does not authorize a physical build."
        )

with advanced_legacy_tab.expander("Prototype controls", expanded=False):
    revert_section_button("Prototype", defaults)
    section_override_status("Prototype", defaults)
    with st.form("prototype_form"):
        c1, c2, c3 = st.columns(3)
        c1.slider(
            "Prototype diameter (m) - editable assumption",
            min_value=0.3,
            max_value=float(diameter_exploration_max_m),
            step=0.1,
            key="diameter",
        )
        c2.slider(
            "Active area fraction - editable assumption",
            min_value=0.05,
            max_value=1.0,
            step=0.05,
            key="active_fraction",
        )
        c3.number_input(
            "Active area (m^2) - derived result",
            value=area,
            disabled=True,
            format="%.6g",
        )
        c1.number_input(
            "Dry mass (kg) - editable assumption",
            min_value=0.01,
            step=0.5,
            key="dry_mass",
        )
        c2.number_input(
            "Instrumentation mass (kg) - editable assumption",
            min_value=0.0,
            step=0.1,
            key="instrumentation_mass",
        )
        c3.slider(
            "System mass margin fraction - editable assumption",
            min_value=0.0,
            max_value=1.0,
            step=0.01,
            key="margin_fraction",
        )
        c1.number_input(
            "Plasma system mass (kg) - editable assumption",
            min_value=0.0,
            step=0.1,
            key="plasma_mass",
        )
        c2.number_input(
            "Current drive mass (kg) - editable assumption",
            min_value=0.0,
            step=0.1,
            key="current_drive_mass",
        )
        st.form_submit_button(
            "Apply Prototype Updates",
            type="primary",
            on_click=sync_form_widget_states,
            args=(("diameter", "active_fraction"),),
        )

with advanced_legacy_tab.expander("MHD / plasma controls", expanded=False):
    st.selectbox(
        "Pressure target preset",
        list(pressure_targets.keys()),
        key="pressure_key",
        format_func=lambda key: label_for(key, pressure_targets[key]),
    )
    revert_section_button("MHD / plasma", defaults)
    section_override_status("MHD / plasma", defaults)
    B_min, B_default, B_max = defaults["B_min"], defaults["B"], defaults["B_max"]
    eta_min, eta_default, eta_max = (
        defaults["eta_min"],
        defaults["eta"],
        defaults["eta_max"],
    )
    clamp_state_value("B", min(B_min, B_max), max(B_min, B_max))
    clamp_state_value(
        "eta", max(0.001, min(eta_min, eta_max)), min(1.0, max(eta_min, eta_max))
    )
    with st.form("mhd_form"):
        c1, c2, c3, c4 = st.columns(4)
        c1.slider(
            "Magnetic field B (T) - editable assumption",
            min_value=float(min(B_min, B_max)),
            max_value=float(max(B_min, B_max)),
            step=0.01,
            key="B",
        )
        c1.caption(f"Preset default: {B_default:g} T")
        c2.number_input(
            "Conductivity σ (S/m) - editable assumption",
            min_value=1.0e-8,
            format="%.6g",
            key="sigma",
        )
        c2.caption(
            f"Preset range: {defaults['sigma_min']:g} to {defaults['sigma_max']:g}; default {defaults['sigma']:g}"
        )
        c3.number_input(
            "Interaction thickness δ (m) - editable assumption",
            min_value=1.0e-6,
            format="%.6g",
            key="delta",
        )
        c3.caption(
            f"Preset range: {defaults['delta_min']:g} to {defaults['delta_max']:g}; default {defaults['delta']:g}"
        )
        c4.slider(
            "Coupling efficiency η - editable assumption",
            min_value=float(max(0.001, min(eta_min, eta_max))),
            max_value=float(min(1.0, max(eta_min, eta_max))),
            step=0.001,
            key="eta",
        )
        c4.caption(f"Preset default: {eta_default:g}")
        c1.number_input(
            "Current path / gap (m) - editable assumption",
            min_value=1.0e-5,
            format="%.6g",
            key="current_path",
        )
        c1.caption(
            f"Preset range: {defaults['current_path_min']:g} to {defaults['current_path_max']:g}; "
            f"default {defaults['current_path']:g}"
        )

        st.markdown("**Calculation-mode inputs**")
        mode = st.session_state["calculation_mode"]
        m1, m2, m3, m4 = st.columns(4)
        if mode == "Solve required current/power for target pressure":
            m1.number_input(
                "Pressure target (Pa) - editable assumption",
                min_value=0.001,
                format="%.6g",
                key="target_pressure",
            )
            m2.metric(
                "Required current density - derived",
                f"{sol.required_current_density_A_m2:,.3g} A/m^2",
            )
            m3.metric("Required current - derived", f"{sol.current_A:,.3g} A")
            m4.metric(
                "Required power - derived", money_power(sol.total_external_power_W)
            )
        elif mode == "Predict thrust from entered current density":
            m1.number_input(
                "Current density (A/m^2) - editable assumption",
                min_value=0.0,
                format="%.6g",
                key="entered_current_density",
            )
            m2.metric("Pressure - derived", f"{sol.pressure_Pa:,.3g} Pa")
            m3.metric("Predicted thrust - derived", f"{sol.thrust_N:,.3g} N")
            m4.metric("Power - derived", money_power(sol.total_external_power_W))
        elif mode == "Predict thrust from entered total current":
            m1.number_input(
                "Total current (A) - editable assumption",
                min_value=0.0,
                format="%.6g",
                key="entered_total_current",
            )
            m2.metric(
                "Current density - derived",
                f"{sol.required_current_density_A_m2:,.3g} A/m^2",
            )
            m3.metric("Pressure - derived", f"{sol.pressure_Pa:,.3g} Pa")
            m4.metric("Predicted thrust - derived", f"{sol.thrust_N:,.3g} N")
        else:
            m1.metric("Required hover pressure - derived", f"{sol.pressure_Pa:,.3g} Pa")
            m2.metric(
                "Required current density - derived",
                f"{sol.required_current_density_A_m2:,.3g} A/m^2",
            )
            m3.metric(
                "Tethered hover margin - derived",
                hover_margin_display(kg_margin(sol.hover.force_margin_tethered_N)),
            )
            m4.metric(
                "Untethered hover margin - derived",
                hover_margin_display(kg_margin(sol.hover.force_margin_untethered_N)),
            )
        st.form_submit_button(
            "Apply MHD / Plasma Updates",
            type="primary",
            on_click=sync_form_widget_states,
            args=(("B", "sigma", "delta", "eta", "target_pressure"),),
        )

with advanced_legacy_tab.expander("Power controls", expanded=False):
    revert_section_button("Power", defaults)
    section_override_status("Power", defaults)
    with st.form("power_form"):
        c1, c2, c3, c4 = st.columns(4)
        c1.slider(
            "Duration (s) - editable assumption",
            min_value=0.5,
            max_value=120.0,
            step=0.5,
            key="duration",
        )
        c2.number_input(
            "Specific energy (Wh/kg) - editable assumption",
            min_value=0.001,
            key="specific_energy",
        )
        c3.number_input(
            "Specific power (W/kg) - editable assumption",
            min_value=0.001,
            key="specific_power",
        )
        c4.number_input(
            "Power electronics specific power (W/kg) - editable assumption",
            min_value=0.001,
            key="electronics_specific_power",
        )
        disabled_tether = not external_mode
        c1.number_input(
            "Tether length (m) - editable assumption",
            min_value=0.0,
            key="tether_length",
            disabled=disabled_tether,
        )
        c2.number_input(
            "Tether resistance (ohm/m) - editable assumption",
            min_value=0.0,
            format="%.6g",
            key="tether_resistance",
            disabled=disabled_tether,
        )
        c3.number_input(
            "Tether linear mass (kg/m) - editable assumption",
            min_value=0.0,
            format="%.6g",
            key="tether_linear_mass",
            disabled=disabled_tether,
        )
        c4.slider(
            "Supported tether mass fraction - editable assumption",
            min_value=0.0,
            max_value=1.0,
            step=0.05,
            key="tether_supported_fraction",
            disabled=disabled_tether,
        )
        st.caption(
            "Power architecture determines whether external supply mass is excluded or onboard power/energy mass is included."
        )
        st.form_submit_button("Apply Power Updates", type="primary")

with advanced_legacy_tab.expander("Measurement controls", expanded=False):
    st.selectbox(
        "Measurement setup",
        list(measurement_setups.keys()),
        key="measurement_key",
        format_func=lambda key: label_for(key, measurement_setups[key]),
    )
    revert_section_button("Measurement", defaults)
    section_override_status("Measurement", defaults)
    with st.form("measurement_form"):
        c1, c2, c3 = st.columns(3)
        c1.number_input(
            "Force noise floor (N) - editable assumption",
            min_value=0.0,
            format="%.6g",
            key="force_noise",
        )
        c2.number_input(
            "EMI/noise penalty factor - editable assumption",
            min_value=0.0,
            format="%.6g",
            key="emi_penalty",
        )
        c3.metric(
            "Effective noise - derived", f"{sol.measurement.effective_noise_N:,.3g} N"
        )
        st.form_submit_button("Apply Measurement Updates", type="primary")

with advanced_legacy_tab.expander("Advanced overrides", expanded=False):
    revert_section_button("Advanced", defaults)
    section_override_status("Advanced", defaults)
    with st.form("advanced_form"):
        c1, c2, c3 = st.columns(3)
        c1.number_input(
            "Max current density (A/m^2)",
            min_value=1.0,
            format="%.6g",
            key="max_current_density",
        )
        c2.number_input(
            "Max total current (A)", min_value=1.0, format="%.6g", key="max_current"
        )
        c3.number_input(
            "Max voltage (V)", min_value=1.0, format="%.6g", key="max_voltage"
        )
        c1.number_input(
            "Max ohmic power (W)", min_value=1.0, format="%.6g", key="max_ohmic_power"
        )
        c2.number_input(
            "Max total power (W)", min_value=1.0, format="%.6g", key="max_total_power"
        )
        c3.number_input(
            "Max onboard gross mass (kg)",
            min_value=1.0,
            format="%.6g",
            key="max_gross_mass",
        )
        st.form_submit_button("Apply Advanced Overrides", type="primary")

(
    overview_tab,
    force_tab,
    hover_tab,
    mass_tab,
    measurement_tab,
    scaling_tab,
    assumptions_tab,
) = advanced_legacy_tab.tabs(
    [
        "Overview",
        "Force and Pressure",
        "Hover Tiers",
        "Mass and Power",
        "Measurement Confidence",
        "Scaling Projection",
        "Assumptions and Warnings",
    ]
)

with overview_tab:
    st.subheader("Prototype Selection Summary")
    cols = st.columns(4)
    render_metric_card(cols[0], "Prototype diameter", f"{sol.config.diameter_m:,.2f} m")
    render_metric_card(cols[1], "Active area", f"{sol.active_area_m2:,.3f} m^2")
    render_metric_card(
        cols[2], f"{mode_note.title()} pressure density", f"{sol.pressure_Pa:,.2f} Pa"
    )
    render_metric_card(
        cols[3], "B-odd force (secondary)", f"{sol.measurement.b_odd_force_N:,.3f} N"
    )

    cols = st.columns(4)
    render_metric_card(
        cols[0], "Lift mass equivalent", f"{sol.hover.lift_mass_equivalent_kg:,.3f} kg"
    )
    render_metric_card(
        cols[1], "Power required", money_power(sol.total_external_power_W)
    )
    render_metric_card(
        cols[2], "Tethered hover status", status_label(sol.hover.tethered_hover)
    )
    render_metric_card(
        cols[3],
        "Untethered hover status",
        status_label(sol.hover.burst_untethered_hover),
    )

    st.metric("Main bottleneck", main_bottleneck)
    st.caption(
        f"Workflow: {label_for(st.session_state['test_goal_key'], goal)} | {label_for(st.session_state['scale_key'], scale)} | "
        f"{label_for(st.session_state['power_key'], power_arch)} | {label_for(st.session_state['plasma_key'], plasma)} | "
        f"{label_for(st.session_state['magnetic_key'], magnetic)} | {label_for(st.session_state['current_key'], current_drive)}"
    )

    with st.expander("Small preset sweep", expanded=False):
        st.caption(
            f"Optimization target selected: {st.session_state['optimization_target']}. This sweep is a coarse ranking aid, not a design optimizer."
        )
        if st.button("Run small optimizer"):
            try:
                small_optimizer_target = st.session_state["optimization_target"]
                results = grid_search(
                    cfg,
                    diameters_m=[0.3, 0.5, 1.0, 2.0],
                    B_T_values=[
                        max(0.01, st.session_state["B"] * 0.75),
                        st.session_state["B"],
                        min(20.0, st.session_state["B"] * 1.25),
                    ],
                    sigma_values=[
                        max(1.0e-8, st.session_state["sigma"] * 0.25),
                        st.session_state["sigma"],
                        st.session_state["sigma"] * 2.0,
                    ],
                    delta_values=[
                        max(1.0e-6, st.session_state["delta"] * 0.5),
                        st.session_state["delta"],
                        st.session_state["delta"] * 2.0,
                    ],
                    pressure_targets_Pa=[
                        10,
                        100,
                        max(1.0, min(sol.pressure_Pa, UI_NUMERIC_CAP)),
                    ],
                    objective=grid_search_objective_from_target(small_optimizer_target),
                )
                results = rank_small_optimizer_results(results, small_optimizer_target)
                rows = [solution_summary(s) for s in results[:80]]
                df = pd.DataFrame(rows)
                st.dataframe(df.head(20), width="stretch")
                fig = px.scatter(
                    df,
                    x="total_power_W",
                    y="thrust_N",
                    color="hover_tier",
                    hover_data=["diameter_m", "B_T", "sigma_S_m", "delta_m", "flags"],
                )
                show_chart(fig)
                frontier = pareto_filter(results)
                st.write(f"Pareto frontier candidates: {len(frontier)}")
            except Exception as exc:
                st.warning(
                    "The small optimizer was skipped for this infeasible corner case. "
                    f"Adjust pressure/current, conductivity, field, or thickness and try again. ({type(exc).__name__})"
                )

with force_tab:
    st.subheader("Force and Pressure")
    label_prefix = "Predicted" if mode_note == "predicted" else "Required"
    detail_rows = pd.DataFrame(
        [
            {
                "quantity": f"{label_prefix} pressure density",
                "value": sol.pressure_Pa,
                "unit": "Pa",
            },
            {"quantity": f"{label_prefix} thrust", "value": sol.thrust_N, "unit": "N"},
            {
                "quantity": "Required current density",
                "value": sol.required_current_density_A_m2,
                "unit": "A/m^2",
            },
            {"quantity": "Required total current", "value": sol.current_A, "unit": "A"},
            {
                "quantity": "Required electric field",
                "value": sol.electric_field_V_m,
                "unit": "V/m",
            },
            {"quantity": "Required voltage", "value": sol.voltage_V, "unit": "V"},
            {
                "quantity": "Required ohmic power",
                "value": sol.ohmic_power_W,
                "unit": "W",
            },
            {
                "quantity": "Total external/electrical power",
                "value": sol.total_external_power_W,
                "unit": "W",
            },
            {
                "quantity": "sigma B^2 delta",
                "value": st.session_state["sigma"]
                * st.session_state["B"]
                * st.session_state["B"]
                * st.session_state["delta"],
                "unit": "S*T^2",
            },
        ]
    )
    st.dataframe(detail_rows, width="stretch", hide_index=True)
    if mode_note == "predicted":
        st.caption(
            "Prediction mode converts the entered current into pressure using the existing MHD pressure equation, then reuses the standard solver."
        )
    else:
        st.caption(
            "Target mode solves required current density, total current, voltage, and power for the selected pressure or hover requirement."
        )

with hover_tab:
    st.subheader("Hover Tier Gaps")
    tiers = hover_rows(sol)
    st.dataframe(tiers, width="stretch", hide_index=True)
    fig = px.bar(
        tiers,
        x="tier",
        y="mass_gap_kg",
        color="status",
        title="Mass gap by hover tier",
        labels={"mass_gap_kg": "mass gap (kg)", "tier": ""},
    )
    show_chart(fig)
    st.caption(
        "Mass gap is computed from the force margin using standard gravity. Sustained hover also requires duration >= 60 s."
    )

with mass_tab:
    st.subheader("Mass and Power Breakdown")
    st.caption(
        "Legacy exploratory mass and power accounting from the reduced-order solver; not authoritative v3 burden closure."
    )
    mass_df = mass_breakdown_rows(sol)
    power_df = power_breakdown_rows(sol)
    c1, c2 = st.columns(2)
    with c1:
        st.dataframe(mass_df, width="stretch", hide_index=True)
        fig = px.bar(
            mass_df[mass_df["kind"] == "component"],
            x="item",
            y="mass_kg",
            title="Mass components",
            labels={"mass_kg": "mass (kg)", "item": ""},
        )
        show_chart(fig)
    with c2:
        st.dataframe(power_df, width="stretch", hide_index=True)
        fig = px.bar(
            power_df,
            x="item",
            y="power_W",
            title="Power components",
            labels={"power_W": "power (W)", "item": ""},
        )
        show_chart(fig)

with measurement_tab:
    st.subheader("Legacy Secondary B-Reversal Diagnostic")
    st.info(
        "The primary confirmatory estimator is F_BI from randomized complete four-state B/I blocks. This legacy view is retained only as a secondary fixed-current decomposition."
    )
    force_plus = sol.thrust_N
    force_minus = -sol.thrust_N
    measurement_rows = pd.DataFrame(
        [
            {"quantity": "F(+B)", "value": f"{force_plus:,.6g}", "unit": "N"},
            {"quantity": "F(-B)", "value": f"{force_minus:,.6g}", "unit": "N"},
            {
                "quantity": "F_B_odd = [F(+B) - F(-B)] / 2",
                "value": f"{sol.measurement.b_odd_force_N:,.6g}",
                "unit": "N",
            },
            {
                "quantity": "F_even = [F(+B) + F(-B)] / 2",
                "value": f"{sol.measurement.b_even_force_N:,.6g}",
                "unit": "N",
            },
            {
                "quantity": "Effective noise floor",
                "value": f"{sol.measurement.effective_noise_N:,.6g}",
                "unit": "N",
            },
            {"quantity": "SNR", "value": f"{sol.measurement.snr:,.6g}", "unit": "-"},
            {
                "quantity": "Measurement confidence",
                "value": sol.measurement.classification,
                "unit": "-",
            },
        ]
    )
    st.dataframe(measurement_rows, width="stretch", hide_index=True)
    st.warning(
        "Current implementation assumes B-odd force equals modeled MHD thrust and F(-B) is the sign-reversed counterpart."
    )
    st.caption(
        "Fixed-current B-odd helps diagnose EHD, heating, convection, and wiring-force artifacts, but it is not the primary interaction estimator."
    )

with scaling_tab:
    st.subheader("Scaling Projection")
    scale_rows = scaling_table(
        list(exploration_diameter_values),
        [125, 1250],
        active_fraction=st.session_state["active_fraction"],
    )
    scale_df = pd.DataFrame(scale_rows)
    st.dataframe(scale_df, width="stretch", hide_index=True)
    chart_df = scale_df.melt(
        id_vars=["diameter_m"],
        value_vars=["lift_mass_at_125_Pa_kg", "lift_mass_at_1250_Pa_kg"],
        var_name="pressure_target",
        value_name="lift_mass_equivalent_kg",
    )
    chart_df["pressure_target"] = chart_df["pressure_target"].map(
        {
            "lift_mass_at_125_Pa_kg": "125 Pa reference",
            "lift_mass_at_1250_Pa_kg": "1250 Pa reference",
        }
    )
    fig = px.line(
        chart_df,
        x="diameter_m",
        y="lift_mass_equivalent_kg",
        color="pressure_target",
        markers=True,
        title="Lift mass equivalent vs diameter",
        labels={
            "diameter_m": "diameter (m)",
            "lift_mass_equivalent_kg": "lift mass equivalent (kg)",
        },
    )
    apply_diameter_axis(
        fig, diameter_exploration_max_m, st.session_state["use_log_diameter_axis"]
    )
    show_chart(fig)
    pressure_df = pd.DataFrame(
        [
            {"pressure_density_Pa": 125, "meaning": "10 m / 1000 kg hover reference"},
            {
                "pressure_density_Pa": 1250,
                "meaning": "10 m / 10,000 kg hover reference",
            },
            {
                "pressure_density_Pa": sol.pressure_Pa,
                "meaning": "current target or predicted case",
            },
        ]
    )
    st.dataframe(pressure_df, width="stretch", hide_index=True)
    st.info(
        "0.3-4 m remains the prototype/test-article range. Larger entries are scaling or extrapolation references only."
    )

with assumptions_tab:
    st.subheader("Assumptions, Flags, and Warnings")
    st.warning(
        "Existing solver, optimizer, heatmap, and recipe outputs are legacy/idealized exploratory calculations, not authoritative v3 rankings, build authorization, or accepted confirmatory performance."
    )
    st.warning(
        "Ideal/manual preset values are idealized assumptions, not validated engineering claims."
    )
    st.warning(
        "Pressure density is not proof of practical flight without artifact controls, conductivity evidence, and power accounting."
    )
    st.info(
        "Tethered mode excludes external power supply mass but includes configured tether loss and supported tether mass."
    )
    st.info(
        "Untethered mode includes onboard power and energy mass in the mass-power closure loop."
    )
    st.info(
        "Randomized four-state F_BI is required for primary confirmation; fixed-current B-odd remains a secondary decomposition for artifact diagnosis."
    )
    st.write("Selected calculation mode:")
    st.write(st.session_state["calculation_mode"])
    st.write(
        "Editable assumptions with manual overrides are shown in the main control panels above."
    )
    if risk_flags:
        st.write("Preset risk flags:")
        st.write(", ".join(risk_flags))
    if sol.flags:
        st.write("Solver flags:")
        st.write(", ".join(sol.flags))
    st.write("Dominant bottleneck:")
    st.write(main_bottleneck)
    baseline_ux_scorecard = evaluate_ux_scorecard(pre_cleanup_ux_context())
    current_ux_scorecard = evaluate_ux_scorecard(current_app_ux_context())
    with st.expander("UX scorecard", expanded=False):
        score_columns = st.columns(3)
        score_columns[0].metric(
            "Current UX score", f"{current_ux_scorecard.total_score}/100"
        )
        score_columns[1].metric(
            "Pre-cleanup baseline", f"{baseline_ux_scorecard.total_score}/100"
        )
        score_columns[2].metric(
            "Heuristic improvement",
            f"+{current_ux_scorecard.total_score - baseline_ux_scorecard.total_score}",
        )
        st.caption(
            "Deterministic internal heuristic for regression guidance; this is not a user survey or empirical usability score."
        )
        st.dataframe(
            pd.DataFrame(scorecard_category_rows(current_ux_scorecard)),
            width="stretch",
            hide_index=True,
        )
        st.markdown("**Baseline top issues used for this cleanup**")
        st.dataframe(
            pd.DataFrame(scorecard_issue_rows(baseline_ux_scorecard, limit=10)),
            width="stretch",
            hide_index=True,
        )
        if current_ux_scorecard.issues:
            st.markdown("**Remaining heuristic issues**")
            st.dataframe(
                pd.DataFrame(scorecard_issue_rows(current_ux_scorecard, limit=10)),
                width="stretch",
                hide_index=True,
            )
        else:
            st.success("No deterministic heuristic issues remain.")
    with st.expander("State audit", expanded=False):
        selected_audit_candidate = (
            selected_candidate if isinstance(selected_candidate, dict) else {}
        )
        current_candidate_rows = (
            parameter_df[parameter_df["current_selected"].fillna(False).astype(bool)]
            if "current_selected" in parameter_df
            else pd.DataFrame()
        )
        current_candidate_audit = (
            current_candidate_rows.iloc[0].to_dict()
            if not current_candidate_rows.empty
            else {}
        )
        st.json(
            {
                "current_design_signature": repr(design_signature),
                "manual_override_keys": manual_override_keys_against(defaults),
                "diameter_exploration_range": st.session_state[
                    "diameter_exploration_range"
                ],
                "diameter_exploration_max_m": diameter_exploration_max_m,
                "mass_scaling_mode": st.session_state["mass_scaling_mode"],
                "live_design_diameter_m": sol.config.diameter_m,
                "live_active_area_m2": sol.active_area_m2,
                "live_lift_mass_equivalent_kg": sol.hover.lift_mass_equivalent_kg,
                "live_tethered_hover_margin_kg": kg_margin(
                    sol.hover.force_margin_tethered_N
                ),
                "live_B_T": sol.config.B_T,
                "live_total_power_W": sol.total_external_power_W,
                "candidate_current_diameter_m": current_candidate_audit.get(
                    "diameter_m"
                ),
                "candidate_current_active_area_m2": current_candidate_audit.get(
                    "active_area_m2"
                ),
                "candidate_current_lift_mass_equivalent_kg": current_candidate_audit.get(
                    "lift_mass_equivalent_kg"
                ),
                "candidate_current_pressure_Pa": current_candidate_audit.get(
                    "pressure_Pa"
                ),
                "candidate_current_B_T": current_candidate_audit.get("B_T"),
                "candidate_current_total_power_W": current_candidate_audit.get(
                    "total_power_W"
                ),
                "selected_candidate_id": selected_design_id,
                "selected_candidate_diameter_m": selected_audit_candidate.get(
                    "diameter_m"
                ),
            }
        )
