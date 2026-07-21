import math

import pandas as pd
import pytest

import mhd_saucer.dashboard_data as dashboard_data
from mhd_saucer.dashboard_data import (
    DEFAULT_HEATMAP_VIEW_PRESET,
    HEATMAP_VIEW_PRESETS,
    PARALLEL_COORDINATE_LABELS,
    PARALLEL_DEFAULT_DIMENSIONS,
    b_sensitivity,
    b_sigma_heatmap,
    build_faceted_heatmaps,
    build_diameter_trade_sweep,
    build_heatmap_grid,
    build_heatmap_marker_rows,
    build_heatmap_workbench_grid,
    build_decision_space_sample,
    build_method_matrix,
    build_method_parameter_sample,
    build_parameter_sample,
    build_scatter_matrix_data,
    build_sensitivity_ranking,
    build_top_candidate_cards,
    classify_pareto_candidates,
    constant_numeric_dimensions,
    diameter_sweep,
    encode_categories,
    filter_candidates,
    filter_heatmap_markers_to_visible_domain,
    finite_plot_df,
    has_finite_xy,
    heatmap_fixed_assumption_items,
    heatmap_visible_range,
    heatmap_view_preset,
    parallel_dimension_label,
    prepare_parallel_coordinates_data,
    prototype_heatmap_ranges,
    rank_candidates,
    readable_method_label,
    safe_marker_size,
    safe_signed_log10_series,
    sanitize_for_plotly_scatter,
    select_heatmap_facet_values,
    select_top_parallel_candidates,
    select_best_method_combination,
    should_show_heatmap_cell_labels,
    sigma_sensitivity,
    summarize_hover_margin,
    summarize_infeasible_cells,
    summarize_method_matrix,
    with_hover_margin_columns,
)
from mhd_saucer.solver import PrototypeConfig


def test_dashboard_data_public_api_imports():
    assert callable(b_sensitivity)
    assert callable(sigma_sensitivity)
    assert callable(b_sigma_heatmap)
    assert callable(build_diameter_trade_sweep)
    assert "build_diameter_trade_sweep" in dashboard_data.__all__
    assert "build_parameter_sample" in dashboard_data.__all__
    assert "build_heatmap_grid" in dashboard_data.__all__
    assert "build_heatmap_workbench_grid" in dashboard_data.__all__
    assert "build_faceted_heatmaps" in dashboard_data.__all__
    assert "build_method_matrix" in dashboard_data.__all__
    assert "heatmap_view_preset" in dashboard_data.__all__
    assert "rank_candidates" in dashboard_data.__all__
    assert "filter_candidates" in dashboard_data.__all__
    assert "build_top_candidate_cards" in dashboard_data.__all__
    assert "build_scatter_matrix_data" in dashboard_data.__all__
    assert "build_sensitivity_ranking" in dashboard_data.__all__
    assert "build_method_parameter_sample" in dashboard_data.__all__
    assert "filter_heatmap_markers_to_visible_domain" in dashboard_data.__all__
    assert "prototype_heatmap_ranges" in dashboard_data.__all__


def test_diameter_sweep_returns_expected_rows():
    cfg = PrototypeConfig(diameter_m=0.5, target_pressure_Pa=100.0)

    df = diameter_sweep(cfg, [0.3, 0.5, 1.0, 2.0, 4.0, 10.0])

    assert list(df["diameter_m"]) == [0.3, 0.5, 1.0, 2.0, 4.0, 10.0]
    assert "total_power_W" in df.columns
    assert "infeasible" in df.columns


def test_b_sensitivity_returns_finite_or_flagged_rows():
    cfg = PrototypeConfig(diameter_m=0.5, target_pressure_Pa=100.0)

    df = b_sensitivity(cfg, [0.2, 0.8, 1.2])

    assert len(df) == 3
    assert set(df["B_T"]) == {0.2, 0.8, 1.2}
    assert all((not row.infeasible) or row.flags for row in df.itertuples())


def test_sigma_sensitivity_returns_finite_or_flagged_rows():
    cfg = PrototypeConfig(diameter_m=0.5, target_pressure_Pa=100.0)

    df = sigma_sensitivity(cfg, [0.1, 1.0, 40.0])

    assert len(df) == 3
    assert set(df["sigma_S_m"]) == {0.1, 1.0, 40.0}
    assert all((not row.infeasible) or row.flags for row in df.itertuples())


def test_infeasible_sweep_points_do_not_raise():
    cfg = PrototypeConfig(
        diameter_m=0.3,
        target_pressure_Pa=1e80,
        B_T=0.01,
        sigma_S_m=1e-20,
        interaction_thickness_m=1e-6,
        coupling_efficiency=0.001,
        max_current_density_A_m2=1e9,
        max_total_power_W=1e6,
    )

    df = diameter_sweep(cfg, [0.3, 0.5])

    assert len(df) == 2
    assert df["infeasible"].any()
    assert all(isinstance(flags, str) for flags in df["flags"])


def test_diameter_trade_sweep_returns_expected_rows():
    cfg = PrototypeConfig(diameter_m=1.0, dry_mass_kg=10.0, target_pressure_Pa=100.0)

    df = build_diameter_trade_sweep(cfg, [0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0])

    assert list(df["diameter_m"]) == [0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0]
    assert "lift_kg_per_kW" in df.columns
    assert "total_power_kW" in df.columns


def test_area_scaled_mass_increases_as_d_squared():
    cfg = PrototypeConfig(diameter_m=1.0, dry_mass_kg=10.0, target_pressure_Pa=100.0)

    df = build_diameter_trade_sweep(
        cfg, [1.0, 2.0], mass_scaling_mode="Area-scaled dry mass"
    )

    mass_at_2m = df.loc[df["diameter_m"] == 2.0, "dry_mass_kg"].iloc[0]
    assert mass_at_2m == pytest.approx(40.0)


def test_volume_scaled_mass_increases_as_d_cubed():
    cfg = PrototypeConfig(diameter_m=1.0, dry_mass_kg=10.0, target_pressure_Pa=100.0)

    df = build_diameter_trade_sweep(
        cfg, [1.0, 2.0], mass_scaling_mode="Volume-scaled dry mass"
    )

    mass_at_2m = df.loc[df["diameter_m"] == 2.0, "dry_mass_kg"].iloc[0]
    assert mass_at_2m == pytest.approx(80.0)


def test_diameter_trade_infeasible_points_do_not_raise_and_lift_per_kw_is_safe():
    cfg = PrototypeConfig(
        diameter_m=0.3,
        target_pressure_Pa=1e80,
        B_T=0.01,
        sigma_S_m=1e-20,
        interaction_thickness_m=1e-6,
        coupling_efficiency=0.001,
        max_current_density_A_m2=1e9,
        max_total_power_W=1e6,
    )

    df = build_diameter_trade_sweep(
        cfg, [0.3, 0.5], mass_scaling_mode="Area-scaled dry mass"
    )

    assert len(df) == 2
    assert df["infeasible"].any()
    assert "lift_kg_per_kW" in df.columns


