"""Canonical, parent-bound work records for resumable hover-closure searches.

This module does not run solver work.  It records completed per-candidate work
atomically and replays those records onto an immutable accepted ``StudyResult``.
Every replay is fail-closed: records must bind the accepted parent artifact,
form a valid per-candidate input/output hash chain, and preserve candidate
identity.
"""

from __future__ import annotations

import os
import re
import tempfile
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .packages import (
    PackageError,
    candidate_result_from_mapping,
    canonical_json_bytes,
    canonical_json_loads,
    semantic_sha256,
    to_primitive,
)
from .types import CandidateResult, StudyResult

if TYPE_CHECKING:
    from .planner import StudyContinuationContext


RECORD_SCHEMA_VERSION = "1.0.0"
STAGE_ORDER = ("stage_b", "large_scale_reference", "stage_c", "stage_d")
_STAGE_INDEX = {stage: index for index, stage in enumerate(STAGE_ORDER)}
_STAGE_LANES = {
    "stage_b": frozenset({"principal"}),
    "large_scale_reference": frozenset({"large_scale_reference"}),
    "stage_c": frozenset({"principal", "large_scale_reference"}),
    "stage_d": frozenset({"principal", "large_scale_reference"}),
}
_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_SAFE_FILE_TOKEN = re.compile(r"^[A-Za-z0-9._-]+$")
_TOTAL_BUDGET_KEY = "total_charged_units"
_CANDIDATE_IDENTITY_FIELDS = (
    "candidate_id",
    "architecture_id",
    "architecture_index",
    "lane",
    "scale_key",
    "plasma_key",
    "magnetic_key",
    "current_drive_key",
    "power_key",
    "search_lane",
)


class ContinuationError(RuntimeError):
    """Raised when continuation evidence is incomplete or internally inconsistent."""


