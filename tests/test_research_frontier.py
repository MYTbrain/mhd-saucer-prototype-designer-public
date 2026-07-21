from __future__ import annotations

import csv
import hashlib
import json
import shutil
from datetime import UTC, datetime

import pytest

from mhd_saucer.authoritative_package import configured_package_source
from mhd_saucer.research_frontier import (
    DEFAULT_RESEARCH_ROOT,
    GAP_CONSUMED_FIELDS,
    INGREDIENTS,
    ResearchBundleError,
    TECHNOLOGY_CONSUMED_FIELDS,
    _bundle_content_sha256,
    _inferred_delta_year,
    load_research_frontier,
)
from scripts.build_research_bundle import SOURCE_FILES, build_bundle


def _rehash_bundle_file(root, name: str) -> None:
    manifest_path = root / "research_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if name.endswith(".csv"):
        with (root / name).open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            manifest["files"][name]["columns"] = next(reader)
            manifest["files"][name]["rows"] = sum(1 for _ in reader)
    manifest["files"][name]["sha256"] = hashlib.sha256(
        (root / name).read_bytes()
    ).hexdigest()
    manifest["bundle_content_sha256"] = _bundle_content_sha256(manifest)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _drop_csv_column(path, column: str) -> None:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = [name for name in (reader.fieldnames or []) if name != column]
        rows = list(reader)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def test_research_frontier_validates_expected_v10_counts_and_authority():
    snapshot = load_research_frontier()
    summary = snapshot.summary

    assert summary.resource_count == 1592
    assert summary.dated_count == 1142
    assert summary.undated_count == 450
    assert summary.high_project_impact_count == 67
    assert (summary.min_year, summary.max_year) == (1902, 2026)
    assert summary.frontier_technology_count == 126
    assert summary.historical_technology_count == 404
    assert summary.cumulative_gap_count == 205
    assert summary.frontier_gap_count == 80
    assert summary.required_resolution_gap_count == 187
    assert summary.delta_row_count == 572
    assert summary.delta_unique_source_count == 482
    assert summary.legacy_row_count == 50
    assert summary.opportunity_branch_count == 12
    assert snapshot.manifest["authority"]["calculation_authority"] is False
    assert snapshot.manifest["authority"]["credited_MHD_force_N"] == 0.0
    assert snapshot.manifest["impact_semantics"]["high_project_impact_threshold"] == 60
    assert len(snapshot.manifest["bundle_content_sha256"]) == 64


def test_frontier_membership_uses_compact_ids_and_richer_history_rows():
    snapshot = load_research_frontier()

    assert snapshot.technology_frontier_ids <= frozenset(
        snapshot.technology_history["technology_id"]
    )
    assert int(snapshot.technology_history["frontier_membership"].sum()) == 126
    assert (snapshot.technology_history["solver_credit_state"] == "DISPLAY_ONLY").all()

    revised = snapshot.technology_history.set_index("technology_id")
    assert revised.loc["I06-PM-AMTC12", "installed_volume"].startswith("2.67281e-3 m3")
    assert (
        "official Nature full text" in revised.loc["I06-TF-BA122283", "source_locator"]
    )
    assert "NASA NTRS 20240015505" in revised.loc["I10-NASA-TMS", "source_locator"]


def test_consumed_technology_and_gap_schema_inventory_is_complete():
    assert TECHNOLOGY_CONSUMED_FIELDS == {
        "canonical_source_ids",
        "complete_mass",
        "continuous_duration",
        "demonstrated_central",
        "demonstrated_lower",
        "demonstrated_upper",
        "evidence_tier",
        "exact_material_device_or_chemistry",
        "ingredient_id",
        "missing_fields",
        "operating_state",
        "rankability",
        "technology_family",
        "technology_id",
        "units",
        "wall_power_or_energy",
    }
    assert GAP_CONSUMED_FIELDS == {
        "appropriate_resolution_type",
        "current_bound",
        "exact_missing_property",
        "exact_search_target_or_measurement",
        "gap_id",
        "ingredient_id",
        "possible_decision_change",
        "stop_condition",
        "technology_family",
        "why_existing_evidence_is_insufficient",
    }


