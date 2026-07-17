import math
import pytest
from mhd_saucer.geometry import disk_area, active_area, required_pressure


def test_disk_area():
    assert disk_area(2.0) == pytest.approx(math.pi)


def test_active_area():
    assert active_area(2.0, 0.5) == pytest.approx(math.pi / 2)


def test_required_pressure():
    assert required_pressure(10.0, 2.0) == pytest.approx(5.0)
