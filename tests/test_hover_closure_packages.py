import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

import pytest

from mhd_saucer.hover_closure.packages import (
    PackageError,
    _checksums,
    _package_bytes,
    _rich_request_payload_from_mapping,
    _zip_bytes,
    build_diagnostic_request,
    canonical_json_bytes,
    canonical_json_loads,
    measurement_request_package_bytes,
    namespaced_requested_measurements,
    reduced_dpm_adapter,
    semantic_sha256,
    to_primitive,
    verify_package,
    write_candidate_package,
    write_measurement_request_package,
)
from mhd_saucer.hover_closure.confirmatory import build_synthetic_balanced_schedule
from mhd_saucer.hover_closure.planner import StudyConfig, run_bounded_study
from mhd_saucer.hover_closure.provenance import module_invokes_downstream_validator


@pytest.fixture(scope="module")
def quick_study():
    return run_bounded_study(
        StudyConfig(
            scale_keys=("mini_0p3m",),
            plasma_keys=("rf_assisted_seeded",),
            magnetic_keys=("ndfeb_halbach",),
            current_drive_keys=("direct_electrodes",),
            power_keys=("tethered_external",),
            scenario_ids=("nominal", "00000", "11111"),
            include_scaling_reference=False,
            dense_branch_scan=False,
            evaluation_cap=1000,
        )
    )


def _member(path: Path, name: str):
    with ZipFile(path) as archive:
        return json.loads(archive.read(name))


def _self_consistent_repackage(path: Path, member_name: str, mutate) -> bytes:
    with ZipFile(path) as archive:
        files = {
            name: archive.read(name)
            for name in archive.namelist()
            if name not in {"MANIFEST.json", "CHECKSUMS_SHA256.csv"}
        }
    payload = json.loads(files[member_name])
    mutate(payload)
    files[member_name] = canonical_json_bytes(payload)
    package_format = (
        "HOVER_CLOSURE_CANDIDATE_PACKAGE"
        if member_name.startswith("candidate/")
        else "DIAGNOSTIC_MEASUREMENT_REQUEST"
    )
    return _package_bytes(files, package_format)


def _base_files(path: Path) -> dict[str, bytes]:
    with ZipFile(path) as archive:
        return {
            name: archive.read(name)
            for name in archive.namelist()
            if name not in {"MANIFEST.json", "CHECKSUMS_SHA256.csv"}
        }


def _repackage_request_with_linked_rich_mutation(path: Path, mutate) -> bytes:
    files = _base_files(path)
    rich_name = "request/diagnostic_measurement_request.json"
    compatibility_name = "request/DPM_COMPATIBILITY.json"
    adapter_name = "request/dpm_v0_1_0_handoff_draft_adapter.json"
    rich = canonical_json_loads(files[rich_name])
    compatibility = canonical_json_loads(files[compatibility_name])
    adapter = canonical_json_loads(files[adapter_name])
    mutate(rich)
    rich_identity = semantic_sha256(rich)
    compatibility["rich_request_identity_sha256"] = rich_identity
    adapter["rich_parent_identity_sha256"] = rich_identity
    files[rich_name] = canonical_json_bytes(rich)
    files[compatibility_name] = canonical_json_bytes(compatibility)
    files[adapter_name] = canonical_json_bytes(adapter)
    return _package_bytes(files, "DIAGNOSTIC_MEASUREMENT_REQUEST")


def _rewrite_zip(
    source: Path,
    *,
    extra_entries: tuple[tuple[str, bytes], ...] = (),
    timestamp=(1980, 1, 1, 0, 0, 0),
    compression=ZIP_DEFLATED,
    external_attr=0o100644 << 16,
) -> bytes:
    with ZipFile(source) as archive:
        entries = [(info.filename, archive.read(info)) for info in archive.infolist()]
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, data in (*entries, *extra_entries):
            info = ZipInfo(name, date_time=timestamp)
            info.compress_type = compression
            info.external_attr = external_attr
            info.create_system = 3
            archive.writestr(info, data, compress_type=compression)
    return buffer.getvalue()


