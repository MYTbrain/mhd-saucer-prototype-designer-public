import numpy as np
import pytest

from mhd_saucer.hover_closure.roots import (
    PolynomialResidualOracle,
    isolate_fixed_points,
)
from mhd_saucer.hover_closure.types import MassFeedbackStability, OutcomeCode


def _roots(coefficients, bounds):
    return isolate_fixed_points(
        PolynomialResidualOracle(coefficients),
        bounds[0],
        bounds[1],
    )


def test_zero_one_stable_and_one_unstable_goldens():
    none = _roots((1.0,), (5.0, 50.0))
    assert none.coverage_complete
    assert none.primary_outcome == OutcomeCode.NO_MASS_POWER_FIXED_POINT.value

    stable = _roots((10.0, -0.5), (5.0, 50.0))
    assert stable.primary_outcome == OutcomeCode.STABLE_MASS_POWER_FIXED_POINT.value
    assert stable.roots[0].mass_kg == pytest.approx(20.0)
    assert stable.roots[0].mass_feedback_stability is MassFeedbackStability.CONTRACTING

    unstable = _roots((-5.0, 0.5), (5.0, 20.0))
    assert unstable.primary_outcome == OutcomeCode.UNSTABLE_MASS_POWER_FIXED_POINT.value
    assert unstable.roots[0].mass_kg == pytest.approx(10.0)
    assert unstable.roots[0].mass_feedback_stability is MassFeedbackStability.EXPANDING


def test_multiple_roots_and_lowest_stable_primary():
    result = _roots((12.0, -1.6, 0.04), (5.0, 35.0))
    assert result.primary_outcome == OutcomeCode.MULTIPLE_FIXED_POINTS.value
    assert [root.mass_kg for root in result.roots] == pytest.approx([10.0, 30.0])
    assert result.roots[0].selected_primary
    assert not result.roots[1].selected_primary


def test_multiple_stable_roots_are_all_preserved():
    # -0.003 (m-10)(m-20)(m-40)
    coefficients = tuple(
        -0.003 * value
        for value in np.polynomial.polynomial.polymul(
            np.polynomial.polynomial.polymul((-10.0, 1.0), (-20.0, 1.0)),
            (-40.0, 1.0),
        )
    )
    result = _roots(coefficients, (5.0, 45.0))
    assert result.primary_outcome == OutcomeCode.MULTIPLE_STABLE_FIXED_POINTS.value
    assert [root.mass_kg for root in result.roots] == pytest.approx([10.0, 20.0, 40.0])
    assert [root.mass_feedback_stability for root in result.roots] == [
        MassFeedbackStability.CONTRACTING,
        MassFeedbackStability.EXPANDING,
        MassFeedbackStability.CONTRACTING,
    ]
    assert result.primary_root_mass_kg == pytest.approx(10.0)


def test_double_tangent_root_is_detected_and_marginal():
    result = _roots((400.0, -40.0, 1.0), (5.0, 50.0))
    assert result.coverage_complete
    assert len(result.roots) == 1
    assert result.roots[0].mass_kg == pytest.approx(20.0, abs=1e-6)
    assert result.roots[0].mass_feedback_stability is MassFeedbackStability.MARGINAL
    assert result.primary_outcome == OutcomeCode.MARGINAL_MASS_POWER_FIXED_POINT.value
    assert "secant_slope_reversal" in result.roots[0].originating_methods


@pytest.mark.parametrize(
    ("lam", "expected"),
    [(-0.25, []), (0.0, [20.0]), (0.25, [19.5, 20.5])],
)
def test_saddle_node_family(lam, expected):
    result = _roots((400.0 - lam, -40.0, 1.0), (5.0, 50.0))
    assert result.coverage_complete
    assert [root.mass_kg for root in result.roots] == pytest.approx(expected, abs=1e-6)


def test_near_zero_local_minimum_is_rejected_as_nonroot():
    result = _roots((400.000001, -40.0, 1.0), (5.0, 50.0))
    assert result.coverage_complete
    assert result.roots == ()
    assert result.primary_outcome == OutcomeCode.NO_MASS_POWER_FIXED_POINT.value


