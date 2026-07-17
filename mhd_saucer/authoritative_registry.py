"""Validated registry for immutable authoritative package acceptance."""

from __future__ import annotations

import json
import math
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
from typing import Any


REGISTRY_VERSION = "1.0.0"
ACCEPTED_PACKAGE_DIR = Path(__file__).resolve().parent / "data" / "authoritative"
ACCEPTED_PACKAGE_REGISTRY = ACCEPTED_PACKAGE_DIR / "accepted_package.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class AcceptedPackageRegistryError(RuntimeError):
    """Raised when the accepted-package registry is missing or invalid."""


@dataclass(frozen=True)
class AcceptedPackageRecord:
    registry_version: str
    accepted_package_path: str
    accepted_zip_sha256: str
    accepted_zip_size_bytes: int
    scientific_state_sha256: str
    canonical_payload_sha256: str
    golden_cases_sha256: str
    package_id: str
    package_version: str
    model_version: str
    schema_version: str
    decision_policy_version: str
    production_outcome: str
    physical_build_state: str
    physical_build_authorized: bool
    confirmatory_boundary_status: str
    confirmatory_boundary_pressure_Pa: float | None
    provisional_checkout_pressure_Pa: float
    provisional_checkout_area_m2: tuple[float, float]
    provisional_checkout_force_N: tuple[float, float]
    source_pdf_count: int
    restricted_document_count: int
    accepted_state_changed: bool
    promotion_timestamp: str
    promotion_note: str
    source_candidate_path: str | None = None
    source_candidate_sha256: str | None = None
    export_channel: str | None = None
    comparison_classification: str | None = None
    previous_accepted_package_path: str | None = None
    previous_accepted_package_sha256: str | None = None
    rollback_package_path: str | None = None
    rollback_package_sha256: str | None = None
    stage0_validation_summary: dict[str, Any] | None = None
    golden_case_result: dict[str, Any] | None = None
    pilot_inventory: dict[str, Any] | None = None
    promotion_tool_version: str | None = None
    promotion_history_path: str | None = None

    def to_json_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["confirmatory_boundary"] = {
            "status": payload.pop("confirmatory_boundary_status"),
            "pressure_Pa": payload.pop("confirmatory_boundary_pressure_Pa"),
        }
        payload["provisional_checkout"] = {
            "pressure_Pa": payload.pop("provisional_checkout_pressure_Pa"),
            "area_m2": list(payload.pop("provisional_checkout_area_m2")),
            "force_N": list(payload.pop("provisional_checkout_force_N")),
        }
        payload["source_candidate"] = {
            "path": payload.pop("source_candidate_path"),
            "sha256": payload.pop("source_candidate_sha256"),
        }
        payload["previous_accepted_package"] = {
            "path": payload.pop("previous_accepted_package_path"),
            "sha256": payload.pop("previous_accepted_package_sha256"),
        }
        payload["rollback_package"] = {
            "path": payload.pop("rollback_package_path"),
            "sha256": payload.pop("rollback_package_sha256"),
        }
        return payload


def _object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise AcceptedPackageRegistryError(f"{label} must be a JSON object")
    return value


def _pair(value: Any, label: str) -> tuple[float, float]:
    if not isinstance(value, list) or len(value) != 2:
        raise AcceptedPackageRegistryError(f"{label} must contain exactly two values")
    try:
        result = (float(value[0]), float(value[1]))
    except (TypeError, ValueError, OverflowError) as exc:
        raise AcceptedPackageRegistryError(
            f"{label} contains an invalid number"
        ) from exc
    if not all(math.isfinite(item) for item in result):
        raise AcceptedPackageRegistryError(f"{label} must contain finite numbers")
    return result


