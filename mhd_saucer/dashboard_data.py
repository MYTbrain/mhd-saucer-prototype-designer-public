from dataclasses import dataclass, replace
from itertools import product
import math
import random
from collections.abc import Iterable, Mapping

import pandas as pd

from .constants import G0
from .cost_model import estimate_candidate_cost
from .geometry import active_area
from .mhd_force import mhd_pressure
from .objectives import metric_is_lower_better
from .presets import load_all_presets
from .scale_domain import classify_scale, diameter_grid_for_max, scale_warning_flags
from .solver import PrototypeConfig, PrototypeSolution, solve_prototype


GUARDRAIL_FLAGS = {
    "NUMERIC_OVERFLOW",
    "NONFINITE_RESULT",
    "REQUIRED_CURRENT_EXTREME",
    "REQUIRED_POWER_EXTREME",
    "CURRENT_EXTREME",
    "VOLTAGE_EXTREME",
    "INFEASIBLE_HOVER_GAP",
    "NO_CONVERGENCE",
}

__all__ = [
    "DEFAULT_HEATMAP_VIEW_PRESET",
    "HEATMAP_VIEW_PRESETS",
    "PROTOTYPE_DIAMETER_RANGE_M",
    "SCALING_REFERENCE_DIAMETER_M",
    "PARALLEL_COORDINATE_LABELS",
    "PARALLEL_DEFAULT_DIMENSIONS",
    "ParallelCoordinatesData",
    "b_sensitivity",
    "b_sigma_heatmap",
    "build_faceted_heatmaps",
    "build_heatmap_grid",
    "build_heatmap_marker_rows",
    "build_heatmap_workbench_grid",
    "build_diameter_trade_sweep",
    "build_decision_space_sample",
    "build_method_matrix",
    "build_parameter_sample",
    "build_scatter_matrix_data",
    "build_top_candidate_cards",
    "build_sensitivity_ranking",
    "classify_pareto_candidates",
    "classify_scale",
    "diameter_sweep",
    "encode_categories",
    "filter_candidates",
    "filter_heatmap_markers_to_visible_domain",
    "constant_numeric_dimensions",
    "finite_or_nan",
    "finite_plot_df",
    "finite_series_or_none",
    "has_finite_xy",
    "heatmap_view_preset",
    "heatmap_fixed_assumption_items",
    "heatmap_visible_range",
    "prototype_heatmap_ranges",
    "parallel_dimension_label",
    "prepare_parallel_coordinates_data",
    "readable_method_label",
    "rank_candidates",
    "safe_marker_size",
    "safe_signed_log10_series",
    "sanitize_for_plotly_scatter",
    "select_best_method_combination",
    "select_top_parallel_candidates",
    "safe_metric",
    "select_heatmap_facet_values",
    "summarize_best_candidate",
    "summarize_hover_margin",
    "summarize_infeasible_cells",
    "summarize_method_matrix",
    "should_show_heatmap_cell_labels",
    "build_method_parameter_sample",
    "sigma_sensitivity",
    "with_hover_margin_columns",
]

PARAMETER_VARIABLES = ("diameter_m", "B_T", "sigma_S_m", "delta_m", "eta")
SENSITIVITY_VARIABLES = (
    "diameter_m",
    "B_T",
    "sigma_S_m",
    "delta_m",
    "eta",
    "active_area_fraction",
    "pressure_Pa",
)
PARALLEL_DEFAULT_DIMENSIONS = (
    "diameter_m",
    "B_T",
    "sigma_S_m",
    "delta_m",
    "eta",
    "pressure_Pa",
    "current_density_A_m2",
    "voltage_V",
    "total_power_kW",
    "lift_mass_equivalent_kg",
    "lift_kg_per_kW",
    "tethered_hover_margin_kg",
    "untethered_hover_margin_kg",
)
PARALLEL_COORDINATE_LABELS = {
    "diameter_m": "Diameter (m)",
    "log_diameter_m": "log Diameter (m)",
    "B_T": "B field (T)",
    "sigma_S_m": "Conductivity σ (S/m)",
    "delta_m": "Thickness δ (m)",
    "eta": "Coupling η",
    "pressure_Pa": "Pressure (Pa)",
    "current_density_A_m2": "Current density (A/m²)",
    "voltage_V": "Voltage (V)",
    "total_power_kW": "Power (kW)",
    "lift_mass_equivalent_kg": "Lift eq. (kg)",
    "lift_kg_per_kW": "Lift/kW (kg/kW)",
    "tethered_hover_gap_kg": "Legacy tethered shortfall field (kg)",
    "untethered_hover_gap_kg": "Legacy untethered shortfall field (kg)",
    "tethered_hover_margin_kg": "Tethered hover margin (kg)",
    "untethered_hover_margin_kg": "Untethered hover margin (kg)",
    "active_area_fraction": "Active area fraction",
    "log_current_density_A_m2": "log Current density (A/m²)",
    "log_voltage_V": "log Voltage (V)",
    "log_total_power_kW": "log Power (kW)",
    "log_tethered_hover_gap_kg": "log legacy tethered shortfall",
    "log_untethered_hover_gap_kg": "log legacy untethered shortfall",
}
PARALLEL_LOG_DIMENSIONS = {
    "diameter_m": "log_diameter_m",
    "current_density_A_m2": "log_current_density_A_m2",
    "voltage_V": "log_voltage_V",
    "total_power_kW": "log_total_power_kW",
    "tethered_hover_gap_kg": "log_tethered_hover_gap_kg",
    "untethered_hover_gap_kg": "log_untethered_hover_gap_kg",
}
PARALLEL_LOWER_IS_BETTER = {
    "diameter_m",
    "current_density_A_m2",
    "voltage_V",
    "total_power_kW",
    "tethered_hover_gap_kg",
    "untethered_hover_gap_kg",
}


@dataclass
class ParallelCoordinatesData:
    dataframe: pd.DataFrame
    dimensions: tuple[str, ...]
    hidden_constants: tuple[str, ...]
    transformed_dimensions: tuple[str, ...]

    @property
    def has_enough_dimensions(self) -> bool:
        return len(self.dimensions) >= 3 and not self.dataframe.empty


HEATMAP_WORKBENCH_VARIABLES = (
    "diameter_m",
    "B_T",
    "sigma_S_m",
    "delta_m",
    "eta",
    "active_area_fraction",
    "dry_mass_kg",
    "pressure_Pa",
)
HEATMAP_WORKBENCH_METRICS = (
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
)
HEATMAP_FACET_VARIABLES = (
    "delta_m",
    "eta",
    "diameter_m",
    "plasma_method",
    "magnetic_system",
    "current_drive",
    "power_architecture",
)
DEFAULT_HEATMAP_VIEW_PRESET = "B vs sigma: lift/kW"
HEATMAP_VIEW_PRESETS: dict[str, dict[str, str | bool | None]] = {
    "B vs sigma: power gate": {
        "mode": "numeric",
        "x_variable": "B_T",
        "y_variable": "sigma_S_m",
        "color_metric": "total_power_kW",
        "contour_metric": "lift_mass_equivalent_kg",
        "facet_variable": "delta_m",
        "log_axes": False,
    },
    DEFAULT_HEATMAP_VIEW_PRESET: {
        "mode": "numeric",
        "x_variable": "B_T",
        "y_variable": "sigma_S_m",
        "color_metric": "lift_kg_per_kW",
        "contour_metric": "total_power_kW",
        "facet_variable": "delta_m",
        "log_axes": False,
    },
    "B vs sigma: tethered hover margin": {
        "mode": "numeric",
        "x_variable": "B_T",
        "y_variable": "sigma_S_m",
        "color_metric": "tethered_hover_margin_kg",
        "contour_metric": "total_power_kW",
        "facet_variable": "delta_m",
        "log_axes": False,
    },
    "D vs B: tethered hover margin": {
        "mode": "numeric",
        "x_variable": "diameter_m",
        "y_variable": "B_T",
        "color_metric": "tethered_hover_margin_kg",
        "contour_metric": "total_power_kW",
        "facet_variable": "power_architecture",
        "log_axes": False,
    },
    "D vs sigma: tethered hover margin": {
        "mode": "numeric",
        "x_variable": "diameter_m",
        "y_variable": "sigma_S_m",
        "color_metric": "tethered_hover_margin_kg",
        "contour_metric": "total_power_kW",
        "facet_variable": "B_T",
        "log_axes": False,
    },
    "delta vs eta: tethered hover margin": {
        "mode": "numeric",
        "x_variable": "delta_m",
        "y_variable": "eta",
        "color_metric": "tethered_hover_margin_kg",
        "contour_metric": "total_power_kW",
        "facet_variable": "B_T",
        "log_axes": False,
    },
    "Active area vs dry mass: tethered hover margin": {
        "mode": "numeric",
        "x_variable": "active_area_fraction",
        "y_variable": "dry_mass_kg",
        "color_metric": "tethered_hover_margin_kg",
        "contour_metric": "total_power_kW",
        "facet_variable": "diameter_m",
        "log_axes": False,
    },
    "D vs sigma: power": {
        "mode": "numeric",
        "x_variable": "diameter_m",
        "y_variable": "sigma_S_m",
        "color_metric": "total_power_kW",
        "contour_metric": "lift_kg_per_kW",
        "facet_variable": "B_T",
        "log_axes": False,
    },
    "D vs B: lift equivalent": {
        "mode": "numeric",
        "x_variable": "diameter_m",
        "y_variable": "B_T",
        "color_metric": "lift_mass_equivalent_kg",
        "contour_metric": "total_power_kW",
        "facet_variable": "sigma_S_m",
        "log_axes": False,
    },
    "D vs eta: lift per kW": {
        "mode": "numeric",
        "x_variable": "diameter_m",
        "y_variable": "eta",
        "color_metric": "lift_kg_per_kW",
        "contour_metric": "total_power_kW",
        "facet_variable": "B_T",
        "log_axes": False,
    },
    "D vs delta: tethered hover margin": {
        "mode": "numeric",
        "x_variable": "diameter_m",
        "y_variable": "delta_m",
        "color_metric": "tethered_hover_margin_kg",
        "contour_metric": "total_power_kW",
        "facet_variable": "eta",
        "log_axes": False,
    },
    "D vs active area: tethered hover margin": {
        "mode": "numeric",
        "x_variable": "diameter_m",
        "y_variable": "active_area_fraction",
        "color_metric": "tethered_hover_margin_kg",
        "contour_metric": "total_power_kW",
        "facet_variable": "dry_mass_kg",
        "log_axes": False,
    },
    "D vs B: untethered hover margin": {
        "mode": "numeric",
        "x_variable": "diameter_m",
        "y_variable": "B_T",
        "color_metric": "untethered_hover_margin_kg",
        "contour_metric": "total_power_kW",
        "facet_variable": "power_architecture",
        "log_axes": False,
    },
    "D vs sigma: estimated cost": {
        "mode": "numeric",
        "x_variable": "diameter_m",
        "y_variable": "sigma_S_m",
        "color_metric": "estimated_build_cost_usd",
        "contour_metric": "total_power_kW",
        "facet_variable": "B_T",
        "log_axes": False,
    },
    "delta vs sigma: current density": {
        "mode": "numeric",
        "x_variable": "delta_m",
        "y_variable": "sigma_S_m",
        "color_metric": "current_density_A_m2",
        "contour_metric": "total_power_kW",
        "facet_variable": "B_T",
        "log_axes": False,
    },
    "eta vs delta: lift efficiency": {
        "mode": "numeric",
        "x_variable": "eta",
        "y_variable": "delta_m",
        "color_metric": "lift_kg_per_kW",
        "contour_metric": "total_power_kW",
        "facet_variable": "sigma_S_m",
        "log_axes": False,
    },
    "Method matrix: plasma x magnet": {
        "mode": "method_matrix",
        "x_variable": "B_T",
        "y_variable": "sigma_S_m",
        "color_metric": "lift_kg_per_kW",
        "contour_metric": "total_power_kW",
        "facet_variable": None,
        "log_axes": False,
    },
}


