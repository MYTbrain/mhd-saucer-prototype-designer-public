import pytest
from mhd_saucer.power import (
    electric_field_from_current_density,
    voltage_from_field,
    total_current,
    ohmic_power,
    required_ohmic_power,
    source_mass_from_power_and_energy,
)


def test_electric_field():
    assert electric_field_from_current_density(100.0, 10.0) == pytest.approx(10.0)


def test_voltage():
    assert voltage_from_field(10.0, 0.5) == pytest.approx(5.0)


def test_total_current():
    assert total_current(1000.0, 0.01) == pytest.approx(10.0)


def test_ohmic_power():
    assert ohmic_power(1.0, 0.1, 10.0, 2.0) == pytest.approx(5.0)


def test_required_ohmic_power_matches_explicit():
    p = required_ohmic_power(1.0, 50.0, 10.0, 1.0, 0.1, eta=0.5)
    assert p == pytest.approx(10000.0)


def test_source_mass_from_power_and_energy():
    # 1000 W for 3600 s = 1000 Wh. At 200 Wh/kg = 5 kg. Power limit 1000/1000 = 1 kg.
    assert source_mass_from_power_and_energy(1000, 3600, 200, 1000) == pytest.approx(
        5.0
    )
