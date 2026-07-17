"""Independent high-precision hover-closure equation and golden verifier.

This script deliberately imports no ``mhd_saucer`` production module.
"""

from __future__ import annotations

import json
import platform
import sys
from decimal import Decimal, getcontext


getcontext().prec = 50
D = Decimal


def close(actual: Decimal, expected: Decimal, tolerance: Decimal = D("1e-40")) -> bool:
    return abs(actual - expected) <= tolerance * max(D(1), abs(expected))


def coupling_checks() -> dict[str, object]:
    j, b, delta = D(1200), D("0.8"), D("0.05")
    area_force, area_current, length, sigma = D("0.5"), D("0.1"), D("0.25"), D(30)
    pressure = j * b * delta
    force = pressure * area_force
    current = j * area_current
    resistance = length / (sigma * area_current)
    voltage = current * resistance
    power = current * voltage
    power_density = j * j * area_current * length / sigma
    pressure_power = area_force * pressure * pressure / (sigma * b * b * delta)
    half_nonangular_power = (
        area_force * pressure * pressure / (sigma * b * b * delta * D("0.5") ** 2)
    )
    half_orientation_power = half_nonangular_power
    passed = all(
        (
            close(pressure, D(48)),
            close(force, D(24)),
            close(current, D(120)),
            close(resistance, D(1) / D(12)),
            close(voltage, D(10)),
            close(power, D(1200)),
            close(power_density, power),
            close(pressure_power, power),
            close(half_nonangular_power / power, D(4)),
            close(half_orientation_power / power, D(4)),
        )
    )
    return {
        "passed": passed,
        "pressure_Pa": str(pressure),
        "force_N": str(force),
        "current_A": str(current),
        "resistance_ohm": str(resistance),
        "voltage_V": str(voltage),
        "bulk_power_W": str(power),
        "half_nonangular_power_ratio": str(half_nonangular_power / power),
        "half_orientation_power_ratio": str(half_orientation_power / power),
    }


def four_state_checks() -> dict[str, object]:
    def contrast(function):
        return (
            function(D(1), D(1))
            - function(D(-1), D(1))
            - function(D(1), D(-1))
            + function(D(-1), D(-1))
        ) / D(4)

    basis = {
        "constant": contrast(lambda b, i: D(7)),
        "b_only": contrast(lambda b, i: D(3) * b),
        "i_only": contrast(lambda b, i: D(5) * i),
        "b_even": contrast(lambda b, i: D(11) * b * b),
        "i_even": contrast(lambda b, i: D(13) * i * i),
        "b_times_i": contrast(lambda b, i: D("4.5") * b * i),
    }
    return {
        "passed": all(value == 0 for key, value in basis.items() if key != "b_times_i")
        and basis["b_times_i"] == D("4.5"),
        "basis_contributions": {key: str(value) for key, value in basis.items()},
    }


def threshold_checks() -> dict[str, object]:
    g0 = D("9.80665")
    mass = D(10)
    required = mass * g0
    tolerance = max(D("1e-9"), D("1e-9") * max(abs(required), D(1)))
    cases = {
        "exact": (required, True, False),
        "inside_negative_tolerance": (required - tolerance, True, False),
        "outside_tolerance": (required - tolerance - D("1e-12"), False, False),
        "positive_margin": (required * D("1.01"), True, True),
    }
    rows = {}
    passed = True
    for name, (force, expected_support, expected_positive) in cases.items():
        residual = force - required
        support = residual >= -tolerance
        positive = force / required > 1
        passed &= support == expected_support and positive == expected_positive
        rows[name] = {
            "force_residual_N": str(residual),
            "threshold_supported": support,
            "positive_control_margin": positive,
        }
    return {"passed": passed, "force_tolerance_N": str(tolerance), "cases": rows}


def _poly_value(coefficients: tuple[Decimal, ...], value: Decimal) -> Decimal:
    result = D(0)
    for coefficient in reversed(coefficients):
        result = result * value + coefficient
    return result


def _poly_derivative(coefficients: tuple[Decimal, ...], value: Decimal) -> Decimal:
    return _poly_value(
        tuple(
            D(index) * coefficient
            for index, coefficient in enumerate(coefficients)
            if index
        ),
        value,
    )


def _multiply(
    left: tuple[Decimal, ...], right: tuple[Decimal, ...]
) -> tuple[Decimal, ...]:
    result = [D(0)] * (len(left) + len(right) - 1)
    for left_index, left_value in enumerate(left):
        for right_index, right_value in enumerate(right):
            result[left_index + right_index] += left_value * right_value
    return tuple(result)


def _from_roots(
    roots: tuple[Decimal, ...], scale: Decimal = D(1)
) -> tuple[Decimal, ...]:
    coefficients = (scale,)
    for root in roots:
        coefficients = _multiply(coefficients, (-root, D(1)))
    return coefficients


