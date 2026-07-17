from dataclasses import replace

import pytest

import mhd_saucer.hover_closure.planner as planner_module
from mhd_saucer.hover_closure.planner import (
    CORNER_IDS,
    PRINCIPAL_CURRENT_DRIVE_KEYS,
    PRINCIPAL_MAGNETIC_KEYS,
    PRINCIPAL_PLASMA_KEYS,
    PRINCIPAL_POWER_KEYS,
    PRINCIPAL_SCALE_KEYS,
    SCENARIO_IDS,
    StudyConfig,
    _scaling_summary,
    generate_architecture_cases,
    run_bounded_study,
)
from mhd_saucer.hover_closure.types import RootIsolationStatus
from mhd_saucer.presets import load_all_presets


def test_exact_principal_and_scaling_products_are_stable_and_unique():
    config = StudyConfig(dense_branch_scan=False)
    principal = generate_architecture_cases(config)
    assert len(principal) == 720
    assert all(len(group) == 33 for group in principal)
    ids = [group[0].architecture_id for group in principal]
    assert len(set(ids)) == 720
    assert (
        ids[0]
        == "mini_0p3m__rf_assisted_seeded__ndfeb_halbach__direct_electrodes__tethered_external"
    )
    assert (
        ids[-1]
        == "max_4m__arc_seeded_mhd__hts_superconducting__inductive_drive__hybrid_tether_capacitor"
    )
    assert all(
        "bench" not in item and "10m" not in item and "ideal" not in item
        for item in ids
    )

    scaling = generate_architecture_cases(config, scaling_reference=True)
    assert len(scaling) == 144
    assert all(group[0].vehicle.scale_key == "scaling_10m" for group in scaling)
    assert all(group[0].vehicle.lane == "large_scale_reference" for group in scaling)


def test_allowlists_and_scenario_identity_are_exact():
    assert len(PRINCIPAL_SCALE_KEYS) == 5
    assert len(PRINCIPAL_PLASMA_KEYS) == 3
    assert len(PRINCIPAL_MAGNETIC_KEYS) == 4
    assert len(PRINCIPAL_CURRENT_DRIVE_KEYS) == 3
    assert len(PRINCIPAL_POWER_KEYS) == 4
    assert len(CORNER_IDS) == 32
    assert SCENARIO_IDS == ("nominal",) + tuple(f"{value:05b}" for value in range(32))


def test_corner_bits_select_paired_plasma_state_and_fixed_bundle_order():
    config = StudyConfig(
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=("ndfeb_halbach",),
        current_drive_keys=("direct_electrodes",),
        power_keys=("tethered_external",),
        scenario_ids=("nominal", "00000", "11111"),
        include_scaling_reference=False,
        dense_branch_scan=False,
    )
    nominal, low, high = generate_architecture_cases(config)[0]
    assert nominal.conductivity_S_m == 5.0
    assert nominal.gas_temperature_K == 1800.0
    assert low.magnetic_field_T == 0.2
    assert low.conductivity_S_m == 0.1
    assert low.gas_temperature_K == 1000.0
    assert low.interaction_thickness_m == 0.01
    assert low.orientation_factor == 1.0
    assert low.eta_nonangular == 0.02
    assert low.eta_total == 0.02
    assert (
        low.coupling_source
        == "legacy_coupling_efficiency_with_explicit_theta_pi_over_2_adapter"
    )
    assert low.current_path_m == 0.005
    assert high.magnetic_field_T == 1.2
    assert high.conductivity_S_m == 40.0
    assert high.gas_temperature_K == 2700.0
    assert high.interaction_thickness_m == 0.2
    assert high.eta_total == 0.5
    assert high.current_path_m == 0.1


def test_hybrid_inherits_tether_fields_without_ui_state():
    config = StudyConfig(
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=("ndfeb_halbach",),
        current_drive_keys=("direct_electrodes",),
        power_keys=("hybrid_tether_capacitor",),
        scenario_ids=("nominal",),
        include_scaling_reference=False,
        dense_branch_scan=False,
    )
    case = generate_architecture_cases(config)[0][0]
    assert case.tether_length_m == 3.0
    assert case.tether_resistance_ohm_per_m == 0.001
    assert case.tether_linear_mass_kg_m == 0.05
    assert case.tether_supported_fraction == 0.5
    assert case.buffer_mass_kg == 1.0


