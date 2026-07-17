# Hover Closure Independent Equation and Root Verification

## Status

Independent H6 verification passed using the declared local fallback. Neither `wolframscript` nor `WolframKernel` was available. The regenerated transcript is `artifacts/hover_closure/independent_math_verification.json`, SHA-256 `cee5f63b61e92b8472812dc837d37300790e455b6b5dc2bd9e9cbfb95136d21d`.

Wolfram Language remains the preferred independent engine. If unavailable, `scripts/verify_hover_closure_math.py` must run in an isolated symbolic/high-precision environment without importing production hover-closure modules. The regenerated transcript must record engine/version, precision, equations, roots, residuals, mass-feedback classifications, package-independent expected values, and pass/fail results.

## Coupling identity

Verify symbolically:

```text
g = sin(theta)
eta_n = eta_field * eta_current * eta_neutral * eta_external
p = J * B * delta * g * eta_n
```

Under `A_current * L_current = A_force * delta`:

```text
I = J * A_current
R = L_current / (sigma * A_current)
P = I^2 * R
P = A_force * p^2 / (sigma * B^2 * delta * g^2 * eta_n^2)
```

Wolfram input:

```wolfram
Clear[J, B, delta, theta, etaF, etaC, etaN, etaX,
      Acurrent, Lcurrent, Aforce, sigma];
g = Sin[theta];
etaNonangular = etaF etaC etaN etaX;
p = J B delta g etaNonangular;
powerGeneral = (J Acurrent)^2 Lcurrent/(sigma Acurrent);
powerPressure = Aforce p^2/(sigma B^2 delta g^2 etaNonangular^2);
FullSimplify[
  powerGeneral == powerPressure,
  Acurrent Lcurrent == Aforce delta &&
  sigma > 0 && Acurrent > 0 && Aforce > 0 && delta > 0
]
```

Expected result: `True`.

## Numerical coupling golden

Use:

```text
J = 1200 A/m2
B = 0.8 T
delta = 0.05 m
A_force = 0.5 m2
A_current = 0.1 m2
L_current = 0.25 m
sigma = 30 S/m
theta = pi/2
eta_nonangular = 1
```

Expected independent values:

| Quantity | Expected |
|---|---:|
| `p_net` | 48 Pa |
| `F_net` | 24 N |
| `I` | 120 A |
| `R_bulk` | 1/12 ohm |
| `V_bulk` | 10 V |
| `P_bulk` | 1200 W |

Additional checks:

- Perfect coupling returns `J B delta`.
- Halving one nonangular factor requires 4x bulk ohmic power at fixed net pressure.
- Halving `g_orientation` requires 4x power, not 16x.
- Factorized and aggregate modes agree for `eta_total = g_orientation * eta_nonangular`.

## Four-state estimator algebra

For signed `b,i in {-1,+1}` and a generic response:

```text
F(b,i) = C + a_B b + a_I i + a_BI b i + E_B(b) + E_I(i)
```

evaluate:

```wolfram
Clear[C0, aB, aI, aBI, eB, eI];
f[b_, i_] := C0 + aB b + aI i + aBI b i + eB b^2 + eI i^2;
FullSimplify[(f[1, 1] - f[-1, 1] - f[1, -1] + f[-1, -1])/4]
```

Expected result: `aBI`. Repeat after permuting acquisition/display order while preserving the signed identity mapping. The result must remain unchanged.

## Threshold boundary

Verify at high precision that:

```text
required = r * m * g0
tol = max(1e-9, 1e-9 * max(abs(force), abs(required), 1))
supported = force - required >= -tol
positive_margin = force / (m*g0) > 1
```

Required cases:

- `force == m*g0`: threshold-supported at `r=1`, no positive margin.
- Residual equal to `-tol`: supported.
- Residual strictly below `-tol`: unsupported.
- Unrounded T/W strictly greater than one: positive margin.

## Fixed-point root goldens

Solve and independently classify these residuals over declared positive bounds:

| Case | Residual `R(m)` | Expected root behavior |
|---|---|---|
| Zero roots | `1` | No fixed point. |
| One contracting map | `10 - 0.5 m` | Root 20; `dM/dm = 0.5`; `mass_feedback_contracting`. |
| One expanding map | `0.5 m - 5` | Root 10; `dM/dm = 1.5`; `mass_feedback_expanding`. |
| Tangent | `(m - 20)^2` | Double root 20; no sign change. |
| Saddle node | `(m - 20)^2 - lambda` | None for negative lambda, tangent at zero, two simple roots for positive lambda. |
| Near nonroot | `(m - 20)^2 + 1e-6` | Certified nonzero minimum; no root. |
| Tangent plus simple | `(m - 10)^2 (m - 30)` | Double root 10 and simple root 30. |
| Deduplication | `(m - 20)^3` | One root 20 despite sign and stationary/minimum detections. |

Wolfram inputs should use `Solve`, `Reduce`, or high-precision `NRoots`, plus symbolic derivatives. Compare the production record root-by-root, including multiplicity, residual, local `dM/dm`, `mass_feedback_stability`, originating methods, and deduplication. Verify the separately serialized fields `algebraic_closure_verified`, `physical_capacity_constraints_passed`, `robust_interval_closure`, and `flight_stability_not_evaluated`. No local fixed-point-map result may be described as flight stability.

## Dimensional checks

Confirm units independently:

- `J B delta` -> Pa.
- `p A_force` -> N.
- `J^2 A_current L_current / sigma` -> W.
- `sigma B^2 delta` is the central force/power coupling product for this layer model.
- `B^2/(2 mu0)` -> Pa and remains a stress audit only.
- `T^(3/2)/sqrt(2 rho A)` -> W for the ideal actuator-disk comparison.

## H6 transcript requirements

The regenerated acceptance transcript must include:

- exact engine/version and numeric precision;
- proof that production modules were not imported;
- coupling golden values and the 4x half-factor/half-orientation ratios;
- four-state basis cancellation and interaction recovery;
- threshold-boundary cases;
- zero, simple, multiple, tangent, saddle-node, near-nonroot and deduplication cases;
- mass-feedback labels and the explicit `flight_stability_not_evaluated` boundary;
- dimensional audit with magnetic pressure stress-only;
- complete commands, results and limitations.

## Final H6 transcript

- Engine: Python `Decimal` with 50 decimal digits plus independent bounded polynomial isolation.
- Production hover-closure modules imported: false.
- Coupling golden: 48 Pa, 24 N, 120 A, 1/12 ohm, 10 V, 1200 W.
- Half nonangular factor power ratio: 4.
- Half orientation-factor power ratio: 4, not 16.
- Four-state cancellation and `B x I` recovery: passed.
- Threshold exact/inside/outside tolerance and positive-margin cases: passed.
- Zero, stable, unstable, multiple, tangent, saddle-node, near-nonroot, tangent-plus-simple, and deduplication root cases: passed.
- Dimensional audit and magnetic-pressure stress-only boundary: passed.

The newly generated transcript is copied into and cited from the resealed external H6 bundle. Wolfram unavailability did not widen any scientific range.