def test_diameter_trade_lift_per_kw_is_nan_for_zero_power():
    cfg = PrototypeConfig(diameter_m=1.0, target_pressure_Pa=0.0)

    df = build_diameter_trade_sweep(cfg, [1.0])

    lift_per_kw = df["lift_kg_per_kW"].iloc[0]
    assert not math.isinf(lift_per_kw)
    assert pd.isna(lift_per_kw)


def test_parameter_sample_returns_expected_columns():
    cfg = PrototypeConfig(diameter_m=1.0, target_pressure_Pa=100.0)

    df = build_parameter_sample(
        cfg,
        sampling_mode="random multivariable sample",
        sample_count=12,
        random_seed=3,
        method_context={
            "test_goal": "pressure_density_demo",
            "prototype_scale": "medium_1m",
            "calculation_mode": "Solve required current/power for target pressure",
            "power_architecture": "tethered_external",
            "plasma_method": "potassium_seeded_hot_air",
            "magnetic_system": "ndfeb_halbach",
            "current_drive": "direct_electrodes",
        },
        objective_used="lift_kg_per_kW",
    )

    assert len(df) == 13
    for column in [
        "design_id",
        "diameter_m",
        "B_T",
        "sigma_S_m",
        "delta_m",
        "eta",
        "pressure_Pa",
        "b_odd_force_N",
        "lift_mass_equivalent_kg",
        "total_power_kW",
        "lift_kg_per_kW",
        "tethered_hover_margin_kg",
        "untethered_hover_margin_kg",
        "tethered_hover_capable",
        "untethered_hover_capable",
        "tethered_hover_gap_kg",
        "untethered_hover_gap_kg",
        "hover_tier",
        "bottleneck",
        "flags",
        "test_goal",
        "prototype_scale",
        "calculation_mode",
        "power_architecture",
        "plasma_method",
        "magnetic_system",
        "current_drive",
        "objective_used",
    ]:
        assert column in df.columns
    assert set(df["plasma_method"]) == {"potassium_seeded_hot_air"}


def test_parameter_sample_rows_retain_candidate_power_current_and_noise_inputs():
    cfg = PrototypeConfig(
        diameter_m=1.0,
        target_pressure_Pa=100.0,
        current_path_m=0.123,
        specific_energy_Wh_kg=321.0,
        specific_power_W_kg=6543.0,
        power_electronics_specific_power_W_kg=4321.0,
        max_current_density_A_m2=987_654.0,
        max_voltage_V=876.0,
        force_noise_N=0.0042,
    )

    df = build_parameter_sample(cfg, sample_count=1)
    row = df.loc[df["current_selected"]].iloc[0]

    assert row["current_path_m"] == pytest.approx(0.123)
    assert row["specific_energy_Wh_kg"] == pytest.approx(321.0)
    assert row["specific_power_W_kg"] == pytest.approx(6543.0)
    assert row["power_electronics_specific_power_W_kg"] == pytest.approx(4321.0)
    assert row["max_current_density_A_m2"] == pytest.approx(987_654.0)
    assert row["max_voltage_V"] == pytest.approx(876.0)
    assert row["force_noise_N"] == pytest.approx(0.0042)


def test_heatmap_grid_returns_expected_shape():
    cfg = PrototypeConfig(diameter_m=1.0, target_pressure_Pa=100.0)

    df = build_heatmap_grid(cfg, "B_T", "sigma_S_m", "total_power_kW", grid_size=5)

    assert len(df) == 25
    assert set(df["x_variable"]) == {"B_T"}
    assert set(df["y_variable"]) == {"sigma_S_m"}
    assert "color_value" in df.columns


def test_heatmap_workbench_grid_returns_expected_columns_and_cell_count():
    cfg = PrototypeConfig(diameter_m=1.0, target_pressure_Pa=100.0)

    df = build_heatmap_workbench_grid(
        cfg, "B_T", "sigma_S_m", "lift_kg_per_kW", "total_power_kW", grid_size=6
    )

    assert len(df) == 36
    for column in [
        "x_value",
        "y_value",
        "color_value",
        "contour_value",
        "facet_label",
        "flags",
    ]:
        assert column in df.columns
    assert set(df["x_variable"]) == {"B_T"}
    assert set(df["y_variable"]) == {"sigma_S_m"}


def test_heatmap_view_presets_cover_requested_views_and_default_slice():
    expected = {
        "B vs sigma: power gate",
        "B vs sigma: lift/kW",
        "B vs sigma: tethered hover margin",
        "D vs B: tethered hover margin",
        "D vs sigma: tethered hover margin",
        "delta vs eta: tethered hover margin",
        "Active area vs dry mass: tethered hover margin",
        "D vs sigma: power",
        "D vs B: lift equivalent",
        "D vs eta: lift per kW",
        "D vs delta: tethered hover margin",
        "D vs active area: tethered hover margin",
        "D vs B: untethered hover margin",
        "D vs sigma: estimated cost",
        "delta vs sigma: current density",
        "eta vs delta: lift efficiency",
        "Method matrix: plasma x magnet",
    }

    assert expected.issubset(HEATMAP_VIEW_PRESETS)
    assert DEFAULT_HEATMAP_VIEW_PRESET == "B vs sigma: lift/kW"
    default = heatmap_view_preset(DEFAULT_HEATMAP_VIEW_PRESET)
    assert default == {
        "mode": "numeric",
        "x_variable": "B_T",
        "y_variable": "sigma_S_m",
        "color_metric": "lift_kg_per_kW",
        "contour_metric": "total_power_kW",
        "facet_variable": "delta_m",
        "log_axes": False,
    }
    assert heatmap_view_preset("unknown") == default


def test_hover_margin_heatmap_can_sweep_active_area_against_dry_mass():
    cfg = PrototypeConfig(diameter_m=1.0, dry_mass_kg=5.0, target_pressure_Pa=100.0)

    df = build_heatmap_workbench_grid(
        cfg,
        "active_area_fraction",
        "dry_mass_kg",
        "tethered_hover_margin_kg",
        "total_power_kW",
        grid_size=4,
        variable_ranges={
            "active_area_fraction": (0.2, 0.8),
            "dry_mass_kg": (1.0, 10.0),
        },
    )

    assert len(df) == 16
    assert set(df["dry_mass_kg"]) == set(df["y_value"])
    assert df["tethered_hover_margin_kg"].notna().any()


