import json

from streamlit.testing.v1 import AppTest

from mhd_saucer.authoritative_package import DEFAULT_PACKAGE_ZIP
from mhd_saucer.authoritative_registry import load_accepted_package_registry
from mhd_saucer.solver import PrototypeConfig, solve_prototype


def selectbox_by_label(app: AppTest, label: str):
    return next(selectbox for selectbox in app.selectbox if selectbox.label == label)


def button_by_label(app: AppTest, label: str):
    return next(button for button in app.button if button.label == label)


def quick_slider_by_label(app: AppTest, label: str):
    return [slider for slider in app.slider if slider.label == label][-1]


def state_audit(app: AppTest) -> dict:
    return json.loads(app.json[0].value)


def test_prototype_config_accepts_ui_guardrail_fields():
    cfg = PrototypeConfig(
        diameter_m=0.5,
        max_current_density_A_m2=1e8,
        max_current_A=2e6,
        max_voltage_V=5e5,
        max_ohmic_power_W=2e9,
        max_total_power_W=3e9,
        max_onboard_gross_mass_kg=2e6,
    )

    sol = solve_prototype(cfg)

    assert sol.config.max_current_A == 2e6
    assert sol.config.max_total_power_W == 3e9


def test_streamlit_app_config_path_smoke():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=10)

    assert len(app.exception) == 0
    assert any(button.label == "Apply preset defaults" for button in app.button)
    assert any(button.label == "Reset all" for button in app.button)
    assert any(slider.label.startswith("Diameter") for slider in app.slider)
    assert any(slider.label.startswith("Magnetic field B") for slider in app.slider)
    assert selectbox_by_label(app, "Heatmap view preset").value == "B vs sigma: lift/kW"
    assert app.session_state["parameter_heatmap_x"] == "B_T"
    assert app.session_state["parameter_heatmap_y"] == "sigma_S_m"
    assert app.session_state["parameter_heatmap_metric"] == "lift_kg_per_kW"
    assert app.session_state["parameter_heatmap_contour_metric"] == "total_power_kW"
    assert app.session_state["parameter_heatmap_facet"] == "delta_m"
    assert app.session_state["parameter_heatmap_cell_labels"] is False


def test_hover_test_goal_applies_declared_mode_and_power_without_locking_override():
    app = AppTest.from_file("app/streamlit_app.py")
    app.run(timeout=20)

    selectbox_by_label(app, "Test goal").set_value("burst_untethered_hover").run(
        timeout=30
    )

    assert len(app.exception) == 0
    assert app.session_state["calculation_mode"] == "Hover-margin analysis"
    assert app.session_state["power_key"] == "onboard_pulse"

    selectbox_by_label(app, "Power architecture").set_value("tethered_external").run(
        timeout=30
    )

    assert len(app.exception) == 0
    assert app.session_state["power_key"] == "tethered_external"

    selectbox_by_label(app, "Test goal").set_value("accepted_checkout").run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["calculation_mode"] == (
        "Solve required current/power for target pressure"
    )


def test_small_optimizer_receives_selected_ui_objective(monkeypatch):
    import mhd_saucer.optimizer as optimizer

    calls: list[str] = []
    original_grid_search = optimizer.grid_search

    def recording_grid_search(*args, **kwargs):
        calls.append(kwargs["objective"])
        return original_grid_search(*args, **kwargs)

    monkeypatch.setattr(optimizer, "grid_search", recording_grid_search)
    app = AppTest.from_file("app/streamlit_app.py")
    app.run(timeout=20)

    selectbox_by_label(app, "Optimization target").set_value(
        "Maximize measurement SNR"
    ).run(timeout=30)
    button_by_label(app, "Run small optimizer").click().run(timeout=40)

    assert len(app.exception) == 0
    assert calls[-1] == "max_b_odd_force"


