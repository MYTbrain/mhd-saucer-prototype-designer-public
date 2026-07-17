# Power Architectures

Power architecture is a first-class preset because it controls whether power-system mass is external or onboard.

## Tethered external power

Use for first hover attempts and force demonstrations.

Counts:

- tether voltage drop;
- tether I²R loss;
- supported tether mass;
- force-measurement contamination flag.

Does not count:

- external lab power supply mass;
- external cooling plant mass, unless physically onboard.

## Onboard battery

Counts both energy and power limitations:

```text
m_source = max(P_total t / ε_energy, P_peak / ε_power)
```

## Onboard pulse capacitor

Useful for burst tests. Often power-capable but energy-limited.

## Hybrid

Allows tethered baseline with onboard capacitor burst support.

## Ideal external

For physics sweeps only. Must trigger an `IDEALIZED_PRESET_USED` warning.