def test_quick_study_is_bounded_deterministic_and_keeps_scientific_outcome_separate():
    config = StudyConfig(
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=("ndfeb_halbach",),
        current_drive_keys=("direct_electrodes",),
        power_keys=("tethered_external",),
        include_scaling_reference=False,
        dense_branch_scan=False,
        branch_candidate_limit=1,
        evaluation_cap=1000,
    )
    first = run_bounded_study(config)
    second = run_bounded_study(config)
    assert first == second
    assert first.evaluation_count == first.budget_ledger["total_charged_units"]
    assert first.budget_ledger["stage_a_nominal_fixed_point_solves"] == 3
    assert first.budget_ledger["stage_b_corner_fixed_point_solves"] == 32 * 3
    assert first.budget_ledger["stage_d_sensitivity_solves"] == 10
    assert first.budget_ledger["stage_d_interaction_solves"] == 3
    assert first.budget_ledger["stage_d_tangent_confirmation_solves"] == 1
    assert first.search_domain["diameter_min_m"] == 0.3
    assert first.search_domain["diameter_max_m"] == 4.0
    assert (
        first.source_provenance["production_outcome"] == "real_diagnostic_data_required"
    )
    assert "present architecture" not in first.bounded_outcome
    assert first.candidates[0].evidence_status == "exploratory_unaccepted"
    assert [item.target_tw for item in first.candidates[0].threshold_assessments] == [
        1.0,
        1.2,
        1.5,
    ]
    candidate = first.candidates[0]
    assert candidate.search_audit.stage_a_complete is True
    assert candidate.search_audit.stage_b_status == "complete"
    assert candidate.search_audit.declared_scenario_ids == SCENARIO_IDS
    assert candidate.search_audit.evaluated_scenario_ids == SCENARIO_IDS
    assert candidate.closure_verification.mass_feedback_stability.startswith(
        "mass_feedback_"
    )
    assert candidate.closure_verification.flight_stability_not_evaluated is True
    assert (
        candidate.reference_solution_role
        == "diagnostic_reference_reassembly_not_a_fixed_point"
    )
    assert candidate.reference_solution.mass.complete_mass_kg > 0.0
    assert candidate.reference_solution.power.source_peak_W > 0.0
    assert candidate.net_kgf_per_kW is not None
    assert candidate.roadmap.current_required_rows
    assert candidate.roadmap.sensitivity_ranking
    assert candidate.roadmap.paired_interactions
    assert candidate.roadmap.no_go_thresholds
    assert candidate.roadmap.value_of_information
    assert candidate.roadmap.outcome_measurement_mapping
    report = candidate.candidate_report
    expected_pressure = (
        report["complete_system_mass_kg"] * 9.80665 / report["active_area_m2"]
    )
    assert report["required_hover_pressure_Pa"] == pytest.approx(expected_pressure)
    assert report["diagnostic_fixture_force_mapping_N"] == {
        "area_0p05_m2": 1.0,
        "area_0p10_m2": 2.0,
    }
    assert report["hover_fixture_force_mapping_N"]["area_0p10_m2"] == pytest.approx(
        expected_pressure * 0.10
    )
    assert (
        report["accounting_scopes"]["complete_system_hover"][
            "classification_blocked_by_unquantified_burdens"
        ]
        is True
    )
    assert candidate.closure_classification != "complete_system_hover_candidate"


def test_invalid_preset_triple_fails_closed():
    presets = load_all_presets()
    presets["plasma_methods"]["plasma_methods"]["rf_assisted_seeded"]["sigma_S_m"] = [
        1.0,
        2.0,
    ]
    config = StudyConfig(
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=("ndfeb_halbach",),
        current_drive_keys=("direct_electrodes",),
        power_keys=("tethered_external",),
        scenario_ids=("nominal",),
        include_scaling_reference=False,
        dense_branch_scan=False,
    )
    with pytest.raises(ValueError, match="PRESET_RANGE_INVALID"):
        generate_architecture_cases(config, presets)