def test_authoritative_stage1_status_panel_renders_from_validated_package():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=20)

    assert len(app.exception) == 0
    assert any(tab.label == "Scientific Status" for tab in app.tabs)
    assert any(
        expander.label == "Assumptions and warnings" for expander in app.expander
    )
    assert any("Authority" in markdown.value for markdown in app.markdown)
    assert any("v3 package validated" in markdown.value for markdown in app.markdown)
    assert any("Canonical rows" in markdown.value for markdown in app.markdown)
    assert any("Legacy rows quarantined" in markdown.value for markdown in app.markdown)
    assert any("Physical build" in markdown.value for markdown in app.markdown)
    assert any(
        "Authoritative interpretation of selected row" in markdown.value
        for markdown in app.markdown
    )
    assert any(
        expander.label == "Nearby canonical v3 diagnostic reference"
        for expander in app.expander
    )
    assert any("Force geometry" in markdown.value for markdown in app.markdown)
    assert any("Current geometry" in markdown.value for markdown in app.markdown)
    assert any(
        "Pilot measurements needed to reduce uncertainty" in markdown.value
        for markdown in app.markdown
    )
    assert any(tab.label == "Measurement Plan" for tab in app.tabs)
    assert any(
        "Unresolved quantities preventing state advancement" in markdown.value
        for markdown in app.markdown
    )
    assert any(
        "Value-of-information planning order" in markdown.value
        for markdown in app.markdown
    )
    assert any(
        expander.label == "Invalid-state reasons and decision boundaries"
        for expander in app.expander
    )
    assert any(
        multiselect.label == "Controls documented in current pilot record"
        for multiselect in app.multiselect
    )
    assert any("Missing controls" in markdown.value for markdown in app.markdown)
    assert any(
        expander.label == "Full measurement and table inventory"
        for expander in app.expander
    )
    assert any(
        "legacy/idealized reduced model" in caption.value for caption in app.caption
    )
    accepted = load_accepted_package_registry()
    package_identity = "\n".join(code.value for code in app.code)
    assert accepted.accepted_zip_sha256 in package_identity
    assert accepted.promotion_timestamp in package_identity
    assert "Source: Accepted registry" in package_identity


def test_authoritative_stage1_status_fails_closed_without_raw_traceback(
    monkeypatch, tmp_path
):
    monkeypatch.setenv(
        "MHD_AUTHORITATIVE_PACKAGE_ZIP",
        str(tmp_path / "missing_authoritative_package.zip"),
    )
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=20)

    assert len(app.exception) == 0
    assert any(
        "Authoritative package validation failed" in error.value for error in app.error
    )
    assert any(
        "Authoritative ranking is unavailable" in error.value for error in app.error
    )


def test_development_override_package_fails_closed_at_runtime(monkeypatch):
    monkeypatch.setenv("MHD_AUTHORITATIVE_PACKAGE_ZIP", str(DEFAULT_PACKAGE_ZIP))
    monkeypatch.setenv("MHD_AUTHORITATIVE_PACKAGE_DEV_MODE", "1")
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)

    assert len(app.exception) == 0
    assert any(
        "Authoritative package validation failed" in error.value for error in app.error
    )
    assert all(
        warning.value != "Development override package in use."
        for warning in app.warning
    )


