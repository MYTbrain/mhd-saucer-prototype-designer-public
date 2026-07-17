import math

import pytest

from mhd_saucer.hover_closure.physics import (
    CouplingSpec,
    HoverClosurePhysicsError,
    evaluate_force_electrical,
    threshold_support,
)
from mhd_saucer.hover_closure.types import CouplingMode


BASE = dict(
    current_density_A_m2=1200.0,
    magnetic_field_T=0.8,
    interaction_thickness_m=0.05,
    force_area_m2=0.5,
    current_area_m2=0.1,
    current_path_m=0.25,
    conductivity_S_m=30.0,
)


def test_perfect_coupling_golden_and_all_power_identities():
    result = evaluate_force_electrical(
        **BASE,
        coupling=CouplingSpec.factorized(
            theta_rad=math.pi / 2,
            field_overlap=1.0,
            current_closure=1.0,
            neutral_transfer=1.0,
            external_force_transfer=1.0,
        ),
    )
    assert result.net_pressure_Pa == pytest.approx(48.0)
    assert result.net_force_N == pytest.approx(24.0)
    assert result.current_A == pytest.approx(120.0)
    assert result.resistance_ohm == pytest.approx(1 / 12)
    assert result.voltage_V == pytest.approx(10.0)
    assert result.bulk_power_W == pytest.approx(1200.0)
    assert result.power_from_i2r_W == pytest.approx(1200.0)
    assert result.power_from_density_W == pytest.approx(1200.0)
    assert result.power_from_pressure_W == pytest.approx(1200.0)


@pytest.mark.parametrize("kind", ["nonangular", "orientation"])
def test_halving_one_coupling_requires_four_times_power_not_sixteen(kind):
    kwargs = dict(
        theta_rad=math.pi / 2,
        field_overlap=1.0,
        current_closure=1.0,
        neutral_transfer=1.0,
        external_force_transfer=1.0,
    )
    if kind == "nonangular":
        kwargs["field_overlap"] = 0.5
    else:
        kwargs["theta_rad"] = math.pi / 6
    result = evaluate_force_electrical(
        **{**BASE, "current_density_A_m2": 2400.0},
        coupling=CouplingSpec.factorized(**kwargs),
    )
    assert result.net_pressure_Pa == pytest.approx(48.0)
    assert result.bulk_power_W == pytest.approx(4800.0)
    assert result.bulk_power_W != pytest.approx(19200.0)


def test_factorized_and_total_aggregate_modes_agree():
    factorized = CouplingSpec.factorized(
        theta_rad=math.asin(0.6),
        field_overlap=0.8,
        current_closure=0.5,
        neutral_transfer=0.75,
        external_force_transfer=0.4,
    )
    aggregate = CouplingSpec.aggregate(0.6 * 0.8 * 0.5 * 0.75 * 0.4)
    values = dict(
        current_density_A_m2=1000.0,
        magnetic_field_T=2.0,
        interaction_thickness_m=0.25,
        force_area_m2=1.0,
        current_area_m2=0.5,
        current_path_m=0.5,
        conductivity_S_m=20.0,
    )
    first = evaluate_force_electrical(**values, coupling=factorized)
    second = evaluate_force_electrical(**values, coupling=aggregate)
    assert first.net_pressure_Pa == pytest.approx(36.0)
    assert first.net_pressure_Pa == pytest.approx(second.net_pressure_Pa)
    assert first.bulk_power_W == pytest.approx(12500.0)
    assert first.bulk_power_W == pytest.approx(second.bulk_power_W)


def test_mixed_coupling_modes_are_rejected():
    with pytest.raises(HoverClosurePhysicsError, match="COUPLING_MODE_CONFLICT"):
        CouplingSpec(
            mode=CouplingMode.FACTORIZED,
            theta_rad=math.pi / 2,
            field_overlap=1.0,
            current_closure=1.0,
            neutral_transfer=1.0,
            external_force_transfer=1.0,
            eta_total=1.0,
        )


def test_legacy_theta_and_canonical_orientation_factor_are_each_mapped_once():
    legacy = CouplingSpec.from_legacy(
        coupling_efficiency=0.5,
        theta_rad=math.asin(0.6),
    )
    canonical = CouplingSpec.from_canonical_factors(
        orientation_factor=0.6,
        force_transfer_product=0.5,
    )
    assert legacy.effective_total == pytest.approx(0.3)
    assert canonical.effective_total == pytest.approx(0.3)
    assert canonical.effective_total != pytest.approx(math.sin(0.6) * 0.5)


def test_zero_and_unknown_coupling_fail_with_typed_errors_without_clipping():
    with pytest.raises(HoverClosurePhysicsError, match="ZERO_EFFECTIVE_COUPLING"):
        evaluate_force_electrical(**BASE, coupling=CouplingSpec.aggregate(0.0))
    with pytest.raises(HoverClosurePhysicsError, match="COUPLING_MODE_CONFLICT"):
        CouplingSpec(
            mode=CouplingMode.FACTORIZED,
            theta_rad=math.pi / 2,
            field_overlap=None,
            current_closure=1.0,
            neutral_transfer=1.0,
            external_force_transfer=1.0,
        )


def test_threshold_support_and_positive_margin_are_separate():
    weight = 10.0 * 9.80665
    exact = threshold_support(net_force_N=weight, complete_mass_kg=10.0, target_tw=1.0)
    assert exact.threshold_supported
    assert not exact.positive_control_margin
    assert exact.threshold_only
    within = threshold_support(
        net_force_N=weight - 0.5e-9,
        complete_mass_kg=10.0,
        target_tw=1.0,
    )
    assert within.threshold_supported
    assert within.within_tolerance
    assert within.support_basis == "exact_or_within_tolerance"
    outside = threshold_support(
        net_force_N=weight - 1e-5,
        complete_mass_kg=10.0,
        target_tw=1.0,
    )
    assert not outside.threshold_supported
    assert outside.support_basis == "unsupported"
    positive = threshold_support(
        net_force_N=1.01 * weight,
        complete_mass_kg=10.0,
        target_tw=1.0,
    )
    assert positive.threshold_supported
    assert positive.positive_control_margin
    assert not positive.threshold_only
    assert positive.support_basis == "exceeds_required_force"