def test_evaluation_cap_returns_typed_incomplete_study_not_no_go():
    config = StudyConfig(
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=("ndfeb_halbach",),
        current_drive_keys=("direct_electrodes",),
        power_keys=("tethered_external",),
        include_scaling_reference=False,
        dense_branch_scan=False,
        evaluation_cap=8,
    )
    result = run_bounded_study(config)
    assert result.study_complete is False
    assert result.bounded_outcome == "bounded_prototype_search_incomplete"
    assert result.evaluation_count == 8
    assert result.budget_ledger["stage_a_nominal_fixed_point_solves"] == 3
    assert result.budget_ledger["stage_b_corner_fixed_point_solves"] == 5
    assert "SEARCH_BUDGET_INCOMPLETE" in result.outcome_codes
    assert result.search_domain["evaluation_cap_exhausted"] is True
    assert result.search_domain["next_unprocessed_work_item"].startswith("stage_b:")
    assert result.search_domain["evaluated_principal_architecture_count"] == 1
    assert result.selected_outputs["global_winner_declared"] is False
    assert result.selected_outputs["best_small_prototype_candidate"] is None
    assert result.bounded_outcome != "no_hover_closure_within_bounded_prototype_search"


def test_dense_tw_scan_preserves_root_counts_intervals_and_separate_positive_margin():
    config = StudyConfig(
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=("ndfeb_halbach",),
        current_drive_keys=("direct_electrodes",),
        power_keys=("tethered_external",),
        include_scaling_reference=False,
        dense_branch_scan=True,
        retained_candidate_limit=1,
        evaluation_cap=1000,
    )
    result = run_bounded_study(config)
    scan = result.candidates[0].scenario_root_summaries["dense_tw_scan"]
    assert scan["grid_points"] == 128
    assert len(scan["root_counts"]) == 128
    assert len(scan["physically_valid_mass_feedback_contracting_root_counts"]) == 128
    assert "sampled_supported_intervals" in scan
    assert isinstance(scan["positive_control_margin"], bool)
    assert result.candidates[0].nominal_tw > 0.0
    assert result.candidates[0].nominal_tw >= (scan["highest_supported_tw"] or 0.0)
    assert result.candidates[0].robust_lower_tw <= result.candidates[0].nominal_tw
    assert result.candidates[0].robust_upper_tw >= result.candidates[0].nominal_tw
    certificate = result.candidates[0].scenario_root_summaries["nominal"][
        "analytic_capability_certificate"
    ]
    assert certificate["iterative_target_probe_count"] == 0
    assert (
        certificate["formula_id"] == "quadratic_stable_branch_capacity_certificate_v1"
    )
    assert result.evaluation_count <= result.evaluation_cap
    assert [item.target_tw for item in result.candidates[0].threshold_assessments] == [
        1.0,
        1.2,
        1.5,
    ]


