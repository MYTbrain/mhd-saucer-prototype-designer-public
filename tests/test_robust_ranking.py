from dataclasses import replace

import pandas as pd
import pytest

from mhd_saucer.authoritative_package import load_authoritative_package
from mhd_saucer.dashboard_data import rank_candidates
from mhd_saucer.pilot_program import load_pilot_program
from mhd_saucer.robust_ranking import (
    EVIDENCE_TIERS,
    AUTHORITATIVE_STATES,
    AuthoritativeCandidateInput,
    NumericInterval,
    add_authoritative_columns,
    evaluate_authoritative_candidate,
    legacy_candidate_evaluation,
    load_canonical_boundary_evaluations,
    rank_authoritative_evaluations,
)
from mhd_saucer.scientific_state import load_scientific_state


@pytest.fixture(scope="module")
def authoritative_context():
    package = load_authoritative_package()
    return package, load_scientific_state(package)


def controlled_candidate(**changes):
    candidate = AuthoritativeCandidateInput(
        candidate_id="controlled",
        target_pressure_Pa=20.0,
        force_area_m2=0.05,
        current_area_m2=0.01,
        current_path_length_m=0.2,
        interaction_thickness_m=0.02,
        magnetic_field_T=1.0,
        conductivity_S_m=NumericInterval(35.0, 35.0),
        current_closure_effectiveness=NumericInterval(1.0, 1.0),
        sheath_burden_V=NumericInterval(1.0, 2.0),
        electrode_burden_V=NumericInterval(1.0, 2.0),
        lead_contact_burden_V=NumericInterval(1.0, 2.0),
        ionization_sustainment_power_W=NumericInterval(5.0, 10.0),
        auxiliary_power_W=NumericInterval(2.0, 4.0),
        sensor_transfer_fraction=NumericInterval(0.98, 1.0),
        artifact_uncertainty_N=NumericInterval(0.0, 0.01),
        orientation_factor=1.0,
        field_overlap_factor=1.0,
        neutral_momentum_transfer_efficiency=1.0,
        measured_force_transfer_efficiency=1.0,
        pulse_duration_s=0.01,
        repetition_rate_Hz=1.0,
        pilot_noise_N=0.01,
        signal_lower_confidence_bound_N=1.0,
        practical_margin_N=0.1,
        evidence_tier="direct_measured_stage1",
        lineage_complete=True,
        source_lineage_ids=("TEST-LINEAGE",),
    )
    return replace(candidate, **changes)


def test_candidate_state_and_evidence_inventories_are_distinct():
    assert len(AUTHORITATIVE_STATES) == 6
    assert len(set(AUTHORITATIVE_STATES)) == 6
    assert EVIDENCE_TIERS == (
        "direct_measured_stage1",
        "measured_contextual_engineering_bound",
        "modeled_parameter",
        "comparator_benchmark",
        "diagnostic_method",
        "explicit_design_requirement",
        "sensitivity_assumption",
        "unsupported_or_rejected",
    )


def test_controlled_candidate_classifies_robustly_at_provisional_checkout(
    authoritative_context,
):
    _, state = authoritative_context
    result = evaluate_authoritative_candidate(controlled_candidate(), state)

    assert result.candidate_state == "robustly_supported_diagnostic_candidate"
    assert result.checkout_status == "at_provisional_20_pa_checkout"
    assert result.rank_eligible is True
    assert result.lower_burden.current_density_A_m2 == pytest.approx(1000.0)
    assert result.higher_burden.system_peak_power_W is not None
    assert result.physical_build_state == "locked_not_authorized"
    assert result.physical_build_authorized is False


def test_sensitivity_and_unsupported_evidence_cannot_produce_support(
    authoritative_context,
):
    _, state = authoritative_context
    sensitivity = evaluate_authoritative_candidate(
        controlled_candidate(
            evidence_tier="sensitivity_assumption",
            sensitivity_only=True,
        ),
        state,
    )
    unsupported = evaluate_authoritative_candidate(
        controlled_candidate(evidence_tier="unsupported_or_rejected"),
        state,
    )

    assert sensitivity.candidate_state == "sensitivity_only_not_design_guidance"
    assert sensitivity.rank_eligible is False
    assert unsupported.candidate_state == "hard_constraint_no_go"
    assert unsupported.rank_eligible is False


def test_modeled_candidate_is_provisional_and_incomplete_candidate_is_invalid(
    authoritative_context,
):
    _, state = authoritative_context
    provisional = evaluate_authoritative_candidate(
        controlled_candidate(evidence_tier="modeled_parameter"), state
    )
    invalid = evaluate_authoritative_candidate(
        controlled_candidate(current_area_m2=None), state
    )

    assert provisional.candidate_state == "provisional_pilot_candidate"
    assert provisional.rank_eligible is True
    assert invalid.candidate_state == "invalid_or_incomplete_candidate"
    assert invalid.rank_eligible is False


def test_unresolved_and_missing_burdens_propagate_reason_codes(
    authoritative_context,
):
    _, state = authoritative_context
    explicit_unresolved = evaluate_authoritative_candidate(
        controlled_candidate(unresolved_fields=("pilot_required",)), state
    )
    missing_terminal = evaluate_authoritative_candidate(
        controlled_candidate(sheath_burden_V=NumericInterval.unresolved()), state
    )
    missing_closure = evaluate_authoritative_candidate(
        controlled_candidate(
            current_closure_effectiveness=NumericInterval.unresolved()
        ),
        state,
    )

    assert explicit_unresolved.candidate_state == "unresolved_requires_real_data"
    assert "pilot_required" in explicit_unresolved.unresolved_fields
    assert missing_terminal.candidate_state == "unresolved_requires_real_data"
    assert "SHEATH_BURDEN_INTERVAL_UNRESOLVED" in missing_terminal.unresolved_fields
    assert "TERMINAL_VOLTAGE_INTERVAL_UNRESOLVED" in missing_terminal.unresolved_fields
    assert missing_closure.candidate_state == "unresolved_requires_real_data"
    assert "CURRENT_CLOSURE_INTERVAL_UNRESOLVED" in missing_closure.unresolved_fields


