# Equation Specification

This document defines the reduced-order equations implemented in the MVP.

## Constants

| Constant | Symbol | Value |
|---|---:|---:|
| Standard gravity | `g0` | 9.80665 m/s² |
| Vacuum permeability | `mu0` | 4π×10⁻⁷ H/m |
| Vacuum permittivity | `eps0` | 8.8541878128×10⁻¹² F/m |

## Geometry

Disk area:

```text
A_disk = π(D/2)^2
```

Active MHD area:

```text
A_active = f_A A_disk
```

Required pressure for a force:

```text
Δp_req = F_req / A_active
```

## MHD force and pressure

Lorentz body-force density:

```text
f_MHD = J B sin(theta)
```

Pressure across an interaction layer:

```text
Δp_MHD = eta_nonangular J B δ sin(theta)
```

`eta_nonangular` is the product of field overlap, current closure, neutral transfer, and external-force transfer. It excludes orientation. Aggregate compatibility mode uses `eta_total = sin(theta) * eta_nonangular` and omits the separate sine term; factorized and aggregate inputs may not be mixed.

Thrust/lift:

```text
F_MHD = A_active Δp_MHD
```

Required current density:

```text
J_req = Δp_req / (eta_nonangular B δ sin(theta))
```

## Ohmic power

Ohmic power density:

```text
P_vol = J² / σ
```

Total ohmic power:

```text
P_ohmic = A_active δ J² / σ
```

Required ohmic power for target pressure:

```text
P_ohmic_req = A_active Δp_req² / (eta_nonangular² σ B² δ sin²(theta))
```

## Current and voltage

Scalar Ohm's-law approximation:

```text
E = J / σ
V = E d
I = J A_active
```

where `d` is current path/electrode gap.

## Magnetic audit

Magnetic pressure / field energy density:

```text
p_B = B² / (2 μ0)
```

Stored field energy:

```text
U_B = p_B V_B
```

This is only an audit scale. Magnetic pressure is not automatically thrust unless coupled through a conductive plasma/current system.

## MHD interaction parameter

```text
N_MHD = σ B² L / (ρ V)
```

Required conductivity for order-unity MHD interaction:

```text
σ_req = ρ V / (B² L)
```

## Hover classification

Tethered hover:

```text
F_available >= m_tethered_onboard g
```

Untethered hover:

```text
F_available >= m_untethered_gross g
```

Onboard power-source mass:

```text
m_source = max(P_total t / ε_energy, P_peak / ε_power)
```

## Measurement signature

Primary randomized four-state B/I interaction contrast, calculated blockwise:

```text
F_BI = [F(+B,+I) - F(-B,+I) - F(+B,-I) + F(-B,-I)] / 4
```

Secondary B-odd force at fixed current:

```text
F_B_odd = (F(+B) - F(-B)) / 2
```

B-even baseline:

```text
F_even = (F(+B) + F(-B)) / 2
```

Legacy secondary-diagnostic signal-to-noise:

```text
SNR = abs(F_B_odd) / F_noise
```