def test_stage_b_overflow_preserves_every_unprocessed_bound_and_declares_no_winner():
    config = StudyConfig(
        scale_keys=("mini_0p3m",),
        plasma_keys=(
            "rf_assisted_seeded",
            "potassium_seeded_hot_air",
            "arc_seeded_mhd",
        ),
        magnetic_keys=("ndfeb_halbach", "pulsed_copper_coil"),
        current_drive_keys=(
            "direct_electrodes",
            "segmented_electrodes",
            "inductive_drive",
        ),
        power_keys=(
            "tethered_external",
            "onboard_battery",
            "onboard_pulse",
            "hybrid_tether_capacitor",
        ),
        include_scaling_reference=False,
        retained_candidate_limit=64,
        branch_candidate_limit=1,
        dense_branch_scan=False,
        scan_points=32,
    )
    result = run_bounded_study(config)
    stage_b = result.search_domain["stage_b"]

    assert len(result.candidates) == 72
    assert result.budget_ledger["stage_a_nominal_fixed_point_solves"] == 72 * 3
    assert stage_b["unprunable_principal_count"] == 72
    assert stage_b["processed_principal_count"] == 64
    assert result.budget_ledger["stage_b_corner_fixed_point_solves"] == 64 * 32 * 3
    assert stage_b["status"] == "SEARCH_BUDGET_INCOMPLETE"
    assert len(stage_b["unprocessed_principal"]) == 8
    assert all(
        {
            "candidate_id",
            "architecture_id",
            "conservative_lower_tw",
            "conservative_upper_tw",
        }
        == set(item)
        for item in stage_b["unprocessed_principal"]
    )
    assert len({item["candidate_id"] for item in stage_b["unprocessed_principal"]}) == 8
    assert all(
        item["conservative_lower_tw"] is not None
        and item["conservative_upper_tw"] is not None
        and item["conservative_lower_tw"] <= item["conservative_upper_tw"]
        for item in stage_b["unprocessed_principal"]
    )
    assert "SEARCH_BUDGET_INCOMPLETE" in result.outcome_codes
    assert result.study_complete is False
    assert result.selected_outputs["global_winner_declared"] is False
    assert result.selected_outputs["best_small_prototype_candidate"] is None
    assert result.bounded_outcome == "bounded_prototype_search_incomplete"
    assert result.bounded_outcome != "no_hover_closure_within_bounded_prototype_search"
    unprocessed_ids = {
        item["candidate_id"] for item in stage_b["unprocessed_principal"]
    }
    assert all(
        not candidate.robust_complete
        and not candidate.robust_assessment.evaluation_complete
        for candidate in result.candidates
        if candidate.candidate_id in unprocessed_ids
    )


def test_stage_c_is_limited_to_sixteen_and_stage_d_work_is_charged():
    result = run_bounded_study(
        StudyConfig(
            scale_keys=("mini_0p3m",),
            plasma_keys=(
                "rf_assisted_seeded",
                "potassium_seeded_hot_air",
                "arc_seeded_mhd",
            ),
            magnetic_keys=("ndfeb_halbach", "pulsed_copper_coil"),
            current_drive_keys=(
                "direct_electrodes",
                "segmented_electrodes",
                "inductive_drive",
            ),
            power_keys=("tethered_external",),
            include_scaling_reference=False,
            retained_candidate_limit=64,
            branch_candidate_limit=16,
            dense_branch_scan=True,
            scan_points=32,
        )
    )
    stage_c = result.search_domain["stage_c"]
    stage_d = result.search_domain["stage_d"]

    assert len(result.candidates) == 18
    assert stage_c["selected_count"] == 16
    assert stage_c["limit"] == 16
    assert len(stage_c["selected_candidate_ids"]) == 16
    assert len(stage_d["selected_candidate_ids"]) == 16
    assert result.budget_ledger["stage_c_branch_fixed_point_solves"] == 16 * 128
    assert result.budget_ledger["stage_d_sensitivity_solves"] == 16 * 10
    assert result.budget_ledger["stage_d_interaction_solves"] == 16 * 3
    assert result.budget_ledger["stage_d_tangent_confirmation_solves"] == 16
    assert (
        sum(
            "dense_tw_scan" in candidate.scenario_root_summaries
            for candidate in result.candidates
        )
        == 16
    )
    assert (
        sum(bool(candidate.stage_d_analysis) for candidate in result.candidates) == 16
    )