@pytest.mark.parametrize(
    ("filename", "column"),
    [
        ("ingredient_atlas_frontier.csv", "exact_material_device_or_chemistry"),
        ("ingredient_atlas_history.csv", "wall_power_or_energy"),
        ("exact_research_gaps_frontier.csv", "current_bound"),
        ("exact_research_gaps_all.csv", "exact_search_target_or_measurement"),
    ],
)
def test_consumed_technology_and_gap_columns_are_required(tmp_path, filename, column):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    path = copied / filename
    _drop_csv_column(path, column)
    _rehash_bundle_file(copied, filename)

    with pytest.raises(ResearchBundleError, match=column):
        load_research_frontier(copied)


def test_resource_impact_is_project_specific_and_ingredient_mapping_is_explicit():
    snapshot = load_research_frontier()
    resources = snapshot.resources

    assert resources["journal_impact_factor"].isna().all()
    assert resources["project_impact_score"].between(0, 100).all()
    assert set(resources["ingredient_mapping_basis"]) <= {
        "direct_atlas_or_delta",
        "direct_delta",
        "keyword_inferred",
    }
    assert set(resources["primary_ingredient_id"]) == set(INGREDIENTS)
    assert resources["impact_reason"].str.len().gt(0).all()
    assert (
        resources["url"]
        .map(lambda value: not value or value.startswith(("http://", "https://")))
        .all()
    )

    ingredient_summary = snapshot.ingredient_summary()
    assert int(ingredient_summary["primary_source_count"].sum()) == 1592
    assert int(ingredient_summary["source_count"].sum()) > 1592
    assert int(ingredient_summary["required_gap_count"].sum()) == 187
    assert int(ingredient_summary["frontier_technology_count"].sum()) == 126


def test_research_hash_tampering_fails_only_the_research_loader(tmp_path):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    source_path = copied / "source_delta.csv"
    source_path.write_bytes(source_path.read_bytes() + b"\n")

    configured_before = configured_package_source()
    with pytest.raises(ResearchBundleError, match="hash mismatch"):
        load_research_frontier(copied)
    configured_after = configured_package_source()

    assert configured_before.package_path == configured_after.package_path
    assert configured_before.expected_sha256 == configured_after.expected_sha256
    assert configured_before.source_mode == configured_after.source_mode


def test_unsafe_research_authority_is_rejected(tmp_path):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    manifest_path = copied / "research_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["authority"]["calculation_authority"] = True
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ResearchBundleError, match="Unsafe research authority"):
        load_research_frontier(copied)


def test_resource_filters_keep_undated_sources_separate():
    snapshot = load_research_frontier()
    i06 = snapshot.resources_for(
        ["I06"],
        ingredient_assignment="all_linked",
        evidence_statuses=["Parameter-setting"],
        minimum_project_impact=60,
        year_range=(2000, 2026),
        include_undated=False,
    )

    assert not i06.empty
    assert i06["year"].notna().all()
    assert i06["ingredient_ids"].map(lambda value: "I06" in value.split(";")).all()
    assert (i06["evidence_status"] == "Parameter-setting").all()
    assert (i06["project_impact_score"] >= 60).all()
    assert i06["year"].between(2000, 2026).all()

    primary_i06 = snapshot.resources_for(
        ["I06"],
        ingredient_assignment="primary",
        evidence_statuses=["Parameter-setting"],
        minimum_project_impact=60,
        year_range=(2000, 2026),
        include_undated=False,
    )
    assert (primary_i06["primary_ingredient_id"] == "I06").all()
    assert set(primary_i06["resource_id"]) <= set(i06["resource_id"])


