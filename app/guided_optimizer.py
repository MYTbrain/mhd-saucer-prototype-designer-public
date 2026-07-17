from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd

from mhd_saucer.constants import G0
from mhd_saucer.dashboard_data import rank_candidates


GUIDED_OBJECTIVES: dict[str, dict[str, str | None]] = {
    "best_balanced_design": {
        "label": "Best balanced design",
        "decision_objective": "balanced_first_build",
        "metric": "balanced_first_build_score",
        "help": "Balances modeled lift, efficiency, power, cost, diameter, hover margin, and risk penalties.",
    },
    "lowest_cost": {
        "label": "Lowest cost",
        "decision_objective": "minimize_estimated_build_cost",
        "metric": "estimated_build_cost_usd",
        "help": "Prefers the lowest finite rough-order cost estimate.",
    },
    "highest_lift": {
        "label": "Highest lift",
        "decision_objective": "maximize_lift",
        "metric": "lift_mass_equivalent_kg",
        "help": "Prefers the largest modeled legacy secondary B-odd lift-equivalent result.",
    },
    "lowest_power": {
        "label": "Lowest power",
        "decision_objective": "minimize_total_power",
        "metric": "total_power_kW",
        "help": "Prefers the lowest finite total modeled power burden.",
    },
    "best_lift_per_kw": {
        "label": "Best lift per kW",
        "decision_objective": "maximize_lift_per_kW",
        "metric": "lift_kg_per_kW",
        "help": "Prefers the highest modeled lift equivalent per kilowatt.",
    },
    "best_lift_per_dollar": {
        "label": "Best lift per dollar",
        "decision_objective": "maximize_lift_per_1000_usd",
        "metric": "lift_kg_per_1000_usd",
        "help": "Prefers the most modeled lift equivalent per $1,000 of rough-order cost.",
    },
    "lowest_tethered_hover_gap": {
        "label": "Maximize tethered hover margin",
        "decision_objective": "maximize_tethered_hover_margin",
        "metric": "tethered_hover_margin_kg",
        "help": "Prefers the largest signed tethered margin: positive is spare lift, zero is threshold, and negative is kg short.",
    },
    "lowest_untethered_hover_gap": {
        "label": "Maximize untethered hover margin",
        "decision_objective": "maximize_untethered_hover_margin",
        "metric": "untethered_hover_margin_kg",
        "help": "Prefers the largest signed margin after onboard power and energy mass are included.",
    },
    "closest_tethered_hover": {
        "label": "Closest to tethered hover",
        "decision_objective": "maximize_tethered_hover_margin",
        "metric": "tethered_hover_margin_kg",
        "help": "Ranks margins closest to zero from below first, followed by positive margins nearest the threshold.",
    },
    "closest_untethered_hover": {
        "label": "Closest to untethered hover",
        "decision_objective": "maximize_untethered_hover_margin",
        "metric": "untethered_hover_margin_kg",
        "help": "Ranks untethered margins closest to zero from below first, then positive margins, including onboard power and energy mass.",
    },
    "best_diagnostic_if_no_hover": {
        "label": "Best diagnostic candidate if hover is not reachable",
        "decision_objective": None,
        "metric": "measurement_snr",
        "help": "Prefers modeled measurement signal-to-noise, then the legacy secondary B-odd diagnostic. This does not create authoritative support.",
    },
}


GLOSSARY_HELP: dict[str, str] = {
    "coupling efficiency": (
        "The assumed fraction of ideal J x B interaction that becomes useful pressure in the reduced model. "
        "It is an editable assumption, not a measured guarantee."
    ),
    "tethered hover margin": (
        "Tethered hover margin is lift equivalent minus the onboard tethered test-article mass. Positive means "
        "hover-capable with spare lift. Negative means how many kg short of hover it is. External bench power "
        "supply mass is excluded."
    ),
    "untethered hover margin": (
        "Untethered hover margin includes onboard power/energy mass. Positive means hover-capable under the selected "
        "untethered assumptions. Negative means how many kg short of untethered hover it is."
    ),
    "hover tier": (
        "A staged model outcome ranging from measurable force to tethered or untethered hover closure. It is not "
        "an experimental confirmation."
    ),
    "lift equivalent": (
        "Legacy secondary B-odd modeled force divided by standard gravity, shown as an intuitive equivalent mass."
    ),
    "provisional checkout": (
        "The accepted diagnostic checkout surface of 20 Pa over 0.05-0.10 m2, equivalent to 1-2 N. It is not "
        "the unresolved confirmatory boundary."
    ),
    "authoritative diagnostic candidate": (
        "A canonical v3 candidate interpreted under the validated decision policy. Legacy optimizer rows cannot "
        "be promoted into this category."
    ),
    "unresolved burden": (
        "A required power, geometry, artifact, or measurement interval that still needs real diagnostic data."
    ),
    "diagnostic-only candidate": (
        "A design useful for B-reversible force measurement but not hover-capable under current assumptions."
    ),
    "hover-capable tethered": (
        "The exploratory model has zero or positive lift margin after onboard test-article and supported tether mass, "
        "while excluding the external bench power supply. Authoritative build status remains locked."
    ),
    "hover-capable untethered": (
        "The exploratory model has zero or positive lift margin after onboard power and energy mass are included. "
        "Authoritative build status remains locked."
    ),
}


COMPARISON_METRICS = (
    ("estimated_build_cost_usd", "Estimated cost", True),
    ("lift_mass_equivalent_kg", "Lift equivalent", False),
    ("total_power_kW", "Total power", True),
    ("lift_kg_per_kW", "Lift per kW", False),
    ("tethered_hover_margin_kg", "Tethered hover margin", False),
    ("untethered_hover_margin_kg", "Untethered hover margin", False),
    ("diameter_m", "Diameter", True),
)


DEFAULT_NEAR_HOVER_THRESHOLD_KG = 10.0
HOVER_SHORTLIST_OPTIONS = {
    "all": "All matching candidates",
    "closest_tethered_10": "Closest 10 to tethered hover",
    "closest_untethered_10": "Closest 10 to untethered hover",
}


