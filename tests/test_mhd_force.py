import pytest
from mhd_saucer.mhd_force import (
    mhd_pressure,
    required_current_density,
    thrust_from_pressure,
    bench_cell_force,
)


def test_mhd_pressure():
    assert mhd_pressure(1000.0, 1.0, 0.1, eta=0.5) == pytest.approx(50.0)


def test_required_current_density_roundtrip():
    J = required_current_density(50.0, 1.0, 0.1, eta=0.5)
    assert J == pytest.approx(1000.0)


def test_thrust_from_pressure():
    assert thrust_from_pressure(100.0, 0.5) == pytest.approx(50.0)


def test_bench_cell_force():
    assert bench_cell_force(40.0, 1.0, 0.01, eta=0.3) == pytest.approx(0.12)