def heatmap_view_preset(
    name: str = DEFAULT_HEATMAP_VIEW_PRESET,
) -> dict[str, str | bool | None]:
    """Return an isolated, validated Heatmap Workbench preset definition."""
    selected = name if name in HEATMAP_VIEW_PRESETS else DEFAULT_HEATMAP_VIEW_PRESET
    return dict(HEATMAP_VIEW_PRESETS[selected])


DECISION_OBJECTIVES = {
    "maximize_lift_per_kW": ("lift_kg_per_kW", False),
    "maximize_lift": ("lift_mass_equivalent_kg", False),
    "minimize_total_power": ("total_power_kW", True),
    "minimize_diameter": ("diameter_m", True),
    "minimize_tethered_hover_gap": ("tethered_hover_gap_kg", True),
    "minimize_untethered_hover_gap": ("untethered_hover_gap_kg", True),
    "maximize_tethered_hover_margin": ("tethered_hover_margin_kg", False),
    "maximize_untethered_hover_margin": ("untethered_hover_margin_kg", False),
    "balanced_build_candidate": ("balanced_score", False),
    "minimize_estimated_build_cost": ("estimated_build_cost_usd", True),
    "maximize_lift_per_1000_usd": ("lift_kg_per_1000_usd", False),
    "minimize_cost_per_lift_kg": ("cost_per_lift_kg", True),
    "maximize_lift_kw_cost_blended": ("lift_kw_cost_score", False),
    "balanced_first_build": ("balanced_first_build_score", False),
}
DEFAULT_DIAMETER_GRID = (0.3, 0.5, 1.0, 2.0, 4.0)
PROTOTYPE_DIAMETER_RANGE_M = (0.3, 4.0)
SCALING_REFERENCE_DIAMETER_M = 10.0
METHOD_COLUMNS = (
    "test_goal",
    "prototype_scale",
    "calculation_mode",
    "power_architecture",
    "plasma_method",
    "magnetic_system",
    "current_drive",
    "objective_used",
)
DEFAULT_PARAMETER_RANGES = {
    "diameter_m": PROTOTYPE_DIAMETER_RANGE_M,
    "B_T": (0.1, 1.5),
    "sigma_S_m": (0.1, 100.0),
    "delta_m": (0.01, 0.5),
    "eta": (0.05, 0.8),
    "active_area_fraction": (0.05, 1.0),
    "dry_mass_kg": (0.1, 200.0),
    "pressure_Pa": (1.0, 1000.0),
}


def prototype_heatmap_ranges(
    variable_ranges: Mapping[str, tuple[float, float]] | None = None,
) -> dict[str, tuple[float, float]]:
    """Return heatmap ranges, defaulting diameter to the prototype domain."""
    ranges = dict(DEFAULT_PARAMETER_RANGES)
    if variable_ranges:
        ranges.update(variable_ranges)
    diameter_low, diameter_high = ranges.get("diameter_m", PROTOTYPE_DIAMETER_RANGE_M)
    diameter_low = max(0.3, finite_or_nan(diameter_low))
    diameter_high = min(100.0, finite_or_nan(diameter_high))
    if (
        not math.isfinite(diameter_low)
        or not math.isfinite(diameter_high)
        or diameter_high < diameter_low
    ):
        ranges["diameter_m"] = PROTOTYPE_DIAMETER_RANGE_M
    else:
        ranges["diameter_m"] = (diameter_low, diameter_high)
    return ranges


def heatmap_visible_range(
    variable: str,
    variable_ranges: Mapping[str, tuple[float, float]] | None = None,
) -> tuple[float, float]:
    ranges = prototype_heatmap_ranges(variable_ranges)
    low, high = ranges.get(variable, DEFAULT_PARAMETER_RANGES.get(variable, (0.0, 1.0)))
    low_value = finite_or_nan(low)
    high_value = finite_or_nan(high)
    if (
        not math.isfinite(low_value)
        or not math.isfinite(high_value)
        or math.isclose(low_value, high_value)
    ):
        return DEFAULT_PARAMETER_RANGES.get(variable, (0.0, 1.0))
    return (min(low_value, high_value), max(low_value, high_value))


def should_show_heatmap_cell_labels(
    requested: bool, grid_resolution: int, max_resolution: int = 15
) -> bool:
    return bool(requested and 0 < int(grid_resolution) <= int(max_resolution))


def heatmap_fixed_assumption_items(
    current_values: Mapping[str, object],
    x_variable: str,
    y_variable: str,
    facet_variable: str | None = None,
    method_context: Mapping[str, object] | None = None,
) -> list[tuple[str, object]]:
    """Return held numeric assumptions followed by the active method path."""
    varied = {x_variable, y_variable}
    if facet_variable:
        varied.add(facet_variable)
    ordered_variables = (
        "pressure_Pa",
        "diameter_m",
        "B_T",
        "sigma_S_m",
        "delta_m",
        "eta",
        "active_area_fraction",
    )
    items = [
        (key, current_values[key])
        for key in ordered_variables
        if key in current_values and key not in varied
    ]
    if method_context:
        items.extend((key, value) for key, value in method_context.items())
    return items


def is_infeasible(solution: PrototypeSolution) -> bool:
    return any(flag in GUARDRAIL_FLAGS for flag in solution.flags)


def solution_dashboard_row(
    solution: PrototypeSolution, **extra: float | str | bool
) -> dict:
    infeasible = is_infeasible(solution)
    total_power = (
        solution.total_external_power_W
        if math.isfinite(solution.total_external_power_W) and not infeasible
        else float("nan")
    )
    ohmic_power = (
        solution.ohmic_power_W
        if math.isfinite(solution.ohmic_power_W) and not infeasible
        else float("nan")
    )
    tether_margin_kg = (
        solution.hover.force_margin_tethered_N / G0
        if math.isfinite(solution.hover.force_margin_tethered_N)
        else float("nan")
    )
    untethered_margin_kg = (
        solution.hover.force_margin_untethered_N / G0
        if math.isfinite(solution.hover.force_margin_untethered_N)
        else float("nan")
    )
    tether_gap_kg = (
        -tether_margin_kg if math.isfinite(tether_margin_kg) else float("nan")
    )
    untethered_gap_kg = (
        -untethered_margin_kg if math.isfinite(untethered_margin_kg) else float("nan")
    )
    scale = classify_scale(solution.config.diameter_m)
    display_flags = list(solution.flags)
    display_flags.extend(
        flag
        for flag in scale_warning_flags(solution.config.diameter_m)
        if flag not in display_flags
    )
    if (
        solution.config.diameter_m > 4.0
        and extra.get("mass_scaling_mode") == "Fixed current mass"
    ):
        display_flags.append("FIXED_MASS_LARGE_SCALE")
    row = {
        "diameter_m": solution.config.diameter_m,
        "scale_class": scale.key,
        "scale_class_label": scale.label,
        "active_area_fraction": solution.config.active_area_fraction,
        "active_area_m2": solution.active_area_m2,
        "dry_mass_kg": solution.config.dry_mass_kg,
        "margin_fraction": solution.config.margin_fraction,
        "instrumentation_mass_kg": solution.config.instrumentation_mass_kg,
        "plasma_system_mass_kg": solution.config.plasma_system_mass_kg,
        "current_drive_mass_kg": solution.config.current_drive_mass_kg,
        "field_system_mass_kg": solution.field_mass_kg,
        "thermal_mass_kg": solution.thermal_mass_kg,
        "onboard_power_mass_kg": solution.onboard_power_mass_kg,
        "tether_supported_mass_kg": solution.mass_breakdown.tether_supported_mass_kg,
        "power_buffer_mass_kg": solution.mass_breakdown.power_buffer_mass_kg,
        "margin_mass_kg": solution.mass_breakdown.margin_mass_kg,
        "tethered_onboard_mass_kg": solution.tethered_onboard_mass_kg,
        "untethered_gross_mass_kg": solution.untethered_gross_mass_kg,
        "duration_s": solution.config.duration_s,
        "solver_power_architecture": solution.config.power_architecture,
        "current_path_m": solution.config.current_path_m,
        "specific_energy_Wh_kg": solution.config.specific_energy_Wh_kg,
        "specific_power_W_kg": solution.config.specific_power_W_kg,
        "power_electronics_specific_power_W_kg": (
            solution.config.power_electronics_specific_power_W_kg
        ),
        "max_current_density_A_m2": solution.config.max_current_density_A_m2,
        "max_voltage_V": solution.config.max_voltage_V,
        "force_noise_N": solution.config.force_noise_N,
        "emi_penalty_factor": solution.config.emi_penalty_factor,
        "tether_length_m": solution.config.tether_length_m,
        "tether_resistance_ohm_per_m": solution.config.tether_resistance_ohm_per_m,
        "tether_linear_mass_kg_m": solution.config.tether_linear_mass_kg_m,
        "tether_supported_fraction": solution.config.tether_supported_fraction,
        "idealized_used": solution.config.idealized_used,
        "B_T": solution.config.B_T,
        "sigma_S_m": solution.config.sigma_S_m,
        "delta_m": solution.config.interaction_thickness_m,
        "eta": solution.config.coupling_efficiency,
        "theta_rad": solution.config.theta_rad,
        "field_mass_coefficient_kg_per_T_m2": (
            solution.config.field_mass_coefficient_kg_per_T_m2
        ),
        "coil_power_coefficient_W_per_T2_m2": (
            solution.config.coil_power_coefficient_W_per_T2_m2
        ),
        "field_volume_factor_m": solution.config.field_volume_factor_m,
        "solve_hover_pressure": solution.config.solve_hover_pressure,
        "max_current_A": solution.config.max_current_A,
        "max_ohmic_power_W": solution.config.max_ohmic_power_W,
        "max_total_power_W": solution.config.max_total_power_W,
        "max_onboard_gross_mass_kg": solution.config.max_onboard_gross_mass_kg,
        "max_magnetic_pressure_Pa": solution.config.max_magnetic_pressure_Pa,
        "target_pressure_Pa": solution.config.target_pressure_Pa,
        "pressure_Pa": solution.pressure_Pa,
        "thrust_N": solution.thrust_N,
        "b_odd_force_N": solution.measurement.b_odd_force_N,
        "lift_mass_equivalent_kg": solution.hover.lift_mass_equivalent_kg,
        "total_power_W": total_power,
        "total_power_kW": total_power / 1000.0
        if math.isfinite(total_power)
        else float("nan"),
        "ohmic_power_W": ohmic_power,
        "ohmic_power_kW": ohmic_power / 1000.0
        if math.isfinite(ohmic_power)
        else float("nan"),
        "coil_power_W": solution.coil_power_W,
        "tether_power_loss_W": solution.tether_power_loss_W,
        "magnetic_pressure_Pa": solution.magnetic_pressure_Pa,
        "magnetic_energy_J": solution.magnetic_energy_J,
        "lift_kg_per_kW": solution.hover.lift_mass_equivalent_kg
        / (total_power / 1000.0)
        if total_power > 0
        else float("nan"),
        "tethered_hover_gap_kg": tether_gap_kg,
        "untethered_hover_gap_kg": untethered_gap_kg,
        "tethered_hover_margin_kg": tether_margin_kg,
        "untethered_hover_margin_kg": untethered_margin_kg,
        "tethered_hover_capable": math.isfinite(tether_margin_kg)
        and tether_margin_kg >= 0.0,
        "untethered_hover_capable": math.isfinite(untethered_margin_kg)
        and untethered_margin_kg >= 0.0,
        "current_A": solution.current_A,
        "voltage_V": solution.voltage_V,
        "required_current_density_A_m2": solution.required_current_density_A_m2,
        "current_density_A_m2": solution.required_current_density_A_m2,
        "measurement_snr": solution.measurement.snr,
        "hover_tier": solution.hover.tier,
        "bottleneck": "guardrail"
        if infeasible
        else ("hover shortfall" if tether_margin_kg < 0 else "none"),
        "infeasible": infeasible,
        "feasibility_label": "Infeasible" if infeasible else "Feasible",
        "flags": ", ".join(dict.fromkeys(display_flags)),
    }
    row.update(extra)
    row.update(estimate_candidate_cost(row))
    return row


