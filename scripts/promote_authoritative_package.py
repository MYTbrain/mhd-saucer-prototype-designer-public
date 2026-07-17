#!/usr/bin/env python3
"""Compare or explicitly promote an authoritative integration candidate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mhd_saucer.authoritative_registry import ACCEPTED_PACKAGE_REGISTRY
from mhd_saucer.authoritative_workflow import (
    compare_candidate_package,
    promote_authoritative_package,
    rollback_authoritative_package,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate and explicitly promote an authoritative package candidate."
    )
    parser.add_argument("candidate_zip", type=Path, nargs="?")
    parser.add_argument(
        "--registry",
        type=Path,
        default=ACCEPTED_PACKAGE_REGISTRY,
        help="Accepted-package registry path.",
    )
    parser.add_argument(
        "--compare-only",
        action="store_true",
        help="Classify the candidate without copying or updating the registry.",
    )
    parser.add_argument(
        "--note",
        help="Required human promotion note when promotion is requested.",
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="Restore the previous immutable accepted package from promotion history.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.rollback:
        if not args.note or not args.note.strip():
            raise SystemExit("--note is required for explicit package rollback")
        result = rollback_authoritative_package(
            promotion_note=args.note,
            registry_path=args.registry,
        )
        output = result.record.to_json_dict()
        output["accepted_package_path_resolved"] = str(result.accepted_package_path)
        output["registry_path"] = str(result.registry_path)
        output["promotion_status"] = result.promotion_status
        output["history_path"] = (
            str(result.history_path) if result.history_path else None
        )
        print(json.dumps(output, indent=2, sort_keys=True))
        return 0
    if args.candidate_zip is None:
        raise SystemExit("candidate_zip is required unless --rollback is used")
    if args.compare_only:
        comparison = compare_candidate_package(
            args.candidate_zip,
            registry_path=args.registry,
        )
        print(json.dumps(comparison.to_dict(), indent=2, sort_keys=True))
        return 0
    if not args.note or not args.note.strip():
        raise SystemExit("--note is required for explicit package promotion")
    result = promote_authoritative_package(
        args.candidate_zip,
        promotion_note=args.note,
        registry_path=args.registry,
    )
    output = result.record.to_json_dict()
    output["accepted_package_path_resolved"] = str(result.accepted_package_path)
    output["registry_path"] = str(result.registry_path)
    output["prior_comparison"] = (
        result.prior_comparison.to_dict() if result.prior_comparison else None
    )
    output["promotion_status"] = result.promotion_status
    output["history_path"] = str(result.history_path) if result.history_path else None
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