class ContinuationRunLock:
    """Exclusive fail-closed process sentinel for one continuation record root."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.path = self.root / "CONTINUATION_RUN_LOCK"
        self._active = False

    def acquire(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        payload = canonical_json_bytes(
            {
                "lock_profile": "exclusive_hover_closure_continuation_v1",
                "process_id": os.getpid(),
            }
        )
        try:
            descriptor = os.open(
                self.path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o600,
            )
        except FileExistsError as exc:
            raise ContinuationError(
                f"continuation record root is already locked: {self.path}"
            ) from exc
        try:
            os.write(descriptor, payload)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        self._active = True

    def release(self) -> None:
        if self._active:
            self.path.unlink(missing_ok=False)
            self._active = False


@dataclass(frozen=True)
class ContinuationWorkRecord:
    """One canonical solver work unit for one candidate and one search stage."""

    record_schema_version: str
    parent_study_sha256: str
    parent_study_semantic_sha256: str
    parent_study_input_sha256: str
    parent_search_domain_sha256: str
    stage: str
    lane: str
    candidate_id: str
    architecture_id: str
    input_candidate_sha256: str
    output_candidate_sha256: str
    output_candidate_payload_sha256: str
    solver_identity: str
    work_unit_identity: str
    budget_delta: Mapping[str, int]
    output_candidate: Mapping[str, Any]


@dataclass(frozen=True)
class ContinuationMergeSummary:
    """Canonical audit summary of work applied to an accepted parent study."""

    parent_study_sha256: str
    parent_study_semantic_sha256: str
    merged_study_semantic_sha256: str
    record_count: int
    record_sha256s: tuple[str, ...]
    applied_work_unit_identities: tuple[str, ...]
    applied_candidate_ids: tuple[str, ...]
    stage_record_counts: Mapping[str, int]
    budget_delta: Mapping[str, int]


def _require_sha256(value: str, field_name: str) -> None:
    if not _SHA256_PATTERN.fullmatch(value):
        raise ContinuationError(f"{field_name} must be a lowercase SHA-256 identity")


def _validated_budget_delta(value: Mapping[str, int]) -> dict[str, int]:
    result: dict[str, int] = {}
    for raw_key, raw_amount in value.items():
        if not isinstance(raw_key, str) or not raw_key:
            raise ContinuationError("budget-delta keys must be nonempty strings")
        if raw_key == _TOTAL_BUDGET_KEY:
            raise ContinuationError(
                f"{_TOTAL_BUDGET_KEY} is derived and cannot appear in a budget delta"
            )
        if isinstance(raw_amount, bool) or not isinstance(raw_amount, int):
            raise ContinuationError(f"budget delta {raw_key!r} must be an integer")
        if raw_amount < 0:
            raise ContinuationError(f"budget delta {raw_key!r} cannot be negative")
        result[raw_key] = raw_amount
    return dict(sorted(result.items()))


def _validate_candidate_identity(
    before: CandidateResult, after: CandidateResult
) -> None:
    changed = [
        field_name
        for field_name in _CANDIDATE_IDENTITY_FIELDS
        if getattr(before, field_name) != getattr(after, field_name)
    ]
    if changed:
        raise ContinuationError(
            f"continuation work changed candidate identity fields: {changed}"
        )


def _candidate_work_state(candidate: CandidateResult) -> CandidateResult:
    """Remove deterministic ranking annotations that change between callbacks."""

    return replace(
        candidate,
        study_rank=None,
        pareto_eligible=False,
        pareto_efficient=False,
    )


def _candidate_work_sha256(candidate: CandidateResult) -> str:
    identity = semantic_sha256(_candidate_work_state(candidate))
    if not isinstance(identity, str):
        raise ContinuationError("candidate semantic identity is not a string")
    return identity


def _validate_stage_lane(stage: str, lane: str) -> None:
    if stage not in _STAGE_INDEX:
        raise ContinuationError(
            f"unknown continuation stage {stage!r}; expected one of {STAGE_ORDER}"
        )
    expected_lanes = _STAGE_LANES[stage]
    if lane not in expected_lanes:
        raise ContinuationError(
            f"stage {stage!r} requires one of lanes {sorted(expected_lanes)}, "
            f"got {lane!r}"
        )


def _parent_bindings(parent_study: StudyResult) -> dict[str, str]:
    declared_search_domain_sha = parent_study.search_domain.get("search_domain_sha256")
    if not isinstance(declared_search_domain_sha, str):
        raise ContinuationError(
            "parent search domain lacks its declared SHA-256 identity"
        )
    _require_sha256(declared_search_domain_sha, "parent_search_domain_sha256")
    return {
        "parent_study_semantic_sha256": semantic_sha256(parent_study),
        "parent_study_input_sha256": parent_study.study_input_sha256,
        "parent_search_domain_sha256": declared_search_domain_sha,
    }


def continuation_context_from_parent(
    parent_study: StudyResult, parent_study_sha256: str
) -> StudyContinuationContext:
    """Derive the planner's authoritative resume context from accepted state.

    The unresolved-set identities bind the exact accepted serialized values;
    they do not reconstruct, sort, or otherwise reinterpret the search frontier.
    """

    from .planner import StudyContinuationContext

    _require_sha256(parent_study_sha256, "parent_study_sha256")
    bindings = _parent_bindings(parent_study)
    stage_b = parent_study.search_domain.get("stage_b")
    large_scale_stage = parent_study.search_domain.get("large_scale_reference_stage")
    if not isinstance(stage_b, Mapping):
        raise ContinuationError("parent search domain lacks stage_b")
    if not isinstance(large_scale_stage, Mapping):
        raise ContinuationError(
            "parent search domain lacks large_scale_reference_stage"
        )
    if "unprocessed_principal" not in stage_b:
        raise ContinuationError("parent stage_b lacks unprocessed_principal")
    if "unprocessed" not in large_scale_stage:
        raise ContinuationError(
            "parent large-scale reference stage lacks unprocessed candidates"
        )
    principal_processed = stage_b.get("processed_principal_count")
    reference_processed = large_scale_stage.get("processed_count")
    if (
        isinstance(principal_processed, bool)
        or not isinstance(principal_processed, int)
        or principal_processed < 0
    ):
        raise ContinuationError("parent principal processed count is invalid")
    if (
        isinstance(reference_processed, bool)
        or not isinstance(reference_processed, int)
        or reference_processed < 0
    ):
        raise ContinuationError("parent reference processed count is invalid")
    _validated_parent_budget(parent_study)
    return StudyContinuationContext(
        parent_study_sha256=parent_study_sha256,
        parent_study_input_sha256=parent_study.study_input_sha256,
        parent_search_domain_sha256=bindings["parent_search_domain_sha256"],
        parent_evaluation_count=parent_study.evaluation_count,
        parent_budget_ledger=dict(parent_study.budget_ledger),
        parent_completed_principal_stage_b_count=principal_processed,
        parent_completed_reference_stage_b_count=reference_processed,
        principal_unresolved_bounds_sha256=semantic_sha256(
            stage_b["unprocessed_principal"]
        ),
        large_scale_unresolved_bounds_sha256=semantic_sha256(
            large_scale_stage["unprocessed"]
        ),
        scaling_assessment_sha256=semantic_sha256(
            parent_study.search_domain.get("scaling_reference_assessment")
        ),
    )


def make_work_record(
    *,
    parent_study: StudyResult,
    parent_study_sha256: str,
    stage: str,
    input_candidate: CandidateResult,
    output_candidate: CandidateResult,
    solver_identity: str,
    budget_delta: Mapping[str, int],
    work_unit_identity: str | None = None,
) -> ContinuationWorkRecord:
    """Build and validate one deterministic, accepted-parent-bound work record."""

    _require_sha256(parent_study_sha256, "parent_study_sha256")
    if not solver_identity.strip():
        raise ContinuationError("solver_identity must be nonempty")
    _validate_candidate_identity(input_candidate, output_candidate)
    lane = output_candidate.search_lane
    if output_candidate.lane != lane:
        raise ContinuationError("candidate lane and search_lane must agree")
    _validate_stage_lane(stage, lane)
    normalized_budget = _validated_budget_delta(budget_delta)
    input_sha = _candidate_work_sha256(input_candidate)
    output_sha = _candidate_work_sha256(output_candidate)
    output_payload_sha = semantic_sha256(output_candidate)
    bindings = _parent_bindings(parent_study)
    work_payload = {
        "parent_study_sha256": parent_study_sha256,
        **bindings,
        "stage": stage,
        "lane": lane,
        "candidate_id": output_candidate.candidate_id,
        "architecture_id": output_candidate.architecture_id,
        "input_candidate_sha256": input_sha,
        "output_candidate_sha256": output_sha,
        "output_candidate_payload_sha256": output_payload_sha,
        "solver_identity": solver_identity,
        "budget_delta": normalized_budget,
    }
    derived_work_identity = semantic_sha256(work_payload)
    if work_unit_identity is not None and work_unit_identity != derived_work_identity:
        raise ContinuationError(
            "supplied work_unit_identity does not match the canonical work unit"
        )
    record = ContinuationWorkRecord(
        record_schema_version=RECORD_SCHEMA_VERSION,
        parent_study_sha256=parent_study_sha256,
        **bindings,
        stage=stage,
        lane=lane,
        candidate_id=output_candidate.candidate_id,
        architecture_id=output_candidate.architecture_id,
        input_candidate_sha256=input_sha,
        output_candidate_sha256=output_sha,
        output_candidate_payload_sha256=output_payload_sha,
        solver_identity=solver_identity,
        work_unit_identity=derived_work_identity,
        budget_delta=normalized_budget,
        output_candidate=to_primitive(output_candidate),
    )
    _validate_work_record(record)
    return record


def _validate_work_record(record: ContinuationWorkRecord) -> CandidateResult:
    if record.record_schema_version != RECORD_SCHEMA_VERSION:
        raise ContinuationError(
            f"unsupported continuation record schema {record.record_schema_version!r}"
        )
    for field_name in (
        "parent_study_sha256",
        "parent_study_semantic_sha256",
        "parent_study_input_sha256",
        "parent_search_domain_sha256",
        "input_candidate_sha256",
        "output_candidate_sha256",
        "output_candidate_payload_sha256",
        "work_unit_identity",
    ):
        _require_sha256(str(getattr(record, field_name)), field_name)
    if not record.solver_identity.strip():
        raise ContinuationError("solver_identity must be nonempty")
    _validate_stage_lane(record.stage, record.lane)
    normalized_budget = _validated_budget_delta(record.budget_delta)
    if dict(record.budget_delta) != normalized_budget:
        raise ContinuationError("budget_delta must use canonical key order")
    try:
        output_candidate = candidate_result_from_mapping(record.output_candidate)
    except PackageError as exc:
        raise ContinuationError(f"invalid output candidate: {exc}") from exc
    if output_candidate.candidate_id != record.candidate_id:
        raise ContinuationError("record candidate_id differs from output candidate")
    if output_candidate.architecture_id != record.architecture_id:
        raise ContinuationError("record architecture_id differs from output candidate")
    if (
        output_candidate.lane != record.lane
        or output_candidate.search_lane != record.lane
    ):
        raise ContinuationError("record lane differs from output candidate")
    if _candidate_work_sha256(output_candidate) != record.output_candidate_sha256:
        raise ContinuationError("output candidate work-state semantic hash mismatch")
    if semantic_sha256(output_candidate) != record.output_candidate_payload_sha256:
        raise ContinuationError("output candidate payload semantic hash mismatch")
    canonical_work_payload = {
        "parent_study_sha256": record.parent_study_sha256,
        "parent_study_semantic_sha256": record.parent_study_semantic_sha256,
        "parent_study_input_sha256": record.parent_study_input_sha256,
        "parent_search_domain_sha256": record.parent_search_domain_sha256,
        "stage": record.stage,
        "lane": record.lane,
        "candidate_id": record.candidate_id,
        "architecture_id": record.architecture_id,
        "input_candidate_sha256": record.input_candidate_sha256,
        "output_candidate_sha256": record.output_candidate_sha256,
        "output_candidate_payload_sha256": record.output_candidate_payload_sha256,
        "solver_identity": record.solver_identity,
        "budget_delta": normalized_budget,
    }
    if semantic_sha256(canonical_work_payload) != record.work_unit_identity:
        raise ContinuationError("work-unit semantic identity mismatch")
    return output_candidate


def work_record_from_mapping(payload: Mapping[str, Any]) -> ContinuationWorkRecord:
    """Strictly restore one canonical work record from a JSON mapping."""

    expected_fields = {item.name for item in fields(ContinuationWorkRecord)}
    actual_fields = set(payload)
    if actual_fields != expected_fields:
        missing = sorted(expected_fields - actual_fields)
        extra = sorted(actual_fields - expected_fields)
        raise ContinuationError(
            f"continuation record members differ: missing={missing} extra={extra}"
        )
    budget = payload["budget_delta"]
    output_candidate = payload["output_candidate"]
    if not isinstance(budget, Mapping):
        raise ContinuationError("budget_delta must be an object")
    if not isinstance(output_candidate, Mapping):
        raise ContinuationError("output_candidate must be an object")
    string_fields = expected_fields - {"budget_delta", "output_candidate"}
    for field_name in string_fields:
        if not isinstance(payload[field_name], str):
            raise ContinuationError(f"{field_name} must be a string")
    record = ContinuationWorkRecord(
        record_schema_version=payload["record_schema_version"],
        parent_study_sha256=payload["parent_study_sha256"],
        parent_study_semantic_sha256=payload["parent_study_semantic_sha256"],
        parent_study_input_sha256=payload["parent_study_input_sha256"],
        parent_search_domain_sha256=payload["parent_search_domain_sha256"],
        stage=payload["stage"],
        lane=payload["lane"],
        candidate_id=payload["candidate_id"],
        architecture_id=payload["architecture_id"],
        input_candidate_sha256=payload["input_candidate_sha256"],
        output_candidate_sha256=payload["output_candidate_sha256"],
        output_candidate_payload_sha256=payload["output_candidate_payload_sha256"],
        solver_identity=payload["solver_identity"],
        work_unit_identity=payload["work_unit_identity"],
        budget_delta={str(key): value for key, value in budget.items()},
        output_candidate={str(key): value for key, value in output_candidate.items()},
    )
    _validate_work_record(record)
    return record


def write_work_record_atomic(record: ContinuationWorkRecord, destination: Path) -> Path:
    """Atomically persist one record without replacing conflicting prior evidence."""

    _validate_work_record(record)
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    data = canonical_json_bytes(record)
    if destination.exists():
        if destination.read_bytes() == data:
            return destination
        raise ContinuationError(
            f"refusing to replace conflicting continuation record: {destination}"
        )
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{destination.name}.",
            suffix=".tmp",
            dir=destination.parent,
            delete=False,
        ) as temporary:
            temporary.write(data)
            temporary.flush()
            os.fsync(temporary.fileno())
            temporary_path = Path(temporary.name)
        os.replace(temporary_path, destination)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return destination


def _record_sort_key(record: ContinuationWorkRecord) -> tuple[int, str, str, str]:
    return (
        _STAGE_INDEX[record.stage],
        record.lane,
        record.candidate_id,
        record.work_unit_identity,
    )


def _ordered_records(
    records: Iterable[ContinuationWorkRecord],
) -> tuple[ContinuationWorkRecord, ...]:
    supplied = tuple(records)
    for record in supplied:
        _validate_work_record(record)
    ordered = tuple(sorted(supplied, key=_record_sort_key))
    logical_units: set[tuple[str, str, str]] = set()
    work_units: set[str] = set()
    for record in ordered:
        logical_unit = (record.stage, record.lane, record.candidate_id)
        if logical_unit in logical_units:
            raise ContinuationError(
                f"duplicate per-stage candidate work record: {logical_unit}"
            )
        if record.work_unit_identity in work_units:
            raise ContinuationError(
                f"duplicate work-unit identity: {record.work_unit_identity}"
            )
        logical_units.add(logical_unit)
        work_units.add(record.work_unit_identity)
    return ordered


def load_work_records(root: Path) -> tuple[ContinuationWorkRecord, ...]:
    """Load canonical record files in deterministic search-stage order."""

    root = root.resolve()
    if not root.is_dir():
        raise ContinuationError(f"continuation record root is not a directory: {root}")
    records: list[ContinuationWorkRecord] = []
    for path in sorted(root.glob("*.json"), key=lambda item: item.name):
        data = path.read_bytes()
        try:
            parsed = canonical_json_loads(data)
        except PackageError as exc:
            raise ContinuationError(
                f"invalid continuation record {path}: {exc}"
            ) from exc
        if not isinstance(parsed, Mapping):
            raise ContinuationError(f"continuation record is not an object: {path}")
        if canonical_json_bytes(parsed) != data:
            raise ContinuationError(f"continuation record is not canonical JCS: {path}")
        records.append(work_record_from_mapping(parsed))
    return _ordered_records(records)


def _candidate_maps(
    parent_study: StudyResult,
) -> tuple[dict[str, CandidateResult], dict[str, CandidateResult]]:
    principal = {
        candidate.candidate_id: candidate for candidate in parent_study.candidates
    }
    reference = {
        candidate.candidate_id: candidate
        for candidate in parent_study.large_scale_candidates
    }
    expected_count = len(parent_study.candidates) + len(
        parent_study.large_scale_candidates
    )
    if len(principal) + len(reference) != expected_count:
        raise ContinuationError("parent study contains duplicate candidate IDs")
    if set(principal) & set(reference):
        raise ContinuationError("candidate IDs overlap principal and reference lanes")
    architecture_ids = [
        candidate.architecture_id
        for candidate in (
            *parent_study.candidates,
            *parent_study.large_scale_candidates,
        )
    ]
    if len(set(architecture_ids)) != len(architecture_ids):
        raise ContinuationError("parent study contains duplicate architecture IDs")
    return principal, reference


def _validated_parent_budget(parent_study: StudyResult) -> dict[str, int]:
    budget: dict[str, int] = {}
    for key, value in parent_study.budget_ledger.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ContinuationError(f"parent budget ledger {key!r} is invalid")
        if key != _TOTAL_BUDGET_KEY:
            budget[key] = value
    derived_total = sum(budget.values())
    declared_total = parent_study.budget_ledger.get(_TOTAL_BUDGET_KEY)
    if (
        declared_total != derived_total
        or parent_study.evaluation_count != derived_total
    ):
        raise ContinuationError(
            "parent evaluation count and derived non-total budget ledger disagree"
        )
    return budget


def merge_continuation_records(
    parent_study: StudyResult,
    *,
    parent_study_sha256: str,
    records: Iterable[ContinuationWorkRecord],
) -> tuple[StudyResult, ContinuationMergeSummary]:
    """Apply a canonical record chain without mutating the accepted parent study."""

    _require_sha256(parent_study_sha256, "parent_study_sha256")
    bindings = _parent_bindings(parent_study)
    ordered = _ordered_records(records)
    principal, reference = _candidate_maps(parent_study)
    budget = _validated_parent_budget(parent_study)
    added_budget: dict[str, int] = {}
    stage_counts: Counter[str] = Counter()
    applied_candidates: list[str] = []
    record_hashes: list[str] = []
    work_units: list[str] = []

    for record in ordered:
        if record.parent_study_sha256 != parent_study_sha256:
            raise ContinuationError("record accepted-parent artifact SHA mismatch")
        for field_name, expected in bindings.items():
            if getattr(record, field_name) != expected:
                raise ContinuationError(f"record {field_name} mismatch")
        collection = reference if record.lane == "large_scale_reference" else principal
        current = collection.get(record.candidate_id)
        if current is None:
            raise ContinuationError(
                f"record candidate is absent from parent lane: {record.candidate_id}"
            )
        if current.architecture_id != record.architecture_id:
            raise ContinuationError(
                "record architecture differs from current candidate"
            )
        if _candidate_work_sha256(current) != record.input_candidate_sha256:
            raise ContinuationError(
                f"candidate hash-chain mismatch at {record.stage}:{record.candidate_id}"
            )
        output = _validate_work_record(record)
        _validate_candidate_identity(current, output)
        collection[record.candidate_id] = output
        for key, amount in _validated_budget_delta(record.budget_delta).items():
            budget[key] = budget.get(key, 0) + amount
            added_budget[key] = added_budget.get(key, 0) + amount
        stage_counts[record.stage] += 1
        applied_candidates.append(record.candidate_id)
        record_hashes.append(semantic_sha256(record))
        work_units.append(record.work_unit_identity)

    total = sum(budget.values())
    merged = replace(
        parent_study,
        candidates=tuple(
            principal[candidate.candidate_id] for candidate in parent_study.candidates
        ),
        large_scale_candidates=tuple(
            reference[candidate.candidate_id]
            for candidate in parent_study.large_scale_candidates
        ),
        evaluation_count=total,
        budget_ledger={**dict(sorted(budget.items())), _TOTAL_BUDGET_KEY: total},
    )
    summary = ContinuationMergeSummary(
        parent_study_sha256=parent_study_sha256,
        parent_study_semantic_sha256=bindings["parent_study_semantic_sha256"],
        merged_study_semantic_sha256=semantic_sha256(merged),
        record_count=len(ordered),
        record_sha256s=tuple(record_hashes),
        applied_work_unit_identities=tuple(work_units),
        applied_candidate_ids=tuple(applied_candidates),
        stage_record_counts={
            stage: stage_counts.get(stage, 0) for stage in STAGE_ORDER
        },
        budget_delta=dict(sorted(added_budget.items())),
    )
    return merged, summary


class ContinuationRecorder:
    """Callable adapter for planner per-stage candidate completion callbacks."""

    def __init__(
        self,
        root: Path,
        parent_study: StudyResult,
        parent_study_sha256: str,
        solver_identity: str,
    ) -> None:
        _require_sha256(parent_study_sha256, "parent_study_sha256")
        if not solver_identity.strip():
            raise ContinuationError("solver_identity must be nonempty")
        self.root = root.resolve()
        self.parent_study = parent_study
        self.parent_study_sha256 = parent_study_sha256
        self.solver_identity = solver_identity

    def record(
        self,
        stage: str,
        input_candidate: CandidateResult,
        output_candidate: CandidateResult,
        budget_delta: Mapping[str, int],
    ) -> Path:
        record = make_work_record(
            parent_study=self.parent_study,
            parent_study_sha256=self.parent_study_sha256,
            stage=stage,
            input_candidate=input_candidate,
            output_candidate=output_candidate,
            solver_identity=self.solver_identity,
            budget_delta=budget_delta,
        )
        if not _SAFE_FILE_TOKEN.fullmatch(record.candidate_id):
            raise ContinuationError("candidate_id is unsafe for a record filename")
        filename = (
            f"{_STAGE_INDEX[stage] + 1:02d}_{stage}__{record.lane}__"
            f"{record.candidate_id}.json"
        )
        return write_work_record_atomic(record, self.root / filename)

    def __call__(
        self,
        stage: str,
        input_candidate: CandidateResult,
        output_candidate: CandidateResult,
        budget_delta: Mapping[str, int],
    ) -> None:
        self.record(stage, input_candidate, output_candidate, budget_delta)


__all__ = [
    "RECORD_SCHEMA_VERSION",
    "STAGE_ORDER",
    "ContinuationError",
    "ContinuationMergeSummary",
    "ContinuationRecorder",
    "ContinuationRunLock",
    "ContinuationWorkRecord",
    "continuation_context_from_parent",
    "load_work_records",
    "make_work_record",
    "merge_continuation_records",
    "work_record_from_mapping",
    "write_work_record_atomic",
]