def test_product_workbench_compacts_controls_and_limits_recipe_cards():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=20)

    assert len(app.exception) == 0
    assert [tab.label for tab in app.tabs[:8]] == [
        "Start Here",
        "Compare",
        "Explore",
        "Heatmaps",
        "Candidates",
        "Measurement Plan",
        "Scientific Status",
        "Advanced",
    ]
    assert (
        selectbox_by_label(app, "What are you optimizing for?").value
        == "lowest_tethered_hover_gap"
    )
    assert selectbox_by_label(app, "Manual candidate selection")
    assert any(checkbox.label == "Tethered only" for checkbox in app.checkbox)
    assert any(
        checkbox.label == "Authoritative candidates only" for checkbox in app.checkbox
    )
    assert any(
        checkbox.label == "Show only tethered margin >= 0" for checkbox in app.checkbox
    )
    assert any(
        checkbox.label == "Show only near-hover candidates" for checkbox in app.checkbox
    )
    assert any(
        checkbox.label == "Show diagnostic-only candidates" for checkbox in app.checkbox
    )
    assert any(expander.label == "Plain-English glossary" for expander in app.expander)
    assert (
        sum(
            markdown.value.startswith('<div class="mhd-guided-card')
            for markdown in app.markdown
        )
        == 8
    )
    assert any("mhd-infographic" in markdown.value for markdown in app.markdown)
    assert any("mhd-hover-gauge" in markdown.value for markdown in app.markdown)
    assert any("Hover Closure Workbench" in markdown.value for markdown in app.markdown)
    assert any(button.label == "Select design" for button in app.button)
    expander_labels = [expander.label for expander in app.expander]
    assert "More recommendation lenses (7)" in expander_labels
    assert "Metric context and explanations" in expander_labels
    assert "Compare top candidates" in expander_labels
    assert "UX scorecard" in expander_labels
    assert "Current design details" in expander_labels
    assert "Candidate table" in expander_labels
    assert "Full candidate data" in expander_labels
    assert "Exact recipe values" in expander_labels
    assert "Candidate generation" in expander_labels
    assert "Cost model" in expander_labels
    assert "Candidate filters" in expander_labels
    assert "Selected candidate raw row" in expander_labels
    assert "Live tuning controls" in expander_labels
    assert selectbox_by_label(app, "Selected candidate")
    assert (
        next(radio for radio in app.radio if radio.label == "Color mode").value
        == "Optimization goodness"
    )
    assert not any(
        selectbox.label == "Diameter sweep mass scaling" for selectbox in app.selectbox
    )
    assert sum("<h3>Rank " in markdown.value for markdown in app.markdown) == 3


def test_guided_optimizer_authority_filter_fails_closed_and_reset_restores_defaults():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    assert len(app.exception) == 0
    assert app.tabs[0].label == "Start Here"
    assert app.session_state["guided_objective"] == "lowest_tethered_hover_gap"
    assert app.session_state["guided_max_diameter_m"] == 4.0

    authority_only = next(
        checkbox
        for checkbox in app.checkbox
        if checkbox.label == "Authoritative candidates only"
    )
    authority_only.set_value(True).run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["guided_authoritative_only"] is True
    assert any(
        "No candidates meet all guided constraints" in warning.value
        for warning in app.warning
    )

    button_by_label(app, "Reset all").click().run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["guided_authoritative_only"] is False
    assert app.session_state["guided_exploratory_allowed"] is True
    assert app.session_state["guided_max_diameter_m"] == 4.0
    assert app.session_state["guided_show_diagnostic_only"] is True
    assert app.session_state["guided_hover_shortlist"] == "all"


def test_guided_recommendation_button_updates_selected_design_without_state_error():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    current = str(app.session_state["guided_selected_candidate"])
    candidates = [
        button
        for button in app.button
        if button.label == "Select design" and not str(button.key).endswith(current)
    ]
    assert candidates
    target = candidates[0]
    key_suffix = str(target.key).removeprefix("guided_select_recommendation_")
    expected_design_id = key_suffix.split("_", 1)[1]

    target.click().run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["guided_selected_candidate"] == expected_design_id


def test_selected_candidate_can_load_into_canonical_live_controls():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    selected = selectbox_by_label(app, "Manual candidate selection")
    selected_label = selected.options[selected.index]
    expected_diameter = float(selected_label.split("D=", 1)[1].split(" m", 1)[0])

    button_by_label(app, "Load selected candidate into live controls").click().run(
        timeout=40
    )

    assert len(app.exception) == 0
    assert app.session_state["diameter"] == expected_diameter
    assert state_audit(app)["candidate_current_diameter_m"] == expected_diameter


