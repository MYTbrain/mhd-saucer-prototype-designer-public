import csv
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from mhd_saucer.authoritative_package import (
    DEFAULT_PACKAGE_ZIP,
    EXPECTED_PACKAGE_SHA256,
    EXPECTED_PACKAGE_SIZE_BYTES,
    AuthoritativePackageIntegrityError,
    AuthoritativePackageNotFoundError,
    configured_package_source,
    load_authoritative_package,
)
from mhd_saucer.authoritative_registry import (
    ACCEPTED_PACKAGE_REGISTRY,
    load_accepted_package_registry,
    resolve_accepted_package_path,
)


def _rewrite_zip(source: Path, target: Path, mutate):
    with ZipFile(source) as input_zip, ZipFile(target, "w", ZIP_DEFLATED) as output_zip:
        for info in input_zip.infolist():
            output_zip.writestr(
                info.filename, mutate(info.filename, input_zip.read(info.filename))
            )


def test_authoritative_zip_sha_manifest_and_checksums_validate():
    package = load_authoritative_package()

    assert package.validation.status == "passed"
    assert package.validation.package_path == DEFAULT_PACKAGE_ZIP.resolve()
    assert package.validation.package_sha256 == EXPECTED_PACKAGE_SHA256
    assert package.validation.package_size_bytes == EXPECTED_PACKAGE_SIZE_BYTES
    assert package.validation.manifest_payload_count == 123
    assert package.validation.checksum_row_count == 124
    assert package.validation.archive_file_count == 125
    assert package.validation.scientific_model_version == "3.0.0"
    assert package.validation.scientific_schema_version == "3.0.0"
    assert package.validation.decision_policy_version == "3.0.0"
    assert package.validation.source_mode == "accepted_registry"
    assert package.validation.registry_path == ACCEPTED_PACKAGE_REGISTRY.resolve()


def test_accepted_registry_resolves_immutable_local_package():
    record = load_accepted_package_registry()
    accepted_path = resolve_accepted_package_path(record)
    configured = configured_package_source()

    assert accepted_path == DEFAULT_PACKAGE_ZIP.resolve()
    assert accepted_path.parent == ACCEPTED_PACKAGE_REGISTRY.parent.resolve()
    assert record.accepted_zip_sha256 == EXPECTED_PACKAGE_SHA256
    assert record.accepted_zip_size_bytes == EXPECTED_PACKAGE_SIZE_BYTES
    assert configured.package_path == accepted_path
    assert configured.source_mode == "accepted_registry"
    assert "Documents\\MHD\\MHD_TO_PROTOTYPE_INTEGRATION" not in str(accepted_path)


def test_authoritative_loader_fails_closed_on_missing_or_wrong_identity(tmp_path):
    with pytest.raises(AuthoritativePackageNotFoundError):
        load_authoritative_package(tmp_path / "missing.zip")

    with pytest.raises(AuthoritativePackageIntegrityError, match="ZIP SHA-256"):
        load_authoritative_package(DEFAULT_PACKAGE_ZIP, expected_sha256="0" * 64)


def test_candidate_environment_override_is_never_a_runtime_source(monkeypatch):
    monkeypatch.setenv("MHD_AUTHORITATIVE_PACKAGE_ZIP", str(DEFAULT_PACKAGE_ZIP))
    monkeypatch.delenv("MHD_AUTHORITATIVE_PACKAGE_DEV_MODE", raising=False)
    with pytest.raises(
        AuthoritativePackageIntegrityError, match="overrides are disabled"
    ):
        configured_package_source()

    monkeypatch.setenv("MHD_AUTHORITATIVE_PACKAGE_DEV_MODE", "1")
    with pytest.raises(
        AuthoritativePackageIntegrityError, match="overrides are disabled"
    ):
        configured_package_source()
    with pytest.raises(
        AuthoritativePackageIntegrityError, match="overrides are disabled"
    ):
        load_authoritative_package()


def test_authoritative_loader_rejects_unsafe_archive_path(tmp_path):
    unsafe_zip = tmp_path / "unsafe.zip"
    with ZipFile(unsafe_zip, "w", ZIP_DEFLATED) as archive:
        archive.writestr("../escape.txt", "not allowed")

    with pytest.raises(AuthoritativePackageIntegrityError, match="unsafe path"):
        load_authoritative_package(unsafe_zip, expected_sha256=None)


def test_authoritative_loader_rejects_invalid_manifest(tmp_path):
    target = tmp_path / "invalid_manifest.zip"

    def mutate(name: str, data: bytes) -> bytes:
        if not name.endswith("/MANIFEST.json"):
            return data
        manifest = json.loads(data.decode("utf-8-sig"))
        manifest["files"][0]["requirement_status"] = "optional"
        return json.dumps(manifest).encode("utf-8")

    _rewrite_zip(DEFAULT_PACKAGE_ZIP, target, mutate)

    with pytest.raises(AuthoritativePackageIntegrityError, match="not required"):
        load_authoritative_package(target, expected_sha256=None)


def test_authoritative_loader_rejects_checksum_mismatch(tmp_path):
    target = tmp_path / "invalid_checksums.zip"

    def mutate(name: str, data: bytes) -> bytes:
        if not name.endswith("/CHECKSUMS_SHA256.csv"):
            return data
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        rows[0]["sha256"] = "0" * 64
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=["path", "sha256", "size_bytes"])
        writer.writeheader()
        writer.writerows(rows)
        return output.getvalue().encode("utf-8")

    _rewrite_zip(DEFAULT_PACKAGE_ZIP, target, mutate)

    with pytest.raises(AuthoritativePackageIntegrityError, match="Checksum SHA-256"):
        load_authoritative_package(target, expected_sha256=None)


def test_package_helpers_expose_logical_json_and_csv_without_extraction():
    package = load_authoritative_package()

    state = package.read_json(
        "authoritative_repo/data/decision/stage1_scientific_state.json"
    )
    golden = package.read_csv("validation/cross_tool_golden_cases.csv")

    assert state["terminal_scientific_outcome"] == "real_diagnostic_data_required"
    assert len(golden) == 19
    assert "MANIFEST.json" in package.logical_paths
