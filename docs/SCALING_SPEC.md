# Scaling Specification

The MVP is prototype-first: 0.3-4.0 m diameter.

Larger 10 m cases are scaling references only.

## Pressure-density milestones

| Pressure | Interpretation |
|---:|---|
| 10 Pa | weak but measurable over a large area |
| 100 Pa | strong lab-scale pressure |
| 125 Pa | hover pressure for 10 m / 1000 kg reference craft |
| 1250 Pa | hover pressure for 10 m / 10 ton reference craft |
| 5000 Pa | aggressive high-force-density regime |

## Lift-mass relation

For a given pressure over active area:

```text
m_lift_equiv = Δp A_active / g
```

## Prototype scale anchors

| Diameter | Disk area | Lift mass at 125 Pa | Lift mass at 1250 Pa |
|---:|---:|---:|---:|
| 0.3 m | 0.071 m² | 0.9 kg | 9.0 kg |
| 0.5 m | 0.196 m² | 2.5 kg | 25 kg |
| 1.0 m | 0.785 m² | 10 kg | 100 kg |
| 2.0 m | 3.142 m² | 40 kg | 400 kg |
| 4.0 m | 12.566 m² | 160 kg | 1600 kg |

## Scale warning

Large area turns modest pressure density into very large total force and very large power/thermal burden. A 4 m prototype should not be treated as a casual first build.
