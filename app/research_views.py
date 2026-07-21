from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Iterable, Literal, Mapping

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.ui_components import badge_html, cockpit_card_html, section_header_html
from mhd_saucer.research_bridge import (
    build_candidate_research_context,
    candidate_research_sidecar,
    ingredient_ids_for_unresolved_fields,
    top_exact_gaps_for_candidate,
)
from mhd_saucer.research_frontier import (
    INGREDIENTS,
    ResearchFrontierSnapshot,
)
from mhd_saucer.research_inference import (
    MODEL_INFERENCE_LIMITATIONS,
    PARAMETER_GROUPS,
    audit_dataframe,
    build_candidate_research_translation,
    preset_default_audits,
    preset_translation_inventory,
    translation_coverage_matrix,
)
from mhd_saucer.presets import load_all_presets


EVIDENCE_COLORS = {
    "Parameter-setting": "#38bdf8",
    "High-decision": "#2dd4bf",
    "Accepted full text": "#a78bfa",
    "Accepted metadata": "#f59e0b",
    "Candidate or lead": "#64748b",
}

INGREDIENT_COLORS = {
    "I01": "#38bdf8",
    "I02": "#22d3ee",
    "I03": "#2dd4bf",
    "I04": "#34d399",
    "I05": "#a3e635",
    "I06": "#facc15",
    "I07": "#fb923c",
    "I08": "#fb7185",
    "I09": "#e879f9",
    "I10": "#c084fc",
    "I11": "#818cf8",
    "I12": "#60a5fa",
    "U00": "#64748b",
}

DECADE_ORDER = (
    "pre-1950",
    "1950s",
    "1960s",
    "1970s",
    "1980s",
    "1990s",
    "2000s",
    "2010s",
    "2020s",
    "Undated",
)


def project_impact_marker_size(value: object) -> float:
    try:
        score = min(100.0, max(0.0, float(value)))
    except (TypeError, ValueError):
        score = 0.0
    return 6.0 + 18.0 * math.pow(score / 100.0, 1.15)


def decade_label(year: object) -> str:
    if year is None or pd.isna(year):
        return "Undated"
    numeric = int(year)
    if numeric < 1950:
        return "pre-1950"
    return f"{numeric // 10 * 10}s"


def evidence_range_text(low: object, high: object) -> str:
    low_value = None if pd.isna(low) else float(low)
    high_value = None if pd.isna(high) else float(high)
    if low_value is None and high_value is None:
        return "unavailable"
    if low_value is None:
        return f"{high_value:.6g}"
    if high_value is None:
        return f"{low_value:.6g}"
    if math.isclose(low_value, high_value, rel_tol=0.0, abs_tol=1e-15):
        return f"{low_value:.6g}"
    return f"{low_value:.6g} to {high_value:.6g}"


def _stable_jitter(resource_id: object) -> float:
    digest = hashlib.sha256(str(resource_id).encode("utf-8")).digest()
    return ((int.from_bytes(digest[:2], "big") / 65535.0) - 0.5) * 0.44


def _split_ingredient_ids(value: object) -> tuple[str, ...]:
    return tuple(item.strip() for item in str(value or "").split(";") if item.strip())


