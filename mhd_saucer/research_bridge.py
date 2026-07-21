from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

import pandas as pd

from mhd_saucer.research_frontier import (
    INGREDIENTS,
    ResearchFrontierSnapshot,
)


SYSTEM_INGREDIENT_IDS = tuple(key for key in INGREDIENTS if key != "U00")

# These are recipe/candidate fields, not Streamlit widget names.  The two
# legacy aliases at the bottom remain supported for callers that created
# sidecars before the recipe schema was audited.
CANDIDATE_ROLE_INGREDIENTS: dict[str, tuple[str, ...]] = {
    "prototype_scale": ("I08", "I11"),
    "diameter_m": ("I08", "I11"),
    "test_goal": ("I01", "I08", "I12"),
    "target_pressure_Pa": ("I01", "I08"),
    "pressure_Pa": ("I01", "I08"),
    "plasma_method": ("I02", "I03", "I04", "I07"),
    "magnetic_system": ("I06", "I07"),
    "current_drive": ("I05", "I07"),
    "power_architecture": ("I09", "I10", "I11"),
    "measurement_snr": ("I12",),
    "b_odd_force_N": ("I01", "I12"),
    "authoritative_checkout_status": ("I12",),
    # Optional caller-supplied choice.  It is not part of the stable recipe
    # export, but accepting it lets a workflow attach its measurement preset.
    "measurement_key": ("I12",),
    # Backwards-compatible pre-audit aliases.
    "pressure_target": ("I01", "I08"),
    "measurement_setup": ("I12",),
}


@dataclass(frozen=True)
class _ChoiceResearchTarget:
    ingredient_ids: tuple[str, ...]
    technology_ids: tuple[str, ...] = ()


