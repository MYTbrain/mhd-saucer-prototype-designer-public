from __future__ import annotations

import math
from collections.abc import Mapping

import pandas as pd


HIGHER_IS_BETTER = "higher"
LOWER_IS_BETTER = "lower"

METRIC_POLARITY: dict[str, str] = {
    "lift_mass_equivalent_kg": HIGHER_IS_BETTER,
    "b_odd_force_N": HIGHER_IS_BETTER,
    "lift_kg_per_kW": HIGHER_IS_BETTER,
    "measurement_snr": HIGHER_IS_BETTER,
    "hover_margin_kg": HIGHER_IS_BETTER,
    "tethered_hover_margin_kg": HIGHER_IS_BETTER,
    "untethered_hover_margin_kg": HIGHER_IS_BETTER,
    "feasibility_score": HIGHER_IS_BETTER,
    "lift_kg_per_dollar": HIGHER_IS_BETTER,
    "lift_kg_per_1000_usd": HIGHER_IS_BETTER,
    "lift_kw_cost_score": HIGHER_IS_BETTER,
    "balanced_score": HIGHER_IS_BETTER,
    "balanced_first_build_score": HIGHER_IS_BETTER,
    "total_power_kW": LOWER_IS_BETTER,
    "ohmic_power_kW": LOWER_IS_BETTER,
    "tethered_hover_gap_kg": LOWER_IS_BETTER,
    "untethered_hover_gap_kg": LOWER_IS_BETTER,
    "current_density_A_m2": LOWER_IS_BETTER,
    "required_current_density_A_m2": LOWER_IS_BETTER,
    "voltage_V": LOWER_IS_BETTER,
    "estimated_build_cost_usd": LOWER_IS_BETTER,
    "cost_per_lift_kg": LOWER_IS_BETTER,
    "power_per_lift_kg": LOWER_IS_BETTER,
    "diameter_m": LOWER_IS_BETTER,
}


def metric_polarity(metric_name: str) -> str:
    return METRIC_POLARITY.get(str(metric_name), HIGHER_IS_BETTER)


def metric_is_lower_better(metric_name: str) -> bool:
    return metric_polarity(metric_name) == LOWER_IS_BETTER


def metric_desirability(
    df: pd.DataFrame,
    metric_name: str,
    *,
    infeasible_column: str = "infeasible",
) -> pd.Series:
    """Return robust 0-1 goodness scores where higher is always better."""
    result = pd.Series(0.0, index=df.index, dtype=float)
    if metric_name not in df or df.empty:
        return result

    numeric = pd.to_numeric(df[metric_name], errors="coerce").replace(
        [float("inf"), float("-inf")],
        float("nan"),
    )
    valid = numeric.notna()
    if infeasible_column in df:
        valid &= ~df[infeasible_column].fillna(True).astype(bool)
    finite = numeric[valid]
    if finite.empty:
        return result

    low = float(finite.quantile(0.05))
    high = float(finite.quantile(0.95))
    if not math.isfinite(low) or not math.isfinite(high):
        return result
    if math.isclose(low, high, rel_tol=1.0e-12, abs_tol=1.0e-12):
        result.loc[valid] = 1.0
        return result

    scaled = ((numeric - low) / (high - low)).clip(lower=0.0, upper=1.0)
    if metric_is_lower_better(metric_name):
        scaled = 1.0 - scaled
    result.loc[valid] = scaled.loc[valid].fillna(0.0)
    return result.clip(lower=0.0, upper=1.0)


def metric_goodness_label(
    metric_name: str, display_labels: Mapping[str, str] | None = None
) -> str:
    if metric_name in {"tethered_hover_margin_kg", "untethered_hover_margin_kg"}:
        return "Hover capability: kg above/below hover"
    label = (display_labels or {}).get(metric_name, str(metric_name).replace("_", " "))
    if metric_is_lower_better(metric_name):
        return f"Goodness: lower {label}"
    return label


def raw_metric_note(metric_name: str) -> str:
    if metric_name in {"tethered_hover_margin_kg", "untethered_hover_margin_kg"}:
        return "Positive margin is spare lift, 0 kg is the hover threshold, and negative margin is kg short of hover."
    if metric_is_lower_better(metric_name):
        return "For this raw metric, lower values are better."
    return "For this raw metric, higher values are better."
