import pytest

from mhd_saucer.constants import G0
from mhd_saucer.geometry import disk_area, required_pressure
from mhd_saucer.mhd_force import thrust_from_pressure
from mhd_saucer.magnetics import magnetic_pressure


def test_10m_1000kg_hover_pressure_anchor():
    area = disk_area(10.0)
    pressure = required_pressure(1000.0 * G0, area)
    assert pressure == pytest.approx(124.86, rel=1e-3)


def test_10m_10000kg_hover_pressure_anchor():
    area = disk_area(10.0)
    pressure = required_pressure(10000.0 * G0, area)
    assert pressure == pytest.approx(1248.6, rel=1e-3)


def test_1cm2_pressure_cell_anchor():
    force = thrust_from_pressure(1250.0, 1e-4)
    assert force == pytest.approx(0.125)


def test_1T_magnetic_pressure_anchor():
    assert magnetic_pressure(1.0) == pytest.approx(397887.3577, rel=1e-6)


def test_sigma_B2_delta_product_anchor():
    area = disk_area(10.0)
    pressure = required_pressure(1000.0 * G0, area)
    product = area * pressure**2 / 100_000.0
    assert product == pytest.approx(12.25, rel=0.02)