def test_hover_capability_checkboxes_filter_candidates_and_reset_cleanly():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    tethered = next(
        checkbox
        for checkbox in app.checkbox
        if checkbox.label == "Tethered hover-capable only"
    )
    untethered = next(
        checkbox
        for checkbox in app.checkbox
        if checkbox.label == "Untethered hover-capable only"
    )
    hide_idealized = next(
        checkbox
        for checkbox in app.checkbox
        if checkbox.label == "Hide idealized candidates"
    )

    assert tethered.value is False
    assert untethered.value is False
    assert hide_idealized.value is False

    tethered.set_value(True).run(timeout=30)
    assert len(app.exception) == 0
    assert app.session_state["filter_tethered_hover_capable"] is True
    assert any("No candidates can hover" in warning.value for warning in app.warning)

    next(
        checkbox
        for checkbox in app.checkbox
        if checkbox.label == "Untethered hover-capable only"
    ).set_value(True).run(timeout=30)
    assert len(app.exception) == 0
    assert app.session_state["filter_untethered_hover_capable"] is True

    next(
        checkbox
        for checkbox in app.checkbox
        if checkbox.label == "Hide idealized candidates"
    ).set_value(True).run(timeout=30)
    assert len(app.exception) == 0
    assert app.session_state["filter_hide_idealized_candidates"] is True
    assert any(
        "non-idealized assumption filters" in warning.value for warning in app.warning
    )

    button_by_label(app, "Reset all").click().run(timeout=30)
    assert len(app.exception) == 0
    assert app.session_state["filter_tethered_hover_capable"] is False
    assert app.session_state["filter_untethered_hover_capable"] is False
    assert app.session_state["filter_hide_idealized_candidates"] is False


def test_color_mode_cost_objective_and_lower_is_better_note_render_cleanly():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    assert len(app.exception) == 0
    assert selectbox_by_label(app, "Cost model mode").value == "rough_default_estimates"

    selectbox_by_label(app, "Ranking objective").set_value("minimize_total_power").run(
        timeout=30
    )
    next(radio for radio in app.radio if radio.label == "Color mode").set_value(
        "Raw metric"
    ).run(timeout=30)

    assert len(app.exception) == 0
    assert any(
        "For this raw metric, lower values are better." in caption.value
        for caption in app.caption
    )

    selectbox_by_label(app, "Ranking objective").set_value(
        "minimize_estimated_build_cost"
    ).run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["decision_objective"] == "minimize_estimated_build_cost"

    selectbox_by_label(app, "Cost model mode").set_value("disabled").run(timeout=30)

    assert len(app.exception) == 0
    assert any(
        "selected ranking objective requires the cost model" in warning.value
        for warning in app.warning
    )


def test_selected_candidate_design_id_drives_recipe_and_downloads():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    selected = selectbox_by_label(app, "Selected candidate")
    assert len(selected.options) > 1
    target_design_id = selected.options[-1].split("|", 1)[0].split()[1]

    selected.set_value(target_design_id).run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["selected_decision_candidate"] == target_design_id
    assert any(
        f"Selected legacy exploratory recipe: {target_design_id}" in markdown.value
        for markdown in app.markdown
    )
    download_labels = [button.label for button in app.get("download_button")]
    assert "Download recipe JSON" in download_labels
    assert "Download recipe CSV" in download_labels


def test_primary_authoritative_labels_are_readable_and_cost_mass_are_exploratory():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)

    assert len(app.exception) == 0
    markdown_text = "\n".join(markdown.value for markdown in app.markdown)
    assert "pressure_density_demo" not in markdown_text
    assert "locked_not_authorized" not in markdown_text
    assert "Legacy exploratory build-cost trade view" in markdown_text
    assert any(
        "Legacy exploratory mass and power accounting" in caption.value
        for caption in app.caption
    )


def test_parallel_coordinates_defaults_to_solver_backed_broad_numeric_view():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=20)

    assert len(app.exception) == 0
    assert (
        selectbox_by_label(app, "Parallel coordinates data source").value
        == "Broad numeric sample"
    )
    assert selectbox_by_label(app, "Parallel rank metric").value == "selected_objective"
    assert selectbox_by_label(app, "Parallel color metric").value == "lift_kg_per_kW"
    assert (
        next(
            slider for slider in app.slider if slider.label == "Show top N candidates"
        ).value
        == 50
    )
    assert (
        next(
            checkbox
            for checkbox in app.checkbox
            if checkbox.key == "parallel_hide_infeasible"
        ).value
        is True
    )
    assert (
        next(
            checkbox
            for checkbox in app.checkbox
            if checkbox.label == "Show constant dimensions"
        ).value
        is False
    )
    assert (
        next(
            checkbox
            for checkbox in app.checkbox
            if checkbox.label == "Use log-scaled dimensions for large-range variables"
        ).value
        is True
    )
    assert any(
        "Parallel coordinates: numeric design pattern" in markdown.value
        for markdown in app.markdown
    )
    assert any(
        "Each line is a candidate design. Good candidates have high lift/kW, low power, and high hover margin."
        in caption.value
        for caption in app.caption
    )
    assert not any("undefined" in markdown.value.lower() for markdown in app.markdown)