METRIC_CONTEXT_SPECS = {
    "B_T": (
        "Magnetic field B",
        False,
        "Higher field increases modeled pressure at fixed current density, but field-system burden can also rise.",
    ),
    "sigma_S_m": (
        "Conductivity sigma",
        False,
        "Higher conductivity lowers ohmic power for a required current density; it does not directly add force at fixed current density.",
    ),
    "eta": (
        "Coupling efficiency eta",
        False,
        "Higher assumed coupling converts more of the ideal J x B interaction into modeled pressure.",
    ),
    "delta_m": (
        "Interaction thickness delta",
        False,
        "A thicker interacting layer increases modeled pressure at fixed current density.",
    ),
    "total_power_kW": (
        "Total power",
        True,
        "Lower power reduces electrical and, when onboard, mass burden.",
    ),
    "estimated_build_cost_usd": (
        "Estimated cost",
        True,
        "Lower rough-order cost improves comparative affordability but is not procurement guidance.",
    ),
    "lift_mass_equivalent_kg": (
        "Lift equivalent",
        False,
        "Higher legacy secondary B-odd lift equivalent closes more of the carried mass burden.",
    ),
    "lift_kg_per_kW": (
        "Lift per kW",
        False,
        "Higher modeled lift per kW indicates better power efficiency.",
    ),
    "tethered_hover_margin_kg": (
        "Tethered hover margin",
        False,
        "Higher is better. Positive is spare lift, zero is threshold, and negative is kg short.",
    ),
    "untethered_hover_margin_kg": (
        "Untethered hover margin",
        False,
        "Higher is better and includes onboard power and energy mass.",
    ),
}


AUTHORITY_PRIORITY = {
    "robustly_supported_diagnostic_candidate": 5,
    "provisional_pilot_candidate": 4,
    "unresolved_requires_real_data": 3,
    "sensitivity_only_not_design_guidance": 2,
    "hard_constraint_no_go": 1,
    "invalid_or_incomplete_candidate": 0,
}


def guided_objective_keys() -> tuple[str, ...]:
    return tuple(GUIDED_OBJECTIVES)


def guided_objective_label(objective: str) -> str:
    return str(
        GUIDED_OBJECTIVES.get(objective, GUIDED_OBJECTIVES["best_balanced_design"])[
            "label"
        ]
    )


def guided_objective_help(objective: str) -> str:
    return str(
        GUIDED_OBJECTIVES.get(objective, GUIDED_OBJECTIVES["best_balanced_design"])[
            "help"
        ]
    )


def glossary_help_text(term: str) -> str:
    key = str(term).strip().lower()
    aliases = {
        "tether gap": "tethered hover margin",
        "untethered gap": "untethered hover margin",
    }
    return GLOSSARY_HELP.get(
        aliases.get(key, key), "No plain-English definition is available."
    )


def guided_glossary_items() -> tuple[tuple[str, str], ...]:
    return tuple(
        (term.title(), definition) for term, definition in GLOSSARY_HELP.items()
    )


def hover_shortlist_keys() -> tuple[str, ...]:
    return tuple(HOVER_SHORTLIST_OPTIONS)


def hover_shortlist_label(value: str) -> str:
    return HOVER_SHORTLIST_OPTIONS.get(value, HOVER_SHORTLIST_OPTIONS["all"])


def hover_margin_kg(
    candidate: Mapping[str, Any], mode: str = "tethered"
) -> float | None:
    prefix = "untethered" if mode == "untethered" else "tethered"
    margin = _finite_value(candidate.get(f"{prefix}_hover_margin_kg"))
    if margin is not None:
        return margin
    lift = _finite_value(candidate.get("lift_mass_equivalent_kg"))
    mass_column = (
        "untethered_gross_mass_kg"
        if prefix == "untethered"
        else "tethered_onboard_mass_kg"
    )
    burden = _finite_value(candidate.get(mass_column))
    if lift is not None and burden is not None:
        return lift - burden
    gap = _finite_value(candidate.get(f"{prefix}_hover_gap_kg"))
    return None if gap is None else -gap


def hover_margin_display(value: object) -> str:
    margin = _finite_value(value)
    if margin is None:
        return "Unavailable"
    if math.isclose(margin, 0.0, rel_tol=0.0, abs_tol=1.0e-12):
        return "0 kg: hover threshold"
    if margin > 0:
        return f"+{margin:,.3g} kg spare"
    return f"{abs(margin):,.3g} kg short"


def hover_margin_class(value: object) -> str:
    margin = _finite_value(value)
    if margin is None:
        return "unavailable"
    if math.isclose(margin, 0.0, rel_tol=0.0, abs_tol=1.0e-12):
        return "threshold"
    return "hover_capable" if margin > 0 else "shortfall"


def hover_margin_color(
    value: object, near_threshold_kg: float = DEFAULT_NEAR_HOVER_THRESHOLD_KG
) -> str:
    margin = _finite_value(value)
    threshold = _positive_limit(near_threshold_kg) or DEFAULT_NEAR_HOVER_THRESHOLD_KG
    if margin is None:
        return "#64748b"
    if margin > 0:
        return "#2dd4bf"
    if math.isclose(margin, 0.0, rel_tol=0.0, abs_tol=1.0e-12):
        return "#e2e8f0"
    if margin >= -threshold:
        return "#f59e0b"
    if margin >= -(threshold * 5.0):
        return "#fb7185"
    return "#be185d"


def hover_margin_desirability(
    value: object, near_threshold_kg: float = DEFAULT_NEAR_HOVER_THRESHOLD_KG
) -> float:
    margin = _finite_value(value)
    threshold = _positive_limit(near_threshold_kg) or DEFAULT_NEAR_HOVER_THRESHOLD_KG
    if margin is None:
        return 0.0
    return max(0.0, min(1.0, 0.5 + (margin / (threshold * 10.0))))


def signed_hover_gap_kg(
    candidate: Mapping[str, Any], mode: str = "tethered"
) -> float | None:
    margin = hover_margin_kg(candidate, mode)
    return None if margin is None else -margin


def hover_gap_color(
    value: object, near_threshold_kg: float = DEFAULT_NEAR_HOVER_THRESHOLD_KG
) -> str:
    gap = _finite_value(value)
    return hover_margin_color(None if gap is None else -gap, near_threshold_kg)


def hover_gap_desirability(
    value: object, near_threshold_kg: float = DEFAULT_NEAR_HOVER_THRESHOLD_KG
) -> float:
    gap = _finite_value(value)
    return hover_margin_desirability(None if gap is None else -gap, near_threshold_kg)


