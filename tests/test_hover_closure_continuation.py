from dataclasses import replace

from mhd_saucer.hover_closure.packages import (
    canonical_json_bytes,
    semantic_sha256,
    study_result_from_mapping,
    to_primitive,
)
from mhd_saucer.hover_closure.planner import (
    SCENARIO_IDS,
    StudyConfig,
    StudyContinuationContext,
    run_bounded_study,
)


def _two_architecture_config(*, retained: int, created_at: str) -> StudyConfig:
    return StudyConfig(
        created_at_utc=created_at,
        scale_keys=("mini_0p3m",),
        plasma_keys=("rf_assisted_seeded",),
        magnetic_keys=("ndfeb_halbach", "resistive_coil"),
        current_drive_keys=("direct_electrodes",),
        power_keys=("tethered_external",),
        scenario_ids=SCENARIO_IDS,
        include_scaling_reference=False,
        retained_candidate_limit=retained,
        branch_candidate_limit=2,
        dense_branch_scan=False,
        evaluation_cap=10_000,
    )


def _context(parent):
    domain = parent.search_domain
    return StudyContinuationContext(
        parent_study_sha256=semantic_sha256(parent),
        parent_study_input_sha256=parent.study_input_sha256,
        parent_search_domain_sha256=str(domain["search_domain_sha256"]),
        parent_evaluation_count=parent.evaluation_count,
        parent_budget_ledger=parent.budget_ledger,
        parent_completed_principal_stage_b_count=int(
            domain["stage_b"]["processed_principal_count"]
        ),
        parent_completed_reference_stage_b_count=0,
        principal_unresolved_bounds_sha256=semantic_sha256(
            domain["stage_b"]["unprocessed_principal"]
        ),
        large_scale_unresolved_bounds_sha256=semantic_sha256([]),
        scaling_assessment_sha256=semantic_sha256(
            domain.get("scaling_reference_assessment")
        ),
    )


def test_study_result_canonical_deserialization_round_trip():
    study = run_bounded_study(
        _two_architecture_config(retained=1, created_at="2026-07-12T22:30:00Z")
    )
    primitive = to_primitive(study)
    restored = study_result_from_mapping(primitive)
    assert restored == study
    assert canonical_json_bytes(restored) == canonical_json_bytes(study)


def test_continuation_reuses_completed_stage_b_and_evaluates_only_missing_candidate():
    parent = run_bounded_study(
        _two_architecture_config(retained=1, created_at="2026-07-12T22:30:00Z")
    )
    assert parent.search_domain["stage_b"]["processed_principal_count"] == 1
    assert len(parent.search_domain["stage_b"]["unprocessed_principal"]) == 1
    accepted_completed_id = parent.retained_candidate_ids[0]
    callbacks = []

    continued = run_bounded_study(
        replace(
            _two_architecture_config(retained=2, created_at="2026-07-12T22:31:00Z"),
            evaluation_cap=10_000,
        ),
        prior_study=parent,
        continuation_context=_context(parent),
        on_candidate_completed=lambda stage, before, after, delta: callbacks.append(
            (stage, before.candidate_id, after.candidate_id, dict(delta))
        ),
    )

    stage_b_callbacks = [item for item in callbacks if item[0] == "stage_b"]
    assert len(stage_b_callbacks) == 1
    assert stage_b_callbacks[0][1] != accepted_completed_id
    assert accepted_completed_id not in {item[1] for item in stage_b_callbacks}
    assert (
        continued.budget_ledger["stage_b_corner_fixed_point_solves"]
        - parent.budget_ledger["stage_b_corner_fixed_point_solves"]
        == 96
    )
    assert continued.search_domain["stage_b"]["processed_principal_count"] == 2
    assert continued.search_domain["stage_b"]["unprocessed_principal"] == []
    assert continued.search_domain["search_budget_status"] == "complete"
    assert (
        continued.search_domain["continuation"]["repeated_completed_evaluation_count"]
        == 0
    )
    assert set(continued.retained_candidate_ids) == {
        candidate.candidate_id for candidate in continued.candidates
    }