# Explicit crosswalks are deliberately conservative.  Every technology ID is
# an existing record in the bundled atlas with a direct mechanism or package
# relationship to the named preset.  Idealized presets intentionally have no
# technology IDs: that absence is useful research context and must not be
# mistaken for empirical support.
CANDIDATE_CHOICE_RESEARCH_TARGETS: dict[str, dict[str, _ChoiceResearchTarget]] = {
    "plasma_method": {
        "unseeded_ehd": _ChoiceResearchTarget(
            ("I01", "I02", "I03", "I05", "I08"),
            (
                "V3-I02-PCPG-NAI-2021",
                "V3-I03-AIRION-AGE",
                "I05-CORONA-AMB001",
                "I01-GRID-AMB007",
                "I08-MULTI-AMB007",
            ),
        ),
        "ns_dbd": _ChoiceResearchTarget(
            (
                "I01",
                "I02",
                "I03",
                "I04",
                "I05",
                "I07",
                "I08",
                "I09",
                "I10",
                "I12",
            ),
            (
                "I02-DBD-HYBRID",
                "I03-HUMID-VDBD",
                "I04-DBD-HYBRID",
                "I05-DBD-TANG",
                "I07-TANG-PASSIVEFIELD",
                "I08-V9-ACDBD-0P3536",
                "I09-TANG-LOAD",
                "I10-TANG-FAIL",
                "I12-TANG-MODEL",
            ),
        ),
        "rf_assisted_seeded": _ChoiceResearchTarget(
            ("I02", "I03", "I04", "I05", "I07", "I09", "I10", "I12"),
            (
                "I02-SRR-ARGON",
                "I04-RF-LUO",
                "I04-SEED-K2025",
                "I07-LUO-RFSWEEP",
                "I12-PLASMA-OBSERVER",
            ),
        ),
        "potassium_seeded_hot_air": _ChoiceResearchTarget(
            (
                "I01",
                "I02",
                "I04",
                "I05",
                "I07",
                "I08",
                "I09",
                "I10",
                "I11",
                "I12",
            ),
            (
                "I01-PACKAGE-HOTMODEL",
                "I04-SEED-K2025",
                "I04-SEED-AVCO10",
                "I07-ZHU-METROLOGY",
                "I08-NISHIHARA-MHD",
                "I10-AVCO-ENDURANCE",
                "I10-AVCO-DENSITY",
            ),
        ),
        "arc_seeded_mhd": _ChoiceResearchTarget(
            (
                "I01",
                "I02",
                "I04",
                "I05",
                "I07",
                "I08",
                "I09",
                "I10",
                "I11",
                "I12",
            ),
            (
                "I01-PACKAGE-HOTMODEL",
                "I04-V9-LUIS-50MBAR",
                "V5-I04-ARC-SIGMA-10KS",
                "V5-I05-DIRECT-ARC-250A",
                "V3-I07-MEESST-HEAT",
                "I10-AVCO-ENDURANCE",
            ),
        ),
        "ideal_manual": _ChoiceResearchTarget(("I02", "I03", "I04", "I07")),
    },
    "magnetic_system": {
        "ndfeb_halbach": _ChoiceResearchTarget(
            ("I06", "I07", "I10", "I11", "I12"),
            (
                "I06-PM-AMTC12",
                "I06-PM-COOLEY80",
                "I06-PM-VARGAP15",
                "I06-PM-OPEN236",
                "I07-HALBACH12-FIELD",
                "I12-HALBACH-DRIFT",
            ),
        ),
        "resistive_coil": _ChoiceResearchTarget(
            ("I06", "I07", "I09", "I10", "I11", "I12"),
            ("I06-HYBRID-SCH36", "I06-HYBRID45", "I10-MAG45-LOAD"),
        ),
        "pulsed_copper_coil": _ChoiceResearchTarget(
            ("I06", "I07", "I09", "I10", "I11", "I12"),
            (
                "I06-PULSE100",
                "I07-PULSED100T",
                "I09-MAXWELL3400",
                "I12-PULSER-JITTER",
            ),
        ),
        "hts_superconducting": _ChoiceResearchTarget(
            ("I06", "I07", "I09", "I10", "I11", "I12"),
            (
                "I06-V9-HTS-AFMPD-1T",
                "I06-SC-REBCO94",
                "I06-V8-MAGNUM-PSI",
                "V3-I06-CFRP-SUPPORT",
                "V3-I07-MEESST-HTS",
                "I10-V8-SHI-RDK400B-F50",
                "I12-MAG-PROTECTION",
            ),
        ),
        "ideal_field": _ChoiceResearchTarget(("I06", "I07")),
    },
    "current_drive": {
        "direct_electrodes": _ChoiceResearchTarget(
            ("I05", "I07", "I09", "I10", "I12"),
            ("I05-V9-AFMPD-CURRENTMAP", "V5-I05-DIRECT-ARC-250A"),
        ),
        "segmented_electrodes": _ChoiceResearchTarget(
            ("I05", "I07", "I09", "I10", "I12"),
            ("I05-V9-NASA-1ATM-SEGMENTED", "I05-V9-AFAPL-LEAK50"),
        ),
        "inductive_drive": _ChoiceResearchTarget(
            ("I02", "I04", "I05", "I07", "I08", "I09", "I12"),
            ("I05-V9-CAPACITIVE-MHD", "I08-V9-ELECTRODELESS-MHD-LOOP"),
        ),
        "ideal_current_drive": _ChoiceResearchTarget(("I05", "I07")),
    },
    "power_architecture": {
        "tethered_external": _ChoiceResearchTarget(
            ("I09", "I10", "I11", "I12"),
            (
                "I09-NASA-EAD-CVT",
                "I09-SIC-DAB",
                "I09-GAN-FAST",
                "I10-SIC-LOSS",
            ),
        ),
        "onboard_battery": _ChoiceResearchTarget(
            ("I09", "I10", "I11", "I12"),
            ("I09-LIION", "V3-I09-X57-PACK", "I11-STRUCT-BAT24"),
        ),
        "onboard_pulse": _ChoiceResearchTarget(
            ("I09", "I10", "I11", "I12"),
            (
                "I09-MAXWELL3400",
                "I09-PFL15GW",
                "V3-I09-PFL-MARX-2024",
                "I10-MAXWELL-THERMAL",
                "I12-PULSER-JITTER",
            ),
        ),
        "hybrid_tether_capacitor": _ChoiceResearchTarget(
            ("I09", "I10", "I11", "I12"),
            (
                "I09-NASA-EAD-CVT",
                "I09-SIC-DAB",
                "I09-MAXWELL3400",
                "V3-I09-HESS-2KW",
                "I10-MAXWELL-THERMAL",
            ),
        ),
        "ideal_external": _ChoiceResearchTarget(("I09",)),
    },
    "measurement_setup": {
        "precision_load_cell": _ChoiceResearchTarget(
            ("I01", "I08", "I12"),
            ("V3-I12-DIRECT-FORCE-2025", "I12-FORCE-FUSION"),
        ),
        "pendulum_balance": _ChoiceResearchTarget(
            ("I01", "I08", "I12"),
            ("I12-V9-SC-AFMPD-BALANCE", "I12-FORCE-FUSION"),
        ),
        "rugged_scale": _ChoiceResearchTarget(
            ("I01", "I08", "I12"), ("I12-FORCE-FUSION",)
        ),
        # Visual observation has no defensible metrology record in the atlas.
        "coarse_hover_observation": _ChoiceResearchTarget(("I01", "I08", "I12")),
    },
}


