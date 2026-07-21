#!/usr/bin/env python3
"""Build the display-only research bundle used by the prototype UI.

This command deliberately does not touch the authoritative package registry.
The copied corpus is research context; it cannot set solver values or authorize
physical construction.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


SOURCE_FILES = {
    "ALL_INSPECTED_SOURCES_MASTER.csv": "all_inspected_sources_master.csv",
    "INGREDIENT_BEST_VALUE_ATLAS.csv": "ingredient_atlas_frontier.csv",
    "INGREDIENT_BEST_VALUE_ATLAS(8).csv": "ingredient_atlas_history.csv",
    "EXACT_RESEARCH_GAPS.csv": "exact_research_gaps_frontier.csv",
    "EXACT_RESEARCH_GAPS(8).csv": "exact_research_gaps_all.csv",
    "SOURCE_DELTA(8).csv": "source_delta.csv",
    "RESEARCH_OPPORTUNITY_PORTFOLIO.csv": "research_opportunity_portfolio.csv",
    "V10_LEGACY_SOURCE_CROSSWALK.csv": "legacy_source_crosswalk.csv",
}

BOUNDARY_CONTEXT_NAME = "boundary_skin_context.json"
DEFAULT_BOUNDARY_CONTEXT_SOURCE = (
    Path(__file__).resolve().parent / "research_context" / BOUNDARY_CONTEXT_NAME
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _csv_shape(path: Path) -> tuple[int, list[str]]:
    with path.open(encoding="utf-8-sig", errors="replace", newline="") as handle:
        reader = csv.reader(handle)
        try:
            columns = next(reader)
        except StopIteration as exc:
            raise ValueError(f"Research source is empty: {path}") from exc
        return sum(1 for _ in reader), columns


def _bundle_content_sha256(manifest: dict[str, Any]) -> str:
    content = {
        key: value
        for key, value in manifest.items()
        if key not in {"bundle_content_sha256", "generated_at"}
    }
    encoded = json.dumps(
        content,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_bundle(
    source_dir: Path,
    output_dir: Path,
    boundary_context_source: Path = DEFAULT_BOUNDARY_CONTEXT_SOURCE,
) -> dict[str, Any]:
    """Build a bundle from an explicit corpus and boundary-context source.

    The context input must be outside ``output_dir``. This prevents a stale
    generated bundle from silently becoming the provenance source for its next
    rebuild.
    """

    output_dir.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict[str, Any]] = {}

    for source_name, bundled_name in SOURCE_FILES.items():
        source_path = source_dir / source_name
        if not source_path.is_file():
            raise FileNotFoundError(
                f"Required research source is missing: {source_path}"
            )
        bundled_path = output_dir / bundled_name
        shutil.copyfile(source_path, bundled_path)
        row_count, columns = _csv_shape(bundled_path)
        files[bundled_name] = {
            "sha256": _sha256(bundled_path),
            "rows": row_count,
            "columns": columns,
        }

    context_source = boundary_context_source.resolve()
    bundled_context = (output_dir / BOUNDARY_CONTEXT_NAME).resolve()
    if not context_source.is_file():
        raise FileNotFoundError(
            f"Required research context source is missing: {context_source}"
        )
    if context_source == bundled_context:
        raise ValueError(
            "Boundary context source must be separate from the generated output"
        )
    shutil.copyfile(context_source, bundled_context)
    files[BOUNDARY_CONTEXT_NAME] = {
        "sha256": _sha256(bundled_context),
        "kind": "structured_context",
        "source_name": context_source.name,
    }

    manifest: dict[str, Any] = {
        "bundle_schema_version": "1.0.0",
        "bundle_id": "MHD_RESEARCH_CONTEXT_V10_2026_07_20",
        "generated_at": datetime.now(UTC).isoformat(),
        "authority": {
            "role": "display_only_research_context",
            "calculation_authority": False,
            "may_set_solver_values": False,
            "may_authorize_physical_build": False,
            "runtime_authority_source": (
                "mhd_saucer/data/authoritative/accepted_package.json"
            ),
            "production_outcome": "real_diagnostic_data_required",
            "physical_build_state": "locked_not_authorized",
            "credited_MHD_force_N": 0.0,
        },
        "impact_semantics": {
            "primary_metric": "project_impact_score",
            "high_project_impact_threshold": 60,
            "journal_impact_factor_available": False,
            "warning": (
                "Project impact is decision relevance for this program, not a "
                "journal impact factor or citation count."
            ),
        },
        "membership_rules": {
            "frontier_technology_ids": "ingredient_atlas_frontier.csv",
            "technology_display_rows": "ingredient_atlas_history.csv",
            "frontier_gap_ids": "exact_research_gaps_frontier.csv",
            "gap_history_rows": "exact_research_gaps_all.csv",
            "automatic_solver_promotion": False,
        },
        "expected_derived_counts": {
            "timeline_resources": 1592,
            "dated_resources": 1142,
            "undated_resources": 450,
            "high_project_impact_resources": 67,
            "timeline_min_year": 1902,
            "timeline_max_year": 2026,
            "required_resolution_gaps": 187,
            "ingredient_lanes_including_unmapped": 13,
        },
        "files": files,
    }
    manifest["bundle_content_sha256"] = _bundle_content_sha256(manifest)

    manifest_path = output_dir / "research_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument(
        "boundary_context_source",
        nargs="?",
        type=Path,
        default=DEFAULT_BOUNDARY_CONTEXT_SOURCE,
        help=(
            "Explicit version-controlled boundary_skin_context.json source; "
            "defaults to scripts/research_context/boundary_skin_context.json and "
            "must not be the generated output file"
        ),
    )
    args = parser.parse_args()
    manifest = build_bundle(
        args.source_dir.resolve(),
        args.output_dir.resolve(),
        args.boundary_context_source.resolve(),
    )
    print(
        json.dumps(
            {
                "bundle_id": manifest["bundle_id"],
                "files": len(manifest["files"]),
                "output_dir": str(args.output_dir.resolve()),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