def test_targets_above_20_pa_remain_exploratory_and_confirmatory_is_null(
    authoritative_context,
):
    _, state = authoritative_context
    result = evaluate_authoritative_candidate(
        controlled_candidate(target_pressure_Pa=50.0), state
    )

    assert state.confirmatory_boundary_pressure_Pa is None
    assert result.checkout_status == "above_provisional_checkout_exploratory"
    assert result.candidate_state == "unresolved_requires_real_data"
    assert "ABOVE_PROVISIONAL_CHECKOUT_UNRESOLVED" in result.unresolved_fields


def test_robust_ranking_responds_to_high_burden_interval(authoritative_context):
    _, state = authoritative_context
    lower_burden = evaluate_authoritative_candidate(controlled_candidate(), state)
    higher_burden = evaluate_authoritative_candidate(
        controlled_candidate(
            candidate_id="higher-burden",
            sheath_burden_V=NumericInterval(1.0, 100.0),
        ),
        state,
    )
    ranked = rank_authoritative_evaluations((higher_burden, lower_burden))

    assert higher_burden.higher_burden.system_peak_power_W > (
        lower_burden.higher_burden.system_peak_power_W
    )
    assert higher_burden.ranking.worst_traceable_power_score < (
        lower_burden.ranking.worst_traceable_power_score
    )
    assert ranked[0].candidate_id == "controlled"


def test_imported_boundary_remains_no_build_and_has_no_50_pa_confirmation(
    authoritative_context,
):
    package, state = authoritative_context
    evaluations = load_canonical_boundary_evaluations(package, state)

    assert len(evaluations) == 240
    assert not any(
        evaluation.candidate_state == "robustly_supported_diagnostic_candidate"
        for evaluation in evaluations
    )
    assert all(
        evaluation.physical_build_state == "locked_not_authorized"
        and evaluation.physical_build_authorized is False
        for evaluation in evaluations
    )
    assert all(
        evaluation.checkout_status == "above_provisional_checkout_exploratory"
        and evaluation.candidate_state != "robustly_supported_diagnostic_candidate"
        for evaluation in evaluations
        if evaluation.target_pressure_Pa == 50.0
    )


def legacy_candidate_frame():
    return pd.DataFrame(
        [
            {
                "design_id": "A",
                "diameter_m": 0.5,
                "lift_mass_equivalent_kg": 1.0,
                "total_power_kW": 4.0,
                "lift_kg_per_kW": 0.25,
                "tethered_hover_gap_kg": 1.0,
                "untethered_hover_gap_kg": 2.0,
                "flags": "",
                "infeasible": False,
            },
            {
                "design_id": "B",
                "diameter_m": 1.0,
                "lift_mass_equivalent_kg": 4.0,
                "total_power_kW": 10.0,
                "lift_kg_per_kW": 0.4,
                "tethered_hover_gap_kg": 0.0,
                "untethered_hover_gap_kg": 1.0,
                "flags": "",
                "infeasible": False,
            },
        ]
    )


def test_candidate_dataframe_gains_authoritative_columns_without_losing_legacy(
    authoritative_context,
):
    package, state = authoritative_context
    source = legacy_candidate_frame()
    annotated = add_authoritative_columns(source, package, state)

    assert set(source.columns) <= set(annotated.columns)
    assert list(annotated["design_id"]) == ["A", "B"]
    assert set(annotated["authoritative_candidate_state"]) == {
        "sensitivity_only_not_design_guidance"
    }
    assert set(annotated["authoritative_source_mode"]) == {
        "legacy_idealized_exploratory"
    }
    assert not annotated["authoritative_build_authorized"].any()

    legacy_ranked = rank_candidates(annotated, "maximize_lift_per_kW")
    assert set(legacy_ranked["authoritative_candidate_state"]) == {
        "sensitivity_only_not_design_guidance"
    }
    assert not legacy_ranked["authoritative_build_authorized"].any()


def test_legacy_evaluation_cannot_set_authoritative_support(authoritative_context):
    _, state = authoritative_context
    result = legacy_candidate_evaluation("legacy", state)

    assert result.candidate_state == "sensitivity_only_not_design_guidance"
    assert result.rank_eligible is False
    assert result.physical_build_authorized is False
    assert result.checkout_status == "not_applicable_to_legacy_source"
    assert result.force_area_m2 is None
    assert result.current_area_m2 is None
    assert "LEGACY_RANKING_QUARANTINED" in result.reason_codes


def test_pilot_unresolved_field_mapping_uses_contract(authoritative_context):
    package, _ = authoritative_context
    pilot = load_pilot_program(package)
    measurements = pilot.measurements_for_unresolved_fields(
        (
            "CURRENT_CLOSURE_INTERVAL_UNRESOLVED",
            "TERMINAL_VOLTAGE_INTERVAL_UNRESOLVED",
            "ARTIFACT_UNCERTAINTY_INTERVAL_UNRESOLVED",
        )
    )

    assert {measurement.measurement_group for measurement in measurements} == {
        "current_path_and_closure",
        "terminal_burden_components",
        "artifact_uncertainty",
    }
