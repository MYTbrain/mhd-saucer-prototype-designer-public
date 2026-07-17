import math

from mhd_saucer.hover_closure.confirmatory import (
    FOUR_STATES,
    RANDOMIZATION_PROFILE_ID,
    build_synthetic_balanced_schedule,
    estimate_f_bi,
    primary_estimator_spec,
    production_randomization_policy,
)
from mhd_saucer.hover_closure.types import FourStateObservation


def _observations(force_model, block_id="block-1"):
    return tuple(
        FourStateObservation(
            block_id=block_id,
            condition_id=state.condition_id,
            force_N=force_model(state.magnetic_polarity, state.current_polarity),
        )
        for state in FOUR_STATES
    )


def test_primary_f_bi_rejects_constant_b_only_i_only_and_even_terms():
    result = estimate_f_bi(
        _observations(lambda b, i: 17.0 + 3.0 * b + 5.0 * i + 2.0 * b * b + 7.0 * i * i)
    )
    assert result.complete_block_count == 1
    assert result.standard_error_N is None
    assert math.isclose(result.estimate_N, 0.0, abs_tol=1e-12)


def test_primary_f_bi_recovers_interaction_and_secondary_decompositions():
    result = estimate_f_bi(
        _observations(lambda b, i: 10.0 + 2.0 * b - 3.0 * i + 4.5 * b * i)
    )
    assert math.isclose(result.estimate_N, 4.5, rel_tol=1e-12)
    secondary = result.blockwise_contrasts[0].secondary
    assert math.isclose(secondary["b_odd_at_i_pos_N"], 6.5)
    assert math.isclose(secondary["b_odd_at_i_neg_N"], -2.5)
    assert math.isclose(secondary["i_odd_at_b_pos_N"], 1.5)
    assert math.isclose(secondary["i_odd_at_b_neg_N"], -7.5)


def test_incomplete_block_is_diagnostic_not_confirmatory():
    observations = _observations(lambda b, i: b * i)[:-1]
    result = estimate_f_bi(observations)
    assert result.estimate_N is None
    assert result.complete_block_count == 0
    assert result.incomplete_block_ids == ("block-1",)


def test_production_policy_is_seedless_and_assigns_execution_custody_to_dpm():
    spec = primary_estimator_spec()
    policy = production_randomization_policy(requested_superblock_count=2)

    assert spec.randomization_profile_id == RANDOMIZATION_PROFILE_ID
    assert spec.seed_custody_owner == "diagnostic_program_manager"
    assert spec.seed_commitment_required is True
    assert spec.prototype_generates_execution_seed is False
    assert spec.prototype_generates_final_schedule is False
    assert spec.schedule_identity_owner == "diagnostic_program_manager"
    assert policy["seed_custody_owner"] == "diagnostic_program_manager"
    assert policy["controlled_decoding_owner"] == "diagnostic_program_manager"
    assert policy["requested_superblock_count"] == 2
    assert not {
        "randomization_seed",
        "seed",
        "schedule",
        "schedule_identity_sha256",
    } & set(policy)


def test_synthetic_fixture_schedule_is_reproducible_complete_and_ordinally_balanced():
    first = build_synthetic_balanced_schedule("synthetic-fixture-a", superblock_count=2)
    second = build_synthetic_balanced_schedule(
        "synthetic-fixture-a", superblock_count=2
    )
    assert first == second
    assert len(first) == 8
    for block in first:
        assert {item.condition.condition_id for item in block.scheduled_conditions} == {
            state.condition_id for state in FOUR_STATES
        }
        assert [item.ordinal_position for item in block.scheduled_conditions] == [
            1,
            2,
            3,
            4,
        ]
        assert len({item.blinded_label for item in block.scheduled_conditions}) == 4
    for superblock in {block.superblock_id for block in first}:
        blocks = [block for block in first if block.superblock_id == superblock]
        for condition in FOUR_STATES:
            positions = sorted(
                item.ordinal_position
                for block in blocks
                for item in block.scheduled_conditions
                if item.condition.condition_id == condition.condition_id
            )
            assert positions == [1, 2, 3, 4]


def test_two_explicit_synthetic_fixture_seeds_produce_distinct_schedules():
    first = build_synthetic_balanced_schedule("synthetic-fixture-a", superblock_count=2)
    second = build_synthetic_balanced_schedule(
        "synthetic-fixture-b", superblock_count=2
    )
    assert first != second