def test_heatmap_workbench_all_infeasible_grid_does_not_raise():
    cfg = PrototypeConfig(
        diameter_m=0.3,
        target_pressure_Pa=1e80,
        B_T=0.01,
        sigma_S_m=1e-20,
        interaction_thickness_m=1e-6,
        coupling_efficiency=0.001,
        max_current_density_A_m2=1e9,
        max_total_power_W=1e6,
    )

    df = build_heatmap_workbench_grid(
        cfg, "B_T", "sigma_S_m", "lift_kg_per_kW", "total_power_kW", grid_size=4
    )
    summary = summarize_infeasible_cells(df)

    assert len(df) == 16
    assert summary["total_cells"] == 16
    assert summary["infeasible_cells"] > 0


def test_hover_margin_heatmap_preserves_solver_mode_and_returns_flagged_cells():
    cfg = PrototypeConfig(
        diameter_m=1.0,
        dry_mass_kg=20.0,
        target_pressure_Pa=None,
        solve_hover_pressure=True,
        B_T=0.8,
        sigma_S_m=40.0,
        interaction_thickness_m=0.1,
        coupling_efficiency=0.3,
        max_total_power_W=1.0,
    )

    df = build_heatmap_workbench_grid(
        cfg,
        "B_T",
        "sigma_S_m",
        "lift_kg_per_kW",
        "total_power_kW",
        grid_size=3,
        variable_ranges={"B_T": (0.5, 1.0), "sigma_S_m": (10.0, 40.0)},
        calculation_mode="Hover-margin analysis",
    )

    assert len(df) == 9
    assert (df["pressure_Pa"] > 0).all()
    assert df["infeasible"].all()
    assert df["flags"].str.len().gt(0).all()


def test_heatmap_facet_selection_returns_low_nominal_high_values():
    cfg = PrototypeConfig(
        diameter_m=1.0, interaction_thickness_m=0.1, target_pressure_Pa=100.0
    )

    facets = select_heatmap_facet_values(cfg, "delta_m", {"delta_m": (0.01, 0.5)})

    assert len(facets) == 3
    assert [facet["facet_label"].split()[0] for facet in facets] == [
        "Low",
        "Nominal",
        "High",
    ]


def test_faceted_heatmaps_return_expected_facet_labels():
    cfg = PrototypeConfig(
        diameter_m=1.0, interaction_thickness_m=0.1, target_pressure_Pa=100.0
    )

    df = build_faceted_heatmaps(
        cfg,
        x_variable="B_T",
        y_variable="sigma_S_m",
        color_metric="lift_kg_per_kW",
        facet_variable="delta_m",
        grid_size=3,
        variable_ranges={"delta_m": (0.01, 0.5)},
    )

    assert len(df) == 27
    assert set(df["facet_label"].str.split().str[0]) == {"Low", "Nominal", "High"}


def test_method_matrix_wrapper_returns_expected_labels():
    df = pd.DataFrame(
        [
            {
                "plasma_method": "p1",
                "magnetic_system": "m1",
                "lift_kg_per_kW": 1.0,
                "design_id": "A",
            },
            {
                "plasma_method": "p2",
                "magnetic_system": "m2",
                "lift_kg_per_kW": 2.0,
                "design_id": "B",
            },
        ]
    )

    matrix = build_method_matrix(
        df, "plasma_method", "magnetic_system", "lift_kg_per_kW"
    )

    assert set(matrix["plasma_method"]) == {"p1", "p2"}
    assert set(matrix["magnetic_system"]) == {"m1", "m2"}
    assert set(matrix["row_label"]) == {"P1", "P2"}
    assert set(matrix["column_label"]) == {"M1", "M2"}


def test_heatmap_marker_rows_are_finite_positive_for_current_and_best():
    df = pd.DataFrame(
        [
            {
                "x_value": 0.5,
                "y_value": 1.0,
                "lift_kg_per_kW": 1.0,
                "total_power_kW": 10.0,
                "diameter_m": 1.0,
                "tethered_hover_gap_kg": 2.0,
                "infeasible": False,
            },
            {
                "x_value": 0.8,
                "y_value": 2.0,
                "lift_kg_per_kW": 3.0,
                "total_power_kW": 5.0,
                "diameter_m": 2.0,
                "tethered_hover_gap_kg": 0.0,
                "infeasible": False,
            },
            {
                "x_value": float("nan"),
                "y_value": 3.0,
                "lift_kg_per_kW": 9.0,
                "total_power_kW": float("nan"),
                "diameter_m": 3.0,
                "tethered_hover_gap_kg": 0.0,
                "infeasible": True,
            },
        ]
    )

    markers = build_heatmap_marker_rows(
        df, "lift_kg_per_kW", current_x_value=0.6, current_y_value=1.5
    )

    assert not markers.empty
    assert all(math.isfinite(value) and value > 0 for value in markers["marker_size"])
    assert {"current", "best"}.issubset(set(markers["marker_type"]))


def test_heatmap_ranges_default_to_prototype_but_allow_explicit_extrapolation():
    default_ranges = prototype_heatmap_ranges({"B_T": (0.2, 2.0)})
    ranges = prototype_heatmap_ranges({"diameter_m": (0.3, 100.0), "B_T": (0.2, 2.0)})

    assert default_ranges["diameter_m"] == (0.3, 4.0)
    assert ranges["diameter_m"] == (0.3, 100.0)
    assert heatmap_visible_range("diameter_m", ranges) == (0.3, 100.0)


def test_log_diameter_heatmap_grid_includes_explicit_100m_endpoint():
    cfg = PrototypeConfig(diameter_m=0.5, target_pressure_Pa=100.0)

    grid = build_heatmap_workbench_grid(
        cfg,
        x_variable="diameter_m",
        y_variable="B_T",
        color_metric="tethered_hover_margin_kg",
        contour_metric="total_power_kW",
        grid_size=15,
        variable_ranges={"diameter_m": (0.3, 100.0), "B_T": (0.2, 1.2)},
        log_variables=("diameter_m",),
    )

    sampled_diameters = sorted(grid["x_value"].unique())
    assert len(sampled_diameters) == 15
    assert math.isclose(sampled_diameters[0], 0.3)
    assert math.isclose(sampled_diameters[-1], 100.0)
    assert 14.0 < sampled_diameters[-2] < 100.0


