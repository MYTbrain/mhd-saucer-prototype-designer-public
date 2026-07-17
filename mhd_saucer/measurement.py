from dataclasses import dataclass


@dataclass(frozen=True)
class MeasurementResult:
    b_odd_force_N: float
    b_even_force_N: float
    effective_noise_N: float
    snr: float
    classification: str


def b_odd_force(force_plus_B_N: float, force_minus_B_N: float) -> float:
    return (force_plus_B_N - force_minus_B_N) / 2.0


def b_even_force(force_plus_B_N: float, force_minus_B_N: float) -> float:
    return (force_plus_B_N + force_minus_B_N) / 2.0


def measurement_result(
    force_plus_B_N: float,
    force_minus_B_N: float,
    force_noise_N: float,
    emi_penalty_factor: float = 1.0,
) -> MeasurementResult:
    if force_noise_N < 0 or emi_penalty_factor < 0:
        raise ValueError("noise and penalty must be non-negative")
    odd = b_odd_force(force_plus_B_N, force_minus_B_N)
    even = b_even_force(force_plus_B_N, force_minus_B_N)
    effective_noise = force_noise_N * max(emi_penalty_factor, 1e-12)
    snr = abs(odd) / effective_noise if effective_noise > 0 else float("inf")
    if snr >= 20:
        classification = "strong"
    elif snr >= 5:
        classification = "detectable"
    else:
        classification = "not_measurable"
    return MeasurementResult(odd, even, effective_noise, snr, classification)