def _all_mapping_keys(value):
    if isinstance(value, dict):
        return set(value) | set().union(
            *(_all_mapping_keys(item) for item in value.values()), set()
        )
    if isinstance(value, list):
        return set().union(*(_all_mapping_keys(item) for item in value), set())
    return set()


def test_rich_request_serializes_primary_estimator_and_seedless_dpm_policy(quick_study):
    rich = _rich_request_payload_from_mapping(to_primitive(quick_study))
    assert (
        rich["confirmatory_estimator"]["formula_id"]
        == "four_state_bi_interaction_contrast_v1"
    )
    assert rich["confirmatory_estimator"]["ordered_coefficients"] == [
        1.0,
        -1.0,
        -1.0,
        1.0,
    ]
    assert rich["confirmatory_estimator"]["coefficient_divisor"] == 4.0
    assert (
        rich["randomization_policy"]["seed_custody_owner"]
        == "diagnostic_program_manager"
    )
    assert rich["randomization_policy"]["seed_commitment_required"] is True
    assert rich["randomization_policy"]["prototype_generates_execution_seed"] is False
    assert rich["randomization_policy"]["prototype_generates_final_schedule"] is False
    assert (
        rich["randomization_policy"]["controlled_decoding_owner"]
        == "diagnostic_program_manager"
    )
    assert not {
        "randomization_seed",
        "schedule_identity_sha256",
        "schedule",
        "blinded_acquisition_schedule",
        "blinded_label",
        "ordinal_position",
    } & _all_mapping_keys(rich)
    assert {
        (item["magnetic_polarity"], item["current_polarity"])
        for item in rich["polarity_identity_registry"]
    } == {(+1, +1), (-1, +1), (+1, -1), (-1, -1)}
    assert (
        rich["block_analysis"]["analysis_unit"]
        == "complete_randomized_four_state_block"
    )
    assert (
        rich["measurement_design_requirements"][
            "equal_absolute_magnetic_field_required"
        ]
        is True
    )
    assert (
        rich["measurement_design_requirements"]["equal_absolute_current_required"]
        is True
    )
    assert rich["measurement_design_requirements"]["j_parallel_b_null_required"] is True
    assert rich["diagnostic_target"]["role"] == "diagnostic_only_not_hover_objective"
    assert rich["candidate_hover_target"]["required_hover_pressure_Pa"] > 0.0
    assert (
        rich["candidate_hover_target"]["derivation_status"]
        == "modeled_reference_not_a_fixed_point"
    )
    assert rich["physical_build_authorized"] is False


def test_synthetic_fixture_seeds_do_not_change_production_request_bytes(quick_study):
    before = measurement_request_package_bytes(quick_study)
    first = build_synthetic_balanced_schedule("synthetic-fixture-a", superblock_count=2)
    second = build_synthetic_balanced_schedule(
        "synthetic-fixture-b", superblock_count=2
    )
    after = measurement_request_package_bytes(quick_study)
    assert first != second
    assert before == after
    with ZipFile(io.BytesIO(before)) as archive:
        rich = canonical_json_loads(
            archive.read("request/diagnostic_measurement_request.json")
        )
    assert not {
        "randomization_seed",
        "schedule_identity_sha256",
        "schedule",
        "blinded_acquisition_schedule",
        "blinded_label",
        "ordinal_position",
    } & _all_mapping_keys(rich)


def test_jcs_reload_preserves_large_integral_valued_float_bytes():
    encoded = canonical_json_bytes({"physical_value": 10882245575313144.0})
    loaded = canonical_json_loads(encoded)
    assert isinstance(loaded["physical_value"], float)
    assert canonical_json_bytes(loaded) == encoded


def test_jcs_loader_rejects_duplicate_keys_at_any_depth():
    with pytest.raises(PackageError, match="duplicate JSON object key: value"):
        canonical_json_loads(b'{"outer":{"value":1,"value":2}}')


