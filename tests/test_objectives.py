import math

import pandas as pd

from mhd_saucer.objectives import (
    HIGHER_IS_BETTER,
    LOWER_IS_BETTER,
    metric_desirability,
    metric_goodness_label,
    metric_polarity,
    raw_metric_note,
)


def test_higher_is_better_metric_maps_high_values_to_high_desirability():
    df = pd.DataFrame(
        {"lift_kg_per_kW": [0.1, 0.5, 1.0], "infeasible": [False, False, False]}
    )

    desirability = metric_desirability(df, "lift_kg_per_kW")

    assert desirability.iloc[2] > desirability.iloc[1] > desirability.iloc[0]


def test_lower_is_better_metric_maps_low_values_to_high_desirability():
    df = pd.DataFrame(
        {"total_power_kW": [1.0, 10.0, 100.0], "infeasible": [False, False, False]}
    )

    desirability = metric_desirability(df, "total_power_kW")

    assert desirability.iloc[0] > desirability.iloc[1] > desirability.iloc[2]


def test_desirability_handles_nonfinite_equal_and_infeasible_values():
    df = pd.DataFrame(
        {
            "tethered_hover_gap_kg": [5.0, 5.0, float("nan"), float("inf"), 1.0],
            "infeasible": [False, False, False, False, True],
        }
    )

    desirability = metric_desirability(df, "tethered_hover_gap_kg")

    assert desirability.iloc[0] == desirability.iloc[1] == 1.0
    assert desirability.iloc[2] == 0.0
    assert desirability.iloc[3] == 0.0
    assert desirability.iloc[4] == 0.0
    assert all(math.isfinite(value) for value in desirability)


def test_power_and_hover_gap_polarity_is_lower_is_better():
    assert metric_polarity("total_power_kW") == LOWER_IS_BETTER
    assert metric_polarity("tethered_hover_gap_kg") == LOWER_IS_BETTER
    assert metric_polarity("untethered_hover_gap_kg") == LOWER_IS_BETTER
    assert metric_polarity("lift_mass_equivalent_kg") == HIGHER_IS_BETTER


def test_hover_margin_is_higher_is_better_with_plain_capability_copy():
    assert metric_polarity("tethered_hover_margin_kg") == HIGHER_IS_BETTER
    assert metric_polarity("untethered_hover_margin_kg") == HIGHER_IS_BETTER
    assert (
        metric_goodness_label("tethered_hover_margin_kg")
        == "Hover capability: kg above/below hover"
    )
    assert raw_metric_note("tethered_hover_margin_kg") == (
        "Positive margin is spare lift, 0 kg is the hover threshold, and negative margin is kg short of hover."
    )