def test_extreme_diameter_sample_uses_requested_milestones_and_scale_labels():
    cfg = PrototypeConfig(diameter_m=0.5, target_pressure_Pa=100.0)

    sample = build_parameter_sample(
        cfg,
        sampling_mode="diameter sweep only",
        sample_count=20,
        variable_ranges={"diameter_m": (0.3, 100.0)},
    )

    assert {0.3, 0.5, 1.0, 2.0, 4.0, 10.0, 20.0, 50.0, 100.0}.issubset(
        set(sample["diameter_m"])
    )
    row_100m = sample.loc[sample["diameter_m"] == 100.0].iloc[0]
    assert row_100m["scale_class"] == "extreme_extrapolation"
    assert row_100m["dry_mass_kg"] > cfg.dry_mass_kg
    assert "NOT_A_BUILD_RECOMMENDATION" in row_100m["flags"]


def test_10m_current_marker_is_hidden_or_tagged_as_reference_without_expanding_domain():
    heatmap_df = pd.DataFrame(
        [
            {
                "x_value": 0.3,
                "y_value": 0.8,
                "diameter_m": 0.3,
                "lift_kg_per_kW": 0.2,
                "total_power_kW": 5.0,
                "infeasible": False,
            },
            {
                "x_value": 4.0,
                "y_value": 1.2,
                "diameter_m": 4.0,
                "lift_kg_per_kW": 0.4,
                "total_power_kW": 4.0,
                "infeasible": False,
            },
        ]
    )
    markers = build_heatmap_marker_rows(
        heatmap_df,
        current_x_value=10.0,
        current_y_value=1.0,
        current_diameter_m=10.0,
    )
    variable_ranges = {"diameter_m": (0.3, 4.0), "B_T": (0.5, 1.5)}

    hidden, hidden_status = filter_heatmap_markers_to_visible_domain(
        markers,
        "diameter_m",
        "B_T",
        variable_ranges,
        include_10m_reference=False,
    )
    shown, shown_status = filter_heatmap_markers_to_visible_domain(
        markers,
        "diameter_m",
        "B_T",
        variable_ranges,
        include_10m_reference=True,
    )

    assert "current" not in set(hidden["marker_type"])
    assert "10 m reference hidden from prototype map." in hidden_status
    reference = shown[shown["marker_type"] == "reference"]
    assert len(reference) == 1
    assert reference.iloc[0]["marker_label"] == "10 m reference only"
    assert reference.iloc[0]["x_value"] == 10.0
    assert "10 m reference only." in shown_status
    assert heatmap_visible_range("diameter_m", variable_ranges)[1] == 4.0
    assert all(math.isfinite(value) and value > 0 for value in shown["marker_size"])


def test_heatmap_marker_filter_reports_nonfinite_and_out_of_range_points():
    markers = pd.DataFrame(
        [
            {
                "marker_type": "current",
                "marker_label": "Current design",
                "x_value": float("nan"),
                "y_value": 1.0,
                "marker_size": float("nan"),
            },
            {
                "marker_type": "best",
                "marker_label": "Best candidate",
                "x_value": 5.0,
                "y_value": 1.0,
                "marker_size": 13.0,
            },
            {
                "marker_type": "lowest_power",
                "marker_label": "Lowest-power feasible",
                "x_value": 1.0,
                "y_value": 1.0,
                "marker_size": -1.0,
            },
        ]
    )

    visible, statuses = filter_heatmap_markers_to_visible_domain(
        markers,
        "diameter_m",
        "B_T",
        {"diameter_m": (0.3, 4.0), "B_T": (0.5, 1.5)},
    )

    assert list(visible["marker_type"]) == ["lowest_power"]
    assert all(math.isfinite(value) and value > 0 for value in visible["marker_size"])
    assert any("Current design" in status for status in statuses)
    assert any("Best candidate" in status for status in statuses)


def test_heatmap_fixed_assumptions_and_cell_label_visibility_are_pure():
    items = heatmap_fixed_assumption_items(
        {
            "pressure_Pa": 100.0,
            "diameter_m": 1.0,
            "B_T": 0.8,
            "sigma_S_m": 40.0,
            "delta_m": 0.1,
            "eta": 0.3,
        },
        "B_T",
        "sigma_S_m",
        "delta_m",
        {
            "plasma_method": "K-seeded hot air",
            "magnetic_system": "NdFeB Halbach",
            "current_drive": "Direct electrodes",
            "power_architecture": "Tethered external",
        },
    )

    item_keys = [key for key, _ in items]
    assert item_keys[:3] == ["pressure_Pa", "diameter_m", "eta"]
    assert item_keys[-4:] == [
        "plasma_method",
        "magnetic_system",
        "current_drive",
        "power_architecture",
    ]
    assert should_show_heatmap_cell_labels(True, 15)
    assert not should_show_heatmap_cell_labels(True, 25)
    assert not should_show_heatmap_cell_labels(False, 15)


def test_all_infeasible_heatmap_does_not_mark_a_best_candidate():
    df = pd.DataFrame(
        [
            {
                "x_value": 0.5,
                "y_value": 1.0,
                "lift_kg_per_kW": 2.0,
                "total_power_kW": float("nan"),
                "diameter_m": 0.5,
                "tethered_hover_gap_kg": 10.0,
                "infeasible": True,
            }
        ]
    )

    markers = build_heatmap_marker_rows(
        df, "lift_kg_per_kW", current_x_value=0.5, current_y_value=1.0
    )

    assert set(markers["marker_type"]) == {"current"}


def decision_fixture_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "design_id": "A",
                "prototype_scale": "small_0p5m",
                "plasma_method": "potassium_seeded_hot_air",
                "magnetic_system": "ndfeb_halbach",
                "current_drive": "direct_electrodes",
                "power_architecture": "tethered_external",
                "diameter_m": 0.5,
                "B_T": 0.8,
                "sigma_S_m": 40.0,
                "delta_m": 0.1,
                "eta": 0.3,
                "lift_mass_equivalent_kg": 1.0,
                "total_power_kW": 4.0,
                "lift_kg_per_kW": 0.25,
                "tethered_hover_gap_kg": 0.5,
                "untethered_hover_gap_kg": 3.0,
                "hover_tier": "force_only",
                "bottleneck": "hover gap",
                "flags": "",
                "infeasible": False,
            },
            {
                "design_id": "B",
                "prototype_scale": "medium_1m",
                "plasma_method": "rf_assisted_seeded",
                "magnetic_system": "hts_superconducting",
                "current_drive": "segmented_electrodes",
                "power_architecture": "onboard_battery",
                "diameter_m": 1.0,
                "B_T": 1.2,
                "sigma_S_m": 80.0,
                "delta_m": 0.2,
                "eta": 0.5,
                "lift_mass_equivalent_kg": 5.0,
                "total_power_kW": 10.0,
                "lift_kg_per_kW": 0.5,
                "tethered_hover_gap_kg": 0.0,
                "untethered_hover_gap_kg": 1.0,
                "hover_tier": "tethered_hover",
                "bottleneck": "onboard power mass too high",
                "flags": "",
                "infeasible": False,
            },
            {
                "design_id": "C",
                "prototype_scale": "large_2m",
                "plasma_method": "argon_plasma_lab",
                "magnetic_system": "resistive_coil",
                "current_drive": "inductive_drive",
                "power_architecture": "tethered_external",
                "diameter_m": 2.0,
                "B_T": 0.4,
                "sigma_S_m": 5.0,
                "delta_m": 0.05,
                "eta": 0.1,
                "lift_mass_equivalent_kg": float("nan"),
                "total_power_kW": float("nan"),
                "lift_kg_per_kW": float("nan"),
                "tethered_hover_gap_kg": float("nan"),
                "untethered_hover_gap_kg": float("nan"),
                "hover_tier": "INFEASIBLE",
                "bottleneck": "guardrail",
                "flags": "NUMERIC_OVERFLOW",
                "infeasible": True,
            },
        ]
    )