def test_reduced_adapter_preserves_every_namespaced_measurement_and_control_id(
    quick_study,
):
    rich = _rich_request_payload_from_mapping(to_primitive(quick_study))
    reduced = reduced_dpm_adapter(rich)
    expected = namespaced_requested_measurements(
        accepted_measurement_ids=rich["accepted_measurement_ids"],
        extension_measurement_ids=rich["confirmatory_extension_measurement_ids"],
        accepted_control_ids=rich["accepted_control_ids"],
        extension_control_ids=rich["confirmatory_extension_control_ids"],
    )
    assert reduced["requested_measurements"] == list(expected)
    assert len(reduced["requested_measurements"]) == len(
        set(reduced["requested_measurements"])
    )
    assert "four-state" in reduced["scientific_question"]
    assert "coefficient" not in reduced["scientific_question"]
    assert reduced["authoritative"] is False
    assert reduced["physical_build_state"] == "locked_not_authorized"


def test_candidate_and_request_packages_are_byte_deterministic_and_verify(
    quick_study, tmp_path
):
    candidate_a = tmp_path / "candidate-a.zip"
    candidate_b = tmp_path / "candidate-b.zip"
    request_a = tmp_path / "request-a.zip"
    request_b = tmp_path / "request-b.zip"
    candidate_first = write_candidate_package(quick_study, candidate_a)
    candidate_second = write_candidate_package(quick_study, candidate_b)
    request_first = write_measurement_request_package(quick_study, request_a)
    request_second = write_measurement_request_package(quick_study, request_b)
    assert candidate_a.read_bytes() == candidate_b.read_bytes()
    assert request_a.read_bytes() == request_b.read_bytes()
    assert candidate_first["sha256"] == candidate_second["sha256"]
    assert request_first["sha256"] == request_second["sha256"]
    assert verify_package(candidate_a)["status"] == "passed"
    assert verify_package(request_a)["status"] == "passed"


def test_request_build_and_verification_are_offline_from_external_dpm_root(
    quick_study, tmp_path, monkeypatch
):
    import mhd_saucer.hover_closure.packages as packages

    output = tmp_path / "offline-request.zip"
    output.write_bytes(packages.measurement_request_package_bytes(quick_study))
    monkeypatch.setattr(
        packages, "EXTERNAL_DPM_SCHEMA_PATH", tmp_path / "absent-dpm-schema.json"
    )
    assert packages.verify_package(output)["status"] == "passed"


def test_dense_scan_candidate_satisfies_decision_complete_schema():
    dense_study = run_bounded_study(
        StudyConfig(
            scale_keys=("mini_0p3m",),
            plasma_keys=("rf_assisted_seeded",),
            magnetic_keys=("ndfeb_halbach",),
            current_drive_keys=("direct_electrodes",),
            power_keys=("tethered_external",),
            scenario_ids=("nominal", "00000", "11111"),
            include_scaling_reference=False,
            dense_branch_scan=True,
            evaluation_cap=1000,
        )
    )
    from mhd_saucer.hover_closure.packages import candidate_package_bytes

    assert candidate_package_bytes(dense_study).startswith(b"PK")


def test_verifier_recomputes_candidate_semantic_identity(quick_study, tmp_path):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-tampered.zip"
    write_candidate_package(quick_study, source)
    tampered.write_bytes(
        _self_consistent_repackage(
            source,
            "candidate/hover_closure_candidate.json",
            lambda payload: payload.__setitem__("semantic_identity_sha256", "0" * 64),
        )
    )
    with pytest.raises(PackageError, match="semantic identity"):
        verify_package(tampered)


def test_verifier_rejects_self_consistent_source_provenance_tamper(
    quick_study, tmp_path
):
    source = tmp_path / "request.zip"
    tampered = tmp_path / "request-provenance-tampered.zip"
    write_measurement_request_package(quick_study, source)
    files = _base_files(source)
    provenance = canonical_json_loads(files["SOURCE_PROVENANCE.json"])
    provenance["declared_identities"]["prototype_accepted_zip_sha256"] = "0" * 64
    files["SOURCE_PROVENANCE.json"] = canonical_json_bytes(provenance)
    tampered.write_bytes(_package_bytes(files, "DIAGNOSTIC_MEASUREMENT_REQUEST"))
    with pytest.raises(PackageError, match="does not match trusted pins"):
        verify_package(tampered)


