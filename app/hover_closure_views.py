"""Thin Streamlit views over one canonical hover-closure StudyResult."""

from __future__ import annotations

import hashlib
from typing import Any, Mapping

import pandas as pd
import streamlit as st

from mhd_saucer.hover_closure.packages import (
    candidate_package_bytes,
    measurement_request_package_bytes,
    to_primitive,
)
from mhd_saucer.hover_closure.planner import StudyConfig, run_bounded_study


STUDY_KEY = "hover_closure_current_study"
SIGNATURE_KEY = "hover_closure_workflow_signature"
SELECTED_KEY = "hover_closure_selected_candidate"
EXPORTS_KEY = "hover_closure_prepared_exports"


def _signature_token(signature: object) -> str:
    return hashlib.sha256(repr(signature).encode("utf-8")).hexdigest()


def current_study() -> Mapping[str, Any] | None:
    value = st.session_state.get(STUDY_KEY)
    return value if isinstance(value, Mapping) else None


def _is_stale(workflow_signature: object) -> bool:
    study = current_study()
    if study is None:
        return False
    return bool(
        st.session_state.get(SIGNATURE_KEY) != _signature_token(workflow_signature)
    )


def _selected_candidate(study: Mapping[str, Any]) -> Mapping[str, Any] | None:
    raw_candidates = study.get("candidates")
    if not isinstance(raw_candidates, list):
        return None
    candidates = [item for item in raw_candidates if isinstance(item, Mapping)]
    if not candidates:
        return None
    selected_id = st.session_state.get(SELECTED_KEY)
    selected = next(
        (
            candidate
            for candidate in candidates
            if candidate["candidate_id"] == selected_id
        ),
        candidates[0],
    )
    return selected


