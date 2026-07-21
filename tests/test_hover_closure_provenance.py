import hashlib

import pytest

from mhd_saucer.hover_closure.packages import (
    BUNDLED_DPM_SCHEMA_PATH,
    EXPECTED_DPM_SCHEMA_SHA256,
)
from mhd_saucer.hover_closure.provenance import (
    DECLARED_IDENTITIES,
    FILE_PINS,
    module_invokes_downstream_validator,
    source_provenance_snapshot,
    verify_pinned_provenance,
)


def test_standalone_checkout_bundled_provenance_bytes_are_exact():
    for key in ("prototype_accepted_registry", "prototype_accepted_zip"):
        path, expected = FILE_PINS[key]
        assert path.is_file(), f"missing bundled provenance file: {key}: {path}"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected

    assert BUNDLED_DPM_SCHEMA_PATH.is_file()
    assert (
        hashlib.sha256(BUNDLED_DPM_SCHEMA_PATH.read_bytes()).hexdigest()
        == EXPECTED_DPM_SCHEMA_SHA256
    )


def test_all_pinned_inputs_and_b002_inventory_verify_without_semantic_fixtures():
    external_missing = [
        f"{key}: {path}"
        for key, (path, _) in FILE_PINS.items()
        if key not in {"prototype_accepted_registry", "prototype_accepted_zip"}
        and not path.is_file()
    ]
    if external_missing:
        pytest.skip(
            "external MHD/DPM/B-002 provenance roots are unavailable in this "
            f"standalone checkout ({len(external_missing)} missing targets)"
        )
    result = verify_pinned_provenance()
    assert result.matched_file_count == len(FILE_PINS) == 27
    assert result.accepted_package_validated is True
    assert result.dpm_head == "068671a02431cab5dfd6ab9ebb003740059beab5"
    assert result.dpm_tag_verified is True
    assert result.b002_manifest_entry_count == 404
    assert result.b002_checksum_row_count == 405
    assert result.b002_zip_entry_count == 407
    assert result.semantic_fixtures_executed is False


def test_b002_is_provenance_only_and_downstream_validator_is_absent():
    snapshot = source_provenance_snapshot()
    assert snapshot["b002_status"] == "resolved_by_authoritative_companion_contract"
    assert snapshot["b002_implemented_in_prototype"] is False
    assert snapshot["b002_semantic_fixtures_executed"] is False
    assert snapshot["physical_build_authorized"] is False
    assert module_invokes_downstream_validator() is False
    assert DECLARED_IDENTITIES["b002_registry_semantic_identity"] == (
        "d1a3902cee8bcd6367663506c5917ab337e7bfa87de3aa0a1fbcd9f86888d007"
    )
