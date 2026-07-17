import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from mhd_saucer.authoritative_package import (
    DEFAULT_PACKAGE_ZIP,
    AuthoritativePackageError,
    load_authoritative_package,
    validate_package_against_registry,
)
from mhd_saucer.authoritative_registry import (
    ACCEPTED_PACKAGE_REGISTRY,
    AcceptedPackageRegistryError,
    accepted_package_record_from_dict,
    load_accepted_package_registry,
    resolve_accepted_package_path,
    write_accepted_package_registry,
)
from mhd_saucer.authoritative_workflow import (
    IDENTICAL_ARTIFACT,
    PACKAGING_ONLY_REGENERATION,
    SCIENTIFIC_STATE_UNCHANGED_WITH_EVIDENCE_OR_CORPUS_CHANGES,
    SCIENTIFIC_STATE_CHANGED,
    compare_candidate_package,
    promote_authoritative_package,
    rollback_authoritative_package,
)


def _repack(source: Path, target: Path) -> None:
    with ZipFile(source) as input_zip, ZipFile(target, "w", ZIP_DEFLATED) as output_zip:
        for info in input_zip.infolist():
            output_zip.writestr(info.filename, input_zip.read(info.filename))


def _scientific_state_changed_package(source: Path, target: Path) -> None:
    with ZipFile(source) as archive:
        names = archive.namelist()
        root = names[0].split("/", 1)[0]
        files = {
            name.split("/", 1)[1]: archive.read(name)
            for name in names
            if not name.endswith("/")
        }

    state_path = "authoritative_repo/data/decision/stage1_scientific_state.json"
    state = json.loads(files[state_path].decode("utf-8-sig"))
    state["physical_build_authorized"] = True
    files[state_path] = (json.dumps(state, indent=2, sort_keys=True) + "\n").encode()

    manifest = json.loads(files["MANIFEST.json"].decode("utf-8-sig"))
    state_row = next(
        row for row in manifest["files"] if row["export_relative_path"] == state_path
    )
    state_row["size_bytes"] = len(files[state_path])
    state_row["sha256"] = hashlib.sha256(files[state_path]).hexdigest()
    files["MANIFEST.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode()

    rows = list(
        csv.DictReader(io.StringIO(files["CHECKSUMS_SHA256.csv"].decode("utf-8-sig")))
    )
    for row in rows:
        if row["path"] in {state_path, "MANIFEST.json"}:
            payload = files[row["path"]]
            row["sha256"] = hashlib.sha256(payload).hexdigest()
            row["size_bytes"] = str(len(payload))
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=["path", "sha256", "size_bytes"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    files["CHECKSUMS_SHA256.csv"] = output.getvalue().encode()

    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        for path, payload in sorted(files.items()):
            archive.writestr(f"{root}/{path}", payload)


def _evidence_changed_candidate(source: Path, target: Path) -> None:
    with ZipFile(source) as archive:
        names = archive.namelist()
        files = {
            name.split("/", 1)[1]: archive.read(name)
            for name in names
            if not name.endswith("/")
        }

    health_path = "authoritative_repo/data/decision/project_package_health.csv"
    report_path = "validation/EXPORT_VALIDATION_REPORT.json"
    files[health_path] = files[health_path] + b"\n"
    report = json.loads(files[report_path].decode("utf-8-sig"))
    report["export_channel"] = "candidate_export"
    files[report_path] = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()

    manifest = json.loads(files["MANIFEST.json"].decode("utf-8-sig"))
    manifest["package"] = "MHD_TO_PROTOTYPE_INTEGRATION_candidate_20260711_014826"
    manifest["export_channel"] = "candidate_export"
    for row in manifest["files"]:
        path = row["export_relative_path"]
        if path in {health_path, report_path}:
            row["size_bytes"] = len(files[path])
            row["sha256"] = hashlib.sha256(files[path]).hexdigest()
    files["MANIFEST.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode()

    rows = list(
        csv.DictReader(io.StringIO(files["CHECKSUMS_SHA256.csv"].decode("utf-8-sig")))
    )
    for row in rows:
        if row["path"] in {health_path, report_path, "MANIFEST.json"}:
            payload = files[row["path"]]
            row["sha256"] = hashlib.sha256(payload).hexdigest()
            row["size_bytes"] = str(len(payload))
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=["path", "sha256", "size_bytes"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    files["CHECKSUMS_SHA256.csv"] = output.getvalue().encode()

    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        root = manifest["package"]
        for path, payload in sorted(files.items()):
            archive.writestr(f"{root}/{path}", payload)


def test_promotion_accepts_valid_package_into_hash_addressed_storage(tmp_path):
    registry = tmp_path / "authoritative" / "accepted_package.json"

    result = promote_authoritative_package(
        DEFAULT_PACKAGE_ZIP,
        promotion_note="Test-only explicit acceptance.",
        registry_path=registry,
    )
    record = load_accepted_package_registry(registry)
    accepted_path = resolve_accepted_package_path(record, registry)
    package = load_authoritative_package(
        accepted_path,
        expected_sha256=record.accepted_zip_sha256,
    )

    assert result.accepted_package_path == accepted_path
    assert record.accepted_zip_sha256 in accepted_path.name
    assert accepted_path.read_bytes() == DEFAULT_PACKAGE_ZIP.read_bytes()
    assert record.physical_build_state == "locked_not_authorized"
    assert record.physical_build_authorized is False
    validate_package_against_registry(package, record)


def test_promotion_rejects_invalid_package(tmp_path):
    invalid = tmp_path / "invalid.zip"
    invalid.write_bytes(b"not a ZIP")

    with pytest.raises(AuthoritativePackageError):
        promote_authoritative_package(
            invalid,
            promotion_note="Must fail.",
            registry_path=tmp_path / "accepted" / "accepted_package.json",
        )


@pytest.mark.parametrize(
    ("field", "invalid_value"),
    [
        ("physical_build_authorized", "false"),
        ("accepted_state_changed", "false"),
    ],
)
def test_registry_rejects_non_boolean_lock_fields(field, invalid_value):
    payload = load_accepted_package_registry().to_json_dict()
    payload[field] = invalid_value

    with pytest.raises(AcceptedPackageRegistryError, match="JSON boolean"):
        accepted_package_record_from_dict(payload)


def test_identical_candidate_is_detected_without_registry_change():
    before = ACCEPTED_PACKAGE_REGISTRY.read_bytes()

    comparison = compare_candidate_package(DEFAULT_PACKAGE_ZIP)

    assert comparison.classification == IDENTICAL_ARTIFACT
    assert ACCEPTED_PACKAGE_REGISTRY.read_bytes() == before


def test_packaging_only_regeneration_is_detected_but_not_promoted(tmp_path):
    candidate = tmp_path / "repacked.zip"
    _repack(DEFAULT_PACKAGE_ZIP, candidate)
    before_registry = ACCEPTED_PACKAGE_REGISTRY.read_bytes()
    before_files = set(ACCEPTED_PACKAGE_REGISTRY.parent.iterdir())

    comparison = compare_candidate_package(candidate)

    assert comparison.classification == PACKAGING_ONLY_REGENERATION
    assert comparison.candidate_sha256 != comparison.accepted_sha256
    assert comparison.scientific_state_matches
    assert comparison.canonical_payload_matches
    assert comparison.golden_cases_match
    assert comparison.pilot_inventory_matches
    assert ACCEPTED_PACKAGE_REGISTRY.read_bytes() == before_registry
    assert set(ACCEPTED_PACKAGE_REGISTRY.parent.iterdir()) == before_files


def test_scientific_state_change_is_detected_and_promotion_fails_closed(tmp_path):
    candidate = tmp_path / "changed-state.zip"
    _scientific_state_changed_package(DEFAULT_PACKAGE_ZIP, candidate)

    comparison = compare_candidate_package(candidate)

    assert comparison.classification == SCIENTIFIC_STATE_CHANGED
    assert not comparison.scientific_state_matches
    with pytest.raises(AuthoritativePackageError, match="not promotion eligible"):
        promote_authoritative_package(
            candidate,
            promotion_note="Must fail.",
        )


def test_evidence_change_is_classified_promoted_and_rollback_capable(tmp_path):
    registry = tmp_path / "authoritative" / "accepted_package.json"
    initial = promote_authoritative_package(
        DEFAULT_PACKAGE_ZIP,
        promotion_note="Seed test registry.",
        registry_path=registry,
    )
    candidate = tmp_path / "candidate.zip"
    _evidence_changed_candidate(DEFAULT_PACKAGE_ZIP, candidate)

    comparison = compare_candidate_package(candidate, registry_path=registry)
    assert (
        comparison.classification
        == SCIENTIFIC_STATE_UNCHANGED_WITH_EVIDENCE_OR_CORPUS_CHANGES
    )
    assert comparison.scientific_state_matches
    assert comparison.canonical_payload_matches
    assert comparison.decision_boundary_matches
    assert comparison.lineage_matches
    assert comparison.golden_cases_match
    assert comparison.pilot_inventory_matches
    assert "authoritative_repo/data/decision/project_package_health.csv" in (
        comparison.changed_payload_paths
    )

    promoted = promote_authoritative_package(
        candidate,
        promotion_note="Accept evidence-only change for test.",
        registry_path=registry,
    )
    accepted = load_accepted_package_registry(registry)
    assert promoted.promotion_status == "promoted"
    assert (
        accepted.accepted_zip_sha256
        == hashlib.sha256(candidate.read_bytes()).hexdigest()
    )
    assert (
        accepted.previous_accepted_package_sha256 == initial.record.accepted_zip_sha256
    )
    assert accepted.rollback_package_sha256 == initial.record.accepted_zip_sha256
    assert accepted.export_channel == "candidate_export"
    assert promoted.history_path is not None and promoted.history_path.is_file()

    rolled_back = rollback_authoritative_package(
        promotion_note="Exercise test rollback.",
        registry_path=registry,
    )
    assert rolled_back.promotion_status == "rolled_back"
    assert rolled_back.record.accepted_zip_sha256 == initial.record.accepted_zip_sha256
    assert resolve_accepted_package_path(rolled_back.record, registry).read_bytes() == (
        DEFAULT_PACKAGE_ZIP.read_bytes()
    )


def test_identical_promotion_is_a_registry_no_op(tmp_path):
    registry = tmp_path / "authoritative" / "accepted_package.json"
    promote_authoritative_package(
        DEFAULT_PACKAGE_ZIP,
        promotion_note="Seed test registry.",
        registry_path=registry,
    )
    before = registry.read_bytes()

    result = promote_authoritative_package(
        DEFAULT_PACKAGE_ZIP,
        promotion_note="Must remain a no-op.",
        registry_path=registry,
    )

    assert result.promotion_status == "no_op_identical"
    assert result.history_path is None
    assert registry.read_bytes() == before


def test_registry_replace_failure_preserves_existing_pointer(tmp_path, monkeypatch):
    registry = tmp_path / "accepted_package.json"
    record = load_accepted_package_registry()
    write_accepted_package_registry(record, registry)
    before = registry.read_bytes()

    def fail_replace(source, destination):
        raise OSError("simulated atomic replace failure")

    monkeypatch.setattr("mhd_saucer.authoritative_registry.os.replace", fail_replace)
    with pytest.raises(OSError, match="simulated atomic replace failure"):
        write_accepted_package_registry(record, registry)

    assert registry.read_bytes() == before
    assert not list(tmp_path.glob(".*.tmp"))