def solve_row(config: PrototypeConfig, **extra: float | str | bool) -> dict:
    try:
        solution = solve_prototype(config)
        return solution_dashboard_row(solution, **extra)
    except Exception as exc:
        row = {
            "diameter_m": config.diameter_m,
            "scale_class": classify_scale(config.diameter_m).key,
            "scale_class_label": classify_scale(config.diameter_m).label,
            "active_area_fraction": config.active_area_fraction,
            "active_area_m2": float("nan"),
            "dry_mass_kg": config.dry_mass_kg,
            "margin_fraction": config.margin_fraction,
            "instrumentation_mass_kg": config.instrumentation_mass_kg,
            "plasma_system_mass_kg": config.plasma_system_mass_kg,
            "current_drive_mass_kg": config.current_drive_mass_kg,
            "field_system_mass_kg": float("nan"),
            "thermal_mass_kg": float("nan"),
            "onboard_power_mass_kg": float("nan"),
            "tether_supported_mass_kg": float("nan"),
            "power_buffer_mass_kg": config.power_buffer_mass_kg,
            "margin_mass_kg": float("nan"),
            "tethered_onboard_mass_kg": float("nan"),
            "untethered_gross_mass_kg": float("nan"),
            "duration_s": config.duration_s,
            "solver_power_architecture": config.power_architecture,
            "current_path_m": config.current_path_m,
            "specific_energy_Wh_kg": config.specific_energy_Wh_kg,
            "specific_power_W_kg": config.specific_power_W_kg,
            "power_electronics_specific_power_W_kg": (
                config.power_electronics_specific_power_W_kg
            ),
            "max_current_density_A_m2": config.max_current_density_A_m2,
            "max_voltage_V": config.max_voltage_V,
            "force_noise_N": config.force_noise_N,
            "emi_penalty_factor": config.emi_penalty_factor,
            "tether_length_m": config.tether_length_m,
            "tether_resistance_ohm_per_m": config.tether_resistance_ohm_per_m,
            "tether_linear_mass_kg_m": config.tether_linear_mass_kg_m,
            "tether_supported_fraction": config.tether_supported_fraction,
            "idealized_used": config.idealized_used,
            "B_T": config.B_T,
            "sigma_S_m": config.sigma_S_m,
            "delta_m": config.interaction_thickness_m,
            "eta": config.coupling_efficiency,
            "theta_rad": config.theta_rad,
            "field_mass_coefficient_kg_per_T_m2": (
                config.field_mass_coefficient_kg_per_T_m2
            ),
            "coil_power_coefficient_W_per_T2_m2": (
                config.coil_power_coefficient_W_per_T2_m2
            ),
            "field_volume_factor_m": config.field_volume_factor_m,
            "solve_hover_pressure": config.solve_hover_pressure,
            "max_current_A": config.max_current_A,
            "max_ohmic_power_W": config.max_ohmic_power_W,
            "max_total_power_W": config.max_total_power_W,
            "max_onboard_gross_mass_kg": config.max_onboard_gross_mass_kg,
            "max_magnetic_pressure_Pa": config.max_magnetic_pressure_Pa,
            "target_pressure_Pa": config.target_pressure_Pa,
            "pressure_Pa": config.target_pressure_Pa
            if config.target_pressure_Pa is not None
            else float("nan"),
            "thrust_N": float("nan"),
            "b_odd_force_N": float("nan"),
            "lift_mass_equivalent_kg": float("nan"),
            "total_power_W": float("nan"),
            "total_power_kW": float("nan"),
            "ohmic_power_W": float("nan"),
            "ohmic_power_kW": float("nan"),
            "coil_power_W": float("nan"),
            "tether_power_loss_W": float("nan"),
            "magnetic_pressure_Pa": float("nan"),
            "magnetic_energy_J": float("nan"),
            "lift_kg_per_kW": float("nan"),
            "tethered_hover_gap_kg": float("nan"),
            "untethered_hover_gap_kg": float("nan"),
            "tethered_hover_margin_kg": float("nan"),
            "untethered_hover_margin_kg": float("nan"),
            "tethered_hover_capable": False,
            "untethered_hover_capable": False,
            "current_A": float("nan"),
            "voltage_V": float("nan"),
            "required_current_density_A_m2": float("nan"),
            "current_density_A_m2": float("nan"),
            "measurement_snr": float("nan"),
            "hover_tier": "INFEASIBLE",
            "bottleneck": "exception",
            "infeasible": True,
            "feasibility_label": "Infeasible",
            "flags": ", ".join(
                [
                    f"EXCEPTION:{type(exc).__name__}",
                    *scale_warning_flags(config.diameter_m),
                ]
            ),
        }
        row.update(extra)
        row.update(estimate_candidate_cost(row))
        return row


def diameter_sweep(
    config: PrototypeConfig, diameters_m: Iterable[float]
) -> pd.DataFrame:
    rows = [
        solve_row(replace(config, diameter_m=float(diameter)), sweep="diameter")
        for diameter in diameters_m
    ]
    return pd.DataFrame(rows)


def safe_metric(value: object) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return float("nan")
    return number if math.isfinite(number) else float("nan")


def with_hover_margin_columns(candidates: pd.DataFrame) -> pd.DataFrame:
    """Return candidate rows with exact signed margin and capability fields."""

    result = candidates.copy()
    for prefix in ("tethered", "untethered"):
        gap_column = f"{prefix}_hover_gap_kg"
        margin_column = f"{prefix}_hover_margin_kg"
        capable_column = f"{prefix}_hover_capable"
        gap = pd.to_numeric(
            result.get(gap_column, pd.Series(float("nan"), index=result.index)),
            errors="coerce",
        ).replace([float("inf"), float("-inf")], float("nan"))
        existing_margin = pd.to_numeric(
            result.get(margin_column, pd.Series(float("nan"), index=result.index)),
            errors="coerce",
        ).replace([float("inf"), float("-inf")], float("nan"))
        margin = (-gap).where(gap.notna(), existing_margin)
        gap = gap.where(gap.notna(), -margin)
        result[gap_column] = gap
        result[margin_column] = margin
        result[capable_column] = margin.notna() & (margin >= 0.0)
    return result


def summarize_hover_margin(values: object) -> dict[str, object]:
    """Describe finite hover margins and provide a zero-centered color range."""

    series = (
        pd.to_numeric(pd.Series(values), errors="coerce")
        .replace(
            [float("inf"), float("-inf")],
            float("nan"),
        )
        .dropna()
    )
    if series.empty:
        return {
            "state": "unavailable",
            "message": "No finite hover-margin cells are visible.",
            "finite_count": 0,
            "minimum_kg": None,
            "maximum_kg": None,
            "color_range": None,
        }
    minimum = float(series.min())
    maximum = float(series.max())
    extent = max(abs(minimum), abs(maximum), 1.0e-9)
    if maximum < 0.0:
        state = "all_below"
        message = "All visible cells are below hover."
    elif minimum >= 0.0:
        state = "all_capable"
        message = "All visible cells are hover-capable under selected assumptions."
    else:
        state = "mixed"
        message = "Visible cells cross the 0 kg hover threshold."
    return {
        "state": state,
        "message": message,
        "finite_count": int(len(series)),
        "minimum_kg": minimum,
        "maximum_kg": maximum,
        "color_range": (-extent, extent),
    }


def finite_or_nan(value: object) -> float:
    return safe_metric(value)


def finite_series_or_none(
    series: pd.Series, positive: bool = False
) -> pd.Series | None:
    numeric = pd.to_numeric(series, errors="coerce").replace(
        [float("inf"), float("-inf")], float("nan")
    )
    if positive:
        numeric = numeric.where(numeric > 0)
    finite = numeric.dropna()
    if finite.empty:
        return None
    return numeric


def safe_marker_size(
    series: pd.Series, default_size: float = 8.0, min_size: float = 1.0
) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce").replace(
        [float("inf"), float("-inf")], float("nan")
    )
    numeric = numeric.where(numeric > 0)
    finite = numeric.dropna()
    fallback = max(float(default_size), float(min_size))
    if not finite.empty:
        fallback = max(float(finite.median()), float(min_size))
    return numeric.fillna(fallback).clip(lower=float(min_size))


def finite_plot_df(
    df: pd.DataFrame,
    columns: Iterable[str],
    positive_columns: Iterable[str] | None = None,
) -> pd.DataFrame:
    positive = set(positive_columns or [])
    plot_df = df.copy()
    mask = pd.Series(True, index=plot_df.index)
    for column in columns:
        if column not in plot_df:
            return plot_df.iloc[0:0].copy()
        numeric = pd.to_numeric(plot_df[column], errors="coerce").replace(
            [float("inf"), float("-inf")], float("nan")
        )
        plot_df[column] = numeric
        column_mask = numeric.notna()
        if column in positive:
            column_mask &= numeric > 0
        mask &= column_mask
    return plot_df[mask].copy()


def has_finite_xy(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    positive_x: bool = False,
    positive_y: bool = False,
) -> bool:
    positive_columns = []
    if positive_x:
        positive_columns.append(x_col)
    if positive_y:
        positive_columns.append(y_col)
    return not finite_plot_df(
        df, [x_col, y_col], positive_columns=positive_columns
    ).empty


def parallel_dimension_label(column: str) -> str:
    return PARALLEL_COORDINATE_LABELS.get(
        column, str(column).replace("_", " ").strip().title()
    )


def constant_numeric_dimensions(
    df: pd.DataFrame,
    dimensions: Iterable[str],
    *,
    relative_tolerance: float = 1.0e-6,
    absolute_tolerance: float = 1.0e-12,
) -> list[str]:
    constants: list[str] = []
    for column in dimensions:
        if column not in df:
            constants.append(column)
            continue
        numeric = (
            pd.to_numeric(df[column], errors="coerce")
            .replace([float("inf"), float("-inf")], float("nan"))
            .dropna()
        )
        if len(numeric) < 2:
            constants.append(column)
            continue
        low = float(numeric.min())
        high = float(numeric.max())
        scale = max(abs(low), abs(high), 1.0)
        if (high - low) <= max(
            float(absolute_tolerance), float(relative_tolerance) * scale
        ):
            constants.append(column)
    return constants


def safe_signed_log10_series(series: pd.Series) -> pd.Series:
    """Map finite values to sign(x) * log10(1 + abs(x)); non-finite values stay NaN."""
    numeric = pd.to_numeric(series, errors="coerce").replace(
        [float("inf"), float("-inf")], float("nan")
    )
    result = pd.Series(float("nan"), index=numeric.index, dtype=float)
    finite = numeric.notna()
    result.loc[finite] = numeric.loc[finite].map(
        lambda value: (
            math.copysign(math.log10(1.0 + abs(float(value))), float(value))
            if value != 0
            else 0.0
        )
    )
    return result


def _should_log_parallel_dimension(
    series: pd.Series, minimum_orders: float = 3.0
) -> bool:
    numeric = (
        pd.to_numeric(series, errors="coerce")
        .replace([float("inf"), float("-inf")], float("nan"))
        .dropna()
        .abs()
    )
    positive = numeric[numeric > 0]
    if len(positive) < 2:
        return False
    return float(positive.max()) / float(positive.min()) >= 10.0 ** float(
        minimum_orders
    )


def select_top_parallel_candidates(
    candidates: pd.DataFrame,
    rank_metric: str,
    *,
    top_n: int = 50,
    hide_infeasible: bool = True,
) -> pd.DataFrame:
    if candidates.empty:
        return candidates.copy()
    df = with_hover_margin_columns(candidates)
    if hide_infeasible and "infeasible" in df:
        df = df[~df["infeasible"].fillna(True).astype(bool)].copy()
    limit = max(1, min(int(top_n), 500))
    if rank_metric in df:
        df["_parallel_rank_metric"] = pd.to_numeric(
            df[rank_metric], errors="coerce"
        ).replace(
            [float("inf"), float("-inf")],
            float("nan"),
        )
        sort_columns = ["_parallel_rank_metric"]
        ascending = [rank_metric in PARALLEL_LOWER_IS_BETTER]
        if "diameter_m" in df:
            sort_columns.append("diameter_m")
            ascending.append(True)
        finite = df[df["_parallel_rank_metric"].notna()].sort_values(
            sort_columns, ascending=ascending, na_position="last"
        )
        nonfinite = df[df["_parallel_rank_metric"].isna()]
        df = pd.concat([finite, nonfinite], ignore_index=True)
        df = df.drop(columns=["_parallel_rank_metric"])
    else:
        df = df.reset_index(drop=True)
    df = df.head(limit).copy()
    if "rank" in df:
        df = df.drop(columns=["rank"])
    df.insert(0, "rank", range(1, len(df) + 1))
    return df


