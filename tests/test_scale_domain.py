from mhd_saucer.scale_domain import (
    CUSTOM_MAX_RANGE,
    EXTREME_SCALE_RANGE,
    INCLUDE_10M_REFERENCE,
    LARGE_SCALE_RANGE,
    PROTOTYPE_RANGE,
    classify_scale,
    diameter_grid_for_mode,
    diameter_max_for_mode,
    scale_warning_flags,
)


def test_diameter_modes_preserve_prototype_default_and_requested_milestones():
    assert diameter_grid_for_mode(PROTOTYPE_RANGE) == (0.3, 0.5, 1.0, 2.0, 4.0)
    assert diameter_grid_for_mode(INCLUDE_10M_REFERENCE)[-1] == 10.0
    assert diameter_grid_for_mode(LARGE_SCALE_RANGE)[-1] == 20.0
    assert diameter_grid_for_mode(EXTREME_SCALE_RANGE) == (
        0.3,
        0.5,
        1.0,
        2.0,
        4.0,
        10.0,
        20.0,
        50.0,
        100.0,
    )
    assert diameter_max_for_mode(CUSTOM_MAX_RANGE, 37.0) == 37.0


def test_scale_classification_and_warnings_are_explicit_above_prototype_range():
    assert classify_scale(0.1).key == "bench_coupon"
    assert classify_scale(0.5).key == "prototype"
    assert classify_scale(4.0).key == "large_prototype"
    assert classify_scale(10.0).key == "scaling_reference"
    assert classify_scale(20.0).key == "large_scale_extrapolation"
    assert classify_scale(100.0).key == "extreme_extrapolation"
    assert scale_warning_flags(4.0) == ()
    assert "NOT_A_BUILD_RECOMMENDATION" in scale_warning_flags(100.0)