def test_tangent_adjacent_to_simple_root_and_deduplication():
    # (m-10)^2 (m-30) = m^3 - 50m^2 + 700m - 3000
    result = _roots((-3000.0, 700.0, -50.0, 1.0), (5.0, 35.0))
    assert result.coverage_complete
    assert [root.mass_kg for root in result.roots] == pytest.approx(
        [10.0, 30.0], abs=1e-6
    )
    assert result.roots[0].mass_feedback_stability is MassFeedbackStability.MARGINAL

    cubic = _roots((-8000.0, 1200.0, -60.0, 1.0), (5.0, 35.0))
    assert len(cubic.roots) == 1
    assert cubic.roots[0].mass_kg == pytest.approx(20.0, abs=1e-6)
    assert "sign_change_bisection" in cubic.roots[0].originating_methods


def test_budget_exhaustion_is_explicitly_incomplete():
    result = isolate_fixed_points(
        PolynomialResidualOracle((400.0, -40.0, 1.0)),
        5.0,
        50.0,
        max_adaptive_cells=1,
    )
    assert not result.coverage_complete
    assert result.primary_outcome == OutcomeCode.ROOT_ISOLATION_INCOMPLETE.value


def test_nonfinite_gap_is_never_bridged():
    class NonfiniteGapOracle(PolynomialResidualOracle):
        def residual_kg(self, mass_kg):
            if 9.0 < mass_kg < 11.0:
                return float("nan")
            return super().residual_kg(mass_kg)

    result = isolate_fixed_points(NonfiniteGapOracle((-10.0, 1.0)), 5.0, 20.0)
    assert result.coverage_complete is False
    assert result.primary_outcome == OutcomeCode.NONFINITE_ACCOUNTING.value
    assert result.roots == ()
    assert any(
        item.disposition == "nonfinite_scan_segment"
        for item in result.isolation_intervals
    )


def test_capacity_no_go_has_precedence_over_no_fixed_point():
    class CapacityOracle(PolynomialResidualOracle):
        def assess_root(self, mass_kg):
            return False, ("SOURCE_POWER_CAPACITY_EXCEEDED",), None

    result = isolate_fixed_points(CapacityOracle((10.0, -0.5)), 5.0, 50.0)
    assert len(result.roots) == 1
    assert result.roots[0].mass_feedback_stability is MassFeedbackStability.CONTRACTING
    assert result.roots[0].physically_valid is False
    assert result.primary_outcome == "SOURCE_POWER_CAPACITY_EXCEEDED"
    assert OutcomeCode.NO_MASS_POWER_FIXED_POINT.value not in result.outcome_codes


def test_multiple_physically_invalid_roots_preserve_multiplicity_but_capacity_is_primary():
    class InvalidCapacityOracle(PolynomialResidualOracle):
        def assess_root(self, mass_kg):
            return False, ("SOURCE_POWER_CAPACITY_EXCEEDED",), None

    result = isolate_fixed_points(InvalidCapacityOracle((12.0, -1.6, 0.04)), 5.0, 35.0)
    assert len(result.roots) == 2
    assert OutcomeCode.MULTIPLE_FIXED_POINTS.value in result.outcome_codes
    assert result.primary_outcome == "SOURCE_POWER_CAPACITY_EXCEEDED"


def test_nonfinite_stability_evaluation_makes_coverage_incomplete():
    class NonfiniteSlopeOracle(PolynomialResidualOracle):
        def mass_derivative(self, mass_kg):
            return float("nan")

    result = isolate_fixed_points(NonfiniteSlopeOracle((10.0, -0.5)), 5.0, 50.0)
    assert result.roots[0].mass_feedback_stability is MassFeedbackStability.INCOMPLETE
    assert result.coverage_complete is False
    assert result.primary_outcome == OutcomeCode.ROOT_ISOLATION_INCOMPLETE.value


def test_sampled_endpoint_root_has_interval_dispositions():
    result = isolate_fixed_points(
        PolynomialResidualOracle((-10.0, 1.0)),
        5.0,
        20.0,
        scan_points=3,
    )
    assert result.roots[0].mass_kg == pytest.approx(10.0)
    assert any(
        interval.disposition == "certified_monotone_endpoint_root"
        for interval in result.isolation_intervals
    )
