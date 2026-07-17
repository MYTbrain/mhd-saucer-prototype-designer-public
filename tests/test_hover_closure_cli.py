import json
from mhd_saucer.cli import main
from mhd_saucer.hover_closure.packages import write_study_json
from mhd_saucer.hover_closure.planner import (
    SCENARIO_IDS,
    StudyConfig,
    run_bounded_study,
)


def test_cli_quick_run_exports_bounded_study_and_required_language(tmp_path, capsys):
    study = tmp_path / "study.json"
    result = main(
        [
            "hover-closure",
            "run",
            "--quick",
            "--output",
            str(study),
        ]
    )
    assert result == 0
    output = capsys.readouterr().out
    assert "primary_confirmatory_estimator=F_BI" in output
    assert "secondary_diagnostics=B_odd_at_fixed_I" in output
    assert "bounded prototype search" in output
    assert (
        "B_002=resolved_by_authoritative_companion_contract_provenance_only" in output
    )
    assert "randomization_execution_owner=diagnostic_program_manager" in output
    assert "prototype_exports_execution_seed=false" in output
    assert "prototype_exports_execution_order=false" in output
    assert "search_stage_a=status:complete;processed_count:1" in output
    assert (
        "search_large_scale_reference_stage=status:not_evaluated;"
        "processed_count:0;unprocessed_count:0;principal_stage_b_contribution:0"
        in output
    )
    assert "evaluation_budget_ledger=" in output
    assert "selected_role=selected_diagnostic_candidate:" in output
    assert "candidate_force_mapping=" in output
    assert "gross_N:" in output and "net_external_N:" in output
    assert "accounting_modes=" in output
    assert "mass_feedback:mass_feedback_incomplete" in output
    assert "flight_stability:not_evaluated" in output
    assert "large_scale_candidate_count=0;principal_ranking_eligible:false" in output
    payload = json.loads(study.read_text(encoding="utf-8"))
    assert payload["bounded_outcome"] == "bounded_prototype_search_incomplete"
    assert "SEARCH_BUDGET_INCOMPLETE" in payload["outcome_codes"]
    assert "randomization_seed" not in payload["confirmatory_estimator"]
    assert "schedule_identity_sha256" not in payload["confirmatory_estimator"]


def test_cli_package_round_trip(tmp_path, capsys):
    study = tmp_path / "study.json"
    candidate = tmp_path / "candidate.zip"
    request = tmp_path / "request.zip"
    assert main(["hover-closure", "run", "--quick", "--output", str(study)]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                "hover-closure",
                "export-candidate",
                "--study",
                str(study),
                "--output",
                str(candidate),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "hover-closure",
                "export-measurement-request",
                "--study",
                str(study),
                "--output",
                str(request),
            ]
        )
        == 0
    )
    assert main(["hover-closure", "verify-package", str(candidate)]) == 0
    assert main(["hover-closure", "verify-package", str(request)]) == 0
    assert candidate.is_file()
    assert request.is_file()


def test_cli_continue_search_reuses_parent_and_is_idempotent(tmp_path, capsys):
    parent_result = run_bounded_study(
        StudyConfig(
            created_at_utc="2026-07-12T22:30:00Z",
            scale_keys=("mini_0p3m",),
            plasma_keys=("rf_assisted_seeded",),
            magnetic_keys=("ndfeb_halbach", "resistive_coil"),
            current_drive_keys=("direct_electrodes",),
            power_keys=("tethered_external",),
            scenario_ids=SCENARIO_IDS,
            include_scaling_reference=False,
            retained_candidate_limit=1,
            branch_candidate_limit=2,
            dense_branch_scan=False,
            evaluation_cap=10_000,
        )
    )
    parent = tmp_path / "parent.json"
    parent_identity = write_study_json(parent_result, parent)
    checkpoint = tmp_path / "records"
    first = tmp_path / "continued-a.json"
    second = tmp_path / "continued-b.json"
    common = [
        "hover-closure",
        "continue-search",
        "--parent-study",
        str(parent),
        "--expected-parent-sha256",
        parent_identity["sha256"],
        "--checkpoint-dir",
        str(checkpoint),
        "--created-at-utc",
        "2026-07-12T22:31:00Z",
        "--evaluation-cap",
        "10000",
        "--principal-limit",
        "2",
        "--branch-limit",
        "2",
    ]

    assert main([*common, "--output", str(first)]) == 0
    capsys.readouterr()
    payload = json.loads(first.read_text(encoding="utf-8"))
    assert payload["search_domain"]["stage_b"]["unprocessed_principal"] == []
    assert (
        payload["search_domain"]["continuation"]["repeated_completed_evaluation_count"]
        == 0
    )
    assert (
        payload["budget_ledger"]["stage_a_nominal_fixed_point_solves"]
        == parent_result.budget_ledger["stage_a_nominal_fixed_point_solves"]
    )
    assert len(list(checkpoint.glob("*.json"))) >= 1

    assert main([*common, "--output", str(second)]) == 0
    capsys.readouterr()
    assert first.read_bytes() == second.read_bytes()