def prepare_parallel_coordinates_data(
    candidates: pd.DataFrame,
    dimensions: Iterable[str] = PARALLEL_DEFAULT_DIMENSIONS,
    *,
    rank_metric: str = "lift_kg_per_kW",
    top_n: int = 50,
    hide_infeasible: bool = True,
    show_constant_dimensions: bool = False,
    use_log_dimensions: bool = True,
    log_minimum_orders: float = 3.0,
) -> ParallelCoordinatesData:
    selected = select_top_parallel_candidates(
        candidates,
        rank_metric,
        top_n=top_n,
        hide_infeasible=hide_infeasible,
    )
    requested_dimensions = tuple(dict.fromkeys(str(column) for column in dimensions))
    constants = tuple(constant_numeric_dimensions(selected, requested_dimensions))
    visible_dimensions = list(
        requested_dimensions
        if show_constant_dimensions
        else [column for column in requested_dimensions if column not in constants]
    )
    transformed: list[str] = []
    if use_log_dimensions:
        for index, column in enumerate(list(visible_dimensions)):
            transformed_column = PARALLEL_LOG_DIMENSIONS.get(column)
            if (
                transformed_column
                and column in selected
                and _should_log_parallel_dimension(
                    selected[column],
                    minimum_orders=log_minimum_orders,
                )
            ):
                selected[transformed_column] = safe_signed_log10_series(
                    selected[column]
                )
                visible_dimensions[index] = transformed_column
                transformed.append(transformed_column)

    for column in visible_dimensions:
        if column in selected:
            selected[column] = pd.to_numeric(selected[column], errors="coerce").replace(
                [float("inf"), float("-inf")],
                float("nan"),
            )
    available_dimensions = tuple(
        column for column in visible_dimensions if column in selected
    )
    if available_dimensions:
        selected = selected.dropna(subset=list(available_dimensions)).copy()
    else:
        selected = selected.iloc[0:0].copy()
    return ParallelCoordinatesData(
        dataframe=selected,
        dimensions=available_dimensions,
        hidden_constants=constants if not show_constant_dimensions else (),
        transformed_dimensions=tuple(transformed),
    )


def sanitize_for_plotly_scatter(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    size_col: str | None = None,
    positive_x: bool = False,
    positive_y: bool = False,
    marker_size_col: str = "_marker_size",
    default_marker_size: float = 8.0,
) -> tuple[pd.DataFrame, str | None]:
    positive_columns = []
    if positive_x:
        positive_columns.append(x_col)
    if positive_y:
        positive_columns.append(y_col)
    plot_df = finite_plot_df(df, [x_col, y_col], positive_columns=positive_columns)
    if plot_df.empty:
        return plot_df, None
    if size_col and size_col in plot_df:
        plot_df[marker_size_col] = safe_marker_size(
            plot_df[size_col], default_size=default_marker_size
        )
        return plot_df, marker_size_col
    return plot_df, None


def _variable_range(
    variable: str, variable_ranges: dict[str, tuple[float, float]] | None
) -> tuple[float, float]:
    ranges = variable_ranges or {}
    low, high = ranges.get(variable, DEFAULT_PARAMETER_RANGES.get(variable, (0.0, 1.0)))
    low, high = safe_metric(low), safe_metric(high)
    if not math.isfinite(low) or not math.isfinite(high):
        low, high = DEFAULT_PARAMETER_RANGES.get(variable, (0.0, 1.0))
    if math.isclose(low, high):
        high = low * 1.0001 if low != 0 else 1.0
    return (min(low, high), max(low, high))


def _preset_numeric_range(value: object) -> tuple[float, float] | None:
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        return None
    values = [safe_metric(item) for item in value]
    if any(not math.isfinite(item) for item in values):
        return None
    return (min(values), max(values))


def _method_variable_ranges(
    method_context: Mapping[str, object],
    variable_ranges: dict[str, tuple[float, float]] | None,
    preset_catalog: Mapping[str, object],
) -> dict[str, tuple[float, float]]:
    """Return shared ranges with method-specific physics ranges replaced.

    The decision-space caller supplies ranges for the currently selected method.
    Reusing those ranges for every method path can, for example, give an
    unseeded-EHD row the conductivity range of a seeded plasma. Method-defining
    variables therefore come from the preset named by each row context, while
    shared geometry and target ranges remain caller-controlled.
    """

    ranges = dict(variable_ranges or {})
    range_sources = (
        ("magnetic_system", "magnetic_systems", "B_T", "B_T"),
        ("plasma_method", "plasma_methods", "sigma_S_m", "sigma_S_m"),
        (
            "plasma_method",
            "plasma_methods",
            "interaction_thickness_m",
            "delta_m",
        ),
        (
            "plasma_method",
            "plasma_methods",
            "coupling_efficiency",
            "eta",
        ),
    )
    for context_key, family_key, preset_field, variable in range_sources:
        selected = str(method_context.get(context_key, ""))
        family_payload = preset_catalog.get(family_key, {})
        if not isinstance(family_payload, Mapping):
            continue
        family = family_payload.get(family_key, {})
        if not isinstance(family, Mapping):
            continue
        record = family.get(selected, {})
        if not isinstance(record, Mapping):
            continue
        preset_range = _preset_numeric_range(record.get(preset_field))
        if preset_range is not None:
            ranges[variable] = preset_range
    return ranges


def _linear_grid(
    variable: str, count: int, variable_ranges: dict[str, tuple[float, float]] | None
) -> list[float]:
    low, high = _variable_range(variable, variable_ranges)
    count = max(1, int(count))
    if count == 1:
        return [(low + high) / 2.0]
    step = (high - low) / (count - 1)
    return [low + i * step for i in range(count)]


def _grid_values(
    variable: str,
    count: int,
    variable_ranges: dict[str, tuple[float, float]] | None,
    log_variables: Iterable[str] | None = None,
) -> list[float]:
    low, high = _variable_range(variable, variable_ranges)
    count = max(1, int(count))
    if count == 1:
        return [(low + high) / 2.0]
    if variable in set(log_variables or []) and low > 0 and high > 0:
        start = math.log10(low)
        end = math.log10(high)
        step = (end - start) / (count - 1)
        return [10 ** (start + i * step) for i in range(count)]
    return _linear_grid(variable, count, variable_ranges)


def _sample_value(
    rng: random.Random,
    variable: str,
    variable_ranges: dict[str, tuple[float, float]] | None,
) -> float:
    low, high = _variable_range(variable, variable_ranges)
    if variable in {"sigma_S_m", "delta_m"} and low > 0 and high > 0:
        return 10 ** rng.uniform(math.log10(low), math.log10(high))
    if variable == "diameter_m" and low > 0 and high / low >= 10.0:
        return 10 ** rng.uniform(math.log10(low), math.log10(high))
    return rng.uniform(low, high)


def _candidate_config(
    base_config: PrototypeConfig,
    values: dict[str, float],
    mass_scaling_mode: str,
    calculation_mode: str,
    entered_current_density_A_m2: float | None,
    entered_total_current_A: float | None,
    preset_dry_masses_by_diameter: dict[float, float] | None,
) -> PrototypeConfig:
    diameter = float(values.get("diameter_m", base_config.diameter_m))
    dry_mass = float(
        values.get(
            "dry_mass_kg",
            scaled_dry_mass(
                base_config, diameter, mass_scaling_mode, preset_dry_masses_by_diameter
            ),
        )
    )
    point_config = replace(
        base_config,
        diameter_m=diameter,
        dry_mass_kg=dry_mass,
        B_T=float(values.get("B_T", base_config.B_T)),
        sigma_S_m=float(values.get("sigma_S_m", base_config.sigma_S_m)),
        interaction_thickness_m=float(
            values.get("delta_m", base_config.interaction_thickness_m)
        ),
        coupling_efficiency=float(values.get("eta", base_config.coupling_efficiency)),
        active_area_fraction=float(
            values.get("active_area_fraction", base_config.active_area_fraction)
        ),
    )
    if "pressure_Pa" in values:
        point_config = replace(
            point_config,
            target_pressure_Pa=float(values["pressure_Pa"]),
            solve_hover_pressure=False,
        )
    if calculation_mode == "Predict thrust from entered current density":
        J = (
            entered_current_density_A_m2
            if entered_current_density_A_m2 is not None
            else 0.0
        )
        try:
            pressure = mhd_pressure(
                J,
                point_config.B_T,
                point_config.interaction_thickness_m,
                point_config.coupling_efficiency,
                point_config.theta_rad,
            )
        except (OverflowError, ValueError):
            pressure = float("nan")
        return replace(
            point_config, target_pressure_Pa=pressure, solve_hover_pressure=False
        )
    if calculation_mode == "Predict thrust from entered total current":
        current = (
            entered_total_current_A if entered_total_current_A is not None else 0.0
        )
        try:
            area = active_area(
                point_config.diameter_m, point_config.active_area_fraction
            )
            J = current / area if area > 0 else 0.0
            pressure = mhd_pressure(
                J,
                point_config.B_T,
                point_config.interaction_thickness_m,
                point_config.coupling_efficiency,
                point_config.theta_rad,
            )
        except (OverflowError, ValueError):
            pressure = float("nan")
        return replace(
            point_config, target_pressure_Pa=pressure, solve_hover_pressure=False
        )
    return point_config


def _base_parameter_values(base_config: PrototypeConfig) -> dict[str, float]:
    values = {
        "diameter_m": base_config.diameter_m,
        "B_T": base_config.B_T,
        "sigma_S_m": base_config.sigma_S_m,
        "delta_m": base_config.interaction_thickness_m,
        "eta": base_config.coupling_efficiency,
        "active_area_fraction": base_config.active_area_fraction,
        "dry_mass_kg": base_config.dry_mass_kg,
    }
    if base_config.target_pressure_Pa is not None:
        values["pressure_Pa"] = base_config.target_pressure_Pa
    return values


def _solve_candidate_row(
    base_config: PrototypeConfig,
    values: dict[str, float],
    design_id: str,
    mass_scaling_mode: str,
    calculation_mode: str,
    entered_current_density_A_m2: float | None,
    entered_total_current_A: float | None,
    preset_dry_masses_by_diameter: dict[float, float] | None,
    method_context: dict[str, str] | None = None,
    current_selected: bool = False,
    sweep: str = "parameter_space",
) -> dict:
    config = _candidate_config(
        base_config,
        values,
        mass_scaling_mode,
        calculation_mode,
        entered_current_density_A_m2,
        entered_total_current_A,
        preset_dry_masses_by_diameter,
    )
    context = method_context_with_defaults(method_context)
    return solve_row(
        config,
        design_id=design_id,
        current_selected=current_selected,
        sweep=sweep,
        mass_scaling_mode=mass_scaling_mode,
        **context,
    )


def method_context_with_defaults(
    method_context: dict[str, str] | None = None,
) -> dict[str, str]:
    context = {column: "current" for column in METHOD_COLUMNS}
    if method_context:
        for key, value in method_context.items():
            if key in context:
                context[key] = str(value)
    return context