CANDIDATE_CHOICE_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "plasma_method": ("plasma_method",),
    "magnetic_system": ("magnetic_system",),
    "current_drive": ("current_drive",),
    "power_architecture": ("power_architecture",),
    "measurement_setup": ("measurement_key", "measurement_setup"),
}

UNRESOLVED_PATTERNS: tuple[tuple[re.Pattern[str], tuple[str, ...]], ...] = (
    (re.compile(r"force|thrust|lift|pressure|momentum", re.I), ("I01", "I08")),
    (
        re.compile(
            r"(?:^|[_\s-])(?:ion|ions|ionization|plasma|electron|electrons|charge)(?:$|[_\s-])",
            re.I,
        ),
        ("I02", "I03"),
    ),
    (re.compile(r"sigma|conductiv|resistiv|mobility", re.I), ("I04",)),
    (re.compile(r"current|terminal|electrode|return", re.I), ("I05",)),
    (re.compile(r"magnet|field|\bB[_\s-]", re.I), ("I06",)),
    (re.compile(r"overlap|coupling|interaction|j.?x.?b", re.I), ("I07",)),
    (re.compile(r"flow|diffuser|recovery", re.I), ("I08",)),
    (re.compile(r"power|energy|voltage|converter|storage", re.I), ("I09",)),
    (re.compile(r"thermal|heat|cool|duration|duty", re.I), ("I10",)),
    (re.compile(r"mass|volume|structure|package|install", re.I), ("I11",)),
    (re.compile(r"diagnostic|control|artifact|uncertain|sensor", re.I), ("I12",)),
)


@dataclass(frozen=True)
class CandidateSelectionResearchMatch:
    candidate_field: str
    candidate_value: str
    canonical_choice: str
    ingredient_ids: tuple[str, ...]
    technology_ids: tuple[str, ...]
    frontier_technology_ids: tuple[str, ...]
    technology_families: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_field": self.candidate_field,
            "candidate_value": self.candidate_value,
            "canonical_choice": self.canonical_choice,
            "ingredient_ids": list(self.ingredient_ids),
            "technology_ids": list(self.technology_ids),
            "frontier_technology_ids": list(self.frontier_technology_ids),
            "technology_families": list(self.technology_families),
        }


@dataclass(frozen=True)
class CandidateResearchContext:
    ingredient_ids: tuple[str, ...]
    unresolved_ingredient_ids: tuple[str, ...]
    frontier_technology_count: int
    historical_technology_count: int
    required_gap_count: int
    high_project_impact_source_count: int
    authority_label: str = "DISPLAY_ONLY_RESEARCH_CONTEXT"
    solver_values_changed: bool = False
    credited_mhd_force_N: float = 0.0
    matched_technology_ids: tuple[str, ...] = ()
    matched_frontier_technology_ids: tuple[str, ...] = ()
    matched_technology_families: tuple[str, ...] = ()
    candidate_selection_matches: tuple[CandidateSelectionResearchMatch, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "authority_label": self.authority_label,
            "solver_values_changed": self.solver_values_changed,
            "credited_mhd_force_N": self.credited_mhd_force_N,
            "ingredient_ids": list(self.ingredient_ids),
            "unresolved_ingredient_ids": list(self.unresolved_ingredient_ids),
            "frontier_technology_count": self.frontier_technology_count,
            "historical_technology_count": self.historical_technology_count,
            "required_gap_count": self.required_gap_count,
            "high_project_impact_source_count": self.high_project_impact_source_count,
            "matched_historical_technology_count": len(self.matched_technology_ids),
            "matched_frontier_technology_count": len(
                self.matched_frontier_technology_ids
            ),
            "matched_technology_ids": list(self.matched_technology_ids),
            "matched_frontier_technology_ids": list(
                self.matched_frontier_technology_ids
            ),
            "matched_technology_families": list(self.matched_technology_families),
            "candidate_selection_matches": [
                match.to_dict() for match in self.candidate_selection_matches
            ],
        }


