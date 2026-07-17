# Optimizer Specification

## MVP optimizer

Start with transparent grid search.

## Variables

The optimizer may vary:

- diameter;
- active area fraction;
- magnetic field `B`;
- conductivity `σ`;
- interaction thickness `δ`;
- coupling efficiency `η`;
- duty cycle;
- target pressure.

## Objectives

Supported objective names:

| Objective | Meaning |
|---|---|
| `max_b_odd_force` | legacy exploratory objective maximizing the secondary fixed-current B-odd diagnostic |
| `max_pressure_density` | maximize pressure density |
| `minimum_tethered_hover_power` | find tethered hover with lowest power |
| `minimum_tethered_hover_mass` | find tethered hover with lowest onboard mass |
| `max_untethered_duration` | maximize hover duration with onboard power |
| `minimum_untethered_gap` | minimize force/mass shortfall for untethered hover |
| `best_scaling_path` | maximize pressure-density and scale relevance while limiting build burden |

Default:

```text
minimum_tethered_hover_power
```

## Constraint filtering

Reject or flag designs where:

- mass-power loop does not converge;
- negative hover margin for selected hover target;
- conductivity outside preset range;
- extreme current density;
- extreme voltage;
- extreme magnetic pressure/stress;
- unrealistic ideal preset is used.

## Pareto outputs

Always return the top solutions and a Pareto frontier over:

- force;
- pressure density;
- total power;
- onboard mass;
- hover margin.
