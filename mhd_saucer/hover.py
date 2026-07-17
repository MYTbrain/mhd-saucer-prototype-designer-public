from dataclasses import dataclass
from .constants import G0


@dataclass(frozen=True)
class HoverClassification:
    tier: str
    tethered_hover: bool
    burst_untethered_hover: bool
    sustained_untethered_hover: bool
    force_margin_tethered_N: float
    force_margin_untethered_N: float
    lift_mass_equivalent_kg: float


def classify_hover(
    force_available_N: float,
    tethered_onboard_mass_kg: float,
    untethered_gross_mass_kg: float,
    burst_duration_s: float = 0.0,
    sustained_duration_threshold_s: float = 60.0,
    g_m_s2: float = G0,
) -> HoverClassification:
    tether_margin = force_available_N - tethered_onboard_mass_kg * g_m_s2
    untether_margin = force_available_N - untethered_gross_mass_kg * g_m_s2
    tethered = tether_margin >= 0
    untethered = untether_margin >= 0
    sustained = untethered and burst_duration_s >= sustained_duration_threshold_s

    if sustained:
        tier = "SUSTAINED_UNTETHERED_POSSIBLE"
    elif untethered:
        tier = "BURST_UNTETHERED_POSSIBLE"
    elif tethered:
        tier = "TETHERED_HOVER_POSSIBLE"
    elif force_available_N > 0:
        tier = "FORCE_ONLY"
    else:
        tier = "NO_USEFUL_FORCE"

    return HoverClassification(
        tier=tier,
        tethered_hover=tethered,
        burst_untethered_hover=untethered,
        sustained_untethered_hover=sustained,
        force_margin_tethered_N=tether_margin,
        force_margin_untethered_N=untether_margin,
        lift_mass_equivalent_kg=force_available_N / g_m_s2,
    )
