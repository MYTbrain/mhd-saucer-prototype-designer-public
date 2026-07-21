# Product Requirements: MHD Saucer Prototype Designer

## Purpose

Build a prototype-first engineering tool to help choose what MHD model saucer to build first.

The critical prototype size range is:

```text
0.3 m to 4.0 m diameter
```

The tool must also project scaling to larger craft, but full-scale 10 m vehicles are reference cases, not the MVP center.

## Primary question

What combination of prototype diameter, plasma/conductivity method, magnetic-field system, current-drive method, interaction-layer thickness, and power architecture gives the highest chance of a useful first experimental result?

## Target milestones

1. Measurable B-reversible MHD force.
2. Pressure-density demonstration.
3. Tethered hover.
4. Burst untethered hover.
5. Sustained untethered hover.

## Non-goals for MVP

- Full CFD/MHD simulation.
- Six-degree-of-freedom flight dynamics.
- Detailed plasma chemistry.
- Detailed coil winding design.
- Detailed cryogenic plant design.
- Claims of propellantless propulsion.
- Art's Parts as a propulsion source.

## Main user-facing outputs

| Output | Required in MVP |
|---|---:|
| Prototype diameter | yes |
| Active area | yes |
| Expected MHD pressure | yes |
| Expected thrust / lift | yes |
| Modeled expected F_BI and secondary B-odd estimate | yes |
| Pressure density | yes |
| Required current density | yes |
| Total current | yes |
| Required voltage | yes |
| Ohmic power | yes |
| External/tethered power | yes |
| Onboard power-source mass | yes |
| Tethered hover yes/no | yes |
| Untethered burst hover yes/no | yes |
| Sustained untethered hover yes/no | yes |
| Gross onboard mass | yes |
| Untethered hover gap | yes |
| Measurement SNR | yes |
| Feasibility flags | yes |
| Main bottleneck | yes |
| Scaling projection | yes |
| Research source timeline by ingredient | yes |
| Project-impact-weighted decade coverage | yes |
| Reviewed frontier vs research-history technology status | yes |
| Exact research gaps and stop conditions | yes |
| Research context sidecar for a candidate | yes |
| Source-to-model parameter audit with operating-state compatibility | yes |
| Preset default versus like-quantity evidence comparison | yes |
| Cell/module/pack and peak/duty boundary preservation | yes |

Research surfaces are context only. They must not change solver inputs,
authoritative candidate state, accepted-package identity, or build authorization
without the separate package-validation and promotion workflow.

Research translation must remain sensitivity-only unless one technology state
closes gas/species, chemistry, pressure, temperature, humidity, timing, duty,
geometry, E/J/B/conductivity overlap, complete current return, wall power,
installed mass, thermal rejection, failure limits, uncertainty, and whole-device
force/momentum controls. A numerical value falling inside one component range is
not sufficient for system or force credit.

## Operating principle

The tool should make self-deception difficult. It must not allow a design to quietly assume high magnetic field, high conductivity, large interaction thickness, zero mass, zero thermal burden, and zero power penalty.

## Default product mode

The default optimizer objective should be:

```text
Minimum buildable tethered-hover candidate
```

because untethered hover is the optimistic goal but likely power/mass-limited at 0.3-4 m scale.