def _resource_ingredient_assignments(
    resources: pd.DataFrame,
    *,
    ingredient_assignment: Literal["all_linked", "primary"] = "all_linked",
    selected_ingredient_ids: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Return one row per displayed resource-to-ingredient assignment."""

    if ingredient_assignment not in {"all_linked", "primary"}:
        raise ValueError("ingredient_assignment must be 'all_linked' or 'primary'")
    selected = None if selected_ingredient_ids is None else set(selected_ingredient_ids)
    frame = resources.copy()
    if ingredient_assignment == "primary":
        frame["ingredient_id"] = frame["primary_ingredient_id"]
    else:
        frame["ingredient_id"] = frame["ingredient_ids"].map(_split_ingredient_ids)
        frame = frame.explode("ingredient_id")
    if selected is not None:
        frame = frame[frame["ingredient_id"].isin(selected)]
    frame["ingredient_assignment_is_primary"] = (
        frame["ingredient_id"] == frame["primary_ingredient_id"]
    )
    return frame.reset_index(drop=True)


def coverage_matrix_data(
    resources: pd.DataFrame,
    *,
    high_impact_threshold: int = 60,
    ingredient_assignment: Literal["all_linked", "primary"] = "all_linked",
    selected_ingredient_ids: Iterable[str] | None = None,
) -> pd.DataFrame:
    frame = _resource_ingredient_assignments(
        resources,
        ingredient_assignment=ingredient_assignment,
        selected_ingredient_ids=selected_ingredient_ids,
    )
    if frame.empty:
        return pd.DataFrame(
            columns=[
                "ingredient_id",
                "decade",
                "source_count",
                "project_impact_total",
                "high_impact_count",
            ]
        )
    frame["decade"] = frame["year"].map(decade_label)
    grouped = (
        frame.groupby(["ingredient_id", "decade"], dropna=False)
        .agg(
            source_count=("resource_id", "size"),
            project_impact_total=("project_impact_score", "sum"),
            high_impact_count=(
                "project_impact_score",
                lambda values: int((values >= high_impact_threshold).sum()),
            ),
        )
        .reset_index()
    )
    return grouped


def research_timeline_figure(
    resources: pd.DataFrame,
    *,
    ingredient_assignment: Literal["all_linked", "primary"] = "all_linked",
    selected_ingredient_ids: Iterable[str] | None = None,
) -> go.Figure:
    figure = go.Figure()
    ingredient_ids = [key for key in INGREDIENTS if key != "U00"] + ["U00"]
    lane_map = {
        key: len(ingredient_ids) - index for index, key in enumerate(ingredient_ids)
    }
    assignments = _resource_ingredient_assignments(
        resources,
        ingredient_assignment=ingredient_assignment,
        selected_ingredient_ids=selected_ingredient_ids,
    )
    dated = assignments[assignments["year"].notna()].copy()
    dated["lane_y"] = [
        lane_map[ingredient_id] + _stable_jitter(f"{resource_id}:{ingredient_id}")
        for ingredient_id, resource_id in zip(
            dated["ingredient_id"], dated["resource_id"], strict=True
        )
    ]
    for evidence, color in EVIDENCE_COLORS.items():
        subset = dated[dated["evidence_status"] == evidence]
        if subset.empty:
            continue
        customdata = list(
            zip(
                subset["title"],
                subset["authors"],
                subset["resource_id"],
                subset["project_impact_score"],
                subset["impact_reason"],
                subset["ingredient_mapping_basis"],
                subset["ingredient_id"],
                subset["primary_ingredient_id"],
                subset["ingredient_ids"],
            )
        )
        figure.add_trace(
            go.Scattergl(
                x=subset["year"].astype(int),
                y=subset["lane_y"],
                mode="markers",
                name=evidence,
                marker={
                    "size": [
                        project_impact_marker_size(value)
                        for value in subset["project_impact_score"]
                    ],
                    "color": color,
                    "opacity": 0.72,
                    "line": {"width": 0.5, "color": "#071019"},
                },
                customdata=customdata,
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "%{x} · %{customdata[2]}<br>"
                    "%{customdata[1]}<br>"
                    "Project impact: %{customdata[3]}/100<br>"
                    "%{customdata[4]}<br>"
                    "Displayed lane: %{customdata[6]}<br>"
                    "Primary assignment: %{customdata[7]}<br>"
                    "All linked lanes: %{customdata[8]}<br>"
                    "Ingredient mapping: %{customdata[5]}"
                    "<extra>%{fullData.name}</extra>"
                ),
            )
        )
    figure.update_layout(
        title=(
            "Scientific resources by year and linked prototype ingredient"
            if ingredient_assignment == "all_linked"
            else "Scientific resources by year and primary ingredient assignment"
        ),
        xaxis_title="Publication or report year",
        yaxis={
            "title": "",
            "tickmode": "array",
            "tickvals": [lane_map[key] for key in ingredient_ids],
            "ticktext": [f"{key}  {INGREDIENTS[key]}" for key in ingredient_ids],
            "gridcolor": "rgba(148,163,184,0.12)",
            "zeroline": False,
        },
        xaxis={
            "gridcolor": "rgba(148,163,184,0.12)",
            "rangeslider": {"visible": True, "thickness": 0.08},
        },
        legend={"orientation": "h", "y": 1.13, "x": 0},
        margin={"l": 225, "r": 28, "t": 94, "b": 64},
        height=720,
        hovermode="closest",
        plot_bgcolor="#0b121a",
        paper_bgcolor="#080d13",
        font={"color": "#dbeafe"},
    )
    return figure


def impact_coverage_figure(
    resources: pd.DataFrame,
    *,
    high_impact_threshold: int = 60,
    ingredient_assignment: Literal["all_linked", "primary"] = "all_linked",
    selected_ingredient_ids: Iterable[str] | None = None,
) -> go.Figure:
    matrix = coverage_matrix_data(
        resources,
        high_impact_threshold=high_impact_threshold,
        ingredient_assignment=ingredient_assignment,
        selected_ingredient_ids=selected_ingredient_ids,
    )
    ingredients = [key for key in INGREDIENTS if key != "U00"] + ["U00"]
    z: list[list[float]] = []
    text: list[list[str]] = []
    custom: list[list[list[int]]] = []
    for ingredient_id in ingredients:
        row_z: list[float] = []
        row_text: list[str] = []
        row_custom: list[list[int]] = []
        for decade in DECADE_ORDER:
            match = matrix[
                (matrix["ingredient_id"] == ingredient_id)
                & (matrix["decade"] == decade)
            ]
            if match.empty:
                count = impact = high = 0
            else:
                count = int(match.iloc[0]["source_count"])
                impact = int(match.iloc[0]["project_impact_total"])
                high = int(match.iloc[0]["high_impact_count"])
            row_z.append(impact)
            row_text.append(str(count) if count else "")
            row_custom.append([count, high])
        z.append(row_z)
        text.append(row_text)
        custom.append(row_custom)
    figure = go.Figure(
        data=go.Heatmap(
            z=z,
            x=list(DECADE_ORDER),
            y=[f"{key}  {INGREDIENTS[key]}" for key in ingredients],
            text=text,
            customdata=custom,
            texttemplate="%{text}",
            colorscale=[
                [0.0, "#111827"],
                [0.25, "#164e63"],
                [0.55, "#0e7490"],
                [0.8, "#22d3ee"],
                [1.0, "#f8fafc"],
            ],
            colorbar={"title": "Summed<br>project impact"},
            hovertemplate=(
                "%{y}<br>%{x}<br>Resource assignments: %{customdata[0]}<br>"
                f"High impact (≥{high_impact_threshold}): %{{customdata[1]}}<br>"
                "Summed project impact: %{z}<extra></extra>"
            ),
        )
    )
    figure.update_layout(
        title=(
            "Impact-weighted linked-ingredient coverage by decade (non-additive)"
            if ingredient_assignment == "all_linked"
            else "Impact-weighted primary-assignment coverage by decade"
        ),
        xaxis_title="Time period",
        yaxis_title="",
        height=620,
        margin={"l": 225, "r": 70, "t": 62, "b": 54},
        paper_bgcolor="#080d13",
        plot_bgcolor="#0b121a",
        font={"color": "#dbeafe"},
    )
    return figure


def ingredient_readiness_figure(summary: pd.DataFrame) -> go.Figure:
    main = summary[summary["ingredient_id"] != "U00"].copy()
    labels = main["ingredient_id"] + "  " + main["ingredient"]
    figure = go.Figure()
    figure.add_bar(
        y=labels,
        x=main["frontier_technology_count"],
        name="Reviewed frontier technologies",
        orientation="h",
        marker_color="#38bdf8",
    )
    figure.add_bar(
        y=labels,
        x=main["historical_technology_count"] - main["frontier_technology_count"],
        name="Additional research-history technologies",
        orientation="h",
        marker_color="#334155",
    )
    figure.add_scatter(
        y=labels,
        x=main["required_gap_count"],
        name="Required exact gaps",
        mode="markers+text",
        text=main["required_gap_count"],
        textposition="middle right",
        marker={"color": "#fb7185", "size": 10, "symbol": "diamond"},
    )
    figure.update_layout(
        title="Technology coverage and unresolved gaps by ingredient",
        barmode="stack",
        xaxis_title="Record or gap count",
        yaxis_title="",
        height=590,
        legend={"orientation": "h", "y": 1.13, "x": 0},
        margin={"l": 230, "r": 55, "t": 86, "b": 52},
        paper_bgcolor="#080d13",
        plot_bgcolor="#0b121a",
        font={"color": "#dbeafe"},
    )
    return figure


def _source_display_table(
    resources: pd.DataFrame, limit: int | None = 250
) -> pd.DataFrame:
    columns = [
        "resource_id",
        "year",
        "primary_ingredient_id",
        "ingredient_ids",
        "source_type",
        "evidence_status",
        "project_impact_score",
        "journal_impact_factor",
        "title",
        "authors",
        "doi",
        "url",
        "impact_reason",
        "ingredient_mapping_basis",
    ]
    frame = resources.sort_values(
        ["project_impact_score", "year", "title"],
        ascending=[False, False, True],
        na_position="last",
    )[columns]
    if limit is not None:
        frame = frame.head(limit)
    return frame.rename(
        columns={
            "resource_id": "Resource ID",
            "year": "Year",
            "primary_ingredient_id": "Ingredient",
            "ingredient_ids": "All ingredient lanes",
            "source_type": "Source type",
            "evidence_status": "Evidence status",
            "project_impact_score": "Project impact",
            "journal_impact_factor": "Journal impact factor (unavailable)",
            "title": "Source",
            "authors": "Authors",
            "doi": "DOI",
            "url": "Link",
            "impact_reason": "Why it matters",
            "ingredient_mapping_basis": "Ingredient mapping",
        }
    )


def render_research_summary(
    snapshot: ResearchFrontierSnapshot,
    *,
    show_page_link: bool = True,
) -> None:
    summary = snapshot.summary
    badges = [
        badge_html("Research corpus", f"{summary.resource_count:,} sources", "good"),
        badge_html(
            "Reviewed frontier",
            f"{summary.frontier_technology_count} technologies",
            "near",
        ),
        badge_html(
            "Research history",
            f"{summary.historical_technology_count} technologies",
        ),
        badge_html("Required gaps", str(summary.required_resolution_gap_count), "warn"),
        badge_html("MHD force credit", "0 N", "bad"),
    ]
    st.markdown(
        f'<div class="mhd-badge-row" style="margin:0.25rem 0 0.75rem;">{"".join(badges)}</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "The bundled frontier is research context only. It can expose sources, "
        "bounds, candidate technologies, and exact gaps, but it cannot change "
        "solver inputs or the accepted scientific state."
    )
    if show_page_link:
        try:
            st.page_link(
                "pages/1_Research_Atlas.py",
                label="Open the full Research Atlas",
                icon=":material/science:",
            )
        except Exception:
            st.caption("Full visualizer: Research Atlas page")


def render_candidate_research_context(
    snapshot: ResearchFrontierSnapshot,
    candidate: Mapping[str, Any],
) -> None:
    context = build_candidate_research_context(snapshot, candidate)
    translation = build_candidate_research_translation(snapshot, candidate)
    gaps = top_exact_gaps_for_candidate(snapshot, candidate, limit=6)
    ingredient_labels = [
        f"{ingredient_id} {INGREDIENTS[ingredient_id]}"
        for ingredient_id in context.ingredient_ids
    ]
    st.markdown(
        cockpit_card_html(
            "Research context - uncredited",
            f"{len(context.ingredient_ids)} ingredient lanes linked",
            {
                "Candidate-matched Atlas analogs": str(
                    len(context.matched_technology_ids)
                ),
                "Matched reviewed-frontier analogs": str(
                    len(context.matched_frontier_technology_ids)
                ),
                "Required exact gaps": str(context.required_gap_count),
                "High project-impact sources": str(
                    context.high_project_impact_source_count
                ),
                "MHD force credit": "0 N",
            },
            "Research annotations do not change this recipe's solver values or authoritative state.",
            "warn",
        ),
        unsafe_allow_html=True,
    )
    st.caption("Ingredient links: " + " · ".join(ingredient_labels))
    translation_badges = [
        badge_html(
            "Reported-range matches",
            str(translation.reported_bound_match_count),
            "good" if translation.reported_bound_match_count else "near",
        ),
        badge_html(
            "Capability overreach / below floor",
            str(translation.reported_bound_exceedance_count),
            "bad" if translation.reported_bound_exceedance_count else "good",
        ),
        badge_html(
            "No comparable bound",
            str(translation.no_comparable_bound_count),
            "warn" if translation.no_comparable_bound_count else "good",
        ),
        badge_html("Joined system point", "No", "bad"),
    ]
    st.markdown(
        f'<div class="mhd-badge-row" style="margin:0.35rem 0 0.7rem;">{"".join(translation_badges)}</div>',
        unsafe_allow_html=True,
    )
    if translation.reported_bound_exceedance_count:
        st.warning(
            "One or more exploratory values exceed a mapped capability bound or "
            "fall below a reported measurement floor. They remain sensitivity "
            "assumptions, not research-supported operating values."
        )
    st.markdown("**Research-to-model translation audit**")
    st.caption(
        "A numeric match means only that the quantity falls inside the cited "
        "component or state-specific range. It does not create a joined MHD "
        "operating point or calculation authority."
    )
    audit = audit_dataframe(translation)
    if not audit.empty:
        audit["evidence_range"] = audit.apply(
            lambda row: evidence_range_text(row["evidence_low"], row["evidence_high"]),
            axis=1,
        )
        audit["comparison"] = audit["comparison"].str.replace("_", " ").str.title()
        st.dataframe(
            audit[
                [
                    "choice_key",
                    "parameter_label",
                    "candidate_value",
                    "candidate_unit",
                    "evidence_range",
                    "evidence_unit",
                    "support_label",
                    "comparison",
                    "technology_id",
                    "operating_state",
                    "inference",
                    "missing_fields",
                ]
            ].rename(
                columns={
                    "choice_key": "Selected preset",
                    "parameter_label": "Quantity",
                    "candidate_value": "Current value",
                    "candidate_unit": "Current unit",
                    "evidence_range": "Reported range",
                    "evidence_unit": "Reported unit",
                    "support_label": "Evidence role",
                    "comparison": "Comparison",
                    "technology_id": "Technology ID",
                    "operating_state": "Operating state",
                    "inference": "Safe inference",
                    "missing_fields": "Still missing",
                }
            ),
            width="stretch",
            hide_index=True,
            height=min(520, 86 + len(audit) * 42),
        )
    with st.expander("Model-form limitations exposed by the research", expanded=False):
        st.dataframe(
            pd.DataFrame(MODEL_INFERENCE_LIMITATIONS).rename(
                columns={
                    "model_element": "Model element",
                    "ingredient_ids": "Ingredients",
                    "current_inference": "Current reduced-model inference",
                    "research_constraint": "Research constraint",
                    "status": "Status",
                }
            ),
            width="stretch",
            hide_index=True,
            height=370,
        )
    match_rows = []
    for match in context.candidate_selection_matches:
        match_rows.append(
            {
                "Recipe field": match.candidate_field,
                "Selected choice": match.candidate_value,
                "Research families": "; ".join(match.technology_families),
                "Atlas analogs": "; ".join(match.technology_ids),
                "Reviewed-frontier analogs": "; ".join(match.frontier_technology_ids),
            }
        )
    if match_rows:
        st.markdown("**Research analogs for the selected recipe technologies**")
        st.dataframe(
            pd.DataFrame(match_rows),
            width="stretch",
            hide_index=True,
            height=min(330, 54 + len(match_rows) * 42),
        )
        if not context.matched_technology_ids:
            st.caption(
                "The selected choices have no defensible empirical Atlas analog. "
                "No technology match is inferred for idealized presets."
            )
    if not gaps.empty:
        gap_display = gaps[
            [
                "gap_id",
                "ingredient_id",
                "exact_missing_property",
                "exact_search_target_or_measurement",
                "stop_condition",
                "frontier_membership",
            ]
        ].rename(
            columns={
                "gap_id": "Gap",
                "ingredient_id": "Ingredient",
                "exact_missing_property": "Exact missing property",
                "exact_search_target_or_measurement": "Resolution",
                "stop_condition": "Stop condition",
                "frontier_membership": "Reviewed frontier gap",
            }
        )
        st.dataframe(gap_display, width="stretch", hide_index=True, height=285)
    sidecar = candidate_research_sidecar(snapshot, candidate)
    st.download_button(
        "Download research-context sidecar",
        data=(json.dumps(sidecar, indent=2) + "\n").encode("utf-8"),
        file_name=(
            f"mhd_research_context_{candidate.get('design_id') or 'candidate'}.json"
        ),
        mime="application/json",
        key=f"research_sidecar_{candidate.get('design_id') or 'candidate'}",
    )


def render_measurement_gap_context(
    snapshot: ResearchFrontierSnapshot,
    unresolved_fields: object,
) -> None:
    ingredient_ids = ingredient_ids_for_unresolved_fields(unresolved_fields)
    if not ingredient_ids:
        st.caption(
            "No ingredient-specific research gap was inferred from the current "
            "authoritative unresolved-field list."
        )
        return
    gaps = snapshot.gaps_all[
        snapshot.gaps_all["ingredient_id"].isin(ingredient_ids)
        & snapshot.gaps_all["required_resolution"]
    ].copy()
    gaps = gaps.sort_values(
        ["frontier_membership", "ingredient_id", "gap_id"],
        ascending=[False, True, True],
    ).head(8)
    st.caption(
        "Research gap context for the authoritative unresolved fields. DPM remains "
        "the owner of experiment lifecycle and measurement acceptance."
    )
    st.dataframe(
        gaps[
            [
                "gap_id",
                "ingredient_id",
                "exact_missing_property",
                "exact_search_target_or_measurement",
                "stop_condition",
            ]
        ].rename(
            columns={
                "gap_id": "Gap",
                "ingredient_id": "Ingredient",
                "exact_missing_property": "Missing property",
                "exact_search_target_or_measurement": "Measurement/search target",
                "stop_condition": "Stop condition",
            }
        ),
        width="stretch",
        hide_index=True,
        height=310,
    )


def render_research_status(snapshot: ResearchFrontierSnapshot) -> None:
    summary = snapshot.summary
    st.markdown("**Bundled research frontier - separate from runtime authority**")
    st.dataframe(
        pd.DataFrame(
            [
                {"Field": "Bundle", "Value": snapshot.manifest["bundle_id"]},
                {
                    "Field": "Bundle content SHA-256",
                    "Value": snapshot.manifest["bundle_content_sha256"],
                },
                {"Field": "Role", "Value": "Display-only research context"},
                {
                    "Field": "Distinct timeline resources",
                    "Value": f"{summary.resource_count:,}",
                },
                {
                    "Field": "Crawl ledger / resolved resources",
                    "Value": (
                        f"{summary.delta_row_count:,} rows / "
                        f"{summary.delta_unique_source_count:,} resources"
                    ),
                },
                {
                    "Field": "Reviewed frontier technologies",
                    "Value": str(summary.frontier_technology_count),
                },
                {
                    "Field": "Research-history technologies",
                    "Value": str(summary.historical_technology_count),
                },
                {
                    "Field": "Required exact gaps",
                    "Value": str(summary.required_resolution_gap_count),
                },
                {"Field": "Solver authority", "Value": "None"},
                {"Field": "Credited MHD force", "Value": "0 N"},
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    st.warning(
        "The accepted-package registry remains the only runtime scientific authority. "
        "Showing a source or technology here is not evidence promotion."
    )


def _render_timeline_tab(snapshot: ResearchFrontierSnapshot) -> None:
    summary = snapshot.summary
    high_impact_threshold = snapshot.manifest["impact_semantics"][
        "high_project_impact_threshold"
    ]
    metric_columns = st.columns(5)
    metric_columns[0].metric("Resources", f"{summary.resource_count:,}")
    metric_columns[1].metric("Dated", f"{summary.dated_count:,}")
    metric_columns[2].metric("Undated", f"{summary.undated_count:,}")
    metric_columns[3].metric(
        f"High impact (≥{high_impact_threshold})",
        f"{summary.high_project_impact_count:,}",
    )
    metric_columns[4].metric(
        "Required gaps", f"{summary.required_resolution_gap_count}"
    )

    control_columns = st.columns([1.25, 1.7, 1.4, 1, 1])
    assignment_label = (
        control_columns[0].segmented_control(
            "Ingredient assignment",
            ["All linked ingredients", "Primary assignment only"],
            default="All linked ingredients",
            key="research_ingredient_assignment",
        )
        or "All linked ingredients"
    )
    ingredient_assignment = (
        "all_linked" if assignment_label == "All linked ingredients" else "primary"
    )
    ingredient_options = list(INGREDIENTS)
    selected_ingredients = control_columns[1].multiselect(
        "Ingredients",
        ingredient_options,
        default=ingredient_options,
        format_func=lambda key: f"{key} - {INGREDIENTS[key]}",
        key="research_ingredient_filter",
    )
    evidence_options = list(EVIDENCE_COLORS)
    selected_evidence = control_columns[2].multiselect(
        "Evidence status",
        evidence_options,
        default=evidence_options,
        key="research_evidence_filter",
    )
    minimum_impact = control_columns[3].slider(
        "Minimum project impact",
        min_value=0,
        max_value=100,
        value=0,
        step=5,
        key="research_impact_filter",
    )
    include_undated = control_columns[4].toggle(
        "Include undated",
        value=True,
        key="research_include_undated",
    )
    year_range = st.slider(
        "Timeline year range",
        min_value=summary.min_year,
        max_value=summary.max_year,
        value=(summary.min_year, summary.max_year),
        key="research_year_filter",
    )
    filtered = snapshot.resources_for(
        selected_ingredients,
        ingredient_assignment=ingredient_assignment,
        evidence_statuses=selected_evidence,
        minimum_project_impact=minimum_impact,
        year_range=year_range,
        include_undated=include_undated,
    )
    ingredient_assignments = _resource_ingredient_assignments(
        filtered,
        ingredient_assignment=ingredient_assignment,
        selected_ingredient_ids=selected_ingredients,
    )
    assignment_note = (
        f"{len(ingredient_assignments):,} linked ingredient assignments; lane and "
        "matrix counts are non-additive across ingredients."
        if ingredient_assignment == "all_linked"
        else "Primary assignments only; ingredient counts are additive."
    )
    st.caption(
        f"Showing {len(filtered):,} distinct resources of {summary.resource_count:,}. "
        f"{assignment_note} "
        f"High project impact is ≥{high_impact_threshold}. Circle size is project "
        "impact, not journal impact factor."
    )
    st.plotly_chart(
        research_timeline_figure(
            filtered,
            ingredient_assignment=ingredient_assignment,
            selected_ingredient_ids=selected_ingredients,
        ),
        width="stretch",
        config={"displaylogo": False, "scrollZoom": True},
    )
    st.plotly_chart(
        impact_coverage_figure(
            filtered,
            high_impact_threshold=high_impact_threshold,
            ingredient_assignment=ingredient_assignment,
            selected_ingredient_ids=selected_ingredients,
        ),
        width="stretch",
        config={"displaylogo": False},
    )
    st.markdown("**Filtered source register**")
    preview_limit = 250
    preview_count = min(len(filtered), preview_limit)
    st.caption(
        f"Previewing {preview_count:,} of {len(filtered):,} filtered records, sorted "
        "by project impact. The CSV export contains every filtered record. Source "
        "links are present only when the corpus includes a valid public HTTP(S) locator."
    )
    complete_register = _source_display_table(filtered, limit=None)
    st.download_button(
        "Download complete filtered source register",
        data=complete_register.to_csv(index=False).encode("utf-8"),
        file_name="mhd_research_source_register_filtered.csv",
        mime="text/csv",
        key="research_source_register_download",
    )
    st.dataframe(
        _source_display_table(filtered, limit=preview_limit),
        width="stretch",
        hide_index=True,
        height=520,
        column_config={"Link": st.column_config.LinkColumn("Link")},
    )


def _render_ingredient_workbench(snapshot: ResearchFrontierSnapshot) -> None:
    summary = snapshot.ingredient_summary()
    st.plotly_chart(
        ingredient_readiness_figure(summary),
        width="stretch",
        config={"displaylogo": False},
    )
    ingredient_id = st.selectbox(
        "Ingredient workbench",
        [key for key in INGREDIENTS if key != "U00"],
        format_func=lambda key: f"{key} - {INGREDIENTS[key]}",
        key="research_workbench_ingredient",
    )
    row = summary[summary["ingredient_id"] == ingredient_id].iloc[0]
    columns = st.columns(5)
    columns[0].metric(
        "Linked timeline sources",
        int(row["source_count"]),
        f"{int(row['primary_source_count'])} primary",
    )
    columns[1].metric("Reviewed technologies", int(row["frontier_technology_count"]))
    columns[2].metric("Technology history", int(row["historical_technology_count"]))
    columns[3].metric("Required gaps", int(row["required_gap_count"]))
    columns[4].metric(
        "Crawl allocation",
        (
            f"{row['recommended_crawl_share']:.0f}%"
            if pd.notna(row["recommended_crawl_share"])
            else "n/a"
        ),
    )
    dependencies = row["dependencies"] or "No upstream ingredient dependency"
    st.caption(f"Dependency chain: {dependencies}")

    frontier_tab, history_tab, gaps_tab = st.tabs(
        ["Reviewed frontier", "Research history", "Exact gaps"]
    )
    with frontier_tab:
        technologies = snapshot.technologies_for(ingredient_id, frontier_only=True)
        st.caption(
            "Reviewed frontier membership is context, not solver promotion. Values "
            "remain tied to their reported operating states and package fields."
        )
        st.dataframe(
            technologies[
                [
                    "technology_id",
                    "technology_family",
                    "exact_material_device_or_chemistry",
                    "evidence_tier",
                    "demonstrated_lower",
                    "demonstrated_central",
                    "demonstrated_upper",
                    "units",
                    "wall_power_or_energy",
                    "complete_mass",
                    "continuous_duration",
                    "rankability",
                    "missing_fields",
                ]
            ].rename(
                columns={
                    "technology_id": "Technology",
                    "technology_family": "Family",
                    "exact_material_device_or_chemistry": "Device / chemistry",
                    "evidence_tier": "Evidence tier",
                    "demonstrated_lower": "Demonstrated low",
                    "demonstrated_central": "Demonstrated central",
                    "demonstrated_upper": "Demonstrated high",
                    "units": "Units",
                    "wall_power_or_energy": "Wall power / energy",
                    "complete_mass": "Complete mass",
                    "continuous_duration": "Duration",
                    "rankability": "Rankability",
                    "missing_fields": "Missing fields",
                }
            ),
            width="stretch",
            hide_index=True,
            height=430,
        )
    with history_tab:
        technologies = snapshot.technologies_for(ingredient_id, frontier_only=False)
        st.caption(
            "These records preserve alternatives, comparators, bounds, transfers, "
            "and rejected or incomplete branches. They receive no automatic credit."
        )
        st.dataframe(
            technologies[
                [
                    "technology_id",
                    "technology_family",
                    "exact_material_device_or_chemistry",
                    "evidence_tier",
                    "operating_state",
                    "units",
                    "rankability",
                    "missing_fields",
                ]
            ].rename(
                columns={
                    "technology_id": "Technology",
                    "technology_family": "Family",
                    "exact_material_device_or_chemistry": "Device / chemistry",
                    "evidence_tier": "Evidence tier",
                    "operating_state": "Operating state",
                    "units": "Units",
                    "rankability": "Rankability",
                    "missing_fields": "Missing fields",
                }
            ),
            width="stretch",
            hide_index=True,
            height=430,
        )
    with gaps_tab:
        gaps = snapshot.gaps_for(ingredient_id, required_only=True)
        st.dataframe(
            gaps[
                [
                    "gap_id",
                    "technology_family",
                    "exact_missing_property",
                    "why_existing_evidence_is_insufficient",
                    "current_bound",
                    "possible_decision_change",
                    "exact_search_target_or_measurement",
                    "stop_condition",
                    "frontier_membership",
                ]
            ].rename(
                columns={
                    "gap_id": "Gap",
                    "technology_family": "Family",
                    "exact_missing_property": "Exact missing property",
                    "why_existing_evidence_is_insufficient": "Why evidence is insufficient",
                    "current_bound": "Current bound",
                    "possible_decision_change": "Possible decision change",
                    "exact_search_target_or_measurement": "Search / measurement target",
                    "stop_condition": "Stop condition",
                    "frontier_membership": "Reviewed frontier gap",
                }
            ),
            width="stretch",
            hide_index=True,
            height=490,
        )


def _render_portfolio(snapshot: ResearchFrontierSnapshot) -> None:
    frame = snapshot.opportunities.copy()
    for column in (
        "normalized_score",
        "EVSI",
        "EVPI",
        "recommended_crawl_share",
        "rank_central",
    ):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.sort_values(
        ["rank_central", "normalized_score"], ascending=[True, False]
    )
    st.markdown(
        "The portfolio ranks research by expected decision value, bottleneck risk, "
        "transfer probability, and effort. High literature volume alone does not "
        "make a branch engineering-ready."
    )
    chart = go.Figure(
        go.Bar(
            x=frame["normalized_score"],
            y=frame["branch_id"] + "  " + frame["research_branch"],
            orientation="h",
            marker={
                "color": frame["recommended_crawl_share"],
                "colorscale": "Turbo",
                "colorbar": {"title": "Crawl share %"},
            },
            customdata=list(
                zip(
                    frame["ingredient_ids"],
                    frame["EVSI"],
                    frame["portfolio_class"],
                    frame["promotion_condition"],
                    frame["stop_condition"],
                )
            ),
            hovertemplate=(
                "%{y}<br>Ingredients: %{customdata[0]}<br>"
                "Normalized score: %{x:.2f}<br>EVSI: %{customdata[1]:.3g}<br>"
                "%{customdata[2]}<br>Promotion: %{customdata[3]}<br>"
                "Stop: %{customdata[4]}<extra></extra>"
            ),
        )
    )
    chart.update_layout(
        title="Research opportunity portfolio",
        xaxis_title="Normalized decision-value score",
        yaxis={"autorange": "reversed"},
        height=650,
        margin={"l": 330, "r": 72, "t": 62, "b": 52},
        paper_bgcolor="#080d13",
        plot_bgcolor="#0b121a",
        font={"color": "#dbeafe"},
    )
    st.plotly_chart(chart, width="stretch", config={"displaylogo": False})
    st.dataframe(
        frame[
            [
                "rank_central",
                "branch_id",
                "ingredient_ids",
                "research_branch",
                "normalized_score",
                "EVSI",
                "recommended_crawl_share",
                "exact_search_targets",
                "promotion_condition",
                "stop_condition",
            ]
        ].rename(
            columns={
                "rank_central": "Rank",
                "branch_id": "Branch",
                "ingredient_ids": "Ingredients",
                "research_branch": "Research branch",
                "normalized_score": "Score",
                "recommended_crawl_share": "Crawl share %",
                "exact_search_targets": "Exact targets",
                "promotion_condition": "Promotion condition",
                "stop_condition": "Stop condition",
            }
        ),
        width="stretch",
        hide_index=True,
        height=500,
    )


def _render_model_translation(snapshot: ResearchFrontierSnapshot) -> None:
    """Show which research quantities do and do not constrain each preset."""

    st.markdown(
        "This view traces the reviewed technology records into the legacy "
        "exploratory model. A high cell means the quantity has a closer "
        "component analog; it does **not** mean the preset is a complete or "
        "accepted system. Every row still lacks a joined MHD operating point."
    )
    inventory = preset_translation_inventory(snapshot)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Mapped preset choices", len(inventory))
    c2.metric(
        "Target-relevant component links",
        int(inventory["target_relevant_component_count"].sum()),
    )
    c3.metric(
        "No-comparable-bound links",
        int(inventory["no_comparable_bound_count"].sum()),
    )
    c4.metric("Joined system points", 0)

    matrix = translation_coverage_matrix(snapshot)
    matrix["choice_label"] = (
        matrix["choice_family"].str.replace("_", " ").str.title()
        + " · "
        + matrix["choice_key"].str.replace("_", " ").str.title()
    )
    choice_order = list(dict.fromkeys(matrix["choice_label"]))
    score = matrix.pivot(
        index="choice_label", columns="parameter_group", values="support_score"
    ).reindex(index=choice_order, columns=PARAMETER_GROUPS)
    mapped = matrix.pivot(
        index="choice_label", columns="parameter_group", values="mapped"
    ).reindex(index=choice_order, columns=PARAMETER_GROUPS)
    support = matrix.pivot(
        index="choice_label", columns="parameter_group", values="support"
    ).reindex(index=choice_order, columns=PARAMETER_GROUPS)
    technology = matrix.pivot(
        index="choice_label", columns="parameter_group", values="technology_ids"
    ).reindex(index=choice_order, columns=PARAMETER_GROUPS)
    inference = matrix.pivot(
        index="choice_label", columns="parameter_group", values="inference"
    ).reindex(index=choice_order, columns=PARAMETER_GROUPS)
    cell_text = [
        [
            "-"
            if not bool(mapped.iloc[row, column])
            else str(int(score.iloc[row, column]))
            for column in range(len(PARAMETER_GROUPS))
        ]
        for row in range(len(choice_order))
    ]
    custom = [
        [
            [
                str(support.iloc[row, column]),
                str(technology.iloc[row, column]),
                str(inference.iloc[row, column]),
            ]
            for column in range(len(PARAMETER_GROUPS))
        ]
        for row in range(len(choice_order))
    ]
    figure = go.Figure(
        go.Heatmap(
            z=score.values,
            x=list(PARAMETER_GROUPS),
            y=choice_order,
            text=cell_text,
            texttemplate="%{text}",
            customdata=custom,
            zmin=0,
            zmax=3,
            colorscale=[
                [0.0, "#172033"],
                [0.32, "#475569"],
                [0.34, "#9a3412"],
                [0.65, "#f59e0b"],
                [0.67, "#0e7490"],
                [1.0, "#22d3ee"],
            ],
            colorbar={
                "title": "Evidence<br>proximity",
                "tickmode": "array",
                "tickvals": [0, 1, 2, 3],
                "ticktext": [
                    "No comparable",
                    "Model/cross-regime",
                    "Component only",
                    "Target-relevant component",
                ],
            },
            hovertemplate=(
                "%{y}<br>%{x}<br>%{customdata[0]}<br>"
                "Technology IDs: %{customdata[1]}<br>%{customdata[2]}<extra></extra>"
            ),
        )
    )
    figure.update_layout(
        title="Research-to-preset translation coverage",
        xaxis_title="Model quantity",
        yaxis_title="",
        height=max(660, 31 * len(choice_order)),
        margin={"l": 285, "r": 95, "t": 62, "b": 90},
        paper_bgcolor="#080d13",
        plot_bgcolor="#0b121a",
        font={"color": "#dbeafe"},
    )
    st.plotly_chart(figure, width="stretch", config={"displaylogo": False})
    st.caption(
        "Scale: 3 target-relevant component, 2 component-only, 1 model/cross-regime, "
        "0 no comparable bound. A dash means the quantity is outside that preset family's role."
    )

    st.markdown("**Current preset defaults versus reported like-quantity bounds**")
    defaults = preset_default_audits(snapshot, load_all_presets())
    if not defaults.empty:
        defaults["comparison"] = (
            defaults["comparison"].str.replace("_", " ").str.title()
        )
        defaults["reported_range"] = defaults.apply(
            lambda row: evidence_range_text(row["evidence_low"], row["evidence_high"]),
            axis=1,
        )
        st.dataframe(
            defaults[
                [
                    "choice_family",
                    "preset_label",
                    "parameter_label",
                    "candidate_value",
                    "candidate_unit",
                    "reported_range",
                    "evidence_unit",
                    "comparison",
                    "support_label",
                    "technology_id",
                    "operating_state",
                    "inference",
                ]
            ].rename(
                columns={
                    "choice_family": "Preset family",
                    "preset_label": "Preset",
                    "parameter_label": "Quantity",
                    "candidate_value": "Nominal preset",
                    "candidate_unit": "Preset unit",
                    "reported_range": "Reported range",
                    "evidence_unit": "Reported unit",
                    "comparison": "Comparison",
                    "support_label": "Evidence role",
                    "technology_id": "Technology ID",
                    "operating_state": "Operating state",
                    "inference": "Safe inference",
                }
            ),
            width="stretch",
            hide_index=True,
            height=520,
        )
        exceedances = defaults[defaults["comparison"] == "Above Reported Range"]
        if not exceedances.empty:
            st.warning(
                f"{len(exceedances)} mapped nominal preset comparisons are above "
                "their cited like-quantity range. They remain explicit sensitivity "
                "assumptions until a compatible promotion record exists."
            )

    st.markdown("**Reduced-model inference gaps**")
    st.dataframe(
        pd.DataFrame(MODEL_INFERENCE_LIMITATIONS).rename(
            columns={
                "model_element": "Model element",
                "ingredient_ids": "Ingredients",
                "current_inference": "Current reduced-model inference",
                "research_constraint": "What the research requires",
                "status": "Status",
            }
        ),
        width="stretch",
        hide_index=True,
        height=420,
    )
    st.error(
        "No reviewed record joins conductivity, current, field, interaction "
        "volume, wall power, complete mass, thermal rejection, and whole-device "
        "B/I-reversible force. Research-bounded values therefore remain "
        "sensitivity-only and credited MHD force remains 0 N."
    )


def _render_boundary_skin(snapshot: ResearchFrontierSnapshot) -> None:
    context = snapshot.boundary_skin
    with st.expander("Source document custody", expanded=False):
        st.caption(
            "Filenames and SHA-256 values identify the exact supplied documents. "
            "Page/section locators remain attached to each hypothesis below."
        )
        st.dataframe(
            pd.DataFrame(context["documents"]).rename(
                columns={
                    "source_filename": "Source filename",
                    "sha256": "SHA-256",
                    "title": "Document",
                    "version": "Version",
                    "date": "Date",
                    "pages": "Pages",
                    "status": "Evidence role",
                }
            ),
            width="stretch",
            hide_index=True,
        )
    claim_column, nonclaim_column = st.columns(2)
    with claim_column:
        st.markdown("**What the papers support testing**")
        for item in context["claim_scope"]:
            st.markdown(f"- {item}")
    with nonclaim_column:
        st.markdown("**What they do not establish**")
        for item in context["non_claims"]:
            st.markdown(f"- {item}")
    hypotheses = pd.DataFrame(context["hypotheses"])
    hypotheses["ingredient_ids"] = hypotheses["ingredient_ids"].map(";".join)
    if "source_locators" in hypotheses:
        hypotheses["source_locators"] = hypotheses["source_locators"].map("; ".join)
    st.markdown("**Boundary-interface hypothesis ledger**")
    st.dataframe(
        hypotheses.rename(
            columns={
                "ingredient_ids": "Ingredients",
                "observation": "Observation",
                "candidate_role": "Candidate role",
                "required_confirmation": "Required confirmation",
                "credit_state": "Research disposition",
                "source_locators": "Source locators",
            }
        ),
        width="stretch",
        hide_index=True,
        height=470,
    )
    sequence_column, guardrail_column = st.columns(2)
    with sequence_column:
        st.markdown("**Decision sequence**")
        for number, item in enumerate(context["decision_sequence"], start=1):
            st.markdown(f"{number}. {item}")
    with guardrail_column:
        st.markdown("**Program guardrails**")
        for item in context["program_guardrails"]:
            st.markdown(f"- {item}")
    st.warning(
        "Art's Parts remains a conditional material-test branch. It contributes no "
        "thrust, structure, magnet, or power credit to prototype candidates."
    )


def _render_source_audit(snapshot: ResearchFrontierSnapshot) -> None:
    """Expose every bundled ledger without granting it calculation authority."""

    frontier_technologies = snapshot.technology_history[
        snapshot.technology_history["frontier_membership"]
    ]
    frontier_gaps = snapshot.gaps_all[snapshot.gaps_all["frontier_membership"]]
    translation_inventory = preset_translation_inventory(snapshot)
    inventory = pd.DataFrame(
        [
            {
                "Dataset": "Identity-resolved timeline",
                "Rows": len(snapshot.resources),
                "Purpose": "Interactive source timeline and impact analysis",
            },
            {
                "Dataset": "Canonical source master",
                "Rows": len(snapshot.source_master),
                "Purpose": "Recovered canonical source identities and metadata",
            },
            {
                "Dataset": "Latest source delta",
                "Rows": len(snapshot.source_delta),
                "Purpose": "All crawl relationships, including excluded/duplicate audit rows",
            },
            {
                "Dataset": "Reviewed technology frontier",
                "Rows": len(frontier_technologies),
                "Purpose": "Reviewed display-only technology membership",
            },
            {
                "Dataset": "Technology research history",
                "Rows": len(snapshot.technology_history),
                "Purpose": "Cumulative alternatives, bounds, transfers, and rejected branches",
            },
            {
                "Dataset": "Reviewed exact gaps",
                "Rows": len(frontier_gaps),
                "Purpose": "Compact reviewed gap membership",
            },
            {
                "Dataset": "Cumulative exact gaps",
                "Rows": len(snapshot.gaps_all),
                "Purpose": "Complete gap and stop-condition ledger",
            },
            {
                "Dataset": "Research opportunity portfolio",
                "Rows": len(snapshot.opportunities),
                "Purpose": "Decision-value priorities and crawl allocation",
            },
            {
                "Dataset": "Legacy source crosswalk",
                "Rows": len(snapshot.legacy_crosswalk),
                "Purpose": "Identity reconciliation and recovered legacy value",
            },
            {
                "Dataset": "Boundary-interface documents",
                "Rows": len(snapshot.boundary_skin["documents"]),
                "Purpose": "Conditional Art's Parts and project-synthesis custody",
            },
            {
                "Dataset": "Research-to-model inference bindings",
                "Rows": int(translation_inventory["binding_count"].sum()),
                "Purpose": "Operating-state-aware audit links; never solver authority",
            },
        ]
    )
    st.markdown("**Bundled research inventory**")
    st.caption(
        "Every ledger below is hash-validated at load time. Downloads preserve the "
        "research snapshot for audit; none can set a solver value or authorize a build."
    )
    st.dataframe(inventory, width="stretch", hide_index=True)

    st.markdown("**Cross-tool evidence custody in this release**")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Tool / artifact": "Accepted MHD integration package",
                    "Present state": "Bundled and runtime-validated",
                    "Permitted use": "Sole scientific authority and numerical oracle",
                },
                {
                    "Tool / artifact": "V10 research corpus",
                    "Present state": "Bundled, identity-resolved, and hash-validated",
                    "Permitted use": "Sources, bounds, gaps, and audit-only translation",
                },
                {
                    "Tool / artifact": "Hover Closure planner",
                    "Present state": "Source and fresh-run/export workflow available",
                    "Permitted use": "New fixed-preset sensitivity studies only",
                },
                {
                    "Tool / artifact": "Historical Hover Closure continuation",
                    "Present state": "Sealed result/checkpoint artifacts not bundled",
                    "Permitted use": "Documentation is not reconstructed as runtime data",
                },
                {
                    "Tool / artifact": "Diagnostic Program Manager",
                    "Present state": "Request/adapter schemas only; execution result absent",
                    "Permitted use": "Generate requests; no measurement acceptance simulation",
                },
                {
                    "Tool / artifact": "B-002 Repository Analyzer",
                    "Present state": "Contract/result/adjudication artifacts absent",
                    "Permitted use": "No measured-evidence promotion claim",
                },
                {
                    "Tool / artifact": "Independent equation verifier",
                    "Present state": "Decimal verifier source runnable; Wolfram engine absent",
                    "Permitted use": "Fresh local arithmetic check, not a recovered sealed transcript",
                },
            ]
        ),
        width="stretch",
        hide_index=True,
    )

    payloads = (
        ("Source master", "all_inspected_sources_master.csv"),
        ("Reviewed technologies", "ingredient_atlas_frontier.csv"),
        ("Technology history", "ingredient_atlas_history.csv"),
        ("Reviewed gaps", "exact_research_gaps_frontier.csv"),
        ("All exact gaps", "exact_research_gaps_all.csv"),
        ("Source delta", "source_delta.csv"),
        ("Opportunity portfolio", "research_opportunity_portfolio.csv"),
        ("Legacy crosswalk", "legacy_source_crosswalk.csv"),
        ("Boundary context", "boundary_skin_context.json"),
        ("Research manifest", "research_manifest.json"),
    )
    datasets: list[tuple[str, str, bytes, str]] = [
        (
            "Timeline register",
            "mhd_research_timeline.csv",
            snapshot.resources.to_csv(index=False).encode("utf-8"),
            "text/csv",
        ),
        (
            "Preset translation inventory",
            "mhd_research_translation_inventory.csv",
            translation_inventory.to_csv(index=False).encode("utf-8"),
            "text/csv",
        ),
        (
            "Preset default audit",
            "mhd_research_preset_default_audit.csv",
            preset_default_audits(snapshot, load_all_presets())
            .to_csv(index=False)
            .encode("utf-8"),
            "text/csv",
        ),
    ]
    for label, file_name in payloads:
        data = (snapshot.root / file_name).read_bytes()
        mime = "application/json" if file_name.endswith(".json") else "text/csv"
        datasets.append((label, file_name, data, mime))
    st.markdown("**Snapshot downloads**")
    st.caption(
        "The corpus and context downloads are the exact hash-manifested bytes; "
        "the timeline register is the identity-resolved view derived at load time."
    )
    columns = st.columns(3)
    for index, (label, file_name, data, mime) in enumerate(datasets):
        columns[index % len(columns)].download_button(
            label,
            data=data,
            file_name=file_name,
            mime=mime,
            key=f"research_audit_download_{index}",
        )

    st.markdown("**Legacy reconciliation preview**")
    st.dataframe(
        snapshot.legacy_crosswalk,
        width="stretch",
        hide_index=True,
        height=410,
    )


def render_research_atlas_page(snapshot: ResearchFrontierSnapshot) -> None:
    st.markdown(
        section_header_html(
            "Research Atlas",
            "All recovered scientific resources, technologies, exact gaps, and research priorities - separated from calculation authority.",
        ),
        unsafe_allow_html=True,
    )
    render_research_summary(snapshot, show_page_link=False)
    st.info(
        "Project impact (0-100) means influence on this program's decisions. The "
        "corpus does not contain journal impact factors or citation counts."
    )
    (
        timeline_tab,
        ingredient_tab,
        translation_tab,
        portfolio_tab,
        boundary_tab,
        audit_tab,
    ) = st.tabs(
        [
            "Timeline & gaps",
            "Ingredient Workbench",
            "Model Translation",
            "Research Portfolio",
            "Boundary Skin",
            "Source Audit",
        ]
    )
    with timeline_tab:
        _render_timeline_tab(snapshot)
    with ingredient_tab:
        _render_ingredient_workbench(snapshot)
    with translation_tab:
        _render_model_translation(snapshot)
    with portfolio_tab:
        _render_portfolio(snapshot)
    with boundary_tab:
        _render_boundary_skin(snapshot)
    with audit_tab:
        _render_source_audit(snapshot)