@pytest.mark.parametrize(
    "incomplete_category",
    ["stage_b_corner_fixed_point_solves", "stage_d_tangent_confirmation_solves"],
)
def test_non_nominal_root_incompleteness_prohibits_no_go_and_final_winner(
    monkeypatch, incomplete_category
):
    original = planner_module._solve_with_budget
    injected = False

    def incomplete_once(oracle, config, budget, category, work_item):
        nonlocal injected
        roots = original(oracle, config, budget, category, work_item)
        if category == incomplete_category and not injected:
            injected = True
            return replace(
                roots,
                root_isolation_status=RootIsolationStatus.INCOMPLETE,
                coverage_complete=False,
                outcome_codes=tuple(
                    dict.fromkeys((*roots.outcome_codes, "ROOT_ISOLATION_INCOMPLETE"))
                ),
                primary_outcome="ROOT_ISOLATION_INCOMPLETE",
            )
        return roots

    monkeypatch.setattr(planner_module, "_solve_with_budget", incomplete_once)
    result = run_bounded_study(
        StudyConfig(
            scale_keys=("mini_0p3m",),
            plasma_keys=("rf_assisted_seeded",),
            magnetic_keys=("ndfeb_halbach",),
            current_drive_keys=("direct_electrodes",),
            power_keys=("tethered_external",),
            include_scaling_reference=False,
            dense_branch_scan=False,
            branch_candidate_limit=1,
            scan_points=32,
        )
    )

    assert injected is True
    assert result.study_complete is False
    assert result.bounded_outcome == "bounded_prototype_search_incomplete"
    assert "ROOT_ISOLATION_INCOMPLETE" in result.outcome_codes
    assert result.selected_outputs["global_winner_declared"] is False
    assert result.selected_outputs["best_small_prototype_candidate"] is None
    assert result.bounded_outcome != "no_hover_closure_within_bounded_prototype_search"
    if incomplete_category == "stage_b_corner_fixed_point_solves":
        assert result.search_domain["stage_b"]["status"] == "ROOT_ISOLATION_INCOMPLETE"
        assert (
            result.candidates[0].closure_verification.robust_interval_closure
            == "root_isolation_incomplete"
        )
    else:
        assert result.search_domain["stage_d"]["status"] == "ROOT_ISOLATION_INCOMPLETE"


def test_dense_branch_root_incompleteness_is_not_mislabeled_as_budget_exhaustion(
    monkeypatch,
):
    original = planner_module._solve_with_budget
    injected = False

    def incomplete_dense_once(oracle, config, budget, category, work_item):
        nonlocal injected
        roots = original(oracle, config, budget, category, work_item)
        if category == "stage_c_branch_fixed_point_solves" and not injected:
            injected = True
            return replace(
                roots,
                root_isolation_status=RootIsolationStatus.INCOMPLETE,
                coverage_complete=False,
                outcome_codes=tuple(
                    dict.fromkeys((*roots.outcome_codes, "ROOT_ISOLATION_INCOMPLETE"))
                ),
                primary_outcome="ROOT_ISOLATION_INCOMPLETE",
            )
        return roots

    monkeypatch.setattr(planner_module, "_solve_with_budget", incomplete_dense_once)
    result = run_bounded_study(
        StudyConfig(
            scale_keys=("mini_0p3m",),
            plasma_keys=("rf_assisted_seeded",),
            magnetic_keys=("ndfeb_halbach",),
            current_drive_keys=("direct_electrodes",),
            power_keys=("tethered_external",),
            include_scaling_reference=False,
            dense_branch_scan=True,
            branch_candidate_limit=1,
            scan_points=32,
        )
    )

    assert injected is True
    assert result.search_domain["stage_c"]["status"] == "ROOT_ISOLATION_INCOMPLETE"
    assert result.search_domain["search_budget_status"] == "complete"
    assert "ROOT_ISOLATION_INCOMPLETE" in result.outcome_codes
    assert "SEARCH_BUDGET_INCOMPLETE" not in result.outcome_codes
    assert result.study_complete is False
    assert result.selected_outputs["global_winner_declared"] is False