def test_verifier_binds_candidate_study_to_package_provenance(quick_study, tmp_path):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-study-provenance-tampered.zip"
    write_candidate_package(quick_study, source)
    files = _base_files(source)
    member = "candidate/hover_closure_candidate.json"
    payload = canonical_json_loads(files[member])
    payload["study"]["source_provenance"]["frontier_role"] = "tampered"
    payload["semantic_identity_sha256"] = semantic_sha256(payload["study"])
    files[member] = canonical_json_bytes(payload)
    tampered.write_bytes(_package_bytes(files, "HOVER_CLOSURE_CANDIDATE_PACKAGE"))
    with pytest.raises(PackageError, match="candidate study provenance"):
        verify_package(tampered)


@pytest.mark.parametrize(
    ("member_name", "mutate", "message"),
    [
        (
            "request/DPM_COMPATIBILITY.json",
            lambda payload: payload.__setitem__(
                "rich_request_identity_sha256", "0" * 64
            ),
            "not bound to the rich request",
        ),
        (
            "request/dpm_v0_1_0_handoff_draft.json",
            lambda payload: payload.__setitem__("request_id", "DIFFERENT-PARENT"),
            "request ID does not match",
        ),
    ],
)
def test_verifier_recomputes_rich_adapter_linkage(
    quick_study, tmp_path, member_name, mutate, message
):
    source = tmp_path / "request.zip"
    tampered = tmp_path / "request-tampered.zip"
    write_measurement_request_package(quick_study, source)
    tampered.write_bytes(_self_consistent_repackage(source, member_name, mutate))
    with pytest.raises(PackageError, match=message):
        verify_package(tampered)


def test_verifier_recomputes_reduced_identifier_union(quick_study, tmp_path):
    source = tmp_path / "request.zip"
    tampered = tmp_path / "request-missing-id.zip"
    write_measurement_request_package(quick_study, source)
    tampered.write_bytes(
        _self_consistent_repackage(
            source,
            "request/dpm_v0_1_0_handoff_draft.json",
            lambda payload: payload["requested_measurements"].pop(),
        )
    )
    with pytest.raises(PackageError, match="identifier union mismatch"):
        verify_package(tampered)


def test_verifier_recomputes_union_after_rich_identifier_tamper(quick_study, tmp_path):
    source = tmp_path / "request.zip"
    tampered = tmp_path / "request-rich-id.zip"
    write_measurement_request_package(quick_study, source)
    tampered.write_bytes(
        _repackage_request_with_linked_rich_mutation(
            source,
            lambda payload: payload["confirmatory_extension_control_ids"].append(
                "HC-CTRL-TAMPERED"
            ),
        )
    )
    with pytest.raises(PackageError, match="identifier union mismatch"):
        verify_package(tampered)


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("required_hover_force_N", "hover force identity mismatch"),
        ("required_hover_pressure_Pa", "hover pressure identity mismatch"),
        ("fixture_force_N", "fixture force identity mismatch"),
    ],
)
def test_verifier_recomputes_hover_target_and_fixture_identities(
    quick_study, tmp_path, field, message
):
    source = tmp_path / "request.zip"
    tampered = tmp_path / f"request-{field}.zip"
    write_measurement_request_package(quick_study, source)
    tampered.write_bytes(
        _repackage_request_with_linked_rich_mutation(
            source,
            lambda payload: payload["candidate_hover_target"].__setitem__(
                field, payload["candidate_hover_target"][field] + 1.0
            ),
        )
    )
    with pytest.raises(PackageError, match=message):
        verify_package(tampered)


