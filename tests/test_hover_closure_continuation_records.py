from dataclasses import replace
from pathlib import Path

import pytest

from mhd_saucer.hover_closure.continuation import (
    STAGE_ORDER,
    ContinuationError,
    ContinuationRecorder,
    ContinuationRunLock,
    continuation_context_from_parent,
    load_work_records,
    make_work_record,
    merge_continuation_records,
    write_work_record_atomic,
)
from mhd_saucer.hover_closure.packages import (
    canonical_json_bytes,
    canonical_json_loads,
    semantic_sha256,
)
from mhd_saucer.hover_closure.planner import StudyConfig, run_bounded_study


PARENT_ARTIFACT_SHA256 = "a" * 64
SOLVER_IDENTITY = "hover_closure_solver_1.0.0:test-fixture"


@pytest.fixture(scope="module")
def parent_study():
    return run_bounded_study(
        StudyConfig(
            scale_keys=("mini_0p3m",),
            plasma_keys=("rf_assisted_seeded",),
            magnetic_keys=("ndfeb_halbach",),
            current_drive_keys=("direct_electrodes",),
            power_keys=("tethered_external",),
            scenario_ids=("nominal", "00000", "11111"),
            include_scaling_reference=True,
            retained_candidate_limit=1,
            large_scale_reference_limit=1,
            branch_candidate_limit=1,
            dense_branch_scan=False,
            evaluation_cap=1_000,
        )
    )


def _principal_chain(parent_study):
    initial = parent_study.candidates[0]
    after_stage_b = replace(initial, information_gain=initial.information_gain + 1.0)
    ranked_stage_c_input = replace(
        after_stage_b,
        study_rank=7,
        pareto_eligible=True,
        pareto_efficient=True,
    )
    after_stage_c = replace(
        ranked_stage_c_input,
        evidence_distance=ranked_stage_c_input.evidence_distance + 2.0,
    )
    stage_b = make_work_record(
        parent_study=parent_study,
        parent_study_sha256=PARENT_ARTIFACT_SHA256,
        stage="stage_b",
        input_candidate=initial,
        output_candidate=after_stage_b,
        solver_identity=SOLVER_IDENTITY,
        budget_delta={"stage_b_corner_fixed_point_solves": 3},
    )
    stage_c = make_work_record(
        parent_study=parent_study,
        parent_study_sha256=PARENT_ARTIFACT_SHA256,
        stage="stage_c",
        input_candidate=ranked_stage_c_input,
        output_candidate=after_stage_c,
        solver_identity=SOLVER_IDENTITY,
        budget_delta={"stage_c_branch_fixed_point_solves": 2},
    )
    return initial, ranked_stage_c_input, after_stage_c, stage_b, stage_c


def test_context_binds_exact_accepted_unresolved_sets(parent_study):
    context = continuation_context_from_parent(parent_study, PARENT_ARTIFACT_SHA256)
    stage_b = parent_study.search_domain["stage_b"]
    large_stage = parent_study.search_domain["large_scale_reference_stage"]

    assert context.parent_study_sha256 == PARENT_ARTIFACT_SHA256
    assert context.parent_study_input_sha256 == parent_study.study_input_sha256
    assert (
        context.parent_search_domain_sha256
        == parent_study.search_domain["search_domain_sha256"]
    )
    assert context.parent_evaluation_count == parent_study.evaluation_count
    assert dict(context.parent_budget_ledger) == dict(parent_study.budget_ledger)
    assert context.principal_unresolved_bounds_sha256 == semantic_sha256(
        stage_b["unprocessed_principal"]
    )
    assert context.large_scale_unresolved_bounds_sha256 == semantic_sha256(
        large_stage["unprocessed"]
    )
    assert context.scaling_assessment_sha256 == semantic_sha256(
        parent_study.search_domain["scaling_reference_assessment"]
    )