def test_large_scale_lane_is_separate_and_escalation_does_not_replace_small_selection():
    result = run_bounded_study(
        StudyConfig(
            plasma_keys=("rf_assisted_seeded",),
            magnetic_keys=("ndfeb_halbach",),
            current_drive_keys=("direct_electrodes",),
            power_keys=("tethered_external",),
            include_scaling_reference=True,
            branch_candidate_limit=2,
            dense_branch_scan=False,
            scan_points=32,
        )
    )

    assert len(result.candidates) == 5
    assert len(result.large_scale_candidates) == 1
    assert all(candidate.search_lane == "principal" for candidate in result.candidates)
    assert all(
        candidate.search_lane == "large_scale_reference"
        for candidate in result.large_scale_candidates
    )
    assert not (
        {candidate.candidate_id for candidate in result.candidates}
        & {candidate.candidate_id for candidate in result.large_scale_candidates}
    )
    assert result.large_scale_escalation["principal_ranking_eligible"] is False
    assert result.large_scale_escalation["required"] is True
    assert (
        result.large_scale_escalation["outcome_code"]
        == "LARGE_SCALE_ESCALATION_REQUIRED"
    )
    assert "LARGE_SCALE_ESCALATION_REQUIRED" in result.outcome_codes
    assert result.large_scale_escalation["best_large_scale_reference_candidate_id"] in {
        candidate.candidate_id for candidate in result.large_scale_candidates
    }
    assert result.selected_outputs["best_small_prototype_candidate"] is not None
    assert (
        result.selected_outputs[
            "best_complete_system_hover_candidate_across_all_evaluated_scales"
        ]
        is None
    )
    assert result.selected_outputs["global_winner_declared"] is True
    assert result.search_domain["stage_b"]["processed_principal_count"] == 5
    assert "processed_large_scale_count" not in result.search_domain["stage_b"]
    assert result.search_domain["large_scale_reference_stage"]["processed_count"] == 1
    assert (
        result.search_domain["large_scale_reference_stage"][
            "principal_stage_b_candidate_count_contribution"
        ]
        == 0
    )
    assert result.budget_ledger["stage_b_corner_fixed_point_solves"] == 5 * 32 * 3
    assert (
        result.budget_ledger["large_scale_reference_corner_fixed_point_solves"]
        == 32 * 3
    )


def test_scaling_reference_zero_support_and_power_law_material_change_rules():
    base = run_bounded_study(
        StudyConfig(
            scale_keys=("mini_0p3m",),
            plasma_keys=("rf_assisted_seeded",),
            magnetic_keys=("ndfeb_halbach",),
            current_drive_keys=("direct_electrodes",),
            power_keys=("tethered_external",),
            include_scaling_reference=False,
            dense_branch_scan=False,
        )
    ).candidates[0]
    scales = ("mini_0p3m", "small_0p5m", "medium_1m", "large_2m", "max_4m")
    zero_principal = tuple(
        replace(base, scale_key=scale, robust_lower_tw=0.0, study_rank=index)
        for index, scale in enumerate(scales, start=1)
    )
    zero_reference = (replace(base, scale_key="scaling_10m", robust_lower_tw=0.0),)
    zero = _scaling_summary(zero_principal, zero_reference)
    assert zero["material_scaling_change"] is False
    assert zero["reason"] == "NO_THRESHOLD_SUPPORT_ACROSS_PRINCIPAL_AND_REFERENCE"

    tw = (0.03, 0.05, 0.1, 0.2, 0.4)
    power_law = tuple(
        replace(base, scale_key=scale, robust_lower_tw=value, study_rank=index)
        for index, (scale, value) in enumerate(zip(scales, tw), start=1)
    )
    exact = _scaling_summary(
        power_law,
        (replace(base, scale_key="scaling_10m", robust_lower_tw=1.0),),
    )
    assert exact["material_scaling_change"] is False
    shifted = _scaling_summary(
        power_law,
        (replace(base, scale_key="scaling_10m", robust_lower_tw=1.11),),
    )
    assert shifted["material_scaling_change"] is True


def test_study_and_candidate_identities_include_solver_affecting_config():
    common = dict(
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=("ndfeb_halbach",),
        current_drive_keys=("direct_electrodes",),
        power_keys=("tethered_external",),
        include_scaling_reference=False,
        dense_branch_scan=False,
    )
    low_resolution = run_bounded_study(StudyConfig(**common, scan_points=64))
    high_resolution = run_bounded_study(StudyConfig(**common, scan_points=256))
    assert low_resolution.study_input_sha256 != high_resolution.study_input_sha256
    assert (
        low_resolution.candidates[0].candidate_id
        != high_resolution.candidates[0].candidate_id
    )
    assert low_resolution.search_domain["scenario_ids"] == list(SCENARIO_IDS)
    assert low_resolution.search_domain["scan_points_per_root_solve"] == 64
