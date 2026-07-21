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

The Research Atlas may show state-specific conductivity comparisons, but it
does not splice separate temperature, pressure, chemistry, repetition, and
geometry states into a new nominal. Current preset values remain sensitivity
assumptions unless explicitly promoted through the accepted-package workflow.

## Coupling efficiency

`η` is a combined geometry, current-closure, plasma-coupling, and nonideal-loss factor. It must remain between 0 and 1.

## Magnetic system mass

MVP magnetic mass models are placeholders. Codex should not overfit them without source-backed assumptions.

## Thermal model

MVP thermal mass is a coarse heat-storage/rejection placeholder. It should be treated as a penalty estimate, not final hardware design.

## Tethered mode

External power supply mass is excluded. Tether losses and supported tether mass are included.
Hybrid tethered mode also includes the declared onboard buffer mass. Converter,
bus, enclosure, and cooling burdens remain incomplete.

## Untethered mode

Onboard energy/power mass is included and must feed back into gross mass.

## Research translation

The research-to-model layer is an audit, not a solver. A record can bound only a
like quantity in its own operating and package state. Every current translation
remains sensitivity-only because no record joins conductivity, current return,
field volume, wall power, installed mass, thermal rejection, and reversible
whole-device force with neutral-momentum closure.