def test_recorder_writes_canonical_atomic_records_and_merge_applies_hash_chain(
    tmp_path: Path, parent_study
):
    initial, ranked_stage_c_input, after_stage_c, stage_b, stage_c = _principal_chain(
        parent_study
    )
    recorder = ContinuationRecorder(
        tmp_path, parent_study, PARENT_ARTIFACT_SHA256, SOLVER_IDENTITY
    )

    # Deliberately persist in reverse order; loading is by declared stage order.
    stage_c_path = recorder.record(
        "stage_c",
        ranked_stage_c_input,
        after_stage_c,
        {"stage_c_branch_fixed_point_solves": 2},
    )
    stage_b_path = recorder.record(
        "stage_b",
        initial,
        replace(initial, information_gain=initial.information_gain + 1.0),
        {"stage_b_corner_fixed_point_solves": 3},
    )
    assert stage_b_path.read_bytes() == canonical_json_bytes(stage_b)
    assert stage_c_path.read_bytes() == canonical_json_bytes(stage_c)

    loaded = load_work_records(tmp_path)
    assert tuple(item.stage for item in loaded) == ("stage_b", "stage_c")
    assert tuple(item.stage for item in loaded) == tuple(
        stage for stage in STAGE_ORDER if stage in {"stage_b", "stage_c"}
    )

    merged, summary = merge_continuation_records(
        parent_study,
        parent_study_sha256=PARENT_ARTIFACT_SHA256,
        records=loaded,
    )
    assert parent_study.candidates[0] == initial
    assert merged.candidates[0] == after_stage_c
    assert merged.large_scale_candidates == parent_study.large_scale_candidates
    assert merged.evaluation_count == parent_study.evaluation_count + 5
    assert (
        merged.budget_ledger["stage_b_corner_fixed_point_solves"]
        == parent_study.budget_ledger["stage_b_corner_fixed_point_solves"] + 3
    )
    assert merged.budget_ledger["stage_c_branch_fixed_point_solves"] == 2
    assert merged.budget_ledger["total_charged_units"] == merged.evaluation_count
    assert summary.parent_study_sha256 == PARENT_ARTIFACT_SHA256
    assert summary.record_count == 2
    assert summary.stage_record_counts == {
        "stage_b": 1,
        "large_scale_reference": 0,
        "stage_c": 1,
        "stage_d": 0,
    }
    assert summary.budget_delta == {
        "stage_b_corner_fixed_point_solves": 3,
        "stage_c_branch_fixed_point_solves": 2,
    }
    assert summary.merged_study_semantic_sha256 == semantic_sha256(merged)


def test_large_scale_record_loads_between_principal_stage_b_and_c(
    tmp_path: Path, parent_study
):
    initial, after_b, after_c, stage_b, stage_c = _principal_chain(parent_study)
    reference = parent_study.large_scale_candidates[0]
    reference_output = replace(
        reference, information_gain=reference.information_gain + 4.0
    )
    reference_record = make_work_record(
        parent_study=parent_study,
        parent_study_sha256=PARENT_ARTIFACT_SHA256,
        stage="large_scale_reference",
        input_candidate=reference,
        output_candidate=reference_output,
        solver_identity=SOLVER_IDENTITY,
        budget_delta={"large_scale_reference_corner_fixed_point_solves": 7},
    )
    write_work_record_atomic(stage_c, tmp_path / "z-stage-c.json")
    write_work_record_atomic(reference_record, tmp_path / "m-reference.json")
    write_work_record_atomic(stage_b, tmp_path / "a-stage-b.json")

    loaded = load_work_records(tmp_path)
    assert [item.stage for item in loaded] == [
        "stage_b",
        "large_scale_reference",
        "stage_c",
    ]
    merged, _ = merge_continuation_records(
        parent_study,
        parent_study_sha256=PARENT_ARTIFACT_SHA256,
        records=loaded,
    )
    assert merged.candidates[0] == after_c
    assert merged.candidates[0] != initial
    assert merged.large_scale_candidates[0] == reference_output


def test_atomic_writer_is_idempotent_and_refuses_conflicting_stage_record(
    tmp_path: Path, parent_study
):
    initial = parent_study.candidates[0]
    recorder = ContinuationRecorder(
        tmp_path, parent_study, PARENT_ARTIFACT_SHA256, SOLVER_IDENTITY
    )
    output = replace(initial, information_gain=initial.information_gain + 1.0)
    first = recorder.record(
        "stage_b",
        initial,
        output,
        {"stage_b_corner_fixed_point_solves": 1},
    )
    assert (
        recorder.record(
            "stage_b",
            initial,
            output,
            {"stage_b_corner_fixed_point_solves": 1},
        )
        == first
    )

    conflicting = replace(initial, information_gain=initial.information_gain + 2.0)
    with pytest.raises(ContinuationError, match="refusing to replace conflicting"):
        recorder.record(
            "stage_b",
            initial,
            conflicting,
            {"stage_b_corner_fixed_point_solves": 1},
        )
    assert not list(tmp_path.glob("*.tmp"))


