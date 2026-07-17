# Assumptions Ledger

This file records model assumptions that should not be hidden in code.

## MHD model

The MVP uses a scalar crossed-field model:

```text
Δp = η J B δ sin(theta)
```

It does not solve full MHD equations or plasma chemistry.

## Conductivity

Manual conductivity and preset conductivity ranges are treated as effective plasma/gas conductivity. This is not the conductivity of a solid hull.

## Coupling efficiency

`η` is a combined geometry, current-closure, plasma-coupling, and nonideal-loss factor. It must remain between 0 and 1.

## Magnetic system mass

MVP magnetic mass models are placeholders. Codex should not overfit them without source-backed assumptions.

## Thermal model

MVP thermal mass is a coarse heat-storage/rejection placeholder. It should be treated as a penalty estimate, not final hardware design.

## Tethered mode

External power supply mass is excluded. Tether losses and supported tether mass are included.

## Untethered mode

Onboard energy/power mass is included and must feed back into gross mass.