def build_parameter_sample(
    base_config: PrototypeConfig,
    sampling_mode: str = "diameter sweep only",
    sample_count: int = 200,
    random_seed: int = 7,
    variable_ranges: dict[str, tuple[float, float]] | None = None,
    mass_scaling_mode: str = "Area-scaled dry mass",
    calculation_mode: str = "Solve required current/power for target pressure",
    entered_current_density_A_m2: float | None = None,
    entered_total_current_A: float | None = None,
    preset_dry_masses_by_diameter: dict[float, float] | None = None,
    method_context: dict[str, str] | None = None,
    objective_used: str = "lift_kg_per_kW",
) -> pd.DataFrame:
    sample_count = max(1, min(int(sample_count), 500))
    rows = [
        _solve_candidate_row(
            base_config,
            _base_parameter_values(base_config),
            "current",
            mass_scaling_mode,
            calculation_mode,
            entered_current_density_A_m2,
            entered_total_current_A,
            preset_dry_masses_by_diameter,
            method_context_with_defaults(
                {**(method_context or {}), "objective_used": objective_used}
            ),
            current_selected=True,
        )
    ]

    candidates: list[dict[str, float]] = []
    base_values = _base_parameter_values(base_config)
    if sampling_mode == "diameter sweep only":
        diameter_max = _variable_range("diameter_m", variable_ranges)[1]
        diameters = sorted(
            {*diameter_grid_for_max(diameter_max), base_config.diameter_m}
        )
        sweep_values = dict(base_values)
        sweep_values.pop("dry_mass_kg", None)
        candidates = [
            {**sweep_values, "diameter_m": diameter} for diameter in diameters
        ]
    elif sampling_mode == "small structured grid":
        diameter_max = _variable_range("diameter_m", variable_ranges)[1]
        grids = {
            "diameter_m": sorted(
                {*diameter_grid_for_max(diameter_max), base_config.diameter_m}
            ),
            "B_T": sorted({*_linear_grid("B_T", 3, variable_ranges), base_config.B_T}),
            "sigma_S_m": sorted(
                {*_linear_grid("sigma_S_m", 3, variable_ranges), base_config.sigma_S_m}
            ),
            "delta_m": sorted(
                {
                    *_linear_grid("delta_m", 3, variable_ranges),
                    base_config.interaction_thickness_m,
                }
            ),
            "eta": sorted(
                {
                    *_linear_grid("eta", 3, variable_ranges),
                    base_config.coupling_efficiency,
                }
            ),
        }
        all_candidates = [
            dict(zip(PARAMETER_VARIABLES, values, strict=True))
            for values in product(
                *(grids[variable] for variable in PARAMETER_VARIABLES)
            )
        ]
        if len(all_candidates) > sample_count:
            rng = random.Random(random_seed)
            selected = sorted(rng.sample(range(len(all_candidates)), sample_count))
            candidates = [all_candidates[index] for index in selected]
        else:
            candidates = all_candidates
    else:
        rng = random.Random(random_seed)
        sample_variables = list(SENSITIVITY_VARIABLES)
        if calculation_mode in {"Hover-gap analysis", "Hover-margin analysis"}:
            sample_variables.remove("pressure_Pa")
        candidates = [
            {
                variable: _sample_value(rng, variable, variable_ranges)
                for variable in sample_variables
            }
            for _ in range(sample_count)
        ]

    for index, values in enumerate(candidates[:sample_count], start=1):
        rows.append(
            _solve_candidate_row(
                base_config,
                values,
                f"P{index:04d}",
                mass_scaling_mode,
                calculation_mode,
                entered_current_density_A_m2,
                entered_total_current_A,
                preset_dry_masses_by_diameter,
                method_context_with_defaults(
                    {**(method_context or {}), "objective_used": objective_used}
                ),
            )
        )
    return pd.DataFrame(rows)


def build_method_parameter_sample(
    config_contexts: Iterable[tuple[PrototypeConfig, dict[str, str]]],
    numeric_sampling_mode: str = "diameter sweep only",
    max_candidates: int = 300,
    random_seed: int = 7,
    variable_ranges: dict[str, tuple[float, float]] | None = None,
    mass_scaling_mode: str = "Area-scaled dry mass",
    calculation_mode: str = "Solve required current/power for target pressure",
    entered_current_density_A_m2: float | None = None,
    entered_total_current_A: float | None = None,
    preset_dry_masses_by_diameter: dict[float, float] | None = None,
    objective_used: str = "lift_kg_per_kW",
) -> pd.DataFrame:
    contexts = list(config_contexts)
    if not contexts:
        return pd.DataFrame()
    max_candidates = max(1, min(int(max_candidates), 1000))
    rng = random.Random(random_seed)
    sampled_method_space = len(contexts)
    if len(contexts) > max_candidates:
        selected = sorted(rng.sample(range(len(contexts)), max_candidates))
        contexts = [contexts[index] for index in selected]
    remaining_candidates = max_candidates - len(contexts)
    per_context, remainder = divmod(remaining_candidates, len(contexts))
    remainder_contexts = set(rng.sample(range(len(contexts)), remainder))
    preset_catalog = load_all_presets()
    frames = []
    for index, (config, method_context) in enumerate(contexts):
        extra_candidates = per_context + int(index in remainder_contexts)
        context_calculation_mode = method_context.get(
            "calculation_mode", calculation_mode
        )
        frame = build_parameter_sample(
            config,
            sampling_mode=numeric_sampling_mode,
            # build_parameter_sample always emits its current/base row. Request
            # at least one numeric row, then retain only this context's fair
            # share of the overall row budget below.
            sample_count=max(1, extra_candidates),
            random_seed=random_seed + index,
            variable_ranges=_method_variable_ranges(
                method_context, variable_ranges, preset_catalog
            ),
            mass_scaling_mode=mass_scaling_mode,
            calculation_mode=context_calculation_mode,
            entered_current_density_A_m2=entered_current_density_A_m2,
            entered_total_current_A=entered_total_current_A,
            preset_dry_masses_by_diameter=preset_dry_masses_by_diameter,
            method_context=method_context,
            objective_used=objective_used,
        )
        if "design_id" in frame:
            frame = frame.copy()
            frame["design_id"] = frame["design_id"].map(
                lambda value: f"M{index + 1:03d}-{value}"
            )
        frames.append(frame.head(1 + extra_candidates))
    if not frames:
        return pd.DataFrame()
    result = pd.concat(frames, ignore_index=True)
    result.attrs["sampled_method_combinations"] = len(contexts)
    result.attrs["total_method_combinations"] = sampled_method_space
    return result


def build_heatmap_grid(
    base_config: PrototypeConfig,
    x_variable: str,
    y_variable: str,
    color_metric: str,
    grid_size: int = 15,
    variable_ranges: dict[str, tuple[float, float]] | None = None,
    mass_scaling_mode: str = "Area-scaled dry mass",
    calculation_mode: str = "Solve required current/power for target pressure",
    entered_current_density_A_m2: float | None = None,
    entered_total_current_A: float | None = None,
    preset_dry_masses_by_diameter: dict[float, float] | None = None,
) -> pd.DataFrame:
    grid_size = max(2, min(int(grid_size), 25))
    rows = []
    for y_value in _linear_grid(y_variable, grid_size, variable_ranges):
        for x_value in _linear_grid(x_variable, grid_size, variable_ranges):
            values = _base_parameter_values(base_config)
            values[x_variable] = x_value
            values[y_variable] = y_value
            row = _solve_candidate_row(
                base_config,
                values,
                f"H{len(rows) + 1:04d}",
                mass_scaling_mode,
                calculation_mode,
                entered_current_density_A_m2,
                entered_total_current_A,
                preset_dry_masses_by_diameter,
                sweep="parameter_heatmap",
            )
            row["x_variable"] = x_variable
            row["y_variable"] = y_variable
            row["x_value"] = x_value
            row["y_value"] = y_value
            row["color_metric"] = color_metric
            row["color_value"] = safe_metric(row.get(color_metric))
            rows.append(row)
    return pd.DataFrame(rows)


def build_heatmap_workbench_grid(
    base_config: PrototypeConfig,
    x_variable: str = "B_T",
    y_variable: str = "sigma_S_m",
    color_metric: str = "lift_kg_per_kW",
    contour_metric: str | None = "total_power_kW",
    grid_size: int = 25,
    variable_ranges: dict[str, tuple[float, float]] | None = None,
    mass_scaling_mode: str = "Area-scaled dry mass",
    calculation_mode: str = "Solve required current/power for target pressure",
    entered_current_density_A_m2: float | None = None,
    entered_total_current_A: float | None = None,
    preset_dry_masses_by_diameter: dict[float, float] | None = None,
    facet_variable: str | None = None,
    facet_value: float | str | None = None,
    facet_label: str | None = None,
    method_context: dict[str, str] | None = None,
    log_variables: Iterable[str] | None = None,
) -> pd.DataFrame:
    grid_size = max(2, min(int(grid_size), 60))
    x_values = _grid_values(x_variable, grid_size, variable_ranges, log_variables)
    y_values = _grid_values(y_variable, grid_size, variable_ranges, log_variables)
    rows = []
    for y_value in y_values:
        for x_value in x_values:
            values = _base_parameter_values(base_config)
            if (
                facet_variable in HEATMAP_WORKBENCH_VARIABLES
                and facet_value is not None
            ):
                numeric_facet = safe_metric(facet_value)
                if math.isfinite(numeric_facet):
                    values[str(facet_variable)] = numeric_facet
            values[x_variable] = x_value
            values[y_variable] = y_value
            row = _solve_candidate_row(
                base_config,
                values,
                f"HW{len(rows) + 1:05d}",
                mass_scaling_mode,
                calculation_mode,
                entered_current_density_A_m2,
                entered_total_current_A,
                preset_dry_masses_by_diameter,
                method_context=method_context,
                sweep="heatmap_workbench",
            )
            row["x_variable"] = x_variable
            row["y_variable"] = y_variable
            row["x_value"] = x_value
            row["y_value"] = y_value
            row["color_metric"] = color_metric
            row["color_value"] = safe_metric(row.get(color_metric))
            row["contour_metric"] = contour_metric or ""
            row["contour_value"] = (
                safe_metric(row.get(contour_metric)) if contour_metric else float("nan")
            )
            row["facet_variable"] = facet_variable or ""
            row["facet_value"] = facet_value if facet_value is not None else ""
            row["facet_label"] = facet_label or (
                "Base" if not facet_variable else str(facet_value)
            )
            rows.append(row)
    return pd.DataFrame(rows)


def select_heatmap_facet_values(
    base_config: PrototypeConfig,
    facet_variable: str,
    variable_ranges: dict[str, tuple[float, float]] | None = None,
    method_values: Iterable[str] | None = None,
    max_values: int = 4,
) -> list[dict[str, float | str]]:
    max_values = max(1, int(max_values))
    if facet_variable in HEATMAP_WORKBENCH_VARIABLES:
        base_values = _base_parameter_values(base_config)
        current = safe_metric(base_values.get(facet_variable))
        low, high = _variable_range(facet_variable, variable_ranges)
        candidates: list[tuple[str, float]] = [
            ("Low", low),
            ("Nominal", current),
            ("High", high),
        ]
        selected: list[dict[str, float | str]] = []
        for label, value in candidates:
            if not math.isfinite(value):
                continue
            if any(
                math.isclose(
                    float(existing["facet_value"]), value, rel_tol=1e-9, abs_tol=1e-12
                )
                for existing in selected
            ):
                continue
            selected.append(
                {
                    "facet_variable": facet_variable,
                    "facet_value": value,
                    "facet_label": f"{label} {value:.3g}",
                }
            )
        return selected[:max_values]

    values = []
    for value in method_values or ["current"]:
        text = str(value)
        if text not in values:
            values.append(text)
    return [
        {
            "facet_variable": facet_variable,
            "facet_value": value,
            "facet_label": readable_method_label(value),
        }
        for value in values[:max_values]
    ]


