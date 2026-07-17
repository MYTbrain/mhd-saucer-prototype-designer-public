from streamlit.testing.v1 import AppTest

from app.hover_closure_views import (
    _search_stage_rows,
    _selected_role_rows,
    exports_match_current_selection,
)


def test_hover_closure_surfaces_render_without_running_full_study():
    app = AppTest.from_file("app/streamlit_app.py")
    app.run(timeout=40)
    assert len(app.exception) == 0
    markdown = "\n".join(item.value for item in app.markdown)
    assert "Complete-system hover closure" in markdown
    assert "Primary confirmatory design: randomized four-state B/I blocks" in markdown
    assert "Hover-closure integration boundary" in markdown
    button_labels = [button.label for button in app.button]
    assert "Run bounded hover-closure study" in button_labels
    assert any("F_BI" in item.value for item in app.code)
    assert any(
        "DPM generates and commits the execution seed" in item.value
        for item in app.info
    )


def test_prepared_request_exports_are_bound_to_study_and_selected_candidate():
    study = {"study_input_sha256": "study-a"}
    exports = {
        "study_input_sha256": "study-a",
        "selected_candidate_id": "candidate-a",
    }
    assert exports_match_current_selection(exports, study, "candidate-a")
    assert not exports_match_current_selection(exports, study, "candidate-b")
    assert not exports_match_current_selection(
        exports, {"study_input_sha256": "study-b"}, "candidate-a"
    )


def test_staged_search_and_typed_role_rows_preserve_partial_nonwinner_evidence():
    study = {
        "search_domain": {
            "stage_a": {
                "status": "complete",
                "evaluated_principal_architecture_count": 720,
                "evaluated_reference_architecture_count": 144,
            },
            "stage_b": {
                "status": "SEARCH_BUDGET_INCOMPLETE",
                "processed_principal_count": 64,
                "unprocessed_principal": [{"candidate_id": "unprocessed"}],
            },
            "stage_c": {
                "status": "complete",
                "selected_count": 16,
                "selected_candidate_ids": [f"candidate-{index}" for index in range(16)],
            },
            "stage_d": {
                "status": "complete",
                "selected_candidate_ids": ["candidate-1"],
            },
            "large_scale_reference_stage": {
                "status": "SEARCH_BUDGET_INCOMPLETE",
                "processed_count": 16,
                "unprocessed": [{"candidate_id": "reference-unprocessed"}],
                "principal_stage_b_candidate_count_contribution": 0,
            },
        },
        "selected_outputs": {
            "selected_diagnostic_candidate": {
                "candidate_id": "diagnostic-1",
                "status": "provisional_partial_nonwinner",
                "rationale": "typed diagnostic role",
            },
            "best_small_prototype_candidate": None,
            "global_winner_declared": False,
        },
    }
    stages = _search_stage_rows(study)
    assert [row["Selected/processed"] for row in stages] == [864, 64, 16, 1, 16]
    assert stages[1]["Unprocessed"] == 1
    assert stages[4]["Unprocessed"] == 1
    roles = _selected_role_rows(study)
    assert roles[0]["Candidate"] == "diagnostic-1"
    assert roles[0]["Status"] == "provisional_partial_nonwinner"
    assert roles[1]["Candidate"] == "None"