def test_linked_resource_filter_includes_cross_cutting_nonprimary_sources():
    snapshot = load_research_frontier()

    linked_i12 = snapshot.resources_for(["I12"])
    primary_i12 = snapshot.resources_for(["I12"], ingredient_assignment="primary")

    assert len(linked_i12) > len(primary_i12)
    assert set(primary_i12["resource_id"]) < set(linked_i12["resource_id"])
    assert (
        linked_i12["ingredient_ids"].map(lambda value: "I12" in value.split(";")).all()
    )


def test_empty_resource_filter_selections_return_no_rows():
    snapshot = load_research_frontier()

    assert snapshot.resources_for([]).empty
    assert snapshot.resources_for(evidence_statuses=[]).empty


def test_delta_identities_are_tokenized_reconciled_and_distinct():
    snapshot = load_research_frontier()
    resources = snapshot.resources.set_index("resource_id")

    assert snapshot.resources["resource_id"].is_unique
    assert not snapshot.resources["resource_id"].str.contains(";", regex=False).any()
    assert (
        not snapshot.resources["resource_id"]
        .str.startswith(("AMB-", "MODEL-", "QREC-"))
        .any()
    )
    assert (
        not snapshot.resources["delta_ids"]
        .str.contains("I07-SD-007|I08-SD-008|I07-V4-SD-002", regex=True)
        .any()
    )

    nasa = resources.loc["ASRC-8F11A8F7B384DCA51B9E"]
    assert set(nasa["delta_ids"].split(";")) == {"I01-SD-001", "I08-SD-002"}
    assert nasa["parameter_setting"]
    assert resources.loc["ASRC-A95503232B07653598E3", "delta_linked"]

    nist_prefix = "URL:https://physics.nist.gov/cgi-bin/Ionization/table.pl?ionization="
    assert f"{nist_prefix}O2" in resources.index
    assert f"{nist_prefix}N2" in resources.index
    assert "DOI:10.1109/ECCE44975.2020.9235903" in resources.index
    assert "URL:https://www.osti.gov/biblio/2229095" not in resources.index


def test_local_full_text_points_are_explained():
    snapshot = load_research_frontier()
    scored = snapshot.resources[snapshot.resources["impact_local_text_points"] > 0]

    assert not scored.empty
    assert scored["impact_reason"].str.contains("locally verified full text").all()


def test_manifest_content_identity_ignores_generation_time_but_detects_tampering(
    tmp_path,
):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    manifest_path = copied / "research_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    original_identity = manifest["bundle_content_sha256"]
    manifest["generated_at"] = "2099-01-01T00:00:00+00:00"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    assert load_research_frontier(copied).manifest["bundle_content_sha256"] == (
        original_identity
    )

    manifest["impact_semantics"]["warning"] = "tampered"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ResearchBundleError, match="content identity mismatch"):
        load_research_frontier(copied)


def test_manifest_rejects_invalid_high_impact_threshold(tmp_path):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    manifest_path = copied / "research_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["impact_semantics"]["high_project_impact_threshold"] = "60"
    manifest["bundle_content_sha256"] = _bundle_content_sha256(manifest)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ResearchBundleError, match="high-impact threshold"):
        load_research_frontier(copied)


def test_manifest_missing_required_payload_key_is_a_bundle_error(tmp_path):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    manifest_path = copied / "research_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    del manifest["bundle_id"]
    manifest["bundle_content_sha256"] = _bundle_content_sha256(manifest)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ResearchBundleError, match="missing required keys.*bundle_id"):
        load_research_frontier(copied)


def test_manifest_missing_required_file_declaration_is_a_bundle_error(tmp_path):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    manifest_path = copied / "research_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    del manifest["files"]["ingredient_atlas_history.csv"]
    manifest["bundle_content_sha256"] = _bundle_content_sha256(manifest)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(
        ResearchBundleError,
        match="missing required file declarations.*ingredient_atlas_history",
    ):
        load_research_frontier(copied)