def _boolean(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise AcceptedPackageRegistryError(f"{label} must be a JSON boolean")
    return value


def _finite_number(value: Any, label: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise AcceptedPackageRegistryError(f"{label} must be a number") from exc
    if not math.isfinite(result):
        raise AcceptedPackageRegistryError(f"{label} must be finite")
    return result


def _sha256(value: Any, label: str) -> str:
    normalized = str(value or "").lower()
    if not SHA256_RE.fullmatch(normalized):
        raise AcceptedPackageRegistryError(f"{label} must be a lowercase SHA-256")
    return normalized


def _relative_zip_path(value: Any) -> str:
    path = str(value or "")
    parsed = PurePosixPath(path)
    if (
        not path
        or "\\" in path
        or parsed.is_absolute()
        or ".." in parsed.parts
        or len(parsed.parts) != 1
        or parsed.suffix.lower() != ".zip"
    ):
        raise AcceptedPackageRegistryError(
            "accepted_package_path must be a single relative ZIP filename"
        )
    return path


def _optional_object(value: Any, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    return _object(value, label)


def _optional_sha256(value: Any, label: str) -> str | None:
    if value in {None, ""}:
        return None
    return _sha256(value, label)


def _optional_relative_zip_path(value: Any) -> str | None:
    if value in {None, ""}:
        return None
    return _relative_zip_path(value)


def _optional_history_path(value: Any) -> str | None:
    if value in {None, ""}:
        return None
    path = str(value)
    parsed = PurePosixPath(path)
    if (
        "\\" in path
        or parsed.is_absolute()
        or ".." in parsed.parts
        or len(parsed.parts) != 2
        or parsed.parts[0] != "promotion_history"
        or parsed.suffix.lower() != ".json"
    ):
        raise AcceptedPackageRegistryError("promotion_history_path is invalid")
    return path


def accepted_package_record_from_dict(payload: dict[str, Any]) -> AcceptedPackageRecord:
    confirmatory = _object(
        payload.get("confirmatory_boundary"), "confirmatory_boundary"
    )
    checkout = _object(payload.get("provisional_checkout"), "provisional_checkout")
    source_candidate = _optional_object(
        payload.get("source_candidate"), "source_candidate"
    )
    previous = _optional_object(
        payload.get("previous_accepted_package"), "previous_accepted_package"
    )
    rollback = _optional_object(payload.get("rollback_package"), "rollback_package")
    try:
        record = AcceptedPackageRecord(
            registry_version=str(payload["registry_version"]),
            accepted_package_path=_relative_zip_path(payload["accepted_package_path"]),
            accepted_zip_sha256=_sha256(
                payload["accepted_zip_sha256"], "accepted_zip_sha256"
            ),
            accepted_zip_size_bytes=int(payload["accepted_zip_size_bytes"]),
            scientific_state_sha256=_sha256(
                payload["scientific_state_sha256"], "scientific_state_sha256"
            ),
            canonical_payload_sha256=_sha256(
                payload["canonical_payload_sha256"], "canonical_payload_sha256"
            ),
            golden_cases_sha256=_sha256(
                payload["golden_cases_sha256"], "golden_cases_sha256"
            ),
            package_id=str(payload["package_id"]),
            package_version=str(payload["package_version"]),
            model_version=str(payload["model_version"]),
            schema_version=str(payload["schema_version"]),
            decision_policy_version=str(payload["decision_policy_version"]),
            production_outcome=str(payload["production_outcome"]),
            physical_build_state=str(payload["physical_build_state"]),
            physical_build_authorized=_boolean(
                payload["physical_build_authorized"], "physical_build_authorized"
            ),
            confirmatory_boundary_status=str(confirmatory["status"]),
            confirmatory_boundary_pressure_Pa=(
                None
                if confirmatory.get("pressure_Pa") is None
                else _finite_number(
                    confirmatory["pressure_Pa"], "confirmatory_boundary.pressure_Pa"
                )
            ),
            provisional_checkout_pressure_Pa=_finite_number(
                checkout["pressure_Pa"], "provisional_checkout.pressure_Pa"
            ),
            provisional_checkout_area_m2=_pair(
                checkout.get("area_m2"), "provisional_checkout.area_m2"
            ),
            provisional_checkout_force_N=_pair(
                checkout.get("force_N"), "provisional_checkout.force_N"
            ),
            source_pdf_count=int(payload["source_pdf_count"]),
            restricted_document_count=int(payload["restricted_document_count"]),
            accepted_state_changed=_boolean(
                payload["accepted_state_changed"], "accepted_state_changed"
            ),
            promotion_timestamp=str(payload["promotion_timestamp"]),
            promotion_note=str(payload["promotion_note"]),
            source_candidate_path=(
                None
                if source_candidate.get("path") in {None, ""}
                else str(source_candidate["path"])
            ),
            source_candidate_sha256=_optional_sha256(
                source_candidate.get("sha256"), "source_candidate.sha256"
            ),
            export_channel=(
                None
                if payload.get("export_channel") in {None, ""}
                else str(payload["export_channel"])
            ),
            comparison_classification=(
                None
                if payload.get("comparison_classification") in {None, ""}
                else str(payload["comparison_classification"])
            ),
            previous_accepted_package_path=_optional_relative_zip_path(
                previous.get("path")
            ),
            previous_accepted_package_sha256=_optional_sha256(
                previous.get("sha256"), "previous_accepted_package.sha256"
            ),
            rollback_package_path=_optional_relative_zip_path(rollback.get("path")),
            rollback_package_sha256=_optional_sha256(
                rollback.get("sha256"), "rollback_package.sha256"
            ),
            stage0_validation_summary=(
                None
                if payload.get("stage0_validation_summary") is None
                else _object(
                    payload["stage0_validation_summary"], "stage0_validation_summary"
                )
            ),
            golden_case_result=(
                None
                if payload.get("golden_case_result") is None
                else _object(payload["golden_case_result"], "golden_case_result")
            ),
            pilot_inventory=(
                None
                if payload.get("pilot_inventory") is None
                else _object(payload["pilot_inventory"], "pilot_inventory")
            ),
            promotion_tool_version=(
                None
                if payload.get("promotion_tool_version") in {None, ""}
                else str(payload["promotion_tool_version"])
            ),
            promotion_history_path=_optional_history_path(
                payload.get("promotion_history_path")
            ),
        )
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise AcceptedPackageRegistryError(
            "accepted package registry fields are invalid"
        ) from exc

    if record.registry_version != REGISTRY_VERSION:
        raise AcceptedPackageRegistryError(
            "unsupported accepted package registry version"
        )
    if record.accepted_zip_size_bytes <= 0:
        raise AcceptedPackageRegistryError("accepted ZIP size must be positive")
    if not record.promotion_timestamp or not record.promotion_note.strip():
        raise AcceptedPackageRegistryError("promotion timestamp and note are required")
    for path, digest, label in (
        (
            record.previous_accepted_package_path,
            record.previous_accepted_package_sha256,
            "previous accepted package",
        ),
        (
            record.rollback_package_path,
            record.rollback_package_sha256,
            "rollback package",
        ),
    ):
        if (path is None) != (digest is None):
            raise AcceptedPackageRegistryError(
                f"{label} path and hash must be provided together"
            )
    if (record.source_candidate_path is None) != (
        record.source_candidate_sha256 is None
    ):
        raise AcceptedPackageRegistryError(
            "source candidate path and hash must be provided together"
        )
    return record


def load_accepted_package_registry(
    registry_path: str | Path = ACCEPTED_PACKAGE_REGISTRY,
) -> AcceptedPackageRecord:
    path = Path(registry_path)
    if not path.is_file():
        raise AcceptedPackageRegistryError(
            f"accepted package registry was not found: {path}"
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AcceptedPackageRegistryError(
            "accepted package registry is unreadable or invalid"
        ) from exc
    return accepted_package_record_from_dict(
        _object(payload, "accepted package registry")
    )


def resolve_accepted_package_path(
    record: AcceptedPackageRecord,
    registry_path: str | Path = ACCEPTED_PACKAGE_REGISTRY,
) -> Path:
    registry = Path(registry_path).resolve()
    package_path = (registry.parent / record.accepted_package_path).resolve()
    try:
        package_path.relative_to(registry.parent)
    except ValueError as exc:
        raise AcceptedPackageRegistryError(
            "accepted package resolves outside its registry directory"
        ) from exc
    return package_path


def write_accepted_package_registry(
    record: AcceptedPackageRecord,
    registry_path: str | Path = ACCEPTED_PACKAGE_REGISTRY,
) -> Path:
    path = Path(registry_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(
            json.dumps(record.to_json_dict(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path