def build_faceted_heatmaps(
    base_config: PrototypeConfig,
    x_variable: str = "B_T",
    y_variable: str = "sigma_S_m",
    color_metric: str = "lift_kg_per_kW",
    contour_metric: str | None = "total_power_kW",
    facet_variable: str = "delta_m",
    grid_size: int = 15,
    variable_ranges: dict[str, tuple[float, float]] | None = None,
    mass_scaling_mode: str = "Area-scaled dry mass",
    calculation_mode: str = "Solve required current/power for target pressure",
    entered_current_density_A_m2: float | None = None,
    entered_total_current_A: float | None = None,
    preset_dry_masses_by_diameter: dict[float, float] | None = None,
    config_contexts: Iterable[tuple[PrototypeConfig, dict[str, str]]] | None = None,
    log_variables: Iterable[str] | None = None,
    max_facets: int = 4,
) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    if facet_variable in HEATMAP_WORKBENCH_VARIABLES:
        facets = select_heatmap_facet_values(
            base_config, facet_variable, variable_ranges, max_values=max_facets
        )
        for index, facet in enumerate(facets, start=1):
            frame = build_heatmap_workbench_grid(
                base_config,
                x_variable=x_variable,
                y_variable=y_variable,
                color_metric=color_metric,
                contour_metric=contour_metric,
                grid_size=grid_size,
                variable_ranges=variable_ranges,
                mass_scaling_mode=mass_scaling_mode,
                calculation_mode=calculation_mode,
                entered_current_density_A_m2=entered_current_density_A_m2,
                entered_total_current_A=entered_total_current_A,
                preset_dry_masses_by_diameter=preset_dry_masses_by_diameter,
                facet_variable=facet_variable,
                facet_value=facet["facet_value"],
                facet_label=str(facet["facet_label"]),
                log_variables=log_variables,
            )
            frame["facet_index"] = index
            frames.append(frame)
    else:
        seen: set[str] = set()
        contexts = list(config_contexts or [(base_config, {})])
        for config, context in contexts:
            label = str(context.get(facet_variable, "current"))
            if label in seen:
                continue
            seen.add(label)
            frame = build_heatmap_workbench_grid(
                config,
                x_variable=x_variable,
                y_variable=y_variable,
                color_metric=color_metric,
                contour_metric=contour_metric,
                grid_size=grid_size,
                variable_ranges=variable_ranges,
                mass_scaling_mode=mass_scaling_mode,
                calculation_mode=context.get("calculation_mode", calculation_mode),
                entered_current_density_A_m2=entered_current_density_A_m2,
                entered_total_current_A=entered_total_current_A,
                preset_dry_masses_by_diameter=preset_dry_masses_by_diameter,
                facet_variable=facet_variable,
                facet_value=label,
                facet_label=readable_method_label(label),
                method_context=context,
                log_variables=log_variables,
            )
            frame["facet_index"] = len(frames) + 1
            frames.append(frame)
            if len(frames) >= max_facets:
                break
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def summarize_infeasible_cells(
    df: pd.DataFrame, color_column: str = "color_value"
) -> dict[str, int]:
    total = int(len(df))
    infeasible = int(df["infeasible"].sum()) if "infeasible" in df else 0
    finite_color = 0
    if color_column in df:
        finite_color = int(
            pd.to_numeric(df[color_column], errors="coerce")
            .replace([float("inf"), float("-inf")], float("nan"))
            .notna()
            .sum()
        )
    return {
        "total_cells": total,
        "infeasible_cells": infeasible,
        "finite_color_cells": finite_color,
        "nonfinite_color_cells": max(0, total - finite_color),
    }


def build_heatmap_marker_rows(
    heatmap_df: pd.DataFrame,
    objective_metric: str = "lift_kg_per_kW",
    current_x_value: float | None = None,
    current_y_value: float | None = None,
    current_diameter_m: float | None = None,
    x_col: str = "x_value",
    y_col: str = "y_value",
) -> pd.DataFrame:
    heatmap_df = with_hover_margin_columns(heatmap_df)
    rows: list[dict[str, float | str]] = []

    def add_marker(
        label: str, marker_type: str, row: pd.Series | dict[str, object], symbol: str
    ) -> None:
        x_value = safe_metric(row.get(x_col))
        y_value = safe_metric(row.get(y_col))
        if not math.isfinite(x_value) or not math.isfinite(y_value):
            return
        rows.append(
            {
                "marker_label": label,
                "marker_type": marker_type,
                "symbol": symbol,
                "x_value": x_value,
                "y_value": y_value,
                "diameter_m": safe_metric(row.get("diameter_m")),
                "metric_value": safe_metric(row.get(objective_metric)),
                "marker_size": 13.0,
            }
        )

    if current_x_value is not None and current_y_value is not None:
        add_marker(
            "Current design",
            "current",
            {
                x_col: current_x_value,
                y_col: current_y_value,
                "diameter_m": current_diameter_m,
                objective_metric: float("nan"),
            },
            "circle-open",
        )
    elif "current_selected" in heatmap_df:
        current = heatmap_df[heatmap_df["current_selected"].astype(bool)].head(1)
        if not current.empty:
            add_marker("Current design", "current", current.iloc[0], "circle-open")

    if heatmap_df.empty or objective_metric not in heatmap_df:
        return pd.DataFrame(rows)
    plot_df = finite_plot_df(heatmap_df, [x_col, y_col, objective_metric])
    if "infeasible" in plot_df:
        feasible = plot_df[~plot_df["infeasible"]]
    else:
        feasible = plot_df
    if not feasible.empty:
        _, ascending = _objective_sort(objective_metric)
        best = feasible.sort_values(objective_metric, ascending=ascending).iloc[0]
        add_marker("Best candidate", "best", best, "diamond")
    if "total_power_kW" in heatmap_df:
        power_df = finite_plot_df(
            heatmap_df[~heatmap_df.get("infeasible", False)]
            if "infeasible" in heatmap_df
            else heatmap_df,
            [x_col, y_col, "total_power_kW"],
        )
        if not power_df.empty:
            add_marker(
                "Lowest-power feasible",
                "lowest_power",
                power_df.sort_values("total_power_kW").iloc[0],
                "square",
            )
    if "tethered_hover_margin_kg" in heatmap_df:
        hover_df = finite_plot_df(
            heatmap_df, [x_col, y_col, "diameter_m", "tethered_hover_margin_kg"]
        )
        hover_df = hover_df[hover_df["tethered_hover_margin_kg"] >= 0]
        if not hover_df.empty:
            add_marker(
                "Smallest hover-ready diameter",
                "smallest_hover",
                hover_df.sort_values("diameter_m").iloc[0],
                "circle-open",
            )
    if rows:
        marker_df = pd.DataFrame(rows)
        marker_df["marker_size"] = safe_marker_size(
            marker_df["marker_size"], default_size=13.0, min_size=8.0
        )
        return marker_df
    return pd.DataFrame(rows)


def filter_heatmap_markers_to_visible_domain(
    markers_df: pd.DataFrame,
    x_variable: str,
    y_variable: str,
    variable_ranges: Mapping[str, tuple[float, float]] | None = None,
    *,
    include_10m_reference: bool = False,
) -> tuple[pd.DataFrame, list[str]]:
    """Keep finite in-domain markers and explicitly classify the 10 m reference."""
    if markers_df is None or markers_df.empty:
        return pd.DataFrame(
            columns=list(getattr(markers_df, "columns", [])) + ["reference_only"]
        ), []

    x_range = heatmap_visible_range(x_variable, variable_ranges)
    y_range = heatmap_visible_range(y_variable, variable_ranges)
    kept: list[dict[str, object]] = []
    statuses: list[str] = []
    reference_added = False

    def add_status(message: str) -> None:
        if message not in statuses:
            statuses.append(message)

    def inside(value: float, bounds: tuple[float, float]) -> bool:
        return math.isfinite(value) and bounds[0] <= value <= bounds[1]

    for _, marker in markers_df.iterrows():
        row = marker.to_dict()
        label = str(row.get("marker_label") or row.get("marker_type") or "Marker")
        x_value = finite_or_nan(row.get("x_value"))
        y_value = finite_or_nan(row.get("y_value"))
        diameter = finite_or_nan(row.get("diameter_m"))
        if not math.isfinite(diameter):
            if x_variable == "diameter_m":
                diameter = x_value
            elif y_variable == "diameter_m":
                diameter = y_value

        reference_only = math.isfinite(diameter) and math.isclose(
            diameter,
            SCALING_REFERENCE_DIAMETER_M,
            rel_tol=1e-9,
            abs_tol=1e-9,
        )
        if reference_only:
            reference_in_visible_range = (
                x_variable == "diameter_m"
                and x_range[1] >= SCALING_REFERENCE_DIAMETER_M
                and inside(x_value, x_range)
                and inside(y_value, y_range)
            ) or (
                y_variable == "diameter_m"
                and y_range[1] >= SCALING_REFERENCE_DIAMETER_M
                and inside(x_value, x_range)
                and inside(y_value, y_range)
            )
            if reference_in_visible_range:
                row["x_value"] = x_value
                row["y_value"] = y_value
                row["reference_only"] = True
                kept.append(row)
                add_status(
                    "10 m scaling reference shown in the selected extrapolation range."
                )
                continue
            if not include_10m_reference:
                add_status("10 m reference hidden from prototype map.")
                continue
            x_valid = x_variable == "diameter_m" or inside(x_value, x_range)
            y_valid = y_variable == "diameter_m" or inside(y_value, y_range)
            if not x_valid or not y_valid:
                add_status(
                    "10 m reference omitted because its other coordinates are outside the visible domain."
                )
                continue
            if reference_added:
                continue
            row.update(
                {
                    "marker_label": "10 m reference only",
                    "marker_type": "reference",
                    "symbol": "circle-open-dot",
                    "x_value": x_value,
                    "y_value": y_value,
                    "diameter_m": SCALING_REFERENCE_DIAMETER_M,
                    "marker_size": 15.0,
                    "reference_only": True,
                }
            )
            kept.append(row)
            reference_added = True
            add_status("10 m reference only.")
            continue

        if not inside(x_value, x_range) or not inside(y_value, y_range):
            add_status(f"{label} outside visible heatmap domain.")
            continue
        row["x_value"] = x_value
        row["y_value"] = y_value
        row["reference_only"] = False
        kept.append(row)

    if not kept:
        return pd.DataFrame(columns=[*markers_df.columns, "reference_only"]), statuses
    visible = pd.DataFrame(kept)
    if "marker_size" in visible:
        visible["marker_size"] = safe_marker_size(
            visible["marker_size"], default_size=13.0, min_size=8.0
        )
    return visible, statuses


def build_method_matrix(
    candidates: pd.DataFrame,
    row_category: str,
    column_category: str,
    metric: str = "lift_kg_per_kW",
    mode: str = "best",
) -> pd.DataFrame:
    matrix = summarize_method_matrix(
        candidates, row_category, column_category, metric, mode
    )
    if matrix.empty:
        return matrix
    matrix = matrix.copy()
    matrix["row_label"] = matrix[row_category].map(readable_method_label)
    matrix["column_label"] = matrix[column_category].map(readable_method_label)
    return matrix


def readable_method_label(value: object) -> str:
    labels = {
        "potassium_seeded_hot_air": "K-seeded hot air",
        "rf_assisted_seeded": "RF-assisted seeded flow",
        "argon_plasma_lab": "Argon lab plasma",
        "ndfeb_halbach": "NdFeB Halbach",
        "hts_superconducting": "HTS field",
        "resistive_coil": "Resistive coil",
        "direct_electrodes": "Direct electrodes",
        "segmented_electrodes": "Segmented electrodes",
        "inductive_drive": "Inductive drive",
        "tethered_external": "Tethered external",
        "onboard_battery": "Onboard battery",
        "onboard_generator": "Onboard generator",
        "small_0p5m": "0.5 m prototype",
        "medium_1m": "1 m prototype",
        "large_2m": "2 m prototype",
        "max_4m": "4 m prototype",
    }
    text = str(value or "").strip()
    if not text:
        return "Unknown"
    return labels.get(text, text.replace("_", " ").replace("-", " ").title())


def _finite_metric_series(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df:
        return pd.Series([float("nan")] * len(df), index=df.index)
    return pd.to_numeric(df[column], errors="coerce").replace(
        [float("inf"), float("-inf")], float("nan")
    )


def _normalized(series: pd.Series, lower_is_better: bool = False) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce").replace(
        [float("inf"), float("-inf")], float("nan")
    )
    finite = numeric.dropna()
    if finite.empty:
        return pd.Series([0.5] * len(numeric), index=numeric.index)
    low = float(finite.min())
    high = float(finite.max())
    if math.isclose(low, high):
        score = pd.Series(
            [1.0 if pd.notna(value) else 0.0 for value in numeric], index=numeric.index
        )
    else:
        score = (numeric - low) / (high - low)
        if lower_is_better:
            score = 1.0 - score
    return score.fillna(0.0).clip(lower=0.0, upper=1.0)


