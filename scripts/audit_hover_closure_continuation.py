"""Audit a completed hover-closure continuation against its accepted parent."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

from mhd_saucer.hover_closure.packages import (
    canonical_json_bytes,
    canonical_json_loads,
)


def _mapping(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    value = canonical_json_loads(data)
    if not isinstance(value, dict) or canonical_json_bytes(value) != data:
        raise RuntimeError(f"not a canonical JSON object: {path}")
    return value


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _candidate_map(study: Mapping[str, Any], key: str) -> dict[str, Mapping[str, Any]]:
    candidates = study.get(key)
    if not isinstance(candidates, list):
        raise RuntimeError(f"study {key} is not an array")
    result = {
        str(item["candidate_id"]): item
        for item in candidates
        if isinstance(item, Mapping)
    }
    if len(result) != len(candidates):
        raise RuntimeError(f"study {key} contains duplicate or invalid candidates")
    return result


def audit(
    parent_path: Path,
    final_path: Path,
    rebuild_path: Path,
    record_root: Path,
) -> dict[str, Any]:
    parent = _mapping(parent_path)
    final = _mapping(final_path)
    if final_path.read_bytes() != rebuild_path.read_bytes():
        raise RuntimeError("locked continuation rebuild is not byte-identical")
    parent_principal = _candidate_map(parent, "candidates")
    parent_reference = _candidate_map(parent, "large_scale_candidates")
    final_principal = _candidate_map(final, "candidates")
    final_reference = _candidate_map(final, "large_scale_candidates")
    if set(parent_principal) != set(final_principal):
        raise RuntimeError("principal candidate inventory changed")
    if set(parent_reference) != set(final_reference):
        raise RuntimeError("large-scale candidate inventory changed")
    if set(final_principal) & set(final_reference):
        raise RuntimeError("principal/reference candidate IDs overlap")

    preserved_fields = (
        "candidate_id",
        "architecture_id",
        "evaluated_scenarios",
        "nominal_roots",
        "scenario_root_summaries",
        "threshold_assessments",
        "reference_solution",
        "reference_solution_role",
    )
    preserved_parent_ids: list[str] = []
    for parent_lane, final_lane in (
        (parent_principal, final_principal),
        (parent_reference, final_reference),
    ):
        for candidate_id, before in parent_lane.items():
            if not bool(before.get("robust_complete")):
                continue
            preserved_parent_ids.append(candidate_id)
            after = final_lane[candidate_id]
            for field in preserved_fields:
                if before.get(field) != after.get(field):
                    raise RuntimeError(
                        f"accepted completed candidate changed: {candidate_id}:{field}"
                    )

    declared_scenarios = set(final["search_domain"]["scenario_ids"])
    root_incomplete_ids: list[str] = []
    hover_support_ids: list[str] = []
    for candidate in (*final_principal.values(), *final_reference.values()):
        candidate_id = str(candidate["candidate_id"])
        evaluated = {item["scenario_id"] for item in candidate["evaluated_scenarios"]}
        robust = candidate["robust_assessment"]
        if (
            evaluated != declared_scenarios
            or set(candidate["search_audit"]["evaluated_scenario_ids"])
            != declared_scenarios
            or not bool(candidate["robust_complete"])
            or not bool(robust["evaluation_complete"])
        ):
            raise RuntimeError(f"candidate robust screen is incomplete: {candidate_id}")
        if not bool(robust["root_isolation_complete"]):
            root_incomplete_ids.append(candidate_id)
        for scenario_id in declared_scenarios:
            summary = candidate["scenario_root_summaries"][scenario_id]
            for threshold in ("tw_1.00", "tw_1.20", "tw_1.50"):
                if not bool(summary[threshold]["coverage_complete"]):
                    root_incomplete_ids.append(candidate_id)
        if candidate["threshold_support_by_target"].get("supports_tw_1_00"):
            hover_support_ids.append(candidate_id)
    if root_incomplete_ids:
        raise RuntimeError("root isolation is incomplete for evaluated candidates")

    work_units: set[str] = set()
    logical_units: set[tuple[str, str, str]] = set()
    stage_counts: Counter[str] = Counter()
    record_budget: Counter[str] = Counter()
    record_hashes: list[str] = []
    record_paths = sorted(record_root.glob("*.json"), key=lambda path: path.name)
    for path in record_paths:
        data = path.read_bytes()
        record = canonical_json_loads(data)
        if not isinstance(record, Mapping) or canonical_json_bytes(record) != data:
            raise RuntimeError(f"noncanonical continuation record: {path}")
        if record["parent_study_sha256"] != _sha256(parent_path):
            raise RuntimeError(f"record parent mismatch: {path}")
        work_unit = str(record["work_unit_identity"])
        logical = (
            str(record["stage"]),
            str(record["lane"]),
            str(record["candidate_id"]),
        )
        if work_unit in work_units or logical in logical_units:
            raise RuntimeError(f"duplicate continuation work unit: {path}")
        work_units.add(work_unit)
        logical_units.add(logical)
        stage_counts[str(record["stage"])] += 1
        for key, value in record["budget_delta"].items():
            record_budget[str(key)] += int(value)
        record_hashes.append(hashlib.sha256(data).hexdigest())

    parent_budget = {
        key: int(value)
        for key, value in parent["budget_ledger"].items()
        if key != "total_charged_units"
    }
    final_budget = {
        key: int(value)
        for key, value in final["budget_ledger"].items()
        if key != "total_charged_units"
    }
    expected_final_budget = dict(parent_budget)
    for key, value in record_budget.items():
        expected_final_budget[key] = expected_final_budget.get(key, 0) + value
    if final_budget != expected_final_budget:
        raise RuntimeError(
            "parent plus unique record budget does not equal final ledger"
        )
    if sum(final_budget.values()) != int(final["evaluation_count"]):
        raise RuntimeError("final evaluation ledger total is incoherent")

    domain = final["search_domain"]
    search_complete = domain["search_budget_status"] == "complete"
    no_go = final["bounded_outcome"] == (
        "no_hover_closure_within_bounded_prototype_search"
    )
    winner = bool(final["selected_outputs"]["global_winner_declared"])
    if not search_complete and (no_go or winner):
        raise RuntimeError("incomplete search emitted a bounded no-go or winner")
    if domain["stage_b"]["unprocessed_principal"]:
        raise RuntimeError("principal unresolved set is not empty")
    if domain["large_scale_reference_stage"]["unprocessed"]:
        raise RuntimeError("large-scale unresolved set is not empty")
    if not bool(domain["continuation"]["principal_and_large_scale_rankings_separate"]):
        raise RuntimeError("continuation does not preserve lane separation")
    retained = set(final["retained_candidate_ids"])
    if retained != set(final_principal) or retained & set(final_reference):
        raise RuntimeError(
            "retained IDs do not equal the completed principal inventory"
        )
    if any(bool(item["pareto_eligible"]) for item in final_reference.values()):
        raise RuntimeError("large-scale candidate entered principal Pareto eligibility")

    provenance = final["source_provenance"]
    invariants = {
        "production_outcome": provenance["production_outcome"],
        "physical_build_state": provenance["physical_build_state"],
        "physical_build_authorized": provenance["physical_build_authorized"],
        "scientific_state_changed": provenance["scientific_state_changed"],
        "b002_semantic_fixtures_executed": provenance[
            "b002_semantic_fixtures_executed"
        ],
    }
    if invariants != {
        "production_outcome": "real_diagnostic_data_required",
        "physical_build_state": "locked_not_authorized",
        "physical_build_authorized": False,
        "scientific_state_changed": False,
        "b002_semantic_fixtures_executed": False,
    }:
        raise RuntimeError("scientific/no-build/B-002 invariants changed")

    return {
        "audit_profile": "hover_closure_continuation_acceptance_v1",
        "status": "passed",
        "parent_study_sha256": _sha256(parent_path),
        "final_study_sha256": _sha256(final_path),
        "locked_rebuild_sha256": _sha256(rebuild_path),
        "locked_rebuild_byte_identical": True,
        "principal_candidate_count": len(final_principal),
        "large_scale_candidate_count": len(final_reference),
        "preserved_parent_completed_candidate_count": len(preserved_parent_ids),
        "all_candidates_robust_complete": True,
        "all_evaluated_roots_isolation_complete": True,
        "principal_unresolved_count": 0,
        "large_scale_unresolved_count": 0,
        "record_count": len(record_paths),
        "unique_work_unit_count": len(work_units),
        "unique_logical_work_unit_count": len(logical_units),
        "record_stage_counts": dict(sorted(stage_counts.items())),
        "record_budget_delta": dict(sorted(record_budget.items())),
        "record_tree_sha256": hashlib.sha256(
            "\n".join(record_hashes).encode("utf-8")
        ).hexdigest(),
        "parent_evaluation_count": int(parent["evaluation_count"]),
        "continuation_charged_units": sum(record_budget.values()),
        "final_evaluation_count": int(final["evaluation_count"]),
        "evaluation_cap": int(final["evaluation_cap"]),
        "search_budget_status": domain["search_budget_status"],
        "study_complete": bool(final["study_complete"]),
        "bounded_outcome": final["bounded_outcome"],
        "outcome_codes": final["outcome_codes"],
        "global_winner_declared": winner,
        "tw_1_00_support_candidate_ids": sorted(set(hover_support_ids)),
        "large_scale_escalation": final["large_scale_escalation"],
        "invariants": invariants,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--final", type=Path, required=True)
    parser.add_argument("--rebuild", type=Path, required=True)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.parent, args.final, args.rebuild, args.records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(canonical_json_bytes(result))
    print(canonical_json_bytes(result).decode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