def test_live_tuning_updates_canonical_and_resyncs_on_apply_and_reset():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=20)
    assert len(app.exception) == 0

    live_diameter = next(
        slider for slider in app.slider if slider.label == "Diameter (m)"
    )
    live_diameter.set_value(1.0).run(timeout=20)
    assert len(app.exception) == 0
    assert app.session_state["diameter"] == 1.0
    assert app.session_state["quick_diameter"] == 1.0

    button_by_label(app, "Apply preset defaults").click().run(timeout=20)
    assert len(app.exception) == 0
    assert app.session_state["diameter"] == 0.5
    assert app.session_state["live_diameter"] == 0.5

    button_by_label(app, "Reset all").click().run(timeout=20)
    assert len(app.exception) == 0
    assert app.session_state["live_diameter"] == 0.5


def test_10m_heatmap_reference_toggle_hides_then_marks_reference_without_error():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=20)
    selectbox_by_label(app, "Diameter exploration range").set_value(
        "Include 10 m reference"
    ).run(timeout=30)
    selectbox_by_label(app, "Prototype scale").set_value("scaling_10m").run(timeout=30)
    selectbox_by_label(app, "Heatmap view preset").set_value(
        "D vs B: tethered hover margin"
    ).run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["diameter"] == 10.0
    assert state_audit(app)["diameter_exploration_max_m"] == 10.0
    assert any(
        "10 m scaling reference shown in the selected extrapolation range."
        in markdown.value
        for markdown in app.markdown
    )


def test_extreme_range_enables_100m_without_changing_default_prototype_mode():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    assert (
        selectbox_by_label(app, "Diameter exploration range").value
        == "Prototype range: 0.3-4 m"
    )
    assert app.session_state["guided_max_diameter_m"] == 4.0

    selectbox_by_label(app, "Diameter exploration range").set_value(
        "Extreme extrapolation: 0.3-100 m"
    ).run(timeout=40)
    selectbox_by_label(app, "Prototype scale").set_value("extrapolation_100m").run(
        timeout=40
    )

    assert len(app.exception) == 0
    assert app.session_state["diameter"] == 100.0
    assert app.session_state["guided_max_diameter_m"] == 100.0
    audit = state_audit(app)
    assert audit["diameter_exploration_max_m"] == 100.0
    assert audit["candidate_current_diameter_m"] == 100.0
    assert any(
        "Outside primary prototype range" in markdown.value for markdown in app.markdown
    )


def test_quick_inputs_update_live_and_candidate_current_outputs_together():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    before = state_audit(app)
    quick_slider_by_label(app, "Diameter (m) - editable assumption").set_value(1.0).run(
        timeout=40
    )
    after_diameter = state_audit(app)

    assert len(app.exception) == 0
    assert after_diameter["live_design_diameter_m"] == 1.0
    assert after_diameter["candidate_current_diameter_m"] == 1.0
    assert after_diameter["live_active_area_m2"] > before["live_active_area_m2"]
    assert (
        after_diameter["live_lift_mass_equivalent_kg"]
        > before["live_lift_mass_equivalent_kg"]
    )
    assert (
        after_diameter["candidate_current_lift_mass_equivalent_kg"]
        == after_diameter["live_lift_mass_equivalent_kg"]
    )
    assert (
        after_diameter["current_design_signature"] != before["current_design_signature"]
    )

    quick_slider_by_label(app, "Pressure target (Pa) - editable assumption").set_value(
        200.0
    ).run(timeout=40)
    after_pressure = state_audit(app)

    assert len(app.exception) == 0
    assert (
        after_pressure["live_lift_mass_equivalent_kg"]
        > after_diameter["live_lift_mass_equivalent_kg"]
    )
    assert after_pressure["candidate_current_pressure_Pa"] == 200.0
    assert (
        after_pressure["candidate_current_lift_mass_equivalent_kg"]
        == after_pressure["live_lift_mass_equivalent_kg"]
    )

    quick_slider_by_label(app, "Magnetic field B (T) - editable assumption").set_value(
        1.0
    ).run(timeout=40)
    after_field = state_audit(app)

    assert len(app.exception) == 0
    assert after_field["live_B_T"] == 1.0
    assert after_field["candidate_current_B_T"] == 1.0
    assert (
        after_field["candidate_current_total_power_W"]
        == after_field["live_total_power_W"]
    )
    assert after_field["live_total_power_W"] < after_pressure["live_total_power_W"]