def _selected_role_rows(study: Mapping[str, Any]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for role, selection in study.get("selected_outputs", {}).items():
        if role == "global_winner_declared":
            continue
        rows.append(
            {
                "Typed role": role.replace("_", " "),
                "Candidate": selection.get("candidate_id")
                if isinstance(selection, Mapping)
                else "None",
                "Status": selection.get("status")
                if isinstance(selection, Mapping)
                else "not selected",
                "Rationale": selection.get("rationale")
                if isinstance(selection, Mapping)
                else "—",
            }
        )
    return rows


def _search_stage_rows(study: Mapping[str, Any]) -> list[dict[str, object]]:
    domain = study.get("search_domain", {})
    labels = {
        "stage_a": "A — nominal + exact threshold screen",
        "stage_b": "B — retained 32-corner bundles",
        "stage_c": "C — dense branch scans",
        "stage_d": "D — sensitivity, interaction, tangent, and VOI",
        "large_scale_reference_stage": "10 m reference robust screen — separate from Stage B",
    }
    rows: list[dict[str, object]] = []
    for key, label in labels.items():
        stage = domain.get(key, {})
        processed_count = (
            int(stage.get("evaluated_principal_architecture_count", 0))
            + int(stage.get("evaluated_reference_architecture_count", 0))
            if key == "stage_a"
            else int(stage.get("processed_principal_count", 0))
            if key == "stage_b"
            else int(stage.get("processed_count", 0))
            if key == "large_scale_reference_stage"
            else int(
                stage.get(
                    "selected_count", len(stage.get("selected_candidate_ids", []))
                )
            )
        )
        rows.append(
            {
                "Stage": label,
                "Status": stage.get("status", "not recorded"),
                "Selected/processed": processed_count,
                "Unprocessed": len(stage.get("unprocessed_architecture_ids", []))
                + len(stage.get("unprocessed_principal", []))
                + len(stage.get("unprocessed_large_scale", []))
                + len(stage.get("unprocessed", [])),
            }
        )
    return rows


def exports_match_current_selection(
    exports: object,
    study: Mapping[str, Any],
    selected_candidate_id: object,
) -> bool:
    return bool(
        isinstance(exports, Mapping)
        and exports.get("selected_candidate_id") == selected_candidate_id
        and exports.get("study_input_sha256") == study.get("study_input_sha256")
    )


def render_run_and_export_panel(workflow_signature: object) -> None:
    st.markdown("### Complete-system hover closure")
    st.caption(
        "Runs a fresh deterministic 0.3-4.0 m fixed-preset sweep using the "
        "planner's declared StudyConfig. Live sidebar selections do not set this "
        "study's physics. The 20 Pa / 1-2 N boundary remains diagnostic-only."
    )
    st.info(
        "This creates a new StudyResult from the current source tree. The sealed "
        "historical Hover Closure continuation artifacts are not bundled and are "
        "not reconstructed from documentation."
    )
    controls = st.columns([1.0, 2.0])
    run_clicked = controls[0].button(
        "Run bounded hover-closure study",
        key="run_bounded_hover_closure",
        type="primary",
    )
    controls[1].caption(
        "Staged evaluation: all 720 receive the nominal/exact-threshold screen; retained candidates receive corner, branch, and sensitivity work within declared budgets. The 10 m lane is separate."
    )
    if run_clicked:
        try:
            with st.spinner("Evaluating bounded hover closure..."):
                result = run_bounded_study(StudyConfig())
                study = to_primitive(result)
                st.session_state[STUDY_KEY] = study
                st.session_state[SIGNATURE_KEY] = _signature_token(workflow_signature)
                diagnostic_selection = study.get("selected_outputs", {}).get(
                    "selected_diagnostic_candidate"
                )
                st.session_state[SELECTED_KEY] = (
                    diagnostic_selection.get("candidate_id")
                    if isinstance(diagnostic_selection, Mapping)
                    else study["retained_candidate_ids"][0]
                    if study.get("retained_candidate_ids")
                    else study["candidates"][0]["candidate_id"]
                    if study.get("candidates")
                    else None
                )
                st.session_state.pop(EXPORTS_KEY, None)
            st.success("Bounded hover-closure study completed.")
        except Exception as exc:  # Streamlit must preserve the existing app if the isolated planner fails.
            st.error(f"Hover-closure study failed closed: {type(exc).__name__}: {exc}")

    study = current_study()
    if study is None:
        st.info(
            "No hover-closure StudyResult is loaded. Existing legacy views remain available below."
        )
        return
    stale = _is_stale(workflow_signature)
    metrics = st.columns(4)
    metrics[0].metric(
        "Bounded outcome", str(study["bounded_outcome"]).replace("_", " ")
    )
    metrics[1].metric("Evaluations", f"{study['evaluation_count']:,}")
    metrics[2].metric(
        "Root/search coverage",
        "Complete" if study["study_complete"] else "Incomplete — partial nonwinner",
    )
    metrics[3].metric("Primary estimator", "F_BI")
    if not study["study_complete"]:
        st.warning(
            "The staged search is incomplete. Processed candidates are partial, nonwinner results; no global winner or bounded no-go is declared."
        )
    if stale:
        st.warning(
            "The live comparison workflow changed after this fixed-sweep StudyResult "
            "was created. The study physics are unchanged, but exports are disabled "
            "conservatively until the comparison context is refreshed."
        )
        st.session_state.pop(EXPORTS_KEY, None)
    prepare = st.button(
        "Prepare deterministic candidate and measurement-request packages",
        key="prepare_hover_closure_exports",
        disabled=stale or not bool(study.get("candidates")),
    )
    if prepare:
        try:
            with st.spinner("Building deterministic packages..."):
                st.session_state[EXPORTS_KEY] = {
                    "candidate": candidate_package_bytes(study),
                    "request": measurement_request_package_bytes(
                        study, candidate_id=st.session_state.get(SELECTED_KEY)
                    ),
                    "selected_candidate_id": st.session_state.get(SELECTED_KEY),
                    "study_input_sha256": study.get("study_input_sha256"),
                }
        except Exception as exc:
            st.error(f"Package export failed closed: {type(exc).__name__}: {exc}")
    exports = st.session_state.get(EXPORTS_KEY)
    exports_current = exports_match_current_selection(
        exports,
        study,
        st.session_state.get(SELECTED_KEY),
    )
    if isinstance(exports, Mapping) and not stale and not exports_current:
        st.info(
            "The selected candidate changed. Re-prepare exports to bind the request to the current candidate."
        )
    if exports_current and isinstance(exports, Mapping) and not stale:
        downloads = st.columns(2)
        downloads[0].download_button(
            "Download hover-closure candidate package",
            data=exports["candidate"],
            file_name="HOVER_CLOSURE_CANDIDATE_PACKAGE.zip",
            mime="application/zip",
            key="download_hover_closure_candidate_package",
        )
        downloads[1].download_button(
            "Download diagnostic measurement request",
            data=exports["request"],
            file_name="DIAGNOSTIC_MEASUREMENT_REQUEST.zip",
            mime="application/zip",
            key="download_hover_closure_measurement_request",
        )


def render_measurement_plan() -> None:
    st.markdown("### Primary confirmatory design: randomized four-state B/I blocks")
    st.code(
        "F_BI = [F(+B,+I) - F(-B,+I) - F(+B,-I) + F(-B,-I)] / 4",
        language="text",
    )
    st.caption(
        "Each complete randomized block contains all four signed polarity states once. Blocks are the independent analysis units; acquisition labels remain blinded until post-lock decoding."
    )
    st.info(
        "Production custody boundary: DPM generates and commits the execution seed, creates the final randomized order and schedule identity, and controls decoding. Prototype requests export only the seedless randomization policy—never a plaintext seed or reconstructable order."
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Role": "Primary",
                    "Measurement/control": "Blockwise F_BI interaction contrast",
                },
                {
                    "Role": "Secondary diagnostic",
                    "Measurement/control": "B-odd at fixed current",
                },
                {
                    "Role": "Secondary diagnostic",
                    "Measurement/control": "I-odd at fixed magnetic field",
                },
                {
                    "Role": "Secondary diagnostic",
                    "Measurement/control": "Approximate I x B scaling",
                },
                {"Role": "Required null", "Measurement/control": "J parallel B"},
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    st.info(
        "20 Pa over 0.05-0.10 m2 (1-2 N) is a diagnostic checkpoint, not a hover objective."
    )


def render_candidate_roots() -> None:
    study = current_study()
    if study is None or not study.get("candidates"):
        return
    st.markdown("### Complete-system candidate roots")
    options = [candidate["candidate_id"] for candidate in study["candidates"]]
    selected = st.session_state.get(SELECTED_KEY)
    if selected not in options:
        st.session_state[SELECTED_KEY] = options[0]
    st.selectbox(
        "Selected hover-closure candidate",
        options,
        key=SELECTED_KEY,
        format_func=lambda value: next(
            f"{candidate.get('study_rank', '-')} | {candidate['architecture_id']} | {candidate['closure_classification']}"
            for candidate in study["candidates"]
            if candidate["candidate_id"] == value
        ),
    )
    candidate = _selected_candidate(study)
    if candidate is None:
        return
    roots = candidate["nominal_roots"]
    primary_note = (
        "The primary is the lowest-complete-mass physically valid mass-feedback-contracting root."
        if roots.get("primary_root_mass_kg") is not None
        else "No primary root was selected."
    )
    st.caption(
        f"Isolation: {roots['root_isolation_status']} | coverage complete: {roots['coverage_complete']} | "
        f"primary outcome: {roots['primary_outcome']}. {primary_note}"
    )
    if roots["roots"]:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Mass (kg)": root["mass_kg"],
                        "Residual (kg)": root["residual_kg"],
                        "Mass-feedback behavior": root.get(
                            "mass_feedback_stability",
                            root.get("stability", "mass_feedback_incomplete"),
                        ),
                        "Physical": root["physically_valid"],
                        "Flight stability": "not evaluated",
                        "Primary": root["selected_primary"],
                        "Root provenance": ", ".join(root["originating_methods"]),
                    }
                    for root in roots["roots"]
                ]
            ),
            width="stretch",
            hide_index=True,
        )
    else:
        st.warning(f"No verified mass-power root: {roots['primary_outcome']}")
    verification = candidate.get("closure_verification", {})
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Algebraic closure verified": verification.get(
                        "algebraic_closure_verified"
                    ),
                    "Physical capacity constraints passed": verification.get(
                        "physical_capacity_constraints_passed"
                    ),
                    "Mass-feedback behavior": verification.get(
                        "mass_feedback_stability", "mass_feedback_incomplete"
                    ),
                    "Robust interval closure": verification.get(
                        "robust_interval_closure"
                    ),
                    "Flight stability": "not evaluated",
                }
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    threshold_rows = []
    for item in candidate["threshold_assessments"]:
        threshold_rows.append(
            {
                "Target T/W": item["target_tw"],
                "Threshold support": item["threshold_supported"],
                "Positive acceleration margin": item["positive_control_margin"],
                "Threshold only": item["threshold_only"],
                "Support basis": item["support_basis"].replace("_", " "),
                "Within tolerance": item["within_tolerance"],
                "Unrounded T/W": item["unrounded_tw"],
                "Force residual (N)": item["force_residual_N"],
                "Tolerance (N)": item["force_tolerance_N"],
            }
        )
    st.dataframe(pd.DataFrame(threshold_rows), width="stretch", hide_index=True)
    burden = st.columns(4)
    burden[0].metric("Complete mass (kg)", f"{candidate['complete_mass_kg']:.6g}")
    burden[1].metric("Source power (W)", f"{candidate['source_power_W']:.6g}")
    burden[2].metric("N/kW", f"{candidate['net_N_per_kW']:.6g}")
    burden[3].metric("kgf/kW", f"{candidate['net_kgf_per_kW']:.6g}")
    st.caption(f"Ledger role: {candidate['reference_solution_role'].replace('_', ' ')}")
    audit = candidate.get("search_audit", {})
    if not audit.get("search_budget_complete", False):
        st.warning(
            "This candidate is a partial nonwinner because its staged search budget is incomplete."
        )
    st.caption(
        "Candidate staged audit — "
        f"A: {'complete' if audit.get('stage_a_complete') else 'incomplete'}; "
        f"B: {audit.get('stage_b_status', 'unknown')}; "
        f"C: {audit.get('stage_c_status', 'unknown')}; "
        f"D: {audit.get('stage_d_status', 'unknown')}."
    )
    report = candidate.get("candidate_report", {})
    if report:
        st.markdown("#### Force target and accounting scope")
        force_columns = st.columns(4)
        force_columns[0].metric(
            "Gross Lorentz force (N)",
            f"{report.get('gross_lorentz_force_N', float('nan')):.6g}",
        )
        force_columns[1].metric(
            "Net external force (N)",
            f"{report.get('net_external_force_N', float('nan')):.6g}",
        )
        force_columns[2].metric(
            "Complete-mass hover pressure (Pa)",
            f"{report.get('required_hover_pressure_Pa', float('nan')):.6g}",
        )
        force_columns[3].metric(
            "Complete-mass hover force (N)",
            f"{report.get('required_hover_force_N', float('nan')):.6g}",
        )
        diagnostic_map = report.get("diagnostic_fixture_force_mapping_N", {})
        hover_map = report.get("hover_fixture_force_mapping_N", {})
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Target": "Diagnostic-only 20 Pa",
                        "0.05 m² fixture force (N)": diagnostic_map.get("area_0p05_m2"),
                        "0.10 m² fixture force (N)": diagnostic_map.get("area_0p10_m2"),
                    },
                    {
                        "Target": "Candidate complete-mass hover pressure",
                        "0.05 m² fixture force (N)": hover_map.get("area_0p05_m2"),
                        "0.10 m² fixture force (N)": hover_map.get("area_0p10_m2"),
                    },
                ]
            ),
            width="stretch",
            hide_index=True,
        )
        scope_rows = []
        for scope, details in report.get("accounting_scopes", {}).items():
            scope_rows.append(
                {
                    "Accounting scope": scope.replace("_", " "),
                    "Applicable": details.get("applicable", True),
                    "Complete-system hover claim permitted": details.get(
                        "complete_system_hover_claim_permitted"
                    ),
                    "Unquantified burdens": ", ".join(
                        details.get("unquantified_burdens", [])
                    ),
                }
            )
        st.dataframe(pd.DataFrame(scope_rows), width="stretch", hide_index=True)
        st.caption(
            f"Operating mode: {report.get('operating_mode', 'unknown')}. "
            "The reference operating point and evidence-bounded upper limit are reported separately; an upper bound is not an operating point."
        )
    with st.expander(
        "Current/required gap, sensitivity, and no-go certificates", expanded=False
    ):
        roadmap = candidate["roadmap"]
        st.dataframe(
            pd.DataFrame(roadmap["current_required_rows"]),
            width="stretch",
            hide_index=True,
        )
        st.dataframe(
            pd.DataFrame(roadmap["sensitivity_ranking"]),
            width="stretch",
            hide_index=True,
        )
        st.dataframe(
            pd.DataFrame(roadmap["paired_interactions"]),
            width="stretch",
            hide_index=True,
        )
        st.dataframe(
            pd.DataFrame(roadmap["no_go_thresholds"]), width="stretch", hide_index=True
        )
    with st.expander("Value of information and measurement ladder", expanded=False):
        st.dataframe(
            pd.DataFrame(candidate["roadmap"]["value_of_information"]),
            width="stretch",
            hide_index=True,
        )
        st.dataframe(
            pd.DataFrame(
                [
                    {"Step": index, "Measurement milestone": step.replace("_", " ")}
                    for index, step in enumerate(
                        candidate["roadmap"]["measurement_ladder"], start=1
                    )
                ]
            ),
            width="stretch",
            hide_index=True,
        )


