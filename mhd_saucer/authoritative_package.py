"""Fail-closed access to the authoritative Stage 1 scientific package."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import stat
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Any, Mapping
from zipfile import BadZipFile, ZipFile

from .authoritative_registry import (
    ACCEPTED_PACKAGE_DIR,
    ACCEPTED_PACKAGE_REGISTRY,
    AcceptedPackageRecord,
    AcceptedPackageRegistryError,
    load_accepted_package_registry,
    resolve_accepted_package_path,
)


PACKAGE_ENV_VAR = "MHD_AUTHORITATIVE_PACKAGE_ZIP"
DEVELOPMENT_OVERRIDE_ENV_VAR = "MHD_AUTHORITATIVE_PACKAGE_DEV_MODE"
EXPECTED_PACKAGE_ID = "MHD_TO_PROTOTYPE_INTEGRATION_V1_0_1"
EXPECTED_PACKAGE_VERSION = "1.0.1"
EXPECTED_SCIENTIFIC_VERSION = "3.0.0"
CANDIDATE_PACKAGE_ID_RE = re.compile(
    r"^MHD_TO_PROTOTYPE_INTEGRATION_candidate_\d{8}_\d{6}$"
)
SCIENTIFIC_STATE_PATH = "authoritative_repo/data/decision/stage1_scientific_state.json"
EVIDENCE_PACK_PATH = "export/stage1_prototype_evidence_pack_v3.json"
GOLDEN_CASES_PATH = "validation/cross_tool_golden_cases.csv"


def _bootstrap_default_identity() -> tuple[Path, str, int]:
    try:
        record = load_accepted_package_registry()
        return (
            resolve_accepted_package_path(record),
            record.accepted_zip_sha256,
            record.accepted_zip_size_bytes,
        )
    except AcceptedPackageRegistryError:
        return ACCEPTED_PACKAGE_DIR / "accepted-package-not-configured.zip", "", 0


DEFAULT_PACKAGE_ZIP, EXPECTED_PACKAGE_SHA256, EXPECTED_PACKAGE_SIZE_BYTES = (
    _bootstrap_default_identity()
)
_EXPECTED_FROM_CONFIG = object()


class AuthoritativePackageError(RuntimeError):
    """Base error for a package that cannot be trusted."""


class AuthoritativePackageNotFoundError(AuthoritativePackageError):
    """Raised when the configured authoritative package does not exist."""


class AuthoritativePackageIntegrityError(AuthoritativePackageError):
    """Raised when package identity, structure, or content validation fails."""


@dataclass(frozen=True)
class ConfiguredPackageSource:
    package_path: Path
    expected_sha256: str | None
    source_mode: str
    registry_path: Path | None = None
    registry_record: AcceptedPackageRecord | None = None


@dataclass(frozen=True)
class PackageValidationResult:
    package_path: Path
    package_sha256: str
    package_size_bytes: int
    package_id: str
    package_version: str
    archive_root: str
    archive_file_count: int
    manifest_payload_count: int
    checksum_row_count: int
    scientific_model_version: str
    scientific_schema_version: str
    decision_policy_version: str
    source_mode: str = "explicit_validation"
    registry_path: Path | None = None
    status: str = "passed"


@dataclass(frozen=True)
class AuthoritativePackage:
    """Validated immutable ZIP bytes addressed by logical package path."""

    validation: PackageValidationResult
    _files: Mapping[str, bytes] = field(repr=False)
    _manifest: Mapping[str, Any] = field(repr=False)

    @property
    def logical_paths(self) -> tuple[str, ...]:
        return tuple(sorted(self._files))

    @property
    def manifest(self) -> Mapping[str, Any]:
        return self._manifest

    def read_bytes(self, logical_path: str) -> bytes:
        try:
            return self._files[logical_path]
        except KeyError as exc:
            raise AuthoritativePackageIntegrityError(
                f"Required package file is unavailable: {logical_path}"
            ) from exc

    def read_text(self, logical_path: str) -> str:
        try:
            return self.read_bytes(logical_path).decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise AuthoritativePackageIntegrityError(
                f"Package file is not valid UTF-8 text: {logical_path}"
            ) from exc

    def read_json(self, logical_path: str) -> Any:
        try:
            return json.loads(self.read_text(logical_path))
        except json.JSONDecodeError as exc:
            raise AuthoritativePackageIntegrityError(
                f"Package JSON is invalid: {logical_path}"
            ) from exc

    def read_csv(self, logical_path: str) -> tuple[dict[str, str], ...]:
        try:
            reader = csv.DictReader(io.StringIO(self.read_text(logical_path)))
            if not reader.fieldnames:
                raise AuthoritativePackageIntegrityError(
                    f"Package CSV has no header: {logical_path}"
                )
            return tuple(dict(row) for row in reader)
        except csv.Error as exc:
            raise AuthoritativePackageIntegrityError(
                f"Package CSV is invalid: {logical_path}"
            ) from exc


def scientific_state_sha256(package: AuthoritativePackage) -> str:
    return hashlib.sha256(package.read_bytes(SCIENTIFIC_STATE_PATH)).hexdigest()


def golden_cases_sha256(package: AuthoritativePackage) -> str:
    return hashlib.sha256(package.read_bytes(GOLDEN_CASES_PATH)).hexdigest()


def canonical_payload_sha256(package: AuthoritativePackage) -> str:
    selected = [
        path
        for path in package.logical_paths
        if path.startswith("authoritative_repo/")
        or path in {EVIDENCE_PACK_PATH, GOLDEN_CASES_PATH}
    ]
    _require(bool(selected), "Canonical authoritative payload is missing")
    digest = hashlib.sha256()
    for path in selected:
        payload_hash = hashlib.sha256(package.read_bytes(path)).hexdigest()
        digest.update(f"{path}\0{payload_hash}\n".encode("utf-8"))
    return digest.hexdigest()


def validate_package_against_registry(
    package: AuthoritativePackage,
    record: AcceptedPackageRecord,
) -> None:
    validation = package.validation
    _require(
        validation.package_sha256 == record.accepted_zip_sha256,
        "Accepted package registry ZIP SHA-256 mismatch",
    )
    _require(
        validation.package_size_bytes == record.accepted_zip_size_bytes,
        "Accepted package registry ZIP size mismatch",
    )
    _require(validation.package_id == record.package_id, "Accepted package ID mismatch")
    _require(
        validation.package_version == record.package_version,
        "Accepted package version mismatch",
    )
    _require(
        scientific_state_sha256(package) == record.scientific_state_sha256,
        "Accepted scientific-state hash mismatch",
    )
    _require(
        canonical_payload_sha256(package) == record.canonical_payload_sha256,
        "Accepted canonical-payload hash mismatch",
    )
    _require(
        golden_cases_sha256(package) == record.golden_cases_sha256,
        "Accepted golden-case hash mismatch",
    )

    state = package.read_json(SCIENTIFIC_STATE_PATH)
    _require(isinstance(state, dict), "Accepted scientific state must be an object")
    _require(
        state.get("scientific_model_version") == record.model_version,
        "Registry model version mismatch",
    )
    _require(
        state.get("schema_version") == record.schema_version,
        "Registry schema version mismatch",
    )
    _require(
        state.get("decision_policy_version") == record.decision_policy_version,
        "Registry decision-policy version mismatch",
    )
    _require(
        state.get("terminal_scientific_outcome") == record.production_outcome,
        "Registry production outcome mismatch",
    )
    _require(
        state.get("physical_build_state") == record.physical_build_state,
        "Registry physical-build state mismatch",
    )
    _require(
        state.get("physical_build_authorized") is record.physical_build_authorized,
        "Registry physical-build authorization mismatch",
    )
    _require(
        state.get("checkout_pressure_pa") == record.provisional_checkout_pressure_Pa,
        "Registry provisional checkout mismatch",
    )
    _require(
        record.provisional_checkout_area_m2 == (0.05, 0.1)
        and record.provisional_checkout_force_N == (1.0, 2.0),
        "Registry provisional checkout range mismatch",
    )
    _require(
        record.confirmatory_boundary_status == "unresolved"
        and record.confirmatory_boundary_pressure_Pa is None
        and state.get("confirmatory_boundary_status") == "boundary_unresolved"
        and state.get("confirmatory_pressure_pa") is None,
        "Registry confirmatory boundary mismatch",
    )
    _require(
        record.source_pdf_count == 0
        and record.restricted_document_count == 0
        and record.accepted_state_changed is False,
        "Registry rights or accepted-state declaration mismatch",
    )


def configured_package_source() -> ConfiguredPackageSource:
    override = os.environ.get(PACKAGE_ENV_VAR)
    development_override = os.environ.get(DEVELOPMENT_OVERRIDE_ENV_VAR)
    if override or development_override:
        raise AuthoritativePackageIntegrityError(
            "Runtime authoritative-package overrides are disabled; validate and "
            "promote candidates with scripts/promote_authoritative_package.py"
        )

    try:
        record = load_accepted_package_registry()
        path = resolve_accepted_package_path(record)
    except AcceptedPackageRegistryError as exc:
        raise AuthoritativePackageIntegrityError(str(exc)) from exc
    return ConfiguredPackageSource(
        package_path=path,
        expected_sha256=record.accepted_zip_sha256,
        source_mode="accepted_registry",
        registry_path=ACCEPTED_PACKAGE_REGISTRY.resolve(),
        registry_record=record,
    )


def configured_package_path() -> Path:
    return configured_package_source().package_path


def _unsafe_archive_path(path: str) -> bool:
    if not path or "\\" in path or "\x00" in path:
        return True
    parsed = PurePosixPath(path)
    return (
        parsed.is_absolute()
        or ".." in parsed.parts
        or bool(parsed.parts and ":" in parsed.parts[0])
    )


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise AuthoritativePackageIntegrityError(message)


def _parse_manifest(files: Mapping[str, bytes], archive_root: str) -> dict[str, Any]:
    try:
        manifest = json.loads(files["MANIFEST.json"].decode("utf-8-sig"))
    except KeyError as exc:
        raise AuthoritativePackageIntegrityError("MANIFEST.json is missing") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AuthoritativePackageIntegrityError("MANIFEST.json is invalid") from exc

    _require(isinstance(manifest, dict), "MANIFEST.json must contain an object")
    required_top_level = {"package", "package_version", "scientific_contract", "files"}
    _require(
        required_top_level <= set(manifest),
        "MANIFEST.json is missing required top-level fields",
    )
    _require(
        manifest["package"] == archive_root,
        "Manifest package ID does not match ZIP root",
    )
    _require(
        manifest["package"] == EXPECTED_PACKAGE_ID
        or CANDIDATE_PACKAGE_ID_RE.fullmatch(str(manifest["package"])) is not None,
        "Unexpected authoritative package ID",
    )
    _require(
        manifest["package_version"] == EXPECTED_PACKAGE_VERSION,
        "Unexpected authoritative package version",
    )
    _require(isinstance(manifest["files"], list), "Manifest files must be a list")
    return manifest


def _validate_manifest(
    manifest: Mapping[str, Any], files: Mapping[str, bytes]
) -> tuple[set[str], tuple[str, str, str]]:
    required_fields = {
        "artifact_role",
        "canonical_active_legacy_status",
        "decision_policy_version",
        "export_relative_path",
        "repo_relative_source_path",
        "requirement_status",
        "scientific_model_version",
        "scientific_schema_version",
        "sha256",
        "size_bytes",
    }
    rows = manifest["files"]
    paths: list[str] = []
    expected_versions = (
        EXPECTED_SCIENTIFIC_VERSION,
        EXPECTED_SCIENTIFIC_VERSION,
        EXPECTED_SCIENTIFIC_VERSION,
    )

    for index, row in enumerate(rows):
        _require(isinstance(row, dict), f"Manifest row {index} is not an object")
        missing_fields = required_fields - set(row)
        _require(not missing_fields, f"Manifest row {index} is missing fields")
        path = row["export_relative_path"]
        _require(
            isinstance(path, str) and not _unsafe_archive_path(path),
            "Unsafe manifest path",
        )
        paths.append(path)
        _require(
            row["requirement_status"] == "required",
            f"Manifest entry is not required: {path}",
        )
        versions = (
            row["scientific_model_version"],
            row["scientific_schema_version"],
            row["decision_policy_version"],
        )
        _require(versions == expected_versions, f"Scientific version mismatch: {path}")
        _require(path in files, f"Manifest payload is missing: {path}")
        data = files[path]
        try:
            expected_size = int(row["size_bytes"])
        except (TypeError, ValueError) as exc:
            raise AuthoritativePackageIntegrityError(
                f"Manifest size is invalid: {path}"
            ) from exc
        _require(len(data) == expected_size, f"Manifest size mismatch: {path}")
        _require(
            hashlib.sha256(data).hexdigest() == row["sha256"],
            f"Manifest SHA-256 mismatch: {path}",
        )

    _require(len(paths) == len(set(paths)), "Manifest contains duplicate paths")
    _require(
        len(paths) == len({path.casefold() for path in paths}),
        "Manifest contains case-insensitive duplicate paths",
    )
    contract = manifest["scientific_contract"]
    _require(isinstance(contract, dict), "Scientific contract must be an object")
    contract_versions = (
        contract.get("scientific_model_version"),
        contract.get("scientific_schema_version"),
        contract.get("decision_policy_version"),
    )
    _require(
        contract_versions == expected_versions, "Manifest scientific contract mismatch"
    )
    return set(paths), contract_versions


def _validate_checksums(
    files: Mapping[str, bytes], manifest: Mapping[str, Any], manifest_paths: set[str]
) -> int:
    try:
        text = files["CHECKSUMS_SHA256.csv"].decode("utf-8-sig")
    except KeyError as exc:
        raise AuthoritativePackageIntegrityError(
            "CHECKSUMS_SHA256.csv is missing"
        ) from exc
    except UnicodeDecodeError as exc:
        raise AuthoritativePackageIntegrityError(
            "Checksum file is not valid UTF-8"
        ) from exc

    reader = csv.DictReader(io.StringIO(text))
    _require(
        reader.fieldnames == ["path", "sha256", "size_bytes"],
        "Checksum file header is invalid",
    )
    try:
        rows = list(reader)
    except csv.Error as exc:
        raise AuthoritativePackageIntegrityError("Checksum file is invalid") from exc

    paths = [row.get("path", "") for row in rows]
    _require(len(paths) == len(set(paths)), "Checksum file contains duplicate paths")
    _require(
        len(paths) == len({path.casefold() for path in paths}),
        "Checksum file contains case-insensitive duplicate paths",
    )
    expected_paths = manifest_paths | {"MANIFEST.json"}
    _require(set(paths) == expected_paths, "Checksum path set does not match manifest")

    checksum_by_path: dict[str, dict[str, str]] = {}
    for row in rows:
        path = row["path"]
        _require(not _unsafe_archive_path(path), f"Unsafe checksum path: {path}")
        _require(path in files, f"Checksummed payload is missing: {path}")
        data = files[path]
        try:
            expected_size = int(row["size_bytes"])
        except (TypeError, ValueError) as exc:
            raise AuthoritativePackageIntegrityError(
                f"Checksum size is invalid: {path}"
            ) from exc
        _require(len(data) == expected_size, f"Checksum size mismatch: {path}")
        _require(
            hashlib.sha256(data).hexdigest() == row["sha256"],
            f"Checksum SHA-256 mismatch: {path}",
        )
        checksum_by_path[path] = row

    for manifest_row in manifest["files"]:
        path = manifest_row["export_relative_path"]
        checksum_row = checksum_by_path[path]
        _require(
            checksum_row["sha256"] == manifest_row["sha256"]
            and int(checksum_row["size_bytes"]) == int(manifest_row["size_bytes"]),
            f"Manifest and checksum declarations disagree: {path}",
        )
    return len(rows)


def load_authoritative_package(
    package_path: str | Path | None = None,
    *,
    expected_sha256: str | None | object = _EXPECTED_FROM_CONFIG,
    source_mode: str | None = None,
) -> AuthoritativePackage:
    """Load and fully validate the configured package without extracting it."""

    registry_record: AcceptedPackageRecord | None = None
    registry_path: Path | None = None
    if package_path is None:
        configured = configured_package_source()
        path = configured.package_path
        source_mode = configured.source_mode
        registry_record = configured.registry_record
        registry_path = configured.registry_path
        if expected_sha256 is _EXPECTED_FROM_CONFIG:
            expected_sha256 = configured.expected_sha256
    else:
        path = Path(package_path)
        source_mode = source_mode or "explicit_validation"
        if expected_sha256 is _EXPECTED_FROM_CONFIG:
            expected_sha256 = None
    if not path.is_file():
        raise AuthoritativePackageNotFoundError(
            f"Authoritative package was not found: {path}"
        )
    try:
        archive_bytes = path.read_bytes()
    except OSError as exc:
        raise AuthoritativePackageNotFoundError(
            f"Authoritative package could not be read: {path}"
        ) from exc

    actual_sha256 = hashlib.sha256(archive_bytes).hexdigest()
    if expected_sha256 is not None:
        _require(
            actual_sha256 == expected_sha256.lower(),
            "Authoritative package ZIP SHA-256 mismatch",
        )

    try:
        with ZipFile(io.BytesIO(archive_bytes)) as archive:
            infos = archive.infolist()
            _require(bool(infos), "Authoritative package ZIP is empty")
            names = [info.filename for info in infos]
            _require(
                not any(_unsafe_archive_path(name) for name in names),
                "Authoritative package contains an unsafe path",
            )
            _require(len(names) == len(set(names)), "ZIP contains duplicate paths")
            _require(
                len(names) == len({name.casefold() for name in names}),
                "ZIP contains case-insensitive duplicate paths",
            )
            _require(
                not any(
                    stat.S_ISLNK((info.external_attr >> 16) & 0xFFFF) for info in infos
                ),
                "ZIP contains a symbolic link",
            )
            roots = {
                PurePosixPath(name).parts[0]
                for name in names
                if PurePosixPath(name).parts
            }
            _require(len(roots) == 1, "ZIP must contain exactly one package root")
            archive_root = next(iter(roots))
            prefix = f"{archive_root}/"
            _require(
                all(name.startswith(prefix) for name in names),
                "ZIP contains a path outside its package root",
            )
            crc_failure = archive.testzip()
            _require(crc_failure is None, f"ZIP CRC validation failed: {crc_failure}")
            files = {
                name[len(prefix) :]: archive.read(name)
                for name in names
                if not name.endswith("/")
            }
    except BadZipFile as exc:
        raise AuthoritativePackageIntegrityError(
            "Authoritative package is not a valid ZIP file"
        ) from exc

    manifest = _parse_manifest(files, archive_root)
    manifest_paths, versions = _validate_manifest(manifest, files)
    expected_archive_paths = manifest_paths | {"MANIFEST.json", "CHECKSUMS_SHA256.csv"}
    _require(
        set(files) == expected_archive_paths, "ZIP file set does not match manifest"
    )
    checksum_count = _validate_checksums(files, manifest, manifest_paths)

    validation = PackageValidationResult(
        package_path=path.resolve(),
        package_sha256=actual_sha256,
        package_size_bytes=len(archive_bytes),
        package_id=manifest["package"],
        package_version=manifest["package_version"],
        archive_root=archive_root,
        archive_file_count=len(files),
        manifest_payload_count=len(manifest["files"]),
        checksum_row_count=checksum_count,
        scientific_model_version=versions[0],
        scientific_schema_version=versions[1],
        decision_policy_version=versions[2],
        source_mode=source_mode,
        registry_path=registry_path,
    )
    package = AuthoritativePackage(
        validation=validation,
        _files=MappingProxyType(dict(files)),
        _manifest=MappingProxyType(dict(manifest)),
    )
    if registry_record is not None:
        validate_package_against_registry(package, registry_record)
    return package
