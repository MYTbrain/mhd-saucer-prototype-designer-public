from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable, Literal, Mapping

import pandas as pd


DEFAULT_RESEARCH_ROOT = Path(__file__).resolve().parent / "data" / "research"
MANIFEST_NAME = "research_manifest.json"

REQUIRED_RESEARCH_FILES = frozenset(
    {
        "all_inspected_sources_master.csv",
        "boundary_skin_context.json",
        "exact_research_gaps_all.csv",
        "exact_research_gaps_frontier.csv",
        "ingredient_atlas_frontier.csv",
        "ingredient_atlas_history.csv",
        "legacy_source_crosswalk.csv",
        "research_opportunity_portfolio.csv",
        "source_delta.csv",
    }
)

TECHNOLOGY_CONSUMED_FIELDS = frozenset(
    {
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
)

GAP_CONSUMED_FIELDS = frozenset(
    {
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
)

NON_RESOURCE_DELTA_TYPES = frozenset(
    {"DUPLICATE_MANIFESTATION", "WITHDRAWN_DERIVATION"}
)
INTERNAL_SOURCE_PREFIXES = ("AMB-", "MODEL-", "QREC-")
SAFE_LEGACY_IDENTITY_DISPOSITIONS = frozenset(
    {
        "IDENTITY_CONFLICT_REQUIRES_RESOLUTION",
        "LEGACY_SOURCE_ABSENT_FROM_V9",
        "SAME_CANONICAL_SOURCE",
        "V9_SOURCE_ABSENT_FROM_LEGACY",
    }
)
SAFE_LEGACY_PROPERTY_DISPOSITIONS = frozenset(
    {
        "ACCESS_LIMITED_EXACT_RECOVERY",
        "FULLY_INHERITED",
        "LEGACY_VALUE_SUPERSEDED",
        "OLD_SOURCE_NEW_PROPERTY_RECOVERY",
        "VALUABLE_LEGACY_RESULT_MISSING_FROM_V9",
    }
)
SAFE_BOUNDARY_CREDIT_STATES = frozenset(
    {"BOUND_ONLY", "DISPLAY_ONLY", "MISSING_PACKAGE", "REJECTED"}
)

INGREDIENTS: dict[str, str] = {
    "I01": "EAD force generation",
    "I02": "Ionization and plasma creation",
    "I03": "Charge persistence and negative ions",
    "I04": "Conductivity sustainment",
    "I05": "Current injection and return",
    "I06": "Magnetic-field hardware",
    "I07": "Field-plasma overlap and MHD",
    "I08": "Flow and pressure conversion",
    "I09": "Power conversion and storage",
    "I10": "Thermal management",
    "I11": "Multifunctional structures",
    "I12": "Diagnostics, control, and safety",
    "U00": "Cross-cutting or not yet mapped",
}

INGREDIENT_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "I01": ("I02", "I03", "I04", "I05", "I06", "I07", "I08"),
    "I02": (),
    "I03": ("I02",),
    "I04": ("I02", "I03"),
    "I05": (),
    "I06": (),
    "I07": ("I04", "I05", "I06"),
    "I08": ("I01", "I07"),
    "I09": (),
    "I10": ("I09",),
    "I11": (),
    "I12": ("I01", "I05", "I07"),
    "U00": (),
}

KEYWORDS: dict[str, tuple[str, ...]] = {
    "I01": (
        "electroaerodynamic",
        "electrohydrodynamic",
        "ionic wind",
        "ion wind",
        "corona thruster",
        "ionocraft",
        "electrostatic propulsion",
        "ead thruster",
    ),
    "I02": (
        "ionization",
        "photoionization",
        "plasma generation",
        "plasma source",
        "streamer",
        "dielectric barrier discharge",
        "dbd",
        "breakdown",
        "air discharge",
        "microwave plasma",
        "laser plasma",
        "nanosecond discharge",
        "glow discharge",
    ),
    "I03": (
        "negative ion",
        "photodetachment",
        "attachment",
        "recombination",
        "afterglow",
        "charge persistence",
        "electron lifetime",
        "plasma lifetime",
        "metastable",
        "humidity",
        "plasmoid",
        "anion",
    ),
    "I04": (
        "conductivity",
        "conductance",
        "plasma channel",
        "seeded plasma",
        "alkali seed",
        "electron density",
        "ionization equilibrium",
        "sustained plasma",
        "rf sustained",
        "magnetized conductivity",
        "tensor conductivity",
    ),
    "I05": (
        "current density",
        "current closure",
        "return current",
        "current injection",
        "electrode",
        "collector",
        "cathode",
        "anode",
        "hall current",
        "current drive",
    ),
    "I06": (
        "magnetic field",
        "magnet",
        "superconduct",
        "rebco",
        "halbach",
        "solenoid",
        "trapped field",
        "pulsed field",
        "high field",
        "nbti",
        "nb3sn",
        "dipole magnet",
    ),
    "I07": (
        "magnetohydrodynamic",
        "mhd",
        "lorentz force",
        "j x b",
        "j×b",
        "hall parameter",
        "plasma magnetic",
        "magnetic augmentation",
        "field-plasma",
        "magnetized plasma",
        "mhd channel",
    ),
    "I08": (
        "pressure recovery",
        "diffuser",
        "coanda",
        "flow control",
        "boundary layer",
        "aerodynamic",
        "static pressure",
        "momentum transfer",
        "thrust",
        "propulsion",
        "gas flow",
        "airflow",
        "pump",
        "lift",
    ),
    "I09": (
        "pulsed power",
        "power converter",
        "power electronics",
        "energy storage",
        "capacitor",
        "battery",
        "ultracapacitor",
        "gan",
        "silicon carbide",
        "sic converter",
        "inverter",
        "transformer",
        "marx generator",
        "smes",
        "pulse forming",
    ),
    "I10": (
        "cooling",
        "thermal management",
        "heat transfer",
        "heat rejection",
        "heat flux",
        "vapor chamber",
        "radiator",
        "cryogenic",
        "quench",
        "transpiration cooling",
        "thermal",
        "calorimetry",
    ),
    "I11": (
        "structural battery",
        "multifunctional",
        "load bearing",
        "load-bearing",
        "vascular composite",
        "structural composite",
        "ferroelectric",
        "electret",
        "metamaterial",
        "topological material",
        "magnesium zinc",
        "lead bismuth",
    ),
    "I12": (
        "diagnostic",
        "measurement",
        "force balance",
        "velocimetry",
        "piv",
        "interferometry",
        "spectroscopy",
        "b-dot",
        "thermography",
        "sensor",
        "uncertainty",
        "artifact",
        "control system",
        "fault",
        "protection",
    ),
}


class ResearchBundleError(ValueError):
    """Raised when the display-only research snapshot is invalid."""


@dataclass(frozen=True)
class ResearchFrontierSummary:
    resource_count: int
    dated_count: int
    undated_count: int
    high_project_impact_count: int
    min_year: int
    max_year: int
    frontier_technology_count: int
    historical_technology_count: int
    cumulative_gap_count: int
    frontier_gap_count: int
    required_resolution_gap_count: int
    delta_row_count: int
    delta_unique_source_count: int
    legacy_row_count: int
    opportunity_branch_count: int


@dataclass(frozen=True)
class ResearchFrontierSnapshot:
    root: Path
    manifest: Mapping[str, Any]
    resources: pd.DataFrame
    source_master: pd.DataFrame
    technology_history: pd.DataFrame
    technology_frontier_ids: frozenset[str]
    gaps_all: pd.DataFrame
    gap_frontier_ids: frozenset[str]
    opportunities: pd.DataFrame
    source_delta: pd.DataFrame
    legacy_crosswalk: pd.DataFrame
    boundary_skin: Mapping[str, Any]
    summary: ResearchFrontierSummary

    def technologies_for(
        self, ingredient_id: str, *, frontier_only: bool | None = None
    ) -> pd.DataFrame:
        _require_ingredient(ingredient_id, allow_unmapped=False)
        frame = self.technology_history[
            self.technology_history["ingredient_id"] == ingredient_id
        ].copy()
        if frontier_only is True:
            frame = frame[frame["frontier_membership"]]
        elif frontier_only is False:
            frame = frame[~frame["frontier_membership"]]
        return frame.reset_index(drop=True)

    def gaps_for(
        self,
        ingredient_id: str,
        *,
        frontier_only: bool = False,
        required_only: bool = False,
    ) -> pd.DataFrame:
        _require_ingredient(ingredient_id, allow_unmapped=False)
        frame = self.gaps_all[self.gaps_all["ingredient_id"] == ingredient_id].copy()
        if frontier_only:
            frame = frame[frame["frontier_membership"]]
        if required_only:
            frame = frame[frame["required_resolution"]]
        return frame.reset_index(drop=True)

    def resources_for(
        self,
        ingredient_ids: Iterable[str] | None = None,
        *,
        ingredient_assignment: Literal["all_linked", "primary"] = "all_linked",
        evidence_statuses: Iterable[str] | None = None,
        minimum_project_impact: int = 0,
        year_range: tuple[int, int] | None = None,
        include_undated: bool = True,
    ) -> pd.DataFrame:
        frame = self.resources
        if ingredient_assignment not in {"all_linked", "primary"}:
            raise ValueError("ingredient_assignment must be 'all_linked' or 'primary'")
        if ingredient_ids is not None:
            selected = set(ingredient_ids)
            for ingredient_id in selected:
                _require_ingredient(ingredient_id, allow_unmapped=True)
            if ingredient_assignment == "primary":
                frame = frame[frame["primary_ingredient_id"].isin(selected)]
            else:
                frame = frame[
                    frame["ingredient_ids"].map(
                        lambda value: bool(
                            selected.intersection(_split_semicolon(value))
                        )
                    )
                ]
        if evidence_statuses is not None:
            selected_statuses = set(evidence_statuses)
            frame = frame[frame["evidence_status"].isin(selected_statuses)]
        frame = frame[frame["project_impact_score"] >= int(minimum_project_impact)]
        if year_range is not None:
            low, high = year_range
            dated = frame["year"].between(low, high, inclusive="both")
            frame = frame[dated | (frame["year"].isna() & include_undated)]
        elif not include_undated:
            frame = frame[frame["year"].notna()]
        return frame.copy().reset_index(drop=True)

    def ingredient_summary(self) -> pd.DataFrame:
        high_impact_threshold = int(
            self.manifest["impact_semantics"]["high_project_impact_threshold"]
        )
        rows: list[dict[str, Any]] = []
        for ingredient_id, name in INGREDIENTS.items():
            primary_sources = self.resources[
                self.resources["primary_ingredient_id"] == ingredient_id
            ]
            sources = self.resources[
                self.resources["ingredient_ids"].map(
                    lambda value: ingredient_id in _split_semicolon(value)
                )
            ]
            technologies = self.technology_history[
                self.technology_history["ingredient_id"] == ingredient_id
            ]
            gaps = self.gaps_all[self.gaps_all["ingredient_id"] == ingredient_id]
            relevant_branches = self.opportunities[
                self.opportunities["ingredient_ids"].apply(
                    lambda value: ingredient_id in _split_semicolon(value)
                )
            ]
            score = pd.to_numeric(
                relevant_branches.get("normalized_score", pd.Series(dtype=float)),
                errors="coerce",
            ).max()
            crawl_share = pd.to_numeric(
                relevant_branches.get(
                    "recommended_crawl_share", pd.Series(dtype=float)
                ),
                errors="coerce",
            ).max()
            rows.append(
                {
                    "ingredient_id": ingredient_id,
                    "ingredient": name,
                    "dependencies": ";".join(INGREDIENT_DEPENDENCIES[ingredient_id]),
                    "source_count": len(sources),
                    "primary_source_count": len(primary_sources),
                    "high_project_impact_sources": int(
                        (sources["project_impact_score"] >= high_impact_threshold).sum()
                    ),
                    "primary_high_project_impact_sources": int(
                        (
                            primary_sources["project_impact_score"]
                            >= high_impact_threshold
                        ).sum()
                    ),
                    "frontier_technology_count": int(
                        technologies["frontier_membership"].sum()
                    ),
                    "historical_technology_count": len(technologies),
                    "required_gap_count": int(gaps["required_resolution"].sum()),
                    "frontier_gap_count": int(gaps["frontier_membership"].sum()),
                    "portfolio_priority": (
                        float(score) if pd.notna(score) else float("nan")
                    ),
                    "recommended_crawl_share": (
                        float(crawl_share) if pd.notna(crawl_share) else float("nan")
                    ),
                }
            )
        return pd.DataFrame(rows)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _bundle_content_sha256(manifest: Mapping[str, Any]) -> str:
    """Return a reproducible identity for content-bearing manifest fields.

    ``generated_at`` is intentionally excluded: rebuilding the same inputs at a
    different time must produce the same content identity.
    """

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


def _validate_manifest_content_identity(manifest: Mapping[str, Any]) -> None:
    expected = manifest.get("bundle_content_sha256")
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ResearchBundleError("Research manifest content identity is missing")
    if expected != _bundle_content_sha256(manifest):
        raise ResearchBundleError("Research manifest content identity mismatch")


def _load_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ResearchBundleError(
            f"Unable to load research JSON {path.name}: {exc}"
        ) from exc
    if not isinstance(payload, dict):
        raise ResearchBundleError(f"Research JSON must contain an object: {path.name}")
    return payload


def _load_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(
            path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
    except Exception as exc:  # pandas normalizes several parser exceptions
        raise ResearchBundleError(
            f"Unable to load research CSV {path.name}: {exc}"
        ) from exc


def _verify_declared_files(
    root: Path, manifest: Mapping[str, Any]
) -> dict[str, pd.DataFrame | dict[str, Any]]:
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise ResearchBundleError("Research manifest has no declared files")
    missing_files = REQUIRED_RESEARCH_FILES - set(files)
    if missing_files:
        raise ResearchBundleError(
            "Research manifest is missing required file declarations: "
            f"{sorted(missing_files)}"
        )
    loaded: dict[str, pd.DataFrame | dict[str, Any]] = {}
    for name, metadata in files.items():
        if not isinstance(name, str) or Path(name).name != name:
            raise ResearchBundleError(f"Unsafe research filename in manifest: {name!r}")
        if not isinstance(metadata, dict):
            raise ResearchBundleError(f"Invalid file metadata for {name}")
        path = root / name
        if not path.is_file():
            raise ResearchBundleError(f"Declared research file is missing: {name}")
        expected_hash = str(metadata.get("sha256", ""))
        actual_hash = _sha256(path)
        if not expected_hash or actual_hash != expected_hash:
            raise ResearchBundleError(f"Research file hash mismatch: {name}")
        if name.endswith(".csv"):
            frame = _load_csv(path)
            expected_rows = metadata.get("rows")
            expected_columns = metadata.get("columns")
            if expected_rows != len(frame):
                raise ResearchBundleError(
                    f"Research row count mismatch for {name}: "
                    f"expected {expected_rows}, found {len(frame)}"
                )
            if expected_columns != list(frame.columns):
                raise ResearchBundleError(f"Research schema mismatch for {name}")
            loaded[name] = frame
        elif name.endswith(".json"):
            loaded[name] = _load_json(path)
        else:
            raise ResearchBundleError(f"Unsupported research file type: {name}")
    return loaded


def _require_columns(frame: pd.DataFrame, name: str, columns: set[str]) -> None:
    missing = columns - set(frame.columns)
    if missing:
        raise ResearchBundleError(
            f"Research table {name} is missing columns: {sorted(missing)}"
        )


def _require_unique(frame: pd.DataFrame, name: str, column: str) -> None:
    if frame[column].eq("").any():
        raise ResearchBundleError(f"Research table {name} has blank {column}")
    duplicated = frame.loc[frame[column].duplicated(), column].tolist()
    if duplicated:
        raise ResearchBundleError(
            f"Research table {name} has duplicate {column}: {duplicated[:3]}"
        )


def _require_ingredient(ingredient_id: str, *, allow_unmapped: bool) -> None:
    allowed = set(INGREDIENTS)
    if not allow_unmapped:
        allowed.remove("U00")
    if ingredient_id not in allowed:
        raise ResearchBundleError(f"Unknown research ingredient: {ingredient_id!r}")


def _validate_ingredients(
    frame: pd.DataFrame, name: str, *, allow_unmapped: bool = False
) -> None:
    for ingredient_id in frame["ingredient_id"].unique():
        try:
            _require_ingredient(ingredient_id, allow_unmapped=allow_unmapped)
        except ResearchBundleError as exc:
            raise ResearchBundleError(f"{name}: {exc}") from exc


def _require_nonempty_text_columns(
    frame: pd.DataFrame, name: str, columns: Iterable[str]
) -> None:
    for column in columns:
        if frame[column].str.strip().eq("").any():
            raise ResearchBundleError(f"Research table {name} has blank {column}")


def _numeric_column(
    frame: pd.DataFrame,
    name: str,
    column: str,
    *,
    lower: float | None = None,
    upper: float | None = None,
) -> pd.Series:
    values = pd.to_numeric(frame[column], errors="coerce")
    if values.isna().any() or not values.map(math.isfinite).all():
        raise ResearchBundleError(
            f"Research table {name} has invalid numeric values in {column}"
        )
    if lower is not None and not values.ge(lower).all():
        raise ResearchBundleError(f"Research table {name} has {column} below {lower}")
    if upper is not None and not values.le(upper).all():
        raise ResearchBundleError(f"Research table {name} has {column} above {upper}")
    return values


def _validate_opportunities(frame: pd.DataFrame) -> None:
    name = "research_opportunity_portfolio.csv"
    consumed_columns = {
        "EVPI",
        "EVSI",
        "branch_id",
        "exact_search_targets",
        "ingredient_ids",
        "normalized_score",
        "portfolio_class",
        "promotion_condition",
        "rank_central",
        "recommended_crawl_share",
        "research_branch",
        "stop_condition",
    }
    _require_columns(frame, name, consumed_columns)
    _require_unique(frame, name, "branch_id")
    _require_nonempty_text_columns(frame, name, consumed_columns)
    for row_number, value in enumerate(frame["ingredient_ids"], start=2):
        ingredient_ids = _split_semicolon(value)
        if not ingredient_ids or len(ingredient_ids) != len(set(ingredient_ids)):
            raise ResearchBundleError(
                f"Research table {name} has invalid ingredient_ids at row {row_number}"
            )
        for ingredient_id in ingredient_ids:
            try:
                _require_ingredient(ingredient_id, allow_unmapped=False)
            except ResearchBundleError as exc:
                raise ResearchBundleError(f"{name}: {exc}") from exc
    _numeric_column(frame, name, "EVPI", lower=0)
    _numeric_column(frame, name, "EVSI", lower=0)
    _numeric_column(frame, name, "normalized_score", lower=0, upper=100)
    _numeric_column(frame, name, "recommended_crawl_share", lower=0, upper=100)
    ranks = _numeric_column(frame, name, "rank_central", lower=1)
    if not ranks.map(lambda value: float(value).is_integer()).all():
        raise ResearchBundleError(f"Research table {name} has non-integer rank_central")


def _validate_legacy_crosswalk(frame: pd.DataFrame) -> None:
    name = "legacy_source_crosswalk.csv"
    consumed_columns = {
        "canonical_source_id",
        "doi",
        "legacy_source_key",
        "property_disposition",
        "source_identity_disposition",
    }
    _require_columns(frame, name, consumed_columns)
    _require_unique(frame, name, "legacy_source_key")
    _require_nonempty_text_columns(
        frame,
        name,
        {"legacy_source_key", "property_disposition", "source_identity_disposition"},
    )
    unsafe_identity = set(frame["source_identity_disposition"]) - set(
        SAFE_LEGACY_IDENTITY_DISPOSITIONS
    )
    if unsafe_identity:
        raise ResearchBundleError(
            f"Research table {name} has unsafe identity dispositions: "
            f"{sorted(unsafe_identity)}"
        )
    unsafe_property = set(frame["property_disposition"]) - set(
        SAFE_LEGACY_PROPERTY_DISPOSITIONS
    )
    if unsafe_property:
        raise ResearchBundleError(
            f"Research table {name} has unsafe property dispositions: "
            f"{sorted(unsafe_property)}"
        )


def _require_string_list(
    payload: Mapping[str, Any], key: str, *, context: str
) -> list[str]:
    value = payload.get(key)
    if (
        not isinstance(value, list)
        or not value
        or any(not isinstance(item, str) or not item.strip() for item in value)
    ):
        raise ResearchBundleError(f"{context} must contain a nonempty {key} list")
    return value


def _validate_boundary_skin(payload: Mapping[str, Any]) -> None:
    context = "boundary_skin_context.json"
    required = {
        "authority",
        "claim_scope",
        "decision_sequence",
        "documents",
        "hypotheses",
        "non_claims",
        "program_guardrails",
        "schema_version",
        "title",
    }
    missing = required - set(payload)
    if missing:
        raise ResearchBundleError(
            f"Research context {context} is missing fields: {sorted(missing)}"
        )
    if payload.get("schema_version") != "1.0.0":
        raise ResearchBundleError(f"Unsupported {context} schema_version")
    if not isinstance(payload.get("title"), str) or not payload["title"].strip():
        raise ResearchBundleError(f"Research context {context} has a blank title")
    authority = payload.get("authority")
    expected_authority = {
        "role": "display_only_test_design_context",
        "calculation_authority": False,
        "propulsion_credit": False,
        "structural_credit": False,
        "field_generation_credit": False,
        "power_generation_credit": False,
    }
    if (
        not isinstance(authority, dict)
        or set(authority) != set(expected_authority)
        or any(authority.get(key) != value for key, value in expected_authority.items())
    ):
        raise ResearchBundleError(f"Unsafe boundary-skin authority in {context}")
    for key in (
        "claim_scope",
        "non_claims",
        "decision_sequence",
        "program_guardrails",
    ):
        _require_string_list(payload, key, context=context)

    documents = payload.get("documents")
    if not isinstance(documents, list) or not documents:
        raise ResearchBundleError(f"Research context {context} has no documents")
    filenames: set[str] = set()
    for index, document in enumerate(documents):
        document_context = f"{context} documents[{index}]"
        if not isinstance(document, dict):
            raise ResearchBundleError(f"{document_context} must be an object")
        allowed_document_fields = {
            "date",
            "pages",
            "sha256",
            "source_filename",
            "status",
            "title",
            "version",
        }
        if set(document) - allowed_document_fields:
            raise ResearchBundleError(f"{document_context} has unknown fields")
        for key in ("date", "sha256", "source_filename", "status", "title"):
            if not isinstance(document.get(key), str) or not document[key].strip():
                raise ResearchBundleError(f"{document_context} has invalid {key}")
        filename = document["source_filename"]
        if Path(filename).name != filename or filename in filenames:
            raise ResearchBundleError(
                f"{document_context} has unsafe or duplicate source_filename"
            )
        filenames.add(filename)
        if not re.fullmatch(r"[0-9a-f]{64}", document["sha256"]):
            raise ResearchBundleError(f"{document_context} has invalid sha256")
        if "pages" in document and (
            not isinstance(document["pages"], int) or document["pages"] <= 0
        ):
            raise ResearchBundleError(f"{document_context} has invalid pages")

    hypotheses = payload.get("hypotheses")
    if not isinstance(hypotheses, list) or not hypotheses:
        raise ResearchBundleError(f"Research context {context} has no hypotheses")
    for index, hypothesis in enumerate(hypotheses):
        hypothesis_context = f"{context} hypotheses[{index}]"
        if not isinstance(hypothesis, dict):
            raise ResearchBundleError(f"{hypothesis_context} must be an object")
        allowed_hypothesis_fields = {
            "candidate_role",
            "credit_state",
            "ingredient_ids",
            "observation",
            "required_confirmation",
            "source_locators",
        }
        if set(hypothesis) != allowed_hypothesis_fields:
            raise ResearchBundleError(
                f"{hypothesis_context} has missing or unknown fields"
            )
        ingredient_ids = hypothesis.get("ingredient_ids")
        if not isinstance(ingredient_ids, list) or not ingredient_ids:
            raise ResearchBundleError(
                f"{hypothesis_context} has invalid ingredient_ids"
            )
        for ingredient_id in ingredient_ids:
            _require_ingredient(str(ingredient_id), allow_unmapped=False)
        for key in ("candidate_role", "observation", "required_confirmation"):
            if not isinstance(hypothesis.get(key), str) or not hypothesis[key].strip():
                raise ResearchBundleError(f"{hypothesis_context} has invalid {key}")
        if hypothesis.get("credit_state") not in SAFE_BOUNDARY_CREDIT_STATES:
            raise ResearchBundleError(f"{hypothesis_context} has unsafe credit_state")
        locators = _require_string_list(
            hypothesis, "source_locators", context=hypothesis_context
        )
        for locator in locators:
            has_filename = any(filename in locator for filename in filenames)
            has_location = bool(
                re.search(r"(?:\bpages?\b|\bsection\b|\bpp?\.)", locator, re.I)
            )
            if not has_filename or not has_location:
                raise ResearchBundleError(
                    f"{hypothesis_context} has an untraceable source locator"
                )


def _norm_doi(value: object) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text)
    return text.removeprefix("doi:").strip().rstrip(".,;)")


def _norm_url(value: object) -> str:
    return str(value or "").strip().lower().rstrip("/")


def _safe_url(value: object) -> str:
    text = str(value or "").strip().rstrip(".)]")
    return text if re.match(r"^https?://[^\s]+$", text, flags=re.IGNORECASE) else ""


def _split_semicolon(value: object) -> list[str]:
    return [part.strip() for part in str(value or "").split(";") if part.strip()]


def _source_reference_key(value: object) -> tuple[str, str]:
    ref = str(value or "").strip()
    upper = ref.upper()
    if upper.startswith("DOI:"):
        return ("doi", _norm_doi(ref))
    if upper.startswith("URL:"):
        return ("url", _norm_url(ref[4:]))
    if upper.startswith("ARXIV:"):
        return ("accession", f"ARXIV:{ref.split(':', 1)[1].upper()}")
    if upper.startswith("NTRS:"):
        return ("accession", f"NTRS:{ref.split(':', 1)[1].upper()}")
    return ("id", upper)


def _is_internal_source_reference(value: object) -> bool:
    return str(value or "").strip().upper().startswith(INTERNAL_SOURCE_PREFIXES)


def _master_alias_index(master: pd.DataFrame) -> dict[tuple[str, str], str]:
    candidates: dict[tuple[str, str], set[str]] = defaultdict(set)

    def register(key: tuple[str, str], resource_id: str) -> None:
        if not key[1]:
            return
        candidates[key].add(resource_id)

    for row in master.to_dict(orient="records"):
        resource_id = row["canonical_source_id"].strip()
        register(_source_reference_key(resource_id), resource_id)
        if row["doi"]:
            register(("doi", _norm_doi(row["doi"])), resource_id)
        if row["canonical_url"]:
            register(("url", _norm_url(row["canonical_url"])), resource_id)
        for field in ("report_accession_numbers", "patent_publication_numbers"):
            for ref in re.split(r"[|;]", row[field]):
                if ref.strip():
                    register(_source_reference_key(ref), resource_id)
        for fragment in str(row["canonical_identity_keys"]).split("|"):
            fragment = fragment.strip()
            lowered = fragment.lower()
            if lowered.startswith("accession:"):
                register(_source_reference_key(fragment.split(":", 1)[1]), resource_id)
            elif lowered.startswith("doi:"):
                register(("doi", _norm_doi(fragment)), resource_id)
            elif "url:http" in lowered:
                url = re.search(r"url:(https?://\S+)", fragment, re.IGNORECASE)
                if url:
                    register(("url", _norm_url(url.group(1))), resource_id)
    # Shared report/container accessions can legitimately point at several
    # separately catalogued papers. They are not safe automatic join keys.
    return {
        key: next(iter(resource_ids))
        for key, resource_ids in candidates.items()
        if len(resource_ids) == 1
    }


def _classify(text: str) -> list[str]:
    lowered = text.lower()
    scores = {
        ingredient_id: sum(phrase in lowered for phrase in phrases)
        for ingredient_id, phrases in KEYWORDS.items()
    }
    scores = {key: value for key, value in scores.items() if value}
    if not scores:
        return ["U00"]
    peak = max(scores.values())
    tags = [key for key, score in scores.items() if score >= max(1, peak - 1)]
    return sorted(tags, key=lambda key: (-scores[key], key))[:3]


def _is_true(value: object) -> bool:
    return str(value or "").strip().lower() in {"true", "1", "yes", "y"}


def _parse_year(value: object) -> int | None:
    text = str(value or "").strip()
    if not text.isdigit():
        return None
    year = int(text)
    return year if 1800 <= year <= datetime.now(UTC).year else None


def _inferred_delta_year(item: Mapping[str, Any]) -> int | None:
    current_year = datetime.now(UTC).year
    ref = str(item["ref"])
    ntrs = re.search(r"NTRS:((?:18|19|20)\d{2})", ref, re.I)
    if ntrs:
        year = int(ntrs.group(1))
        if 1800 <= year <= current_year:
            return year
    combined = " | ".join((ref, str(item["title"]), str(item["locator"])))
    arxiv = re.search(r"arxiv[^0-9]*(\d{2})(?:\d{2})\.\d+", combined, re.I)
    if arxiv:
        short_year = int(arxiv.group(1))
        year = 1900 + short_year if short_year >= 91 else 2000 + short_year
        if 1991 <= year <= current_year:
            return year
    candidates = [
        int(value)
        for value in re.findall(r"(?<!\d)((?:18|19|20)\d{2})(?!\d)", combined)
    ]
    plausible = [year for year in candidates if 1800 <= year <= current_year]
    return plausible[-1] if plausible else None


def _build_resources(
    master: pd.DataFrame,
    atlas: pd.DataFrame,
    delta: pd.DataFrame,
    legacy: pd.DataFrame,
) -> pd.DataFrame:
    atlas_by_reference: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    for row in atlas.to_dict(orient="records"):
        ingredient = row["ingredient_id"]
        for token in _split_semicolon(row["canonical_source_ids"]):
            atlas_by_reference[_source_reference_key(token)][ingredient] += 1

    master_aliases = _master_alias_index(master)
    delta_aliases = dict(master_aliases)
    identity_dispositions = {
        "NEW_CANONICAL_SOURCE",
        "NEW_CANONICAL_SOURCE_IDENTITY",
    }

    def register_delta_alias(reference: str, resource_id: str) -> None:
        key = _source_reference_key(reference)
        existing = delta_aliases.get(key)
        if existing is not None and existing != resource_id:
            raise ResearchBundleError(
                f"Conflicting source-delta identity aliases for {reference}"
            )
        delta_aliases[key] = resource_id

    # Establish identity aliases before applying any overlays. This makes an
    # identity row authoritative for later uses of either DOI, URL, accession,
    # or arXiv manifestation without treating semicolon co-occurrence alone as
    # evidence of equivalence.
    for row in delta.to_dict(orient="records"):
        if row["delta_type"] in NON_RESOURCE_DELTA_TYPES:
            continue
        refs = _split_semicolon(row["canonical_source_id"])
        master_targets = {
            master_aliases[_source_reference_key(ref)]
            for ref in refs
            if _source_reference_key(ref) in master_aliases
        }
        external_refs = [ref for ref in refs if not _is_internal_source_reference(ref)]
        if len(master_targets) == 1:
            target = next(iter(master_targets))
            for ref in external_refs:
                register_delta_alias(ref, target)
        elif not master_targets and row["delta_type"] in identity_dispositions:
            if not external_refs:
                continue
            priority = {"doi": 0, "accession": 1, "id": 2, "url": 3}
            target = min(
                external_refs,
                key=lambda ref: (
                    priority.get(_source_reference_key(ref)[0], 9),
                    _source_reference_key(ref),
                ),
            )
            for ref in external_refs:
                register_delta_alias(ref, target)

    master_references: dict[str, set[tuple[str, str]]] = defaultdict(set)
    master_ids = set(master["canonical_source_id"])
    for reference, resource_id in delta_aliases.items():
        if resource_id in master_ids:
            master_references[resource_id].add(reference)

    delta_sources: dict[str, dict[str, Any]] = {}

    def add_delta_link(
        resource_id: str,
        refs: Iterable[str],
        row: Mapping[str, Any],
    ) -> None:
        item = delta_sources.setdefault(
            resource_id,
            {
                "ref": resource_id,
                "title": row["title"],
                "locator": row["source_locator"],
                "ingredients": Counter(),
                "types": set(),
                "uses": [],
                "identity_refs": set(),
                "delta_ids": set(),
            },
        )
        item["ingredients"][row["ingredient_id"]] += 1
        item["types"].add(row["delta_type"])
        if row["decision_relevant_use"]:
            item["uses"].append(row["decision_relevant_use"])
        item["identity_refs"].update(refs)
        item["delta_ids"].add(row["delta_id"])

    for row in delta.to_dict(orient="records"):
        if row["delta_type"] in NON_RESOURCE_DELTA_TYPES:
            continue
        refs = _split_semicolon(row["canonical_source_id"])
        resolved: dict[str, list[str]] = defaultdict(list)
        unresolved_external: list[str] = []
        for ref in refs:
            resource_id = delta_aliases.get(_source_reference_key(ref))
            if resource_id is not None:
                resolved[resource_id].append(ref)
            elif not _is_internal_source_reference(ref):
                unresolved_external.append(ref)
        if resolved:
            for resource_id, matching_refs in resolved.items():
                add_delta_link(resource_id, matching_refs, row)
        if not unresolved_external:
            continue
        # Co-occurrence alone does not establish identity. One overlay is
        # retained for every unresolved external source token; internal
        # MODEL/QREC/AMB bookkeeping keys remain available in source_delta but
        # are not counted as scientific resources.
        for ref in unresolved_external:
            add_delta_link(ref, [ref], row)

    legacy_by_id: dict[str, list[str]] = defaultdict(list)
    legacy_by_doi: dict[str, list[str]] = defaultdict(list)
    for row in legacy.to_dict(orient="records"):
        if row["canonical_source_id"]:
            legacy_by_id[row["canonical_source_id"]].append(row["property_disposition"])
        if row["doi"]:
            legacy_by_doi[_norm_doi(row["doi"])].append(row["property_disposition"])

    def atlas_matches(references: Iterable[tuple[str, str]]) -> Counter[str]:
        matches: Counter[str] = Counter()
        for reference in set(references):
            matches.update(atlas_by_reference.get(reference, {}))
        return matches

    resources: list[dict[str, Any]] = []
    for row in master.to_dict(orient="records"):
        source_id = row["canonical_source_id"]
        doi = _norm_doi(row["doi"])
        atlas_direct = atlas_matches(master_references[source_id])
        delta_item = delta_sources.get(source_id)
        delta_direct: Counter[str] = (
            delta_item["ingredients"].copy() if delta_item is not None else Counter()
        )
        direct = atlas_direct + delta_direct
        inferred = _classify(
            " | ".join(
                row.get(field, "")
                for field in (
                    "title",
                    "discovery_origin",
                    "unresolved_access_limitation",
                    "transferability_classification",
                    "review_disposition",
                )
            )
        )
        if direct:
            direct_tags = [key for key, _ in direct.most_common()]
            ingredients = (
                direct_tags + [tag for tag in inferred if tag not in direct_tags]
            )[:4]
            mapping_basis = "direct_atlas_or_delta"
        else:
            ingredients = inferred
            mapping_basis = "keyword_inferred"
        primary = ingredients[0]

        legacy_dispositions = legacy_by_id.get(source_id, []) + legacy_by_doi.get(
            doi, []
        )
        accepted = row["accepted_frontier_status"].lower()
        parameter_points = 35 if atlas_direct else 0
        delta_points = 8 if delta_direct else 0
        decision_points = 30 if _is_true(row["high_decision_flag"]) else 0
        acceptance_points = (
            15 if "fulltext" in accepted else 8 if "metadata" in accepted else 0
        )
        extraction_points = (
            7 if "page_verified" in row["extraction_status"].lower() else 0
        )
        local_text_points = (
            4 if "local_full_text" in row["full_text_availability"].lower() else 0
        )
        try:
            identity_points = 3 if int(row["identity_membership_count"] or 0) > 1 else 0
        except ValueError:
            identity_points = 0
        legacy_points = (
            8
            if "VALUABLE_LEGACY_RESULT_MISSING_FROM_V9" in legacy_dispositions
            else 4
            if "OLD_SOURCE_NEW_PROPERTY_RECOVERY" in legacy_dispositions
            else 0
        )
        impact = min(
            100,
            8
            + parameter_points
            + delta_points
            + decision_points
            + acceptance_points
            + extraction_points
            + local_text_points
            + identity_points
            + legacy_points,
        )
        reasons = []
        if parameter_points:
            reasons.append("sets or bounds an ingredient parameter")
        if delta_points:
            reasons.append("used in the latest ingredient crawl")
        if decision_points:
            reasons.append("flagged high-decision")
        if acceptance_points == 15:
            reasons.append("accepted full-text frontier source")
        elif acceptance_points:
            reasons.append("accepted metadata frontier source")
        if extraction_points:
            reasons.append("page-resolved extraction")
        if local_text_points:
            reasons.append("locally verified full text")
        if identity_points:
            reasons.append("reconciled across source identities")
        if legacy_points:
            reasons.append("recovered legacy value")
        evidence = (
            "Parameter-setting"
            if atlas_direct
            else "High-decision"
            if decision_points
            else "Accepted full text"
            if "fulltext" in accepted
            else "Accepted metadata"
            if "metadata" in accepted
            else "Candidate or lead"
        )
        resources.append(
            {
                "resource_id": source_id,
                "title": (row["title"] or "Untitled source")[:220],
                "authors": row["authors"][:140],
                "year": _parse_year(row["year"]),
                "doi": row["doi"],
                "url": _safe_url(row["canonical_url"]),
                "source_type": row["source_type"],
                "primary_ingredient_id": primary,
                "ingredient_ids": ";".join(ingredients),
                "ingredient_mapping_basis": mapping_basis,
                "project_impact_score": impact,
                "journal_impact_factor": float("nan"),
                "evidence_status": evidence,
                "parameter_setting": bool(atlas_direct),
                "legacy_reconciled": bool(legacy_dispositions),
                "delta_linked": delta_item is not None,
                "delta_ids": (
                    ";".join(sorted(delta_item["delta_ids"]))
                    if delta_item is not None
                    else ""
                ),
                "source_identity_refs": (
                    ";".join(sorted(delta_item["identity_refs"]))
                    if delta_item is not None
                    else source_id
                ),
                "impact_reason": "; ".join(reasons)
                if reasons
                else "retained as a research lead",
                "impact_parameter_points": parameter_points,
                "impact_delta_points": delta_points,
                "impact_decision_points": decision_points,
                "impact_acceptance_points": acceptance_points,
                "impact_extraction_points": extraction_points,
                "impact_local_text_points": local_text_points,
                "impact_identity_points": identity_points,
                "impact_legacy_points": legacy_points,
            }
        )

    master_ids = set(master["canonical_source_id"])
    for ref, item in delta_sources.items():
        if ref in master_ids:
            continue
        ingredients = [key for key, _ in item["ingredients"].most_common()]
        primary = ingredients[0] if ingredients else "U00"
        types: set[str] = item["types"]
        atlas_direct = atlas_matches(
            _source_reference_key(identity_ref)
            for identity_ref in item["identity_refs"]
        )
        parameter_points = 35 if atlas_direct else 0
        physical_bound_points = 35 if "NEW_PHYSICAL_BOUND" in types else 0
        decision_points = (
            22 if "NEW_DECISION_RELEVANT_USE_OF_EXISTING_SOURCE" in types else 0
        )
        property_points = 18 if "EXISTING_SOURCE_NEW_PROPERTY_USE" in types else 0
        access_points = 12 if "PREVIOUSLY_INACCESSIBLE_NOW_ACCESSIBLE" in types else 0
        cross_ingredient_points = min(6, 2 * (len(ingredients) - 1))
        impact = min(
            100,
            18
            + parameter_points
            + physical_bound_points
            + decision_points
            + property_points
            + access_points
            + cross_ingredient_points,
        )
        reasons = ["added by the latest ingredient crawl"]
        if parameter_points:
            reasons.append("sets or bounds an ingredient parameter")
        if physical_bound_points:
            reasons.append("adds a new physical bound")
        if decision_points:
            reasons.append("adds a decision-relevant use")
        if property_points:
            reasons.append("extracts a new property")
        if access_points:
            reasons.append("recovers a previously inaccessible source")
        locator_match = re.search(r"https?://[^\s;,]+", str(item["locator"]))
        url = _safe_url(locator_match.group(0)) if locator_match else ""
        high_decision_types = {
            "NEW_PHYSICAL_BOUND",
            "NEW_DECISION_RELEVANT_USE_OF_EXISTING_SOURCE",
            "EXISTING_SOURCE_NEW_PROPERTY_USE",
        }
        evidence = (
            "Parameter-setting"
            if atlas_direct
            else "High-decision"
            if high_decision_types & types
            else "Candidate or lead"
        )
        resources.append(
            {
                "resource_id": ref,
                "title": (item["title"] or ref)[:220],
                "authors": "",
                "year": _inferred_delta_year(item),
                "doi": ref[4:] if ref.upper().startswith("DOI:") else "",
                "url": url,
                "source_type": "ingredient-crawl source",
                "primary_ingredient_id": primary,
                "ingredient_ids": ";".join(ingredients[:4]),
                "ingredient_mapping_basis": "direct_delta",
                "project_impact_score": impact,
                "journal_impact_factor": float("nan"),
                "evidence_status": evidence,
                "parameter_setting": bool(atlas_direct),
                "legacy_reconciled": False,
                "delta_linked": True,
                "delta_ids": ";".join(sorted(item["delta_ids"])),
                "source_identity_refs": ";".join(sorted(item["identity_refs"])),
                "impact_reason": "; ".join(reasons),
                "impact_parameter_points": parameter_points,
                "impact_delta_points": 0,
                "impact_decision_points": decision_points
                + physical_bound_points
                + property_points,
                "impact_acceptance_points": 0,
                "impact_extraction_points": access_points,
                "impact_local_text_points": 0,
                "impact_identity_points": cross_ingredient_points,
                "impact_legacy_points": 0,
            }
        )

    frame = pd.DataFrame(resources)
    frame["year"] = pd.array(frame["year"], dtype="Int64")
    return frame


def _validate_tables(loaded: Mapping[str, Any]) -> None:
    missing_files = REQUIRED_RESEARCH_FILES - set(loaded)
    if missing_files:
        raise ResearchBundleError(
            "Loaded research bundle is missing required payloads: "
            f"{sorted(missing_files)}"
        )
    master = loaded["all_inspected_sources_master.csv"]
    frontier = loaded["ingredient_atlas_frontier.csv"]
    history = loaded["ingredient_atlas_history.csv"]
    frontier_gaps = loaded["exact_research_gaps_frontier.csv"]
    all_gaps = loaded["exact_research_gaps_all.csv"]
    delta = loaded["source_delta.csv"]
    opportunities = loaded["research_opportunity_portfolio.csv"]
    legacy = loaded["legacy_source_crosswalk.csv"]
    boundary_skin = loaded["boundary_skin_context.json"]
    assert isinstance(master, pd.DataFrame)
    assert isinstance(frontier, pd.DataFrame)
    assert isinstance(history, pd.DataFrame)
    assert isinstance(frontier_gaps, pd.DataFrame)
    assert isinstance(all_gaps, pd.DataFrame)
    assert isinstance(delta, pd.DataFrame)
    assert isinstance(opportunities, pd.DataFrame)
    assert isinstance(legacy, pd.DataFrame)
    assert isinstance(boundary_skin, dict)

    _require_columns(
        master,
        "all_inspected_sources_master.csv",
        {
            "canonical_source_id",
            "title",
            "authors",
            "year",
            "doi",
            "canonical_url",
            "source_type",
            "discovery_origin",
            "accepted_frontier_status",
            "full_text_availability",
            "extraction_status",
            "review_disposition",
            "high_decision_flag",
            "transferability_classification",
            "unresolved_access_limitation",
            "identity_membership_count",
            "report_accession_numbers",
            "patent_publication_numbers",
            "canonical_identity_keys",
        },
    )
    for name, frame in (
        ("ingredient_atlas_frontier.csv", frontier),
        ("ingredient_atlas_history.csv", history),
    ):
        _require_columns(
            frame,
            name,
            set(TECHNOLOGY_CONSUMED_FIELDS),
        )
        _require_unique(frame, name, "technology_id")
        _validate_ingredients(frame, name)
        _require_nonempty_text_columns(
            frame,
            name,
            TECHNOLOGY_CONSUMED_FIELDS
            - {
                "demonstrated_central",
                "demonstrated_lower",
                "demonstrated_upper",
            },
        )
    for name, frame in (
        ("exact_research_gaps_frontier.csv", frontier_gaps),
        ("exact_research_gaps_all.csv", all_gaps),
    ):
        _require_columns(
            frame,
            name,
            set(GAP_CONSUMED_FIELDS),
        )
        _require_unique(frame, name, "gap_id")
        _validate_ingredients(frame, name)
        _require_nonempty_text_columns(frame, name, GAP_CONSUMED_FIELDS)
    _require_columns(
        delta,
        "source_delta.csv",
        {
            "delta_id",
            "ingredient_id",
            "canonical_source_id",
            "delta_type",
            "title",
            "source_locator",
            "decision_relevant_use",
        },
    )
    _validate_ingredients(delta, "source_delta.csv")
    _require_unique(delta, "source_delta.csv", "delta_id")
    _require_nonempty_text_columns(
        delta,
        "source_delta.csv",
        {"canonical_source_id", "delta_type", "ingredient_id", "title"},
    )
    _require_unique(master, "all_inspected_sources_master.csv", "canonical_source_id")
    _validate_opportunities(opportunities)
    _validate_legacy_crosswalk(legacy)
    _validate_boundary_skin(boundary_skin)

    frontier_ids = set(frontier["technology_id"])
    history_ids = set(history["technology_id"])
    if not frontier_ids <= history_ids:
        raise ResearchBundleError("Frontier technology IDs are not a subset of history")
    frontier_gap_ids = set(frontier_gaps["gap_id"])
    all_gap_ids = set(all_gaps["gap_id"])
    if not frontier_gap_ids <= all_gap_ids:
        raise ResearchBundleError("Frontier gap IDs are not a subset of gap history")


def _validate_manifest_structure(manifest: Mapping[str, Any]) -> None:
    required_keys = {
        "authority",
        "bundle_content_sha256",
        "bundle_id",
        "bundle_schema_version",
        "expected_derived_counts",
        "files",
        "generated_at",
        "impact_semantics",
        "membership_rules",
    }
    missing = required_keys - set(manifest)
    if missing:
        raise ResearchBundleError(
            f"Research manifest is missing required keys: {sorted(missing)}"
        )
    if manifest.get("bundle_schema_version") != "1.0.0":
        raise ResearchBundleError("Unsupported research bundle schema version")
    bundle_id = manifest.get("bundle_id")
    if not isinstance(bundle_id, str) or not bundle_id.strip():
        raise ResearchBundleError("Research manifest bundle_id is invalid")
    generated_at = manifest.get("generated_at")
    if not isinstance(generated_at, str) or not generated_at.strip():
        raise ResearchBundleError("Research manifest generated_at is invalid")
    membership = manifest.get("membership_rules")
    expected_membership = {
        "automatic_solver_promotion": False,
        "frontier_gap_ids": "exact_research_gaps_frontier.csv",
        "frontier_technology_ids": "ingredient_atlas_frontier.csv",
        "gap_history_rows": "exact_research_gaps_all.csv",
        "technology_display_rows": "ingredient_atlas_history.csv",
    }
    if not isinstance(membership, dict) or any(
        membership.get(key) != value for key, value in expected_membership.items()
    ):
        raise ResearchBundleError("Research manifest membership rules are invalid")


def _validate_manifest_authority(manifest: Mapping[str, Any]) -> None:
    authority = manifest.get("authority")
    if not isinstance(authority, dict):
        raise ResearchBundleError("Research manifest authority block is missing")
    expected = {
        "calculation_authority": False,
        "may_set_solver_values": False,
        "may_authorize_physical_build": False,
        "production_outcome": "real_diagnostic_data_required",
        "physical_build_state": "locked_not_authorized",
        "credited_MHD_force_N": 0.0,
    }
    for key, value in expected.items():
        if authority.get(key) != value:
            raise ResearchBundleError(f"Unsafe research authority value: {key}")


def _high_project_impact_threshold(manifest: Mapping[str, Any]) -> int:
    semantics = manifest.get("impact_semantics")
    if not isinstance(semantics, dict):
        raise ResearchBundleError("Research manifest impact semantics are missing")
    if semantics.get("primary_metric") != "project_impact_score":
        raise ResearchBundleError("Research manifest has an unsupported impact metric")
    if semantics.get("journal_impact_factor_available") is not False:
        raise ResearchBundleError("Research manifest misstates journal impact data")
    threshold = semantics.get("high_project_impact_threshold")
    if isinstance(threshold, bool) or not isinstance(threshold, int):
        raise ResearchBundleError("Research manifest high-impact threshold is invalid")
    if not 0 <= threshold <= 100:
        raise ResearchBundleError("Research manifest high-impact threshold is invalid")
    return threshold


def _compare_derived_counts(
    manifest: Mapping[str, Any], summary: ResearchFrontierSummary
) -> None:
    expected = manifest.get("expected_derived_counts")
    if not isinstance(expected, dict):
        raise ResearchBundleError("Research manifest expected counts are missing")
    actual = {
        "timeline_resources": summary.resource_count,
        "dated_resources": summary.dated_count,
        "undated_resources": summary.undated_count,
        "high_project_impact_resources": summary.high_project_impact_count,
        "timeline_min_year": summary.min_year,
        "timeline_max_year": summary.max_year,
        "required_resolution_gaps": summary.required_resolution_gap_count,
        "ingredient_lanes_including_unmapped": len(INGREDIENTS),
    }
    mismatches = {
        key: (expected.get(key), value)
        for key, value in actual.items()
        if expected.get(key) != value
    }
    if mismatches:
        raise ResearchBundleError(f"Derived research count mismatch: {mismatches}")


def load_research_frontier(
    root: Path | str = DEFAULT_RESEARCH_ROOT,
) -> ResearchFrontierSnapshot:
    root_path = Path(root).resolve()
    manifest_path = root_path / MANIFEST_NAME
    manifest = _load_json(manifest_path)
    _validate_manifest_structure(manifest)
    _validate_manifest_authority(manifest)
    high_impact_threshold = _high_project_impact_threshold(manifest)
    _validate_manifest_content_identity(manifest)
    loaded = _verify_declared_files(root_path, manifest)
    _validate_tables(loaded)

    master = loaded["all_inspected_sources_master.csv"]
    frontier = loaded["ingredient_atlas_frontier.csv"]
    history = loaded["ingredient_atlas_history.csv"]
    frontier_gaps = loaded["exact_research_gaps_frontier.csv"]
    all_gaps = loaded["exact_research_gaps_all.csv"]
    delta = loaded["source_delta.csv"]
    opportunities = loaded["research_opportunity_portfolio.csv"]
    legacy = loaded["legacy_source_crosswalk.csv"]
    boundary_skin = loaded["boundary_skin_context.json"]
    assert isinstance(master, pd.DataFrame)
    assert isinstance(frontier, pd.DataFrame)
    assert isinstance(history, pd.DataFrame)
    assert isinstance(frontier_gaps, pd.DataFrame)
    assert isinstance(all_gaps, pd.DataFrame)
    assert isinstance(delta, pd.DataFrame)
    assert isinstance(opportunities, pd.DataFrame)
    assert isinstance(legacy, pd.DataFrame)
    assert isinstance(boundary_skin, dict)

    frontier_ids = frozenset(frontier["technology_id"])
    gap_frontier_ids = frozenset(frontier_gaps["gap_id"])
    technology_history = history.copy()
    technology_history["frontier_membership"] = technology_history[
        "technology_id"
    ].isin(frontier_ids)
    technology_history["research_credit_state"] = technology_history[
        "frontier_membership"
    ].map({True: "REVIEWED_FRONTIER_CONTEXT", False: "RESEARCH_HISTORY"})
    technology_history["solver_credit_state"] = "DISPLAY_ONLY"

    gaps_all = all_gaps.copy()
    gaps_all["frontier_membership"] = gaps_all["gap_id"].isin(gap_frontier_ids)
    gaps_all["required_resolution"] = gaps_all[
        "appropriate_resolution_type"
    ].str.contains("REQUIRED", case=False, na=False)

    resources = _build_resources(master, history, delta, legacy)
    duplicated_resources = resources.loc[
        resources["resource_id"].duplicated(), "resource_id"
    ].tolist()
    if duplicated_resources:
        raise ResearchBundleError(
            "Timeline contains duplicate resource identities: "
            f"{duplicated_resources[:3]}"
        )
    dated = resources["year"].dropna().astype(int)
    if dated.empty:
        raise ResearchBundleError("Research timeline contains no dated resources")
    summary = ResearchFrontierSummary(
        resource_count=len(resources),
        dated_count=int(resources["year"].notna().sum()),
        undated_count=int(resources["year"].isna().sum()),
        high_project_impact_count=int(
            (resources["project_impact_score"] >= high_impact_threshold).sum()
        ),
        min_year=int(dated.min()),
        max_year=int(dated.max()),
        frontier_technology_count=len(frontier_ids),
        historical_technology_count=len(technology_history),
        cumulative_gap_count=len(gaps_all),
        frontier_gap_count=len(gap_frontier_ids),
        required_resolution_gap_count=int(gaps_all["required_resolution"].sum()),
        delta_row_count=len(delta),
        delta_unique_source_count=int(resources["delta_linked"].sum()),
        legacy_row_count=len(legacy),
        opportunity_branch_count=len(opportunities),
    )
    _compare_derived_counts(manifest, summary)

    if not bool(
        resources["primary_ingredient_id"].map(lambda value: value in INGREDIENTS).all()
    ):
        raise ResearchBundleError("Timeline contains an unknown primary ingredient")
    numeric_impact = pd.to_numeric(resources["project_impact_score"], errors="coerce")
    if numeric_impact.isna().any() or not numeric_impact.map(math.isfinite).all():
        raise ResearchBundleError("Timeline contains a non-finite project impact score")
    if not numeric_impact.between(0, 100, inclusive="both").all():
        raise ResearchBundleError("Timeline project impact score is outside 0-100")

    return ResearchFrontierSnapshot(
        root=root_path,
        manifest=manifest,
        resources=resources,
        source_master=master.copy(),
        technology_history=technology_history,
        technology_frontier_ids=frontier_ids,
        gaps_all=gaps_all,
        gap_frontier_ids=gap_frontier_ids,
        opportunities=opportunities.copy(),
        source_delta=delta.copy(),
        legacy_crosswalk=legacy.copy(),
        boundary_skin=boundary_skin,
        summary=summary,
    )
