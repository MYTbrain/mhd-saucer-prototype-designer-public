"""Primary four-state B/I confirmatory estimator and balanced schedules."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from collections import defaultdict
from typing import Iterable, TypeVar

from .types import (
    BlockwiseBIContrast,
    ConfirmatoryEstimate,
    ConfirmatoryEstimatorSpec,
    FourStateBlock,
    FourStateCondition,
    FourStateObservation,
    FourStateScheduledCondition,
)


FORMULA_ID = "four_state_bi_interaction_contrast_v1"
RANDOMIZATION_PROFILE_ID = "dpm_secure_randomized_complete_bi_block_v1"

FOUR_STATES = (
    FourStateCondition("B_POS_I_POS", +1, +1, +0.25),
    FourStateCondition("B_NEG_I_POS", -1, +1, -0.25),
    FourStateCondition("B_POS_I_NEG", +1, -1, -0.25),
    FourStateCondition("B_NEG_I_NEG", -1, -1, +0.25),
)

CONFIRMATORY_MEASUREMENT_IDS = (
    "HC-MEAS-BI-STATE-BP-IP",
    "HC-MEAS-BI-STATE-BN-IP",
    "HC-MEAS-BI-STATE-BP-IN",
    "HC-MEAS-BI-STATE-BN-IN",
    "HC-MEAS-FBI-BLOCK-CONTRAST",
    "HC-MEAS-B-ODD-FIXED-I",
    "HC-MEAS-I-ODD-FIXED-B",
    "HC-MEAS-IB-SCALING",
    "HC-MEAS-J-PARALLEL-B-NULL",
)

CONFIRMATORY_CONTROL_IDS = (
    "HC-CTRL-COMPLETE-BI-BLOCK",
    "HC-CTRL-BALANCED-STATE-COUNTS",
    "HC-CTRL-BALANCED-ORDINAL-POSITIONS",
    "HC-CTRL-MAGNETIC-POLARITY-ID",
    "HC-CTRL-CURRENT-POLARITY-ID",
    "HC-CTRL-BLINDED-CONDITION-LABEL",
    "HC-CTRL-BLOCK-ID",
    "HC-CTRL-MATCHED-ABS-B",
    "HC-CTRL-MATCHED-ABS-I",
    "HC-CTRL-J-PARALLEL-B-GEOMETRY",
)


def primary_estimator_spec() -> ConfirmatoryEstimatorSpec:
    """Return the production estimator policy without an execution seed or schedule."""

    return ConfirmatoryEstimatorSpec(
        formula_id=FORMULA_ID,
        formula="[F(+B,+I)-F(-B,+I)-F(+B,-I)+F(-B,-I)]/4",
        ordered_condition_ids=tuple(state.condition_id for state in FOUR_STATES),
        ordered_coefficients=(+1.0, -1.0, -1.0, +1.0),
        coefficient_divisor=4.0,
        required_polarity_identity_fields=("magnetic_polarity", "current_polarity"),
        block_completeness_rule="all_four_signed_polarity_states_exactly_once",
        randomization_profile_id=RANDOMIZATION_PROFILE_ID,
        seed_custody_owner="diagnostic_program_manager",
        seed_commitment_required=True,
        prototype_generates_execution_seed=False,
        prototype_generates_final_schedule=False,
        schedule_identity_owner="diagnostic_program_manager",
        blinding_policy="acquisition_uses_condition_labels_blinded_to_signed_polarities",
        decoding_policy="decode_after_lock_from_separately_recorded_signed_polarity_identities",
        block_is_analysis_unit=True,
        secondary_decompositions=(
            "B-odd contrast at fixed current",
            "I-odd contrast at fixed magnetic field",
            "approximate I*B scaling",
        ),
        required_null="J parallel B null",
    )


def schedule_identity_sha256(schedule: tuple[FourStateBlock, ...]) -> str:
    payload = [
        {
            "block_id": block.block_id,
            "superblock_id": block.superblock_id,
            "conditions": [
                {
                    "condition_id": item.condition.condition_id,
                    "magnetic_polarity": item.condition.magnetic_polarity,
                    "current_polarity": item.condition.current_polarity,
                    "contrast_coefficient": item.condition.contrast_coefficient,
                    "blinded_label": item.blinded_label,
                    "ordinal_position": item.ordinal_position,
                }
                for item in block.scheduled_conditions
            ],
        }
        for block in schedule
    ]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


_T = TypeVar("_T")


def _digest_order(seed: str, namespace: str, values: Iterable[_T]) -> tuple[_T, ...]:
    return tuple(
        sorted(
            values,
            key=lambda value: hashlib.sha256(
                f"{seed}|{namespace}|{value}".encode("utf-8")
            ).digest(),
        )
    )


def build_synthetic_balanced_schedule(
    synthetic_fixture_seed: str,
    superblock_count: int = 1,
) -> tuple[FourStateBlock, ...]:
    """Build deterministic blocks for explicitly synthetic tests only.

    The returned fixture is never used by production request construction. DPM
    owns real seed generation, commitment, schedule generation, and decoding.
    """

    seed = str(synthetic_fixture_seed)
    if not seed:
        raise ValueError("synthetic fixture seed must be nonempty")
    if superblock_count <= 0:
        raise ValueError("superblock_count must be positive")
    blocks: list[FourStateBlock] = []
    for superblock_index in range(superblock_count):
        superblock_id = f"SB-{superblock_index + 1:04d}"
        base = tuple(_digest_order(seed, f"{superblock_id}:base", FOUR_STATES))
        rotations = tuple(base[offset:] + base[:offset] for offset in range(4))
        rotation_order = tuple(
            int(value)
            for value in _digest_order(seed, f"{superblock_id}:blocks", range(4))
        )
        for emitted_index, rotation_index in enumerate(rotation_order):
            block_id = f"{superblock_id}-B{emitted_index + 1:02d}"
            scheduled: list[FourStateScheduledCondition] = []
            for ordinal, condition in enumerate(rotations[rotation_index], start=1):
                blinded = (
                    hashlib.sha256(
                        f"{seed}|{block_id}|{condition.condition_id}".encode("utf-8")
                    )
                    .hexdigest()[:12]
                    .upper()
                )
                scheduled.append(
                    FourStateScheduledCondition(
                        condition=condition,
                        blinded_label=f"C-{blinded}",
                        ordinal_position=ordinal,
                    )
                )
            blocks.append(
                FourStateBlock(
                    block_id=block_id,
                    superblock_id=superblock_id,
                    scheduled_conditions=tuple(scheduled),
                )
            )
    return tuple(blocks)


def build_balanced_schedule(
    seed: str, superblock_count: int = 1
) -> tuple[FourStateBlock, ...]:
    """Compatibility alias for the synthetic-only deterministic fixture builder."""

    return build_synthetic_balanced_schedule(seed, superblock_count)


def production_randomization_policy(
    *, requested_superblock_count: int = 1
) -> dict[str, object]:
    """Declare DPM-owned execution policy without exposing reconstructable order."""

    if requested_superblock_count <= 0:
        raise ValueError("requested_superblock_count must be positive")
    return {
        "randomization_profile_id": RANDOMIZATION_PROFILE_ID,
        "all_four_conditions_required": True,
        "complete_block_rule": "all_four_signed_polarity_states_exactly_once",
        "requested_superblock_count": requested_superblock_count,
        "blocks_per_superblock": 4,
        "state_count_balance_required": True,
        "ordinal_position_balance_required": True,
        "equal_absolute_magnetic_field_required": True,
        "equal_absolute_current_required": True,
        "polarity_identity_required": True,
        "blinded_condition_labels_required": True,
        "seed_custody_owner": "diagnostic_program_manager",
        "seed_commitment_required": True,
        "prototype_generates_execution_seed": False,
        "prototype_generates_final_schedule": False,
        "schedule_identity_owner": "diagnostic_program_manager",
        "controlled_decoding_owner": "diagnostic_program_manager",
    }


def _secondary(values: dict[str, float]) -> dict[str, float]:
    return {
        "b_odd_at_i_pos_N": (values["B_POS_I_POS"] - values["B_NEG_I_POS"]) / 2.0,
        "b_odd_at_i_neg_N": (values["B_POS_I_NEG"] - values["B_NEG_I_NEG"]) / 2.0,
        "i_odd_at_b_pos_N": (values["B_POS_I_POS"] - values["B_POS_I_NEG"]) / 2.0,
        "i_odd_at_b_neg_N": (values["B_NEG_I_POS"] - values["B_NEG_I_NEG"]) / 2.0,
    }


def estimate_f_bi(observations: Iterable[FourStateObservation]) -> ConfirmatoryEstimate:
    """Estimate F_BI from complete blocks; incomplete blocks remain diagnostic."""

    grouped: dict[str, list[FourStateObservation]] = defaultdict(list)
    for observation in observations:
        if not math.isfinite(float(observation.force_N)):
            raise ValueError("force observations must be finite")
        grouped[observation.block_id].append(observation)

    expected = {state.condition_id: state for state in FOUR_STATES}
    contrasts: list[BlockwiseBIContrast] = []
    incomplete: list[str] = []
    for block_id in sorted(grouped):
        block_values: dict[str, float] = {}
        duplicate = False
        for observation in grouped[block_id]:
            if (
                observation.condition_id not in expected
                or observation.condition_id in block_values
            ):
                duplicate = True
                continue
            block_values[observation.condition_id] = float(observation.force_N)
        if duplicate or set(block_values) != set(expected):
            incomplete.append(block_id)
            continue
        estimate = sum(
            expected[condition_id].contrast_coefficient * force
            for condition_id, force in block_values.items()
        )
        contrasts.append(
            BlockwiseBIContrast(
                block_id=block_id,
                f_bi_N=estimate,
                secondary=_secondary(block_values),
            )
        )

    contrast_values = [item.f_bi_N for item in contrasts]
    mean = statistics.fmean(contrast_values) if contrast_values else None
    standard_error = None
    if len(contrast_values) > 1:
        standard_error = statistics.stdev(contrast_values) / math.sqrt(
            len(contrast_values)
        )
    return ConfirmatoryEstimate(
        formula_id=FORMULA_ID,
        estimate_N=mean,
        standard_error_N=standard_error,
        complete_block_count=len(contrasts),
        incomplete_block_ids=tuple(incomplete),
        blockwise_contrasts=tuple(contrasts),
    )
