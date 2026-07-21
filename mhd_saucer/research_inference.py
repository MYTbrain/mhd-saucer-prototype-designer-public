"""Audit how research records relate to legacy exploratory model inputs.

This module is intentionally an inference *audit*, not a parameter promotion
path.  It joins the hash-validated technology atlas to named presets, compares
like-for-like numeric quantities where that is defensible, and makes operating
state and package limitations explicit.  It never mutates ``PrototypeConfig``
or the accepted scientific package.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Any, Iterable, Mapping

import pandas as pd

from mhd_saucer.constants import G0
from mhd_saucer.research_frontier import ResearchFrontierSnapshot


SUPPORT_SCORE: dict[str, int] = {
    "TARGET_RELEVANT_COMPONENT": 3,
    "COMPONENT_ONLY": 2,
    "MODEL_ONLY": 1,
    "CROSS_REGIME": 1,
    "NONTRANSFERABLE_HEADLINE": 0,
    "NO_COMPARABLE_BOUND": 0,
    "IDEALIZED_ASSUMPTION": 0,
}

SUPPORT_LABELS: dict[str, str] = {
    "TARGET_RELEVANT_COMPONENT": "Target-relevant component bound",
    "COMPONENT_ONLY": "Component-only bound",
    "MODEL_ONLY": "Model-only bound",
    "CROSS_REGIME": "Cross-regime bound",
    "NONTRANSFERABLE_HEADLINE": "Non-transferable headline",
    "NO_COMPARABLE_BOUND": "No comparable reported bound",
    "IDEALIZED_ASSUMPTION": "Idealized assumption",
}

PARAMETER_GROUPS: tuple[str, ...] = (
    "Force / pressure",
    "Conductivity",
    "Interaction volume",
    "Magnetic field",
    "Current / return",
    "Power / package",
    "Measurement",
)

OPERATING_STATE_COMPATIBILITY_FIELDS: tuple[str, ...] = (
    "technology_id",
    "gas_or_species",
    "seed_chemistry_and_fraction",
    "pressure",
    "gas_temperature",
    "relative_humidity",
    "flow_state",
    "geometry_or_gap",
    "active_area_or_volume",
    "pulse_width",
    "repetition_rate",
    "duty",
    "duration",
    "field_topology_and_location",
    "power_boundary",
    "mass_boundary",
    "failure_limit",
    "uncertainty",
    "source_lineage",
)

CHOICE_FIELDS: dict[str, tuple[str, ...]] = {
    "plasma_method": ("plasma_method",),
    "magnetic_system": ("magnetic_system",),
    "current_drive": ("current_drive",),
    "power_architecture": ("power_architecture",),
    "measurement_setup": ("measurement_key", "measurement_setup"),
}

CHOICE_ALIASES: dict[str, str] = {
    "nanosecond_dbd_thin_plasma_skin": "ns_dbd",
    "ndfeb_halbach_yoke": "ndfeb_halbach",
    "hts_superconducting_field_system": "hts_superconducting",
    "direct_faraday_electrodes": "direct_electrodes",
    "inductive_transformer_current_drive": "inductive_drive",
    "tethered_with_onboard_capacitor_buffer": "hybrid_tether_capacitor",
    "ideal_external_power_physics_sweep_only": "ideal_external",
    "rugged_scale_platform": "rugged_scale",
    "coarse_hover_visual_lift_observation": "coarse_hover_observation",
}


@dataclass(frozen=True)
class EvidenceBindingSpec:
    choice_family: str
    choice_key: str
    parameter_group: str
    parameter_id: str
    parameter_label: str
    candidate_fields: tuple[str, ...]
    technology_id: str | None
    support_class: str
    inference: str
    lower_field: str | None = None
    upper_field: str | None = None
    evidence_unit: str = ""
    scale_to_candidate: float = 1.0
    comparison_mode: str = "capability"
    comparison_note: str = ""


def _spec(
    family: str,
    choice: str,
    group: str,
    parameter_id: str,
    parameter_label: str,
    fields: tuple[str, ...],
    technology_id: str | None,
    support: str,
    inference: str,
    *,
    lower: str | None = None,
    upper: str | None = None,
    unit: str = "",
    scale: float = 1.0,
    mode: str = "capability",
    note: str = "",
) -> EvidenceBindingSpec:
    return EvidenceBindingSpec(
        choice_family=family,
        choice_key=choice,
        parameter_group=group,
        parameter_id=parameter_id,
        parameter_label=parameter_label,
        candidate_fields=fields,
        technology_id=technology_id,
        support_class=support,
        inference=inference,
        lower_field=lower,
        upper_field=upper,
        evidence_unit=unit,
        scale_to_candidate=scale,
        comparison_mode=mode,
        comparison_note=note,
    )


# Each row states exactly what can be inferred from an Atlas record.  Missing
# rows are explicit rather than silently filled from a different operating
# state.  Numeric comparisons use the named Atlas fields and are validated at
# runtime against the bundled technology IDs.
EVIDENCE_BINDINGS: tuple[EvidenceBindingSpec, ...] = (
    # Plasma / gas state -------------------------------------------------
    _spec(
        "plasma_method",
        "unseeded_ehd",
        "Force / pressure",
        "pressure_Pa",
        "Ambient EAD pressure proxy",
        ("pressure_Pa", "target_pressure_Pa"),
        "I01-GRID-AMB007",
        "TARGET_RELEVANT_COMPONENT",
        "Credited ambient EAD baseline; it is not MHD force credit.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="Pa",
        mode="target",
        note="Five-stage EAD device pressure proxy, not a closed vehicle pressure field.",
    ),
    _spec(
        "plasma_method",
        "unseeded_ehd",
        "Conductivity",
        "sigma_S_m",
        "Bulk gas conductivity",
        ("sigma_S_m",),
        None,
        "NO_COMPARABLE_BOUND",
        "The reviewed ambient EAD records report ions, current, and force, not a joined bulk scalar conductivity.",
    ),
    _spec(
        "plasma_method",
        "unseeded_ehd",
        "Interaction volume",
        "interaction_thickness_m",
        "Interaction thickness",
        ("delta_m", "interaction_thickness_m"),
        None,
        "NO_COMPARABLE_BOUND",
        "No threshold-defined conductive thickness is reported for the selected EAD analogs.",
    ),
    _spec(
        "plasma_method",
        "unseeded_ehd",
        "Force / pressure",
        "coupling_efficiency",
        "Aggregate coupling efficiency",
        ("eta", "coupling_efficiency"),
        None,
        "NO_COMPARABLE_BOUND",
        "The legacy aggregate efficiency is not a measured EAD-to-MHD transfer quantity.",
    ),
    _spec(
        "plasma_method",
        "ns_dbd",
        "Force / pressure",
        "force_per_watt_N_W",
        "DBD force per device-electrical watt",
        ("force_per_watt_N_W",),
        "I08-V9-ACDBD-0P3536",
        "TARGET_RELEVANT_COMPONENT",
        "Direct atmospheric DBD component result; line force and device power do not close complete wall-power pressure.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="N/W",
    ),
    _spec(
        "plasma_method",
        "ns_dbd",
        "Conductivity",
        "sigma_S_m",
        "100 kHz hot nanosecond-discharge conductivity",
        ("sigma_S_m",),
        "I04-NS-PACKAN100",
        "CROSS_REGIME",
        "A reconstructed 0.06119 S/m point exists at 2000 K and 100 kHz; it is not a thin ambient DBD-skin value.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="S/m",
    ),
    _spec(
        "plasma_method",
        "ns_dbd",
        "Conductivity",
        "sigma_S_m",
        "30 kHz hot nanosecond-discharge conductivity",
        ("sigma_S_m",),
        "I04-NS-PACKAN30",
        "CROSS_REGIME",
        "A separate reconstructed 0.35358 S/m point exists at 2000 K and 30 kHz; it must not be averaged with the 100 kHz state.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="S/m",
    ),
    _spec(
        "plasma_method",
        "ns_dbd",
        "Interaction volume",
        "interaction_thickness_m",
        "Interaction thickness",
        ("delta_m", "interaction_thickness_m"),
        None,
        "NO_COMPARABLE_BOUND",
        "Microdischarge geometry is not a threshold-defined MHD interaction layer.",
    ),
    _spec(
        "plasma_method",
        "ns_dbd",
        "Force / pressure",
        "coupling_efficiency",
        "Aggregate coupling efficiency",
        ("eta", "coupling_efficiency"),
        None,
        "NO_COMPARABLE_BOUND",
        "No source reports the solver's aggregate coupling efficiency at a joined operating point.",
    ),
    _spec(
        "plasma_method",
        "rf_assisted_seeded",
        "Conductivity",
        "sigma_S_m",
        "Seeded-gas conductivity",
        ("sigma_S_m",),
        "I04-SEED-K2025",
        "MODEL_ONLY",
        "The conductivity comes from a 2300 K equilibrium potassium model, not the RF experiment.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="S/m",
        note="RF sustainment and potassium conductivity are separate source states.",
    ),
    _spec(
        "plasma_method",
        "rf_assisted_seeded",
        "Interaction volume",
        "active_volume_m3",
        "RF plasma source volume",
        ("active_volume_m3",),
        "I07-LUO-RFSWEEP",
        "CROSS_REGIME",
        "A 0.001 m3 hot RF source volume is reported, but no coincident field/current/force volume is closed.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="m3",
    ),
    _spec(
        "plasma_method",
        "rf_assisted_seeded",
        "Force / pressure",
        "coupling_efficiency",
        "Aggregate coupling efficiency",
        ("eta", "coupling_efficiency"),
        None,
        "NO_COMPARABLE_BOUND",
        "No joined RF/seed/current/field experiment measures the aggregate coupling factor.",
    ),
    _spec(
        "plasma_method",
        "potassium_seeded_hot_air",
        "Conductivity",
        "sigma_S_m",
        "2300 K equilibrium K-seeded conductivity",
        ("sigma_S_m",),
        "I04-SEED-K2025",
        "MODEL_ONLY",
        "Equilibrium model at 1 atm and 2300 K; finite-rate, recovery, and cold-wall losses are absent.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="S/m",
    ),
    _spec(
        "plasma_method",
        "potassium_seeded_hot_air",
        "Conductivity",
        "sigma_S_m",
        "AVCO hot-flow conductivity",
        ("sigma_S_m",),
        "I04-SEED-AVCO10",
        "CROSS_REGIME",
        "Direct 10 S/m hot-flow evidence at about 2800 K and 3.5 atm cannot be transferred to ambient air.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="S/m",
        note="This is a separate state from the 2300 K equilibrium model.",
    ),
    _spec(
        "plasma_method",
        "potassium_seeded_hot_air",
        "Power / package",
        "complete_hot_package",
        "Five-second hot-seeded package",
        ("total_external_power_W", "tethered_onboard_mass_kg"),
        "I01-PACKAGE-HOTMODEL",
        "MODEL_ONLY",
        "The accepted negative package model is 647.783 kW and 69.0885 kg for five seconds, with no external neutral-momentum closure.",
    ),
    _spec(
        "plasma_method",
        "potassium_seeded_hot_air",
        "Interaction volume",
        "interaction_thickness_m",
        "Interaction thickness",
        ("delta_m", "interaction_thickness_m"),
        None,
        "NO_COMPARABLE_BOUND",
        "No same-state threshold conductivity volume supports the legacy thickness triple.",
    ),
    _spec(
        "plasma_method",
        "potassium_seeded_hot_air",
        "Force / pressure",
        "coupling_efficiency",
        "Aggregate coupling efficiency",
        ("eta", "coupling_efficiency"),
        None,
        "NO_COMPARABLE_BOUND",
        "No joined hot-seeded whole-device experiment measures the aggregate coupling factor.",
    ),
    _spec(
        "plasma_method",
        "arc_seeded_mhd",
        "Conductivity",
        "sigma_S_m",
        "Regenerative ambient arc transfer bound",
        ("sigma_S_m",),
        "V5-I04-ARC-SIGMA-10KS",
        "CROSS_REGIME",
        "The source demonstrates a single triggered arc; the Atlas transfer bound is 10-100 S/m despite a much larger local headline estimate.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="S/m",
    ),
    _spec(
        "plasma_method",
        "arc_seeded_mhd",
        "Current / return",
        "current_A",
        "Regenerative ambient arc current",
        ("current_A",),
        "V5-I05-DIRECT-ARC-250A",
        "CROSS_REGIME",
        "A 250 A direct current is supply-limited and stops at electrode melting; current area and complete return are unresolved.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="A",
    ),
    _spec(
        "plasma_method",
        "arc_seeded_mhd",
        "Interaction volume",
        "interaction_thickness_m",
        "Interaction thickness",
        ("delta_m", "interaction_thickness_m"),
        None,
        "NO_COMPARABLE_BOUND",
        "The arc path and hot neutral radius are not a uniform threshold-defined interaction thickness.",
    ),
    _spec(
        "plasma_method",
        "arc_seeded_mhd",
        "Force / pressure",
        "coupling_efficiency",
        "Aggregate coupling efficiency",
        ("eta", "coupling_efficiency"),
        None,
        "NO_COMPARABLE_BOUND",
        "No regenerative arc experiment closes force, current return, and neutral momentum at one state.",
    ),
    _spec(
        "plasma_method",
        "ideal_manual",
        "Conductivity",
        "ideal_plasma_inputs",
        "Manual plasma inputs",
        ("sigma_S_m", "delta_m", "eta"),
        None,
        "IDEALIZED_ASSUMPTION",
        "Manual ideal inputs have no empirical technology binding.",
    ),
    # Magnetic hardware --------------------------------------------------
    _spec(
        "magnetic_system",
        "ndfeb_halbach",
        "Magnetic field",
        "B_T",
        "Variable-gap permanent-magnet field",
        ("B_T",),
        "I06-PM-VARGAP15",
        "TARGET_RELEVANT_COMPONENT",
        "Measured 0.36-1.5 T component field; the 3-D threshold volume and scaled package remain unresolved.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="T",
    ),
    _spec(
        "magnetic_system",
        "ndfeb_halbach",
        "Magnetic field",
        "B_times_volume_T_m3",
        "Guaranteed Halbach B x useful volume",
        ("B_times_volume_T_m3",),
        "I06-PM-AMTC12",
        "TARGET_RELEVANT_COMPONENT",
        "A complete 13 kg, 1.2 T bore package closes only 2.513e-5 m3 of guaranteed uniform volume.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="T*m3",
    ),
    _spec(
        "magnetic_system",
        "resistive_coil",
        "Magnetic field",
        "B_T",
        "Resistive-field transfer",
        ("B_T",),
        "I06-HYBRID-SCH36",
        "NONTRANSFERABLE_HEADLINE",
        "The closest record is a 30,000 kg facility hybrid; target-band field volume and power are unmeasured.",
    ),
    _spec(
        "magnetic_system",
        "pulsed_copper_coil",
        "Magnetic field",
        "B_T",
        "Pulsed copper field headline",
        ("B_T",),
        "I06-PULSE100",
        "NONTRANSFERABLE_HEADLINE",
        "100 T is a roughly 15 ms, once-per-hour facility bound with gigawatt/MJ infrastructure, not a prototype field envelope.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="T",
    ),
    _spec(
        "magnetic_system",
        "hts_superconducting",
        "Magnetic field",
        "B_T",
        "Target-adjacent HTS center field",
        ("B_T",),
        "I06-V9-HTS-AFMPD-1T",
        "COMPONENT_ONLY",
        "A 1 T center-field HTS plasma-thruster component is demonstrated; useful volume and complete cryogenic package are unresolved.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="T",
    ),
    _spec(
        "magnetic_system",
        "ideal_field",
        "Magnetic field",
        "B_T",
        "Manual magnetic field",
        ("B_T",),
        None,
        "IDEALIZED_ASSUMPTION",
        "The ideal-field choice has no empirical package binding.",
    ),
    # Current injection and return --------------------------------------
    _spec(
        "current_drive",
        "direct_electrodes",
        "Current / return",
        "current_A",
        "Direct regenerative air-arc current",
        ("current_A",),
        "V5-I05-DIRECT-ARC-250A",
        "CROSS_REGIME",
        "250 A was sustained only until electrode melting; current area, source return, and survivor cycles are unresolved.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="A",
    ),
    _spec(
        "current_drive",
        "segmented_electrodes",
        "Current / return",
        "current_density_A_m2",
        "Atmospheric segmented current-density upper",
        (
            "current_density_A_m2",
            "required_current_density_A_m2",
            "max_current_density_A_m2",
            "max_current_density",
        ),
        "I05-V9-NASA-1ATM-SEGMENTED",
        "CROSS_REGIME",
        "Closest direct segmented result is hot seeded arc plasma and lacks a complete signed return ledger.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="A/m2",
    ),
    _spec(
        "current_drive",
        "inductive_drive",
        "Current / return",
        "current_closure",
        "Electrodeless current-loop evidence",
        ("current_A", "current_density_A_m2"),
        "I05-V9-CAPACITIVE-MHD",
        "NONTRANSFERABLE_HEADLINE",
        "Low-pressure argon capacitive extraction does not establish atmospheric drive current or complete return closure.",
    ),
    _spec(
        "current_drive",
        "ideal_current_drive",
        "Current / return",
        "current_closure",
        "Manual current drive",
        ("current_A", "current_density_A_m2"),
        None,
        "IDEALIZED_ASSUMPTION",
        "The ideal-current choice has no empirical terminal or return-path binding.",
    ),
    # Power and storage --------------------------------------------------
    _spec(
        "power_architecture",
        "tethered_external",
        "Power / package",
        "converter_efficiency",
        "Target-near converter efficiency",
        ("converter_efficiency",),
        "I09-NASA-EAD-CVT",
        "TARGET_RELEVANT_COMPONENT",
        "85% at 620 W is target-near component evidence; the legacy solver omits converter loss and its 0.51 kg mass.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="fraction",
        scale=0.01,
    ),
    _spec(
        "power_architecture",
        "onboard_battery",
        "Power / package",
        "specific_energy_Wh_kg",
        "Complete aircraft battery-pack energy density",
        ("specific_energy_Wh_kg", "specific_energy"),
        "V3-I09-X57-PACK",
        "COMPONENT_ONLY",
        "149 Wh/kg includes the modeled pack boundary; delivered mission energy and full safety/thermal package remain incomplete.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="Wh/kg",
    ),
    _spec(
        "power_architecture",
        "onboard_battery",
        "Power / package",
        "specific_energy_Wh_kg",
        "High-energy cell headline",
        ("specific_energy_Wh_kg", "specific_energy"),
        "I09-LIION",
        "COMPONENT_ONLY",
        "270 Wh/kg is cell-level only and must not be treated as complete pack performance.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="Wh/kg",
    ),
    _spec(
        "power_architecture",
        "onboard_battery",
        "Power / package",
        "specific_power_W_kg",
        "Complete-pack specific power",
        ("specific_power_W_kg", "specific_power"),
        None,
        "NO_COMPARABLE_BOUND",
        "The reviewed battery records do not close complete-pack specific power at the modeled load and duration.",
    ),
    _spec(
        "power_architecture",
        "onboard_pulse",
        "Power / package",
        "specific_power_W_kg",
        "Ultracapacitor cell usable specific power",
        ("specific_power_W_kg", "specific_power"),
        "I09-MAXWELL3400",
        "COMPONENT_ONLY",
        "9.07-14.5 kW/kg is a cell result; module balancing, bus, converter, enclosure, and thermal burden are absent.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="W/kg",
        scale=1000.0,
    ),
    _spec(
        "power_architecture",
        "hybrid_tether_capacitor",
        "Power / package",
        "hybrid_package",
        "Complete hybrid storage testbench",
        ("power_buffer_mass_kg", "converter_efficiency"),
        "V3-I09-HESS-2KW",
        "COMPONENT_ONLY",
        "A 7.45 kg, 2 kW, five-second HESS closes a laboratory component boundary, not the prototype load.",
    ),
    _spec(
        "power_architecture",
        "ideal_external",
        "Power / package",
        "ideal_power",
        "Manual ideal power",
        ("total_external_power_W",),
        None,
        "IDEALIZED_ASSUMPTION",
        "The ideal external-power choice omits conversion, storage, thermal, and package burdens.",
    ),
    # Measurement --------------------------------------------------------
    _spec(
        "measurement_setup",
        "precision_load_cell",
        "Measurement",
        "force_noise_N",
        "Direct-force instrument resolution",
        ("force_noise_N", "force_noise"),
        "V3-I12-DIRECT-FORCE-2025",
        "COMPONENT_ONLY",
        "One-micro-newton instrument resolution is not total accuracy or in-situ EMI/drift noise.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="N",
        scale=1e-6,
        mode="measurement_floor",
    ),
    _spec(
        "measurement_setup",
        "precision_load_cell",
        "Measurement",
        "force_noise_N",
        "Atmospheric force-system absolute accuracy equivalent",
        ("force_noise_N", "force_noise"),
        "I12-FORCE-FUSION",
        "TARGET_RELEVANT_COMPONENT",
        "Three-microgram absolute accuracy corresponds to about 29.4 micro-newtons, but the canonical source and covariance package remain unresolved.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="N",
        scale=G0,
        mode="measurement_floor",
    ),
    _spec(
        "measurement_setup",
        "pendulum_balance",
        "Measurement",
        "force_noise_N",
        "Atmospheric force-system absolute accuracy equivalent",
        ("force_noise_N", "force_noise"),
        "I12-FORCE-FUSION",
        "COMPONENT_ONLY",
        "The closest atmospheric fusion method is an analog; pendulum thermal drift needs a separate covariance model.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="N",
        scale=G0,
        mode="measurement_floor",
    ),
    _spec(
        "measurement_setup",
        "pendulum_balance",
        "Measurement",
        "thermal_drift_N_per_K",
        "Pendulum apparent thermal-force slope",
        ("thermal_drift_N_per_K",),
        "I12-V9-SC-AFMPD-BALANCE",
        "CROSS_REGIME",
        "A superconducting-thruster balance observed a 0.036 N/K apparent-force slope; the legacy measurement model has no thermal-drift term.",
        lower="demonstrated_lower",
        upper="demonstrated_upper",
        unit="N/K",
        scale=-1.0,
    ),
    _spec(
        "measurement_setup",
        "rugged_scale",
        "Measurement",
        "force_noise_N",
        "Closest atmospheric force-system accuracy",
        ("force_noise_N", "force_noise"),
        "I12-FORCE-FUSION",
        "CROSS_REGIME",
        "No rugged-scale-specific validation exists; the atmospheric balance record is only an analog.",
        lower="bounded_lower",
        upper="bounded_upper",
        unit="N",
        scale=G0,
        mode="measurement_floor",
    ),
    _spec(
        "measurement_setup",
        "coarse_hover_observation",
        "Measurement",
        "force_noise_N",
        "Visual observation force floor",
        ("force_noise_N", "force_noise"),
        None,
        "NO_COMPARABLE_BOUND",
        "Visual observation has no defensible force-metrology record and cannot establish B-reversible force.",
    ),
)


MODEL_INFERENCE_LIMITATIONS: tuple[dict[str, str], ...] = (
    {
        "model_element": "Scalar conductivity sigma",
        "ingredient_ids": "I04;I07",
        "current_inference": "One scalar effective conductivity is applied through the interaction layer.",
        "research_constraint": "Hall/Pedersen tensor conductivity, chemistry, temperature, pressure, and time must be joined at the same state.",
        "status": "UNRESOLVED_MODEL_FORM",
    },
    {
        "model_element": "Aggregate coupling eta",
        "ingredient_ids": "I01;I07;I08",
        "current_inference": "All field geometry, slip, neutral coupling, and recovery losses are collapsed into one factor.",
        "research_constraint": "No reviewed source measures this aggregate factor with force and neutral-momentum closure.",
        "status": "UNMEASURED_PLACEHOLDER",
    },
    {
        "model_element": "Coincident interaction volume",
        "ingredient_ids": "I04;I05;I06;I07",
        "current_inference": "Active area x thickness is treated as a uniformly conductive, current-carrying, magnetized volume.",
        "research_constraint": "The corpus has no same-voxel E/J/B/tensor-conductivity volume with complete current return.",
        "status": "NO_JOINED_OPERATING_POINT",
    },
    {
        "model_element": "Magnet mass and field volume",
        "ingredient_ids": "I06;I11",
        "current_inference": "Field mass scales with B x area using a single coefficient.",
        "research_constraint": "Measured packages show strong topology, gap, useful-volume, support, shielding, and cryogenic dependence.",
        "status": "PLACEHOLDER_SCALING",
    },
    {
        "model_element": "Current closure",
        "ingredient_ids": "I05;I12",
        "current_inference": "Required J and terminal current are calculated without a signed conduction/displacement/leakage/storage/return ledger.",
        "research_constraint": "Segmented atmospheric evidence reports local current and leakage, not a complete source-return boundary.",
        "status": "MISSING_LEDGER",
    },
    {
        "model_element": "Power conversion",
        "ingredient_ids": "I09;I10",
        "current_inference": "Ohmic and coil power are used without a source-to-load conversion chain for most architectures.",
        "research_constraint": "Target-near conversion is 85% at 620 W; higher efficiencies are different converter modes and loads.",
        "status": "MISSING_SYSTEM_LOSSES",
    },
    {
        "model_element": "Thermal rejection",
        "ingredient_ids": "I10;I11",
        "current_inference": "Waste heat becomes a rough thermal mass penalty rather than a closed rejection system.",
        "research_constraint": "Hot seeded and high-field packages require coolant, exchanger/radiator, transient storage, and endurance closure.",
        "status": "MISSING_PACKAGE",
    },
    {
        "model_element": "Force measurement uncertainty",
        "ingredient_ids": "I12",
        "current_inference": "Noise multiplied by a scalar EMI penalty determines SNR.",
        "research_constraint": "Thermal drift, wiring Lorentz force, magnetic reaction, electrostatics, airflow, timing, and covariance require explicit controls.",
        "status": "INCOMPLETE_UNCERTAINTY_MODEL",
    },
)


@dataclass(frozen=True)
class ResearchParameterAudit:
    choice_family: str
    choice_key: str
    parameter_group: str
    parameter_id: str
    parameter_label: str
    candidate_field: str
    candidate_value: float | None
    candidate_unit: str
    technology_id: str
    support_class: str
    support_label: str
    comparison: str
    evidence_low: float | None
    evidence_high: float | None
    evidence_unit: str
    operating_state: str
    inference: str
    comparison_note: str
    source_ids: str
    source_locator: str
    evidence_tier: str
    duty: str
    continuous_duration: str
    wall_power_or_energy: str
    complete_mass: str
    installed_volume: str
    active_area_or_volume: str
    failure_limit: str
    uncertainty: str
    missing_fields: str
    solver_eligible: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "choice_family": self.choice_family,
            "choice_key": self.choice_key,
            "parameter_group": self.parameter_group,
            "parameter_id": self.parameter_id,
            "parameter_label": self.parameter_label,
            "candidate_field": self.candidate_field,
            "candidate_value": self.candidate_value,
            "candidate_unit": self.candidate_unit,
            "technology_id": self.technology_id,
            "support_class": self.support_class,
            "support_label": self.support_label,
            "comparison": self.comparison,
            "evidence_low": self.evidence_low,
            "evidence_high": self.evidence_high,
            "evidence_unit": self.evidence_unit,
            "operating_state": self.operating_state,
            "inference": self.inference,
            "comparison_note": self.comparison_note,
            "source_ids": self.source_ids,
            "source_locator": self.source_locator,
            "evidence_tier": self.evidence_tier,
            "duty": self.duty,
            "continuous_duration": self.continuous_duration,
            "wall_power_or_energy": self.wall_power_or_energy,
            "complete_mass": self.complete_mass,
            "installed_volume": self.installed_volume,
            "active_area_or_volume": self.active_area_or_volume,
            "failure_limit": self.failure_limit,
            "uncertainty": self.uncertainty,
            "missing_fields": self.missing_fields,
            "solver_eligible": self.solver_eligible,
        }


@dataclass(frozen=True)
class CandidateResearchTranslation:
    audits: tuple[ResearchParameterAudit, ...]
    selected_choices: tuple[tuple[str, str], ...]
    reported_bound_exceedance_count: int
    reported_bound_match_count: int
    no_comparable_bound_count: int
    nontransferable_count: int
    model_omission_count: int
    joint_operating_point: bool = False
    solver_values_changed: bool = False
    credited_mhd_force_N: float = 0.0
    authority_label: str = "RESEARCH_TRANSLATION_AUDIT_ONLY"

    def to_dict(self) -> dict[str, Any]:
        return {
            "authority_label": self.authority_label,
            "solver_values_changed": self.solver_values_changed,
            "credited_mhd_force_N": self.credited_mhd_force_N,
            "joint_operating_point": self.joint_operating_point,
            "sensitivity_only": True,
            "reason_codes": [
                "RESEARCH_OPERATING_STATE_UNJOINED",
                "RESEARCH_PARAMETER_AUDIT_ONLY",
            ],
            "operating_state_compatibility_fields": list(
                OPERATING_STATE_COMPATIBILITY_FIELDS
            ),
            "unresolved_transfer_factors": {
                "field_overlap_factor": None,
                "neutral_momentum_transfer_efficiency": None,
                "measured_force_transfer_efficiency": None,
            },
            "selected_choices": [
                {"choice_family": family, "choice_key": key}
                for family, key in self.selected_choices
            ],
            "summary": {
                "reported_bound_exceedance_count": self.reported_bound_exceedance_count,
                "reported_bound_match_count": self.reported_bound_match_count,
                "no_comparable_bound_count": self.no_comparable_bound_count,
                "nontransferable_count": self.nontransferable_count,
                "model_omission_count": self.model_omission_count,
            },
            "parameter_audits": [audit.to_dict() for audit in self.audits],
            "model_inference_limitations": list(MODEL_INFERENCE_LIMITATIONS),
        }


def _choice_key(value: object) -> str:
    key = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")
    return CHOICE_ALIASES.get(key, key)


def selected_research_choices(
    candidate: Mapping[str, Any],
) -> tuple[tuple[str, str], ...]:
    selected: list[tuple[str, str]] = []
    for family, fields in CHOICE_FIELDS.items():
        for field in fields:
            value = candidate.get(field)
            if value is None or not str(value).strip():
                continue
            selected.append((family, _choice_key(value)))
            break
    return tuple(selected)


def _finite_number(value: object) -> float | None:
    try:
        numeric = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return numeric if math.isfinite(numeric) else None


def _derived_candidate_values(candidate: Mapping[str, Any]) -> dict[str, Any]:
    values = dict(candidate)
    delta = _first_numeric(values, ("delta_m", "interaction_thickness_m"))
    area = _first_numeric(values, ("active_area_m2",))
    if area is not None and delta is not None:
        values.setdefault("active_volume_m3", area * delta)
    B_T = _first_numeric(values, ("B_T",))
    active_volume = _first_numeric(values, ("active_volume_m3",))
    if B_T is not None and active_volume is not None:
        values.setdefault("B_times_volume_T_m3", B_T * active_volume)
    force = _first_numeric(values, ("thrust_N", "net_external_force_N"))
    power = _first_numeric(values, ("total_external_power_W", "total_power_W"))
    if force is not None and power is not None and power > 0:
        values.setdefault("force_per_watt_N_W", force / power)
    return values


def _first_numeric(values: Mapping[str, Any], fields: Iterable[str]) -> float | None:
    for field in fields:
        numeric = _finite_number(values.get(field))
        if numeric is not None:
            return numeric
    return None


def _first_present_field(values: Mapping[str, Any], fields: Iterable[str]) -> str:
    for field in fields:
        if _finite_number(values.get(field)) is not None:
            return field
    return ""


def _candidate_unit(parameter_id: str) -> str:
    return {
        "pressure_Pa": "Pa",
        "sigma_S_m": "S/m",
        "interaction_thickness_m": "m",
        "active_volume_m3": "m3",
        "B_T": "T",
        "B_times_volume_T_m3": "T*m3",
        "current_A": "A",
        "current_density_A_m2": "A/m2",
        "specific_energy_Wh_kg": "Wh/kg",
        "specific_power_W_kg": "W/kg",
        "converter_efficiency": "fraction",
        "force_noise_N": "N",
        "force_per_watt_N_W": "N/W",
        "thermal_drift_N_per_K": "N/K",
        "coupling_efficiency": "fraction",
    }.get(parameter_id, "")


def _record_bound(
    row: Mapping[str, Any], field: str | None, scale: float
) -> float | None:
    if not field:
        return None
    value = _finite_number(row.get(field))
    if value is None:
        return None
    return value * scale


def _comparison(
    candidate_value: float | None,
    low: float | None,
    high: float | None,
    support_class: str,
    comparison_mode: str,
) -> str:
    if candidate_value is None:
        return "MODEL_VALUE_NOT_AVAILABLE"
    if low is None and high is None:
        return "NO_COMPARABLE_REPORTED_BOUND"
    if support_class in {"IDEALIZED_ASSUMPTION", "NO_COMPARABLE_BOUND"}:
        return "NO_COMPARABLE_REPORTED_BOUND"
    lower = low if low is not None else high
    upper = high if high is not None else low
    assert lower is not None and upper is not None
    if lower > upper:
        lower, upper = upper, lower
    tolerance = max(abs(lower), abs(upper), 1.0) * 1e-12
    if comparison_mode == "measurement_floor":
        if candidate_value < lower - tolerance:
            return "BELOW_REPORTED_INSTRUMENT_FLOOR"
        if candidate_value > upper + tolerance:
            return "CONSERVATIVE_ABOVE_REPORTED_FLOOR"
        return "AT_REPORTED_INSTRUMENT_FLOOR"
    if comparison_mode == "target":
        if candidate_value < lower - tolerance:
            return "TARGET_BELOW_REPORTED_COMPARATOR"
        if candidate_value > upper + tolerance:
            return "TARGET_ABOVE_REPORTED_COMPARATOR"
        return "TARGET_WITHIN_REPORTED_COMPARATOR"
    if candidate_value < lower - tolerance:
        return "BELOW_REPORTED_RANGE"
    if candidate_value > upper + tolerance:
        return "ABOVE_REPORTED_RANGE"
    return "WITHIN_REPORTED_RANGE"


def build_candidate_research_translation(
    snapshot: ResearchFrontierSnapshot,
    candidate: Mapping[str, Any],
) -> CandidateResearchTranslation:
    """Return a non-mutating, operating-state-aware preset audit."""

    selected = selected_research_choices(candidate)
    selected_set = set(selected)
    values = _derived_candidate_values(candidate)
    history = snapshot.technology_history.set_index("technology_id", drop=False)
    audits: list[ResearchParameterAudit] = []
    for spec in EVIDENCE_BINDINGS:
        if (spec.choice_family, spec.choice_key) not in selected_set:
            continue
        row: Mapping[str, Any]
        if spec.technology_id:
            if spec.technology_id not in history.index:
                raise ValueError(
                    f"Research translation references missing technology ID: {spec.technology_id}"
                )
            row = history.loc[spec.technology_id].to_dict()
        else:
            row = {}
        candidate_value = _first_numeric(values, spec.candidate_fields)
        candidate_field = _first_present_field(values, spec.candidate_fields)
        low = _record_bound(row, spec.lower_field, spec.scale_to_candidate)
        high = _record_bound(row, spec.upper_field, spec.scale_to_candidate)
        audits.append(
            ResearchParameterAudit(
                choice_family=spec.choice_family,
                choice_key=spec.choice_key,
                parameter_group=spec.parameter_group,
                parameter_id=spec.parameter_id,
                parameter_label=spec.parameter_label,
                candidate_field=candidate_field,
                candidate_value=candidate_value,
                candidate_unit=_candidate_unit(spec.parameter_id),
                technology_id=spec.technology_id or "",
                support_class=spec.support_class,
                support_label=SUPPORT_LABELS[spec.support_class],
                comparison=_comparison(
                    candidate_value,
                    low,
                    high,
                    spec.support_class,
                    spec.comparison_mode,
                ),
                evidence_low=low,
                evidence_high=high,
                evidence_unit=spec.evidence_unit,
                operating_state=str(row.get("operating_state", "")),
                inference=spec.inference,
                comparison_note=spec.comparison_note,
                source_ids=str(row.get("canonical_source_ids", "")),
                source_locator=str(row.get("source_locator", "")),
                evidence_tier=str(row.get("evidence_tier", "")),
                duty=str(row.get("duty", "")),
                continuous_duration=str(row.get("continuous_duration", "")),
                wall_power_or_energy=str(row.get("wall_power_or_energy", "")),
                complete_mass=str(row.get("complete_mass", "")),
                installed_volume=str(row.get("installed_volume", "")),
                active_area_or_volume=str(row.get("active_area_or_volume", "")),
                failure_limit=str(row.get("failure_limit", "")),
                uncertainty=str(row.get("uncertainty", "")),
                missing_fields=str(row.get("missing_fields", "")),
            )
        )
    comparisons = [audit.comparison for audit in audits]
    nontransferable = {
        "CROSS_REGIME",
        "MODEL_ONLY",
        "NONTRANSFERABLE_HEADLINE",
        "IDEALIZED_ASSUMPTION",
    }
    return CandidateResearchTranslation(
        audits=tuple(audits),
        selected_choices=selected,
        reported_bound_exceedance_count=(
            comparisons.count("ABOVE_REPORTED_RANGE")
            + comparisons.count("BELOW_REPORTED_INSTRUMENT_FLOOR")
            + comparisons.count("TARGET_ABOVE_REPORTED_COMPARATOR")
        ),
        reported_bound_match_count=(
            comparisons.count("WITHIN_REPORTED_RANGE")
            + comparisons.count("AT_REPORTED_INSTRUMENT_FLOOR")
            + comparisons.count("TARGET_WITHIN_REPORTED_COMPARATOR")
        ),
        no_comparable_bound_count=sum(
            audit.support_class == "NO_COMPARABLE_BOUND" for audit in audits
        ),
        nontransferable_count=sum(
            audit.support_class in nontransferable for audit in audits
        ),
        model_omission_count=len(MODEL_INFERENCE_LIMITATIONS),
    )


def audit_dataframe(translation: CandidateResearchTranslation) -> pd.DataFrame:
    return pd.DataFrame([audit.to_dict() for audit in translation.audits])


def preset_translation_inventory(
    snapshot: ResearchFrontierSnapshot,
) -> pd.DataFrame:
    """Summarize inference coverage for every named legacy preset choice."""

    history_ids = set(snapshot.technology_history["technology_id"])
    rows: list[dict[str, Any]] = []
    grouped: dict[tuple[str, str], list[EvidenceBindingSpec]] = {}
    for spec in EVIDENCE_BINDINGS:
        grouped.setdefault((spec.choice_family, spec.choice_key), []).append(spec)
    for (family, choice), specs in grouped.items():
        technology_ids = tuple(
            dict.fromkeys(
                spec.technology_id for spec in specs if spec.technology_id is not None
            )
        )
        missing_ids = [item for item in technology_ids if item not in history_ids]
        if missing_ids:
            raise ValueError(
                "Research translation references missing technology IDs: "
                + ", ".join(missing_ids)
            )
        classes = [spec.support_class for spec in specs]
        rows.append(
            {
                "choice_family": family,
                "choice_key": choice,
                "binding_count": len(specs),
                "technology_count": len(technology_ids),
                "technology_ids": ";".join(technology_ids),
                "target_relevant_component_count": classes.count(
                    "TARGET_RELEVANT_COMPONENT"
                ),
                "component_only_count": classes.count("COMPONENT_ONLY"),
                "model_or_cross_regime_count": classes.count("MODEL_ONLY")
                + classes.count("CROSS_REGIME"),
                "nontransferable_headline_count": classes.count(
                    "NONTRANSFERABLE_HEADLINE"
                ),
                "no_comparable_bound_count": classes.count("NO_COMPARABLE_BOUND"),
                "idealized_assumption_count": classes.count("IDEALIZED_ASSUMPTION"),
                "joined_operating_point": False,
                "solver_eligible": False,
            }
        )
    return (
        pd.DataFrame(rows)
        .sort_values(["choice_family", "choice_key"])
        .reset_index(drop=True)
    )


def preset_default_audits(
    snapshot: ResearchFrontierSnapshot,
    presets: Mapping[str, Any],
) -> pd.DataFrame:
    """Compare every exposed preset default with its like-quantity evidence.

    The returned table is diagnostic only.  It deliberately does not write the
    preset mapping or a solver configuration.
    """

    family_config = {
        "plasma_method": (
            "plasma_methods",
            "plasma_method",
            {
                "sigma_S_m": "sigma_S_m",
                "interaction_thickness_m": "delta_m",
                "coupling_efficiency": "eta",
            },
        ),
        "magnetic_system": (
            "magnetic_systems",
            "magnetic_system",
            {"B_T": "B_T"},
        ),
        "current_drive": (
            "current_drives",
            "current_drive",
            {
                "current_path_m": "current_path_m",
                "max_current_density_A_m2": "max_current_density_A_m2",
                "max_voltage_V": "max_voltage_V",
            },
        ),
        "power_architecture": (
            "power_architectures",
            "power_architecture",
            {
                "specific_energy_Wh_kg": "specific_energy_Wh_kg",
                "specific_power_W_kg": "specific_power_W_kg",
                "buffer_mass_kg": "power_buffer_mass_kg",
            },
        ),
        "measurement_setup": (
            "measurement_setups",
            "measurement_key",
            {
                "force_noise_N": "force_noise_N",
                "emi_penalty_factor": "emi_penalty_factor",
            },
        ),
    }

    rows: list[dict[str, Any]] = []
    for choice_family, (
        preset_family,
        selection_field,
        field_map,
    ) in family_config.items():
        records = presets.get(preset_family, {})
        if isinstance(records, Mapping) and preset_family in records:
            records = records[preset_family]
        if not isinstance(records, Mapping):
            continue
        for choice, record in records.items():
            if not isinstance(record, Mapping):
                continue
            candidate: dict[str, Any] = {selection_field: choice}
            for preset_field, candidate_field in field_map.items():
                value = record.get(preset_field)
                if isinstance(value, list) and len(value) == 3:
                    value = value[1]
                candidate[candidate_field] = value
            translation = build_candidate_research_translation(snapshot, candidate)
            for audit in translation.audits:
                if audit.candidate_value is None:
                    continue
                item = audit.to_dict()
                item["preset_label"] = str(record.get("label", choice))
                rows.append(item)
    if not rows:
        return pd.DataFrame()
    return (
        pd.DataFrame(rows)
        .sort_values(["choice_family", "choice_key", "parameter_group", "parameter_id"])
        .reset_index(drop=True)
    )


def translation_coverage_matrix(
    snapshot: ResearchFrontierSnapshot,
) -> pd.DataFrame:
    """Return one row per preset/parameter group for heatmap rendering."""

    # Validate all technology references while building the matrix.
    preset_translation_inventory(snapshot)
    rows: list[dict[str, Any]] = []
    grouped: dict[tuple[str, str, str], list[EvidenceBindingSpec]] = {}
    choices = sorted(
        {(spec.choice_family, spec.choice_key) for spec in EVIDENCE_BINDINGS}
    )
    for spec in EVIDENCE_BINDINGS:
        grouped.setdefault(
            (spec.choice_family, spec.choice_key, spec.parameter_group), []
        ).append(spec)
    for family, choice in choices:
        for group in PARAMETER_GROUPS:
            specs = grouped.get((family, choice, group), [])
            if specs:
                score = max(SUPPORT_SCORE[spec.support_class] for spec in specs)
                support = "; ".join(
                    dict.fromkeys(SUPPORT_LABELS[spec.support_class] for spec in specs)
                )
                technology_ids = ";".join(
                    dict.fromkeys(
                        spec.technology_id
                        for spec in specs
                        if spec.technology_id is not None
                    )
                )
                inference = " ".join(spec.inference for spec in specs)
            else:
                score = 0
                support = "Not applicable to this preset family"
                technology_ids = ""
                inference = ""
            rows.append(
                {
                    "choice_family": family,
                    "choice_key": choice,
                    "parameter_group": group,
                    "mapped": bool(specs),
                    "support_score": score,
                    "support": support,
                    "technology_ids": technology_ids,
                    "inference": inference,
                }
            )
    return pd.DataFrame(rows)


def validate_translation_catalog(snapshot: ResearchFrontierSnapshot) -> None:
    """Fail if an inference mapping drifts away from the bundled Atlas."""

    if set(SUPPORT_SCORE) != set(SUPPORT_LABELS):
        raise ValueError("Research translation support labels are incomplete")
    if any(spec.parameter_group not in PARAMETER_GROUPS for spec in EVIDENCE_BINDINGS):
        raise ValueError("Research translation contains an unknown parameter group")
    preset_translation_inventory(snapshot)