def render_search_scope() -> None:
    study = current_study()
    if study is None:
        return
    domain = study["search_domain"]
    st.markdown("### Bounded complete-system search scope")
    st.write(
        f"Evaluated {domain['evaluated_principal_architecture_count']} of "
        f"{domain['principal_architecture_count']} declared principal architectures over "
        f"{domain['diameter_min_m']}-{domain['diameter_max_m']} m."
    )
    st.dataframe(
        pd.DataFrame(_search_stage_rows(study)), width="stretch", hide_index=True
    )
    budget = study.get("budget_ledger", domain.get("evaluation_budget_ledger", {}))
    if budget:
        st.dataframe(
            pd.DataFrame(
                [
                    {"Charged work": key.replace("_", " "), "Count": value}
                    for key, value in sorted(budget.items())
                ]
            ),
            width="stretch",
            hide_index=True,
        )
    budget_status = domain.get("search_budget_status", "unknown")
    global_winner = bool(
        study.get("selected_outputs", {}).get("global_winner_declared")
    )
    if not study.get("study_complete") or not global_winner:
        st.warning(
            f"Search budget status: {budget_status}. Results are partial nonwinners; no global winner is declared."
        )
    roles = _selected_role_rows(study)
    if roles:
        st.markdown("#### Typed selected outputs")
        st.dataframe(pd.DataFrame(roles), width="stretch", hide_index=True)
    if study["bounded_outcome"] == "no_hover_closure_within_bounded_prototype_search":
        st.warning("No hover closure within bounded 0.3-4.0 m prototype search.")
    scaling = domain.get("scaling_reference_assessment")
    if scaling:
        st.info(
            "10 m separate scaling-reference lane (excluded from principal ranking): "
            f"material scaling change = {scaling.get('material_scaling_change')}."
        )
    escalation = study.get("large_scale_escalation", {})
    if escalation.get("required"):
        st.error(
            "LARGE_SCALE_ESCALATION_REQUIRED — "
            + ", ".join(escalation.get("trigger_reasons", []))
        )
    large_scale = study.get("large_scale_candidates", [])
    if large_scale:
        st.markdown(
            "#### 10 m scaling-reference candidates — never principal-rank eligible"
        )
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Candidate": item["candidate_id"],
                        "Classification": item["closure_classification"],
                        "Nominal T/W": item["nominal_tw"],
                        "Robust lower T/W": item["robust_lower_tw"],
                        "Mass-feedback behavior": item.get(
                            "closure_verification", {}
                        ).get("mass_feedback_stability"),
                        "Flight stability": "not evaluated",
                    }
                    for item in large_scale
                ]
            ),
            width="stretch",
            hide_index=True,
        )


