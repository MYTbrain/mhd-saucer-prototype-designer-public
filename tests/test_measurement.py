import pytest
from mhd_saucer.measurement import b_odd_force, b_even_force, measurement_result


def test_b_odd_force():
    assert b_odd_force(10.0, -6.0) == pytest.approx(8.0)


def test_b_even_force():
    assert b_even_force(10.0, -6.0) == pytest.approx(2.0)


def test_measurement_classification():
    r = measurement_result(10.0, -10.0, force_noise_N=0.1, emi_penalty_factor=2.0)
    assert r.snr == pytest.approx(50.0)
    assert r.classification == "strong"