def _balanced_score(df: pd.DataFrame) -> pd.Series:
    lift_eff = _normalized(
        _finite_metric_series(df, "lift_kg_per_kW"), lower_is_better=False
    )
    lift = _normalized(
        _finite_metric_series(df, "lift_mass_equivalent_kg"), lower_is_better=False
    )
    power = _normalized(
        _finite_metric_series(df, "total_power_kW"), lower_is_better=True
    )
    diameter = _normalized(
        _finite_metric_series(df, "diameter_m"), lower_is_better=True
    )
    tether_margin = _normalized(_finite_metric_series(df, "tethered_hover_margin_kg"))
    infeasible_values = (
        df["infeasible"]
        if "infeasible" in df
        else pd.Series([False] * len(df), index=df.index)
    )
    infeasible_penalty = pd.Series(
        [0.35 if bool(value) else 1.0 for value in infeasible_values], index=df.index
    )
    return (
        (0.30 * lift_eff)
        + (0.22 * lift)
        + (0.20 * power)
        + (0.18 * diameter)
        + (0.10 * tether_margin)
    ) * infeasible_penalty


def _build_risk_penalty(df: pd.DataFrame) -> pd.Series:
    infeasible = (
        df["infeasible"].fillna(True).astype(bool)
        if "infeasible" in df
        else pd.Series(False, index=df.index)
    )
    flags = (
        df["flags"].fillna("").astype(str)
        if "flags" in df
        else pd.Series("", index=df.index)
    )
    idealized = flags.str.contains("IDEAL", case=False, regex=False)
    flag_counts = flags.map(
        lambda value: len([part for part in value.split(",") if part.strip()])
    )
    penalty = pd.Series(1.0, index=df.index, dtype=float)
    penalty *= (1.0 - (flag_counts.clip(upper=5) * 0.04)).clip(lower=0.75)
    penalty.loc[idealized] *= 0.55
    penalty.loc[infeasible] *= 0.30
    return penalty


def _lift_kw_cost_score(df: pd.DataFrame) -> pd.Series:
    lift_eff = _normalized(_finite_metric_series(df, "lift_kg_per_kW"))
    cost_eff = _normalized(_finite_metric_series(df, "lift_kg_per_1000_usd"))
    return ((0.60 * lift_eff) + (0.40 * cost_eff)) * _build_risk_penalty(df)


def _balanced_first_build_score(df: pd.DataFrame) -> pd.Series:
    lift = _normalized(_finite_metric_series(df, "lift_mass_equivalent_kg"))
    lift_eff = _normalized(_finite_metric_series(df, "lift_kg_per_kW"))
    power = _normalized(
        _finite_metric_series(df, "total_power_kW"), lower_is_better=True
    )
    cost = _normalized(
        _finite_metric_series(df, "estimated_build_cost_usd"), lower_is_better=True
    )
    diameter = _normalized(
        _finite_metric_series(df, "diameter_m"), lower_is_better=True
    )
    hover_margin = _normalized(_finite_metric_series(df, "tethered_hover_margin_kg"))
    cost_eff = _normalized(_finite_metric_series(df, "lift_kg_per_1000_usd"))
    score = (
        (0.18 * lift)
        + (0.18 * lift_eff)
        + (0.14 * power)
        + (0.16 * cost)
        + (0.10 * diameter)
        + (0.14 * hover_margin)
        + (0.10 * cost_eff)
    )
    return score * _build_risk_penalty(df)


def rank_candidates(
    candidates: pd.DataFrame,
    objective: str = "maximize_lift_per_kW",
    include_infeasible: bool = False,
) -> pd.DataFrame:
    if candidates.empty:
        return candidates.copy()
    df = with_hover_margin_columns(candidates)
    if "rank" in df:
        df = df.drop(columns=["rank"])
    df["balanced_score"] = _balanced_score(df)
    df["lift_kw_cost_score"] = _lift_kw_cost_score(df)
    df["balanced_first_build_score"] = _balanced_first_build_score(df)
    metric, ascending = DECISION_OBJECTIVES.get(
        objective, DECISION_OBJECTIVES["maximize_lift_per_kW"]
    )
    if metric not in df:
        df[metric] = float("nan")
    df["_rank_metric"] = _finite_metric_series(df, metric)
    if not include_infeasible and "infeasible" in df:
        feasible = df[~df["infeasible"].astype(bool)].copy()
        if not feasible.empty:
            df = feasible
    finite = df[df["_rank_metric"].notna()].copy()
    nonfinite = df[df["_rank_metric"].isna()].copy()
    ranked = pd.concat(
        [
            finite.sort_values(
                ["_rank_metric", "diameter_m"],
                ascending=[ascending, True],
                na_position="last",
            ),
            nonfinite.sort_values("diameter_m", ascending=True, na_position="last"),
        ],
        ignore_index=True,
    )
    ranked.insert(0, "rank", range(1, len(ranked) + 1))
    return ranked.drop(columns=["_rank_metric"])


def filter_candidates(
    candidates: pd.DataFrame,
    max_diameter_m: float | None = None,
    max_power_kW: float | None = None,
    min_lift_kg: float | None = None,
    min_lift_per_kW: float | None = None,
    require_tethered_hover: bool = False,
    require_untethered_hover: bool = False,
    hide_idealized: bool = False,
    hover_tiers: Iterable[str] | None = None,
    method_filters: dict[str, Iterable[str]] | None = None,
    hide_infeasible: bool = True,
) -> pd.DataFrame:
    df = with_hover_margin_columns(candidates)
    if df.empty:
        return df
    if hide_infeasible and "infeasible" in df:
        df = df[~df["infeasible"].astype(bool)]
    if max_diameter_m and max_diameter_m > 0 and "diameter_m" in df:
        df = df[_finite_metric_series(df, "diameter_m") <= float(max_diameter_m)]
    if max_power_kW and max_power_kW > 0 and "total_power_kW" in df:
        df = df[_finite_metric_series(df, "total_power_kW") <= float(max_power_kW)]
    if min_lift_kg and min_lift_kg > 0 and "lift_mass_equivalent_kg" in df:
        df = df[
            _finite_metric_series(df, "lift_mass_equivalent_kg") >= float(min_lift_kg)
        ]
    if min_lift_per_kW and min_lift_per_kW > 0 and "lift_kg_per_kW" in df:
        df = df[_finite_metric_series(df, "lift_kg_per_kW") >= float(min_lift_per_kW)]
    if require_tethered_hover:
        tethered_margin = _finite_metric_series(df, "tethered_hover_margin_kg")
        df = df[tethered_margin.notna() & (tethered_margin >= 0.0)]
    if require_untethered_hover:
        untethered_margin = _finite_metric_series(df, "untethered_hover_margin_kg")
        df = df[untethered_margin.notna() & (untethered_margin >= 0.0)]
    if hide_idealized:
        idealized = pd.Series(False, index=df.index, dtype=bool)
        if "idealized_used" in df:
            idealized |= df["idealized_used"].fillna(False).astype(bool)
        ideal_pattern = r"(?:^|[_\s-])ideal(?:ized)?(?:[_\s-]|$)"
        for column in [
            "plasma_method",
            "magnetic_system",
            "current_drive",
            "power_architecture",
            "flags",
            "cost_basis_flags",
        ]:
            if column in df:
                idealized |= (
                    df[column]
                    .fillna("")
                    .astype(str)
                    .str.contains(
                        ideal_pattern,
                        case=False,
                        regex=True,
                    )
                )
        df = df[~idealized]
    tiers = [str(value) for value in hover_tiers or []]
    if tiers and "hover_tier" in df:
        df = df[df["hover_tier"].astype(str).isin(tiers)]
    for column, selected in (method_filters or {}).items():
        selected_values = [str(value) for value in selected or []]
        if selected_values and column in df:
            df = df[df[column].astype(str).isin(selected_values)]
    return df.copy()


def build_top_candidate_cards(
    candidates: pd.DataFrame, objective: str = "maximize_lift_per_kW", limit: int = 6
) -> list[dict]:
    ranked = rank_candidates(candidates, objective=objective, include_infeasible=False)
    if ranked.empty:
        ranked = rank_candidates(
            candidates, objective=objective, include_infeasible=True
        )
    fields = [
        "rank",
        "design_id",
        "prototype_scale",
        "diameter_m",
        "plasma_method",
        "magnetic_system",
        "current_drive",
        "power_architecture",
        "B_T",
        "sigma_S_m",
        "delta_m",
        "eta",
        "lift_mass_equivalent_kg",
        "total_power_kW",
        "lift_kg_per_kW",
        "tethered_hover_margin_kg",
        "untethered_hover_margin_kg",
        "tethered_hover_capable",
        "untethered_hover_capable",
        "estimated_build_cost_usd",
        "cost_low_usd",
        "cost_high_usd",
        "cost_per_lift_kg",
        "lift_kg_per_1000_usd",
        "cost_confidence",
        "cost_basis_flags",
        "hover_tier",
        "bottleneck",
        "flags",
        "authoritative_candidate_id",
        "authoritative_candidate_state",
        "authoritative_evidence_tier",
        "authoritative_reason_codes",
        "authoritative_unresolved_fields",
        "authoritative_checkout_status",
        "authoritative_rank_eligible",
        "authoritative_physical_build_state",
        "authoritative_build_authorized",
        "authoritative_source_mode",
    ]
    cards: list[dict] = []
    for _, row in ranked.head(max(1, int(limit))).iterrows():
        card = {field: row.get(field) for field in fields if field in ranked.columns}
        card["method_path_label"] = " / ".join(
            readable_method_label(row.get(column))
            for column in [
                "prototype_scale",
                "plasma_method",
                "magnetic_system",
                "current_drive",
                "power_architecture",
            ]
            if column in ranked.columns
        )
        cards.append(card)
    return cards


def summarize_best_candidate(
    candidates: pd.DataFrame, objective: str = "maximize_lift_per_kW"
) -> dict:
    cards = build_top_candidate_cards(candidates, objective=objective, limit=1)
    if not cards:
        return {}
    best = cards[0]
    objective_text = objective.replace("_", " ")
    hover_tier = readable_method_label(best.get("hover_tier"))
    bottleneck = readable_method_label(best.get("bottleneck"))
    best["reason"] = (
        f"Best candidate for {objective_text} under current filters; it remains {hover_tier} because {bottleneck}."
    )
    return best


def build_scatter_matrix_data(
    candidates: pd.DataFrame,
    variables: Iterable[str],
    color_column: str = "lift_kg_per_kW",
) -> pd.DataFrame:
    selected = [variable for variable in variables if variable in candidates.columns]
    if not selected:
        return pd.DataFrame()
    columns = list(
        dict.fromkeys(selected + [color_column, "hover_tier", "design_id", "flags"])
    )
    columns = [column for column in columns if column in candidates.columns]
    df = candidates[columns].copy()
    for column in selected:
        df[column] = _finite_metric_series(df, column)
    df = df.dropna(subset=selected, how="any")
    if color_column in df and color_column != "hover_tier":
        df[color_column] = _finite_metric_series(df, color_column)
    return df


def build_decision_space_sample(
    candidates: pd.DataFrame, objective: str = "maximize_lift_per_kW"
) -> pd.DataFrame:
    return rank_candidates(
        classify_pareto_candidates(candidates),
        objective=objective,
        include_infeasible=True,
    )


