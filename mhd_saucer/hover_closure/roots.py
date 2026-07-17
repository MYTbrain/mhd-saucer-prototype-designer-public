"""Certified bounded fixed-point isolation with tangent-root handling."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import replace
from typing import Any, Protocol, Sequence

import numpy as np

from .types import (
    ClosedInterval,
    CompleteSystemSolution,
    FixedPointRootRecord,
    FixedPointRootSet,
    OutcomeCode,
    RootIsolationInterval,
    RootIsolationStatus,
    RootStability,
)


class ResidualOracle(Protocol):
    def residual_kg(self, mass_kg: float) -> float: ...
    def assembled_mass_kg(self, mass_kg: float) -> float: ...
    def residual_interval_kg(
        self, low_kg: float, high_kg: float
    ) -> ClosedInterval | None: ...
    def residual_derivative_interval(
        self, low_kg: float, high_kg: float
    ) -> ClosedInterval | None: ...


class PolynomialResidualOracle:
    """Exact-enough polynomial oracle used by goldens and analytic closure models."""

    def __init__(self, coefficients_ascending: Sequence[float]) -> None:
        if not coefficients_ascending:
            raise ValueError("at least one polynomial coefficient is required")
        self.coefficients = tuple(float(value) for value in coefficients_ascending)
        if not all(math.isfinite(value) for value in self.coefficients):
            raise ValueError("polynomial coefficients must be finite")

    def residual_kg(self, mass_kg: float) -> float:
        return float(
            math.fsum(
                coefficient * mass_kg**power
                for power, coefficient in enumerate(self.coefficients)
            )
        )

    def assembled_mass_kg(self, mass_kg: float) -> float:
        return mass_kg + self.residual_kg(mass_kg)

    def _derivative_coefficients(self, order: int = 1) -> tuple[float, ...]:
        coefficients = self.coefficients
        for _ in range(order):
            coefficients = tuple(
                index * value for index, value in enumerate(coefficients) if index > 0
            )
            if not coefficients:
                return (0.0,)
        return coefficients

    @staticmethod
    def _evaluate(coefficients: Sequence[float], value: float) -> float:
        return float(
            math.fsum(
                coefficient * value**power
                for power, coefficient in enumerate(coefficients)
            )
        )

    @staticmethod
    def _real_roots(coefficients_ascending: Sequence[float]) -> tuple[float, ...]:
        trimmed = list(coefficients_ascending)
        while len(trimmed) > 1 and abs(trimmed[-1]) == 0.0:
            trimmed.pop()
        if len(trimmed) <= 1:
            return ()
        roots = np.roots(list(reversed(trimmed)))
        return tuple(
            sorted(float(root.real) for root in roots if abs(float(root.imag)) <= 1e-10)
        )

    def _range(
        self, coefficients: Sequence[float], low: float, high: float
    ) -> ClosedInterval:
        derivative = tuple(
            index * value for index, value in enumerate(coefficients) if index > 0
        )
        points = [low, high]
        for root in self._real_roots(derivative):
            if low <= root <= high:
                points.append(root)
        values = [self._evaluate(coefficients, point) for point in points]
        return ClosedInterval(min(values), max(values))

    def residual_interval_kg(self, low_kg: float, high_kg: float) -> ClosedInterval:
        return self._range(self.coefficients, low_kg, high_kg)

    def residual_derivative_interval(
        self, low_kg: float, high_kg: float
    ) -> ClosedInterval:
        return self._range(self._derivative_coefficients(), low_kg, high_kg)

    def stationary_points(self, low_kg: float, high_kg: float) -> tuple[float, ...]:
        return tuple(
            root
            for root in self._real_roots(self._derivative_coefficients())
            if low_kg <= root <= high_kg
        )

    def mass_derivative(self, mass_kg: float) -> float:
        return 1.0 + self._evaluate(self._derivative_coefficients(), mass_kg)

    def assess_root(
        self, mass_kg: float
    ) -> tuple[bool, tuple[str, ...], CompleteSystemSolution | None]:
        return True, (), None


def _normalized_residual(residual: float, mass: float) -> float:
    return abs(residual) / max(1.0, abs(mass))


def _grid(lower: float, upper: float, count: int) -> tuple[float, ...]:
    if count < 3:
        raise ValueError("scan_points must be at least three")
    if lower < 0.0 or upper <= lower:
        raise ValueError("invalid mass scan bounds")
    if lower == 0.0:
        positive_low = max(1e-12, 1e-12 * upper)
        return (0.0,) + tuple(
            float(value) for value in np.geomspace(positive_low, upper, count - 1)
        )
    return tuple(float(value) for value in np.geomspace(lower, upper, count))


def _bisection(
    oracle: ResidualOracle,
    low: float,
    high: float,
    residual_tolerance: float,
    width_tolerance: float,
    max_iterations: int,
) -> tuple[float, tuple[float, float], int] | None:
    f_low = oracle.residual_kg(low)
    f_high = oracle.residual_kg(high)
    evaluations = 2
    if not (math.isfinite(f_low) and math.isfinite(f_high)) or f_low * f_high > 0.0:
        return None
    if f_low == 0.0:
        return low, (low, low), evaluations
    if f_high == 0.0:
        return high, (high, high), evaluations
    best = low if abs(f_low) <= abs(f_high) else high
    for _ in range(max_iterations):
        midpoint = (low + high) / 2.0
        if midpoint in {low, high}:
            break
        f_mid = oracle.residual_kg(midpoint)
        evaluations += 1
        if not math.isfinite(f_mid):
            return None
        if abs(f_mid) < abs(oracle.residual_kg(best)):
            best = midpoint
            evaluations += 1
        relative_width = (high - low) / max(1.0, abs(midpoint))
        if (
            _normalized_residual(f_mid, midpoint) <= residual_tolerance
            and relative_width <= width_tolerance
        ):
            return midpoint, (low, high), evaluations
        if f_mid == 0.0:
            # Floating polynomial cancellation can produce a small plateau of
            # exact zeros. Keep shrinking a symmetric bracket so independent
            # detection paths converge to the same numerical representative.
            quarter = (high - low) / 4.0
            new_low = midpoint - quarter
            new_high = midpoint + quarter
            f_new_low = oracle.residual_kg(new_low)
            f_new_high = oracle.residual_kg(new_high)
            evaluations += 2
            best = midpoint
            if f_new_low * f_new_high <= 0.0:
                low, high = new_low, new_high
                f_low, f_high = f_new_low, f_new_high
                continue
            if relative_width <= width_tolerance:
                return midpoint, (low, high), evaluations
        if f_low * f_mid < 0.0:
            high, f_high = midpoint, f_mid
        else:
            low, f_low = midpoint, f_mid
    residual = oracle.residual_kg(best)
    evaluations += 1
    relative_width = (high - low) / max(1.0, abs(best))
    if (
        _normalized_residual(residual, best) <= residual_tolerance
        and relative_width <= width_tolerance
    ):
        return best, (low, high), evaluations
    return None


def _golden_min_abs(
    oracle: ResidualOracle,
    low: float,
    high: float,
    width_tolerance: float,
    max_iterations: int,
) -> tuple[float, float, tuple[float, float], int]:
    ratio = (math.sqrt(5.0) - 1.0) / 2.0
    left, right = low, high
    x1 = right - ratio * (right - left)
    x2 = left + ratio * (right - left)
    f1 = abs(oracle.residual_kg(x1))
    f2 = abs(oracle.residual_kg(x2))
    evaluations = 2
    for _ in range(max_iterations):
        if (right - left) / max(1.0, abs((left + right) / 2.0)) <= width_tolerance:
            break
        if f1 <= f2:
            right, x2, f2 = x2, x1, f1
            x1 = right - ratio * (right - left)
            f1 = abs(oracle.residual_kg(x1))
        else:
            left, x1, f1 = x1, x2, f2
            x2 = left + ratio * (right - left)
            f2 = abs(oracle.residual_kg(x2))
        evaluations += 1
    midpoint = (left + right) / 2.0
    candidates = ((x1, f1), (x2, f2), (midpoint, abs(oracle.residual_kg(midpoint))))
    evaluations += 1
    best_x, best_value = min(candidates, key=lambda item: (item[1], item[0]))
    return best_x, best_value, (left, right), evaluations


def _mass_slopes(
    oracle: ResidualOracle,
    mass: float,
    lower: float,
    upper: float,
) -> tuple[float | None, float | None, bool]:
    exact = getattr(oracle, "mass_derivative", None)
    if callable(exact):
        value = float(exact(mass))
        if math.isfinite(value):
            return value, value, False
        return None, None, True
    h = max(1e-6, 1e-6 * abs(mass))
    center = oracle.assembled_mass_kg(mass)
    incomplete = not math.isfinite(center)
    left = None
    right = None
    if mass - h >= lower:
        value = oracle.assembled_mass_kg(mass - h)
        if math.isfinite(center) and math.isfinite(value):
            left = (center - value) / h
        else:
            incomplete = True
    if mass + h <= upper:
        value = oracle.assembled_mass_kg(mass + h)
        if math.isfinite(center) and math.isfinite(value):
            right = (value - center) / h
        else:
            incomplete = True
    return left, right, incomplete


def _stability(
    left: float | None,
    right: float | None,
    incomplete: bool = False,
) -> RootStability:
    if incomplete:
        return RootStability.INCOMPLETE
    values = [
        abs(value)
        for value in (left, right)
        if value is not None and math.isfinite(value)
    ]
    if not values:
        return RootStability.INCOMPLETE
    if all(value < 1.0 - 1e-6 for value in values):
        return RootStability.STABLE
    if any(value > 1.0 + 1e-6 for value in values):
        return RootStability.UNSTABLE
    return RootStability.MARGINAL


def isolate_fixed_points(
    oracle: ResidualOracle,
    lower_mass_kg: float,
    upper_mass_kg: float,
    *,
    scan_points: int = 256,
    residual_tolerance: float = 1e-9,
    width_tolerance: float = 1e-9,
    dedup_abs_kg: float = 1e-9,
    dedup_rel: float = 1e-8,
    max_bisection_iterations: int = 100,
    max_tangent_iterations: int = 100,
    max_adaptive_depth: int = 32,
    max_adaptive_cells: int = 4096,
) -> FixedPointRootSet:
    """Isolate every certifiable simple or tangent root within declared bounds."""

    points = _grid(lower_mass_kg, upper_mass_kg, scan_points)
    values: list[float] = []
    evaluation_count = 0
    nonfinite = False
    for point in points:
        value = oracle.residual_kg(point)
        evaluation_count += 1
        values.append(value)
        if not math.isfinite(value):
            nonfinite = True

    if not nonfinite:
        global_interval = oracle.residual_interval_kg(lower_mass_kg, upper_mass_kg)
        if global_interval is not None and not global_interval.contains_zero():
            stationary = getattr(oracle, "stationary_points", None)
            has_stationary = bool(
                callable(stationary) and stationary(lower_mass_kg, upper_mass_kg)
            )
            disposition = (
                "certified_nonzero_local_minimum_global"
                if has_stationary
                else "certified_global_root_free"
            )
            derivative_interval = oracle.residual_derivative_interval(
                lower_mass_kg, upper_mass_kg
            )
            return FixedPointRootSet(
                scan_lower_mass_kg=lower_mass_kg,
                scan_upper_mass_kg=upper_mass_kg,
                scan_points=scan_points,
                roots=(),
                isolation_intervals=(
                    RootIsolationInterval(
                        lower_mass_kg,
                        upper_mass_kg,
                        disposition,
                        global_interval,
                        derivative_interval,
                    ),
                ),
                root_isolation_status=RootIsolationStatus.COMPLETE,
                coverage_complete=True,
                outcome_codes=(OutcomeCode.NO_MASS_POWER_FIXED_POINT.value,),
                primary_outcome=OutcomeCode.NO_MASS_POWER_FIXED_POINT.value,
                primary_root_mass_kg=None,
                evaluation_count=evaluation_count,
            )

    candidate_rows: list[tuple[float, str, tuple[float, float]]] = []
    sign_brackets: set[tuple[float, float]] = set()
    intervals: list[RootIsolationInterval] = []
    queue: deque[tuple[float, float, int]] = deque()
    queued_methods: dict[tuple[float, float, int], set[str]] = {}
    incomplete = False

    def enqueue(low: float, high: float, depth: int, method: str) -> None:
        key = (low, high, depth)
        if key not in queued_methods:
            queued_methods[key] = set()
            queue.append(key)
        queued_methods[key].add(method)

    for index, (point, value) in enumerate(zip(points, values)):
        if math.isfinite(value) and value == 0.0:
            candidate_rows.append((point, "sampled_zero", (point, point)))
        if 0 < index < len(points) - 1 and all(
            math.isfinite(v) for v in values[index - 1 : index + 2]
        ):
            if abs(value) <= abs(values[index - 1]) and abs(value) <= abs(
                values[index + 1]
            ):
                enqueue(
                    points[index - 1],
                    points[index + 1],
                    0,
                    "sampled_abs_residual_local_minimum",
                )
            left_secant = (value - values[index - 1]) / (point - points[index - 1])
            right_secant = (values[index + 1] - value) / (points[index + 1] - point)
            if left_secant * right_secant < 0.0:
                enqueue(
                    points[index - 1],
                    points[index + 1],
                    0,
                    "secant_slope_reversal",
                )

    for index in range(len(points) - 1):
        low, high = points[index], points[index + 1]
        f_low, f_high = values[index], values[index + 1]
        if not (math.isfinite(f_low) and math.isfinite(f_high)):
            intervals.append(RootIsolationInterval(low, high, "nonfinite_scan_segment"))
            continue
        if f_low * f_high < 0.0:
            sign_brackets.add((low, high))
        residual_interval = oracle.residual_interval_kg(low, high)
        derivative_interval = oracle.residual_derivative_interval(low, high)
        if residual_interval is None:
            if f_low * f_high >= 0.0:
                incomplete = True
                intervals.append(
                    RootIsolationInterval(low, high, "uncertified_interval")
                )
            continue
        if not residual_interval.contains_zero():
            intervals.append(
                RootIsolationInterval(
                    low,
                    high,
                    "certified_root_free",
                    residual_interval,
                    derivative_interval,
                )
            )
            continue
        if derivative_interval is not None and not derivative_interval.contains_zero():
            if f_low * f_high < 0.0:
                intervals.append(
                    RootIsolationInterval(
                        low,
                        high,
                        "certified_monotone_simple_root",
                        residual_interval,
                        derivative_interval,
                    )
                )
            elif (
                _normalized_residual(f_low, low) > residual_tolerance
                and _normalized_residual(f_high, high) > residual_tolerance
            ):
                intervals.append(
                    RootIsolationInterval(
                        low,
                        high,
                        "certified_monotone_root_free",
                        residual_interval,
                        derivative_interval,
                    )
                )
            else:
                intervals.append(
                    RootIsolationInterval(
                        low,
                        high,
                        "certified_monotone_endpoint_root",
                        residual_interval,
                        derivative_interval,
                    )
                )
            continue
        enqueue(low, high, 0, "derivative_stationary_candidate")

    seen_cells: set[tuple[float, float, int]] = set()
    adaptive_cells = 0
    while queue:
        low, high, depth = queue.popleft()
        key = (low, high, depth)
        detection_methods = queued_methods.pop(key, {"adaptive_tangent_candidate"})
        if key in seen_cells:
            continue
        seen_cells.add(key)
        adaptive_cells += 1
        if adaptive_cells > max_adaptive_cells:
            incomplete = True
            intervals.append(
                RootIsolationInterval(
                    low, high, "adaptive_cell_budget_exhausted", depth=depth
                )
            )
            break
        residual_interval = oracle.residual_interval_kg(low, high)
        derivative_interval = oracle.residual_derivative_interval(low, high)
        if residual_interval is None:
            incomplete = True
            intervals.append(
                RootIsolationInterval(
                    low, high, "missing_interval_certificate", depth=depth
                )
            )
            continue
        if not residual_interval.contains_zero():
            intervals.append(
                RootIsolationInterval(
                    low,
                    high,
                    "certified_nonzero_local_minimum",
                    residual_interval,
                    derivative_interval,
                    depth,
                )
            )
            continue
        f_low = oracle.residual_kg(low)
        f_high = oracle.residual_kg(high)
        evaluation_count += 2
        if not (math.isfinite(f_low) and math.isfinite(f_high)):
            nonfinite = True
            intervals.append(
                RootIsolationInterval(
                    low,
                    high,
                    "nonfinite_adaptive_segment",
                    residual_interval,
                    derivative_interval,
                    depth,
                )
            )
            continue
        if derivative_interval is not None and not derivative_interval.contains_zero():
            if f_low * f_high < 0.0:
                sign_brackets.add((low, high))
                intervals.append(
                    RootIsolationInterval(
                        low,
                        high,
                        "certified_monotone_simple_root",
                        residual_interval,
                        derivative_interval,
                        depth,
                    )
                )
            elif f_low == 0.0 or f_high == 0.0:
                intervals.append(
                    RootIsolationInterval(
                        low,
                        high,
                        "certified_monotone_endpoint_root",
                        residual_interval,
                        derivative_interval,
                        depth,
                    )
                )
            else:
                intervals.append(
                    RootIsolationInterval(
                        low,
                        high,
                        "certified_monotone_root_free",
                        residual_interval,
                        derivative_interval,
                        depth,
                    )
                )
            continue
        relative_width = (high - low) / max(1.0, abs((low + high) / 2.0))
        if depth >= max_adaptive_depth or relative_width <= width_tolerance:
            minimum_mass, minimum, bracket, used = _golden_min_abs(
                oracle, low, high, width_tolerance, max_tangent_iterations
            )
            evaluation_count += used
            stationary = getattr(oracle, "stationary_points", None)
            if callable(stationary):
                for stationary_point in stationary(low, high):
                    stationary_residual = abs(oracle.residual_kg(stationary_point))
                    evaluation_count += 1
                    if stationary_residual <= minimum:
                        minimum_mass = stationary_point
                        minimum = stationary_residual
                        bracket = (stationary_point, stationary_point)
            refined_relative_width = (bracket[1] - bracket[0]) / max(
                1.0, abs(minimum_mass)
            )
            if (
                _normalized_residual(minimum, minimum_mass) <= residual_tolerance
                and refined_relative_width <= width_tolerance
            ):
                candidate_rows.append(
                    (minimum_mass, "tangent_interval_refinement", bracket)
                )
                for method in sorted(detection_methods):
                    candidate_rows.append((minimum_mass, method, bracket))
                intervals.append(
                    RootIsolationInterval(
                        low,
                        high,
                        "verified_tangent_root",
                        residual_interval,
                        derivative_interval,
                        depth,
                    )
                )
            else:
                incomplete = True
                intervals.append(
                    RootIsolationInterval(
                        low,
                        high,
                        "root_isolation_incomplete",
                        residual_interval,
                        derivative_interval,
                        depth,
                    )
                )
            continue
        midpoint = math.sqrt(low * high) if low > 0.0 else (low + high) / 2.0
        if midpoint in {low, high}:
            midpoint = (low + high) / 2.0
        if midpoint in {low, high}:
            incomplete = True
            intervals.append(
                RootIsolationInterval(
                    low,
                    high,
                    "midpoint_resolution_exhausted",
                    residual_interval,
                    derivative_interval,
                    depth,
                )
            )
            continue
        for method in detection_methods:
            enqueue(low, midpoint, depth + 1, method)
            enqueue(midpoint, high, depth + 1, method)

    for low, high in sorted(sign_brackets):
        result = _bisection(
            oracle,
            low,
            high,
            residual_tolerance,
            width_tolerance,
            max_bisection_iterations,
        )
        if result is None:
            incomplete = True
            intervals.append(
                RootIsolationInterval(low, high, "sign_bracket_refinement_failed")
            )
            continue
        sign_root, bracket, used = result
        evaluation_count += used
        candidate_rows.append((sign_root, "sign_change_bisection", bracket))

    stationary = getattr(oracle, "stationary_points", None)
    stationary_roots: tuple[float, ...] = ()
    if callable(stationary):
        stationary_roots = tuple(
            point
            for point in stationary(lower_mass_kg, upper_mass_kg)
            if _normalized_residual(oracle.residual_kg(point), point)
            <= residual_tolerance
        )
        evaluation_count += len(stationary_roots)

    merged: list[dict[str, Any]] = []
    for mass, method, bracket in sorted(
        candidate_rows, key=lambda row: (row[0], row[1])
    ):
        methods = {method}
        if stationary_roots:
            nearest = min(
                stationary_roots, key=lambda point: (abs(point - mass), point)
            )
            snap_radius = 1e-3 * max(1.0, abs(mass))
            if abs(nearest - mass) <= snap_radius:
                mass = nearest
                methods.add("stationary_snap")
                bracket = (nearest, nearest)
        residual = oracle.residual_kg(mass)
        evaluation_count += 1
        if (
            not math.isfinite(residual)
            or _normalized_residual(residual, mass) > residual_tolerance
        ):
            continue
        tolerance_match = None
        for row in merged:
            tolerance = max(
                dedup_abs_kg, dedup_rel * max(abs(mass), abs(row["mass"]), 1.0)
            )
            if abs(mass - row["mass"]) <= tolerance:
                tolerance_match = row
                break
        if tolerance_match is None:
            merged.append(
                {
                    "mass": mass,
                    "methods": methods,
                    "brackets": {bracket},
                    "residual": residual,
                }
            )
        else:
            tolerance_match["methods"].update(methods)
            tolerance_match["brackets"].add(bracket)
            current_score = (
                _normalized_residual(
                    tolerance_match["residual"], tolerance_match["mass"]
                ),
                tolerance_match["mass"],
            )
            candidate_score = (_normalized_residual(residual, mass), mass)
            if candidate_score < current_score:
                tolerance_match["mass"] = mass
                tolerance_match["residual"] = residual

    roots: list[FixedPointRootRecord] = []
    assess = getattr(oracle, "assess_root", None)
    for row in sorted(merged, key=lambda item: item["mass"]):
        mass = float(row["mass"])
        residual = float(oracle.residual_kg(mass))
        evaluation_count += 1
        left, right, slope_incomplete = _mass_slopes(
            oracle, mass, lower_mass_kg, upper_mass_kg
        )
        stability = _stability(left, right, slope_incomplete)
        if callable(assess):
            physically_valid, capacity_outcomes, solution = assess(mass)
        else:
            physically_valid, capacity_outcomes, solution = True, (), None
        roots.append(
            FixedPointRootRecord(
                mass_kg=mass,
                residual_kg=residual,
                normalized_residual=_normalized_residual(residual, mass),
                originating_methods=tuple(sorted(row["methods"])),
                originating_brackets_kg=tuple(sorted(row["brackets"])),
                dmass_dassumed_left=left,
                dmass_dassumed_right=right,
                algebraic_closure_verified=True,
                physical_capacity_constraints_passed=bool(physically_valid),
                mass_feedback_stability=stability,
                robust_interval_closure="not_evaluated_single_root",
                flight_stability_not_evaluated=True,
                physically_valid=bool(physically_valid),
                capacity_outcomes=tuple(capacity_outcomes),
                solution=solution,
            )
        )

    if any(root.mass_feedback_stability is RootStability.INCOMPLETE for root in roots):
        incomplete = True

    stable_indices = [
        index
        for index, root in enumerate(roots)
        if root.physically_valid
        and root.mass_feedback_stability is RootStability.STABLE
    ]
    primary_index = (
        min(stable_indices, key=lambda index: roots[index].mass_kg)
        if stable_indices
        else None
    )
    if primary_index is not None:
        roots[primary_index] = replace(roots[primary_index], selected_primary=True)

    codes: list[str] = []
    if nonfinite:
        codes.append(OutcomeCode.NONFINITE_ACCOUNTING.value)
    if incomplete:
        codes.append(OutcomeCode.ROOT_ISOLATION_INCOMPLETE.value)
    if len(roots) > 1:
        codes.append(OutcomeCode.MULTIPLE_FIXED_POINTS.value)
    if len(stable_indices) > 1:
        codes.append(OutcomeCode.MULTIPLE_STABLE_FIXED_POINTS.value)
    if any(
        root.mass_feedback_stability is RootStability.STABLE and root.physically_valid
        for root in roots
    ):
        codes.append(OutcomeCode.STABLE_MASS_POWER_FIXED_POINT.value)
    if any(root.mass_feedback_stability is RootStability.UNSTABLE for root in roots):
        codes.append(OutcomeCode.UNSTABLE_MASS_POWER_FIXED_POINT.value)
    if any(root.mass_feedback_stability is RootStability.MARGINAL for root in roots):
        codes.append(OutcomeCode.MARGINAL_MASS_POWER_FIXED_POINT.value)
    if not roots and not nonfinite and not incomplete:
        codes.append(OutcomeCode.NO_MASS_POWER_FIXED_POINT.value)
    for root in roots:
        for code in root.capacity_outcomes:
            if code not in codes:
                codes.append(code)

    if nonfinite:
        primary_outcome = OutcomeCode.NONFINITE_ACCOUNTING.value
        status = RootIsolationStatus.NONFINITE
    elif incomplete:
        primary_outcome = OutcomeCode.ROOT_ISOLATION_INCOMPLETE.value
        status = RootIsolationStatus.INCOMPLETE
    elif len(stable_indices) > 1:
        primary_outcome = OutcomeCode.MULTIPLE_STABLE_FIXED_POINTS.value
        status = RootIsolationStatus.COMPLETE
    elif len(roots) > 1 and len(stable_indices) == 1:
        primary_outcome = OutcomeCode.MULTIPLE_FIXED_POINTS.value
        status = RootIsolationStatus.COMPLETE
    elif (
        roots
        and roots[0].mass_feedback_stability is RootStability.STABLE
        and roots[0].physically_valid
    ):
        primary_outcome = OutcomeCode.STABLE_MASS_POWER_FIXED_POINT.value
        status = RootIsolationStatus.COMPLETE
    elif roots and any(
        root.physically_valid and root.mass_feedback_stability is RootStability.UNSTABLE
        for root in roots
    ):
        primary_outcome = OutcomeCode.UNSTABLE_MASS_POWER_FIXED_POINT.value
        status = RootIsolationStatus.COMPLETE
    elif roots and any(
        root.physically_valid and root.mass_feedback_stability is RootStability.MARGINAL
        for root in roots
    ):
        primary_outcome = OutcomeCode.MARGINAL_MASS_POWER_FIXED_POINT.value
        status = RootIsolationStatus.COMPLETE
    elif roots and any(root.capacity_outcomes for root in roots):
        primary_outcome = next(
            code for root in roots for code in root.capacity_outcomes
        )
        status = RootIsolationStatus.COMPLETE
    else:
        primary_outcome = OutcomeCode.NO_MASS_POWER_FIXED_POINT.value
        status = RootIsolationStatus.COMPLETE

    return FixedPointRootSet(
        scan_lower_mass_kg=lower_mass_kg,
        scan_upper_mass_kg=upper_mass_kg,
        scan_points=scan_points,
        roots=tuple(roots),
        isolation_intervals=tuple(intervals),
        root_isolation_status=status,
        coverage_complete=status is RootIsolationStatus.COMPLETE,
        outcome_codes=tuple(codes),
        primary_outcome=primary_outcome,
        primary_root_mass_kg=(
            roots[primary_index].mass_kg if primary_index is not None else None
        ),
        evaluation_count=evaluation_count,
    )