def hover_feasibility_class(
    candidate: Mapping[str, Any],
    near_threshold_kg: float = DEFAULT_NEAR_HOVER_THRESHOLD_KG,
) -> dict[str, Any]:
    tether_margin = hover_margin_kg(candidate, "tethered")
    untethered_margin = hover_margin_kg(candidate, "untethered")
    tether_gap = None if tether_margin is None else -tether_margin
    untethered_gap = None if untethered_margin is None else -untethered_margin
    lift = _finite_value(candidate.get("lift_mass_equivalent_kg"))
    threshold = _positive_limit(near_threshold_kg) or DEFAULT_NEAR_HOVER_THRESHOLD_KG
    tier = str(candidate.get("hover_tier") or "").upper()
    infeasible = bool(candidate.get("infeasible"))

    key = "not_hover_relevant"
    label = "Not hover-relevant"
    status = "bad"
    diagnostic_only = True
    hover_relevant = False
    if (
        not infeasible
        and tether_margin is not None
        and untethered_margin is not None
        and lift is not None
        and lift > 0
    ):
        if untethered_margin >= 0 and math.isclose(
            untethered_margin, 0.0, rel_tol=0.0, abs_tol=1.0e-12
        ):
            key = "untethered_hover_threshold"
            label = "At untethered hover threshold"
            status = "good"
            diagnostic_only = False
            hover_relevant = True
        elif untethered_margin > 0 and (
            "SUSTAINED" in tier
            or (_finite_value(candidate.get("duration_s")) or 0.0) >= 60.0
        ):
            key = "sustained_untethered_candidate"
            label = "Sustained untethered candidate"
            status = "good"
            diagnostic_only = False
            hover_relevant = True
        elif untethered_margin > 0:
            key = "untethered_burst_candidate"
            label = "Untethered burst candidate"
            status = "good"
            diagnostic_only = False
            hover_relevant = True
        elif math.isclose(tether_margin, 0.0, rel_tol=0.0, abs_tol=1.0e-12):
            key = "tethered_hover_threshold"
            label = "At tethered hover threshold"
            status = "good"
            diagnostic_only = False
            hover_relevant = True
        elif tether_margin > 0:
            key = "hover_capable_tethered"
            label = "Hover-capable tethered"
            status = "good"
            diagnostic_only = False
            hover_relevant = True
        elif tether_margin >= -threshold:
            key = "near_tethered_hover"
            label = "Near tethered hover"
            status = "near"
            diagnostic_only = True
            hover_relevant = True
        elif tether_margin >= -max(1000.0, threshold * 20.0, lift * 20.0):
            key = "force_only_diagnostic"
            label = "Force-only diagnostic"
            status = "warn"
            diagnostic_only = True
            hover_relevant = False

    nearest_path = "Tethered hover"
    if (
        tether_margin is not None
        and untethered_margin is not None
        and untethered_margin > tether_margin
    ):
        nearest_path = "Untethered hover"
    return {
        "key": key,
        "label": label,
        "status": status,
        "diagnostic_only": diagnostic_only,
        "hover_relevant": hover_relevant,
        "tethered_capable": tether_margin is not None and tether_margin >= 0,
        "untethered_capable": untethered_margin is not None and untethered_margin >= 0,
        "tethered_margin_kg": tether_margin,
        "untethered_margin_kg": untethered_margin,
        "tethered_gap_kg": tether_gap,
        "untethered_gap_kg": untethered_gap,
        "nearest_path": nearest_path,
    }


def hover_status_statement(classification: Mapping[str, Any]) -> str:
    if classification.get("tethered_capable") or classification.get(
        "untethered_capable"
    ):
        return (
            "Exploratory model indicates hover margin under selected assumptions; authoritative state still "
            "requires real diagnostic data and physical build remains locked/not authorized."
        )
    if classification.get("key") == "near_tethered_hover":
        return (
            "Near tethered hover in the exploratory model, but negative margin still means it is short of hover under current assumptions. "
            "Diagnostic only \u2014 not hover-capable under current assumptions."
        )
    return "Diagnostic only — not hover-capable under current assumptions."


def hover_gap_waterfall_data(candidate: Mapping[str, Any]) -> dict[str, Any]:
    lift = _finite_value(candidate.get("lift_mass_equivalent_kg"))
    if lift is None:
        return {
            "valid": False,
            "reason": "Lift equivalent is unavailable.",
            "components": [],
        }

    component_specs = (
        ("Dry structure mass", ("dry_mass_kg",), True, True),
        ("Field / magnet system mass", ("field_system_mass_kg",), True, True),
        (
            "Plasma / current drive mass",
            ("plasma_system_mass_kg", "current_drive_mass_kg"),
            True,
            True,
        ),
        ("Instrumentation mass", ("instrumentation_mass_kg",), True, True),
        ("Tether-supported mass", ("tether_supported_mass_kg",), True, True),
        ("Thermal / support mass", ("thermal_mass_kg",), True, True),
        ("Onboard power mass", ("onboard_power_mass_kg",), False, True),
        ("Margin / contingency", ("margin_mass_kg",), True, True),
    )
    components: list[dict[str, Any]] = []
    for label, columns, tethered, untethered in component_specs:
        values = [_finite_value(candidate.get(column)) for column in columns]
        value = sum(item for item in values if item is not None)
        components.append(
            {
                "label": label,
                "mass_kg": value,
                "tethered": tethered,
                "untethered": untethered,
            }
        )

    known_tethered = sum(item["mass_kg"] for item in components if item["tethered"])
    known_untethered = sum(item["mass_kg"] for item in components if item["untethered"])
    tethered_total = _finite_value(candidate.get("tethered_onboard_mass_kg"))
    untethered_total = _finite_value(candidate.get("untethered_gross_mass_kg"))
    if tethered_total is None:
        tethered_gap = signed_hover_gap_kg(candidate, "tethered")
        tethered_total = (
            max(0.0, lift + tethered_gap)
            if tethered_gap is not None
            else known_tethered
        )
    if untethered_total is None:
        untethered_gap = signed_hover_gap_kg(candidate, "untethered")
        untethered_total = (
            max(0.0, lift + untethered_gap)
            if untethered_gap is not None
            else known_untethered
        )

    tethered_residual = max(0.0, tethered_total - known_tethered)
    untethered_residual = max(0.0, untethered_total - known_untethered)
    if tethered_residual > 1.0e-9 or untethered_residual > 1.0e-9:
        components.append(
            {
                "label": "Unallocated support burden",
                "mass_kg": max(tethered_residual, untethered_residual),
                "tethered": tethered_residual > 1.0e-9,
                "untethered": untethered_residual > 1.0e-9,
                "tethered_mass_kg": tethered_residual,
                "untethered_mass_kg": untethered_residual,
            }
        )

    return {
        "valid": True,
        "reason": "",
        "lift_kg": lift,
        "tethered_total_mass_kg": tethered_total,
        "untethered_total_mass_kg": untethered_total,
        "tethered_gap_kg": tethered_total - lift,
        "untethered_gap_kg": untethered_total - lift,
        "tethered_margin_kg": lift - tethered_total,
        "untethered_margin_kg": lift - untethered_total,
        "components": components,
    }


