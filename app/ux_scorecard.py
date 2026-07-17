"""Deterministic UX heuristics for the Streamlit product surface."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Callable, Mapping, Sequence


UX_CATEGORY_MAX_POINTS: dict[str, int] = {
    "First-screen clarity": 15,
    "Visual hierarchy": 15,
    "Cognitive load": 15,
    "Navigation clarity": 10,
    "Metric intelligibility": 15,
    "Aesthetic polish": 10,
    "Interaction feedback": 10,
    "Scientific safety clarity": 10,
}

VALID_SEVERITIES = ("critical", "high", "medium", "low")
VALID_AUDIENCES = ("beginner-facing", "advanced-only")
VALID_FIXABILITY = ("automatically-fixable", "manual-design-review-needed")

BEGINNER_NAVIGATION_LABELS = (
    "Start Here",
    "Compare",
    "Explore",
    "Heatmaps",
    "Candidates",
    "Measurement Plan",
    "Scientific Status",
    "Advanced",
)

PRIMARY_LABELS = (
    "Diameter",
    "Lift equivalent",
    "Total power",
    "Lift per kW",
    "Tethered hover margin",
    "Untethered hover margin",
    "Hover tier",
    "Main bottleneck",
)

PRIMARY_METRIC_HELP: dict[str, str] = {
    "hover margin": "Positive means spare modeled lift; zero is the threshold; negative means kilograms short of hover.",
    "tethered hover margin": "Modeled lift minus carried tethered mass. External power-supply mass is excluded; supported tether mass and losses remain included.",
    "untethered hover margin": "Modeled lift minus carried mass after onboard power and energy mass are included.",
    "lift equivalent": "Legacy secondary B-odd modeled force divided by standard gravity, reported as an equivalent supported mass. It is not demonstrated lift.",
    "lift per kW": "Legacy secondary B-odd lift equivalent divided by total modeled electrical power.",
    "b field": "Magnetic flux density B in tesla. Higher assumed field can reduce required current density, while field-system burden may increase.",
    "conductivity": "Electrical conductivity sigma of the modeled gas or plasma in siemens per meter. Higher conductivity reduces ohmic loss at fixed current density.",
    "interaction thickness": "Effective MHD interaction-layer thickness delta in meters.",
    "coupling efficiency": "Dimensionless efficiency eta applied to the ideal J x B interaction. It remains an explicit modeling assumption.",
    "estimated cost": "Rough comparative cost estimate for ranking only; it is not a quote or procurement forecast.",
    "diagnostic-only": "Useful for testing a reversible B-odd signal, but not modeled or authorized as a hover-capable build.",
    "no-build lock": "The accepted scientific state does not authorize physical construction.",
}


@dataclass(frozen=True)
class UXAuditContext:
    selected_candidate_near_top: bool = True
    primary_recommendation_near_top: bool = True
    useful_visual_before_tables: bool = True
    next_action_visible: bool = True
    warning_chip_rows: int = 2
    dominant_primary_chart_count: int = 1
    primary_kpi_count: int = 8
    selected_candidate_connected_to_infographic: bool = True
    hover_margin_prominent: bool = True
    recommendation_before_secondary_analysis: bool = True
    visible_large_table_count: int = 0
    assumptions_collapsed: bool = True
    advanced_controls_subordinate: bool = True
    duplicate_metric_walls: bool = False
    tabs_clickable: bool = True
    active_tab_obvious: bool = True
    beginner_navigation_labels: bool = True
    selected_candidate_control_obvious: bool = True
    guided_start_is_default: bool = True
    primary_metrics_have_units: bool = True
    hover_margin_uses_short_spare: bool = True
    power_cost_scales_readable: bool = True
    primary_metric_help_complete: bool = True
    primary_labels: tuple[str, ...] = PRIMARY_LABELS
    consistent_spacing: bool = True
    consistent_card_heights: bool = False
    chart_labels_clear: bool = True
    horizontal_overflow: bool = False
    novelty_or_debug_elements: bool = False
    manual_override_compact: bool = True
    reset_actions_clear: bool = True
    candidate_actions_clear: bool = True
    live_outputs_update: bool = True
    selected_live_distinction_clear: bool = True
    state_audit_collapsed: bool = True
    no_build_lock_visible: bool = True
    diagnostic_only_visible: bool = True
    authoritative_state_compact: bool = True
    exploratory_outputs_labeled: bool = True
    build_authorizing_language_present: bool = False


@dataclass(frozen=True)
class UXIssue:
    issue_id: str
    category: str
    title: str
    severity: str
    impact_points: int
    audience: str
    fixability: str
    recommended_fix: str


@dataclass(frozen=True)
class UXScorecard:
    category_scores: Mapping[str, int]
    total_score: int
    issues: tuple[UXIssue, ...]
    recommended_fixes: tuple[str, ...]


@dataclass(frozen=True)
class _Rule:
    issue_id: str
    category: str
    points: int
    title: str
    severity: str
    audience: str
    fixability: str
    recommended_fix: str
    passes: Callable[[UXAuditContext], bool]


def has_raw_snake_case(text: object) -> bool:
    return bool(re.search(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", str(text)))


def too_many_primary_kpis(count: int, limit: int = 8) -> bool:
    return int(count) > int(limit)


def too_many_warning_chip_rows(count: int, limit: int = 3) -> bool:
    return int(count) > int(limit)


def large_table_visible_by_default(
    visible: bool, row_count: int, threshold: int = 12
) -> bool:
    return bool(visible) and int(row_count) >= int(threshold)


def metric_has_unit(label: str, unit: str | None) -> bool:
    unitless = {"Hover tier", "Main bottleneck", "Coupling efficiency"}
    return label in unitless or bool(str(unit or "").strip())


def navigation_affordance_passes(
    *, clickable: bool, active_state_obvious: bool
) -> bool:
    return bool(clickable and active_state_obvious)


def selected_candidate_note(differs_from_live: bool) -> str:
    return (
        "Selected candidate differs from live controls"
        if differs_from_live
        else "Selected candidate matches live controls"
    )


def no_build_wording_is_safe(text: object) -> bool:
    normalized = str(text).strip().lower()
    forbidden = ("build this", "build authorized", "construction authorized")
    return (
        "locked" in normalized
        and "not authorized" in normalized
        and not any(phrase in normalized for phrase in forbidden)
    )


def primary_labels_are_readable(labels: Sequence[str]) -> bool:
    return bool(labels) and all(
        label.strip() and not has_raw_snake_case(label) for label in labels
    )


def metric_help_text(metric: str) -> str:
    key = str(metric).strip().lower()
    aliases = {
        "sigma": "conductivity",
        "sigma_s_m": "conductivity",
        "b_t": "b field",
        "delta": "interaction thickness",
        "delta_m": "interaction thickness",
        "eta": "coupling efficiency",
        "estimated_build_cost_usd": "estimated cost",
    }
    return PRIMARY_METRIC_HELP.get(aliases.get(key, key), "")


_RULES = (
    _Rule(
        "selected-near-top",
        "First-screen clarity",
        3,
        "Selected design appears too far below the initial controls",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Move the selected-design summary and infographic above secondary recommendation lenses.",
        lambda c: c.selected_candidate_near_top,
    ),
    _Rule(
        "recommendation-near-top",
        "First-screen clarity",
        3,
        "Primary recommendation is delayed by filter controls",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Collapse optional filters and keep one primary recommendation visible.",
        lambda c: c.primary_recommendation_near_top,
    ),
    _Rule(
        "visual-before-tables",
        "First-screen clarity",
        3,
        "A large table appears before a useful visual",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Collapse technical tables until the user requests them.",
        lambda c: c.useful_visual_before_tables,
    ),
    _Rule(
        "next-action",
        "First-screen clarity",
        3,
        "The next user action is not explicit",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Add one compact next-action strip beside the primary recommendation.",
        lambda c: c.next_action_visible,
    ),
    _Rule(
        "warning-rows",
        "First-screen clarity",
        3,
        "Too many status or warning rows precede the main task",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Merge repeated scientific-state and warning chips; move secondary details into the collapsed assumptions panel.",
        lambda c: not too_many_warning_chip_rows(c.warning_chip_rows),
    ),
    _Rule(
        "dominant-chart",
        "Visual hierarchy",
        3,
        "More than one chart competes as the primary visual",
        "medium",
        "advanced-only",
        "manual-design-review-needed",
        "Keep one dominant chart and subordinate facets or comparisons.",
        lambda c: c.dominant_primary_chart_count <= 1,
    ),
    _Rule(
        "compact-kpis",
        "Visual hierarchy",
        3,
        "The primary KPI rail is too dense",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Keep the primary KPI rail at eight cards or fewer.",
        lambda c: not too_many_primary_kpis(c.primary_kpi_count),
    ),
    _Rule(
        "candidate-infographic-link",
        "Visual hierarchy",
        3,
        "Selected candidate and infographic context are disconnected",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Place candidate source, selection state, and infographic in one contiguous block.",
        lambda c: c.selected_candidate_connected_to_infographic,
    ),
    _Rule(
        "hover-prominence",
        "Visual hierarchy",
        3,
        "Hover margin is not prominent in hover-oriented workflows",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Show signed hover margin with short/spare language near the selected design.",
        lambda c: c.hover_margin_prominent,
    ),
    _Rule(
        "recommendation-order",
        "Visual hierarchy",
        3,
        "Secondary analysis appears before the recommendation",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Keep the recommendation and selected design above secondary analysis.",
        lambda c: c.recommendation_before_secondary_analysis,
    ),
    _Rule(
        "default-tables",
        "Cognitive load",
        3,
        "Large technical tables are visible by default",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Place comparison and diagnostic tables in collapsed expanders.",
        lambda c: c.visible_large_table_count == 0,
    ),
    _Rule(
        "cognitive-kpis",
        "Cognitive load",
        3,
        "Too many primary KPI cards increase scanning burden",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Keep the primary KPI rail at six to eight metrics and collapse secondary context.",
        lambda c: not too_many_primary_kpis(c.primary_kpi_count),
    ),
    _Rule(
        "warning-density",
        "Cognitive load",
        3,
        "Warning/status density increases scanning burden",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Limit pre-task warning/status rows to three or fewer.",
        lambda c: not too_many_warning_chip_rows(c.warning_chip_rows),
    ),
    _Rule(
        "assumptions-collapse",
        "Cognitive load",
        2,
        "Assumptions and warnings are expanded by default",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Keep assumptions and guardrail details collapsed by default.",
        lambda c: c.assumptions_collapsed,
    ),
    _Rule(
        "advanced-subordinate",
        "Cognitive load",
        2,
        "Advanced controls compete with the beginner workflow",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Keep advanced and legacy controls in the final Advanced tab.",
        lambda c: c.advanced_controls_subordinate,
    ),
    _Rule(
        "duplicate-metrics",
        "Cognitive load",
        2,
        "Repeated metric walls duplicate the same information",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Collapse detailed metric context and extra recommendation lenses.",
        lambda c: not c.duplicate_metric_walls,
    ),
    _Rule(
        "tab-clickability",
        "Navigation clarity",
        2,
        "Tabs do not look selectable",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Use bordered click targets with hover and focus states.",
        lambda c: c.tabs_clickable,
    ),
    _Rule(
        "active-tab",
        "Navigation clarity",
        2,
        "The active navigation tab is ambiguous",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Use a strong selected-tab fill and underline.",
        lambda c: c.active_tab_obvious,
    ),
    _Rule(
        "plain-navigation",
        "Navigation clarity",
        2,
        "Top-level navigation labels are expert-oriented",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Use short task-oriented labels such as Start Here, Compare, and Measurement Plan.",
        lambda c: c.beginner_navigation_labels,
    ),
    _Rule(
        "candidate-control",
        "Navigation clarity",
        2,
        "Candidate selection controls are not obvious",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Keep the candidate selector and load action together with a compact state note.",
        lambda c: c.selected_candidate_control_obvious,
    ),
    _Rule(
        "guided-default",
        "Navigation clarity",
        2,
        "The easiest guided workflow is not the default",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Keep Start Here / Guided Optimizer as the first selected tab.",
        lambda c: c.guided_start_is_default,
    ),
    _Rule(
        "metric-units",
        "Metric intelligibility",
        3,
        "Primary metrics are missing units",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Attach explicit engineering units to every primary metric.",
        lambda c: c.primary_metrics_have_units,
    ),
    _Rule(
        "hover-language",
        "Metric intelligibility",
        3,
        "Hover margin uses ambiguous sign language",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Use spare for positive margin and short for negative margin.",
        lambda c: c.hover_margin_uses_short_spare,
    ),
    _Rule(
        "readable-scales",
        "Metric intelligibility",
        3,
        "Power or cost values use unreadable numeric scales",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Format power in kW/MW/GW and cost with currency grouping.",
        lambda c: c.power_cost_scales_readable,
    ),
    _Rule(
        "metric-help",
        "Metric intelligibility",
        3,
        "Primary engineering metrics lack plain-English help",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Add concise help for hover margin, B, sigma, delta, eta, lift, power efficiency, cost, and safety labels.",
        lambda c: c.primary_metric_help_complete,
    ),
    _Rule(
        "raw-labels",
        "Metric intelligibility",
        3,
        "Raw snake_case appears in primary labels",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Map internal field names to readable product labels.",
        lambda c: primary_labels_are_readable(c.primary_labels),
    ),
    _Rule(
        "spacing",
        "Aesthetic polish",
        2,
        "Spacing and alignment are inconsistent",
        "medium",
        "beginner-facing",
        "manual-design-review-needed",
        "Normalize section, card, and control spacing.",
        lambda c: c.consistent_spacing,
    ),
    _Rule(
        "card-heights",
        "Aesthetic polish",
        2,
        "Repeated cards have uneven heights",
        "low",
        "beginner-facing",
        "manual-design-review-needed",
        "Normalize repeated card tracks where content length permits.",
        lambda c: c.consistent_card_heights,
    ),
    _Rule(
        "chart-overlap",
        "Aesthetic polish",
        2,
        "Chart labels, legends, or colorbars overlap",
        "high",
        "beginner-facing",
        "manual-design-review-needed",
        "Reserve chart margins and prefer hover details over dense labels.",
        lambda c: c.chart_labels_clear,
    ),
    _Rule(
        "overflow",
        "Aesthetic polish",
        2,
        "The page has horizontal overflow or clipped text",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Constrain fixed-format elements and allow long labels to wrap.",
        lambda c: not c.horizontal_overflow,
    ),
    _Rule(
        "debug-elements",
        "Aesthetic polish",
        2,
        "Debug-looking or novelty elements appear in the beginner view",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Keep debug output and experimental decoration in Advanced only.",
        lambda c: not c.novelty_or_debug_elements,
    ),
    _Rule(
        "override-feedback",
        "Interaction feedback",
        2,
        "Manual override status is visually heavy or unclear",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Use one compact override chip and retain explicit apply/reset actions.",
        lambda c: c.manual_override_compact,
    ),
    _Rule(
        "reset-actions",
        "Interaction feedback",
        2,
        "Apply preset and reset actions are unclear",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Keep explicit Apply preset defaults and Reset all labels.",
        lambda c: c.reset_actions_clear,
    ),
    _Rule(
        "candidate-actions",
        "Interaction feedback",
        2,
        "Candidate selection does not provide an obvious action",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Pair the selection state with Load selected candidate into live controls.",
        lambda c: c.candidate_actions_clear,
    ),
    _Rule(
        "live-updates",
        "Interaction feedback",
        2,
        "Live outputs do not visibly track canonical controls",
        "critical",
        "beginner-facing",
        "manual-design-review-needed",
        "Drive all live summaries from one current solver result and invalidate dependent caches.",
        lambda c: c.live_outputs_update,
    ),
    _Rule(
        "selected-live-state",
        "Interaction feedback",
        2,
        "Selected candidate and live design are ambiguous",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Label the infographic source and show a compact differs/matches note; keep state audit collapsed.",
        lambda c: c.selected_live_distinction_clear and c.state_audit_collapsed,
    ),
    _Rule(
        "build-lock",
        "Scientific safety clarity",
        2,
        "No-build lock is not visible",
        "critical",
        "beginner-facing",
        "automatically-fixable",
        "Keep Locked / not authorized in the compact scientific-state strip.",
        lambda c: c.no_build_lock_visible,
    ),
    _Rule(
        "diagnostic-state",
        "Scientific safety clarity",
        2,
        "Diagnostic-only status is not visible",
        "high",
        "beginner-facing",
        "automatically-fixable",
        "Keep diagnostic-only interpretation adjacent to candidate outcomes.",
        lambda c: c.diagnostic_only_visible,
    ),
    _Rule(
        "authority-density",
        "Scientific safety clarity",
        2,
        "Authoritative state is visually overwhelming",
        "medium",
        "beginner-facing",
        "automatically-fixable",
        "Show four primary scientific-state chips and move verification details into the collapsed assumptions panel.",
        lambda c: c.authoritative_state_compact,
    ),
    _Rule(
        "exploratory-label",
        "Scientific safety clarity",
        2,
        "Exploratory outputs are not labeled",
        "critical",
        "beginner-facing",
        "automatically-fixable",
        "Label legacy and idealized outputs as exploratory and non-authoritative.",
        lambda c: c.exploratory_outputs_labeled,
    ),
    _Rule(
        "authorization-language",
        "Scientific safety clarity",
        2,
        "Build-authorizing language appears in the UI",
        "critical",
        "beginner-facing",
        "manual-design-review-needed",
        "Remove authorization implications and retain the accepted no-build wording.",
        lambda c: not c.build_authorizing_language_present,
    ),
)


def _issue_sort_key(issue: UXIssue) -> tuple[int, int, int, str]:
    severity_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    audience_rank = {"beginner-facing": 0, "advanced-only": 1}
    return (
        severity_rank[issue.severity],
        -issue.impact_points,
        audience_rank[issue.audience],
        issue.issue_id,
    )


def evaluate_ux_scorecard(context: UXAuditContext) -> UXScorecard:
    scores = {category: 0 for category in UX_CATEGORY_MAX_POINTS}
    issues: list[UXIssue] = []
    for rule in _RULES:
        if rule.passes(context):
            scores[rule.category] += rule.points
            continue
        issues.append(
            UXIssue(
                issue_id=rule.issue_id,
                category=rule.category,
                title=rule.title,
                severity=rule.severity,
                impact_points=rule.points,
                audience=rule.audience,
                fixability=rule.fixability,
                recommended_fix=rule.recommended_fix,
            )
        )
    sorted_issues = tuple(sorted(issues, key=_issue_sort_key))
    fixes = tuple(dict.fromkeys(issue.recommended_fix for issue in sorted_issues))
    return UXScorecard(
        category_scores=scores,
        total_score=sum(scores.values()),
        issues=sorted_issues,
        recommended_fixes=fixes,
    )


def pre_cleanup_ux_context() -> UXAuditContext:
    return replace(
        UXAuditContext(),
        selected_candidate_near_top=False,
        primary_recommendation_near_top=False,
        next_action_visible=False,
        warning_chip_rows=4,
        duplicate_metric_walls=True,
        beginner_navigation_labels=False,
        selected_candidate_control_obvious=False,
        primary_metric_help_complete=False,
        consistent_spacing=False,
        manual_override_compact=False,
        candidate_actions_clear=False,
        authoritative_state_compact=False,
    )


def current_app_ux_context() -> UXAuditContext:
    return UXAuditContext()


def scorecard_category_rows(scorecard: UXScorecard) -> list[dict[str, object]]:
    return [
        {
            "Category": category,
            "Score": scorecard.category_scores[category],
            "Maximum": maximum,
        }
        for category, maximum in UX_CATEGORY_MAX_POINTS.items()
    ]


def scorecard_issue_rows(
    scorecard: UXScorecard, limit: int = 10
) -> list[dict[str, object]]:
    return [
        {
            "Severity": issue.severity.title(),
            "Category": issue.category,
            "Issue": issue.title,
            "Audience": issue.audience,
            "Fixability": issue.fixability,
            "Recommended fix": issue.recommended_fix,
        }
        for issue in scorecard.issues[: max(0, int(limit))]
    ]