def test_verifier_recomputes_each_hover_fixture_area_mapping(quick_study, tmp_path):
    source = tmp_path / "request.zip"
    tampered = tmp_path / "request-fixture-map.zip"
    write_measurement_request_package(quick_study, source)
    tampered.write_bytes(
        _repackage_request_with_linked_rich_mutation(
            source,
            lambda payload: payload["candidate_hover_target"][
                "fixture_force_mapping_N"
            ].__setitem__(
                "area_0p10_m2",
                payload["candidate_hover_target"]["fixture_force_mapping_N"][
                    "area_0p10_m2"
                ]
                + 1.0,
            ),
        )
    )
    with pytest.raises(PackageError, match="fixture force mapping identity mismatch"):
        verify_package(tampered)


def test_verifier_rejects_duplicate_json_keys_inside_package(quick_study, tmp_path):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-duplicate-key.zip"
    write_candidate_package(quick_study, source)
    files = _base_files(source)
    member = "candidate/hover_closure_candidate.json"
    files[member] = files[member].replace(
        b'"study":{', b'"study":{"bounded_outcome":"tampered",', 1
    )
    tampered.write_bytes(_package_bytes(files, "HOVER_CLOSURE_CANDIDATE_PACKAGE"))
    with pytest.raises(
        PackageError, match="duplicate JSON object key: bounded_outcome"
    ):
        verify_package(tampered)


@pytest.mark.parametrize(
    "unsafe_path",
    [
        "../escape.json",
        "/absolute.json",
        "C:/drive.json",
        "a//b.json",
        "a/./b.json",
        "a\\b.json",
    ],
)
def test_verifier_rejects_unsafe_zip_paths(quick_study, tmp_path, unsafe_path):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-unsafe.zip"
    write_candidate_package(quick_study, source)
    tampered.write_bytes(_rewrite_zip(source, extra_entries=((unsafe_path, b"{}"),)))
    with pytest.raises(
        PackageError, match="package path|drive-qualified|manifest inventory mismatch"
    ):
        verify_package(tampered)


@pytest.mark.parametrize(
    "colliding_paths",
    [
        (("EXTRA.json", b"{}"), ("extra.json", b"{}")),
        (("caf\u00e9.json", b"{}"), ("cafe\u0301.json", b"{}")),
    ],
)
def test_verifier_rejects_case_or_unicode_colliding_paths(
    quick_study, tmp_path, colliding_paths
):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-collision.zip"
    write_candidate_package(quick_study, source)
    tampered.write_bytes(_rewrite_zip(source, extra_entries=colliding_paths))
    with pytest.raises(PackageError, match="case/Unicode-colliding"):
        verify_package(tampered)


def test_verifier_rejects_unexpected_but_safe_member(quick_study, tmp_path):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-extra.zip"
    write_candidate_package(quick_study, source)
    files = _base_files(source)
    files["unexpected/extra.json"] = b"{}"
    tampered.write_bytes(_package_bytes(files, "HOVER_CLOSURE_CANDIDATE_PACKAGE"))
    with pytest.raises(PackageError, match="member set is not exact"):
        verify_package(tampered)


@pytest.mark.parametrize(
    ("timestamp", "compression", "external_attr", "message"),
    [
        ((1981, 1, 1, 0, 0, 0), ZIP_DEFLATED, 0o100644 << 16, "timestamp"),
        ((1980, 1, 1, 0, 0, 0), ZIP_STORED, 0o100644 << 16, "compression"),
        ((1980, 1, 1, 0, 0, 0), ZIP_DEFLATED, 0o100600 << 16, "permissions/type"),
    ],
)
def test_verifier_rejects_nondeterministic_zip_metadata(
    quick_study, tmp_path, timestamp, compression, external_attr, message
):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-metadata.zip"
    write_candidate_package(quick_study, source)
    tampered.write_bytes(
        _rewrite_zip(
            source,
            timestamp=timestamp,
            compression=compression,
            external_attr=external_attr,
        )
    )
    with pytest.raises(PackageError, match=message):
        verify_package(tampered)