def gap_closure_requirements(
    candidate: Mapping[str, Any], mode: str = "tethered"
) -> dict[str, Any]:
    mode_key = "untethered" if mode == "untethered" else "tethered"
    waterfall = hover_gap_waterfall_data(candidate)
    if not waterfall.get("valid"):
        return {
            "valid": False,
            "mode": mode_key,
            "reason": waterfall.get("reason", "Closure inputs are unavailable."),
        }

    lift = _finite_value(waterfall.get("lift_kg"))
    burden = _finite_value(waterfall.get(f"{mode_key}_total_mass_kg"))
    area = _finite_value(candidate.get("active_area_m2"))
    pressure = _finite_value(candidate.get("pressure_Pa"))
    if (
        lift is None
        or burden is None
        or area is None
        or pressure is None
        or lift <= 0
        or burden < 0
        or area <= 0
        or pressure <= 0
    ):
        return {
            "valid": False,
            "mode": mode_key,
            "reason": "Finite positive lift, burden, active area, and pressure are required.",
        }

    raw_ratio = burden / lift
    if not math.isfinite(raw_ratio) or raw_ratio <= 0 or raw_ratio > 1.0e6:
        return {
            "valid": False,
            "mode": mode_key,
            "reason": "Closure multiplier is non-finite or exceeds the numeric guardrail.",
        }
    already_closed = raw_ratio <= 1.0
    multiplier = 1.0 if already_closed else raw_ratio
    power_multiplier = multiplier * multiplier
    if not math.isfinite(power_multiplier) or power_multiplier > 1.0e12:
        return {
            "valid": False,
            "mode": mode_key,
            "reason": "Required power multiplier exceeds the numeric guardrail.",
        }

    total_power = _finite_value(candidate.get("total_power_kW"))
    ohmic_power = _finite_value(candidate.get("ohmic_power_kW"))
    if total_power is None:
        required_power = None
    elif ohmic_power is None:
        required_power = total_power * power_multiplier
    else:
        auxiliary = max(0.0, total_power - ohmic_power)
        required_power = auxiliary + (ohmic_power * power_multiplier)

    B = _finite_value(candidate.get("B_T"))
    sigma = _finite_value(candidate.get("sigma_S_m"))
    delta = _finite_value(candidate.get("delta_m"))
    eta = _finite_value(candidate.get("eta"))
    required_eta = eta * multiplier if eta is not None else None
    gap = burden - lift
    return {
        "valid": True,
        "mode": mode_key,
        "reason": "",
        "already_closed": already_closed,
        "current_lift_kg": lift,
        "required_total_lift_kg": burden,
        "required_lift_increase_kg": max(0.0, gap),
        "hover_margin_kg": max(0.0, -gap),
        "required_force_increase_N": max(0.0, gap) * G0,
        "required_force_N": burden * G0,
        "current_pressure_Pa": pressure,
        "required_pressure_Pa": burden * G0 / area,
        "pressure_multiplier": multiplier,
        "required_mass_reduction_kg": max(0.0, gap),
        "B_multiplier_fixed_current_density": multiplier,
        "required_B_T": None if B is None else B * multiplier,
        "sigma_multiplier_fixed_ohmic_power": power_multiplier,
        "required_sigma_S_m_fixed_ohmic_power": None
        if sigma is None
        else sigma * power_multiplier,
        "delta_multiplier_fixed_current_density": multiplier,
        "required_delta_m": None if delta is None else delta * multiplier,
        "eta_multiplier_fixed_current_density": multiplier,
        "required_eta": required_eta,
        "eta_exceeds_one": required_eta is not None and required_eta > 1.0,
        "active_area_multiplier": multiplier,
        "required_active_area_m2": burden * G0 / pressure,
        "ohmic_power_multiplier": power_multiplier,
        "required_total_power_kW_estimate": required_power,
        "sigma_force_note": "Conductivity does not directly increase force at fixed current density; the sigma multiplier holds ohmic power constant while pressure rises.",
    }


