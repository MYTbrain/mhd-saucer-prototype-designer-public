"""Pinned read-only provenance and identity-only B-002 verification."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


PROTOTYPE_ROOT = Path(__file__).resolve().parents[2]
MHD_ROOT = PROTOTYPE_ROOT.parent
DPM_ROOT = Path(r"C:\Users\jarod\Documents\mhd-diagnostic-program-manager")
B002_ROOT = (
    MHD_ROOT / "contracts/repository_analyzer/candidate_measured_evidence_join/v1.0.0"
)
B002_RELEASE_ZIP = (
    MHD_ROOT
    / "exports/contracts/REPOSITORY_ANALYZER_CANDIDATE_MEASURED_EVIDENCE_JOIN_V1_0_0.zip"
)
B002_GLOBAL_REGISTRY = MHD_ROOT / "contracts/repository_analyzer/CONTRACT_REGISTRY.json"


FILE_PINS = {
    "prototype_accepted_registry": (
        PROTOTYPE_ROOT / "mhd_saucer/data/authoritative/accepted_package.json",
        "9857249306d9648189e0899903e85bd15d31059071b44c7ac7074c87d7c8005c",
    ),
    "prototype_accepted_zip": (
        PROTOTYPE_ROOT
        / "mhd_saucer/data/authoritative/MHD_TO_PROTOTYPE_INTEGRATION_candidate_20260711_014826__sha256_b9b18351d8612ab154523a3781ea37c77c9fea64632d28f9cae6dcb42fc3fa1c.zip",
        "b9b18351d8612ab154523a3781ea37c77c9fea64632d28f9cae6dcb42fc3fa1c",
    ),
    "scientific_state": (
        MHD_ROOT / "data/decision/stage1_scientific_state.json",
        "2a3b1403d35332d63ce1b106b0201968387ec078664e14303f1cf4ab1e906b6e",
    ),
    "frontier_pointer": (
        MHD_ROOT / "data/frontier/accepted/current.json",
        "9071e315a41d140ecdfea8387d8f0208d14cca44db9d0db0818d0e83850aa601",
    ),
    "frontier_manifest": (
        MHD_ROOT / "data/frontier/accepted/frontier_acceptance_manifest.json",
        "8feb8bd5a6559f0754635889437a3e059a4e51e1c017f6f904c27af6f34a7047",
    ),
    "frontier_variable_models": (
        MHD_ROOT / "data/frontier/accepted/frontier_variable_models.csv",
        "98bcfda3ce8d3573bbd241161be37dc902be383b5de137c0543cfb37d0ef0906",
    ),
    "frontier_mechanism_cards": (
        MHD_ROOT / "data/frontier/accepted/frontier_mechanism_cards.csv",
        "31059bea07be9d76d8017322f14a08707f62a59761eadec4b40542566d9161e2",
    ),
    "frontier_value_of_information": (
        MHD_ROOT / "data/frontier/accepted/frontier_value_of_information.csv",
        "19bab6d67923f7e62df8f03dd256a719da3f447c0f645c509b73bfba94e8dd57",
    ),
    "frontier_transfer_experiments": (
        MHD_ROOT / "data/frontier/accepted/frontier_transfer_experiments.csv",
        "374426337f6359932aed3c9c7e8f240bb722e1efed3cadf576146b9acf185b8b",
    ),
    "dpm_measurement_request_draft": (
        DPM_ROOT / "fixtures/handoff_draft/measurement_request.schema.json",
        "81d0daf479d6709724a9dc1211128e203c53555a0110e11abaf827c5409ca194",
    ),
    "dpm_entity_implementation": (
        DPM_ROOT / "src/mhd_dpm/domain/entities.py",
        "fc1ec0a14fe0f39aba36dfbac6450d5fe25a1faf2deba38340ea9f7c4dd39e92",
    ),
    "dpm_schema_registry": (
        DPM_ROOT / "src/mhd_dpm/contracts/schema_registry.py",
        "60725ec81532bf82e99f6f4fbf2f40b6c88cf269aa31351fdac9ead400c120eb",
    ),
    "b002_release_zip": (
        B002_RELEASE_ZIP,
        "565cf7350c4850d45fe1d71d99c24f7c0b2b06b3daa037b6d9a6a685ce8fc795",
    ),
    "b002_schema": (
        B002_ROOT / "schema/candidate_measured_evidence_join.schema.json",
        "8fc66b3371d1d8653f58650127ca56d53d2ad9488439c4173b1ad0b37106054e",
    ),
    "b002_receipt_schema": (
        B002_ROOT / "schema/candidate_measured_evidence_join_receipt.schema.json",
        "7abcb1c91662865e02f80478fc3c3614c3e317baebe6a5874b29370efac25ab8",
    ),
    "b002_validator_core": (
        B002_ROOT / "validator/candidate_measured_evidence_join_contract.py",
        "0cdae0ec4e6a973e4d4f9a25276471fbf909e2b71f306a2c6405ae129602aca4",
    ),
    "b002_validator_entrypoint": (
        B002_ROOT / "validator/validate_candidate_measured_evidence_join.py",
        "09870023327341a44d6839d73caf33904363cfeca4da8b2f11da4f3871700d0f",
    ),
    "b002_registry_entry": (
        B002_ROOT / "registry_entry.json",
        "b77cb00e41a2c2c8f04700261f6e90a5ff7ba5011d62c3d8cd4bfc6f3cd3a0c5",
    ),
    "b002_global_registry": (
        B002_GLOBAL_REGISTRY,
        "d494f5519937e4ddd1a31521855f7e934e5873a62197c03a165f63debe48f84a",
    ),
    "b002_hash_scopes_doc": (
        B002_ROOT / "HASH_SCOPES.md",
        "63a1e7803d9b7bb6350920c09c5fd097957b1bffa1424cba5fafffefb3a291d6",
    ),
    "b002_hash_scope_registry": (
        B002_ROOT / "hash_scope_registry.json",
        "77476fa5c27357be512ad7edcf57ebd78df7f715d6803ab089a16c0e7766faf2",
    ),
    "b002_fixture_index": (
        B002_ROOT / "fixture_index.json",
        "84afcfebd40a98418f026ad30fb9d2d16144ed8a7adafea030a9ee85e3050699",
    ),
    "b002_manifest": (
        B002_ROOT / "MANIFEST.json",
        "685ffaeca363ad6d381e74cdc7f307886bd51d1788d1c4d0340577c88b31f024",
    ),
    "b002_checksums": (
        B002_ROOT / "CHECKSUMS_SHA256.csv",
        "68dc7610bec627058e9c14a7ad01dc135c1f46f89a5cdf4b573f631bdde69964",
    ),
    "b002_compatibility_report": (
        B002_ROOT / "compatibility_report.json",
        "25f4088a8c90e8ae6d52d78adeb05f751cdc6b6b4e134f75457faf9948cc1d66",
    ),
    "b002_integration_note": (
        B002_ROOT / "INTEGRATION_NOTE_DPM_V0_1_1.md",
        "5229bb5f9d145eb06980ab88d54565ee8ee5ca648a2315ccf43932058ffb90e0",
    ),
    "b002_readme": (
        B002_ROOT / "README.md",
        "84fd343ece56288e7cde914709199e4d561750ab2ffdbaff1c8cb5717ab196e8",
    ),
}


DECLARED_IDENTITIES = {
    "prototype_accepted_zip_sha256": "b9b18351d8612ab154523a3781ea37c77c9fea64632d28f9cae6dcb42fc3fa1c",
    "prototype_scientific_state_sha256": "2a3b1403d35332d63ce1b106b0201968387ec078664e14303f1cf4ab1e906b6e",
    "prototype_canonical_payload_sha256": "fc2e2bea80a868269986402f6563488c9392e1d509997607de20c446ab4ec194",
    "prototype_golden_cases_sha256": "af4745b60dcfa025a9833e3b016795b06016fb300519f60339e4dc7fddc142f8",
    "scientific_model_version": "3.0.0",
    "scientific_schema_version": "3.0.0",
    "decision_policy_version": "3.0.0",
    "frontier_version": "FAV-FCB10A825F85ED0F2C68",
    "dpm_head": "068671a02431cab5dfd6ab9ebb003740059beab5",
    "dpm_tag": "v0.1.0",
    "dpm_version": "0.1.0",
    "dpm_entity_implementation_sha256": "fc1ec0a14fe0f39aba36dfbac6450d5fe25a1faf2deba38340ea9f7c4dd39e92",
    "dpm_schema_registry_sha256": "60725ec81532bf82e99f6f4fbf2f40b6c88cf269aa31351fdac9ead400c120eb",
    "b002_registry_semantic_identity": "d1a3902cee8bcd6367663506c5917ab337e7bfa87de3aa0a1fbcd9f86888d007",
}


@dataclass(frozen=True)
class ProvenanceVerification:
    matched_file_count: int
    b002_manifest_entry_count: int
    b002_checksum_row_count: int
    b002_zip_entry_count: int
    semantic_fixtures_executed: bool
    accepted_package_validated: bool
    dpm_head: str
    dpm_tag_verified: bool


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_provenance_snapshot() -> dict[str, object]:
    return {
        "declared_identities": dict(DECLARED_IDENTITIES),
        "file_pins": {
            key: {"path": str(path), "sha256": expected}
            for key, (path, expected) in FILE_PINS.items()
        },
        "scientific_state_changed": False,
        "frontier_role": "context_only_not_used_in_calculation",
        "frontier_used_in_solver": False,
        "frontier_used_to_set_interval": False,
        "b002_status": "resolved_by_authoritative_companion_contract",
        "b002_direction": "DPM result -> Repository Analyzer adjudication",
        "b002_implemented_in_prototype": False,
        "b002_semantic_fixtures_executed": False,
        "production_outcome": "real_diagnostic_data_required",
        "physical_build_state": "locked_not_authorized",
        "physical_build_authorized": False,
    }


def verify_pinned_provenance(
    *, verify_b002_inventory: bool = True
) -> ProvenanceVerification:
    for key, (path, expected) in FILE_PINS.items():
        if not path.is_file():
            raise RuntimeError(f"missing pinned provenance file: {key}: {path}")
        actual = _sha256(path)
        if actual != expected:
            raise RuntimeError(
                f"pinned provenance mismatch for {key}: expected={expected} actual={actual}"
            )
    from ..authoritative_package import load_authoritative_package

    package = load_authoritative_package()
    if (
        package.validation.package_sha256
        != DECLARED_IDENTITIES["prototype_accepted_zip_sha256"]
        or package.validation.scientific_model_version != "3.0.0"
        or package.validation.scientific_schema_version != "3.0.0"
        or package.validation.decision_policy_version != "3.0.0"
    ):
        raise RuntimeError("accepted Prototype package identity/version mismatch")
    dpm_head = subprocess.run(
        ["git", "-C", str(DPM_ROOT), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    dpm_tags = subprocess.run(
        ["git", "-C", str(DPM_ROOT), "tag", "--points-at", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    if (
        dpm_head != DECLARED_IDENTITIES["dpm_head"]
        or DECLARED_IDENTITIES["dpm_tag"] not in dpm_tags
    ):
        raise RuntimeError("pinned DPM HEAD/tag identity mismatch")
    if not verify_b002_inventory:
        return ProvenanceVerification(
            len(FILE_PINS), 0, 0, 0, False, True, dpm_head, True
        )

    manifest = json.loads((B002_ROOT / "MANIFEST.json").read_text(encoding="utf-8"))
    manifest_rows = manifest.get("files", [])
    ledger_rows = tuple(
        csv.DictReader(
            (B002_ROOT / "CHECKSUMS_SHA256.csv")
            .read_text(encoding="utf-8")
            .splitlines()
        )
    )
    manifest_paths = [row["path"] for row in manifest_rows]
    ledger_paths = [row["path"] for row in ledger_rows]
    if len(manifest_paths) != len(set(manifest_paths)) or len(ledger_paths) != len(
        set(ledger_paths)
    ):
        raise RuntimeError("B-002 manifest/checksum inventory contains duplicate paths")
    disk_paths = {
        path.relative_to(B002_ROOT).as_posix()
        for path in B002_ROOT.rglob("*")
        if path.is_file()
    }
    if set(manifest_paths) != disk_paths - {"MANIFEST.json", "CHECKSUMS_SHA256.csv"}:
        raise RuntimeError(
            "B-002 manifest inventory is incoherent with the contract root"
        )
    if set(ledger_paths) != disk_paths - {"CHECKSUMS_SHA256.csv"}:
        raise RuntimeError(
            "B-002 checksum inventory is incoherent with the contract root"
        )
    for row in ledger_rows:
        path = B002_ROOT / PurePosixPath(row["path"])
        if (
            not path.is_file()
            or path.stat().st_size != int(row["size_bytes"])
            or _sha256(path) != row["sha256"]
        ):
            raise RuntimeError(f"B-002 checksum ledger mismatch: {row['path']}")
    for row in manifest_rows:
        path = B002_ROOT / PurePosixPath(row["path"])
        if (
            not path.is_file()
            or path.stat().st_size != int(row["size_bytes"])
            or _sha256(path) != row["sha256"]
        ):
            raise RuntimeError(f"B-002 manifest mismatch: {row['path']}")

    with ZipFile(B002_RELEASE_ZIP) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("B-002 release ZIP CRC mismatch")
        names = [item.filename for item in archive.infolist() if not item.is_dir()]
        if len(names) != len(set(names)):
            raise RuntimeError("B-002 release ZIP contains duplicate paths")
        if set(names) != disk_paths | {"CONTRACT_REGISTRY.json"}:
            raise RuntimeError("B-002 release ZIP inventory is incoherent")
        for name in names:
            disk_path = (
                B002_GLOBAL_REGISTRY
                if name == "CONTRACT_REGISTRY.json"
                else B002_ROOT / PurePosixPath(name)
            )
            if not disk_path.is_file():
                raise RuntimeError(
                    f"B-002 release ZIP contains an unexpected path: {name}"
                )
            data = archive.read(name)
            if len(data) != disk_path.stat().st_size or hashlib.sha256(
                data
            ).hexdigest() != _sha256(disk_path):
                raise RuntimeError(f"B-002 release ZIP member mismatch: {name}")
    return ProvenanceVerification(
        matched_file_count=len(FILE_PINS),
        b002_manifest_entry_count=len(manifest_rows),
        b002_checksum_row_count=len(ledger_rows),
        b002_zip_entry_count=len(names),
        semantic_fixtures_executed=False,
        accepted_package_validated=True,
        dpm_head=dpm_head,
        dpm_tag_verified=True,
    )


def module_invokes_downstream_validator() -> bool:
    """Static acceptance check; never import or execute the downstream validator."""

    package_root = Path(__file__).resolve().parent
    forbidden = (
        "validate_candidate_measured_evidence_join",
        "candidate_measured_evidence_join_contract",
    )
    for path in package_root.glob("*.py"):
        if path.name == "provenance.py":
            continue
        text = path.read_text(encoding="utf-8")
        if any(token in text for token in forbidden):
            return True
    return False