def test_quick_diameter_apply_and_reset_paths_do_not_mutate_widget_state_after_render():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=10)
    assert len(app.exception) == 0

    diameter_slider = next(
        slider for slider in app.slider if slider.label.startswith("Diameter")
    )
    diameter_slider.set_value(1.0).run(timeout=10)
    assert len(app.exception) == 0

    apply_button = next(
        button for button in app.button if button.label == "Apply preset defaults"
    )
    apply_button.click().run(timeout=10)
    assert len(app.exception) == 0

    reset_button = next(button for button in app.button if button.label == "Reset all")
    reset_button.click().run(timeout=10)
    assert len(app.exception) == 0


def test_hover_margin_high_burden_render_path_does_not_raise():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=10)
    assert len(app.exception) == 0

    calculation_mode = next(
        selectbox
        for selectbox in app.selectbox
        if selectbox.label == "Calculation mode"
    )
    calculation_mode.set_value("Hover-margin analysis").run(timeout=20)
    assert len(app.exception) == 0

    magnetic_system = next(
        selectbox for selectbox in app.selectbox if selectbox.label == "Magnetic system"
    )
    magnetic_system.set_value("hts_superconducting").run(timeout=20)
    assert len(app.exception) == 0


def test_heatmap_view_preset_callback_updates_compact_control_state():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=20)
    assert len(app.exception) == 0

    selectbox_by_label(app, "Heatmap view preset").set_value(
        "D vs B: tethered hover margin"
    ).run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["parameter_heatmap_x"] == "diameter_m"
    assert app.session_state["parameter_heatmap_y"] == "B_T"
    assert app.session_state["parameter_heatmap_metric"] == "tethered_hover_margin_kg"
    assert app.session_state["parameter_heatmap_contour_metric"] == "total_power_kW"
    assert app.session_state["parameter_heatmap_facet"] == "power_architecture"

    button_by_label(app, "Reset all").click().run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["parameter_heatmap_view_preset"] == "B vs sigma: lift/kW"
    assert app.session_state["parameter_heatmap_x"] == "B_T"
    assert app.session_state["parameter_heatmap_y"] == "sigma_S_m"


def test_hover_margin_heatmap_uses_capability_copy_without_gap_goodness_language():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    selectbox_by_label(app, "Heatmap view preset").set_value(
        "D vs B: tethered hover margin"
    ).run(timeout=30)

    assert len(app.exception) == 0
    visible_text = "\n".join(
        [item.value for item in app.markdown]
        + [item.value for item in app.caption]
        + [item.value for item in app.warning]
    )
    assert "Goodness: lower tether gap" not in visible_text
    assert "hover margin" in visible_text.lower()
    assert any(
        message in visible_text
        for message in (
            "All visible cells are below hover.",
            "All visible cells are hover-capable under selected assumptions.",
            "Visible cells cross the 0 kg hover threshold.",
        )
    )


def test_authoritative_heatmap_filter_hides_legacy_cells_without_error():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=30)
    authority_filter = next(
        checkbox
        for checkbox in app.checkbox
        if checkbox.key == "primary_heatmap_authority_only"
    )
    assert authority_filter.value is False

    authority_filter.set_value(True).run(timeout=30)

    assert len(app.exception) == 0
    assert app.session_state["primary_heatmap_authority_only"] is True
    assert any(
        "No authoritative rank-eligible heatmap cells are available" in warning.value
        for warning in app.warning
    )


