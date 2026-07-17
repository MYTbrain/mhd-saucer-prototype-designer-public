"""Cross-tool validation for the 19 authoritative golden cases."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from .authoritative_package import AuthoritativePackage
from .canonical_model_v3 import (
    CanonicalModelV3Error,
    average_power_W_from_energy,
    bulk_power_W_from_current_density,
    bulk_power_W_from_i2r,
    bulk_power_W_from_iv,
    bulk_resistance_ohm,
    bulk_voltage_V,
    force_N,
    pulse_energy_J,
    total_current_A,
)


GOLDEN_CASES_PATH = "validation/cross_tool_golden_cases.csv"
DECISION_BOUNDARY_PATH = "authoritative_repo/data/decision/stage1_decision_boundary.csv"
EXPECTED_GOLDEN_CASES = 19
EXPECTED_PHYSICAL_BUILD_STATE = "locked_not_authorized"
ALLOWED_EVIDENCE_TIERS = {
    "measured_contextual_engineering_bound",
    "modeled_parameter",
    "sensitivity_assumption",
}
ALLOWED_CANDIDATE_STATES = {
    "measurement_method_candidate",
    "sensitivity_only_not_design_guidance",
    "unresolved_requires_real_data",
}


@dataclass(frozen=True)
class GoldenCaseFailure:
    case_id: str
    check: str
    detail: str


@dataclass(frozen=True)
class GoldenValidationReport:
    passed: bool
    case_count: int
    unique_case_count: int
    mapped_case_count: int
    identity_check_count: int
    shared_field_mismatch_count: int
    failures: tuple[GoldenCaseFailure, ...]


class GoldenValidationError(RuntimeError):
    """Raised when any authoritative golden case differs."""

    def __init__(self, report: GoldenValidationReport):
        self.report = report
        preview = "; ".join(
            f"{failure.case_id}:{failure.check}" for failure in report.failures[:5]
        )
        super().__init__(f"Authoritative golden-case validation failed: {preview}")


def _number(row: dict[str, str], key: str) -> float:
    value = row.get(key, "")
    if value == "":
        raise ValueError(f"missing numeric field {key}")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"non-finite numeric field {key}")
    return result


def _close(actual: float, expected: float, rel_tol: float, abs_tol: float) -> bool:
    return math.isclose(actual, expected, rel_tol=rel_tol, abs_tol=abs_tol)


def evaluate_golden_cases(
    package: AuthoritativePackage,
    *,
    rel_tol: float = 1e-9,
    abs_tol: float = 1e-12,
) -> GoldenValidationReport:
    golden_rows = list(package.read_csv(GOLDEN_CASES_PATH))
    boundary_rows = list(package.read_csv(DECISION_BOUNDARY_PATH))
    failures: list[GoldenCaseFailure] = []
    identity_check_count = 0
    shared_field_mismatch_count = 0

    def fail(case_id: str, check: str, detail: str) -> None:
        failures.append(GoldenCaseFailure(case_id, check, detail))

    case_ids = [row.get("case_id", "") for row in golden_rows]
    if len(golden_rows) != EXPECTED_GOLDEN_CASES:
        fail("package", "case_count", f"expected 19, received {len(golden_rows)}")
    if len(case_ids) != len(set(case_ids)):
        fail("package", "case_id_uniqueness", "golden case IDs are not unique")

    boundary_by_id: dict[str, dict[str, str]] = {}
    for row in boundary_rows:
        case_id = row.get("case_id", "")
        if not case_id or case_id in boundary_by_id:
            fail(
                case_id or "boundary",
                "boundary_case_id",
                "missing or duplicate case ID",
            )
        else:
            boundary_by_id[case_id] = row

    mapped_case_count = 0
    for row in golden_rows:
        case_id = row.get("case_id", "") or "unknown"
        boundary_row = boundary_by_id.get(case_id)
        if boundary_row is None:
            fail(case_id, "boundary_mapping", "case is absent from canonical boundary")
        else:
            mapped_case_count += 1
            for field, golden_value in row.items():
                if field == "case_selection_reason" or field not in boundary_row:
                    continue
                if golden_value != boundary_row[field]:
                    shared_field_mismatch_count += 1
                    fail(
                        case_id,
                        "shared_field_match",
                        f"{field} differs from canonical boundary",
                    )

        evidence_tier = row.get("evidence_tier", "")
        candidate_state = row.get("row_state", "")
        if evidence_tier not in ALLOWED_EVIDENCE_TIERS:
            fail(case_id, "evidence_tier", f"unexpected tier {evidence_tier!r}")
        if candidate_state not in ALLOWED_CANDIDATE_STATES:
            fail(case_id, "candidate_state", f"unexpected state {candidate_state!r}")
        if row.get("physical_build_state") != EXPECTED_PHYSICAL_BUILD_STATE:
            fail(case_id, "physical_build_state", "build lock was not preserved")

        try:
            current_density = _number(row, "current_density_A_m2")
            current_area = _number(row, "current_area_m2")
            current = _number(row, "current_A")
            current_path = _number(row, "current_path_length_m")
            conductivity = _number(row, "conductivity_S_m")
            resistance = _number(row, "bulk_resistance_ohm")
            voltage = _number(row, "bulk_voltage_V")
            power = _number(row, "bulk_peak_power_W")
            electrical_volume = _number(row, "electrical_volume_m3")
            pressure = _number(row, "target_pressure_Pa")
            force_area = _number(row, "force_area_m2")
            force = _number(row, "target_force_N")
            pulse_duration = _number(row, "pulse_duration_s")
            repetition_rate = _number(row, "repetition_rate_Hz")
            duty_cycle = _number(row, "duty_cycle")
            pulse_energy = _number(row, "pulse_energy_J")
            average_power = _number(row, "bulk_average_power_W")
        except (TypeError, ValueError) as exc:
            fail(case_id, "required_fields", str(exc))
            continue

        checks: tuple[tuple[str, float, Callable[[], float]], ...] = (
            (
                "I=J*A_current",
                current,
                lambda: total_current_A(current_density, current_area),
            ),
            (
                "R=L/(sigma*A_current)",
                resistance,
                lambda: bulk_resistance_ohm(current_path, conductivity, current_area),
            ),
            ("V=I*R", voltage, lambda: bulk_voltage_V(current, resistance)),
            ("P=I*V", power, lambda: bulk_power_W_from_iv(current, voltage)),
            ("P=I^2*R", power, lambda: bulk_power_W_from_i2r(current, resistance)),
            (
                "P=J^2*V_electrical/sigma",
                power,
                lambda: bulk_power_W_from_current_density(
                    current_density, electrical_volume, conductivity
                ),
            ),
            ("F=p*A_force", force, lambda: force_N(pressure, force_area)),
            (
                "E=P*t",
                pulse_energy,
                lambda: pulse_energy_J(power, pulse_duration),
            ),
            (
                "duty=t*rate",
                duty_cycle,
                lambda: pulse_duration * repetition_rate,
            ),
            (
                "Pavg=E*rate",
                average_power,
                lambda: average_power_W_from_energy(pulse_energy, repetition_rate),
            ),
        )
        for check_name, actual, expected_fn in checks:
            identity_check_count += 1
            try:
                expected = expected_fn()
            except CanonicalModelV3Error as exc:
                fail(case_id, check_name, str(exc))
                continue
            if not _close(actual, expected, rel_tol, abs_tol):
                fail(
                    case_id,
                    check_name,
                    f"expected {expected:.17g}, received {actual:.17g}",
                )

    for area, expected_force in ((0.05, 1.0), (0.1, 2.0)):
        anchors = [
            row
            for row in golden_rows
            if row.get("target_pressure_Pa") == "20.0"
            and row.get("force_area_m2") == str(area)
        ]
        if len(anchors) != 1:
            fail("package", "checkout_anchor", f"missing unique 20 Pa / {area} m2 case")
            continue
        actual_force = _number(anchors[0], "target_force_N")
        if not _close(actual_force, expected_force, rel_tol, abs_tol):
            fail(
                anchors[0]["case_id"],
                "checkout_anchor",
                f"expected {expected_force} N, received {actual_force} N",
            )

    return GoldenValidationReport(
        passed=not failures,
        case_count=len(golden_rows),
        unique_case_count=len(set(case_ids)),
        mapped_case_count=mapped_case_count,
        identity_check_count=identity_check_count,
        shared_field_mismatch_count=shared_field_mismatch_count,
        failures=tuple(failures),
    )


def validate_golden_cases(
    package: AuthoritativePackage,
    *,
    rel_tol: float = 1e-9,
    abs_tol: float = 1e-12,
) -> GoldenValidationReport:
    report = evaluate_golden_cases(package, rel_tol=rel_tol, abs_tol=abs_tol)
    if not report.passed:
        raise GoldenValidationError(report)
    return report