@pytest.mark.parametrize(
    ("objective", "expected_first"),
    [
        ("maximize_lift_per_kW", "B"),
        ("maximize_lift", "B"),
        ("minimize_total_power", "A"),
        ("minimize_diameter", "A"),
        ("minimize_tethered_hover_gap", "B"),
        ("minimize_untethered_hover_gap", "B"),
        ("maximize_tethered_hover_margin", "B"),
        ("maximize_untethered_hover_margin", "B"),
        ("balanced_build_candidate", "B"),
    ],
)
def test_decision_candidate_ranking_by_each_objective(objective, expected_first):
    ranked = rank_candidates(decision_fixture_df(), objective)

    assert ranked.iloc[0]["design_id"] == expected_first
    assert list(ranked["rank"]) == list(range(1, len(ranked) + 1))


def test_decision_filter_candidates_by_limits_and_methods():
    filtered = filter_candidates(
        decision_fixture_df(),
        max_diameter_m=1.0,
        max_power_kW=5.0,
        min_lift_kg=0.5,
        min_lift_per_kW=0.2,
        hover_tiers=["force_only"],
        method_filters={"plasma_method": ["potassium_seeded_hot_air"]},
        hide_infeasible=True,
    )

    assert list(filtered["design_id"]) == ["A"]


def test_decision_filter_candidates_by_tethered_and_untethered_hover_capability():
    candidates = decision_fixture_df()
    untethered_row = candidates.loc[candidates["design_id"] == "B"].iloc[0].copy()
    untethered_row["design_id"] = "D"
    untethered_row["untethered_hover_gap_kg"] = 0.0
    candidates = pd.concat(
        [candidates, pd.DataFrame([untethered_row])], ignore_index=True
    )

    tethered = filter_candidates(
        candidates, require_tethered_hover=True, hide_infeasible=False
    )
    untethered = filter_candidates(
        candidates, require_untethered_hover=True, hide_infeasible=False
    )
    both = filter_candidates(
        candidates,
        require_tethered_hover=True,
        require_untethered_hover=True,
        hide_infeasible=False,
    )

    assert list(tethered["design_id"]) == ["B", "D"]
    assert list(untethered["design_id"]) == ["D"]
    assert list(both["design_id"]) == ["D"]


def test_decision_filter_candidates_hides_idealized_assumptions_independently():
    candidates = decision_fixture_df()
    idealized_flag_row = candidates.loc[candidates["design_id"] == "A"].iloc[0].copy()
    idealized_flag_row["design_id"] = "IDEAL-FLAG"
    idealized_flag_row["idealized_used"] = True

    idealized_method_row = candidates.loc[candidates["design_id"] == "A"].iloc[0].copy()
    idealized_method_row["design_id"] = "IDEAL-METHOD"
    idealized_method_row["idealized_used"] = False
    idealized_method_row["plasma_method"] = "ideal_manual"
    idealized_method_row["magnetic_system"] = "ideal_field"

    idealized_solver_flag_row = (
        candidates.loc[candidates["design_id"] == "A"].iloc[0].copy()
    )
    idealized_solver_flag_row["design_id"] = "IDEAL-SOLVER-FLAG"
    idealized_solver_flag_row["idealized_used"] = False
    idealized_solver_flag_row["flags"] = "IDEALIZED_PRESET_USED"

    candidates = pd.concat(
        [
            candidates,
            pd.DataFrame(
                [idealized_flag_row, idealized_method_row, idealized_solver_flag_row]
            ),
        ],
        ignore_index=True,
    )

    filtered = filter_candidates(candidates, hide_idealized=True, hide_infeasible=False)

    assert list(filtered["design_id"]) == ["A", "B", "C"]
    assert "C" in set(filtered["design_id"])


def test_decision_ranking_can_rerank_existing_ranked_frame():
    ranked_once = rank_candidates(decision_fixture_df(), "maximize_lift_per_kW")
    ranked_twice = rank_candidates(ranked_once, "minimize_total_power")

    assert list(ranked_twice["rank"]) == [1, 2]
    assert ranked_twice.iloc[0]["design_id"] == "A"


@pytest.mark.parametrize(
    ("objective", "expected_first"),
    [
        ("minimize_estimated_build_cost", "cheap"),
        ("maximize_lift_per_1000_usd", "efficient"),
        ("minimize_cost_per_lift_kg", "efficient"),
        ("maximize_lift_kw_cost_blended", "efficient"),
        ("balanced_first_build", "efficient"),
    ],
)
def test_cost_objectives_sort_in_the_expected_direction(objective, expected_first):
    df = pd.DataFrame(
        [
            {
                "design_id": "cheap",
                "diameter_m": 0.5,
                "estimated_build_cost_usd": 50000.0,
                "lift_kg_per_1000_usd": 0.04,
                "cost_per_lift_kg": 25000.0,
                "lift_kg_per_kW": 0.2,
                "lift_mass_equivalent_kg": 2.0,
                "total_power_kW": 10.0,
                "tethered_hover_gap_kg": 5.0,
                "flags": "",
                "infeasible": False,
            },
            {
                "design_id": "efficient",
                "diameter_m": 1.0,
                "estimated_build_cost_usd": 90000.0,
                "lift_kg_per_1000_usd": 0.10,
                "cost_per_lift_kg": 10000.0,
                "lift_kg_per_kW": 0.3,
                "lift_mass_equivalent_kg": 9.0,
                "total_power_kW": 30.0,
                "tethered_hover_gap_kg": 1.0,
                "flags": "",
                "infeasible": False,
            },
        ]
    )

    ranked = rank_candidates(df, objective)

    assert ranked.iloc[0]["design_id"] == expected_first


def test_top_candidate_card_data_contains_expected_fields():
    cards = build_top_candidate_cards(
        decision_fixture_df(), "maximize_lift_per_kW", limit=2
    )

    assert cards[0]["design_id"] == "B"
    for field in [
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
        "hover_tier",
        "bottleneck",
        "flags",
    ]:
        assert field in cards[0]