def test_workflow_dropdown_changes_update_canonical_defaults():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=10)
    assert len(app.exception) == 0
    assert app.session_state["diameter"] == 0.5
    assert app.session_state["B"] == 0.8

    selectbox_by_label(app, "Prototype scale").set_value("large_2m").run(timeout=20)
    assert len(app.exception) == 0
    assert app.session_state["diameter"] == 2.0
    assert app.session_state["dry_mass"] == 45.0

    selectbox_by_label(app, "Magnetic system").set_value("hts_superconducting").run(
        timeout=20
    )
    assert len(app.exception) == 0
    assert app.session_state["B"] == 5.0

    selectbox_by_label(app, "Plasma method").set_value("rf_assisted_seeded").run(
        timeout=20
    )
    assert len(app.exception) == 0
    assert app.session_state["sigma"] == 5.0
    assert app.session_state["delta"] == 0.05
    assert app.session_state["eta"] == 0.15


def test_manual_override_preserved_then_apply_and_reset_clear_it():
    app = AppTest.from_file("app/streamlit_app.py")

    app.run(timeout=10)
    assert len(app.exception) == 0

    quick_slider_by_label(app, "Diameter (m) - editable assumption").set_value(1.0).run(
        timeout=10
    )
    assert len(app.exception) == 0
    assert app.session_state["diameter"] == 1.0

    selectbox_by_label(app, "Prototype scale").set_value("large_2m").run(timeout=20)
    assert len(app.exception) == 0
    assert app.session_state["diameter"] == 1.0
    assert app.session_state["dry_mass"] == 45.0

    button_by_label(app, "Apply preset defaults").click().run(timeout=20)
    assert len(app.exception) == 0
    assert app.session_state["diameter"] == 2.0

    button_by_label(app, "Reset all").click().run(timeout=20)
    assert len(app.exception) == 0
    assert app.session_state["scale_key"] == "small_0p5m"
    assert app.session_state["diameter"] == 0.5


def test_ideal_magnetic_field_hover_heatmap_constructs_contour_without_error():
    app = AppTest.from_file("app/streamlit_app.py")
    app.run(timeout=30)

    selectbox_by_label(app, "Magnetic system").set_value("ideal_field").run(timeout=30)
    selectbox_by_label(app, "Heatmap view preset").set_value(
        "D vs B: tethered hover margin"
    ).run(timeout=40)

    assert len(app.exception) == 0
    assert app.session_state["magnetic_key"] == "ideal_field"
    assert app.session_state["parameter_heatmap_metric"] == "tethered_hover_margin_kg"


def test_custom_100m_log_heatmap_reports_full_sampled_domain():
    app = AppTest.from_file("app/streamlit_app.py")
    app.run(timeout=30)

    selectbox_by_label(app, "Diameter exploration range").set_value(
        "Custom max diameter"
    ).run(timeout=30)
    next(
        number_input
        for number_input in app.number_input
        if number_input.label == "Custom max diameter (m)"
    ).set_value(100.0).run(timeout=35)
    next(
        checkbox
        for checkbox in app.checkbox
        if checkbox.label == "Use log diameter axis"
    ).set_value(True).run(timeout=35)
    selectbox_by_label(app, "Prototype scale").set_value("extrapolation_100m").run(
        timeout=40
    )
    selectbox_by_label(app, "Magnetic system").set_value("ideal_field").run(timeout=40)
    selectbox_by_label(app, "Heatmap view preset").set_value(
        "D vs B: tethered hover margin"
    ).run(timeout=45)
    next(
        control
        for control in app.segmented_control
        if control.label == "Infographic source"
    ).set_value("Live slider design").run(timeout=40)

    assert len(app.exception) == 0
    assert state_audit(app)["diameter_exploration_max_m"] == 100.0
    assert app.session_state["use_log_diameter_axis"] is True
    assert any(
        "Diameter domain" in markdown.value and "0.3-100 m" in markdown.value
        for markdown in app.markdown
    )
    assert any(
        "Shared physical scale: 100 m diameter" in markdown.value
        and "Viewing: live slider design" in markdown.value
        for markdown in app.markdown
    )