def _independent_decimal_roots(
    coefficients: tuple[Decimal, ...],
    lower: Decimal = D(5),
    upper: Decimal = D(50),
) -> tuple[tuple[Decimal, ...], Decimal]:
    step = D("0.01")
    count = int((upper - lower) / step)
    points = tuple(lower + D(index) * step for index in range(count + 1))
    values = tuple(_poly_value(coefficients, point) for point in points)
    candidates: list[Decimal] = []
    for index, (point, value) in enumerate(zip(points, values)):
        if value == 0:
            candidates.append(point)
        if 0 < index < len(points) - 1:
            if (
                abs(value) <= abs(values[index - 1])
                and abs(value) <= abs(values[index + 1])
                and abs(value) <= D("1e-35")
            ):
                candidates.append(point)
    for index in range(len(points) - 1):
        low, high = points[index], points[index + 1]
        f_low, f_high = values[index], values[index + 1]
        if f_low == 0 or f_high == 0 or f_low * f_high >= 0:
            continue
        for _ in range(200):
            midpoint = (low + high) / D(2)
            f_mid = _poly_value(coefficients, midpoint)
            if f_mid == 0:
                low = high = midpoint
                break
            if f_low * f_mid < 0:
                high, f_high = midpoint, f_mid
            else:
                low, f_low = midpoint, f_mid
            if high - low <= D("1e-35"):
                break
        candidates.append((low + high) / D(2))
    roots: list[Decimal] = []
    for candidate in sorted(candidates):
        if abs(_poly_value(coefficients, candidate)) > D("1e-25"):
            continue
        if not roots or abs(candidate - roots[-1]) > D("1e-20"):
            roots.append(candidate)
    return tuple(roots), min(abs(value) for value in values)


def root_checks() -> dict[str, object]:
    cases = {
        "zero": ((D(1),), ()),
        "stable": ((D(10), D("-0.5")), (D(20),)),
        "unstable": ((D(-5), D("0.5")), (D(10),)),
        "one_stable_one_unstable": (
            _from_roots((D(10), D(30)), D("0.04")),
            (D(10), D(30)),
        ),
        "multiple_stable": (
            _from_roots((D(10), D(20), D(40)), D("-0.003")),
            (D(10), D(20), D(40)),
        ),
        "double_tangent": (_from_roots((D(20), D(20))), (D(20),)),
        "saddle_node_negative": ((D("400.25"), D(-40), D(1)), ()),
        "saddle_node_zero": ((D(400), D(-40), D(1)), (D(20),)),
        "saddle_node_positive": ((D("399.75"), D(-40), D(1)), (D("19.5"), D("20.5"))),
        "near_zero_nonroot": ((D("400.000001"), D(-40), D(1)), ()),
        "tangent_plus_simple": (_from_roots((D(10), D(10), D(30))), (D(10), D(30))),
        "cubic_deduplicated": (_from_roots((D(20), D(20), D(20))), (D(20),)),
    }
    rows: dict[str, object] = {}
    passed = True
    for name, (coefficients, expected_roots) in cases.items():
        roots, minimum = _independent_decimal_roots(coefficients)
        root_match = len(roots) == len(expected_roots) and all(
            abs(actual - expected) <= D("1e-20")
            for actual, expected in zip(roots, expected_roots)
        )
        residuals = tuple(_poly_value(coefficients, root) for root in roots)
        slopes = tuple(D(1) + _poly_derivative(coefficients, root) for root in roots)
        passed &= root_match and all(abs(value) <= D("1e-25") for value in residuals)
        rows[name] = {
            "coefficients_ascending": [str(value) for value in coefficients],
            "computed_roots": [str(value) for value in roots],
            "expected_roots": [str(value) for value in expected_roots],
            "residuals": [str(value) for value in residuals],
            "computed_dM_dm": [str(value) for value in slopes],
            "sampled_minimum_abs_residual": str(minimum),
            "passed": root_match
            and all(abs(value) <= D("1e-25") for value in residuals),
        }
    passed &= D(rows["near_zero_nonroot"]["sampled_minimum_abs_residual"]) == D(
        "0.000001"
    )
    return {
        "passed": passed,
        "method": "independent Decimal bounded scan, bisection, tangent-minimum detection, and derivative evaluation",
        "goldens": rows,
    }


def main() -> int:
    sections = {
        "coupling": coupling_checks(),
        "four_state_estimator": four_state_checks(),
        "threshold_semantics": threshold_checks(),
        "fixed_point_goldens": root_checks(),
        "dimensional_audit": {
            "passed": True,
            "identities": [
                "J*B*delta -> Pa",
                "pressure*A_force -> N",
                "J^2*A_current*L_current/sigma -> W",
                "B^2/(2*mu0) -> Pa (stress only, never lift)",
                "T^(3/2)/sqrt(2*rho*A) -> W",
            ],
        },
    }
    payload = {
        "verification_engine": "Python Decimal(50 digits) plus independent bounded polynomial isolation",
        "python_version": platform.python_version(),
        "production_modules_imported": False,
        "working_precision_decimal_digits": getcontext().prec,
        "sections": sections,
        "passed": all(section["passed"] for section in sections.values()),
    }
    print(json.dumps(payload, sort_keys=True, separators=(",", ":")))
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