def test_parallel_coordinate_labels_are_readable_and_include_units():
    expected = {
        "diameter_m": "Diameter (m)",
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
        "tethered_hover_margin_kg": "Tethered hover margin (kg)",
        "untethered_hover_margin_kg": "Untethered hover margin (kg)",
        "tethered_hover_gap_kg": "Legacy tethered shortfall field (kg)",
        "untethered_hover_gap_kg": "Legacy untethered shortfall field (kg)",
    }

    assert {column: parallel_dimension_label(column) for column in expected} == expected
    assert all(
        "_" not in PARALLEL_COORDINATE_LABELS[column]
        for column in PARALLEL_DEFAULT_DIMENSIONS
    )


def test_hover_margin_columns_are_exact_gap_inverse_and_preserve_legacy_fields():
    source = pd.DataFrame(
        {
            "tethered_hover_gap_kg": [4.0, 0.0, -1.5, float("nan")],
            "untethered_hover_margin_kg": [-8.0, 0.0, 2.5, float("inf")],
        }
    )

    result = with_hover_margin_columns(source)

    assert list(result["tethered_hover_margin_kg"][:3]) == [-4.0, -0.0, 1.5]
    assert list(result["tethered_hover_capable"][:3]) == [False, True, True]
    assert list(result["untethered_hover_gap_kg"][:3]) == [8.0, -0.0, -2.5]
    assert list(result["untethered_hover_capable"][:3]) == [False, True, True]
    assert pd.isna(result.loc[3, "tethered_hover_margin_kg"])
    assert pd.isna(result.loc[3, "untethered_hover_gap_kg"])


@pytest.mark.parametrize(
    ("values", "state", "message"),
    [
        ([-4.0, -1.0], "all_below", "All visible cells are below hover."),
        (
            [0.0, 2.0],
            "all_capable",
            "All visible cells are hover-capable under selected assumptions.",
        ),
        ([-1.0, 0.0, 3.0], "mixed", "Visible cells cross the 0 kg hover threshold."),
    ],
)
def test_hover_margin_summary_reports_capability_and_zero_centered_range(
    values, state, message
):
    summary = summarize_hover_margin(values)

    assert summary["state"] == state
    assert summary["message"] == message
    assert summary["color_range"][0] == -summary["color_range"][1]


def test_parallel_constant_dimension_detection_handles_near_constants():
    df = pd.DataFrame(
        {
            "diameter_m": [0.3, 1.0, 2.0],
            "B_T": [0.8, 0.8, 0.8],
            "sigma_S_m": [40.0, 40.000000001, 40.0],
            "delta_m": [0.05, 0.1, 0.2],
        }
    )

    constants = constant_numeric_dimensions(
        df, ["diameter_m", "B_T", "sigma_S_m", "delta_m"]
    )

    assert constants == ["B_T", "sigma_S_m"]


def test_parallel_preparation_hides_constants_and_triggers_low_variation_fallback():
    df = pd.DataFrame(
        {
            "diameter_m": [0.3, 1.0, 2.0],
            "B_T": [0.8, 0.8, 0.8],
            "sigma_S_m": [40.0, 40.0, 40.0],
            "delta_m": [0.1, 0.1, 0.1],
            "lift_kg_per_kW": [0.1, 0.3, 0.2],
            "infeasible": [False, False, False],
        }
    )

    prepared = prepare_parallel_coordinates_data(
        df,
        ["diameter_m", "B_T", "sigma_S_m", "delta_m"],
        use_log_dimensions=False,
    )
    with_constants = prepare_parallel_coordinates_data(
        df,
        ["diameter_m", "B_T", "sigma_S_m", "delta_m"],
        show_constant_dimensions=True,
        use_log_dimensions=False,
    )

    assert prepared.dimensions == ("diameter_m",)
    assert prepared.hidden_constants == ("B_T", "sigma_S_m", "delta_m")
    assert not prepared.has_enough_dimensions
    assert with_constants.dimensions == ("diameter_m", "B_T", "sigma_S_m", "delta_m")
    assert with_constants.has_enough_dimensions


def test_parallel_top_n_filter_uses_rank_direction_and_hides_infeasible():
    selected = select_top_parallel_candidates(
        decision_fixture_df(),
        "lift_kg_per_kW",
        top_n=2,
        hide_infeasible=True,
    )
    lowest_power = select_top_parallel_candidates(
        decision_fixture_df(),
        "total_power_kW",
        top_n=1,
        hide_infeasible=True,
    )

    assert list(selected["design_id"]) == ["B", "A"]
    assert list(selected["rank"]) == [1, 2]
    assert list(lowest_power["design_id"]) == ["A"]


def test_safe_parallel_log_transform_handles_zero_negative_and_nonfinite_values():
    transformed = safe_signed_log10_series(
        pd.Series([0.0, -9.0, 99.0, float("nan"), float("inf"), float("-inf")])
    )

    assert transformed.iloc[0] == 0.0
    assert transformed.iloc[1] == pytest.approx(-1.0)
    assert transformed.iloc[2] == pytest.approx(2.0)
    assert transformed.iloc[3:].isna().all()


def test_broad_numeric_sample_varies_parallel_design_inputs():
    cfg = PrototypeConfig(diameter_m=0.5, target_pressure_Pa=100.0)
    ranges = {
        "diameter_m": (0.3, 4.0),
        "B_T": (0.2, 1.2),
        "sigma_S_m": (5.0, 100.0),
        "delta_m": (0.03, 0.5),
        "eta": (0.05, 0.7),
        "active_area_fraction": (0.1, 1.0),
        "pressure_Pa": (25.0, 200.0),
    }

    sample = build_parameter_sample(
        cfg,
        sampling_mode="random multivariable sample",
        sample_count=80,
        random_seed=13,
        variable_ranges=ranges,
    )

    for column in [
        "diameter_m",
        "B_T",
        "sigma_S_m",
        "delta_m",
        "eta",
        "active_area_fraction",
        "pressure_Pa",
    ]:
        assert sample[column].nunique(dropna=True) > 1


