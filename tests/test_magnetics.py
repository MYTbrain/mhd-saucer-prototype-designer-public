import pytest
from mhd_saucer.magnetics import (
    magnetic_pressure,
    magnetic_energy,
    rough_field_system_mass,
)


def test_magnetic_pressure_scales_B2():
    assert magnetic_pressure(2.0) == pytest.approx(4 * magnetic_pressure(1.0))


def test_magnetic_energy():
    assert magnetic_energy(1.0, 2.0) == pytest.approx(2.0 * magnetic_pressure(1.0))


def test_rough_field_mass():
    assert rough_field_system_mass(1.0, 2.0, 3.0) == pytest.approx(6.0)
