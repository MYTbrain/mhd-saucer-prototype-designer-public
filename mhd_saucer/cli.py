"""Command-line entry point for deterministic hover-closure workflows."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

from .hover_closure.continuation import (
    ContinuationRecorder,
    ContinuationRunLock,
    continuation_context_from_parent,
    load_work_records,
    merge_continuation_records,
)
from .hover_closure.packages import (
    PackageError,
    canonical_json_bytes,
    canonical_json_loads,
    semantic_sha256,
    study_result_from_mapping,
    to_primitive,
    verify_package,
    write_candidate_package,
    write_measurement_request_package,
    write_study_json,
)
from .hover_closure.planner import StudyConfig, run_bounded_study
from .hover_closure.provenance import verify_pinned_provenance
from .hover_closure.types import StudyResult


def _quick_config(created_at_utc: str | None = None) -> StudyConfig:
    return StudyConfig(
        created_at_utc=created_at_utc or StudyConfig.created_at_utc,
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=("ndfeb_halbach",),
        current_drive_keys=("direct_electrodes",),
        power_keys=("tethered_external",),
        scenario_ids=("nominal", "00000", "11111"),
        include_scaling_reference=False,
        dense_branch_scan=False,
        evaluation_cap=1000,
    )


def _load_study(path: str | Path) -> dict[str, Any]:
    payload = canonical_json_loads(Path(path).read_bytes())
    if not isinstance(payload, dict) or payload.get("model_version") != "1.0.0":
        raise PackageError("input is not a hover-closure StudyResult v1.0.0")
    return payload


def _load_canonical_study_record(
    path: str | Path,
) -> tuple[dict[str, Any], StudyResult, str]:
    source = Path(path)
    data = source.read_bytes()
    payload = _load_study(source)
    if canonical_json_bytes(payload) != data:
        raise PackageError("continuation parent StudyResult must be canonical JCS")
    return payload, study_result_from_mapping(payload), hashlib.sha256(data).hexdigest()


def _print_study_report(study: Mapping[str, Any]) -> None:
    domain = study["search_domain"]
    estimator = study["confirmatory_estimator"]
    print("Hover Closure Planner 0.4.0 / model 1.0.0")
    print("primary_confirmatory_estimator=F_BI")
    print(f"primary_formula={estimator['formula']}")
    print("confirmatory_design=randomized_complete_four_state_B_I_blocks")
    print("randomization_execution_owner=diagnostic_program_manager")
    print("prototype_exports_execution_seed=false")
    print("prototype_exports_execution_order=false")
    print(
        "secondary_diagnostics=B_odd_at_fixed_I,I_odd_at_fixed_B,approximate_I_times_B,J_parallel_B_null"
    )
    print(
        "evaluated_search_domain="
        f"{domain['diameter_min_m']}-{domain['diameter_max_m']} m bounded prototype search; "
        f"{domain['evaluated_principal_architecture_count']}/{domain['principal_architecture_count']} architectures"
    )
    print(f"bounded_outcome={study['bounded_outcome']}")
    print(f"study_complete={str(study['study_complete']).lower()}")
    print(f"evaluation_count={study['evaluation_count']}/{study['evaluation_cap']}")
    print(f"search_budget_status={domain.get('search_budget_status', 'unknown')}")
    print(
        "global_winner_declared="
        f"{str(bool(study.get('selected_outputs', {}).get('global_winner_declared'))).lower()}"
    )
    if not study["study_complete"]:
        print("ranking_status=partial_nonwinner_search_incomplete")
    for stage_id in ("stage_a", "stage_b", "stage_c", "stage_d"):
        stage = domain.get(stage_id, {})
        processed_count = (
            int(stage.get("evaluated_principal_architecture_count", 0))
            + int(stage.get("evaluated_reference_architecture_count", 0))
            if stage_id == "stage_a"
            else int(stage.get("processed_principal_count", 0))
            if stage_id == "stage_b"
            else int(
                stage.get(
                    "selected_count", len(stage.get("selected_candidate_ids", []))
                )
            )
        )
        print(
            f"search_{stage_id}="
            f"status:{stage.get('status', 'unknown')};"
            f"processed_count:{processed_count};"
            f"unprocessed_count:{len(stage.get('unprocessed_architecture_ids', [])) + len(stage.get('unprocessed_principal', [])) + len(stage.get('unprocessed_large_scale', []))}"
        )
    large_scale_stage = domain.get("large_scale_reference_stage", {})
    print(
        "search_large_scale_reference_stage="
        f"status:{large_scale_stage.get('status', 'not_evaluated')};"
        f"processed_count:{int(large_scale_stage.get('processed_count', 0))};"
        f"unprocessed_count:{len(large_scale_stage.get('unprocessed', []))};"
        "principal_stage_b_contribution:0"
    )
    budget = study.get("budget_ledger", domain.get("evaluation_budget_ledger", {}))
    print(
        "evaluation_budget_ledger="
        + ",".join(f"{key}:{value}" for key, value in sorted(budget.items()))
    )
    for role, selection in study.get("selected_outputs", {}).items():
        if role == "global_winner_declared":
            continue
        if selection is None:
            print(f"selected_role={role}:none")
            continue
        print(
            f"selected_role={role}:candidate:{selection.get('candidate_id')};"
            f"status:{selection.get('status')};rationale:{selection.get('rationale')}"
        )
    scaling = domain.get("scaling_reference_assessment")
    if scaling is None:
        print("scaling_reference_10m=not_evaluated")
    else:
        print("scaling_reference_10m=separate_lane_not_principal_rank_eligible")
        print(f"material_scaling_change={scaling.get('material_scaling_change')}")
        if scaling.get("reason"):
            print(f"scaling_reference_reason={scaling['reason']}")
    escalation = study.get("large_scale_escalation", {})
    print(
        "large_scale_escalation="
        f"{escalation.get('outcome_code') or 'not_required'};"
        f"required:{str(bool(escalation.get('required'))).lower()};"
        f"triggers:{','.join(escalation.get('trigger_reasons', [])) or 'none'}"
    )
    print(
        "large_scale_candidate_count="
        f"{len(study.get('large_scale_candidates', []))};principal_ranking_eligible:false"
    )
    for candidate in study.get("large_scale_candidates", []):
        verification = candidate.get("closure_verification", {})
        print(
            "large_scale_candidate="
            f"{candidate['candidate_id']} "
            f"class:{candidate['closure_classification']} "
            f"nominal_T/W:{candidate['nominal_tw']:.17g} "
            f"robust_lower_T/W:{candidate['robust_lower_tw']:.17g} "
            f"mass_feedback:{verification.get('mass_feedback_stability', 'mass_feedback_incomplete')} "
            "flight_stability:not_evaluated principal_ranking_eligible:false"
        )
    print("B_001=nonblocking_dpm_v0_1_0_handoff_draft")
    print("B_002=resolved_by_authoritative_companion_contract_provenance_only")
    for candidate in study.get("candidates", []):
        roots = candidate["nominal_roots"]
        print(
            "candidate="
            f"{candidate['candidate_id']} rank={candidate.get('study_rank')} "
            f"class={candidate['closure_classification']} "
            f"root_isolation={roots['root_isolation_status']} "
            f"coverage_complete={str(roots['coverage_complete']).lower()}"
        )
        reference = candidate["reference_solution"]
        print(
            "candidate_metrics="
            f"{candidate['candidate_id']} pressure_Pa:{reference['force']['net_pressure_Pa']:.17g} "
            f"force_N:{reference['force']['net_external_force_N']:.17g} "
            f"N_per_kg:{candidate['net_N_per_kg']:.17g} "
            f"N_per_kW:{candidate['net_N_per_kW']:.17g} "
            f"kgf_per_kW:{candidate['net_kgf_per_kW']:.17g} "
            f"sigma_B2_delta:{reference['force']['sigma_B2_delta_S_T2']:.17g} "
            f"ledger_role:{candidate['reference_solution_role']}"
        )
        verification = candidate.get("closure_verification", {})
        print(
            "closure_verification="
            f"candidate:{candidate['candidate_id']} "
            f"algebraic:{str(bool(verification.get('algebraic_closure_verified'))).lower()} "
            f"physical_capacity:{str(bool(verification.get('physical_capacity_constraints_passed'))).lower()} "
            f"mass_feedback:{verification.get('mass_feedback_stability', 'mass_feedback_incomplete')} "
            f"robust_interval:{verification.get('robust_interval_closure', 'unknown')} "
            "flight_stability:not_evaluated"
        )
        audit = candidate.get("search_audit", {})
        print(
            "candidate_search_audit="
            f"candidate:{candidate['candidate_id']} "
            f"stage_A:{str(bool(audit.get('stage_a_complete'))).lower()} "
            f"stage_B:{audit.get('stage_b_status', 'unknown')} "
            f"stage_C:{audit.get('stage_c_status', 'unknown')} "
            f"stage_D:{audit.get('stage_d_status', 'unknown')} "
            f"budget_complete:{str(bool(audit.get('search_budget_complete'))).lower()}"
        )
        report = candidate.get("candidate_report", {})
        if report:
            diagnostic_map = report.get("diagnostic_fixture_force_mapping_N", {})
            hover_map = report.get("hover_fixture_force_mapping_N", {})
            print(
                "candidate_force_mapping="
                f"candidate:{candidate['candidate_id']} "
                f"gross_N:{report.get('gross_lorentz_force_N')} "
                f"net_external_N:{report.get('net_external_force_N')} "
                f"complete_mass_kg:{report.get('complete_system_mass_kg')} "
                f"required_hover_force_N:{report.get('required_hover_force_N')} "
                f"required_hover_pressure_Pa:{report.get('required_hover_pressure_Pa')} "
                f"diagnostic_0p05m2_N:{diagnostic_map.get('area_0p05_m2')} "
                f"diagnostic_0p10m2_N:{diagnostic_map.get('area_0p10_m2')} "
                f"hover_0p05m2_N:{hover_map.get('area_0p05_m2')} "
                f"hover_0p10m2_N:{hover_map.get('area_0p10_m2')}"
            )
            scopes = report.get("accounting_scopes", {})
            print(
                "accounting_modes="
                f"candidate:{candidate['candidate_id']} "
                f"operating_mode:{report.get('operating_mode')} "
                + ",".join(
                    f"{name}:{str(bool(value.get('applicable', True))).lower()}"
                    for name, value in sorted(scopes.items())
                )
            )
        for assessment in candidate.get("threshold_assessments", []):
            print(
                "threshold="
                f"candidate:{candidate['candidate_id']} T/W:{assessment['target_tw']:.2f} "
                f"supported:{str(assessment['threshold_supported']).lower()} "
                f"positive_control_margin:{str(assessment['positive_control_margin']).lower()} "
                f"support_basis:{assessment['support_basis']} "
                f"residual_N:{assessment['force_residual_N']:.17g} "
                f"tolerance_N:{assessment['force_tolerance_N']:.17g}"
            )
        if not roots.get("roots"):
            print(
                f"root={candidate['candidate_id']} none primary_outcome={roots['primary_outcome']}"
            )
        for root in roots.get("roots", []):
            mass_feedback = root.get(
                "mass_feedback_stability",
                root.get("stability", "mass_feedback_incomplete"),
            )
            print(
                "root="
                f"candidate:{candidate['candidate_id']} mass_kg:{root['mass_kg']:.17g} "
                f"mass_feedback:{mass_feedback} physical:{str(root['physically_valid']).lower()} "
                "flight_stability:not_evaluated "
                f"selected_primary:{str(root['selected_primary']).lower()} "
                f"methods:{','.join(root['originating_methods'])}"
            )
        rationale = (
            "lowest_complete_mass_physically_valid_mass_feedback_contracting_root"
            if roots.get("primary_root_mass_kg") is not None
            else "no_primary_root_selected"
        )
        print(
            f"primary_root_rationale={candidate['candidate_id']}:{rationale};"
            f"outcome={roots['primary_outcome']}"
        )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mhd-saucer")
    groups = parser.add_subparsers(dest="group", required=True)
    hover = groups.add_parser(
        "hover-closure", help="bounded complete-system hover closure"
    )
    commands = hover.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="run the deterministic bounded study")
    run.add_argument("--output", required=True, help="canonical StudyResult JSON path")
    run.add_argument(
        "--quick", action="store_true", help="small deterministic smoke domain"
    )
    run.add_argument("--created-at-utc", help="persisted identity timestamp")
    run.add_argument(
        "--verify-pinned-provenance",
        action="store_true",
        help="run the external acceptance/provenance gate before the standalone study",
    )

    continuation = commands.add_parser(
        "continue-search",
        help="resume only missing work from an accepted bounded study",
    )
    continuation.add_argument("--parent-study", required=True)
    continuation.add_argument("--expected-parent-sha256", required=True)
    continuation.add_argument("--checkpoint-dir", required=True)
    continuation.add_argument("--output", required=True)
    continuation.add_argument("--created-at-utc", required=True)
    continuation.add_argument("--evaluation-cap", type=int, default=100_000)
    continuation.add_argument("--principal-limit", type=int, default=720)
    continuation.add_argument("--large-scale-limit", type=int, default=144)
    continuation.add_argument("--branch-limit", type=int, default=16)
    continuation.add_argument(
        "--verify-pinned-provenance",
        action="store_true",
        help="verify accepted external pins before continuation",
    )

    candidate = commands.add_parser("export-candidate", help="export candidate package")
    candidate.add_argument("--study", required=True)
    candidate.add_argument("--output", required=True)

    request = commands.add_parser(
        "export-measurement-request", help="export rich request and draft adapter"
    )
    request.add_argument("--study", required=True)
    request.add_argument("--output", required=True)
    request.add_argument("--candidate-id")

    verify = commands.add_parser(
        "verify-package", help="verify a deterministic package"
    )
    verify.add_argument("package")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "run":
            if args.verify_pinned_provenance:
                verify_pinned_provenance()
            if args.quick:
                config = _quick_config(args.created_at_utc)
            else:
                config = StudyConfig(
                    created_at_utc=args.created_at_utc or StudyConfig.created_at_utc
                )
            study = run_bounded_study(config)
            identity = write_study_json(study, args.output)
            _print_study_report(
                json.loads(Path(args.output).read_text(encoding="utf-8"))
            )
            print(f"study_json={identity['path']}")
            print(f"study_sha256={identity['sha256']}")
            return 0
        if args.command == "continue-search":
            if args.verify_pinned_provenance:
                verify_pinned_provenance()
            _, parent, parent_sha256 = _load_canonical_study_record(args.parent_study)
            expected_parent_sha256 = str(args.expected_parent_sha256).lower()
            if parent_sha256 != expected_parent_sha256:
                raise PackageError(
                    "continuation parent artifact SHA-256 mismatch: "
                    f"expected={expected_parent_sha256} actual={parent_sha256}"
                )
            context = continuation_context_from_parent(parent, parent_sha256)
            checkpoint_dir = Path(args.checkpoint_dir)
            run_lock = ContinuationRunLock(checkpoint_dir)
            run_lock.acquire()
            prior_records = load_work_records(checkpoint_dir)
            merged_parent, prior_summary = merge_continuation_records(
                parent,
                parent_study_sha256=parent_sha256,
                records=prior_records,
            )
            domain = parent.search_domain
            config = StudyConfig(
                created_at_utc=args.created_at_utc,
                scale_keys=tuple(domain["principal_scale_keys"]),
                plasma_keys=tuple(domain["plasma_method_keys"]),
                magnetic_keys=tuple(domain["magnetic_system_keys"]),
                current_drive_keys=tuple(domain["current_drive_keys"]),
                power_keys=tuple(domain["power_architecture_keys"]),
                scenario_ids=tuple(domain["scenario_ids"]),
                include_scaling_reference=bool(parent.large_scale_candidates),
                evaluation_cap=args.evaluation_cap,
                retained_candidate_limit=args.principal_limit,
                large_scale_reference_limit=args.large_scale_limit,
                branch_candidate_limit=args.branch_limit,
                dense_branch_scan=bool(domain["dense_branch_scan_enabled"]),
                scan_points=int(domain["scan_points_per_root_solve"]),
                force_abs_tolerance_N=float(domain["force_abs_tolerance_N"]),
                force_rel_tolerance=float(domain["force_rel_tolerance"]),
            )
            solver_identity = "hover_closure_continuation_solver:" + semantic_sha256(
                {
                    "model_version": parent.model_version,
                    "schema_version": parent.schema_version,
                    "staged_search_profile": "stage_a_d_v1",
                    "scenario_ids": list(config.scenario_ids),
                    "scan_points": config.scan_points,
                    "force_abs_tolerance_N": config.force_abs_tolerance_N,
                    "force_rel_tolerance": config.force_rel_tolerance,
                    "thresholds": [1.0, 1.2, 1.5],
                    "preset_snapshot_sha256": domain["preset_snapshot_sha256"],
                }
            )
            recorder = ContinuationRecorder(
                checkpoint_dir,
                parent,
                parent_sha256,
                solver_identity,
            )
            study = run_bounded_study(
                config,
                prior_study=merged_parent,
                continuation_context=context,
                on_candidate_completed=recorder,
            )
            identity = write_study_json(study, args.output)
            final_records = load_work_records(checkpoint_dir)
            _, final_summary = merge_continuation_records(
                parent,
                parent_study_sha256=parent_sha256,
                records=final_records,
            )
            continuation_summary = {
                "profile": "accepted_study_missing_work_resume_v1",
                "parent_study_path": str(Path(args.parent_study).resolve()),
                "parent_study_sha256": parent_sha256,
                "parent_study_input_sha256": parent.study_input_sha256,
                "parent_search_domain_sha256": parent.search_domain[
                    "search_domain_sha256"
                ],
                "solver_identity": solver_identity,
                "records_reused_at_start": prior_summary.record_count,
                "records_after_run": final_summary.record_count,
                "record_summary": to_primitive(final_summary),
                "study_identity": identity,
                "remaining_principal_count": len(
                    study.search_domain["stage_b"]["unprocessed_principal"]
                ),
                "remaining_large_scale_count": len(
                    study.search_domain["large_scale_reference_stage"]["unprocessed"]
                ),
                "search_budget_status": study.search_domain["search_budget_status"],
                "bounded_outcome": study.bounded_outcome,
                "outcome_codes": list(study.outcome_codes),
                "global_winner_declared": bool(
                    study.selected_outputs.get("global_winner_declared")
                ),
                "physical_build_authorized": False,
            }
            summary_path = Path(args.output).with_suffix(".continuation.json")
            summary_path.write_bytes(canonical_json_bytes(continuation_summary))
            _print_study_report(
                json.loads(Path(args.output).read_text(encoding="utf-8"))
            )
            print(f"continuation_parent_sha256={parent_sha256}")
            print(
                "continuation_records="
                f"reused:{prior_summary.record_count};"
                f"total:{final_summary.record_count}"
            )
            print(f"continuation_summary={summary_path.resolve()}")
            print(f"study_json={identity['path']}")
            print(f"study_sha256={identity['sha256']}")
            run_lock.release()
            return 0
        if args.command == "export-candidate":
            result = write_candidate_package(_load_study(args.study), args.output)
        elif args.command == "export-measurement-request":
            result = write_measurement_request_package(
                _load_study(args.study), args.output, candidate_id=args.candidate_id
            )
        else:
            result = verify_package(args.package)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    except (OSError, ValueError, KeyError, RuntimeError, PackageError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
