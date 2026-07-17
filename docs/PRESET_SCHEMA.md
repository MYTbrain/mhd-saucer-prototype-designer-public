# Preset Schema

Presets are YAML files in `presets/`. They should provide compact user-facing dropdown options while hiding secondary support-system assumptions.

## Top-level preset families

```text
test_goals.yaml
prototype_scales.yaml
power_architectures.yaml
pressure_targets.yaml
plasma_methods.yaml
magnetic_systems.yaml
current_drives.yaml
measurement_setups.yaml
```

## General convention

Use conservative / nominal / optimistic triples where possible:

```yaml
some_quantity: [conservative, nominal, optimistic]
```

The UI can start with nominal values. Optimizer sweeps can use full ranges.

## Risk flags

Each preset may include `risk_flags`. These are appended to the solution's feasibility flags when applicable.

## Ideal/manual presets

Ideal/manual presets are allowed for physics sweeps, but must raise `IDEALIZED_PRESET_USED`.