def hover_sensitivity_ranking(candidate: Mapping[str, Any]) -> list[dict[str, Any]]:
    lift = _finite_value(candidate.get("lift_mass_equivalent_kg")) or 0.0
    dry = _finite_value(candidate.get("dry_mass_kg")) or 0.0
    field_mass = _finite_value(candidate.get("field_system_mass_kg")) or 0.0
    tether_mass = _finite_value(candidate.get("tether_supported_mass_kg")) or 0.0
    onboard_power = _finite_value(candidate.get("onboard_power_mass_kg")) or 0.0
    direct_lift_lever = max(0.0, lift * 0.10)
    rows = [
        (
            "Diameter / active area",
            "Increase active area by 10%",
            direct_lift_lever,
            "Assumes pressure and carried mass stay fixed.",
        ),
        (
            "Dry mass",
            "Reduce dry mass by 10%",
            dry * 0.10,
            "Direct one-for-one mass-gap reduction.",
        ),
        (
            "Magnetic field B",
            "Increase B by 10%",
            direct_lift_lever,
            "Linear pressure effect at fixed current density; field-system mass is held fixed.",
        ),
        (
            "Conductivity sigma",
            "Increase sigma by 10%",
            onboard_power * (1.0 - (1.0 / 1.10)),
            "No direct force gain at fixed current density; estimate only reflects reduced onboard power burden.",
        ),
        (
            "Interaction thickness delta",
            "Increase delta by 10%",
            direct_lift_lever,
            "Linear pressure effect at fixed current density.",
        ),
        (
            "Coupling efficiency eta",
            "Increase eta by 10%",
            direct_lift_lever,
            "Linear pressure effect within the reduced model; eta cannot exceed 1.",
        ),
        (
            "Pressure target",
            "Increase pressure by 10%",
            direct_lift_lever,
            "Power rises approximately with pressure squared at fixed B, sigma, delta, and eta.",
        ),
        (
            "Field-system mass",
            "Reduce field-system mass by 10%",
            field_mass * 0.10,
            "Direct one-for-one mass-gap reduction.",
        ),
        (
            "Power architecture",
            "Move external power mass offboard where allowed",
            onboard_power,
            "Tethered mode excludes external bench supply mass but retains tether burden and contamination flags.",
        ),
        (
            "Tether-supported mass",
            "Reduce supported tether mass by 10%",
            tether_mass * 0.10,
            "Direct one-for-one tethered mass-gap reduction.",
        ),
    ]
    result = [
        {
            "lever": lever,
            "action": action,
            "estimated_gap_reduction_kg": max(0.0, reduction),
            "caveat": caveat,
        }
        for lever, action, reduction, caveat in rows
    ]
    return sorted(
        result, key=lambda item: (-item["estimated_gap_reduction_kg"], item["lever"])
    )


def metric_context_data(
    candidate: Mapping[str, Any],
    visible_candidates: pd.DataFrame,
) -> list[dict[str, Any]]:
    contexts: list[dict[str, Any]] = []
    for metric, (label, lower_is_better, explanation) in METRIC_CONTEXT_SPECS.items():
        mode = (
            "tethered"
            if metric == "tethered_hover_margin_kg"
            else "untethered"
            if metric == "untethered_hover_margin_kg"
            else None
        )
        if mode is None:
            value = _finite_value(candidate.get(metric))
            series = _finite_series(visible_candidates, metric).dropna()
        else:
            value = hover_margin_kg(candidate, mode)
            margin_column = f"{mode}_hover_margin_kg"
            if margin_column in visible_candidates:
                series = _finite_series(visible_candidates, margin_column).dropna()
            else:
                series = pd.Series(
                    [
                        hover_margin_kg(row, mode)
                        for row in visible_candidates.to_dict("records")
                    ],
                    dtype=float,
                ).dropna()
        if value is None or series.empty:
            percentile = None
            tier = "Unavailable"
            relative = "Unavailable in the visible candidate set"
        else:
            if lower_is_better:
                percentile = float((series >= value).mean() * 100.0)
            else:
                percentile = float((series <= value).mean() * 100.0)
            if percentile >= 80:
                tier = "Strong"
            elif percentile >= 50:
                tier = "Competitive"
            elif percentile >= 20:
                tier = "Burden"
            else:
                tier = "Major burden"
            relative = (
                f"Better than or equal to {percentile:.0f}% of visible candidates"
            )
        contexts.append(
            {
                "metric": metric,
                "label": label,
                "value": value,
                "tier": tier,
                "desirability_percentile": percentile,
                "relative": relative,
                "explanation": explanation,
                "lower_is_better": lower_is_better,
            }
        )
    return contexts


def path_to_hover_data(
    candidate: Mapping[str, Any],
    *,
    near_threshold_kg: float,
    next_measurement: str,
) -> dict[str, str]:
    classification = hover_feasibility_class(candidate, near_threshold_kg)
    closure = gap_closure_requirements(candidate, "tethered")
    sensitivity = hover_sensitivity_ranking(candidate)
    strongest = (
        sensitivity[0]
        if sensitivity
        else {"lever": "Unavailable", "action": "Unavailable"}
    )
    tether_margin = classification.get("tethered_margin_kg")
    untethered_margin = classification.get("untethered_margin_kg")
    tether_text = hover_margin_display(tether_margin)
    untether_text = hover_margin_display(untethered_margin)
    if closure.get("valid") and not closure.get("already_closed"):
        guidance = (
            f"Closest path is {classification['nearest_path'].lower()}; current tethered hover margin is {tether_text}. "
            f"The largest local closure lever is {str(strongest['lever']).lower()}. Untethered hover margin is {untether_text}."
        )
    elif closure.get("valid"):
        guidance = hover_status_statement(classification)
    else:
        guidance = "Hover closure cannot be estimated from the current finite inputs. Treat this design as diagnostic-only."
    return {
        "best_near_term_path": str(classification["nearest_path"]),
        "main_limiting_factor": _plain_label(
            candidate.get("bottleneck") or "hover shortfall"
        ),
        "most_useful_parameter": str(strongest["lever"]),
        "most_useful_action": str(strongest["action"]),
        "interpretation": hover_status_statement(classification),
        "next_measurement": next_measurement,
        "guidance": guidance,
    }


def selected_candidate_summary_data(
    candidate: Mapping[str, Any],
    visible_candidates: pd.DataFrame,
    objective: str,
    *,
    near_threshold_kg: float,
    next_measurement: str,
) -> dict[str, str]:
    contexts = metric_context_data(candidate, visible_candidates)
    available = [
        item for item in contexts if item["desirability_percentile"] is not None
    ]
    strongest = (
        max(available, key=lambda item: item["desirability_percentile"])
        if available
        else None
    )
    burden = (
        min(available, key=lambda item: item["desirability_percentile"])
        if available
        else None
    )
    classification = hover_feasibility_class(candidate, near_threshold_kg)
    rank = candidate.get("rank")
    rank_text = (
        f"Rank #{rank} for {guided_objective_label(objective).lower()}"
        if rank
        else guided_objective_label(objective)
    )
    return {
        "main_blocker": _plain_label(
            candidate.get("bottleneck") or "Unresolved burden"
        ),
        "strongest_attribute": "Unavailable"
        if strongest is None
        else f"{strongest['label']} ({strongest['tier']})",
        "biggest_burden": "Unavailable"
        if burden is None
        else f"{burden['label']} ({burden['tier']})",
        "ranking_reason": rank_text + "; exploratory decision aid only",
        "next_measurement": next_measurement,
        "best_use": str(classification["label"]),
        "interpretation": hover_status_statement(classification),
    }