def test_continuation_run_lock_prevents_overlapping_processes(tmp_path: Path):
    first = ContinuationRunLock(tmp_path)
    second = ContinuationRunLock(tmp_path)
    first.acquire()
    with pytest.raises(ContinuationError, match="already locked"):
        second.acquire()
    first.release()
    second.acquire()
    second.release()
    assert not (tmp_path / "CONTINUATION_RUN_LOCK").exists()


def test_loader_rejects_self_consistent_json_with_tampered_candidate_payload(
    tmp_path: Path, parent_study
):
    *_, stage_b, _ = _principal_chain(parent_study)
    path = write_work_record_atomic(stage_b, tmp_path / "record.json")
    payload = canonical_json_loads(path.read_bytes())
    # Ranking fields are excluded from the stage hash chain, but the full
    # serialized output identity still protects them from tampering.
    payload["output_candidate"]["study_rank"] = 99
    path.write_bytes(canonical_json_bytes(payload))

    with pytest.raises(
        ContinuationError, match="output candidate payload semantic hash mismatch"
    ):
        load_work_records(tmp_path)


def test_merge_rejects_wrong_parent_artifact_and_broken_candidate_hash_chain(
    parent_study,
):
    initial, _, after_c, stage_b, _ = _principal_chain(parent_study)
    broken_stage_c = make_work_record(
        parent_study=parent_study,
        parent_study_sha256=PARENT_ARTIFACT_SHA256,
        stage="stage_c",
        input_candidate=initial,
        output_candidate=after_c,
        solver_identity=SOLVER_IDENTITY,
        budget_delta={"stage_c_branch_fixed_point_solves": 2},
    )
    with pytest.raises(
        ContinuationError, match="accepted-parent artifact SHA mismatch"
    ):
        merge_continuation_records(
            parent_study,
            parent_study_sha256="b" * 64,
            records=(stage_b,),
        )
    with pytest.raises(ContinuationError, match="candidate hash-chain mismatch"):
        merge_continuation_records(
            parent_study,
            parent_study_sha256=PARENT_ARTIFACT_SHA256,
            records=(broken_stage_c, stage_b),
        )


@pytest.mark.parametrize(
    "budget_delta, message",
    [
        ({"stage_b_corner_fixed_point_solves": -1}, "cannot be negative"),
        ({"stage_b_corner_fixed_point_solves": True}, "must be an integer"),
        ({"total_charged_units": 1}, "is derived"),
    ],
)
def test_record_rejects_invalid_or_derived_budget_deltas(
    parent_study, budget_delta, message
):
    initial = parent_study.candidates[0]
    with pytest.raises(ContinuationError, match=message):
        make_work_record(
            parent_study=parent_study,
            parent_study_sha256=PARENT_ARTIFACT_SHA256,
            stage="stage_b",
            input_candidate=initial,
            output_candidate=initial,
            solver_identity=SOLVER_IDENTITY,
            budget_delta=budget_delta,
        )


def test_record_rejects_stage_lane_and_candidate_identity_changes(parent_study):
    initial = parent_study.candidates[0]
    with pytest.raises(ContinuationError, match="requires.*lane"):
        make_work_record(
            parent_study=parent_study,
            parent_study_sha256=PARENT_ARTIFACT_SHA256,
            stage="large_scale_reference",
            input_candidate=initial,
            output_candidate=initial,
            solver_identity=SOLVER_IDENTITY,
            budget_delta={},
        )
    with pytest.raises(ContinuationError, match="changed candidate identity"):
        make_work_record(
            parent_study=parent_study,
            parent_study_sha256=PARENT_ARTIFACT_SHA256,
            stage="stage_b",
            input_candidate=initial,
            output_candidate=replace(initial, candidate_id="different-candidate"),
            solver_identity=SOLVER_IDENTITY,
            budget_delta={},
        )
