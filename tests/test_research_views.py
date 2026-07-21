from __future__ import annotations

from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from app.research_views import (
    DECADE_ORDER,
    _resource_ingredient_assignments,
    _source_display_table,
    coverage_matrix_data,
    decade_label,
    impact_coverage_figure,
    project_impact_marker_size,
    research_timeline_figure,
)
from mhd_saucer.research_frontier import load_research_frontier


def test_project_impact_marker_size_is_bounded_and_monotonic():
    sizes = [project_impact_marker_size(value) for value in (0, 30, 60, 90, 100)]
    assert sizes == sorted(sizes)
    assert sizes[0] == 6.0
    assert sizes[-1] == 24.0


def test_decade_labels_preserve_undated_and_early_sources():
    assert decade_label(None) == "Undated"
    assert decade_label(pd.NA) == "Undated"
    assert decade_label(1902) == "pre-1950"
    assert decade_label(1978) == "1970s"
    assert decade_label(2026) == "2020s"


def test_coverage_matrix_distinguishes_primary_resources_from_linked_assignments():
    snapshot = load_research_frontier()
    threshold = snapshot.manifest["impact_semantics"]["high_project_impact_threshold"]
    primary = coverage_matrix_data(
        snapshot.resources,
        high_impact_threshold=threshold,
        ingredient_assignment="primary",
    )
    linked = coverage_matrix_data(
        snapshot.resources,
        high_impact_threshold=threshold,
        ingredient_assignment="all_linked",
    )
    expected_links = int(
        snapshot.resources["ingredient_ids"]
        .map(lambda value: len(str(value).split(";")))
        .sum()
    )

    assert int(primary["source_count"].sum()) == snapshot.summary.resource_count
    assert int(linked["source_count"].sum()) == expected_links
    assert expected_links > snapshot.summary.resource_count
    assert set(linked["decade"]) <= set(DECADE_ORDER)
    assert int(primary["high_impact_count"].sum()) == (
        snapshot.summary.high_project_impact_count
    )


def test_timeline_and_matrix_figures_preserve_filtered_counts():
    snapshot = load_research_frontier()
    filtered = snapshot.resources_for(
        ["I01", "I06"],
        ingredient_assignment="primary",
        minimum_project_impact=40,
        include_undated=True,
    )
    timeline = research_timeline_figure(filtered, ingredient_assignment="primary")
    matrix = impact_coverage_figure(
        filtered, high_impact_threshold=40, ingredient_assignment="primary"
    )

    plotted_points = sum(len(trace.x) for trace in timeline.data)
    assert plotted_points == int(filtered["year"].notna().sum())
    assert len(timeline.data) > 0
    assert len(matrix.data) == 1
    assert matrix.data[0].type == "heatmap"


def test_linked_timeline_expands_only_the_selected_ingredient_lanes():
    snapshot = load_research_frontier()
    filtered = snapshot.resources_for(["I12"], ingredient_assignment="all_linked")
    assignments = _resource_ingredient_assignments(
        filtered,
        ingredient_assignment="all_linked",
        selected_ingredient_ids=["I12"],
    )
    timeline = research_timeline_figure(
        filtered,
        ingredient_assignment="all_linked",
        selected_ingredient_ids=["I12"],
    )

    assert set(assignments["ingredient_id"]) == {"I12"}
    assert assignments["resource_id"].nunique() == len(filtered)
    assert sum(len(trace.x) for trace in timeline.data) == int(
        assignments["year"].notna().sum()
    )


def test_timeline_figure_handles_empty_and_undated_only_filters():
    snapshot = load_research_frontier()

    empty = snapshot.resources.iloc[0:0].copy()
    undated = snapshot.resources[snapshot.resources["year"].isna()].head(5)

    assert len(research_timeline_figure(empty).data) == 0
    assert len(research_timeline_figure(undated).data) == 0


def test_complete_source_register_is_not_limited_to_preview_size():
    snapshot = load_research_frontier()

    preview = _source_display_table(snapshot.resources)
    complete = _source_display_table(snapshot.resources, limit=None)

    assert len(preview) == 250
    assert len(complete) == snapshot.summary.resource_count
    assert complete.iloc[0]["Project impact"] >= complete.iloc[-1]["Project impact"]


def test_research_atlas_page_renders_without_exceptions():
    page = Path(__file__).parents[1] / "app" / "pages" / "1_Research_Atlas.py"
    app = AppTest.from_file(str(page))

    app.run(timeout=30)

    assert not app.exception
    metric_labels = {metric.label for metric in app.metric}
    assert {"Resources", "Dated", "Undated"} <= metric_labels
    assert any(label.startswith("High impact") for label in metric_labels)
    assignment_control = next(
        control
        for control in app.segmented_control
        if control.label == "Ingredient assignment"
    )
    assert assignment_control.value == "All linked ingredients"
    assert any("non-additive" in caption.value for caption in app.caption)


def test_main_app_connects_current_measurement_preset_to_candidate_research():
    page = Path(__file__).parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(str(page))

    app.run(timeout=45)

    assert not app.exception
    match_frames = [
        element.value
        for element in app.dataframe
        if isinstance(element.value, pd.DataFrame)
        and "Recipe field" in element.value.columns
    ]
    assert match_frames
    assert any(
        frame["Recipe field"].eq("measurement_key").any() for frame in match_frames
    )