def build_sensitivity_ranking(
    base_config: PrototypeConfig,
    objective_metric: str = "total_power_kW",
    variable_ranges: dict[str, tuple[float, float]] | None = None,
    mass_scaling_mode: str = "Area-scaled dry mass",
    calculation_mode: str = "Solve required current/power for target pressure",
    entered_current_density_A_m2: float | None = None,
    entered_total_current_A: float | None = None,
    preset_dry_masses_by_diameter: dict[float, float] | None = None,
) -> pd.DataFrame:
    base_row = _solve_candidate_row(
        base_config,
        _base_parameter_values(base_config),
        "base",
        mass_scaling_mode,
        calculation_mode,
        entered_current_density_A_m2,
        entered_total_current_A,
        preset_dry_masses_by_diameter,
    )
    base_metric = safe_metric(base_row.get(objective_metric))
    rows = []
    for variable in SENSITIVITY_VARIABLES:
        low, high = _variable_range(variable, variable_ranges)
        low_values = _base_parameter_values(base_config)
        high_values = _base_parameter_values(base_config)
        low_values[variable] = low
        high_values[variable] = high
        low_row = _solve_candidate_row(
            base_config,
            low_values,
            f"{variable}_low",
            mass_scaling_mode,
            calculation_mode,
            entered_current_density_A_m2,
            entered_total_current_A,
            preset_dry_masses_by_diameter,
            sweep="sensitivity",
        )
        high_row = _solve_candidate_row(
            base_config,
            high_values,
            f"{variable}_high",
            mass_scaling_mode,
            calculation_mode,
            entered_current_density_A_m2,
            entered_total_current_A,
            preset_dry_masses_by_diameter,
            sweep="sensitivity",
        )
        low_metric = safe_metric(low_row.get(objective_metric))
        high_metric = safe_metric(high_row.get(objective_metric))
        finite_values = [
            value
            for value in (low_metric, high_metric, base_metric)
            if math.isfinite(value)
        ]
        impact_abs = (
            max(finite_values) - min(finite_values) if finite_values else float("nan")
        )
        denominator = (
            abs(base_metric)
            if math.isfinite(base_metric) and abs(base_metric) > 1e-12
            else max(abs(value) for value in finite_values)
            if finite_values
            else float("nan")
        )
        impact_relative = (
            impact_abs / denominator
            if math.isfinite(impact_abs)
            and math.isfinite(denominator)
            and denominator > 0
            else float("nan")
        )
        flags = ", ".join(
            flag
            for flag in [low_row.get("flags", ""), high_row.get("flags", "")]
            if flag
        )
        rows.append(
            {
                "variable": variable,
                "low_value": low,
                "high_value": high,
                "base_metric": base_metric,
                "low_metric": low_metric,
                "high_metric": high_metric,
                "impact_abs": impact_abs,
                "impact_relative": impact_relative,
                "flags": flags,
                "infeasible": bool(low_row.get("infeasible"))
                or bool(high_row.get("infeasible")),
            }
        )
    return pd.DataFrame(rows).sort_values(
        "impact_relative", ascending=False, na_position="last"
    )


def classify_pareto_candidates(
    candidates: pd.DataFrame,
    power_col: str = "total_power_kW",
    lift_col: str = "lift_mass_equivalent_kg",
    hover_gap_col: str = "tethered_hover_margin_kg",
) -> pd.DataFrame:
    df = with_hover_margin_columns(candidates)
    df["pareto_efficient"] = False
    df["best_lift_per_kW"] = False
    df["lowest_power_feasible"] = False
    df["smallest_diameter_meeting_target"] = False
    feasible_mask = (
        (~df.get("infeasible", False))
        & df[power_col].apply(lambda value: math.isfinite(safe_metric(value)))
        & df[lift_col].apply(lambda value: math.isfinite(safe_metric(value)))
    )
    feasible = df[feasible_mask].copy()
    if feasible.empty:
        return df
    for index, row in feasible.iterrows():
        power = safe_metric(row[power_col])
        lift = safe_metric(row[lift_col])
        dominated = (
            (feasible[power_col] <= power)
            & (feasible[lift_col] >= lift)
            & ((feasible[power_col] < power) | (feasible[lift_col] > lift))
        ).any()
        df.loc[index, "pareto_efficient"] = not dominated
    finite_lift_per_kw = feasible[
        feasible["lift_kg_per_kW"].apply(
            lambda value: math.isfinite(safe_metric(value))
        )
    ]
    if not finite_lift_per_kw.empty:
        df.loc[finite_lift_per_kw["lift_kg_per_kW"].idxmax(), "best_lift_per_kW"] = True
    positive_power = feasible[
        feasible[power_col].apply(lambda value: math.isfinite(safe_metric(value)))
    ]
    if not positive_power.empty:
        df.loc[positive_power[power_col].idxmin(), "lowest_power_feasible"] = True
    if hover_gap_col.endswith("_margin_kg"):
        hover_ready = feasible[feasible[hover_gap_col].fillna(float("-inf")) >= 0]
    else:
        hover_ready = feasible[feasible[hover_gap_col].fillna(float("inf")) <= 0]
    if not hover_ready.empty:
        df.loc[
            hover_ready["diameter_m"].idxmin(), "smallest_diameter_meeting_target"
        ] = True
    return df


def encode_categories(series: pd.Series) -> tuple[pd.Series, list[int], list[str]]:
    labels = sorted(str(value) for value in series.dropna().unique())
    mapping = {label: index for index, label in enumerate(labels)}
    codes = series.map(lambda value: mapping.get(str(value), -1)).astype(int)
    return codes, list(range(len(labels))), labels


def _objective_sort(objective_metric: str) -> tuple[str, bool]:
    return objective_metric, metric_is_lower_better(objective_metric)


def select_best_method_combination(
    candidates: pd.DataFrame, objective_metric: str = "lift_kg_per_kW"
) -> dict:
    if candidates.empty or objective_metric not in candidates:
        return {}
    metric, ascending = _objective_sort(objective_metric)
    feasible = candidates[
        (~candidates.get("infeasible", False))
        & candidates[metric].apply(lambda value: math.isfinite(safe_metric(value)))
    ]
    if feasible.empty:
        feasible = candidates[
            candidates[metric].apply(lambda value: math.isfinite(safe_metric(value)))
        ]
    if feasible.empty:
        return {}
    row = feasible.sort_values(metric, ascending=ascending).iloc[0]
    return row.to_dict()


def summarize_method_matrix(
    candidates: pd.DataFrame,
    row_category: str,
    column_category: str,
    metric: str = "lift_kg_per_kW",
    mode: str = "best",
) -> pd.DataFrame:
    if candidates.empty:
        return pd.DataFrame(columns=[row_category, column_category, metric])
    work = candidates.copy()
    work[metric] = work[metric].apply(safe_metric)
    work = work[work[metric].notna()]
    if work.empty:
        return pd.DataFrame(columns=[row_category, column_category, metric])
    if mode == "lowest":
        summary = work.groupby([row_category, column_category], as_index=False)[
            metric
        ].min()
    elif mode == "average":
        summary = work.groupby([row_category, column_category], as_index=False)[
            metric
        ].mean()
    else:
        summary = work.groupby([row_category, column_category], as_index=False)[
            metric
        ].max()
    detail_cols = [
        "design_id",
        "diameter_m",
        "total_power_kW",
        "lift_mass_equivalent_kg",
        "hover_tier",
        "flags",
    ]
    best_rows = []
    metric_name, ascending = _objective_sort(
        metric if mode == "lowest" else "lift_kg_per_kW"
    )
    for keys, group in work.groupby([row_category, column_category]):
        sort_metric = metric if metric in group else metric_name
        row = group.sort_values(
            sort_metric, ascending=ascending if mode == "lowest" else False
        ).iloc[0]
        best_rows.append(
            {
                row_category: keys[0],
                column_category: keys[1],
                **{f"best_{column}": row.get(column) for column in detail_cols},
            }
        )
    if best_rows:
        summary = summary.merge(
            pd.DataFrame(best_rows), on=[row_category, column_category], how="left"
        )
    return summary


def scaled_dry_mass(
    base_config: PrototypeConfig,
    diameter_m: float,
    mass_scaling_mode: str,
    preset_dry_masses_by_diameter: dict[float, float] | None = None,
) -> float:
    base_diameter = max(base_config.diameter_m, 1e-12)
    diameter = float(diameter_m)
    if mass_scaling_mode == "Fixed current mass":
        return base_config.dry_mass_kg
    if mass_scaling_mode == "Volume-scaled dry mass":
        return base_config.dry_mass_kg * (diameter / base_diameter) ** 3
    if (
        mass_scaling_mode == "Preset mass per prototype scale"
        and preset_dry_masses_by_diameter
    ):
        nearest = min(
            preset_dry_masses_by_diameter,
            key=lambda candidate: abs(candidate - diameter),
        )
        return preset_dry_masses_by_diameter[nearest]
    return base_config.dry_mass_kg * (diameter / base_diameter) ** 2


def config_for_diameter_trade_point(
    base_config: PrototypeConfig,
    diameter_m: float,
    mass_scaling_mode: str,
    calculation_mode: str = "Solve required current/power for target pressure",
    entered_current_density_A_m2: float | None = None,
    entered_total_current_A: float | None = None,
    preset_dry_masses_by_diameter: dict[float, float] | None = None,
) -> PrototypeConfig:
    diameter = float(diameter_m)
    dry_mass = scaled_dry_mass(
        base_config, diameter, mass_scaling_mode, preset_dry_masses_by_diameter
    )
    point_config = replace(base_config, diameter_m=diameter, dry_mass_kg=dry_mass)
    if calculation_mode == "Predict thrust from entered current density":
        J = (
            entered_current_density_A_m2
            if entered_current_density_A_m2 is not None
            else 0.0
        )
        pressure = mhd_pressure(
            J,
            point_config.B_T,
            point_config.interaction_thickness_m,
            point_config.coupling_efficiency,
            point_config.theta_rad,
        )
        return replace(
            point_config, target_pressure_Pa=pressure, solve_hover_pressure=False
        )
    if calculation_mode == "Predict thrust from entered total current":
        current = (
            entered_total_current_A if entered_total_current_A is not None else 0.0
        )
        area = active_area(point_config.diameter_m, point_config.active_area_fraction)
        J = current / area if area > 0 else 0.0
        pressure = mhd_pressure(
            J,
            point_config.B_T,
            point_config.interaction_thickness_m,
            point_config.coupling_efficiency,
            point_config.theta_rad,
        )
        return replace(
            point_config, target_pressure_Pa=pressure, solve_hover_pressure=False
        )
    return point_config


def build_diameter_trade_sweep(
    base_config: PrototypeConfig,
    diameter_grid: Iterable[float],
    mass_scaling_mode: str = "Area-scaled dry mass",
    calculation_mode: str = "Solve required current/power for target pressure",
    entered_current_density_A_m2: float | None = None,
    entered_total_current_A: float | None = None,
    preset_dry_masses_by_diameter: dict[float, float] | None = None,
    current_diameter_m: float | None = None,
) -> pd.DataFrame:
    rows = []
    for diameter in diameter_grid:
        point_config = config_for_diameter_trade_point(
            base_config,
            float(diameter),
            mass_scaling_mode,
            calculation_mode,
            entered_current_density_A_m2,
            entered_total_current_A,
            preset_dry_masses_by_diameter,
        )
        rows.append(
            solve_row(
                point_config,
                sweep="diameter_trade",
                mass_scaling_mode=mass_scaling_mode,
                current_selected=(
                    current_diameter_m is not None
                    and math.isclose(
                        float(diameter),
                        float(current_diameter_m),
                        rel_tol=1e-9,
                        abs_tol=1e-9,
                    )
                ),
            )
        )
    return pd.DataFrame(rows)


def b_sensitivity(config: PrototypeConfig, B_values_T: Iterable[float]) -> pd.DataFrame:
    rows = [solve_row(replace(config, B_T=float(B_T)), sweep="B") for B_T in B_values_T]
    return pd.DataFrame(rows)


def sigma_sensitivity(
    config: PrototypeConfig, sigma_values_S_m: Iterable[float]
) -> pd.DataFrame:
    rows = [
        solve_row(replace(config, sigma_S_m=float(sigma)), sweep="sigma")
        for sigma in sigma_values_S_m
    ]
    return pd.DataFrame(rows)


def b_sigma_heatmap(
    config: PrototypeConfig,
    B_values_T: Iterable[float],
    sigma_values_S_m: Iterable[float],
) -> pd.DataFrame:
    rows = []
    for B_T in B_values_T:
        for sigma in sigma_values_S_m:
            rows.append(
                solve_row(
                    replace(config, B_T=float(B_T), sigma_S_m=float(sigma)),
                    sweep="B_sigma",
                )
            )
    return pd.DataFrame(rows)
