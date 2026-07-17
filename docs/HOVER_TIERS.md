# Hover Tiers

The tool classifies each design by test maturity.

## Tier 1: Measurable MHD force

A design reaches Tier 1 only through artifact-qualified randomized four-state `F_BI` evidence above the measurement noise floor. Fixed-current B-odd is a secondary diagnostic.

Recommended thresholds:

```text
SNR >= 5   detectable
SNR >= 20  strong
```

## Tier 2: Tethered hover

A design reaches Tier 2 if it can lift its onboard test article mass while receiving power externally.

External lab power supply mass is not counted as onboard mass in tethered mode.

Tethered onboard mass includes:

- saucer structure;
- magnet/coil hardware physically carried by craft;
- electrodes/current-injection hardware;
- plasma/seed hardware physically carried by craft;
- onboard thermal hardware;
- instrumentation;
- supported fraction of tether mass.

## Tier 3: Burst untethered hover

A design reaches Tier 3 if it can lift itself with onboard energy/pulse power for a short duration.

Common durations:

```text
0.5 s, 1 s, 5 s, 10 s, 30 s
```

Onboard power-source and power-electronics mass are counted.

## Tier 4: Sustained untethered hover

A design reaches Tier 4 if it can hover untethered for 60 s or longer under its own onboard power.

This is expected to be the hardest 0.3-4 m target.
