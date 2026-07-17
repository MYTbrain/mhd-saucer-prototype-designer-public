# Validation Cases

The following anchor cases must pass before feature work begins.

## Anchor 1: 10 m / 1000 kg hover pressure

```text
D = 10 m
m = 1000 kg
A = π(5)^2 = 78.5398 m²
F = mg = 9806.65 N
Δp = F/A = 124.86 Pa
```

Expected: approximately **125 Pa**.

## Anchor 2: 10 m / 10,000 kg hover pressure

Expected: approximately **1249 Pa**.

## Anchor 3: 1 cm² pressure cell at 1250 Pa

```text
A = 1e-4 m²
F = Δp A = 1250 × 1e-4 = 0.125 N
```

Expected: **125 mN**.

## Anchor 4: 1 T magnetic pressure

```text
p_B = B²/(2μ0) = 397887 Pa
```

Expected: approximately **398 kPa**.

## Anchor 5: 10 m / 1000 kg / 100 kW ohmic-budget design product

```text
σ B² δ = A Δp² / P
```

Expected: approximately **12.3**.