def _finite_series(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df:
        return pd.Series(float("nan"), index=df.index, dtype=float)
    return pd.to_numeric(df[column], errors="coerce").replace(
        [float("inf"), float("-inf")], float("nan")
    )


def _positive_limit(value: object) -> float | None:
    try:
        numeric = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return numeric if math.isfinite(numeric) and numeric > 0 else None


def filter_guided_candidates(
    candidates: pd.DataFrame,
    *,
    max_budget_usd: object = 0,
    max_diameter_m: object = 4.0,
    max_power_kW: object = 0,
    tethered_only: bool = False,
    hide_invalid_unresolved: bool = False,
    authoritative_only: bool = False,
    exploratory_allowed: bool = True,
    near_hover_threshold_kg: object = DEFAULT_NEAR_HOVER_THRESHOLD_KG,
    show_only_near_hover: bool = False,
    show_diagnostic_only_candidates: bool = True,
    tethered_hover_only: bool = False,
    max_tethered_gap_kg: object = 0,
    max_untethered_gap_kg: object = 0,
    hover_shortlist: str = "all",
) -> pd.DataFrame:
    """Apply beginner controls without changing candidate calculations."""

    result = candidates.copy()
    for value, column in (
        (max_budget_usd, "estimated_build_cost_usd"),
        (max_diameter_m, "diameter_m"),
        (max_power_kW, "total_power_kW"),
    ):
        limit = _positive_limit(value)
        if limit is not None:
            numeric = _finite_series(result, column)
            result = result[numeric.notna() & (numeric <= limit)].copy()

    if tethered_only:
        if "power_architecture" not in result:
            return result.iloc[0:0].copy()
        architecture = (
            result["power_architecture"]
            .fillna("")
            .astype(str)
            .str.lower()
            .str.replace("_", " ", regex=False)
            .str.strip()
        )
        result = result[architecture.str.startswith("tethered")].copy()

    if hide_invalid_unresolved:
        if "infeasible" in result:
            result = result[~result["infeasible"].fillna(True).astype(bool)].copy()
        if "authoritative_candidate_state" in result:
            blocked_states = {
                "invalid_or_incomplete_candidate",
                "hard_constraint_no_go",
                "unresolved_requires_real_data",
            }
            result = result[
                ~result["authoritative_candidate_state"]
                .fillna("")
                .astype(str)
                .isin(blocked_states)
            ].copy()

    if authoritative_only:
        if "authoritative_rank_eligible" not in result:
            return result.iloc[0:0].copy()
        result = result[
            result["authoritative_rank_eligible"].fillna(False).astype(bool)
        ].copy()
    elif not exploratory_allowed:
        if "authoritative_source_mode" not in result:
            return result.iloc[0:0].copy()
        source_mode = result["authoritative_source_mode"].fillna("").astype(str)
        result = result[
            ~source_mode.str.contains("legacy", case=False, regex=False)
        ].copy()

    threshold = (
        _positive_limit(near_hover_threshold_kg) or DEFAULT_NEAR_HOVER_THRESHOLD_KG
    )
    classifications = [
        hover_feasibility_class(row, threshold) for row in result.to_dict("records")
    ]
    if classifications:
        result["hover_feasibility_key"] = [item["key"] for item in classifications]
        result["hover_feasibility_class"] = [item["label"] for item in classifications]
        result["diagnostic_only"] = [
            item["diagnostic_only"] for item in classifications
        ]
        result["tethered_hover_margin_kg"] = [
            item["tethered_margin_kg"] for item in classifications
        ]
        result["untethered_hover_margin_kg"] = [
            item["untethered_margin_kg"] for item in classifications
        ]
        result["tethered_hover_capable"] = [
            item["tethered_capable"] for item in classifications
        ]
        result["untethered_hover_capable"] = [
            item["untethered_capable"] for item in classifications
        ]
        result["tethered_gap_signed_kg"] = [
            item["tethered_gap_kg"] for item in classifications
        ]
        result["untethered_gap_signed_kg"] = [
            item["untethered_gap_kg"] for item in classifications
        ]
    else:
        for column in (
            "hover_feasibility_key",
            "hover_feasibility_class",
            "diagnostic_only",
            "tethered_hover_margin_kg",
            "untethered_hover_margin_kg",
            "tethered_hover_capable",
            "untethered_hover_capable",
            "tethered_gap_signed_kg",
            "untethered_gap_signed_kg",
        ):
            result[column] = pd.Series(index=result.index, dtype=object)

    if tethered_hover_only:
        margin = _finite_series(result, "tethered_hover_margin_kg")
        result = result[margin.notna() & (margin >= 0)].copy()
    if show_only_near_hover:
        result = result[result["hover_feasibility_key"] == "near_tethered_hover"].copy()
    if not show_diagnostic_only_candidates:
        result = result[~result["diagnostic_only"].fillna(True).astype(bool)].copy()

    for value, column in (
        (max_tethered_gap_kg, "tethered_gap_signed_kg"),
        (max_untethered_gap_kg, "untethered_gap_signed_kg"),
    ):
        limit = _positive_limit(value)
        if limit is not None:
            gap = _finite_series(result, column)
            result = result[gap.notna() & (gap <= limit)].copy()

    shortlist_column = {
        "closest_tethered_10": "tethered_hover_margin_kg",
        "closest_untethered_10": "untethered_hover_margin_kg",
    }.get(hover_shortlist)
    if shortlist_column is not None:
        result = result[_finite_series(result, shortlist_column).notna()].copy()
        result["_margin_group"] = (
            _finite_series(result, shortlist_column) >= 0
        ).astype(int)
        result["_margin_distance"] = _finite_series(result, shortlist_column).abs()
        result = (
            result.sort_values(
                ["_margin_group", "_margin_distance", "diameter_m"],
                ascending=[True, True, True],
            )
            .head(10)
            .drop(columns=["_margin_group", "_margin_distance"])
            .copy()
        )

    return result.reset_index(drop=True)


def rank_guided_candidates(candidates: pd.DataFrame, objective: str) -> pd.DataFrame:
    if candidates.empty:
        return candidates.copy()
    hover_mode = (
        "tethered"
        if objective in {"lowest_tethered_hover_gap", "closest_tethered_hover"}
        else "untethered"
        if objective in {"lowest_untethered_hover_gap", "closest_untethered_hover"}
        else None
    )
    if hover_mode is not None:
        work = candidates.copy()
        if "infeasible" in work:
            work = work[~work["infeasible"].fillna(True).astype(bool)].copy()
        margin_column = f"{hover_mode}_hover_margin_kg"
        if margin_column in work:
            work["_guided_hover_margin"] = _finite_series(work, margin_column)
        else:
            work["_guided_hover_margin"] = [
                hover_margin_kg(row, hover_mode) for row in work.to_dict("records")
            ]
        work = work[_finite_series(work, "_guided_hover_margin").notna()].copy()
        if work.empty:
            return work.drop(columns=["_guided_hover_margin"], errors="ignore")
        work = work.drop(columns=["rank"], errors="ignore")
        if objective in {"closest_tethered_hover", "closest_untethered_hover"}:
            work["_margin_group"] = (
                _finite_series(work, "_guided_hover_margin") >= 0
            ).astype(int)
            work["_margin_distance"] = _finite_series(
                work, "_guided_hover_margin"
            ).abs()
            work = work.sort_values(
                ["_margin_group", "_margin_distance", "diameter_m"],
                ascending=[True, True, True],
                na_position="last",
            ).drop(columns=["_margin_group", "_margin_distance"])
        else:
            work = work.sort_values(
                ["_guided_hover_margin", "diameter_m"],
                ascending=[False, True],
                na_position="last",
            )
        work.insert(0, "rank", range(1, len(work) + 1))
        return work.drop(columns=["_guided_hover_margin"]).reset_index(drop=True)
    metadata = GUIDED_OBJECTIVES.get(
        objective, GUIDED_OBJECTIVES["best_balanced_design"]
    )
    decision_objective = metadata["decision_objective"]
    if decision_objective is not None:
        ranked = rank_candidates(
            candidates, str(decision_objective), include_infeasible=False
        )
        metric = str(metadata["metric"])
        if metric in ranked:
            ranked = ranked[_finite_series(ranked, metric).notna()].copy()
        return ranked.reset_index(drop=True)

    work = rank_candidates(candidates, "balanced_first_build", include_infeasible=False)
    diagnostic = _finite_series(work, "measurement_snr")
    fallback = _finite_series(work, "b_odd_force_N")
    work["_guided_diagnostic"] = diagnostic.where(diagnostic.notna(), fallback)
    work = work[work["_guided_diagnostic"].notna()].copy()
    if work.empty:
        return work.drop(columns=["_guided_diagnostic"], errors="ignore")
    work = work.drop(columns=["rank"], errors="ignore").sort_values(
        ["_guided_diagnostic", "diameter_m"],
        ascending=[False, True],
        na_position="last",
    )
    work.insert(0, "rank", range(1, len(work) + 1))
    return work.drop(columns=["_guided_diagnostic"]).reset_index(drop=True)


def _first_candidate(candidates: pd.DataFrame, objective: str) -> dict[str, Any]:
    ranked = rank_guided_candidates(candidates, objective)
    return dict(ranked.iloc[0].to_dict()) if not ranked.empty else {}


def _authoritative_candidate(candidates: pd.DataFrame) -> dict[str, Any]:
    if candidates.empty or "authoritative_rank_eligible" not in candidates:
        return {}
    work = candidates[
        candidates["authoritative_rank_eligible"].fillna(False).astype(bool)
    ].copy()
    if work.empty:
        return {}
    score = _finite_series(work, "authoritative_robust_score").fillna(-1.0)
    work["_authority_score"] = score
    work = work.sort_values(
        ["_authority_score", "authoritative_rank"],
        ascending=[False, True],
        na_position="last",
    )
    return dict(work.iloc[0].drop(labels=["_authority_score"]).to_dict())


def build_guided_recommendations(
    candidates: pd.DataFrame,
    selected_objective: str,
    *,
    near_hover_threshold_kg: float = DEFAULT_NEAR_HOVER_THRESHOLD_KG,
) -> list[dict[str, Any]]:
    selected_label = guided_objective_label(selected_objective)
    definitions = (
        (
            "Best overall",
            selected_label,
            selected_objective,
            f"Ranks highest for {selected_label.lower()} after the active constraints. Exploratory decision aid only.",
        ),
        (
            "Cheapest",
            "Lowest finite rough-order cost",
            "lowest_cost",
            "Lowest finite cost estimate in the visible candidate set; cost is comparative and not procurement guidance.",
        ),
        (
            "Strongest lift",
            "Highest modeled legacy secondary B-odd lift equivalent",
            "highest_lift",
            "Highest modeled lift equivalent among candidates that pass the active constraints.",
        ),
        (
            "Most efficient",
            "Highest modeled lift per kW",
            "best_lift_per_kw",
            "Uses the existing modeled lift-per-kW metric; this is not an experimental efficiency claim.",
        ),
        (
            "Best budget prototype",
            "Most modeled lift per dollar",
            "best_lift_per_dollar",
            "Best modeled lift per $1,000 within the active budget filter; physical build remains locked.",
        ),
        (
            "Closest to tethered hover",
            "Tethered margin closest to the hover threshold",
            "closest_tethered_hover",
            "Closest finite tethered margin to 0 kg from below, then the nearest positive margin. Physical build remains locked.",
        ),
        (
            "Closest to untethered hover",
            "Untethered margin closest to the hover threshold",
            "closest_untethered_hover",
            "Closest finite untethered margin to 0 kg from below, then positive margins, after onboard power and energy mass are included.",
        ),
        (
            "Best diagnostic candidate",
            "Strongest modeled diagnostic signal if hover is not reachable",
            "best_diagnostic_if_no_hover",
            "Prefers modeled measurement SNR, then the legacy secondary B-odd diagnostic. This does not create authoritative support or build authorization.",
        ),
    )
    recommendations: list[dict[str, Any]] = []
    for label, best_for, objective, explanation in definitions:
        objective_candidates = candidates
        if objective == "best_diagnostic_if_no_hover" and not candidates.empty:
            diagnostic_mask = [
                hover_feasibility_class(row, near_hover_threshold_kg)["diagnostic_only"]
                for row in candidates.to_dict("records")
            ]
            diagnostic_candidates = candidates[
                pd.Series(diagnostic_mask, index=candidates.index)
            ].copy()
            if not diagnostic_candidates.empty:
                objective_candidates = diagnostic_candidates
        candidate = _first_candidate(objective_candidates, objective)
        classification = (
            hover_feasibility_class(candidate, near_hover_threshold_kg)
            if candidate
            else {}
        )
        closure = gap_closure_requirements(candidate, "tethered") if candidate else {}
        recommendations.append(
            {
                "label": label,
                "best_for": best_for,
                "candidate": candidate,
                "explanation": explanation,
                "empty_reason": "No finite candidate meets the active constraints.",
                "hover_classification": classification,
                "closure": closure,
            }
        )
    return recommendations


def recommendation_candidate_ids(
    recommendations: Sequence[Mapping[str, Any]],
) -> tuple[str, ...]:
    values: list[str] = []
    for recommendation in recommendations:
        candidate = recommendation.get("candidate")
        if not isinstance(candidate, Mapping):
            continue
        design_id = str(candidate.get("design_id") or "").strip()
        if design_id and design_id not in values:
            values.append(design_id)
    return tuple(values)


def candidate_explanation_data(
    candidate: Mapping[str, Any],
    objective: str,
    *,
    candidate_count: int,
    next_measurement: str,
    near_hover_threshold_kg: float = DEFAULT_NEAR_HOVER_THRESHOLD_KG,
) -> dict[str, str]:
    if not candidate:
        return {
            "why": "No finite candidate meets the active guided constraints.",
            "tradeoffs": "Relax one constraint or allow exploratory candidates to inspect the current modeled set.",
            "blocker": "Candidate unavailable",
            "closer_hover_path": "Hover path unavailable",
            "hover_relevance": "Diagnostic status unavailable",
            "next_measurement": next_measurement or "Real diagnostic data required",
        }

    design_id = str(candidate.get("design_id") or "Selected candidate")
    try:
        rank = int(candidate.get("rank"))
    except (TypeError, ValueError, OverflowError):
        rank = 0
    rank_phrase = (
        "ranks highest"
        if rank == 1
        else (f"is ranked #{rank}" if rank > 1 else "is included in the ranking")
    )
    blocker = _plain_label(candidate.get("bottleneck") or "unresolved burden")
    power = _display_number(candidate.get("total_power_kW"), "kW")
    cost = _display_currency(candidate.get("estimated_build_cost_usd"))
    diameter = _display_number(candidate.get("diameter_m"), "m")
    classification = hover_feasibility_class(candidate, near_hover_threshold_kg)
    margin = hover_margin_display(classification.get("tethered_margin_kg"))
    return {
        "why": (
            f"{design_id} {rank_phrase} for {guided_objective_label(objective).lower()} among "
            f"{candidate_count} visible candidate(s). This is an exploratory decision aid only."
        ),
        "tradeoffs": (
            f"It combines a {diameter} article, {power} modeled power, {cost} rough-order cost, "
            f"and a tethered hover margin of {margin}. These values are comparisons, not feasibility proof."
        ),
        "blocker": f"Main blocker: {blocker}.",
        "closer_hover_path": (
            f"Closer hover path: {str(classification['nearest_path']).lower()}."
        ),
        "hover_relevance": hover_status_statement(classification),
        "next_measurement": (
            f"Next useful measurement: {next_measurement or 'real diagnostic data required'}."
        ),
    }


def build_comparison_data(
    candidates: Sequence[Mapping[str, Any]],
    *,
    limit: int = 5,
) -> dict[str, Any]:
    selected = [
        dict(candidate) for candidate in candidates[: max(1, min(int(limit), 5))]
    ]
    candidate_ids = [
        str(candidate.get("design_id") or f"Candidate {index + 1}")
        for index, candidate in enumerate(selected)
    ]
    rows: list[dict[str, Any]] = []
    for metric, label, lower_is_better in COMPARISON_METRICS:
        if metric == "tethered_hover_margin_kg":
            numeric = [hover_margin_kg(candidate, "tethered") for candidate in selected]
        elif metric == "untethered_hover_margin_kg":
            numeric = [
                hover_margin_kg(candidate, "untethered") for candidate in selected
            ]
        else:
            numeric = [_finite_value(candidate.get(metric)) for candidate in selected]
        finite = [value for value in numeric if value is not None]
        best = (min(finite) if lower_is_better else max(finite)) if finite else None
        rows.append(
            {
                "metric": metric,
                "label": label,
                "lower_is_better": lower_is_better,
                "values": [
                    {
                        "design_id": candidate_id,
                        "value": value,
                        "is_best": best is not None
                        and value is not None
                        and math.isclose(value, best, rel_tol=1e-9, abs_tol=1e-12),
                    }
                    for candidate_id, value in zip(candidate_ids, numeric)
                ],
            }
        )

    authority_values = [
        str(candidate.get("authoritative_candidate_state") or "unavailable")
        for candidate in selected
    ]
    priorities = [AUTHORITY_PRIORITY.get(value, -1) for value in authority_values]
    best_priority = max(priorities) if priorities else -1
    rows.append(
        {
            "metric": "authoritative_candidate_state",
            "label": "Risk / authority state",
            "lower_is_better": False,
            "values": [
                {
                    "design_id": candidate_id,
                    "value": value,
                    "is_best": priority == best_priority and priority >= 0,
                }
                for candidate_id, value, priority in zip(
                    candidate_ids, authority_values, priorities
                )
            ],
        }
    )
    return {"candidate_ids": candidate_ids, "rows": rows}


def _finite_value(value: object) -> float | None:
    try:
        numeric = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return numeric if math.isfinite(numeric) else None


def _display_number(value: object, unit: str) -> str:
    numeric = _finite_value(value)
    return "n/a" if numeric is None else f"{numeric:,.3g} {unit}"


def _display_currency(value: object) -> str:
    numeric = _finite_value(value)
    return "n/a" if numeric is None else f"${numeric:,.0f}"


def _plain_label(value: object) -> str:
    text = str(value or "").replace("_", " ").replace("-", " ").strip()
    return text[:1].upper() + text[1:] if text else "Unresolved burden"