def test_opportunity_schema_rejects_invalid_consumed_numeric_field(tmp_path):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    path = copied / "research_opportunity_portfolio.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)
    rows[0]["normalized_score"] = "not-a-number"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    _rehash_bundle_file(copied, path.name)

    with pytest.raises(ResearchBundleError, match="normalized_score"):
        load_research_frontier(copied)


def test_legacy_crosswalk_rejects_credit_like_disposition(tmp_path):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    path = copied / "legacy_source_crosswalk.csv"
    text = path.read_text(encoding="utf-8-sig")
    text = text.replace("FULLY_INHERITED", "SOLVER_CREDIT", 1)
    path.write_text(text, encoding="utf-8")
    _rehash_bundle_file(copied, path.name)

    with pytest.raises(ResearchBundleError, match="unsafe property dispositions"):
        load_research_frontier(copied)


@pytest.mark.parametrize(
    ("mutation", "error"),
    [
        (
            lambda data: data["hypotheses"][0].update(credit_state="CREDITED"),
            "unsafe credit_state",
        ),
        (
            lambda data: data["hypotheses"][0].update(source_locators=[]),
            "source_locators",
        ),
        (lambda data: data["documents"][0].update(sha256="bad"), "invalid sha256"),
    ],
)
def test_boundary_context_is_fail_closed_and_traceable(tmp_path, mutation, error):
    copied = tmp_path / "research"
    shutil.copytree(DEFAULT_RESEARCH_ROOT, copied)
    path = copied / "boundary_skin_context.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    mutation(payload)
    path.write_text(json.dumps(payload), encoding="utf-8")
    _rehash_bundle_file(copied, path.name)

    with pytest.raises(ResearchBundleError, match=error):
        load_research_frontier(copied)


def test_boundary_context_has_stable_document_provenance():
    snapshot = load_research_frontier()

    for document in snapshot.boundary_skin["documents"]:
        assert document["source_filename"]
        assert len(document["sha256"]) == 64
    for hypothesis in snapshot.boundary_skin["hypotheses"]:
        assert hypothesis["source_locators"]


def test_delta_year_inference_uses_runtime_year_not_a_2026_ceiling(monkeypatch):
    class FutureDatetime:
        @classmethod
        def now(cls, timezone):
            assert timezone is UTC
            return datetime(2034, 1, 1, tzinfo=UTC)

    monkeypatch.setattr("mhd_saucer.research_frontier.datetime", FutureDatetime)
    item = {"ref": "NTRS:20330001234", "title": "", "locator": ""}

    assert _inferred_delta_year(item) == 2033


def test_bundle_builder_uses_explicit_context_source_not_stale_output(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for source_name, bundled_name in SOURCE_FILES.items():
        shutil.copyfile(DEFAULT_RESEARCH_ROOT / bundled_name, corpus / source_name)
    context_source = tmp_path / "curated" / "boundary_skin_context.json"
    context_source.parent.mkdir()
    shutil.copyfile(
        DEFAULT_RESEARCH_ROOT / "boundary_skin_context.json", context_source
    )
    output = tmp_path / "generated"
    output.mkdir()
    stale_context = output / "boundary_skin_context.json"
    stale_context.write_text('{"stale": true}\n', encoding="utf-8")

    manifest = build_bundle(corpus, output, context_source)
    first_identity = manifest["bundle_content_sha256"]
    rebuilt_manifest = build_bundle(corpus, output, context_source)

    assert stale_context.read_bytes() == context_source.read_bytes()
    assert rebuilt_manifest["bundle_content_sha256"] == first_identity
    assert rebuilt_manifest["bundle_content_sha256"] == _bundle_content_sha256(
        rebuilt_manifest
    )
    assert manifest["files"]["boundary_skin_context.json"]["source_name"] == (
        "boundary_skin_context.json"
    )
    with pytest.raises(ValueError, match="must be separate"):
        build_bundle(corpus, output, stale_context)
