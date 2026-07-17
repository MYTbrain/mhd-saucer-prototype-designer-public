from dataclasses import replace

from app.ux_scorecard import (
    BEGINNER_NAVIGATION_LABELS,
    PRIMARY_LABELS,
    UX_CATEGORY_MAX_POINTS,
    current_app_ux_context,
    evaluate_ux_scorecard,
    has_raw_snake_case,
    large_table_visible_by_default,
    metric_has_unit,
    metric_help_text,
    navigation_affordance_passes,
    no_build_wording_is_safe,
    pre_cleanup_ux_context,
    primary_labels_are_readable,
    scorecard_issue_rows,
    selected_candidate_note,
    too_many_primary_kpis,
    too_many_warning_chip_rows,
)


def test_scorecard_total_and_categories_are_bounded_and_sum_correctly():
    baseline = evaluate_ux_scorecard(pre_cleanup_ux_context())
    current = evaluate_ux_scorecard(current_app_ux_context())

    assert sum(UX_CATEGORY_MAX_POINTS.values()) == 100
    assert 0 <= baseline.total_score <= 100
    assert 0 <= current.total_score <= 100
    assert baseline.total_score == sum(baseline.category_scores.values())
    assert current.total_score == sum(current.category_scores.values())
    assert current.total_score > baseline.total_score
    assert set(current.category_scores) == set(UX_CATEGORY_MAX_POINTS)
    assert all(
        0 <= current.category_scores[category] <= maximum
        for category, maximum in UX_CATEGORY_MAX_POINTS.items()
    )
    perfect = evaluate_ux_scorecard(
        replace(current_app_ux_context(), consistent_card_heights=True)
    )
    assert perfect.category_scores == UX_CATEGORY_MAX_POINTS
    assert perfect.total_score == 100


def test_issue_metadata_and_recommended_fixes_are_valid():
    context = replace(
        current_app_ux_context(),
        dominant_primary_chart_count=3,
        live_outputs_update=False,
        next_action_visible=False,
    )
    scorecard = evaluate_ux_scorecard(context)

    assert scorecard.issues
    assert all(
        issue.severity in {"critical", "high", "medium", "low"}
        for issue in scorecard.issues
    )
    assert all(
        issue.audience in {"beginner-facing", "advanced-only"}
        for issue in scorecard.issues
    )
    assert all(
        issue.fixability in {"automatically-fixable", "manual-design-review-needed"}
        for issue in scorecard.issues
    )
    assert {issue.audience for issue in scorecard.issues} == {
        "beginner-facing",
        "advanced-only",
    }
    assert scorecard.recommended_fixes
    assert all(fix.strip() for fix in scorecard.recommended_fixes)


def test_top_issues_are_sorted_by_severity_then_impact():
    context = replace(
        current_app_ux_context(),
        live_outputs_update=False,
        next_action_visible=False,
        consistent_card_heights=False,
    )
    scorecard = evaluate_ux_scorecard(context)
    rows = scorecard_issue_rows(scorecard, limit=10)

    assert scorecard.issues[0].severity == "critical"
    assert rows[0]["Severity"] == "Critical"
    assert len(rows) <= 10


def test_raw_snake_case_and_primary_label_readability():
    assert has_raw_snake_case("tethered_hover_margin_kg")
    assert not has_raw_snake_case("Tethered hover margin (kg)")
    assert primary_labels_are_readable(PRIMARY_LABELS)
    assert all(not has_raw_snake_case(label) for label in BEGINNER_NAVIGATION_LABELS)
    assert not primary_labels_are_readable(["lift_mass_equivalent_kg"])


def test_clutter_heuristics_cover_kpis_tables_and_warning_rows():
    assert too_many_primary_kpis(9)
    assert not too_many_primary_kpis(8)
    assert too_many_warning_chip_rows(4)
    assert not too_many_warning_chip_rows(3)
    assert large_table_visible_by_default(True, 20)
    assert not large_table_visible_by_default(False, 20)
    assert not large_table_visible_by_default(True, 5)


def test_metric_units_help_and_navigation_affordance_helpers():
    assert metric_has_unit("Diameter", "m")
    assert metric_has_unit("Hover tier", "")
    assert not metric_has_unit("Total power", "")
    assert metric_help_text("sigma")
    assert metric_help_text("B_T")
    assert metric_help_text("estimated_build_cost_usd")
    assert navigation_affordance_passes(clickable=True, active_state_obvious=True)
    assert not navigation_affordance_passes(clickable=True, active_state_obvious=False)


def test_selected_candidate_and_no_build_wording_helpers():
    assert (
        selected_candidate_note(True) == "Selected candidate differs from live controls"
    )
    assert selected_candidate_note(False) == "Selected candidate matches live controls"
    assert no_build_wording_is_safe("Physical build locked / not authorized")
    assert not no_build_wording_is_safe("Build authorized")
    assert not no_build_wording_is_safe("Build this prototype")