def _split_items(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return tuple(item.strip() for item in re.split(r"[;,|]", value) if item.strip())
    if isinstance(value, Iterable):
        return tuple(str(item).strip() for item in value if str(item).strip())
    return (str(value),)


def _has_candidate_value(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() not in {"", "nan", "none", "unavailable"}
    try:
        missing = pd.isna(value)
    except (TypeError, ValueError):
        return True
    try:
        return not bool(missing)
    except ValueError:
        return True


def _choice_key(value: object) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")
    aliases = {
        "nanosecond_dbd_thin_plasma_skin": "ns_dbd",
        "ndfeb_halbach_yoke": "ndfeb_halbach",
        "hts_superconducting_field_system": "hts_superconducting",
        "direct_faraday_electrodes": "direct_electrodes",
        "inductive_transformer_current_drive": "inductive_drive",
        "tethered_with_onboard_capacitor_buffer": "hybrid_tether_capacitor",
        "ideal_external_power_physics_sweep_only": "ideal_external",
        "rugged_scale_platform": "rugged_scale",
        "coarse_hover_visual_lift_observation": "coarse_hover_observation",
    }
    return aliases.get(text, text)


def _candidate_choice_targets(
    candidate: Mapping[str, Any],
) -> tuple[tuple[str, str, str, _ChoiceResearchTarget], ...]:
    selected: list[tuple[str, str, str, _ChoiceResearchTarget]] = []
    for canonical_field, aliases in CANDIDATE_CHOICE_FIELD_ALIASES.items():
        for candidate_field in aliases:
            value = candidate.get(candidate_field)
            if not _has_candidate_value(value):
                continue
            choice = _choice_key(value)
            target = CANDIDATE_CHOICE_RESEARCH_TARGETS[canonical_field].get(choice)
            if target is not None:
                selected.append((candidate_field, str(value), choice, target))
            break
    return tuple(selected)


def candidate_selection_research_matches(
    snapshot: ResearchFrontierSnapshot,
    candidate: Mapping[str, Any],
) -> tuple[CandidateSelectionResearchMatch, ...]:
    """Resolve preset-specific, display-only analogs in the research atlas."""

    history = snapshot.technology_history
    by_id = history.set_index("technology_id", drop=False)
    matches: list[CandidateSelectionResearchMatch] = []
    for candidate_field, value, choice, target in _candidate_choice_targets(candidate):
        technology_ids = tuple(
            technology_id
            for technology_id in target.technology_ids
            if technology_id in by_id.index
        )
        frontier_ids = tuple(
            technology_id
            for technology_id in technology_ids
            if bool(by_id.at[technology_id, "frontier_membership"])
        )
        families = tuple(
            dict.fromkeys(
                str(by_id.at[technology_id, "technology_family"])
                for technology_id in technology_ids
            )
        )
        matches.append(
            CandidateSelectionResearchMatch(
                candidate_field=candidate_field,
                candidate_value=value,
                canonical_choice=choice,
                ingredient_ids=target.ingredient_ids,
                technology_ids=technology_ids,
                frontier_technology_ids=frontier_ids,
                technology_families=families,
            )
        )
    return tuple(matches)


def ingredient_ids_for_unresolved_fields(fields: object) -> tuple[str, ...]:
    matched: set[str] = set()
    for field in _split_items(fields):
        for pattern, ingredient_ids in UNRESOLVED_PATTERNS:
            if pattern.search(field):
                matched.update(ingredient_ids)
    return tuple(key for key in SYSTEM_INGREDIENT_IDS if key in matched)


def ingredient_ids_for_candidate(candidate: Mapping[str, Any]) -> tuple[str, ...]:
    selected: set[str] = set()
    for field, ingredient_ids in CANDIDATE_ROLE_INGREDIENTS.items():
        value = candidate.get(field)
        if _has_candidate_value(value):
            selected.update(ingredient_ids)
    for _, _, _, target in _candidate_choice_targets(candidate):
        selected.update(target.ingredient_ids)
    selected.update(
        ingredient_ids_for_unresolved_fields(
            candidate.get("authoritative_unresolved_fields")
        )
    )
    if not selected:
        selected.update(SYSTEM_INGREDIENT_IDS)
    return tuple(key for key in SYSTEM_INGREDIENT_IDS if key in selected)


def build_candidate_research_context(
    snapshot: ResearchFrontierSnapshot,
    candidate: Mapping[str, Any],
) -> CandidateResearchContext:
    ingredient_ids = ingredient_ids_for_candidate(candidate)
    unresolved_ids = ingredient_ids_for_unresolved_fields(
        candidate.get("authoritative_unresolved_fields")
    )
    summary = snapshot.ingredient_summary()
    selected = summary[summary["ingredient_id"].isin(ingredient_ids)]
    high_project_impact_threshold = int(
        snapshot.manifest["impact_semantics"]["high_project_impact_threshold"]
    )
    high_impact_resources = snapshot.resources_for(
        ingredient_ids,
        ingredient_assignment="all_linked",
        minimum_project_impact=high_project_impact_threshold,
    )
    choice_matches = candidate_selection_research_matches(snapshot, candidate)
    matched_technology_ids = tuple(
        dict.fromkeys(
            technology_id
            for match in choice_matches
            for technology_id in match.technology_ids
        )
    )
    matched_frontier_ids = tuple(
        dict.fromkeys(
            technology_id
            for match in choice_matches
            for technology_id in match.frontier_technology_ids
        )
    )
    matched_families = tuple(
        dict.fromkeys(
            family for match in choice_matches for family in match.technology_families
        )
    )
    return CandidateResearchContext(
        ingredient_ids=ingredient_ids,
        unresolved_ingredient_ids=unresolved_ids,
        frontier_technology_count=int(selected["frontier_technology_count"].sum()),
        historical_technology_count=int(selected["historical_technology_count"].sum()),
        required_gap_count=int(selected["required_gap_count"].sum()),
        high_project_impact_source_count=len(high_impact_resources),
        matched_technology_ids=matched_technology_ids,
        matched_frontier_technology_ids=matched_frontier_ids,
        matched_technology_families=matched_families,
        candidate_selection_matches=choice_matches,
    )


def top_exact_gaps_for_candidate(
    snapshot: ResearchFrontierSnapshot,
    candidate: Mapping[str, Any],
    *,
    limit: int = 6,
) -> pd.DataFrame:
    ingredient_ids = set(ingredient_ids_for_candidate(candidate))
    unresolved_ids = set(
        ingredient_ids_for_unresolved_fields(
            candidate.get("authoritative_unresolved_fields")
        )
    )
    frame = snapshot.gaps_all[
        snapshot.gaps_all["ingredient_id"].isin(ingredient_ids)
        & snapshot.gaps_all["required_resolution"]
    ].copy()
    if frame.empty:
        return frame
    frame["unresolved_field_match"] = frame["ingredient_id"].isin(unresolved_ids)
    frame["selection_priority"] = (
        frame["unresolved_field_match"].astype(int) * 4
        + frame["frontier_membership"].astype(int) * 2
        + frame["required_resolution"].astype(int)
    )
    frame = frame.sort_values(
        ["selection_priority", "ingredient_id", "gap_id"],
        ascending=[False, True, True],
    )
    return frame.head(max(1, int(limit))).reset_index(drop=True)


def candidate_research_sidecar(
    snapshot: ResearchFrontierSnapshot,
    candidate: Mapping[str, Any],
) -> dict[str, Any]:
    # Imported lazily to keep the research mapping layer independent of the
    # stable candidate-role bridge.  The translation is an audit and never a
    # path back into PrototypeConfig.
    from mhd_saucer.research_inference import (
        build_candidate_research_translation,
    )

    context = build_candidate_research_context(snapshot, candidate)
    translation = build_candidate_research_translation(snapshot, candidate)
    gaps = top_exact_gaps_for_candidate(snapshot, candidate)
    return {
        "schema_version": "1.0.0",
        "candidate_id": str(candidate.get("design_id") or "unidentified_candidate"),
        "research_bundle_id": str(snapshot.manifest.get("bundle_id", "unknown")),
        "research_bundle_content_sha256": str(
            snapshot.manifest.get("bundle_content_sha256")
            or snapshot.manifest.get("research_bundle_content_sha256")
            or "unknown"
        ),
        "research_context": context.to_dict(),
        "research_translation": translation.to_dict(),
        "exact_gaps": [
            {
                "gap_id": row["gap_id"],
                "ingredient_id": row["ingredient_id"],
                "missing_property": row["exact_missing_property"],
                "resolution": row["exact_search_target_or_measurement"],
                "stop_condition": row["stop_condition"],
                "frontier_membership": bool(row["frontier_membership"]),
            }
            for row in gaps.to_dict(orient="records")
        ],
        "scientific_guardrails": {
            "production_outcome": "real_diagnostic_data_required",
            "physical_build_state": "locked_not_authorized",
            "calculation_authority": False,
            "credited_MHD_force_N": 0.0,
        },
    }
