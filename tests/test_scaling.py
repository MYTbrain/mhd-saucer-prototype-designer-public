import pytest
from mhd_saucer.scaling import lift_mass_for_pressure


def test_lift_mass_for_1m_125pa():
    # 1 m full active disk at 125 Pa is about 10 kg-equivalent.
    assert lift_mass_for_pressure(1.0, 125.0) == pytest.approx(10.0, rel=0.02)