def test_scatter_matrix_data_contains_selected_variables():
    matrix_df = build_scatter_matrix_data(
        decision_fixture_df(),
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

    assert {
        "diameter_m",
        "B_T",
        "sigma_S_m",
        "delta_m",
        "total_power_kW",
        "lift_kg_per_kW",
    }.issubset(matrix_df.columns)
    assert set(matrix_df["design_id"]) == {"A", "B"}


def test_decision_sample_preserves_method_path_columns_and_infeasible_rows():
    ranked = build_decision_space_sample(decision_fixture_df(), "maximize_lift_per_kW")

    assert {
        "plasma_method",
        "magnetic_system",
        "current_drive",
        "power_architecture",
        "prototype_scale",
    }.issubset(ranked.columns)
    assert "C" in set(ranked["design_id"])
    assert ranked["rank"].notna().all()


def test_readable_method_labels_are_applied():
    assert readable_method_label("potassium_seeded_hot_air") == "K-seeded hot air"
    assert readable_method_label("ndfeb_halbach") == "NdFeB Halbach"
    assert readable_method_label("tethered_external") == "Tethered external"


def test_sensitivity_ranking_returns_variables_and_impacts():
    cfg = PrototypeConfig(diameter_m=1.0, target_pressure_Pa=100.0)

    df = build_sensitivity_ranking(cfg, objective_metric="total_power_kW")

    assert set(
        [
            "diameter_m",
            "B_T",
            "sigma_S_m",
            "delta_m",
            "eta",
            "active_area_fraction",
            "pressure_Pa",
        ]
    ).issubset(set(df["variable"]))
    assert "impact_relative" in df.columns
    assert all(
        math.isfinite(value) or pd.isna(value) for value in df["impact_relative"]
    )


def test_pareto_classifier_identifies_nondominated_candidates():
    df = pd.DataFrame(
        [
            {
                "design_id": "A",
                "total_power_kW": 10.0,
                "lift_mass_equivalent_kg": 5.0,
                "lift_kg_per_kW": 0.5,
                "diameter_m": 1.0,
                "tethered_hover_gap_kg": 1.0,
                "infeasible": False,
            },
            {
                "design_id": "B",
                "total_power_kW": 8.0,
                "lift_mass_equivalent_kg": 5.0,
                "lift_kg_per_kW": 0.625,
                "diameter_m": 1.2,
                "tethered_hover_gap_kg": 0.0,
                "infeasible": False,
            },
            {
                "design_id": "C",
                "total_power_kW": 12.0,
                "lift_mass_equivalent_kg": 8.0,
                "lift_kg_per_kW": 0.667,
                "diameter_m": 2.0,
                "tethered_hover_gap_kg": 0.0,
                "infeasible": False,
            },
            {
                "design_id": "D",
                "total_power_kW": 9.0,
                "lift_mass_equivalent_kg": 4.0,
                "lift_kg_per_kW": 0.444,
                "diameter_m": 0.5,
                "tethered_hover_gap_kg": 3.0,
                "infeasible": True,
            },
        ]
    )

    classified = classify_pareto_candidates(df)

    pareto_ids = set(classified.loc[classified["pareto_efficient"], "design_id"])
    assert pareto_ids == {"B", "C"}
    assert not classified.loc[classified["design_id"] == "A", "pareto_efficient"].iloc[
        0
    ]


def test_parameter_space_infeasible_points_do_not_raise():
    cfg = PrototypeConfig(
        diameter_m=0.3,
        target_pressure_Pa=1e80,
        B_T=0.01,
        sigma_S_m=1e-20,
        interaction_thickness_m=1e-6,
        coupling_efficiency=0.001,
        max_current_density_A_m2=1e9,
        max_total_power_W=1e6,
    )

    sample_df = build_parameter_sample(
        cfg, sampling_mode="diameter sweep only", sample_count=4
    )
    heatmap_df = build_heatmap_grid(
        cfg, "B_T", "sigma_S_m", "required_current_density_A_m2", grid_size=3
    )

    assert len(sample_df) >= 2
    assert len(heatmap_df) == 9
    assert sample_df["infeasible"].any() or heatmap_df["infeasible"].any()


def test_method_family_sweep_produces_multiple_categories():
    cfg_a = PrototypeConfig(diameter_m=0.5, target_pressure_Pa=100.0)
    cfg_b = PrototypeConfig(diameter_m=1.0, target_pressure_Pa=100.0, B_T=1.2)

    df = build_method_parameter_sample(
        [
            (
                cfg_a,
                {
                    "plasma_method": "potassium_seeded_hot_air",
                    "magnetic_system": "ndfeb_halbach",
                },
            ),
            (
                cfg_b,
                {
                    "plasma_method": "rf_assisted_seeded",
                    "magnetic_system": "resistive_coil",
                },
            ),
        ],
        numeric_sampling_mode="diameter sweep only",
        max_candidates=20,
    )

    assert set(df["plasma_method"]) == {
        "potassium_seeded_hot_air",
        "rf_assisted_seeded",
    }
    assert set(df["magnetic_system"]) == {"ndfeb_halbach", "resistive_coil"}
    assert df["design_id"].is_unique


def test_method_family_numeric_samples_use_their_own_preset_ranges():
    ehd = PrototypeConfig(
        diameter_m=0.5,
        target_pressure_Pa=100.0,
        B_T=0.8,
        sigma_S_m=1.0e-4,
        interaction_thickness_m=0.002,
        coupling_efficiency=0.01,
    )
    arc = PrototypeConfig(
        diameter_m=0.5,
        target_pressure_Pa=100.0,
        B_T=2.0,
        sigma_S_m=100.0,
        interaction_thickness_m=0.03,
        coupling_efficiency=0.3,
    )

    df = build_method_parameter_sample(
        [
            (
                ehd,
                {
                    "plasma_method": "unseeded_ehd",
                    "magnetic_system": "ndfeb_halbach",
                },
            ),
            (
                arc,
                {
                    "plasma_method": "arc_seeded_mhd",
                    "magnetic_system": "pulsed_copper_coil",
                },
            ),
        ],
        numeric_sampling_mode="random multivariable sample",
        max_candidates=12,
        random_seed=3,
        # Deliberately incompatible shared values. Method-defining variables
        # must come from each selected preset instead of this caller range.
        variable_ranges={
            "B_T": (19.0, 20.0),
            "sigma_S_m": (2000.0, 3000.0),
            "delta_m": (0.7, 0.9),
            "eta": (0.8, 0.9),
        },
    )

    ehd_rows = df[df["plasma_method"] == "unseeded_ehd"]
    arc_rows = df[df["plasma_method"] == "arc_seeded_mhd"]
    assert ehd_rows["B_T"].between(0.2, 1.2).all()
    assert ehd_rows["sigma_S_m"].between(1.0e-6, 1.0e-2).all()
    assert ehd_rows["delta_m"].between(0.0005, 0.01).all()
    assert ehd_rows["eta"].between(0.001, 0.05).all()
    assert arc_rows["B_T"].between(0.5, 8.0).all()
    assert arc_rows["sigma_S_m"].between(10.0, 1000.0).all()
    assert arc_rows["delta_m"].between(0.005, 0.1).all()
    assert arc_rows["eta"].between(0.05, 0.7).all()


def test_method_candidate_budget_represents_every_context_before_extra_samples():
    configs = [
        (
            PrototypeConfig(diameter_m=0.5, target_pressure_Pa=100.0),
            {"plasma_method": f"p{index}"},
        )
        for index in range(5)
    ]

    df = build_method_parameter_sample(
        configs,
        numeric_sampling_mode="random multivariable sample",
        max_candidates=7,
        random_seed=3,
    )

    counts = df.groupby("plasma_method").size()
    assert len(df) == 7
    assert set(counts.index) == {f"p{index}" for index in range(5)}
    assert counts.min() == 1
    assert counts.max() == 2
    assert df.attrs["total_method_combinations"] == 5
    assert df.attrs["sampled_method_combinations"] == 5


def test_broad_method_comparison_is_capped():
    configs = [
        (
            PrototypeConfig(diameter_m=0.5 + index * 0.01, target_pressure_Pa=100.0),
            {"plasma_method": f"p{index}"},
        )
        for index in range(20)
    ]

    df = build_method_parameter_sample(
        configs,
        numeric_sampling_mode="random multivariable sample",
        max_candidates=7,
        random_seed=1,
    )

    assert len(df) == 7
    assert df["plasma_method"].nunique() == 7
    assert df.attrs["total_method_combinations"] == 20
    assert df.attrs["sampled_method_combinations"] == 7


def test_encode_categories_returns_stable_codes_and_labels():
    codes, tickvals, ticktext = encode_categories(pd.Series(["b", "a", "b"]))

    assert list(codes) == [1, 0, 1]
    assert tickvals == [0, 1]
    assert ticktext == ["a", "b"]


def test_method_matrix_summary_returns_expected_dimensions():
    df = pd.DataFrame(
        [
            {
                "plasma_method": "p1",
                "magnetic_system": "m1",
                "lift_kg_per_kW": 1.0,
                "design_id": "A",
                "diameter_m": 1.0,
                "total_power_kW": 10.0,
                "lift_mass_equivalent_kg": 10.0,
                "hover_tier": "force",
                "flags": "",
            },
            {
                "plasma_method": "p1",
                "magnetic_system": "m2",
                "lift_kg_per_kW": 2.0,
                "design_id": "B",
                "diameter_m": 1.0,
                "total_power_kW": 5.0,
                "lift_mass_equivalent_kg": 10.0,
                "hover_tier": "force",
                "flags": "",
            },
            {
                "plasma_method": "p2",
                "magnetic_system": "m1",
                "lift_kg_per_kW": 3.0,
                "design_id": "C",
                "diameter_m": 2.0,
                "total_power_kW": 4.0,
                "lift_mass_equivalent_kg": 12.0,
                "hover_tier": "hover",
                "flags": "",
            },
        ]
    )

    summary = summarize_method_matrix(
        df, "plasma_method", "magnetic_system", "lift_kg_per_kW"
    )

    assert len(summary) == 3
    assert {"plasma_method", "magnetic_system", "lift_kg_per_kW"}.issubset(
        summary.columns
    )


def test_best_method_combination_selection():
    df = pd.DataFrame(
        [
            {
                "design_id": "A",
                "lift_kg_per_kW": 1.0,
                "total_power_kW": 5.0,
                "infeasible": False,
                "plasma_method": "p1",
            },
            {
                "design_id": "B",
                "lift_kg_per_kW": 2.0,
                "total_power_kW": 8.0,
                "infeasible": False,
                "plasma_method": "p2",
            },
            {
                "design_id": "C",
                "lift_kg_per_kW": 5.0,
                "total_power_kW": 1.0,
                "infeasible": True,
                "plasma_method": "p3",
            },
        ]
    )

    best_lift = select_best_method_combination(df, "lift_kg_per_kW")
    best_power = select_best_method_combination(df, "total_power_kW")

    assert best_lift["design_id"] == "B"
    assert best_power["design_id"] == "A"


def test_infeasible_candidates_do_not_crash_method_path_generation():
    cfg = PrototypeConfig(
        diameter_m=0.3,
        target_pressure_Pa=1e80,
        B_T=0.01,
        sigma_S_m=1e-20,
        interaction_thickness_m=1e-6,
        coupling_efficiency=0.001,
        max_current_density_A_m2=1e9,
        max_total_power_W=1e6,
    )

    df = build_method_parameter_sample(
        [(cfg, {"plasma_method": "extreme", "magnetic_system": "weak"})],
        max_candidates=5,
    )
    codes, tickvals, ticktext = encode_categories(df["plasma_method"])

    assert df["infeasible"].any()
    assert list(codes)
    assert tickvals == [0]
    assert ticktext == ["extreme"]


def test_safe_marker_size_returns_finite_positive_for_nan_source():
    sizes = safe_marker_size(pd.Series([float("nan"), float("inf"), -1.0, 0.0]))

    assert len(sizes) == 4
    assert all(math.isfinite(value) and value > 0 for value in sizes)


def test_scatter_preparation_filters_nonfinite_xy_and_sanitizes_size():
    df = pd.DataFrame(
        {
            "x": [1.0, float("nan"), 3.0, float("inf")],
            "y": [2.0, 3.0, float("nan"), 4.0],
            "size": [float("nan"), 5.0, -1.0, float("inf")],
        }
    )

    plot_df, size_col = sanitize_for_plotly_scatter(df, "x", "y", size_col="size")

    assert len(plot_df) == 1
    assert size_col == "_marker_size"
    assert all(math.isfinite(value) and value > 0 for value in plot_df[size_col])


def test_hover_gap_style_all_infeasible_plot_state_is_empty_not_error():
    df = pd.DataFrame(
        {
            "diameter_m": [0.3, 0.5],
            "lift_mass_equivalent_kg": [float("nan"), float("nan")],
            "total_power_kW": [float("nan"), float("nan")],
            "infeasible": [True, True],
            "flags": ["NUMERIC_OVERFLOW", "REQUIRED_POWER_EXTREME"],
        }
    )

    plot_df, size_col = sanitize_for_plotly_scatter(
        df, "diameter_m", "lift_mass_equivalent_kg", size_col="total_power_kW"
    )

    assert plot_df.empty
    assert size_col is None
    assert not has_finite_xy(df, "diameter_m", "lift_mass_equivalent_kg")


def test_all_nan_heatmap_plot_state_is_empty_not_error():
    df = pd.DataFrame(
        {
            "x_value": [1.0, 2.0],
            "y_value": [3.0, 4.0],
            "color_value": [float("nan"), float("nan")],
        }
    )

    plot_df = finite_plot_df(df, ["x_value", "y_value", "color_value"])

    assert plot_df.empty