def test_verifier_rejects_duplicate_manifest_rows(quick_study, tmp_path):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-duplicate-manifest.zip"
    write_candidate_package(quick_study, source)
    with ZipFile(source) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    manifest = canonical_json_loads(files["MANIFEST.json"])
    manifest["files"].append(dict(manifest["files"][0]))
    files["MANIFEST.json"] = canonical_json_bytes(manifest)
    files["CHECKSUMS_SHA256.csv"] = _checksums(
        {name: data for name, data in files.items() if name != "CHECKSUMS_SHA256.csv"}
    )
    tampered.write_bytes(_zip_bytes(files))
    with pytest.raises(PackageError, match="duplicate package manifest rows"):
        verify_package(tampered)


def test_verifier_rejects_duplicate_checksum_rows(quick_study, tmp_path):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-duplicate-checksum.zip"
    write_candidate_package(quick_study, source)
    with ZipFile(source) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    ledger_lines = files["CHECKSUMS_SHA256.csv"].decode("utf-8").splitlines()
    files["CHECKSUMS_SHA256.csv"] = (
        "\n".join((*ledger_lines, ledger_lines[1])) + "\n"
    ).encode()
    tampered.write_bytes(_zip_bytes(files))
    with pytest.raises(PackageError, match="duplicate package checksum rows"):
        verify_package(tampered)


def test_verifier_rejects_embedded_schema_substitution(quick_study, tmp_path):
    source = tmp_path / "candidate.zip"
    tampered = tmp_path / "candidate-schema.zip"
    write_candidate_package(quick_study, source)
    files = _base_files(source)
    files["schemas/hover_closure_candidate.schema.json"] = canonical_json_bytes(
        {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object"}
    )
    tampered.write_bytes(_package_bytes(files, "HOVER_CLOSURE_CANDIDATE_PACKAGE"))
    with pytest.raises(PackageError, match="embedded schema identity mismatch"):
        verify_package(tampered)


def test_request_package_contains_no_downstream_join_and_adapter_points_to_rich_parent(
    quick_study, tmp_path
):
    output = tmp_path / "request.zip"
    write_measurement_request_package(quick_study, output)
    with ZipFile(output) as archive:
        names = set(archive.namelist())
        assert not any("candidate_measured_evidence_join" in name for name in names)
        rich = json.loads(archive.read("request/diagnostic_measurement_request.json"))
        reduced = json.loads(archive.read("request/dpm_v0_1_0_handoff_draft.json"))
        compatibility = json.loads(archive.read("request/DPM_COMPATIBILITY.json"))
        dpm_schema = archive.read("schemas/dpm_v0_1_0_handoff_draft.schema.json")
    assert rich["request_id"] in reduced["scientific_question"]
    assert compatibility["rich_request_identity_sha256"] == semantic_sha256(rich)
    assert (
        compatibility["b002_status"] == "resolved_by_authoritative_companion_contract"
    )
    assert compatibility["b002_join_record_emitted"] is False
    assert compatibility["downstream_validator_invoked"] is False
    assert (
        hashlib.sha256(dpm_schema).hexdigest()
        == "81d0daf479d6709724a9dc1211128e203c53555a0110e11abaf827c5409ca194"
    )
    assert (
        compatibility["exported_schema_member_sha256"]
        == hashlib.sha256(dpm_schema).hexdigest()
    )
    assert module_invokes_downstream_validator() is False


def test_typed_request_keeps_schema_analysis_and_seedless_randomization_policy(
    quick_study,
):
    typed = to_primitive(build_diagnostic_request(quick_study))
    assert typed["schema_version"] == "1.0.0"
    assert (
        typed["repeat_count_policy"] == "derived_from_measured_pilot_variance_not_fixed"
    )
    assert (
        typed["block_analysis"]["analysis_unit"]
        == "complete_randomized_four_state_block"
    )
    one = _rich_request_payload_from_mapping(
        to_primitive(quick_study), superblock_count=1
    )
    two = _rich_request_payload_from_mapping(
        to_primitive(quick_study), superblock_count=2
    )
    assert one["request_id"] != two["request_id"]
    assert one["randomization_policy"]["requested_superblock_count"] == 1
    assert two["randomization_policy"]["requested_superblock_count"] == 2
    assert one["confirmatory_estimator"] == two["confirmatory_estimator"]
    assert "schedule_identity_sha256" not in one["confirmatory_estimator"]
