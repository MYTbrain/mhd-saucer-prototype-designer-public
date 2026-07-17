from dataclasses import replace
from itertools import product
from typing import Iterable

from .solver import PrototypeConfig, PrototypeSolution, solve_prototype


def grid_search(
    base_config: PrototypeConfig,
    diameters_m: Iterable[float],
    B_T_values: Iterable[float],
    sigma_values: Iterable[float],
    delta_values: Iterable[float],
    pressure_targets_Pa: Iterable[float],
    objective: str = "minimum_tethered_hover_power",
) -> list[PrototypeSolution]:
    solutions: list[PrototypeSolution] = []
    for diameter, B, sigma, delta, pressure in product(
        diameters_m, B_T_values, sigma_values, delta_values, pressure_targets_Pa
    ):
        cfg = replace(
            base_config,
            diameter_m=diameter,
            B_T=B,
            sigma_S_m=sigma,
            interaction_thickness_m=delta,
            target_pressure_Pa=pressure,
        )
        solutions.append(solve_prototype(cfg))
    return sorted(solutions, key=lambda s: objective_score(s, objective), reverse=True)


def objective_score(solution: PrototypeSolution, objective: str) -> float:
    if objective == "max_b_odd_force":
        return solution.measurement.b_odd_force_N
    if objective == "max_pressure_density":
        return solution.pressure_density_Pa
    if objective == "minimum_tethered_hover_power":
        if not solution.hover.tethered_hover:
            return -1e30 + solution.hover.force_margin_tethered_N
        return -solution.total_external_power_W
    if objective == "minimum_tethered_hover_mass":
        if not solution.hover.tethered_hover:
            return -1e30 + solution.hover.force_margin_tethered_N
        return -solution.tethered_onboard_mass_kg
    if objective == "minimum_untethered_gap":
        return solution.hover.force_margin_untethered_N
    if objective == "best_scaling_path":
        return (
            solution.pressure_density_Pa
            * max(solution.measurement.snr, 0.0)
            / max(solution.total_external_power_W, 1.0)
        )
    return solution.thrust_N


def pareto_filter(solutions: list[PrototypeSolution]) -> list[PrototypeSolution]:
    """Simple Pareto filter over force high, power low, mass low."""
    frontier: list[PrototypeSolution] = []
    for s in solutions:
        dominated = False
        for other in solutions:
            if other is s:
                continue
            better_or_equal = (
                other.thrust_N >= s.thrust_N
                and other.total_external_power_W <= s.total_external_power_W
                and other.tethered_onboard_mass_kg <= s.tethered_onboard_mass_kg
            )
            strictly_better = (
                other.thrust_N > s.thrust_N
                or other.total_external_power_W < s.total_external_power_W
                or other.tethered_onboard_mass_kg < s.tethered_onboard_mass_kg
            )
            if better_or_equal and strictly_better:
                dominated = True
                break
        if not dominated:
            frontier.append(s)
    return frontier