def render_root_isolation_status() -> None:
    study = current_study()
    if study is None:
        return
    incomplete = [
        candidate
        for candidate in study["candidates"]
        if not candidate["robust_complete"]
    ]
    st.markdown("### Root-isolation coverage")
    if incomplete:
        st.warning(
            f"{len(incomplete)} candidates have incomplete root coverage; they are excluded from final primary/robust ranking and cannot support a bounded no-go."
        )
    else:
        st.success(
            "Every evaluated nominal/corner interval has a root or exclusion certificate, including tangent/even-multiplicity candidates."
        )


def render_scientific_status() -> None:
    st.markdown("### Hover-closure integration boundary")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Boundary": "B-001",
                    "Status": "Nonblocking v0.1.0 Prototype -> DPM handoff draft",
                },
                {
                    "Boundary": "B-002",
                    "Status": "Resolved by authoritative companion contract; provenance-only here",
                },
                {
                    "Boundary": "B-002 direction",
                    "Status": "DPM result -> Repository Analyzer adjudication",
                },
                {
                    "Boundary": "DPM v0.1.1",
                    "Status": "Detached-join export follow-up; nonblocking",
                },
                {"Boundary": "Physical build", "Status": "Locked / not authorized"},
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    st.caption(
        "Prototype exports contain no downstream join record, invoke no downstream validator, and do not rerun the Repository Analyzer semantic fixture suite."
    )
